//! The native audio matching (`gunkata_core::audio`), on its own and against `tools/share_level.py`.
//!
//! The first half needs nothing but this crate. The second half asks the Python tool what it makes
//! of the same files; it needs python3 with numpy, and ffmpeg, and says SKIPPED without them.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::AtomicBool;
use gunkata_core::audio::{decode, fingerprint, levelzip, resample, share, vorbis};
use gunkata_core::hashing::{sha256_bytes, sha256_file};
use gunkata_core::install;
use gunkata_core::settings::Settings;
use gunkata_core::Env;

const RATE: u32 = 48000;

/// The Python the repository's own tools are run with.
fn python_program() -> String {
    std::env::var("GUNKATA_TEST_PYTHON").unwrap_or_else(|_| if cfg!(windows) { "python" } else { "python3" }.into())
}

struct Random(u64);

impl Random {
    fn next(&mut self) -> f64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 11) as f64 / (1u64 << 53) as f64
    }

    fn pick<T: Copy>(&mut self, choices: &[T]) -> T {
        choices[(self.next() * choices.len() as f64) as usize % choices.len()]
    }
}

/// An irregular pattern of clicks and short notes, stereo at 48 kHz. No two seeds alike.
fn song(seed: u64, seconds: usize) -> Vec<f32> {
    let mut random = Random(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1);
    let frames = seconds * RATE as usize;
    let mut mono = vec![0f32; frames];
    let mut at = 0.8;
    while at < seconds as f64 - 1.0 {
        let start = (at * RATE as f64) as usize;
        let length = ((0.08 + 0.27 * random.next()) * RATE as f64) as usize;
        let pitch = random.pick(&[110.0, 165.0, 220.0, 330.0, 440.0, 660.0, 880.0, 1320.0]);
        for n in 0..length.min(frames - start) {
            let t = n as f64 / RATE as f64;
            mono[start + n] += (0.5 * (2.0 * std::f64::consts::PI * pitch * t).sin() * (-t * 9.0).exp()) as f32;
        }
        for n in 0..480 {
            mono[start + n] += (0.4 * (random.next() * 2.0 - 1.0) * (1.0 - n as f64 / 480.0)) as f32;
        }
        at += random.pick(&[0.23, 0.31, 0.47, 0.62, 0.94]);
    }
    for sample in &mut mono {
        *sample += (0.004 * (random.next() - 0.5)) as f32;
    }
    mono.iter().flat_map(|&sample| [sample, sample * 0.9]).collect()
}

/// The same recording starting `seconds` later (positive) or earlier (negative).
fn shifted(samples: &[f32], seconds: f64) -> Vec<f32> {
    let count = (seconds.abs() * RATE as f64).round() as usize * 2;
    if seconds >= 0.0 {
        let mut out = vec![0f32; count];
        out.extend_from_slice(samples);
        out
    } else {
        samples[count..].to_vec()
    }
}

fn write_wav(path: &Path, samples: &[f32], channels: u16, rate: u32) {
    let data: Vec<u8> = samples.iter().flat_map(|&sample| ((sample.clamp(-1.0, 1.0) * 32767.0) as i16).to_le_bytes()).collect();
    let mut out = Vec::new();
    out.extend(b"RIFF");
    out.extend((36 + data.len() as u32).to_le_bytes());
    out.extend(b"WAVEfmt ");
    out.extend(16u32.to_le_bytes());
    out.extend(1u16.to_le_bytes());
    out.extend(channels.to_le_bytes());
    out.extend(rate.to_le_bytes());
    out.extend((rate * channels as u32 * 2).to_le_bytes());
    out.extend((channels * 2).to_le_bytes());
    out.extend(16u16.to_le_bytes());
    out.extend(b"data");
    out.extend((data.len() as u32).to_le_bytes());
    out.extend(data);
    fs::write(path, out).unwrap();
}

fn level_pw(song_length: &str) -> String {
    format!("{{\"version\": \"0.4\", \"sceneDisplayName\": \"Test Song - Test Stage\", \"songLength\": {song_length}, \"songLocation\": \"song.ogg\", \"previewTime\": 7, \"tempo\": \"120\"}}")
}

