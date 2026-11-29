//! The game's enemy sequences: named by a shared level, defined only in the player's own game.
//!
//! A shared level's sequence dictionary is a stub, `{"version": ..., "sequences": [{"name": ...}]}`.
//! The definitions (what each enemy does and when) are the game's data and are never distributed.
//! The app reads them once from the player's own original game file with the bundled helper
//! (`gunkata-modkit sequences`), keeps the result in its data folder, and puts the definitions a
//! level names back into the ZIP it builds. The game file is used where it already is (the mod
//! kit's backup) or copied from the headset for the reading and deleted straight after.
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
        "The level may be made for another version of Pistol Whip. Nothing was written.")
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
fn read_from(env: &Env, game_file: &Path, job: &Job) -> Result<Cache> {
    let target = cache_path(&env.data);
    let partial = target.with_extension("json.new");
    let _ = std::fs::remove_file(&partial);
    let result = modkit::run_helper(env, &["sequences".as_ref(), game_file.as_os_str(), partial.as_os_str()],
                                    Duration::from_secs(1800), Some(job.cancel_flag()), &|line| job.note(line));
    let cache = result.and_then(|_| {
        std::fs::read_to_string(&partial).ok().and_then(|text| Cache::parse(&text)).filter(|cache| !cache.is_empty())
            .ok_or_else(|| err("patcher_failed", "The helper did not write the enemy sequences.", "Try again; if it repeats, download the app again."))
    });
    match cache {
        Ok(cache) => {
            std::fs::rename(&partial, &target).map_err(|error| io("Could not store the enemy sequences", error))?;
            Ok(cache)
        }
        Err(mut error) => {
            let _ = std::fs::remove_file(&partial);
            if error.code == "patcher_not_original" {
                error.code = "no_original_for_sequences".into();
                error.hint = "The app reads the enemy movements from the original Pistol Whip 1.6.0.2 game file only. Nothing was changed.".into();
            } else if error.code.starts_with("patcher_") {
                error.hint = "Nothing on the headset was changed.".into();
            }
            Err(error)
        }
    }
}

/// The sequences a level needs, read from the player's own game the first time.
/// Returns the cache, a sentence saying where it came from, and whether it was already on this computer.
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
    let backup = modkit::paths(&env.data).backup;
    let cache = if backup.is_file() {
        job.note("Reading the enemy movements from the backup of your game file on this computer");
        read_from(env, &backup, job)?
    } else {
        let adb = adb.ok_or_else(|| err("no_sequences",
            "This level needs the enemy movements from your own copy of the game, and the app has not read them yet.",
            "Connect the headset and install any level to it once. The app reads them then, and saving a ZIP works without the headset afterwards."))?;
        let file = modkit::game_file(adb, &env.data)?;
        match file.kind.as_str() {
            "missing" => return Err(err("no_game_file", "The game's data file is not where it should be on the headset.",
                                        "Start Pistol Whip once so it finishes installing, then try again. Nothing was changed.")),
            "patched" => return Err(err("no_original_for_sequences",
                "The game file on the headset is patched, and this computer has no copy of the original to read the enemy movements from.",
                "Open the Mod kit page and choose \"Restore original\" if you have a backup elsewhere, or reinstall Pistol Whip from the store, then install the level again. Nothing was changed.")),
            "stock" => {}
            _ => return Err(err("no_original_for_sequences",
                format!("The game file on the headset is not the original Pistol Whip {} file, the only one the enemy movements can be read from.", modkit::supported_version()),
                "Nothing was changed. If your game is another version, levels from this library cannot be completed for it yet.")),
        }
        let pulled = pulled_path(&env.data);
        let _ = std::fs::remove_file(&pulled);
        job.note("Copying your game file from the headset (1.6 GB, once). It is read on this computer and deleted straight after");
        let read = adb.pull(OBB_PATH, &pulled).and_then(|_| {
            job.note("Reading the enemy movements from your game file");
            read_from(env, &pulled, job)
        });
        // The game file is never kept: only the sequences read from it stay.
        let _ = std::fs::remove_file(&pulled);
        read?
    };
    let missing = cache.missing(names);
    if !missing.is_empty() {
        return Err(missing_error(&missing));
    }
    let detail = format!("Read {} enemy sequences from your own game file. They stay on this computer.", cache.len());
    Ok((cache, detail, false))
}
