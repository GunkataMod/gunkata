//! Enemy packs: data-only folders that add enemies to the player's game file (docs/packs.md).
//!
//! A level names the packs it needs by id, version and sha256 (the sha256 of the pack's `pack.json`, which
//! lists every other file with its own hash). The kit's own packs (Marines, Programs) are inside the helper
//! and are never files here. Every other pack is kept in the pack store, `<data>/packs/<sha256>/`:
//! downloaded once, each file checked against its hash, and checked whole by the helper's `packs validate`
//! before it goes into a build. Nothing in a pack is ever run: the app copies files and compares hashes, and
//! the helper reads numbers.
//!
//! `<data>/headsets/<serial>.json` remembers which levels this app put on a headset and the packs each
//! needs, so the game file on that headset can be built with the packs of all of them.
use crate::adb::Adb;
use crate::device;
use crate::error::{err, io, AppError, Result};
use crate::hashing::{sha256_bytes, sha256_file};
use crate::library::{self, Source};
use crate::modkit;
use crate::settings::write_atomic;
use crate::Env;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::time::Duration;

/// The limits of the pack format (docs/packs.md, "Limits"): what the app will download.
pub const MAX_JSON: u64 = 256 * 1024;
pub const MAX_FILE: u64 = 1024 * 1024;
pub const MAX_PACK: u64 = 8 * 1024 * 1024;
pub const MAX_FILES: usize = 64;
/// What the window asks before the game file is built again for a level's enemies.
pub const REBUILD_QUESTION: &str = "This level adds new enemies to your game. Gunkata rebuilds your game file and copies it to the headset (about 1.5 GB). This usually takes one to two minutes.";
/// What a rebuild of the game file costs, wherever the app announces one.
pub const REBUILD_TIME: &str = "Gunkata rebuilds your game file and copies it to the headset (about 1.5 GB). This usually takes one to two minutes.";
/// The step of a send that does it.
pub const STEP: &str = "Adding the level's enemies to your game";

/// One pack as a level, an index or a build names it.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct PackRef {
    pub id: String,
    pub version: String,
    /// sha256 of the pack's pack.json: the pack's identity.
    pub sha256: String,
    pub name: String,
    pub author: String,
    pub license: String,
    pub description: String,
    /// One of the kit's own packs. Decided by the app from the hash (`is_builtin`), never taken on a level's word.
    pub builtin: bool,
    pub enemy_sets: Vec<String>,
    pub prop_materials: Vec<String>,
    /// The pack's folder and its preview sheet, relative to the library (or to a review folder).
    pub path: Option<String>,
    pub preview: Option<String>,
    pub bytes: Option<u64>,
    pub triangles: Option<u64>,
    /// In an index's catalogue: the levels that use it.
    pub levels: Vec<String>,
}

impl PackRef {
    /// A pack as the helper names it in a build's record: `{id, version, sha256, name, provides}`.
    pub fn from_helper(value: &serde_json::Value) -> PackRef {
        let text = |key: &str| value[key].as_str().unwrap_or("").to_string();
        let list = |value: &serde_json::Value| serde_json::from_value::<Vec<String>>(value.clone()).unwrap_or_default();
        let mut pack = PackRef { id: text("id"), version: text("version"), sha256: text("sha256"), name: text("name"), author: text("author"),
                                 license: text("license"), enemy_sets: list(&value["provides"]["enemy_sets"]), prop_materials: list(&value["provides"]["prop_materials"]),
                                 bytes: value["bytes"].as_u64(), triangles: value["triangles"].as_u64(), ..Default::default() };
        pack.builtin = is_builtin(&pack.sha256);
        pack
    }

    /// The kit features this pack provides, as a level's `requires` spells them.
    pub fn features(&self) -> Vec<String> {
        self.enemy_sets.iter().map(|name| format!("enemySet:{name}")).chain(self.prop_materials.iter().map(|name| format!("material:{name}"))).collect()
    }

    pub fn label(&self) -> String {
        if self.name.is_empty() { self.id.clone() } else { self.name.clone() }
    }
}

pub fn is_builtin(sha256: &str) -> bool {
    modkit::builtin_packs().iter().any(|pack| pack.sha256 == sha256)
}

/// Mark the kit's own packs in a list read from a manifest or an index (by hash, whatever the list says).
pub fn mark(packs: &mut [PackRef]) {
    for pack in packs {
        pack.builtin = is_builtin(&pack.sha256);
    }
}