/// A packed level made without the Python tool: the fingerprint comes from this crate.
fn packed_level(folder: &Path, charted: &[f32], song_length: &str) {
    fs::create_dir_all(folder).unwrap();
    let mono: Vec<f32> = charted.chunks_exact(2).map(|frame| (frame[0] + frame[1]) / 2.0).collect();
    let print = fingerprint::fingerprint(&resample::resample(&mono, 1, RATE, fingerprint::SR)).unwrap();
    let beat = "{\"beatData\": [{\"time\": \"1\"}]}".repeat(40);
    let entries = [levelzip::Entry::new("level.pw", level_pw(song_length).as_bytes(), 8),
                   levelzip::Entry::new("Map.pw_beat", beat.as_bytes(), 8),
                   levelzip::Entry::new("cover.png", b"\x89PNG\r\n\x1a\n00000000", 0)];
    let level = levelzip::write(&entries);
    fs::write(folder.join("level.gunkata.zip"), &level).unwrap();
    let manifest = serde_json::json!({
        "format": 3, "slug": "test", "title": "Test Song - Test Stage", "song": {"title": "Test Song", "artist": "Nobody"},
        "duration_seconds": charted.len() as f64 / 2.0 / RATE as f64,
        "audio": {"file": "song.ogg", "sample_rate": RATE, "channels": 2, "fingerprint": print},
        "requires": ["obstacleSet:Hidden"],
        "files": {"level": "level.gunkata.zip", "level_sha256": sha256_bytes(&level), "level_bytes": level.len()},
    });
    fs::write(folder.join("manifest.json"), serde_json::to_string_pretty(&manifest).unwrap()).unwrap();
}

struct Bench {
    dir: tempfile::TempDir,
    env: Env,
    charted: Vec<f32>,
}

impl Bench {
    fn new() -> Bench {
        let dir = tempfile::tempdir().unwrap();
        let charted = song(11, 20);
        packed_level(&dir.path().join("level"), &charted, "20");
        let env = Env { data: dir.path().join("data"), downloads: dir.path().join("Downloads"), settings: Settings::default(), remote: gunkata_core::remote::Remote::none() };
        Bench { dir, env, charted }
    }

    fn level(&self) -> PathBuf {
        self.dir.path().join("level")
    }

    fn wav(&self, name: &str, samples: &[f32]) -> PathBuf {
        let path = self.dir.path().join(name);
        write_wav(&path, samples, 2, RATE);
        path
    }

    fn check(&self, audio: &Path) -> gunkata_core::error::Result<install::AudioReport> {
        install::check_audio(&self.env, &self.level(), audio)
    }

    fn assemble(&self, audio: &Path, output: &Path) -> gunkata_core::error::Result<install::AudioReport> {
        install::assemble(&self.env, &self.level(), audio, output, None, &|_| {}, None)
    }
}

/// Correlation of two sample sequences over their common length.
fn correlation(a: &[f32], b: &[f32]) -> f64 {
    let count = a.len().min(b.len());
    let (mut ab, mut aa, mut bb) = (0f64, 0f64, 0f64);
    for (&x, &y) in a[..count].iter().zip(&b[..count]) {
        ab += x as f64 * y as f64;
        aa += x as f64 * x as f64;
        bb += y as f64 * y as f64;
    }
    ab / (aa * bb).sqrt()
}

// ---------------------------------------------------------------- without Python

#[test]
fn the_resampler_keeps_a_tone_and_removes_what_cannot_be_kept() {
    let tone = |rate: u32, hz: f64, frames: usize| -> Vec<f32> {
        (0..frames).map(|n| (0.5 * (2.0 * std::f64::consts::PI * hz * n as f64 / rate as f64).sin()) as f32).collect()
    };
    for (from, to) in [(44100, 48000), (48000, 44100), (22050, 48000), (48000, 12000), (44100, 12000), (44056, 48000)] {
        let out = resample::resample(&tone(from, 1000.0, from as usize), 1, from, to);
        assert_eq!(out.len(), to as usize, "{from} -> {to}");
        let want = tone(to, 1000.0, to as usize);
        let edge = to as usize / 20;
        let error = out[edge..out.len() - edge].iter().zip(&want[edge..]).map(|(a, b)| (a - b).abs()).fold(0f32, f32::max);
        assert!(error < 2e-3, "{from} -> {to}: a 1 kHz tone is off by {error}");
    }
    // 9 kHz cannot exist at 12 kHz: it must be gone, not folded back to 3 kHz.
    let out = resample::resample(&tone(48000, 9000.0, 48000), 1, 48000, 12000);
    assert!(out[600..out.len() - 600].iter().fold(0f32, |peak, sample| peak.max(sample.abs())) < 1e-4);
    // Stereo channels stay apart.
    let stereo: Vec<f32> = tone(44100, 500.0, 44100).iter().flat_map(|&sample| [sample, 0.0]).collect();
    let out = resample::resample(&stereo, 2, 44100, 48000);
    assert!(out.chunks_exact(2).all(|frame| frame[1] == 0.0));
    assert!(out.chunks_exact(2).skip(4800).take(4800).any(|frame| frame[0].abs() > 0.45));
}

