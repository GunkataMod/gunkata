//! The backend against a fake adb (tests/fake_adb.py) and a fake patcher. No device is ever contacted.
#![cfg(unix)]

use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use gunkata_core::adb::Adb;
use gunkata_core::device::{self, OBB_NAME, PACKAGE};
use gunkata_core::hashing::{sha256_bytes, sha256_file};
use gunkata_core::jobs::{Job, Progress};
use gunkata_core::settings::Settings;
use gunkata_core::{install, library, modkit, Env};

const ORIGINAL: &[u8] = b"ORIGINAL GAME DATA FOR 1.6.0.2";
const SERIAL: &str = "QUEST1";

struct World {
    dir: tempfile::TempDir,
    env: Env,
}

fn script(path: &Path, body: &str) {
    fs::write(path, body).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
}

impl World {
    /// One Quest 3 with Pistol Whip `version` and the original game file.
    fn new(version: Option<&str>) -> World {
        let dir = tempfile::tempdir().unwrap();
        let home = dir.path().join("adb-home");
        let tests = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests");
        fs::create_dir_all(home.join(SERIAL).join("sdcard/Android/obb").join(PACKAGE)).unwrap();
        fs::create_dir_all(home.join(SERIAL).join("sdcard/Android/data").join(PACKAGE).join("files/CustomLevels")).unwrap();
        let adb = dir.path().join("adb");
        script(&adb, &format!("#!/bin/sh\nFAKE_ADB_HOME='{}' exec python3 '{}' \"$@\"\n", home.display(), tests.join("fake_adb.py").display()));
        // A stand-in for the frozen mod-kit helper, with the same interface.
        let helper = dir.path().join("gunkata-modkit");
        script(&helper, &format!("#!/bin/sh\nexport FAKE_PATCHER_LOG='{0}/patcher.log'\nexport FAKE_PATCHER_FAIL=\"$(cat '{0}/patcher-fail' 2>/dev/null)\"\nexport FAKE_PATCHER_GAME=\"$(cat '{0}/patcher-game' 2>/dev/null || echo 1.6.0.2)\"\nexport FAKE_PATCHER_SEQUENCES=\"$(cat '{0}/patcher-sequences' 2>/dev/null)\"\nexec python3 '{1}' \"$@\"\n",
                                 dir.path().display(), tests.join("fake_patcher.py").display()));
        let data = dir.path().join("data");
        fs::create_dir_all(data.join("modkit")).unwrap();
        // The real original's hash is bundled; the test's stand-in is declared here.
        fs::write(data.join("modkit/known.json"), serde_json::json!([{ "sha256": sha256_bytes(ORIGINAL), "kind": "original",
            "game_version": "1.6.0.2", "label": "Original game file", "features": [] }]).to_string()).unwrap();
        let settings = Settings { adb_path: adb.to_string_lossy().into(), modkit_helper: helper.to_string_lossy().into(), ..Settings::default() };
        let world = World { dir, env: Env { data, settings } };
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
    run_job(&modkit::PATCH_STEPS, cancel_after, |job| modkit::patch(&world.env, &world.adb(), job))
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
    assert_eq!(device::remote_zip_name("Ge/ne:sis - \"Hotel\" v19"), "Ge_ne_sis - _Hotel_ v19.zip");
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
    assert!(progress.iter().any(|p| p.state == "note" && p.detail.contains("extracting")), "the patcher's output is shown");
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
fn changing_the_gun_option_builds_again() {
    let mut world = World::new(Some("1.6.0.2"));
    patch(&world, None).0.unwrap();
    let first = sha256_file(&world.obb()).unwrap();
    world.env.settings.modkit_gun_entry = true;
    let (result, progress) = patch(&world, None);
    result.unwrap();
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:done", "4:done", "5:done", "6:done"]);
    assert_eq!(world.patcher_calls(), ["build", "verify", "build --gun-entry", "verify"]);
    assert_ne!(sha256_file(&world.obb()).unwrap(), first);
    assert_eq!(modkit::status(&world.env, &world.adb()).unwrap().file.kind, "patched");
}

#[test]
fn the_bundled_tools_are_found_in_the_resource_folder() {
    let dir = tempfile::tempdir().unwrap();
    let resources = dir.path().join("Resources");
    fs::create_dir_all(resources.join("platform-tools")).unwrap();
    script(&resources.join("platform-tools/adb"), "#!/bin/sh\necho 'Android Debug Bridge version 1.0.41 (bundled)'\n");
    let dirs = [dir.path().join("nowhere"), resources.clone()];
    let bundled = gunkata_core::platform::find_resource(&dirs, "platform-tools/adb");
    assert_eq!(bundled, Some(resources.join("platform-tools/adb")));
    assert_eq!(gunkata_core::platform::find_resource(&dirs, "helper/gunkata-modkit/gunkata-modkit"), None);
    // A system adb is preferred (one adb server, the user's own version); the bundled one is the fallback;
    // a file the user chose wins over both, and a wrong choice is reported instead of silently replaced.
    let system = dir.path().join("system-adb");
    assert_eq!(gunkata_core::tools::pick_adb("", Some(system.clone()), bundled.clone()), Some((system.clone(), false)));
    assert_eq!(gunkata_core::tools::pick_adb("", None, bundled.clone()), Some((resources.join("platform-tools/adb"), true)));
    let chosen = resources.join("platform-tools/adb").to_string_lossy().to_string();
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
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done"]);
    let cache = gunkata_core::sequences::load(&world.env.data).unwrap();
    println!("{} sequences read from the real game file", cache.len());
    assert!(cache.len() > 100);
    let kept: Vec<String> = fs::read_dir(world.env.data.join("sequences")).unwrap().map(|entry| entry.unwrap().file_name().to_string_lossy().to_string()).collect();
    assert_eq!(kept, ["sequences.json"], "the game file is not kept");
    let built = String::from_utf8(dictionary(&world.levels().join("zip/Stock Song - Arena.zip"))).unwrap();
    assert!(built.contains("\"name\":\"__DefaultEnemySequence\"") && built.contains("\"enemyAction\":\"EnemyActionMove\""));
    // The same bytes share_level.py writes from the same cache.
    fs::write(world.dir.path().join("stub.json"), dictionary(&fixture.join("library/stock-song-arena/level.gunkata.zip"))).unwrap();
    let python = std::process::Command::new("python3").arg("-c").arg(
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
    // No public library is compiled in yet: an empty setting means "none", not an error to hide.
    assert!(!gunkata_core::settings::default_library_configured());
    assert_eq!(Settings::default().library_source(), "");
    let own = Settings { index_source: " /some/folder ".into(), ..Settings::default() };
    assert_eq!(own.library_source(), "/some/folder");
}

/// A small library and two audio files, made with the repository's Python tools (the app itself needs neither
/// Python nor ffmpeg). Returns None (and the test passes vacuously, saying so) without python3, numpy or ffmpeg.
fn fixture() -> Option<&'static Path> {
    static FIXTURE: std::sync::OnceLock<Option<PathBuf>> = std::sync::OnceLock::new();
    FIXTURE.get_or_init(|| {
        let works = |program: &str, args: &[&str]| std::process::Command::new(program).args(args).output().map(|output| output.status.success()).unwrap_or(false);
        if !works("python3", &["-c", "import numpy"]) || !works("ffmpeg", &["-version"]) {
            eprintln!("SKIPPED: building the test library needs python3 with numpy, and ffmpeg");
            return None;
        }
        let out = std::env::temp_dir().join(format!("gunkata-app-fixture-{}", std::process::id()));
        let _ = fs::remove_dir_all(&out);
        let made = std::process::Command::new("python3")
            .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/make_fixture.py")).arg(&out).output().unwrap();
        assert!(made.status.success(), "{}", String::from_utf8_lossy(&made.stderr));
        Some(out)
    }).as_deref()
}

/// Serve a folder over HTTP on a free local port, for as long as the test process lives.
fn serve(folder: PathBuf) -> String {
    use std::io::{BufRead, BufReader, Write};
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let address = format!("http://{}", listener.local_addr().unwrap());
    std::thread::spawn(move || {
        for stream in listener.incoming().flatten() {
            let mut line = String::new();
            let mut reader = BufReader::new(stream.try_clone().unwrap());
            reader.read_line(&mut line).unwrap();
            let path = line.split_whitespace().nth(1).unwrap_or("/").trim_start_matches('/').replace("%20", " ");
            let mut stream = stream;
            match fs::read(folder.join(&path)) {
                Ok(body) => {
                    write!(stream, "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", body.len()).unwrap();
                    stream.write_all(&body).unwrap();
                }
                Err(_) => write!(stream, "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").unwrap(),
            }
        }
    });
    address
}

#[test]
fn a_library_loads_from_a_folder_with_or_without_an_index() {
    let Some(fixture) = fixture() else { return };
    let source = library::parse_source(&fixture.join("library").to_string_lossy()).unwrap();
    let index = library::load_index(&source).unwrap();
    let slugs: Vec<&str> = index.levels.iter().map(|level| level.slug.as_str()).collect();
    assert_eq!(slugs, ["kit-song-arena", "stock-song-arena"]);
    assert_eq!(index.levels[0].requires, ["obstacleSet:Hidden", "enemySet:Marines"]);
    assert!(index.levels[1].requires.is_empty());
    assert_eq!(index.levels[1].song.artist, "Nobody");
    assert!(library::read_image(&source, index.levels[1].cover.as_ref().unwrap()).unwrap().starts_with(b"\x89PNG"));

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
    assert_eq!(index.levels.len(), 2);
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
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:done", "5:done", "6:done"]);
    assert!((installed.audio.offset_seconds - 0.25).abs() < 0.004, "{}", installed.audio.offset_seconds);
    assert_eq!(installed.audio.action, "trim_start");
    let on_headset = world.levels().join("zip/Stock Song - Arena.zip");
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
    assert_eq!(states(&progress), ["1:done", "2:done", "3:skipped", "4:done", "5:done", "6:done"]);
    assert_eq!((pulls(&world), sequence_reads(&world).len()), (1, 1));
    assert!(!world.levels().join("mix/Stock Song - Arena").exists(), "the imported copy is removed so the game imports the new one");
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
    assert_eq!(states(&progress), ["1:done", "2:done", "3:done", "4:failed"]);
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
    assert_eq!(error.code, "needs_modkit");
    assert!(error.message.contains("obstacleSet:Hidden") && error.message.contains("enemySet:Marines"));
    assert!(error.hint.contains("Patch my game"));
    assert!(!world.calls().contains("push"));

    patch(&world, None).0.unwrap();
    let before = pulls(&world);
    run_install(&world, &request).0.unwrap();
    assert!(world.levels().join("zip/Kit Song - Arena.zip").exists());
    // The game on the headset is patched: the sequences came from the backup of the original on this computer.
    assert_eq!(pulls(&world), before);
    assert_eq!(sequence_reads(&world), [modkit::paths(&world.env.data).backup.to_string_lossy().to_string()]);
    assert!(modkit::paths(&world.env.data).backup.is_file(), "the backup is never removed");
    assert_eq!(dictionary(&world.levels().join("zip/Kit Song - Arena.zip")), fs::read(fixture.join("built.pw_seq")).unwrap());

    // The player may also insist.
    restore(&world).0.unwrap();
    assert_eq!(run_install(&world, &install::Request { replace_existing: true, ..request.clone() }).0.unwrap_err().code, "needs_modkit");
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
    assert_eq!(states(&progress), ["1:done", "2:skipped", "3:done", "4:done"]);
    assert!(target.is_file());
    assert_eq!(dictionary(&target), fs::read(fixture.join("built.pw_seq")).unwrap());
    assert_eq!(world.calls(), calls, "saving a ZIP does not touch the headset");
}

#[test]
fn sequences_are_read_only_from_the_original_game_file() {
    let Some(fixture) = fixture() else { return };
    let request = install::Request { slug: "stock-song-arena".into(), audio: fixture.join("right.wav"), serial: SERIAL.into(), ..Default::default() };

    // A game file the app does not know is not pulled at all.
    let world = install_world(fixture);
    fs::write(world.obb(), b"SOME OTHER GAME FILE").unwrap();
    let (result, progress) = run_install(&world, &request);
    assert_eq!(result.unwrap_err().code, "no_original_for_sequences");
    assert_eq!(states(&progress), ["1:done", "2:done", "3:failed"]);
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
