//! The game's enemy sequences: named by a shared level, defined only in the player's own game.
//!
//! A shared level's sequence dictionary is a stub, `{"version": ..., "sequences": [{"name": ...}]}`.
//! The definitions (what each enemy does and when) are the game's data and are never distributed.
//! The app reads them once from the player's own game file, original or patched by Gunkata, with the bundled helper
//! (`gunkata-modkit sequences`), keeps the result in its data folder, and puts the definitions a
//! level names back into the ZIP it builds. The game file is used where it already is (the mod
//! kit's backup, or the patched file built here) or copied from the headset for the reading and
//! deleted straight after. A file Gunkata patched reads the same as the original: the kit does
//! not change the sequence database.
use crate::adb::Adb;
use crate::device::{OBB_NAME, OBB_PATH};
use crate::error::{err, io, AppError, Result};
use crate::jobs::Job;
use crate::{modkit, Env};
use serde::Deserialize;
use serde_json::value::RawValue;
use serde_json::Value;
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::time::Duration;

pub const SUFFIX: &str = ".pw_seq";

/// Where the sequences read from the player's game are kept.
pub fn cache_path(data: &Path) -> PathBuf {
    data.join("sequences").join("sequences.json")
}

/// Where the sequences read from the Steam copy of the game on this PC are kept (Pistol Whip 1.6.0.3: its own list).
pub fn steam_cache_path(data: &Path) -> PathBuf {
    data.join("sequences").join("steam-sequences.json")
}

/// A cache read from either game, for checks that only need the names of the game's own sequences (a submission):
/// the Quest one when this computer has it, else the Steam one.
pub fn any_cache_path(data: &Path) -> PathBuf {
    let quest = cache_path(data);
    if quest.is_file() { quest } else if steam_cache_path(data).is_file() { steam_cache_path(data) } else { quest }
}

/// Where the game file sits while it is being read. It never outlives the reading.
fn pulled_path(data: &Path) -> PathBuf {
    data.join("sequences").join(format!("{OBB_NAME}.part"))
}

/// Sequence definitions by name, each kept as the text the cache holds (see `compact`).
#[derive(Debug, Clone, Default)]
pub struct Cache {
    entries: BTreeMap<String, String>,
}

#[derive(Deserialize)]
struct CacheFile {
    sequences: Vec<Box<RawValue>>,
}

#[derive(Deserialize)]
struct Named {
    name: String,
}

/// JSON text without the spaces and line breaks between its tokens. Numbers, key order and strings are kept
/// exactly, so a definition is written the way the level builder writes it however the cache was formatted.
fn compact(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let (mut in_string, mut escaped) = (false, false);
    for character in text.chars() {
        if in_string {
            out.push(character);
            if escaped {
                escaped = false;
            } else if character == '\\' {
                escaped = true;
            } else if character == '"' {
                in_string = false;
            }
        } else if !character.is_ascii_whitespace() {
            in_string = character == '"';
            out.push(character);
        }
    }
    out
}

impl Cache {
    pub fn parse(text: &str) -> Option<Cache> {
        let file: CacheFile = serde_json::from_str(text.trim_start_matches('\u{feff}')).ok()?;
        let mut entries = BTreeMap::new();
        for raw in file.sequences {
            let named: Named = serde_json::from_str(raw.get()).ok()?;
            entries.insert(named.name, compact(raw.get()));
        }
        Some(Cache { entries })
    }

    pub fn len(&self) -> usize {
        self.entries.len()
    }

    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }

    pub fn missing(&self, names: &[String]) -> Vec<String> {
        names.iter().filter(|name| !self.entries.contains_key(*name)).cloned().collect()
    }
}

/// The cache in the app's data folder, when there is a readable one.
pub fn load(data: &Path) -> Option<Cache> {
    Cache::parse(&std::fs::read_to_string(cache_path(data)).ok()?)
}

fn not_a_stub(entry: &str) -> AppError {
    err("sequence_data_in_level", format!("{entry} in this level is not a list of sequence names."),
        "The level was not packed by the current share_level.py. Tell whoever hosts the library; nothing was written.")
}