#[test]
fn the_same_recording_matches_and_shifts_are_measured() {
    let bench = Bench::new();
    let same = bench.check(&bench.wav("same.wav", &bench.charted)).unwrap();
    assert!(same.ok && same.action == "none" && same.offset_seconds.abs() < 0.002, "{same:?}");
    assert!(same.onset_score > 0.97 && same.band_score > 0.99, "{same:?}");
    assert_eq!(same.expected_seconds, 20.0);
    assert_eq!(same.audio_seconds, 20.0);
    for seconds in [0.25, 1.337, -0.4, -0.013, 0.0041] {
        let report = bench.check(&bench.wav("shifted.wav", &shifted(&bench.charted, seconds))).unwrap();
        assert!((report.offset_seconds - seconds).abs() < 0.002, "{seconds}: {report:?}");
        assert_eq!(report.action, if seconds > 0.0 { "trim_start" } else { "pad_start" });
        // A shift that is not a whole number of 10 ms frames lowers the rhythm score a little, in the Python tool as well.
        assert!(report.onset_score > 0.8 && report.band_score > 0.97, "{seconds}: {report:?}");
    }
    // A quieter mono copy at another sample rate is the same recording.
    let mono: Vec<f32> = bench.charted.chunks_exact(2).map(|frame| frame[0] * 0.3).collect();
    let path = bench.dir.path().join("mono.wav");
    write_wav(&path, &resample::resample(&mono, 1, RATE, 22050), 1, 22050);
    let report = bench.check(&path).unwrap();
    assert!(report.offset_seconds.abs() < 0.002 && report.onset_score > 0.9 && report.band_score > 0.97, "{report:?}");
}

#[test]
fn a_level_shared_under_the_former_archive_name_still_installs() {
    let bench = Bench::new();
    let folder = bench.level();
    fs::rename(folder.join("level.gunkata.zip"), folder.join("level.whipfit.zip")).unwrap();
    let manifest = fs::read_to_string(folder.join("manifest.json")).unwrap();
    fs::write(folder.join("manifest.json"), manifest.replace("\"level.gunkata.zip\"", "\"level.whipfit.zip\"")).unwrap();
    let same = bench.wav("same.wav", &bench.charted);
    assert!(bench.check(&same).unwrap().offset_seconds.abs() < 0.002);
    let out = bench.dir.path().join("out.zip");
    bench.assemble(&same, &out).unwrap();
    assert!(levelzip::read(&fs::read(&out).unwrap()).unwrap().iter().any(|entry| entry.name == "song.ogg"));
}

#[test]
fn other_recordings_are_refused_with_the_reason() {
    let bench = Bench::new();
    let wrong = bench.check(&bench.wav("wrong.wav", &song(12, 20))).unwrap_err();
    assert_eq!(wrong.code, "different_recording");
    assert!(wrong.message.starts_with("This does not sound like the recording the level was charted to (Nobody - Test Song, 0:20.0). Rhythm match 0."), "{}", wrong.message);
    assert!(wrong.message.contains("(needs 0.35), tone match ") && wrong.message.ends_with("(needs 0.6). Yours is 0:20, the level needs 0:20. Use the same release of the song: live versions, rearranged remasters, radio edits and sped-up copies will not line up. Nothing was written."), "{}", wrong.message);

    let long = bench.check(&bench.wav("long.wav", &song(11, 70))).unwrap_err();
    assert_eq!(long.code, "different_recording");
    assert_eq!(long.message, "Yours is 1:10, the level needs 0:20 (Nobody - Test Song): this looks like a different version of the song. Nothing was written.");

    let far = bench.check(&bench.wav("far.wav", &shifted(&bench.charted, 7.0))).unwrap_err();
    assert_eq!(far.code, "offset_too_large");
    assert_eq!(far.message, "It is the right recording, but the music starts 7.00 s later in your file than in the charted one, beyond the 5 s this tool adjusts without asking. If your copy just has a longer or shorter lead-in, run again with --max-offset 8. Nothing was written.");
    let mut patient = Env { data: bench.env.data.clone(), downloads: bench.env.downloads.clone(), settings: Settings::default(), remote: gunkata_core::remote::Remote::none() };
    patient.settings.max_offset_seconds = 8.0;
    assert_eq!(install::check_audio(&patient, &bench.level(), &bench.dir.path().join("far.wav")).unwrap().action, "trim_start");

    let text = bench.dir.path().join("notes.mp3");
    fs::write(&text, "this is not audio at all, whatever its name says").unwrap();
    assert_eq!(bench.check(&text).unwrap_err().code, "unreadable_audio");
    assert_eq!(bench.check(&bench.dir.path().join("missing.wav")).unwrap_err().code, "no_audio_file");
    assert_eq!(bench.check(&bench.wav("silent.wav", &vec![0f32; 20 * 2 * RATE as usize])).unwrap_err().code, "silent_audio");

    // A level file that is not the one the manifest describes is refused before any audio is read.
    let zip = bench.level().join("level.gunkata.zip");
    let mut bytes = fs::read(&zip).unwrap();
    let last = bytes.len() - 1;
    bytes[last] ^= 1;
    fs::write(&zip, bytes).unwrap();
    assert_eq!(bench.check(&bench.dir.path().join("same.wav")).unwrap_err().code, "damaged_level");
    fs::remove_file(&zip).unwrap();
    assert_eq!(bench.check(&bench.dir.path().join("same.wav")).unwrap_err().code, "incomplete_share");
    fs::remove_file(bench.level().join("manifest.json")).unwrap();
    assert_eq!(bench.check(&bench.dir.path().join("same.wav")).unwrap_err().code, "not_a_share");
}

