//! Installing a level: the player's audio is matched and lined up, the ZIP is built, pushed and verified.
//!
//! The matching is `crate::audio`, a native port of `tools/share_level.py install`: nothing outside
//! the app is run. The rest of the app only sees `check_audio` and `assemble`.
use crate::adb::Adb;
use crate::device;
use crate::audio::share;
use crate::error::{err, io, AppError, Result};
use crate::fetcher;
use crate::jobs::{done, skipped, Job};
use crate::library::{self, LevelEntry};
use crate::modkit;
use crate::packs;
use crate::sequences;
use crate::Env;
use serde::{Deserialize, Serialize};
use std::cell::RefCell;
use std::path::{Path, PathBuf};
use std::sync::atomic::AtomicBool;

/// What the comparison found and what was done to the player's audio.
#[derive(Debug, Clone, Serialize, Deserialize, Default)]
#[serde(default)]
pub struct AudioReport {
    pub ok: bool,
    pub code: String,
    pub message: String,
    pub offset_seconds: f64,
    pub onset_score: f64,
    pub band_score: f64,
    pub expected_seconds: f64,
    pub audio_seconds: f64,
    /// "none", "trim_start" or "pad_start".
    pub action: String,
    pub warnings: Vec<String>,
    pub song_length_changed: bool,
    pub sha256: String,
    pub encoder: String,
}

fn report(found: share::Report) -> AudioReport {
    AudioReport { ok: true, code: String::new(), message: String::new(), offset_seconds: found.offset_seconds,
                  onset_score: found.onset_score, band_score: found.band_score, expected_seconds: found.expected_seconds,
                  audio_seconds: found.audio_seconds, action: found.action, warnings: found.warnings,
                  song_length_changed: found.song_length_changed, sha256: found.sha256, encoder: found.encoder }
}

/// Compare the player's audio with a level without writing anything.
pub fn check_audio(env: &Env, level_folder: &Path, audio: &Path) -> Result<AudioReport> {
    let options = share::Options { max_offset: env.settings.max_offset_seconds, cancel: None, on_progress: &|_| {}, sequences: None, title_prefix: "" };
    share::run(level_folder, audio, None, &options).map(report)
}

/// Build the playable ZIP at `output` from a shared level folder and the player's audio.
pub fn assemble(env: &Env, level_folder: &Path, audio: &Path, output: &Path, cancel: Option<&AtomicBool>,
                on_progress: &dyn Fn(&str), sequences: Option<&sequences::Cache>) -> Result<AudioReport> {
    let options = share::Options { max_offset: env.settings.max_offset_seconds, cancel, on_progress, sequences, title_prefix: "" };
    share::run(level_folder, audio, Some(output), &options).map(report)
}

#[derive(Debug, Clone, Deserialize, Default)]
#[serde(default)]
pub struct Request {
    pub slug: String,
    /// A file the user chose for this level. Empty: the app finds the song itself (`song_plan`).
    pub audio: PathBuf,
    /// The headset to install to. Empty: only build the ZIP and save it at `save_to`.
    pub serial: String,
    pub save_to: Option<PathBuf>,
    /// Install even though the game file lacks kit features the level uses. The window never sets it.
    pub ignore_requirements: bool,
    /// Replace a level of the same name already on the headset.
    pub replace_existing: bool,
    /// A submission under review: the folder `review.py fetch` wrote (it holds `<slug>/`). The level is
    /// taken from there instead of the library and installed under a name that starts with `REVIEW_PREFIX`.
    pub review: Option<PathBuf>,
    /// The person agreed to the one question a level with enemies of its own asks (`packs::REBUILD_QUESTION`):
    /// the game file may be built again and copied to the headset as part of this send.
    pub allow_rebuild: bool,
    /// For "Patch my game" (the "patch" job), not for a send: the person chose "Rebuild without it" after the
    /// app said a pack that levels on the headset need cannot be had (`packs::for_patch`).
    pub without_missing_packs: bool,
    /// Where to install: "steam" (the Steam copy of the game on this PC). Empty: the headset `serial` names, or a ZIP.
    pub target: String,
}

/// Where a level goes.
pub enum Dest<'a> {
    /// Only build the ZIP and save it at `Request::save_to`.
    Save,
    Quest(&'a Adb),
    Steam(&'a dyn crate::steam::System, &'a dyn crate::steam::Kit),
}

/// Put before the name of a level that is being playtested and is not in the library.
pub const REVIEW_PREFIX: &str = "REVIEW \u{2013} ";

#[derive(Debug, Clone, Serialize)]
pub struct Installed {
    pub title: String,
    pub audio: AudioReport,
    pub remote: String,
    pub saved: String,
    pub message: String,
    /// Where the song came from: "file", "included", "remembered", "cache" or "fetched".
    pub song_origin: String,
    /// "quest", "steam" or "" (saved as a ZIP).
    pub target: String,
    /// Something to tell the person once, after the message: on Steam, after the first level, the game's mod.io screen.
    pub note: String,
}

