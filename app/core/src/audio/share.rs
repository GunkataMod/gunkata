//! `share_level.py check` and `install`, natively: is this the charted recording, and the ZIP with it lined up.
use super::decode::{decode_file, Decoded};
use super::fingerprint::{self, round_to, MIN_BAND_SCORE, MIN_ONSET_SCORE, SR};
use super::levelzip::{self, Entry};
use super::resample::resample;
use super::vorbis;
use crate::error::{err, io, AppError, Result};
use crate::hashing::{sha256_bytes, sha256_file};
use crate::settings::write_atomic;
use serde_json::Value;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};

pub const FORMAT: u64 = crate::library::FORMAT;
pub const MANIFEST: &str = "manifest.json";
pub const DEFAULT_MAX_OFFSET: f64 = 5.0;
/// Offsets smaller than this are left alone.
pub const ALIGNED_SECONDS: f64 = 0.002;
/// A length difference beyond this is refused before fingerprinting.
pub const GROSS_LENGTH_SECONDS: f64 = 45.0;
pub const TAIL_WARNING_SECONDS: f64 = 2.0;
pub const SONG_LENGTH_TOLERANCE: f64 = 0.0005;

/// What was found and done. The fields `share_level.py --json` reports under the same names.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Report {
    pub title: String,
    pub expected_seconds: f64,
    pub audio_seconds: f64,
    pub offset_seconds: f64,
    pub onset_score: f64,
    pub band_score: f64,
    pub first_onset_seconds: f64,
    /// "none", "trim_start" or "pad_start".
    pub action: String,
    pub warnings: Vec<String>,
    pub tail_seconds: f64,
    pub encoder: String,
    pub song_length_changed: bool,
    /// (was, now) when `songLength` in level.pw had to be corrected.
    pub song_length: Option<(f64, f64)>,
    pub sha256: String,
    pub bytes: u64,
    pub requires: Vec<String>,
}

pub struct Options<'a> {
    pub max_offset: f64,
    pub cancel: Option<&'a AtomicBool>,
    pub on_progress: &'a dyn Fn(&str),
    /// The player's own sequence definitions, put back where the level lists names. Needed to write a level that lists any.
    pub sequences: Option<&'a crate::sequences::Cache>,
    /// Put before the level's name in the game's list, so a level under review cannot be mistaken for a library one.
    pub title_prefix: &'a str,
}

fn hint(code: &str) -> &'static str {
    match code {
        "different_recording" => "Pick the release of the song the level names. The level and the headset were not touched.",
        "offset_too_large" => "If your copy only has a longer or shorter lead-in, raise \"Largest start difference\" on the Settings page and try again.",
        "damaged_level" | "incomplete_share" | "not_a_share" => "Reload the library and try again.",
        "unsupported_fingerprint" => "Update the app.",
        _ => "",
    }
}

fn refuse(code: &str, message: String) -> AppError {
    err(code, message, hint(code))
}

fn bad_manifest(what: &str) -> AppError {
    err("bad_input", format!("The level's manifest is damaged: {what}."), "Reload the library and try again.")
}

/// The manifest of a packed level and the path of its ZIP, checked against the manifest's hash.
pub fn load_manifest(folder: &Path) -> Result<(Value, PathBuf)> {
    let path = folder.join(MANIFEST);
    if !path.is_file() {
        return Err(refuse("not_a_share", format!("{} has no {MANIFEST}: choose a folder written by \"pack\".", folder.display())));
    }
    let text = std::fs::read_to_string(&path).map_err(|error| io(&format!("Could not read {}", path.display()), error))?;
    let manifest: Value = serde_json::from_str(text.trim_start_matches('\u{feff}')).map_err(|_| bad_manifest("it is not JSON"))?;
    if !crate::library::format_ok(manifest["format"].as_u64()) {
        let older = manifest["format"].as_u64().is_some_and(|format| format < FORMAT);
        let advice = if older { "It was packed with an older tool: ask whoever shared it to pack it again." } else { "Update the app." };
        return Err(refuse("unsupported_format", format!("This level uses sharing format {}; this app reads formats {FORMAT} and {}. {advice}", manifest["format"], crate::library::FORMAT_PACKS)));
    }
    let name = manifest["files"]["level"].as_str().ok_or_else(|| bad_manifest("it names no level file"))?;
    let level = folder.join(name);
    let plain = !name.is_empty() && !name.contains(['/', '\\']) && name != "." && name != "..";
    if !plain || !level.is_file() {
        return Err(refuse("incomplete_share", format!("{} is missing {name}.", folder.display())));
    }
    if Some(sha256_file(&level)?.as_str()) != manifest["files"]["level_sha256"].as_str() {
        return Err(refuse("damaged_level", format!("{name} does not match the hash in its manifest. Download the level again.")));
    }
    Ok((manifest, level))
}