#[test]
fn a_fingerprint_made_differently_is_refused() {
    let bench = Bench::new();
    let path = bench.level().join("manifest.json");
    let mut manifest: serde_json::Value = serde_json::from_str(&fs::read_to_string(&path).unwrap()).unwrap();
    manifest["audio"]["fingerprint"]["version"] = 2.into();
    fs::write(&path, manifest.to_string()).unwrap();
    assert_eq!(bench.check(&bench.wav("same.wav", &bench.charted)).unwrap_err().code, "unsupported_fingerprint");
    // Formats 1 and 2 are refused with advice to pack again (1 carried game data; 2 had no source link); a newer one says to update.
    // (Format 4, a level with enemy packs of its own, is read: the packs are beside the level ZIP, which is as before.)
    for (format, advice) in [(1, "pack it again"), (2, "pack it again"), (5, "Update the app")] {
        manifest["format"] = format.into();
        fs::write(&path, manifest.to_string()).unwrap();
        let error = bench.check(&bench.dir.path().join("same.wav")).unwrap_err();
        assert_eq!(error.code, "unsupported_format");
        assert!(error.message.contains(advice), "{}", error.message);
    }
}

#[test]
fn the_built_level_carries_the_audio_lined_up_and_nothing_else_changes() {
    let bench = Bench::new();
    let late = bench.wav("late.wav", &shifted(&bench.charted, 0.25));
    let out = bench.dir.path().join("out.zip");
    let stages = std::sync::Mutex::new(Vec::new());
    let report = install::assemble(&bench.env, &bench.level(), &late, &out, None, &|text| stages.lock().unwrap().push(text.to_string()), None).unwrap();
    assert_eq!(*stages.lock().unwrap(), ["Decoding your audio", "Comparing it with the charted recording", "Lining the audio up with the chart",
                                         "Encoding Ogg Vorbis", "Writing the level"]);
    assert!(report.ok && report.action == "trim_start" && !report.song_length_changed && report.warnings.is_empty(), "{report:?}");
    assert_eq!(report.sha256, sha256_file(&out).unwrap());
    assert!(report.encoder.contains("libvorbis"));

    let before = levelzip::read(&fs::read(bench.level().join("level.gunkata.zip")).unwrap()).unwrap();
    let after = levelzip::read(&fs::read(&out).unwrap()).unwrap();
    assert_eq!(after.iter().map(|entry| entry.name.as_str()).collect::<Vec<_>>(), ["level.pw", "Map.pw_beat", "cover.png", "song.ogg"]);
    for (old, new) in before.iter().zip(&after) {
        assert_eq!((&old.name, old.method, old.crc32, &old.raw), (&new.name, new.method, new.crc32, &new.raw), "{} is carried over as it was", old.name);
    }
    let ogg = after[3].content().unwrap();
    assert_eq!(after[3].method, 0, "the audio is stored, not compressed again");
    let info = vorbis::ogg_info(&ogg).unwrap();
    assert_eq!((info.rate, info.channels, info.frames), (RATE, 2, 20 * RATE as i64), "exactly the charted length");

    // What is in the ZIP is the charted recording at the charted position.
    let song_file = bench.dir.path().join("song.ogg");
    fs::write(&song_file, &ogg).unwrap();
    let decoded = decode::decode_file(&song_file).unwrap();
    assert_eq!((decoded.rate, decoded.channels, decoded.frames()), (RATE, 2, 20 * RATE as usize));
    assert!(correlation(&decoded.samples, &bench.charted) > 0.98, "{}", correlation(&decoded.samples, &bench.charted));
    assert!(correlation(&decoded.samples[..], &bench.charted[96..]) < 0.9, "a millisecond off is measurably worse");
    let again = bench.check(&song_file).unwrap();
    assert!(again.offset_seconds.abs() < 0.002 && again.action == "none", "{again:?}");

    // The same inputs give the same bytes.
    let second = bench.dir.path().join("second.zip");
    assert_eq!(bench.assemble(&late, &second).unwrap().sha256, report.sha256);
    assert_eq!(fs::read(&second).unwrap(), fs::read(&out).unwrap());

    // An early start is padded with silence.
    let early = bench.wav("early.wav", &shifted(&bench.charted, -0.4));
    let padded = bench.assemble(&early, &out).unwrap();
    assert_eq!(padded.action, "pad_start");
    let ogg = levelzip::read(&fs::read(&out).unwrap()).unwrap()[3].content().unwrap();
    fs::write(&song_file, &ogg).unwrap();
    let decoded = decode::decode_file(&song_file).unwrap();
    assert_eq!(decoded.frames(), 20 * RATE as usize);
    assert!(decoded.samples[..2 * 9600].iter().all(|sample| sample.abs() < 0.02), "the first 0.2 s are the added silence");
    assert!(correlation(&decoded.samples[2 * 24000..], &bench.charted[2 * 24000..]) > 0.98);
}

