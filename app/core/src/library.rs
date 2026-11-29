//! The level library: an index.json (and the folders it lists) on disk or at a URL the user configured.
use crate::error::{err, io, Result};
use crate::hashing::{sha256_bytes, sha256_file};
use crate::settings::write_atomic;
use serde::{Deserialize, Serialize};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::time::Duration;

/// 2: levels carry sequence names only. Format 1 carried the game's sequence definitions and is refused.
pub const FORMAT: u64 = 2;
const MAX_INDEX: u64 = 8 << 20;
const MAX_IMAGE: u64 = 8 << 20;
const MAX_LEVEL: u64 = 256 << 20;

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Song {
    pub title: String,
    pub artist: String,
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
    /// Mod-kit features the level uses. Empty means it plays on the unmodified game.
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
    pub previews: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
#[serde(default)]
pub struct Index {
    pub format: u64,
    pub title: String,
    pub levels: Vec<LevelEntry>,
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

fn http_get(url: &str, limit: u64) -> Result<Vec<u8>> {
    let agent = ureq::AgentBuilder::new().timeout_connect(Duration::from_secs(15)).timeout_read(Duration::from_secs(60))
        .user_agent("gunkata-app").build();
    let response = agent.get(url).call().map_err(|error| match error {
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
            let path = folder.join(relative);
            let size = std::fs::metadata(&path).map_err(|error| io(&format!("Could not read {}", path.display()), error))?.len();
            if size > limit {
                return Err(err("bad_index", format!("{} is larger than this app accepts.", path.display()), ""));
            }
            std::fs::read(&path).map_err(|error| io(&format!("Could not read {}", path.display()), error))
        }
        Source::Url { base, .. } => http_get(&format!("{base}{}", encode_path(relative)), limit),
    }
}

pub fn read_image(source: &Source, relative: &str) -> Result<Vec<u8>> {
    read(source, relative, MAX_IMAGE)
}

fn entry_from_manifest(folder_name: &str, manifest: &serde_json::Value) -> Option<LevelEntry> {
    if manifest["format"].as_u64() != Some(FORMAT) {
        return None;
    }
    let files = &manifest["files"];
    let text = |value: &serde_json::Value| value.as_str().unwrap_or("").to_string();
    let inside = |name: &str| format!("{folder_name}/{name}");
    Some(LevelEntry {
        slug: folder_name.to_string(), title: text(&manifest["title"]), description: text(&manifest["description"]),
        song: serde_json::from_value(manifest["song"].clone()).unwrap_or_default(), mapper: text(&manifest["mapper"]),
        duration_seconds: manifest["duration_seconds"].as_f64().unwrap_or(0.0), tempo_bpm: manifest["tempo_bpm"].as_f64(),
        difficulties: serde_json::from_value(manifest["difficulties"].clone()).unwrap_or_default(),
        requires: serde_json::from_value(manifest["requires"].clone()).unwrap_or_default(),
        sequences: serde_json::from_value(manifest["sequences"].clone()).unwrap_or_default(),
        counts: manifest["counts"].clone(), manifest: inside("manifest.json"),
        level: inside(files["level"].as_str().unwrap_or("level.gunkata.zip")), level_sha256: text(&files["level_sha256"]),
        level_bytes: files["level_bytes"].as_u64(), cover: files["cover"].as_str().map(inside),
        previews: files["previews"].as_array().map(|names| names.iter().filter_map(|name| name.as_str()).map(inside).collect()).unwrap_or_default(),
    })
}

/// Load the index. A folder without index.json is scanned for packed levels instead.
pub fn load_index(source: &Source) -> Result<Index> {
    let bytes = match source {
        Source::Url { index, .. } => http_get(index, MAX_INDEX)?,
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
            return Ok(Index { format: FORMAT, title: folder.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default(), levels });
        }
    };
    let index: Index = serde_json::from_slice(&bytes)
        .map_err(|error| err("bad_index", format!("The library index is not valid: {error}"), "Check the address points at an index.json written by share_level.py index."))?;
    if index.format != FORMAT {
        let hint = if index.format < FORMAT { "The library was packed with an older tool. Tell whoever hosts it to pack the levels again." } else { "Update the app." };
        return Err(err("bad_index", format!("The library uses sharing format {}; this app reads format {FORMAT}.", index.format), hint));
    }
    for level in &index.levels {
        safe_relative(&level.level)?;
        safe_relative(&level.manifest)?;
    }
    Ok(index)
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
    Ok(folder)
}
