//! The level library: an index.json (and the folders it lists) on disk or at a URL the user configured.
use crate::error::{err, io, AppError, Result};
use crate::hashing::{sha256_bytes, sha256_file};
use crate::settings::write_atomic;
use crate::packs::PackRef;
use serde::{Deserialize, Serialize};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::time::Duration;

/// 3: levels say where the charted recording is (`source`), and carry tags, a workout summary and, when
/// the submitter cleared it, audio. 2 lacked those; 1 carried the game's sequence definitions. Both are refused.
pub const FORMAT: u64 = 3;
/// The format of a level that brings asset packs of its own (`packs/<id>/` beside the level ZIP), and of an
/// index that lists one. Format 3 (levels that need only the kit's own packs) is read as before.
pub const FORMAT_PACKS: u64 = 4;

/// A manifest or index format this app reads.
pub fn format_ok(format: Option<u64>) -> bool {
    format.is_some_and(|format| (FORMAT..=FORMAT_PACKS).contains(&format))
}
/// The largest audio file a level may host (tools/share_level.py, MAX_AUDIO_BYTES), with room to spare.
const MAX_AUDIO: u64 = 16 << 20;
const MAX_INDEX: u64 = 8 << 20;
const MAX_IMAGE: u64 = 8 << 20;
const MAX_LEVEL: u64 = 256 << 20;

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Song {
    pub title: String,
    pub artist: String,
}

/// Where the recording a level was charted to can be found.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct SourceLink {
    pub kind: String,
    pub url: String,
    /// Seconds into the linked recording at which the charted audio starts, when the submitter gave it.
    pub start_offset_hint: Option<f64>,
}

/// What the chart asks of the body, per minute.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Workout {
    pub squats_per_minute: f64,
    pub leans_per_minute: f64,
    pub strikes_per_minute: f64,
    pub intensity: f64,
}

/// Why `url` is not a plain https link, or None. The same rules as tools/share_level.py `source_problem`.
pub fn link_problem(url: &str) -> Option<&'static str> {
    link_problem_within(url, 500)
}

/// The longest address the app hands to the browser. A level's source link stays within 500 characters
/// (`link_problem`); the filled-in submission form carries the level's title and description in its
/// address and is several times that.
pub const MAX_BROWSER_LINK: usize = 8000;

/// Why the app will not open `url` in the browser, or None: the rules of `link_problem`, with room for
/// the pages the app builds itself.
pub fn browser_link_problem(url: &str) -> Option<&'static str> {
    link_problem_within(url, MAX_BROWSER_LINK)
}

fn link_problem_within(url: &str, longest: usize) -> Option<&'static str> {
    if url.is_empty() || url.len() > longest || url.chars().any(|c| c <= ' ' || c == '\u{7f}') {
        return Some("it is empty, too long or contains a space");
    }
    let Some(rest) = url.strip_prefix("https://") else { return Some("it does not start with https://") };
    let authority = rest.split(['/', '?', '#']).next().unwrap_or("");
    if authority.contains('@') {
        return Some("it carries a user name");
    }
    let host = authority.rsplit_once(':').filter(|(_, port)| !port.is_empty() && port.bytes().all(|byte| byte.is_ascii_digit()))
        .map_or(authority, |(host, _)| host);
    let plain = !host.is_empty() && host.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'.' || byte == b'-');
    if !plain || !host.trim_matches('.').contains('.') {
        return Some("it has no proper host name");
    }
    None
}

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct LevelEntry {
    pub slug: String,
    pub title: String,
    pub description: String,
    pub song: Song,
    pub mapper: String,
    pub duration_seconds: f64,
    pub tempo_bpm: Option<f64>,
    pub difficulties: Vec<String>,
    /// The level's own version, three numbers. None for a level packed before levels carried one.
    pub version: Option<String>,
    /// Kit features the level uses. The public library carries no level without any.
    pub requires: Vec<String>,
    /// The game's enemy sequences the level names. The definitions come from the player's own game.
    pub sequences: Vec<String>,
    pub counts: serde_json::Value,
    /// Paths relative to the index.
    pub manifest: String,
    pub level: String,
    pub level_sha256: String,
    pub level_bytes: Option<u64>,
    pub cover: Option<String>,
    /// The level's poster at a size to show large (`poster.jpg`, 9:16), when the folder carries one; else the cover.
    pub poster: Option<String>,
    pub previews: Vec<String>,
    pub source: Option<SourceLink>,
    /// Other uploads of the same recording, tried in order when `source` cannot be fetched or gives another
    /// recording (blocked in a country, taken down). Optional: absent in levels packed before 0.4.1, and then
    /// not written back, so an index this app writes reads in older apps byte for byte as before.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub backup_sources: Vec<SourceLink>,
    /// Which release of the song the level was charted to, in the submitter's words (an album, a year). Optional.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub release: Option<String>,
    /// What changed in this version of the level, in the submitter's words: a few lines at most. Optional, and
    /// like `release` not written back when absent, so an index without it reads in every app as before.
    #[serde(skip_serializing_if = "Option::is_none", deserialize_with = "lenient_notes")]
    pub release_notes: Option<String>,
    /// The day this version of the level was published, YYYY-MM-DD. Optional (levels packed before it have none).
    /// For an installed copy with no recorded version, the window compares it with when the copy arrived.
    #[serde(skip_serializing_if = "Option::is_none", deserialize_with = "lenient_day")]
    pub updated: Option<String>,
    pub tags: Vec<String>,
    /// The date the level entered the library, YYYY-MM-DD.
    pub added: Option<String>,
    pub workout: Option<Workout>,
    /// The level's place on the library's page for people, relative to the index.
    pub page: Option<String>,
    /// The submitter declared the right to share the audio, and the library hosts it.
    pub audio_included: bool,
    pub audio_licence: Option<String>,
    pub audio: Option<String>,
    pub audio_sha256: Option<String>,
    pub audio_bytes: Option<u64>,
    /// The asset packs the level needs, the kit's own included (format 4). `path` and `preview` are relative to the library.
    pub packs: Vec<PackRef>,
}