#[test]
fn a_shorter_file_is_filled_and_a_wrong_song_length_is_corrected() {
    let dir = tempfile::tempdir().unwrap();
    let charted = song(11, 20);
    // level.pw claims 19.5 s, as a string, with its own spacing.
    packed_level(&dir.path().join("level"), &charted, "\"19.5\"");
    let env = Env { data: dir.path().join("data"), downloads: dir.path().join("Downloads"), settings: Settings::default(), remote: gunkata_core::remote::Remote::none() };
    let short = dir.path().join("short.wav");
    write_wav(&short, &charted[..2 * 17 * RATE as usize], 2, RATE);
    let out = dir.path().join("out.zip");
    let report = install::assemble(&env, &dir.path().join("level"), &short, &out, None, &|_| {}, None).unwrap();
    assert_eq!(report.warnings, ["After lining up, your file ended 3.0 s earlier than the charted one; the end was filled with silence."]);
    assert!(report.song_length_changed);
    let entries = levelzip::read(&fs::read(&out).unwrap()).unwrap();
    assert_eq!(String::from_utf8(entries[0].content().unwrap()).unwrap(), level_pw("\"20\""), "only the number changed");
    assert_eq!(entries[0].method, 8);
    assert_eq!(vorbis::ogg_info(&entries[3].content().unwrap()).unwrap().frames, 20 * RATE as i64);
    assert!(install::describe(&report).contains("it already lines up with the chart"));
}

#[test]
fn a_cancelled_build_writes_nothing() {
    let bench = Bench::new();
    let audio = bench.wav("same.wav", &bench.charted);
    let out = bench.dir.path().join("out.zip");
    let cancel = AtomicBool::new(false);
    let error = install::assemble(&bench.env, &bench.level(), &audio, &out, Some(&cancel), &|text| {
        if text.starts_with("Encoding") {
            cancel.store(true, std::sync::atomic::Ordering::SeqCst);
        }
    }, None).unwrap_err();
    assert_eq!(error.code, "cancelled");
    assert!(!out.exists());
}

#[test]
fn zip_entries_survive_a_rewrite_byte_for_byte() {
    let text = "a line that repeats. ".repeat(500);
    let entries = [levelzip::Entry::new("folder/é.txt", text.as_bytes(), 8), levelzip::Entry::new("raw.bin", &[0, 1, 2, 255], 0),
                   levelzip::Entry::new("empty", b"", 0)];
    let first = levelzip::write(&entries);
    let read = levelzip::read(&first).unwrap();
    assert_eq!(read.iter().map(|entry| entry.content().unwrap()).collect::<Vec<_>>(), [text.as_bytes().to_vec(), vec![0, 1, 2, 255], vec![]]);
    assert_eq!(read[0].name, "folder/é.txt");
    assert!(read[0].raw.len() < 200);
    assert_eq!(levelzip::write(&read), first);
    assert_eq!(levelzip::read(b"not a zip").unwrap_err().code, "bad_input");
    assert_eq!(levelzip::read(&first[..first.len() - 30]).unwrap_err().code, "bad_input");
}