/// The step that makes a level whole again: its enemy sequences are named, never shipped.
pub const SEQUENCES_STEP: &str = "Reading the enemy movements from your game (once)";
pub const SONG_STEP: &str = "Getting the song";
pub const MATCH_STEP: &str = "Checking it is the right recording";
pub const BUILD_STEP: &str = "Building the level";
pub const SEND_STEP: &str = "Sending to headset";
pub const VERIFY_STEP: &str = "Verifying";
pub const HEADSET_STEPS: [&str; 8] = [
    "Getting the level",
    "Checking the headset",
    SEQUENCES_STEP,
    SONG_STEP,
    MATCH_STEP,
    BUILD_STEP,
    SEND_STEP,
    VERIFY_STEP,
];
pub const SAVE_STEPS: [&str; 6] = ["Getting the level", SEQUENCES_STEP, SONG_STEP, MATCH_STEP, BUILD_STEP, "Saving the ZIP"];
/// A send the person allowed to rebuild the game file for the level's enemies: one more step, after the headset is checked.
pub const HEADSET_PACK_STEPS: [&str; 9] = [
    "Getting the level",
    "Checking the headset",
    packs::STEP,
    SEQUENCES_STEP,
    SONG_STEP,
    MATCH_STEP,
    BUILD_STEP,
    SEND_STEP,
    VERIFY_STEP,
];

/// A level installed on the Steam copy: the same stages, said for a PC.
pub const STEAM_SEND_STEP: &str = "Adding it to Pistol Whip";
pub const STEAM_STEPS: [&str; 8] = ["Getting the level", "Checking your game", SEQUENCES_STEP, SONG_STEP, MATCH_STEP, BUILD_STEP, STEAM_SEND_STEP, VERIFY_STEP];
pub const STEAM_PACK_STEPS: [&str; 9] = ["Getting the level", "Checking your game", packs::STEP, SEQUENCES_STEP, SONG_STEP, MATCH_STEP, BUILD_STEP, STEAM_SEND_STEP, VERIFY_STEP];

pub fn steps(request: &Request) -> &'static [&'static str] {
    if request.target == "steam" {
        return if request.allow_rebuild { &STEAM_PACK_STEPS } else { &STEAM_STEPS };
    }
    if request.serial.is_empty() { &SAVE_STEPS } else if request.allow_rebuild { &HEADSET_PACK_STEPS } else { &HEADSET_STEPS }
}

fn cache(env: &Env) -> PathBuf {
    env.data.join("library-cache")
}

/// The library entry and local folder of the level a request names: from the library, or from a review folder.
fn get_level(env: &Env, request: &Request) -> Result<(LevelEntry, PathBuf)> {
    if let Some(review) = &request.review {
        let item = crate::review::read(review)?;
        return Ok((item.level, item.pack));
    }
    let source = library::parse_source(env.library_source())?;
    let (index, _) = library::load_index_cached(&source, Some(&cache(env)))?;
    let entry = library::find(&index, &request.slug)?.clone();
    let folder = library::prepare_level(&source, &entry, &env.data.join("levels"))?;
    Ok((entry, folder))
}

// ---------------------------------------------------------------- the song

/// Files the user chose by hand, by level, so a level they have sent once needs no choosing again.
fn chosen_file(data: &Path) -> PathBuf {
    data.join("songs.json")
}