/// Minutes and seconds, as `3:55.0`.
pub fn clock(seconds: f64) -> String {
    format!("{}:{:04.1}", (seconds / 60.0).floor() as i64, seconds.rem_euclid(60.0))
}

/// Python's `%g` for the numbers a person types: no trailing zeros.
fn plain_number(value: f64) -> String {
    if value.fract() == 0.0 && value.abs() < 1e15 { format!("{value:.0}") } else { format!("{value}") }
}

/// A number as level.pw writes it: at most seven decimals, no trailing zeros.
pub fn number(value: f64) -> String {
    let text = format!("{value:.7}");
    let text = text.trim_end_matches('0').trim_end_matches('.');
    if text.is_empty() { "0".into() } else { text.into() }
}

fn cancelled(flag: Option<&AtomicBool>) -> Result<()> {
    if flag.is_some_and(|flag| flag.load(Ordering::SeqCst)) {
        return Err(err("cancelled", "Cancelled.", ""));
    }
    Ok(())
}

/// Replace the value of the first `"songLength"` in level.pw, as text, so nothing else is reformatted.
fn set_song_length(text: &str, value: &str) -> Option<String> {
    const KEY: &str = "\"songLength\"";
    let mut from = 0;
    while let Some(found) = text[from..].find(KEY) {
        let bytes = text.as_bytes();
        let mut at = from + found + KEY.len();
        from = at;
        while at < bytes.len() && bytes[at].is_ascii_whitespace() {
            at += 1;
        }
        if at >= bytes.len() || bytes[at] != b':' {
            continue;
        }
        at += 1;
        while at < bytes.len() && bytes[at].is_ascii_whitespace() {
            at += 1;
        }
        if at < bytes.len() && bytes[at] == b'"' {
            at += 1;
        }
        let end = at + bytes[at..].iter().take_while(|byte| byte.is_ascii_digit() || b".eE+-".contains(byte)).count();
        if end > at {
            return Some(format!("{}{value}{}", &text[..at], &text[end..]));
        }
    }
    None
}

/// Put `prefix` before the value of each of `keys` in level.pw, as text, so nothing else is reformatted.
/// Returns None when a key is missing or its value is not plain text.
fn prefix_titles(text: &str, keys: &[&str], prefix: &str) -> Option<String> {
    let escaped = serde_json::to_string(prefix).ok()?;
    let escaped = &escaped[1..escaped.len() - 1];
    let mut out = text.to_string();
    for key in keys {
        let quoted = format!("\"{key}\"");
        let found = out.find(&quoted)?;
        let rest = &out[found + quoted.len()..];
        let colon = rest.find(':').filter(|at| rest[..*at].trim().is_empty())?;
        let after = &rest[colon + 1..];
        let quote = after.find('"').filter(|at| after[..*at].trim().is_empty())?;
        let at = found + quoted.len() + colon + 1 + quote + 1;
        if !out[at..].starts_with(escaped) {
            out.insert_str(at, escaped);
        }
    }
    serde_json::from_str::<Value>(&out).ok().map(|_| out)
}

fn as_number(value: &Value) -> f64 {
    value.as_f64().or_else(|| value.as_str().and_then(|text| text.trim().parse().ok())).unwrap_or(0.0)
}

/// Compare the player's audio with a packed level; with `output`, also write the playable ZIP there.
pub fn run(folder: &Path, audio: &Path, output: Option<&Path>, options: &Options) -> Result<Report> {
    let matched = compare(folder, audio, options)?;
    match output {
        Some(output) => build(matched, output, options),
        None => Ok(matched.report),
    }
}

/// A file that was compared with a level and is the charted recording: what `build` needs to make the ZIP.
pub struct Matched {
    manifest: Value,
    level_zip: PathBuf,
    decoded: Decoded,
    offset: f64,
    wanted: f64,
    pub report: Report,
}

