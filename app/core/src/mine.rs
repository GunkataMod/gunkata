//! "My levels": levels the person built themselves (the ZIP `python3 -m gunkata cinematic` writes, with the song and
//! the game's sequence definitions inside), kept by the app and installed by the same paths and checks as library levels.
//!
//! A built level never leaves this computer: nothing here makes a network call, nothing is uploaded. The app keeps its
//! own copy (`<data>/my-levels/levels/<id>/level.zip`), so the person's file is only ever read. A ZIP is read, never
//! unpacked: nothing in it is run, and nothing is written from it except its cover picture, to a fixed name. A level's
//! own enemy packs (`Name.packs/<id>/` beside the ZIP) are copied file by file, only the files their `pack.json`
//! lists, every hash checked, links refused.
//!
//! `<data>/my-levels/inbox/` is where `tools/add_to_app.py` leaves copies for the app to take in. Any program on the
//! computer can write there, so whatever is found goes through exactly the checks of the "Add a level I built"
//! button, and an import only ever adds to the list: only "Install", pressed by the person, sends anything to a game.
use crate::adb::Adb;
use crate::audio::levelzip::{self, Entry as ZipEntry};
use crate::audio::vorbis;
use crate::device;
use crate::error::{err, io, AppError, Result};
use crate::hashing::{sha256_bytes, sha256_file};
use crate::install::{self, AudioReport, Dest, Installed, Request};
use crate::jobs::{done, skipped, Job};
use crate::library::Source;
use crate::modkit;
use crate::packs::{self, PackRef};
use crate::settings::write_atomic;
use crate::submit;
use crate::Env;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::io::Read;
use std::sync::{Mutex, MutexGuard};

/// The largest level ZIP the app takes, checked before it is read.
pub const MAX_ZIP_BYTES: u64 = 256 * 1024 * 1024;
pub const MAX_ENTRIES: usize = 512;
/// All entries together, unpacked.
pub const MAX_UNPACKED: u64 = 1024 * 1024 * 1024;
pub const MAX_NAME: usize = 200;
/// The cover picture kept beside the level.
pub const MAX_COVER: u64 = 4 * 1024 * 1024;
/// How many refused inbox files are remembered.
pub const MAX_REJECTED: usize = 20;
/// The longest id: the slug of the title, cut short.
const MAX_ID: usize = 80;

pub const READ_STEP: &str = "Reading your level";
/// The file in `<data>/my-levels` that says which app made the folder ready: the hand-off tool reads it.
pub const VERSION_FILE: &str = "app-version";
/// Names Windows keeps for devices: a level id that is one of them gets a suffix.
const RESERVED: [&str; 22] = ["con", "prn", "aux", "nul", "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
                              "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9"];

/// One kept level, sent to the window as it is.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Entry {
    pub id: String,
    pub title: String,
    pub song_title: String,
    pub artist: String,
    pub mapper: String,
    pub description: String,
    /// "gunkata" (uses something the kit adds, or brings enemies of its own) or "stock".
    pub kind: String,
    /// The kit features it uses, as the Submit page finds them.
    pub requires: Vec<String>,
    /// The packs it names (its `gunkata.pw_meta`), the kit's own marked.
    pub packs: Vec<PackRef>,
    pub sha256: String,
    pub bytes: u64,
    pub seconds: f64,
    /// Unix seconds.
    pub added: i64,
    pub updated: i64,
    /// 1 when first added; one more each time a different build of it is added.
    pub revision: u32,
    pub has_cover: bool,
    /// The file name it was added from, for display only (never a path).
    pub source_name: String,
    /// What it is called in a game's levels folder: `Gunkata-my-<id>.zip`, and the folder the game imports it into.
    pub remote_zip: String,
    pub remote_folder: String,
    /// The app's own copy, for the Submit page.
    pub zip_path: String,
    /// The build installed in each place (a headset's serial, or "steam-pc"), as this app installed it.
    pub installs: BTreeMap<String, InstallState>,
    /// The build this one replaced is kept (`levels/<id>.prev/`) and can be put back with `restore_previous`.
    pub has_previous: bool,
    /// Empty when there is none.
    pub previous_sha256: String,
    pub previous_updated: i64,
    pub previous_source_name: String,
    /// How the last add arrived: "inbox", "button", or "" (not known).
    pub updated_from: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct InstallState {
    pub sha256: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct Added {
    pub entry: Entry,
    /// "added", "updated" or "same".
    pub outcome: String,
}

/// A file from the inbox that was not taken in, and why. Shown until dismissed.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Rejected {
    pub name: String,
    pub code: String,
    pub message: String,
    pub hint: String,
    pub when: i64,
}

#[derive(Debug, Clone, Serialize, Default)]
pub struct Imported {
    pub added: Vec<Added>,
    pub rejected: Vec<Rejected>,
}

/// A level that passed every check, with exactly the bytes that were checked: what `add` keeps.
pub struct Inspected {
    pub entry: Entry,
    pub cover: Option<Vec<u8>>,
    bytes: Vec<u8>,
    /// The level's own packs, each with its files as read and checked (pack.json first).
    own: Vec<(PackRef, PackFiles)>,
}

/// A pack's files as read and checked: (name, bytes), pack.json first.
type PackFiles = Vec<(String, Vec<u8>)>;

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
#[serde(default)]
struct Index {
    format: u32,
    levels: Vec<Entry>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
struct InstallRecord {
    sha256: String,
    remote: String,
}

/// place -> id -> what was installed there.
type Records = BTreeMap<String, BTreeMap<String, InstallRecord>>;

/// One writer at a time for the index and the records, whoever asks (the window, an inbox import, an install).
static LOCK: Mutex<()> = Mutex::new(());
/// One inbox import at a time (the window asks on every focus). The checks run under this, not under `LOCK`.
static IMPORT: Mutex<()> = Mutex::new(());

fn lock() -> MutexGuard<'static, ()> {
    LOCK.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
}

/// What a level is called in a game's levels folder: `Gunkata-my_<id>.zip`. The underscore is a character
/// `device::slugify` never gives, so no library level (`Gunkata-<slug>.zip`, even one whose slug starts "my-") has this name.
pub fn remote_zip(id: &str) -> String {
    format!("Gunkata-my_{id}.zip")
}

/// The slug a level is recorded under with its packs (`packs::LevelRecord`).
fn record_slug(id: &str) -> String {
    format!("my_{id}")
}

/// A level id: lower-case letters, digits and dashes, at most `MAX_ID`, never a name Windows keeps.
pub fn id_ok(id: &str) -> bool {
    !id.is_empty() && id.len() <= MAX_ID + 8 && id.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
        && !RESERVED.contains(&id)
}

/// A pack id that may be a folder name on every system: `[a-z0-9]+([.-][a-z0-9]+)*`, at most 64.
pub fn pack_id_ok(id: &str) -> bool {
    id.len() <= 64 && !id.is_empty() && id.split(['.', '-']).all(|part| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit()))
}

/// Read a plain file whole, at most `limit` bytes: refused when it is a link, not a regular file (a device, a pipe),
/// or larger. The size is checked on the opened file and the read is bounded too, so a file changed in between
/// cannot make it read without end.
fn read_bounded(path: &Path, limit: u64) -> std::result::Result<Vec<u8>, &'static str> {
    let before = std::fs::symlink_metadata(path).map_err(|_| "it is missing")?;
    if before.file_type().is_symlink() || !before.is_file() {
        return Err("it is not a plain file");
    }
    // Swapped for a link or a pipe since the look above: the open refuses the link and does not wait on the pipe.
    let file = open_nonblocking(path, true).map_err(|_| "it could not be read")?;
    let meta = file.metadata().map_err(|_| "it could not be read")?;
    if !meta.is_file() {
        return Err("it is not a plain file");
    }
    if meta.len() > limit {
        return Err("it is too large");
    }
    let mut bytes = Vec::with_capacity(meta.len() as usize);
    file.take(limit + 1).read_to_end(&mut bytes).map_err(|_| "it could not be read")?;
    if bytes.len() as u64 > limit {
        return Err("it is too large");
    }
    Ok(bytes)
}