fn chosen(data: &Path) -> std::collections::BTreeMap<String, String> {
    std::fs::read_to_string(chosen_file(data)).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

fn remember(data: &Path, slug: &str, audio: &Path) {
    let mut all = chosen(data);
    all.insert(slug.to_string(), audio.to_string_lossy().to_string());
    let _ = std::fs::create_dir_all(data);
    let _ = crate::settings::write_atomic(&chosen_file(data), serde_json::to_string_pretty(&all).expect("a map of text").as_bytes());
}

fn forget_choice(data: &Path, slug: &str) {
    let mut all = chosen(data);
    if all.remove(slug).is_some() {
        let _ = crate::settings::write_atomic(&chosen_file(data), serde_json::to_string_pretty(&all).expect("a map of text").as_bytes());
    }
}

/// How the song of a level will be had, decided without doing anything. The window asks this before a send,
/// so it can show its one dialog (install the helper, or add the file yourself) only when it is needed.
#[derive(Debug, Clone, Serialize, Default, PartialEq)]
pub struct SongPlan {
    /// "included" (the level hosts audio its submitter cleared), "remembered" (a file chosen before),
    /// "cache" (fetched before), "fetch" (the helper will fetch it from the link) or "ask" (nothing yet).
    pub mode: String,
    /// The link to the charted recording, when the level has one.
    pub source_url: String,
    pub start_offset_hint: Option<f64>,
    /// Other uploads of the same recording, tried in order after `source_url`.
    pub backup_urls: Vec<String>,
    /// The recording the level needs, in words: "Artist - Title, 4:45 long (release)".
    pub recording: String,
    pub helper_found: bool,
    /// The file, for "remembered" and "cache".
    pub file: String,
}

pub fn song_plan(env: &Env, entry: &LevelEntry) -> SongPlan {
    let links = entry.source_links();
    let mut plan = SongPlan { source_url: entry.source_url().unwrap_or("").to_string(),
                              start_offset_hint: entry.source.as_ref().and_then(|source| source.start_offset_hint),
                              backup_urls: links.iter().map(|link| link.url.clone()).filter(|url| entry.source_url() != Some(url.as_str())).collect(),
                              recording: entry.recording_line(), ..Default::default() };
    if entry.audio_included && entry.audio.is_some() {
        plan.mode = "included".into();
        return plan;
    }
    if let Some(file) = chosen(&env.data).get(&entry.slug).filter(|file| Path::new(file).is_file()) {
        plan.mode = "remembered".into();
        plan.file = file.clone();
        return plan;
    }
    if !links.is_empty() {
        if let Some(file) = links.iter().find_map(|link| fetcher::cached(&env.data, &link.url)) {
            plan.mode = "cache".into();
            plan.file = file.to_string_lossy().to_string();
            return plan;
        }
        if env.settings.song_choice != "manual" {
            plan.helper_found = fetcher::status(env).found;
            if plan.helper_found {
                plan.mode = "fetch".into();
                return plan;
            }
        }
    }
    plan.mode = "ask".into();
    plan
}

/// A song had from one of the level's links and already found to be the charted recording.
pub struct Found {
    matched: share::Matched,
    /// The start-offset hint of the link it came from.
    hint: Option<f64>,
    /// Said to the player when it was not the first link that gave it; else empty.
    note: String,
}

/// Which of the level's links a song came from, for the person: "the level's link" or "backup link 2 (https://…)".
fn link_name(index: usize, url: &str) -> String {
    if index == 0 { "the level's link".to_string() } else { format!("backup link {index} ({url})") }
}

/// The song from the level's links: each in order (kept from an earlier fetch, or fetched now), and the first whose
/// audio is the charted recording by its fingerprint. A link that cannot be fetched, or gives another recording, is
/// passed over; when none gives it, the error names every link and what went wrong with each.
fn song_from_links(env: &Env, entry: &LevelEntry, folder: &Path, request: &Request, job: &Job, helper: bool) -> Result<(PathBuf, &'static str, Found)> {
    let links = entry.source_links();
    let primary = entry.source_url().is_some();
    let mut failures: Vec<(usize, String, AppError)> = Vec::new();
    let prefix = if request.review.is_some() { REVIEW_PREFIX } else { "" };
    // A link already fetched (and kept because it matched) is tried first: nothing is fetched again.
    let (mut order, rest): (Vec<usize>, Vec<usize>) = (0..links.len()).partition(|&at| fetcher::cached(&env.data, &links[at].url).is_some());
    order.extend(rest);
    for position in order {
        let link = &links[position];
        let index = if primary { position } else { position + 1 };
        let name = link_name(index, &link.url);
        let (file, origin) = match fetcher::cached(&env.data, &link.url) {
            Some(file) => (file, "cache"),
            None if !helper => {
                failures.push((index, link.url.clone(), err("no_helper", "Not fetched: the song helper is not installed.", "")));
                continue;
            }
            None => {
                job.note(&if index == 0 { "Fetching the song from the level's link".to_string() } else { format!("Fetching the song from {name}") });
                match fetcher::fetch(env, &link.url, Some(job.cancel_flag()), &|text| job.note(text)) {
                    Ok(file) => (file, "fetched"),
                    Err(error) if error.code == "cancelled" || error.code == "helper_elevated" => return Err(error),
                    Err(error) => {
                        let offline = error.code == "no_network";
                        failures.push((index, link.url.clone(), error));
                        if offline {
                            break;    // the other links are no nearer
                        }
                        continue;
                    }
                }
            }
        };
        let max_offset = env.settings.max_offset_seconds + link.start_offset_hint.unwrap_or(0.0).abs();
        let options = share::Options { max_offset, cancel: Some(job.cancel_flag()), on_progress: &|text| job.note(text), sequences: None, title_prefix: prefix };
        match share::compare(folder, &file, &options) {
            Ok(matched) => {
                let note = if index == 0 { String::new() } else if failures.is_empty() {
                    format!("The song came from {name}. It is the same recording; the app checked it by its sound.")
                } else {
                    let tried = failures.iter().map(|(_, url, _)| url.as_str()).collect::<Vec<_>>().join(", ");
                    format!("The song came from {name}: {tried} did not give it here. It is the same recording; the app checked it by its sound.")
                };
                return Ok((file, origin, Found { matched, hint: link.start_offset_hint, note }));
            }
            Err(error) if error.code == "cancelled" => return Err(error),
            Err(error) => {
                // Not the charted recording, or not audio: never kept, never used.
                fetcher::forget(&env.data, &link.url);
                let (code, message) = if error.code == "unreadable_audio" {
                    ("no_audio_format", "It gave a file that is not audio this app can read.")
                } else if error.code == "offset_too_large" {
                    ("fetched_different_recording", "It gave the recording, but with the music starting further in than this app lines up.")
                } else {
                    ("fetched_different_recording", "It gave a different recording from the one this level was charted to.")
                };
                failures.push((index, link.url.clone(), err(code, message, error.message)));
            }
        }
    }
    Err(links_failed(entry, failures))
}

/// The refusal when no link gave the song: every link with what went wrong, that a video can be blocked in one
/// country and play in another, and that the player can get the recording anywhere and choose their own file.
fn links_failed(entry: &LevelEntry, failures: Vec<(usize, String, AppError)>) -> AppError {
    let codes: Vec<&str> = failures.iter().map(|(_, _, error)| error.code.as_str()).collect();
    let code = match codes.as_slice() {
        [] => "need_song",
        [first, rest @ ..] if rest.iter().all(|code| code == first) => first,
        _ if codes.iter().all(|code| *code == "no_helper") => "no_helper",
        _ => "fetch_failed",
    };
    let message = match failures.as_slice() {
        [(_, _, only)] if code != "fetched_different_recording" && code != "no_audio_format" => only.message.clone(),
        [_] if code == "no_audio_format" => "The song was fetched, but it is not audio this app can read.".to_string(),
        [_] => "The song was fetched, but it is a different recording from the one this level was charted to.".to_string(),
        _ => format!("The song could not be had from any of this level's {} links.", failures.len()),
    };
    let mut lines: Vec<String> = Vec::new();
    for (index, url, error) in &failures {
        let which = if *index == 0 { "The level's link".to_string() } else { format!("Backup link {index}") };
        let why = if error.hint.is_empty() || !matches!(error.code.as_str(), "fetched_different_recording" | "no_audio_format") {
            error.message.clone()
        } else {
            format!("{} {}", error.message, error.hint)
        };
        lines.push(format!("{which}, {url}: {why}"));
    }
    if codes.iter().any(|code| !matches!(*code, "no_network" | "no_helper" | "fetched_different_recording")) {
        lines.push("The video may not be available in your country: a link that works in one country can be blocked in another.".into());
    }
    if codes.contains(&"helper_outdated") {
        lines.push("Updating the helper may also help.".into());
    }
    if codes.iter().any(|code| matches!(*code, "link_dead" | "fetched_different_recording" | "no_audio_format")) {
        lines.push("Report the link so it can be fixed.".into());
    }
    lines.push(format!("You can get the song yourself, anywhere you like, and choose the file: this level needs {}. Gunkata recognises the right recording by its sound and lines it up.",
                       entry.recording_line()));
    err(code, message, lines.join(" "))
}

/// The song for a level: (file, where it came from, and when it came from a link, that it was already found to be
/// the charted recording). Fetching, when it comes to that, happens here.
fn get_song(env: &Env, entry: &LevelEntry, folder: &Path, request: &Request, job: &Job) -> Result<(PathBuf, &'static str, Option<Found>)> {
    if !request.audio.as_os_str().is_empty() {
        if !request.audio.is_file() {
            return Err(err("no_audio_file", format!("{} is not there any more.", request.audio.display()), "Choose the song file again."));
        }
        return Ok((request.audio.clone(), "file", None));
    }
    let plan = song_plan(env, entry);
    match plan.mode.as_str() {
        "included" => {
            let name = device::safe_name(entry.audio.as_deref().unwrap_or("").rsplit('/').next().unwrap_or(""))?;
            let file = folder.join(name);
            if !file.is_file() || Some(crate::hashing::sha256_file(&file)?.as_str()) != entry.audio_sha256.as_deref() {
                return Err(err("damaged_level", "The audio that comes with this level is missing or damaged.", "Reload the library and try again."));
            }
            Ok((file, "included", None))
        }
        "remembered" => Ok((PathBuf::from(plan.file), "remembered", None)),
        "cache" | "fetch" => {
            let helper = plan.mode == "fetch" || (env.settings.song_choice != "manual" && fetcher::status(env).found);
            let (file, origin, found) = song_from_links(env, entry, folder, request, job, helper)?;
            Ok((file, origin, Some(found)))
        }
        _ => Err(err("need_song", format!("This level needs its song: {}.", entry.recording_line()),
                     if plan.source_url.is_empty() && plan.backup_urls.is_empty() { "Add your own file of the song." } else { "Install the song helper, or add the file yourself." })),
    }
}

/// A refusal of a song the app found itself, said for what it is: the link, not the player's file, was wrong.
fn found_song_error(env: &Env, entry: &LevelEntry, origin: &str, error: AppError) -> AppError {
    if !["different_recording", "offset_too_large", "unreadable_audio"].contains(&error.code.as_str()) {
        return error;
    }
    match origin {
        "fetched" | "cache" => {
            if let Some(url) = entry.source_url() {
                fetcher::forget(&env.data, url);
            }
            let (code, message) = if error.code == "unreadable_audio" {
                ("no_audio_format", "The song was fetched, but it is not audio this app can read.")
            } else {
                ("fetched_different_recording", "The song was fetched, but it is a different recording from the one this level was charted to.")
            };
            err(code, message, format!("Add the song file yourself, and report the link so it can be fixed. Details: {}", error.message))
        }
        "remembered" => {
            forget_choice(&env.data, &entry.slug);
            err("need_song", "The song file you used for this level before no longer matches it.", format!("Choose the file again. Details: {}", error.message))
        }
        "included" => err("damaged_level", "The audio that comes with this level is not the recording it was charted to.",
                          format!("Report the level; nothing was copied. Details: {}", error.message)),
        _ => error,
    }
}

pub fn install(env: &Env, adb: Option<&Adb>, request: &Request, job: &mut Job) -> Result<Installed> {
    match adb.filter(|_| !request.serial.is_empty()) {
        Some(adb) => install_to(env, Dest::Quest(adb), request, job),
        None => install_to(env, Dest::Save, request, job),
    }
}

pub fn install_to(env: &Env, dest: Dest, request: &Request, job: &mut Job) -> Result<Installed> {
    let builds = env.data.join("builds");
    std::fs::create_dir_all(&builds).map_err(|error| io("Could not create the build folder", error))?;
    let (mut entry, folder) = job.step(|_| {
        let found = get_level(env, request)?;
        let detail = found.0.title.clone();
        done(found, detail)
    })?;
    let prefix = if request.review.is_some() { REVIEW_PREFIX } else { "" };
    let unprefixed = entry.title.clone();
    if !prefix.is_empty() {
        entry.title = format!("{prefix}{unprefixed}");
    }
    let entry = entry;
    let local_slug = format!("{}{}", if prefix.is_empty() { "" } else { "review-" }, device::safe_name(&entry.slug)?);
    let built = builds.join(format!("{local_slug}.zip"));
    let played = !matches!(dest, Dest::Save);
    let song_note = RefCell::new(String::new());
    let result = run(env, dest, request, job, &entry, &folder, &built, &local_slug, &song_note).map(|mut installed| {
        // Which link gave the song, when it was not the first: said once, before anything else the send has to say.
        let note = song_note.into_inner();
        if !note.is_empty() {
            installed.note = if installed.note.is_empty() { note } else { format!("{note} {}", installed.note) };
        }
        installed
    });
    // A submission installed on a headset or game counts as played in this session: its exact file may be accepted.
    if let (Ok(_), true, Some(review)) = (&result, played, &request.review) {
        crate::intake::remember_tested(&env.data, review);
    }
    if result.as_ref().is_err_and(|error| error.code == "cancelled") {
        // A cancelled send leaves no half-made level behind on this computer. (On the headset: `Adb::push_watched`.)
        let _ = std::fs::remove_file(&built);
    }
    result
}

#[allow(clippy::too_many_arguments)]
fn run(env: &Env, dest: Dest, request: &Request, job: &mut Job, entry: &LevelEntry, folder: &Path, built: &Path, local_slug: &str,
       song_note: &RefCell<String>) -> Result<Installed> {
    let prefix = if request.review.is_some() { REVIEW_PREFIX } else { "" };
    let (_, level_zip) = share::load_manifest(folder)?;
    let names = sequences::needed(&level_zip)?;
    let read_sequences = |adb: Option<&Adb>, job: &Job| {
        let (cache, detail, already) = sequences::ensure(env, adb, &names, job)?;
        if already { skipped(cache, detail) } else { done(cache, detail) }
    };
    // A song had from a link was already found to be the charted recording while it was being had (so that another
    // link could be tried when it was not); the check step then reports that finding instead of making it again.
    let found: RefCell<Option<share::Matched>> = RefCell::new(None);
    let link_hint: std::cell::Cell<Option<f64>> = std::cell::Cell::new(None);
    let song = |job: &Job| {
        let (file, origin, from_link) = get_song(env, entry, folder, request, job)?;
        let mut detail = match origin {
            "file" => "Your file.",
            "included" => "It comes with the level.",
            "remembered" => "The file you chose for this level before.",
            "cache" => "Fetched before; kept on this computer.",
            _ => "Fetched from the level's link.",
        }.to_string();
        if let Some(from_link) = from_link {
            if !from_link.note.is_empty() {
                detail = from_link.note.clone();
                *song_note.borrow_mut() = from_link.note;
            }
            link_hint.set(from_link.hint);
            *found.borrow_mut() = Some(from_link.matched);
        }
        if origin == "cache" || origin == "remembered" || origin == "included" { skipped((file, origin), detail) } else { done((file, origin), detail) }
    };
    // A song fetched from a link may start later than the charted audio by what the submitter said of that link.
    let max_offset = |origin: &str| env.settings.max_offset_seconds
        + link_hint.get().filter(|_| origin == "fetched" || origin == "cache").unwrap_or(0.0).abs();
    let compare = |cache: &sequences::Cache, audio: &Path, origin: &str, job: &Job| {
        if let Some(matched) = found.borrow_mut().take() {
            let detail = describe(&report(matched.report.clone()));
            return done(matched, detail);
        }
        let options = share::Options { max_offset: max_offset(origin), cancel: Some(job.cancel_flag()),
                                       on_progress: &|text| job.note(text), sequences: Some(cache), title_prefix: prefix };
        let matched = share::compare(folder, audio, &options).map_err(|error| found_song_error(env, entry, origin, error))?;
        let detail = describe(&report(matched.report.clone()));
        done(matched, detail)
    };
    let build = |matched: share::Matched, cache: &sequences::Cache, audio: &Path, origin: &str, job: &Job| {
        let options = share::Options { max_offset: max_offset(origin), cancel: Some(job.cancel_flag()),
                                       on_progress: &|text| job.note(text), sequences: Some(cache), title_prefix: prefix };
        let report = share::build(matched, built, &options).map(report)?;
        if origin == "file" {
            remember(&env.data, &entry.slug, audio);
        }
        let detail = format!("{}.", size_text(report_bytes(built)));
        done(report, detail)
    };
    if let Dest::Steam(system, kit) = dest {
        return run_steam(env, system, kit, request, job, entry, built, local_slug, &names, &song, &compare, &build);
    }
    let Dest::Quest(adb) = dest else {
        let cache = job.step(|job| read_sequences(None, job))?;
        let (file, origin) = job.step(|job| song(job))?;
        let matched = job.step(|job| compare(&cache, &file, origin, job))?;
        let audio = job.step(|job| build(matched, &cache, &file, origin, job))?;
        let target = request.save_to.clone().ok_or_else(|| err("no_target", "Choose where to save the ZIP.", "Press \"Save as ZIP…\" again and pick a place."))?;
        job.step(|_| {
            std::fs::copy(built, &target).map_err(|error| io(&format!("Could not save {}", target.display()), error))?;
            done((), target.display().to_string())
        })?;
        return Ok(Installed { title: entry.title.clone(), audio, remote: String::new(), saved: target.to_string_lossy().to_string(),
                              message: "Saved. Copy it to CustomLevels/zip on the headset yourself.".into(), song_origin: origin.into(), target: String::new(), note: String::new() });
    };

    let remote_name = device::remote_zip_name(local_slug);
    // A copy sent by an earlier version of the app is called by the level's title: it is the same level.
    let former = device::former_zip_name(&entry.title);
    // The headset's storage does not tell upper from lower case: "Gunkata-Genesis-Hotel-After-Hours" (a name given
    // while the level was made) is the very file or folder "Gunkata-genesis-hotel-after-hours" would be written to.
    let same = |name: &str, location: &str| {
        let folder_of = |zip: &str| zip.trim_end_matches(".zip").to_string();
        [&remote_name, &former].iter().any(|zip| (location == "zip" && name.eq_ignore_ascii_case(zip)) || (location == "mix" && name.eq_ignore_ascii_case(&folder_of(zip))))
    };
    // The enemy packs the level brings (the kit's own are part of every Gunkata game file).
    let mine = packs::needed(&entry.packs);
    let own_key = packs::level_key(&remote_name);
    let plan = job.step(|_| {
        let game = device::require_game(adb)?;
        // A Quest, the store's copy of the game in the supported version, and a game file the app knows.
        // (A copy of the game file that was cut off leaves none on the headset. A level that brings enemies puts it back
        // as part of its send, so for that case the game file is not asked for here, as it is not when patching.)
        let no_file = !mine.is_empty() && modkit::paths(&env.data).backup.is_file() && !adb.exists(device::OBB_PATH)?;
        crate::ownership::require(env, adb, if no_file { crate::ownership::Purpose::Patch } else { crate::ownership::Purpose::Install })?;
        if !mine.is_empty() && !env.remote.packs_enabled() {
            return Err(packs::switched_off());
        }
        let mut plan = None;
        if !request.ignore_requirements && (!entry.requires.is_empty() || !mine.is_empty()) {
            let file = modkit::game_file_hinted(env, adb)?;
            // A copy of the game file that was cut off leaves none on the headset; with packs to add, this send puts it back.
            let cut_off = file.kind == "missing" && !mine.is_empty() && modkit::paths(&env.data).backup.is_file();
            let missing = modkit::missing_features(&packs::beyond(&entry.requires, &mine), &file);
            if (!missing.is_empty() || (!mine.is_empty() && file.kind != "patched")) && !cut_off {
                return Err(modkit::not_ready(&file, &missing));
            }
            if !mine.is_empty() {
                let records = packs::reconcile(adb, &env.data)?;
                packs::clash(&mine, &entry.title, &records, &own_key)?;
                if cut_off || !mine.iter().all(|pack| file.has_pack(&pack.sha256)) {
                    if !request.allow_rebuild {
                        return Err(packs::needs_rebuild(&mine));
                    }
                    plan = Some((records, file));
                }
            }
        }
        let existing = device::list_levels(adb)?.into_iter().filter(|level| same(&level.name, &level.location)).collect::<Vec<_>>();
        // A level under review is replaced without asking: sending it again is how a fixed version is tried.
        if !existing.is_empty() && !request.replace_existing && request.review.is_none() {
            return Err(err("already_installed", format!("\"{}\" is already on the headset.", entry.title),
                           "Choose \"Replace\" to remove the old copy and install this one."));
        }
        for level in &existing {
            device::remove_level(adb, &level.name, &level.location)?;
        }
        done(plan, format!("Pistol Whip {}{}", game.version, if existing.is_empty() { "" } else { ". The old copy was removed." }))
    })?;
    if request.allow_rebuild {
        job.step(|job| {
            let Some((records, file)) = &plan else { return skipped((), "Your game already has them.") };
            // Fetched into the pack store, every file checked against its hash, then read whole by the helper.
            let source = match &request.review {
                Some(review) => library::Source::Folder(review.clone()),
                None => library::parse_source(env.library_source())?,
            };
            for pack in &mine {
                job.note(&format!("Getting {}", pack.label()));
                packs::fetch(env, &source, pack)?;
            }
            let extra = packs::wanted(env, records, &mine, &own_key, &file.packs, true)?;
            modkit::rebuild(env, adb, job, &extra, "Send to headset")?;
            done((), format!("Added: {}.", mine.iter().map(packs::PackRef::label).collect::<Vec<_>>().join(", ")))
        })?;
    }
    let cache = job.step(|job| read_sequences(Some(adb), job))?;
    let (file, origin) = job.step(|job| song(job))?;
    let matched = job.step(|job| compare(&cache, &file, origin, job))?;
    let audio = job.step(|job| build(matched, &cache, &file, origin, job))?;
    let wanted = crate::hashing::sha256_file(built)?;
    // Push and verify are one call in `device`, shown as two steps so the user sees which one failed.
    let remote = job.step(|job| {
        adb.shell(&format!("mkdir -p {}", crate::adb::quote(&device::zip_dir())), crate::adb::QUICK)?;
        device::stop_game(adb)?;
        let remote = format!("{}/{}", device::zip_dir(), device::safe_name(&remote_name)?);
        // A level is a few megabytes: a cancel stops the copy, and what had arrived is removed from the headset.
        let watch = crate::adb::Watch { cancel: Some(job.cancel_flag()), on_bytes: Some(&|have, total| job.portion(&format!("{} of {}", size_text(have), size_text(total)), have, total)) };
        adb.push_watched(built, &remote, &watch)?;
        done(remote, format!("Copied as {remote_name}."))
    })?;
    job.step(|_| {
        device::verify_remote(adb, &remote, &wanted).map_err(|error| {
            let _ = adb.shell(&format!("rm -f {}", crate::adb::quote(&remote)), crate::adb::QUICK);
            error
        })?;
        done((), format!("sha256 {wanted} on the headset."))
    })?;
    // What this level needs of the game file is remembered for this headset, so later builds keep it.
    packs::remember(adb, &env.data, &remote_name, packs::LevelRecord { slug: entry.slug.clone(), title: entry.title.clone(), packs: mine.clone(), needs_pack: false })?;
    // Which version of the library's level this is: the Library offers "Update" when the library has a newer one.
    if request.review.is_none() {
        let _ = crate::versions::remember(&env.data, adb.serial.as_deref().unwrap_or(""), &remote_name, &entry.slug, entry.version.as_deref());
    }
    let message = if request.review.is_some() {
        format!("Sent for review. Start Pistol Whip on the headset: it is under Remixes > Local as \"{}\".", entry.title)
    } else {
        "Installed. Start Pistol Whip on the headset (quit it first if it is open): the level is under Remixes > Local.".to_string()
    };
    Ok(Installed { title: entry.title.clone(), audio, remote, saved: String::new(), message, song_origin: origin.into(), target: "quest".into(), note: String::new() })
}

type SongStep<'a> = dyn Fn(&Job) -> Result<crate::jobs::StepResult<(PathBuf, &'static str)>> + 'a;
type CompareStep<'a> = dyn Fn(&sequences::Cache, &Path, &str, &Job) -> Result<crate::jobs::StepResult<share::Matched>> + 'a;
type BuildStep<'a> = dyn Fn(share::Matched, &sequences::Cache, &Path, &str, &Job) -> Result<crate::jobs::StepResult<AudioReport>> + 'a;