/// The most backup links a level carries (tools/share_level.py, MAX_BACKUP_SOURCES).
pub const MAX_BACKUP_SOURCES: usize = 5;

impl LevelEntry {
    /// The link to the charted recording, when the level has a usable one.
    pub fn source_url(&self) -> Option<&str> {
        self.source.as_ref().map(|source| source.url.as_str()).filter(|url| source_kind_ok(self) && link_problem(url).is_none())
    }

    /// Every usable link to the charted recording, in the order to try them: the primary, then the backups.
    /// Unusable and repeated links are left out.
    pub fn source_links(&self) -> Vec<SourceLink> {
        let mut links: Vec<SourceLink> = Vec::new();
        let primary = self.source.iter().filter(|_| self.source_url().is_some());
        for link in primary.chain(self.backup_sources.iter().take(MAX_BACKUP_SOURCES)) {
            if link.kind == "link" && link_problem(&link.url).is_none() && !links.iter().any(|known| known.url == link.url) {
                links.push(link.clone());
            }
        }
        links
    }

    /// The recording the level needs, in words: "Artist - Title, 4:45 long (Album version)".
    pub fn recording_line(&self) -> String {
        let parts: Vec<&str> = [self.song.artist.trim(), self.song.title.trim()].into_iter().filter(|part| !part.is_empty()).collect();
        let name = if parts.is_empty() { "the song".to_string() } else { parts.join(" - ") };
        let mut line = if self.duration_seconds > 0.0 { format!("{name}, {} long", minutes(self.duration_seconds)) } else { name };
        if let Some(release) = self.release.as_deref().map(str::trim).filter(|release| !release.is_empty()) {
            line.push_str(&format!(" ({release})"));
        }
        line
    }
}

/// Release notes in an index: anything that is not text is read as none, so one odd entry cannot stop the library.
fn lenient_notes<'de, D: serde::Deserializer<'de>>(deserializer: D) -> std::result::Result<Option<String>, D::Error> {
    let value = serde_json::Value::deserialize(deserializer)?;
    Ok(value.as_str().and_then(release_notes))
}

/// A date as YYYY-MM-DD with a month of 1 to 12 and a day of 1 to 31.
pub fn is_day(text: &str) -> bool {
    let parts: Vec<&str> = text.split('-').collect();
    let number = |part: &str, digits: usize| (part.len() == digits && part.bytes().all(|byte| byte.is_ascii_digit())).then(|| part.parse::<u32>().unwrap_or(0));
    matches!((parts.as_slice(), parts.first().and_then(|year| number(year, 4))), ([_, month, day], Some(_))
        if number(month, 2).is_some_and(|month| (1..=12).contains(&month)) && number(day, 2).is_some_and(|day| (1..=31).contains(&day)))
}

/// `updated` in an index: a day, else none, so one odd entry cannot stop the library.
fn lenient_day<'de, D: serde::Deserializer<'de>>(deserializer: D) -> std::result::Result<Option<String>, D::Error> {
    let value = serde_json::Value::deserialize(deserializer)?;
    Ok(value.as_str().filter(|day| is_day(day)).map(String::from))
}

/// The most characters of a level's release notes the app shows (tools/share_level.py, MAX_RELEASE_NOTES_CHARS).
pub const MAX_RELEASE_NOTES: usize = 1000;

/// A level's release notes as the app shows them: trimmed, line breaks kept, other control characters left out,
/// at most `MAX_RELEASE_NOTES` characters. None when nothing is left.
pub fn release_notes(text: &str) -> Option<String> {
    let kept: String = text.trim().chars().filter(|c| *c == '\n' || !c.is_control()).take(MAX_RELEASE_NOTES).collect();
    let kept = kept.trim().to_string();
    (!kept.is_empty()).then_some(kept)
}

