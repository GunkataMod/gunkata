//! Submissions waiting for a playtest: the folders `tools/review.py fetch` writes in a clone of the index repository.
//!
//! `review/<issue>-<slug>/review.json` says what the submission is and what the validator found;
//! `review/<issue>-<slug>/<slug>/` is the packed level. The Maintainer page lists them and sends one
//! to the headset through the ordinary install, under a name that starts with "REVIEW".
use crate::error::{err, io, Result};
use crate::library::{self, LevelEntry};
use serde::Serialize;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Serialize, Default)]
pub struct Problem {
    pub code: String,
    pub message: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct Item {
    /// The review folder, `review/<issue>-<slug>`.
    pub folder: PathBuf,
    /// The packed level inside it.
    pub pack: PathBuf,
    pub issue: u64,
    pub author: String,
    pub url: String,
    pub fetched: String,
    /// The validator passed it when it was fetched.
    pub ok: bool,
    pub problems: Vec<Problem>,
    pub level: LevelEntry,
    /// The sha256 of the submission file, when the folder records it (the app's own fetch and `review.py fetch` do).
    pub sha256: String,
}

fn not_a_review(folder: &Path, why: &str) -> crate::error::AppError {
    err("not_a_review", format!("{} is not a submission fetched by review.py: {why}.", folder.display()),
        "Run \"python3 tools/review.py fetch N\" in the index repository, then look again.")
}

/// One review folder.
pub fn read(folder: &Path) -> Result<Item> {
    let text = std::fs::read_to_string(folder.join("review.json")).map_err(|_| not_a_review(folder, "it has no review.json"))?;
    let record: serde_json::Value = serde_json::from_str(&text).map_err(|_| not_a_review(folder, "review.json is not JSON"))?;
    let slug = record["slug"].as_str().unwrap_or("");
    let slug = crate::device::safe_name(slug).map_err(|_| not_a_review(folder, "it names no level"))?;
    let pack = folder.join(slug);
    let manifest = std::fs::read_to_string(pack.join("manifest.json")).ok().and_then(|text| serde_json::from_str::<serde_json::Value>(&text).ok())
        .ok_or_else(|| not_a_review(folder, "the packed level has no readable manifest"))?;
    let level = library::entry_from_manifest(slug, &manifest)
        .ok_or_else(|| not_a_review(folder, &format!("the level is not in sharing format {} or {}", library::FORMAT, library::FORMAT_PACKS)))?;
    let problems = record["problems"].as_array().map(|list| list.iter().map(|problem| Problem {
        code: problem["code"].as_str().unwrap_or("").to_string(), message: problem["message"].as_str().unwrap_or("").to_string() }).collect()).unwrap_or_default();
    Ok(Item { folder: folder.to_path_buf(), pack, issue: record["issue"].as_u64().unwrap_or(0), author: record["author"].as_str().unwrap_or("").to_string(),
              url: record["url"].as_str().unwrap_or("").to_string(), fetched: record["fetched"].as_str().unwrap_or("").to_string(),
              ok: record["ok"].as_bool() == Some(true), problems, level,
              sha256: record["sha256"].as_str().filter(|sha| sha.len() == 64 && sha.bytes().all(|byte| byte.is_ascii_hexdigit())).unwrap_or("").to_string() })
}

/// Every submission in a `review` folder, lowest issue number first. Folders that are not submissions are left out.
pub fn list(dir: &Path) -> Result<Vec<Item>> {
    if !dir.is_dir() {
        return Err(err("no_review_folder", format!("{} is not a folder.", dir.display()),
                       "On the Settings page, choose the \"review\" folder of your clone of the index repository."));
    }
    let mut items: Vec<Item> = std::fs::read_dir(dir).map_err(|error| io("Could not read the review folder", error))?
        .filter_map(|entry| entry.ok()).map(|entry| entry.path()).filter(|path| path.is_dir())
        .filter_map(|path| read(&path).ok()).collect();
    items.sort_by(|a, b| (a.issue, &a.level.slug).cmp(&(b.issue, &b.level.slug)));
    Ok(items)
}

/// A cover or preview of a submission, by its path under the review folder.
pub fn read_image(dir: &Path, relative: &str) -> Result<Vec<u8>> {
    let relative = library::safe_relative(relative)?;
    let path = dir.join(relative);
    if std::fs::metadata(&path).map(|meta| meta.len() > 8 << 20).unwrap_or(true) {
        return Err(err("bad_input", format!("{} cannot be shown.", path.display()), ""));
    }
    std::fs::read(&path).map_err(|error| io(&format!("Could not read {}", path.display()), error))
}
