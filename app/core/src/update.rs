//! Automatic updates: everything except the download and the install themselves, which are the Tauri
//! updater plugin's (see `src-tauri/src/updates.rs`). Here: when to look, what to remember, version order.
//!
//! The app looks at start and every 24 hours while it runs, when the setting allows. A failure is quiet: it
//! is written to the log and shown on the Settings page, nowhere else. An update is installed only while
//! no transfer to the headset and no game-file patch is running (`crate::jobs::Gate`).
use crate::settings::write_atomic;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use std::time::Duration;

pub const PERIOD: Duration = Duration::from_secs(24 * 3600);

/// "1.2.3" (a leading "v" and a "-suffix" are allowed and ignored) as three numbers.
pub fn parse_version(text: &str) -> Option<(u64, u64, u64)> {
    let text = text.trim().trim_start_matches('v');
    let core = text.split(['-', '+']).next().unwrap_or("");
    let mut parts = core.split('.').map(|part| part.parse::<u64>().ok());
    let found = (parts.next()??, parts.next().unwrap_or(Some(0))?, parts.next().unwrap_or(Some(0))?);
    parts.next().is_none().then_some(found)
}

/// `candidate` is a later version than `current`. Text that is not a version is never newer.
pub fn is_newer(current: &str, candidate: &str) -> bool {
    match (parse_version(current), parse_version(candidate)) {
        (Some(current), Some(candidate)) => candidate > current,
        _ => false,
    }
}

/// "0.2" for 0.2.0, "0.2.1" for 0.2.1: how a version is named in the banner.
pub fn short_version(version: &str) -> String {
    match parse_version(version) {
        Some((major, minor, 0)) => format!("{major}.{minor}"),
        Some((major, minor, patch)) => format!("{major}.{minor}.{patch}"),
        None => version.to_string(),
    }
}

/// What the last look found, kept between runs for the Settings page.
#[derive(Debug, Clone, Serialize, Deserialize, Default, PartialEq)]
#[serde(default)]
pub struct Status {
    /// Seconds since 1970 of the last look that got an answer or failed. 0: never.
    pub last_check: u64,
    /// Why the last look or install failed. Empty: it did not.
    pub last_error: String,
    /// The newer version the last look found. Empty: none.
    pub available: String,
}

pub fn status_file(data: &Path) -> PathBuf {
    data.join("update-status.json")
}

pub fn load_status(data: &Path) -> Status {
    std::fs::read_to_string(status_file(data)).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

/// Record the outcome of a look: `Ok(Some(version))`, `Ok(None)` (up to date) or the reason it failed.
pub fn record(data: &Path, outcome: std::result::Result<Option<&str>, &str>) -> Status {
    let status = match outcome {
        Ok(found) => Status { last_check: crate::log::now(), last_error: String::new(), available: found.unwrap_or("").to_string() },
        Err(reason) => Status { last_check: crate::log::now(), last_error: reason.to_string(), available: load_status(data).available },
    };
    match outcome {
        Ok(Some(version)) => crate::log::line(data, &format!("update: version {version} is available")),
        Ok(None) => crate::log::line(data, "update: up to date"),
        Err(reason) => crate::log::line(data, &format!("update: failed: {reason}")),
    }
    let _ = std::fs::create_dir_all(data);
    let _ = write_atomic(&status_file(data), serde_json::to_string_pretty(&status).expect("serialise").as_bytes());
    status
}

/// Whether the background loop should look now: automatic checks are on and the last look is a period old.
pub fn due(automatic: bool, last_check: u64, now: u64) -> bool {
    automatic && now.saturating_sub(last_check) >= PERIOD.as_secs()
}
