//! The backend against a fake adb (tests/fake_adb.py) and a fake patcher. No device is ever contacted.
//!
//! The stand-in programs are Python files behind a launcher: a shell script on macOS and Linux, a copy of
//! tests/support/shim.rs on Windows (`script` below). The fake headset runs its shell lines with `sh`, which on
//! Windows is the one Git for Windows installs (`FAKE_ADB_SH` names another).

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use gunkata_core::adb::Adb;
use gunkata_core::device::{self, OBB_NAME, PACKAGE};
use gunkata_core::hashing::{sha256_bytes, sha256_file};
use gunkata_core::jobs::{Job, Progress};
use gunkata_core::settings::Settings;
use gunkata_core::{fetcher, install, intake, library, modkit, packs, review, submit, Env};

const ORIGINAL: &[u8] = b"ORIGINAL GAME DATA FOR 1.6.0.2";
const SERIAL: &str = "QUEST1";

struct World {
    dir: tempfile::TempDir,
    env: Env,
}

/// The Python the stand-in programs and the repository's own tools are run with.
fn python() -> String {
    std::env::var("GUNKATA_TEST_PYTHON").unwrap_or_else(|_| if cfg!(windows) { "python" } else { "python3" }.into())
}

/// `name` in `dir`, with the ending a program has on this system.
fn program(dir: &Path, name: &str) -> PathBuf {
    dir.join(gunkata_core::platform::exe(name))
}

fn text(path: &Path) -> String {
    path.to_string_lossy().to_string()
}

/// Write a small program at `path` that does what `spec` says: `{"run": [program, arguments...], "env": {NAME: value},
/// "env_files": {NAME: [file, value without the file]}}` runs that with the arguments it is given itself, the
/// variables set, and those of `env_files` read from their files each time; `{"print": line}` prints a line.
#[cfg(unix)]
fn script(path: &Path, spec: serde_json::Value) {
    use std::os::unix::fs::PermissionsExt;
    if std::env::var_os("GUNKATA_TEST_SHIM").is_some() {
        shim(path, &spec);
    } else {
        let quote = |text: &str| format!("'{}'", text.replace('\'', "'\\''"));
        let mut body = String::from("#!/bin/sh\n");
        if let Some(line) = spec["print"].as_str() {
            body += &format!("echo {}\n", quote(line));
        } else {
            for (name, value) in spec["env"].as_object().into_iter().flatten() {
                body += &format!("export {name}={}\n", quote(value.as_str().unwrap()));
            }
            for (name, entry) in spec["env_files"].as_object().into_iter().flatten() {
                body += &format!("export {name}=\"$(cat {} 2>/dev/null || echo {})\"\n", quote(entry[0].as_str().unwrap()), quote(entry[1].as_str().unwrap()));
            }
            let run: Vec<String> = spec["run"].as_array().unwrap().iter().map(|part| quote(part.as_str().unwrap())).collect();
            body += &format!("exec {} \"$@\"\n", run.join(" "));
        }
        fs::write(path, body).unwrap();
    }
    fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
}

#[cfg(not(unix))]
fn script(path: &Path, spec: serde_json::Value) {
    shim(path, &spec);
}

/// The launcher of tests/support/shim.rs with `spec` appended: one file that is a program.
fn shim(path: &Path, spec: &serde_json::Value) {
    let mut bytes = fs::read(env!("CARGO_BIN_EXE_gunkata-test-shim")).unwrap();
    let spec = spec.to_string().into_bytes();
    bytes.extend_from_slice(&spec);
    bytes.extend_from_slice(&(spec.len() as u64).to_le_bytes());
    bytes.extend_from_slice(b"GKSHIM01");
    fs::write(path, bytes).unwrap();
}

impl World {
    /// One Quest 3 with Pistol Whip `version` and the original game file.
    fn new(version: Option<&str>) -> World {
        let dir = tempfile::tempdir().unwrap();
        let home = dir.path().join("adb-home");
        let tests = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests");
        fs::create_dir_all(home.join(SERIAL).join("sdcard/Android/obb").join(PACKAGE)).unwrap();
        fs::create_dir_all(home.join(SERIAL).join("sdcard/Android/data").join(PACKAGE).join("files/CustomLevels")).unwrap();
        let adb = program(dir.path(), "adb");
        script(&adb, serde_json::json!({ "run": [python(), text(&tests.join("fake_adb.py"))], "env": { "FAKE_ADB_HOME": text(&home) } }));
        // A stand-in for the frozen mod-kit helper, with the same interface.
        let helper = program(dir.path(), "gunkata-modkit");
        let said = |name: &str| text(&dir.path().join(name));
        script(&helper, serde_json::json!({ "run": [python(), text(&tests.join("fake_patcher.py"))], "env": { "FAKE_PATCHER_LOG": said("patcher.log") },
            "env_files": { "FAKE_PATCHER_FAIL": [said("patcher-fail"), ""], "FAKE_PATCHER_GAME": [said("patcher-game"), "1.6.0.2"],
                           "FAKE_PATCHER_KIT": [said("patcher-kit"), ""], "FAKE_PATCHER_SEQUENCES": [said("patcher-sequences"), ""] } }));
        let data = dir.path().join("data");
        fs::create_dir_all(data.join("modkit")).unwrap();
        // The real original's hash is bundled; the test's stand-in is declared here.
        fs::write(data.join("modkit/known.json"), serde_json::json!([{ "sha256": sha256_bytes(ORIGINAL), "kind": "original",
            "game_version": "1.6.0.2", "label": "Original game file", "features": [] }]).to_string()).unwrap();
        // No test may ever start a real yt-dlp: the song helper is a file that does not exist unless a test makes a fake one.
        let settings = Settings { adb_path: adb.to_string_lossy().into(), modkit_helper: helper.to_string_lossy().into(),
                                  ytdlp_path: dir.path().join("no-yt-dlp").to_string_lossy().into(), ..Settings::default() };
        let downloads = dir.path().join("Downloads");
        let world = World { dir, env: Env { downloads, data, settings, remote: gunkata_core::remote::Remote::none() } };
        world.set_devices(serde_json::json!([{ "serial": SERIAL, "state": "device", "model": "Quest_3", "product": "eureka", "version": version }]));
        fs::write(world.obb(), ORIGINAL).unwrap();
        world
    }

    fn home(&self) -> PathBuf {
        self.dir.path().join("adb-home")
    }

    fn set_devices(&self, devices: serde_json::Value) {
        fs::write(self.home().join("state.json"), serde_json::json!({ "devices": devices }).to_string()).unwrap();
    }

    fn sdcard(&self) -> PathBuf {
        self.home().join(SERIAL).join("sdcard")
    }

    fn levels(&self) -> PathBuf {
        self.sdcard().join("Android/data").join(PACKAGE).join("files/CustomLevels")
    }

    fn obb(&self) -> PathBuf {
        self.sdcard().join("Android/obb").join(PACKAGE).join(OBB_NAME)
    }

    fn adb(&self) -> Adb {
        Adb::new(&self.env.settings.adb_path).device(SERIAL)
    }

    fn calls(&self) -> String {
        fs::read_to_string(self.home().join("calls.log")).unwrap_or_default()
    }

    fn patcher_calls(&self) -> Vec<String> {
        // "version" is asked whenever the status is shown; the tests count the commands that do work.
        fs::read_to_string(self.dir.path().join("patcher.log")).unwrap_or_default().lines().filter(|line| *line != "version").map(str::to_string).collect()
    }

    fn fail_patcher(&self, command: &str) {
        fs::write(self.dir.path().join("patcher-fail"), command).unwrap();
    }
}

/// Run a job, collecting its progress. `cancel_after` cancels once that many steps have finished.
fn run_job<T>(labels: &[&str], cancel_after: Option<usize>, work: impl FnOnce(&mut Job) -> gunkata_core::error::Result<T>)
              -> (gunkata_core::error::Result<T>, Vec<Progress>) {
    let cancel = AtomicBool::new(false);
    let seen = Mutex::new(Vec::new());
    let report = |progress: Progress| {
        if cancel_after.is_some_and(|count| progress.step == count && (progress.state == "done" || progress.state == "skipped")) {
            cancel.store(true, Ordering::SeqCst);
        }
        seen.lock().unwrap().push(progress);
    };
    let mut job = Job::new(labels, &cancel, &report);
    let result = work(&mut job);
    drop(job);
    (result, seen.into_inner().unwrap())
}

fn states(progress: &[Progress]) -> Vec<String> {
    progress.iter().filter(|p| p.state != "running" && p.state != "note").map(|p| format!("{}:{}", p.step, p.state)).collect()
}

fn patch(world: &World, cancel_after: Option<usize>) -> (gunkata_core::error::Result<modkit::Outcome>, Vec<Progress>) {
    run_job(&modkit::PATCH_STEPS, cancel_after, |job| modkit::patch(&world.env, &world.adb(), job, false))
}

fn restore(world: &World) -> (gunkata_core::error::Result<modkit::Outcome>, Vec<Progress>) {
    run_job(&modkit::RESTORE_STEPS, None, |job| modkit::restore(&world.env, &world.adb(), job))
}

// ---------------------------------------------------------------- device

#[test]
fn devices_are_parsed_with_their_problems() {
    let text = "List of devices attached\n\
        2G0YC000000000         device usb:1-1 product:eureka model:Quest_3 device:eureka transport_id:5\n\
        1WMHH000000000         unauthorized usb:2-1 transport_id:6\n\
        R58M0000000            device usb:3-1 product:a52q model:SM_A525F device:a52q transport_id:7\n\
        0123456789ABCDEF       no permissions (missing udev rules? user is in the plugdev group); see [http://developer.android.com/tools/device.html] usb:1-4\n\
        emulator-5554          offline transport_id:8\n\n";
    let devices = device::parse_devices(text);
    assert_eq!(devices.len(), 5);
    assert!(devices[0].usable && devices[0].is_quest && devices[0].model == "Quest 3");
    assert!(!devices[1].usable && devices[1].state == "unauthorized" && devices[1].fix.contains("Allow") && devices[1].fix.contains("eveloper mode"));
    assert!(devices[2].usable && !devices[2].is_quest);
    assert!(devices[3].state == "no permissions" && devices[3].fix.contains("udev"));
    assert!(devices[4].state == "offline" && !devices[4].usable);
}

#[test]
fn the_quest_and_the_game_version_are_found() {
    let world = World::new(Some("1.6.0.2"));
    let devices = device::list_devices(&Adb::new(&world.env.settings.adb_path)).unwrap();
    assert_eq!(devices.len(), 1);
    assert!(devices[0].is_quest && devices[0].usable && devices[0].serial == SERIAL);
    let game = device::game_info(&world.adb()).unwrap();
    assert_eq!(game, device::GameInfo { installed: true, version: "1.6.0.2".into(), levels_folder: true, game_file: true });
    assert!(gunkata_core::tools::adb_status(&world.env.settings).found);
}

/// The adb server the app started is stopped when the app closes; one that was already running is not.
#[test]
fn only_an_adb_server_the_app_started_is_stopped() {
    use gunkata_core::adbserver::{self, Stopped, Tracker, STOP_TIMEOUT};
    let world = World::new(Some("1.6.0.2"));
    let adb = PathBuf::from(&world.env.settings.adb_path);
    let running = world.home().join("server-running");
    fs::write(world.home().join("state.json"), serde_json::json!({ "starts_server": true, "devices": [] }).to_string()).unwrap();
    // The first command starts the server, adb says so, and the app's own record has it as started by this adb.
    device::list_devices(&Adb::new(&adb)).unwrap();
    assert!(running.is_file());
    assert_eq!(adbserver::tracker().ours(), Some(adb.clone()));

    // A server that was there before the app's first command: left running.
    let found = Tracker::new();
    assert!(found.before(&adb, &|| true));
    assert_eq!(found.stop(&|| true, STOP_TIMEOUT), Stopped::NotOurs);
    assert!(running.is_file() && !world.calls().contains("kill-server"));

    // None was there: the app's command started it, and closing stops it with that same adb. Once.
    let started = Tracker::new();
    assert!(started.before(&adb, &|| false));
    assert_eq!(started.stop(&|| true, STOP_TIMEOUT), Stopped::Stopped(adb.clone()));
    assert!(!running.exists());
    assert_eq!(world.calls().matches("kill-server").count(), 1);
    assert_eq!(started.stop(&|| true, STOP_TIMEOUT), Stopped::NotOurs);
    assert_eq!(world.calls().matches("kill-server").count(), 1);

    // An adb that cannot be run is a reason, not a crash or a wait.
    let broken = Tracker::new();
    let missing = world.dir.path().join("no-adb-here");
    broken.before(&missing, &|| false);
    assert!(matches!(broken.stop(&|| true, STOP_TIMEOUT), Stopped::Failed(path, _) if path == missing));
}

/// What a program wrote to stderr is read even when it is all the program wrote (adb's "daemon started").
#[test]
fn stderr_is_kept_as_it_arrives() {
    let world = World::new(Some("1.6.0.2"));
    fs::write(world.home().join("state.json"), serde_json::json!({ "starts_server": true, "devices": [] }).to_string()).unwrap();
    let output = Adb::new(&world.env.settings.adb_path).run(&["devices"], gunkata_core::adb::QUICK).unwrap();
    assert!(output.ok && output.stderr.contains("daemon started successfully"), "{output:?}");
}

#[test]
fn a_headset_without_the_game_says_so() {
    let world = World::new(None);
    assert!(!device::game_info(&world.adb()).unwrap().installed);
    assert_eq!(device::require_game(&world.adb()).unwrap_err().code, "no_game");
}

#[test]
fn an_unauthorised_headset_is_reported_as_that() {
    let world = World::new(Some("1.6.0.2"));
    world.set_devices(serde_json::json!([{ "serial": SERIAL, "state": "unauthorized" }]));
    let listed = device::list_devices(&Adb::new(&world.env.settings.adb_path)).unwrap();
    assert!(!listed[0].usable && listed[0].problem.contains("not yet allowed"));
    let error = device::game_info(&world.adb()).unwrap_err();
    assert_eq!(error.code, "unauthorized");
    assert!(error.hint.contains("Allow"));
    world.set_devices(serde_json::json!([]));
    assert_eq!(device::game_info(&world.adb()).unwrap_err().code, "no_device");
}

#[test]
fn a_missing_adb_explains_how_to_get_it() {
    let settings = Settings { adb_path: "/nonexistent/adb".into(), ..Settings::default() };
    let status = gunkata_core::tools::adb_status(&settings);
    assert!(!status.found && status.help.iter().any(|step| step.contains("developer.android.com")));
    assert_eq!(gunkata_core::tools::adb(&settings).unwrap_err().code, "no_adb");
}

fn put_level(world: &World, folder: &str, title: &str, extra: &str) {
    let dir = world.levels().join("mix").join(folder);
    fs::create_dir_all(&dir).unwrap();
    fs::write(dir.join("level.pw"), format!("{{\"sceneDisplayName\": \"{title}\",\n \"songArtist\": \"Someone\", \"mapper\": \"Gunkata\"{extra}}}")).unwrap();
}

#[test]
fn installed_levels_are_listed_and_removed() {
    let world = World::new(Some("1.6.0.2"));
    assert!(device::list_levels(&world.adb()).unwrap().is_empty());
    put_level(&world, "Genesis - Hotel After Hours v19", "Genesis - Hotel After Hours v19", "");
    put_level(&world, "It's a kit level", "Kit", ", \"obstacleSet\": \"Hidden\", \"enemySet\": \"Marines\"");
    fs::create_dir_all(world.levels().join("mix/broken")).unwrap();
    fs::create_dir_all(world.levels().join("zip")).unwrap();
    fs::write(world.levels().join("zip/Waiting (v2).zip"), b"zip").unwrap();
    let levels = device::list_levels(&world.adb()).unwrap();
    let names: Vec<(&str, &str, &str)> = levels.iter().map(|l| (l.name.as_str(), l.location.as_str(), l.title.as_str())).collect();
    assert_eq!(names, vec![("broken", "mix", ""), ("Genesis - Hotel After Hours v19", "mix", "Genesis - Hotel After Hours v19"),
                           ("It's a kit level", "mix", "Kit"), ("Waiting (v2).zip", "zip", "")]);
    assert_eq!(levels[2].requires, vec!["obstacleSet:Hidden", "enemySet:Marines"]);
    // Levels exported before the project was renamed carry the mapper tag "WhipFit"; they are listed the same way.
    assert_eq!(levels[1].mapper, "Gunkata");
    let old = world.levels().join("mix/Old export");
    fs::create_dir_all(&old).unwrap();
    fs::write(old.join("level.pw"), "{\"sceneDisplayName\": \"Old\", \"songArtist\": \"Someone\", \"mapper\": \"WhipFit\"}").unwrap();
    let with_old = device::list_levels(&world.adb()).unwrap();
    let found = with_old.iter().find(|level| level.name == "Old export").unwrap();
    assert_eq!((found.title.as_str(), found.mapper.as_str()), ("Old", "WhipFit"));
    device::remove_level(&world.adb(), "Old export", "mix").unwrap();

    device::remove_level(&world.adb(), "It's a kit level", "mix").unwrap();
    device::remove_level(&world.adb(), "Waiting (v2).zip", "zip").unwrap();
    assert!(!world.levels().join("mix/It's a kit level").exists());
    assert!(!world.levels().join("zip/Waiting (v2).zip").exists());
    assert!(world.levels().join("mix/Genesis - Hotel After Hours v19/level.pw").exists());
    // The game is stopped before anything is deleted.
    let calls = world.calls();
    assert!(calls.find("am force-stop com.cloudheadgames.pistolwhip").unwrap() < calls.find("shell rm -rf").unwrap());
    assert_eq!(device::remove_level(&world.adb(), "It's a kit level", "mix").unwrap_err().code, "not_found");
}

#[test]
fn names_that_could_escape_the_level_folder_are_refused() {
    let world = World::new(Some("1.6.0.2"));
    put_level(&world, "Keep", "Keep", "");
    for name in ["", ".", "..", "../mix", "a/b", "a\\b", "Keep\n"] {
        assert_eq!(device::remove_level(&world.adb(), name, "mix").unwrap_err().code, "bad_name", "{name:?}");
    }
    assert_eq!(device::remove_level(&world.adb(), "Keep", "elsewhere").unwrap_err().code, "bad_name");
    assert!(world.levels().join("mix/Keep").exists());
    assert!(!world.calls().contains("rm -"));
    assert_eq!(device::former_zip_name("Ge/ne:sis - \"Hotel\" v19"), "Ge_ne_sis - _Hotel_ v19.zip");
}

#[test]
fn levels_get_one_safe_name_on_the_headset_and_older_copies_are_found_and_tidied() {
    // What the app calls a level on the headset: Gunkata-<slug>.zip, nothing a shell or file system trips over.
    assert_eq!(device::remote_zip_name("for-the-emperor-scrap-basilica"), "Gunkata-for-the-emperor-scrap-basilica.zip");
    assert_eq!(device::remote_zip_name("For The Emperor - Scrap Basilica"), "Gunkata-for-the-emperor-scrap-basilica.zip");
    assert_eq!(device::remote_zip_name("../x y'z\"; rm"), "Gunkata-x-y-z-rm.zip");
    assert_eq!(device::remote_zip_name("???"), "Gunkata-level.zip");
    for name in [device::remote_zip_name("Ge/ne:sis - \"Hotel\" v19"), device::remote_zip_name("review-stock-song-arena")] {
        assert!(name.bytes().all(|byte| byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'.'), "{name}");
    }
    // Every name a copy of a level has had comes to the same level: (stem, build number, is the current name).
    for (name, wanted) in [
        ("Gunkata-for-the-emperor-scrap-basilica.zip", ("for-the-emperor-scrap-basilica", 0, true)),
        ("Gunkata-for-the-emperor-scrap-basilica", ("for-the-emperor-scrap-basilica", 0, true)),
        ("For The Emperor - Scrap Basilica.zip", ("for-the-emperor-scrap-basilica", 0, false)),
        ("For The Emperor - Scrap Basilica v15", ("for-the-emperor-scrap-basilica", 15, false)),
        ("WhipFit-for-the-emperor-scrap-basilica-v9", ("for-the-emperor-scrap-basilica", 9, false)),
        ("Gunkata-derezzed-grid-pursuit-v27-MODKIT", ("derezzed-grid-pursuit", 27, false)),
        ("Derezzed - Grid Pursuit v21 MODKIT.zip", ("derezzed-grid-pursuit", 21, false)),
        ("WhipFit-derezzed-grid-pursuit", ("derezzed-grid-pursuit", 0, false)),
        ("Vendetta v2", ("vendetta", 2, false)), ("v2", ("v2", 0, false)), ("modkit", ("modkit", 0, false)),
    ] {
        let (stem, version, current) = device::parse_name(name);
        assert_eq!((stem.as_str(), version, current), wanted, "{name}");
    }

    let world = World::new(Some("1.6.0.2"));
    for folder in ["Gunkata-for-the-emperor-scrap-basilica", "For The Emperor - Scrap Basilica", "WhipFit-for-the-emperor-scrap-basilica-v14",
                   "Gunkata-for-the-emperor-scrap-basilica-v15-MODKIT", "WhipFit-derezzed-grid-pursuit-v26", "WhipFit-derezzed-grid-pursuit-v27-MODKIT",
                   "Genesis - Hotel After Hours"] {
        put_level(&world, folder, "A level", "");
    }
    fs::create_dir_all(world.levels().join("zip")).unwrap();
    fs::write(world.levels().join("zip/WhipFit-for-the-emperor-scrap-basilica-v3.zip"), b"zip").unwrap();
    let levels = device::list_levels(&world.adb()).unwrap();
    let older: Vec<&str> = levels.iter().filter(|level| level.older).map(|level| level.name.as_str()).collect();
    assert_eq!(older, ["For The Emperor - Scrap Basilica", "Gunkata-for-the-emperor-scrap-basilica-v15-MODKIT", "WhipFit-derezzed-grid-pursuit-v26",
                       "WhipFit-for-the-emperor-scrap-basilica-v14", "WhipFit-for-the-emperor-scrap-basilica-v3.zip"]);
    assert!(levels.iter().filter(|level| level.name.contains("basilica")).all(|level| level.stem == "for-the-emperor-scrap-basilica"));
    // "Remove older versions of this level" removes exactly those, and leaves the newest and every other level.
    let removed = device::remove_older(&world.adb(), "for-the-emperor-scrap-basilica").unwrap();
    assert_eq!(removed.len(), 4);
    let left: Vec<String> = device::list_levels(&world.adb()).unwrap().into_iter().map(|level| format!("{}{}", level.name, if level.older { " (older)" } else { "" })).collect();
    assert_eq!(left, ["Genesis - Hotel After Hours", "Gunkata-for-the-emperor-scrap-basilica", "WhipFit-derezzed-grid-pursuit-v26 (older)", "WhipFit-derezzed-grid-pursuit-v27-MODKIT"]);
    assert_eq!(device::remove_older(&world.adb(), "for-the-emperor-scrap-basilica").unwrap_err().code, "not_found");
    assert_eq!(device::remove_older(&world.adb(), "genesis-hotel-after-hours").unwrap_err().code, "not_found");
}

#[test]
fn a_pushed_level_is_verified_by_hash() {
    let world = World::new(Some("1.6.0.2"));
    let local = world.dir.path().join("level.zip");
    fs::write(&local, b"PK level bytes").unwrap();
    let remote = device::push_level(&world.adb(), &local, "My Level.zip").unwrap();
    assert!(remote.ends_with("/CustomLevels/zip/My Level.zip"));
    assert_eq!(fs::read(world.levels().join("zip/My Level.zip")).unwrap(), b"PK level bytes");

    world.set_devices(serde_json::json!([{ "serial": SERIAL, "state": "device", "model": "Quest_3", "version": "1.6.0.2", "corrupt_push": true }]));
    let error = device::push_level(&world.adb(), &local, "Second.zip").unwrap_err();
    assert_eq!(error.code, "hash_mismatch");
    assert!(!world.levels().join("zip/Second.zip").exists(), "a damaged ZIP must not be left for the game to import");
}

// ---------------------------------------------------------------- mod kit

#[test]
fn the_game_file_is_classified_by_hash() {
    let known = modkit::known_files(Path::new("/nonexistent"));
    assert_eq!(modkit::classify("a82f1951e17e89929762d781673158a106d26b1436929284a360ebb3c9ea2a46", &known).kind, "stock");
    let kit = modkit::classify("47a8fd023ce79797bd958a9c80137197e8165b4d817614e6b9dd80915d177590", &known);
    assert_eq!(kit.kind, "patched");
    assert!(kit.features.contains(&"enemySet:Marines".to_string()));
    let first = modkit::classify("446756675755d580e6ab05094da234cc371963b7dfc5f65216766909bb29dff7", &known);
    assert_eq!(modkit::missing_features(&["obstacleSet:Hidden".into(), "materials:Paint".into()], &first), vec!["materials:Paint"]);
    assert_eq!(modkit::classify(&"0".repeat(64), &known).kind, "unknown");

    let world = World::new(Some("1.6.0.2"));
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(status.version_supported && status.file.kind == "stock" && !status.backup_present && status.patcher_found);
    fs::write(world.obb(), b"something else entirely, and longer").unwrap();
    assert_eq!(modkit::status(&world.env, &world.adb()).unwrap().file.kind, "unknown");
}

#[test]
fn patching_backs_up_builds_pushes_and_verifies() {
    let world = World::new(Some("1.6.0.2"));
    let (result, progress) = patch(&world, None);
    let outcome = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done"]);
    let paths = modkit::paths(&world.env.data);
    assert_eq!(fs::read(&paths.backup).unwrap(), ORIGINAL);
    assert!(fs::metadata(&paths.backup).unwrap().permissions().readonly());
    let on_headset = fs::read(world.obb()).unwrap();
    assert!(on_headset.starts_with(ORIGINAL) && on_headset.len() > ORIGINAL.len());
    assert_eq!(outcome.file.kind, "patched");
    assert_eq!(outcome.file.sha256, sha256_bytes(&on_headset));
    assert!(outcome.file.features.contains(&"obstacleSet:Hidden".to_string()));
    assert_eq!(world.patcher_calls(), ["build", "verify"]);
    assert!(progress.iter().any(|p| p.state == "note" && p.detail == "Checking that this is the original game file"), "the patcher's stages are shown");
    assert!(!progress.iter().any(|p| p.detail.contains("extracting") || p.detail.contains("VERIFY OK")), "its working lines are not");
    let calls = world.calls();
    assert!(calls.find("am force-stop").unwrap() < calls.find("push").unwrap());
    // The status page now recognises the file, from what the helper reported about its build.
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(status.file.kind == "patched" && status.backup_present);
    assert!(status.file.label.contains("0.0.0-fake"), "{}", status.file.label);
    // The helper's JSON is kept beside the build, and its scratch folder is removed once the check has passed.
    let described: serde_json::Value = serde_json::from_str(&fs::read_to_string(format!("{}.json", paths.built.display())).unwrap()).unwrap();
    assert_eq!(described["output_sha256"], outcome.file.sha256.as_str());
    assert_eq!(described["input_sha256"], sha256_bytes(ORIGINAL).as_str());
    assert!(!paths.work.exists());

    // Running it again repeats nothing.
    let (again, progress) = patch(&world, None);
    again.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:skipped", "6:done"]);
    assert_eq!(world.patcher_calls(), ["build", "verify"]);
}

#[test]
fn restore_puts_the_original_back_and_keeps_the_backup() {
    let world = World::new(Some("1.6.0.2"));
    assert_eq!(restore(&world).0.unwrap_err().code, "already_stock");
    patch(&world, None).0.unwrap();
    let (result, progress) = restore(&world);
    assert_eq!(result.unwrap().file.kind, "stock");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done"]);
    assert_eq!(fs::read(world.obb()).unwrap(), ORIGINAL);
    assert_eq!(fs::read(modkit::paths(&world.env.data).backup).unwrap(), ORIGINAL);
    // And patching afterwards reuses the backup and the build.
    let (result, progress) = patch(&world, None);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:done", "6:done"]);
}

#[test]
fn an_unknown_game_version_is_refused_before_anything_is_touched() {
    let world = World::new(Some("1.7.0"));
    let (result, progress) = patch(&world, None);
    let error = result.unwrap_err();
    assert_eq!(error.code, "unsupported_game_version");
    assert!(error.message.contains("1.7.0") && error.hint.contains("Nothing was changed"));
    assert_eq!(states(&progress), ["1:failed"]);
    assert_eq!(fs::read(world.obb()).unwrap(), ORIGINAL);
    assert!(!world.calls().contains("push") && !world.calls().contains("pull") && !world.calls().contains("force-stop"));
    assert!(world.patcher_calls().is_empty());
    assert_eq!(restore(&world).0.unwrap_err().code, "unsupported_game_version");
}