/// The packs of a level that are not the kit's own: the ones that have to be fetched and built in.
pub fn needed(packs: &[PackRef]) -> Vec<PackRef> {
    packs.iter().filter(|pack| !is_builtin(&pack.sha256)).cloned().collect()
}

/// `requires` without the features the level's own packs provide: what the base kit must have.
pub fn beyond(requires: &[String], packs: &[PackRef]) -> Vec<String> {
    let provided: Vec<String> = packs.iter().flat_map(PackRef::features).collect();
    requires.iter().filter(|feature| !provided.contains(feature)).cloned().collect()
}

/// A level needs packs of its own and the remote config has switched them off.
pub fn switched_off() -> AppError {
    err("packs_off", "This level is not available right now.",
        "It brings its own enemies, and adding enemies to the game is switched off for the moment while a problem is looked at. Levels without their own enemies work as before. Nothing was changed.")
}

pub fn needs_rebuild(packs: &[PackRef]) -> AppError {
    let names: Vec<String> = packs.iter().map(|pack| if pack.author.is_empty() { pack.label() } else { format!("{} by {}", pack.label(), pack.author) }).collect();
    err("needs_pack_rebuild", REBUILD_QUESTION,
        format!("New: {}. Your original game file stays backed up on this computer, and the levels already on the headset keep working. Pistol Whip is closed during the copy. Nothing was changed yet.", names.join(", ")))
}

// ---------------------------------------------------------------- the store

pub fn store_dir(data: &Path) -> PathBuf {
    data.join("packs")
}