#[test]
fn numbers_are_written_as_the_python_tool_writes_them() {
    assert_eq!(share::number(235.0093333), "235.0093333");
    assert_eq!(share::number(20.0), "20");
    assert_eq!(share::number(19.50), "19.5");
    assert_eq!(share::clock(235.04), "3:55.0");
    assert_eq!(share::clock(9.96), "0:10.0");
    assert_eq!(share::clock(70.0), "1:10.0");
}

// ---------------------------------------------------------------- against tools/share_level.py

/// What the Python tool made of the test files. None (the test passes, saying so) without python3, numpy or ffmpeg.
fn oracle() -> Option<&'static (PathBuf, serde_json::Value)> {
    static ORACLE: std::sync::OnceLock<Option<(PathBuf, serde_json::Value)>> = std::sync::OnceLock::new();
    ORACLE.get_or_init(|| {
        let works = |program: &str, args: &[&str]| std::process::Command::new(program).args(args).output().map(|output| output.status.success()).unwrap_or(false);
        if !works(&python_program(), &["-c", "import numpy"]) || !works("ffmpeg", &["-version"]) {
            assert!(std::env::var_os("GUNKATA_REQUIRE_TEST_TOOLS").is_none(), "the comparison with tools/share_level.py needs python3 with numpy, and ffmpeg, and GUNKATA_REQUIRE_TEST_TOOLS is set");
            eprintln!("SKIPPED: the comparison with tools/share_level.py needs python3 with numpy, and ffmpeg");
            return None;
        }
        let out = std::env::temp_dir().join(format!("gunkata-audio-oracle-{}", std::process::id()));
        let _ = fs::remove_dir_all(&out);
        let made = std::process::Command::new(python_program()).arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/audio_oracle.py")).arg(&out).output().unwrap();
        assert!(made.status.success(), "{}", String::from_utf8_lossy(&made.stderr));
        let oracle = serde_json::from_str(&fs::read_to_string(out.join("oracle.json")).unwrap()).unwrap();
        Some((out, oracle))
    }).as_ref()
}

/// The synthetic sequence definitions the Python tool installed with: the player's own cache, in these tests.
fn oracle_sequences(out: &Path) -> gunkata_core::sequences::Cache {
    gunkata_core::sequences::Cache::parse(&fs::read_to_string(out.join("sequences.json")).unwrap()).unwrap()
}

fn rust_env() -> (tempfile::TempDir, Env) {
    let dir = tempfile::tempdir().unwrap();
    let env = Env { data: dir.path().join("data"), downloads: dir.path().join("Downloads"), settings: Settings::default(), remote: gunkata_core::remote::Remote::none() };
    (dir, env)
}

#[test]
fn levels_packed_by_the_python_tool_are_judged_as_it_judges_them() {
    let Some((out, oracle)) = oracle() else { return };
    let (_dir, env) = rust_env();
    let level = out.join("library/test-song-test-stage");
    let checks = oracle["checks"].as_object().unwrap();
    for name in ["same.wav", "late.wav", "early.wav", "far.wav", "wrong.wav", "long.wav"] {
        assert!(checks.contains_key(name), "{name} is in the comparison");
    }
    for (name, python) in checks {
        let rust = install::check_audio(&env, &level, &out.join("players").join(name));
        if python["ok"] == true {
            let rust = rust.unwrap_or_else(|error| panic!("{name}: Python accepts it, the app says {error}"));
            let offset = python["offset_seconds"].as_f64().unwrap();
            // An AAC file starts with about 21 ms of encoder padding, which ffmpeg drops and this app's decoder keeps.
            // The app measures the offset in the audio as it decodes it, so the padding is cut with the rest
            // (see `every_format_ends_up_lined_up_by_the_python_tools_measure`).
            let slack = if name.ends_with(".m4a") { 0.030 } else { 0.0015 };
            eprintln!("{name:22} python {offset:+.4} s rhythm {:.3} tone {:.3} | app {:+.4} s rhythm {:.3} tone {:.3}",
                      python["onset_score"].as_f64().unwrap(), python["band_score"].as_f64().unwrap(), rust.offset_seconds, rust.onset_score, rust.band_score);
            assert!((rust.offset_seconds - offset).abs() <= slack, "{name}: offset {} against Python's {offset}", rust.offset_seconds);
            assert!((rust.onset_score - python["onset_score"].as_f64().unwrap()).abs() < 0.03, "{name}: rhythm {}", rust.onset_score);
            assert!((rust.band_score - python["band_score"].as_f64().unwrap()).abs() < 0.03, "{name}: tone {}", rust.band_score);
            if slack < 0.01 {
                assert_eq!(rust.action, python["action"].as_str().unwrap(), "{name}");
            }
            assert!((rust.audio_seconds - python["audio_seconds"].as_f64().unwrap()).abs() < 0.08, "{name}: length {}", rust.audio_seconds);
        } else {
            let error = rust.err().unwrap_or_else(|| panic!("{name}: Python refuses it ({}), the app accepts it", python["code"]));
            assert_eq!(error.code, python["code"].as_str().unwrap(), "{name}");
            let message = python["message"].as_str().unwrap();
            if name == "long.wav" || name == "far.wav" {
                assert_eq!(error.message, message, "{name}");
            } else {
                assert_eq!(error.message.split("Rhythm match").next(), message.split("Rhythm match").next(), "{name}");
            }
        }
    }
}

