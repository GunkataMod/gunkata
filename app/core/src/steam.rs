//! Pistol Whip on Steam (Windows): finding the player's own copy, checking it, setting Gunkata up in its folder,
//! putting the original files back, and the custom levels the game reads from the Public folder.
//!
//! Everything that touches the system (the registry, the list of running programs, the Public folder) goes through
//! `System`, so the whole of this module runs in tests against a made-up Steam library on any computer. Everything
//! that changes the game's files goes through `Kit`: the mod-kit helper (`HelperKit`), which keeps the backup of the
//! originals beside the game folder and checks every hash. This module only decides what to tell the player.
//!
//! What the app reads of Steam's own files: the library list (`libraryfolders.vdf`: the folder of each library) and
//! the game's install record (`appmanifest_1079800.acf`: `appid`, `installdir`, `buildid`, `StateFlags`). Nothing
//! else of either file is kept, logged or shown: in particular no account name or id (`LastOwner`), which is skipped
//! by the reader and never stored.
use crate::error::{err, io, AppError, Result};
use crate::hashing::sha256_file;
use crate::jobs::{done, Job};
use crate::modkit::{self, Extra, GameFile, Outcome};
use crate::packs::PackRef;
use crate::settings::write_atomic;
use crate::Env;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::time::Duration;

pub const APP_ID: &str = "1079800";
/// The Steam build Gunkata's description was made from (Pistol Whip 1.6.0.3).
pub const BUILD_ID: &str = "26254672";
pub const GAME_VERSION: &str = "1.6.0.3";
/// The mod kit's name for this build of the game (`--platform`).
pub const PLATFORM: &str = "steam-windows-1.6.0.3";
pub const EXE: &str = "Pistol Whip.exe";
pub const DATA: &str = "Pistol Whip_Data";
pub const STEAM_API: &str = "steam_api64.dll";
/// How the game is started: Steam's own link. The app offers it as a button and never starts the game by itself.
pub const LAUNCH_URL: &str = "steam://rungameid/1079800";
/// Steam's own "Verify integrity of game files" for Pistol Whip. Offered as a button when only Steam can put the originals back.
pub const VALIDATE_URL: &str = "steam://validate/1079800";
/// The three files the kit changes, relative to the game folder, with the sha256 each has as Steam installs 1.6.0.3.
pub const FILES: [(&str, &str); 3] = [
    ("Pistol Whip_Data/sharedassets1.assets", "50e83946622ad40f6bed9c84e9363429e7a7ff24b15f91d9115033fc17df53cb"),
    ("Pistol Whip_Data/level1", "1c005085b4c4afceec6a84bd40e6e115aaa04b6f773f8a8ef15d2a7fb6efa84e"),
    ("Pistol Whip_Data/StreamingAssets/Audio/GeneratedSoundBanks/Windows/English(US)/Global.bnk", "74ca3edaa519ccebfdffd4145423bb3a2bd272ee51aa5a9e7db54f027e2cf1cf"),
];
/// The mod.io consent screen the game shows the first time REMIXES is opened on Steam. The app says this where it
/// matters and does nothing about it itself.
pub const MODIO_NOTE: &str = "The first time you open REMIXES on Steam, Pistol Whip asks whether you agree to mod.io (the game's mod service) creating an account for you from your Steam display name, avatar and ID, and to Cloudhead Games' EULA and Privacy Policy. Your levels are listed under Remixes > Local only after you choose I AGREE. That choice is between you and the game: Gunkata does not answer it, and sends nothing to mod.io.";
/// Said on the Setup page until a person has played it (APP-NOTES 0.9.0).
pub const EXPERIMENTAL: &str = "Steam support is new: it has run on Windows, but nobody has played it in a headset yet.";
/// The one sentence for a copy the app does not work with.
pub const ONLY_STEAM: &str = "Gunkata on PC works with a copy of Pistol Whip that Steam installed (version 1.6.0.3).";

// ---------------------------------------------------------------- the system

/// What this module needs from Windows. `RealSystem` asks the system; tests give a made-up one.
pub trait System: Send + Sync {
    /// Steam's own folders as the registry names them (the current user's, then the machine's), in that order.
    fn steam_roots(&self) -> Vec<PathBuf>;
    /// Pistol Whip is running on this computer.
    fn game_running(&self) -> bool;
    /// The Public folder (`%PUBLIC%`, normally `C:\Users\Public`): the game reads custom levels from under it.
    fn public_dir(&self) -> Option<PathBuf>;
}

pub struct RealSystem;

impl System for RealSystem {
    fn steam_roots(&self) -> Vec<PathBuf> {
        let mut roots = Vec::new();
        if cfg!(windows) {
            for (key, value) in [(r"HKCU\Software\Valve\Steam", "SteamPath"), (r"HKLM\SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                                 (r"HKLM\SOFTWARE\Valve\Steam", "InstallPath")] {
                let mut command = crate::platform::command(Path::new("reg"));
                command.args(["query", key, "/v", value]);
                if let Ok(output) = crate::proc::run(&mut command, crate::proc::Limits { timeout: Some(Duration::from_secs(10)), ..Default::default() }) {
                    if let Some(found) = parse_reg_value(&output.stdout, value) {
                        // Steam writes SteamPath with forward slashes ("c:/program files (x86)/steam"): shown as Windows writes paths.
                        roots.push(PathBuf::from(found.replace('/', "\\")));
                    }
                }
            }
            // Steam's default place, for a registry that says nothing (a copied or portable Steam).
            if let Some(programs) = std::env::var_os("ProgramFiles(x86)") {
                roots.push(PathBuf::from(programs).join("Steam"));
            }
        }
        roots
    }

    fn game_running(&self) -> bool {
        if !cfg!(windows) {
            return false;
        }
        let mut command = crate::platform::command(Path::new("tasklist"));
        command.args(["/FI", &format!("IMAGENAME eq {EXE}"), "/FO", "CSV", "/NH"]);
        crate::proc::run(&mut command, crate::proc::Limits { timeout: Some(Duration::from_secs(10)), ..Default::default() })
            .map(|output| tasklist_has(&output.stdout, EXE)).unwrap_or(false)
    }

    fn public_dir(&self) -> Option<PathBuf> {
        std::env::var_os("PUBLIC").filter(|value| !value.is_empty()).map(PathBuf::from)
            .or_else(|| cfg!(windows).then(|| PathBuf::from(r"C:\Users\Public")))
    }
}

/// The value `name` in what `reg query KEY /v NAME` printed: `    SteamPath    REG_SZ    c:/program files (x86)/steam`.
pub fn parse_reg_value(text: &str, name: &str) -> Option<String> {
    text.lines().find_map(|line| {
        let line = line.trim();
        let rest = line.strip_prefix(name)?;
        let rest = rest.trim_start();
        let (kind, value) = rest.split_once(char::is_whitespace)?;
        kind.starts_with("REG_").then(|| value.trim().to_string()).filter(|value| !value.is_empty())
    })
}

/// Whether `tasklist /FO CSV /NH` printed a line for `image`.
pub fn tasklist_has(text: &str, image: &str) -> bool {
    text.lines().any(|line| line.trim().trim_start_matches('"').to_ascii_lowercase().starts_with(&format!("{}\"", image.to_ascii_lowercase())))
}

/// The Steam target is offered only in the Windows app. `GUNKATA_STEAM=1` offers it elsewhere, for development.
pub fn supported() -> bool {
    cfg!(windows) || std::env::var("GUNKATA_STEAM").as_deref() == Ok("1")
}

// ---------------------------------------------------------------- Steam's own files

/// Walk Valve's KeyValues text (`"key" "value"`, `"key" { ... }`, `//` comments) and hand each key with a text
/// value to `found`, with how deep it is (1 inside the outermost block). Blocks are entered and left; nothing
/// is kept here, so a caller keeps only the keys it asks for.
/// What `scan_vdf` hands over for each key with a text value: its depth, the names of the blocks it is in, the key, the value.
pub type VdfVisit<'a> = dyn FnMut(usize, &[String], &str, &str) + 'a;

pub fn scan_vdf(text: &str, found: &mut VdfVisit) {
    let mut chars = text.trim_start_matches('\u{feff}').chars().peekable();
    let mut path: Vec<String> = Vec::new();
    let mut pending: Option<String> = None;
    let token = |chars: &mut std::iter::Peekable<std::str::Chars>| -> String {
        let mut out = String::new();
        while let Some(c) = chars.next() {
            match c {
                '"' => break,
                '\\' => match chars.next() {
                    Some('n') => out.push('\n'),
                    Some('t') => out.push('\t'),
                    Some(other) => out.push(other),
                    None => break,
                },
                other => out.push(other),
            }
        }
        out
    };
    while let Some(c) = chars.next() {
        match c {
            '"' => {
                let word = token(&mut chars);
                match pending.take() {
                    None => pending = Some(word),
                    Some(key) => found(path.len(), &path, &key, &word),
                }
            }
            '{' => {
                path.push(pending.take().unwrap_or_default());
            }
            '}' => {
                pending = None;
                path.pop();
            }
            '/' if chars.peek() == Some(&'/') => {
                for next in chars.by_ref() {
                    if next == '\n' {
                        break;
                    }
                }
            }
            _ => {}
        }
    }
}

/// The library folders `libraryfolders.vdf` lists: `"path"` in each numbered block, or, in the old format, a numbered key whose value is the folder.
pub fn library_paths(text: &str) -> Vec<PathBuf> {
    let mut paths = Vec::new();
    scan_vdf(text, &mut |depth, _, key, value| {
        let old_style = depth == 1 && !key.is_empty() && key.bytes().all(|b| b.is_ascii_digit());
        if (depth == 2 && key.eq_ignore_ascii_case("path")) || old_style {
            paths.push(PathBuf::from(value));
        }
    });
    paths
}

/// What the app reads of the game's install record. Only these four fields are kept.
#[derive(Debug, Clone, Default, PartialEq, Serialize)]
pub struct Manifest {
    pub appid: String,
    pub installdir: String,
    pub buildid: String,
    pub state_flags: u64,
}

pub fn parse_manifest(text: &str) -> Option<Manifest> {
    let mut manifest = Manifest::default();
    let mut flags = String::new();
    scan_vdf(text, &mut |depth, path, key, value| {
        if depth != 1 || !path.first().is_some_and(|name| name.eq_ignore_ascii_case("AppState")) {
            return;
        }
        // Only the fields named here are kept; every other value, the account fields among them, is dropped unread.
        match key.to_ascii_lowercase().as_str() {
            "appid" => manifest.appid = value.to_string(),
            "installdir" => manifest.installdir = value.to_string(),
            "buildid" => manifest.buildid = value.to_string(),
            "stateflags" => flags = value.to_string(),
            _ => {}
        }
    });
    manifest.state_flags = flags.trim().parse().unwrap_or(0);
    (manifest.appid == APP_ID && !manifest.installdir.is_empty()).then_some(manifest)
}

/// Steam's flags for an app that is installed and not being changed: fully installed (4), with nothing pending.
/// Encrypted (8), locked (16) and running (64) are no obstacle; every other bit is Steam at work on it
/// (update required or running, files missing or corrupt, validating, ...).
pub fn steam_settled(flags: u64) -> bool {
    flags & 4 != 0 && flags & !(4 | 8 | 16 | 64) == 0
}

/// One Steam-installed copy of the game, as Steam's files describe it.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Install {
    /// The Steam library the game is in (the folder that holds `steamapps`).
    pub library: PathBuf,
    pub game_dir: PathBuf,
    pub manifest: Manifest,
    /// Found through "Choose folder…" rather than the registry.
    pub chosen: bool,
}