/// The names a stub lists and its `version` value. Anything but a stub is refused.
pub fn stub_names(entry: &str, content: &[u8]) -> Result<(Vec<String>, Option<Value>)> {
    let text = std::str::from_utf8(content).map_err(|_| not_a_stub(entry))?;
    let parsed: Value = serde_json::from_str(text.trim_start_matches('\u{feff}')).map_err(|_| not_a_stub(entry))?;
    let object = parsed.as_object().ok_or_else(|| not_a_stub(entry))?;
    if object.keys().any(|key| key != "version" && key != "sequences") {
        return Err(not_a_stub(entry));
    }
    let mut names = Vec::new();
    for item in object.get("sequences").and_then(Value::as_array).ok_or_else(|| not_a_stub(entry))? {
        let name = item.as_object().filter(|fields| fields.len() == 1).and_then(|fields| fields.get("name")).and_then(Value::as_str)
            .filter(|name| !name.is_empty()).ok_or_else(|| not_a_stub(entry))?;
        if names.iter().any(|known| known == name) {
            return Err(not_a_stub(entry));
        }
        names.push(name.to_string());
    }
    Ok((names, object.get("version").cloned()))
}

fn missing_error(missing: &[String]) -> AppError {
    err("missing_sequences", format!("Your game's enemy sequences do not include {}, which this level uses.", missing.join(", ")),
        "The level may be made for another version of Pistol Whip. Nothing was written; tell whoever hosts the library, and pick another level meanwhile.")
}

/// A stub with the definitions put back, written the way the level builder writes the file.
pub fn embed(entry: &str, content: &[u8], cache: &Cache) -> Result<Vec<u8>> {
    let (names, version) = stub_names(entry, content)?;
    let missing = cache.missing(&names);
    if !missing.is_empty() {
        return Err(missing_error(&missing));
    }
    let mut out = String::from("{");
    if let Some(version) = version {
        out.push_str("\"version\":");
        out.push_str(&version.to_string());
        out.push(',');
    }
    out.push_str("\"sequences\":[");
    out.push_str(&names.iter().map(|name| cache.entries[name].as_str()).collect::<Vec<_>>().join(","));
    out.push_str("]}");
    Ok(out.into_bytes())
}

/// Every sequence name a packed level's ZIP lists.
pub fn needed(level_zip: &Path) -> Result<Vec<String>> {
    let archive = std::fs::read(level_zip).map_err(|error| io(&format!("Could not read {}", level_zip.display()), error))?;
    let mut names: Vec<String> = Vec::new();
    for entry in crate::audio::levelzip::read(&archive)?.iter().filter(|entry| entry.name.ends_with(SUFFIX)) {
        for name in stub_names(&entry.name, &entry.content()?)?.0 {
            if !names.contains(&name) {
                names.push(name);
            }
        }
    }
    Ok(names)
}

/// Run the helper on a game file and store what it read. The caller owns (and removes) the game file.
/// `known` is the sha256 of a patched file the app's own records name as a Gunkata build.
fn read_from(env: &Env, game_file: &Path, known: Option<&str>, job: &Job) -> Result<Cache> {
    let target = cache_path(&env.data);
    let partial = target.with_extension("json.new");
    let _ = std::fs::remove_file(&partial);
    let mut args: Vec<&std::ffi::OsStr> = vec!["sequences".as_ref(), game_file.as_os_str(), partial.as_os_str()];
    if let Some(hash) = known {
        args.push("--known-sha256".as_ref());
        args.push(hash.as_ref());
    }
    let result = modkit::run_helper(env, &args, Duration::from_secs(1800), Some(job.cancel_flag()), &|line| job.note(line));
    let cache = result.and_then(|_| {
        std::fs::read_to_string(&partial).ok().and_then(|text| Cache::parse(&text)).filter(|cache| !cache.is_empty())
            .ok_or_else(|| err("patcher_failed", "The helper did not write the enemy sequences.", "Send the level again; if it repeats, download the app again."))
    });
    match cache {
        Ok(cache) => {
            std::fs::rename(&partial, &target).map_err(|error| io("Could not store the enemy sequences", error))?;
            Ok(cache)
        }
        Err(mut error) => {
            let _ = std::fs::remove_file(&partial);
            if error.code == "patcher_not_original" {
                error.code = "unreadable_game_file".into();
                error.message = "The enemy movements could not be read from this game file: it is neither the original nor a file Gunkata patched.".into();
                error.hint = format!("Nothing was changed. The app reads them from Pistol Whip {} as the store installs it, or as Gunkata patched it. If the game was changed by another tool, reinstall it from the store, start it once and send the level again.", modkit::supported_version());
            } else if error.code.starts_with("patcher_") {
                error.hint = "Nothing on the headset was changed. Send the level again; if it repeats, download the app again.".into();
            }
            Err(error)
        }
    }
}