/// A level installed on the Steam copy of the game: checked against Gunkata on the game, built as for a headset,
/// copied into the game's levels folder and checked there. Pistol Whip is never closed by the app: it imports the
/// level the next time it starts.
#[allow(clippy::too_many_arguments)]
fn run_steam(env: &Env, system: &dyn crate::steam::System, kit: &dyn crate::steam::Kit, request: &Request, job: &mut Job, entry: &LevelEntry, built: &Path,
             local_slug: &str, names: &[String], song: &SongStep, compare: &CompareStep, build: &BuildStep) -> Result<Installed> {
    use crate::steam;
    let remote_name = device::remote_zip_name(local_slug);
    let former = device::former_zip_name(&entry.title);
    let same = |name: &str, location: &str| {
        let folder_of = |zip: &str| zip.trim_end_matches(".zip").to_string();
        [&remote_name, &former].iter().any(|zip| (location == "zip" && name.eq_ignore_ascii_case(zip)) || (location == "mix" && name.eq_ignore_ascii_case(&folder_of(zip))))
    };
    let mine = packs::needed(&entry.packs);
    let own_key = packs::level_key(&remote_name);
    let plan = job.step(|_| {
        let status = steam::status(env, system, kit)?;
        if !status.found {
            return Err(err("steam_not_found", status.message.clone(), status.hint.clone()));
        }
        if ["not_eligible", "steam_busy", "wrong_version", "unknown", "files_missing"].contains(&status.state.as_str()) {
            return Err(err(&status.state, status.message.clone(), status.hint.clone()));
        }
        if !mine.is_empty() && !env.remote.packs_enabled() {
            return Err(packs::switched_off());
        }
        let file = status.game_file();
        let mut plan = None;
        if !request.ignore_requirements && (!entry.requires.is_empty() || !mine.is_empty()) {
            let missing = modkit::missing_features(&packs::beyond(&entry.requires, &mine), &file);
            if file.kind != "patched" || !missing.is_empty() {
                return Err(steam::not_ready(&status, &missing));
            }
            if !mine.is_empty() {
                let present: Vec<String> = steam::list_levels(system)?.iter().map(|level| packs::level_key(&level.name)).collect();
                let records = packs::reconcile_at(&env.data, steam::RECORD_KEY, &present)?;
                packs::clash(&mine, &entry.title, &records, &own_key)?;
                if !mine.iter().all(|pack| file.has_pack(&pack.sha256)) {
                    if !request.allow_rebuild {
                        return Err(steam::needs_rebuild(&mine));
                    }
                    plan = Some((records, file));
                }
            }
        }
        let existing: Vec<device::InstalledLevel> = steam::list_levels(system)?.into_iter().filter(|level| same(&level.name, &level.location)).collect();
        if !existing.is_empty() && !request.replace_existing && request.review.is_none() {
            return Err(err("already_installed", format!("\"{}\" is already in your game.", entry.title), "Choose \"Replace\" to remove the old copy and install this one."));
        }
        for level in &existing {
            steam::remove_level(system, &level.name, &level.location)?;
        }
        done(plan, format!("Pistol Whip {} on Steam{}", steam::GAME_VERSION, if existing.is_empty() { "." } else { ". The old copy was removed." }))
    })?;
    if request.allow_rebuild {
        job.step(|job| {
            let Some((records, file)) = &plan else { return skipped((), "Your game already has them.") };
            if system.game_running() {
                return Err(err("game_running", "Pistol Whip is running.", "Close Pistol Whip, then press \"Close Pistol Whip and try again\". Gunkata never closes the game itself. Nothing was changed."));
            }
            let source = match &request.review {
                Some(review) => library::Source::Folder(review.clone()),
                None => library::parse_source(env.library_source())?,
            };
            for pack in &mine {
                job.note(&format!("Getting {}", pack.label()));
                packs::fetch(env, &source, pack)?;
            }
            let extra = packs::wanted(env, records, &mine, &own_key, &file.packs, true)?;
            let install = steam::locate(env, system)?.ok_or_else(|| err("steam_not_found", "Pistol Whip was not found in your Steam libraries.", ""))?;
            steam::apply(env, kit, &install, job, &extra)?;
            done((), format!("Added: {}.", mine.iter().map(packs::PackRef::label).collect::<Vec<_>>().join(", ")))
        })?;
    }
    let cache = job.step(|job| {
        let (cache, detail, already) = steam::ensure_sequences(env, system, kit, names, job)?;
        if already { skipped(cache, detail) } else { done(cache, detail) }
    })?;
    let (file, origin) = job.step(|job| song(job))?;
    let matched = job.step(|job| compare(&cache, &file, origin, job))?;
    let audio = job.step(|job| build(matched, &cache, &file, origin, job))?;
    let wanted = crate::hashing::sha256_file(built)?;
    let remote = job.step(|job| {
        let copied = steam::copy_level(system, built, &remote_name, &wanted, job)?;
        done(copied, format!("Copied as {remote_name}."))
    })?;
    job.step(|_| {
        if crate::hashing::sha256_file(&remote)? != wanted {
            let _ = std::fs::remove_file(&remote);
            return Err(err("hash_mismatch", "The copy in the game's levels folder is damaged.", "Install the level again."));
        }
        done((), format!("sha256 {wanted} in the levels folder."))
    })?;
    packs::remember_at(&env.data, steam::RECORD_KEY, &remote_name, packs::LevelRecord { slug: entry.slug.clone(), title: entry.title.clone(), packs: mine.clone(), needs_pack: false })?;
    if request.review.is_none() {
        let _ = crate::versions::remember(&env.data, steam::RECORD_KEY, &remote_name, &entry.slug, entry.version.as_deref());
    }
    let mut record = steam::load_record(&env.data);
    let first = !record.first_level_sent;
    if first {
        record.first_level_sent = true;
        let _ = steam::save_record(&env.data, &record);
    }
    let running = system.game_running();
    let message = format!("Installed. {} The level is under Remixes > Local.",
                          if running { "Pistol Whip is running: quit it and start it again from Steam, so it finds the new level." } else { "Start Pistol Whip from Steam." });
    Ok(Installed { title: entry.title.clone(), audio, remote: remote.to_string_lossy().to_string(), saved: String::new(), message, song_origin: origin.into(),
                   target: "steam".into(), note: if first { steam::MODIO_NOTE.into() } else { String::new() } })
}