/// Open a file for reading without waiting: a pipe opens at once (and is then refused by its type), and with
/// `no_follow` a link is not opened at all. On a system without these flags, an ordinary open.
pub(crate) fn open_nonblocking(path: &Path, no_follow: bool) -> std::io::Result<std::fs::File> {
    let mut options = std::fs::OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        #[cfg(target_os = "linux")]
        const FLAGS: (i32, i32) = (0o4000, 0o400000);
        #[cfg(target_os = "macos")]
        const FLAGS: (i32, i32) = (0x0004, 0x0100);
        #[cfg(not(any(target_os = "linux", target_os = "macos")))]
        const FLAGS: (i32, i32) = (0, 0);
        options.custom_flags(FLAGS.0 | if no_follow { FLAGS.1 } else { 0 });
    }
    #[cfg(not(unix))]
    let _ = no_follow;
    options.open(path)
}

/// The largest list file (index, records, refusals) that is read.
const MAX_LIST: u64 = 8 * 1024 * 1024;
/// The largest JSON inside a level that is parsed (level.pw, gunkata.pw_meta, a sequence dictionary).
pub const MAX_JSON: u64 = 16 * 1024 * 1024;

fn unsafe_folder(path: &Path) -> AppError {
    err("unsafe_folder", format!("The app's folder {} is a link to somewhere else, so nothing was read from it or changed in it.", path.display()),
        "Delete that link (not what it points at); the app makes the folder again.")
}

/// `my-levels` and `my-levels/levels` are real folders, or not there yet: never links (or junctions) through which a
/// write, a rename or a removal could reach another folder.
fn real_dirs(data: &Path) -> Result<()> {
    for path in [dir(data), levels_dir(data)] {
        if let Ok(meta) = std::fs::symlink_metadata(&path) {
            if meta.file_type().is_symlink() || !meta.is_dir() {
                return Err(unsafe_folder(&path));
            }
        }
    }
    Ok(())
}

/// Make `my-levels` and `my-levels/levels` (never through a link), then check them.
fn make_dirs(data: &Path) -> Result<()> {
    real_dirs(data)?;
    std::fs::create_dir_all(data).map_err(|error| io("Could not create the app's folder", error))?;
    for path in [dir(data), levels_dir(data)] {
        if std::fs::symlink_metadata(&path).is_err() {
            std::fs::create_dir(&path).map_err(|error| io("Could not create the My levels folder", error))?;
        }
    }
    real_dirs(data)
}

fn read_json<T: serde::de::DeserializeOwned + Default>(path: &Path) -> T {
    read_bounded(path, MAX_LIST).ok().and_then(|bytes| serde_json::from_slice(&bytes).ok()).unwrap_or_default()
}

pub fn dir(data: &Path) -> PathBuf {
    data.join("my-levels")
}

pub fn inbox(data: &Path) -> PathBuf {
    dir(data).join("inbox")
}

fn levels_dir(data: &Path) -> PathBuf {
    dir(data).join("levels")
}

fn index_file(data: &Path) -> PathBuf {
    dir(data).join("index.json")
}

fn records_file(data: &Path) -> PathBuf {
    dir(data).join("installed.json")
}

fn rejected_file(data: &Path) -> PathBuf {
    dir(data).join("rejected.json")
}

fn now() -> i64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|elapsed| elapsed.as_secs() as i64).unwrap_or(0)
}

fn load_index(data: &Path) -> Index {
    read_json(&index_file(data))
}

fn save_index(data: &Path, index: &Index) -> Result<()> {
    make_dirs(data)?;
    let mut kept = index.clone();
    kept.format = 1;
    for entry in &mut kept.levels {
        // Where things are and what is installed are worked out when the list is read, never kept twice.
        entry.installs.clear();
        entry.zip_path.clear();
    }
    write_atomic(&index_file(data), serde_json::to_string_pretty(&kept).expect("an index serialises").as_bytes())
}

fn load_records(data: &Path) -> Records {
    read_json(&records_file(data))
}

fn save_records(data: &Path, records: &Records) -> Result<()> {
    make_dirs(data)?;
    write_atomic(&records_file(data), serde_json::to_string_pretty(records).expect("records serialise").as_bytes())
}

/// Note which build of a level was installed in a place, so the window can say "a newer build is ready".
fn remember_install(data: &Path, place: &str, id: &str, sha256: &str, remote: &str) -> Result<()> {
    let _guard = lock();
    let mut records = load_records(data);
    records.entry(place.to_string()).or_default().insert(id.to_string(), InstallRecord { sha256: sha256.into(), remote: remote.into() });
    save_records(data, &records)
}

/// An entry as the window gets it: its copy's path and what is installed where.
fn completed(data: &Path, records: &Records, mut entry: Entry) -> Entry {
    entry.zip_path = levels_dir(data).join(&entry.id).join("level.zip").to_string_lossy().to_string();
    entry.remote_zip = remote_zip(&entry.id);
    if !levels_dir(data).join(format!("{}.prev", entry.id)).join("level.zip").is_file() {
        entry.has_previous = false;
        entry.previous_sha256.clear();
        entry.previous_updated = 0;
        entry.previous_source_name.clear();
    }
    entry.remote_folder = entry.remote_zip.trim_end_matches(".zip").to_string();
    entry.installs = records.iter().filter_map(|(place, levels)| levels.get(&entry.id).map(|record| (place.clone(), InstallState { sha256: record.sha256.clone() }))).collect();
    entry
}

// ---------------------------------------------------------------- reading a built level

fn not_a_level(why: &str) -> AppError {
    err("not_a_level", format!("This is not a level you built: {why}."),
        "Choose the ZIP the level builder wrote (python3 -m gunkata cinematic), the one with the song in it.")
}

fn unsafe_zip(why: &str) -> AppError {
    err("unsafe_zip", format!("This ZIP was not added: {why}."),
        "A level the builder wrote never holds such a thing. Build the level again and choose the new ZIP. Nothing was added.")
}

/// An entry name that could reach outside a folder, or that systems read differently.
fn name_problem(name: &str) -> Option<&'static str> {
    if name.is_empty() {
        Some("an entry has no name")
    } else if name.len() > MAX_NAME {
        Some("an entry has a very long name")
    } else if name.contains('\\') || name.contains(':') || name.chars().any(char::is_control) {
        Some("an entry name holds a backslash, a colon or a control character")
    } else if name.starts_with('/') || name.split('/').any(|part| part == "." || part == "..") {
        Some("an entry name points outside the level")
    } else {
        None
    }
}

/// The entry's Unix file type says it is a symbolic link.
fn is_link(entry: &ZipEntry) -> bool {
    (entry.external >> 16) & 0o170000 == 0o120000
}

fn is_picture(bytes: &[u8]) -> bool {
    bytes.starts_with(b"\x89PNG\r\n\x1a\n") || bytes.starts_with(b"\xff\xd8\xff")
}

/// The id a title comes to: its slug, cut short, "level" when nothing is left.
pub fn id_for(title: &str) -> String {
    let slug = device::slugify(title);
    let cut: String = slug.chars().take(MAX_ID).collect();
    let cut = cut.trim_end_matches('-').to_string();
    if cut.is_empty() { "level".into() } else if RESERVED.contains(&cut.as_str()) { format!("{cut}-level") } else { cut }
}