#[test]
fn a_game_file_that_is_not_the_original_is_never_taken_as_a_backup() {
    let world = World::new(Some("1.6.0.2"));
    fs::write(world.obb(), b"modified by something else").unwrap();
    let (result, _) = patch(&world, None);
    assert_eq!(result.unwrap_err().code, "no_original");
    assert!(!modkit::paths(&world.env.data).backup.exists());
    assert_eq!(fs::read(world.obb()).unwrap(), b"modified by something else");
    assert_eq!(restore(&world).0.unwrap_err().code, "no_backup");
}

#[test]
fn a_damaged_backup_is_refused_and_left_alone() {
    let world = World::new(Some("1.6.0.2"));
    let backup = modkit::paths(&world.env.data).backup;
    fs::create_dir_all(backup.parent().unwrap()).unwrap();
    fs::write(&backup, b"not the original").unwrap();
    assert_eq!(patch(&world, None).0.unwrap_err().code, "backup_damaged");
    assert_eq!(restore(&world).0.unwrap_err().code, "backup_damaged");
    assert_eq!(fs::read(&backup).unwrap(), b"not the original");
    assert_eq!(fs::read(world.obb()).unwrap(), ORIGINAL);
}

#[test]
fn a_cancelled_patch_resumes_where_it_stopped() {
    let world = World::new(Some("1.6.0.2"));
    let (result, progress) = patch(&world, Some(3));
    assert_eq!(result.unwrap_err().code, "cancelled");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:failed"]);
    assert_eq!(fs::read(world.obb()).unwrap(), ORIGINAL, "cancelling before the copy leaves the headset untouched");
    let (result, progress) = patch(&world, None);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:done", "5:done", "6:done"]);
    assert_eq!(world.patcher_calls(), ["build", "verify"]);
}

/// What a real headset does when the cable is pulled during the copy of the game file: nothing is left of the file.
#[test]
fn a_patch_cut_off_during_the_copy_is_finished_by_pressing_the_button_again() {
    let world = World::new(Some("1.6.0.2"));
    headset_with(&world, serde_json::json!({ "drop_push": true }));
    let (result, progress) = patch(&world, None);
    let error = result.unwrap_err();
    assert_eq!(error.code, "push_failed");
    assert!(error.message.contains("did not finish") && error.message.contains("connection to the headset was lost"), "{}", error.message);
    assert!(error.hint.contains("will not start until the copy has finished") && error.hint.contains("\"Patch my game\" again") && error.hint.contains("backup"), "{}", error.hint);
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:failed"]);
    assert!(!world.obb().exists(), "the headset keeps nothing of a copy that was cut off");

    // The app says what happened: no game file, no levels until it is back, and which button puts it back.
    headset_with(&world, serde_json::json!({}));
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(status.file.kind == "missing" && status.backup_present && status.built_present && !status.original_elsewhere, "{status:?}");
    let report = owned(&world);
    assert!(!report.ok && report.state("game_file") == "fail" && report.state("installer") == "pass", "{report:?}");
    assert!(report.reason.contains("did not finish") && report.reason.contains("Patch my game") && report.reason.contains("Restore original game"), "{}", report.reason);

    // Pressing the button again copies the file that was already built and checked.
    let (result, progress) = patch(&world, None);
    let outcome = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:done", "6:done"]);
    assert_eq!(world.patcher_calls(), ["build", "verify"]);
    assert_eq!(outcome.file.sha256, sha256_file(&world.obb()).unwrap());
    assert!(owned(&world).ok);
}

#[test]
fn a_restore_cut_off_during_the_copy_can_be_run_again_or_patched_over() {
    let world = World::new(Some("1.6.0.2"));
    patch(&world, None).0.unwrap();
    headset_with(&world, serde_json::json!({ "drop_push": true }));
    let (result, progress) = restore(&world);
    let error = result.unwrap_err();
    assert_eq!(error.code, "push_failed");
    assert!(error.hint.contains("\"Restore original game\" again"), "{}", error.hint);
    assert_eq!(states(&progress), ["1:done", "2:done", "3:failed"]);
    assert!(!world.obb().exists());
    assert_eq!(fs::read(modkit::paths(&world.env.data).backup).unwrap(), ORIGINAL, "the backup is untouched");

    headset_with(&world, serde_json::json!({}));
    let (result, progress) = restore(&world);
    assert_eq!(result.unwrap().file.kind, "stock");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done"]);
    assert_eq!(fs::read(world.obb()).unwrap(), ORIGINAL);

    // The other way out of a headset with no game file: patch it.
    fs::remove_file(world.obb()).unwrap();
    let (result, progress) = patch(&world, None);
    assert_eq!(result.unwrap().file.kind, "patched");
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:done", "6:done"]);
}

#[test]
fn a_headset_without_the_game_file_and_no_backup_here_is_told_to_reinstall() {
    let world = World::new(Some("1.6.0.2"));
    fs::remove_file(world.obb()).unwrap();
    let (result, progress) = patch(&world, None);
    let error = result.unwrap_err();
    assert_eq!(error.code, "no_game_file");
    assert!(error.message.contains("no backup") && error.hint.contains("install it again from the store") && error.hint.contains("Nothing was changed"), "{error:?}");
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert_eq!(restore(&world).0.unwrap_err().code, "no_backup");
    assert!(world.patcher_calls().is_empty() && !world.calls().contains("push"));
    let report = owned(&world);
    assert!(!report.ok && report.reason.contains("Start Pistol Whip once"), "{}", report.reason);
}

#[test]
fn a_build_the_patcher_rejects_never_reaches_the_headset() {
    let world = World::new(Some("1.6.0.2"));
    world.fail_patcher("build");
    let (result, _) = patch(&world, None);
    let error = result.unwrap_err();
    assert_eq!(error.code, "patcher_failed");
    assert!(error.message.contains("not the 1.6.0.2 original"));
    world.fail_patcher("verify");
    assert_eq!(patch(&world, None).0.unwrap_err().code, "verify_failed");
    assert_eq!(fs::read(world.obb()).unwrap(), ORIGINAL);
    assert!(!world.calls().contains("push"));
    world.fail_patcher("");
    let (result, progress) = patch(&world, None);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:done", "5:done", "6:done"]);
}

#[test]
fn a_damaged_copy_of_the_game_file_is_caught_and_can_be_redone() {
    let world = World::new(Some("1.6.0.2"));
    world.set_devices(serde_json::json!([{ "serial": SERIAL, "state": "device", "model": "Quest_3", "version": "1.6.0.2", "corrupt_push": true }]));
    let (result, progress) = patch(&world, None);
    let error = result.unwrap_err();
    assert_eq!(error.code, "hash_mismatch");
    assert!(error.hint.contains("Restore original"));
    assert_eq!(states(&progress).last().unwrap(), "6:failed");
    world.set_devices(serde_json::json!([{ "serial": SERIAL, "state": "device", "model": "Quest_3", "version": "1.6.0.2" }]));
    let (result, progress) = patch(&world, None);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:done", "6:done"]);
    assert_eq!(restore(&world).0.unwrap().file.kind, "stock");
}

#[test]
fn a_missing_patcher_is_explained() {
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.modkit_helper = "/nonexistent/gunkata-modkit".into();
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(!status.patcher_found && status.patcher_problem.contains("missing"));
    let error = patch(&world, None).0.unwrap_err();
    assert_eq!(error.code, "no_patcher");
    assert!(error.hint.contains("Nothing was changed"));
    assert!(!world.calls().contains("pull"));
}

#[test]
fn a_patcher_for_another_game_version_is_not_used() {
    let world = World::new(Some("1.6.0.2"));
    fs::write(world.dir.path().join("patcher-game"), "1.7.0").unwrap();
    let error = patch(&world, None).0.unwrap_err();
    assert_eq!(error.code, "patcher_mismatch");
    assert!(world.patcher_calls().is_empty() && !world.calls().contains("pull"));
}

#[test]
fn the_old_gun_option_asks_for_nothing_since_the_gun_case_is_the_default() {
    // Kit 0.9.0 builds the Boltgun and the Magnum into the gun case by default; `--gun-entry` meant a step towards that.
    let mut world = World::new(Some("1.6.0.2"));
    patch(&world, None).0.unwrap();
    let first = sha256_file(&world.obb()).unwrap();
    world.env.settings.modkit_gun_entry = true;
    let (result, progress) = patch(&world, None);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:skipped", "6:done"]);
    assert_eq!(world.patcher_calls(), ["build", "verify"], "nothing is built again and --gun-entry is never passed");
    assert_eq!(sha256_file(&world.obb()).unwrap(), first);
    assert!(!modkit::status(&world.env, &world.adb()).unwrap().gun_entry);
}

#[test]
fn the_bundled_tools_are_found_in_the_resource_folder() {
    let dir = tempfile::tempdir().unwrap();
    let resources = dir.path().join("Resources");
    fs::create_dir_all(resources.join("platform-tools")).unwrap();
    let adb_name = format!("platform-tools/{}", gunkata_core::platform::exe("adb"));
    script(&resources.join(&adb_name), serde_json::json!({ "print": "Android Debug Bridge version 1.0.41 (bundled)" }));
    let dirs = [dir.path().join("nowhere"), resources.clone()];
    let bundled = gunkata_core::platform::find_resource(&dirs, &adb_name);
    assert_eq!(bundled, Some(resources.join(&adb_name)));
    assert_eq!(gunkata_core::platform::find_resource(&dirs, "helper/gunkata-modkit/gunkata-modkit"), None);
    // A system adb is preferred (one adb server, the user's own version); the bundled one is the fallback;
    // a file the user chose wins over both, and a wrong choice is reported instead of silently replaced.
    let system = dir.path().join("system-adb");
    assert_eq!(gunkata_core::tools::pick_adb("", Some(system.clone()), bundled.clone()), Some((system.clone(), false)));
    assert_eq!(gunkata_core::tools::pick_adb("", None, bundled.clone()), Some((resources.join(&adb_name), true)));
    let chosen = resources.join(&adb_name).to_string_lossy().to_string();
    assert_eq!(gunkata_core::tools::pick_adb(&chosen, Some(system.clone()), None), Some((PathBuf::from(&chosen), false)));
    assert_eq!(gunkata_core::tools::pick_adb("/nonexistent/adb", Some(system), bundled), None);
    assert_eq!(gunkata_core::tools::pick_adb("", None, None), None);
    let status = gunkata_core::tools::adb_status(&Settings { adb_path: chosen, ..Settings::default() });
    assert!(status.found && status.version.contains("bundled"));
}

/// The app driving the REAL helper on the REAL game file, against the fake adb. Needs about 7 GB and a minute:
///   GUNKATA_REAL_OBB=/path/to/original.obb GUNKATA_REAL_HELPER=/path/to/gunkata-modkit \
///       cargo test -p gunkata-core --test backend -- --ignored the_real_helper
#[test]
#[ignore]
fn the_real_helper_patches_the_real_game_file() {
    let (Some(obb), Some(helper)) = (std::env::var_os("GUNKATA_REAL_OBB"), std::env::var_os("GUNKATA_REAL_HELPER")) else {
        println!("SKIPPED: set GUNKATA_REAL_OBB and GUNKATA_REAL_HELPER");
        return;
    };
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.modkit_helper = PathBuf::from(helper).to_string_lossy().into();
    fs::copy(obb, world.obb()).unwrap();
    assert_eq!(modkit::status(&world.env, &world.adb()).unwrap().file.label, "Original game file");
    let (result, progress) = patch(&world, None);
    let outcome = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done"]);
    assert!(progress.iter().any(|p| p.state == "note" && p.detail.contains("VERIFY OK")));
    println!("patched: {} ({})", outcome.file.sha256, outcome.file.label);
    assert_eq!(sha256_file(&world.obb()).unwrap(), outcome.file.sha256);
    assert!(outcome.file.features.contains(&"enemySet:Programs".to_string()));
    let (result, _) = restore(&world);
    assert_eq!(result.unwrap().file.label, "Original game file");
}

/// The app driving the REAL helper's `sequences` command on the REAL game file, against the fake adb:
///   GUNKATA_REAL_OBB=/path/to/original.obb GUNKATA_REAL_HELPER=/path/to/gunkata-modkit \
///       cargo test -p gunkata-core --test backend -- --ignored the_real_helper_reads
/// The fixture level names two of the game's sequences, so the real file completes it. Needs 1.6 GB of scratch space.
#[test]
#[ignore]
fn the_real_helper_reads_the_sequences_from_the_real_game_file() {
    let (Some(obb), Some(helper)) = (std::env::var_os("GUNKATA_REAL_OBB"), std::env::var_os("GUNKATA_REAL_HELPER")) else {
        println!("SKIPPED: set GUNKATA_REAL_OBB and GUNKATA_REAL_HELPER");
        return;
    };
    let Some(fixture) = fixture() else { return };
    let mut world = install_world(fixture);
    world.env.settings.modkit_helper = PathBuf::from(helper).to_string_lossy().into();
    fs::remove_file(world.env.data.join("modkit/known.json")).unwrap();     // the bundled list knows the real original
    fs::copy(obb, world.obb()).unwrap();
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    let (result, progress) = run_install(&world, &request);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    let cache = gunkata_core::sequences::load(&world.env.data).unwrap();
    println!("{} sequences read from the real game file", cache.len());
    assert!(cache.len() > 100);
    let kept: Vec<String> = fs::read_dir(world.env.data.join("sequences")).unwrap().map(|entry| entry.unwrap().file_name().to_string_lossy().to_string()).collect();
    assert_eq!(kept, ["sequences.json"], "the game file is not kept");
    let built = String::from_utf8(dictionary(&world.levels().join("zip/Gunkata-stock-song-arena.zip"))).unwrap();
    assert!(built.contains("\"name\":\"__DefaultEnemySequence\"") && built.contains("\"enemyAction\":\"EnemyActionMove\""));
    // The same bytes share_level.py writes from the same cache.
    fs::write(world.dir.path().join("stub.json"), dictionary(&fixture.join("library/stock-song-arena/level.gunkata.zip"))).unwrap();
    let python = std::process::Command::new(python()).arg("-c").arg(
        "import importlib.util,sys;s=importlib.util.spec_from_file_location('s',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);c=m.load_sequence_cache(sys.argv[2]);sys.stdout.buffer.write(m.embed_sequences('x',open(sys.argv[3],'rb').read(),c)[0])")
        .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../tools/share_level.py")).arg(gunkata_core::sequences::cache_path(&world.env.data))
        .arg(world.dir.path().join("stub.json")).output().unwrap();
    assert!(python.status.success(), "{}", String::from_utf8_lossy(&python.stderr));
    assert_eq!(built.as_bytes(), python.stdout.as_slice());
}

// ---------------------------------------------------------------- library

#[test]
fn library_paths_cannot_leave_the_library() {
    for bad in ["../x", "/etc/passwd", "a/../../b", "C:\\x", "a\\b", "", "http://other/x", "./a"] {
        assert!(library::safe_relative(bad).is_err(), "{bad:?}");
    }
    assert!(library::safe_relative("genesis/preview-1.png").is_ok());
    assert_eq!(library::parse_source("https://example.org/levels/index.json").unwrap(),
               library::Source::Url { index: "https://example.org/levels/index.json".into(), base: "https://example.org/levels/".into() });
    assert_eq!(library::parse_source("https://example.org/levels").unwrap(),
               library::Source::Url { index: "https://example.org/levels/index.json".into(), base: "https://example.org/levels/".into() });
    assert_eq!(library::parse_source("").unwrap_err().code, "no_library");
    assert_eq!(library::parse_source("ftp://example.org/x").unwrap_err().code, "bad_library");
    // An empty setting means the public library; the user's own choice comes first. With no address at all there is none.
    let dir = tempfile::tempdir().unwrap();
    let mut env = Env { data: dir.path().into(), downloads: dir.path().join("Downloads"), settings: Settings::default(), remote: gunkata_core::remote::Remote::default() };
    assert!(env.public_library());
    assert_eq!(env.library_source(), "https://gunkatamod.github.io/gunkata-levels/index.json");
    env.settings.index_source = " /some/folder ".into();
    assert_eq!(env.library_source(), "/some/folder");
    env.settings.index_source.clear();
    env.remote = gunkata_core::remote::Remote::none();
    assert!(!env.public_library() && env.library_source().is_empty());
}

/// A small library and two audio files, made with the repository's Python tools (the app itself needs neither
/// Python nor ffmpeg). Returns None (and the test passes vacuously, saying so) without python3, numpy or ffmpeg.
fn fixture() -> Option<&'static Path> {
    static FIXTURE: std::sync::OnceLock<Option<PathBuf>> = std::sync::OnceLock::new();
    FIXTURE.get_or_init(|| {
        let works = |program: &str, args: &[&str]| std::process::Command::new(program).args(args).output().map(|output| output.status.success()).unwrap_or(false);
        if !works(&python(), &["-c", "import numpy"]) || !works("ffmpeg", &["-version"]) {
            assert!(std::env::var_os("GUNKATA_REQUIRE_TEST_TOOLS").is_none(), "building the test library needs python3 with numpy, and ffmpeg, and GUNKATA_REQUIRE_TEST_TOOLS is set");
            eprintln!("SKIPPED: building the test library needs python3 with numpy, and ffmpeg");
            return None;
        }
        let out = std::env::temp_dir().join(format!("gunkata-app-fixture-{}", std::process::id()));
        let _ = fs::remove_dir_all(&out);
        let made = std::process::Command::new(python())
            .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/make_fixture.py")).arg(&out).output().unwrap();
        assert!(made.status.success(), "{}", String::from_utf8_lossy(&made.stderr));
        Some(out)
    }).as_deref()
}

/// Serve a folder over HTTP on a free local port, for as long as the test process lives.
fn serve(folder: PathBuf) -> String {
    serve_logged(folder).0
}

/// What a test can see and do to its server: each request as "path status", and a switch that makes it hang up.
#[derive(Clone, Default)]
struct Server {
    log: std::sync::Arc<Mutex<Vec<String>>>,
    down: std::sync::Arc<AtomicBool>,
    /// Not 0: every request is answered with this HTTP status.
    status: std::sync::Arc<std::sync::atomic::AtomicU16>,
}

/// As `serve`, answering `If-None-Match` with 304 when the file has not changed (its ETag is its hash).
fn serve_logged(folder: PathBuf) -> (String, Server) {
    use std::io::{BufRead, BufReader, Write};
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let address = format!("http://{}", listener.local_addr().unwrap());
    let server = Server::default();
    let seen = server.clone();
    std::thread::spawn(move || {
        for stream in listener.incoming().flatten() {
            if seen.down.load(Ordering::SeqCst) {
                continue;                                   // dropped without an answer, like a network that is gone
            }
            let mut line = String::new();
            let mut reader = BufReader::new(stream.try_clone().unwrap());
            reader.read_line(&mut line).unwrap();
            let mut held = String::new();
            loop {
                let mut header = String::new();
                if reader.read_line(&mut header).unwrap_or(0) == 0 || header.trim().is_empty() {
                    break;
                }
                if let Some(value) = header.to_ascii_lowercase().strip_prefix("if-none-match:") {
                    held = value.trim().to_string();
                }
            }
            let path = line.split_whitespace().nth(1).unwrap_or("/").trim_start_matches('/').replace("%20", " ");
            let mut stream = stream;
            let forced = seen.status.load(Ordering::SeqCst);
            if forced != 0 {
                seen.log.lock().unwrap().push(format!("{path} {forced}"));
                write!(stream, "HTTP/1.1 {forced} Refused\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").unwrap();
                continue;
            }
            // The request is logged before it is answered: a client that has its answer may look at the log at once.
            let found = fs::read(folder.join(&path)).ok().map(|body| { let etag = format!("\"{}\"", &sha256_bytes(&body)[..16]); (body, etag) });
            let status = match &found { Some((_, etag)) if held == *etag => 304, Some(_) => 200, None => 404 };
            seen.log.lock().unwrap().push(format!("{path} {status}"));
            match (status, found) {
                (304, Some((_, etag))) => write!(stream, "HTTP/1.1 304 Not Modified\r\nETag: {etag}\r\nConnection: close\r\n\r\n").unwrap(),
                (200, Some((body, etag))) => {
                    write!(stream, "HTTP/1.1 200 OK\r\nETag: {etag}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", body.len()).unwrap();
                    stream.write_all(&body).unwrap();
                }
                _ => write!(stream, "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").unwrap(),
            }
        }
    });
    (address, server)
}

#[test]
fn a_library_loads_from_a_folder_with_or_without_an_index() {
    let Some(fixture) = fixture() else { return };
    let source = library::parse_source(&fixture.join("library").to_string_lossy()).unwrap();
    let index = library::load_index(&source).unwrap();
    let slugs: Vec<&str> = index.levels.iter().map(|level| level.slug.as_str()).collect();
    assert_eq!(slugs, ["cleared-song-arena", "kit-song-arena", "stock-song-arena"]);
    assert_eq!(index.levels[1].requires, ["obstacleSet:Hidden", "enemySet:Marines"]);
    assert!(index.levels[2].requires.is_empty());
    assert_eq!(index.levels[2].song.artist, "Nobody");
    assert!(library::read_image(&source, index.levels[2].cover.as_ref().unwrap()).unwrap().starts_with(b"\x89PNG"));

    let copy = tempfile::tempdir().unwrap();
    for slug in &slugs {
        fs::create_dir_all(copy.path().join(slug)).unwrap();
        for name in ["manifest.json", "level.gunkata.zip", "cover.png"] {
            fs::copy(fixture.join("library").join(slug).join(name), copy.path().join(slug).join(name)).unwrap();
        }
    }
    let scanned = library::load_index(&library::Source::Folder(copy.path().to_path_buf())).unwrap();
    assert_eq!(scanned.levels, index.levels);
    assert_eq!(library::load_index(&library::Source::Folder(copy.path().join("kit-song-arena"))).unwrap_err().code, "empty_library");

    // A level shared before the project was renamed: its archive is level.whipfit.zip and its manifest says so.
    let old = copy.path().join("stock-song-arena");
    fs::rename(old.join("level.gunkata.zip"), old.join("level.whipfit.zip")).unwrap();
    let manifest = fs::read_to_string(old.join("manifest.json")).unwrap();
    assert!(manifest.contains("\"level.gunkata.zip\""));
    fs::write(old.join("manifest.json"), manifest.replace("\"level.gunkata.zip\"", "\"level.whipfit.zip\"")).unwrap();
    let source = library::Source::Folder(copy.path().to_path_buf());
    let legacy = library::load_index(&source).unwrap();
    let entry = library::find(&legacy, "stock-song-arena").unwrap();
    assert_eq!(entry.level, "stock-song-arena/level.whipfit.zip");
    let folder = library::prepare_level(&source, entry, copy.path()).unwrap();
    assert_eq!(sha256_file(&folder.join("level.whipfit.zip")).unwrap(), entry.level_sha256);
}

#[test]
fn the_data_folder_of_the_former_name_stays_in_use() {
    let dir = tempfile::tempdir().unwrap();
    let pick = |base: &Path| gunkata_core::platform::pick_data_dir(base, "Gunkata", "WhipFit");
    assert_eq!(pick(dir.path()), dir.path().join("Gunkata"));
    fs::create_dir_all(dir.path().join("WhipFit")).unwrap();
    assert_eq!(pick(dir.path()), dir.path().join("WhipFit"));
    fs::create_dir_all(dir.path().join("Gunkata")).unwrap();
    assert_eq!(pick(dir.path()), dir.path().join("Gunkata"));
}

#[test]
fn a_library_loads_from_a_url_and_downloads_are_checked() {
    let Some(fixture) = fixture() else { return };
    let address = serve(fixture.join("library"));
    let source = library::parse_source(&format!("{address}/index.json")).unwrap();
    let index = library::load_index(&source).unwrap();
    assert_eq!(index.levels.len(), 3);
    let cache = tempfile::tempdir().unwrap();
    let entry = library::find(&index, "stock-song-arena").unwrap();
    let folder = library::prepare_level(&source, entry, cache.path()).unwrap();
    assert_eq!(sha256_file(&folder.join("level.gunkata.zip")).unwrap(), entry.level_sha256);
    assert!(folder.join("manifest.json").is_file());

    let mut tampered = entry.clone();
    tampered.slug = "tampered".into();
    tampered.level_sha256 = "0".repeat(64);
    assert_eq!(library::prepare_level(&source, &tampered, cache.path()).unwrap_err().code, "damaged_level");
    assert_eq!(library::load_index(&library::parse_source(&format!("{address}/missing/index.json")).unwrap()).unwrap_err().code, "fetch_failed");
}

// ---------------------------------------------------------------- install

fn install_world(fixture: &Path) -> World {
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.index_source = fixture.join("library").to_string_lossy().into();
    // What the stand-in helper "reads from the game file": the tests' synthetic sequences.
    fs::write(world.dir.path().join("patcher-sequences"), fixture.join("sequences.json").to_string_lossy().as_bytes()).unwrap();
    world
}

/// The sequence dictionary inside a built level ZIP.
fn dictionary(zip: &Path) -> Vec<u8> {
    let entries = gunkata_core::audio::levelzip::read(&fs::read(zip).unwrap()).unwrap();
    entries.iter().find(|entry| entry.name.ends_with(".pw_seq")).unwrap().content().unwrap()
}

/// Game files the stand-in helper was asked to read sequences from.
fn sequence_reads(world: &World) -> Vec<String> {
    fs::read_to_string(world.dir.path().join("patcher.log.sequences")).unwrap_or_default().lines().map(str::to_string).collect()
}

fn pulls(world: &World) -> usize {
    world.calls().lines().filter(|line| line.contains(" pull ") || line.starts_with("pull ")).count()
}

fn run_install(world: &World, request: &install::Request) -> (gunkata_core::error::Result<install::Installed>, Vec<Progress>) {
    let adb = world.adb();
    run_job(install::steps(request), None, |job| install::install(&world.env, Some(&adb), request, job))
}

#[test]
fn a_stock_level_is_matched_built_pushed_and_verified() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    let (result, progress) = run_install(&world, &request);
    let installed = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    assert!((installed.audio.offset_seconds - 0.25).abs() < 0.004, "{}", installed.audio.offset_seconds);
    assert_eq!(installed.audio.action, "trim_start");
    let on_headset = world.levels().join("zip/Gunkata-stock-song-arena.zip");
    assert_eq!(sha256_file(&on_headset).unwrap(), installed.audio.sha256);
    assert!(fs::metadata(&on_headset).unwrap().len() > 50_000, "the ZIP on the headset carries the audio");
    assert!(installed.message.contains("Remixes > Local"));
    let calls = world.calls();
    assert!(calls.find("am force-stop").unwrap() < calls.find("push").unwrap());
    assert!(progress.iter().any(|p| p.state == "note" && p.detail.contains("Encoding")));

    // The shared level lists sequence names only. The definitions were read from the player's own game file,
    // pulled once for the reading and not kept; the level on the headset has them as a built level does.
    let shared = dictionary(&fixture.join("library/stock-song-arena/level.gunkata.zip"));
    assert!(!String::from_utf8_lossy(&shared).contains("enemyAction"));
    assert_eq!(dictionary(&on_headset), fs::read(fixture.join("built.pw_seq")).unwrap());
    assert_eq!(pulls(&world), 1);
    assert!(progress.iter().any(|p| p.step == 3 && p.state == "note" && p.detail.contains("deleted straight after")));
    assert!(progress.iter().any(|p| p.step == 3 && p.state == "done" && p.detail.contains("stay on this computer")));
    let folder = world.env.data.join("sequences");
    let kept: Vec<String> = fs::read_dir(&folder).unwrap().map(|entry| entry.unwrap().file_name().to_string_lossy().to_string()).collect();
    assert_eq!(kept, ["sequences.json"], "only the sequences stay; the game file is gone");
    let reads = sequence_reads(&world);
    assert_eq!(reads.len(), 1);
    assert!(!Path::new(&reads[0]).exists());
    assert!(!modkit::paths(&world.env.data).backup.exists(), "reading sequences does not make a mod-kit backup");

    // A second install of the same level asks first, then replaces. The sequences are not read again.
    assert_eq!(run_install(&world, &request).0.unwrap_err().code, "already_installed");
    put_level(&world, "Stock Song - Arena", "Stock Song - Arena", "");
    let (again, progress) = run_install(&world, &install::Request { replace_existing: true, ..request.clone() });
    again.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:skipped", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    assert_eq!((pulls(&world), sequence_reads(&world).len()), (1, 1));
    assert!(!world.levels().join("mix/Stock Song - Arena").exists(), "the imported copy is removed so the game imports the new one");
    assert!(on_headset.exists());

    // The headset's storage ignores case, so a copy imported under the same name in other letters is this level too:
    // the game would import the new ZIP into that very folder. It is asked about and replaced like any other copy.
    fs::remove_file(&on_headset).unwrap();
    put_level(&world, "Gunkata-Stock-Song-Arena", "Stock Song - Arena", "");
    assert_eq!(run_install(&world, &request).0.unwrap_err().code, "already_installed");
    run_install(&world, &install::Request { replace_existing: true, ..request.clone() }).0.unwrap();
    let left: Vec<String> = fs::read_dir(world.levels().join("mix")).unwrap().map(|entry| entry.unwrap().file_name().to_string_lossy().to_string()).collect();
    assert!(left.is_empty(), "the copy under the other spelling is gone: {left:?}");
    assert!(on_headset.exists());
}

