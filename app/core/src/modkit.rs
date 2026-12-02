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
use crate::packs::PackRef;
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
    /// The asset packs in the build, as the helper recorded them. Empty for the original and for builds made before packs.
    /// known_builds.json may name them by id only.
    #[serde(default, deserialize_with = "packs_or_ids")]
    pub packs: Vec<PackRef>,
    /// The helper's one hash for "which build is this": its source, the game file, the options and the packs.
    #[serde(default)]
    pub build_key: String,
    /// The kit version that made it, when it is known (known_builds.json records it from kit 0.9.0 on).
    #[serde(default)]
    pub kit_version: String,
    /// "gun-case" (the default from kit 0.9.0), "pistol-swap" (every kit before) or "gun-entry"; "" when not recorded.
    #[serde(default)]
    pub gun_layout: String,
    /// Built with `--opaque-see-through` (Settings, "Draw see-through materials solid"). Not written when off, so
    /// records made before the setting existed read as built with it off.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub opaque_see_through: bool,
}

/// A list of packs as records, or as ids (known_builds.json names the packs of its reference builds by id). An id of
/// one of the kit's own packs gets that pack's version and hash; another id is kept as it is.
fn packs_or_ids<'de, D: serde::Deserializer<'de>>(deserializer: D) -> std::result::Result<Vec<PackRef>, D::Error> {
    let values: Vec<serde_json::Value> = Deserialize::deserialize(deserializer)?;
    let own: Vec<BuiltinPack> = serde_json::from_value(serde_json::from_str::<serde_json::Value>(include_str!("../../../modkit/known_builds.json"))
        .ok().map(|list| list["builtin_packs"].clone()).unwrap_or_default()).unwrap_or_default();
    Ok(values.into_iter().map(|value| match value.as_str() {
        Some(id) => match own.iter().find(|pack| pack.id == id) {
            Some(pack) => PackRef { id: pack.id.clone(), version: pack.version.clone(), sha256: pack.sha256.clone(), builtin: true, ..Default::default() },
            None => PackRef { id: id.to_string(), ..Default::default() },
        },
        None => serde_json::from_value(value).unwrap_or_default(),
    }).collect())
}

impl KnownFile {
    /// The kit version that made this build: recorded, or read from a label "Mod kit 0.8.0 built on …".
    pub fn kit(&self) -> String {
        if !self.kit_version.is_empty() {
            return self.kit_version.clone();
        }
        self.label.strip_prefix("Mod kit ").and_then(|rest| rest.split(' ').next())
            .filter(|word| word.chars().next().is_some_and(|c| c.is_ascii_digit())).unwrap_or("").to_string()
    }
}

/// One of the kit's own asset packs (`builtin_packs` in known_builds.json): inside the helper, never a file here.
#[derive(Debug, Clone, Deserialize, PartialEq)]
pub struct BuiltinPack {
    pub id: String,
    pub version: String,
    pub sha256: String,
}

#[derive(Debug, Clone, Deserialize)]
struct KnownList {
    supported_game_version: String,
    kit_features: Vec<String>,
    files: Vec<KnownFile>,
    #[serde(default)]
    builtin_packs: Vec<BuiltinPack>,
    #[serde(default)]
    reference_builds: serde_json::Value,
    /// Gunkata builds of a game installed as a folder (Steam), by the sha256 of each file they replace.
    #[serde(default)]
    folder_builds: Vec<serde_json::Value>,
}

/// The folder builds known_builds.json lists for `platform` (`{label, kit_version, packs: [ids], files: {path: sha256}}`).
pub fn folder_builds(platform: &str) -> Vec<serde_json::Value> {
    bundled().folder_builds.into_iter().filter(|entry| entry["platform"].as_str() == Some(platform)).collect()
}

