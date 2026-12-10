//! Hostile tests of "My levels" (src/mine.rs): planted links, pipes, overlapping ZIP entries, cut-off replaces and
//! colliding ids. Each test passes when the code is safe and fails, saying what was lost or reached, when it is not.
//! Nothing here reaches the network or a device: the library address is empty and the helper does not exist.
//! Every level is made in the test (a short synthetic tone, never a song).

use gunkata_core::audio::levelzip::{self, Entry as ZipEntry};
use gunkata_core::audio::vorbis;
use gunkata_core::hashing::{sha256_bytes, sha256_file};
use gunkata_core::settings::Settings;
use gunkata_core::{mine, packs, Env};
use std::fs;
use std::path::{Path, PathBuf};
#[cfg(unix)]
use std::time::Duration;

// ---------------------------------------------------------------- a world without devices or network

struct World {
    dir: tempfile::TempDir,
    env: Env,
}

impl World {
    fn new() -> World {
        let dir = tempfile::tempdir().unwrap();
        let data = dir.path().join("data");
        fs::create_dir_all(&data).unwrap();
        // No library (parse_source("") refuses at once) and no helper (validate refuses at once).
        let settings = Settings { modkit_helper: dir.path().join("no-helper").to_string_lossy().to_string(), index_source: String::new(),
                                  ..Settings::default() };
        let env = Env { downloads: dir.path().join("Downloads"), data, settings, remote: gunkata_core::remote::Remote::none() };
        World { dir, env }
    }

    fn work(&self) -> PathBuf {
        let folder = self.dir.path().join("work");
        fs::create_dir_all(&folder).unwrap();
        folder
    }

    /// A folder outside `<data>`: nothing the app does may change it.
    fn outside(&self) -> PathBuf {
        let folder = self.dir.path().join("outside");
        fs::create_dir_all(&folder).unwrap();
        folder
    }

    fn root(&self) -> PathBuf {
        mine::dir(&self.env.data)
    }

    fn levels(&self) -> PathBuf {
        self.root().join("levels")
    }
}

// ---------------------------------------------------------------- synthetic levels (as in tests/mine.rs)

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
    packs: Option<serde_json::Value>,
    description: String,
}

impl Level {
    fn stock(title: &str) -> Level {
        Level { title: title.into(), packs: None, description: "A test.".into() }
    }