#[test]
fn the_wrong_song_is_refused_and_nothing_reaches_the_headset() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("wrong.wav"), serial: SERIAL.into(), ..Default::default() };
    let (result, progress) = run_install(&world, &request);
    let error = result.unwrap_err();
    assert_eq!(error.code, "different_recording");
    assert!(error.message.contains("Nothing was written"));
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:failed"]);
    assert!(!world.calls().contains("push"));
    assert_eq!(install::check_audio(&world.env, &fixture.join("library/stock-song-arena"), &fixture.join("wrong.wav")).unwrap_err().code, "different_recording");
    let report = install::check_audio(&world.env, &fixture.join("library/stock-song-arena"), &fixture.join("right.wav")).unwrap();
    assert!(report.ok && report.onset_score > 0.9 && report.action == "trim_start");
}

#[test]
fn a_mod_kit_level_needs_the_patched_game() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let request = install::Request { slug: "kit-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    let (result, _) = run_install(&world, &request);
    let error = result.unwrap_err();
    // Not set up: the window leads into the setup step.
    assert_eq!(error.code, "needs_setup");
    assert!(error.hint.contains("Set up Gunkata on your game") && error.hint.contains("original game file"), "{}", error.hint);
    assert!(!world.calls().contains("push"));

    // An older kit on the game: the level names exactly what is missing, and the update is a re-patch from the backup.
    fs::write(world.dir.path().join("patcher-kit"), "old").unwrap();
    patch(&world, None).0.unwrap();
    let error = run_install(&world, &request).0.unwrap_err();
    assert_eq!(error.code, "needs_kit_update");
    assert_eq!(error.message, "This level needs a newer Gunkata than the one on your game. Missing: Marine enemies.");
    assert!(error.hint.contains("Update Gunkata on your game") && error.hint.contains("0.0.0-old"), "{}", error.hint);
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert_eq!(status.file.features, ["obstacleSet:Hidden", "materials:Flat"]);
    assert!(status.kit_features.contains(&"enemySet:Marines".to_string()));
    fs::remove_file(world.dir.path().join("patcher-kit")).unwrap();
    let backup_before = fs::read(modkit::paths(&world.env.data).backup).unwrap();
    let (updated, progress) = patch(&world, None);
    assert!(updated.unwrap().file.features.contains(&"enemySet:Marines".to_string()));
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:done", "4:done", "5:done", "6:done"], "built again by the newer kit, from the backup");
    assert_eq!(fs::read(modkit::paths(&world.env.data).backup).unwrap(), backup_before);

    patch(&world, None).0.unwrap();
    let before = pulls(&world);
    run_install(&world, &request).0.unwrap();
    assert!(world.levels().join("zip/Gunkata-kit-song-arena.zip").exists());
    // The game on the headset is patched: the sequences came from the backup of the original on this computer.
    assert_eq!(pulls(&world), before);
    assert_eq!(sequence_reads(&world), [modkit::paths(&world.env.data).backup.to_string_lossy().to_string()]);
    assert!(modkit::paths(&world.env.data).backup.is_file(), "the backup is never removed");
    assert_eq!(dictionary(&world.levels().join("zip/Gunkata-kit-song-arena.zip")), fs::read(fixture.join("built.pw_seq")).unwrap());

    restore(&world).0.unwrap();
    // The game went back to its original file (a restore, a reinstall, an update): setup is asked for again.
    assert_eq!(run_install(&world, &install::Request { replace_existing: true, ..request.clone() }).0.unwrap_err().code, "needs_setup");
    run_install(&world, &install::Request { replace_existing: true, ignore_requirements: true, ..request.clone() }).0.unwrap();
}

#[test]
fn a_level_can_be_saved_as_a_zip_without_a_headset() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let target = world.dir.path().join("saved.zip");
    let request = install::Request { slug: "kit-song-arena".into(), audio: fixture.join("right.wav"), save_to: Some(target.clone()), ..Default::default() };
    // Without a headset the app cannot read the player's game, and it says how to get past that.
    let (result, progress) = run_job(install::steps(&request), None, |job| install::install(&world.env, None, &request, job));
    let error = result.unwrap_err();
    assert_eq!(error.code, "no_sequences");
    assert!(error.hint.contains("Connect the headset"));
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert!(!target.exists());
    // Once they have been read (here: by an install to the headset), saving needs no headset.
    let stock = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    run_install(&world, &stock).0.unwrap();
    let calls = world.calls();
    let (result, progress) = run_job(install::steps(&request), None, |job| install::install(&world.env, None, &request, job));
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:done", "4:done", "5:done", "6:done"]);
    assert!(target.is_file());
    assert_eq!(dictionary(&target), fs::read(fixture.join("built.pw_seq")).unwrap());
    assert_eq!(world.calls(), calls, "saving a ZIP does not touch the headset");
}

#[test]
fn sequences_are_read_only_from_a_game_file_the_app_knows() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };

    // A game file the app does not know is not pulled at all.
    let world = install_world(fixture);
    fs::write(world.obb(), b"SOME OTHER GAME FILE").unwrap();
    let (result, progress) = run_install(&world, &request);
    // The ownership check stops it at the headset step; were it to pass, the sequence step refuses the file as well.
    assert_eq!(result.unwrap_err().code, "ownership");
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    let error = gunkata_core::sequences::ensure(&world.env, Some(&world.adb()), &["A".to_string()], &Job::new(&["x"], &AtomicBool::new(false), &|_| {})).unwrap_err();
    assert_eq!(error.code, "unreadable_game_file");
    assert!(error.hint.contains("reinstall Pistol Whip from the store") && error.hint.contains("send the level again"), "it ends in something to do: {}", error.hint);
    assert_eq!(pulls(&world), 0);
    assert!(!world.calls().contains("push"));

    // A file the helper refuses is deleted like any other, and no half-written cache stays.
    let world = install_world(fixture);
    fs::write(world.dir.path().join("patcher-sequences"), "/nonexistent/sequences.json").unwrap();
    let (result, _) = run_install(&world, &request);
    assert_eq!(result.unwrap_err().code, "patcher_failed");
    assert_eq!(fs::read_dir(world.env.data.join("sequences")).unwrap().count(), 0, "neither the game file nor a partial cache is left");
    assert!(!world.calls().contains("push"));

    // A cache that lacks a name the level uses is read again; a level naming a sequence the game does not have is refused.
    let world = install_world(fixture);
    fs::create_dir_all(world.env.data.join("sequences")).unwrap();
    fs::write(world.env.data.join("sequences/sequences.json"), r#"{"version":"0.4","sequences":[{"name":"Other","playerActionLerp":0,"enemySequence":[]}]}"#).unwrap();
    let (result, progress) = run_install(&world, &request);
    result.unwrap();
    assert_eq!(states(&progress)[2], "3:done");
    let cache = gunkata_core::sequences::load(&world.env.data).unwrap();
    assert_eq!(cache.missing(&["__DefaultEnemySequence".to_string(), "NotInTheGame".to_string()]), ["NotInTheGame"]);
    let stub = br#"{"version":"0.4","sequences":[{"name":"NotInTheGame"}]}"#;
    assert_eq!(gunkata_core::sequences::embed("x.pw_seq", stub, &cache).unwrap_err().code, "missing_sequences");
    // Anything but a list of names is refused: the app never passes a definition from a download on to the headset.
    for body in [r#"{"version":"0.4","sequences":[{"name":"A","playerActionLerp":1,"enemySequence":[]}]}"#,
                 r#"{"sequences":[{"name":"A"},{"name":"A"}]}"#, r#"{"sequences":[{"name":"A"}],"extra":1}"#, r#"[]"#, "not json"] {
        assert_eq!(gunkata_core::sequences::stub_names("x.pw_seq", body.as_bytes()).unwrap_err().code, "sequence_data_in_level", "{body}");
    }
}

#[test]
fn a_game_patched_elsewhere_works_without_the_original_on_this_computer() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "kit-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    // The headset was set up from another computer: its game file is a build the app knows, and this computer
    // has neither the backup of the original nor the build, nor the sequences.
    let world = install_world(fixture);
    patch(&world, None).0.unwrap();
    let paths = modkit::paths(&world.env.data);
    let patched = sha256_file(&world.obb()).unwrap();
    for file in [&paths.backup, &paths.built] {
        let mut permissions = fs::metadata(file).unwrap().permissions();
        #[allow(clippy::permissions_set_readonly_false)]
        permissions.set_readonly(false);
        fs::set_permissions(file, permissions).unwrap();
        fs::remove_file(file).unwrap();
    }
    let _ = fs::remove_file(world.dir.path().join("patcher.log.sequences"));

    // Setup sees the game as set up, with the features of the known build, and says where the original is not.
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert_eq!(status.file.kind, "patched");
    assert!(status.file.features.contains(&"enemySet:Marines".to_string()));
    assert!(status.original_elsewhere && !status.backup_present);

    // A level is sent: the patched file is copied from the headset once, read (the helper is told it is a known
    // build), and deleted. Nothing on the headset's game file changes.
    let before = pulls(&world);
    let (result, progress) = run_install(&world, &request);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    assert_eq!(pulls(&world), before + 1);
    assert_eq!(sequence_reads(&world).len(), 1);
    assert!(fs::read_to_string(world.dir.path().join("patcher.log")).unwrap().lines().any(|line| line == "sequences"));
    let kept: Vec<String> = fs::read_dir(world.env.data.join("sequences")).unwrap().map(|entry| entry.unwrap().file_name().to_string_lossy().to_string()).collect();
    assert_eq!(kept, ["sequences.json"], "the copy of the game file is gone; only the sequences stay");
    assert_eq!(sha256_file(&world.obb()).unwrap(), patched);
    assert_eq!(dictionary(&world.levels().join("zip/Gunkata-kit-song-arena.zip")), fs::read(fixture.join("built.pw_seq")).unwrap());
    assert!(!paths.backup.exists(), "a patched file is never kept as the backup of the original");
    // The second send reads nothing again.
    run_install(&world, &install::Request { replace_existing: true, ..request.clone() }).0.unwrap();
    assert_eq!(pulls(&world), before + 1);

    // What needs the original says so, and how to get it: neither message is a dead end.
    let error = patch(&world, None).0.unwrap_err();
    assert_eq!(error.code, "no_original");
    assert!(error.message.contains("already has Gunkata"), "{}", error.message);
    assert!(error.hint.contains("levels can be sent") && error.hint.contains("the computer that set Gunkata up") && error.hint.contains("install it again from the store"), "{}", error.hint);
    let error = restore(&world).0.unwrap_err();
    assert_eq!(error.code, "no_backup");
    assert!(error.hint.contains("the computer that set Gunkata up") && error.hint.contains("install it again from the store"), "{}", error.hint);
    assert_eq!(sha256_file(&world.obb()).unwrap(), patched, "nothing was changed");
}

#[test]
fn the_patched_file_built_here_is_read_without_copying_from_the_headset() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "kit-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    let world = install_world(fixture);
    patch(&world, None).0.unwrap();
    let paths = modkit::paths(&world.env.data);
    let mut permissions = fs::metadata(&paths.backup).unwrap().permissions();
    #[allow(clippy::permissions_set_readonly_false)]
    permissions.set_readonly(false);
    fs::set_permissions(&paths.backup, permissions).unwrap();
    fs::remove_file(&paths.backup).unwrap();
    let before = pulls(&world);
    run_install(&world, &request).0.unwrap();
    assert_eq!(pulls(&world), before);
    assert_eq!(sequence_reads(&world), [paths.built.to_string_lossy().to_string()]);
    assert!(paths.built.is_file());
}

#[test]
fn a_cancelled_send_leaves_nothing_half_made() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    // Cancelled once the level is built: the next step (the copy) does not start, and the built ZIP is removed.
    let adb = world.adb();
    let (result, progress) = run_job(install::steps(&request), Some(6), |job| install::install(&world.env, Some(&adb), &request, job));
    assert_eq!(result.unwrap_err().code, "cancelled");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:failed"]);
    assert_eq!(fs::read_dir(world.env.data.join("builds")).unwrap().count(), 0, "no half-made level stays on this computer");
    assert!(!world.calls().contains("push"));
    assert!(!world.levels().join("zip").join("Gunkata-stock-song-arena.zip").exists());
    // What was finished is kept: the sequences are not read again, and the send goes through.
    let (result, progress) = run_install(&world, &request);
    result.unwrap();
    assert_eq!(states(&progress)[2], "3:skipped");
    assert_eq!(install::HEADSET_STEPS[3..], ["Getting the song", "Checking it is the right recording", "Building the level", "Sending to headset", "Verifying"]);
    // The copy reports how far it is whenever it is measured, and a step's bar is a fraction between 0 and 1.
    assert!(progress.iter().all(|p| p.fraction.is_none_or(|fraction| (0.0..=1.0).contains(&fraction))));
}

#[test]
fn the_window_draws_the_steps_of_a_send_before_the_backend_names_them_and_they_are_the_same() {
    let view = fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("../ui/view.js")).unwrap();
    let list = |name: &str| -> Vec<String> {
        let from = view.find(&format!("const {name} = [")).unwrap();
        let body = &view[from..from + view[from..].find("];").unwrap()];
        body.split('\'').skip(1).step_by(2).map(str::to_string).collect()
    };
    assert_eq!(list("SEND_STAGES"), install::HEADSET_STEPS);
    assert_eq!(list("SAVE_STAGES"), install::SAVE_STEPS);
}

#[test]
fn stages_named_by_linear_work_become_the_steps_of_a_job() {
    use gunkata_core::jobs::{percent_in, Stages};
    assert_eq!(percent_in("Fetching the song: 42.5%"), Some(0.425));
    assert_eq!(percent_in("12.0 of 34.0 MB: 100%"), Some(1.0));
    assert_eq!((percent_in("Encoding Ogg Vorbis"), percent_in("%"), percent_in("300%")), (None, None, None));
    let seen = Mutex::new(Vec::new());
    let report = |progress: Progress| seen.lock().unwrap().push(progress);
    let cancel = AtomicBool::new(false);
    let stages = Stages::new(&["One", "Two", "Three", "Four"], &cancel, &report);
    stages.say("One");
    stages.say("a detail: 50%");
    stages.say("Three");
    let result: gunkata_core::error::Result<()> = Ok(());
    stages.finish(&result);
    let progress = seen.into_inner().unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:done", "4:skipped"]);
    let note = progress.iter().find(|p| p.state == "note").unwrap();
    assert_eq!((note.step, note.label.as_str(), note.fraction), (1, "One", Some(0.5)));
    // A failure marks the stage that was running.
    let seen = Mutex::new(Vec::new());
    let report = |progress: Progress| seen.lock().unwrap().push(progress);
    let stages = Stages::new(&["One", "Two"], &cancel, &report);
    stages.say("One");
    stages.say("Two");
    stages.finish::<()>(&Err(gunkata_core::error::err("x", "It broke.", "")));
    assert_eq!(states(&seen.into_inner().unwrap()), ["1:done", "2:failed"]);
    // The message for a second start never names a control that is not there: the progress strip and its Cancel are always shown.
    let gate = gunkata_core::jobs::Gate::default();
    gate.begin_job().unwrap();
    let busy = gate.begin_job().unwrap_err();
    assert!(busy.hint.contains("top of the window") && busy.hint.contains("Cancel"), "{}", busy.hint);
}

#[test]
fn a_library_that_cannot_be_reached_says_why_and_keeps_showing_the_saved_copy() {
    let Some(fixture) = fixture() else { return };
    let site = tempfile::tempdir().unwrap();
    copy_dir(&fixture.join("library"), site.path());
    let (address, server) = serve_logged(site.path().to_path_buf());
    let source = library::parse_source(&format!("{address}/index.json")).unwrap();
    let cache = tempfile::tempdir().unwrap();
    let empty = tempfile::tempdir().unwrap();

    // With nothing saved, each kind of failure is an error in plain terms that ends in something to do.
    for (status, public, code, says) in [(404u16, true, "library_not_there", "not available at its address yet"), (404, false, "library_not_there", "address in Settings"),
                                         (503, true, "library_server_error", "HTTP 503"), (500, false, "library_server_error", "HTTP 500")] {
        server.status.store(status, Ordering::SeqCst);
        let error = library::load_index_saved(&source, empty.path(), public).err().unwrap();
        assert_eq!(error.code, code);
        assert!(error.message.contains(says), "{}", error.message);
        assert!(error.hint.contains("folder of levels on this computer"), "{}", error.hint);
    }
    server.status.store(0, Ordering::SeqCst);
    server.down.store(true, Ordering::SeqCst);
    let error = library::load_index_saved(&source, empty.path(), true).err().unwrap();
    assert_eq!(error.code, "library_offline");
    assert!(error.message.contains("no connection") && error.hint.contains("try again"), "{} {}", error.message, error.hint);
    server.down.store(false, Ordering::SeqCst);

    // A visit that worked is saved; after that every failure shows the saved copy, with the reason.
    let loaded = library::load_index_saved(&source, cache.path(), true).unwrap();
    assert_eq!((loaded.index.levels.len(), loaded.how, loaded.problem.is_none()), (3, "fresh", true));
    assert_eq!(library::load_index_saved(&source, cache.path(), true).unwrap().how, "unchanged");
    server.status.store(502, Ordering::SeqCst);
    let loaded = library::load_index_saved(&source, cache.path(), true).unwrap();
    assert_eq!((loaded.index.levels.len(), loaded.how), (3, "offline"));
    assert_eq!(loaded.problem.as_ref().unwrap().code, "library_server_error");
    server.status.store(404, Ordering::SeqCst);
    assert_eq!(library::load_index_saved(&source, cache.path(), true).unwrap().problem.unwrap().code, "library_not_there");
    server.status.store(0, Ordering::SeqCst);
    server.down.store(true, Ordering::SeqCst);
    let loaded = library::load_index_saved(&source, cache.path(), true).unwrap();
    assert_eq!((loaded.how, loaded.problem.unwrap().code.as_str()), ("offline", "library_offline"));
    server.down.store(false, Ordering::SeqCst);
    // An answer that is not an index does not replace the saved copy.
    let good = fs::read(site.path().join("index.json")).unwrap();
    fs::write(site.path().join("index.json"), b"<html>moved</html>").unwrap();
    let loaded = library::load_index_saved(&source, cache.path(), true).unwrap();
    assert_eq!((loaded.index.levels.len(), loaded.how, loaded.problem.unwrap().code.as_str()), (3, "offline", "bad_index"));
    fs::write(site.path().join("index.json"), good).unwrap();
    assert_eq!(library::load_index_saved(&source, cache.path(), true).unwrap().how, "unchanged");
    // A folder on this computer is read as before.
    let folder = library::parse_source(&fixture.join("library").to_string_lossy()).unwrap();
    assert_eq!(library::load_index_saved(&folder, cache.path(), false).unwrap().how, "fresh");
}

// ---------------------------------------------------------------- the library, kept and asked about

fn copy_dir(from: &Path, to: &Path) {
    fs::create_dir_all(to).unwrap();
    for entry in fs::read_dir(from).unwrap() {
        let entry = entry.unwrap();
        if entry.path().is_dir() {
            copy_dir(&entry.path(), &to.join(entry.file_name()));
        } else {
            fs::copy(entry.path(), to.join(entry.file_name())).unwrap();
        }
    }
}

#[test]
fn the_index_is_fetched_once_and_then_only_asked_about() {
    let Some(fixture) = fixture() else { return };
    let site = tempfile::tempdir().unwrap();
    copy_dir(&fixture.join("library"), site.path());
    fs::copy(fixture.join("ratings.json"), site.path().join("ratings.json")).unwrap();
    let (address, server) = serve_logged(site.path().to_path_buf());
    let source = library::parse_source(&format!("{address}/index.json")).unwrap();
    let cache = tempfile::tempdir().unwrap();

    let (index, how) = library::load_index_cached(&source, Some(cache.path())).unwrap();
    assert_eq!((index.levels.len(), how), (3, "fresh"));
    let (again, how) = library::load_index_cached(&source, Some(cache.path())).unwrap();
    assert_eq!((again.levels.len(), how), (3, "unchanged"));
    assert_eq!(*server.log.lock().unwrap(), ["index.json 200", "index.json 304"]);

    // What the library page sorts, filters and shows comes with the index: no request per level.
    let stock = library::find(&index, "stock-song-arena").unwrap();
    assert_eq!(stock.source_url(), Some("https://example.org/watch?v=charted"));
    assert_eq!((stock.tags.clone(), stock.added.as_deref(), stock.audio_included), (vec!["arena".to_string()], Some("2026-11-01"), false));
    assert!(stock.workout.is_some());
    let cleared = library::find(&index, "cleared-song-arena").unwrap();
    assert!(cleared.audio_included && cleared.audio_licence.as_deref() == Some("own work") && cleared.audio.is_some());

    // Ratings are one static file beside the index. A thread that is not a GitHub issue is not offered.
    let ratings = library::load_ratings(&source, Some(cache.path()));
    assert_eq!(ratings.levels["stock-song-arena"], library::Rating { average: Some(4.25), count: 4, thread: "https://github.com/o/r/issues/7".into() });
    assert_eq!((ratings.levels["kit-song-arena"].average, ratings.levels["kit-song-arena"].count), (None, 0));
    assert!(!ratings.levels.contains_key("cleared-song-arena"));
    library::load_ratings(&source, Some(cache.path()));
    assert_eq!(server.log.lock().unwrap()[2..], ["ratings.json 200", "ratings.json 304"]);

    // A changed index is fetched again; with the network gone the kept copy is used and says so.
    let text = fs::read_to_string(site.path().join("index.json")).unwrap();
    fs::write(site.path().join("index.json"), text.replace("\"Gunkata levels\"", "\"Changed\"")).unwrap();
    let (changed, how) = library::load_index_cached(&source, Some(cache.path())).unwrap();
    assert_eq!((changed.title.as_str(), how), ("Changed", "fresh"));
    server.down.store(true, Ordering::SeqCst);
    let (kept, how) = library::load_index_cached(&source, Some(cache.path())).unwrap();
    assert_eq!((kept.title.as_str(), how), ("Changed", "offline"));
    assert_eq!(library::load_index_cached(&source, Some(tempfile::tempdir().unwrap().path())).unwrap_err().code, "fetch_failed");
    server.down.store(false, Ordering::SeqCst);

    // A level that hosts cleared audio brings it along, checked against the index like the level.
    let levels = tempfile::tempdir().unwrap();
    let folder = library::prepare_level(&source, cleared, levels.path()).unwrap();
    let name = cleared.audio.as_deref().unwrap().rsplit('/').next().unwrap();
    assert_eq!(Some(sha256_file(&folder.join(name)).unwrap()), cleared.audio_sha256);
    let mut tampered = cleared.clone();
    tampered.slug = "tampered".into();
    tampered.audio_sha256 = Some("0".repeat(64));
    assert_eq!(library::prepare_level(&source, &tampered, levels.path()).unwrap_err().code, "damaged_level");
}

#[test]
fn only_plain_https_links_and_github_threads_are_ever_opened() {
    for good in ["https://www.youtube.com/watch?v=abc_DEF-123", "https://youtu.be/abc", "https://example.org:8443/a?b=c#d"] {
        assert_eq!(library::link_problem(good), None, "{good}");
    }
    for bad in ["http://example.org/a", "javascript:alert(1)", "https://", "https://user:pw@example.org/a", "https://exa mple.org/a", "file:///etc/passwd",
                "https://localhost/a", "example.org/a", "https://EXAMPLE.org/a", ""] {
        assert!(library::link_problem(bad).is_some(), "{bad}");
    }
    assert!(library::thread_ok("https://github.com/owner/repo/issues/12"));
    for bad in ["https://github.com/owner/repo/issues/12/../x", "https://github.com.evil.example/o/r/issues/1", "https://github.com/o/r/pull/1", "https://github.com/o/r/issues/"] {
        assert!(!library::thread_ok(bad), "{bad}");
    }
    let entry = library::LevelEntry { slug: "stock-song-arena".into(), ..Default::default() };
    let web = library::Source::Url { index: "https://o.github.io/r/index.json".into(), base: "https://o.github.io/r/".into() };
    assert_eq!(library::page_url(&web, &entry).as_deref(), Some("https://o.github.io/r/index.html#stock-song-arena"));
    assert_eq!(library::page_url(&library::Source::Folder("/x".into()), &entry), None);
    assert!(submit::repository_ok("mikecerisano/gunkata-levels") && !submit::repository_ok("a/b/c") && !submit::repository_ok("a b/c"));
}

// ---------------------------------------------------------------- the song helper (a fake; nothing is downloaded)

/// A program that answers like yt-dlp and copies local files (tests/fake_ytdlp.py). Returns its path.
fn fake_ytdlp(world: &World, fixture: &Path, name: &str, version: &str) -> PathBuf {
    let tests = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests");
    let path = program(world.dir.path(), name);
    script(&path, serde_json::json!({ "run": [python(), text(&tests.join("fake_ytdlp.py"))],
        "env": { "FAKE_YTDLP_LOG": text(&world.dir.path().join("ytdlp.log")), "FAKE_YTDLP_VERSION": version,
                 "FAKE_YTDLP_RIGHT": text(&fixture.join("right.wav")), "FAKE_YTDLP_WRONG": text(&fixture.join("wrong.wav")) } }));
    path
}

/// The addresses the fake helper was asked to fetch.
fn fetches(world: &World) -> Vec<String> {
    fs::read_to_string(world.dir.path().join("ytdlp.log")).unwrap_or_default().lines().filter(|line| *line != "--version")
        .map(|line| line.rsplit(' ').next().unwrap().to_string()).collect()
}

/// A world whose library is a copy of the fixture's with every level's link set to `url`, and a fake helper in Settings.
fn song_world(fixture: &Path, url: &str) -> World {
    let mut world = install_world(fixture);
    let library = world.dir.path().join("library");
    copy_dir(&fixture.join("library"), &library);
    let index = fs::read_to_string(library.join("index.json")).unwrap();
    assert!(index.contains("https://example.org/watch?v=charted"));
    fs::write(library.join("index.json"), index.replace("https://example.org/watch?v=charted", url)).unwrap();
    world.env.settings.index_source = library.to_string_lossy().into();
    world.env.settings.ytdlp_path = fake_ytdlp(&world, fixture, "yt-dlp-fake", "2026.11.01").to_string_lossy().into();
    world
}

