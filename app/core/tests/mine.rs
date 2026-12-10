//! "My levels" (src/mine.rs): levels the person built, added from a file or from the inbox, checked, kept, and
//! installed on a stand-in headset (tests/fake_adb.py, with the stand-in mod kit tests/fake_patcher.py) or a made-up
//! Steam game (tests/support/steam_fake.rs). Every level here is made in the test: a short synthetic tone, never a song.
//! Nothing may reach the network: the library address points at a local listener that counts every connection.

#[path = "support/steam_fake.rs"]
mod steam_fake;

use gunkata_core::adb::Adb;
use gunkata_core::audio::levelzip::{self, Entry as ZipEntry};
use gunkata_core::audio::vorbis;
use gunkata_core::device::{OBB_NAME, PACKAGE};
use gunkata_core::hashing::{sha256_bytes, sha256_file};
use gunkata_core::install::{self, Dest, Request};
use gunkata_core::jobs::{Job, Progress};
use gunkata_core::settings::Settings;
use gunkata_core::{mine, modkit, packs, steam, Env};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};

const ORIGINAL: &[u8] = b"ORIGINAL GAME DATA FOR 1.6.0.2";
const SERIAL: &str = "QUEST1";

fn python() -> String {
    std::env::var("GUNKATA_TEST_PYTHON").unwrap_or_else(|_| if cfg!(windows) { "python" } else { "python3" }.into())
}

fn program(dir: &Path, name: &str) -> PathBuf {
    dir.join(gunkata_core::platform::exe(name))
}

fn text(path: &Path) -> String {
    path.to_string_lossy().to_string()
}

/// A small program that runs a Python stand-in (as in tests/backend.rs).
#[cfg(unix)]
fn script(path: &Path, spec: serde_json::Value) {
    use std::os::unix::fs::PermissionsExt;
    if std::env::var_os("GUNKATA_TEST_SHIM").is_some() {
        shim(path, &spec);
    } else {
        let quote = |text: &str| format!("'{}'", text.replace('\'', "'\\''"));
        let mut body = String::from("#!/bin/sh\n");
        for (name, value) in spec["env"].as_object().into_iter().flatten() {
            body += &format!("export {name}={}\n", quote(value.as_str().unwrap()));
        }
        for (name, entry) in spec["env_files"].as_object().into_iter().flatten() {
            body += &format!("export {name}=\"$(cat {} 2>/dev/null || echo {})\"\n", quote(entry[0].as_str().unwrap()), quote(entry[1].as_str().unwrap()));
        }
        let run: Vec<String> = spec["run"].as_array().unwrap().iter().map(|part| quote(part.as_str().unwrap())).collect();
        body += &format!("exec {} \"$@\"\n", run.join(" "));
        fs::write(path, body).unwrap();
    }
    fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
}

#[cfg(not(unix))]
fn script(path: &Path, spec: serde_json::Value) {
    shim(path, &spec);
}

fn shim(path: &Path, spec: &serde_json::Value) {
    let mut bytes = fs::read(env!("CARGO_BIN_EXE_gunkata-test-shim")).unwrap();
    let spec = spec.to_string().into_bytes();
    bytes.extend_from_slice(&spec);
    bytes.extend_from_slice(&(spec.len() as u64).to_le_bytes());
    bytes.extend_from_slice(b"GKSHIM01");
    fs::write(path, bytes).unwrap();
}

/// A local listener that answers nothing and counts who connects: the address every network setting points at.
fn tripwire() -> (String, Arc<AtomicUsize>) {
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let address = format!("http://{}/", listener.local_addr().unwrap());
    let count = Arc::new(AtomicUsize::new(0));
    let seen = count.clone();
    std::thread::spawn(move || {
        for stream in listener.incoming() {
            if stream.is_ok() {
                seen.fetch_add(1, Ordering::SeqCst);
            }
        }
    });
    (address, count)
}

struct World {
    dir: tempfile::TempDir,
    env: Env,
    connections: Arc<AtomicUsize>,
}

impl World {
    /// A Quest 3 with Pistol Whip 1.6.0.2 and the original game file; every web address leads to the tripwire.
    fn new() -> World {
        let dir = tempfile::tempdir().unwrap();
        let home = dir.path().join("adb-home");
        let tests = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests");
        fs::create_dir_all(home.join(SERIAL).join("sdcard/Android/obb").join(PACKAGE)).unwrap();
        fs::create_dir_all(home.join(SERIAL).join("sdcard/Android/data").join(PACKAGE).join("files/CustomLevels")).unwrap();
        let adb = program(dir.path(), "adb");
        script(&adb, serde_json::json!({ "run": [python(), text(&tests.join("fake_adb.py"))], "env": { "FAKE_ADB_HOME": text(&home) } }));
        let helper = program(dir.path(), "gunkata-modkit");
        let said = |name: &str| text(&dir.path().join(name));
        script(&helper, serde_json::json!({ "run": [python(), text(&tests.join("fake_patcher.py"))], "env": { "FAKE_PATCHER_LOG": said("patcher.log") },
            "env_files": { "FAKE_PATCHER_FAIL": [said("patcher-fail"), ""], "FAKE_PATCHER_GAME": [said("patcher-game"), "1.6.0.2"],
                           "FAKE_PATCHER_KIT": [said("patcher-kit"), ""], "FAKE_PATCHER_SEQUENCES": [said("patcher-sequences"), ""] } }));
        let data = dir.path().join("data");
        fs::create_dir_all(data.join("modkit")).unwrap();
        fs::write(data.join("modkit/known.json"), serde_json::json!([{ "sha256": sha256_bytes(ORIGINAL), "kind": "original",
            "game_version": "1.6.0.2", "label": "Original game file", "features": [] }]).to_string()).unwrap();
        let (address, connections) = tripwire();
        let settings = Settings { adb_path: text(&adb), modkit_helper: text(&helper), ytdlp_path: text(&dir.path().join("no-yt-dlp")),
                                  index_source: format!("{address}index.json"), ytdlp_release_base: address.clone(), ..Settings::default() };
        let mut remote = gunkata_core::remote::Remote::none();
        remote.index_url = format!("{address}index.json");
        let env = Env { downloads: dir.path().join("Downloads"), data, settings, remote };
        let world = World { dir, env, connections };
        fs::write(home.join("state.json"), serde_json::json!({ "devices": [{ "serial": SERIAL, "state": "device", "model": "Quest_3", "product": "eureka", "version": "1.6.0.2" }] }).to_string()).unwrap();
        fs::write(world.obb(), ORIGINAL).unwrap();
        world
    }

    fn home(&self) -> PathBuf {
        self.dir.path().join("adb-home")
    }

    fn obb(&self) -> PathBuf {
        self.home().join(SERIAL).join("sdcard/Android/obb").join(PACKAGE).join(OBB_NAME)
    }

    fn levels(&self) -> PathBuf {
        self.home().join(SERIAL).join("sdcard/Android/data").join(PACKAGE).join("files/CustomLevels")
    }

    fn adb(&self) -> Adb {
        Adb::new(&self.env.settings.adb_path).device(SERIAL)
    }

    fn calls(&self) -> String {
        fs::read_to_string(self.home().join("calls.log")).unwrap_or_default()
    }

    fn patcher_calls(&self) -> Vec<String> {
        fs::read_to_string(self.dir.path().join("patcher.log")).unwrap_or_default().lines().filter(|line| *line != "version").map(str::to_string).collect()
    }

    fn patch(&self) {
        run(&modkit::PATCH_STEPS, |job| modkit::patch(&self.env, &self.adb(), job, false)).0.unwrap();
    }

    fn install(&self, request: &Request) -> (gunkata_core::error::Result<install::Installed>, Vec<Progress>) {
        let adb = self.adb();
        let request = Request { serial: SERIAL.into(), ..request.clone() };
        run(&mine::steps(&request), |job| mine::install_to(&self.env, Dest::Quest(&adb), &request, job))
    }