fn same_folder(a: &Path, b: &Path) -> bool {
    let norm = |path: &Path| path.to_string_lossy().replace('\\', "/").trim_end_matches('/').to_ascii_lowercase();
    norm(a) == norm(b)
}

/// The copy of the game in one Steam library, if Steam's record says it is installed there.
pub fn in_library(library: &Path) -> Option<Install> {
    let text = std::fs::read_to_string(library.join("steamapps").join(format!("appmanifest_{APP_ID}.acf"))).ok()?;
    let manifest = parse_manifest(&text)?;
    let game_dir = library.join("steamapps").join("common").join(&manifest.installdir);
    Some(Install { library: library.to_path_buf(), game_dir, manifest, chosen: false })
}

/// Every Steam library on this computer: Steam's own folders and every folder their `libraryfolders.vdf` lists.
pub fn libraries(system: &dyn System) -> Vec<PathBuf> {
    let mut found: Vec<PathBuf> = Vec::new();
    let mut add = |path: PathBuf| {
        if !found.iter().any(|have| same_folder(have, &path)) {
            found.push(path);
        }
    };
    for root in system.steam_roots() {
        let listed = std::fs::read_to_string(root.join("steamapps").join("libraryfolders.vdf")).map(|text| library_paths(&text)).unwrap_or_default();
        add(root);
        for path in listed {
            add(path);
        }
    }
    found
}

/// Every copy of the game Steam knows of here.
pub fn find(system: &dyn System) -> Vec<Install> {
    libraries(system).iter().filter_map(|library| in_library(library)).collect()
}

/// A folder the person chose: the game folder itself, or a Steam library. It counts only when Steam's own
/// record beside it says the game is installed in exactly that folder.
pub fn from_chosen(folder: &Path) -> Result<Install> {
    let refuse = || err("not_steam_copy", ONLY_STEAM,
        "That folder is not a Pistol Whip folder inside a Steam library. In Steam: right-click Pistol Whip, Manage, Browse local files: that is the folder to choose. Or leave it to the app to find.");
    if let Some(mut install) = in_library(folder) {
        install.chosen = true;
        return Ok(install);
    }
    // <library>/steamapps/common/<game>
    let common = folder.parent().ok_or_else(refuse)?;
    let steamapps = common.parent().ok_or_else(refuse)?;
    let library = steamapps.parent().ok_or_else(refuse)?;
    let names_match = common.file_name().is_some_and(|name| name.eq_ignore_ascii_case("common")) && steamapps.file_name().is_some_and(|name| name.eq_ignore_ascii_case("steamapps"));
    let mut install = in_library(library).filter(|install| names_match && same_folder(&install.game_dir, folder)).ok_or_else(refuse)?;
    install.chosen = true;
    Ok(install)
}

/// The install to use: the folder the person chose (Settings), else the first copy Steam lists.
pub fn locate(env: &Env, system: &dyn System) -> Result<Option<Install>> {
    let chosen = env.settings.steam_game_dir.trim();
    if !chosen.is_empty() {
        return from_chosen(Path::new(chosen)).map(Some);
    }
    Ok(find(system).into_iter().next())
}

// ---------------------------------------------------------------- is it a copy Gunkata works with

/// `steam_api64.dll`, where a Steam build of a Unity game has it.
pub fn steam_api_present(game_dir: &Path) -> bool {
    [game_dir.join(STEAM_API), game_dir.join(DATA).join("Plugins").join(STEAM_API), game_dir.join(DATA).join("Plugins").join("x86_64").join(STEAM_API)]
        .iter().any(|path| path.is_file())
}

/// Where the kit keeps the original files: beside the game folder, never inside it (Steam's "Verify" only looks inside).
pub fn backup_dir(game_dir: &Path) -> PathBuf {
    PathBuf::from(format!("{}.gunkata-backup", game_dir.to_string_lossy().trim_end_matches(['/', '\\'])))
}

pub fn file_path(game_dir: &Path, relative: &str) -> PathBuf {
    relative.split('/').fold(game_dir.to_path_buf(), |path, part| path.join(part))
}

/// Refuse a copy that is not one Steam installed and finished installing. Nothing is read beyond Steam's record and the folder.
pub fn eligible(install: &Install) -> Result<()> {
    let game = &install.game_dir;
    if !game.is_dir() || !game.join(EXE).is_file() || !game.join(DATA).is_dir() {
        return Err(err("not_installed", "Steam lists Pistol Whip, but the game's folder is not complete.",
                       "In Steam, install Pistol Whip (or right-click it, Properties, Installed Files, \"Verify integrity of game files\"), then press \"Check again\". Nothing was changed."));
    }
    if !steam_api_present(game) {
        return Err(err("not_steam_copy", ONLY_STEAM,
                       "This folder does not have Steam's part of the game, so it is not a copy Steam installed. Install Pistol Whip from your Steam library. Nothing was changed."));
    }
    if !steam_settled(install.manifest.state_flags) {
        return Err(err("steam_busy", "Steam has not finished with Pistol Whip yet: it is installing, updating or checking it.",
                       "Open Steam and let it finish (the game's page shows how far it is), then press \"Check again\". Nothing was changed."));
    }
    Ok(())
}