/// Minutes and whole seconds, as `4:45`.
pub fn minutes(seconds: f64) -> String {
    let whole = seconds.max(0.0).round() as u64;
    format!("{}:{:02}", whole / 60, whole % 60)
}

fn source_kind_ok(entry: &LevelEntry) -> bool {
    entry.source.as_ref().is_some_and(|source| source.kind == "link")
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
#[serde(default)]
pub struct Index {
    pub format: u64,
    pub title: String,
    pub levels: Vec<LevelEntry>,
    /// The catalogue: every pack that is not the kit's own, once, with the folder to fetch it from.
    pub packs: Vec<PackRef>,
}

#[derive(Debug, Clone, PartialEq)]
pub enum Source {
    Folder(PathBuf),
    /// `base` ends with a slash; every file is fetched from under it.
    Url { index: String, base: String },
}

pub fn parse_source(text: &str) -> Result<Source> {
    let text = text.trim();
    if text.is_empty() {
        return Err(err("no_library", "There is no public level library yet.",
                       "If you have a folder of shared levels, choose it on the Settings page (or paste the address of an index.json)."));
    }
    if text.starts_with("http://") || text.starts_with("https://") {
        let (index, base) = if text.ends_with(".json") {
            (text.to_string(), text[..=text.rfind('/').unwrap_or(text.len() - 1)].to_string())
        } else {
            let base = format!("{}/", text.trim_end_matches('/'));
            (format!("{base}index.json"), base)
        };
        return Ok(Source::Url { index, base });
    }
    if text.contains("://") {
        return Err(err("bad_library", "Only http and https addresses are supported.", "Check the address on the Settings page."));
    }
    let path = PathBuf::from(text);
    let folder = if path.is_file() { path.parent().map(Path::to_path_buf).unwrap_or(path) } else { path };
    if folder.is_dir() {
        Ok(Source::Folder(folder))
    } else {
        Err(err("bad_library", format!("{} is not a folder.", folder.display()), "Choose the library folder again on the Settings page."))
    }
}

/// A relative path that stays inside the library: no "..", no drive letters, no absolute paths.
pub fn safe_relative(path: &str) -> Result<&str> {
    let bad = path.is_empty() || path.starts_with('/') || path.contains('\\') || path.contains(':') || path.contains('\0')
        || path.split('/').any(|part| part == ".." || part == ".");
    if bad {
        Err(err("bad_index", format!("The library lists a file outside itself: {path}"), "Tell whoever hosts the library; nothing was fetched."))
    } else {
        Ok(path)
    }
}

fn encode_path(path: &str) -> String {
    path.bytes().map(|byte| match byte {
        b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' | b'/' => (byte as char).to_string(),
        other => format!("%{other:02X}"),
    }).collect()
}

/// What a server said about a file the app may already hold.
pub enum Fetched {
    /// The copy the validators describe is still current.
    NotModified,
    Body { bytes: Vec<u8>, etag: String, last_modified: String },
}

/// The validators a server gave with a file, kept beside the cached copy.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Validators {
    pub etag: String,
    pub last_modified: String,
}

pub(crate) fn agent() -> ureq::Agent {
    ureq::AgentBuilder::new().timeout_connect(Duration::from_secs(15)).timeout_read(Duration::from_secs(60))
        .user_agent("gunkata-app").build()
}

/// GET `url`, sending `If-None-Match` and `If-Modified-Since` when the caller holds a copy.
pub fn http_get_conditional(url: &str, limit: u64, held: Option<&Validators>) -> Result<Fetched> {
    let mut request = agent().get(url);
    if let Some(held) = held {
        if !held.etag.is_empty() {
            request = request.set("If-None-Match", &held.etag);
        }
        if !held.last_modified.is_empty() {
            request = request.set("If-Modified-Since", &held.last_modified);
        }
    }
    let response = request.call().map_err(|error| match error {
        ureq::Error::Status(code, _) => err(if code == 404 { "not_found" } else { "http_error" }, format!("{url} answered with HTTP {code}."), "Check the library address on the Settings page."),
        other => err("unreachable", format!("Could not reach {url}: {other}"), "Check your internet connection and the library address."),
    })?;
    if response.status() == 304 {
        return Ok(Fetched::NotModified);
    }
    let header = |name: &str| response.header(name).unwrap_or("").to_string();
    let (etag, last_modified) = (header("ETag"), header("Last-Modified"));
    let mut bytes = Vec::new();
    response.into_reader().take(limit + 1).read_to_end(&mut bytes)
        .map_err(|error| err("fetch_failed", format!("The download of {url} stopped: {error}"), "Try again."))?;
    if bytes.len() as u64 > limit {
        return Err(err("fetch_failed", format!("{url} is larger than this app accepts."), "Tell whoever hosts the library."));
    }
    Ok(Fetched::Body { bytes, etag, last_modified })
}

