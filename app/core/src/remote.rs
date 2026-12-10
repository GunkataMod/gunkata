//! The remote config: one small JSON document the app reads at start, so that the addresses it uses
//! (the level library, the repository, the tip page, a backend, the update manifest) can change without
//! a new version of the app.
//!
//! Order: the document at the first address that answers with a valid one; else the copy kept from the
//! last time; else the values compiled in (`crate::config`). A field that is missing or is not a plain
//! https address falls back to the compiled value on its own, so a damaged document cannot blank the app.
//! `app/remote-config.json` in the repository is the document itself.
use crate::config;
use crate::library::link_problem;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::time::Duration;

pub const SCHEMA: u64 = 1;
const LIMIT: u64 = 64 * 1024;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Remote {
    /// The index.json of the public level library. Empty: there is none.
    pub index_url: String,
    pub repository_url: String,
    /// Empty: no tip button.
    pub tip_url: String,
    /// Prefix of the optional backend (ratings, submissions; server/API.md). Empty: no backend.
    pub api_base: String,
    /// Switches for online features, by name. A feature that is not named is off.
    pub features: BTreeMap<String, bool>,
    /// Versions of the app older than this are asked to update. Empty: none is too old.
    pub min_app_version: String,
    /// A line of plain text to show. Empty: nothing.
    pub motd: String,
    /// The update manifest. Empty: `latest.json` of the repository's newest release.
    pub update_url: String,
    /// News about the library shown once in a small panel ("what changed, which levels to try again"). None: nothing.
    #[serde(default)]
    pub notes: Option<Notes>,
    /// Library levels to list first (under the default "Newest" order) with a short label on their cards, e.g. the
    /// levels of a rework. None: no level is set apart. Apps before 0.4.3 ignore it.
    #[serde(default)]
    pub featured: Option<Featured>,
}

/// The remote config's optional `featured`: `{"label": "Reworked", "levels": ["slug", …]}`.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct Featured {
    /// At most 24 characters, shown on each featured card. May be empty: the levels are then only listed first.
    pub label: String,
    pub levels: Vec<String>,
}

/// The remote config's optional `notes`: `{"id": "2026-12-levels-2", "title": "…", "body": "…", "levels": ["slug", …]}`.
/// The window shows them until the person closes them, once per `id` (`Settings::notes_seen`).
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(default)]
pub struct Notes {
    pub id: String,
    pub title: String,
    pub body: String,
    /// Slugs of library levels the notes are about: "Show these levels" filters the Library to them.
    pub levels: Vec<String>,
}

/// The notes of a document, or None when there are none or they are not usable: an id (at most 100 characters) and a
/// title or a body. Text is trimmed and cut to length; control characters other than line breaks are left out of the body.
pub fn parse_notes(value: Option<&serde_json::Value>) -> Option<Notes> {
    let object = value?.as_object()?;
    let text = |key: &str, limit: usize, lines: bool| -> String {
        let found = object.get(key).and_then(|found| found.as_str()).unwrap_or("").trim();
        let kept: String = found.chars().filter(|c| (lines && *c == '\n') || !c.is_control()).take(limit).collect();
        kept.trim().to_string()
    };
    let id = text("id", 100, false);
    let (title, body) = (text("title", 120, false), text("body", 2000, true));
    if id.is_empty() || (title.is_empty() && body.is_empty()) {
        return None;
    }
    let slug = |slug: &&str| !slug.is_empty() && slug.len() <= 120 && slug.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-');
    let mut levels: Vec<String> = Vec::new();
    for found in object.get("levels").and_then(|found| found.as_array()).into_iter().flatten().filter_map(|found| found.as_str()).map(str::trim).filter(slug).take(100) {
        if !levels.iter().any(|known| known == found) {
            levels.push(found.to_string());
        }
    }
    Some(Notes { id, title, body, levels })
}

fn is_slug(slug: &str) -> bool {
    !slug.is_empty() && slug.len() <= 120 && slug.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
}