// ---------------------------------------------------------------- what the app remembers

/// A Gunkata build in a game folder, as the helper reported it after setting it up.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Build {
    /// sha256 of each changed file as it is in the game folder now, by path relative to the folder.
    pub files: BTreeMap<String, String>,
    pub kit_version: String,
    pub features: Vec<String>,
    pub packs: Vec<PackRef>,
    pub build_key: String,
    /// "gun-case" from kit 0.9.0; "pistol-swap" before. "" when not said.
    pub gun_layout: String,
    /// Built with `--opaque-see-through` (Settings, "Draw see-through materials solid"). Not written when off.
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub opaque_see_through: bool,
}

impl Build {
    fn digest(&self) -> String {
        crate::hashing::sha256_bytes(self.files.iter().map(|(path, hash)| format!("{path} {hash}\n")).collect::<String>().as_bytes())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Record {
    /// Builds this app set up on this computer (newest last).
    pub builds: Vec<Build>,
    /// Gunkata was set up on the game in this folder, and not taken off by "Restore original game".
    pub installed_in: String,
    /// A setup or restore was started and has not been seen to finish.
    pub working: String,
    /// The person has been told about the game's mod.io screen after a first level was installed.
    pub first_level_sent: bool,
}

pub fn folder(data: &Path) -> PathBuf {
    data.join("steam")
}

pub fn load_record(data: &Path) -> Record {
    std::fs::read_to_string(folder(data).join("record.json")).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

pub fn save_record(data: &Path, record: &Record) -> Result<()> {
    std::fs::create_dir_all(folder(data)).map_err(|error| io("Could not create the Steam folder", error))?;
    write_atomic(&folder(data).join("record.json"), serde_json::to_string_pretty(record).expect("serialise").as_bytes())
}

/// sha256 of a file, remembered until its size or date changes: the three files are 130 MB together.
fn hash(data: &Path, path: &Path) -> Result<String> {
    let meta = std::fs::metadata(path).map_err(|error| io(&format!("Could not read {}", path.display()), error))?;
    let stamp = meta.modified().ok().and_then(|time| time.duration_since(std::time::UNIX_EPOCH).ok()).map(|time| time.as_nanos()).unwrap_or(0);
    let key = format!("{}|{}|{}", path.display(), meta.len(), stamp);
    let cache_file = folder(data).join("hashes.json");
    let mut cache: BTreeMap<String, String> = std::fs::read_to_string(&cache_file).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default();
    if let Some(found) = cache.get(&key) {
        return Ok(found.clone());
    }
    let digest = sha256_file(path)?;
    let prefix = format!("{}|", path.display());
    cache.retain(|entry, _| !entry.starts_with(&prefix));
    cache.insert(key, digest.clone());
    std::fs::create_dir_all(folder(data)).map_err(|error| io("Could not create the Steam folder", error))?;
    let _ = write_atomic(&cache_file, serde_json::to_string(&cache).expect("serialise").as_bytes());
    Ok(digest)
}

/// The three files' sha256 now; a missing file is "".
pub fn current_files(data: &Path, game_dir: &Path) -> Result<BTreeMap<String, String>> {
    let mut files = BTreeMap::new();
    for (relative, _) in FILES {
        let path = file_path(game_dir, relative);
        files.insert(relative.to_string(), if path.is_file() { hash(data, &path)? } else { String::new() });
    }
    Ok(files)
}

// ---------------------------------------------------------------- the mod kit

/// What the helper says it is.
#[derive(Debug, Clone, Default, Serialize)]
pub struct KitInfo {
    pub kit_version: String,
    /// The helper lists this build of the game among the ones it can patch. (A helper that names no platforms is believed.)
    pub steam: bool,
}

/// The mod kit, as far as Steam goes. `HelperKit` is the helper program; tests have their own.
pub trait Kit {
    fn info(&self) -> Result<KitInfo>;
    /// The sha256 each of the three files has as Steam installs the supported version (`FILES`).
    fn originals(&self) -> Vec<(String, String)> {
        FILES.iter().map(|(path, sha)| (path.to_string(), sha.to_string())).collect()
    }
    /// The helper's own reading of a game folder, when it can give one (`Ok(None)`: it cannot).
    fn status(&self, game_dir: &Path) -> Result<Option<serde_json::Value>>;
    /// Back up the originals (beside the game folder), build and install the patch with the kit's own packs and `extra`.
    fn patch(&self, game_dir: &Path, work: &Path, extra: &Extra, job: &Job) -> Result<serde_json::Value>;
    fn restore(&self, game_dir: &Path, job: &Job) -> Result<serde_json::Value>;
    /// Read the game's enemy sequences into `out` (the shape of the Quest cache).
    fn sequences(&self, game_dir: &Path, out: &Path, job: &Job) -> Result<()>;
}

/// The bundled helper (or the one Settings names), run with `--platform steam-windows-1.6.0.3`.
pub struct HelperKit<'a> {
    pub env: &'a Env,
}

/// The helper's command line for one Steam command: in one place, so the app follows the kit's CLI here only.
pub fn kit_args(command: &str, game_dir: &Path, rest: &[&std::ffi::OsStr]) -> Vec<std::ffi::OsString> {
    let mut args: Vec<std::ffi::OsString> = vec!["--platform".into(), PLATFORM.into(), command.into(), game_dir.as_os_str().to_owned()];
    args.extend(rest.iter().map(|arg| arg.to_os_string()));
    args
}

fn pack_args(extra: &Extra) -> Vec<std::ffi::OsString> {
    let mut args: Vec<std::ffi::OsString> = Vec::new();
    if !extra.folders.is_empty() {
        args.push("--packs".into());
        args.push("builtin".into());
        args.extend(extra.folders.iter().map(|folder| folder.as_os_str().to_owned()));
    }
    args
}

impl HelperKit<'_> {
    fn run(&self, args: &[std::ffi::OsString], job: Option<&Job>, timeout: Duration) -> Result<serde_json::Value> {
        let refs: Vec<&std::ffi::OsStr> = args.iter().map(|arg| arg.as_os_str()).collect();
        let note = |line: &str| if let Some(job) = job { if modkit::stage_line(line) { job.note(line) } };
        modkit::run_helper(self.env, &refs, timeout, job.map(|job| job.cancel_flag()), &note).map_err(steam_refusal)
    }
}

/// What the helper said about itself, by the helper's path: it does not change while the app runs, and a frozen
/// helper takes a moment to start on Windows.
static KIT_INFO: std::sync::Mutex<Option<(String, KitInfo)>> = std::sync::Mutex::new(None);

impl HelperKit<'_> {
    fn ask_info(&self) -> Result<KitInfo> {
        let result = modkit::run_helper(self.env, &["version".as_ref()], Duration::from_secs(60), None, &|_| {})?;
        let steam = match result["platforms"].as_array() {
            Some(list) => list.iter().any(|entry| entry["id"].as_str() == Some(PLATFORM) && entry["status"].as_str().is_none_or(|status| status == "supported")),
            None => true,
        };
        Ok(KitInfo { kit_version: result["kit_version"].as_str().unwrap_or("").to_string(), steam })
    }
}