/// Where the kit's guns are, said after Gunkata is set up (kit 0.9.0 and later).
pub const GUN_CASE_TIP: &str = "Open the gun case to pick the Boltgun, the Magnum, the Blaster, the Flintlock or the Revolver (pistols, last pages) or the Laser Sword (melee weapons, last page).";
/// What the 0.9.0 update means, under its one line.
pub const UPDATE_DETAIL: &str = "Your game has an older Gunkata build. In this one the default pistol is the game's own again, and the Boltgun and the Magnum are new guns at the end of the pistols in the gun case, each with its own sound. Patch once more to get them. Your levels are not affected.";

/// `update_note`, for a build whose gun layout is known: any layout but the gun case is the update to the gun case.
pub fn update_note_for(from: &str, to: &str, layout: &str) -> String {
    if !layout.is_empty() && layout != "gun-case" && !crate::steam::older(to, "0.9.0") {
        return "Boltgun and Magnum are now in the gun case.".into();
    }
    update_note(from, to)
}

/// What a newer kit brings, in one line after "Update available: ". The 0.9.0 kit's default build is the gun case.
pub fn update_note(from: &str, to: &str) -> String {
    if crate::steam::older(from, "0.9.0") && !crate::steam::older(to, "0.9.0") || from.is_empty() && !crate::steam::older(to, "0.9.0") {
        "Boltgun and Magnum are now in the gun case.".into()
    } else {
        format!("Gunkata {to} is in this app.").replace("  ", " ")
    }
}

/// A Gunkata build on a game is older than the kit inside this app: made by an older kit version, or one of the
/// bundled builds that is not what this kit builds with the person's gun option (`reference_builds` in known_builds.json).
pub fn build_is_older(file: &GameFile, known: &[KnownFile], app_kit: &str) -> bool {
    if file.kind != "patched" {
        return false;
    }
    let Some(entry) = known.iter().rev().find(|entry| entry.sha256 == file.sha256) else { return false };
    let made_by = entry.kit();
    // The kit's own rule (APP-NOTES 0.9.0): older when made by an older kit, or with another gun layout than the gun case.
    if !entry.gun_layout.is_empty() && entry.gun_layout != "gun-case" {
        return true;
    }
    if !made_by.is_empty() {
        return crate::steam::older(&made_by, app_kit);
    }
    let reference = bundled().reference_builds;
    // From kit 0.9.0 the gun options build the default too (the gun case); the pistol swap is the older build.
    let wanted = reference["default"].as_str().map(str::to_string);
    // Only the base and the kit's own packs are in a bundled build: one with other packs was made here and has a version.
    wanted.is_some_and(|wanted| wanted != file.sha256)
}

pub fn builtin_packs() -> Vec<BuiltinPack> {
    bundled().builtin_packs
}

/// The packs a build holds besides the kit's own: what they are and their folders in the pack store, by id.
#[derive(Debug, Clone, Default)]
pub struct Extra {
    pub refs: Vec<PackRef>,
    pub folders: Vec<PathBuf>,
}

impl Extra {
    fn hashes(&self) -> Vec<String> {
        let mut hashes: Vec<String> = self.refs.iter().map(|pack| pack.sha256.clone()).collect();
        hashes.sort();
        hashes
    }
}

/// Where a copy of the build's JSON goes on the headset, beside the game file: a hint the hash confirms.
pub fn sidecar_path() -> String {
    format!("{OBB_PATH}.gunkata.json")
}

fn bundled() -> KnownList {
    // One list for the app and the helper: the mod kit's own.
    serde_json::from_str(include_str!("../../../modkit/known_builds.json")).expect("known_builds.json is valid")
}

/// The features of the kit this app carries (the default build: the base and the kit's own packs).
pub fn kit_features() -> Vec<String> {
    bundled().kit_features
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
    /// sha256 of the packs the build was asked to hold besides the kit's own, sorted.
    pub built_extra: Vec<String>,
    /// Every pack in the build, and its build key, as the helper reported them.
    pub built_packs: Vec<PackRef>,
    pub build_key: String,
    pub gun_layout: String,
    /// The build was made with `--opaque-see-through`.
    pub built_opaque_see_through: bool,
}