/// Check a built level, without keeping anything: the same checks for the "Add a level I built" button and for the inbox.
pub fn inspect(env: &Env, zip: &Path) -> Result<Inspected> {
    let meta = std::fs::symlink_metadata(zip).map_err(|error| io(&format!("Could not read {}", zip.display()), error))?;
    if meta.file_type().is_symlink() {
        return Err(not_a_level("it is a link to another file, and links are not followed"));
    }
    let bytes = read_bounded(zip, MAX_ZIP_BYTES).map_err(|why| match why {
        "it is too large" => not_a_level(&format!("it is larger than {} MB", MAX_ZIP_BYTES >> 20)),
        "it could not be read" => err("io", format!("Could not read {}.", zip.display()), "Check the file is there and readable."),
        _ => not_a_level("it is not a file"),
    })?;
    // The count is read from the directory before any entry is copied.
    if levelzip::count(&bytes).map_err(|_| not_a_level("it is not a ZIP this app can read"))? > MAX_ENTRIES {
        return Err(not_a_level(&format!("it holds more than {MAX_ENTRIES} files")));
    }
    let entries = levelzip::read(&bytes).map_err(|_| not_a_level("it is not a ZIP this app can read"))?;
    if entries.len() > MAX_ENTRIES {
        return Err(not_a_level(&format!("it holds more than {MAX_ENTRIES} files")));
    }
    let mut names: Vec<&str> = Vec::with_capacity(entries.len());
    let mut unpacked: u64 = 0;
    for entry in &entries {
        if let Some(problem) = name_problem(&entry.name) {
            return Err(unsafe_zip(problem));
        }
        if is_link(entry) {
            return Err(unsafe_zip("an entry is a link to somewhere else"));
        }
        if names.contains(&entry.name.as_str()) {
            return Err(unsafe_zip("two entries have the same name"));
        }
        names.push(&entry.name);
        unpacked += entry.uncompressed_size as u64;
        let parsed = entry.name == "level.pw" || entry.name == "gunkata.pw_meta" || entry.name.ends_with(crate::sequences::SUFFIX);
        if parsed && entry.uncompressed_size as u64 > MAX_JSON {
            return Err(not_a_level(&format!("{} is larger than a level file may be", entry.name)));
        }
    }
    if unpacked > MAX_UNPACKED {
        return Err(not_a_level("unpacked it would be larger than 1 GB"));
    }
    let find = |name: &str| entries.iter().find(|entry| entry.name == name);
    // level.pw is read here once more only to tell a JSON object from anything else; the Submit page's reader does the rest.
    let text = find("level.pw").ok_or_else(|| not_a_level("it has no level.pw"))?.content().map_err(|_| not_a_level("its level.pw is damaged"))?;
    let level: serde_json::Value = serde_json::from_str(String::from_utf8_lossy(&text).trim_start_matches('\u{feff}')).map_err(|_| not_a_level("level.pw is not JSON"))?;
    if !level.is_object() {
        return Err(not_a_level("level.pw does not describe a level"));
    }
    match &level["songLocation"] {
        serde_json::Value::Null => {}
        serde_json::Value::String(song) if song.is_empty() || (name_problem(song).is_none() && !song.contains('/')) => {}
        _ => return Err(not_a_level("level.pw names its song in a way the game does not read")),
    }
    let opened = submit::opened_from(&entries, false)?;
    vorbis::ogg_info(&opened.song).map_err(|_| not_a_level("its song is not Ogg Vorbis"))?;
    // What the game's loader opens: the shared art, the sequence dictionary and the first map's beat file. The level
    // list itself skips a level whose previewTime is not a whole number (docs/format.md, "How the game reads a scene").
    for key in ["sharedLevelArt", "sequenceDictionary"] {
        match &level[key] {
            serde_json::Value::Null => {}
            serde_json::Value::String(name) if name.is_empty() || find(name).is_some() => {}
            serde_json::Value::String(name) => return Err(not_a_level(&format!("level.pw names {name}, which is not in the ZIP"))),
            _ => return Err(not_a_level(&format!("{key} in level.pw is not a file name"))),
        }
    }
    let maps = level["maps"].as_array().filter(|maps| !maps.is_empty()).ok_or_else(|| not_a_level("level.pw names no chart"))?;
    for map in maps {
        let map = map.as_str().ok_or_else(|| not_a_level("level.pw names a chart in a way the game does not read"))?;
        if find(&format!("{map}.pw_beat")).is_none() {
            return Err(not_a_level(&format!("its chart {map}.pw_beat is not in the ZIP")));
        }
    }
    let preview_ok = match &level["previewTime"] {
        serde_json::Value::Null => true,
        serde_json::Value::Number(number) => number.as_i64().is_some_and(|value| i32::try_from(value).is_ok()),
        serde_json::Value::String(text) => text.trim().parse::<i32>().is_ok(),
        _ => false,
    };
    if !preview_ok {
        return Err(not_a_level("its previewTime is not a whole number, so the game would leave it out of its list"));
    }
    let described = submit::described_from(&opened, zip);
    // The level's own packs: beside the ZIP (`Name.packs/<id>/`), or already on this computer.
    let own = packs::needed(&opened.packs);
    let beside = submit::packs_dir(zip);
    let mut checked = Vec::new();
    for pack in &own {
        if !pack_id_ok(&pack.id) {
            return Err(not_a_level("it names an enemy pack whose name is not a folder name"));
        }
        let id = pack.id.as_str();
        let folder = beside.join(id);
        let source = if std::fs::symlink_metadata(&folder).is_ok() { Some(folder) } else { packs::stored(&env.data, &pack.sha256) };
        let Some(source) = source else {
            let name = zip.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default();
            return Err(err("packs_missing", "This level brings its own enemies, and their folder was not found beside the ZIP.",
                           format!("Put the folder \"{}\" next to \"{name}\" (the builder writes it there: {}/{id}/pack.json), then add the level again. Nothing was added.",
                                   beside.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default(), beside.display())));
        };
        checked.push((pack.clone(), read_pack(&source, pack)?));
    }
    let cover = {
        let name = level["art"].as_str().filter(|name| !name.is_empty()).unwrap_or("cover.png");
        find(name).filter(|entry| entry.uncompressed_size as u64 <= MAX_COVER).and_then(|entry| entry.content().ok())
            .filter(|bytes| bytes.len() as u64 <= MAX_COVER && is_picture(bytes))
    };
    let id = id_for(&described.title);
    let remote_zip = remote_zip(&id);
    let entry = Entry {
        kind: if described.requires.is_empty() && own.is_empty() { "stock" } else { "gunkata" }.into(),
        title: described.title, song_title: described.song_title, artist: described.artist, mapper: described.mapper, description: described.description,
        requires: described.requires, packs: described.packs, sha256: sha256_bytes(&bytes), bytes: bytes.len() as u64, seconds: described.seconds,
        has_cover: cover.is_some(), source_name: zip.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default(),
        remote_folder: remote_zip.trim_end_matches(".zip").to_string(), remote_zip, zip_path: levels_dir(&env.data).join(&id).join("level.zip").to_string_lossy().to_string(),
        id, ..Default::default()
    };
    Ok(Inspected { entry, cover, bytes, own: checked })
}

fn pack_invalid(pack: &PackRef, why: &str) -> AppError {
    err("pack_invalid", format!("The enemy pack \"{}\" of this level cannot be used: {why}.", pack.label()),
        "Build the pack again with the builder (python3 -m gunkata pack build), then the level, and add the new ZIP. Nothing was added.")
}

fn pack_mismatch(pack: &PackRef, why: &str) -> AppError {
    err("pack_hash_mismatch", format!("The enemy pack \"{}\" beside the ZIP is not the one this level was built with: {why}.", pack.label()),
        "Build the level again, so that the ZIP and its \"Name.packs\" folder belong together, and add the new ZIP. Nothing was added.")
}

/// A path that is there and is not a link. `dir`: a folder, else a file.
fn plain(path: &Path, dir: bool) -> std::result::Result<std::fs::Metadata, &'static str> {
    let meta = std::fs::symlink_metadata(path).map_err(|_| "a file it lists is missing")?;
    if meta.file_type().is_symlink() {
        return Err("it holds a link to somewhere else, and links are not followed");
    }
    if dir != meta.is_dir() || (!dir && !meta.is_file()) {
        return Err("it holds something that is not a plain file or folder");
    }
    Ok(meta)
}

/// Read one pack folder with care: no links (the folder, its subfolders or its files), pack.json the one the level
/// names, and only the files pack.json lists, each within the format's limits and with its own hash.
fn read_pack(folder: &Path, pack: &PackRef) -> Result<PackFiles> {
    plain(folder, true).map_err(|why| pack_invalid(pack, why))?;
    let json_path = folder.join("pack.json");
    plain(&json_path, false).map_err(|why| if why.contains("missing") { pack_invalid(pack, "it has no pack.json") } else { pack_invalid(pack, why) })?;
    let json = read_bounded(&json_path, packs::MAX_JSON).map_err(|why| pack_invalid(pack, &format!("its pack.json cannot be used: {why}")))?;
    if sha256_bytes(&json) != pack.sha256 {
        return Err(pack_mismatch(pack, "its pack.json has another hash"));
    }
    let described: serde_json::Value = serde_json::from_slice(&json).map_err(|_| pack_invalid(pack, "its pack.json is not JSON"))?;
    let files = described["files"].as_object().cloned().unwrap_or_default();
    if files.len() > packs::MAX_FILES {
        return Err(pack_invalid(pack, "it lists too many files"));
    }
    let mut out = vec![("pack.json".to_string(), json.clone())];
    let mut total = json.len() as u64;
    for (name, listed) in &files {
        if !packs::file_name_ok(name) {
            return Err(pack_invalid(pack, "it lists a file name a pack may not have"));
        }
        if let Some((sub, _)) = name.split_once('/') {
            plain(&folder.join(sub), true).map_err(|why| pack_invalid(pack, why))?;
        }
        let path = folder.join(name);
        let meta = plain(&path, false).map_err(|why| pack_invalid(pack, why))?;
        let size = listed["bytes"].as_u64().unwrap_or(u64::MAX);
        total = total.saturating_add(size);
        if size > packs::MAX_FILE || total > packs::MAX_PACK {
            return Err(pack_invalid(pack, "it is larger than a pack may be"));
        }
        if meta.len() != size {
            return Err(pack_mismatch(pack, &format!("the file {name} has another size")));
        }
        let bytes = read_bounded(&path, size).map_err(|why| pack_invalid(pack, &format!("the file {name} cannot be used: {why}")))?;
        if bytes.len() as u64 != size || Some(sha256_bytes(&bytes).as_str()) != listed["sha256"].as_str() {
            return Err(pack_mismatch(pack, &format!("the file {name} has another hash")));
        }
        out.push((name.clone(), bytes));
    }
    Ok(out)
}

