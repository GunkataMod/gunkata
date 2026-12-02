//! Pistol Whip on Steam, against a made-up Steam library (tests/support/steam_fake.rs): finding it, every state the
//! Setup page can show, setting Gunkata up and taking it off (cut off and run again, undone by Steam), the game running,
//! the levels folder. Needs no Python and no Steam, so it runs on every system.

#[path = "support/steam_fake.rs"]
mod steam_fake;

use gunkata_core::jobs::{Job, Progress};
use gunkata_core::modkit::{Extra, Outcome};
use gunkata_core::settings::Settings;
use gunkata_core::steam::{self, Status};
use gunkata_core::target::{self, Target};
use gunkata_core::Env;
use std::fs;
use std::path::Path;
use std::sync::atomic::AtomicBool;
use std::sync::Mutex;
use steam_fake::SteamWorld;

fn env(dir: &Path) -> Env {
    let data = dir.join("data");
    fs::create_dir_all(&data).unwrap();
    Env { data, downloads: dir.join("Downloads"), settings: Settings::default(), remote: gunkata_core::remote::Remote::none() }
}

fn status(env: &Env, world: &SteamWorld) -> Status {
    steam::status(env, &world.system, &world.kit).unwrap()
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

fn setup(env: &Env, world: &SteamWorld) -> gunkata_core::error::Result<Outcome> {
    run(&steam::SETUP_STEPS, |job| steam::setup(env, &world.system, &world.kit, job, &Extra::default())).0
}

fn restore(env: &Env, world: &SteamWorld) -> gunkata_core::error::Result<Outcome> {
    run(&steam::RESTORE_STEPS, |job| steam::restore(env, &world.system, &world.kit, job)).0
}

#[test]
fn the_game_is_found_in_a_second_steam_library_without_reading_the_account() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let found = steam::find(&world.system);
    assert_eq!(found.len(), 1);
    assert_eq!(found[0].game_dir, world.game());
    assert_eq!(found[0].manifest.buildid, steam::BUILD_ID);
    let env = env(dir.path());
    let shown = serde_json::to_string(&status(&env, &world)).unwrap() + &serde_json::to_string(&found).unwrap();
    assert!(!shown.contains("76561198000000042") && !shown.contains("LastOwner"), "no account id is kept or shown");
    // Nor is it written anywhere in the app's data folder.
    for entry in walk(&env.data) {
        assert!(!fs::read_to_string(&entry).unwrap_or_default().contains("76561198000000042"), "{}", entry.display());
    }
}

fn walk(folder: &Path) -> Vec<std::path::PathBuf> {
    let mut files = Vec::new();
    for entry in fs::read_dir(folder).into_iter().flatten().flatten() {
        let path = entry.path();
        if path.is_dir() { files.extend(walk(&path)) } else { files.push(path) }
    }
    files
}

#[test]
fn no_steam_or_no_game_says_not_found_and_a_chosen_folder_must_be_a_steam_install() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let mut env = env(dir.path());
    world.system.roots.lock().unwrap().clear();
    let found = status(&env, &world);
    assert_eq!((found.found, found.state.as_str()), (false, "not_found"));
    assert!(found.hint.contains("Browse local files"), "{}", found.hint);

    // The game folder itself, or its library, chosen by hand: accepted because Steam's record agrees.
    for chosen in [world.game(), world.library()] {
        let install = steam::from_chosen(&chosen).unwrap();
        assert_eq!((install.game_dir.clone(), install.chosen), (world.game(), true));
    }
    env.settings.steam_game_dir = world.game().to_string_lossy().into();
    assert_eq!(status(&env, &world).state, "not_set_up");

    // A copy of the folder somewhere else is not a Steam install.
    let elsewhere = dir.path().join("Copied").join("Pistol Whip");
    fs::create_dir_all(&elsewhere).unwrap();
    assert_eq!(steam::from_chosen(&elsewhere).unwrap_err().code, "not_steam_copy");
    env.settings.steam_game_dir = elsewhere.to_string_lossy().into();
    let refused = status(&env, &world);
    assert_eq!(refused.state, "not_eligible");
    assert_eq!(refused.message, steam::ONLY_STEAM);
}