fn http_get(url: &str, limit: u64) -> Result<Vec<u8>> {
    let response = agent().get(url).call().map_err(|error| match error {
        ureq::Error::Status(code, _) => err("fetch_failed", format!("{url} answered with HTTP {code}."), "Check the library address on the Settings page."),
        other => err("fetch_failed", format!("Could not reach {url}: {other}"), "Check your internet connection and the library address."),
    })?;
    let mut bytes = Vec::new();
    response.into_reader().take(limit + 1).read_to_end(&mut bytes)
        .map_err(|error| err("fetch_failed", format!("The download of {url} stopped: {error}"), "Try again."))?;
    if bytes.len() as u64 > limit {
        return Err(err("fetch_failed", format!("{url} is larger than this app accepts."), "Tell whoever hosts the library."));
    }
    Ok(bytes)
}

/// Read one file of the library.
pub fn read(source: &Source, relative: &str, limit: u64) -> Result<Vec<u8>> {
    let relative = safe_relative(relative)?;
    match source {
        Source::Folder(folder) => {
            // Opened without waiting (a pipe in the folder is refused, never waited on); only a regular file is read,
            // and never more than `limit`.
            let path = folder.join(relative);
            let file = crate::mine::open_nonblocking(&path, false).map_err(|error| io(&format!("Could not read {}", path.display()), error))?;
            let meta = file.metadata().map_err(|error| io(&format!("Could not read {}", path.display()), error))?;
            if !meta.is_file() {
                return Err(err("bad_index", format!("{} is not a file.", path.display()), ""));
            }
            if meta.len() > limit {
                return Err(err("bad_index", format!("{} is larger than this app accepts.", path.display()), ""));
            }
            let mut bytes = Vec::new();
            file.take(limit + 1).read_to_end(&mut bytes).map_err(|error| io(&format!("Could not read {}", path.display()), error))?;
            if bytes.len() as u64 > limit {
                return Err(err("bad_index", format!("{} is larger than this app accepts.", path.display()), ""));
            }
            Ok(bytes)
        }
        Source::Url { base, .. } => http_get(&format!("{base}{}", encode_path(relative)), limit),
    }
}

pub fn read_image(source: &Source, relative: &str) -> Result<Vec<u8>> {
    read(source, relative, MAX_IMAGE)
}

pub fn entry_from_manifest(folder_name: &str, manifest: &serde_json::Value) -> Option<LevelEntry> {
    if !format_ok(manifest["format"].as_u64()) {
        return None;
    }
    let mut packs: Vec<PackRef> = serde_json::from_value(manifest["packs"].clone()).unwrap_or_default();
    crate::packs::mark(&mut packs);
    for pack in &mut packs {
        pack.path = pack.path.take().filter(|path| !path.is_empty()).map(|path| format!("{folder_name}/{path}"));
        pack.preview = pack.preview.take().filter(|path| !path.is_empty()).map(|path| format!("{folder_name}/{path}"));
    }
    let files = &manifest["files"];
    let text = |value: &serde_json::Value| value.as_str().unwrap_or("").to_string();
    let inside = |name: &str| format!("{folder_name}/{name}");
    let included = manifest["audio"]["included"].as_bool() == Some(true);
    Some(LevelEntry {
        slug: folder_name.to_string(), title: text(&manifest["title"]), description: text(&manifest["description"]),
        song: serde_json::from_value(manifest["song"].clone()).unwrap_or_default(), mapper: text(&manifest["mapper"]),
        duration_seconds: manifest["duration_seconds"].as_f64().unwrap_or(0.0), tempo_bpm: manifest["tempo_bpm"].as_f64(),
        difficulties: serde_json::from_value(manifest["difficulties"].clone()).unwrap_or_default(),
        version: manifest["version"].as_str().map(String::from),
        requires: serde_json::from_value(manifest["requires"].clone()).unwrap_or_default(),
        sequences: serde_json::from_value(manifest["sequences"].clone()).unwrap_or_default(),
        counts: manifest["counts"].clone(), manifest: inside("manifest.json"),
        level: inside(files["level"].as_str().unwrap_or("level.gunkata.zip")), level_sha256: text(&files["level_sha256"]),
        level_bytes: files["level_bytes"].as_u64(), cover: files["cover"].as_str().map(inside),
        poster: files["poster"].as_str().filter(|name| !name.is_empty()).map(inside),
        previews: files["previews"].as_array().map(|names| names.iter().filter_map(|name| name.as_str()).map(inside).collect()).unwrap_or_default(),
        source: serde_json::from_value(manifest["source"].clone()).ok().flatten(),
        backup_sources: serde_json::from_value(manifest["backup_sources"].clone()).unwrap_or_default(),
        release: manifest["release"].as_str().filter(|release| !release.trim().is_empty()).map(String::from),
        release_notes: manifest["release_notes"].as_str().and_then(release_notes),
        updated: manifest["updated"].as_str().filter(|day| is_day(day)).map(String::from),
        tags: serde_json::from_value(manifest["tags"].clone()).unwrap_or_default(),
        added: manifest["added"].as_str().map(String::from),
        workout: serde_json::from_value(manifest["workout"].clone()).ok().flatten(),
        page: Some(format!("index.html#{folder_name}")),
        audio_included: included,
        audio_licence: manifest["audio"]["licence"].as_str().filter(|_| included).map(String::from),
        audio: files["audio"].as_str().filter(|_| included).map(inside),
        audio_sha256: files["audio_sha256"].as_str().map(String::from),
        audio_bytes: files["audio_bytes"].as_u64(),
        packs,
    })
}