// ---------------------------------------------------------------- the list

/// Add a built level, or replace the copy of the same level (the same id) with this build.
/// Add a level the person chose with the button.
pub fn add(env: &Env, zip: &Path) -> Result<Added> {
    add_from(env, zip, "button")
}

/// Titles compared as a person would: trimmed, case ignored.
fn same_title(a: &str, b: &str) -> bool {
    a.trim().to_lowercase() == b.trim().to_lowercase()
}

/// The id for a title not yet in the list: its slug, or (when the slug is empty, or another title has it already)
/// the slug or "level" with the first hex digits of the title's hash. Two different titles never share an id.
fn new_id(data: &Path, index: &Index, title: &str) -> String {
    let slug = id_for(title);
    let taken = |id: &str| index.levels.iter().any(|entry| entry.id == id) || std::fs::symlink_metadata(levels_dir(data).join(id)).is_ok();
    if !device::slugify(title).is_empty() && !taken(&slug) {
        return slug;
    }
    let hash = sha256_bytes(title.trim().as_bytes());
    let stem = if device::slugify(title).is_empty() { "level".to_string() } else { slug };
    [6, 12, 64].iter().map(|digits| format!("{stem}-{}", &hash[..*digits])).find(|id| !taken(id)).unwrap_or_else(|| format!("{stem}-{hash}"))
}

/// `add`, saying how the file arrived ("button" or "inbox").
fn add_from(env: &Env, zip: &Path, from: &str) -> Result<Added> {
    // The checks read the whole file and run without the lock; it is taken only to change the list and the folders.
    let mut inspected = inspect(env, zip)?;
    let _guard = lock();
    make_dirs(&env.data)?;
    recover(env);
    let mut index = load_index(&env.data);
    let records = load_records(&env.data);
    // The same level is the same title; a new title gets an id no other title has.
    let at = index.levels.iter().position(|entry| same_title(&entry.title, &inspected.entry.title));
    let id = match at {
        Some(at) => index.levels[at].id.clone(),
        None => new_id(&env.data, &index, &inspected.entry.title),
    };
    inspected.entry.id = id.clone();
    let folder = levels_dir(&env.data).join(&id);
    if let Some(old) = at.map(|at| &index.levels[at]) {
        let whole = std::fs::metadata(folder.join("level.zip")).is_ok_and(|meta| meta.len() == old.bytes)
            && inspected.own.iter().all(|(pack, _)| pack_id_ok(&pack.id) && folder.join("level.packs").join(&pack.id).join("pack.json").is_file());
        if old.sha256 == inspected.entry.sha256 && whole {
            return Ok(Added { entry: completed(&env.data, &records, old.clone()), outcome: "same".into() });
        }
    }
    // A different build of a level already kept: the one there now is kept as the previous build.
    let replacing = at.is_some_and(|at| index.levels[at].sha256 != inspected.entry.sha256);
    keep(&env.data, &id, &inspected, replacing)?;
    let mut entry = inspected.entry;
    let time = now();
    let outcome = match at {
        Some(at) => {
            let old = &index.levels[at];
            let same = old.sha256 == entry.sha256;
            entry.added = old.added;
            entry.revision = if same { old.revision.max(1) } else { old.revision.max(1) + 1 };
            entry.updated = if same { old.updated } else { time };
            entry.updated_from = if same { old.updated_from.clone() } else { from.to_string() };
            if same {
                entry.has_previous = old.has_previous;
                entry.previous_sha256 = old.previous_sha256.clone();
                entry.previous_updated = old.previous_updated;
                entry.previous_source_name = old.previous_source_name.clone();
            } else {
                entry.has_previous = true;
                entry.previous_sha256 = old.sha256.clone();
                entry.previous_updated = old.updated;
                entry.previous_source_name = old.source_name.clone();
            }
            index.levels[at] = entry.clone();
            if same { "same" } else { "updated" }
        }
        None => {
            entry.added = time;
            entry.updated = time;
            entry.updated_from = from.to_string();
            entry.revision = 1;
            index.levels.push(entry.clone());
            "added"
        }
    };
    save_index(&env.data, &index)?;
    Ok(Added { entry: completed(&env.data, &records, entry), outcome: outcome.into() })
}

/// Write the level's folder whole beside the old one, then put it in its place. `keep_previous`: the folder that was
/// there becomes `<id>.prev` (the one previous build), and an older `.prev` goes only once the new build is in place.
/// The index is saved after this; `recover` finishes a replace that was cut off in between.
fn keep(data: &Path, id: &str, inspected: &Inspected, keep_previous: bool) -> Result<()> {
    make_dirs(data)?;
    if !id_ok(id) {
        return Err(not_found());
    }
    let base = levels_dir(data);
    let partial = base.join(format!("{id}.part"));
    let old = base.join(format!("{id}.old"));
    let target = base.join(id);
    remove_path(&partial);
    remove_path(&old);
    std::fs::create_dir(&partial).map_err(|error| io("Could not keep the level", error))?;
    let written = (|| {
        let write = |path: &Path, bytes: &[u8]| {
            if let Some(parent) = path.parent() {
                std::fs::create_dir_all(parent).map_err(|error| io("Could not keep the level", error))?;
            }
            std::fs::write(path, bytes).map_err(|error| io("Could not keep the level", error))
        };
        write(&partial.join("level.zip"), &inspected.bytes)?;
        if let Some(cover) = &inspected.cover {
            write(&partial.join("cover.png"), cover)?;
        }
        for (pack, files) in &inspected.own {
            if !pack_id_ok(&pack.id) {
                return Err(not_a_level("it names an enemy pack whose name is not a folder name"));
            }
            let folder = partial.join("level.packs").join(&pack.id);
            for (name, bytes) in files {
                write(&folder.join(name), bytes)?;
            }
        }
        Ok(())
    })();
    if let Err(error) = written {
        remove_path(&partial);
        return Err(error);
    }
    if std::fs::symlink_metadata(&target).is_ok() {
        std::fs::rename(&target, &old).map_err(|error| {
            remove_path(&partial);
            io("Could not replace the kept copy of the level", error)
        })?;
    }
    if let Err(error) = std::fs::rename(&partial, &target) {
        let _ = std::fs::rename(&old, &target);
        remove_path(&partial);
        return Err(io("Could not keep the level", error));
    }
    if keep_previous && std::fs::symlink_metadata(&old).is_ok() {
        let previous = base.join(format!("{id}.prev"));
        remove_path(&previous);
        std::fs::rename(&old, &previous).map_err(|error| io("Could not keep the previous build of the level", error))?;
    } else {
        remove_path(&old);
    }
    Ok(())
}

/// Remove a file, a folder or a link (the link itself, never what it points at). Quietly: it may not be there.
fn remove_path(path: &Path) {
    match std::fs::symlink_metadata(path) {
        Ok(meta) if meta.is_dir() => { let _ = std::fs::remove_dir_all(path); }
        Ok(_) => { let _ = std::fs::remove_file(path); }
        Err(_) => {}
    }
}

/// The sha256 of a kept build's level.zip, when the folder is a real folder holding one.
fn build_hash(folder: &Path) -> Option<String> {
    if !real_dir(folder) {
        return None;
    }
    let zip = folder.join("level.zip");
    std::fs::symlink_metadata(&zip).ok().filter(|meta| meta.is_file())?;
    sha256_file(&zip).ok()
}