/// Decide whether `audio` is the recording the level was charted to, and by how much it must be shifted. Writes nothing.
pub fn compare(folder: &Path, audio: &Path, options: &Options) -> Result<Matched> {
    let say = options.on_progress;
    let (manifest, level_zip) = load_manifest(folder)?;
    if !audio.is_file() {
        return Err(refuse("no_audio_file", format!("{} does not exist.", audio.display())));
    }
    let wanted = manifest["duration_seconds"].as_f64().ok_or_else(|| bad_manifest("it has no duration"))?;
    let song = &manifest["song"];
    let title = manifest["title"].as_str().unwrap_or("").to_string();
    let parts: Vec<&str> = [song["artist"].as_str(), song["title"].as_str()].into_iter().flatten().filter(|part| !part.is_empty()).collect();
    let mut name = if parts.is_empty() { title.clone() } else { parts.join(" - ") };
    if let Some(release) = manifest["release"].as_str().map(str::trim).filter(|release| !release.is_empty()) {
        name = format!("{name} ({release})");
    }

    say("Decoding your audio");
    let decoded = decode_file(audio)?;
    cancelled(options.cancel)?;
    let mono = resample(&decoded.mono(), 1, decoded.rate, SR);
    let have = mono.len() as f64 / SR as f64;
    let mut report = Report { title, expected_seconds: wanted, audio_seconds: round_to(have, 3), ..Default::default() };
    if (have - wanted).abs() > GROSS_LENGTH_SECONDS {
        return Err(refuse("different_recording", format!(
            "Yours is {}, the level needs {} ({name}): this looks like a different version of the song. Nothing was written.",
            crate::library::minutes(have), crate::library::minutes(wanted))));
    }
    cancelled(options.cancel)?;
    say("Comparing it with the charted recording");
    let result = fingerprint::compare(&manifest["audio"]["fingerprint"], &mono)?;
    drop(mono);
    report.offset_seconds = result.offset_seconds;
    report.onset_score = result.onset_score;
    report.band_score = result.band_score;
    report.first_onset_seconds = result.first_onset_seconds;
    if !result.matches {
        let scores = format!("Rhythm match {:.2} (needs {MIN_ONSET_SCORE}), tone match {:.2} (needs {MIN_BAND_SCORE}). Yours is {}, the level needs {}.",
                             result.onset_score, result.band_score, crate::library::minutes(have), crate::library::minutes(wanted));
        let message = if result.band_score >= MIN_BAND_SCORE {
            format!("This sounds like {name}, but its timing drifts away from the charted recording: it is a different edit or plays at a slightly different speed. {scores} Use the same release of the song. Nothing was written.")
        } else {
            format!("This does not sound like the recording the level was charted to ({name}, {}). {scores} Use the same release of the song: live versions, rearranged remasters, radio edits and sped-up copies will not line up. Nothing was written.", clock(wanted))
        };
        return Err(refuse("different_recording", message));
    }
    let offset = result.offset_seconds;
    if offset.abs() > options.max_offset {
        return Err(refuse("offset_too_large", format!(
            "It is the right recording, but the music starts {:.2} s {} in your file than in the charted one, beyond the {} s this tool adjusts without asking. If your copy just has a longer or shorter lead-in, run again with --max-offset {:.0}. Nothing was written.",
            offset.abs(), if offset > 0.0 { "later" } else { "earlier" }, plain_number(options.max_offset), offset.abs() + 1.0)));
    }
    report.action = if offset.abs() < ALIGNED_SECONDS { "none" } else if offset > 0.0 { "trim_start" } else { "pad_start" }.into();
    Ok(Matched { manifest, level_zip, decoded, offset, wanted, report })
}

