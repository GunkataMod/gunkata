//! Installing a level: the player's audio is matched and lined up, the ZIP is built, pushed and verified.
//!
//! The matching is `crate::audio`, a native port of `tools/share_level.py install`: nothing outside
//! the app is run. The rest of the app only sees `check_audio` and `assemble`.
use crate::adb::Adb;
use crate::device;
use crate::audio::share;
use crate::error::{err, io, Result};
use crate::jobs::{done, skipped, Job};
use crate::library::{self, LevelEntry, Source};
use crate::modkit;
use crate::sequences;
use crate::Env;
use serde::{Deserialize, Serialize};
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
    let options = share::Options { max_offset: env.settings.max_offset_seconds, cancel: None, on_progress: &|_| {}, sequences: None };
    share::run(level_folder, audio, None, &options).map(report)
}

/// Build the playable ZIP at `output` from a shared level folder and the player's audio.
pub fn assemble(env: &Env, level_folder: &Path, audio: &Path, output: &Path, cancel: Option<&AtomicBool>,
                on_progress: &dyn Fn(&str), sequences: Option<&sequences::Cache>) -> Result<AudioReport> {
    let options = share::Options { max_offset: env.settings.max_offset_seconds, cancel, on_progress, sequences };
    share::run(level_folder, audio, Some(output), &options).map(report)
}

#[derive(Debug, Clone, Deserialize, Default)]
#[serde(default)]
pub struct Request {
    pub slug: String,
    pub audio: PathBuf,
    /// The headset to install to. Empty: only build the ZIP and save it at `save_to`.
    pub serial: String,
    pub save_to: Option<PathBuf>,
    /// Install even though the game file lacks mod-kit features the level uses.
    pub ignore_requirements: bool,
    /// Replace a level of the same name already on the headset.
    pub replace_existing: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct Installed {
    pub title: String,
    pub audio: AudioReport,
    pub remote: String,
    pub saved: String,
    pub message: String,
}

/// The step that makes a level whole again: its enemy sequences are named, never shipped.
pub const SEQUENCES_STEP: &str = "Read the enemy movements from your own game (once)";
pub const HEADSET_STEPS: [&str; 6] = [
    "Get the level",
    "Check the headset",
    SEQUENCES_STEP,
    "Match your audio and build the level",
    "Stop the game and copy the level to the headset",
    "Verify the copy on the headset",
];
pub const SAVE_STEPS: [&str; 4] = ["Get the level", SEQUENCES_STEP, "Match your audio and build the level", "Save the ZIP"];

pub fn steps(request: &Request) -> &'static [&'static str] {
    if request.serial.is_empty() { &SAVE_STEPS } else { &HEADSET_STEPS }
}

fn get_level(env: &Env, source: &Source, slug: &str) -> Result<(LevelEntry, PathBuf)> {
    let index = library::load_index(source)?;
    let entry = library::find(&index, slug)?.clone();
    let folder = library::prepare_level(source, &entry, &env.data.join("levels"))?;
    Ok((entry, folder))
}