/// Whether a helper's description of a build says it was made with `--opaque-see-through` (the kit records it
/// among the build's options).
pub(crate) fn opaque_in(answer: &serde_json::Value) -> bool {
    [&answer["options"], &answer["base"]["options"], answer].iter().any(|value| value["opaque_see_through"] == true)
}

/// The build on the game was made with the other choice of Settings' "Draw see-through materials solid" than the
/// one now chosen: the game needs setting up again for the choice to take effect.
pub fn solid_choice_changed(built_opaque: bool, settings: &crate::settings::Settings) -> bool {
    built_opaque != settings.opaque_see_through
}

/// "Update available: …" when only that choice changed.
pub const SOLID_NOTE: &str = "You changed \u{201c}Draw see-through materials solid\u{201d} in Settings.";
pub const SOLID_DETAIL: &str = "Gunkata sets your game up again so that the see-through materials of levels (glass, glows) are drawn the way you chose. Your levels are not affected.";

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
    /// The asset packs in it, the kit's own included, when the build's record says.
    pub packs: Vec<PackRef>,
    pub build_key: String,
}

impl GameFile {
    pub fn has_pack(&self, sha256: &str) -> bool {
        self.kind == "patched" && self.packs.iter().any(|pack| pack.sha256 == sha256)
    }
}

/// `game_file`, and for a file this computer has no record of, the record on the headset: the JSON the app
/// that built the file left beside it. It is believed only when the helper says it describes a file with
/// exactly this hash; then it is remembered like a build made here.
pub fn game_file_hinted(env: &Env, adb: &Adb) -> Result<GameFile> {
    let file = game_file(adb, &env.data)?;
    if file.kind != "unknown" || !adb.exists(&sidecar_path()).unwrap_or(false) {
        return Ok(file);
    }
    let scratch = paths(&env.data).root.join("headset-record.json");
    let learnt = (|| -> Result<Option<KnownFile>> {
        std::fs::create_dir_all(paths(&env.data).root).map_err(|error| io("Could not create the mod kit folder", error))?;
        adb.pull(&sidecar_path(), &scratch)?;
        if std::fs::metadata(&scratch).map(|meta| meta.len() > 1 << 20).unwrap_or(true) {
            return Ok(None);
        }
        let Ok(answer) = run_helper(env, &["packs".as_ref(), "list".as_ref(), scratch.as_os_str(), "--sha256".as_ref(), file.sha256.as_ref()],
                                    Duration::from_secs(60), None, &|_| {}) else { return Ok(None) };
        if answer["matches"] != true || answer["game_version"].as_str() != Some(supported_version().as_str()) {
            return Ok(None);
        }
        let kit = answer["base"]["kit_version"].as_str().unwrap_or("").to_string();
        Ok(Some(KnownFile { sha256: file.sha256.clone(), kind: "patched".into(), game_version: supported_version(), kit_version: kit.clone(), gun_layout: answer["gun_layout"].as_str().unwrap_or("").to_string(),
                            label: format!("Mod kit {kit} built on another computer").replace("  ", " "),
                            features: serde_json::from_value(answer["features"].clone()).unwrap_or_default(),
                            packs: packs_of(&answer["packs"]), build_key: answer["build_key"].as_str().unwrap_or("").to_string(),
                            opaque_see_through: opaque_in(&answer) }))
    })();
    let _ = std::fs::remove_file(&scratch);
    match learnt {
        Ok(Some(entry)) => {
            remember_build(&env.data, entry)?;
            Ok(classify(&file.sha256, &known_files(&env.data)))
        }
        _ => Ok(file),
    }
}

fn packs_of(value: &serde_json::Value) -> Vec<PackRef> {
    value.as_array().map(|list| list.iter().map(PackRef::from_helper).collect()).unwrap_or_default()
}

/// Leave the build's JSON beside the game file on the headset. A hint for another computer: failing to write it is not an error.
fn push_sidecar(adb: &Adb, data: &Path) {
    let local = sidecar(&paths(data).built);
    if local.is_file() {
        let _ = adb.push(&local, &sidecar_path());
    }
}