fn report_bytes(file: &Path) -> u64 {
    std::fs::metadata(file).map(|meta| meta.len()).unwrap_or(0)
}

/// A size as a person reads it.
pub fn size_text(bytes: u64) -> String {
    if bytes >= 1 << 30 {
        format!("{:.2} GB", bytes as f64 / (1u64 << 30) as f64)
    } else if bytes >= 1 << 20 {
        format!("{:.1} MB", bytes as f64 / (1u64 << 20) as f64)
    } else {
        format!("{} KB", bytes.div_ceil(1024).max(1))
    }
}

/// One sentence about what was done to the audio.
pub fn describe(report: &AudioReport) -> String {
    let shift = match report.action.as_str() {
        "trim_start" => format!("your file started {:.0} ms late, so that much was cut from its start", report.offset_seconds * 1000.0),
        "pad_start" => format!("your file started {:.0} ms early, so that much silence was added", -report.offset_seconds * 1000.0),
        _ => "it already lines up with the chart".to_string(),
    };
    let mut text = format!("It is the right recording: it sounds like the one the level was charted to (rhythm match {:.2}, tone match {:.2}); {shift}.",
                           report.onset_score, report.band_score);
    for warning in &report.warnings {
        text.push(' ');
        text.push_str(warning);
    }
    text
}