/// Line the matched audio up with the chart, encode it and write the playable ZIP at `output`.
pub fn build(matched: Matched, output: &Path, options: &Options) -> Result<Report> {
    let say = options.on_progress;
    let Matched { manifest, level_zip, decoded, offset, wanted, mut report } = matched;
    cancelled(options.cancel)?;
    say("Lining the audio up with the chart");
    let rate = manifest["audio"]["sample_rate"].as_u64().filter(|rate| (8000..=192_000).contains(rate))
        .ok_or_else(|| bad_manifest("it has no usable sample rate"))? as u32;
    let samples = fit(&decoded, rate, if report.action == "none" { 0.0 } else { offset }, wanted, &mut report);
    drop(decoded);

    cancelled(options.cancel)?;
    say("Encoding Ogg Vorbis");
    let encoded = vorbis::encode(&samples, 2, rate, options.cancel)?;
    drop(samples);
    report.encoder = vorbis::ENCODER.into();
    let info = vorbis::ogg_info(&encoded)?;
    if info.rate != rate {
        return Err(err("encode_failed", format!("The encoder wrote {} Hz audio; the chart needs {rate} Hz.", info.rate), ""));
    }

    cancelled(options.cancel)?;
    say("Writing the level");
    let archive = std::fs::read(&level_zip).map_err(|error| io(&format!("Could not read {}", level_zip.display()), error))?;
    let mut entries = levelzip::read(&archive)?;
    let position = entries.iter().position(|entry| entry.name == "level.pw")
        .ok_or_else(|| err("not_a_level", "This ZIP has no level.pw, so it is not a Pistol Whip level.", "Reload the library and try again."))?;
    let original = entries[position].content()?;
    let mut level_text = String::from_utf8(original.clone()).map_err(|_| bad_manifest("level.pw is not UTF-8"))?;
    if level_text.starts_with('\u{feff}') {
        level_text.remove(0);
    }
    let level: Value = serde_json::from_str(&level_text).map_err(|_| bad_manifest("level.pw is not JSON"))?;
    let song_name = [level["songLocation"].as_str(), manifest["audio"]["file"].as_str()].into_iter().flatten()
        .find(|name| !name.is_empty()).unwrap_or("song.ogg").to_string();
    let declared = as_number(&level["songLength"]);
    report.song_length_changed = (declared - info.seconds).abs() > SONG_LENGTH_TOLERANCE;
    if report.song_length_changed {
        let fixed = set_song_length(&level_text, &number(info.seconds)).filter(|fixed| serde_json::from_str::<Value>(fixed).is_ok())
            .ok_or_else(|| bad_manifest("level.pw has no songLength to correct"))?;
        level_text = fixed;
        report.song_length = Some((declared, number(info.seconds).parse().unwrap_or(info.seconds)));
    }
    if !options.title_prefix.is_empty() {
        level_text = prefix_titles(&level_text, &["sceneDisplayName", "songDisplayName"], options.title_prefix)
            .ok_or_else(|| bad_manifest("level.pw has no name to label"))?;
    }
    if level_text.as_bytes() != original.as_slice() {
        entries[position] = Entry::new("level.pw", level_text.as_bytes(), entries[position].method);
    }
    // The level lists the names of the game's enemy sequences; the definitions come from the player's own game.
    for index in 0..entries.len() {
        if entries[index].name.ends_with(crate::sequences::SUFFIX) {
            let stub = entries[index].content()?;
            if crate::sequences::stub_names(&entries[index].name, &stub)?.0.is_empty() {
                continue;
            }
            let cache = options.sequences.ok_or_else(|| err("no_sequences", "This level needs the enemy movements from your own copy of the game.",
                                                            "Install it to a connected headset once; the app reads them then."))?;
            let full = crate::sequences::embed(&entries[index].name, &stub, cache)?;
            entries[index] = Entry::new(&entries[index].name.clone(), &full, entries[index].method);
        }
    }
    entries.retain(|entry| entry.name != song_name);
    entries.push(Entry::new(&song_name, &encoded, 0)); // stored: Vorbis does not compress
    let bytes = levelzip::write(&entries);
    cancelled(options.cancel)?;
    write_atomic(output, &bytes)?;
    report.sha256 = sha256_bytes(&bytes);
    report.bytes = bytes.len() as u64;
    report.requires = manifest["requires"].as_array().map(|list| list.iter().filter_map(|item| item.as_str().map(String::from)).collect()).unwrap_or_default();
    Ok(report)
}

/// The player's audio as stereo at `rate`, shifted by `offset` seconds and cut or padded to `wanted` seconds.
fn fit(decoded: &Decoded, rate: u32, offset: f64, wanted: f64, report: &mut Report) -> Vec<f32> {
    let mut samples = resample(&decoded.stereo(), 2, decoded.rate, rate);
    let shift = (offset * rate as f64).round_ties_even() as i64;
    if shift > 0 {
        samples.drain(..(shift as usize * 2).min(samples.len()));
    } else if shift < 0 {
        samples.splice(0..0, std::iter::repeat(0f32).take(-shift as usize * 2));
    }
    let target = (wanted * rate as f64).round_ties_even() as usize;
    let difference = (samples.len() as f64 / 2.0 - target as f64) / rate as f64;
    samples.resize(target * 2, 0.0);
    if difference.abs() > TAIL_WARNING_SECONDS {
        report.warnings.push(format!("After lining up, your file ended {:.1} s {} than the charted one; the end was {}.", difference.abs(),
                                     if difference > 0.0 { "later" } else { "earlier" }, if difference > 0.0 { "cut" } else { "filled with silence" }));
    }
    report.tail_seconds = round_to(difference, 3);
    samples
}