#[test]
fn the_helper_is_installed_from_its_release_only_when_the_checksum_matches() {
    let Some(fixture) = fixture() else { return };
    let mut world = World::new(Some("1.6.0.2"));
    assert_eq!(fetcher::asset_for("macos", "aarch64"), Some("yt-dlp_macos"));
    assert_eq!(fetcher::asset_for("windows", "x86_64"), Some("yt-dlp.exe"));
    assert_eq!(fetcher::asset_for("linux", "x86_64"), Some("yt-dlp_linux"));
    assert_eq!(fetcher::asset_for("linux", "aarch64"), Some("yt-dlp_linux_aarch64"));
    assert_eq!(fetcher::asset_for("freebsd", "x86_64"), None);
    assert_eq!(fetcher::RELEASE_BASE, "https://github.com/yt-dlp/yt-dlp/releases/latest/download");
    let sums = "aaaa  other\n0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef  yt-dlp_macos\nnot a line\n";
    assert_eq!(fetcher::listed_sum(sums, "yt-dlp_macos").as_deref(), Some("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"));
    assert_eq!(fetcher::listed_sum(sums, "yt-dlp.exe"), None);
    assert_eq!(fetcher::listed_sum(sums, "other"), None, "a short hash is not a hash");

    // A stand-in for the project's release page: the program and the sums file, on a local port.
    let asset = fetcher::asset_name().expect("the test machine is one yt-dlp publishes for");
    let release = tempfile::tempdir().unwrap();
    let program = fs::read(fake_ytdlp(&world, fixture, "release-v1", "2026.11.01")).unwrap();
    fs::write(release.path().join(asset), &program).unwrap();
    let (address, server) = serve_logged(release.path().to_path_buf());
    world.env.settings.ytdlp_release_base = address;
    world.env.settings.ytdlp_path = String::new();
    let own = fetcher::own_path(&world.env.data);
    assert!(own.starts_with(&world.env.data), "the helper lives in the data folder, not in the app");

    // No sums file, a sums file without this program, and a wrong sum: nothing is kept.
    assert_eq!(fetcher::install(&world.env, &|_| {}).unwrap_err().code, "helper_download_failed");
    fs::write(release.path().join("SHA2-256SUMS"), format!("{}  some-other-file\n", sha256_bytes(&program))).unwrap();
    assert_eq!(fetcher::install(&world.env, &|_| {}).unwrap_err().code, "helper_download_failed");
    fs::write(release.path().join("SHA2-256SUMS"), format!("{}  {asset}\n", "0".repeat(64))).unwrap();
    let error = fetcher::install(&world.env, &|_| {}).unwrap_err();
    assert_eq!(error.code, "helper_checksum");
    assert!(!own.exists() && !own.with_extension("part").exists());

    // The right sum: installed, runnable, and reported as the app's own copy.
    fs::write(release.path().join("SHA2-256SUMS"), format!("{}  {asset}\n", sha256_bytes(&program))).unwrap();
    let said = Mutex::new(Vec::new());
    // Stopped before it is done: nothing is kept.
    let stop = AtomicBool::new(true);
    assert_eq!(fetcher::install_with(&world.env, Some(&stop), &|_| {}).unwrap_err().code, "cancelled");
    assert!(!own.exists());
    let status = fetcher::install(&world.env, &|text| said.lock().unwrap().push(text.to_string())).unwrap();
    assert!(status.found && status.managed && status.version == "2026.11.01");
    // The stages it names are the steps the window shows; the rest is detail (the size and a percentage for the bar).
    assert!(fetcher::INSTALL_STAGES.iter().all(|stage| said.lock().unwrap().iter().any(|line| line == stage)), "{:?}", said.lock().unwrap());
    assert_eq!(fs::read(&own).unwrap(), program);
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(fs::metadata(&own).unwrap().permissions().mode() & 0o777, 0o755);
    }
    assert!(said.lock().unwrap().iter().any(|line| line.contains("Downloading")));
    assert_eq!(fetcher::status(&world.env), status);
    assert!(server.log.lock().unwrap().iter().all(|line| line.starts_with("SHA2-256SUMS") || line.starts_with(asset)), "only the two release files are asked for");

    // Updating fetches the current release again, checked the same way. Removing deletes only the app's copy.
    let newer = fs::read(fake_ytdlp(&world, fixture, "release-v2", "2026.12.24")).unwrap();
    fs::write(release.path().join(asset), &newer).unwrap();
    assert_eq!(fetcher::update(&world.env, &|_| {}).unwrap_err().code, "helper_checksum", "the sums file still lists the old program");
    assert_eq!(fs::read(&own).unwrap(), program, "a failed update leaves the working copy");
    fs::write(release.path().join("SHA2-256SUMS"), format!("{}  {asset}\n", sha256_bytes(&newer))).unwrap();
    assert_eq!(fetcher::update(&world.env, &|_| {}).unwrap().version, "2026.12.24");
    assert!(fetcher::remove(&world.env).unwrap());
    assert!(!own.exists() && !fetcher::remove(&world.env).unwrap());

    // A yt-dlp the user installed is used as it is, and is theirs to update and to remove.
    let theirs = fake_ytdlp(&world, fixture, "their-yt-dlp", "2025.01.01");
    world.env.settings.ytdlp_path = theirs.to_string_lossy().into();
    let status = fetcher::status(&world.env);
    assert!(status.found && !status.managed && status.version == "2025.01.01");
    assert_eq!(fetcher::update(&world.env, &|_| {}).unwrap_err().code, "helper_not_ours");
    assert!(!fetcher::remove(&world.env).unwrap() && theirs.exists());
}

#[test]
fn a_song_is_fetched_once_into_a_cache_the_user_can_clear() {
    let Some(fixture) = fixture() else { return };
    let world = song_world(fixture, "https://example.org/right");
    let notes = Mutex::new(Vec::new());
    let file = fetcher::fetch(&world.env, "https://example.org/right", None, &|text| notes.lock().unwrap().push(text.to_string())).unwrap();
    assert!(file.starts_with(fetcher::cache_dir(&world.env.data)) && file.extension().unwrap() == "wav");
    assert_eq!(fs::read(&file).unwrap(), fs::read(fixture.join("right.wav")).unwrap());
    assert!(notes.lock().unwrap().iter().any(|note| note.contains("Fetching the song") && note.contains('%')));
    assert_eq!(fetcher::fetch(&world.env, "https://example.org/right", None, &|_| {}).unwrap(), file);
    assert_eq!(fetches(&world), ["https://example.org/right"], "the second time the kept copy is used");
    let (bytes, files) = fetcher::cache_size(&world.env.data);
    assert_eq!((bytes, files), (fs::metadata(&file).unwrap().len(), 1));

    // What the helper is asked for: one item, audio only, into the cache, the address last and after "--".
    let args = fetcher::arguments("https://example.org/right", Path::new("/cache"), "key");
    assert_eq!(&args[args.len() - 2..], ["--", "https://example.org/right"]);
    for wanted in ["--no-playlist", "--ignore-config", "--format", "--max-filesize"] {
        assert!(args.iter().any(|arg| arg == wanted), "{wanted}");
    }
    assert!(args[args.iter().position(|arg| arg == "--format").unwrap() + 1].split('/').all(|choice| choice.starts_with("bestaudio")), "never a file with pictures");

    // Each way it can fail is said for what it is, and leaves nothing behind.
    for (kind, code) in [("dead", "link_dead"), ("outdated", "helper_outdated"), ("offline", "no_network"), ("noformat", "no_audio_format"),
                         ("huge", "no_audio_format"), ("odd", "fetch_failed")] {
        let error = fetcher::fetch(&world.env, &format!("https://example.org/{kind}"), None, &|_| {}).unwrap_err();
        assert_eq!(error.code, code, "{kind}: {}", error.message);
        assert!(!error.hint.is_empty());
    }
    assert!(fetcher::classify("ERROR: something nobody has seen before").message.contains("nobody has seen"));
    assert_eq!(fetcher::fetch(&world.env, "http://example.org/right", None, &|_| {}).unwrap_err().code, "link_dead");
    assert_eq!(fetcher::fetch(&world.env, "https://example.org/x --exec evil", None, &|_| {}).unwrap_err().code, "link_dead");
    assert_eq!(fetcher::cache_size(&world.env.data).1, 1);
    fetcher::clear_cache(&world.env.data).unwrap();
    assert_eq!(fetcher::cache_size(&world.env.data), (0, 0));

    // Without a helper nothing is run and the refusal says so.
    let mut bare = song_world(fixture, "https://example.org/right");
    bare.env.settings.ytdlp_path = bare.dir.path().join("no-yt-dlp").to_string_lossy().into();
    assert_eq!(fetcher::fetch(&bare.env, "https://example.org/right", None, &|_| {}).unwrap_err().code, "no_helper");
    assert!(fetches(&bare).is_empty());
}

fn plan(world: &World, slug: &str) -> install::SongPlan {
    let source = library::parse_source(world.env.library_source()).unwrap();
    let index = library::load_index(&source).unwrap();
    install::song_plan(&world.env, library::find(&index, slug).unwrap())
}

#[test]
fn sending_a_level_fetches_its_song_and_installs_in_one_go() {
    let Some(fixture) = fixture() else { return };
    let world = song_world(fixture, "https://example.org/right");
    // No file is chosen: the request names the level and the headset, nothing else.
    let request = install::Request { slug: "stock-song-arena".into(), serial: SERIAL.into(), ..Default::default() };
    let before = plan(&world, "stock-song-arena");
    assert_eq!((before.mode.as_str(), before.source_url.as_str(), before.helper_found), ("fetch", "https://example.org/right", true));
    let (result, progress) = run_install(&world, &request);
    let installed = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    assert_eq!(installed.song_origin, "fetched");
    assert_eq!(installed.audio.action, "trim_start");
    assert!(progress.iter().any(|p| p.step == 4 && p.label == "Getting the song" && p.state == "note" && p.detail.contains("Fetching the song")));
    assert!(world.levels().join("zip/Gunkata-stock-song-arena.zip").exists());
    assert_eq!(fetches(&world), ["https://example.org/right"]);

    // The fetched song is kept: the next send of a level on the same link does not fetch.
    assert_eq!(plan(&world, "stock-song-arena").mode, "cache");
    let (again, progress) = run_install(&world, &install::Request { replace_existing: true, ..request.clone() });
    assert_eq!(again.unwrap().song_origin, "cache");
    assert_eq!(states(&progress)[3], "4:skipped");
    assert_eq!(fetches(&world).len(), 1);
}

#[test]
fn without_a_helper_the_app_asks_and_a_chosen_file_is_remembered() {
    let Some(fixture) = fixture() else { return };
    let mut world = song_world(fixture, "https://example.org/right");
    let helper = std::mem::replace(&mut world.env.settings.ytdlp_path, world.dir.path().join("no-yt-dlp").to_string_lossy().into());
    let request = install::Request { slug: "stock-song-arena".into(), serial: SERIAL.into(), ..Default::default() };
    let asked = plan(&world, "stock-song-arena");
    assert_eq!((asked.mode.as_str(), asked.helper_found, asked.source_url.as_str()), ("ask", false, "https://example.org/right"));
    let (result, progress) = run_install(&world, &request);
    assert_eq!(result.unwrap_err().code, "need_song");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:failed"]);
    assert!(!world.calls().contains("push"));

    // "I'll always add files myself": the helper is not used even when there is one.
    world.env.settings.ytdlp_path = helper;
    world.env.settings.song_choice = "manual".into();
    assert_eq!(plan(&world, "stock-song-arena").mode, "ask");
    assert_eq!(run_install(&world, &request).0.unwrap_err().code, "need_song");
    assert!(fetches(&world).is_empty());

    // A file chosen by hand works as it always did, and is remembered for that level.
    let by_hand = install::Request { audio: fixture.join("right.wav"), ..request.clone() };
    assert_eq!(run_install(&world, &by_hand).0.unwrap().song_origin, "file");
    let remembered = plan(&world, "stock-song-arena");
    assert_eq!((remembered.mode.as_str(), remembered.file.as_str()), ("remembered", fixture.join("right.wav").to_str().unwrap()));
    let (again, progress) = run_install(&world, &install::Request { replace_existing: true, ..request.clone() });
    assert_eq!(again.unwrap().song_origin, "remembered");
    assert_eq!(states(&progress)[3], "4:skipped");
    assert_eq!(plan(&world, "kit-song-arena").mode, "ask", "the choice is per level");
}

#[test]
fn a_link_that_is_dead_or_gives_another_recording_says_so() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "stock-song-arena".into(), serial: SERIAL.into(), ..Default::default() };

    let world = song_world(fixture, "https://example.org/wrong");
    let (result, progress) = run_install(&world, &request);
    let error = result.unwrap_err();
    assert_eq!(error.code, "fetched_different_recording");
    assert!(error.message.contains("different recording") && !error.message.contains("match"), "plain words first: {}", error.message);
    assert!(error.hint.contains("Rhythm match") && error.hint.contains("yourself"), "the fingerprint figures come with the failure: {}", error.hint);
    // The fetched file is checked while the song is being had (so that a backup link could be tried), so the song step fails.
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:failed"]);
    assert!(!world.calls().contains("push"));
    assert_eq!(fetcher::cache_size(&world.env.data).1, 0, "the wrong recording is not kept");
    // The file fallback still works for that level.
    run_install(&world, &install::Request { audio: fixture.join("right.wav"), ..request.clone() }).0.unwrap();

    for (kind, code) in [("dead", "link_dead"), ("outdated", "helper_outdated"), ("offline", "no_network")] {
        let world = song_world(fixture, &format!("https://example.org/{kind}"));
        let (result, progress) = run_install(&world, &request);
        assert_eq!(result.unwrap_err().code, code);
        assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:failed"]);
        assert!(!world.calls().contains("push"));
    }
}

/// A song world whose levels have `primary` as their link and `backups` as their backup links.
fn backup_world(fixture: &Path, primary: &str, backups: &[&str]) -> World {
    let world = song_world(fixture, primary);
    let path = Path::new(&world.env.settings.index_source).join("index.json");
    let mut index: serde_json::Value = serde_json::from_str(&fs::read_to_string(&path).unwrap()).unwrap();
    for level in index["levels"].as_array_mut().unwrap() {
        level["backup_sources"] = backups.iter().map(|url| serde_json::json!({ "kind": "link", "url": url })).collect();
    }
    fs::write(&path, serde_json::to_vec_pretty(&index).unwrap()).unwrap();
    world
}

#[test]
fn a_link_blocked_in_this_country_falls_back_to_a_backup_link_and_says_which_one_worked() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "stock-song-arena".into(), serial: SERIAL.into(), ..Default::default() };
    let world = backup_world(fixture, "https://example.org/blocked", &["https://example.net/right2"]);
    let planned = plan(&world, "stock-song-arena");
    assert_eq!((planned.mode.as_str(), planned.source_url.as_str()), ("fetch", "https://example.org/blocked"));
    assert_eq!(planned.backup_urls, ["https://example.net/right2"]);
    assert_eq!(planned.recording, "Nobody - Stock Song, 0:20 long");
    let (result, progress) = run_install(&world, &request);
    let installed = result.unwrap();
    assert_eq!(installed.song_origin, "fetched");
    assert_eq!(fetches(&world), ["https://example.org/blocked", "https://example.net/right2"]);
    assert!(installed.note.starts_with("The song came from backup link 1 (https://example.net/right2): https://example.org/blocked did not give it here."), "{}", installed.note);
    assert!(progress.iter().any(|p| p.step == 4 && p.detail.contains("backup link 1")), "the song step says where it came from");
    assert!(progress.iter().any(|p| p.step == 5 && p.state == "done" && p.detail.starts_with("It is the right recording")), "the check says it is the right recording");
    assert!(world.calls().contains("push"));

    // Kept from that fetch: the next send uses it without fetching anything, the blocked link included.
    assert_eq!(plan(&world, "stock-song-arena").mode, "cache");
    let (again, _) = run_install(&world, &install::Request { replace_existing: true, ..request.clone() });
    assert_eq!(again.unwrap().song_origin, "cache");
    assert_eq!(fetches(&world).len(), 2);

    // Alone, a link blocked here says so, and the player is told how to get the song another way.
    let world = song_world(fixture, "https://example.org/blocked");
    let error = run_install(&world, &request).0.unwrap_err();
    assert_eq!(error.code, "region_blocked");
    assert_eq!(error.message, "The video is not available in your country.");
    assert!(error.hint.contains("https://example.org/blocked") && error.hint.contains("Nobody - Stock Song, 0:20 long")
            && error.hint.contains("Gunkata recognises the right recording"), "{}", error.hint);
}

#[test]
fn a_link_that_gives_another_recording_is_passed_over_for_a_backup_that_matches() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "stock-song-arena".into(), serial: SERIAL.into(), ..Default::default() };
    let world = backup_world(fixture, "https://example.org/wrong", &["https://example.org/wrong2", "https://example.org/right2"]);
    let (result, _) = run_install(&world, &request);
    let installed = result.unwrap();
    assert_eq!(fetches(&world), ["https://example.org/wrong", "https://example.org/wrong2", "https://example.org/right2"]);
    assert!(installed.note.starts_with("The song came from backup link 2 (https://example.org/right2): https://example.org/wrong, https://example.org/wrong2 did not give it here."), "{}", installed.note);
    // Only the matching recording is kept; the others are never used.
    assert_eq!(fetcher::cache_size(&world.env.data).1, 1);
    assert!(fetcher::cached(&world.env.data, "https://example.org/right2").is_some());
    assert!(fetcher::cached(&world.env.data, "https://example.org/wrong").is_none());
}

#[test]
fn when_no_link_gives_the_song_the_failure_lists_every_link_and_the_way_round_it() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "stock-song-arena".into(), serial: SERIAL.into(), ..Default::default() };
    let world = backup_world(fixture, "https://example.org/blocked", &["https://example.org/dead", "https://example.net/wrong2"]);
    let (result, progress) = run_install(&world, &request);
    let error = result.unwrap_err();
    assert_eq!(error.code, "fetch_failed");
    assert_eq!(error.message, "The song could not be had from any of this level's 3 links.");
    for line in ["The level's link, https://example.org/blocked: The video is not available in your country.",
                 "Backup link 1, https://example.org/dead: The link this level was built with no longer leads to the song.",
                 "Backup link 2, https://example.net/wrong2: It gave a different recording",
                 "The video may not be available in your country",
                 "You can get the song yourself, anywhere you like, and choose the file: this level needs Nobody - Stock Song, 0:20 long."] {
        assert!(error.hint.contains(line), "{line}: {}", error.hint);
    }
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:failed"]);
    assert!(!world.calls().contains("push"));
    assert_eq!(fetcher::cache_size(&world.env.data).1, 0, "nothing that did not match is kept");
    // The player's own file still works, and is said to be the right recording.
    let (own, progress) = run_install(&world, &install::Request { audio: fixture.join("right.wav"), ..request.clone() });
    assert_eq!(own.unwrap().song_origin, "file");
    assert!(progress.iter().any(|p| p.step == 5 && p.detail.starts_with("It is the right recording")));
    // A file of another recording is refused with both lengths.
    let wrong = run_install(&world, &install::Request { audio: fixture.join("wrong.wav"), replace_existing: true, ..request.clone() }).0.unwrap_err();
    assert_eq!(wrong.code, "different_recording");
    assert!(wrong.message.contains("Yours is 0:20, the level needs 0:20."), "{}", wrong.message);
}

#[test]
fn the_version_a_level_was_sent_as_is_listed_with_it_and_forgotten_when_it_is_gone() {
    use gunkata_core::target::Target;
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let adb = world.adb();
    let quest = gunkata_core::target::Quest { adb: &adb };
    // A level copied there by hand (or by an app from before the record) has no known version.
    put_level(&world, "Gunkata-stock-song-arena", "Stock Song - Arena", "");
    let listed = quest.list_installed(&world.env).unwrap();
    assert_eq!(listed.iter().map(|level| level.version.as_str()).collect::<Vec<_>>(), [""]);
    assert!(listed[0].arrived.is_some(), "the imported folder's time is read");
    // Sent by this app: the library's version is remembered for this headset and listed.
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), replace_existing: true, ..Default::default() };
    run_install(&world, &request).0.unwrap();
    let listed = quest.list_installed(&world.env).unwrap();
    assert_eq!(listed.iter().map(|level| (level.name.as_str(), level.version.as_str())).collect::<Vec<_>>(), [("Gunkata-stock-song-arena.zip", "1.0.0")]);
    // When it arrived is read from the headset's folder (the ZIP waiting for import here), for copies with no record.
    let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_secs() as i64;
    assert!(listed[0].arrived.is_some_and(|arrived| (now - arrived).abs() < 600), "{:?}", listed[0].arrived);
    assert_eq!(gunkata_core::versions::load(&world.env.data, SERIAL).levels["gunkata-stock-song-arena"].slug, "stock-song-arena");
    // Removed (in the game, or on the Installed page): the record goes with it at the next look.
    device::remove_level(&adb, "Gunkata-stock-song-arena.zip", "zip").unwrap();
    assert!(quest.list_installed(&world.env).unwrap().is_empty());
    assert!(gunkata_core::versions::load(&world.env.data, SERIAL).levels.is_empty());
    put_level(&world, "Gunkata-stock-song-arena", "Stock Song - Arena", "");
    assert_eq!(quest.list_installed(&world.env).unwrap()[0].version, "", "a copy put back by other means is not given the old version");
}

#[test]
fn backup_links_are_read_from_the_manifest_and_left_out_of_an_index_without_them() {
    let manifest = serde_json::json!({ "format": library::FORMAT, "slug": "a", "title": "A", "duration_seconds": 285.2, "song": { "title": "Song", "artist": "Band" },
        "source": { "kind": "link", "url": "https://example.org/a" }, "release": "Album version",
        "backup_sources": [{ "kind": "link", "url": "https://example.org/b", "start_offset_hint": 2.5 }, { "kind": "link", "url": "https://example.org/a" },
                           { "kind": "link", "url": "http://example.org/c" }, { "kind": "link", "url": "https://example.net/d" }],
        "files": { "level": "level.gunkata.zip", "level_sha256": "0".repeat(64) } });
    let entry = library::entry_from_manifest("a", &manifest).unwrap();
    assert_eq!(entry.source_links().iter().map(|link| link.url.as_str()).collect::<Vec<_>>(), ["https://example.org/a", "https://example.org/b", "https://example.net/d"],
               "the primary first; repeats and plain http left out");
    assert_eq!(entry.source_links()[1].start_offset_hint, Some(2.5));
    assert_eq!(entry.recording_line(), "Band - Song, 4:45 long (Album version)");
    let written = serde_json::to_value(&entry).unwrap();
    assert!(written.get("backup_sources").is_some() && written.get("release").is_some());
    // A level without them: no such keys at all, so what older apps read is unchanged.
    let plain = library::entry_from_manifest("a", &serde_json::json!({ "format": library::FORMAT, "slug": "a", "title": "A", "files": { "level": "l.zip", "level_sha256": "0".repeat(64) } })).unwrap();
    let written = serde_json::to_value(&plain).unwrap();
    assert!(written.get("backup_sources").is_none() && written.get("release").is_none());
    assert!(plain.source_links().is_empty());
    assert_eq!(plain.recording_line(), "the song");
}

#[test]
fn a_level_with_cleared_audio_installs_with_no_fetch_and_no_file() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    assert_eq!(plan(&world, "cleared-song-arena").mode, "included");
    let request = install::Request { slug: "cleared-song-arena".into(), serial: SERIAL.into(), ..Default::default() };
    let (result, progress) = run_install(&world, &request);
    let installed = result.unwrap();
    assert_eq!(installed.song_origin, "included");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:skipped", "5:done", "6:done", "7:done", "8:done"]);
    assert!(installed.audio.offset_seconds.abs() < 0.08, "an encoder's delay at most: {}", installed.audio.offset_seconds);
    assert!(fs::metadata(world.levels().join("zip/Gunkata-cleared-song-arena.zip")).unwrap().len() > 50_000);
    assert!(fetches(&world).is_empty());
}

// ---------------------------------------------------------------- submitting a level

/// The share helper for tests: the real tools/share_level.py, with the preview drawing stood in for.
fn share_helper(world: &World, preview: Option<&Path>) -> String {
    let tests = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests");
    let path = program(world.dir.path(), if preview.is_some() { "gunkata-share" } else { "gunkata-share-bare" });
    script(&path, serde_json::json!({ "run": [python(), text(&tests.join("fake_share.py"))],
        "env": { "FAKE_SHARE_PREVIEW": preview.map(text).unwrap_or_default() } }));
    path.to_string_lossy().into()
}

fn zip_names(path: &Path) -> Vec<String> {
    gunkata_core::audio::levelzip::read(&fs::read(path).unwrap()).unwrap().into_iter().map(|entry| entry.name).collect()
}

#[test]
fn a_built_level_becomes_one_checked_submission_file() {
    let Some(fixture) = fixture() else { return };
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.share_helper = share_helper(&world, Some(&fixture.join("preview.png")));
    let draft = submit::Draft { level_zip: fixture.join("built-kit.zip"), source_url: "https://www.youtube.com/watch?v=abc123".into(),
                                song_title: "Kit Song".into(), artist: "Nobody & Co".into(), mapper: "Tester".into(), description: "Two lines.\nOf text.".into(),
                                tags: vec!["Neon Grid".into()], ..Default::default() };
    let described = submit::describe(&draft.level_zip).unwrap();
    assert_eq!((described.title.as_str(), described.song_title.as_str(), described.artist.as_str()), ("Kit Song - Arena", "Kit Song", "Nobody"));
    assert!((described.seconds - 20.0).abs() < 0.1);

    // The app checks that the level uses only the game's own enemy movements, so it needs to have read them.
    assert_eq!(submit::prepare(&world.env, &draft, None, &|_| {}).unwrap_err().code, "no_sequences");
    fs::create_dir_all(world.env.data.join("sequences")).unwrap();
    fs::copy(fixture.join("sequences.json"), world.env.data.join("sequences/sequences.json")).unwrap();

    let stages = Mutex::new(Vec::new());
    let made = submit::prepare(&world.env, &draft, None, &|text| stages.lock().unwrap().push(text.to_string())).unwrap();
    assert!(made.ok, "{:?}", made.problems);
    assert_eq!((made.slug.as_str(), made.title.as_str()), ("kit-song-arena", "Kit Song - Arena"));
    let file = Path::new(&made.file);
    assert_eq!(file.file_name().unwrap(), "kit-song-arena.gunkata-submission.zip");
    // The file is written where the person will look for it, not in the hidden data folder; the app may show it there.
    assert_eq!(file.parent().unwrap(), world.env.downloads);
    assert!(!world.env.data.join("submissions/kit-song-arena.gunkata-submission.zip").exists());
    assert!(gunkata_core::platform::may_reveal(file, &world.env.data, &world.env.downloads));
    assert!(gunkata_core::platform::may_reveal(Path::new(&made.folder), &world.env.data, &world.env.downloads));
    let other = world.env.downloads.join("notes.txt");
    fs::write(&other, "x").unwrap();
    assert!(!gunkata_core::platform::may_reveal(&other, &world.env.data, &world.env.downloads), "only a submission file in Downloads");
    assert!(!gunkata_core::platform::may_reveal(&world.env.downloads, &world.env.data, &world.env.downloads));
    assert!(!gunkata_core::platform::may_reveal(&world.env.downloads.join("missing.gunkata-submission.zip"), &world.env.data, &world.env.downloads));
    let names = zip_names(file);
    assert_eq!(names, ["kit-song-arena/cover.png", "kit-song-arena/level.gunkata.zip", "kit-song-arena/manifest.json", "kit-song-arena/preview-1.png"]);
    let manifest: serde_json::Value = serde_json::from_slice(&fs::read(Path::new(&made.folder).join("manifest.json")).unwrap()).unwrap();
    assert_eq!(manifest["source"], serde_json::json!({"kind": "link", "url": "https://www.youtube.com/watch?v=abc123"}));
    assert_eq!((manifest["format"].as_u64(), manifest["tags"][0].as_str(), manifest["audio"]["included"].as_bool()), (Some(3), Some("neon-grid"), Some(false)));
    assert!(!zip_names(&Path::new(&made.folder).join("level.gunkata.zip")).iter().any(|name| name.ends_with(".ogg")), "the song stays behind");
    assert!(stages.lock().unwrap().iter().any(|stage| stage.contains("Checking")));
    // The maintainer's script (index repository, tools/review.py) accepts the file as a submission.
    let read = std::process::Command::new(python()).arg("-c").arg(
        "import importlib.util,sys;s=importlib.util.spec_from_file_location('r',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);slug,files=m.read_submission(open(sys.argv[2],'rb').read());print(slug,' '.join(sorted(files)))")
        .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../docs/index-repo/tools/review.py")).arg(file).output().unwrap();
    assert!(read.status.success(), "{}", String::from_utf8_lossy(&read.stderr));
    assert_eq!(String::from_utf8_lossy(&read.stdout).trim(), "kit-song-arena cover.png level.gunkata.zip manifest.json preview-1.png");
    // The fingerprint the app computed is one the Python tool accepts: the real song matches the packed level.
    assert!(install::check_audio(&world.env, Path::new(&made.folder), &fixture.join("right.wav")).unwrap().ok);

    // The form on the index repository is filled in; the person attaches the file and presses the button.
    let url = &made.issue_url;
    assert!(url.starts_with("https://github.com/GunkataMod/gunkata-levels/issues/new?template=level-submission.yml&title=Submission%3A%20Kit%20Song%20-%20Arena"), "{url}");
    for part in ["&source_url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3Dabc123", "&artist=Nobody%20%26%20Co", "&description=Two%20lines.%0AOf%20text.",
                 "&tags=Neon%20Grid", "&audio_declaration=No%20audio%20in%20the%20file"] {
        assert!(url.contains(part), "{part} in {url}");
    }
    assert_eq!(library::browser_link_problem(url), None, "the app's own opener accepts it");
    // A real submission's address is longer than a source link may be (the first one ever made was 571
    // characters, and the opener refused it). However much is typed, the address stays one the opener takes.
    let wordy = submit::Draft { description: "A long description, with commas; and “quotes”. ".repeat(40), tags: vec!["neon".into(); 8],
                                song_title: "é".repeat(200), artist: "ü".repeat(200), ..draft.clone() };
    let long = submit::issue_url("mikecerisano/gunkata-levels", &"Ω".repeat(200), &wordy);
    assert!(long.len() > 500 && long.len() <= submit::MAX_ISSUE_URL, "{}", long.len());
    assert_eq!(library::browser_link_problem(&long), None);
    assert!(long.contains("&description=A%20long%20description") && long.contains("&audio_declaration=No%20audio"), "{long}");
    assert!(library::link_problem(&long).is_some(), "a level's source link is still held to 500 characters");
    assert!(library::browser_link_problem(&format!("https://example.org/{}", "a".repeat(library::MAX_BROWSER_LINK))).is_some());
    // A level that needs a change to the kit names the pull request; the form carries it. Without one the field is left out.
    assert!(!url.contains("kit_pull_request"));
    let with_kit = submit::Draft { kit_pull_request: " https://github.com/mikecerisano/gunkata/pull/12 ".into(), ..draft.clone() };
    assert!(submit::issue_url("mikecerisano/gunkata-levels", &made.title, &with_kit).ends_with("&kit_pull_request=https%3A%2F%2Fgithub.com%2Fmikecerisano%2Fgunkata%2Fpull%2F12"));
    for good in ["", "https://github.com/mikecerisano/gunkata/pull/12", "https://github.com/some-one/a.fork_2/pull/7"] {
        assert_eq!(submit::kit_pull_request_problem(good), None, "{good}");
    }
    for bad in ["http://github.com/o/r/pull/1", "https://github.com/o/r/issues/1", "https://github.com/o/r/pull/", "https://github.com/o/r/pull/x1",
                "https://github.com/o/r/pull/1/files", "https://github.com/o/pull/1", "https://example.org/o/r/pull/1", "https://github.com/o/r/pull/1?x=1", "github.com/o/r/pull/1"] {
        assert!(submit::kit_pull_request_problem(bad).is_some(), "{bad}");
    }

    // Problems are reported, every one, and then there is no file to send.
    world.env.settings.share_helper = share_helper(&world, None);
    let failed = submit::prepare(&world.env, &draft, None, &|_| {}).unwrap();
    assert!(!failed.ok && failed.file.is_empty() && failed.issue_url.is_empty());
    assert_eq!(failed.problems.iter().map(|problem| problem.code.as_str()).collect::<Vec<_>>(), ["no_preview"]);
    assert!(fs::metadata(file).is_ok(), "the file of the run that passed is still there");

    // What is wrong with the form is said before any work is done.
    let bad = |change: &dyn Fn(&mut submit::Draft)| {
        let mut draft = draft.clone();
        change(&mut draft);
        submit::prepare(&world.env, &draft, None, &|_| {}).unwrap_err().code
    };
    assert_eq!(bad(&|draft| draft.source_url = "http://example.org/a".into()), "bad_source");
    assert_eq!(bad(&|draft| draft.source_url = String::new()), "bad_source");
    assert_eq!(bad(&|draft| draft.include_audio = true), "bad_audio_licence");
    assert_eq!(bad(&|draft| { draft.include_audio = true; draft.licence = "own work".into(); draft.licence_note = "mine".into(); }), "bad_audio_licence");
    assert_eq!(bad(&|draft| draft.level_zip = fixture.join("library/kit-song-arena/level.gunkata.zip")), "no_audio");
    assert_eq!(bad(&|draft| draft.level_version = "v27".into()), "bad_version");
    assert_eq!(bad(&|draft| draft.kit_pull_request = "https://github.com/mikecerisano/gunkata/issues/3".into()), "bad_kit_pull_request");
    // Backup links: each held to the rules of the first, no repeats, at most five.
    for backups in [vec!["http://example.org/a"], vec!["https://www.youtube.com/watch?v=abc123"], vec!["https://example.org/a", "https://example.org/a"],
                    vec!["https://example.org/1", "https://example.org/2", "https://example.org/3", "https://example.org/4", "https://example.org/5", "https://example.org/6"],
                    vec!["https://example.org/a 9999"], vec!["https://example.org/a b c"]] {
        assert_eq!(bad(&|draft| draft.backup_urls = backups.iter().map(|url| url.to_string()).collect()), "bad_source", "{backups:?}");
    }
    assert_eq!(bad(&|draft| draft.release_note = "x".repeat(201)), "bad_release");

    // Backup links and the release travel with the level, into the manifest and onto the form.
    world.env.settings.share_helper = share_helper(&world, Some(&fixture.join("preview.png")));
    let backed = submit::Draft { backup_urls: vec!["https://example.org/mirror".into(), " ".into(), "https://example.net/other 2.5".into()],
                                 release_note: "Album version".into(), ..draft.clone() };
    let made = submit::prepare(&world.env, &backed, None, &|_| {}).unwrap();
    assert!(made.ok, "{:?}", made.problems);
    let manifest: serde_json::Value = serde_json::from_slice(&fs::read(Path::new(&made.folder).join("manifest.json")).unwrap()).unwrap();
    assert_eq!(manifest["backup_sources"], serde_json::json!([{"kind": "link", "url": "https://example.org/mirror"},
                                                             {"kind": "link", "url": "https://example.net/other", "start_offset_hint": 2.5}]));
    assert_eq!(manifest["release"], "Album version");
    assert!(made.issue_url.contains("&backup_urls=https%3A%2F%2Fexample.org%2Fmirror%0Ahttps%3A%2F%2Fexample.net%2Fother%202.5&"), "{}", made.issue_url);
    assert!(!url.contains("backup_urls"), "without backups the field is left out, as before");
}