#[test]
fn a_copy_without_steams_part_or_one_steam_is_still_working_on_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    world.set_manifest(&world.library(), "6", steam::BUILD_ID);
    let busy = status(&env, &world);
    assert_eq!(busy.state, "steam_busy");
    assert!(!busy.can_setup);
    world.set_manifest(&world.library(), "4", steam::BUILD_ID);
    fs::remove_file(world.game().join(steam::DATA).join("Plugins").join("x86_64").join(steam::STEAM_API)).unwrap();
    let refused = status(&env, &world);
    assert_eq!((refused.state.as_str(), refused.message.as_str()), ("not_eligible", steam::ONLY_STEAM));
    assert_eq!(setup(&env, &world).unwrap_err().code, "not_eligible");
}

#[test]
fn setting_up_and_restoring_are_one_press_each_and_safe_to_repeat() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    let before = status(&env, &world);
    assert_eq!((before.state.as_str(), before.can_setup, before.can_restore), ("not_set_up", true, false));
    assert!(before.modio_note.contains("I AGREE") && before.modio_note.contains("mod.io"));

    let outcome = setup(&env, &world).unwrap();
    assert!(outcome.message.contains("set up"), "{}", outcome.message);
    let after = status(&env, &world);
    assert_eq!((after.state.as_str(), after.kit_version.as_str(), after.can_restore), ("set_up", "0.9.0", true));
    assert_eq!(after.game_version, steam::GAME_VERSION);
    assert!(after.features.contains(&"enemySet:Marines".to_string()));
    // Again: the same build, the same result.
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up");

    restore(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "not_set_up");
    for index in 0..3 {
        assert_eq!(fs::read(world.file(index)).unwrap(), steam_fake::original(steam::FILES[index].0));
    }
    assert_eq!(restore(&env, &world).unwrap_err().code, "already_stock", "nothing to restore is said, not attempted");
    assert_eq!(world.kit.calls(), ["patch ", "patch ", "restore"]);
}

#[test]
fn files_steam_put_back_are_recognised_and_set_up_again() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    setup(&env, &world).unwrap();
    world.steam_verifies();
    let restored = status(&env, &world);
    assert_eq!(restored.state, "restored_by_steam");
    assert!(restored.message.starts_with("Steam restored your game files"), "{}", restored.message);
    assert!(restored.can_setup);
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up");
}

#[test]
fn a_failed_setup_does_not_hide_that_steam_restored_the_files() {
    // Seen on Windows: Gunkata was on the game, a later setup failed (the originals left as they were), then Steam
    // verified the game. The page must say Steam restored the files, not that the last setup did not finish.
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    setup(&env, &world).unwrap();
    world.kit.die_after_first.store(true, std::sync::atomic::Ordering::SeqCst);
    world.kit.version.lock().unwrap().replace_range(.., "0.9.1");
    assert!(setup(&env, &world).is_err());
    world.steam_verifies();
    assert_eq!(status(&env, &world).state, "restored_by_steam");
}

#[test]
fn a_setup_that_was_cut_off_says_so_and_finishes_when_pressed_again() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    world.kit.die_after_first.store(true, std::sync::atomic::Ordering::SeqCst);
    let (result, progress) = run(&steam::SETUP_STEPS, |job| steam::setup(&env, &world.system, &world.kit, job, &Extra::default()));
    assert!(result.is_err());
    assert!(progress.iter().any(|p| p.step == 2 && p.state == "failed"));
    let cut = status(&env, &world);
    assert_eq!((cut.state.as_str(), cut.can_setup, cut.can_restore), ("interrupted", true, true));
    assert!(cut.hint.contains("carries on"), "{}", cut.hint);
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up");

    // Cut off again, then restored instead of finished.
    world.kit.version.lock().unwrap().replace_range(.., "0.9.1");
    world.kit.die_after_first.store(true, std::sync::atomic::Ordering::SeqCst);
    assert!(setup(&env, &world).is_err());
    assert_eq!(status(&env, &world).state, "interrupted");
    restore(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "not_set_up");
}