fn hash_ok(sha256: &str) -> bool {
    sha256.len() == 64 && sha256.bytes().all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

/// A file name a pack may list: lower case, at most one folder deep (docs/packs.md, "The container").
pub fn file_name_ok(name: &str) -> bool {
    let part = |text: &str, most: usize, dots: bool| !text.is_empty() && text.len() <= most
        && text.bytes().next().is_some_and(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit())
        && text.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_' || byte == b'-' || (dots && byte == b'.'));
    match name.split_once('/') {
        Some((folder, file)) => part(folder, 32, false) && part(file, 64, true),
        None => part(name, 64, true),
    }
}

/// The folder of a pack in the store, when it is there and its pack.json is the one the hash names.
pub fn stored(data: &Path, sha256: &str) -> Option<PathBuf> {
    if !hash_ok(sha256) {
        return None;
    }
    let folder = store_dir(data).join(sha256);
    let json = folder.join("pack.json");
    (json.is_file() && sha256_file(&json).ok().as_deref() == Some(sha256)).then_some(folder)
}

fn mismatch(pack: &PackRef, what: &str) -> AppError {
    err("pack_hash_mismatch", format!("The enemy pack \"{}\" that came with this level is not the one the level names: {what}.", pack.label()),
        "It was not used and nothing was changed. Reload the library and try again; if it repeats, tell whoever hosts the library.")
}

/// Bring a pack into the store from a library (a folder or a web address), checking every byte against the
/// hashes: pack.json against the hash the level names, every other file against the hash pack.json gives it.
/// Only the files pack.json lists are read. Returns the pack's folder in the store.
pub fn fetch(env: &Env, source: &Source, pack: &PackRef) -> Result<PathBuf> {
    if let Some(folder) = stored(&env.data, &pack.sha256) {
        return Ok(folder);
    }
    if !hash_ok(&pack.sha256) {
        return Err(mismatch(pack, "it has no usable hash"));
    }
    let base = pack.path.as_deref().filter(|path| !path.is_empty())
        .ok_or_else(|| err("pack_missing", format!("The library does not say where the enemy pack \"{}\" is.", pack.label()), "Reload the library; if it repeats, tell whoever hosts it. Nothing was changed."))?;
    let json = library::read(source, &format!("{base}/pack.json"), MAX_JSON).map_err(|error| AppError { code: "pack_missing".into(),
        message: format!("The enemy pack \"{}\" could not be fetched. {}", pack.label(), error.message), hint: "Check your connection and try again. Nothing was changed.".into() })?;
    if sha256_bytes(&json) != pack.sha256 {
        return Err(mismatch(pack, "its description has another hash"));
    }
    let described: serde_json::Value = serde_json::from_slice(&json).map_err(|_| mismatch(pack, "its description is not JSON"))?;
    let files = described["files"].as_object().cloned().unwrap_or_default();
    if files.len() > MAX_FILES {
        return Err(invalid(pack, "it lists too many files"));
    }
    let store = store_dir(&env.data);
    let partial = store.join(format!("{}.part", pack.sha256));
    let _ = std::fs::remove_dir_all(&partial);
    std::fs::create_dir_all(&partial).map_err(|error| io("Could not create the pack folder", error))?;
    let result = (|| {
        std::fs::write(partial.join("pack.json"), &json).map_err(|error| io("Could not store the pack", error))?;
        let mut total = json.len() as u64;
        for (name, entry) in &files {
            if !file_name_ok(name) {
                return Err(invalid(pack, "it lists a file name a pack may not have"));
            }
            let size = entry["bytes"].as_u64().unwrap_or(u64::MAX);
            total = total.saturating_add(size);
            if size > MAX_FILE || total > MAX_PACK {
                return Err(invalid(pack, "it is larger than a pack may be"));
            }
            let bytes = library::read(source, &format!("{base}/{name}"), MAX_FILE).map_err(|error| AppError { code: "pack_missing".into(),
                message: format!("The enemy pack \"{}\" could not be fetched whole. {}", pack.label(), error.message), hint: "Try again. Nothing was changed.".into() })?;
            if bytes.len() as u64 != size || Some(sha256_bytes(&bytes).as_str()) != entry["sha256"].as_str() {
                return Err(mismatch(pack, &format!("the file {name} has another hash")));
            }
            let target = partial.join(name);
            if let Some(parent) = target.parent() {
                std::fs::create_dir_all(parent).map_err(|error| io("Could not store the pack", error))?;
            }
            std::fs::write(&target, &bytes).map_err(|error| io("Could not store the pack", error))?;
        }
        Ok(())
    })();
    if let Err(error) = result {
        let _ = std::fs::remove_dir_all(&partial);
        return Err(error);
    }
    let folder = store.join(&pack.sha256);
    let _ = std::fs::remove_dir_all(&folder);
    std::fs::rename(&partial, &folder).map_err(|error| io("Could not store the pack", error))?;
    // The helper reads it whole before it is ever used: a pack it refuses does not stay.
    if let Err(error) = validate(env, &folder, pack) {
        let _ = std::fs::remove_dir_all(&folder);
        return Err(error);
    }
    Ok(folder)
}

fn invalid(pack: &PackRef, why: &str) -> AppError {
    err("pack_invalid", format!("The enemy pack \"{}\" is not one Gunkata can use: {why}.", pack.label()),
        "It was not used and nothing was changed. Tell whoever made the level.")
}

/// Have the helper read and check a pack (`packs validate`): the kit's own reader, which refuses anything
/// outside the format. The pack must be the one `expect` names.
pub fn validate(env: &Env, folder: &Path, expect: &PackRef) -> Result<()> {
    let result = modkit::run_helper(env, &["packs".as_ref(), "validate".as_ref(), folder.as_os_str()], Duration::from_secs(300), None, &|_| {});
    let found = match result {
        Ok(found) => found,
        Err(error) if error.code == "patcher_failed" && error.message.starts_with("The patcher refused") =>
            return Err(invalid(expect, error.message.trim_start_matches("The patcher refused: ").trim_end_matches('.'))),
        Err(error) => return Err(error),
    };
    let read = &found["packs"][0];
    if read["sha256"].as_str() != Some(expect.sha256.as_str()) || read["id"].as_str() != Some(expect.id.as_str()) || read["version"].as_str() != Some(expect.version.as_str()) {
        return Err(mismatch(expect, "it is another pack, or another version of it"));
    }
    Ok(())
}

// ---------------------------------------------------------------- what is on a headset

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct LevelRecord {
    pub slug: String,
    pub title: String,
    /// The packs the level needs that are not the kit's own.
    pub packs: Vec<PackRef>,
    /// The game file was built again without this level's enemies, because a pack it needs could not be had
    /// (`for_patch`). The level does not work until it is sent again; no build asks for its packs meanwhile.
    pub needs_pack: bool,
}

/// The levels this app put on one headset. The key is the level's name there, lower case, without ".zip".
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Headset {
    pub levels: BTreeMap<String, LevelRecord>,
}

pub fn level_key(name: &str) -> String {
    name.strip_suffix(".zip").unwrap_or(name).to_ascii_lowercase()
}

fn record_file(data: &Path, serial: &str) -> PathBuf {
    let safe: String = serial.chars().map(|c| if c.is_ascii_alphanumeric() || c == '-' { c } else { '_' }).collect();
    data.join("headsets").join(format!("{}.json", if safe.is_empty() { "headset".to_string() } else { safe }))
}

pub fn load_records(data: &Path, serial: &str) -> Headset {
    std::fs::read_to_string(record_file(data, serial)).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

pub fn save_records(data: &Path, serial: &str, records: &Headset) -> Result<()> {
    let file = record_file(data, serial);
    std::fs::create_dir_all(file.parent().expect("a file in a folder")).map_err(|error| io("Could not create the headset folder", error))?;
    write_atomic(&file, serde_json::to_string_pretty(records).expect("serialise").as_bytes())
}

fn serial_of(adb: &Adb) -> String {
    adb.serial.clone().unwrap_or_default()
}

/// The records of a headset, without the levels that are no longer on it (removed in the game, by another
/// tool, by a reinstall). The headset is asked; the corrected record is kept.
pub fn reconcile(adb: &Adb, data: &Path) -> Result<Headset> {
    let serial = serial_of(adb);
    if load_records(data, &serial).levels.is_empty() {
        return Ok(Headset::default());
    }
    let present: Vec<String> = device::list_levels(adb)?.iter().map(|level| level_key(&level.name)).collect();
    reconcile_at(data, &serial, &present)
}

/// `reconcile` for any place levels are installed (a headset's serial, or `steam::RECORD_KEY`), given the levels there now.
pub fn reconcile_at(data: &Path, serial: &str, present: &[String]) -> Result<Headset> {
    let serial = serial.to_string();
    let mut records = load_records(data, &serial);
    let before = records.levels.len();
    records.levels.retain(|key, _| present.contains(key));
    if records.levels.len() != before {
        save_records(data, &serial, &records)?;
    }
    Ok(records)
}

/// Note that a level was sent (or, with no packs of its own, forget what an older copy of it needed).
pub fn remember(adb: &Adb, data: &Path, remote_name: &str, record: LevelRecord) -> Result<()> {
    remember_at(data, &serial_of(adb), remote_name, record)
}

pub fn remember_at(data: &Path, serial: &str, remote_name: &str, record: LevelRecord) -> Result<()> {
    let serial = serial.to_string();
    let mut records = load_records(data, &serial);
    let key = level_key(remote_name);
    let changed = if record.packs.is_empty() { records.levels.remove(&key).is_some() } else { records.levels.insert(key, record.clone()) != Some(record) };
    if changed { save_records(data, &serial, &records) } else { Ok(()) }
}

/// Every pack the recorded levels need, once each, with the titles of the levels that need it.
pub fn required(records: &Headset, except: Option<&str>) -> Vec<(PackRef, Vec<String>)> {
    let mut found: Vec<(PackRef, Vec<String>)> = Vec::new();
    for (key, level) in &records.levels {
        if except == Some(key.as_str()) || level.needs_pack {
            continue;
        }
        for pack in &level.packs {
            match found.iter_mut().find(|(have, _)| have.sha256 == pack.sha256) {
                Some((_, titles)) => titles.push(level.title.clone()),
                None => found.push((pack.clone(), vec![level.title.clone()])),
            }
        }
    }
    found.sort_by(|a, b| a.0.id.cmp(&b.0.id));
    found
}

/// What two different packs both claim, if anything: the same id, an enemy set or a prop material of the same name.
pub fn overlap(a: &PackRef, b: &PackRef) -> Option<String> {
    if a.sha256 == b.sha256 {
        return None;
    }
    if a.id == b.id {
        return Some(format!("the enemy pack \"{}\" in two different versions ({} and {})", a.label(), a.version, b.version));
    }
    if let Some(set) = a.enemy_sets.iter().find(|set| b.enemy_sets.contains(set)) {
        return Some(format!("enemies called \"{set}\" from two different packs ({} and {})", a.id, b.id));
    }
    a.prop_materials.iter().find(|name| b.prop_materials.contains(name)).map(|name| format!("a colour called \"{name}\" from two different packs ({} and {})", a.id, b.id))
}

/// A game file holds one pack per id and per name. A level whose packs clash with those of a level that is on
/// the headset is refused, naming both; nothing is resolved silently.
pub fn clash(packs: &[PackRef], title: &str, records: &Headset, own_key: &str) -> Result<()> {
    for (key, level) in &records.levels {
        // A level whose enemies the game file was built without holds no name in it.
        if key == own_key || level.needs_pack {
            continue;
        }
        for (mine, theirs) in packs.iter().flat_map(|mine| level.packs.iter().map(move |theirs| (mine, theirs))) {
            if let Some(what) = overlap(mine, theirs) {
                return Err(err("pack_conflict", format!("\"{title}\" and \"{}\", which is on the headset, cannot be in the game together: they bring {what}.", level.title),
                               format!("Remove \"{}\" on the Installed page first, then send this level again. Nothing was changed.", level.title)));
            }
        }
    }
    for (index, mine) in packs.iter().enumerate() {
        if let Some(what) = packs[index + 1..].iter().find_map(|other| overlap(mine, other)) {
            return Err(err("pack_conflict", format!("\"{title}\" cannot be used: it brings {what}."), "Tell whoever made the level. Nothing was changed."));
        }
    }
    Ok(())
}

/// The packs a build for this headset is to hold besides the kit's own: `first` (a level being sent), what the
/// recorded levels need, and what the game file has now and nothing else claims (kept, so that removing and
/// re-adding a level costs no rebuild). Every one of them must be in the store.
pub fn wanted(env: &Env, records: &Headset, first: &[PackRef], own_key: &str, on_device: &[PackRef], keep: bool) -> Result<modkit::Extra> {
    let mut all: Vec<PackRef> = first.to_vec();
    for (pack, titles) in required(records, Some(own_key)) {
        if all.iter().any(|have| have.sha256 == pack.sha256) {
            continue;
        }
        if let Err(error) = obtain(env, &pack) {
            return Err(err("pack_missing", format!("The enemy pack \"{}\" that \"{}\" needs is no longer on this computer, and it could not be fetched again. {}", pack.label(), titles.join("\", \""), error.message),
                           format!("Send \"{}\" to the headset again (that fetches it), or remove that level on the Installed page. Nothing was changed.", titles[0])));
        }
        all.push(pack);
    }
    if keep {
        for pack in on_device.iter().filter(|pack| !is_builtin(&pack.sha256)) {
            if stored(&env.data, &pack.sha256).is_some() && !all.iter().any(|have| have.sha256 == pack.sha256 || overlap(have, pack).is_some()) {
                all.push(pack.clone());
            }
        }
    }
    all.sort_by(|a, b| a.id.cmp(&b.id));
    let mut folders = Vec::new();
    for pack in &all {
        let folder = stored(&env.data, &pack.sha256).ok_or_else(|| err("pack_missing", format!("The enemy pack \"{}\" is not on this computer.", pack.label()), "Send the level again. Nothing was changed."))?;
        validate(env, &folder, pack)?;
        folders.push(folder);
    }
    Ok(modkit::Extra { refs: all, folders })
}

/// The folder of a pack in the store. A pack that is no longer there is taken again from a level in My levels that
/// keeps it, or fetched again from the library's catalogue (the index lists every pack its levels use, by hash), with every check a first fetch has.
pub fn obtain(env: &Env, pack: &PackRef) -> Result<PathBuf> {
    if let Some(folder) = stored(&env.data, &pack.sha256) {
        return Ok(folder);
    }
    // A level the person built keeps its packs (My levels): read back from there, with every check, before any library.
    if let Some((source, named)) = crate::mine::kept_pack(&env.data, pack) {
        if let Ok(folder) = fetch(env, &source, &named) {
            return Ok(folder);
        }
    }
    let source = library::parse_source(env.library_source())?;
    let (index, _) = library::load_index_cached(&source, Some(&env.data.join("library-cache")))?;
    let listed = index.packs.iter().chain(index.levels.iter().flat_map(|level| level.packs.iter()))
        .find(|listed| listed.sha256 == pack.sha256 && listed.path.as_deref().is_some_and(|path| !path.is_empty()))
        .ok_or_else(|| err("pack_missing", "The level library does not list this pack.", ""))?;
    fetch(env, &source, listed)
}

/// A pack that levels on the headset need and that cannot be had: not on this computer, not in the library.
#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Unavailable {
    pub pack: PackRef,
    /// Titles of the levels that need it.
    pub levels: Vec<String>,
    pub why: String,
}

/// What "Patch my game" is to build for this headset.
#[derive(Debug, Clone, Default)]
pub struct PatchPlan {
    pub extra: modkit::Extra,
    /// Keys and titles of the levels whose enemies the build will not hold (`without_missing`).
    pub left_out: Vec<(String, String)>,
}

pub fn unavailable(missing: &[Unavailable]) -> AppError {
    let mut levels: Vec<String> = missing.iter().flat_map(|one| one.levels.iter().cloned()).collect();
    levels.sort();
    levels.dedup();
    let names: Vec<String> = missing.iter().map(|one| format!("\"{}\"", one.pack.label())).collect();
    let quoted: Vec<String> = levels.iter().map(|title| format!("\"{title}\"")).collect();
    err("packs_unavailable",
        format!("{} on your headset {} the enemy pack{} {}, which is no longer on this computer and could not be fetched again.",
                quoted.join(", "), if levels.len() == 1 { "needs" } else { "need" }, if names.len() == 1 { "" } else { "s" }, names.join(", ")),
        format!("{} Nothing was changed. You can rebuild without {}: {} will then not work until you send {} again, and the app offers to remove {} from the headset. Or cancel, and try again when the level library can be reached.",
                missing.first().map(|one| one.why.clone()).unwrap_or_default(), if names.len() == 1 { "it" } else { "them" },
                if levels.len() == 1 { "that level" } else { "those levels" }, if levels.len() == 1 { "it" } else { "them" }, if levels.len() == 1 { "it" } else { "them" }).trim().to_string())
}

/// The packs the recorded levels of this headset need, for "Patch my game": so that patching again keeps them.
/// A pack that is gone from the store is fetched again from the library. One that cannot be had stops the patch
/// (`packs_unavailable`, naming the levels) unless `without_missing` says to build without it: then the levels
/// that need it are left out of the build and returned, to be marked once the build is on the headset.
pub fn for_patch(env: &Env, adb: &Adb, without_missing: bool) -> Result<PatchPlan> {
    let records = load_records(&env.data, &serial_of(adb));
    if records.levels.values().all(|level| level.packs.is_empty() || level.needs_pack) {
        return Ok(PatchPlan::default());
    }
    let present: Vec<String> = device::list_levels(adb)?.iter().map(|level| level_key(&level.name)).collect();
    for_patch_at(env, &serial_of(adb), &present, without_missing)
}

/// `for_patch` for any place, given the names of the levels there now.
pub fn for_patch_at(env: &Env, serial: &str, present: &[String], without_missing: bool) -> Result<PatchPlan> {
    let records = load_records(&env.data, serial);
    if records.levels.values().all(|level| level.packs.is_empty() || level.needs_pack) {
        return Ok(PatchPlan::default());
    }
    let mut kept = records.clone();
    kept.levels.retain(|key, _| present.contains(key));
    let off = !env.remote.packs_enabled();
    let mut missing: Vec<Unavailable> = Vec::new();
    for (pack, levels) in required(&kept, None) {
        let why = if off { Some("Adding enemies is switched off for the moment while a problem is looked at.".to_string()) }
                  else { obtain(env, &pack).err().map(|error| error.message) };
        if let Some(why) = why {
            missing.push(Unavailable { pack, levels, why });
        }
    }
    if missing.is_empty() {
        return Ok(PatchPlan { extra: wanted(env, &kept, &[], "", &[], false)?, left_out: Vec::new() });
    }
    if !without_missing {
        return Err(unavailable(&missing));
    }
    let gone = |level: &LevelRecord| level.packs.iter().any(|pack| missing.iter().any(|one| one.pack.sha256 == pack.sha256));
    let left_out: Vec<(String, String)> = kept.levels.iter().filter(|(_, level)| !level.needs_pack && gone(level)).map(|(key, level)| (key.clone(), level.title.clone())).collect();
    kept.levels.retain(|_, level| !gone(level));
    Ok(PatchPlan { extra: wanted(env, &kept, &[], "", &[], false)?, left_out })
}

/// The game file on the headset was built without the enemies of these levels: remember that they need their pack.
pub fn mark_needing(adb: &Adb, data: &Path, keys: &[(String, String)]) -> Result<()> {
    mark_needing_at(data, &serial_of(adb), keys)
}

pub fn mark_needing_at(data: &Path, serial: &str, keys: &[(String, String)]) -> Result<()> {
    if keys.is_empty() {
        return Ok(());
    }
    let serial = serial.to_string();
    let mut records = load_records(data, &serial);
    for (key, _) in keys {
        if let Some(level) = records.levels.get_mut(key) {
            level.needs_pack = true;
        }
    }
    save_records(data, &serial, &records)
}

/// Mark, in a list of what is on the headset, the levels that do not work as they are: the ones the game file
/// was rebuilt without (`LevelRecord::needs_pack`), and any imported level, whoever copied it there, that names
/// enemies the Gunkata game file on the headset does not hold (a level put there by hand, or one whose enemies
/// a later build left out).
pub fn flag_installed(env: &Env, adb: &Adb, levels: &mut [device::InstalledLevel]) {
    let file = modkit::game_file_hinted(env, adb).ok();
    flag_installed_at(env, &serial_of(adb), file.as_ref(), levels)
}

/// `flag_installed` for any place, given what Gunkata on its game holds (`file`).
pub fn flag_installed_at(env: &Env, serial: &str, file: Option<&modkit::GameFile>, levels: &mut [device::InstalledLevel]) {
    let records = load_records(&env.data, serial);
    let file = file.filter(|file| file.kind == "patched");
    for level in levels {
        let marked = records.levels.get(&level_key(&level.name)).is_some_and(|record| record.needs_pack);
        let lacking = file.as_ref().is_some_and(|file| level.requires.iter().any(|feature| feature.starts_with("enemySet:") && !file.features.contains(feature)));
        level.needs_pack = marked || lacking;
    }
}

/// After a level was removed from the headset: forget it, and name the packs in the game file that no level
/// on the headset needs any more.
pub fn after_removal(env: &Env, adb: &Adb, name: &str) -> Result<Vec<PackRef>> {
    after_removal_at(env, &serial_of(adb), name, &|| modkit::game_file_hinted(env, adb))
}

/// `after_removal` for any place; `file` says what Gunkata on its game holds, asked only when the level brought packs.
pub fn after_removal_at(env: &Env, serial: &str, name: &str, file: &dyn Fn() -> Result<modkit::GameFile>) -> Result<Vec<PackRef>> {
    let mut records = load_records(&env.data, serial);
    let Some(removed) = records.levels.remove(&level_key(name)) else { return Ok(Vec::new()) };
    save_records(&env.data, serial, &records)?;
    let still: Vec<PackRef> = required(&records, None).into_iter().map(|(pack, _)| pack).collect();
    let file = file()?;
    Ok(removed.packs.into_iter().filter(|pack| !still.iter().any(|have| have.sha256 == pack.sha256) && file.has_pack(&pack.sha256)).collect())
}

pub const SYNC_STEPS: [&str; 2] = ["Checking the headset and what its levels need", "Rebuilding your game file and copying it to the headset"];

/// Build the game file again with exactly the packs the levels on the headset need: how packs nobody needs
/// any more are taken out. With nothing to take out, nothing is built.
pub fn sync(env: &Env, adb: &Adb, job: &mut crate::jobs::Job) -> Result<modkit::Outcome> {
    use crate::jobs::{done, skipped};
    let (extra, file) = job.step(|_| {
        let records = reconcile(adb, &env.data)?;
        let file = modkit::game_file_hinted(env, adb)?;
        if file.kind != "patched" && file.kind != "missing" {
            return Err(modkit::not_ready(&file, &[]));
        }
        let extra = wanted(env, &records, &[], "", &[], false)?;
        let detail = if extra.refs.is_empty() { "No level on the headset needs enemies of its own.".to_string() }
                     else { format!("Needed: {}.", extra.refs.iter().map(PackRef::label).collect::<Vec<_>>().join(", ")) };
        done((extra, file), detail)
    })?;
    let file = job.step(|job| {
        let have: Vec<&str> = file.packs.iter().filter(|pack| !is_builtin(&pack.sha256)).map(|pack| pack.sha256.as_str()).collect();
        if file.kind == "patched" && have.len() == extra.refs.len() && extra.refs.iter().all(|pack| have.contains(&pack.sha256.as_str())) {
            return skipped(file.clone(), "Your game file already holds exactly these.");
        }
        let built = modkit::rebuild(env, adb, job, &extra, "Remove")?;
        done(built, "Done.")
    })?;
    Ok(modkit::Outcome { file, message: "Your game file was rebuilt. Start Pistol Whip on the headset.".into(), needs_pack: Vec::new() })
}

// ---------------------------------------------------------------- the Settings list

/// One pack as the Settings page lists it.
#[derive(Debug, Clone, Serialize, Default, PartialEq)]
pub struct Listed {
    #[serde(flatten)]
    pub pack: PackRef,
    /// Its files are in the store on this computer, and how much room they take.
    pub stored: bool,
    pub stored_bytes: u64,
    /// The game file on the headset holds it.
    pub in_game: bool,
    /// Titles of the levels on the headset that need it.
    pub used_by: Vec<String>,
}

fn folder_bytes(folder: &Path) -> u64 {
    std::fs::read_dir(folder).map(|entries| entries.filter_map(|entry| entry.ok()).map(|entry| {
        let path = entry.path();
        if path.is_dir() { folder_bytes(&path) } else { std::fs::metadata(&path).map(|meta| meta.len()).unwrap_or(0) }
    }).sum()).unwrap_or(0)
}

/// A pack in the store, described from its own pack.json.
fn describe_stored(folder: &Path, sha256: &str) -> PackRef {
    let value: serde_json::Value = std::fs::read(folder.join("pack.json")).ok().and_then(|bytes| serde_json::from_slice(&bytes).ok()).unwrap_or_default();
    let mut pack = PackRef::from_helper(&value);
    pack.sha256 = sha256.to_string();
    pack.description = value["description"].as_str().unwrap_or("").to_string();
    pack.builtin = false;
    pack
}

/// Every pack the app knows of: in the store, in the game file of the headset (when one is given), or needed
/// by a level on it. The kit's own come first.
pub fn list(env: &Env, adb: Option<&Adb>) -> Result<Vec<Listed>> {
    let place = match adb {
        Some(adb) => Some((reconcile(adb, &env.data)?, modkit::game_file_hinted(env, adb)?)),
        None => None,
    };
    list_at(env, place)
}

/// `list` for any place: its records, and what Gunkata on its game holds.
pub fn list_at(env: &Env, place: Option<(Headset, modkit::GameFile)>) -> Result<Vec<Listed>> {
    let mut all: Vec<Listed> = Vec::new();
    let mut add = |pack: PackRef, change: &dyn Fn(&mut Listed)| {
        let at = match all.iter().position(|have| have.pack.sha256 == pack.sha256) {
            Some(at) => at,
            None => {
                all.push(Listed { pack, ..Default::default() });
                all.len() - 1
            }
        };
        change(&mut all[at]);
    };
    if let Some((records, file)) = place {
        for mut pack in file.packs.clone() {
            pack.builtin = is_builtin(&pack.sha256);
            add(pack, &|listed| listed.in_game = true);
        }
        for (pack, titles) in required(&records, None) {
            add(pack, &|listed| listed.used_by = titles.clone());
        }
    }
    if let Ok(entries) = std::fs::read_dir(store_dir(&env.data)) {
        let mut names: Vec<String> = entries.filter_map(|entry| entry.ok()).map(|entry| entry.file_name().to_string_lossy().to_string()).collect();
        names.sort();
        for name in names {
            if let Some(folder) = stored(&env.data, &name) {
                let bytes = folder_bytes(&folder);
                let described = describe_stored(&folder, &name);
                add(described.clone(), &|listed| {
                    listed.stored = true;
                    listed.stored_bytes = bytes;
                    if listed.pack.author.is_empty() { listed.pack.author = described.author.clone(); }
                    if listed.pack.name.is_empty() { listed.pack.name = described.name.clone(); }
                    if listed.pack.enemy_sets.is_empty() { listed.pack.enemy_sets = described.enemy_sets.clone(); }
                });
            }
        }
    }
    for listed in &mut all {
        if listed.pack.builtin && listed.pack.author.is_empty() {
            listed.pack.author = "Gunkata".into();
        }
    }
    all.sort_by(|a, b| (!a.pack.builtin, a.pack.label().to_lowercase()).cmp(&(!b.pack.builtin, b.pack.label().to_lowercase())));
    Ok(all)
}

/// Take a pack out of the store. Refused while a level on the headset needs it or the game file holds it
/// (`pack_in_game`: the window offers the rebuild that takes it out first); never possible for the kit's own.
pub fn remove(env: &Env, adb: Option<&Adb>, sha256: &str) -> Result<()> {
    remove_with(env, &|| list(env, adb), sha256)
}

/// `remove`, with the list of packs (and where each is used) from any place.
pub fn remove_with(env: &Env, listed: &dyn Fn() -> Result<Vec<Listed>>, sha256: &str) -> Result<()> {
    if is_builtin(sha256) {
        return Err(err("pack_builtin", "This pack is part of Gunkata itself and cannot be removed.", "\"Restore original game\" on this page takes all of Gunkata off your game."));
    }
    if !hash_ok(sha256) {
        return Err(err("bad_input", "That is not a pack.", ""));
    }
    if let Some(found) = listed()?.into_iter().find(|listed| listed.pack.sha256 == sha256) {
        if !found.used_by.is_empty() {
            return Err(err("pack_in_use", format!("\"{}\" is needed by a level on your headset: {}.", found.pack.label(), found.used_by.join(", ")),
                           "Remove that level on the Installed page first. Nothing was changed."));
        }
        if found.in_game {
            return Err(err("pack_in_game", format!("\"{}\" is in the game file on your headset.", found.pack.label()),
                           format!("Taking it out means building your game file again. {REBUILD_TIME} Nothing was changed.")));
        }
    }
    let folder = store_dir(&env.data).join(sha256);
    if folder.is_dir() {
        std::fs::remove_dir_all(&folder).map_err(|error| io("Could not remove the pack", error))?;
    }
    Ok(())
}
