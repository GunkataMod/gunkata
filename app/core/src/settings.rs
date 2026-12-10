//! What the user has chosen, kept as one JSON file in the app's data folder.
use crate::error::{io, Result};
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(default)]
pub struct Settings {
    /// Empty: search for adb. Otherwise the file the user picked.
    pub adb_path: String,
    /// A folder, or the URL of an index.json. Empty: the public library (`Env::library_source`).
    pub index_source: String,
    /// Empty: the mod-kit helper inside the app. Otherwise a program with the same interface
    /// (modkit/gunkata_modkit.py's), for development and tests.
    pub modkit_helper: String,
    /// Obsolete since kit 0.9.0 (the gun case is the default build): kept so older settings files still read. Never acted on.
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
    /// Show the Maintainer page: the library's open submissions, to play and to accept or reject.
    pub maintainer: bool,
    /// Obsolete since 0.3.1: the Maintainer page reads the library repository on GitHub and keeps the files it
    /// fetches in the data folder. Kept so older settings files still read. Never acted on.
    pub review_dir: String,
    /// Empty: search for the GitHub CLI (gh). Otherwise the program to run; set by tests. The Maintainer page runs
    /// it only after the maintainer agreed to, in that session.
    pub gh_path: String,
    /// Empty: the share helper inside the app. Otherwise a program with the interface of tools/share_level.py.
    pub share_helper: String,
    /// Empty: `INDEX_REPOSITORY`. "owner/name" of the GitHub repository submissions are sent to.
    pub index_repository: String,
    /// Empty: `fetcher::RELEASE_BASE`. Where the song helper is downloaded from; set only by tests.
    pub ytdlp_release_base: String,
    /// Look for a new version of the app at start and once a day. Off: only "Check now" looks.
    pub auto_update: bool,
    /// Where the person plays: "quest" (a headset over USB), "steam" (the Steam copy on this PC), or "" (not chosen:
    /// the app uses the one it finds, and asks only when it finds both).
    pub target: String,
    /// The Pistol Whip folder the person chose ("Choose folder…"). Empty: the app finds it through Steam.
    pub steam_game_dir: String,
    /// "Draw see-through materials solid": Gunkata is set up with the kit's `--opaque-see-through`, which builds the
    /// see-through materials of enemy packs (glass, glows) as solid stand-ins. Off by default. Changing it makes the
    /// app treat the game as needing to be set up again (modkit::status, steam::status).
    pub opaque_see_through: bool,
    /// The `id` of the remote config's notes the person has closed: notes with that id are not shown again.
    pub notes_seen: String,
}

/// The GitHub repository of the public level index: submissions are opened there as issues, by the user, in the browser.
pub const INDEX_REPOSITORY: &str = "GunkataMod/gunkata-levels";

impl Settings {
    pub fn repository(&self) -> &str {
        if self.index_repository.trim().is_empty() { INDEX_REPOSITORY } else { self.index_repository.trim() }
    }
}

impl Default for Settings {
    fn default() -> Self {
        Settings { adb_path: String::new(), index_source: String::new(), modkit_helper: String::new(), modkit_gun_entry: false, setup_done: false,
                   max_offset_seconds: 5.0, serial: String::new(), ytdlp_path: String::new(), song_choice: String::new(), maintainer: false,
                   review_dir: String::new(), gh_path: String::new(), share_helper: String::new(), index_repository: String::new(), ytdlp_release_base: String::new(), auto_update: true,
                   target: String::new(), steam_game_dir: String::new(), opaque_see_through: false, notes_seen: String::new() }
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
/// The partial file is always made new: a stale one, or a link planted in its place, is removed first (the link, not
/// what it points at), so the bytes never go anywhere but this folder.
pub fn write_atomic(path: &Path, bytes: &[u8]) -> Result<()> {
    use std::io::Write;
    let partial = path.with_extension("part");
    if std::fs::symlink_metadata(&partial).is_ok() {
        std::fs::remove_file(&partial).map_err(|error| io(&format!("Could not write {}", partial.display()), error))?;
    }
    let written = std::fs::OpenOptions::new().write(true).create_new(true).open(&partial).and_then(|mut file| file.write_all(bytes));
    if let Err(error) = written {
        let _ = std::fs::remove_file(&partial);
        return Err(io(&format!("Could not write {}", partial.display()), error));
    }
    std::fs::rename(&partial, path).map_err(|error| io(&format!("Could not write {}", path.display()), error))
}