    fn work(&self) -> PathBuf {
        let folder = self.dir.path().join("work");
        fs::create_dir_all(&folder).unwrap();
        folder
    }

    fn no_network(&self) {
        // Give a connection that was made a moment to be counted.
        std::thread::sleep(std::time::Duration::from_millis(50));
        assert_eq!(self.connections.load(Ordering::SeqCst), 0, "nothing may reach the network");
    }
}

fn run<T>(labels: &[&str], work: impl FnOnce(&mut Job) -> gunkata_core::error::Result<T>) -> (gunkata_core::error::Result<T>, Vec<Progress>) {
    let cancel = AtomicBool::new(false);
    let seen = Mutex::new(Vec::new());
    let report = |progress: Progress| seen.lock().unwrap().push(progress);
    let mut job = Job::new(labels, &cancel, &report);
    let result = work(&mut job);
    drop(job);
    (result, seen.into_inner().unwrap())
}

fn states(progress: &[Progress]) -> Vec<String> {
    progress.iter().filter(|p| p.state != "running" && p.state != "note").map(|p| format!("{}:{}", p.step, p.state)).collect()
}

// ---------------------------------------------------------------- synthetic levels

/// Half a second of a quiet tone, as Ogg Vorbis: a stand-in for a song.
fn tone() -> Vec<u8> {
    static TONE: std::sync::OnceLock<Vec<u8>> = std::sync::OnceLock::new();
    TONE.get_or_init(|| {
        let samples: Vec<f32> = (0..11025).map(|at| (at as f32 * 0.05).sin() * 0.2).collect();
        vorbis::encode(&samples, 1, 22050, None).unwrap()
    }).clone()
}

const PNG: &[u8] = b"\x89PNG\r\n\x1a\n not a real picture, only its first bytes";

#[derive(Clone)]
struct Level {
    title: String,
    gunkata: bool,
    /// The level's own packs, as gunkata.pw_meta names them.
    packs: Option<serde_json::Value>,
    description: String,
}

impl Level {
    fn stock(title: &str) -> Level {
        Level { title: title.into(), gunkata: false, packs: None, description: "A test.".into() }
    }

    fn gunkata(title: &str) -> Level {
        Level { gunkata: true, ..Level::stock(title) }
    }

    fn level_pw(&self) -> serde_json::Value {
        serde_json::json!({"version": "0.4", "sceneDisplayName": self.title, "songDisplayName": self.title, "songLength": "0.5", "songLocation": "song.ogg",
            "description": self.description, "mapper": "Tester", "songArtist": "Nobody", "tempo": "120", "previewTime": 7, "art": "cover.png",
            "maps": ["Map"], "sharedLevelArt": "Map_SharedArt.pw_art", "sequenceDictionary": "Map_sequenceDictionary.pw_seq",
            "obstacleSet": if self.gunkata { "Hidden" } else { "Rocks" },
            "enemySet": match &self.packs { Some(packs) => packs[0]["enemy_sets"][0].as_str().unwrap().to_string(), None => "Normal".into() }})
    }

