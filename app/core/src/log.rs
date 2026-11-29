//! A plain text log in the data folder, for whoever is looking into a problem. Nothing reads it back,
//! nothing is sent anywhere, and failing to write it is never an error.
use std::io::Write;
use std::path::{Path, PathBuf};

const LIMIT: u64 = 256 * 1024;

pub fn file(data: &Path) -> PathBuf {
    data.join("gunkata.log")
}

/// Append one line, with the time (seconds since 1970) in front. The file is started again once it passes 256 KB.
pub fn line(data: &Path, text: &str) {
    let path = file(data);
    if std::fs::metadata(&path).map(|found| found.len() > LIMIT).unwrap_or(false) {
        let _ = std::fs::rename(&path, path.with_extension("log.old"));
    }
    let _ = std::fs::create_dir_all(data);
    if let Ok(mut out) = std::fs::OpenOptions::new().create(true).append(true).open(&path) {
        let _ = writeln!(out, "{} {}", now(), text.replace('\n', " "));
    }
    if cfg!(debug_assertions) {
        eprintln!("[gunkata] {text}");
    }
}

pub fn now() -> u64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|since| since.as_secs()).unwrap_or(0)
}