/// The featured levels of a document, or None when it names no usable slug. Each slug is kept once, in order; at most 24.
pub fn parse_featured(value: Option<&serde_json::Value>) -> Option<Featured> {
    let object = value?.as_object()?;
    let label: String = object.get("label").and_then(|found| found.as_str()).unwrap_or("").trim()
        .chars().filter(|c| !c.is_control()).take(24).collect();
    let mut levels: Vec<String> = Vec::new();
    for found in object.get("levels").and_then(|found| found.as_array()).into_iter().flatten().filter_map(|found| found.as_str()).map(str::trim) {
        if is_slug(found) && !levels.iter().any(|known| known == found) && levels.len() < 24 {
            levels.push(found.to_string());
        }
    }
    if levels.is_empty() { None } else { Some(Featured { label: label.trim().to_string(), levels }) }
}

impl Default for Remote {
    /// The values compiled into the app.
    fn default() -> Self {
        Remote { index_url: config::INDEX_URL.into(), repository_url: config::REPOSITORY_URL.into(), tip_url: config::TIP_URL.into(),
                 api_base: String::new(), features: BTreeMap::new(), min_app_version: String::new(), motd: String::new(), update_url: String::new(), notes: None,
                 featured: None }
    }
}

impl Remote {
    /// No address at all: for tests, which must never reach a real server.
    pub fn none() -> Self {
        Remote { index_url: String::new(), repository_url: String::new(), ..Remote::default() }
    }

    /// Where the update manifest is.
    pub fn update_manifest(&self) -> String {
        if self.update_url.is_empty() { format!("{}{}", self.repository_url.trim_end_matches('/'), config::UPDATE_MANIFEST_PATH) } else { self.update_url.clone() }
    }

    pub fn feature(&self, name: &str) -> bool {
        self.features.get(name).copied().unwrap_or(false)
    }

    /// Levels may bring enemy packs of their own, which the app adds to the game file. On unless the
    /// document says `"packs": false`: the switch exists so that it can be turned off for everyone at once.
    pub fn packs_enabled(&self) -> bool {
        self.features.get("packs").copied().unwrap_or(true)
    }

    /// This version of the app is older than the document allows.
    pub fn too_old(&self, version: &str) -> bool {
        !self.min_app_version.is_empty() && crate::update::is_newer(version, &self.min_app_version)
    }
}

/// Read a document. None when it is not JSON, not an object or of a newer schema: then the next source is tried.
pub fn parse(bytes: &[u8]) -> Option<Remote> {
    let value: serde_json::Value = serde_json::from_slice(bytes).ok()?;
    let object = value.as_object()?;
    if object.get("schema").and_then(|schema| schema.as_u64()) != Some(SCHEMA) {
        return None;
    }
    let defaults = Remote::default();
    let text = |key: &str| object.get(key).and_then(|found| found.as_str()).map(str::trim);
    // An address is taken only when it is a plain https one. `may_be_empty`: "" is a value (no tip page), not a mistake.
    let address = |key: &str, default: &str, may_be_empty: bool| match text(key) {
        Some("") if may_be_empty => String::new(),
        Some(found) if link_problem(found).is_none() => found.to_string(),
        _ => default.to_string(),
    };
    let features = object.get("features").and_then(|found| found.as_object())
        .map(|found| found.iter().filter_map(|(name, on)| on.as_bool().map(|on| (name.clone(), on))).collect()).unwrap_or_default();
    let version = text("min_app_version").filter(|found| crate::update::parse_version(found).is_some()).unwrap_or("").to_string();
    Some(Remote {
        index_url: address("index_url", &defaults.index_url, false),
        repository_url: address("repository_url", &defaults.repository_url, false),
        tip_url: address("tip_url", &defaults.tip_url, true),
        api_base: address("api_base", "", true),
        update_url: address("update_url", "", true),
        features, min_app_version: version,
        motd: text("motd").unwrap_or("").chars().filter(|c| !c.is_control()).take(300).collect(),
        notes: parse_notes(object.get("notes")),
        featured: parse_featured(object.get("featured")),
    })
}

pub fn cache_file(data: &Path) -> PathBuf {
    data.join("remote-config.json")
}

/// The copy kept from the last successful fetch, or the compiled values. Never touches the network.
pub fn cached(data: &Path) -> Remote {
    std::fs::read(cache_file(data)).ok().and_then(|bytes| parse(&bytes)).unwrap_or_default()
}

fn get(url: &str) -> Option<Vec<u8>> {
    let agent = ureq::AgentBuilder::new().timeout_connect(Duration::from_secs(4)).timeout_read(Duration::from_secs(6)).user_agent("gunkata-app").build();
    let response = agent.get(url).call().ok()?;
    let mut bytes = Vec::new();
    response.into_reader().take(LIMIT + 1).read_to_end(&mut bytes).ok()?;
    (bytes.len() as u64 <= LIMIT).then_some(bytes)
}

