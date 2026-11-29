//! What the user has chosen, kept as one JSON file in the app's data folder.
use crate::error::{io, Result};
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Settings {
    /// Empty: search for adb. Otherwise the file the user picked.
    pub adb_path: String,
    /// A folder, or the URL of an index.json. Empty: use `DEFAULT_INDEX_SOURCE`, the public library.
    pub index_source: String,
    /// Empty: the mod-kit helper inside the app. Otherwise a program with the same interface
    /// (modkit/gunkata_modkit.py's), for development and tests.
    pub modkit_helper: String,
    /// Build the patch with the Boltgun as its own gun instead of on the default pistol. Not yet played.
    pub modkit_gun_entry: bool,
    /// The first-run guide has been finished or skipped.
    pub setup_done: bool,
    /// Largest difference in where the music starts that is corrected without asking.
    pub max_offset_seconds: f64,
    pub serial: String,
    /// The song helper (yt-dlp) to run. Empty: the copy the app installed at the user's request, else one found on this computer.
    pub ytdlp_path: String,
    /// How a song the level does not carry is obtained: "" (ask), "helper" (fetch it from the level's link)
    /// or "manual" (the user always adds the file; never ask about the helper again).
    pub song_choice: String,
    /// Show the Maintainer page: playtest submissions fetched by the index repository's tools/review.py.
    pub maintainer: bool,
    /// The `review` folder of a clone of the index repository.
    pub review_dir: String,
    /// Empty: the share helper inside the app. Otherwise a program with the interface of tools/share_level.py.
    pub share_helper: String,
    /// Empty: `INDEX_REPOSITORY`. "owner/name" of the GitHub repository submissions are sent to.
    pub index_repository: String,
    /// Empty: `fetcher::RELEASE_BASE`. Where the song helper is downloaded from; set only by tests.
    pub ytdlp_release_base: String,
}

// ============================================================================================
// TODO(owner): THE PUBLIC LEVEL LIBRARY ADDRESS GOES HERE.
//
// Set this to the index.json of the GitHub Pages site once the index repository exists, for
// example "https://OWNER.github.io/REPO/index.json" (layout in docs/sharing.md). While it is
// empty the app says that no public library is set up yet and works with a folder the user
// chooses. It is the only address the app ever contacts.
// ============================================================================================
pub const DEFAULT_INDEX_SOURCE: &str = "";

/// The GitHub repository of the public level index: submissions are opened there as issues, by the user, in the browser.
pub const INDEX_REPOSITORY: &str = "mikecerisano/gunkata-levels";

/// True once a public library address has been compiled in.
pub fn default_library_configured() -> bool {
    !DEFAULT_INDEX_SOURCE.trim().is_empty()
}

impl Settings {
    /// The library to open: the user's choice, or the built-in public one when they have made none.
    pub fn library_source(&self) -> &str {
        if self.index_source.trim().is_empty() { DEFAULT_INDEX_SOURCE } else { self.index_source.trim() }
    }

    pub fn repository(&self) -> &str {
        if self.index_repository.trim().is_empty() { INDEX_REPOSITORY } else { self.index_repository.trim() }
    }
}

impl Default for Settings {
    fn default() -> Self {
        Settings { adb_path: String::new(), index_source: String::new(), modkit_helper: String::new(), modkit_gun_entry: false, setup_done: false,
                   max_offset_seconds: 5.0, serial: String::new(), ytdlp_path: String::new(), song_choice: String::new(), maintainer: false,
                   review_dir: String::new(), share_helper: String::new(), index_repository: String::new(), ytdlp_release_base: String::new() }
    }
}

pub fn file(data: &Path) -> PathBuf {
    data.join("settings.json")
}

pub fn load(data: &Path) -> Settings {
    std::fs::read_to_string(file(data)).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

pub fn save(data: &Path, settings: &Settings) -> Result<()> {
    std::fs::create_dir_all(data).map_err(|error| io("Could not create the settings folder", error))?;
    write_atomic(&file(data), serde_json::to_string_pretty(settings).expect("settings serialise").as_bytes())
}

/// Write beside the target and rename, so a crash never leaves half a file.
pub fn write_atomic(path: &Path, bytes: &[u8]) -> Result<()> {
    let partial = path.with_extension("part");
    std::fs::write(&partial, bytes).map_err(|error| io(&format!("Could not write {}", partial.display()), error))?;
    std::fs::rename(&partial, path).map_err(|error| io(&format!("Could not write {}", path.display()), error))
}
