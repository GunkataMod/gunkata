//! Which version of a library level the app installed, for each place levels go (a headset by its serial, or
//! `steam::RECORD_KEY`). A level on the headset carries no version of its own: its name is `Gunkata-<slug>` whatever
//! the version, and its `level.pw` has none. So the app writes the library's version down when it installs a level,
//! and the Library compares that with the library's version to offer "Update".
//!
//! A level the app did not install, or installed before it kept this record, has no known version: the window then
//! says only that it is installed, never that it is out of date.
use crate::device::InstalledLevel;
use crate::error::{io, Result};
use crate::packs::level_key;
use crate::settings::write_atomic;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Record {
    pub slug: String,
    /// The level's version in the library when it was installed, three numbers.
    pub version: String,
}

/// The levels installed in one place. The key is the level's name there, lower case, without ".zip"
/// (`packs::level_key`): the ZIP and the folder the game imports it into share it.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Place {
    pub levels: BTreeMap<String, Record>,
}

fn file(data: &Path, place: &str) -> PathBuf {
    let safe: String = place.chars().map(|c| if c.is_ascii_alphanumeric() || c == '-' { c } else { '_' }).collect();
    data.join("installed-versions").join(format!("{}.json", if safe.is_empty() { "headset".to_string() } else { safe }))
}

pub fn load(data: &Path, place: &str) -> Place {
    std::fs::read_to_string(file(data, place)).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

fn save(data: &Path, place: &str, records: &Place) -> Result<()> {
    let path = file(data, place);
    std::fs::create_dir_all(path.parent().expect("a file in a folder")).map_err(|error| io("Could not create the folder of installed versions", error))?;
    write_atomic(&path, serde_json::to_string_pretty(records).expect("serialise").as_bytes())
}

/// A level was installed as `remote_name`: remember its version. A level the library gives no version forgets
/// any version an earlier copy had, so the window never claims one it does not know.
pub fn remember(data: &Path, place: &str, remote_name: &str, slug: &str, version: Option<&str>) -> Result<()> {
    let mut records = load(data, place);
    let key = level_key(remote_name);
    let version = version.map(str::trim).filter(|version| crate::update::parse_version(version).is_some());
    let changed = match version {
        Some(version) => records.levels.insert(key, Record { slug: slug.to_string(), version: version.to_string() }).as_ref().map(|old| old.version.as_str()) != Some(version),
        None => records.levels.remove(&key).is_some(),
    };
    if changed { save(data, place, &records) } else { Ok(()) }
}

/// Fill in the version of each listed level the app installed, and forget the ones that are no longer there (removed
/// in the game, by another tool, by a reinstall), so that a copy put back by other means is not given an old record.
pub fn annotate(data: &Path, place: &str, levels: &mut [InstalledLevel]) {
    let mut records = load(data, place);
    if records.levels.is_empty() {
        return;
    }
    let present: Vec<String> = levels.iter().map(|level| level_key(&level.name)).collect();
    let before = records.levels.len();
    records.levels.retain(|key, _| present.contains(key));
    if records.levels.len() != before {
        let _ = save(data, place, &records);
    }
    for level in levels {
        if let Some(record) = records.levels.get(&level_key(&level.name)) {
            level.version = record.version.clone();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn listed(name: &str, location: &str) -> InstalledLevel {
        crate::device::installed_from_level(name, location, "")
    }

    #[test]
    fn a_version_is_remembered_per_place_and_read_back_for_the_zip_and_the_imported_folder() {
        let data = tempfile::tempdir().unwrap();
        remember(data.path(), "Q1", "Gunkata-one.zip", "one", Some("1.2.0")).unwrap();
        remember(data.path(), "steam-pc", "Gunkata-one.zip", "one", Some("1.0.0")).unwrap();
        let mut quest = vec![listed("Gunkata-one", "mix"), listed("Gunkata-two.zip", "zip")];
        annotate(data.path(), "Q1", &mut quest);
        assert_eq!(quest[0].version, "1.2.0");
        assert_eq!(quest[1].version, "", "a level the app has no record of has no version");
        let mut steam = vec![listed("Gunkata-one.zip", "zip")];
        annotate(data.path(), "steam-pc", &mut steam);
        assert_eq!(steam[0].version, "1.0.0");
    }

    #[test]
    fn a_level_without_a_version_forgets_the_old_one_and_a_gone_level_is_forgotten() {
        let data = tempfile::tempdir().unwrap();
        remember(data.path(), "Q1", "Gunkata-one.zip", "one", Some("1.0.0")).unwrap();
        remember(data.path(), "Q1", "Gunkata-one.zip", "one", None).unwrap();
        assert!(load(data.path(), "Q1").levels.is_empty());
        remember(data.path(), "Q1", "Gunkata-one.zip", "one", Some("not a version")).unwrap();
        assert!(load(data.path(), "Q1").levels.is_empty(), "only a version is kept");
        remember(data.path(), "Q1", "Gunkata-one.zip", "one", Some("1.1.0")).unwrap();
        remember(data.path(), "Q1", "Gunkata-two.zip", "two", Some("2.0.0")).unwrap();
        // "one" was removed in the game: the record goes, so a copy put back by hand later is not called 1.1.0.
        let mut levels = vec![listed("Gunkata-two", "mix")];
        annotate(data.path(), "Q1", &mut levels);
        assert_eq!(levels[0].version, "2.0.0");
        assert_eq!(load(data.path(), "Q1").levels.keys().collect::<Vec<_>>(), ["gunkata-two"]);
    }
}