#[test]
fn a_stock_game_level_is_refused_for_submission_with_the_reason() {
    let Some(fixture) = fixture() else { return };
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.share_helper = share_helper(&world, Some(&fixture.join("preview.png")));
    // Refused as soon as it is chosen, in plain words, with the way to rebuild it.
    let error = submit::describe(&fixture.join("built-stock.zip")).unwrap_err();
    assert_eq!(error.code, "stock_level");
    assert!(error.message.contains("stock-game level") && error.hint.contains("without --stock") && error.hint.contains("game's own tools"), "{} {}", error.message, error.hint);
    let draft = submit::Draft { level_zip: fixture.join("built-stock.zip"), source_url: "https://example.org/song".into(), ..Default::default() };
    assert_eq!(submit::prepare(&world.env, &draft, None, &|_| {}).unwrap_err().code, "stock_level");
    assert!(!world.env.downloads.join("kit-song-arena-stock.gunkata-submission.zip").exists());
    // A level that needs the kit only for its colours is a Gunkata level; the form says what it uses.
    assert_eq!(submit::describe(&fixture.join("built-paint.zip")).unwrap().requires, ["materials:Paint"]);
    assert_eq!(submit::describe(&fixture.join("built-kit.zip")).unwrap().requires, ["obstacleSet:Hidden", "enemySet:Marines"]);
    // The level carries its version into the manifest.
    fs::create_dir_all(world.env.data.join("sequences")).unwrap();
    fs::copy(fixture.join("sequences.json"), world.env.data.join("sequences/sequences.json")).unwrap();
    let draft = submit::Draft { level_zip: fixture.join("built-kit.zip"), source_url: "https://example.org/song".into(), level_version: "1.2.0".into(), ..Default::default() };
    let made = submit::prepare(&world.env, &draft, None, &|_| {}).unwrap();
    assert!(made.ok, "{:?}", made.problems);
    let manifest: serde_json::Value = serde_json::from_slice(&fs::read(Path::new(&made.folder).join("manifest.json")).unwrap()).unwrap();
    assert_eq!((manifest["version"].as_str(), manifest["requires"][0].as_str()), (Some("1.2.0"), Some("obstacleSet:Hidden")));
}

#[test]
fn audio_goes_into_a_submission_only_with_the_declaration() {
    let Some(fixture) = fixture() else { return };
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.share_helper = share_helper(&world, Some(&fixture.join("preview.png")));
    fs::create_dir_all(world.env.data.join("sequences")).unwrap();
    fs::copy(fixture.join("sequences.json"), world.env.data.join("sequences/sequences.json")).unwrap();
    let draft = submit::Draft { level_zip: fixture.join("built-kit.zip"), source_url: "https://example.org/song".into(), include_audio: true,
                                licence: "own work".into(), licence_note: "I wrote and recorded this piece myself.".into(), ..Default::default() };
    let made = submit::prepare(&world.env, &draft, None, &|_| {}).unwrap();
    assert!(made.ok, "{:?}", made.problems);
    assert!(zip_names(Path::new(&made.file)).contains(&"kit-song-arena/audio.ogg".to_string()));
    let hosted = fs::read(Path::new(&made.folder).join("audio.ogg")).unwrap();
    let info = gunkata_core::audio::vorbis::ogg_info(&hosted).unwrap();
    assert!(hosted.len() as f64 * 8.0 / info.seconds <= submit::MAX_AUDIO_BITS_PER_SECOND, "encoded again to fit the index's limit");
    assert!(made.issue_url.contains("&audio_declaration=Audio%20included") && made.issue_url.contains("&licence=own%20work%3A%20I%20wrote"));
    // The submission is a level the app installs with no song from the player.
    let entry = library::entry_from_manifest("kit-song-arena", &serde_json::from_slice(&fs::read(Path::new(&made.folder).join("manifest.json")).unwrap()).unwrap()).unwrap();
    assert_eq!(install::song_plan(&world.env, &entry).mode, "included");
}

// ---------------------------------------------------------------- the maintainer's playtest

#[test]
fn a_submission_under_review_is_sent_as_a_labelled_test_level() {
    let Some(fixture) = fixture() else { return };
    let mut world = install_world(fixture);
    // What `review.py fetch 12` leaves in the index repository's clone.
    let reviews = world.dir.path().join("review");
    let folder = reviews.join("12-stock-song-arena");
    copy_dir(&fixture.join("library/stock-song-arena"), &folder.join("stock-song-arena"));
    fs::write(folder.join("review.json"), serde_json::json!({"issue": 12, "title": "Submission: Stock Song - Arena", "author": "someone", "slug": "stock-song-arena",
        "url": "https://github.com/o/r/issues/12", "fetched": "2026-11-29", "ok": false, "problems": [{"code": "no_source", "message": "source is null"}], "skipped": []}).to_string()).unwrap();
    fs::create_dir_all(reviews.join("not-a-submission")).unwrap();
    world.env.settings.review_dir = reviews.to_string_lossy().into();
    assert_eq!(review::list(&world.dir.path().join("nowhere")).unwrap_err().code, "no_review_folder");
    let items = review::list(&reviews).unwrap();
    assert_eq!(items.len(), 1);
    assert_eq!((items[0].issue, items[0].author.as_str(), items[0].ok, items[0].problems[0].code.as_str()), (12, "someone", false, "no_source"));
    assert_eq!(items[0].level.title, "Stock Song - Arena");
    assert!(review::read_image(&reviews, "12-stock-song-arena/stock-song-arena/cover.png").unwrap().starts_with(b"\x89PNG"));
    assert!(review::read_image(&reviews, "../library/stock-song-arena/cover.png").is_err());

    // It goes to the headset by the same path as a library level, under a name nobody can mistake for one.
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), review: Some(folder.clone()), ..Default::default() };
    let (result, progress) = run_install(&world, &request);
    let installed = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    assert_eq!(installed.title, "REVIEW \u{2013} Stock Song - Arena");
    assert!(installed.message.contains("REVIEW"));
    let on_headset = world.levels().join("zip/Gunkata-review-stock-song-arena.zip");
    assert_eq!(sha256_file(&on_headset).unwrap(), installed.audio.sha256);
    let entries = gunkata_core::audio::levelzip::read(&fs::read(&on_headset).unwrap()).unwrap();
    let level: serde_json::Value = serde_json::from_slice(&entries.iter().find(|entry| entry.name == "level.pw").unwrap().content().unwrap()).unwrap();
    assert_eq!(level["sceneDisplayName"], "REVIEW \u{2013} Stock Song - Arena");
    assert_eq!(level["songDisplayName"], "REVIEW \u{2013} Stock Song - Arena");
    assert_eq!(dictionary(&on_headset), fs::read(fixture.join("built.pw_seq")).unwrap());
    assert!(!world.levels().join("zip/Gunkata-stock-song-arena.zip").exists(), "the library's level of that name is not touched");
    // A fixed submission is sent again without a question.
    run_install(&world, &request).0.unwrap();
}

/// GitHub for the Maintainer page's tests: one ready submission whose attachment is `file`.
struct OneSubmission {
    issue: serde_json::Value,
    comments: Vec<serde_json::Value>,
    file: Vec<u8>,
}

impl intake::Hub for OneSubmission {
    fn get(&self, path: &str) -> gunkata_core::error::Result<serde_json::Value> {
        if path.contains("/comments") {
            return Ok(if path.ends_with("page=1") { serde_json::Value::Array(self.comments.clone()) } else { serde_json::json!([]) });
        }
        Ok(if path.contains("issues?") { serde_json::json!([self.issue]) } else { self.issue.clone() })
    }
    fn download(&self, _url: &str) -> gunkata_core::error::Result<Vec<u8>> {
        Ok(self.file.clone())
    }
    fn post_comment(&self, _repository: &str, _issue: u64, _body: &str) -> gunkata_core::error::Result<serde_json::Value> {
        panic!("nothing is posted in this test")
    }
    fn can_post(&self) -> bool {
        false
    }
}

#[test]
fn a_submission_fetched_from_github_and_installed_on_the_headset_counts_as_played() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    // The submission file: the packed level in a folder named by its slug, as the app's Submit page makes it.
    let level = fixture.join("library/stock-song-arena");
    let mut names: Vec<String> = fs::read_dir(&level).unwrap().map(|entry| entry.unwrap().file_name().to_string_lossy().to_string()).collect();
    names.sort();
    let entries: Vec<gunkata_core::audio::levelzip::Entry> = names.iter()
        .map(|name| gunkata_core::audio::levelzip::Entry::new(&format!("stock-song-arena/{name}"), &fs::read(level.join(name)).unwrap(), 8)).collect();
    let file = gunkata_core::audio::levelzip::write(&entries);
    let sha = sha256_bytes(&file);
    let hub = OneSubmission {
        issue: serde_json::json!({ "number": 41, "title": "Submission: Stock Song - Arena", "state": "open", "html_url": "https://github.com/o/r/issues/41",
            "user": { "login": "someone" }, "created_at": "2026-11-30T10:00:00Z", "labels": [{ "name": "submission" }, { "name": "ready-to-play" }],
            "body": "### Submission file\n\n[stock-song-arena.gunkata-submission.zip](https://github.com/user-attachments/files/41/stock-song-arena.gunkata-submission.zip)" }),
        comments: vec![serde_json::json!({ "id": 1, "user": { "login": "github-actions[bot]", "type": "Bot" },
            "body": format!("<!-- gunkata-intake sha256={sha} ok=1 -->\n### Automatic check: ready to play\n") })],
        file,
    };
    let item = intake::fetch(&hub, "o/r", &world.env.data, 41).unwrap();
    assert_eq!((item.issue, item.sha256.as_str()), (41, sha.as_str()));
    assert!(!intake::is_tested(41, &sha));
    // Sent to the headset by the ordinary install, as a labelled test level: now Accept may be offered for this file.
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), review: Some(item.folder.clone()), ..Default::default() };
    let installed = run_install(&world, &request).0.unwrap();
    assert_eq!(installed.title, "REVIEW \u{2013} Stock Song - Arena");
    assert!(intake::is_tested(41, &sha));
    // Saving it as a ZIP is not playing it (the same file, as another submission).
    let mut other = OneSubmission { issue: hub.issue.clone(), comments: hub.comments.clone(), file: hub.file.clone() };
    other.issue["number"] = serde_json::json!(42);
    let copy = intake::fetch(&other, "o/r", &world.env.data, 42).unwrap();
    let save = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), review: Some(copy.folder.clone()), save_to: Some(world.dir.path().join("saved.zip")), ..Default::default() };
    run_job(install::steps(&save), None, |job| install::install(&world.env, None, &save, job)).0.unwrap();
    assert!(!intake::is_tested(42, &sha));
    let listed = intake::queue(&hub, "o/r", &world.env.data).unwrap();
    assert!(listed[0].tested && listed[0].fetched.is_some());
    assert_eq!(intake::accept_blocked(&listed[0]), None);
}

#[test]
fn the_maintainers_gh_is_asked_who_it_is_and_posts_exactly_one_line() {
    let dir = tempfile::tempdir().unwrap();
    let tests = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests");
    let state = dir.path().join("gh-state.json");
    let log = dir.path().join("gh-log.jsonl");
    let write_state = |signed_in: bool, push: bool| fs::write(&state, serde_json::json!({ "signed_in": signed_in, "user": { "login": "maintainer" },
        "repos": { "o/r": { "permissions": { "admin": false, "maintain": false, "push": push, "pull": true } } },
        "get": { "repos/o/r/issues/7": { "number": 7 } } }).to_string()).unwrap();
    write_state(true, true);
    let gh = program(dir.path(), "gh");
    script(&gh, serde_json::json!({ "run": [python(), text(&tests.join("fake_gh.py"))], "env": { "FAKE_GH_STATE": text(&state), "FAKE_GH_LOG": text(&log) } }));
    assert_eq!(intake::find_gh(&text(&gh)), Some(gh.clone()));
    assert_eq!(intake::find_gh(&text(&dir.path().join("missing"))), None);

    let account = intake::gh_account(&gh, "o/r").unwrap();
    assert_eq!((account.login.as_str(), account.can_write), ("maintainer", true));
    let live = intake::Live { gh: Some(gh.clone()), may_post: account.can_write };
    use intake::Hub;
    assert_eq!(live.get("repos/o/r/issues/7").unwrap()["number"], 7);
    let line = intake::reject_line("Not the linked recording;\n/accept 0123456789abcdef").unwrap();
    let posted = live.post_comment("o/r", 7, &line).unwrap();
    assert!(posted["id"].as_u64().unwrap() > 0);
    let calls: Vec<Vec<String>> = fs::read_to_string(&log).unwrap().lines().map(|line| serde_json::from_str(line).unwrap()).collect();
    assert_eq!(calls.last().unwrap(), &["api", "--method", "POST", "repos/o/r/issues/7/comments", "-f", "body=/reject Not the linked recording; /accept 0123456789abcdef"]);
    let saved: serde_json::Value = serde_json::from_str(&fs::read_to_string(&state).unwrap()).unwrap();
    assert_eq!(saved["posted"].as_array().unwrap().len(), 1);

    // An account without write access, or one that is signed out: nothing is posted.
    write_state(true, false);
    let reader = intake::gh_account(&gh, "o/r").unwrap();
    assert!(!reader.can_write);
    let calls_before = fs::read_to_string(&log).unwrap().lines().count();
    assert_eq!(intake::Live { gh: Some(gh.clone()), may_post: false }.post_comment("o/r", 7, "/accept 0123456789abcdef").unwrap_err().code, "no_poster");
    assert_eq!(fs::read_to_string(&log).unwrap().lines().count(), calls_before, "gh was not run");
    write_state(false, true);
    assert_eq!(intake::gh_account(&gh, "o/r").unwrap_err().code, "gh_signed_out");
}

// ---------------------------------------------------------------- the welcome note

#[test]
fn the_welcome_note_is_for_the_very_first_launch_only() {
    use gunkata_core::{config, welcome};
    // A computer the app has never run on: the data folder does not exist yet.
    let dir = tempfile::tempdir().unwrap();
    let data = dir.path().join("Gunkata");
    assert!(welcome::first_launch(&data), "first launch");
    assert!(welcome::flag(&data).is_file() && welcome::flag(&data).starts_with(&data), "remembered in the data folder, which no update replaces");
    assert!(!welcome::first_launch(&data), "second launch");
    // A new version of the app finds the same data folder: the flag names no version.
    assert!(!fs::read_to_string(welcome::flag(&data)).unwrap().contains(env!("CARGO_PKG_VERSION")));
    fs::write(data.join("settings.json"), "{}").unwrap();
    assert!(!welcome::first_launch(&data), "after an update");

    // Installed before the note existed, or the flag was lost: there is data, so it counts as seen, and stays so.
    let older = dir.path().join("Older");
    fs::create_dir_all(older.join("modkit")).unwrap();
    assert!(!welcome::should_show(&older));
    assert!(!welcome::first_launch(&older));
    assert!(welcome::flag(&older).is_file());
    fs::remove_dir_all(older.join("modkit")).unwrap();
    assert!(!welcome::first_launch(&older));

    // An empty data folder that merely exists is still a first launch.
    let empty = dir.path().join("Empty");
    fs::create_dir_all(&empty).unwrap();
    assert!(welcome::should_show(&empty));

    // Both addresses come from one file; with no tip page the app shows no tip button.
    assert_eq!(library::link_problem(config::REPOSITORY_URL), None);
    assert!(config::TIP_URL.is_empty() || library::link_problem(config::TIP_URL).is_none());
    assert!(config::licences_url(config::REPOSITORY_URL).starts_with(config::REPOSITORY_URL));
}

/// The frozen share helper on a real built level, when the machine has both:
///   GUNKATA_REAL_SHARE_HELPER=app/helper/dist/gunkata-modkit/gunkata-share GUNKATA_REAL_LEVEL="local-scenes/Name.zip" \
///   GUNKATA_REAL_SEQUENCES=local-data/sequences.json cargo test -p gunkata-core --test backend the_real_share_helper -- --ignored --nocapture
#[test]
#[ignore]
fn the_real_share_helper_packs_and_checks_a_real_level() {
    let (Some(helper), Some(level), Some(sequences)) = (std::env::var_os("GUNKATA_REAL_SHARE_HELPER"), std::env::var_os("GUNKATA_REAL_LEVEL"), std::env::var_os("GUNKATA_REAL_SEQUENCES")) else {
        println!("SKIPPED: set GUNKATA_REAL_SHARE_HELPER, GUNKATA_REAL_LEVEL and GUNKATA_REAL_SEQUENCES");
        return;
    };
    let absolute = |path: std::ffi::OsString| fs::canonicalize(Path::new(env!("CARGO_MANIFEST_DIR")).join("../..").join(&path)).unwrap_or_else(|_| PathBuf::from(path));
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.share_helper = absolute(helper).to_string_lossy().into();
    fs::create_dir_all(world.env.data.join("sequences")).unwrap();
    fs::copy(absolute(sequences), world.env.data.join("sequences/sequences.json")).unwrap();
    let level = absolute(level);
    let draft = submit::Draft { level_zip: level.clone(), source_url: "https://example.org/watch?v=placeholder".into(), tags: vec!["test".into()], include_audio: true,
                                licence: "own work".into(), licence_note: "A stand-in declaration for this local test only.".into(), ..Default::default() };
    let started = std::time::Instant::now();
    let made = submit::prepare(&world.env, &draft, None, &|text| println!("  {text}")).unwrap();
    println!("{} in {:.1}s: ok={} previews={} problems={:?}", made.slug, started.elapsed().as_secs_f64(), made.ok, made.previews, made.problems);
    assert!(made.ok && made.previews == 3);
    println!("{:?}", zip_names(Path::new(&made.file)));
    // The fingerprint the app computed recognises the level's own song, taken back out of the built level.
    let entries = gunkata_core::audio::levelzip::read(&fs::read(&level).unwrap()).unwrap();
    let song = world.dir.path().join("song.ogg");
    fs::write(&song, entries.iter().find(|entry| entry.name.ends_with(".ogg")).unwrap().content().unwrap()).unwrap();
    let report = install::check_audio(&world.env, Path::new(&made.folder), &song).unwrap();
    println!("rhythm {} tone {} offset {}", report.onset_score, report.band_score, report.offset_seconds);
    assert!(report.ok && report.offset_seconds.abs() < 0.003);
    // And the audio hosted with it (encoded again to fit the limit) installs as the level's song.
    let hosted = install::check_audio(&world.env, Path::new(&made.folder), &Path::new(&made.folder).join("audio.ogg")).unwrap();
    println!("hosted audio: rhythm {} tone {} offset {}", hosted.onset_score, hosted.band_score, hosted.offset_seconds);
    assert!(hosted.ok);
}

// ---------------------------------------------------------------- ownership and platform

use gunkata_core::ownership::{self, Purpose, Reference};

/// The fake headset with some of its answers changed (keys as in fake_adb.py).
fn headset_with(world: &World, changes: serde_json::Value) {
    let mut device = serde_json::json!({ "serial": SERIAL, "state": "device", "model": "Quest_3", "product": "eureka", "version": "1.6.0.2" });
    for (key, value) in changes.as_object().unwrap() {
        device[key] = value.clone();
    }
    world.set_devices(serde_json::json!([device]));
}

fn owned(world: &World) -> ownership::Report {
    ownership::check(&world.env, &world.adb(), Purpose::Install).unwrap()
}

fn log(world: &World) -> String {
    fs::read_to_string(gunkata_core::log::file(&world.env.data)).unwrap_or_default()
}

#[test]
fn a_store_copy_on_a_quest_passes_every_check() {
    // The fake headset's defaults are the values read from a purchased copy on a Quest 3.
    let world = World::new(Some("1.6.0.2"));
    let report = owned(&world);
    assert!(report.ok && report.configured && !report.overridden, "{report:?}");
    assert!(report.message.is_empty() && report.reason.is_empty());
    assert_eq!(report.checks.iter().map(|check| format!("{}:{}", check.id, check.state)).collect::<Vec<_>>(),
               ["device:pass", "game:pass", "installer:pass", "certificate:pass", "game_file:pass"]);
    // The normal path is the cheap queries only: the APK is not looked at, let alone pulled.
    let calls = world.calls();
    assert!(!calls.contains("pm path") && !calls.contains("pull") && !calls.contains("base.apk"), "{calls}");
    assert!(!log(&world).contains("not configured"));
    // The reference file holds exactly what was read, and digests only.
    let reference = Reference::bundled();
    assert_eq!((reference.package.as_str(), reference.version_name.as_str(), reference.version_code), (PACKAGE, "1.6.0.2", Some(2105)));
    assert_eq!(reference.store_installers, ["com.oculus.ocms"]);
    assert_eq!(reference.signature_hashes, ["e1f8fb05"]);
    assert_eq!(reference.signing_certificate_sha256, ["1fd6901e3b8b4a78636a0ca3429808202fbf09e13467eff49eac5cfa2072b5af"]);

    // Other Quest models pass; an older system that prints only installerPackageName, or none of the fields, still does.
    for (manufacturer, model) in [("Oculus", "Quest 2"), ("Meta", "Quest 3S"), ("Oculus", "Quest Pro"), ("Meta", "Quest 4")] {
        headset_with(&world, serde_json::json!({ "manufacturer": manufacturer, "model_name": model }));
        assert!(owned(&world).ok, "{manufacturer} {model}");
    }
    for style in ["legacy", "none"] {
        headset_with(&world, serde_json::json!({ "dump_style": style }));
        assert!(owned(&world).ok, "{style}");
    }
}

#[test]
fn a_sideloaded_copy_is_refused_with_one_plain_message() {
    let world = World::new(Some("1.6.0.2"));
    let sideloaded = [
        serde_json::json!({ "installer": null }),                                             // adb install, SideQuest
        serde_json::json!({ "installer": "com.android.shell" }),
        serde_json::json!({ "installer": "adb" }),
        serde_json::json!({ "installer": "com.android.packageinstaller" }),
        serde_json::json!({ "installer": "com.example.otherstore" }),
        serde_json::json!({ "installer": null, "dump_style": "legacy" }),
        serde_json::json!({ "installer": null, "dump_style": "none" }),                       // only `pm list packages -i` says so
        serde_json::json!({ "installer": "com.oculus.ocms", "initiating": "com.android.shell" }),  // `adb install -i com.oculus.ocms`
        serde_json::json!({ "installer": "com.oculus.ocms", "listed_installer": null }),       // the two queries disagree
    ];
    for changes in sideloaded {
        headset_with(&world, changes.clone());
        let report = owned(&world);
        assert!(!report.ok && report.state("installer") == "fail", "{changes}: {report:?}");
        assert_eq!(report.message, "Gunkata works only with a copy of the game bought from the Meta Quest Store (version 1.6.0.2).");
        assert!(report.reason.contains("Meta Quest Store"), "{}", report.reason);
        assert_eq!(report.state("certificate"), "pass");
    }
    assert!(log(&world).contains("ownership check failed"));
}

#[test]
fn a_blocked_headset_gets_no_install_and_no_patch() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    headset_with(&world, serde_json::json!({ "installer": null }));
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };
    let (result, progress) = run_install(&world, &request);
    let error = result.unwrap_err();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("ownership", ownership::MESSAGE));
    assert!(error.hint.contains("sideloaded"), "the reason for this headset: {}", error.hint);
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    let (result, progress) = patch(&world, None);
    assert_eq!(result.unwrap_err().code, "ownership");
    assert_eq!(states(&progress), ["1:failed"]);
    let (result, _) = restore(&world);
    assert_eq!(result.unwrap_err().code, "ownership");
    assert!(world.patcher_calls().is_empty() && pulls(&world) == 0 && !world.calls().contains("push"), "nothing was read from or written to the headset");

    // "Re-check" after the store copy is back: the same request goes through.
    headset_with(&world, serde_json::json!({}));
    run_install(&world, &request).0.unwrap();
}

#[test]
fn a_wrong_certificate_version_or_device_is_refused() {
    let world = World::new(Some("1.6.0.2"));
    headset_with(&world, serde_json::json!({ "signature": "deadbeef" }));
    let report = owned(&world);
    assert!(!report.ok && report.state("certificate") == "fail" && report.state("installer") == "pass" && report.reason.contains("certificate"), "{report:?}");

    for (version, code) in [("1.5.2", 2105), ("1.6.0.3", 2110), ("1.6.0.2", 9999)] {
        headset_with(&world, serde_json::json!({ "version": version, "version_code": code }));
        let report = owned(&world);
        assert!(!report.ok && report.state("game") == "fail" && report.reason.contains("1.6.0.2"), "{version} {code}: {report:?}");
    }
    headset_with(&world, serde_json::json!({ "version": null }));
    let report = owned(&world);
    assert!(!report.ok && report.reason.contains("not installed") && report.state("installer") == "skipped");

    for (manufacturer, model, product) in [("samsung", "SM-A525F", "a52q"), ("Google", "Quest 3", "eureka"), ("Oculus", "Go", "pacific"), ("", "", "")] {
        headset_with(&world, serde_json::json!({ "manufacturer": manufacturer, "model_name": model, "product": product }));
        let report = owned(&world);
        assert!(!report.ok && report.state("device") == "fail" && report.reason.contains("not a Meta Quest"), "{manufacturer} {model}: {report:?}");
    }
}