    fn entries(&self) -> Vec<ZipEntry> {
        let mut entries = vec![
            ZipEntry::new("level.pw", self.level_pw().to_string().as_bytes(), 8),
            ZipEntry::new("Map.pw_beat", br#"{"version":"0.4","beatData":[]}"#, 8),
            ZipEntry::new("Map_SharedArt.pw_art", br#"{"version":"0.4","colors":[]}"#, 8),
            ZipEntry::new("Map_sequenceDictionary.pw_seq", br#"{"version":"0.4","sequences":[]}"#, 8),
            ZipEntry::new("cover.png", PNG, 0),
            ZipEntry::new("song.ogg", &tone(), 0),
        ];
        if let Some(packs) = &self.packs {
            entries.push(ZipEntry::new("gunkata.pw_meta", serde_json::json!({"format": 1, "requires": {"packs": packs}}).to_string().as_bytes(), 8));
        }
        entries
    }

    fn write(&self, path: &Path) -> PathBuf {
        fs::write(path, levelzip::write(&self.entries())).unwrap();
        path.to_path_buf()
    }
}

/// A pack folder as the stand-in helper reads one. Returns its entry for gunkata.pw_meta.
fn make_pack(folder: &Path, id: &str, set: &str) -> serde_json::Value {
    fs::create_dir_all(folder.join("meshes")).unwrap();
    let mesh = format!("the mesh of {id}").into_bytes();
    fs::write(folder.join("meshes/body.mesh"), &mesh).unwrap();
    let described = serde_json::json!({"format": 1, "id": id, "name": set, "version": "1.0.0", "author": "Tester", "license": "MIT",
        "provides": {"enemy_sets": [set], "prop_materials": []}, "files": {"meshes/body.mesh": {"bytes": mesh.len(), "sha256": sha256_bytes(&mesh)}}});
    let text = serde_json::to_vec_pretty(&described).unwrap();
    fs::write(folder.join("pack.json"), &text).unwrap();
    serde_json::json!({"id": id, "version": "1.0.0", "sha256": sha256_bytes(&text), "name": set, "author": "Tester", "enemy_sets": [set], "prop_materials": []})
}

/// A built level with a pack of its own beside it ("Name.packs/<id>/"), as the builder leaves them.
fn pack_level(folder: &Path, title: &str) -> (PathBuf, String) {
    let zip = folder.join(format!("{title}.zip"));
    let pack = make_pack(&folder.join(format!("{title}.packs")).join("test.sentinels"), "test.sentinels", "Sentinels");
    let sha = pack["sha256"].as_str().unwrap().to_string();
    Level { packs: Some(serde_json::json!([pack])), ..Level::gunkata(title) }.write(&zip);
    (zip, sha)
}

/// Set the Unix mode of one entry in a written ZIP's central directory (levelzip writes none).
fn set_mode(bytes: &mut [u8], name: &str, mode: u32) {
    let mut at = 0;
    while at + 46 < bytes.len() {
        if bytes[at..at + 4] == [0x50, 0x4b, 0x01, 0x02] {
            let length = u16::from_le_bytes([bytes[at + 28], bytes[at + 29]]) as usize;
            if &bytes[at + 46..at + 46 + length] == name.as_bytes() {
                bytes[at + 38..at + 42].copy_from_slice(&(mode << 16).to_le_bytes());
                return;
            }
        }
        at += 1;
    }
    panic!("{name} is not in the ZIP");
}

fn code(result: gunkata_core::error::Result<mine::Inspected>) -> String {
    match result {
        Ok(_) => "accepted".into(),
        Err(error) => error.code,
    }
}

// ---------------------------------------------------------------- adding and listing

#[test]
fn a_built_level_is_added_kept_and_listed_and_the_original_is_only_read() {
    let world = World::new();
    let work = world.work();
    let stock = Level::stock("Stock Song - Arena").write(&work.join("Stock Song - Arena.zip"));
    let kit = Level::gunkata("Kit Song - Arena").write(&work.join("kit.zip"));
    let before = (sha256_file(&stock).unwrap(), fs::metadata(&stock).unwrap().modified().unwrap());

    // Inspecting keeps nothing.
    let inspected = mine::inspect(&world.env, &stock).unwrap();
    assert_eq!(inspected.entry.id, "stock-song-arena");
    assert!(!mine::dir(&world.env.data).join("levels").exists());

    let added = mine::add(&world.env, &stock).unwrap();
    assert_eq!(added.outcome, "added");
    let entry = &added.entry;
    assert_eq!((entry.id.as_str(), entry.kind.as_str(), entry.revision), ("stock-song-arena", "stock", 1));
    assert_eq!((entry.remote_zip.as_str(), entry.remote_folder.as_str()), ("Gunkata-my_stock-song-arena.zip", "Gunkata-my_stock-song-arena"));
    assert_eq!((entry.source_name.as_str(), entry.artist.as_str(), entry.mapper.as_str()), ("Stock Song - Arena.zip", "Nobody", "Tester"));
    assert!(entry.has_cover && entry.requires.is_empty() && entry.packs.is_empty() && entry.installs.is_empty());
    assert!((entry.seconds - 0.5).abs() < 0.01, "{}", entry.seconds);
    assert_eq!(entry.sha256, before.0);
    assert_eq!(sha256_file(Path::new(&entry.zip_path)).unwrap(), before.0, "the app keeps its own copy");
    assert_eq!(PathBuf::from(&entry.zip_path), mine::dir(&world.env.data).join("levels/stock-song-arena/level.zip"));
    assert_eq!(mine::cover(&world.env, &entry.id).unwrap(), PNG);

    let kit_entry = mine::add(&world.env, &kit).unwrap().entry;
    assert_eq!((kit_entry.kind.as_str(), kit_entry.requires.clone()), ("gunkata", vec!["obstacleSet:Hidden".to_string()]));
    let listed = mine::list(&world.env);
    assert_eq!(listed.len(), 2);
    assert!(listed.iter().any(|entry| entry.id == "kit-song-arena") && listed.iter().any(|entry| entry.id == "stock-song-arena"));
    let index: serde_json::Value = serde_json::from_str(&fs::read_to_string(mine::dir(&world.env.data).join("index.json")).unwrap()).unwrap();
    assert_eq!(index["format"], 1);
    assert_eq!(index["levels"].as_array().unwrap().len(), 2);

    // The same file again changes nothing.
    let again = mine::add(&world.env, &stock).unwrap();
    assert_eq!((again.outcome.as_str(), again.entry.revision), ("same", 1));
    assert_eq!((sha256_file(&stock).unwrap(), fs::metadata(&stock).unwrap().modified().unwrap()), before, "the person's file is only read");
    assert_eq!(mine::cover(&world.env, "nothing").unwrap_err().code, "not_found");
    world.no_network();
}

#[test]
fn every_kind_of_bad_zip_is_refused_with_its_own_code() {
    let world = World::new();
    let work = world.work();
    let good = Level::gunkata("Good Song - Arena");
    let write = |name: &str, entries: &[ZipEntry]| {
        let path = work.join(name);
        fs::write(&path, levelzip::write(entries)).unwrap();
        path
    };
    let without = |left_out: &str| good.entries().into_iter().filter(|entry| entry.name != left_out).collect::<Vec<_>>();

    fs::write(work.join("text.zip"), "not a zip at all").unwrap();
    assert_eq!(code(mine::inspect(&world.env, &work.join("text.zip"))), "not_a_level");
    assert_eq!(code(mine::inspect(&world.env, &write("no-level.zip", &without("level.pw")))), "not_a_level");
    let error = mine::inspect(&world.env, &write("no-song.zip", &without("song.ogg"))).err().unwrap();
    assert!(error.code == "no_audio" && error.message.contains("already packed for sharing"), "{error:?}");
    assert_eq!(code(mine::inspect(&world.env, &write("no-chart.zip", &without("Map.pw_beat")))), "not_a_level");
    assert_eq!(code(mine::inspect(&world.env, &write("no-art.zip", &without("Map_SharedArt.pw_art")))), "not_a_level");
    assert_eq!(code(mine::inspect(&world.env, &write("no-sequences.zip", &without("Map_sequenceDictionary.pw_seq")))), "not_a_level");

    let mut not_vorbis = without("song.ogg");
    not_vorbis.push(ZipEntry::new("song.ogg", b"OggS but not really", 0));
    assert_eq!(code(mine::inspect(&world.env, &write("not-vorbis.zip", &not_vorbis))), "not_a_level");

    let mut not_object = without("level.pw");
    not_object.push(ZipEntry::new("level.pw", b"[1, 2]", 0));
    assert_eq!(code(mine::inspect(&world.env, &write("array.zip", &not_object))), "not_a_level");

    for bad in ["../escape.txt", "/absolute.txt", "a\\b.txt", "C:evil.txt", "./x"] {
        let mut entries = good.entries();
        entries.push(ZipEntry::new(bad, b"x", 0));
        assert_eq!(code(mine::inspect(&world.env, &write("traversal.zip", &entries))), "unsafe_zip", "{bad}");
    }
    let mut twice = good.entries();
    twice.push(ZipEntry::new("Map.pw_beat", b"{}", 0));
    assert_eq!(code(mine::inspect(&world.env, &write("twice.zip", &twice))), "unsafe_zip");

    let mut linked = good.entries();
    linked.push(ZipEntry::new("link", b"/etc/passwd", 0));
    let mut bytes = levelzip::write(&linked);
    set_mode(&mut bytes, "link", 0o120777);
    fs::write(work.join("link-entry.zip"), &bytes).unwrap();
    assert_eq!(code(mine::inspect(&world.env, &work.join("link-entry.zip"))), "unsafe_zip");
    let mut bytes = levelzip::write(&linked);
    set_mode(&mut bytes, "link", 0o100644);
    fs::write(work.join("plain-entry.zip"), &bytes).unwrap();
    assert_eq!(code(mine::inspect(&world.env, &work.join("plain-entry.zip"))), "accepted", "a plain file's mode is fine");

    let mut many = good.entries();
    for number in 0..mine::MAX_ENTRIES {
        many.push(ZipEntry::new(&format!("extra/{number}.txt"), b"", 0));
    }
    let error = mine::inspect(&world.env, &write("many.zip", &many)).err().unwrap();
    assert!(error.code == "not_a_level" && error.message.contains("512"), "{error:?}");

    #[cfg(unix)]
    {
        let target = good.write(&work.join("target.zip"));
        std::os::unix::fs::symlink(&target, work.join("link.zip")).unwrap();
        assert_eq!(code(mine::inspect(&world.env, &work.join("link.zip"))), "not_a_level");
        assert_eq!(code(mine::inspect(&world.env, &target)), "accepted");
    }
    assert!(!mine::dir(&world.env.data).join("levels").exists(), "nothing was kept");
}

#[test]
fn a_levels_own_packs_must_be_beside_it_whole_and_without_links() {
    let world = World::new();
    let work = world.work();
    let (zip, _) = pack_level(&work, "Squad Song - Arena");
    let packs_dir = work.join("Squad Song - Arena.packs");
    let pack = packs_dir.join("test.sentinels");
    assert_eq!(code(mine::inspect(&world.env, &zip)), "accepted");

    // Missing: the folder that goes where is named.
    fs::rename(&packs_dir, work.join("aside")).unwrap();
    let error = mine::inspect(&world.env, &zip).err().unwrap();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("packs_missing", "This level brings its own enemies, and their folder was not found beside the ZIP."));
    assert!(error.hint.contains("Squad Song - Arena.packs") && error.hint.contains("test.sentinels"), "{}", error.hint);
    fs::rename(work.join("aside"), &packs_dir).unwrap();

    // A file that is not what pack.json says.
    let mesh = pack.join("meshes/body.mesh");
    let original = fs::read(&mesh).unwrap();
    let mut changed = original.clone();
    changed[0] ^= 1;
    fs::write(&mesh, &changed).unwrap();
    assert_eq!(code(mine::inspect(&world.env, &zip)), "pack_hash_mismatch");
    fs::write(&mesh, &original).unwrap();
    // A pack.json that is not the one the level names.
    let json = fs::read(pack.join("pack.json")).unwrap();
    fs::write(pack.join("pack.json"), [json.as_slice(), b" "].concat()).unwrap();
    assert_eq!(code(mine::inspect(&world.env, &zip)), "pack_hash_mismatch");
    fs::write(pack.join("pack.json"), &json).unwrap();
    assert_eq!(code(mine::inspect(&world.env, &zip)), "accepted");

    #[cfg(unix)]
    {
        use std::os::unix::fs::symlink;
        // A file that is a link, even to the right bytes.
        let elsewhere = work.join("elsewhere.mesh");
        fs::write(&elsewhere, &original).unwrap();
        fs::remove_file(&mesh).unwrap();
        symlink(&elsewhere, &mesh).unwrap();
        assert_eq!(code(mine::inspect(&world.env, &zip)), "pack_invalid");
        fs::remove_file(&mesh).unwrap();
        fs::write(&mesh, &original).unwrap();
        // A subfolder that is a link.
        fs::rename(pack.join("meshes"), work.join("meshes-real")).unwrap();
        symlink(work.join("meshes-real"), pack.join("meshes")).unwrap();
        assert_eq!(code(mine::inspect(&world.env, &zip)), "pack_invalid");
        fs::remove_file(pack.join("meshes")).unwrap();
        fs::rename(work.join("meshes-real"), pack.join("meshes")).unwrap();
        // The pack folder itself a link.
        fs::rename(&pack, work.join("pack-real")).unwrap();
        symlink(work.join("pack-real"), &pack).unwrap();
        assert_eq!(code(mine::inspect(&world.env, &zip)), "pack_invalid");
        fs::remove_file(&pack).unwrap();
        fs::rename(work.join("pack-real"), &pack).unwrap();
    }

    // A file the pack does not list is never read or kept.
    fs::write(pack.join("stray.bin"), b"not listed").unwrap();
    let added = mine::add(&world.env, &zip).unwrap();
    let kept = mine::dir(&world.env.data).join("levels").join(&added.entry.id).join("level.packs/test.sentinels");
    assert!(kept.join("pack.json").is_file() && kept.join("meshes/body.mesh").is_file() && !kept.join("stray.bin").exists());
    assert_eq!(added.entry.kind, "gunkata");
    assert_eq!(packs::needed(&added.entry.packs).len(), 1);
    world.no_network();
}

// ---------------------------------------------------------------- installing on a headset

#[test]
fn a_stock_level_goes_to_an_unpatched_headset_and_a_gunkata_level_waits_for_the_kit() {
    let world = World::new();
    let work = world.work();
    let stock = mine::add(&world.env, &Level::stock("Stock Song - Arena").write(&work.join("stock.zip"))).unwrap().entry;
    let kit = mine::add(&world.env, &Level::gunkata("Kit Song - Arena").write(&work.join("kit.zip"))).unwrap().entry;

    let (result, progress) = world.install(&Request { slug: stock.id.clone(), ..Default::default() });
    let installed = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done"]);
    assert_eq!((installed.target.as_str(), installed.title.as_str()), ("quest", "Stock Song - Arena"));
    assert!(installed.message.starts_with("Installed. Start Pistol Whip on the headset"));
    let on_headset = world.levels().join("zip/Gunkata-my_stock-song-arena.zip");
    assert_eq!(sha256_file(&on_headset).unwrap(), stock.sha256, "the very file that was added");
    assert_eq!(fs::read(world.obb()).unwrap(), ORIGINAL, "the game file was not touched");
    assert!(world.patcher_calls().is_empty(), "the kit was not needed");
    let listed = mine::list(&world.env);
    let entry = listed.iter().find(|entry| entry.id == stock.id).unwrap();
    assert_eq!(entry.installs[SERIAL].sha256, stock.sha256);
    let records: serde_json::Value = serde_json::from_str(&fs::read_to_string(mine::dir(&world.env.data).join("installed.json")).unwrap()).unwrap();
    assert_eq!(records[SERIAL][&stock.id]["remote"], "Gunkata-my_stock-song-arena.zip");

    // The Gunkata level is refused as a library level is, with the same code and words.
    let (result, progress) = world.install(&Request { slug: kit.id.clone(), ..Default::default() });
    let error = result.unwrap_err();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("needs_setup", "Gunkata is not set up on this headset's game yet."));
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert!(!world.levels().join("zip/Gunkata-my_kit-song-arena.zip").exists());
    world.patch();
    world.install(&Request { slug: kit.id.clone(), ..Default::default() }).0.unwrap();
    assert_eq!(sha256_file(&world.levels().join("zip/Gunkata-my_kit-song-arena.zip")).unwrap(), kit.sha256);

    // A copy that was damaged on this computer is not sent.
    fs::write(&kit.zip_path, b"damaged").unwrap();
    let (result, progress) = world.install(&Request { slug: kit.id.clone(), replace_existing: true, ..Default::default() });
    assert_eq!(result.unwrap_err().code, "damaged_level");
    assert_eq!(states(&progress), ["1:failed"]);
    assert_eq!(world.install(&Request { slug: "not-there".into(), ..Default::default() }).0.unwrap_err().code, "not_found");
    world.no_network();
}

#[test]
fn a_level_already_there_is_replaced_only_when_asked_and_a_newer_build_updates_the_entry() {
    let world = World::new();
    let work = world.work();
    let level = Level::stock("Rerun Song - Arena");
    let first = mine::add(&world.env, &level.write(&work.join("first.zip"))).unwrap().entry;
    let request = Request { slug: first.id.clone(), ..Default::default() };
    world.install(&request).0.unwrap();

    let error = world.install(&request).0.unwrap_err();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("already_installed", "\"Rerun Song - Arena\" is already on the headset."));
    // The level imported by the game (mix) is the same level, whatever the case of its name.
    let mix = world.levels().join("mix/gunkata-MY_rerun-song-arena");
    fs::create_dir_all(&mix).unwrap();
    fs::write(mix.join("level.pw"), level.level_pw().to_string()).unwrap();
    fs::remove_file(world.levels().join("zip/Gunkata-my_rerun-song-arena.zip")).unwrap();
    assert_eq!(world.install(&request).0.unwrap_err().code, "already_installed");