/// Put right what a replace or a restore cut off (a crash, a power cut), so that no build the index lists is lost and
/// the index names the build its folder holds. Called with the lock held.
///
/// - `<id>.old` (a replace stopped after moving the current build aside): with `<id>` missing it goes back. With `<id>`
///   there and the index still naming the `.old` build, the replace got as far as putting the new build in place but
///   the index was not saved: the replace is finished (the index is updated from the new build, checked as on adding,
///   and `.old` becomes `.prev`). Otherwise `.old` becomes `.prev` when there is none, and goes when it duplicates one.
/// - `<id>.swap` (a restore stopped between its renames) goes back into the empty place.
/// - A folder whose build is not the one the index names, while `.prev` holds that build (a restore whose index was
///   not saved): the two are swapped back.
/// - `.part` folders, and links in any of these places, are removed (the link, not what it points at).
fn recover(env: &Env) {
    let data = &env.data;
    if real_dirs(data).is_err() {
        return;
    }
    let base = levels_dir(data);
    if !real_dir(&base) {
        return;
    }
    let Ok(listing) = std::fs::read_dir(&base) else { return };
    let mut names: Vec<String> = listing.filter_map(|entry| entry.ok()).filter_map(|entry| entry.file_name().to_str().map(str::to_string)).collect();
    names.sort();
    let mut index = load_index(data);
    let mut index_changed = false;
    for name in &names {
        let path = base.join(name);
        let leftover = [".old", ".swap", ".part"].iter().any(|suffix| name.ends_with(suffix));
        if leftover && !real_dir(&path) {
            remove_path(&path);
            continue;
        }
        if let Some(id) = name.strip_suffix(".part") {
            let _ = id;
            remove_path(&path);
        } else if let Some(id) = name.strip_suffix(".swap") {
            let (target, previous) = (base.join(id), base.join(format!("{id}.prev")));
            if id_ok(id) && std::fs::symlink_metadata(&target).is_err() {
                let _ = std::fs::rename(&path, &target);
            } else if id_ok(id) && std::fs::symlink_metadata(&previous).is_err() {
                let _ = std::fs::rename(&path, &previous);
            } else {
                remove_path(&path);
            }
        } else if let Some(id) = name.strip_suffix(".old") {
            if !id_ok(id) {
                remove_path(&path);
                continue;
            }
            let (target, previous) = (base.join(id), base.join(format!("{id}.prev")));
            if std::fs::symlink_metadata(&target).is_err() {
                let _ = std::fs::rename(&path, &target);
                continue;
            }
            let old_hash = build_hash(&path);
            let at = index.levels.iter().position(|entry| entry.id == id);
            let listed = at.map(|at| index.levels[at].sha256.clone());
            let current_hash = build_hash(&target);
            if listed.is_some() && old_hash == listed && current_hash != listed {
                // Finish the replace: the new build is checked as on adding, then listed; the old one becomes the previous.
                let at = at.expect("listed");
                match inspect(env, &target.join("level.zip")) {
                    Ok(inspected) if same_title(&inspected.entry.title, &index.levels[at].title) => {
                        let old = index.levels[at].clone();
                        let mut entry = inspected.entry;
                        entry.id = old.id.clone();
                        entry.added = old.added;
                        entry.revision = old.revision.max(1) + 1;
                        entry.updated = now();
                        entry.updated_from = old.updated_from.clone();
                        entry.source_name = String::new();
                        entry.has_previous = true;
                        entry.previous_sha256 = old.sha256.clone();
                        entry.previous_updated = old.updated;
                        entry.previous_source_name = old.source_name.clone();
                        remove_path(&previous);
                        if std::fs::rename(&path, &previous).is_ok() {
                            index.levels[at] = entry;
                            index_changed = true;
                        }
                    }
                    _ => {
                        // The new build does not pass: the listed one goes back in its place, and the other is dropped.
                        let aside = base.join(format!("{id}.part"));
                        if std::fs::rename(&target, &aside).is_ok() && std::fs::rename(&path, &target).is_ok() {
                            remove_path(&aside);
                        }
                    }
                }
            } else if std::fs::symlink_metadata(&previous).is_err() && old_hash.is_some() && old_hash != current_hash {
                let _ = std::fs::rename(&path, &previous);
            } else if old_hash.is_some() && (old_hash == current_hash || old_hash == build_hash(&previous)) {
                remove_path(&path);
            } else if std::fs::symlink_metadata(&previous).is_ok() {
                // Not a copy of anything kept, and a previous build is there already: the newer of the two stays.
                remove_path(&previous);
                let _ = std::fs::rename(&path, &previous);
            } else {
                remove_path(&path);
            }
        }
    }
    // A restore whose renames finished and whose index was not saved: the folder holds the previous build.
    for at in 0..index.levels.len() {
        let id = index.levels[at].id.clone();
        if !id_ok(&id) {
            continue;
        }
        let (target, previous) = (base.join(&id), base.join(format!("{id}.prev")));
        let size_differs = std::fs::symlink_metadata(target.join("level.zip")).map(|meta| meta.len() != index.levels[at].bytes).unwrap_or(false);
        if !size_differs || !real_dir(&previous) {
            continue;
        }
        if build_hash(&previous).as_deref() == Some(index.levels[at].sha256.as_str()) {
            let swap = base.join(format!("{id}.swap"));
            if std::fs::rename(&target, &swap).is_ok() && std::fs::rename(&previous, &target).is_ok() {
                let _ = std::fs::rename(&swap, &previous);
            }
        }
    }
    if index_changed {
        let _ = save_index(data, &index);
    }
}

/// Put the previous build back in place of the current one; the current one becomes the previous, so pressing again
/// undoes it. The previous build is checked again as if it were added now; if it no longer passes, nothing changes.
pub fn restore_previous(env: &Env, id: &str) -> Result<Entry> {
    if !id_ok(id) {
        return Err(not_found());
    }
    let _guard = lock();
    real_dirs(&env.data)?;
    recover(env);
    let mut index = load_index(&env.data);
    let at = index.levels.iter().position(|entry| entry.id == id).ok_or_else(not_found)?;
    let base = levels_dir(&env.data);
    let (target, previous, swap) = (base.join(id), base.join(format!("{id}.prev")), base.join(format!("{id}.swap")));
    let damaged = |why: &str| err("damaged_level", format!("The previous build of this level cannot be put back: {why}."),
                                  "Add the build you want again. Nothing was changed.");
    if !real_dir(&previous) || !real_dir(&target) {
        return Err(damaged("it is no longer kept"));
    }
    let inspected = inspect(env, &previous.join("level.zip")).map_err(|error| damaged(error.message.trim_end_matches('.')))?;
    if !same_title(&inspected.entry.title, &index.levels[at].title) {
        return Err(damaged("it is another level"));
    }
    remove_path(&swap);
    std::fs::rename(&target, &swap).map_err(|error| io("Could not put the previous build back", error))?;
    if let Err(error) = std::fs::rename(&previous, &target) {
        let _ = std::fs::rename(&swap, &target);
        return Err(io("Could not put the previous build back", error));
    }
    if let Err(error) = std::fs::rename(&swap, &previous) {
        // The restored build is in place; the other one stays as .swap and the next pass puts it back as .prev.
        return Err(io("Could not keep the other build", error));
    }
    let old = index.levels[at].clone();
    let mut entry = inspected.entry;
    entry.id = old.id.clone();
    entry.added = old.added;
    entry.revision = old.revision.max(1) + 1;
    entry.updated = now();
    entry.updated_from = old.updated_from.clone();
    entry.source_name = old.previous_source_name.clone();
    entry.has_previous = true;
    entry.previous_sha256 = old.sha256.clone();
    entry.previous_updated = old.updated;
    entry.previous_source_name = old.source_name.clone();
    index.levels[at] = entry.clone();
    save_index(&env.data, &index)?;
    Ok(completed(&env.data, &load_records(&env.data), entry))
}

/// Every kept level, the most recently added or updated first. Empty when the app's folder is a link.
pub fn list(env: &Env) -> Vec<Entry> {
    if real_dirs(&env.data).is_err() {
        return Vec::new();
    }
    {
        let _guard = lock();
        recover(env);
    }
    let records = load_records(&env.data);
    let mut levels: Vec<Entry> = load_index(&env.data).levels.into_iter().filter(|entry| id_ok(&entry.id)).map(|entry| completed(&env.data, &records, entry)).collect();
    levels.sort_by(|a, b| b.updated.cmp(&a.updated).then_with(|| a.title.to_lowercase().cmp(&b.title.to_lowercase())));
    levels
}