impl Kit for HelperKit<'_> {
    fn info(&self) -> Result<KitInfo> {
        let key = self.env.settings.modkit_helper.clone();
        if let Some((have, info)) = KIT_INFO.lock().unwrap().as_ref() {
            if *have == key {
                return Ok(info.clone());
            }
        }
        let info = self.ask_info()?;
        *KIT_INFO.lock().unwrap() = Some((key, info.clone()));
        Ok(info)
    }

    fn status(&self, game_dir: &Path) -> Result<Option<serde_json::Value>> {
        Ok(self.run(&kit_args("status", game_dir, &[]), None, Duration::from_secs(600)).ok())
    }

    fn patch(&self, game_dir: &Path, work: &Path, extra: &Extra, job: &Job) -> Result<serde_json::Value> {
        let mut rest: Vec<std::ffi::OsString> = vec!["--work".into(), work.as_os_str().to_owned()];
        rest.extend(pack_args(extra));
        // Settings, "Draw see-through materials solid". Off: the arguments are exactly what they always were.
        if self.env.settings.opaque_see_through {
            rest.push("--opaque-see-through".into());
        }
        let refs: Vec<&std::ffi::OsStr> = rest.iter().map(|arg| arg.as_os_str()).collect();
        self.run(&kit_args("patch", game_dir, &refs), Some(job), Duration::from_secs(2 * 3600))
    }

    fn restore(&self, game_dir: &Path, job: &Job) -> Result<serde_json::Value> {
        self.run(&kit_args("restore", game_dir, &[]), Some(job), Duration::from_secs(3600))
    }

    fn sequences(&self, game_dir: &Path, out: &Path, job: &Job) -> Result<()> {
        self.run(&kit_args("sequences", game_dir, &[out.as_os_str()]), Some(job), Duration::from_secs(1800)).map(|_| ())
    }
}

/// The helper's refusals, said for a game folder on this PC rather than a headset.
fn steam_refusal(mut error: AppError) -> AppError {
    let lower = error.message.to_ascii_lowercase();
    if ["patcher_game_running", "patcher_in_use"].contains(&error.code.as_str()) || lower.contains("being used by another process") {
        return running_error();
    }
    // The kit's own sentence already says it; the hint does not repeat it.
    let said = error.message.contains("Nothing was changed");
    error.hint = match error.code.as_str() {
        "patcher_backup_damaged" => "Nothing was changed, and the backup was left as it is. In Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\" puts the originals back.".into(),
        "patcher_no_backup" => "Nothing was changed. In Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\" puts the originals back; then set Gunkata up again.".into(),
        "patcher_disabled" => "This copy of the app cannot change the Steam game. Look for an update of the app (Settings, Updates). Nothing was changed.".into(),
        "patcher_not_original" => "Nothing was changed. These are not the files Steam installed. In Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\". Steam puts the originals back; then set Gunkata up again.".into(),
        "patcher_no_space" => "Free some space on this computer (about 2 GB) and try again. Nothing was changed.".into(),
        _ => "Your game's files are as they were, or the patcher put them back. Try again; if it repeats, \"Verify integrity of game files\" in Steam puts the originals back.".into(),
    };
    if said {
        error.hint = error.hint.replace("Nothing was changed. ", "").replace(" Nothing was changed.", "");
    }
    error
}

fn running_error() -> AppError {
    err("game_running", "Pistol Whip is running.",
        "Close Pistol Whip (in the headset, or quit it in Steam), then press \"Close Pistol Whip and try again\". Gunkata never closes the game itself. Nothing was changed.")
}

/// A dotted version as numbers, for "is this older".
pub fn older(have: &str, than: &str) -> bool {
    let parts = |text: &str| text.split(['.', '-']).map(|part| part.parse::<u64>().unwrap_or(0)).collect::<Vec<_>>();
    !have.is_empty() && !than.is_empty() && parts(have) < parts(than)
}

// ---------------------------------------------------------------- status

/// Everything the window shows about Gunkata on the Steam copy of the game.
#[derive(Debug, Clone, Serialize, Default)]
pub struct Status {
    /// The Steam target is offered here (the Windows app).
    pub supported: bool,
    /// A Steam copy of Pistol Whip was found.
    pub found: bool,
    /// "not_found", "not_eligible", "steam_busy", "wrong_version", "unknown", "files_missing", "not_set_up",
    /// "restored_by_steam", "interrupted", "set_up" or "update_available".
    pub state: String,
    /// A short label ("Set up"), a sentence, and what to do.
    pub title: String,
    pub message: String,
    pub hint: String,
    /// Pistol Whip is running now: setup, restore and removing levels wait until it is closed.
    pub running: bool,
    pub can_setup: bool,
    pub can_restore: bool,
    /// The details, shown only when the person opens them.
    pub game_dir: String,
    pub library: String,
    pub build_id: String,
    pub chosen: bool,
    pub game_version: String,
    pub sideloads: String,
    pub kit_version: String,
    pub app_kit_version: String,
    pub update_note: String,
    pub features: Vec<String>,
    pub packs: Vec<PackRef>,
    pub patcher_found: bool,
    pub patcher_problem: String,
    pub kit_features: Vec<String>,
    pub modio_note: String,
    /// Steam support is experimental: one plain sentence the Setup page shows.
    pub experimental: String,
    /// Gunkata's files are on the game without the backup the kit makes (copied in by hand, as the 0.8 instructions
    /// said): nothing can be set up again or restored from here until Steam puts the originals back.
    pub needs_steam_verify: bool,
}

impl Status {
    fn set(&mut self, state: &str, title: &str, message: impl Into<String>, hint: impl Into<String>) {
        self.state = state.into();
        self.title = title.into();
        self.message = message.into();
        self.hint = hint.into();
    }

    /// The game, as the setup and install code compare it with a level (the same shape as a Quest game file).
    pub fn game_file(&self) -> GameFile {
        let patched = self.state == "set_up" || self.state == "update_available";
        GameFile { kind: if patched { "patched" } else if self.state == "not_set_up" || self.state == "restored_by_steam" { "stock" } else { "unknown" }.into(),
                   sha256: String::new(), label: if patched { format!("Gunkata {}", self.kit_version) } else { self.title.clone() },
                   features: self.features.clone(), packs: self.packs.clone(), build_key: String::new() }
    }
}

/// Where custom levels go: `<Public>\PistolWhip\Sideloads`, with `zip` (copied there) and `mix` (imported by the game).
pub fn sideloads(system: &dyn System) -> Option<PathBuf> {
    system.public_dir().map(|public| public.join("PistolWhip").join("Sideloads"))
}

/// The builds known_builds.json lists for the Steam game (with the kit's own packs).
fn bundled_builds() -> Vec<Build> {
    modkit::folder_builds(PLATFORM).iter().map(|entry| {
        let ids: Vec<String> = serde_json::from_value(entry["packs"].clone()).unwrap_or_default();
        let packs = modkit::builtin_packs().into_iter().filter(|pack| ids.contains(&pack.id))
            .map(|pack| PackRef { builtin: true, id: pack.id, version: pack.version, sha256: pack.sha256, ..Default::default() }).collect();
        Build { files: replaced(&entry["files"]), kit_version: entry["kit_version"].as_str().unwrap_or("").to_string(), features: modkit::kit_features(), packs, build_key: String::new(),
                gun_layout: entry["gun_layout"].as_str().unwrap_or("").to_string(), opaque_see_through: false }
    }).collect()
}

/// The three files' hashes from a helper's answer (`installed`: the files it replaced, else `files`).
fn replaced(value: &serde_json::Value) -> BTreeMap<String, String> {
    files_from(value).into_iter().filter(|(path, _)| FILES.iter().any(|(known, _)| known == path)).collect()
}

/// The build on the game, if every changed file is one this app set up, one the kit lists, or one the helper says the kit made.
fn known_build(env: &Env, kit: &dyn Kit, game_dir: &Path, files: &BTreeMap<String, String>, record: &mut Record) -> Option<Build> {
    if let Some(build) = record.builds.iter().rev().find(|build| &build.files == files) {
        return Some(build.clone());
    }
    if let Some(build) = bundled_builds().into_iter().find(|build| &build.files == files) {
        return Some(build);
    }
    // Set up by another copy of the app, or its records were lost: the helper reads the files itself.
    let answer = kit.status(game_dir).ok().flatten()?;
    if answer["state"].as_str() != Some("patched") {
        return None;
    }
    let build = Build { files: files.clone(), kit_version: answer["kit_version"].as_str().or_else(|| answer["kit"].as_str()).unwrap_or("").to_string(),
                        features: serde_json::from_value(answer["features"].clone()).unwrap_or_default(),
                        packs: packs_of(&answer["packs"]), build_key: answer["build_key"].as_str().unwrap_or("").to_string(),
                        gun_layout: answer["gun_layout"].as_str().unwrap_or("").to_string(), opaque_see_through: modkit::opaque_in(&answer) };
    record.builds.push(build.clone());
    let _ = save_record(&env.data, record);
    Some(build)
}