    // A newer build of the same title: the entry is updated, and the headset still has the older one.
    let newer = Level { description: "A second build.".into(), ..level.clone() };
    let added = mine::add(&world.env, &newer.write(&work.join("second.zip"))).unwrap();
    assert_eq!((added.outcome.as_str(), added.entry.revision, added.entry.id.as_str()), ("updated", 2, first.id.as_str()));
    assert_ne!(added.entry.sha256, first.sha256);
    assert!(added.entry.added <= added.entry.updated && added.entry.added == first.added);
    assert_eq!(added.entry.installs[SERIAL].sha256, first.sha256, "\"a newer build is ready\" can be told from this");
    assert_eq!(mine::list(&world.env).len(), 1);

    let (result, progress) = world.install(&Request { replace_existing: true, ..request.clone() });
    result.unwrap();
    assert!(progress.iter().any(|p| p.step == 2 && p.state == "done" && p.detail.contains("The old copy was removed")));
    assert!(!mix.exists());
    assert_eq!(sha256_file(&world.levels().join("zip/Gunkata-my_rerun-song-arena.zip")).unwrap(), added.entry.sha256);
    assert_eq!(mine::list(&world.env)[0].installs[SERIAL].sha256, added.entry.sha256);
    world.no_network();
}

#[test]
fn a_level_with_enemies_of_its_own_asks_then_rebuilds_with_its_pack_from_the_store() {
    let world = World::new();
    let work = world.work();
    world.patch();
    let (zip, sha) = pack_level(&work, "Squad Song - Arena");
    let entry = mine::add(&world.env, &zip).unwrap().entry;
    assert!(packs::stored(&world.env.data, &sha).is_none(), "adding does not touch the pack store");
    let request = Request { slug: entry.id.clone(), ..Default::default() };

    let (result, progress) = world.install(&request);
    let error = result.unwrap_err();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("needs_pack_rebuild", packs::REBUILD_QUESTION));
    assert!(error.hint.contains("Sentinels by Tester"), "{}", error.hint);
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert!(!world.patcher_calls().iter().any(|call| call.contains("--packs")), "nothing was built");

    let allowed = Request { allow_rebuild: true, ..request.clone() };
    assert_eq!(mine::steps(&Request { serial: SERIAL.into(), ..allowed.clone() }).len(), 5);
    let (result, progress) = world.install(&allowed);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done"]);
    assert!(progress.iter().any(|p| p.step == 3 && p.state == "done" && p.detail == "Added: Sentinels."));
    let stored = packs::stored(&world.env.data, &sha).unwrap();
    assert!(stored.join("meshes/body.mesh").is_file());
    let calls = world.patcher_calls();
    assert!(calls.contains(&"packs validate".to_string()) && calls.contains(&"build --packs test.sentinels".to_string()), "{calls:?}");
    assert!(String::from_utf8_lossy(&fs::read(world.obb()).unwrap()).ends_with(&format!("PACK {sha}\n")));
    assert!(world.levels().join("zip/Gunkata-my_squad-song-arena.zip").is_file());
    let records = packs::load_records(&world.env.data, SERIAL);
    let record = &records.levels["gunkata-my_squad-song-arena"];
    assert_eq!((record.slug.as_str(), record.packs[0].sha256.as_str()), ("my_squad-song-arena", sha.as_str()));

    // The game has it now: sending again builds nothing.
    let before = world.patcher_calls().len();
    let (result, progress) = world.install(&Request { replace_existing: true, ..allowed.clone() });
    result.unwrap();
    assert_eq!(states(&progress)[2], "3:skipped");
    assert_eq!(world.patcher_calls().len(), before);
    world.no_network();
}