pub fn install(env: &Env, adb: Option<&Adb>, request: &Request, job: &mut Job) -> Result<Installed> {
    let source = library::parse_source(env.settings.library_source())?;
    if !request.audio.is_file() {
        return Err(err("no_audio_file", "Choose your audio file for this song first.", ""));
    }
    let builds = env.data.join("builds");
    std::fs::create_dir_all(&builds).map_err(|error| io("Could not create the build folder", error))?;
    let (entry, folder) = job.step(|_| {
        let found = get_level(env, &source, &request.slug)?;
        let detail = found.0.title.clone();
        done(found, detail)
    })?;
    let built = builds.join(format!("{}.zip", device::safe_name(&entry.slug)?));
    let (_, level_zip) = share::load_manifest(&folder)?;
    let names = sequences::needed(&level_zip)?;
    let read_sequences = |adb: Option<&Adb>, job: &Job| {
        let (cache, detail, already) = sequences::ensure(env, adb, &names, job)?;
        if already { skipped(cache, detail) } else { done(cache, detail) }
    };
    let build = |cache: &sequences::Cache, job: &Job| {
        let report = assemble(env, &folder, &request.audio, &built, Some(job.cancel_flag()), &|text| job.note(text), Some(cache))?;
        let detail = describe(&report);
        done(report, detail)
    };

    let Some(adb) = adb.filter(|_| !request.serial.is_empty()) else {
        let cache = job.step(|job| read_sequences(None, job))?;
        let audio = job.step(|job| build(&cache, job))?;
        let target = request.save_to.clone().ok_or_else(|| err("no_target", "Choose where to save the ZIP.", ""))?;
        job.step(|_| {
            std::fs::copy(&built, &target).map_err(|error| io(&format!("Could not save {}", target.display()), error))?;
            done((), target.display().to_string())
        })?;
        return Ok(Installed { title: entry.title, audio, remote: String::new(), saved: target.to_string_lossy().to_string(),
                              message: "Saved. Copy it to CustomLevels/zip on the headset yourself.".into() });
    };

    let remote_name = device::remote_zip_name(&entry.title);
    let folder_name = remote_name.trim_end_matches(".zip").to_string();
    job.step(|_| {
        let game = device::require_game(adb)?;
        if !entry.requires.is_empty() && !request.ignore_requirements {
            let file = modkit::game_file(adb, &env.data)?;
            let missing = modkit::missing_features(&entry.requires, &file);
            if !missing.is_empty() {
                return Err(err("needs_modkit",
                               format!("This level uses mod-kit features your game does not have: {}. (Game file on the headset: {}.)",
                                       missing.join(", "), file.label),
                               "Open the Mod kit page and choose \"Patch my game\", then install the level again. Nothing was copied."));
            }
        }
        let existing = device::list_levels(adb)?.into_iter()
            .filter(|level| (level.location == "mix" && level.name == folder_name) || (level.location == "zip" && level.name == remote_name))
            .collect::<Vec<_>>();
        if !existing.is_empty() && !request.replace_existing {
            return Err(err("already_installed", format!("\"{}\" is already on the headset.", entry.title),
                           "Choose \"Replace\" to remove the old copy and install this one."));
        }
        for level in &existing {
            device::remove_level(adb, &level.name, &level.location)?;
        }
        done((), format!("Pistol Whip {}{}", game.version, if existing.is_empty() { "" } else { ". The old copy was removed." }))
    })?;
    let cache = job.step(|job| read_sequences(Some(adb), job))?;
    let audio = job.step(|job| build(&cache, job))?;
    let wanted = crate::hashing::sha256_file(&built)?;
    // Push and verify are one call in `device`, shown as two steps so the user sees which one failed.
    let remote = job.step(|_| {
        adb.shell(&format!("mkdir -p {}", crate::adb::quote(&device::zip_dir())), crate::adb::QUICK)?;
        device::stop_game(adb)?;
        let remote = format!("{}/{}", device::zip_dir(), device::safe_name(&remote_name)?);
        adb.push(&built, &remote)?;
        done(remote, "Copied.")
    })?;
    job.step(|_| {
        device::verify_remote(adb, &remote, &wanted).map_err(|error| {
            let _ = adb.shell(&format!("rm -f {}", crate::adb::quote(&remote)), crate::adb::QUICK);
            error
        })?;
        done((), format!("sha256 {wanted} on the headset."))
    })?;
    Ok(Installed { title: entry.title, audio, remote, saved: String::new(),
                   message: "Installed. Start Pistol Whip on the headset (quit it first if it is open): the level is under Remixes > Local.".into() })
}

/// One sentence about what was done to the audio.
pub fn describe(report: &AudioReport) -> String {
    let shift = match report.action.as_str() {
        "trim_start" => format!("your file started {:.0} ms late, so that much was cut from its start", report.offset_seconds * 1000.0),
        "pad_start" => format!("your file started {:.0} ms early, so that much silence was added", -report.offset_seconds * 1000.0),
        _ => "it already lines up with the chart".to_string(),
    };
    let mut text = format!("It is the charted recording (rhythm match {:.2}, tone match {:.2}); {shift}.", report.onset_score, report.band_score);
    for warning in &report.warnings {
        text.push(' ');
        text.push_str(warning);
    }
    text
}
