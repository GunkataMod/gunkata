//! The headset: finding it, the game on it, and the custom levels in the game's folder.
use crate::adb::{quote, Adb, QUICK};
use crate::error::{err, Result};
use crate::hashing::sha256_file;
use serde::Serialize;
use std::path::Path;

pub const PACKAGE: &str = "com.cloudheadgames.pistolwhip";
pub const LEVELS_DIR: &str = "/sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels";
pub const OBB_NAME: &str = "main.2105.com.cloudheadgames.pistolwhip.obb";
pub const OBB_PATH: &str = "/sdcard/Android/obb/com.cloudheadgames.pistolwhip/main.2105.com.cloudheadgames.pistolwhip.obb";

pub fn zip_dir() -> String {
    format!("{LEVELS_DIR}/zip")
}

pub fn mix_dir() -> String {
    format!("{LEVELS_DIR}/mix")
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Device {
    pub serial: String,
    /// adb's word for the connection: "device" means usable.
    pub state: String,
    pub model: String,
    pub is_quest: bool,
    pub usable: bool,
    /// What is wrong, when it is not usable.
    pub problem: String,
    pub fix: String,
}

/// Parse `adb devices -l`.
pub fn parse_devices(text: &str) -> Vec<Device> {
    let mut devices = Vec::new();
    for line in text.lines().map(str::trim) {
        if line.is_empty() || line.starts_with("List of devices") || line.starts_with('*') || line.starts_with("adb server") {
            continue;
        }
        let mut words = line.split_whitespace();
        let Some(serial) = words.next() else { continue };
        let rest: Vec<&str> = words.collect();
        // The state is one word, except "no permissions (...); see [url]".
        let state = if rest.first() == Some(&"no") { "no permissions".to_string() } else { rest.first().unwrap_or(&"").to_string() };
        let field = |name: &str| rest.iter().find_map(|word| word.strip_prefix(name)).unwrap_or("").to_string();
        let model = field("model:").replace('_', " ");
        let product = field("product:");
        let is_quest = model.to_lowercase().contains("quest")
            || ["hollywood", "eureka", "seacliff", "panther", "monterey"].contains(&product.as_str());
        let (problem, fix) = match state.as_str() {
            "device" => ("", ""),
            "unauthorized" => ("This computer is not yet allowed to use USB debugging on it.",
                               "Put the headset on and choose \"Allow\" on the USB debugging prompt (tick \"Always allow from this computer\"). No prompt? Unplug and replug the cable. If it never appears, developer mode is off: turn it on in the Meta Horizon phone app under Menu > Devices > Headset settings > Developer mode."),
            "offline" => ("It is connected but not responding.", "Wake the headset, then unplug and replug the cable."),
            "authorizing" => ("It is still deciding whether to trust this computer.", "Put the headset on, answer the prompt, then look again."),
            "no permissions" => ("This computer's USB permissions do not allow talking to it.",
                                 "On Linux install your distribution's android-udev-rules package (or add a udev rule for vendor 2833), replug the cable and look again."),
            _ => ("It is in a mode this app cannot use.", "Restart the headset normally and reconnect it."),
        };
        devices.push(Device { serial: serial.to_string(), usable: state == "device", state, model, is_quest,
                              problem: problem.into(), fix: fix.into() });
    }
    devices
}

pub fn list_devices(adb: &Adb) -> Result<Vec<Device>> {
    let output = adb.run(&["devices", "-l"], QUICK)?;
    if !output.ok {
        return Err(err("adb_failed", format!("adb could not list devices: {}", output.last_line()),
                       "Close other tools that use adb (SideQuest, Android Studio), then look again."));
    }
    Ok(parse_devices(&output.stdout))
}

/// What to tell someone whose headset is plugged in but not listed at all.
pub fn nothing_connected_help() -> Vec<String> {
    vec![
        "Use a USB cable that carries data (many charging cables do not) and plug it straight into the computer.".into(),
        "Turn on developer mode: in the Meta Horizon phone app open Menu > Devices > your headset > Headset settings > Developer mode. Meta asks you to register as a developer first (free).".into(),
        "Wake the headset and put it on: accept \"Allow USB debugging\" when it asks.".into(),
        if cfg!(windows) { "On Windows, install Meta's Oculus ADB drivers if the headset still does not show up.".into() }
        else { "Close other programs that may be holding the connection (SideQuest, Android File Transfer, OpenMTP).".into() },
    ]
}

#[derive(Debug, Clone, Serialize, PartialEq, Default)]
pub struct GameInfo {
    pub installed: bool,
    pub version: String,
    /// The game has created its custom-level folder (it does so the first time it runs).
    pub levels_folder: bool,
    pub game_file: bool,
}

pub fn parse_version(dumpsys: &str) -> Option<String> {
    dumpsys.lines().find_map(|line| line.trim().strip_prefix("versionName=")).map(|version| version.trim().to_string())
        .filter(|version| !version.is_empty())
}

pub fn game_info(adb: &Adb) -> Result<GameInfo> {
    let dump = adb.shell_status(&format!("dumpsys package {PACKAGE}"), QUICK)?;
    let Some(version) = parse_version(&dump.stdout) else { return Ok(GameInfo::default()) };
    Ok(GameInfo { installed: true, version, levels_folder: adb.exists(LEVELS_DIR)?, game_file: adb.exists(OBB_PATH)? })
}

pub fn require_game(adb: &Adb) -> Result<GameInfo> {
    let info = game_info(adb)?;
    if info.installed {
        Ok(info)
    } else {
        Err(err("no_game", "Pistol Whip is not installed on this headset.", "Install it from the Meta store, start it once, then try again."))
    }
}

pub fn stop_game(adb: &Adb) -> Result<()> {
    adb.shell(&format!("am force-stop {PACKAGE}"), QUICK).map(|_| ())
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct InstalledLevel {
    /// Folder name under mix/ or file name under zip/.
    pub name: String,
    /// "mix": imported and playable. "zip": waiting for the game's next start.
    pub location: String,
    pub title: String,
    pub artist: String,
    pub mapper: String,
    /// Mod-kit names read from level.pw (prop materials are not scanned on the headset).
    pub requires: Vec<String>,
}

pub fn requires_from_level(level: &serde_json::Value) -> Vec<String> {
    let mut requires = Vec::new();
    if level["obstacleSet"] == "Hidden" {
        requires.push("obstacleSet:Hidden".to_string());
    }
    if let Some(set) = level["enemySet"].as_str().filter(|set| ["Marines", "Programs"].contains(set)) {
        requires.push(format!("enemySet:{set}"));
    }
    requires
}

pub fn list_levels(adb: &Adb) -> Result<Vec<InstalledLevel>> {
    let script = format!(
        "if cd {mix} 2>/dev/null; then for d in */; do [ -d \"$d\" ] || continue; echo \"@@LEVEL ${{d%/}}\"; cat \"$d/level.pw\" 2>/dev/null; echo; done; fi; echo '@@ZIPS'; ls -1 {zip} 2>/dev/null; true",
        mix = quote(&mix_dir()), zip = quote(&zip_dir()));
    let output = adb.shell(&script, QUICK)?;
    let mut levels = Vec::new();
    let mut in_zips = false;
    let mut current: Option<(String, String)> = None;
    let finish = |current: &mut Option<(String, String)>, levels: &mut Vec<InstalledLevel>| {
        if let Some((name, text)) = current.take() {
            let level: serde_json::Value = serde_json::from_str(text.trim().trim_start_matches('\u{feff}')).unwrap_or_default();
            let field = |key: &str| level[key].as_str().unwrap_or("").to_string();
            levels.push(InstalledLevel { title: field("sceneDisplayName"), artist: field("songArtist"), mapper: field("mapper"),
                                         requires: requires_from_level(&level), name, location: "mix".into() });
        }
    };
    for line in output.stdout.lines() {
        if let Some(name) = line.strip_prefix("@@LEVEL ") {
            finish(&mut current, &mut levels);
            current = Some((name.to_string(), String::new()));
        } else if line.trim() == "@@ZIPS" {
            finish(&mut current, &mut levels);
            in_zips = true;
        } else if in_zips {
            let name = line.trim();
            if !name.is_empty() {
                levels.push(InstalledLevel { name: name.to_string(), location: "zip".into(), title: String::new(),
                                             artist: String::new(), mapper: String::new(), requires: Vec::new() });
            }
        } else if let Some((_, text)) = current.as_mut() {
            text.push_str(line);
            text.push('\n');
        }
    }
    // Imported levels first, each group by name: the headset's own order depends on its locale.
    levels.sort_by_key(|level| (level.location != "mix", level.name.to_lowercase()));
    Ok(levels)
}

/// A name that is one path component and nothing else. Everything deleted on the headset passes through here.
pub fn safe_name(name: &str) -> Result<&str> {
    let bad = name.is_empty() || name == "." || name == ".." || name.contains('/') || name.contains('\\')
        || name.contains('\0') || name.contains('\n');
    if bad {
        Err(err("bad_name", format!("\"{name}\" is not a level name."), "Refresh the list and try again."))
    } else {
        Ok(name)
    }
}

/// Delete one level. The game is stopped first, as it keeps its level list in memory.
pub fn remove_level(adb: &Adb, name: &str, location: &str) -> Result<()> {
    let name = safe_name(name)?;
    let (target, flag) = match location {
        "mix" => (format!("{}/{name}", mix_dir()), "-rf"),
        "zip" => (format!("{}/{name}", zip_dir()), "-f"),
        _ => return Err(err("bad_name", "Unknown level location.", "Refresh the list and try again.")),
    };
    if !adb.exists(&target)? {
        return Err(err("not_found", format!("{name} is no longer on the headset."), "Refresh the list."));
    }
    stop_game(adb)?;
    adb.shell(&format!("rm {flag} {}", quote(&target)), QUICK)?;
    if adb.exists(&target)? {
        return Err(err("remove_failed", format!("{name} is still on the headset after deleting it."),
                       "Restart the headset and try again."));
    }
    Ok(())
}

/// File name for a level ZIP on the headset: letters, digits, spaces, dashes and dots only.
pub fn remote_zip_name(title: &str) -> String {
    let cleaned: String = title.chars().map(|c| if c.is_ascii_alphanumeric() || " -_.()".contains(c) { c } else { '_' }).collect();
    let cleaned = cleaned.trim().trim_matches('.').to_string();
    format!("{}.zip", if cleaned.is_empty() { "level".to_string() } else { cleaned })
}

/// Copy a level ZIP into the game's import folder and prove the copy is intact. Returns the remote path.
pub fn push_level(adb: &Adb, local: &Path, remote_name: &str) -> Result<String> {
    let name = safe_name(remote_name)?;
    let wanted = sha256_file(local)?;
    let remote = format!("{}/{name}", zip_dir());
    adb.shell(&format!("mkdir -p {}", quote(&zip_dir())), QUICK)?;
    stop_game(adb)?;
    adb.push(local, &remote)?;
    verify_remote(adb, &remote, &wanted).map_err(|error| {
        // A damaged ZIP must not be left where the game would try to import it.
        let _ = adb.shell(&format!("rm -f {}", quote(&remote)), QUICK);
        error
    })?;
    Ok(remote)
}

pub fn verify_remote(adb: &Adb, remote: &str, wanted: &str) -> Result<()> {
    let got = adb.sha256(remote)?;
    if got == wanted {
        Ok(())
    } else {
        Err(err("hash_mismatch", format!("The copy on the headset is damaged (sha256 {got}, expected {wanted})."),
                "Run the step again. If it keeps happening, try another cable or USB port."))
    }
}