fn parse_index(bytes: &[u8]) -> Result<Index> {
    let mut index: Index = serde_json::from_slice(bytes)
        .map_err(|error| err("bad_index", format!("The library index is not valid: {error}"), "Check the address points at an index.json written by share_level.py index."))?;
    if !format_ok(Some(index.format)) {
        let hint = if index.format < FORMAT { "The library was packed with an older tool. Tell whoever hosts it to pack the levels again." } else { "Update the app." };
        return Err(err("bad_index", format!("The library uses sharing format {}; this app reads formats {FORMAT} and {FORMAT_PACKS}.", index.format), hint));
    }
    // A level's packs say where they are through the catalogue: one folder per pack, fetched once.
    crate::packs::mark(&mut index.packs);
    let catalogue = index.packs.clone();
    for pack in catalogue.iter().chain(index.levels.iter().flat_map(|level| level.packs.iter())) {
        for path in [&pack.path, &pack.preview].into_iter().flatten() {
            safe_relative(path)?;
        }
    }
    for level in &mut index.levels {
        crate::packs::mark(&mut level.packs);
        for pack in &mut level.packs {
            if let Some(listed) = catalogue.iter().find(|listed| listed.sha256 == pack.sha256 && listed.id == pack.id) {
                pack.path = listed.path.clone();
                pack.preview = pack.preview.take().or_else(|| listed.preview.clone());
                pack.bytes = pack.bytes.or(listed.bytes);
                pack.triangles = pack.triangles.or(listed.triangles);
                if pack.description.is_empty() { pack.description = listed.description.clone(); }
                if pack.license.is_empty() { pack.license = listed.license.clone(); }
            }
        }
    }
    for level in &index.levels {
        safe_relative(&level.level)?;
        safe_relative(&level.manifest)?;
        if let Some(audio) = &level.audio {
            safe_relative(audio)?;
        }
    }
    Ok(index)
}

/// The library as a file or folder on this computer, for a tool that reads one (`share_level.py validate --index`):
/// the folder itself, or the copy of a web library's index.json kept from the last fetch. None when there is neither.
pub fn local_index(source: &Source, cache: &Path) -> Option<PathBuf> {
    match source {
        Source::Folder(folder) => folder.is_dir().then(|| folder.clone()),
        Source::Url { base, .. } => Some(cached_file(cache, base, "index.json")).filter(|file| file.is_file()),
    }
}

/// Where the copy of one library file fetched from `base` is kept.
fn cached_file(cache: &Path, base: &str, name: &str) -> PathBuf {
    cache.join(&sha256_bytes(base.as_bytes())[..12]).join(name)
}

/// One file from a URL, kept in `cache` and asked for again with its ETag and date, so an unchanged
/// file costs one small request. Returns the bytes and how they were had: "fresh", "unchanged", or
/// "offline" (the server could not be reached and the kept copy is used).
pub fn fetch_cached(url: &str, kept: &Path, limit: u64) -> Result<(Vec<u8>, &'static str)> {
    let meta = kept.with_extension("meta.json");
    let held: Option<Validators> = if kept.is_file() { std::fs::read_to_string(&meta).ok().and_then(|text| serde_json::from_str(&text).ok()) } else { None };
    let held = held.filter(|held| !held.etag.is_empty() || !held.last_modified.is_empty());
    match http_get_conditional(url, limit, held.as_ref()) {
        Ok(Fetched::NotModified) => Ok((std::fs::read(kept).map_err(|error| io("Could not read the kept copy of the library", error))?, "unchanged")),
        Ok(Fetched::Body { bytes, etag, last_modified }) => {
            if let Some(folder) = kept.parent() {
                std::fs::create_dir_all(folder).map_err(|error| io("Could not create the library cache", error))?;
            }
            write_atomic(kept, &bytes)?;
            write_atomic(&meta, serde_json::to_string(&Validators { etag, last_modified }).expect("validators serialise").as_bytes())?;
            Ok((bytes, "fresh"))
        }
        Err(error) if error.code == "unreachable" && kept.is_file() =>
            Ok((std::fs::read(kept).map_err(|error| io("Could not read the kept copy of the library", error))?, "offline")),
        Err(error) => Err(error),
    }
}

/// Load the index. A folder without index.json is scanned for packed levels instead.
pub fn load_index(source: &Source) -> Result<Index> {
    load_index_cached(source, None).map(|(index, _)| index)
}