fn packs_of(value: &serde_json::Value) -> Vec<PackRef> {
    value.as_array().map(|list| list.iter().map(PackRef::from_helper).collect()).unwrap_or_default()
}

/// What the kit's newer version brings, in one line, for "Update available: …".
pub fn update_note(from: &str, to: &str) -> String {
    modkit::update_note(from, to)
}

pub fn status(env: &Env, system: &dyn System, kit: &dyn Kit) -> Result<Status> {
    let mut status = Status { supported: supported(), modio_note: MODIO_NOTE.into(), kit_features: modkit::kit_features(), experimental: EXPERIMENTAL.into(), ..Default::default() };
    status.sideloads = sideloads(system).map(|path| path.to_string_lossy().to_string()).unwrap_or_default();
    let install = match locate(env, system) {
        Ok(Some(install)) => install,
        Ok(None) => {
            status.set("not_found", "Not found", "Pistol Whip was not found in your Steam libraries.",
                       "Install it in Steam and start it once. If it is installed somewhere the app does not look, choose its folder (in Steam: right-click Pistol Whip, Manage, Browse local files).");
            return Ok(status);
        }
        Err(error) => {
            status.set("not_eligible", "Not a Steam copy", error.message, error.hint);
            return Ok(status);
        }
    };
    status.found = true;
    status.game_dir = install.game_dir.to_string_lossy().to_string();
    status.library = install.library.to_string_lossy().to_string();
    status.build_id = install.manifest.buildid.clone();
    status.chosen = install.chosen;
    status.running = system.game_running();
    let kit_info = kit.info();
    status.patcher_found = kit_info.as_ref().is_ok_and(|info| info.steam);
    status.patcher_problem = match &kit_info {
        Ok(info) if !info.steam => "The mod kit in this copy of the app cannot set up the Steam game yet. Look for an update of the app (Settings, Updates).".into(),
        Ok(_) => String::new(),
        Err(error) => error.message.clone(),
    };
    status.app_kit_version = kit_info.as_ref().map(|info| info.kit_version.clone()).unwrap_or_default();
    if let Err(error) = eligible(&install) {
        let state = if error.code == "steam_busy" { "steam_busy" } else { "not_eligible" };
        status.set(state, if state == "steam_busy" { "Steam is busy" } else { "Not a Steam copy" }, error.message, error.hint);
        return Ok(status);
    }
    let files = current_files(&env.data, &install.game_dir)?;
    let mut record = load_record(&env.data);
    let here = install.game_dir.to_string_lossy().to_string();
    let originals = kit.originals();
    let original = |relative: &str, hash: &str| originals.iter().any(|(path, sha)| path == relative && sha == hash);
    let all_original = files.iter().all(|(path, hash)| original(path, hash));
    let missing = files.values().any(String::is_empty);
    if all_original {
        status.game_version = GAME_VERSION.into();
        status.can_setup = status.patcher_found;
        if record.installed_in == here {
            // Gunkata was on this game and the originals are back without "Restore": Steam verified or updated it. (A
            // setup that failed since does not change that: it leaves the originals as it found them.)
            status.set("restored_by_steam", "Steam restored your game files",
                       "Steam restored your game files, so Gunkata is no longer on your game. (Steam does that when it updates the game or verifies its files.)",
                       "Press \"Set up Gunkata\" to set it up again. Your levels are still installed and work again once it is.");
        } else if record.working == here {
            // A setup that stopped with the originals in place (before it changed anything, or rolled back).
            status.set("not_set_up", "Not set up", "Your game has its original files: the last setup did not finish, and nothing of it was left behind.",
                       "Press \"Set up Gunkata\" whenever you like.");
        } else {
            status.set("not_set_up", "Not set up yet", "Your game has its original files: Gunkata is not set up on it yet.",
                       "Press \"Set up Gunkata\". It takes a minute or two, and \"Restore original game\" undoes it at any time (so does \"Verify integrity of game files\" in Steam).");
        }
        return Ok(status);
    }
    if let Some(build) = (!missing).then(|| known_build(env, kit, &install.game_dir, &files, &mut record)).flatten() {
        status.game_version = GAME_VERSION.into();
        status.kit_version = build.kit_version.clone();
        status.features = build.features.clone();
        status.packs = build.packs.clone();
        // Restoring needs the originals the kit kept beside the game folder (a build copied in by hand has none: Steam's "Verify" is the way back then).
        status.can_restore = status.patcher_found && backup_dir(&install.game_dir).is_dir();
        status.can_setup = status.patcher_found;
        if record.installed_in != here {
            record.installed_in = here.clone();
            let _ = save_record(&env.data, &record);
        }
        let lacking = modkit::kit_features().iter().any(|feature| !build.features.contains(feature));
        let other_layout = !build.gun_layout.is_empty() && build.gun_layout != "gun-case";
        // Set up with the other choice of "Draw see-through materials solid": it needs setting up again.
        let solid = modkit::solid_choice_changed(build.opaque_see_through, &env.settings);
        if !backup_dir(&install.game_dir).is_dir() {
            // Known Gunkata files, but not put there by the kit: no saved originals to build from or to restore.
            status.can_setup = false;
            status.can_restore = false;
            status.needs_steam_verify = true;
            let newer_kit = older(&build.kit_version, &status.app_kit_version) || lacking || other_layout;
            let older_build = newer_kit || solid;
            status.update_note = if newer_kit { modkit::update_note_for(&build.kit_version, &status.app_kit_version, &build.gun_layout) }
                                 else if solid { modkit::SOLID_NOTE.into() } else { String::new() };
            status.set(if older_build { "update_available" } else { "set_up" }, if older_build { "Update available" } else { "Set up (copied in by hand)" },
                       if older_build { format!("Update available: {} Your game has Gunkata {} copied in by hand, without the backup of your original files that this app makes.", status.update_note, build.kit_version) }
                       else { format!("Your game has Gunkata {} copied in by hand, without the backup of your original files that this app makes. Levels can be installed.", build.kit_version) },
                       "To update or undo it, Steam first puts the original files back: press \"Let Steam verify the game files\" (or in Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\"). Then press \"Set up Gunkata\".");
            return Ok(status);
        }
        let newer_kit = older(&build.kit_version, &status.app_kit_version) || lacking || other_layout;
        if status.patcher_found && (newer_kit || solid) {
            status.update_note = if newer_kit { modkit::update_note_for(&build.kit_version, &status.app_kit_version, &build.gun_layout) } else { modkit::SOLID_NOTE.into() };
            status.set("update_available", "Update available", format!("Update available: {}", status.update_note),
                       format!("{} Press \"Update Gunkata\": it takes a minute or two.", if newer_kit { modkit::UPDATE_DETAIL } else { modkit::SOLID_DETAIL }));
        } else {
            status.set("set_up", "Set up", "Gunkata is set up on your game.", "Install levels from the Library.");
        }
        return Ok(status);
    }
    // Some files are Gunkata's and some the originals: a setup or restore was cut off.
    let ours = record.builds.iter().any(|build| files.iter().all(|(path, hash)| original(path, hash) || build.files.get(path) == Some(hash)));
    // (While a setup or restore of this app is in progress, a file may already have a hash nobody recorded yet.)
    let accounted = files.iter().all(|(path, hash)| hash.is_empty() || original(path, hash) || record.builds.iter().any(|build| build.files.get(path) == Some(hash)));
    if record.working == here || (ours && accounted) {
        status.game_version = GAME_VERSION.into();
        status.can_setup = status.patcher_found;
        status.can_restore = status.patcher_found;
        status.set("interrupted", "Setup did not finish", "The last setup or restore did not finish, so your game is part original and part Gunkata.",
                   "Press \"Set up Gunkata\" to finish it, or \"Restore original game\" to go back. Either one carries on from where it stopped. Pistol Whip may not start until then.");
        return Ok(status);
    }
    if missing {
        status.set("files_missing", "Files missing", "Some of the game's files are missing.",
                   "In Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\". Then press \"Check again\". Nothing was changed.");
        return Ok(status);
    }
    if install.manifest.buildid != BUILD_ID {
        let newer = install.manifest.buildid.parse::<u64>().unwrap_or(0) > BUILD_ID.parse::<u64>().unwrap_or(0);
        status.set("wrong_version", "Another game version",
                   format!("Gunkata supports Pistol Whip {GAME_VERSION} on Steam; yours is a different version (Steam build {}).", install.manifest.buildid),
                   if newer { "Your game is newer than this Gunkata knows. Look for an update of the app (Settings, Updates). Nothing was changed." }
                   else { "Update the game in Steam (Steam does it by itself when it is running and the game is not), then press \"Check again\". Nothing was changed." });
        return Ok(status);
    }
    status.set("unknown", "Changed by something else",
               "Your game's files are not the ones Steam installed, nor ones Gunkata made: another tool changed them.",
               "In Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\". Steam puts the originals back; then press \"Check again\". Nothing was changed.");
    Ok(status)
}