#[test]
fn removing_a_level_forgets_only_the_apps_copy() {
    let world = World::new();
    let work = world.work();
    let (zip, _) = pack_level(&work, "Gone Song - Arena");
    let original = sha256_file(&zip).unwrap();
    let pack_before = fs::read(work.join("Gone Song - Arena.packs/test.sentinels/pack.json")).unwrap();
    let entry = mine::add(&world.env, &zip).unwrap().entry;
    let stock = mine::add(&world.env, &Level::stock("Stay Song - Arena").write(&work.join("stay.zip"))).unwrap().entry;
    world.install(&Request { slug: stock.id.clone(), ..Default::default() }).0.unwrap();
    let on_headset = world.levels().join("zip/Gunkata-my_stay-song-arena.zip");
    let calls = world.calls();

    mine::remove(&world.env, &entry.id).unwrap();
    mine::remove(&world.env, &stock.id).unwrap();
    assert!(mine::list(&world.env).is_empty());
    assert!(!mine::dir(&world.env.data).join("levels").join(&entry.id).exists());
    assert_eq!(sha256_file(&zip).unwrap(), original, "the person's file is still there, unchanged");
    assert_eq!(fs::read(work.join("Gone Song - Arena.packs/test.sentinels/pack.json")).unwrap(), pack_before);
    assert!(on_headset.is_file(), "the copy on the headset stays");
    assert_eq!(world.calls(), calls, "the headset was not asked anything");
    assert_eq!(mine::remove(&world.env, &entry.id).unwrap_err().code, "not_found");
    assert_eq!(mine::remove(&world.env, "../escape").unwrap_err().code, "not_found");
    world.no_network();
}

// ---------------------------------------------------------------- the inbox

#[test]
fn the_inbox_takes_in_good_files_records_bad_ones_and_follows_no_links() {
    let world = World::new();
    let inbox = mine::inbox(&world.env.data);
    // Nothing there yet: the folder is made and nothing happens.
    let nothing = mine::import_inbox(&world.env);
    assert!(nothing.added.is_empty() && nothing.rejected.is_empty() && inbox.is_dir());

    // A good level, with its packs beside it as the hand-off tool copies them.
    let (_, sha) = pack_level(&inbox, "Inbox Song - Arena");
    // A bad one.
    fs::write(inbox.join("Broken.zip"), "not a zip").unwrap();
    // A copy still under way, and leftovers of one that never finished.
    fs::write(inbox.join("Later.zip.part"), "half").unwrap();
    let stale = inbox.join("Stale.zip.part");
    fs::write(&stale, "half").unwrap();
    let two_days_ago = std::time::SystemTime::now() - std::time::Duration::from_secs(2 * 24 * 3600);
    fs::File::options().write(true).open(&stale).unwrap().set_modified(two_days_ago).unwrap();
    fs::create_dir_all(inbox.join("Young.packs/x")).unwrap();
    // A link: neither followed nor its target touched.
    let outside = world.work().join("Outside Song.zip");
    Level::stock("Outside Song").write(&outside);
    let outside_sha = sha256_file(&outside).unwrap();
    #[cfg(unix)]
    std::os::unix::fs::symlink(&outside, inbox.join("Linked.zip")).unwrap();

    let imported = mine::import_inbox(&world.env);
    assert_eq!(imported.added.iter().map(|added| (added.entry.title.as_str(), added.outcome.as_str())).collect::<Vec<_>>(), [("Inbox Song - Arena", "added")]);
    let names: Vec<&str> = imported.rejected.iter().map(|item| item.name.as_str()).collect();
    #[cfg(unix)]
    assert_eq!(names, ["Broken.zip", "Linked.zip"]);
    #[cfg(not(unix))]
    assert_eq!(names, ["Broken.zip"]);
    let broken = &imported.rejected[0];
    assert_eq!(broken.code, "not_a_level");
    assert!(broken.message.contains("Your own file was not touched") && broken.when > 0, "{}", broken.message);
    assert!(!inbox.join("Inbox Song - Arena.zip").exists() && !inbox.join("Inbox Song - Arena.packs").exists(), "the inbox copies are gone");
    assert!(!inbox.join("Broken.zip").exists() && !inbox.join("Linked.zip").exists());
    assert!(inbox.join("Later.zip.part").exists() && inbox.join("Young.packs").exists(), "a copy under way is left alone");
    assert!(!stale.exists(), "a day-old leftover is removed");
    assert_eq!(sha256_file(&outside).unwrap(), outside_sha);
    assert!(mine::list(&world.env).iter().all(|entry| entry.title != "Outside Song"), "a link is never followed");
    let entry = mine::list(&world.env).into_iter().find(|entry| entry.title == "Inbox Song - Arena").unwrap();
    let kept = mine::dir(&world.env.data).join("levels").join(&entry.id);
    assert!(kept.join("level.zip").is_file() && kept.join("level.packs/test.sentinels/pack.json").is_file());
    assert!(packs::stored(&world.env.data, &sha).is_none(), "an import sends nothing anywhere and adds nothing to the store");

    // The refusals are kept until dismissed, newest first, and the window can dismiss one or all.
    let kept_rejected = mine::rejected(&world.env);
    assert_eq!(kept_rejected.len(), imported.rejected.len());
    mine::dismiss_rejected(&world.env, Some("Broken.zip"));
    assert!(mine::rejected(&world.env).iter().all(|item| item.name != "Broken.zip"));
    fs::write(inbox.join("Broken.zip"), "still not a zip").unwrap();
    mine::import_inbox(&world.env);
    assert_eq!(mine::rejected(&world.env)[0].name, "Broken.zip");
    mine::dismiss_rejected(&world.env, None);
    assert!(mine::rejected(&world.env).is_empty());

    // At most twenty refusals are remembered.
    for number in 0..25 {
        fs::write(inbox.join(format!("Bad {number:02}.zip")), "no").unwrap();
    }
    mine::import_inbox(&world.env);
    let remembered = mine::rejected(&world.env);
    assert_eq!(remembered.len(), mine::MAX_REJECTED);
    assert_eq!(remembered[0].name, "Bad 24.zip");

    // The same level dropped in again is "same"; a newer build is "updated".
    pack_level(&inbox, "Inbox Song - Arena");
    assert_eq!(mine::import_inbox(&world.env).added[0].outcome, "same");
    let (zip, _) = pack_level(&inbox, "Inbox Song - Arena");
    let pack = serde_json::from_slice::<serde_json::Value>(&levelzip::read(&fs::read(&zip).unwrap()).unwrap().iter()
        .find(|entry| entry.name == "gunkata.pw_meta").unwrap().content().unwrap()).unwrap()["requires"]["packs"].clone();
    Level { packs: Some(pack), description: "Built again.".into(), ..Level::gunkata("Inbox Song - Arena") }.write(&zip);
    let again = mine::import_inbox(&world.env);
    assert_eq!((again.added[0].outcome.as_str(), again.added[0].entry.revision), ("updated", 2));
    world.no_network();
}