/// Load the index; from a URL, through a copy kept in `cache` (see `fetch_cached`). The text says how it was had.
pub fn load_index_cached(source: &Source, cache: Option<&Path>) -> Result<(Index, &'static str)> {
    let bytes = match source {
        Source::Url { index, base } => match cache {
            Some(cache) => {
                let (bytes, how) = fetch_cached(index, &cached_file(cache, base, "index.json"), MAX_INDEX)
                    .map_err(|error| if ["not_found", "unreachable", "http_error"].contains(&error.code.as_str()) { AppError { code: "fetch_failed".into(), ..error } } else { error })?;
                return parse_index(&bytes).map(|index| (index, how));
            }
            None => http_get(index, MAX_INDEX)?,
        },
        Source::Folder(folder) if folder.join("index.json").is_file() => read(source, "index.json", MAX_INDEX)?,
        Source::Folder(folder) => {
            let mut levels = Vec::new();
            let mut names: Vec<String> = std::fs::read_dir(folder).map_err(|error| io("Could not read the library folder", error))?
                .filter_map(|entry| entry.ok()).filter(|entry| entry.path().join("manifest.json").is_file())
                .map(|entry| entry.file_name().to_string_lossy().to_string()).collect();
            names.sort();
            for name in names {
                let text = std::fs::read_to_string(folder.join(&name).join("manifest.json")).unwrap_or_default();
                if let Some(entry) = serde_json::from_str(&text).ok().and_then(|manifest| entry_from_manifest(&name, &manifest)) {
                    levels.push(entry);
                }
            }
            if levels.is_empty() {
                return Err(err("empty_library", format!("{} holds no packed levels.", folder.display()),
                               "Choose the folder that contains index.json, or the level folders written by share_level.py pack."));
            }
            return Ok((Index { format: FORMAT, title: folder.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default(), levels, packs: Vec::new() }, "fresh"));
        }
    };
    parse_index(&bytes).map(|index| (index, "fresh"))
}

/// The HTTP status in an error `http_get_conditional` made from a server's answer.
fn status_of(error: &AppError) -> Option<u16> {
    let digits = error.message.rsplit("HTTP ").next()?.trim_end_matches('.');
    (error.code == "http_error" || error.code == "not_found").then(|| digits.parse().ok()).flatten()
}

/// Why a library on the web did not answer, in plain terms, each ending in something the person can do:
/// `library_offline` (no connection), `library_not_there` (nothing at the address, yet) or
/// `library_server_error` (the server answered with an error; the message carries its code).
/// `public`: the address is the one built into the app, not one the person typed.
pub fn plain_problem(error: AppError, public: bool) -> AppError {
    let folder = "or use a folder of levels on this computer";
    match error.code.as_str() {
        "unreachable" => err("library_offline", "The level library could not be reached: this computer has no connection to it.",
                             format!("Check the internet connection and try again, {folder}.")),
        "not_found" if public => err("library_not_there", "The public level library is not available at its address yet.",
                                     format!("It may not have opened yet. Try again later, {folder}.")),
        "not_found" => err("library_not_there", "There is no level library at the address in Settings (the server answered HTTP 404).",
                           format!("Check the address in Settings, {folder}.")),
        "http_error" => err("library_server_error", format!("The level library's server answered with an error (HTTP {}).", status_of(&error).unwrap_or(0)),
                            format!("That is a problem at its end, not yours. Try again in a little while, {folder}.")),
        "fetch_failed" => err("library_offline", "The level library stopped answering part-way.", format!("Try again, {folder}.")),
        _ => error,
    }
}

/// What the Library page shows: the index, how it was had ("fresh", "unchanged", or "offline" for a saved copy),
/// and, with a saved copy, why the library itself could not be read.
pub struct Loaded {
    pub index: Index,
    pub how: &'static str,
    pub problem: Option<AppError>,
}

/// Load the index for the Library page. When a library on the web cannot be read for any reason (no connection,
/// nothing at the address, a server error, a damaged answer) and a copy from an earlier visit is kept, that copy
/// is returned with the reason; without a copy, the reason is the error.
pub fn load_index_saved(source: &Source, cache: &Path, public: bool) -> Result<Loaded> {
    let Source::Url { index, base } = source else {
        return load_index_cached(source, Some(cache)).map(|(index, how)| Loaded { index, how, problem: None });
    };
    let kept = cached_file(cache, base, "index.json");
    let meta = kept.with_extension("meta.json");
    let held: Option<Validators> = if kept.is_file() { std::fs::read_to_string(&meta).ok().and_then(|text| serde_json::from_str(&text).ok()) } else { None };
    let held = held.filter(|held| !held.etag.is_empty() || !held.last_modified.is_empty());
    let saved = || std::fs::read(&kept).ok().and_then(|bytes| parse_index(&bytes).ok());
    let fresh = match http_get_conditional(index, MAX_INDEX, held.as_ref()) {
        Ok(Fetched::NotModified) => match saved() {
            Some(index) => return Ok(Loaded { index, how: "unchanged", problem: None }),
            None => http_get_conditional(index, MAX_INDEX, None),
        },
        other => other,
    };
    let problem = match fresh {
        Ok(Fetched::Body { bytes, etag, last_modified }) => match parse_index(&bytes) {
            Ok(index) => {
                if let Some(folder) = kept.parent() {
                    std::fs::create_dir_all(folder).map_err(|error| io("Could not create the library cache", error))?;
                }
                write_atomic(&kept, &bytes)?;
                write_atomic(&meta, serde_json::to_string(&Validators { etag, last_modified }).expect("validators serialise").as_bytes())?;
                return Ok(Loaded { index, how: "fresh", problem: None });
            }
            Err(error) => error,
        },
        Ok(Fetched::NotModified) => err("fetch_failed", "The library did not send its index.", "Try again."),
        Err(error) => plain_problem(error, public),
    };
    match saved() {
        Some(index) => Ok(Loaded { index, how: "offline", problem: Some(problem) }),
        None => Err(problem),
    }
}