// ---------------------------------------------------------------- setting up and restoring

pub const SETUP_STEPS: [&str; 3] = ["Check your game", "Set Gunkata up in your game's files", "Check the game's files"];
pub const SYNC_STEPS: [&str; 2] = ["Checking your game and what its levels need", "Setting Gunkata up again with them"];
pub const RESTORE_STEPS: [&str; 3] = ["Check your game", "Put your original files back", "Check the game's files"];

fn check_for_work(env: &Env, system: &dyn System, kit: &dyn Kit, restoring: bool) -> Result<(Install, Status)> {
    let status = status(env, system, kit)?;
    if !status.found {
        return Err(err("steam_not_found", status.message, status.hint));
    }
    match status.state.as_str() {
        "not_eligible" | "steam_busy" | "wrong_version" | "unknown" | "files_missing" => return Err(err(&status.state, status.message, status.hint)),
        _ => {}
    }
    if !status.patcher_found {
        return Err(err("no_patcher", "The mod kit in this copy of the app cannot work on the Steam game.", status.patcher_problem.clone()));
    }
    if restoring && (status.state == "not_set_up" || status.state == "restored_by_steam") {
        return Err(err("already_stock", "Your game already has its original files.", "There is nothing to restore."));
    }
    if system.game_running() {
        return Err(running_error());
    }
    let install = locate(env, system)?.ok_or_else(|| err("steam_not_found", "Pistol Whip was not found in your Steam libraries.", ""))?;
    Ok((install, status))
}

fn files_from(value: &serde_json::Value) -> BTreeMap<String, String> {
    value.as_object().map(|map| map.iter().filter_map(|(path, entry)| {
        entry.as_str().or_else(|| entry["sha256"].as_str()).map(|hash| (path.replace('\\', "/"), hash.to_string()))
    }).collect()).unwrap_or_default()
}

fn outcome_file(build: &Build) -> GameFile {
    GameFile { kind: "patched".into(), sha256: build.digest(), label: format!("Gunkata {} on Steam", build.kit_version).replace("  ", " "),
               features: build.features.clone(), packs: build.packs.clone(), build_key: build.build_key.clone() }
}

/// Back up, patch and check, as one piece of work: the heart of `setup`, and of a level install that brings new
/// enemies (`extra`). The app's record is only written once the files check out.
pub fn apply(env: &Env, kit: &dyn Kit, install: &Install, job: &Job, extra: &Extra) -> Result<Build> {
    let here = install.game_dir.to_string_lossy().to_string();
    let work = folder(&env.data).join("work");
    std::fs::create_dir_all(&work).map_err(|error| io("Could not create the work folder", error))?;
    let mut record = load_record(&env.data);
    record.working = here.clone();
    save_record(&env.data, &record)?;
    let result = kit.patch(&install.game_dir, &work, extra, job)?;
    let answer = if result["installed"].is_object() { &result["installed"] } else { &result["files"] };
    let build = Build { files: replaced(answer), kit_version: result["kit_version"].as_str().unwrap_or("").to_string(),
                        features: serde_json::from_value(result["features"].clone()).unwrap_or_default(), packs: packs_of(&result["packs"]),
                        build_key: result["build_key"].as_str().unwrap_or("").to_string(), gun_layout: result["gun_layout"].as_str().unwrap_or("").to_string(),
                        // What was asked for; the kit's own record says so too when it reports its options.
                        opaque_see_through: env.settings.opaque_see_through || modkit::opaque_in(&result) };
    if let Some(missing) = extra.refs.iter().find(|pack| !build.packs.iter().any(|have| have.sha256 == pack.sha256)) {
        return Err(err("patcher_failed", format!("The patcher did not put the enemy pack \"{}\" into your game.", missing.label()),
                       "Your game's files were checked by the patcher. Update the app and try again."));
    }
    job.note("Checking the game's files");
    let now = current_files(&env.data, &install.game_dir)?;
    let changed = FILES.iter().any(|(path, _)| build.files.get(*path).is_none_or(|hash| now.get(*path) != Some(hash)));
    if changed {
        return Err(err("hash_mismatch", "The game's files are not what the patcher reported writing.",
                       "Press \"Set up Gunkata\" again; it carries on from where it stopped. If it repeats, \"Verify integrity of game files\" in Steam puts the originals back."));
    }
    let mut record = load_record(&env.data);
    record.builds.retain(|known| known.files != build.files);
    record.builds.push(build.clone());
    record.installed_in = here;
    record.working = String::new();
    save_record(&env.data, &record)?;
    let _ = std::fs::remove_dir_all(&work);
    Ok(build)
}

/// Set Gunkata up on the Steam copy (or again, with `extra` packs). Safe to run again after a cancel or a crash:
/// the helper finishes or rolls back what was cut off.
pub fn setup(env: &Env, system: &dyn System, kit: &dyn Kit, job: &mut Job, extra: &Extra) -> Result<Outcome> {
    let (install, _) = job.step(|_| {
        let found = check_for_work(env, system, kit, false)?;
        let detail = format!("Pistol Whip {GAME_VERSION} from Steam. {}", found.1.title);
        done(found, detail)
    })?;
    let build = job.step(|job| {
        let build = apply(env, kit, &install, job, extra)?;
        done(build, "Done. Your original files are kept beside the game folder.")
    })?;
    job.step(|_| {
        let now = current_files(&env.data, &install.game_dir)?;
        if FILES.iter().any(|(path, _)| build.files.get(*path) != now.get(*path)) {
            return Err(err("hash_mismatch", "The game's files changed after they were checked.",
                           "Make sure nothing else is changing the game (Steam verifying it, another tool), then press \"Set up Gunkata\" again."));
        }
        done((), "Every file checked.")
    })?;
    Ok(Outcome { file: outcome_file(&build), message: format!("Gunkata is set up on your game. Install a level from the Library, then start Pistol Whip from Steam. {}", modkit::GUN_CASE_TIP), needs_pack: Vec::new() })
}

/// Set up again with what the levels installed on Steam need (`packs::for_patch_at`), as "Set up Gunkata" does on a
/// game that has levels with their own enemies: patching again keeps them.
pub fn setup_keeping(env: &Env, system: &dyn System, kit: &dyn Kit, job: &mut Job, without_missing: bool) -> Result<Outcome> {
    let present: Vec<String> = list_levels(system).unwrap_or_default().iter().map(|level| crate::packs::level_key(&level.name)).collect();
    let plan = crate::packs::for_patch_at(env, RECORD_KEY, &present, without_missing)?;
    let mut outcome = setup(env, system, kit, job, &plan.extra)?;
    crate::packs::mark_needing_at(&env.data, RECORD_KEY, &plan.left_out)?;
    if !plan.left_out.is_empty() {
        outcome.needs_pack = plan.left_out.iter().map(|(_, title)| title.clone()).collect();
        outcome.message = format!("Gunkata is set up, without the enemies of {}. Install {} again from the library to add them.",
                                  outcome.needs_pack.iter().map(|title| format!("\"{title}\"")).collect::<Vec<_>>().join(", "),
                                  if outcome.needs_pack.len() == 1 { "that level" } else { "those levels" });
    }
    Ok(outcome)
}