// ---------------------------------------------------------------- Steam

#[test]
fn a_level_goes_to_pistol_whip_on_steam_through_the_same_checks() {
    let dir = tempfile::tempdir().unwrap();
    let pc = steam_fake::SteamWorld::new(&dir.path().join("pc"));
    let data = dir.path().join("data");
    fs::create_dir_all(&data).unwrap();
    let (address, connections) = tripwire();
    let mut env = Env { data, downloads: dir.path().join("Downloads"), settings: Settings::default(), remote: gunkata_core::remote::Remote::none() };
    env.settings.index_source = format!("{address}index.json");
    let work = dir.path().join("work");
    fs::create_dir_all(&work).unwrap();
    let stock = mine::add(&env, &Level::stock("Stock Song - Arena").write(&work.join("stock.zip"))).unwrap().entry;
    let kit = mine::add(&env, &Level::gunkata("Kit Song - Arena").write(&work.join("kit.zip"))).unwrap().entry;
    let install = |request: &Request| {
        let request = Request { target: "steam".into(), ..request.clone() };
        run(&mine::steps(&request), |job| mine::install_to(&env, Dest::Steam(&pc.system, &pc.kit), &request, job))
    };

    // A stock level needs nothing of Gunkata on the game; the first level says what the game will ask.
    let (result, progress) = install(&Request { slug: stock.id.clone(), ..Default::default() });
    let installed = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done"]);
    assert_eq!((installed.target.as_str(), installed.note.as_str()), ("steam", steam::MODIO_NOTE));
    let copied = pc.sideloads().join("zip/Gunkata-my_stock-song-arena.zip");
    assert_eq!(sha256_file(&copied).unwrap(), stock.sha256);
    assert_eq!(mine::list(&env).iter().find(|entry| entry.id == stock.id).unwrap().installs[steam::RECORD_KEY].sha256, stock.sha256);

    // A Gunkata level waits for Gunkata on the game, with the library's code.
    let (result, progress) = install(&Request { slug: kit.id.clone(), ..Default::default() });
    assert_eq!(result.unwrap_err().code, "needs_setup");
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    run(&steam::SETUP_STEPS, |job| steam::setup(&env, &pc.system, &pc.kit, job, &modkit::Extra::default())).0.unwrap();
    let installed = install(&Request { slug: kit.id.clone(), ..Default::default() }).0.unwrap();
    assert!(installed.note.is_empty(), "the note is said once");
    assert_eq!(sha256_file(&pc.sideloads().join("zip/Gunkata-my_kit-song-arena.zip")).unwrap(), kit.sha256);
    assert_eq!(install(&Request { slug: kit.id.clone(), ..Default::default() }).0.unwrap_err().code, "already_installed");
    install(&Request { slug: kit.id.clone(), replace_existing: true, ..Default::default() }).0.unwrap();
    std::thread::sleep(std::time::Duration::from_millis(50));
    assert_eq!(connections.load(Ordering::SeqCst), 0, "nothing may reach the network");
}

// ---------------------------------------------------------------- after the review

#[test]
fn a_library_level_whose_name_starts_with_my_is_never_taken_for_a_built_one() {
    let world = World::new();
    let work = world.work();
    // "My Heart Will Go On" from the library is Gunkata-my-heart-will-go-on; the built "Heart Will Go On" is not that.
    let library_copy = world.levels().join("zip/Gunkata-my-heart-will-go-on.zip");
    fs::create_dir_all(library_copy.parent().unwrap()).unwrap();
    fs::write(&library_copy, b"a library level").unwrap();
    let library_mix = world.levels().join("mix/Gunkata-my-heart-will-go-on");
    fs::create_dir_all(&library_mix).unwrap();
    fs::write(library_mix.join("level.pw"), Level::stock("My Heart Will Go On").level_pw().to_string()).unwrap();
    let built = mine::add(&world.env, &Level::stock("Heart Will Go On").write(&work.join("heart.zip"))).unwrap().entry;
    assert_eq!(built.remote_zip, "Gunkata-my_heart-will-go-on.zip");
    let request = Request { slug: built.id.clone(), replace_existing: true, ..Default::default() };
    let (result, progress) = world.install(&request);
    result.unwrap();
    assert!(!progress.iter().any(|p| p.detail.contains("old copy was removed")), "nothing was taken for an old copy");
    assert_eq!(fs::read(&library_copy).unwrap(), b"a library level");
    assert!(library_mix.join("level.pw").is_file());
    assert!(world.levels().join("zip/Gunkata-my_heart-will-go-on.zip").is_file());
    world.no_network();
}

#[cfg(unix)]
#[test]
fn an_inbox_that_is_a_link_is_neither_read_nor_emptied() {
    let world = World::new();
    let elsewhere = world.work().join("elsewhere");
    fs::create_dir_all(&elsewhere).unwrap();
    let (zip, _) = pack_level(&elsewhere, "Far Song - Arena");
    fs::create_dir_all(mine::dir(&world.env.data)).unwrap();
    std::os::unix::fs::symlink(&elsewhere, mine::inbox(&world.env.data)).unwrap();
    let imported = mine::import_inbox(&world.env);
    assert!(imported.added.is_empty());
    assert_eq!(imported.rejected.len(), 1);
    assert!(imported.rejected[0].code == "unsafe_inbox" && imported.rejected[0].message.starts_with("The hand-off folder is a link"));
    assert!(zip.is_file() && elsewhere.join("Far Song - Arena.packs/test.sentinels/pack.json").is_file(), "nothing was removed");
    assert!(mine::list(&world.env).is_empty());
    // Asked again, still one record.
    mine::import_inbox(&world.env);
    assert_eq!(mine::rejected(&world.env).len(), 1);
    // mark_ready writes nothing through a link either.
    mine::mark_ready(&world.env.data, "9.9.9");
    assert!(!elsewhere.join("app-version").exists());
}

#[test]
fn an_entry_that_unpacks_to_more_than_it_says_is_refused() {
    let world = World::new();
    let big = vec![0u8; 1 << 20];
    let mut liar = ZipEntry::new("level.pw", &big, 8);
    liar.uncompressed_size = 10;
    assert!(liar.content().unwrap_err().message.contains("larger than it says"));
    let honest = ZipEntry::new("x", &big, 8);
    assert_eq!(honest.content().unwrap().len(), 1 << 20);
    let mut entries = Level::stock("Liar Song").entries().into_iter().filter(|entry| entry.name != "level.pw").collect::<Vec<_>>();
    entries.push(liar);
    let path = world.work().join("liar.zip");
    fs::write(&path, levelzip::write(&entries)).unwrap();
    assert_eq!(code(mine::inspect(&world.env, &path)), "not_a_level");
}