/// One level's rating: the mean of the 1 to 5 ratings on its thread, how many there are, and the thread.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Rating {
    pub average: Option<f64>,
    pub count: u64,
    pub thread: String,
}

/// `ratings.json`, the one static file the index repository's script writes from the rating threads.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Ratings {
    pub format: u64,
    pub repository: String,
    pub levels: std::collections::BTreeMap<String, Rating>,
}

/// A rating thread the app may open in the browser: an issue of a GitHub repository, and nothing else.
pub fn thread_ok(url: &str) -> bool {
    let Some(rest) = url.strip_prefix("https://github.com/") else { return false };
    let parts: Vec<&str> = rest.split('/').collect();
    let name = |part: &str| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_alphanumeric() || b"-_.".contains(&byte));
    parts.len() == 4 && name(parts[0]) && name(parts[1]) && parts[2] == "issues" && !parts[3].is_empty() && parts[3].bytes().all(|byte| byte.is_ascii_digit())
}

/// The library's ratings. A library without the file has none, which is not an error; nor is a file
/// that cannot be read, since ratings are an extra. Threads that are not GitHub issues are dropped.
pub fn load_ratings(source: &Source, cache: Option<&Path>) -> Ratings {
    let bytes = match source {
        Source::Folder(folder) => std::fs::read(folder.join("ratings.json")).ok(),
        Source::Url { base, .. } => {
            let url = format!("{base}ratings.json");
            match cache {
                Some(cache) => fetch_cached(&url, &cached_file(cache, base, "ratings.json"), MAX_INDEX).ok().map(|(bytes, _)| bytes),
                None => http_get(&url, MAX_INDEX).ok(),
            }
        }
    };
    let mut ratings: Ratings = bytes.and_then(|bytes| serde_json::from_slice(&bytes).ok()).unwrap_or_default();
    ratings.levels.retain(|_, rating| {
        rating.average = rating.average.filter(|average| (1.0..=5.0).contains(average) && rating.count > 0);
        thread_ok(&rating.thread)
    });
    ratings
}

/// The address of a level on the library's page for people, when the library is on the web.
pub fn page_url(source: &Source, entry: &LevelEntry) -> Option<String> {
    let Source::Url { base, .. } = source else { return None };
    if !base.starts_with("https://") {
        return None;
    }
    let slug_ok = !entry.slug.is_empty() && entry.slug.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-');
    slug_ok.then(|| format!("{base}index.html#{}", entry.slug))
}

pub fn find<'a>(index: &'a Index, slug: &str) -> Result<&'a LevelEntry> {
    index.levels.iter().find(|level| level.slug == slug)
        .ok_or_else(|| err("not_in_library", format!("The library no longer lists {slug}."), "Reload the library."))
}

/// A local folder holding manifest.json and the level ZIP, as `share_level.py install` expects.
/// Levels from a URL are downloaded into `cache` once and checked against the hash in the index.
pub fn prepare_level(source: &Source, entry: &LevelEntry, cache: &Path) -> Result<PathBuf> {
    if let Source::Folder(folder) = source {
        let level = folder.join(safe_relative(&entry.level)?);
        return level.parent().map(Path::to_path_buf).ok_or_else(|| err("bad_index", "The level has no folder.", ""));
    }
    let hosted = entry.audio.as_deref().filter(|_| entry.audio_included);
    let Source::Url { base, .. } = source else { unreachable!() };
    let folder = cache.join(&sha256_bytes(base.as_bytes())[..12]).join(crate::device::safe_name(&entry.slug)?);
    let level = folder.join(crate::device::safe_name(entry.level.rsplit('/').next().unwrap_or(""))?);
    let manifest = folder.join("manifest.json");
    let cached = manifest.is_file() && level.is_file() && sha256_file(&level)? == entry.level_sha256;
    if !cached {
        std::fs::create_dir_all(&folder).map_err(|error| io("Could not create the download folder", error))?;
        let manifest_bytes = read(source, &entry.manifest, MAX_INDEX)?;
        let level_bytes = read(source, &entry.level, MAX_LEVEL)?;
        let got = sha256_bytes(&level_bytes);
        if got != entry.level_sha256 {
            return Err(err("damaged_level", format!("The downloaded level does not match the library's hash (got {got})."),
                           "Try again. If it keeps happening, tell whoever hosts the library."));
        }
        write_atomic(&level, &level_bytes)?;
        write_atomic(&manifest, &manifest_bytes)?;
    }
    // Audio the submitter cleared for sharing comes with the level, checked like the level itself.
    if let Some(relative) = hosted {
        let name = crate::device::safe_name(relative.rsplit('/').next().unwrap_or(""))?;
        let file = folder.join(name);
        let wanted = entry.audio_sha256.as_deref().unwrap_or("");
        if !(file.is_file() && sha256_file(&file)? == wanted) {
            let bytes = read(source, relative, MAX_AUDIO)?;
            let got = sha256_bytes(&bytes);
            if got != wanted {
                return Err(err("damaged_level", format!("The downloaded audio does not match the library's hash (got {got})."),
                               "Try again. If it keeps happening, tell whoever hosts the library."));
            }
            write_atomic(&file, &bytes)?;
        }
    }
    Ok(folder)
}