/// Build again with exactly the packs the installed levels need: how unused enemies are taken out on Steam.
pub fn sync_packs(env: &Env, system: &dyn System, kit: &dyn Kit, job: &mut Job) -> Result<Outcome> {
    use crate::packs;
    let (install, extra, status) = job.step(|_| {
        let (install, status) = check_for_work(env, system, kit, false)?;
        let present: Vec<String> = list_levels(system)?.iter().map(|level| packs::level_key(&level.name)).collect();
        let records = packs::reconcile_at(&env.data, RECORD_KEY, &present)?;
        let extra = packs::wanted(env, &records, &[], "", &[], false)?;
        let detail = if extra.refs.is_empty() { "No installed level needs enemies of its own.".to_string() }
                     else { format!("Needed: {}.", extra.refs.iter().map(PackRef::label).collect::<Vec<_>>().join(", ")) };
        done((install, extra, status), detail)
    })?;
    let file = job.step(|job| {
        let have: Vec<&str> = status.packs.iter().filter(|pack| !packs::is_builtin(&pack.sha256)).map(|pack| pack.sha256.as_str()).collect();
        if (status.state == "set_up" || status.state == "update_available") && have.len() == extra.refs.len() && extra.refs.iter().all(|pack| have.contains(&pack.sha256.as_str())) {
            return crate::jobs::skipped(status.game_file(), "Your game already holds exactly these.");
        }
        let build = apply(env, kit, &install, job, &extra)?;
        done(outcome_file(&build), "Done.")
    })?;
    Ok(Outcome { file, message: "Gunkata was set up again with the enemies your levels need. Start Pistol Whip from Steam.".into(), needs_pack: Vec::new() })
}

pub fn restore(env: &Env, system: &dyn System, kit: &dyn Kit, job: &mut Job) -> Result<Outcome> {
    let (install, _) = job.step(|_| {
        let found = check_for_work(env, system, kit, true)?;
        done(found, "")
    })?;
    let here = install.game_dir.to_string_lossy().to_string();
    job.step(|job| {
        let mut record = load_record(&env.data);
        record.working = here.clone();
        save_record(&env.data, &record)?;
        kit.restore(&install.game_dir, job)?;
        done((), "")
    })?;
    job.step(|_| {
        let now = current_files(&env.data, &install.game_dir)?;
        if !kit.originals().iter().all(|(path, sha)| now.get(path) == Some(sha)) {
            return Err(err("hash_mismatch", "Not every original file is back.",
                           "Press \"Restore original game\" again. If it repeats, \"Verify integrity of game files\" in Steam puts the originals back."));
        }
        let mut record = load_record(&env.data);
        record.installed_in = String::new();
        record.working = String::new();
        save_record(&env.data, &record)?;
        done((), "Every file is the one Steam installed.")
    })?;
    Ok(Outcome { file: GameFile { kind: "stock".into(), sha256: String::new(), label: "Original game files".into(), features: Vec::new(), packs: Vec::new(), build_key: String::new() },
                 message: "Your original game files are back. Gunkata's levels stay in the levels folder and work again when you set Gunkata up.".into(), needs_pack: Vec::new() })
}

// ---------------------------------------------------------------- custom levels

/// The records of what this app installed on the Steam copy, kept like a headset's (`packs::Headset`), under this name.
pub const RECORD_KEY: &str = "steam-pc";

fn level_dirs(system: &dyn System) -> Result<(PathBuf, PathBuf)> {
    let root = sideloads(system).ok_or_else(|| err("no_public_folder", "Windows did not say where the Public folder is, so the app cannot find the game's levels folder.",
                                                  "Restart the computer and try again."))?;
    Ok((root.join("zip"), root.join("mix")))
}

/// The levels in the game's folders: imported ones (`mix/<name>/level.pw`) and ZIPs waiting for the next start.
pub fn list_levels(system: &dyn System) -> Result<Vec<crate::device::InstalledLevel>> {
    let (zip, mix) = level_dirs(system)?;
    let mut levels = Vec::new();
    if let Ok(entries) = std::fs::read_dir(&mix) {
        for entry in entries.flatten().filter(|entry| entry.path().is_dir()) {
            let name = entry.file_name().to_string_lossy().to_string();
            let text = std::fs::read_to_string(entry.path().join("level.pw")).unwrap_or_default();
            let mut level = crate::device::installed_from_level(&name, "mix", &text);
            // The folder the game unpacked it into: written at import, which is at or after the level's arrival.
            level.arrived = crate::device::arrival_of(&entry.path());
            levels.push(level);
        }
    }
    if let Ok(entries) = std::fs::read_dir(&zip) {
        for entry in entries.flatten().filter(|entry| entry.path().is_file()) {
            let name = entry.file_name().to_string_lossy().to_string();
            if name.to_ascii_lowercase().ends_with(".zip") {
                let mut level = crate::device::installed_from_level(&name, "zip", "");
                level.arrived = crate::device::arrival_of(&entry.path());
                levels.push(level);
            }
        }
    }
    crate::device::sort_levels(&mut levels);
    Ok(levels)
}

/// Remove one level from the game's folders. While the game runs it has the imported levels (`mix`) loaded, so
/// removing one of those is refused then; a ZIP still waiting for the game's next start is only a file.
pub fn remove_level(system: &dyn System, name: &str, location: &str) -> Result<()> {
    let name = crate::device::safe_name(name)?;
    let (zip, mix) = level_dirs(system)?;
    let target = match location {
        "mix" => mix.join(name),
        "zip" => zip.join(name),
        _ => return Err(err("bad_name", "Unknown level location.", "Refresh the list and try again.")),
    };
    if !target.exists() {
        return Err(err("not_found", format!("{name} is no longer in the game's levels folder."), "Refresh the list."));
    }
    if location == "mix" && system.game_running() {
        return Err(running_error());
    }
    let removed = if target.is_dir() { std::fs::remove_dir_all(&target) } else { std::fs::remove_file(&target) };
    removed.map_err(|error| io(&format!("Could not remove {name}"), error))?;
    Ok(())
}

/// Remove every older copy of the level `stem` (`device::InstalledLevel::older`). Returns the names removed.
pub fn remove_older(system: &dyn System, stem: &str) -> Result<Vec<String>> {
    let mut removed = Vec::new();
    for level in list_levels(system)?.into_iter().filter(|level| level.older && level.stem == stem) {
        remove_level(system, &level.name, &level.location)?;
        removed.push(level.name);
    }
    if removed.is_empty() {
        return Err(err("not_found", "There are no older copies of this level in your game any more.", "Refresh the list."));
    }
    Ok(removed)
}

/// Copy a built level into the game's `zip` folder (beside it first, then renamed, so the game never sees half a
/// file) and check the copy. Returns where it is.
pub fn copy_level(system: &dyn System, local: &Path, remote_name: &str, wanted: &str, job: &Job) -> Result<PathBuf> {
    let name = crate::device::safe_name(remote_name)?;
    let (zip, _) = level_dirs(system)?;
    std::fs::create_dir_all(&zip).map_err(|error| io("Could not create the game's levels folder", error))?;
    let target = zip.join(name);
    let partial = zip.join(format!("{name}.part"));
    let _ = std::fs::remove_file(&partial);
    let total = std::fs::metadata(local).map(|meta| meta.len()).unwrap_or(0);
    job.portion(&format!("{} of {}", crate::install::size_text(0), crate::install::size_text(total)), 0, total);
    std::fs::copy(local, &partial).map_err(|error| {
        let _ = std::fs::remove_file(&partial);
        io("Could not copy the level into the game's levels folder", error)
    })?;
    std::fs::rename(&partial, &target).map_err(|error| {
        let _ = std::fs::remove_file(&partial);
        io("Could not put the level into the game's levels folder", error)
    })?;
    job.portion(&format!("{} of {}", crate::install::size_text(total), crate::install::size_text(total)), total, total);
    if sha256_file(&target)? != wanted {
        let _ = std::fs::remove_file(&target);
        return Err(err("hash_mismatch", "The copy in the game's levels folder is damaged.", "Install the level again. If it repeats, check the disk."));
    }
    Ok(target)
}

