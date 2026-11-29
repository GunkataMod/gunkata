//! The mod kit: telling a stock game file from a patched one, patching and restoring.
//!
//! The patcher is the mod kit in `modkit/` of the repository, frozen into a helper program
//! that ships inside the app (`app/helper/`). This module only drives it through its
//! commands (`version`, `build`, `verify`, and `sequences` for `crate::sequences`; JSON lines on stdout): it pulls the player's own
//! game file, keeps it as a backup that no code path deletes or overwrites, runs the helper
//! on this computer, and pushes and verifies the result.
use crate::adb::{quote, Adb, QUICK};
use crate::device::{self, OBB_NAME, OBB_PATH};
use crate::error::{err, io, Result};
use crate::hashing::sha256_file;
use crate::jobs::{done, skipped, Job};
use crate::proc::{self, Limits};
use crate::settings::write_atomic;
use crate::{platform, Env};
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use std::time::Duration;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct KnownFile {
    pub sha256: String,
    /// "original" or "patched".
    pub kind: String,
    pub game_version: String,
    pub label: String,
    pub features: Vec<String>,
}

#[derive(Debug, Clone, Deserialize)]
struct KnownList {
    supported_game_version: String,
    kit_features: Vec<String>,
    files: Vec<KnownFile>,
}

fn bundled() -> KnownList {
    // One list for the app and the helper: the mod kit's own.
    serde_json::from_str(include_str!("../../../modkit/known_builds.json")).expect("known_builds.json is valid")
}

pub fn supported_version() -> String {
    bundled().supported_game_version
}

pub struct Paths {
    pub root: PathBuf,
    /// The player's untouched game file. Written once, never replaced, never deleted by this app.
    pub backup: PathBuf,
    pub built: PathBuf,
    pub building: PathBuf,
    pub work: PathBuf,
    pub state: PathBuf,
    pub known: PathBuf,
    pub hash_cache: PathBuf,
}

pub fn paths(data: &Path) -> Paths {
    let root = data.join("modkit");
    Paths { backup: root.join("backup").join(OBB_NAME), built: root.join("out").join(OBB_NAME),
            building: root.join("out").join("building").join(OBB_NAME), work: root.join("work"),
            state: root.join("state.json"), known: root.join("known.json"), hash_cache: root.join("device-hashes.json"), root }
}

/// Bundled hashes plus the builds made on this computer.
pub fn known_files(data: &Path) -> Vec<KnownFile> {
    let mut files = bundled().files;
    let local: Vec<KnownFile> = std::fs::read_to_string(paths(data).known).ok()
        .and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default();
    files.extend(local);
    files
}

fn remember_build(data: &Path, entry: KnownFile) -> Result<()> {
    let path = paths(data).known;
    let mut local: Vec<KnownFile> = std::fs::read_to_string(&path).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default();
    local.retain(|known| known.sha256 != entry.sha256);
    local.push(entry);
    write_atomic(&path, serde_json::to_string_pretty(&local).expect("serialise").as_bytes())
}

/// What the app remembers between runs, so a patch can be picked up where it stopped.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct State {
    pub built_sha256: String,
    pub built_from_sha256: String,
    pub built_features: Vec<String>,
    /// The build has the Boltgun as its own gun (`Settings::modkit_gun_entry` when it was made).
    pub built_gun_entry: bool,
    pub kit_version: String,
    pub verified: bool,
}

