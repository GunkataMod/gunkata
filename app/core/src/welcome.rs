//! The welcome note: shown once per installation, ever.
//!
//! "Seen" is a file in the app's data folder, which no update replaces, and it does not name a version:
//! a new version never shows the note again. An installation that already has data but no such file
//! (it was installed before the note existed, or the file was lost) counts as having seen it.
use std::path::{Path, PathBuf};

pub fn flag(data: &Path) -> PathBuf {
    data.join("welcome-seen")
}

/// True only on the very first launch: no flag, and nothing else in the data folder either.
pub fn should_show(data: &Path) -> bool {
    if flag(data).exists() {
        return false;
    }
    let has_other_data = std::fs::read_dir(data).map(|entries| entries.filter_map(|entry| entry.ok())
        .any(|entry| !entry.file_name().to_string_lossy().starts_with('.'))).unwrap_or(false);
    !has_other_data
}

/// Record that the note has been shown. Failing to write is not an error worth stopping for.
pub fn mark_seen(data: &Path) {
    let _ = std::fs::create_dir_all(data);
    let _ = std::fs::write(flag(data), b"The welcome note has been shown on this computer.\n");
}

/// Decide once, at start, before anything else writes to the data folder; and record it at once,
/// so the note is never shown a second time even if the app is closed while it is up.
pub fn first_launch(data: &Path) -> bool {
    let show = should_show(data);
    if !flag(data).exists() {
        mark_seen(data);
    }
    show
}