fn not_found() -> AppError {
    err("not_found", "This level is not in My levels any more.", "Refresh the page.")
}

/// Forget a level: its kept copy and its line in the list. The person's own file and any copy in a game stay.
pub fn remove(env: &Env, id: &str) -> Result<()> {
    if !id_ok(id) {
        return Err(not_found());
    }
    let _guard = lock();
    real_dirs(&env.data)?;
    let mut index = load_index(&env.data);
    let at = index.levels.iter().position(|entry| entry.id == id).ok_or_else(not_found)?;
    let folder = levels_dir(&env.data).join(id);
    remove_path(&folder);
    for suffix in ["prev", "swap", "old", "part"] {
        remove_path(&levels_dir(&env.data).join(format!("{id}.{suffix}")));
    }
    if std::fs::symlink_metadata(&folder).is_ok() {
        return Err(err("remove_failed", "The app's copy of the level could not be removed.", format!("Close any window showing {} and try again.", folder.display())));
    }
    index.levels.remove(at);
    save_index(&env.data, &index)
}

/// The level's cover picture (PNG or JPEG).
pub fn cover(env: &Env, id: &str) -> Result<Vec<u8>> {
    if !id_ok(id) {
        return Err(not_found());
    }
    real_dirs(&env.data)?;
    let entry = load_index(&env.data).levels.into_iter().find(|entry| entry.id == id).ok_or_else(not_found)?;
    let folder = levels_dir(&env.data).join(&entry.id);
    let none = || err("no_cover", "This level has no cover picture.", "");
    if !entry.has_cover || !real_dir(&folder) {
        return Err(none());
    }
    let bytes = read_bounded(&folder.join("cover.png"), MAX_COVER).map_err(|_| none())?;
    if is_picture(&bytes) { Ok(bytes) } else { Err(none()) }
}

// ---------------------------------------------------------------- the inbox

const DAY: u64 = 24 * 3600;

fn older_than_a_day(path: &Path) -> bool {
    std::fs::symlink_metadata(path).ok().and_then(|meta| meta.modified().ok()).and_then(|time| time.elapsed().ok()).is_some_and(|age| age.as_secs() > DAY)
}

/// Get the folders ready and say which app made them: `<data>/my-levels/app-version` holds the version text (nothing
/// else, no line end), and the inbox is there. Nothing is written through a link.
pub fn mark_ready(data: &Path, version: &str) {
    let root = dir(data);
    if std::fs::symlink_metadata(&root).is_err() {
        let _ = std::fs::create_dir_all(data);
        let _ = std::fs::create_dir(&root);
    }
    if !real_dir(&root) {
        return;
    }
    let file = root.join(VERSION_FILE);
    if std::fs::symlink_metadata(&file).is_ok_and(|meta| !meta.is_file()) {
        return;
    }
    if read_bounded(&file, 64).ok().as_deref() != Some(version.as_bytes()) {
        let _ = write_atomic(&file, version.as_bytes());
    }
    let inbox = inbox(data);
    if std::fs::symlink_metadata(&inbox).is_err() {
        let _ = std::fs::create_dir(&inbox);
    }
}

/// A folder that is a folder, not a link or a junction to one.
fn real_dir(path: &Path) -> bool {
    std::fs::symlink_metadata(path).is_ok_and(|meta| meta.is_dir() && !meta.file_type().is_symlink())
}

/// Take in what was left in the inbox: each `*.zip` (a plain file, never a link) goes through `add`. The copy in the
/// inbox and its packs folder are removed either way; a refused one is remembered with the reason. Leftovers of a
/// copy that never finished are removed after a day. When the inbox (or the folder it is in) is a link, nothing in it
/// is read or removed.
pub fn import_inbox(env: &Env) -> Imported {
    let _importing = IMPORT.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    let root = dir(&env.data);
    let folder = inbox(&env.data);
    let mut imported = Imported::default();
    let reject = |imported: &mut Imported, name: String, code: &str, message: String, hint: String| {
        imported.rejected.push(Rejected { name, code: code.into(), message, hint, when: now() });
    };
    let _ = std::fs::create_dir_all(&env.data);
    for path in [&root, &folder] {
        if std::fs::symlink_metadata(path).is_err() && std::fs::create_dir(path).is_err() {
            return imported;
        }
    }
    if !real_dir(&root) || !real_dir(&folder) {
        reject(&mut imported, "inbox".into(), "unsafe_inbox",
               format!("The hand-off folder is a link to somewhere else, so nothing in it was read or removed: {}.", folder.display()),
               "Delete the link (not what it points at); the app makes the folder again. Then add the level again.".into());
        remember_rejected(&env.data, &imported.rejected);
        return imported;
    }
    let Ok(listing) = std::fs::read_dir(&folder) else { return imported };
    let mut found: Vec<(std::ffi::OsString, std::fs::FileType)> = listing.filter_map(|entry| entry.ok())
        .filter_map(|entry| Some((entry.file_name(), entry.file_type().ok()?))).collect();
    found.sort_by(|a, b| a.0.cmp(&b.0));
    for (raw, kind) in found {
        let path = folder.join(&raw);
        let name = raw.to_string_lossy().to_string();
        let lower = name.to_ascii_lowercase();
        let readable = raw.to_str().is_some();
        if lower.ends_with(".zip") {
            let packs_folder = submit::packs_dir(&path);
            let result = if !readable {
                Err(not_a_level("its file name is not one this app can read; give it a plain name"))
            } else if kind.is_symlink() {
                Err(not_a_level("it is a link to another file, and links are not followed"))
            } else if kind.is_dir() {
                Err(not_a_level("it is a folder, not a level"))
            } else if !kind.is_file() {
                Err(not_a_level("it is not a file"))
            } else {
                add_from(env, &path, "inbox")
            };
            match result {
                Ok(added) => imported.added.push(added),
                Err(error) => reject(&mut imported, name, &error.code,
                                     format!("{} Your own file was not touched: this was the copy left in the app's inbox.", error.message), error.hint),
            }
            // Removed whatever it was: the inbox is the app's own folder (checked above), and a link goes, not what it points at.
            remove_path(&path);
            remove_path(&packs_folder);
        } else if lower.ends_with(".part") {
            if older_than_a_day(&path) {
                remove_path(&path);
            }
        } else if let Some(stem) = name.strip_suffix(".packs") {
            let orphan = !readable || std::fs::symlink_metadata(folder.join(format!("{stem}.zip"))).is_err();
            if orphan && older_than_a_day(&path) {
                remove_path(&path);
            }
        }
    }
    remember_rejected(&env.data, &imported.rejected);
    imported
}

/// Add refusals to the kept list: newest first, one per file name (the newest), at most `MAX_REJECTED`.
fn remember_rejected(data: &Path, new: &[Rejected]) {
    if new.is_empty() {
        return;
    }
    let _guard = lock();
    let mut all: Vec<Rejected> = Vec::new();
    for item in new.iter().rev().cloned().chain(load_rejected(data)) {
        if !all.iter().any(|kept| kept.name == item.name) {
            all.push(item);
        }
    }
    all.truncate(MAX_REJECTED);
    let _ = save_rejected(data, &all);
}

fn load_rejected(data: &Path) -> Vec<Rejected> {
    read_json(&rejected_file(data))
}

fn save_rejected(data: &Path, rejected: &[Rejected]) -> Result<()> {
    make_dirs(data)?;
    write_atomic(&rejected_file(data), serde_json::to_string_pretty(rejected).expect("serialise").as_bytes())
}

/// The inbox files that were refused, newest first.
pub fn rejected(env: &Env) -> Vec<Rejected> {
    load_rejected(&env.data)
}

/// Forget one refused file (by its name), or all of them.
pub fn dismiss_rejected(env: &Env, name: Option<&str>) {
    let _guard = lock();
    let mut all = load_rejected(&env.data);
    match name {
        Some(name) => all.retain(|item| item.name != name),
        None => all.clear(),
    }
    let _ = save_rejected(&env.data, &all);
}

// ---------------------------------------------------------------- installing

/// The steps an install shows, before it starts.
pub fn steps(request: &Request) -> Vec<&'static str> {
    let steam = request.target == "steam";
    let mut labels = vec![READ_STEP, if steam { "Checking your game" } else { "Checking the headset" }];
    if request.allow_rebuild {
        labels.push(packs::STEP);
    }
    labels.push(if steam { install::STEAM_SEND_STEP } else { install::SEND_STEP });
    labels.push(install::VERIFY_STEP);
    labels
}