/// Fetch the document from the first of `urls` that answers with a valid one and keep a copy. Returns the
/// config to use and where it came from: "remote" (with the address), "cache" or "defaults".
pub fn refresh(data: &Path, urls: &[&str]) -> (Remote, String) {
    for url in urls {
        let Some(bytes) = get(url) else { continue };
        let Some(found) = parse(&bytes) else {
            crate::log::line(data, &format!("config: {url} did not answer with a config document"));
            continue;
        };
        let _ = std::fs::create_dir_all(data);
        let _ = crate::settings::write_atomic(&cache_file(data), &bytes);
        return (found, format!("remote {url}"));
    }
    match std::fs::read(cache_file(data)).ok().and_then(|bytes| parse(&bytes)) {
        Some(kept) => (kept, "cache".into()),
        None => (Remote::default(), "defaults".into()),
    }
}

/// `refresh` from the two compiled-in addresses.
pub fn refresh_default(data: &Path) -> (Remote, String) {
    let found = refresh(data, &[config::CONFIG_URL, config::CONFIG_FALLBACK_URL]);
    crate::log::line(data, &format!("config: using {}", found.1));
    found
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn notes_are_read_when_usable_and_a_document_without_them_is_as_before() {
        let plain = parse(br#"{"schema":1,"motd":""}"#).unwrap();
        assert_eq!(plain.notes, None);
        assert_eq!(plain, Remote::default(), "no notes: exactly the values of a document before notes existed");
        let found = parse(br#"{"schema":1,"notes":{"id":" 2026-12-levels-2 ","title":"New versions","body":"Two levels were fixed.\nTry them again.\u0007",
            "levels":["for-the-emperor","Bad Slug","for-the-emperor","halo",7]}}"#).unwrap();
        let notes = found.notes.unwrap();
        assert_eq!(notes.id, "2026-12-levels-2");
        assert_eq!(notes.body, "Two levels were fixed.\nTry them again.", "line breaks kept, other control characters left out");
        assert_eq!(notes.levels, ["for-the-emperor", "halo"], "only slugs, each once");
        // Notes that cannot be shown or remembered are no notes; the rest of the document still counts.
        for odd in [r#""notes":"text""#, r#""notes":{"title":"No id"}"#, r#""notes":{"id":"x"}"#, r#""notes":null"#] {
            let read = parse(format!(r#"{{"schema":1,"motd":"hello",{odd}}}"#).as_bytes()).unwrap();
            assert_eq!((read.notes, read.motd.as_str()), (None, "hello"), "{odd}");
        }
        let long = parse(format!(r#"{{"schema":1,"notes":{{"id":"x","body":"{}"}}}}"#, "a".repeat(5000)).as_bytes()).unwrap();
        assert_eq!(long.notes.unwrap().body.len(), 2000);
    }

    #[test]
    fn featured_levels_are_read_when_usable_and_a_document_without_them_is_as_before() {
        let plain = parse(br#"{"schema":1,"motd":""}"#).unwrap();
        assert_eq!((plain.featured.clone(), plain), (None, Remote::default()));
        let found = parse(br#"{"schema":1,"featured":{"label":" Reworked\u0007 ","levels":["halo-theme-ring-assault","Bad Slug","halo-theme-ring-assault","genesis-hotel-after-hours",7]}}"#).unwrap();
        let featured = found.featured.unwrap();
        assert_eq!(featured.label, "Reworked");
        assert_eq!(featured.levels, ["halo-theme-ring-assault", "genesis-hotel-after-hours"], "only slugs, each once, in order");
        for odd in [r#""featured":"text""#, r#""featured":{"label":"No levels"}"#, r#""featured":{"levels":["Not A Slug"]}"#, r#""featured":null"#] {
            let read = parse(format!(r#"{{"schema":1,"motd":"hello",{odd}}}"#).as_bytes()).unwrap();
            assert_eq!((read.featured, read.motd.as_str()), (None, "hello"), "{odd}");
        }
        let long = parse(format!(r#"{{"schema":1,"featured":{{"label":"{}","levels":["a"]}}}}"#, "L".repeat(100)).as_bytes()).unwrap();
        assert_eq!(long.featured.unwrap().label.len(), 24);
    }
}