#[test]
fn another_game_version_and_files_changed_by_another_tool_are_told_apart() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    fs::write(world.file(0), b"SOMETHING ELSE").unwrap();
    let changed = status(&env, &world);
    assert_eq!(changed.state, "unknown");
    assert!(changed.hint.contains("Verify integrity of game files"));
    assert!(!changed.can_setup && !changed.can_restore);
    assert_eq!(setup(&env, &world).unwrap_err().code, "unknown");

    world.set_manifest(&world.library(), "4", "99999999");
    let newer = status(&env, &world);
    assert_eq!(newer.state, "wrong_version");
    assert!(newer.message.starts_with("Gunkata supports Pistol Whip 1.6.0.3 on Steam; yours is"), "{}", newer.message);
    assert!(newer.hint.contains("update of the app"));
    world.set_manifest(&world.library(), "4", "1000");
    assert!(status(&env, &world).hint.contains("Update the game in Steam"));

    fs::remove_file(world.file(2)).unwrap();
    world.set_manifest(&world.library(), "4", steam::BUILD_ID);
    assert_eq!(status(&env, &world).state, "files_missing");
}

#[test]
fn nothing_is_changed_while_the_game_runs_and_the_game_is_never_closed_by_the_app() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    world.set_running(true);
    let shown = status(&env, &world);
    assert!(shown.running);
    let refused = setup(&env, &world).unwrap_err();
    assert_eq!(refused.code, "game_running");
    assert!(refused.hint.contains("Close Pistol Whip and try again") && refused.hint.contains("never closes"), "{}", refused.hint);
    assert!(world.kit.calls().is_empty(), "the helper was not even started");
    world.set_running(false);
    setup(&env, &world).unwrap();
    world.set_running(true);
    assert_eq!(restore(&env, &world).unwrap_err().code, "game_running");
}

#[test]
fn a_game_set_up_by_an_older_kit_offers_the_update_with_one_line() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    *world.kit.version.lock().unwrap() = "0.8.0".into();
    setup(&env, &world).unwrap();
    *world.kit.version.lock().unwrap() = "0.9.0".into();
    let offered = status(&env, &world);
    assert_eq!(offered.state, "update_available");
    assert_eq!(offered.message, "Update available: Boltgun and Magnum are now in the gun case.");
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up");
}

#[test]
fn an_older_helper_that_cannot_patch_steam_is_said_plainly() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    world.kit.no_steam.store(true, std::sync::atomic::Ordering::SeqCst);
    let shown = status(&env, &world);
    assert_eq!((shown.state.as_str(), shown.can_setup, shown.patcher_found), ("not_set_up", false, false));
    assert!(shown.patcher_problem.contains("update of the app"));
    assert_eq!(setup(&env, &world).unwrap_err().code, "no_patcher");
}

#[test]
fn levels_in_the_public_folder_are_listed_copied_and_removed() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    let place = target::Steam { system: &world.system, kit: &world.kit };
    assert!(place.list_installed(&env).unwrap().is_empty(), "no folders yet is no levels, not an error");
    let mix = world.sideloads().join("mix");
    fs::create_dir_all(mix.join("Gunkata-one")).unwrap();
    fs::write(mix.join("Gunkata-one").join("level.pw"), r#"{"sceneDisplayName": "One - Arena", "songArtist": "A", "obstacleSet": "Hidden"}"#).unwrap();
    fs::create_dir_all(mix.join("Gunkata-one-v3-MODKIT")).unwrap();
    let built = dir.path().join("built.zip");
    fs::write(&built, b"PK level").unwrap();
    let wanted = gunkata_core::hashing::sha256_bytes(b"PK level");
    let (copied, _) = run(&["copy"], |job| { job.step(|job| gunkata_core::jobs::done(steam::copy_level(&world.system, &built, "Gunkata-two.zip", &wanted, job)?, "")) });
    assert_eq!(copied.unwrap(), world.sideloads().join("zip").join("Gunkata-two.zip"));
    assert!(!world.sideloads().join("zip").join("Gunkata-two.zip.part").exists());
    let levels = place.list_installed(&env).unwrap();
    let names: Vec<(&str, &str, bool)> = levels.iter().map(|level| (level.name.as_str(), level.location.as_str(), level.older)).collect();
    assert_eq!(names, [("Gunkata-one", "mix", false), ("Gunkata-one-v3-MODKIT", "mix", true), ("Gunkata-two.zip", "zip", false)]);
    assert_eq!(levels[0].title, "One - Arena");
    assert_eq!(levels[0].requires, ["obstacleSet:Hidden"]);

    world.set_running(true);
    assert_eq!(place.remove_level(&env, "Gunkata-one", "mix").unwrap_err().code, "game_running");
    world.set_running(false);
    assert_eq!(steam::remove_older(&world.system, "one").unwrap(), ["Gunkata-one-v3-MODKIT"]);
    place.remove_level(&env, "Gunkata-one", "mix").unwrap();
    place.remove_level(&env, "Gunkata-two.zip", "zip").unwrap();
    assert!(place.list_installed(&env).unwrap().is_empty());
    for bad in ["..", "a/b", "a\\b", ""] {
        assert_eq!(place.remove_level(&env, bad, "mix").unwrap_err().code, "bad_name");
    }
    assert!(world.sideloads().join("mix").is_dir(), "the game's own folder stays");
}