#[cfg(test)]
mod release_notes_tests {
    use super::*;

    #[test]
    fn release_notes_are_read_from_a_manifest_and_an_index_and_left_out_when_absent() {
        let manifest = serde_json::json!({ "format": FORMAT, "slug": "a", "title": "A", "version": "1.1.0",
            "release_notes": "  Fixed the drop at 1:10.\nTry the second half again.\u{7}  ", "files": { "level": "l.zip", "level_sha256": "0".repeat(64) } });
        let entry = entry_from_manifest("a", &manifest).unwrap();
        assert_eq!(entry.release_notes.as_deref(), Some("Fixed the drop at 1:10.\nTry the second half again."));
        assert_eq!(serde_json::to_value(&entry).unwrap()["release_notes"], "Fixed the drop at 1:10.\nTry the second half again.");
        let plain = entry_from_manifest("a", &serde_json::json!({ "format": FORMAT, "slug": "a", "title": "A", "release_notes": "   ",
            "files": { "level": "l.zip", "level_sha256": "0".repeat(64) } })).unwrap();
        assert_eq!(plain.release_notes, None);
        assert!(serde_json::to_value(&plain).unwrap().get("release_notes").is_none(), "an index this app writes is as before");
        // In an index: text is read, anything else is none, and the library still opens.
        let index = |notes: &str| format!(r#"{{"format":{FORMAT},"title":"T","levels":[{{"slug":"a","title":"A","manifest":"a/manifest.json","level":"a/l.zip"{notes}}}]}}"#);
        assert_eq!(parse_index(index(r#","release_notes":"Faster ending.""#).as_bytes()).unwrap().levels[0].release_notes.as_deref(), Some("Faster ending."));
        assert_eq!(parse_index(index(r#","release_notes":7"#).as_bytes()).unwrap().levels[0].release_notes, None);
        assert_eq!(parse_index(index("").as_bytes()).unwrap().levels[0].release_notes, None);
        assert_eq!(release_notes(&"x".repeat(MAX_RELEASE_NOTES + 50)).unwrap().len(), MAX_RELEASE_NOTES);
    }

    #[test]
    fn the_day_a_version_was_published_is_read_when_it_is_a_date() {
        let manifest = |updated: serde_json::Value| serde_json::json!({ "format": FORMAT, "slug": "a", "title": "A", "updated": updated,
            "files": { "level": "l.zip", "level_sha256": "0".repeat(64) } });
        assert_eq!(entry_from_manifest("a", &manifest("2026-12-05".into())).unwrap().updated.as_deref(), Some("2026-12-05"));
        for odd in [serde_json::json!("2026-13-01"), serde_json::json!("5 Dec"), serde_json::json!(20261205), serde_json::Value::Null] {
            assert_eq!(entry_from_manifest("a", &manifest(odd.clone())).unwrap().updated, None, "{odd}");
        }
        let plain = entry_from_manifest("a", &serde_json::json!({ "format": FORMAT, "slug": "a", "title": "A", "files": { "level": "l.zip", "level_sha256": "0".repeat(64) } })).unwrap();
        assert!(serde_json::to_value(&plain).unwrap().get("updated").is_none());
        let index = |updated: &str| format!(r#"{{"format":{FORMAT},"title":"T","levels":[{{"slug":"a","title":"A","manifest":"a/manifest.json","level":"a/l.zip"{updated}}}]}}"#);
        assert_eq!(parse_index(index(r#","updated":"2026-12-05""#).as_bytes()).unwrap().levels[0].updated.as_deref(), Some("2026-12-05"));
        assert_eq!(parse_index(index(r#","updated":true"#).as_bytes()).unwrap().levels[0].updated, None);
        assert_eq!(parse_index(index("").as_bytes()).unwrap().levels[0].updated, None);
    }
}