#[test]
fn the_fingerprint_is_the_one_the_python_tool_computes() {
    let Some((out, oracle)) = oracle() else { return };
    let decoded = decode::decode_file(&out.join("players/late.wav")).unwrap();
    let rust = fingerprint::fingerprint(&resample::resample(&decoded.mono(), 1, decoded.rate, fingerprint::SR)).unwrap();
    let python: fingerprint::Fingerprint = serde_json::from_value(oracle["fingerprint"].clone()).unwrap();
    assert_eq!((rust.version, rust.sample_rate, rust.hop, rust.window, &rust.band_edges_hz, rust.floor_db),
               (python.version, python.sample_rate, python.hop, python.window, &python.band_edges_hz, python.floor_db));
    assert_eq!((rust.onset_frames, rust.band_rows), (python.onset_frames, python.band_rows));
    assert!((rust.first_onset_seconds - python.first_onset_seconds).abs() <= 0.0101, "{} {}", rust.first_onset_seconds, python.first_onset_seconds);
    let mean_difference = |a: &str, b: &str| {
        let (a, b) = (fingerprint::unpack(a).unwrap(), fingerprint::unpack(b).unwrap());
        assert_eq!(a.len(), b.len());
        (a.iter().zip(&b).map(|(x, y)| (x - y).abs() as f64).sum::<f64>() / a.len() as f64, correlation(&a, &b))
    };
    // Stored values run 0..255. The two differ only by the resampler in front of them (ffmpeg's there, this crate's here).
    let (table_error, table_match) = mean_difference(&rust.band_table, &python.band_table);
    let (onset_error, onset_match) = mean_difference(&rust.onset_envelope, &python.onset_envelope);
    eprintln!("band table: mean difference {table_error:.3} of 255, correlation {table_match:.5}; onset envelope: {onset_error:.3}, {onset_match:.5}");
    assert!(table_error < 1.0 && table_match > 0.999, "{table_error} {table_match}");
    assert!(onset_error < 1.5 && onset_match > 0.99, "{onset_error} {onset_match}");
}