/// The sequences a level needs, read from the player's own game the first time.
/// Returns the cache, a sentence saying where it came from, and whether it was already on this computer.
///
/// The game file read is, in this order: the backup of the original on this computer, the patched file this
/// computer built, or the file on the headset, original or patched by any Gunkata build the app knows. The mod
/// kit does not change the sequence database, so all of them give the same sequences (modkit/test_cli.py reads
/// an original and a patched file and compares). A file copied from the headset is deleted straight after.
pub fn ensure(env: &Env, adb: Option<&Adb>, names: &[String], job: &Job) -> Result<(Cache, String, bool)> {
    if names.is_empty() {
        return Ok((Cache::default(), "This level names no enemy sequences.".into(), true));
    }
    if let Some(cache) = load(&env.data) {
        if cache.missing(names).is_empty() {
            let detail = format!("Already read from your game: {} sequences on this computer.", cache.len());
            return Ok((cache, detail, true));
        }
    }
    let folder = cache_path(&env.data).parent().map(Path::to_path_buf).unwrap_or_default();
    std::fs::create_dir_all(&folder).map_err(|error| io("Could not create the sequences folder", error))?;
    let cache = match read_local(env, job) {
        Some(cache) => cache,
        None => read_from_headset(env, adb, job)?,
    };
    let missing = cache.missing(names);
    if !missing.is_empty() {
        return Err(missing_error(&missing));
    }
    let detail = format!("Read {} enemy sequences from your own game file. They stay on this computer.", cache.len());
    Ok((cache, detail, false))
}

/// A game file already on this computer: the backup of the original, or the patched file built here.
/// None when there is none or it could not be read; the headset is asked then.
fn read_local(env: &Env, job: &Job) -> Option<Cache> {
    let paths = modkit::paths(&env.data);
    if paths.backup.is_file() {
        job.note("Reading the enemy movements from the backup of your game file on this computer");
        if let Ok(cache) = read_from(env, &paths.backup, None, job) {
            return Some(cache);
        }
    }
    if job.cancelled() {
        return None;
    }
    let built = modkit::built_copy(&env.data)?;
    job.note("Reading the enemy movements from the patched game file on this computer");
    read_from(env, &paths.built, Some(&built), job).ok()
}

fn read_from_headset(env: &Env, adb: Option<&Adb>, job: &Job) -> Result<Cache> {
    if job.cancelled() {
        return Err(err("cancelled", "Cancelled.", "Nothing was changed. Start again whenever you like."));
    }
    let adb = adb.ok_or_else(|| err("no_sequences",
        "This level needs the enemy movements from your own copy of the game, and the app has not read them yet.",
        "Connect the headset and send any level to it once. The app reads them then, and saving a ZIP works without the headset afterwards."))?;
    let file = modkit::game_file(adb, &env.data)?;
    match file.kind.as_str() {
        "missing" => return Err(err("no_game_file", "The game's data file is not where it should be on the headset.",
                                    "Start Pistol Whip once so it finishes installing, then send the level again. Nothing was changed.")),
        // The original, or a file patched by a Gunkata build the app knows: either holds the same sequences.
        "stock" | "patched" => {}
        _ => return Err(err("unreadable_game_file",
            format!("The game file on the headset is neither the original Pistol Whip {} file nor one Gunkata patched, so the enemy movements cannot be read from it.", modkit::supported_version()),
            "Nothing was changed. If another tool changed the game, undo that or reinstall Pistol Whip from the store, start it once and send the level again. If the game was updated, look for a newer Gunkata in Settings, under Updates.")),
    }
    let pulled = pulled_path(&env.data);
    let _ = std::fs::remove_file(&pulled);
    job.note("Copying your game file from the headset (1.6 GB, once). It is read on this computer and deleted straight after");
    let watch = crate::adb::Watch { cancel: Some(job.cancel_flag()), on_bytes: Some(&|have, total| {
        job.portion(&format!("Copying your game file from the headset, once: {} of {}. It is deleted straight after it is read",
                             crate::install::size_text(have), crate::install::size_text(total)), have, total)
    }) };
    let read = adb.pull_watched(OBB_PATH, &pulled, &watch).and_then(|_| {
        job.note("Reading the enemy movements from your game file");
        read_from(env, &pulled, (file.kind == "patched").then_some(file.sha256.as_str()), job)
    });
    // The game file is never kept: only the sequences read from it stay.
    let _ = std::fs::remove_file(&pulled);
    read
}