#[test]
fn a_built_levels_pack_comes_back_from_its_kept_copy_without_the_network() {
    let world = World::new();
    world.patch();
    let (zip, sha) = pack_level(&world.work(), "Kept Song - Arena");
    let entry = mine::add(&world.env, &zip).unwrap().entry;
    // Installed when the game already holds the pack (no rebuild planned): the pack still goes into the store.
    world.install(&Request { slug: entry.id.clone(), allow_rebuild: true, ..Default::default() }).0.unwrap();
    assert!(packs::stored(&world.env.data, &sha).is_some());
    fs::remove_dir_all(packs::store_dir(&world.env.data).join(&sha)).unwrap();
    world.install(&Request { slug: entry.id.clone(), replace_existing: true, ..Default::default() }).0.unwrap();
    assert!(packs::stored(&world.env.data, &sha).is_some(), "an install without a rebuild stores the pack too");

    // Gone from the store again; the library address leads nowhere (the tripwire). The kept copy brings it back.
    fs::remove_dir_all(packs::store_dir(&world.env.data).join(&sha)).unwrap();
    let pack = packs::needed(&entry.packs)[0].clone();
    let folder = packs::obtain(&world.env, &pack).unwrap();
    assert_eq!(folder, packs::store_dir(&world.env.data).join(&sha));
    fs::remove_dir_all(&folder).unwrap();
    let records = packs::load_records(&world.env.data, SERIAL);
    let extra = packs::wanted(&world.env, &records, &[], "", &[], false).unwrap();
    assert_eq!(extra.refs.iter().map(|pack| pack.sha256.as_str()).collect::<Vec<_>>(), [sha.as_str()]);
    world.no_network();
}

#[test]
fn a_replace_cut_off_is_put_right_and_leftovers_go() {
    let world = World::new();
    let entry = mine::add(&world.env, &Level::stock("Crash Song").write(&world.work().join("crash.zip"))).unwrap().entry;
    let levels = mine::dir(&world.env.data).join("levels");
    fs::rename(levels.join(&entry.id), levels.join(format!("{}.old", entry.id))).unwrap();
    fs::create_dir_all(levels.join("other.part")).unwrap();
    fs::create_dir_all(levels.join("ghost.old")).unwrap();
    let listed = mine::list(&world.env);
    assert!(Path::new(&listed[0].zip_path).is_file(), "the old copy is back in its place");
    assert!(!levels.join(format!("{}.old", entry.id)).exists() && !levels.join("other.part").exists());
    assert!(levels.join("ghost").exists(), "an .old with no level is put back too; the index decides what is listed");
    assert_eq!(listed.len(), 1);
}

#[test]
fn the_app_says_which_version_made_the_folder() {
    let world = World::new();
    mine::mark_ready(&world.env.data, "0.4.3");
    assert_eq!(fs::read_to_string(mine::dir(&world.env.data).join(mine::VERSION_FILE)).unwrap(), "0.4.3");
    assert!(mine::inbox(&world.env.data).is_dir());
}

#[test]
fn a_refused_file_is_remembered_once() {
    let world = World::new();
    let inbox = mine::inbox(&world.env.data);
    fs::create_dir_all(&inbox).unwrap();
    for _ in 0..3 {
        fs::write(inbox.join("Again.zip"), "no").unwrap();
        mine::import_inbox(&world.env);
    }
    fs::create_dir_all(inbox.join("Folder.zip/inner")).unwrap();
    mine::import_inbox(&world.env);
    let names: Vec<String> = mine::rejected(&world.env).into_iter().map(|item| item.name).collect();
    assert_eq!(names, ["Folder.zip", "Again.zip"]);
    assert!(!inbox.join("Folder.zip").exists(), "a folder called .zip in the real inbox is reported once and removed");
}

// ---------------------------------------------------------------- the previous build

#[test]
fn an_update_keeps_the_previous_build_and_it_can_be_put_back_and_back_again() {
    let world = World::new();
    let work = world.work();
    let (zip, sha) = pack_level(&work, "Twice Song - Arena");
    let first = mine::add(&world.env, &zip).unwrap().entry;
    assert!(!first.has_previous && first.previous_sha256.is_empty() && first.updated_from == "button");
    world.patch();
    world.install(&Request { slug: first.id.clone(), allow_rebuild: true, ..Default::default() }).0.unwrap();

    // A second build arrives through the inbox.
    let inbox = mine::inbox(&world.env.data);
    let pack = serde_json::from_slice::<serde_json::Value>(&levelzip::read(&fs::read(&zip).unwrap()).unwrap().iter()
        .find(|entry| entry.name == "gunkata.pw_meta").unwrap().content().unwrap()).unwrap()["requires"]["packs"].clone();
    let (second_zip, _) = pack_level(&inbox, "Twice Song - Arena");
    Level { packs: Some(pack.clone()), description: "Second build.".into(), ..Level::gunkata("Twice Song - Arena") }.write(&second_zip);
    let second_sha = sha256_file(&second_zip).unwrap();
    let imported = mine::import_inbox(&world.env);
    let second = &imported.added[0].entry;
    assert_eq!((imported.added[0].outcome.as_str(), second.updated_from.as_str(), second.revision), ("updated", "inbox", 2));
    assert!(second.has_previous && second.previous_sha256 == first.sha256 && second.previous_updated == first.updated);
    assert_eq!(second.sha256, second_sha);
    let levels = mine::dir(&world.env.data).join("levels");
    let previous = levels.join(format!("{}.prev", first.id));
    assert_eq!(sha256_file(&previous.join("level.zip")).unwrap(), first.sha256);
    assert!(previous.join("cover.png").is_file() && previous.join("level.packs/test.sentinels/pack.json").is_file());
    assert_eq!(second.installs[SERIAL].sha256, first.sha256, "the headset has the first build: a newer one is ready");

    // An invalid replacement changes nothing, current or previous.
    fs::write(work.join("Twice Song - Arena.zip"), b"broken").unwrap();
    assert!(mine::add(&world.env, &work.join("Twice Song - Arena.zip")).is_err());
    assert_eq!(sha256_file(&levels.join(&first.id).join("level.zip")).unwrap(), second_sha);
    assert_eq!(sha256_file(&previous.join("level.zip")).unwrap(), first.sha256);

    // Put back: the first build, byte for byte, with its packs and cover; the second is now the previous.
    let restored = mine::restore_previous(&world.env, &first.id).unwrap();
    assert_eq!((restored.sha256.as_str(), restored.revision), (first.sha256.as_str(), 3));
    assert_eq!((restored.previous_sha256.as_str(), restored.description.as_str()), (second_sha.as_str(), "A test."));
    assert_eq!(sha256_file(Path::new(&restored.zip_path)).unwrap(), first.sha256);
    assert!(levels.join(&first.id).join("level.packs/test.sentinels/pack.json").is_file());
    assert_eq!(mine::cover(&world.env, &first.id).unwrap(), PNG);
    assert_eq!(restored.packs, first.packs);
    assert_eq!(restored.source_name, first.source_name);
    assert_eq!(restored.installs[SERIAL].sha256, first.sha256, "the headset has the restored build: it is current");
    assert_eq!(packs::needed(&restored.packs)[0].sha256, sha);
    // And back again.
    let again = mine::restore_previous(&world.env, &first.id).unwrap();
    assert_eq!((again.sha256.as_str(), again.previous_sha256.as_str()), (second_sha.as_str(), first.sha256.as_str()));
    assert_ne!(mine::list(&world.env)[0].installs[SERIAL].sha256, again.sha256, "a newer build is ready again");

    // A previous build that no longer passes is not put back, and nothing moves.
    fs::write(previous.join("level.zip"), b"damaged").unwrap();
    assert_eq!(mine::restore_previous(&world.env, &first.id).unwrap_err().code, "damaged_level");
    assert_eq!(sha256_file(&levels.join(&first.id).join("level.zip")).unwrap(), second_sha);

    // Removing clears both.
    mine::remove(&world.env, &first.id).unwrap();
    assert!(!levels.join(&first.id).exists() && !previous.exists());
    assert_eq!(mine::restore_previous(&world.env, &first.id).unwrap_err().code, "not_found");
    world.no_network();
}