#[test]
fn the_built_level_is_the_python_tools_except_for_the_encoded_audio() {
    let Some((out, oracle)) = oracle() else { return };
    let (dir, env) = rust_env();
    let built = dir.path().join("rust.zip");
    let report = install::assemble(&env, &out.join("library/test-song-test-stage"), &out.join("players/late.wav"), &built, None, &|_| {}, Some(&oracle_sequences(out))).unwrap();
    let python_report = &oracle["install"];
    assert_eq!(report.action, python_report["action"].as_str().unwrap());
    assert_eq!(report.song_length_changed, python_report["song_length_changed"].as_bool().unwrap());
    assert!((report.offset_seconds - python_report["offset_seconds"].as_f64().unwrap()).abs() < 0.0015);
    let rust = levelzip::read(&fs::read(&built).unwrap()).unwrap();
    let python = levelzip::read(&fs::read(out.join("python.zip")).unwrap()).unwrap();
    assert_eq!(rust.iter().map(|entry| (&entry.name, entry.method)).collect::<Vec<_>>(), python.iter().map(|entry| (&entry.name, entry.method)).collect::<Vec<_>>());
    let mut songs = Vec::new();
    for (ours, theirs) in rust.iter().zip(&python) {
        if ours.name == "song.ogg" {
            let (a, b) = (vorbis::ogg_info(&ours.content().unwrap()).unwrap(), vorbis::ogg_info(&theirs.content().unwrap()).unwrap());
            assert_eq!((a.rate, a.channels, a.frames), (b.rate, b.channels, b.frames), "the same length to the sample");
            for (label, entry) in [("rust", ours), ("python", theirs)] {
                let path = dir.path().join(format!("{label}.ogg"));
                fs::write(&path, entry.content().unwrap()).unwrap();
                songs.push(decode::decode_file(&path).unwrap());
            }
        } else {
            assert_eq!(ours.content().unwrap(), theirs.content().unwrap(), "{}", ours.name);
        }
    }
    // The level as shared lists sequence names; both tools put the same definitions back, byte for byte.
    let shared = levelzip::read(&fs::read(out.join("library/test-song-test-stage/level.gunkata.zip")).unwrap()).unwrap();
    let stub = String::from_utf8(shared.iter().find(|entry| entry.name.ends_with(".pw_seq")).unwrap().content().unwrap()).unwrap();
    assert!(!stub.contains("enemyAction") && stub.contains("{\"name\":\"__DefaultEnemySequence\"}"), "{stub}");
    let full = String::from_utf8(rust.iter().find(|entry| entry.name.ends_with(".pw_seq")).unwrap().content().unwrap()).unwrap();
    assert!(full.contains("\"enemyAction\":\"EnemyActionMove\"") && full.contains("playerActionLerp"));
    assert_eq!(full.as_bytes(), fs::read(out.join("built.pw_seq")).unwrap(), "the dictionary of the level as it was built");
    assert_eq!(songs[0].frames(), songs[1].frames());
    let agreement = correlation(&songs[0].samples, &songs[1].samples);
    eprintln!("audio in the two ZIPs: correlation {agreement:.4}");
    assert!(agreement > 0.97, "{agreement}");
}

#[test]
fn every_format_ends_up_lined_up_by_the_python_tools_measure() {
    let Some((out, oracle)) = oracle() else { return };
    let (dir, env) = rust_env();
    let level = out.join("library/test-song-test-stage");
    let mut seen = Vec::new();
    for (name, python) in oracle["checks"].as_object().unwrap() {
        if python["ok"] != true {
            continue;
        }
        let built = dir.path().join("built.zip");
        install::assemble(&env, &level, &out.join("players").join(name), &built, None, &|_| {}, Some(&oracle_sequences(out))).unwrap();
        let entries = levelzip::read(&fs::read(&built).unwrap()).unwrap();
        let song = dir.path().join("song.ogg");
        fs::write(&song, entries.iter().find(|entry| entry.name == "song.ogg").unwrap().content().unwrap()).unwrap();
        let tool = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../tools/share_level.py");
        let checked = std::process::Command::new(python_program()).arg(tool).arg("check").arg(&level).arg("--audio").arg(&song).arg("--json").output().unwrap();
        let line = String::from_utf8_lossy(&checked.stdout).lines().last().unwrap_or("").to_string();
        let report: serde_json::Value = serde_json::from_str(&line).unwrap_or_else(|_| panic!("{name}: {line} {}", String::from_utf8_lossy(&checked.stderr)));
        eprintln!("{name:22} built by the app, checked by Python: offset {:+.4} s, rhythm {}, tone {}", report["offset_seconds"].as_f64().unwrap_or(9.0), report["onset_score"], report["band_score"]);
        assert_eq!(report["ok"], true, "{name}: {line}");
        assert!(report["offset_seconds"].as_f64().unwrap().abs() < 0.0015 && report["action"] == "none", "{name}: {line}");
        assert!(report["onset_score"].as_f64().unwrap() > 0.97 && report["band_score"].as_f64().unwrap() > 0.98, "{name}: {line}");
        assert!((report["audio_seconds"].as_f64().unwrap() - report["expected_seconds"].as_f64().unwrap()).abs() < 0.001, "{name}: {line}");
        seen.push(name.rsplit('.').next().unwrap().to_string());
    }
    for format in ["wav", "flac", "ogg"] {
        assert!(seen.iter().any(|extension| extension == format), "{format} was compared");
    }
    for format in ["mp3", "m4a"] {
        if !seen.iter().any(|extension| extension == format) {
            eprintln!("SKIPPED: this ffmpeg cannot write {format}, so that format was not compared");
        }
    }
}