/// The sequence cache for the Steam copy, read from the player's own game files the first time a level needs it.
pub fn ensure_sequences(env: &Env, system: &dyn System, kit: &dyn Kit, names: &[String], job: &Job) -> Result<(crate::sequences::Cache, String, bool)> {
    use crate::sequences;
    if names.is_empty() {
        return Ok((sequences::Cache::default(), "This level names no enemy sequences.".into(), true));
    }
    let target = sequences::steam_cache_path(&env.data);
    if let Some(cache) = std::fs::read_to_string(&target).ok().and_then(|text| sequences::Cache::parse(&text)) {
        if cache.missing(names).is_empty() {
            return Ok((cache.clone(), format!("Already read from your game: {} sequences on this computer.", cache.len()), true));
        }
    }
    let install = locate(env, system)?.ok_or_else(|| err("steam_not_found", "Pistol Whip was not found in your Steam libraries.", ""))?;
    std::fs::create_dir_all(target.parent().expect("a file in a folder")).map_err(|error| io("Could not create the sequences folder", error))?;
    let partial = target.with_extension("json.new");
    let _ = std::fs::remove_file(&partial);
    job.note("Reading the enemy movements from your game's files on this PC");
    let read = kit.sequences(&install.game_dir, &partial, job).and_then(|_| {
        std::fs::read_to_string(&partial).ok().and_then(|text| sequences::Cache::parse(&text)).filter(|cache| !cache.is_empty())
            .ok_or_else(|| err("patcher_failed", "The helper did not write the enemy movements.", "Install the level again; if it repeats, download the app again."))
    });
    let cache = match read {
        Ok(cache) => cache,
        Err(mut error) => {
            let _ = std::fs::remove_file(&partial);
            if error.code == "cancelled" {
                return Err(error);
            }
            // The player's own Quest copy, read on this computer before, names the same movements (the two builds have
            // the same sequence database): used when the Steam files cannot be read.
            if let Some(cache) = sequences::load(&env.data).filter(|cache| cache.missing(names).is_empty()) {
                return Ok((cache.clone(), format!("Read from your own Quest copy of the game earlier: {} sequences on this computer.", cache.len()), true));
            }
            if error.code == "patcher_not_original" {
                error.code = "unreadable_game_file".into();
                error.message = "The enemy movements could not be read from your game: its files are neither the ones Steam installed nor ones Gunkata made.".into();
                error.hint = "In Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\", then set Gunkata up again. Nothing was installed.".into();
            } else {
                error.code = "steam_sequences_unavailable".into();
                error.message = "This version of Gunkata cannot read the enemy movements from the Steam game yet, and this level needs them.".into();
                error.hint = "Look for an update of the app (Settings, Updates). If you also play on a Quest, sending any level to it once lets this computer install levels on Steam too. Nothing was installed.".into();
            }
            return Err(error);
        }
    };
    std::fs::rename(&partial, &target).map_err(|error| io("Could not store the enemy movements", error))?;
    let missing = cache.missing(names);
    if !missing.is_empty() {
        return Err(err("missing_sequences", format!("Your game's enemy sequences do not include {}, which this level uses.", missing.join(", ")),
                       "The level may be made for another version of Pistol Whip. Nothing was written; pick another level meanwhile."));
    }
    let detail = format!("Read {} enemy sequences from your own game. They stay on this computer.", cache.len());
    Ok((cache, detail, false))
}

/// What sending a level adds to the game file story on Steam: the same question as on Quest, said for a PC.
pub const REBUILD_QUESTION: &str = "This level adds new enemies to your game. Gunkata sets itself up again in your game's files with them, from your original files. This usually takes a minute or two.";

pub fn needs_rebuild(packs: &[PackRef]) -> AppError {
    let names: Vec<String> = packs.iter().map(|pack| if pack.author.is_empty() { pack.label() } else { format!("{} by {}", pack.label(), pack.author) }).collect();
    err("needs_pack_rebuild", REBUILD_QUESTION,
        format!("New: {}. Your original files stay backed up beside the game folder, and your other levels keep working. Close Pistol Whip first. Nothing was changed yet.", names.join(", ")))
}

pub fn not_ready(status: &Status, missing: &[String]) -> AppError {
    if status.state != "set_up" && status.state != "update_available" {
        return err("needs_setup", "Gunkata is not set up on your game yet.",
                   format!("{} Choose \"Set up Gunkata\": it takes a minute or two. Nothing was copied.", status.message));
    }
    let names: Vec<String> = missing.iter().map(|feature| modkit::feature_name(feature)).collect();
    err("needs_kit_update", format!("This level needs a newer Gunkata than the one on your game. Missing: {}.", names.join(", ")),
        "Choose \"Update Gunkata\": it is set up again from your original files. Nothing was copied.")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_registry_answer_and_the_list_of_programs_are_read() {
        let text = "\r\nHKEY_CURRENT_USER\\Software\\Valve\\Steam\r\n    SteamPath    REG_SZ    c:/program files (x86)/steam\r\n\r\n";
        assert_eq!(parse_reg_value(text, "SteamPath").as_deref(), Some("c:/program files (x86)/steam"));
        assert_eq!(parse_reg_value("ERROR: The system was unable to find the specified registry key or value.", "SteamPath"), None);
        assert!(tasklist_has("\"Pistol Whip.exe\",\"1234\",\"Console\",\"1\",\"812,000 K\"\r\n", EXE));
        assert!(!tasklist_has("INFO: No tasks are running which match the specified criteria.\r\n", EXE));
        assert!(!tasklist_has("\"Pistol Whip Launcher.exe\",\"1\"", EXE));
    }

    #[test]
    fn library_folders_are_read_in_both_formats() {
        let new = "\"libraryfolders\"\n{\n\t\"0\"\n\t{\n\t\t\"path\"\t\t\"C:\\\\Program Files (x86)\\\\Steam\"\n\t\t\"apps\"\n\t\t{\n\t\t\t\"1079800\"\t\t\"1\"\n\t\t}\n\t}\n\t\"1\"\n\t{\n\t\t\"path\"\t\t\"D:\\\\SteamLibrary\"\n\t}\n}\n";
        assert_eq!(library_paths(new), vec![PathBuf::from(r"C:\Program Files (x86)\Steam"), PathBuf::from(r"D:\SteamLibrary")]);
        let old = "\"LibraryFolders\"\n{\n\t\"TimeNextStatsReport\"\t\t\"1\"\n\t\"1\"\t\t\"E:\\\\Games\\\\Steam\"\n}\n";
        assert_eq!(library_paths(old), vec![PathBuf::from(r"E:\Games\Steam")]);
    }

    #[test]
    fn the_install_record_keeps_four_fields_and_never_the_account() {
        let text = "\"AppState\"\n{\n\t\"appid\"\t\t\"1079800\"\n\t\"name\"\t\t\"Pistol Whip\"\n\t\"StateFlags\"\t\t\"4\"\n\t\"installdir\"\t\t\"Pistol Whip\"\n\t\"buildid\"\t\t\"26254672\"\n\t\"LastOwner\"\t\t\"76561190000000000\"\n\t// a comment\n\t\"UserConfig\"\n\t{\n\t\t\"language\"\t\t\"english\"\n\t}\n}\n";
        let manifest = parse_manifest(text).unwrap();
        assert_eq!(manifest, Manifest { appid: APP_ID.into(), installdir: "Pistol Whip".into(), buildid: BUILD_ID.into(), state_flags: 4 });
        assert!(!format!("{manifest:?}").contains("7656119"));
        assert!(!serde_json::to_string(&manifest).unwrap().contains("7656119"));
        assert!(parse_manifest(&text.replace("1079800", "620")).is_none(), "another game's record");
    }

    #[test]
    fn steam_at_work_is_told_from_a_settled_install() {
        assert!(steam_settled(4));
        assert!(steam_settled(4 | 64));
        for busy in [0, 2, 6, 4 | 32, 4 | 256, 4 | 1024, 4 | 131072, 1026] {
            assert!(!steam_settled(busy), "{busy}");
        }
    }

    #[test]
    fn versions_compare_as_numbers() {
        assert!(older("0.8.0", "0.9.0"));
        assert!(older("0.9.0", "0.10.0"));
        assert!(!older("0.9.0", "0.9.0"));
        assert!(!older("", "0.9.0"));
    }

    #[test]
    fn the_helper_is_asked_with_the_platform_first() {
        let args = kit_args("patch", Path::new("G"), &["--work".as_ref(), "W".as_ref()]);
        assert_eq!(args, ["--platform", PLATFORM, "patch", "G", "--work", "W"].map(std::ffi::OsString::from).to_vec());
    }
}