#[test]
fn a_restore_cut_off_between_its_renames_is_put_right() {
    let world = World::new();
    let work = world.work();
    let level = Level::stock("Cut Song");
    let first = mine::add(&world.env, &level.write(&work.join("a.zip"))).unwrap().entry;
    let second = mine::add(&world.env, &Level { description: "two".into(), ..level }.write(&work.join("b.zip"))).unwrap().entry;
    let levels = mine::dir(&world.env.data).join("levels");
    // The current build moved aside, the previous not yet in its place.
    fs::rename(levels.join(&first.id), levels.join(format!("{}.swap", first.id))).unwrap();
    let listed = mine::list(&world.env);
    assert_eq!(sha256_file(Path::new(&listed[0].zip_path)).unwrap(), second.sha256);
    assert!(listed[0].has_previous && !levels.join(format!("{}.swap", first.id)).exists());
}

// ---------------------------------------------------------------- packs on Steam, and packs switched off

#[test]
fn a_level_with_its_own_enemies_goes_to_steam_after_asking() {
    let world = World::new();
    let pc = steam_fake::SteamWorld::new(&world.dir.path().join("pc"));
    run(&steam::SETUP_STEPS, |job| steam::setup(&world.env, &pc.system, &pc.kit, job, &modkit::Extra::default())).0.unwrap();
    let (zip, sha) = pack_level(&world.work(), "Steam Squad - Arena");
    let entry = mine::add(&world.env, &zip).unwrap().entry;
    let install = |request: &Request| {
        let request = Request { target: "steam".into(), slug: entry.id.clone(), ..request.clone() };
        run(&mine::steps(&request), |job| mine::install_to(&world.env, Dest::Steam(&pc.system, &pc.kit), &request, job))
    };
    let (result, progress) = install(&Request::default());
    let error = result.unwrap_err();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("needs_pack_rebuild", steam::REBUILD_QUESTION));
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert_eq!(pc.kit.calls(), ["patch "], "nothing was set up again");
    assert!(!pc.sideloads().join("zip/Gunkata-my_steam-squad-arena.zip").exists());

    let (result, progress) = install(&Request { allow_rebuild: true, ..Default::default() });
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done"]);
    assert_eq!(pc.kit.calls().last().unwrap(), "patch test.sentinels");
    assert!(packs::stored(&world.env.data, &sha).is_some());
    assert_eq!(sha256_file(&pc.sideloads().join("zip/Gunkata-my_steam-squad-arena.zip")).unwrap(), entry.sha256);
    let records = packs::load_records(&world.env.data, steam::RECORD_KEY);
    assert_eq!(records.levels["gunkata-my_steam-squad-arena"].packs[0].sha256, sha);
    assert_eq!(mine::list(&world.env)[0].installs[steam::RECORD_KEY].sha256, entry.sha256);
    world.no_network();
}

#[test]
fn with_packs_switched_off_a_level_with_its_own_enemies_is_not_installed_anywhere() {
    let mut world = World::new();
    world.env.remote.features.insert("packs".into(), false);
    let pc = steam_fake::SteamWorld::new(&world.dir.path().join("pc"));
    let (zip, _) = pack_level(&world.work(), "Off Squad - Arena");
    let squad = mine::add(&world.env, &zip).unwrap().entry;
    let stock = mine::add(&world.env, &Level::stock("Plain Song").write(&world.work().join("plain.zip"))).unwrap().entry;

    let (result, progress) = world.install(&Request { slug: squad.id.clone(), allow_rebuild: true, ..Default::default() });
    assert_eq!(result.unwrap_err().code, "packs_off");
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert!(!world.calls().contains(" push "), "nothing was pushed");
    let steam_install = |id: &str| {
        let request = Request { target: "steam".into(), slug: id.into(), allow_rebuild: true, ..Default::default() };
        run(&mine::steps(&request), |job| mine::install_to(&world.env, Dest::Steam(&pc.system, &pc.kit), &request, job)).0
    };
    assert_eq!(steam_install(&squad.id).unwrap_err().code, "packs_off");
    assert!(!pc.sideloads().join("zip").exists() || fs::read_dir(pc.sideloads().join("zip")).unwrap().next().is_none(), "nothing was copied");

    // A level without enemies of its own is installed as ever.
    world.install(&Request { slug: stock.id.clone(), ..Default::default() }).0.unwrap();
    steam_install(&stock.id).unwrap();
    assert!(pc.sideloads().join("zip/Gunkata-my_plain-song.zip").is_file());
    world.no_network();
}

#[test]
fn different_titles_with_the_same_slug_are_two_levels_and_the_same_title_is_one() {
    let world = World::new();
    let work = world.work();
    let first = mine::add(&world.env, &Level::stock("Song - World").write(&work.join("a.zip"))).unwrap();
    let second = mine::add(&world.env, &Level::stock("Song: World!").write(&work.join("b.zip"))).unwrap();
    assert_eq!((first.outcome.as_str(), second.outcome.as_str()), ("added", "added"));
    assert_eq!(first.entry.id, "song-world");
    assert!(second.entry.id.starts_with("song-world-") && second.entry.id.len() == "song-world-".len() + 6, "{}", second.entry.id);
    assert!(mine::id_ok(&second.entry.id));
    // The same title, spaced or cased differently, is the same level.
    let again = mine::add(&world.env, &Level { description: "new".into(), ..Level::stock("  song: world! ") }.write(&work.join("c.zip"))).unwrap();
    assert_eq!((again.outcome.as_str(), again.entry.id.as_str()), ("updated", second.entry.id.as_str()));
    assert_eq!(mine::list(&world.env).len(), 2);
    let untitled = mine::add(&world.env, &Level::stock("!!!").write(&work.join("d.zip"))).unwrap().entry;
    assert!(untitled.id.starts_with("level-"), "{}", untitled.id);
}

#[test]
fn a_restore_whose_index_was_not_saved_is_put_back_to_what_the_index_names() {
    let world = World::new();
    let work = world.work();
    let level = Level::stock("Undone Song");
    let first = mine::add(&world.env, &level.write(&work.join("a.zip"))).unwrap().entry;
    let index_before = fs::read(mine::dir(&world.env.data).join("index.json")).unwrap();
    let second = mine::add(&world.env, &Level { description: "a longer second build".into(), ..level }.write(&work.join("b.zip"))).unwrap().entry;
    let index_after = fs::read(mine::dir(&world.env.data).join("index.json")).unwrap();
    mine::restore_previous(&world.env, &first.id).unwrap();
    // The renames happened, the index did not: it still names the second build.
    fs::write(mine::dir(&world.env.data).join("index.json"), &index_after).unwrap();
    let listed = mine::list(&world.env);
    assert_eq!(sha256_file(Path::new(&listed[0].zip_path)).unwrap(), second.sha256, "the folder holds what the index names");
    assert_eq!(listed[0].previous_sha256, first.sha256);
    let _ = index_before;
}

#[test]
fn a_planted_part_file_link_is_never_written_through() {
    let dir = tempfile::tempdir().unwrap();
    let victim = dir.path().join("victim.txt");
    fs::write(&victim, b"precious").unwrap();
    #[cfg(unix)]
    std::os::unix::fs::symlink(&victim, dir.path().join("settings.part")).unwrap();
    gunkata_core::settings::write_atomic(&dir.path().join("settings.json"), b"{}").unwrap();
    assert_eq!(fs::read(&victim).unwrap(), b"precious");
    assert_eq!(fs::read(dir.path().join("settings.json")).unwrap(), b"{}");
    assert!(fs::symlink_metadata(dir.path().join("settings.part")).is_err());
}