fn load_state(data: &Path) -> State {
    std::fs::read_to_string(paths(data).state).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

/// The sha256 of the patched file this computer built, when the file is still here and the app recorded it as checked.
pub fn built_copy(data: &Path) -> Option<String> {
    let state = load_state(data);
    (state.verified && !state.built_sha256.is_empty() && paths(data).built.is_file()).then_some(state.built_sha256)
}

fn save_state(data: &Path, state: &State) -> Result<()> {
    write_atomic(&paths(data).state, serde_json::to_string_pretty(state).expect("serialise").as_bytes())
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct GameFile {
    /// "stock", "patched", "unknown" or "missing".
    pub kind: String,
    pub sha256: String,
    pub label: String,
    pub features: Vec<String>,
}

/// Hash the game file on the headset and look it up. Hashing 1.5 GB takes the headset several
/// seconds, so the answer is remembered until the file's size or date changes.
pub fn game_file(adb: &Adb, data: &Path) -> Result<GameFile> {
    let stat = adb.shell_status(&format!("stat -c '%s %Y' {}", quote(OBB_PATH)), QUICK)?;
    if !stat.ok {
        return Ok(GameFile { kind: "missing".into(), sha256: String::new(), label: "No game data file on the headset".into(), features: Vec::new() });
    }
    let key = format!("{} {}", adb.serial.clone().unwrap_or_default(), stat.stdout.trim());
    let cache_path = paths(data).hash_cache;
    let mut cache: std::collections::BTreeMap<String, String> = std::fs::read_to_string(&cache_path).ok()
        .and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default();
    let sha256 = match cache.get(&key) {
        Some(hash) => hash.clone(),
        None => {
            let hash = adb.sha256(OBB_PATH)?;
            let serial = format!("{} ", adb.serial.clone().unwrap_or_default());
            cache.retain(|entry, _| !entry.starts_with(&serial));
            cache.insert(key, hash.clone());
            std::fs::create_dir_all(paths(data).root).map_err(|error| io("Could not create the mod kit folder", error))?;
            write_atomic(&cache_path, serde_json::to_string(&cache).expect("serialise").as_bytes())?;
            hash
        }
    };
    Ok(classify(&sha256, &known_files(data)))
}

pub fn classify(sha256: &str, known: &[KnownFile]) -> GameFile {
    match known.iter().rev().find(|file| file.sha256 == sha256) {
        Some(file) => GameFile { kind: if file.kind == "original" { "stock" } else { "patched" }.into(), sha256: sha256.into(),
                                 label: file.label.clone(), features: file.features.clone() },
        None => GameFile { kind: "unknown".into(), sha256: sha256.into(), label: "Not a game file this app knows".into(), features: Vec::new() },
    }
}

/// Features in `requires` that the game file lacks.
pub fn missing_features(requires: &[String], file: &GameFile) -> Vec<String> {
    requires.iter().filter(|feature| !file.features.contains(feature)).cloned().collect()
}

/// A kit feature in plain words, as the window names it (`ui/view.js`, `FEATURE_NAMES`).
pub fn feature_name(feature: &str) -> String {
    match feature {
        "obstacleSet:Hidden" => "hidden obstacles",
        "enemySet:Marines" => "Marine enemies",
        "enemySet:Programs" => "Program enemies",
        "materials:Paint" => "painted props",
        "materials:Flat" => "flat-colour props",
        other => other,
    }.to_string()
}

/// Why a level cannot be sent to this game file: Gunkata is not set up on it (`needs_setup`: never patched,
/// or the game was reinstalled or updated since), or the kit on it is older than the level needs
/// (`needs_kit_update`, naming exactly what is missing). The window leads into the setup step from either.
pub fn not_ready(file: &GameFile, missing: &[String]) -> crate::error::AppError {
    if file.kind != "patched" {
        let found = match file.kind.as_str() {
            "stock" => "The headset has the original game file: Gunkata was never set up on it, or the game was reinstalled or updated since.",
            "missing" => "The game's data file is not on the headset.",
            _ => "The game file on the headset is not one this app knows.",
        };
        return err("needs_setup", "Gunkata is not set up on this headset's game yet.",
                   format!("{found} Choose \"Set up Gunkata on your game\": it is needed once per game version, and your original is backed up on this computer first. Nothing was copied."));
    }
    let names: Vec<String> = missing.iter().map(|feature| feature_name(feature)).collect();
    err("needs_kit_update", format!("This level needs a newer Gunkata than the one on your game. Missing: {}.", names.join(", ")),
        format!("Choose \"Update Gunkata on your game\": it is built again from your original game file. (On the headset now: {}.) Nothing was copied.", file.label))
}

#[derive(Debug, Clone, Serialize)]
pub struct Status {
    pub game: device::GameInfo,
    pub supported_version: String,
    pub version_supported: bool,
    pub file: GameFile,
    pub backup_present: bool,
    /// Gunkata is on the game but the original was not backed up on this computer (it was set up from another one):
    /// everything works, except "Restore original game" and building Gunkata again.
    pub original_elsewhere: bool,
    pub backup_path: String,
    pub built_present: bool,
    /// The helper that builds the patch answers. `patcher_problem` says why not.
    pub patcher_found: bool,
    pub patcher_version: String,
    pub patcher_problem: String,
    pub gun_entry: bool,
    pub kit_features: Vec<String>,
}

pub fn status(env: &Env, adb: &Adb) -> Result<Status> {
    let game = device::require_game(adb)?;
    let paths = paths(&env.data);
    let supported = supported_version();
    let kit = helper_version(env);
    let file = game_file(adb, &env.data)?;
    Ok(Status {
        version_supported: game.version == supported, supported_version: supported, game,
        original_elsewhere: file.kind == "patched" && !paths.backup.is_file(),
        file, backup_present: paths.backup.is_file(),
        backup_path: paths.backup.to_string_lossy().to_string(), built_present: paths.built.is_file(),
        patcher_found: kit.is_ok(), patcher_version: kit.as_ref().map(|kit| kit.kit_version.clone()).unwrap_or_default(),
        patcher_problem: kit.err().map(|error| error.message).unwrap_or_default(),
        gun_entry: env.settings.modkit_gun_entry, kit_features: bundled().kit_features,
    })
}

/// The helper program: the one inside the app, unless the settings name another.
fn helper(env: &Env) -> Result<PathBuf> {
    let chosen = env.settings.modkit_helper.trim();
    let path = if chosen.is_empty() { platform::bundled_modkit_helper() } else { Some(PathBuf::from(chosen)).filter(|path| path.is_file()) };
    path.ok_or_else(|| err("no_patcher", "The mod-kit patcher is missing from this copy of the app.",
                           "Download the app again. Nothing was changed."))
}

/// What the helper says about itself.
#[derive(Debug, Clone, Deserialize, Default)]
#[serde(default)]
pub struct KitInfo {
    pub kit_version: String,
    pub game_version: String,
    pub source_sha256: String,
}

/// Run one helper command. Its progress lines become notes under the running step; its one
/// result line is returned, or turned into an error when it says `"ok": false`.
pub(crate) fn run_helper(env: &Env, args: &[&std::ffi::OsStr], timeout: Duration, cancel: Option<&std::sync::atomic::AtomicBool>,
              note: &dyn Fn(&str)) -> Result<serde_json::Value> {
    let program = helper(env)?;
    let mut command = platform::command(&program);
    command.args(args);
    let result = std::cell::RefCell::new(None);
    let on_line = |line: &str| {
        let Ok(value) = serde_json::from_str::<serde_json::Value>(line) else { return };
        match value["event"].as_str() {
            Some("progress") => note(value["message"].as_str().unwrap_or("")),
            Some("result") => *result.borrow_mut() = Some(value),
            _ => {}
        }
    };
    let output = proc::run(&mut command, Limits { timeout: Some(timeout), cancel, on_line: Some(&on_line), on_tick: None })?;
    let Some(result) = result.into_inner() else {
        return Err(err("patcher_failed", format!("The patcher stopped without an answer: {}", output.last_line()),
                       "Nothing on the headset was changed. Try again; if it repeats, download the app again."));
    };
    if result["ok"] == true {
        Ok(result)
    } else {
        let code = result["code"].as_str().unwrap_or("failed");
        let hint = match code {
            "not_original" => "Nothing on the headset was changed. The backup on this computer is not the file the kit patches: move it somewhere else, then patch again from a headset that has the original game (reinstall Pistol Whip from the store to get it).",
            "no_space" => "Free some space on this computer and run it again. Nothing on the headset was changed.",
            _ => "Nothing on the headset was changed. Run it again; if it repeats, download the app again.",
        };
        let code = if ["not_original", "no_space"].contains(&code) { format!("patcher_{code}") } else { "patcher_failed".to_string() };
        Err(err(&code, format!("The patcher refused: {}", result["message"].as_str().unwrap_or("no reason given")), hint))
    }
}

pub fn helper_version(env: &Env) -> Result<KitInfo> {
    let result = run_helper(env, &["version".as_ref()], Duration::from_secs(60), None, &|_| {})?;
    let info: KitInfo = serde_json::from_value(result).unwrap_or_default();
    if info.game_version == supported_version() {
        Ok(info)
    } else {
        Err(err("patcher_mismatch", format!("The patcher in this copy of the app is for Pistol Whip {}, the app for {}.", info.game_version, supported_version()),
                "Download the app again."))
    }
}

fn job_helper(env: &Env, job: &Job, args: &[&std::ffi::OsStr]) -> Result<serde_json::Value> {
    run_helper(env, args, Duration::from_secs(2 * 3600), Some(job.cancel_flag()), &|line| job.note(line))
}

/// The JSON the helper writes beside a file it built.
fn sidecar(file: &Path) -> PathBuf {
    let mut name = file.as_os_str().to_owned();
    name.push(".json");
    PathBuf::from(name)
}

/// Steps 1 of both jobs: a usable headset with exactly the supported game version.
///
/// The game's data file may be absent. A copy to the headset that is cut off (a pulled cable, a headset that
/// switches off) leaves no file at all: the headset deletes what had arrived. Patching and restoring are how the
/// file is put back, so they must run then; each refuses later, in its own step, when this computer has nothing to copy.
fn check_headset(adb: &Adb) -> Result<device::GameInfo> {
    let game = device::require_game(adb)?;
    let wanted = supported_version();
    if game.version != wanted {
        return Err(err("unsupported_game_version",
                       format!("The headset has Pistol Whip {}; the mod kit is made for {wanted} only.", game.version),
                       "Nothing was changed. Gunkata's levels need the kit, so they cannot be used with this game version until a kit for it is released: look for an update of the app."));
    }
    Ok(game)
}

fn original_sha(known: &[KnownFile]) -> Vec<&str> {
    let version = supported_version();
    known.iter().filter(|file| file.kind == "original" && file.game_version == version).map(|file| file.sha256.as_str()).collect()
}

/// The backup, checked. `Ok(None)` when there is none yet.
fn checked_backup(data: &Path) -> Result<Option<String>> {
    let backup = paths(data).backup;
    if !backup.is_file() {
        return Ok(None);
    }
    let hash = sha256_file(&backup)?;
    if original_sha(&known_files(data)).contains(&hash.as_str()) {
        Ok(Some(hash))
    } else {
        Err(err("backup_damaged", format!("The backup at {} is not the original game file (sha256 {hash}).", backup.display()),
                "The app will not use it and will not delete it. Move it somewhere else yourself; if the headset still has the original game file, the next run makes a fresh backup. Otherwise reinstall Pistol Whip from the store."))
    }
}

/// The two ways back to the original game file when this computer never backed it up.
pub const WAYS_TO_THE_ORIGINAL: &str = "To get the original back: use \"Restore original game\" on the computer that set Gunkata up (its backup is there), or uninstall Pistol Whip on the headset and install it again from the store (the game's cloud save keeps your scores), then start it once.";

/// Building needs the original, and neither this computer nor the headset has it.
fn no_original(on_device: &GameFile) -> crate::error::AppError {
    if on_device.kind == "missing" {
        err("no_game_file", "The game's data file is not on the headset, and this computer has no backup of it.",
            "Nothing was changed. If Pistol Whip was only just installed, start it once so it finishes installing. Otherwise uninstall it on the headset and install it again from the store (the game's cloud save keeps your scores), start it once, then run this again.")
    } else if on_device.kind == "patched" {
        err("no_original", "Your game already has Gunkata, but this computer has no backup of the original game file to build it again from.",
            format!("Nothing was changed, and levels can be sent to this headset as it is ({}). Building Gunkata again is only needed for an update. {WAYS_TO_THE_ORIGINAL} After that, press this button again.", on_device.label))
    } else {
        err("no_original", "The game file on the headset is not the original, and this computer has no backup of the original.",
            "Nothing was changed. Uninstall Pistol Whip on the headset and install it again from the store (the game's cloud save keeps your scores), start it once, then run this again.")
    }
}

/// What to do after a copy of the game file to the headset stopped part-way. `again` names the button to press.
pub fn interrupted_hint(again: &str) -> String {
    format!("The game has no complete data file now and will not start until the copy has finished. Check the cable, wake the headset and press \"{again}\" again: \
             it carries on with the copy, and nothing that was already done is repeated. The backup of your original game file on this computer is untouched.")
}

/// Copy a game file to the headset, showing how far it is. Not cancellable: a game file that is half copied would not start.
/// A copy that fails says what that means for the game and how to finish it (`again` is the button that does).
fn push_game_file(adb: &Adb, local: &Path, job: &Job, again: &str) -> Result<()> {
    let report = |have: u64, total: u64| job.portion(&format!("{} of {}", crate::install::size_text(have), crate::install::size_text(total)), have, total);
    adb.push_watched(local, OBB_PATH, &crate::adb::Watch { cancel: None, on_bytes: Some(&report) }).map_err(|mut error| {
        error.message = format!("The copy of the game file to the headset did not finish. {}", error.message);
        error.hint = interrupted_hint(again);
        error
    })
}

pub const PATCH_STEPS: [&str; 6] = [
    "Check the headset and the game version",
    "Back up your original game file to this computer",
    "Build the patched game file on this computer",
    "Check the patched file",
    "Stop the game and copy the patched file to the headset",
    "Verify the copy on the headset",
];

#[derive(Debug, Clone, Serialize)]
pub struct Outcome {
    pub file: GameFile,
    pub message: String,
}

/// Patch the player's game. Every step first looks for its own finished result, so running
/// this again after a cancel, a pulled cable or a crash continues instead of starting over.
pub fn patch(env: &Env, adb: &Adb, job: &mut Job) -> Result<Outcome> {
    let data = &env.data;
    let paths = paths(data);
    for folder in [paths.backup.parent(), paths.building.parent(), Some(paths.work.as_path())].into_iter().flatten() {
        std::fs::create_dir_all(folder).map_err(|error| io("Could not create the mod kit folder", error))?;
    }

    let (on_device, kit) = job.step(|_| {
        check_headset(adb)?;
        crate::ownership::require(env, adb, crate::ownership::Purpose::Patch)?;
        let kit = helper_version(env)?;
        let file = game_file(adb, data)?;
        let detail = format!("Pistol Whip {}. Game file on the headset: {}.", supported_version(), file.label);
        done((file, kit), detail)
    })?;

    let original = job.step(|job| {
        if let Some(hash) = checked_backup(data)? {
            return skipped(hash, format!("Already backed up: {}", paths.backup.display()));
        }
        if on_device.kind != "stock" {
            return Err(no_original(&on_device));
        }
        let partial = paths.backup.with_extension("obb.part");
        let watch = crate::adb::Watch { cancel: Some(job.cancel_flag()), on_bytes: Some(&|have, total| {
            job.portion(&format!("{} of {}", crate::install::size_text(have), crate::install::size_text(total)), have, total)
        }) };
        adb.pull_watched(OBB_PATH, &partial, &watch)?;
        let hash = sha256_file(&partial)?;
        if hash != on_device.sha256 {
            let _ = std::fs::remove_file(&partial);
            return Err(err("hash_mismatch", "The copy pulled from the headset does not match the file on the headset.",
                           "Run the step again. If it keeps happening, try another cable or USB port."));
        }
        std::fs::rename(&partial, &paths.backup).map_err(|error| io("Could not store the backup", error))?;
        if let Ok(metadata) = std::fs::metadata(&paths.backup) {
            let mut permissions = metadata.permissions();
            permissions.set_readonly(true);
            let _ = std::fs::set_permissions(&paths.backup, permissions);
        }
        done(hash, format!("Saved to {}", paths.backup.display()))
    })?;

    let mut state = load_state(data);
    let gun_entry = env.settings.modkit_gun_entry;
    let built = job.step(|job| {
        // A build kept from an older version of the app is not reused: "Update Gunkata on your game" builds again.
        if !state.built_sha256.is_empty() && state.built_from_sha256 == original && state.built_gun_entry == gun_entry
            && state.kit_version == kit.kit_version && paths.built.is_file() && sha256_file(&paths.built)? == state.built_sha256 {
            return skipped(state.built_sha256.clone(), "Already built from this backup.");
        }
        for stale in [paths.building.clone(), sidecar(&paths.building)] {
            let _ = std::fs::remove_file(stale);
        }
        let mut args: Vec<&std::ffi::OsStr> = vec!["build".as_ref(), paths.backup.as_os_str(), paths.building.as_os_str(),
                                                   "--work".as_ref(), paths.work.as_os_str()];
        if gun_entry {
            args.push("--gun-entry".as_ref());
        }
        let result = job_helper(env, job, &args)?;
        // The helper describes what it built (the same JSON it wrote beside the file); the app checks the hash itself.
        let hash = sha256_file(&paths.building)?;
        if result["output_sha256"].as_str() != Some(hash.as_str()) || result["input_sha256"].as_str() != Some(original.as_str()) {
            return Err(err("patcher_failed", "The patched file does not match what the patcher reported.",
                           "Nothing on the headset was changed. Run the step again."));
        }
        let features: Vec<String> = serde_json::from_value(result["features"].clone()).unwrap_or_default();
        for old in [paths.built.clone(), sidecar(&paths.built)] {
            let _ = std::fs::remove_file(old);
        }
        std::fs::rename(sidecar(&paths.building), sidecar(&paths.built)).map_err(|error| io("Could not store the patched file's description", error))?;
        std::fs::rename(&paths.building, &paths.built).map_err(|error| io("Could not store the patched file", error))?;
        state = State { built_sha256: hash.clone(), built_from_sha256: original.clone(), built_features: features, built_gun_entry: gun_entry,
                        kit_version: result["kit_version"].as_str().unwrap_or("").to_string(), verified: false };
        save_state(data, &state)?;
        done(hash.clone(), format!("Built. sha256 {hash}"))
    })?;

    job.step(|job| {
        if state.verified && state.built_sha256 == built {
            return skipped((), "Already checked.");
        }
        let result = job_helper(env, job, &["verify".as_ref(), paths.backup.as_os_str(), paths.built.as_os_str(),
                                            "--work".as_ref(), paths.work.as_os_str()]).map_err(|mut error| {
            if !error.code.starts_with("patcher_") {
                return error;                      // cancelled, timed out or the helper is missing: not a verdict on the file
            }
            error.code = "verify_failed".into();
            error.message = format!("The patcher's own check rejected the file it built. {}", error.message);
            error.hint = "Nothing on the headset was changed. Do not install this file; report the message to the mod kit's author.".into();
            error
        })?;
        if result["verified"] != true || result["output_sha256"].as_str() != Some(built.as_str()) {
            return Err(err("verify_failed", "The patcher's check did not confirm the file it built.",
                           "Nothing on the headset was changed. Do not install this file; report this to the mod kit's author."));
        }
        state.verified = true;
        save_state(data, &state)?;
        remember_build(data, KnownFile { sha256: built.clone(), kind: "patched".into(), game_version: supported_version(),
                                         label: format!("Mod kit {} built on this computer", state.kit_version).replace("  ", " "),
                                         features: state.built_features.clone() })?;
        // The intermediate files (about 1 GB) are only needed while building and checking.
        let _ = std::fs::remove_dir_all(&paths.work);
        done((), "The patcher's check passed.")
    })?;

    let already = on_device.sha256 == built;
    job.step(|job| {
        if already {
            return skipped((), "The headset already has this file.");
        }
        check_headset(adb)?;
        device::stop_game(adb)?;
        push_game_file(adb, &paths.built, job, "Patch my game")?;
        done((), "Copied.")
    })?;

    job.step(|_| {
        device::verify_remote(adb, OBB_PATH, &built).map_err(|mut error| {
            error.hint = "The game may not start until this is fixed. Press \"Patch my game\" again to copy the file again, or use \"Restore original game\" in Settings.".into();
            error
        })?;
        done((), format!("sha256 {built} on the headset."))
    })?;

    Ok(Outcome { file: classify(&built, &known_files(data)), message: "Your game is patched. Start Pistol Whip on the headset.".into() })
}

pub const RESTORE_STEPS: [&str; 4] = [
    "Check the headset and the game version",
    "Check the backup of your original game file",
    "Stop the game and copy the original file to the headset",
    "Verify the copy on the headset",
];

pub fn restore(env: &Env, adb: &Adb, job: &mut Job) -> Result<Outcome> {
    let data = &env.data;
    let paths = paths(data);
    let on_device = job.step(|_| {
        check_headset(adb)?;
        crate::ownership::require(env, adb, crate::ownership::Purpose::Patch)?;
        let file = game_file(adb, data)?;
        done(file.clone(), format!("Game file on the headset: {}.", file.label))
    })?;
    let original = job.step(|_| match checked_backup(data)? {
        Some(hash) => done(hash, format!("{} is the original.", paths.backup.display())),
        None if on_device.kind == "stock" => Err(err("already_stock", "The headset already has the original game file.",
                                                     "There is nothing to restore. Set Gunkata up on the Setup page when you want its levels.")),
        None => Err(err("no_backup", "This computer has no backup of your original game file, so it cannot put it back.",
                        format!("Nothing was changed. {WAYS_TO_THE_ORIGINAL}"))),
    })?;
    job.step(|job| {
        if on_device.sha256 == original {
            return skipped((), "The headset already has the original.");
        }
        device::stop_game(adb)?;
        push_game_file(adb, &paths.backup, job, "Restore original game")?;
        done((), "Copied.")
    })?;
    job.step(|_| {
        device::verify_remote(adb, OBB_PATH, &original).map_err(|mut error| {
            error.hint = "Run \"Restore original game\" again. The backup on this computer is untouched.".into();
            error
        })?;
        done((), format!("sha256 {original} on the headset."))
    })?;
    Ok(Outcome { file: classify(&original, &known_files(data)), message: "The original game file is back. Start Pistol Whip on the headset.".into() })
}