/// Hash the game file on the headset and look it up. Hashing 1.5 GB takes the headset several
/// seconds, so the answer is remembered until the file's size or date changes.
pub fn game_file(adb: &Adb, data: &Path) -> Result<GameFile> {
    let stat = adb.shell_status(&format!("stat -c '%s %Y' {}", quote(OBB_PATH)), QUICK)?;
    if !stat.ok {
        return Ok(GameFile { kind: "missing".into(), sha256: String::new(), label: "No game data file on the headset".into(), features: Vec::new(), packs: Vec::new(), build_key: String::new() });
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
                                 label: file.label.clone(), features: file.features.clone(), packs: file.packs.clone(), build_key: file.build_key.clone() },
        None => GameFile { kind: "unknown".into(), sha256: sha256.into(), label: "Not a game file this app knows".into(), features: Vec::new(), packs: Vec::new(), build_key: String::new() },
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
        // Enemies that come from a pack are called by their own name.
        other => return other.strip_prefix("enemySet:").map(|set| format!("{set} enemies")).unwrap_or_else(|| other.to_string()),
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
    /// The game has Gunkata, made by an older kit than the one in this app (or without some of its features):
    /// "Update available: <update_note>" with one button.
    pub update_available: bool,
    pub update_note: String,
    /// What the update means, in a few sentences.
    pub update_detail: String,
}

