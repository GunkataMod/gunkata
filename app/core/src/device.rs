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
    /// Which level this is, whatever it was called when it was copied (`level_stem`).
    pub stem: String,
    /// A newer copy of the same level is on the headset too, so this one can be tidied away.
    pub older: bool,
    /// The game file was rebuilt without this level's enemies (its pack could not be had): it does not work
    /// until it is sent again. Set by `packs::flag_installed`, from the app's record of this headset.
    pub needs_pack: bool,
}

/// The slug a title or file name comes to: lower-case letters and digits, joined by single dashes.
pub fn slugify(text: &str) -> String {
    let mut out = String::new();
    for c in text.chars() {
        if c.is_ascii_alphanumeric() {
            out.push(c.to_ascii_lowercase());
        } else if !out.ends_with('-') && !out.is_empty() {
            out.push('-');
        }
    }
    out.trim_end_matches('-').to_string()
}

/// What a level is called on the headset, taken apart: the level it is (`stem`, a slug), the build number in a
/// name like "…-v27" (0 for none), and whether the name is the one this app gives (`Gunkata-<slug>`).
///
/// Names seen in the game's folder: `Gunkata-<slug>` (now), the level's title with spaces (the app before),
/// and `WhipFit-<slug>-vNN`, `Gunkata-<slug>-vNN-MODKIT`, "Title vNN MODKIT" (builds pushed while a level was made).
pub fn parse_name(name: &str) -> (String, u32, bool) {
    let base = name.strip_suffix(".zip").unwrap_or(name);
    let lower = base.to_ascii_lowercase();
    let prefixed = ["gunkata-", "whipfit-"].iter().find(|prefix| lower.starts_with(**prefix)).map(|prefix| prefix.len());
    let mut words: Vec<String> = slugify(&base[prefixed.unwrap_or(0)..]).split('-').filter(|word| !word.is_empty()).map(String::from).collect();
    let mut tagged = false;
    if words.len() > 1 && words.last().is_some_and(|word| word == "modkit") {
        words.pop();
        tagged = true;
    }
    let mut version = 0;
    if words.len() > 1 {
        if let Some(number) = words.last().and_then(|word| word.strip_prefix('v')).filter(|digits| !digits.is_empty() && digits.len() <= 4 && digits.bytes().all(|b| b.is_ascii_digit())) {
            version = number.parse().unwrap_or(0);
            words.pop();
        }
    }
    let stem = words.join("-");
    let current = lower.starts_with("gunkata-") && version == 0 && !tagged && base == format!("Gunkata-{stem}");
    (stem, version, current)
}

pub fn level_stem(name: &str) -> String {
    parse_name(name).0
}

/// Newer sorts higher: the name this app gives now, then a plain title (the app before), then numbered builds.
fn name_rank(name: &str) -> (u8, u32) {
    let (_, version, current) = parse_name(name);
    if current { (2, 0) } else if version == 0 { (1, 0) } else { (0, version) }
}

/// Mark every copy of a level that a newer copy of the same level makes redundant.
fn mark_older(levels: &mut [InstalledLevel]) {
    let best: std::collections::BTreeMap<String, (u8, u32)> = levels.iter().fold(Default::default(), |mut best, level| {
        let rank = name_rank(&level.name);
        let entry = best.entry(level.stem.clone()).or_insert(rank);
        if rank > *entry {
            *entry = rank;
        }
        best
    });
    for level in levels.iter_mut() {
        level.older = !level.stem.is_empty() && name_rank(&level.name) < best[&level.stem];
    }
}

/// Remove every older copy of the level `stem` (see `InstalledLevel::older`). Returns the names removed.
pub fn remove_older(adb: &Adb, stem: &str) -> Result<Vec<String>> {
    let mut removed = Vec::new();
    for level in list_levels(adb)?.into_iter().filter(|level| level.older && level.stem == stem) {
        remove_level(adb, &level.name, &level.location)?;
        removed.push(level.name);
    }
    if removed.is_empty() {
        return Err(err("not_found", "There are no older copies of this level on the headset any more.", "Refresh the list."));
    }
    Ok(removed)
}

/// The enemy sets the game ships with (modkit/kit/pack_bases.py, STOCK_SETS).
pub const STOCK_ENEMY_SETS: [&str; 8] = ["Normal", "Robots", "Outlaws", "Targets", "TheWayHome", "Majesty", "Skeletons", "Fantasy"];

pub fn requires_from_level(level: &serde_json::Value) -> Vec<String> {
    let mut requires = Vec::new();
    if level["obstacleSet"] == "Hidden" {
        requires.push("obstacleSet:Hidden".to_string());
    }
    // Any enemy set that is not one of the game's own comes from a pack: the kit's (Marines, Programs) or the level's.
    if let Some(set) = level["enemySet"].as_str().filter(|set| !set.is_empty() && !STOCK_ENEMY_SETS.contains(set)) {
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
            levels.push(installed_from_level(&name, "mix", &text));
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
                levels.push(installed_from_level(name, "zip", ""));
            }
        } else if let Some((_, text)) = current.as_mut() {
            text.push_str(line);
            text.push('\n');
        }
    }
    sort_levels(&mut levels);
    Ok(levels)
}

/// One level in a game's levels folder: an imported one, described by its `level.pw` (`text`), or a ZIP (`text` empty).
/// The same for a headset and for the Steam copy on a PC.
pub fn installed_from_level(name: &str, location: &str, text: &str) -> InstalledLevel {
    let level: serde_json::Value = serde_json::from_str(text.trim().trim_start_matches('\u{feff}')).unwrap_or_default();
    let field = |key: &str| level[key].as_str().unwrap_or("").to_string();
    InstalledLevel { title: field("sceneDisplayName"), artist: field("songArtist"), mapper: field("mapper"), requires: requires_from_level(&level),
                     stem: level_stem(name), older: false, needs_pack: false, name: name.to_string(), location: location.into() }
}

/// Imported levels first, each group by name (a headset's own order depends on its locale), older copies marked.
pub fn sort_levels(levels: &mut [InstalledLevel]) {
    levels.sort_by_key(|level| (level.location != "mix", level.name.to_lowercase()));
    mark_older(levels);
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

/// File name for a level ZIP on the headset: `Gunkata-<slug>.zip`, with nothing in it a shell or a file
/// system could trip over. The game imports it into a folder of the same name without ".zip".
pub fn remote_zip_name(slug: &str) -> String {
    let slug = slugify(slug);
    format!("Gunkata-{}.zip", if slug.is_empty() { "level" } else { &slug })
}

/// The name the app gave a level's ZIP before `remote_zip_name`: its title, spaces and all. Still recognised,
/// so sending a level again replaces a copy that was sent under the old name.
pub fn former_zip_name(title: &str) -> String {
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