#[test]
fn the_target_trait_drives_the_steam_game_like_a_headset() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    let place = target::Steam { system: &world.system, kit: &world.kit };
    assert_eq!(place.kind(), "steam");
    assert!(place.detect(&env).unwrap());
    assert!(place.eligibility(&env).unwrap().ok);
    assert_eq!(place.status(&env).unwrap()["state"], "not_set_up");
    let labels = target::steps("patch", "steam", &Default::default()).unwrap();
    assert_eq!(labels, steam::SETUP_STEPS);
    let (outcome, _) = run(&steam::SETUP_STEPS, |job| place.setup(&env, job, false));
    outcome.unwrap();
    assert_eq!(place.status(&env).unwrap()["state"], "set_up");
    let marines = gunkata_core::modkit::builtin_packs()[0].clone();
    let builtin = gunkata_core::packs::PackRef { id: marines.id, version: marines.version, sha256: marines.sha256, ..Default::default() };
    assert!(!place.needs_rebuild_for_packs(&env, &[builtin]).unwrap(), "the kit's own packs are part of every setup");
    let other = gunkata_core::packs::PackRef { id: "x.y".into(), version: "1.0.0".into(), sha256: "a".repeat(64), ..Default::default() };
    assert!(place.needs_rebuild_for_packs(&env, &[other]).unwrap());
    let request = gunkata_core::install::Request { target: "steam".into(), ..Default::default() };
    assert_eq!(target::steps("install", "steam", &request).unwrap(), gunkata_core::install::STEAM_STEPS);
    let (restored, _) = run(&steam::RESTORE_STEPS, |job| place.restore(&env, job));
    restored.unwrap();
    assert!(!place.eligibility(&env).unwrap().message.contains("7656"));
}

// ---------------------------------------------------------------- builds made on this computer (hashes in no list)

#[test]
fn a_build_made_here_is_recognised_by_what_was_written_not_by_a_list_of_hashes() {
    // The fake kit's builds, like a Windows build, have hashes that known_builds.json does not hold.
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    setup(&env, &world).unwrap();
    let after_setup = status(&env, &world);
    assert_eq!(after_setup.state, "set_up");
    // The app restarted: its record is what it wrote at setup.
    assert_eq!(status(&env, &world).state, "set_up");
    // Its record lost (another computer, a cleared data folder): the kit's record beside the game says what it is.
    std::fs::remove_file(steam::folder(&env.data).join("record.json")).unwrap();
    let relearnt = status(&env, &world);
    assert_eq!((relearnt.state.as_str(), relearnt.kit_version.as_str(), relearnt.can_restore), ("set_up", "0.9.0", true));
    assert!(steam::load_record(&env.data).builds.iter().any(|build| build.kit_version == "0.9.0"), "learnt and kept");
    // Steam put the originals back, and setting up again, interrupted, restored: all from the app's own record.
    world.steam_verifies();
    assert_eq!(status(&env, &world).state, "restored_by_steam");
    setup(&env, &world).unwrap();
    world.kit.die_after_first.store(true, std::sync::atomic::Ordering::SeqCst);
    *world.kit.version.lock().unwrap() = "0.9.1".into();
    assert!(setup(&env, &world).is_err());
    assert_eq!(status(&env, &world).state, "interrupted");
    restore(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "not_set_up");
    // A file nobody recorded stays unknown.
    std::fs::write(world.file(1), b"CHANGED BY HAND").unwrap();
    assert_eq!(status(&env, &world).state, "unknown");
}