pub fn status(env: &Env, adb: &Adb) -> Result<Status> {
    let game = device::require_game(adb)?;
    let paths = paths(&env.data);
    let supported = supported_version();
    let kit = helper_version(env);
    let file = game_file_hinted(env, adb)?;
    let app_kit = kit.as_ref().map(|kit| kit.kit_version.clone()).unwrap_or_default();
    let lacking = file.kind == "patched" && bundled().kit_features.iter().any(|feature| !file.features.contains(feature));
    let older = kit.is_ok() && (lacking || build_is_older(&file, &known_files(&env.data), &app_kit));
    let entry = known_files(&env.data).into_iter().rev().find(|entry| entry.sha256 == file.sha256);
    // The build was made with the other choice of "Draw see-through materials solid": it is set up again like an update.
    let solid = kit.is_ok() && file.kind == "patched" && entry.as_ref().is_some_and(|entry| solid_choice_changed(entry.opaque_see_through, &env.settings));
    let update_available = older || solid;
    let made_by = entry.as_ref().map(KnownFile::kit).unwrap_or_default();
    let layout = entry.map(|entry| entry.gun_layout).unwrap_or_default();
    Ok(Status {
        update_note: if older { update_note_for(&made_by, &app_kit, &layout) } else if solid { SOLID_NOTE.into() } else { String::new() }, update_available,
        update_detail: if older { UPDATE_DETAIL.into() } else if solid { SOLID_DETAIL.into() } else { String::new() },
        version_supported: game.version == supported, supported_version: supported, game,
        original_elsewhere: file.kind == "patched" && !paths.backup.is_file(),
        file, backup_present: paths.backup.is_file(),
        backup_path: paths.backup.to_string_lossy().to_string(), built_present: paths.built.is_file(),
        patcher_found: kit.is_ok(), patcher_version: kit.as_ref().map(|kit| kit.kit_version.clone()).unwrap_or_default(),
        patcher_problem: kit.err().map(|error| error.message).unwrap_or_default(),
        gun_entry: false, kit_features: bundled().kit_features,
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
    // A helper that failed leaves its reason and, for an internal check, its traceback on stderr: kept in the app's log.
    let keep_stderr = |output: &proc::Output| {
        let tail: Vec<&str> = output.stderr.lines().filter(|line| !line.trim().is_empty()).collect();
        let tail = &tail[tail.len().saturating_sub(12)..];
        if !tail.is_empty() {
            crate::log::line(&env.data, &format!("helper {}: {}", args.first().map(|arg| arg.to_string_lossy().to_string()).unwrap_or_default(), tail.join(" | ")));
        }
    };
    let Some(result) = result.into_inner() else {
        keep_stderr(&output);
        return Err(err("patcher_failed", format!("The patcher stopped without an answer: {}", output.last_line()),
                       "Nothing on the headset was changed. Try again; if it repeats, download the app again."));
    };
    if result["ok"] == true {
        Ok(result)
    } else {
        keep_stderr(&output);
        let code = result["code"].as_str().unwrap_or("failed");
        let hint = match code {
            "not_original" => "Nothing on the headset was changed. The backup on this computer is not the file the kit patches: move it somewhere else, then patch again from a headset that has the original game (reinstall Pistol Whip from the store to get it).",
            "no_space" => "Free some space on this computer and run it again. Nothing on the headset was changed.",
            _ => "Nothing on the headset was changed. Run it again; if it repeats, download the app again.",
        };
        // The codes a caller acts on keep their name; the PC builds' installer adds the ones after "no_space".
        let code = if ["not_original", "no_space", "game_running", "backup_damaged", "no_backup", "disabled", "hash_mismatch", "in_use"].contains(&code) { format!("patcher_{code}") } else { "patcher_failed".to_string() };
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

/// A progress line of the helper that is a stage in plain words ("Reading the asset packs"), as opposed to one of
/// the kit's own working lines (object counts, mesh layouts, file paths), which mean nothing to a player.
pub fn stage_line(line: &str) -> bool {
    let mut letters = line.chars();
    letters.next().is_some_and(|first| first.is_ascii_uppercase()) && letters.next().is_some_and(|second| second.is_ascii_lowercase())
        && !line.contains([':', '|', '[', '{', '"', '/', '\\', '=']) && !line.chars().any(|c| c.is_ascii_digit())
}

fn job_helper(env: &Env, job: &Job, args: &[&std::ffi::OsStr]) -> Result<serde_json::Value> {
    // Only the stages are shown under the running step; the kit's working lines are not for the window.
    run_helper(env, args, Duration::from_secs(2 * 3600), Some(job.cancel_flag()), &|line| if stage_line(line) { job.note(line) })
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
    let report = |have: u64, total: u64| job.portion(&format!("Copying to the headset: {} of {}", crate::install::size_text(have), crate::install::size_text(total)), have, total);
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
    /// Titles of the levels on the headset whose enemies this build was made without (`patch`, `without_missing`).
    pub needs_pack: Vec<String>,
}

/// Patch the player's game. Every step first looks for its own finished result, so running
/// this again after a cancel, a pulled cable or a crash continues instead of starting over.
///
/// Levels on this headset that brought enemies of their own keep them when the game is patched again. When a pack
/// one of them needs cannot be had, nothing is built (`packs_unavailable`) unless `without_missing` is set: then
/// the build leaves those enemies out, and the levels are marked as needing their pack and named in the outcome.
pub fn patch(env: &Env, adb: &Adb, job: &mut Job, without_missing: bool) -> Result<Outcome> {
    let plan = crate::packs::for_patch(env, adb, without_missing)?;
    let mut outcome = patch_with(env, adb, job, &plan.extra)?;
    crate::packs::mark_needing(adb, &env.data, &plan.left_out)?;
    if !plan.left_out.is_empty() {
        outcome.needs_pack = plan.left_out.iter().map(|(_, title)| title.clone()).collect();
        outcome.message = format!("Your game is patched, without the enemies of {}. {} not work until you send {} again from the library; you can remove {} on the Installed page.",
                                  outcome.needs_pack.iter().map(|title| format!("\"{title}\"")).collect::<Vec<_>>().join(", "),
                                  if outcome.needs_pack.len() == 1 { "That level does" } else { "Those levels do" },
                                  if outcome.needs_pack.len() == 1 { "it" } else { "them" }, if outcome.needs_pack.len() == 1 { "it" } else { "them" });
    }
    Ok(outcome)
}

/// Build the patched file from the backup unless the one kept from an earlier run is this very build.
/// Returns its sha256 and whether it was already there.
fn build_file(env: &Env, job: &Job, kit: &KitInfo, original: &str, extra: &Extra, state: &mut State) -> Result<(String, bool)> {
    let data = &env.data;
    let paths = paths(data);
    // Kit 0.9.0 builds the gun case by default and takes `--gun-entry` to mean the same: the old option asks for nothing.
    let gun_entry = false;
    // A build kept from an older version of the app is not reused: "Update Gunkata on your game" builds again.
    if !state.built_sha256.is_empty() && state.built_from_sha256 == original && state.built_gun_entry == gun_entry && state.built_extra == extra.hashes()
        && state.built_opaque_see_through == env.settings.opaque_see_through && state.kit_version == kit.kit_version && paths.built.is_file() && sha256_file(&paths.built)? == state.built_sha256 {
        return Ok((state.built_sha256.clone(), true));
    }
    for stale in [paths.building.clone(), sidecar(&paths.building)] {
        let _ = std::fs::remove_file(stale);
    }
    let mut args: Vec<&std::ffi::OsStr> = vec!["build".as_ref(), paths.backup.as_os_str(), paths.building.as_os_str(),
                                               "--work".as_ref(), paths.work.as_os_str()];
    // The default build (the kit's own packs) is asked for as it always was; other packs are named after them.
    if !extra.folders.is_empty() {
        args.push("--packs".as_ref());
        args.push("builtin".as_ref());
        for folder in &extra.folders {
            args.push(folder.as_os_str());
        }
    }
    // Settings, "Draw see-through materials solid". Off: the arguments are exactly what they always were.
    if env.settings.opaque_see_through {
        args.push("--opaque-see-through".as_ref());
    }
    let result = job_helper(env, job, &args)?;
    // The helper describes what it built (the same JSON it wrote beside the file); the app checks the hash itself.
    let hash = sha256_file(&paths.building)?;
    if result["output_sha256"].as_str() != Some(hash.as_str()) || result["input_sha256"].as_str() != Some(original) {
        return Err(err("patcher_failed", "The patched file does not match what the patcher reported.",
                       "Nothing on the headset was changed. Run the step again."));
    }
    let built_packs = packs_of(&result["packs"]);
    if let Some(missing) = extra.refs.iter().find(|pack| !built_packs.iter().any(|built| built.sha256 == pack.sha256)) {
        return Err(err("patcher_failed", format!("The patcher did not put the enemy pack \"{}\" into the file it built.", missing.label()),
                       "Nothing on the headset was changed. Update the app and try again."));
    }
    let features: Vec<String> = serde_json::from_value(result["features"].clone()).unwrap_or_default();
    for old in [paths.built.clone(), sidecar(&paths.built)] {
        let _ = std::fs::remove_file(old);
    }
    std::fs::rename(sidecar(&paths.building), sidecar(&paths.built)).map_err(|error| io("Could not store the patched file's description", error))?;
    std::fs::rename(&paths.building, &paths.built).map_err(|error| io("Could not store the patched file", error))?;
    *state = State { built_sha256: hash.clone(), built_from_sha256: original.to_string(), built_features: features, built_gun_entry: gun_entry,
                     kit_version: result["kit_version"].as_str().unwrap_or("").to_string(), verified: false, built_extra: extra.hashes(),
                     built_packs, build_key: result["build_key"].as_str().unwrap_or("").to_string(), gun_layout: result["gun_layout"].as_str().unwrap_or("").to_string(),
                     built_opaque_see_through: env.settings.opaque_see_through };
    save_state(data, state)?;
    Ok((hash, false))
}

/// Have the helper check the file it built, unless that was done. Returns whether it was already done.
fn verify_file(env: &Env, job: &Job, built: &str, extra: &Extra, state: &mut State) -> Result<bool> {
    let data = &env.data;
    let paths = paths(data);
    if state.verified && state.built_sha256 == built {
        return Ok(true);
    }
    let mut args: Vec<&std::ffi::OsStr> = vec!["verify".as_ref(), paths.backup.as_os_str(), paths.built.as_os_str(), "--work".as_ref(), paths.work.as_os_str()];
    if !extra.folders.is_empty() {
        args.push("--packs".as_ref());
        args.push("builtin".as_ref());
        for folder in &extra.folders {
            args.push(folder.as_os_str());
        }
    }
    let result = job_helper(env, job, &args).map_err(|mut error| {
        if !error.code.starts_with("patcher_") {
            return error;                      // cancelled, timed out or the helper is missing: not a verdict on the file
        }
        error.code = "verify_failed".into();
        error.message = format!("The patcher's own check rejected the file it built. {}", error.message);
        error.hint = "Nothing on the headset was changed. Do not install this file; report the message to the mod kit's author.".into();
        error
    })?;
    if result["verified"] != true || result["output_sha256"].as_str() != Some(built) {
        return Err(err("verify_failed", "The patcher's check did not confirm the file it built.",
                       "Nothing on the headset was changed. Do not install this file; report this to the mod kit's author."));
    }
    state.verified = true;
    save_state(data, state)?;
    remember_build(data, KnownFile { sha256: built.to_string(), kind: "patched".into(), game_version: supported_version(), kit_version: state.kit_version.clone(), gun_layout: state.gun_layout.clone(),
                                     label: format!("Mod kit {} built on this computer", state.kit_version).replace("  ", " "),
                                     features: state.built_features.clone(), packs: state.built_packs.clone(), build_key: state.build_key.clone(),
                                     opaque_see_through: state.built_opaque_see_through })?;
    // The intermediate files (about 1 GB) are only needed while building and checking.
    let _ = std::fs::remove_dir_all(&paths.work);
    Ok(false)
}

/// Build the game file again with `extra` packs and put it on the headset, as one step of another job (a send
/// that brings new enemies, or taking unused ones out). The same care as `patch`: it builds from the backup,
/// which is only read; a build and a check that are already done are not repeated; a cancel is obeyed before the
/// copy to the headset starts and not during it; and a copy that was cut off is finished by running this again.
pub fn rebuild(env: &Env, adb: &Adb, job: &Job, extra: &Extra, again: &str) -> Result<GameFile> {
    let data = &env.data;
    let paths = paths(data);
    for folder in [paths.backup.parent(), paths.building.parent(), Some(paths.work.as_path())].into_iter().flatten() {
        std::fs::create_dir_all(folder).map_err(|error| io("Could not create the mod kit folder", error))?;
    }
    check_headset(adb)?;
    crate::ownership::require(env, adb, crate::ownership::Purpose::Patch)?;
    let kit = helper_version(env)?;
    let original = checked_backup(data)?.ok_or_else(|| err("no_original", "Adding enemies means building your game file again, and this computer has no backup of your original game file to build it from.",
        format!("Nothing was changed. The levels already on the headset keep working. {WAYS_TO_THE_ORIGINAL} Then set Gunkata up from this computer (Setup page) and send the level again.")))?;
    let mut state = load_state(data);
    job.note("Building your game file on this computer");
    let (built, _) = build_file(env, job, &kit, &original, extra, &mut state)?;
    job.note("Checking the new game file");
    verify_file(env, job, &built, extra, &mut state)?;
    if job.cancelled() {
        return Err(err("cancelled", "Cancelled.", "Nothing on the headset was changed. Start again whenever you like: the file that was built is kept."));
    }
    if game_file(adb, data)?.sha256 != built {
        device::stop_game(adb)?;
        job.note("Copying it to the headset");
        push_game_file(adb, &paths.built, job, again)?;
    }
    device::verify_remote(adb, OBB_PATH, &built).map_err(|mut error| {
        error.hint = format!("The game may not start until this is fixed. Press \"{again}\" again to copy the file again, or use \"Restore original game\" in Settings.");
        error
    })?;
    push_sidecar(adb, data);
    Ok(classify(&built, &known_files(data)))
}

pub fn patch_with(env: &Env, adb: &Adb, job: &mut Job, extra: &Extra) -> Result<Outcome> {
    let data = &env.data;
    let paths = paths(data);
    for folder in [paths.backup.parent(), paths.building.parent(), Some(paths.work.as_path())].into_iter().flatten() {
        std::fs::create_dir_all(folder).map_err(|error| io("Could not create the mod kit folder", error))?;
    }

    let (on_device, kit) = job.step(|_| {
        check_headset(adb)?;
        crate::ownership::require(env, adb, crate::ownership::Purpose::Patch)?;
        let kit = helper_version(env)?;
        let file = game_file_hinted(env, adb)?;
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
    let built = job.step(|job| {
        let (hash, kept) = build_file(env, job, &kit, &original, extra, &mut state)?;
        if kept { skipped(hash, "Already built from this backup.") } else { done(hash.clone(), format!("Built. sha256 {hash}")) }
    })?;

    job.step(|job| {
        if verify_file(env, job, &built, extra, &mut state)? { skipped((), "Already checked.") } else { done((), "The patcher's check passed.") }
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
        push_sidecar(adb, data);
        done((), format!("sha256 {built} on the headset."))
    })?;

    Ok(Outcome { file: classify(&built, &known_files(data)), message: format!("Your game is patched. Start Pistol Whip on the headset. {GUN_CASE_TIP}"), needs_pack: Vec::new() })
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
        // The record beside the game file described the patched one.
        let _ = adb.shell(&format!("rm -f {}", quote(&sidecar_path())), QUICK);
        done((), format!("sha256 {original} on the headset."))
    })?;
    Ok(Outcome { file: classify(&original, &known_files(data)), message: "The original game file is back. Start Pistol Whip on the headset.".into(), needs_pack: Vec::new() })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_build_of_an_older_kit_offers_the_update_and_the_current_default_does_not() {
        let known = bundled().files;
        let app_kit = "0.9.0";
        // The build every kit before 0.9.0 made by default (the pistol swap) is on many headsets.
        let swap = classify("57a87be070f978fc9ca98195facb741cca19a8d6eeee817b7c874f072e5bae9d", &known);
        assert_eq!(swap.kind, "patched");
        assert!(build_is_older(&swap, &known, app_kit));
        // What this kit builds by default is not older.
        let default = bundled().reference_builds["default"].as_str().unwrap().to_string();
        let current = GameFile { kind: "patched".into(), sha256: default.clone(), ..classify(&default, &known) };
        assert!(!build_is_older(&current, &known, app_kit));
        // A build made here records its kit version.
        let mine = vec![KnownFile { sha256: "ab".into(), kind: "patched".into(), game_version: supported_version(), label: "Mod kit 0.8.0 built on this computer".into(),
                                    features: vec![], packs: vec![], build_key: String::new(), kit_version: String::new(), gun_layout: String::new(), opaque_see_through: false }];
        assert!(build_is_older(&classify("ab", &mine), &mine, app_kit), "the version is read from the label of an older record");
        assert!(!build_is_older(&classify("ab", &mine), &mine, "0.8.0"));
        assert!(!build_is_older(&classify("cd", &mine), &mine, app_kit), "an unknown file is not an update case");
    }

    #[test]
    fn the_update_says_what_is_new_in_one_line() {
        assert_eq!(update_note("0.8.0", "0.9.0"), "Boltgun and Magnum are now in the gun case.");
        assert_eq!(update_note("", "0.9.0"), "Boltgun and Magnum are now in the gun case.");
        assert_eq!(update_note("0.9.0", "0.9.1"), "Gunkata 0.9.1 is in this app.");
    }

    #[test]
    fn known_builds_may_name_their_packs_by_id() {
        let entry: KnownFile = serde_json::from_str(r#"{"sha256": "x", "kind": "patched", "game_version": "1.6.0.2", "label": "l", "features": [],
            "packs": ["gunkata.marines", "someone.else", {"id": "a.b", "version": "1.0.0", "sha256": "c"}]}"#).unwrap();
        assert_eq!(entry.packs.iter().map(|pack| (pack.id.as_str(), pack.builtin)).collect::<Vec<_>>(), [("gunkata.marines", true), ("someone.else", false), ("a.b", false)]);
        assert_eq!(entry.packs[0].sha256, builtin_packs()[0].sha256);
    }
}