#[test]
fn the_game_file_must_be_the_original_or_a_mod_kit_build() {
    let world = World::new(Some("1.6.0.2"));
    assert_eq!(owned(&world).state("game_file"), "pass", "the original");
    // A build the mod kit made on this computer is known by its hash.
    let (result, _) = patch(&world, None);
    result.unwrap();
    assert_ne!(sha256_file(&world.obb()).unwrap(), sha256_bytes(ORIGINAL));
    assert!(owned(&world).ok, "a known patched build");
    // Anything else is refused, and so is a missing file.
    fs::write(world.obb(), b"A GAME FILE FROM SOMEWHERE ELSE").unwrap();
    let report = owned(&world);
    assert!(!report.ok && report.state("game_file") == "fail", "{report:?}");
    // With the original saved on this computer it is never a dead end: one press rebuilds a known file, and the message is not about the store.
    assert!(report.message == ownership::GAME_FILE_MESSAGE && report.reason.contains("Press \"Patch my game\" on the Setup page") && report.reason.contains("one to two minutes"), "{report:?}");
    // The mod kit page can still repair it: a patch or restore decides about the file itself, from the checked backup.
    assert_eq!(ownership::check(&world.env, &world.adb(), Purpose::Patch).unwrap().state("game_file"), "skipped");
    restore(&world).0.unwrap();
    assert!(owned(&world).ok);
    // With the original saved on this computer, a missing file is a copy that was cut off: the reason names the way back.
    fs::remove_file(world.obb()).unwrap();
    let report = owned(&world);
    assert!(!report.ok && report.reason.contains("did not finish") && report.reason.contains("Patch my game"), "{report:?}");
}

#[test]
fn with_no_reference_values_the_store_checks_are_skipped_and_nobody_is_blocked() {
    let world = World::new(Some("1.6.0.2"));
    let empty = Reference::bundled().without_store_values();
    headset_with(&world, serde_json::json!({ "installer": null, "signature": "deadbeef" }));
    let report = ownership::check_with(&world.env, &world.adb(), Purpose::Install, &empty).unwrap();
    assert!(report.ok && !report.configured, "{report:?}");
    assert_eq!((report.state("installer"), report.state("certificate")), ("skipped", "skipped"));
    assert!(report.message.is_empty() && report.reason.is_empty(), "nothing is said to the user");
    assert!(log(&world).contains("ownership check not configured"), "it is said in the log");
    // Checks 1, 2 and 5 still run.
    headset_with(&world, serde_json::json!({ "version": "1.5.2" }));
    assert!(!ownership::check_with(&world.env, &world.adb(), Purpose::Install, &empty).unwrap().ok);
}

/// A file laid out like an APK as far as its signature goes: content, a signing block with one v2 signer
/// whose certificate is `certificate`, a central directory and its end record.
fn fake_apk(certificate: &[u8]) -> Vec<u8> {
    let prefixed = |bytes: &[u8]| [&(bytes.len() as u32).to_le_bytes()[..], bytes].concat();
    let signed_data = [prefixed(&prefixed(b"digest")), prefixed(&prefixed(certificate)), prefixed(b"")].concat();
    let signer = [prefixed(&signed_data), prefixed(b"signatures"), prefixed(b"public key")].concat();
    let value = prefixed(&prefixed(&signer));
    let pair = |id: u32, value: &[u8]| [&((value.len() + 4) as u64).to_le_bytes()[..], &id.to_le_bytes()[..], value].concat();
    let pairs = [pair(0x4272_6577, &[0u8; 300]), pair(0x7109_871a, &value)].concat();     // padding, then the v2 block
    let size = (pairs.len() + 24) as u64;
    let content = vec![7u8; 5000];
    let directory = b"PK\x01\x02 central directory".to_vec();
    let mut apk = content.clone();
    apk.extend(size.to_le_bytes());
    apk.extend(&pairs);
    apk.extend(size.to_le_bytes());
    apk.extend(b"APK Sig Block 42");
    let offset = apk.len() as u32;
    apk.extend(&directory);
    apk.extend(b"PK\x05\x06\0\0\0\0\x01\0\x01\0");
    apk.extend((directory.len() as u32).to_le_bytes());
    apk.extend(offset.to_le_bytes());
    apk.extend([0, 0]);
    apk
}

#[test]
fn without_the_short_hash_the_certificate_is_read_from_the_package_on_the_headset() {
    let world = World::new(Some("1.6.0.2"));
    let certificate = b"0\x82 A STAND-IN FOR THE DER BYTES OF A CERTIFICATE";
    let folder = world.home().join(SERIAL).join("data/app");
    fs::create_dir_all(&folder).unwrap();
    fs::write(folder.join("base.apk"), fake_apk(certificate)).unwrap();
    headset_with(&world, serde_json::json!({ "signature": null, "apk": true }));
    assert_eq!(ownership::device_certificates(&world.adb(), PACKAGE).unwrap(), [sha256_bytes(certificate)]);

    // A system that prints no short hash: the digest of the certificate in the package decides.
    let mut reference = Reference::bundled();
    reference.signing_certificate_sha256 = vec![sha256_bytes(certificate)];
    let report = ownership::check_with(&world.env, &world.adb(), Purpose::Install, &reference).unwrap();
    assert!(report.ok && report.state("certificate") == "pass", "{report:?}");
    // Against the official digest this stand-in is a wrong certificate.
    let report = owned(&world);
    assert!(!report.ok && report.state("certificate") == "fail" && report.reason.contains("official certificate"), "{report:?}");
    // Only small ranges were read, as text; nothing was pulled and nothing is left on this computer.
    assert!(!world.calls().contains("pull") && world.calls().contains("od -An"));
    // No package to read, or no signing block: refused, not waved through.
    headset_with(&world, serde_json::json!({ "signature": null }));
    assert!(owned(&world).reason.contains("could not be read"));
    fs::write(folder.join("base.apk"), b"PK\x05\x06\0\0\0\0\0\0\0\0\0\0\0\0\x28\0\0\0\0\0 with no signing block at all, just zip").unwrap();
    headset_with(&world, serde_json::json!({ "signature": null, "apk": true }));
    assert!(owned(&world).reason.contains("could not be read"));
}

#[test]
fn package_dumps_of_different_systems_are_read_by_field_name() {
    let modern = "Packages:\n  Package [com.cloudheadgames.pistolwhip] (4a1c2d3):\n    userId=10087\n    versionCode=2105 minSdk=29 targetSdk=32\n    versionName=1.6.0.2\n    apkSigningVersion=2\n    signatures=PackageSignatures{9d3b version:2, signatures:[e1f8fb05], past signatures:[]}\n    installerPackageName=com.oculus.ocms\n    installerPackageUid=10033\n    initiatingPackageName=com.oculus.ocms\n    originatingPackageName=null\n    User 0: ceDataInode=5 installed=true\n\nQueries:\n  installerPackageName=com.android.shell\n";
    let dump = ownership::parse_dump(modern, PACKAGE);
    assert!(dump.installed && dump.version_name == "1.6.0.2" && dump.version_code == Some(2105) && dump.signing_version == "2");
    assert_eq!((dump.installer.as_str(), dump.initiating.as_str(), dump.originating.as_str()), ("com.oculus.ocms", "com.oculus.ocms", "null"));
    assert_eq!(dump.signature_hashes, ["e1f8fb05"]);
    // Two signers, upper case, another package first, Windows line ends, fields sharing a line.
    let other = "Packages:\r\n  Package [com.cloudheadgames.pistolwhip.demo] (1):\r\n    versionName=0.1\r\n    installerPackageName=com.android.shell\r\n  Package [com.cloudheadgames.pistolwhip] (2):\r\n    versionName=1.6.0.2 versionCode=2105\r\n    signatures=PackageSignatures{1 version:3, signatures:[E1F8FB05, 0a], past signatures:[77aa flags: 1]}\r\n    installerPackageName=null\r\n";
    let dump = ownership::parse_dump(other, PACKAGE);
    assert!(dump.installed && dump.installer == "null" && dump.initiating.is_empty());
    assert_eq!(dump.signature_hashes, ["e1f8fb05", "0a"]);
    assert!(!ownership::parse_dump("Unable to find package: com.cloudheadgames.pistolwhip\n", PACKAGE).installed);
    assert_eq!(ownership::parse_listed_installer("package:com.cloudheadgames.pistolwhip.demo  installer=x\npackage:com.cloudheadgames.pistolwhip  installer=com.oculus.ocms\n", PACKAGE).as_deref(), Some("com.oculus.ocms"));
    assert_eq!(ownership::parse_listed_installer("package:com.cloudheadgames.pistolwhip installer=null", PACKAGE).as_deref(), Some("null"));
    assert_eq!(ownership::parse_listed_installer("", PACKAGE), None);
}

#[test]
fn the_developer_override_needs_a_build_made_for_it() {
    assert!(ownership::override_applies(true, Some("1")));
    assert!(!ownership::override_applies(false, Some("1")), "a release build ignores the variable");
    assert!(!ownership::override_applies(true, None) && !ownership::override_applies(true, Some("yes")));
    // This test binary is built like a release in that respect: without the feature the variable changes nothing.
    #[cfg(not(feature = "dev-override"))]
    {
        std::env::set_var(ownership::OVERRIDE_VARIABLE, "1");
        let world = World::new(Some("1.6.0.2"));
        headset_with(&world, serde_json::json!({ "installer": null }));
        let report = owned(&world);
        assert!(!report.ok && !report.overridden);
    }
}

// ---------------------------------------------------------------- the remote config