/// The kept level a request names, its copy read again and checked against the hash it was added with.
fn kept(env: &Env, id: &str) -> Result<(Entry, PathBuf)> {
    if !id_ok(id) {
        return Err(not_found());
    }
    real_dirs(&env.data)?;
    let entry = load_index(&env.data).levels.into_iter().find(|entry| entry.id == id).ok_or_else(not_found)?;
    let zip = levels_dir(&env.data).join(&entry.id).join("level.zip");
    let damaged = || err("damaged_level", "The app's copy of this level is missing or damaged.", "Remove it from My levels and add the level again. Nothing was installed.");
    if !real_dir(&levels_dir(&env.data).join(&entry.id)) {
        return Err(damaged());
    }
    plain(&zip, false).map_err(|_| damaged())?;
    if sha256_file(&zip)? != entry.sha256 {
        return Err(damaged());
    }
    Ok((entry, zip))
}

/// The level's own packs as the pack store fetches them: from the level's folder of packs, every hash checked again
/// and the whole pack read by the helper. Never a plain copy.
fn store_packs(env: &Env, entry: &Entry, mine: &[PackRef], job: &Job) -> Result<()> {
    let source = Source::Folder(levels_dir(&env.data).join(&entry.id).join("level.packs"));
    for pack in mine {
        if packs::stored(&env.data, &pack.sha256).is_some() {
            continue;
        }
        job.note(&format!("Getting {}", pack.label()));
        if !pack_id_ok(&pack.id) {
            return Err(err("pack_invalid", format!("The enemy pack \"{}\" has a name that is not a folder name.", pack.label()), "Add the level again after building its pack again."));
        }
        let named = PackRef { path: Some(pack.id.clone()), ..pack.clone() };
        packs::fetch(env, &source, &named)?;
    }
    Ok(())
}

/// A pack kept with one of the built levels, as a place `packs::fetch` can read it from: so that a later build for
/// another level gets it back without the network. Only a real folder whose pack.json has the pack's hash counts.
pub(crate) fn kept_pack(data: &Path, pack: &PackRef) -> Option<(Source, PackRef)> {
    if !pack_id_ok(&pack.id) {
        return None;
    }
    let base = levels_dir(data);
    if real_dirs(data).is_err() || !real_dir(&base) {
        return None;
    }
    let mut ids: Vec<String> = std::fs::read_dir(&base).ok()?.filter_map(|entry| entry.ok())
        .filter_map(|entry| entry.file_name().to_str().map(str::to_string)).filter(|name| id_ok(name)).collect();
    ids.sort();
    ids.into_iter().find_map(|id| {
        if !real_dir(&base.join(&id)) {
            return None;
        }
        let folder = base.join(id).join("level.packs");
        plain(&folder, true).ok()?;
        let json = read_bounded(&folder.join(&pack.id).join("pack.json"), packs::MAX_JSON).ok()?;
        (sha256_bytes(&json) == pack.sha256).then(|| (Source::Folder(folder), PackRef { path: Some(pack.id.clone()), ..pack.clone() }))
    })
}

fn audio(entry: &Entry) -> AudioReport {
    AudioReport { ok: true, message: "The song is inside the level you built.".into(), sha256: entry.sha256.clone(), action: "none".into(), ..Default::default() }
}

/// Install a kept level on a headset or on the Steam game, through the same checks as a library level.
pub fn install_to(env: &Env, dest: Dest, request: &Request, job: &mut Job) -> Result<Installed> {
    if matches!(dest, Dest::Save) {
        return Err(err("no_device", "Choose where to install the level: a headset, or Pistol Whip on Steam.", "Open the Device page."));
    }
    let (entry, zip) = job.step(|_| {
        let found = kept(env, &request.slug)?;
        let detail = found.0.title.clone();
        done(found, detail)
    })?;
    // The name in the game's folder comes from the id, whatever the index says.
    let remote_name = remote_zip(&entry.id);
    match dest {
        Dest::Quest(adb) => to_quest(env, adb, request, job, &entry, &zip, &remote_name),
        Dest::Steam(system, kit) => to_steam(env, system, kit, request, job, &entry, &zip, &remote_name),
        Dest::Save => unreachable!("refused above"),
    }
}

/// A name in a game's levels folder is this level (the headset does not tell upper from lower case).
fn same_level(remote_name: &str, name: &str, location: &str) -> bool {
    (location == "zip" && name.eq_ignore_ascii_case(remote_name)) || (location == "mix" && name.eq_ignore_ascii_case(remote_name.trim_end_matches(".zip")))
}

fn to_quest(env: &Env, adb: &Adb, request: &Request, job: &mut Job, entry: &Entry, zip: &Path, remote_name: &str) -> Result<Installed> {
    let mine = packs::needed(&entry.packs);
    let own_key = packs::level_key(remote_name);
    let plan = job.step(|_| {
        let game = device::require_game(adb)?;
        // As for a library level: a game file that was cut off is put back by a send that adds packs.
        let no_file = !mine.is_empty() && modkit::paths(&env.data).backup.is_file() && !adb.exists(device::OBB_PATH)?;
        crate::ownership::require(env, adb, if no_file { crate::ownership::Purpose::Patch } else { crate::ownership::Purpose::Install })?;
        if !mine.is_empty() && !env.remote.packs_enabled() {
            return Err(packs::switched_off());
        }
        let mut plan = None;
        if !entry.requires.is_empty() || !mine.is_empty() {
            let file = modkit::game_file_hinted(env, adb)?;
            let cut_off = file.kind == "missing" && !mine.is_empty() && modkit::paths(&env.data).backup.is_file();
            let missing = modkit::missing_features(&packs::beyond(&entry.requires, &mine), &file);
            if (!missing.is_empty() || (!mine.is_empty() && file.kind != "patched")) && !cut_off {
                return Err(modkit::not_ready(&file, &missing));
            }
            if !mine.is_empty() {
                let records = packs::reconcile(adb, &env.data)?;
                packs::clash(&mine, &entry.title, &records, &own_key)?;
                if cut_off || !mine.iter().all(|pack| file.has_pack(&pack.sha256)) {
                    if !request.allow_rebuild {
                        return Err(packs::needs_rebuild(&mine));
                    }
                    plan = Some((records, file));
                }
            }
        }
        let existing: Vec<device::InstalledLevel> = device::list_levels(adb)?.into_iter().filter(|level| same_level(remote_name, &level.name, &level.location)).collect();
        if !existing.is_empty() && !request.replace_existing {
            return Err(err("already_installed", format!("\"{}\" is already on the headset.", entry.title),
                           "Choose \"Replace\" to remove the old copy and install this one."));
        }
        for level in &existing {
            device::remove_level(adb, &level.name, &level.location)?;
        }
        done(plan, format!("Pistol Whip {}{}", game.version, if existing.is_empty() { "" } else { ". The old copy was removed." }))
    })?;
    if request.allow_rebuild {
        job.step(|job| {
            let Some((records, file)) = &plan else { return skipped((), "Your game already has them.") };
            store_packs(env, entry, &mine, job)?;
            let extra = packs::wanted(env, records, &mine, &own_key, &file.packs, true)?;
            modkit::rebuild(env, adb, job, &extra, "Install")?;
            done((), format!("Added: {}.", mine.iter().map(PackRef::label).collect::<Vec<_>>().join(", ")))
        })?;
    }
    let remote = job.step(|job| {
        // The level's own packs go into the pack store with every install, so a later build for any level can use them.
        store_packs(env, entry, &mine, job)?;
        adb.shell(&format!("mkdir -p {}", crate::adb::quote(&device::zip_dir())), crate::adb::QUICK)?;
        device::stop_game(adb)?;
        let remote = format!("{}/{}", device::zip_dir(), device::safe_name(remote_name)?);
        let watch = crate::adb::Watch { cancel: Some(job.cancel_flag()),
                                        on_bytes: Some(&|have, total| job.portion(&format!("{} of {}", install::size_text(have), install::size_text(total)), have, total)) };
        adb.push_watched(zip, &remote, &watch)?;
        done(remote, format!("Copied as {remote_name}."))
    })?;
    job.step(|_| {
        device::verify_remote(adb, &remote, &entry.sha256).inspect_err(|_| {
            let _ = adb.shell(&format!("rm -f {}", crate::adb::quote(&remote)), crate::adb::QUICK);
        })?;
        done((), format!("sha256 {} on the headset.", entry.sha256))
    })?;
    packs::remember(adb, &env.data, remote_name, packs::LevelRecord { slug: record_slug(&entry.id), title: entry.title.clone(), packs: mine.clone(), needs_pack: false })?;
    remember_install(&env.data, adb.serial.as_deref().unwrap_or(""), &entry.id, &entry.sha256, remote_name)?;
    Ok(Installed { title: entry.title.clone(), audio: audio(entry), remote, saved: String::new(),
                   message: "Installed. Start Pistol Whip on the headset (quit it first if it is open): the level is under Remixes > Local.".into(),
                   song_origin: "included".into(), target: "quest".into(), note: String::new() })
}