#[test]
fn an_older_build_made_here_offers_the_update_from_its_record() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    *world.kit.version.lock().unwrap() = "0.9.0".into();
    *world.kit.layout.lock().unwrap() = "pistol-swap".into();      // what --legacy-pistol-swap makes
    setup(&env, &world).unwrap();
    std::fs::remove_file(steam::folder(&env.data).join("record.json")).unwrap();
    *world.kit.layout.lock().unwrap() = "gun-case".into();
    let offered = status(&env, &world);
    assert_eq!(offered.state, "update_available");
    assert!(offered.can_setup && offered.message.contains("Boltgun and Magnum"));
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up");
}

#[test]
fn gunkata_files_without_the_kits_backup_offer_only_steams_repair() {
    // How the 0.8 instructions left a Steam game: the files copied in by hand, no backup of the originals beside it.
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let env = env(dir.path());
    setup(&env, &world).unwrap();
    std::fs::remove_dir_all(steam::backup_dir(&world.game())).unwrap();
    let shown = status(&env, &world);
    assert_eq!((shown.state.as_str(), shown.can_setup, shown.can_restore, shown.needs_steam_verify), ("set_up", false, false, true));
    assert!(shown.hint.contains("Let Steam verify the game files"), "{}", shown.hint);
    assert_eq!(steam::VALIDATE_URL, "steam://validate/1079800");
}

#[test]
fn changing_draw_see_through_materials_solid_asks_for_setup_again_on_steam() {
    let dir = tempfile::tempdir().unwrap();
    let world = SteamWorld::new(dir.path());
    let mut env = env(dir.path());
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up", "off, as always");
    env.settings.opaque_see_through = true;
    let offered = status(&env, &world);
    assert_eq!(offered.state, "update_available");
    assert!(offered.can_setup);
    assert_eq!(offered.message, format!("Update available: {}", gunkata_core::modkit::SOLID_NOTE));
    assert!(offered.hint.starts_with(gunkata_core::modkit::SOLID_DETAIL), "{}", offered.hint);
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up", "set up with the choice now made");
    let record = steam::load_record(&env.data);
    assert!(record.builds.last().unwrap().opaque_see_through);
    env.settings.opaque_see_through = false;
    assert_eq!(status(&env, &world).state, "update_available");
    setup(&env, &world).unwrap();
    assert_eq!(status(&env, &world).state, "set_up");
}

/// The bundled helper is asked for `--opaque-see-through` only when the setting is on: a stand-in helper records its
/// command line.
#[cfg(unix)]
#[test]
fn the_helper_gets_the_opaque_option_only_when_the_setting_is_on() {
    use gunkata_core::steam::Kit;
    use std::os::unix::fs::PermissionsExt;
    let dir = tempfile::tempdir().unwrap();
    let log = dir.path().join("args.log");
    let helper = dir.path().join("helper.sh");
    fs::write(&helper, format!("#!/bin/sh\necho \"$@\" >> '{}'\necho '{{\"event\": \"result\", \"ok\": true}}'\n", log.display())).unwrap();
    fs::set_permissions(&helper, fs::Permissions::from_mode(0o755)).unwrap();
    let mut env = env(dir.path());
    env.settings.modkit_helper = helper.to_string_lossy().into();
    let game = dir.path().join("game");
    let work = dir.path().join("work");
    for on in [false, true] {
        env.settings.opaque_see_through = on;
        let kit = steam::HelperKit { env: &env };
        run(&["patch"], |job| kit.patch(&game, &work, &Extra::default(), job)).0.unwrap();
    }
    let lines: Vec<String> = fs::read_to_string(&log).unwrap().lines().map(str::to_string).collect();
    assert_eq!(lines.len(), 2);
    assert!(lines[0].contains(" patch ") && !lines[0].contains("opaque"), "{}", lines[0]);
    assert!(lines[1].ends_with(" --opaque-see-through"), "{}", lines[1]);
}