#[test]
fn the_config_comes_from_the_first_address_that_answers_then_the_kept_copy_then_the_built_in_values() {
    use gunkata_core::remote::{self, Remote};
    let dir = tempfile::tempdir().unwrap();
    let (first_folder, second_folder, data) = (dir.path().join("first"), dir.path().join("second"), dir.path().join("data"));
    fs::create_dir_all(&first_folder).unwrap();
    fs::create_dir_all(&second_folder).unwrap();
    let document = |index: &str| serde_json::json!({ "schema": 1, "index_url": index, "repository_url": "https://example.org/moved/gunkata", "tip_url": "https://example.org/tip",
        "api_base": "https://api.example.org/v1", "features": { "ratings": true, "submissions": false, "odd": "yes" }, "min_app_version": "0.3.0", "motd": "Hello.\u{7}" }).to_string();
    fs::write(first_folder.join("remote-config.json"), document("https://first.example.org/index.json")).unwrap();
    fs::write(second_folder.join("app-config.json"), document("https://second.example.org/index.json")).unwrap();
    let (first, first_server) = serve_logged(first_folder.clone());
    let (second, second_server) = serve_logged(second_folder.clone());
    let (first, second) = (format!("{first}/remote-config.json"), format!("{second}/app-config.json"));
    let urls = [first.as_str(), second.as_str()];

    // Nothing fetched yet: the values compiled into the app.
    let built_in = Remote::default();
    assert_eq!(remote::cached(&data), built_in);
    assert_eq!((built_in.repository_url.as_str(), built_in.index_url.as_str(), built_in.tip_url.as_str()),
               ("https://github.com/GunkataMod/gunkata", "https://gunkatamod.github.io/gunkata-levels/index.json", ""));
    assert_eq!(built_in.update_manifest(), "https://github.com/GunkataMod/gunkata/releases/latest/download/latest.json");
    assert!(gunkata_core::config::CONFIG_URL.starts_with("https://raw.githubusercontent.com/GunkataMod/gunkata/main/") && gunkata_core::config::CONFIG_FALLBACK_URL.starts_with("https://"));

    // 1. The first address answers: it wins, the second is not asked, and a copy is kept.
    let (found, how) = remote::refresh(&data, &urls);
    assert!(how.starts_with("remote ") && how.ends_with("/remote-config.json"), "{how}");
    assert_eq!(found.index_url, "https://first.example.org/index.json");
    assert_eq!((found.repository_url.as_str(), found.tip_url.as_str(), found.api_base.as_str()), ("https://example.org/moved/gunkata", "https://example.org/tip", "https://api.example.org/v1"));
    assert!(found.feature("ratings") && !found.feature("submissions") && !found.feature("odd") && !found.feature("unnamed"));
    assert_eq!(found.motd, "Hello.");
    assert!(found.too_old("0.2.9") && !found.too_old("0.3.0") && !found.too_old("1.0.0"));
    assert_eq!(found.update_manifest(), "https://example.org/moved/gunkata/releases/latest/download/latest.json");
    assert!(second_server.log.lock().unwrap().is_empty());
    assert_eq!(remote::cached(&data), found);

    // 2. The first is gone (or answers with something else): the second address.
    fs::write(first_folder.join("remote-config.json"), "<html>moved</html>").unwrap();
    let (found, how) = remote::refresh(&data, &urls);
    assert!(how.ends_with("/app-config.json"), "{how}");
    assert_eq!(found.index_url, "https://second.example.org/index.json");
    first_server.down.store(true, Ordering::SeqCst);
    assert_eq!(remote::refresh(&data, &urls).0.index_url, "https://second.example.org/index.json");

    // 3. Neither answers: the copy kept from last time.
    second_server.down.store(true, Ordering::SeqCst);
    let (found, how) = remote::refresh(&data, &urls);
    assert_eq!((how.as_str(), found.index_url.as_str()), ("cache", "https://second.example.org/index.json"));

    // 4. No copy either: the built-in values.
    fs::remove_file(remote::cache_file(&data)).unwrap();
    assert_eq!(remote::refresh(&data, &urls), (built_in.clone(), "defaults".to_string()));

    // A document is read field by field: an address that is not plain https, or a newer schema, changes nothing.
    let odd = remote::parse(br#"{"schema":1,"index_url":"http://plain.example.org/index.json","repository_url":"javascript:alert(1)","tip_url":"","update_url":"ftp://x","min_app_version":"soon","motd":7}"#).unwrap();
    assert_eq!(odd, built_in);
    assert!(remote::parse(br#"{"schema":2,"index_url":"https://x.example.org/index.json"}"#).is_none() && remote::parse(b"[]").is_none());
    // The document in the repository is the built-in values, so publishing it changes nothing until it is edited,
    // except `min_app_version`: older apps read the same document and are asked to update. It must never ask the
    // version being released (GUNKATA_RELEASE_VERSION while the tree still carries the previous number).
    let shipped = fs::read(Path::new(env!("CARGO_MANIFEST_DIR")).join("../remote-config.json")).unwrap();
    // (It names the one switch that is on unless it says otherwise, so that turning it off is a one-word edit.)
    let mut shipped = remote::parse(&shipped).unwrap();
    assert!(shipped.packs_enabled() && built_in.packs_enabled() && shipped.features.remove("packs") == Some(true));
    let releasing = std::env::var("GUNKATA_RELEASE_VERSION").unwrap_or_else(|_| env!("CARGO_PKG_VERSION").to_string());
    assert!(!shipped.too_old(&releasing), "remote-config.json asks {releasing} itself to update (min_app_version {})", shipped.min_app_version);
    shipped.min_app_version.clear();
    // The message of the day and the notes are edited live (a line to every install, no release needed): they are
    // not part of what the app is built with either.
    shipped.motd.clear();
    shipped.notes = None;
    assert_eq!(shipped, built_in);
    let off = remote::parse(br#"{"schema":1,"features":{"packs":false}}"#).unwrap();
    assert!(!off.packs_enabled());
}

// ---------------------------------------------------------------- updates: when to look, and never during a job

#[test]
fn versions_are_ordered_and_a_look_is_due_once_a_day() {
    use gunkata_core::update;
    assert!(update::is_newer("0.1.0", "0.2.0") && update::is_newer("0.9.9", "0.10.0") && update::is_newer("1.0.0", "v1.0.1"));
    assert!(!update::is_newer("0.2.0", "0.2.0") && !update::is_newer("0.2.0", "0.1.9") && !update::is_newer("0.2.0", "newest") && !update::is_newer("0.2.0", ""));
    assert_eq!((update::short_version("0.2.0"), update::short_version("0.2.1"), update::short_version("1.0")), ("0.2".to_string(), "0.2.1".to_string(), "1.0".to_string()));
    let day = update::PERIOD.as_secs();
    assert_eq!(day, 24 * 3600);
    assert!(update::due(true, 0, 1_000_000) && update::due(true, 1_000_000, 1_000_000 + day) && !update::due(true, 1_000_000, 1_000_000 + day - 1));
    assert!(!update::due(false, 0, 1_000_000), "automatic checks switched off");
    assert!(Settings::default().auto_update, "on unless the user switches it off");

    // A failure is remembered for the Settings page and written to the log; it does not forget a version already found.
    let dir = tempfile::tempdir().unwrap();
    assert_eq!(update::load_status(dir.path()), update::Status::default());
    assert_eq!(update::record(dir.path(), Ok(Some("0.2.0"))).available, "0.2.0");
    let failed = update::record(dir.path(), Err("the update server could not be reached"));
    assert_eq!((failed.available.as_str(), failed.last_error.as_str()), ("0.2.0", "the update server could not be reached"));
    assert_eq!(update::load_status(dir.path()), failed);
    assert!(update::record(dir.path(), Ok(None)).available.is_empty());
    let log = fs::read_to_string(gunkata_core::log::file(dir.path())).unwrap();
    assert!(log.contains("update: version 0.2.0 is available") && log.contains("update: failed: the update server could not be reached") && log.contains("update: up to date"));
}

#[test]
fn an_update_waits_for_a_running_job_and_no_job_starts_during_an_install() {
    use gunkata_core::jobs::Gate;
    let gate = std::sync::Arc::new(Gate::default());
    gate.begin_job().unwrap();
    assert_eq!(gate.begin_job().unwrap_err().code, "busy");
    assert!(!gate.begin_update(), "a transfer or a patch is running: not now");

    let (installed, deferred) = (std::sync::Arc::new(AtomicBool::new(false)), std::sync::Arc::new(AtomicBool::new(false)));
    let waiter = {
        let (gate, installed, deferred) = (gate.clone(), installed.clone(), deferred.clone());
        std::thread::spawn(move || {
            let claimed = gate.begin_update_when_idle(std::time::Duration::from_millis(5), &AtomicBool::new(false), &|| deferred.store(true, Ordering::SeqCst));
            installed.store(claimed, Ordering::SeqCst);
        })
    };
    std::thread::sleep(std::time::Duration::from_millis(80));
    assert!(deferred.load(Ordering::SeqCst) && !installed.load(Ordering::SeqCst), "deferred while the job runs");
    assert!(gate.job_running());
    gate.end_job();
    waiter.join().unwrap();
    assert!(installed.load(Ordering::SeqCst), "installed once the job has ended");
    assert_eq!(gate.begin_job().unwrap_err().code, "updating", "nothing starts while the app is being replaced");
    gate.end_update();
    gate.begin_job().unwrap();

    // Calling it off while it waits claims nothing.
    let give_up = AtomicBool::new(true);
    assert!(!gate.begin_update_when_idle(std::time::Duration::from_millis(1), &give_up, &|| {}));
    gate.end_job();
    assert!(gate.begin_update());
}

// ---------------------------------------------------------------- enemy packs

const QUESTION: &str = "This level adds new enemies to your game. Gunkata rebuilds your game file and copies it to the headset (about 1.5 GB). This usually takes one to two minutes.";

/// A pack folder as the stand-in helper reads one (tests/fake_patcher.py). Returns its entry for a manifest's `packs`.
fn make_pack(folder: &Path, id: &str, set: &str, version: &str, invalid: bool) -> serde_json::Value {
    fs::create_dir_all(folder.join("meshes")).unwrap();
    let mesh = format!("the mesh of {id} {version}").into_bytes();
    fs::write(folder.join("meshes/body.mesh"), &mesh).unwrap();
    let mut described = serde_json::json!({"format": 1, "id": id, "name": set, "version": version, "author": "Tester", "license": "MIT",
        "provides": {"enemy_sets": [set], "prop_materials": []}, "files": {"meshes/body.mesh": {"bytes": mesh.len(), "sha256": sha256_bytes(&mesh)}}});
    if invalid {
        described["invalid"] = true.into();
    }
    let text = serde_json::to_vec_pretty(&described).unwrap();
    fs::write(folder.join("pack.json"), &text).unwrap();
    serde_json::json!({"id": id, "version": version, "sha256": sha256_bytes(&text), "name": set, "author": "Tester", "license": "MIT", "builtin": false,
        "enemy_sets": [set], "prop_materials": [], "path": format!("packs/{id}"), "bytes": text.len() + mesh.len(), "triangles": 12, "preview": format!("pack-{id}.png")})
}

/// A format 4 level in `library`: the fixture's kit level under another name, with a pack of its own beside it.
/// Returns the pack's sha256.
fn pack_level(library: &Path, fixture: &Path, slug: &str, title: &str, id: &str, set: &str, version: &str, invalid: bool) -> String {
    let folder = library.join(slug);
    copy_dir(&fixture.join("library/kit-song-arena"), &folder);
    let entry = make_pack(&folder.join("packs").join(id), id, set, version, invalid);
    fs::copy(fixture.join("preview.png"), folder.join(format!("pack-{id}.png"))).unwrap();
    let mut manifest: serde_json::Value = serde_json::from_str(&fs::read_to_string(folder.join("manifest.json")).unwrap()).unwrap();
    let marines = &modkit::builtin_packs()[0];
    manifest["format"] = 4.into();
    manifest["slug"] = slug.into();
    manifest["title"] = title.into();
    manifest["requires"].as_array_mut().unwrap().push(format!("enemySet:{set}").into());
    manifest["packs"] = serde_json::json!([{"id": marines.id, "version": marines.version, "sha256": marines.sha256, "name": "Marines", "author": "Gunkata", "builtin": true,
        "enemy_sets": ["Marines"], "prop_materials": [], "path": null, "preview": null}, entry]);
    fs::write(folder.join("manifest.json"), manifest.to_string()).unwrap();
    entry["sha256"].as_str().unwrap().to_string()
}

/// A patched game and a library with one level that brings the enemy set "Sentinels".
fn pack_world(fixture: &Path) -> (World, String) {
    let mut world = install_world(fixture);
    let library = world.dir.path().join("packlib");
    let sha = pack_level(&library, fixture, "sentinel-song-arena", "Sentinel Song - Arena", "test.sentinels", "Sentinels", "1.0.0", false);
    copy_dir(&fixture.join("library/kit-song-arena"), &library.join("kit-song-arena"));
    world.env.settings.index_source = library.to_string_lossy().into();
    patch(&world, None).0.unwrap();
    (world, sha)
}

fn pack_request(fixture: &Path, slug: &str, allow: bool) -> install::Request {
    install::Request { slug: slug.into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), allow_rebuild: allow, ..Default::default() }
}

fn builds(world: &World) -> Vec<String> {
    world.patcher_calls().into_iter().filter(|call| call.starts_with("build")).collect()
}

fn sidecar_on_headset(world: &World) -> PathBuf {
    PathBuf::from(format!("{}.gunkata.json", world.obb().display()))
}

#[test]
fn a_level_with_enemies_of_its_own_asks_once_then_rebuilds_the_game_file_and_is_sent() {
    let Some(fixture) = fixture() else { return };
    let (world, sha) = pack_world(fixture);
    let default_build = fs::read(world.obb()).unwrap();
    assert!(sidecar_on_headset(&world).is_file(), "the build's record is left beside the game file");
    let backup = fs::read(modkit::paths(&world.env.data).backup).unwrap();
    // The library names the level's packs; the kit's own is recognised by its hash.
    let index = library::load_index(&library::parse_source(world.env.library_source()).unwrap()).unwrap();
    let entry = library::find(&index, "sentinel-song-arena").unwrap();
    assert_eq!(entry.packs.iter().map(|pack| (pack.id.as_str(), pack.builtin)).collect::<Vec<_>>(), [("gunkata.marines", true), ("test.sentinels", false)]);
    assert_eq!(entry.packs[1].path.as_deref(), Some("sentinel-song-arena/packs/test.sentinels"));
    assert_eq!(entry.packs[1].preview.as_deref(), Some("sentinel-song-arena/pack-test.sentinels.png"));

    // Without the person's word nothing is built and nothing is copied: the one question is asked.
    let calls = world.calls().matches("push").count();
    let (result, progress) = run_install(&world, &pack_request(fixture, "sentinel-song-arena", false));
    let error = result.unwrap_err();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("needs_pack_rebuild", QUESTION));
    assert!(error.hint.contains("Sentinels by Tester") && error.hint.contains("backed up"), "{}", error.hint);
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert_eq!((world.calls().matches("push").count(), builds(&world).len()), (calls, 1));
    assert!(packs::stored(&world.env.data, &sha).is_none());

    // With it: the pack is fetched and checked, the game file is built from the backup with it, checked, copied and
    // verified, and the send goes on by itself.
    let request = pack_request(fixture, "sentinel-song-arena", true);
    assert_eq!(install::steps(&request).len(), 9);
    let (result, progress) = run_install(&world, &request);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:done", "8:done", "9:done"]);
    assert!(progress.iter().any(|p| p.step == 3 && p.state == "done" && p.detail == "Added: Sentinels."));
    let game = fs::read(world.obb()).unwrap();
    assert!(game.starts_with(&default_build) && String::from_utf8_lossy(&game).ends_with(&format!("PACK {sha}\n")), "the default build plus the pack");
    assert_eq!(world.patcher_calls().iter().filter(|call| call.contains("--packs")).collect::<Vec<_>>(), ["build --packs test.sentinels", "verify --packs test.sentinels"]);
    assert!(world.patcher_calls().contains(&"packs validate".to_string()));
    assert!(world.levels().join("zip/Gunkata-sentinel-song-arena.zip").exists());
    assert_eq!(fs::read(modkit::paths(&world.env.data).backup).unwrap(), backup, "the backup is only read");
    let stored = packs::stored(&world.env.data, &sha).unwrap();
    assert_eq!(stored, world.env.data.join("packs").join(&sha));
    assert!(stored.join("meshes/body.mesh").is_file());
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(status.file.kind == "patched" && status.file.has_pack(&sha) && status.file.features.contains(&"enemySet:Sentinels".to_string()));
    assert!(status.file.packs.iter().any(|pack| pack.id == "gunkata.marines" && pack.builtin));
    let record: serde_json::Value = serde_json::from_str(&fs::read_to_string(sidecar_on_headset(&world)).unwrap()).unwrap();
    assert_eq!(record["output_sha256"], status.file.sha256);
    let records = packs::load_records(&world.env.data, SERIAL);
    assert_eq!(records.levels["gunkata-sentinel-song-arena"].packs[0].sha256, sha);

    // The game has them now: sending the level again is as quick as any other, with or without the permission.
    let before = world.patcher_calls().len();
    let (result, progress) = run_install(&world, &install::Request { replace_existing: true, ..pack_request(fixture, "sentinel-song-arena", false) });
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:skipped", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    let (result, progress) = run_install(&world, &install::Request { replace_existing: true, ..request.clone() });
    result.unwrap();
    assert_eq!(states(&progress)[2], "3:skipped");
    assert_eq!(world.patcher_calls().len(), before, "nothing was built or checked again");

    // "Patch my game" again keeps what the levels on the headset need; a level without packs of its own is sent as ever.
    let (again, progress) = patch(&world, None);
    assert!(again.unwrap().file.has_pack(&sha));
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:skipped", "6:done"]);
    run_install(&world, &pack_request(fixture, "kit-song-arena", false)).0.unwrap();

    // Another computer (no record of this build here) learns what the file is from the record beside it, confirmed by the hash.
    fs::write(world.env.data.join("modkit/known.json"), serde_json::json!([{ "sha256": sha256_bytes(ORIGINAL), "kind": "original",
        "game_version": "1.6.0.2", "label": "Original game file", "features": [] }]).to_string()).unwrap();
    assert_eq!(modkit::game_file(&world.adb(), &world.env.data).unwrap().kind, "unknown");
    let learnt = modkit::game_file_hinted(&world.env, &world.adb()).unwrap();
    assert!(learnt.kind == "patched" && learnt.has_pack(&sha) && learnt.label.contains("another computer"), "{learnt:?}");
    // A record that describes another file is not believed.
    fs::write(world.env.data.join("modkit/known.json"), "[]").unwrap();
    fs::write(sidecar_on_headset(&world), fs::read_to_string(sidecar_on_headset(&world)).unwrap().replace(&learnt.sha256, &"0".repeat(64))).unwrap();
    assert_eq!(modkit::game_file_hinted(&world.env, &world.adb()).unwrap().kind, "unknown");
}

#[test]
fn a_rebuild_cut_off_during_the_copy_is_finished_by_sending_again() {
    let Some(fixture) = fixture() else { return };
    let (world, sha) = pack_world(fixture);
    let request = pack_request(fixture, "sentinel-song-arena", true);
    // The cable comes out while the new game file is copied: the headset keeps no half file.
    world.set_devices(serde_json::json!([{ "serial": SERIAL, "state": "device", "model": "Quest_3", "product": "eureka", "version": "1.6.0.2", "drop_push": true }]));
    let (result, progress) = run_install(&world, &request);
    let error = result.unwrap_err();
    assert!(error.message.contains("did not finish") && error.hint.contains("Send to headset") && error.hint.contains("untouched"), "{error:?}");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:failed"]);
    assert!(!world.obb().exists() && modkit::paths(&world.env.data).backup.is_file());
    world.set_devices(serde_json::json!([{ "serial": SERIAL, "state": "device", "model": "Quest_3", "product": "eureka", "version": "1.6.0.2" }]));
    // The game has no data file now. The send says what it would do, and does it when allowed: only the copy is repeated.
    assert_eq!(run_install(&world, &pack_request(fixture, "sentinel-song-arena", false)).0.unwrap_err().code, "needs_pack_rebuild");
    let built = builds(&world).len();
    let (result, progress) = run_install(&world, &request);
    result.unwrap();
    assert_eq!(states(&progress).len(), 9);
    assert_eq!(builds(&world).len(), built, "the file that was built is copied; it is not built again");
    assert!(String::from_utf8_lossy(&fs::read(world.obb()).unwrap()).ends_with(&format!("PACK {sha}\n")));
    assert!(world.levels().join("zip/Gunkata-sentinel-song-arena.zip").exists());

    // "Patch my game" is the other way to finish such a copy, and it puts back the file with the level's enemies.
    fs::remove_file(world.obb()).unwrap();
    let (again, progress) = patch(&world, None);
    assert!(again.unwrap().file.has_pack(&sha));
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:done", "6:done"]);

    // A cancel is obeyed before the copy starts, never during it: the file on the headset is the old one, whole.
    let library = PathBuf::from(&world.env.settings.index_source);
    pack_level(&library, fixture, "drone-song-arena", "Drone Song - Arena", "test.drones", "Drones", "1.0.0", false);
    let before = fs::read(world.obb()).unwrap();
    let request = pack_request(fixture, "drone-song-arena", true);
    let adb = world.adb();
    let cancel = AtomicBool::new(false);
    let report = |progress: Progress| {
        if progress.state == "note" && progress.detail.contains("Checking the new game file") {
            cancel.store(true, Ordering::SeqCst);
        }
    };
    let mut job = Job::new(install::steps(&request), &cancel, &report);
    let error = install::install(&world.env, Some(&adb), &request, &mut job).unwrap_err();
    assert_eq!(error.code, "cancelled");
    assert_eq!(fs::read(world.obb()).unwrap(), before);
    assert!(modkit::paths(&world.env.data).backup.is_file());
}

#[test]
fn a_pack_that_is_not_what_the_level_names_or_that_the_helper_refuses_is_never_used() {
    let Some(fixture) = fixture() else { return };
    let (world, sha) = pack_world(fixture);
    let library = PathBuf::from(&world.env.settings.index_source);
    let request = pack_request(fixture, "sentinel-song-arena", true);
    let game = fs::read(world.obb()).unwrap();
    let refused = |code: &str, why: &str| {
        let (result, progress) = run_install(&world, &request);
        let error = result.unwrap_err();
        assert_eq!(error.code, code, "{why}: {error:?}");
        assert!(error.hint.contains("othing was changed"), "{}", error.hint);
        assert_eq!(states(&progress), ["1:done", "2:done", "3:failed"]);
        assert_eq!(fs::read(world.obb()).unwrap(), game, "{why}: the game file is untouched");
        assert_eq!(builds(&world).len(), 1, "{why}: nothing was built");
        assert!(packs::stored(&world.env.data, &sha).is_none() && !world.env.data.join("packs").join(&sha).exists(), "{why}: nothing is kept");
    };
    // One byte of a mesh file changed on the way.
    let mesh = library.join("sentinel-song-arena/packs/test.sentinels/meshes/body.mesh");
    let good = fs::read(&mesh).unwrap();
    fs::write(&mesh, b"the mesh of test.sentinels 1.0.X").unwrap();
    refused("pack_hash_mismatch", "a changed data file");
    fs::write(&mesh, &good).unwrap();
    // Another pack.json than the one the level names (its hash is the pack's identity).
    let json = library.join("sentinel-song-arena/packs/test.sentinels/pack.json");
    let described = fs::read_to_string(&json).unwrap();
    fs::write(&json, described.replace("Tester", "Someone else")).unwrap();
    refused("pack_hash_mismatch", "a changed pack.json");
    // A file name that would leave the pack's folder is refused before anything is fetched under it.
    let mut hostile: serde_json::Value = serde_json::from_str(&described).unwrap();
    hostile["files"]["../../escape.sh"] = serde_json::json!({"bytes": 1, "sha256": "0".repeat(64)});
    let text = hostile.to_string();
    fs::write(&json, &text).unwrap();
    let manifest_path = library.join("sentinel-song-arena/manifest.json");
    let manifest = fs::read_to_string(&manifest_path).unwrap();
    fs::write(&manifest_path, manifest.replace(&sha, &sha256_bytes(text.as_bytes()))).unwrap();
    let (result, _) = run_install(&world, &request);
    assert_eq!(result.unwrap_err().code, "pack_invalid");
    assert!(!world.dir.path().join("escape.sh").exists() && !world.env.data.join("escape.sh").exists());
    fs::write(&json, &described).unwrap();
    fs::write(&manifest_path, &manifest).unwrap();
    assert!(packs::file_name_ok("meshes/body.mesh") && packs::file_name_ok("a.mesh"));
    for bad in ["../x", "/x", "a/b/c", "A.mesh", ".hidden", "a\\b", "meshes/../x", ""] {
        assert!(!packs::file_name_ok(bad), "{bad}");
    }

    // Every hash is right, and the helper's reader refuses the pack: it is not kept and not built in.
    let bad = pack_level(&library, fixture, "broken-song-arena", "Broken Song - Arena", "test.broken", "Broken", "1.0.0", true);
    let (result, progress) = run_install(&world, &pack_request(fixture, "broken-song-arena", true));
    let error = result.unwrap_err();
    assert_eq!(error.code, "pack_invalid");
    assert!(error.message.contains("\"Broken\"") && error.message.contains("degenerate"), "{}", error.message);
    assert_eq!(states(&progress), ["1:done", "2:done", "3:failed"]);
    assert!(!world.env.data.join("packs").join(&bad).exists());
    assert_eq!((fs::read(world.obb()).unwrap() == game, builds(&world).len()), (true, 1));

    // The good pack still installs afterwards.
    run_install(&world, &request).0.unwrap();
    assert!(packs::stored(&world.env.data, &sha).is_some());
}

#[test]
fn two_levels_whose_packs_claim_the_same_name_cannot_be_on_the_headset_together() {
    let Some(fixture) = fixture() else { return };
    let (world, sha) = pack_world(fixture);
    let library = PathBuf::from(&world.env.settings.index_source);
    // Another author's "Sentinels", the same pack in a newer version, and a second level that uses the very same pack.
    pack_level(&library, fixture, "rival-song-arena", "Rival Song - Arena", "other.sentinels", "Sentinels", "1.0.0", false);
    pack_level(&library, fixture, "newer-song-arena", "Newer Song - Arena", "test.sentinels", "Sentinels", "1.1.0", false);
    let same = pack_level(&library, fixture, "twin-song-arena", "Twin Song - Arena", "test.sentinels", "Sentinels", "1.0.0", false);
    assert_eq!(same, sha, "a pack is its bytes: the same pack in two levels is one pack");
    run_install(&world, &pack_request(fixture, "sentinel-song-arena", true)).0.unwrap();
    let game = fs::read(world.obb()).unwrap();
    for (slug, what) in [("rival-song-arena", "enemies called \"Sentinels\" from two different packs"), ("newer-song-arena", "in two different versions (1.1.0 and 1.0.0)")] {
        let (result, progress) = run_install(&world, &pack_request(fixture, slug, true));
        let error = result.unwrap_err();
        assert_eq!(error.code, "pack_conflict");
        assert!(error.message.contains("\"Sentinel Song - Arena\", which is on the headset") && error.message.contains(what), "{}", error.message);
        assert!(error.hint.contains("Remove \"Sentinel Song - Arena\""), "{}", error.hint);
        assert_eq!(states(&progress), ["1:done", "2:failed"]);
    }
    assert_eq!((fs::read(world.obb()).unwrap() == game, builds(&world).len()), (true, 2));
    // The twin shares the pack: it goes straight through.
    let (result, progress) = run_install(&world, &pack_request(fixture, "twin-song-arena", false));
    result.unwrap();
    assert_eq!(states(&progress).len(), 8);
    // Once the first level is gone from the headset (removed in the game, say), the rival may come; the twin still needs its pack.
    fs::remove_file(world.levels().join("zip/Gunkata-sentinel-song-arena.zip")).unwrap();
    assert_eq!(run_install(&world, &pack_request(fixture, "rival-song-arena", true)).0.unwrap_err().code, "pack_conflict");
    fs::remove_file(world.levels().join("zip/Gunkata-twin-song-arena.zip")).unwrap();
    run_install(&world, &pack_request(fixture, "rival-song-arena", true)).0.unwrap();
    let text = String::from_utf8_lossy(&fs::read(world.obb()).unwrap()).to_string();
    assert_eq!(text.matches("PACK ").count(), 1, "the pack that clashes with the new one is not kept: {text}");
}

#[test]
fn removing_a_level_keeps_its_enemies_unless_asked_and_settings_lists_the_packs() {
    let Some(fixture) = fixture() else { return };
    let (world, sha) = pack_world(fixture);
    let default_build = fs::read(world.obb()).unwrap();
    let adb = world.adb();
    run_install(&world, &pack_request(fixture, "sentinel-song-arena", true)).0.unwrap();
    let with_pack = fs::read(world.obb()).unwrap();

    // Settings: the kit's own first, then the level's, with who made it, its size and the level that uses it.
    let listed = packs::list(&world.env, Some(&adb)).unwrap();
    assert_eq!(listed.iter().map(|pack| pack.pack.label()).collect::<Vec<_>>(), ["Marines", "Programs", "Sentinels"]);
    let sentinels = &listed[2];
    assert!(sentinels.stored && sentinels.in_game && sentinels.stored_bytes > 0 && sentinels.pack.author == "Tester");
    assert_eq!(sentinels.used_by, ["Sentinel Song - Arena"]);
    assert!(listed[0].pack.builtin && listed[0].in_game && !listed[0].stored);
    assert_eq!(packs::remove(&world.env, Some(&adb), &listed[0].pack.sha256).unwrap_err().code, "pack_builtin");
    let in_use = packs::remove(&world.env, Some(&adb), &sha).unwrap_err();
    assert!(in_use.code == "pack_in_use" && in_use.message.contains("Sentinel Song - Arena"), "{in_use:?}");

    // The level is removed. Its enemies are named as no longer needed; by default they stay, and nothing is rebuilt.
    device::remove_level(&adb, "Gunkata-sentinel-song-arena.zip", "zip").unwrap();
    let orphans = packs::after_removal(&world.env, &adb, "Gunkata-sentinel-song-arena.zip").unwrap();
    assert_eq!(orphans.iter().map(|pack| pack.sha256.as_str()).collect::<Vec<_>>(), [sha.as_str()]);
    assert_eq!(fs::read(world.obb()).unwrap(), with_pack);
    assert!(packs::load_records(&world.env.data, SERIAL).levels.is_empty());
    // Kept: the level comes back without a rebuild.
    let built = builds(&world).len();
    let (result, progress) = run_install(&world, &pack_request(fixture, "sentinel-song-arena", false));
    result.unwrap();
    assert_eq!((states(&progress).len(), builds(&world).len()), (8, built));

    // Removed again, and this time the enemies are taken out: the game file is built again without them.
    device::remove_level(&adb, "Gunkata-sentinel-song-arena.zip", "zip").unwrap();
    assert_eq!(packs::after_removal(&world.env, &adb, "Gunkata-sentinel-song-arena.zip").unwrap().len(), 1);
    assert_eq!(packs::remove(&world.env, Some(&adb), &sha).unwrap_err().code, "pack_in_game");
    let (result, progress) = run_job(&packs::SYNC_STEPS, None, |job| packs::sync(&world.env, &adb, job));
    assert!(!result.unwrap().file.has_pack(&sha));
    assert_eq!(states(&progress), ["1:done", "2:done"]);
    assert_eq!(fs::read(world.obb()).unwrap(), default_build, "the default build again: the base and the kit's own packs");
    assert_eq!(world.patcher_calls().last().map(String::as_str), Some("verify"));
    // With nothing to take out, nothing is built.
    let (_, progress) = run_job(&packs::SYNC_STEPS, None, |job| packs::sync(&world.env, &adb, job));
    assert_eq!(states(&progress), ["1:done", "2:skipped"]);
    // Now the pack can leave this computer too.
    packs::remove(&world.env, Some(&adb), &sha).unwrap();
    assert!(packs::stored(&world.env.data, &sha).is_none());
    assert_eq!(packs::list(&world.env, Some(&adb)).unwrap().len(), 2);
    // A level without packs of its own leaves nothing behind when it is removed.
    run_install(&world, &pack_request(fixture, "kit-song-arena", false)).0.unwrap();
    assert!(packs::after_removal(&world.env, &adb, "Gunkata-kit-song-arena.zip").unwrap().is_empty());
}

#[test]
fn a_pack_gone_from_this_computer_is_fetched_again_or_patching_stops_and_asks() {
    let Some(fixture) = fixture() else { return };
    let (world, sha) = pack_world(fixture);
    let default_build = fs::read(world.obb()).unwrap();
    let adb = world.adb();
    run_install(&world, &pack_request(fixture, "sentinel-song-arena", true)).0.unwrap();
    let with_pack = fs::read(world.obb()).unwrap();
    let patch_again = |without: bool| run_job(&modkit::PATCH_STEPS, None, |job| modkit::patch(&world.env, &adb, job, without));
    let store = world.env.data.join("packs").join(&sha);
    let in_library = world.dir.path().join("packlib/sentinel-song-arena/packs");

    // The pack is gone from the store, and the library still has it: patching fetches it again and keeps the enemies.
    fs::remove_dir_all(&store).unwrap();
    let (result, _) = patch_again(false);
    let outcome = result.unwrap();
    assert!(outcome.file.has_pack(&sha) && outcome.needs_pack.is_empty() && packs::stored(&world.env.data, &sha).is_some());
    assert_eq!(fs::read(world.obb()).unwrap(), with_pack);

    // Gone from both: nothing is built and nothing is copied. The app says which level needs it and what can be done.
    fs::remove_dir_all(&store).unwrap();
    fs::rename(&in_library, in_library.with_extension("away")).unwrap();
    let (built, pushes) = (builds(&world).len(), world.calls().matches("push").count());
    let (result, progress) = patch_again(false);
    let error = result.unwrap_err();
    assert_eq!(error.code, "packs_unavailable");
    assert!(error.message.contains("\"Sentinel Song - Arena\"") && error.message.contains("\"Sentinels\"") && error.message.contains("could not be fetched again"), "{}", error.message);
    assert!(error.hint.contains("Nothing was changed") && error.hint.contains("rebuild without it") && error.hint.contains("cancel"), "{}", error.hint);
    assert!(progress.is_empty(), "no step was started");
    assert_eq!((builds(&world).len(), world.calls().matches("push").count()), (built, pushes));
    assert_eq!(fs::read(world.obb()).unwrap(), with_pack);
    // Taking unused enemies out, which builds too, stops the same way and names the level.
    let (result, _) = run_job(&packs::SYNC_STEPS, None, |job| packs::sync(&world.env, &adb, job));
    let error = result.unwrap_err();
    assert!(error.code == "pack_missing" && error.message.contains("Sentinel Song - Arena"), "{error:?}");
    assert_eq!(fs::read(world.obb()).unwrap(), with_pack);

    // "Rebuild without it": the default build goes on the headset, and the level is marked as needing its pack.
    let (result, progress) = patch_again(true);
    let outcome = result.unwrap();
    assert_eq!(outcome.needs_pack, ["Sentinel Song - Arena"]);
    assert!(outcome.message.contains("without the enemies of \"Sentinel Song - Arena\"") && outcome.message.contains("Installed page"), "{}", outcome.message);
    assert_eq!(states(&progress).last().map(String::as_str), Some("6:done"));
    assert_eq!(fs::read(world.obb()).unwrap(), default_build);
    assert!(packs::load_records(&world.env.data, SERIAL).levels["gunkata-sentinel-song-arena"].needs_pack);
    let mut installed = device::list_levels(&adb).unwrap();
    packs::flag_installed(&world.env, &adb, &mut installed);
    assert_eq!(installed.iter().filter(|level| level.needs_pack).map(|level| level.name.as_str()).collect::<Vec<_>>(), ["Gunkata-sentinel-song-arena.zip"]);
    // No later build asks for the pack of a level that is marked: patching and tidying work as on any headset.
    let (result, _) = patch_again(false);
    assert!(result.unwrap().needs_pack.is_empty());
    let (result, progress) = run_job(&packs::SYNC_STEPS, None, |job| packs::sync(&world.env, &adb, job));
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped"]);
    // Sending it while the pack cannot be had says so and changes nothing.
    let error = run_install(&world, &install::Request { replace_existing: true, ..pack_request(fixture, "sentinel-song-arena", true) }).0.unwrap_err();
    assert_eq!(error.code, "pack_missing");
    assert_eq!(fs::read(world.obb()).unwrap(), default_build);

    // The pack is back in the library: sending the level again restores its enemies and clears the mark.
    fs::rename(in_library.with_extension("away"), &in_library).unwrap();
    run_install(&world, &install::Request { replace_existing: true, ..pack_request(fixture, "sentinel-song-arena", true) }).0.unwrap();
    assert_eq!(fs::read(world.obb()).unwrap(), with_pack);
    assert!(!packs::load_records(&world.env.data, SERIAL).levels["gunkata-sentinel-song-arena"].needs_pack);
    let mut installed = device::list_levels(&adb).unwrap();
    packs::flag_installed(&world.env, &adb, &mut installed);
    assert!(installed.iter().all(|level| !level.needs_pack));

    // A level copied to the headset by hand that names enemies the game file does not hold is marked too.
    let by_hand = world.levels().join("mix/By hand");
    fs::create_dir_all(&by_hand).unwrap();
    fs::write(by_hand.join("level.pw"), r#"{"sceneDisplayName": "By hand", "enemySet": "Ghosts"}"#).unwrap();
    let mut installed = device::list_levels(&adb).unwrap();
    packs::flag_installed(&world.env, &adb, &mut installed);
    assert_eq!(installed.iter().filter(|level| level.needs_pack).map(|level| level.name.as_str()).collect::<Vec<_>>(), ["By hand"]);
}

#[test]
fn with_packs_switched_off_remotely_such_levels_are_not_available_and_nothing_else_changes() {
    let Some(fixture) = fixture() else { return };
    let (mut world, sha) = pack_world(fixture);
    world.env.remote.features.insert("packs".into(), false);
    let game = fs::read(world.obb()).unwrap();
    for allow in [false, true] {
        let (result, progress) = run_install(&world, &pack_request(fixture, "sentinel-song-arena", allow));
        let error = result.unwrap_err();
        assert_eq!((error.code.as_str(), error.message.as_str()), ("packs_off", "This level is not available right now."));
        assert_eq!(states(&progress), ["1:done", "2:failed"]);
    }
    assert!(fs::read(world.obb()).unwrap() == game && packs::stored(&world.env.data, &sha).is_none() && builds(&world).len() == 1);
    // Levels that need only what Gunkata itself has, and patching, are as before.
    run_install(&world, &pack_request(fixture, "kit-song-arena", false)).0.unwrap();
    assert_eq!(states(&patch(&world, None).1), ["1:done", "2:skipped", "3:skipped", "4:skipped", "5:skipped", "6:done"]);
    // Switched on again (the default when the document says nothing), the level installs.
    world.env.remote.features.clear();
    run_install(&world, &pack_request(fixture, "sentinel-song-arena", true)).0.unwrap();
}

#[test]
fn without_the_original_on_this_computer_new_enemies_cannot_be_added_and_the_game_is_left_alone() {
    let Some(fixture) = fixture() else { return };
    let (world, _) = pack_world(fixture);
    let backup = modkit::paths(&world.env.data).backup;
    fs::rename(&backup, world.dir.path().join("moved.obb")).unwrap();
    let game = fs::read(world.obb()).unwrap();
    let (result, progress) = run_install(&world, &pack_request(fixture, "sentinel-song-arena", true));
    let error = result.unwrap_err();
    assert_eq!(error.code, "no_original");
    assert!(error.message.contains("no backup of your original game file") && error.hint.contains("keep working"), "{error:?}");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:failed"]);
    assert_eq!(fs::read(world.obb()).unwrap(), game);
    // A game that was never set up is led to setup first, as for any Gunkata level.
    fs::write(world.obb(), ORIGINAL).unwrap();
    assert_eq!(run_install(&world, &pack_request(fixture, "sentinel-song-arena", true)).0.unwrap_err().code, "needs_setup");
}

#[test]
fn a_library_on_the_web_lists_packs_once_in_a_catalogue_and_they_are_fetched_from_there() {
    let Some(fixture) = fixture() else { return };
    let (mut world, sha) = pack_world(fixture);
    let folder = PathBuf::from(&world.env.settings.index_source);
    // index.json as `share_level.py index` writes it for format 4: levels name their packs, the catalogue says where each is.
    let scanned = library::load_index(&library::Source::Folder(folder.clone())).unwrap();
    assert_eq!(scanned.format, 3);
    let mut levels = serde_json::to_value(&scanned.levels).unwrap();
    let mut catalogue = Vec::new();
    for level in levels.as_array_mut().unwrap() {
        let slug = level["slug"].clone();
        for pack in level["packs"].as_array_mut().unwrap() {
            if pack["builtin"] == false {
                let mut listed = pack.clone();
                listed["levels"] = serde_json::json!([slug]);
                catalogue.push(listed);
            }
            pack["path"] = serde_json::Value::Null;
        }
    }
    fs::write(folder.join("index.json"), serde_json::json!({"format": 4, "title": "Test", "levels": levels, "packs": catalogue}).to_string()).unwrap();
    let (address, server) = serve_logged(folder.clone());
    world.env.settings.index_source = format!("{address}/index.json");
    let index = library::load_index(&library::parse_source(world.env.library_source()).unwrap()).unwrap();
    assert_eq!((index.format, index.packs.len(), index.levels.len()), (4, 1, 2));
    let entry = library::find(&index, "sentinel-song-arena").unwrap();
    assert_eq!(entry.packs[1].path.as_deref(), Some("sentinel-song-arena/packs/test.sentinels"), "from the catalogue");
    assert!(library::find(&index, "kit-song-arena").unwrap().packs.is_empty(), "a format 3 level beside it reads as before");
    run_install(&world, &pack_request(fixture, "sentinel-song-arena", true)).0.unwrap();
    let fetched: Vec<String> = server.log.lock().unwrap().iter().filter(|line| line.contains("/packs/")).cloned().collect();
    assert_eq!(fetched, ["sentinel-song-arena/packs/test.sentinels/pack.json 200", "sentinel-song-arena/packs/test.sentinels/meshes/body.mesh 200"]);
    assert!(packs::stored(&world.env.data, &sha).is_some());
    // A pack that is in the store is not fetched again.
    run_install(&world, &install::Request { replace_existing: true, ..pack_request(fixture, "sentinel-song-arena", true) }).0.unwrap();
    assert_eq!(server.log.lock().unwrap().iter().filter(|line| line.contains("/packs/")).count(), 2);
    // A catalogue that points outside the library, and a format this app does not know, are refused whole.
    let text = fs::read_to_string(folder.join("index.json")).unwrap();
    fs::write(folder.join("index.json"), text.replace("\"sentinel-song-arena/packs/test.sentinels\"", "\"../elsewhere\"")).unwrap();
    assert_eq!(library::load_index(&library::Source::Folder(folder.clone())).unwrap_err().code, "bad_index");
    fs::write(folder.join("index.json"), text.replace("\"format\":4,\"levels\"", "\"format\":5,\"levels\"")).unwrap();
    let error = library::load_index(&library::Source::Folder(folder.clone())).unwrap_err();
    assert!(error.code == "bad_index" && error.hint.contains("Update the app"), "{error:?}");
}

#[test]
fn a_submission_with_a_pack_is_shown_with_it_and_tested_with_it() {
    let Some(fixture) = fixture() else { return };
    let (mut world, _) = pack_world(fixture);
    // What `review.py fetch 14` leaves: the packed level with its pack beside it.
    let reviews = world.dir.path().join("review");
    let folder = reviews.join("14-walker-song-arena");
    let sha = pack_level(&folder, fixture, "walker-song-arena", "Walker Song - Arena", "test.walkers", "Walkers", "1.0.0", false);
    fs::write(folder.join("review.json"), serde_json::json!({"issue": 14, "title": "Submission: Walker Song - Arena", "author": "someone", "slug": "walker-song-arena",
        "url": "https://github.com/o/r/issues/14", "fetched": "2026-11-29", "ok": true, "problems": [], "skipped": []}).to_string()).unwrap();
    world.env.settings.review_dir = reviews.to_string_lossy().into();
    let items = review::list(&reviews).unwrap();
    let pack = items[0].level.packs.iter().find(|pack| !pack.builtin).unwrap();
    assert_eq!((pack.label().as_str(), pack.author.as_str(), pack.triangles, pack.enemy_sets.as_slice()), ("Walkers", "Tester", Some(12), &["Walkers".to_string()][..]));
    assert!(pack.bytes.is_some_and(|bytes| bytes > 0));
    assert!(review::read_image(&reviews, &format!("14-walker-song-arena/{}", pack.preview.as_deref().unwrap())).unwrap().starts_with(b"\x89PNG"));
    let request = install::Request { review: Some(folder.clone()), ..pack_request(fixture, "walker-song-arena", false) };
    assert_eq!(run_install(&world, &request).0.unwrap_err().code, "needs_pack_rebuild");
    let (result, progress) = run_install(&world, &install::Request { allow_rebuild: true, ..request });
    assert!(result.unwrap().title.starts_with("REVIEW"));
    assert_eq!(states(&progress).len(), 9);
    assert!(String::from_utf8_lossy(&fs::read(world.obb()).unwrap()).ends_with(&format!("PACK {sha}\n")));
    assert!(world.levels().join("zip/Gunkata-review-walker-song-arena.zip").exists());
}

#[test]
fn the_submit_page_learns_a_levels_packs_from_the_zip_and_says_pack_problems_in_plain_words() {
    let Some(fixture) = fixture() else { return };
    let dir = tempfile::tempdir().unwrap();
    // A plain kit level: no packs of its own, and nothing that calls for a change to the kit.
    let described = submit::describe(&fixture.join("built-kit.zip")).unwrap();
    assert!(described.packs.is_empty() && described.packs_found && !described.needs_kit_change);
    // The builder records the packs in gunkata.pw_meta and writes their files beside the ZIP, in "Name.packs".
    let mut entries = gunkata_core::audio::levelzip::read(&fs::read(fixture.join("built-kit.zip")).unwrap()).unwrap();
    let level = entries.iter().position(|entry| entry.name == "level.pw").unwrap();
    let mut parsed: serde_json::Value = serde_json::from_slice(&entries[level].content().unwrap()).unwrap();
    parsed["enemySet"] = "Sentinels".into();
    let text = parsed.to_string();
    entries[level] = gunkata_core::audio::levelzip::Entry::new("level.pw", text.as_bytes(), 8);
    let zip = dir.path().join("Sentinel Level.zip");
    let own = make_pack(&dir.path().join("elsewhere"), "test.sentinels", "Sentinels", "1.0.0", false);
    let meta = serde_json::json!({"format": 1, "requires": {"packs": [{"id": own["id"], "version": "1.0.0", "sha256": own["sha256"], "name": "Sentinels", "enemy_sets": ["Sentinels"]}]}});
    let mut with_meta = entries.clone();
    with_meta.push(gunkata_core::audio::levelzip::Entry::new("gunkata.pw_meta", meta.to_string().as_bytes(), 8));
    fs::write(&zip, gunkata_core::audio::levelzip::write(&with_meta)).unwrap();
    let described = submit::describe(&zip).unwrap();
    assert_eq!(described.requires, ["obstacleSet:Hidden", "enemySet:Sentinels"]);
    assert_eq!(described.packs.iter().map(|pack| pack.id.as_str()).collect::<Vec<_>>(), ["test.sentinels"]);
    assert!(!described.packs_found && described.packs_dir.ends_with("Sentinel Level.packs") && !described.needs_kit_change);
    make_pack(&dir.path().join("Sentinel Level.packs/test.sentinels"), "test.sentinels", "Sentinels", "1.0.0", false);
    assert!(submit::describe(&zip).unwrap().packs_found);
    // The same level without a pack that provides its enemies needs something a level file cannot bring: only then
    // is a change to the kit (and its pull-request field) called for.
    fs::write(&zip, gunkata_core::audio::levelzip::write(&entries)).unwrap();
    let bare = submit::describe(&zip).unwrap();
    assert!(bare.needs_kit_change && bare.packs.is_empty());
    assert_eq!(submit::beyond_packs(&["obstacleSet:Hidden".into(), "enemySet:Marines".into(), "enemySet:Sentinels".into(), "soundSet:Lasers".into()], &described.packs), ["soundSet:Lasers"]);

    for code in ["missing_pack", "bad_pack", "pack_mismatch", "pack_validator_unavailable", "pack_collision", "unexpected_pack_file", "executable_in_pack", "packs_too_large"] {
        let (plain, hint) = submit::pack_problem(code, "packs/x: the kit said so").unwrap();
        assert!(!plain.contains('_') && plain.ends_with('.') && hint.contains("the kit said so"), "{code}: {plain} {hint}");
    }
    assert!(submit::pack_problem("no_source", "x").is_none());
}

// ---------------------------------------------------------------- the frozen helper and its packs

/// The whole path with what the real tools write: the builder's pack format, the share tool's format 4 folder and
/// index, and the app reading them. Only the headset and the patcher are stand-ins.
#[test]
fn a_real_pack_goes_from_a_built_level_to_a_submission_and_from_a_library_to_the_game() {
    let Some(fixture) = fixture() else { return };
    // Submitting: the packs beside the built ZIP are checked and carried in the one submission file.
    let mut world = World::new(Some("1.6.0.2"));
    world.env.settings.share_helper = share_helper(&world, Some(&fixture.join("preview.png")));
    fs::create_dir_all(world.env.data.join("sequences")).unwrap();
    fs::copy(fixture.join("sequences.json"), world.env.data.join("sequences/sequences.json")).unwrap();
    let described = submit::describe(&fixture.join("built-pack.zip")).unwrap();
    assert_eq!(described.packs.iter().map(|pack| pack.id.as_str()).collect::<Vec<_>>(), ["example.sentinel-squad"]);
    assert!(described.packs_found && !described.needs_kit_change, "{:?}", described.requires);
    let draft = submit::Draft { level_zip: fixture.join("built-pack.zip"), source_url: "https://www.youtube.com/watch?v=abc123".into(),
                                song_title: "Squad Song".into(), artist: "Nobody".into(), mapper: "Tester".into(), description: "With its own enemies.".into(),
                                ..Default::default() };
    let made = submit::prepare(&world.env, &draft, None, &|_| {}).unwrap();
    assert!(made.ok, "{:?}", made.problems);
    let names = zip_names(Path::new(&made.file));
    for name in ["squad-song-arena/manifest.json", "squad-song-arena/level.gunkata.zip", "squad-song-arena/packs/example.sentinel-squad/pack.json",
                 "squad-song-arena/packs/example.sentinel-squad/meshes/sentinels_1sh_body.mesh"] {
        assert!(names.contains(&name.to_string()), "{name} is not in {names:?}");
    }
    assert!(!names.iter().any(|name| name.ends_with(".py") || name.ends_with(".sh")));

    // Installing: the library the share tool wrote lists the pack; the app fetches it by hash, has it checked and builds it in.
    let mut world = install_world(fixture);
    world.env.settings.index_source = fixture.join("library-packs").to_string_lossy().into();
    patch(&world, None).0.unwrap();
    let index = library::load_index(&library::parse_source(world.env.library_source()).unwrap()).unwrap();
    assert_eq!((index.format, index.packs.len()), (4, 1));
    let entry = library::find(&index, "squad-song-arena").unwrap();
    let pack = entry.packs.iter().find(|pack| !pack.builtin).unwrap().clone();
    assert_eq!((pack.id.as_str(), pack.enemy_sets.clone(), pack.path.as_deref()), ("example.sentinel-squad", vec!["Sentinels".to_string()], Some("squad-song-arena/packs/example.sentinel-squad")));
    assert_eq!(sha256_bytes(&fs::read(fixture.join("library-packs/squad-song-arena/packs/example.sentinel-squad/pack.json")).unwrap()), pack.sha256);
    assert_eq!(run_install(&world, &pack_request(fixture, "squad-song-arena", false)).0.unwrap_err().code, "needs_pack_rebuild");
    let (result, progress) = run_install(&world, &pack_request(fixture, "squad-song-arena", true));
    result.unwrap();
    assert_eq!(states(&progress).len(), 9);
    let stored = packs::stored(&world.env.data, &pack.sha256).unwrap();
    assert!(stored.join("meshes/sentinels_4sh_body.mesh").is_file());
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(status.file.has_pack(&pack.sha256) && status.file.features.contains(&"enemySet:Sentinels".to_string()));
    // A format 3 level from the same library is sent as it always was.
    let (result, progress) = run_install(&world, &pack_request(fixture, "kit-song-arena", false));
    result.unwrap();
    assert_eq!(states(&progress).len(), 8);
}

/// The helper as it ships inside the app (`sh app/helper/build.sh` makes it), when it has been built here.
fn frozen_helper() -> Option<PathBuf> {
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../helper/dist/gunkata-modkit").join(gunkata_core::platform::exe("gunkata-modkit"));
    path.is_file().then_some(path)
}

/// Run the helper and return its one result line.
fn helper_result(helper: &Path, args: &[&std::ffi::OsStr]) -> serde_json::Value {
    let output = std::process::Command::new(helper).args(args).output().unwrap();
    String::from_utf8_lossy(&output.stdout).lines().rev().find_map(|line| serde_json::from_str::<serde_json::Value>(line).ok().filter(|value| value["event"] == "result"))
        .unwrap_or_else(|| panic!("the helper gave no result: {}", String::from_utf8_lossy(&output.stderr)))
}

/// A helper frozen without `modkit/packs/` refuses every build (`missing_builtin_packs`). This runs whenever the
/// frozen helper is here: it must know the pack format, carry the kit's own two packs and read a pack.
#[test]
fn the_frozen_helper_carries_the_kits_own_packs_and_reads_a_pack() {
    let Some(helper) = frozen_helper() else {
        assert!(std::env::var_os("GUNKATA_REQUIRE_FROZEN_HELPER").is_none(), "no frozen helper at app/helper/dist, and GUNKATA_REQUIRE_FROZEN_HELPER is set");
        println!("SKIPPED: no frozen helper at app/helper/dist (sh app/helper/build.sh)");
        return;
    };
    let version = helper_result(&helper, &["version".as_ref()]);
    if version["pack_format"].is_null() && std::env::var_os("GUNKATA_REQUIRE_FROZEN_HELPER").is_none() {
        println!("SKIPPED: the frozen helper at app/helper/dist was built before asset packs. Build it again: sh app/helper/build.sh");
        return;
    }
    assert_eq!(version["pack_format"], 1, "{version}");
    let own: Vec<String> = modkit::builtin_packs().into_iter().map(|pack| pack.sha256).collect();
    assert_eq!(version["builtin_packs"].as_array().unwrap().iter().map(|pack| pack["sha256"].as_str().unwrap().to_string()).collect::<Vec<_>>(), own);
    let internal = helper.parent().unwrap().join("_internal/packs");
    for folder in ["marines", "programs"] {
        assert!(internal.join(folder).join("pack.json").is_file(), "the frozen helper does not carry packs/{folder}");
        let read = helper_result(&helper, &["packs".as_ref(), "validate".as_ref(), internal.join(folder).as_os_str()]);
        assert!(read["ok"] == true && read["packs"][0]["builtin"] == true && own.contains(&read["packs"][0]["sha256"].as_str().unwrap().to_string()), "{read}");
    }
    // A pack that is not the kit's own, read from the repository's example; and the build key of the default build.
    let example = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../modkit/examples/sentinels");
    let read = helper_result(&helper, &["packs".as_ref(), "validate".as_ref(), example.as_os_str()]);
    assert!(read["ok"] == true && read["packs"][0]["builtin"] == false && read["packs"][0]["provides"]["enemy_sets"][0] == "Sentinels", "{read}");
    let key = helper_result(&helper, &["packs".as_ref(), "key".as_ref()]);
    assert!(key["ok"] == true && key["build_key"].as_str().is_some_and(|key| key.len() == 64) && key["packs"].as_array().unwrap().len() == 2, "{key}");
    let bases = helper_result(&helper, &["packs".as_ref(), "bases".as_ref()]);
    assert!(bases["ok"] == true, "{bases}");
    // The descriptions of the game's builds are frozen in, and the Quest build is the one the helper works on.
    let builds = helper_result(&helper, &["platforms".as_ref()]);
    assert!(builds["ok"] == true && builds["default"] == "quest-1.6.0.2", "{builds}");
    assert!(builds["builds"].as_array().unwrap().iter().any(|build| build["id"] == "quest-1.6.0.2" && build["status"] == "supported"), "{builds}");
}

/// The frozen helper builds the default game file (the base and the kit's own two packs, with the Boltgun and the Magnum
/// in the gun case: kit 0.9.1, desktop-verified, not played) from the real original, byte for byte, and says which packs
/// are in it. `--legacy-pistol-swap` still makes the build that was played in a headset (every kit before 0.9.0).
///   GUNKATA_ORIGINAL_OBB=/path/to/main.2105.com.cloudheadgames.pistolwhip.obb cargo test -p gunkata-core --test backend the_frozen_helper_builds
/// Needs the frozen helper, about 4 GB of scratch space and a minute.
#[test]
fn the_frozen_helper_builds_the_proven_game_file_and_lists_its_packs() {
    let (Some(helper), Some(original)) = (frozen_helper(), std::env::var_os("GUNKATA_ORIGINAL_OBB")) else {
        println!("SKIPPED: needs the frozen helper (sh app/helper/build.sh) and GUNKATA_ORIGINAL_OBB");
        return;
    };
    let dir = tempfile::tempdir().unwrap();
    let out = dir.path().join("out").join(OBB_NAME);
    let work = dir.path().join("work");
    let built = helper_result(&helper, &["build".as_ref(), original.as_os_str(), out.as_os_str(), "--work".as_ref(), work.as_os_str()]);
    assert!(built["ok"] == true, "{built}");
    const PROVEN: &str = "74c4b437a197ff63b766f25b6e08f291d92e0d2fb7df6a04a55288eab652629a";
    const PLAYED: &str = "57a87be070f978fc9ca98195facb741cca19a8d6eeee817b7c874f072e5bae9d";
    assert_eq!(built["output_sha256"], PROVEN);
    assert_eq!(sha256_file(&out).unwrap(), PROVEN);
    let legacy = dir.path().join("legacy").join(OBB_NAME);
    let swapped = helper_result(&helper, &["build".as_ref(), original.as_os_str(), legacy.as_os_str(), "--work".as_ref(), work.as_os_str(), "--legacy-pistol-swap".as_ref()]);
    assert_eq!(swapped["output_sha256"], PLAYED, "the build players have is still reproduced: {swapped}");
    assert_eq!(sha256_file(&legacy).unwrap(), PLAYED);
    let _ = fs::remove_file(&legacy);
    assert!(sha256_file(Path::new(&original)).unwrap().starts_with("a82f1951"), "the original is only read");
    let listed = helper_result(&helper, &["packs".as_ref(), "list".as_ref(), out.as_os_str(), "--sha256".as_ref(), PROVEN.as_ref()]);
    assert!(listed["ok"] == true && listed["matches"] == true, "{listed}");
    assert_eq!(listed["packs"].as_array().unwrap().iter().map(|pack| pack["id"].as_str().unwrap()).collect::<Vec<_>>(), ["gunkata.marines", "gunkata.programs"]);
    assert_eq!(listed["build_key"], built["build_key"]);
    let other = helper_result(&helper, &["packs".as_ref(), "list".as_ref(), out.as_os_str(), "--sha256".as_ref(), "0".repeat(64).as_ref()]);
    assert_eq!(other["matches"], false);
}

#[test]
fn only_the_helpers_stages_are_shown_under_a_running_step() {
    for line in ["Hashing the patched file", "Reading the asset packs", "Checking that this is the original game file", "Hashing both files"] {
        assert!(modkit::stage_line(line), "{line}");
    }
    for line in ["name U3DMesh | verts 3346 | tris 3410", "channels [('pos', 'stream0')]", "SMRs updated: 15", "new mesh: 610 verts 324 tris", "wrote /Users/someone/out.obb",
                 "VERIFY OK  (10s)  sha256 34d3", "  Marines/Shield     ragdoll  Ragdoll_Enemy_Marine_Shield    658 objects", "material (DoNotEdit)LiveMat_Enemy", "obstacle set \"Hidden\": 9 prefabs", ""] {
        assert!(!modkit::stage_line(line), "{line}");
    }
}

// ---------------------------------------------------------------- the Steam copy of the game on a PC

#[path = "support/steam_fake.rs"]
mod steam_fake;

fn steam_install(world: &World, pc: &steam_fake::SteamWorld, request: &install::Request) -> (gunkata_core::error::Result<install::Installed>, Vec<Progress>) {
    run_job(install::steps(request), None, |job| install::install_to(&world.env, install::Dest::Steam(&pc.system, &pc.kit), request, job))
}

fn steam_setup(world: &World, pc: &steam_fake::SteamWorld) {
    run_job(&gunkata_core::steam::SETUP_STEPS, None, |job| gunkata_core::steam::setup(&world.env, &pc.system, &pc.kit, job, &modkit::Extra::default())).0.unwrap();
}

#[test]
fn a_level_is_installed_on_the_steam_game_with_the_song_lined_up_and_its_movements_read_from_the_pc() {
    use gunkata_core::target::Target;
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let pc = steam_fake::SteamWorld::new(&world.dir.path().join("pc"));
    *pc.kit.sequences.lock().unwrap() = Some(fixture.join("sequences.json"));
    let request = install::Request { slug: "kit-song-arena".into(), audio: fixture.join("right.wav"), target: "steam".into(), ..Default::default() };
    assert_eq!(install::steps(&request), install::STEAM_STEPS);

    // Gunkata is not on the game yet: the send stops at the check, nothing is copied, and the Setup page is named.
    let (refused, progress) = steam_install(&world, &pc, &request);
    assert_eq!(refused.unwrap_err().code, "needs_setup");
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert!(!pc.sideloads().join("zip").exists());

    steam_setup(&world, &pc);
    let (result, progress) = steam_install(&world, &pc, &request);
    let installed = result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done", "7:done", "8:done"]);
    let copied = pc.sideloads().join("zip").join("Gunkata-kit-song-arena.zip");
    assert_eq!(sha256_file(&copied).unwrap(), installed.audio.sha256);
    assert_eq!(installed.target, "steam");
    assert!(installed.message.contains("Start Pistol Whip from Steam") && installed.message.contains("Remixes > Local"), "{}", installed.message);
    assert!(installed.note.contains("mod.io") && installed.note.contains("I AGREE"), "the first level tells about the game's mod.io screen");
    // The movements came from the Steam game's own files, once; nothing was asked of a headset.
    assert_eq!(dictionary(&copied), fs::read(fixture.join("built.pw_seq")).unwrap());
    assert!(gunkata_core::sequences::steam_cache_path(&world.env.data).is_file());
    assert!(!world.calls().contains("pull"));
    assert_eq!(pc.kit.calls().iter().filter(|call| call.starts_with("sequences")).count(), 1);

    // Again: asked first, then replaced; the mod.io note is said once only. The game running is no obstacle: it is told to restart.
    assert_eq!(steam_install(&world, &pc, &request).0.unwrap_err().code, "already_installed");
    pc.set_running(true);
    let again = steam_install(&world, &pc, &install::Request { replace_existing: true, ..request.clone() });
    // An imported copy is in use while the game runs; the ZIP waiting in zip/ is only a file and is replaced.
    let again = again.0.unwrap();
    assert!(again.note.is_empty());
    assert!(again.message.contains("quit it and start it again"), "{}", again.message);
    pc.set_running(false);
    assert_eq!(pc.kit.calls().iter().filter(|call| call.starts_with("sequences")).count(), 1, "not read again");

    // The game imports it at its next start (zip -> mix): the Installed page shows it and removes it.
    let place = gunkata_core::target::Steam { system: &pc.system, kit: &pc.kit };
    fs::create_dir_all(pc.sideloads().join("mix/Gunkata-kit-song-arena")).unwrap();
    fs::write(pc.sideloads().join("mix/Gunkata-kit-song-arena/level.pw"), r#"{"sceneDisplayName": "Kit Song - Arena", "obstacleSet": "Hidden"}"#).unwrap();
    fs::remove_file(&copied).unwrap();
    let levels = place.list_installed(&world.env).unwrap();
    assert_eq!(levels.iter().map(|level| (level.name.as_str(), level.location.as_str())).collect::<Vec<_>>(), [("Gunkata-kit-song-arena", "mix")]);
    assert!(place.remove_level(&world.env, "Gunkata-kit-song-arena", "mix").unwrap().is_empty());
    assert!(place.list_installed(&world.env).unwrap().is_empty());

    // Steam put the original files back: the next install says so and leads to setup.
    pc.steam_verifies();
    assert_eq!(steam_install(&world, &pc, &request).0.unwrap_err().code, "needs_setup");
}

#[test]
fn a_level_with_enemies_of_its_own_on_steam_asks_once_sets_gunkata_up_again_with_them_and_they_come_out_again() {
    use gunkata_core::target::Target;
    let Some(fixture) = fixture() else { return };
    let mut world = install_world(fixture);
    let library = world.dir.path().join("packlib");
    let sha = pack_level(&library, fixture, "sentinel-song-arena", "Sentinel Song - Arena", "test.sentinels", "Sentinels", "1.0.0", false);
    world.env.settings.index_source = library.to_string_lossy().into();
    let pc = steam_fake::SteamWorld::new(&world.dir.path().join("pc"));
    *pc.kit.sequences.lock().unwrap() = Some(fixture.join("sequences.json"));
    steam_setup(&world, &pc);
    let place = gunkata_core::target::Steam { system: &pc.system, kit: &pc.kit };
    let request = install::Request { slug: "sentinel-song-arena".into(), audio: fixture.join("right.wav"), target: "steam".into(), ..Default::default() };

    let (asked, progress) = steam_install(&world, &pc, &request);
    let error = asked.unwrap_err();
    assert_eq!((error.code.as_str(), error.message.as_str()), ("needs_pack_rebuild", gunkata_core::steam::REBUILD_QUESTION));
    assert!(error.hint.contains("Sentinels by Tester"), "{}", error.hint);
    assert_eq!(states(&progress), ["1:done", "2:failed"]);
    assert_eq!(pc.kit.calls(), ["patch "], "nothing was built");

    // Yes: the pack is fetched and checked, Gunkata is set up again with it, and the send goes on by itself.
    let allowed = install::Request { allow_rebuild: true, ..request.clone() };
    assert_eq!(install::steps(&allowed), install::STEAM_PACK_STEPS);
    pc.set_running(true);
    assert_eq!(steam_install(&world, &pc, &allowed).0.unwrap_err().code, "game_running", "setting up again waits for the game to be closed");
    pc.set_running(false);
    let (result, progress) = steam_install(&world, &pc, &allowed);
    result.unwrap();
    assert_eq!(states(&progress).len(), 9);
    assert_eq!(pc.kit.calls().iter().rfind(|call| call.starts_with("patch")).unwrap(), "patch test.sentinels");
    let status = gunkata_core::steam::status(&world.env, &pc.system, &pc.kit).unwrap();
    assert_eq!(status.state, "set_up");
    assert!(status.packs.iter().any(|pack| pack.sha256 == sha) && status.features.contains(&"enemySet:Sentinels".to_string()));
    assert!(packs::load_records(&world.env.data, gunkata_core::steam::RECORD_KEY).levels.contains_key("gunkata-sentinel-song-arena"));
    // Settings lists it as in the game and used by the level.
    let listed = place.packs(&world.env).unwrap();
    let sentinels = listed.iter().find(|item| item.pack.sha256 == sha).unwrap();
    assert!(sentinels.in_game && sentinels.used_by == ["Sentinel Song - Arena"]);

    // Setting up again (an update, say) keeps the level's enemies.
    let calls = pc.kit.calls().len();
    run_job(&gunkata_core::steam::SETUP_STEPS, None, |job| place.setup(&world.env, job, false)).0.unwrap();
    assert_eq!(pc.kit.calls()[calls], "patch test.sentinels");

    // Removed: its enemies are named as left behind, and taken out on request.
    let left = place.remove_level(&world.env, "Gunkata-sentinel-song-arena.zip", "zip").unwrap();
    assert_eq!(left.iter().map(|pack| pack.sha256.as_str()).collect::<Vec<_>>(), [sha.as_str()]);
    run_job(&gunkata_core::steam::SYNC_STEPS, None, |job| place.sync_packs(&world.env, job)).0.unwrap();
    assert_eq!(pc.kit.calls().last().unwrap(), "patch ");
    assert!(!gunkata_core::steam::status(&world.env, &pc.system, &pc.kit).unwrap().packs.iter().any(|pack| pack.sha256 == sha));
    // The pack can now be removed from this computer.
    place.remove_pack(&world.env, &sha).unwrap();
    assert!(packs::stored(&world.env.data, &sha).is_none());
}

#[test]
fn a_submission_can_be_made_on_a_pc_whose_only_game_is_the_steam_copy() {
    let Some(fixture) = fixture() else { return };
    let world = install_world(fixture);
    let cache = gunkata_core::sequences::steam_cache_path(&world.env.data);
    fs::create_dir_all(cache.parent().unwrap()).unwrap();
    fs::copy(fixture.join("sequences.json"), &cache).unwrap();
    assert!(!gunkata_core::sequences::cache_path(&world.env.data).is_file());
    assert_eq!(gunkata_core::sequences::any_cache_path(&world.env.data), cache, "the Steam game's movements check a submission's names");
}

/// The frozen helper, as the app drives it for Steam (`steam::HelperKit`): it says it can work on the Steam game, and
/// reads the enemy movements from a Steam folder as the Quest file gives them.
///   GUNKATA_STEAM_FOLDER=".../steamapps/common/Pistol Whip" cargo test -p gunkata-core --test backend the_frozen_helper_reads_the_steam
#[test]
fn the_frozen_helper_reads_the_steam_game_for_the_app() {
    use gunkata_core::steam::Kit;
    let (Some(helper), Some(game)) = (frozen_helper(), std::env::var_os("GUNKATA_STEAM_FOLDER")) else {
        println!("SKIPPED: needs the frozen helper (sh app/helper/build.sh) and GUNKATA_STEAM_FOLDER");
        return;
    };
    let dir = tempfile::tempdir().unwrap();
    let env = Env { data: dir.path().join("data"), downloads: dir.path().into(), remote: gunkata_core::remote::Remote::none(),
                    settings: Settings { modkit_helper: helper.to_string_lossy().into(), ..Settings::default() } };
    let kit = gunkata_core::steam::HelperKit { env: &env };
    let info = kit.info().unwrap();
    assert!(info.steam && !gunkata_core::steam::older(&info.kit_version, "0.9.0"), "{info:?}");
    let out = dir.path().join("steam-sequences.json");
    run_job(&["read"], None, |job| kit.sequences(Path::new(&game), &out, job)).0.unwrap();
    let cache = gunkata_core::sequences::Cache::parse(&fs::read_to_string(&out).unwrap()).unwrap();
    assert_eq!(cache.len(), 115);
    assert!(cache.missing(&["__DefaultEnemySequence".to_string()]).is_empty());
    let status = kit.status(Path::new(&game)).unwrap().expect("the helper reads the folder");
    assert_eq!(status["state"], "original");
}

/// Gunkata 0.3.1's share_level.py adds three workout figures to each level of index.json. The app reads the
/// index through `LevelEntry` with the same rules as 0.3.0 and 0.2.1 (unknown fields are passed over), so an
/// index that carries them, or carries them as null, loads as before; the window works them out itself.
#[test]
fn an_index_with_the_added_workout_figures_loads_as_before() {
    let dir = tempfile::tempdir().unwrap();
    let workout = serde_json::json!({"squats_per_minute": 7.4, "leans_per_minute": 20.6, "strikes_per_minute": 17.1, "intensity": 52.5});
    let index = serde_json::json!({"format": 3, "title": "Levels", "levels": [
        {"slug": "grid", "title": "Grid", "duration_seconds": 105.048, "counts": {"enemies": {"Normal": 96}}, "workout": workout,
         "level": "grid/level.gunkata.zip", "manifest": "grid/manifest.json", "level_sha256": "aa", "enemies_per_minute": 54.8, "moves_per_minute": 28.0, "intensity_band": "high"},
        {"slug": "old", "title": "Old", "duration_seconds": 100.0, "level": "old/level.gunkata.zip", "manifest": "old/manifest.json", "level_sha256": "bb",
         "workout": null, "enemies_per_minute": null, "moves_per_minute": null, "intensity_band": null}]});
    fs::write(dir.path().join("index.json"), serde_json::to_vec(&index).unwrap()).unwrap();
    let loaded = library::load_index(&library::Source::Folder(dir.path().to_path_buf())).unwrap();
    let grid = library::find(&loaded, "grid").unwrap();
    assert_eq!(grid.workout.as_ref().unwrap().squats_per_minute, 7.4);
    assert_eq!(grid.counts["enemies"]["Normal"], 96);
    assert!(library::find(&loaded, "old").unwrap().workout.is_none());
}

#[test]
fn a_level_may_carry_a_larger_poster_and_an_older_one_has_none() {
    let manifest = serde_json::json!({ "format": 3, "title": "Song - Arena",
        "files": { "level": "level.gunkata.zip", "cover": "cover.png", "poster": "poster.jpg", "previews": [] } });
    let entry = library::entry_from_manifest("song-arena", &manifest).unwrap();
    assert_eq!(entry.cover.as_deref(), Some("song-arena/cover.png"));
    assert_eq!(entry.poster.as_deref(), Some("song-arena/poster.jpg"));
    let older = serde_json::json!({ "format": 3, "title": "Song - Arena",
        "files": { "level": "level.gunkata.zip", "cover": "cover.png", "previews": [] } });
    assert_eq!(library::entry_from_manifest("song-arena", &older).unwrap().poster, None);
    // An index written before posters, and one with the field: both read.
    let level: library::LevelEntry = serde_json::from_value(serde_json::json!({ "slug": "a", "cover": "a/cover.png" })).unwrap();
    assert_eq!(level.poster, None);
    let level: library::LevelEntry = serde_json::from_value(serde_json::json!({ "slug": "a", "cover": "a/cover.png", "poster": "a/poster.jpg" })).unwrap();
    assert_eq!(level.poster.as_deref(), Some("a/poster.jpg"));
}

// ---------------------------------------------------------------- Settings, "Draw see-through materials solid"

#[test]
fn drawing_see_through_materials_solid_builds_with_the_kits_option_and_a_change_asks_for_setup_again_on_the_headset() {
    let mut world = World::new(Some("1.6.0.2"));
    assert!(!world.env.settings.opaque_see_through, "off unless chosen");
    patch(&world, None).0.unwrap();
    assert_eq!(world.patcher_calls(), ["build", "verify"], "off: the helper is asked exactly as before");
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(!status.update_available && status.update_note.is_empty());

    // Turned on: the game is set up, but with the other choice; the Setup page offers to set it up again.
    world.env.settings.opaque_see_through = true;
    let status = modkit::status(&world.env, &world.adb()).unwrap();
    assert!(status.update_available, "the choice changed, so the game needs setting up again");
    assert_eq!(status.update_note, modkit::SOLID_NOTE);
    assert_eq!(status.update_detail, modkit::SOLID_DETAIL);
    patch(&world, None).0.unwrap();
    assert_eq!(world.patcher_calls(), ["build", "verify", "build --opaque-see-through", "verify"], "built again with the option; verify reads it from the build's record");
    assert!(fs::read(world.obb()).unwrap().windows(7).any(|window| window == b"OPAQUE\n"));
    assert!(!modkit::status(&world.env, &world.adb()).unwrap().update_available);
    let (_, progress) = patch(&world, None);
    assert!(states(&progress).contains(&"3:skipped".to_string()), "nothing is built again while the choice stands: {:?}", states(&progress));

    // Off again: set up again without it.
    world.env.settings.opaque_see_through = false;
    assert!(modkit::status(&world.env, &world.adb()).unwrap().update_available);
    patch(&world, None).0.unwrap();
    assert_eq!(world.patcher_calls().last().map(String::as_str), Some("verify"));
    assert_eq!(world.patcher_calls().iter().filter(|call| call.as_str() == "build").count(), 2);
    assert!(!fs::read(world.obb()).unwrap().windows(7).any(|window| window == b"OPAQUE\n"));
    assert!(!modkit::status(&world.env, &world.adb()).unwrap().update_available);
}

#[test]
fn the_setting_is_kept_and_an_older_settings_file_reads_as_off() {
    let dir = tempfile::tempdir().unwrap();
    fs::write(gunkata_core::settings::file(dir.path()), r#"{"setup_done": true}"#).unwrap();
    assert!(!gunkata_core::settings::load(dir.path()).opaque_see_through);
    let mut settings = gunkata_core::settings::load(dir.path());
    settings.opaque_see_through = true;
    gunkata_core::settings::save(dir.path(), &settings).unwrap();
    assert!(gunkata_core::settings::load(dir.path()).opaque_see_through);
}