#[allow(clippy::too_many_arguments)]
fn to_steam(env: &Env, system: &dyn crate::steam::System, kit: &dyn crate::steam::Kit, request: &Request, job: &mut Job, entry: &Entry, zip: &Path,
            remote_name: &str) -> Result<Installed> {
    use crate::steam;
    let mine = packs::needed(&entry.packs);
    let own_key = packs::level_key(remote_name);
    let plan = job.step(|_| {
        let status = steam::status(env, system, kit)?;
        if !status.found {
            return Err(err("steam_not_found", status.message.clone(), status.hint.clone()));
        }
        if ["not_eligible", "steam_busy", "wrong_version", "unknown", "files_missing"].contains(&status.state.as_str()) {
            return Err(err(&status.state, status.message.clone(), status.hint.clone()));
        }
        if !mine.is_empty() && !env.remote.packs_enabled() {
            return Err(packs::switched_off());
        }
        let file = status.game_file();
        let mut plan = None;
        if !entry.requires.is_empty() || !mine.is_empty() {
            let missing = modkit::missing_features(&packs::beyond(&entry.requires, &mine), &file);
            if file.kind != "patched" || !missing.is_empty() {
                return Err(steam::not_ready(&status, &missing));
            }
            if !mine.is_empty() {
                let present: Vec<String> = steam::list_levels(system)?.iter().map(|level| packs::level_key(&level.name)).collect();
                let records = packs::reconcile_at(&env.data, steam::RECORD_KEY, &present)?;
                packs::clash(&mine, &entry.title, &records, &own_key)?;
                if !mine.iter().all(|pack| file.has_pack(&pack.sha256)) {
                    if !request.allow_rebuild {
                        return Err(steam::needs_rebuild(&mine));
                    }
                    plan = Some((records, file));
                }
            }
        }
        let existing: Vec<device::InstalledLevel> = steam::list_levels(system)?.into_iter().filter(|level| same_level(remote_name, &level.name, &level.location)).collect();
        if !existing.is_empty() && !request.replace_existing {
            return Err(err("already_installed", format!("\"{}\" is already in your game.", entry.title), "Choose \"Replace\" to remove the old copy and install this one."));
        }
        for level in &existing {
            steam::remove_level(system, &level.name, &level.location)?;
        }
        done(plan, format!("Pistol Whip {} on Steam{}", steam::GAME_VERSION, if existing.is_empty() { "." } else { ". The old copy was removed." }))
    })?;
    if request.allow_rebuild {
        job.step(|job| {
            let Some((records, file)) = &plan else { return skipped((), "Your game already has them.") };
            if system.game_running() {
                return Err(err("game_running", "Pistol Whip is running.", "Close Pistol Whip, then press \"Close Pistol Whip and try again\". Gunkata never closes the game itself. Nothing was changed."));
            }
            store_packs(env, entry, &mine, job)?;
            let extra = packs::wanted(env, records, &mine, &own_key, &file.packs, true)?;
            let install = steam::locate(env, system)?.ok_or_else(|| err("steam_not_found", "Pistol Whip was not found in your Steam libraries.", ""))?;
            steam::apply(env, kit, &install, job, &extra)?;
            done((), format!("Added: {}.", mine.iter().map(PackRef::label).collect::<Vec<_>>().join(", ")))
        })?;
    }
    let remote = job.step(|job| {
        store_packs(env, entry, &mine, job)?;
        let copied = steam::copy_level(system, zip, remote_name, &entry.sha256, job)?;
        done(copied, format!("Copied as {remote_name}."))
    })?;
    job.step(|_| {
        if sha256_file(&remote)? != entry.sha256 {
            let _ = std::fs::remove_file(&remote);
            return Err(err("hash_mismatch", "The copy in the game's levels folder is damaged.", "Install the level again."));
        }
        done((), format!("sha256 {} in the levels folder.", entry.sha256))
    })?;
    packs::remember_at(&env.data, steam::RECORD_KEY, remote_name, packs::LevelRecord { slug: record_slug(&entry.id), title: entry.title.clone(), packs: mine.clone(), needs_pack: false })?;
    remember_install(&env.data, steam::RECORD_KEY, &entry.id, &entry.sha256, remote_name)?;
    let mut record = steam::load_record(&env.data);
    let first = !record.first_level_sent;
    if first {
        record.first_level_sent = true;
        let _ = steam::save_record(&env.data, &record);
    }
    let running = system.game_running();
    let message = format!("Installed. {} The level is under Remixes > Local.",
                          if running { "Pistol Whip is running: quit it and start it again from Steam, so it finds the new level." } else { "Start Pistol Whip from Steam." });
    Ok(Installed { title: entry.title.clone(), audio: audio(entry), remote: remote.to_string_lossy().to_string(), saved: String::new(), message,
                   song_origin: "included".into(), target: "steam".into(), note: if first { steam::MODIO_NOTE.into() } else { String::new() } })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn entry_names_that_could_leave_the_folder_are_refused() {
        for bad in ["", "/etc/passwd", "a/../b", "./a", "a\\b", "C:x", "a\nb", "..", &"x".repeat(201)] {
            assert!(name_problem(bad).is_some(), "{bad:?}");
        }
        for good in ["level.pw", "Map/Map.pw_beat", "folder/", "a..b.ogg"] {
            assert!(name_problem(good).is_none(), "{good:?}");
        }
    }

    #[test]
    fn a_link_is_told_by_its_unix_mode() {
        let mut entry = ZipEntry::new("x", b"target", 0);
        assert!(!is_link(&entry));
        entry.external = 0o120777 << 16;
        assert!(is_link(&entry));
        entry.external = 0o100644 << 16;
        assert!(!is_link(&entry));
    }

    #[test]
    fn the_id_is_the_titles_slug_cut_short() {
        assert_eq!(id_for("Song - World"), "song-world");
        assert_eq!(id_for("!!!"), "level");
        assert_eq!(id_for(""), "level");
        let long = id_for(&"ab ".repeat(100));
        assert!(long.len() <= MAX_ID && !long.ends_with('-'));
    }

    #[test]
    fn ids_are_names_every_system_takes() {
        assert_eq!(id_for("Con"), "con-level");
        assert_eq!(id_for("LPT1"), "lpt1-level");
        assert_eq!(id_for("Console"), "console");
        assert!(id_ok("song-world") && !id_ok("con") && !id_ok("a_b") && !id_ok("A") && !id_ok("") && !id_ok("a/b"));
        for good in ["test.sentinels", "a-b.c1", "x"] {
            assert!(pack_id_ok(good), "{good}");
        }
        for bad in ["", "C:x", "a..b", ".a", "a.", "A.b", "a_b", "a/b", "a b", &"a".repeat(65)] {
            assert!(!pack_id_ok(bad), "{bad}");
        }
        assert_eq!(remote_zip("x"), "Gunkata-my_x.zip");
        assert!(device::safe_name(&remote_zip("song-world")).is_ok());
    }

    #[test]
    fn the_steps_follow_the_place_and_the_rebuild() {
        let quest = Request { serial: "Q".into(), ..Default::default() };
        assert_eq!(steps(&quest), [READ_STEP, "Checking the headset", install::SEND_STEP, install::VERIFY_STEP]);
        let steam = Request { target: "steam".into(), allow_rebuild: true, ..Default::default() };
        assert_eq!(steps(&steam), [READ_STEP, "Checking your game", packs::STEP, install::STEAM_SEND_STEP, install::VERIFY_STEP]);
    }

    #[test]
    fn pictures_are_known_by_their_first_bytes() {
        assert!(is_picture(b"\x89PNG\r\n\x1a\nrest") && is_picture(b"\xff\xd8\xff\xe0"));
        assert!(!is_picture(b"GIF89a") && !is_picture(b"<svg"));
    }
}