    fn level_pw(&self) -> serde_json::Value {
        serde_json::json!({"version": "0.4", "sceneDisplayName": self.title, "songDisplayName": self.title, "songLength": "0.5", "songLocation": "song.ogg",
            "description": self.description, "mapper": "Tester", "songArtist": "Nobody", "tempo": "120", "previewTime": 7, "art": "cover.png",
            "maps": ["Map"], "sharedLevelArt": "Map_SharedArt.pw_art", "sequenceDictionary": "Map_sequenceDictionary.pw_seq",
            "obstacleSet": if self.packs.is_some() { "Hidden" } else { "Rocks" },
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

fn pack_level(folder: &Path, title: &str) -> PathBuf {
    let zip = folder.join(format!("{title}.zip"));
    let pack = make_pack(&folder.join(format!("{title}.packs")).join("test.sentinels"), "test.sentinels", "Sentinels");
    Level { packs: Some(serde_json::json!([pack])), ..Level::stock(title) }.write(&zip);
    zip
}

/// Every `level.zip` under `levels/` (one level deep), by hash.
fn kept_hashes(levels: &Path) -> Vec<String> {
    let Ok(listing) = fs::read_dir(levels) else { return Vec::new() };
    listing.filter_map(|entry| entry.ok()).filter_map(|entry| sha256_file(&entry.path().join("level.zip")).ok()).collect()
}

// ---------------------------------------------------------------- pipes, with a way out for a stuck reader

#[cfg(unix)]
fn mkfifo(path: &Path) {
    let status = std::process::Command::new("mkfifo").arg(path).status().expect("mkfifo runs");
    assert!(status.success(), "mkfifo {}", path.display());
}

/// Open the pipe for writing without waiting and close it again: a reader stuck in open() gets end-of-file.
#[cfg(unix)]
fn unblock_fifo(path: &Path) {
    use std::os::unix::fs::OpenOptionsExt;
    #[cfg(target_os = "linux")]
    const O_NONBLOCK: i32 = 0o4000;
    #[cfg(not(target_os = "linux"))]
    const O_NONBLOCK: i32 = 0x0004;
    if let Ok(file) = fs::OpenOptions::new().write(true).custom_flags(O_NONBLOCK).open(path) {
        drop(file);
    }
}

/// Run `work` on its own thread. None when it did not finish in time; the pipe is then unblocked so that no thread is
/// left stuck (holding a lock other tests in this binary need).
#[cfg(unix)]
fn within<T: Send + 'static>(seconds: u64, fifo: &Path, work: impl FnOnce() -> T + Send + 'static) -> Option<T> {
    let (sender, receiver) = std::sync::mpsc::channel();
    std::thread::spawn(move || {
        let _ = sender.send(work());
    });
    match receiver.recv_timeout(Duration::from_secs(seconds)) {
        Ok(value) => Some(value),
        Err(_) => {
            for _ in 0..100 {
                unblock_fifo(fifo);
                if receiver.recv_timeout(Duration::from_millis(100)).is_ok() {
                    break;
                }
            }
            None
        }
    }
}

// ---------------------------------------------------------------- 1. links

/// `<data>/my-levels/levels` replaced by a link to another folder: "Remove" must not delete in that folder.
#[cfg(unix)]
#[test]
fn remove_does_not_delete_through_a_linked_levels_folder() {
    let world = World::new();
    let outside = world.outside();
    fs::create_dir_all(outside.join("victim")).unwrap();
    fs::write(outside.join("victim/precious.txt"), b"the person's own file").unwrap();
    fs::create_dir_all(world.root()).unwrap();
    std::os::unix::fs::symlink(&outside, world.levels()).unwrap();
    fs::write(world.root().join("index.json"), serde_json::json!({"format": 1, "levels": [{"id": "victim", "title": "Victim"}]}).to_string()).unwrap();

    let _ = mine::remove(&world.env, "victim");
    assert!(outside.join("victim/precious.txt").is_file(),
            "mine::remove followed the linked levels/ folder and deleted {}/victim outside <data>/my-levels", outside.display());
}

/// `<data>/my-levels` replaced by a link: "Add a level I built" must not write into the folder it points at.
#[cfg(unix)]
#[test]
fn add_does_not_write_through_a_linked_my_levels_folder() {
    let world = World::new();
    let outside = world.outside().join("ml");
    fs::create_dir_all(&outside).unwrap();
    std::os::unix::fs::symlink(&outside, world.root()).unwrap();
    let zip = Level::stock("Linked Root").write(&world.work().join("a.zip"));

    let _ = mine::add(&world.env, &zip);
    let written: Vec<String> = fs::read_dir(&outside).unwrap().filter_map(|entry| entry.ok()).map(|entry| entry.file_name().to_string_lossy().to_string()).collect();
    assert!(written.is_empty(), "mine::add wrote {written:?} into {} through the linked my-levels folder", outside.display());
}

/// A link planted at `my-levels/index.part`: write_atomic writes the index through it, overwriting the file it points at.
#[cfg(unix)]
#[test]
fn saving_the_index_does_not_write_through_a_planted_part_file() {
    let world = World::new();
    let work = world.work();
    mine::add(&world.env, &Level::stock("First Song").write(&work.join("first.zip"))).unwrap();
    let victim = world.outside().join("victim.txt");
    fs::write(&victim, b"precious").unwrap();
    std::os::unix::fs::symlink(&victim, world.root().join("index.part")).unwrap();

    let _ = mine::add(&world.env, &Level::stock("Second Song").write(&work.join("second.zip")));
    assert_eq!(fs::read(&victim).unwrap(), b"precious",
               "save_index (settings::write_atomic) wrote the index through the link my-levels/index.part into {}", victim.display());
}

/// A `.swap` link planted in levels/: recover() must not move a link into a level's place.
#[cfg(unix)]
#[test]
fn recover_does_not_put_a_planted_swap_link_in_a_levels_place() {
    let world = World::new();
    let elsewhere = world.outside().join("elsewhere");
    fs::create_dir_all(&elsewhere).unwrap();
    fs::write(elsewhere.join("cover.png"), PNG).unwrap();
    fs::create_dir_all(world.levels()).unwrap();
    std::os::unix::fs::symlink(&elsewhere, world.levels().join("foo.swap")).unwrap();

    mine::list(&world.env);
    let placed = fs::symlink_metadata(world.levels().join("foo")).map(|meta| meta.file_type().is_symlink()).unwrap_or(false);
    assert!(!placed, "recover() renamed the link levels/foo.swap to levels/foo: cover, install and kept_pack now read {} through it",
            elsewhere.display());
}

/// A `.prev` that is a link is never restored from, and nothing outside changes.
#[cfg(unix)]
#[test]
fn a_linked_previous_build_is_not_restored_and_remove_takes_only_the_link() {
    let world = World::new();
    let work = world.work();
    let level = Level::stock("Prev Link");
    let first = mine::add(&world.env, &level.write(&work.join("a.zip"))).unwrap().entry;
    let second = mine::add(&world.env, &Level { description: "two".into(), ..level }.write(&work.join("b.zip"))).unwrap().entry;
    let previous = world.levels().join(format!("{}.prev", first.id));
    let real = world.outside().join("prev-real");
    fs::rename(&previous, &real).unwrap();
    std::os::unix::fs::symlink(&real, &previous).unwrap();

    assert_eq!(mine::restore_previous(&world.env, &first.id).unwrap_err().code, "damaged_level");
    assert_eq!(sha256_file(&world.levels().join(&first.id).join("level.zip")).unwrap(), second.sha256, "the current build stays");
    mine::remove(&world.env, &first.id).unwrap();
    assert_eq!(sha256_file(&real.join("level.zip")).unwrap(), first.sha256, "remove deleted what the .prev link pointed at");
}

// ---------------------------------------------------------------- 2. bombs and pipes

/// A ZIP whose central directory names the same stored bytes many times: read() must refuse it, not copy them each time.
/// (With a 256 MB file and 65535 directory records the copies come to terabytes: the app aborts on every import.)
#[test]
fn zip_entries_that_overlap_are_refused_before_they_are_copied() {
    const SIZE: usize = 256 * 1024;
    const COPIES: usize = 400;
    let blob = vec![7u8; SIZE];
    let crc = levelzip::crc32(&blob);
    let mut bytes = Vec::new();
    // One local entry at offset 0.
    bytes.extend(0x0403_4b50u32.to_le_bytes());
    for value in [20u16, 0, 0, 0, 0] {
        bytes.extend(value.to_le_bytes());
    }
    bytes.extend(crc.to_le_bytes());
    bytes.extend((SIZE as u32).to_le_bytes());
    bytes.extend((SIZE as u32).to_le_bytes());
    bytes.extend(4u16.to_le_bytes());
    bytes.extend(0u16.to_le_bytes());
    bytes.extend(b"blob");
    bytes.extend(&blob);
    // COPIES directory records, every one pointing at it under its own name.
    let start = bytes.len() as u32;
    for number in 0..COPIES {
        let name = format!("e{number:04}");
        bytes.extend(0x0201_4b50u32.to_le_bytes());
        for value in [20u16, 20, 0, 0, 0, 0] {
            bytes.extend(value.to_le_bytes());
        }
        bytes.extend(crc.to_le_bytes());
        bytes.extend((SIZE as u32).to_le_bytes());
        bytes.extend((SIZE as u32).to_le_bytes());
        bytes.extend((name.len() as u16).to_le_bytes());
        for value in [0u16, 0, 0, 0] {
            bytes.extend(value.to_le_bytes());
        }
        bytes.extend(0u32.to_le_bytes()); // external attributes
        bytes.extend(0u32.to_le_bytes()); // local header offset: the same for all
        bytes.extend(name.as_bytes());
    }
    let size = bytes.len() as u32 - start;
    bytes.extend(0x0605_4b50u32.to_le_bytes());
    bytes.extend([0u8; 4]);
    bytes.extend((COPIES as u16).to_le_bytes());
    bytes.extend((COPIES as u16).to_le_bytes());
    bytes.extend(size.to_le_bytes());
    bytes.extend(start.to_le_bytes());
    bytes.extend(0u16.to_le_bytes());

    let result = levelzip::read(&bytes);
    assert!(result.is_err(), "levelzip::read accepted {COPIES} directory records sharing one {SIZE}-byte entry and copied {} MB from a {} KB file",
            (COPIES * SIZE) >> 20, bytes.len() >> 10);
}

/// index.json that is a pipe: reading the list must not wait for ever (the window asks on every focus).
#[cfg(unix)]
#[test]
fn an_index_that_is_a_pipe_does_not_hang_the_list() {
    let world = World::new();
    fs::create_dir_all(world.root()).unwrap();
    let index = world.root().join("index.json");
    mkfifo(&index);
    let env = world.env.clone();
    let finished = within(3, &index, move || mine::list(&env).len());
    assert!(finished.is_some(), "mine::list blocked opening my-levels/index.json, a pipe (load_index reads it unbounded and follows anything)");
}

/// rejected.json that is a pipe: an import (run under the lock) must not wait for ever.
#[cfg(unix)]
#[test]
fn a_rejected_list_that_is_a_pipe_does_not_hang_an_import() {
    let world = World::new();
    let inbox = mine::inbox(&world.env.data);
    fs::create_dir_all(&inbox).unwrap();
    fs::write(inbox.join("Broken.zip"), b"not a zip").unwrap();
    let rejected = world.root().join("rejected.json");
    mkfifo(&rejected);
    let env = world.env.clone();
    let finished = within(3, &rejected, move || mine::import_inbox(&env).rejected.len());
    assert!(finished.is_some(), "mine::import_inbox blocked on my-levels/rejected.json, a pipe, while holding the list lock");
}

/// A pipe in the inbox named like a level is refused and removed without being opened.
#[cfg(unix)]
#[test]
fn a_pipe_in_the_inbox_is_refused_without_waiting() {
    let world = World::new();
    let inbox = mine::inbox(&world.env.data);
    fs::create_dir_all(&inbox).unwrap();
    let pipe = inbox.join("Pipe.zip");
    mkfifo(&pipe);
    let env = world.env.clone();
    let imported = within(3, &pipe, move || mine::import_inbox(&env)).expect("an import blocked on a pipe in the inbox");
    assert_eq!(imported.rejected.iter().map(|item| item.name.as_str()).collect::<Vec<_>>(), ["Pipe.zip"]);
    assert!(fs::symlink_metadata(&pipe).is_err(), "the pipe was removed from the inbox");
    // The button, given a pipe, refuses it too.
    let button = world.work().join("button.zip");
    mkfifo(&button);
    let env = world.env.clone();
    let path = button.clone();
    let code = within(3, &button, move || mine::add(&env, &path).err().map(|error| error.code)).expect("the button blocked on a pipe");
    assert!(code.is_some(), "a pipe was taken as a level");
}

/// A pack file in a kept level replaced by a pipe: getting the pack back (packs::obtain, run by Install and "Patch my
/// game") must not wait for ever.
#[cfg(unix)]
#[test]
fn a_pipe_in_a_kept_pack_does_not_hang_obtain() {
    let world = World::new();
    let zip = pack_level(&world.work(), "Pipe Pack");
    let entry = mine::add(&world.env, &zip).unwrap().entry;
    let mesh = world.levels().join(&entry.id).join("level.packs/test.sentinels/meshes/body.mesh");
    fs::remove_file(&mesh).unwrap();
    mkfifo(&mesh);
    let pack = packs::needed(&entry.packs)[0].clone();
    let env = world.env.clone();
    let finished = within(3, &mesh, move || packs::obtain(&env, &pack).is_ok());
    assert!(finished.is_some(), "packs::obtain blocked: library::read (Source::Folder) opened a pipe planted in levels/<id>/level.packs");
    assert_eq!(finished, Some(false), "a pack with a pipe in it was put in the store");
}

// ---------------------------------------------------------------- 3. names

#[test]
fn ids_from_the_window_never_reach_outside_the_levels_folder() {
    let world = World::new();
    let work = world.work();
    let entry = mine::add(&world.env, &Level::stock("Named Song").write(&work.join("named.zip"))).unwrap().entry;
    fs::create_dir_all(world.root().join("x")).unwrap();
    for bad in ["", ".", "..", "../x", "../../x", "x.prev", "named-song.prev", "named-song/level.packs", "named-song/../named-song", "con", "Named-Song", "a\\b"] {
        assert_eq!(mine::remove(&world.env, bad).map_err(|error| error.code).unwrap_err(), "not_found", "remove {bad:?}");
        assert_eq!(mine::cover(&world.env, bad).map_err(|error| error.code).unwrap_err(), "not_found", "cover {bad:?}");
        assert_eq!(mine::restore_previous(&world.env, bad).map_err(|error| error.code).unwrap_err(), "not_found", "restore {bad:?}");
    }
    mine::dismiss_rejected(&world.env, Some("../../index.json"));
    assert!(world.root().join("x").is_dir() && world.root().join("index.json").is_file());
    assert_eq!(sha256_file(&world.levels().join(&entry.id).join("level.zip")).unwrap(), entry.sha256);
}

/// Two different levels whose titles have no Latin letters both come to the id "level": the second must not
/// silently replace the first.
#[test]
fn two_levels_with_non_latin_titles_are_both_kept() {
    let world = World::new();
    let work = world.work();
    let japanese = mine::add(&world.env, &Level::stock("日本の歌").write(&work.join("ja.zip"))).unwrap();
    let russian = mine::add(&world.env, &Level::stock("Песня").write(&work.join("ru.zip"))).unwrap();
    let listed = mine::list(&world.env);
    assert_eq!(listed.len(), 2, "\"Песня\" replaced \"日本の歌\" (outcome {:?}, both have the id {:?} and {:?}): a different level became an update",
               russian.outcome, japanese.entry.id, russian.entry.id);
}

// ---------------------------------------------------------------- 4. a replace cut off

/// A replace cut off after the new build was put in place and before the old one became `.prev` (and before the
/// index was saved): the build the index still lists must not be deleted by the next recover().
#[test]
fn a_replace_cut_off_after_the_new_build_is_in_place_loses_no_build() {
    let world = World::new();
    let work = world.work();
    let level = Level::stock("Cut Replace");
    let first = mine::add(&world.env, &level.write(&work.join("a.zip"))).unwrap().entry;
    let index_after_first = fs::read(world.root().join("index.json")).unwrap();
    let second = mine::add(&world.env, &Level { description: "two".into(), ..level }.write(&work.join("b.zip"))).unwrap().entry;
    // The state keep() leaves between "rename .part -> <id>" and "rename .old -> .prev", with the index not yet saved.
    fs::rename(world.levels().join(format!("{}.prev", first.id)), world.levels().join(format!("{}.old", first.id))).unwrap();
    fs::write(world.root().join("index.json"), &index_after_first).unwrap();

    let listed = mine::list(&world.env);
    let kept = kept_hashes(&world.levels());
    assert!(kept.contains(&second.sha256), "the new build is kept");
    assert!(kept.contains(&first.sha256),
            "recover() deleted {}.old, the only copy of the build the index lists as current ({}); the index now names a build that is gone and the folder holds another",
            first.id, &first.sha256[..12]);
    assert_eq!(listed.len(), 1);
}
