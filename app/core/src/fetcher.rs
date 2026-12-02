//! The song helper: yt-dlp, a third-party program the user installs at their own request.
//!
//! The app does not contain it and does not read any website itself. When a level says where the
//! recording it was charted to can be found (`source.url`), this module runs the helper to save the
//! audio from that link into a cache folder; the rest of the install then treats it like a file the
//! user chose. Nothing here runs until the user has clicked "Install" (or already has yt-dlp).
//!
//! Where the helper comes from: the yt-dlp project's own release page,
//!
//! ```text
//! https://github.com/yt-dlp/yt-dlp/releases/latest/download/<asset>
//! https://github.com/yt-dlp/yt-dlp/releases/latest/download/SHA2-256SUMS
//! ```
//!
//! with `<asset>` one of `yt-dlp_macos`, `yt-dlp.exe`, `yt-dlp_linux`, `yt-dlp_linux_aarch64`. The
//! download is kept only when its SHA-256 is the one the sums file lists for that name. It is stored
//! in the app's data folder (`tools/`), never inside the app, and is run as the user, never elevated.
use crate::error::{err, io, AppError, Result};
use crate::hashing::{sha256_bytes, sha256_file};
use crate::library::{agent, link_problem};
use crate::platform;
use crate::proc::{self, Limits};
use crate::settings::write_atomic;
use crate::Env;
use serde::Serialize;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::atomic::AtomicBool;
use std::time::Duration;

pub const TOOL: &str = "yt-dlp";
pub const RELEASE_BASE: &str = "https://github.com/yt-dlp/yt-dlp/releases/latest/download";
pub const SUMS_FILE: &str = "SHA2-256SUMS";
/// The release binaries are 20 to 40 MB.
const MAX_HELPER: u64 = 128 << 20;
const MAX_SUMS: u64 = 1 << 20;
/// A song is a few megabytes; anything near this is not one.
const MAX_SONG: &str = "200M";
/// Audio the app's decoder reads, best first. Audio only: a file with pictures is never asked for.
const FORMATS: &str = "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio[ext=mp3]/bestaudio[acodec=vorbis]";
const PROGRESS_MARK: &str = "GUNKATA-PROGRESS ";

/// The release file for this system, or None where the project publishes no program for it.
pub fn asset_name() -> Option<&'static str> {
    asset_for(std::env::consts::OS, std::env::consts::ARCH)
}

pub fn asset_for(os: &str, arch: &str) -> Option<&'static str> {
    match (os, arch) {
        ("macos", _) => Some("yt-dlp_macos"),
        ("windows", "x86_64") => Some("yt-dlp.exe"),
        ("linux", "x86_64") => Some("yt-dlp_linux"),
        ("linux", "aarch64") => Some("yt-dlp_linux_aarch64"),
        _ => None,
    }
}

/// Where the copy the app installed is kept: in the data folder, outside the app.
pub fn own_path(data: &Path) -> PathBuf {
    data.join("tools").join(platform::exe(TOOL))
}

pub fn cache_dir(data: &Path) -> PathBuf {
    data.join("song-cache")
}

#[derive(Debug, Clone, Serialize, Default, PartialEq)]
pub struct HelperStatus {
    pub found: bool,
    pub path: String,
    pub version: String,
    /// The copy in the app's data folder, which the app installed and may update or remove.
    pub managed: bool,
    pub problem: String,
    /// False on a system the yt-dlp project publishes no program for.
    pub installable: bool,
}

fn version_of(program: &Path) -> Option<String> {
    let mut command = platform::command(program);
    command.arg("--version");
    // The first start of the one-file program unpacks itself, which can take a while.
    let output = proc::run(&mut command, Limits { timeout: Some(Duration::from_secs(90)), ..Default::default() }).ok()?;
    let line = output.stdout.lines().next().unwrap_or("").trim().to_string();
    (output.ok && !line.is_empty() && line.len() < 40).then_some(line)
}

/// The helper to use: the file named in Settings, then the copy the app installed, then one already on this computer.
pub fn status(env: &Env) -> HelperStatus {
    let own = own_path(&env.data);
    let custom = env.settings.ytdlp_path.trim();
    let candidates: Vec<(PathBuf, bool)> = if !custom.is_empty() {
        vec![(PathBuf::from(custom), false)]
    } else {
        [Some((own.clone(), true)), platform::find_tool(TOOL).map(|path| (path, false))].into_iter().flatten().collect()
    };
    let mut status = HelperStatus { installable: asset_name().is_some(), ..Default::default() };
    for (path, managed) in candidates {
        if !path.is_file() {
            continue;
        }
        status.path = path.to_string_lossy().to_string();
        match version_of(&path) {
            Some(version) => return HelperStatus { found: true, version, managed, problem: String::new(), ..status },
            None => status.problem = format!("{} did not answer like yt-dlp.", path.display()),
        }
    }
    if status.problem.is_empty() {
        status.problem = "The song helper (yt-dlp) is not installed.".into();
    }
    status
}

/// The SHA-256 a sums file lists for `name`. Lines are `<64 hex digits>  <file name>`.
pub fn listed_sum(sums: &str, name: &str) -> Option<String> {
    sums.lines().find_map(|line| {
        let (hash, file) = line.trim().split_once(char::is_whitespace)?;
        let hash = hash.to_ascii_lowercase();
        (file.trim().trim_start_matches('*') == name && hash.len() == 64 && hash.bytes().all(|byte| byte.is_ascii_hexdigit())).then_some(hash)
    })
}

fn download(url: &str, limit: u64, cancel: Option<&AtomicBool>, on_progress: &dyn Fn(u64, Option<u64>)) -> Result<Vec<u8>> {
    let failed = |what: String| err("helper_download_failed", what, "Check your internet connection and try again. Nothing was installed.");
    let response = agent().get(url).call().map_err(|error| match error {
        ureq::Error::Status(code, _) => failed(format!("{url} answered with HTTP {code}.")),
        other => failed(format!("Could not reach {url}: {other}")),
    })?;
    let total = response.header("Content-Length").and_then(|text| text.parse::<u64>().ok());
    let mut reader = response.into_reader().take(limit + 1);
    let (mut bytes, mut block) = (Vec::new(), vec![0u8; 1 << 16]);
    loop {
        let count = reader.read(&mut block).map_err(|error| failed(format!("The download of {url} stopped: {error}")))?;
        if count == 0 {
            break;
        }
        if cancel.is_some_and(|flag| flag.load(std::sync::atomic::Ordering::SeqCst)) {
            return Err(err("cancelled", "Cancelled.", "Nothing was installed. Start again whenever you like."));
        }
        bytes.extend_from_slice(&block[..count]);
        on_progress(bytes.len() as u64, total);
    }
    if bytes.len() as u64 > limit {
        return Err(failed(format!("{url} is larger than a song helper should be.")));
    }
    Ok(bytes)
}

fn release_base(env: &Env) -> String {
    let custom = env.settings.ytdlp_release_base.trim();
    (if custom.is_empty() { RELEASE_BASE } else { custom }).trim_end_matches('/').to_string()
}

/// Download the helper for this system from the yt-dlp project's releases, check it against the
/// project's published SHA-256 sums, and keep it in the data folder. Called only after the user asked.
/// Run again, it replaces the copy with the current release: that is also how it is updated.
pub fn install(env: &Env, on_progress: &dyn Fn(&str)) -> Result<HelperStatus> {
    install_with(env, None, on_progress)
}

/// The stages `install_with` names through `on_progress`, in order. Other text it says is detail under the running one.
pub const INSTALL_STAGES: [&str; 3] = ["Getting the list of checksums", "Downloading the helper", "Checking that it runs"];

/// `install`, stoppable: a cancel during the download keeps nothing.
pub fn install_with(env: &Env, cancel: Option<&AtomicBool>, on_progress: &dyn Fn(&str)) -> Result<HelperStatus> {
    let asset = asset_name().ok_or_else(|| err("helper_unsupported", "The yt-dlp project publishes no program for this kind of computer.",
        "Install yt-dlp yourself and the app will find it, or add each song file yourself."))?;
    let base = release_base(env);
    on_progress("Getting the list of checksums");
    let sums = String::from_utf8_lossy(&download(&format!("{base}/{SUMS_FILE}"), MAX_SUMS, cancel, &|_, _| {})?).to_string();
    let wanted = listed_sum(&sums, asset).ok_or_else(|| err("helper_download_failed",
        format!("The release's checksum list does not name {asset}."), "Try again later. Nothing was installed."))?;
    on_progress("Downloading the helper");
    let last = std::cell::Cell::new(u64::MAX);
    let bytes = download(&format!("{base}/{asset}"), MAX_HELPER, cancel, &|have, total| {
        if let Some(total) = total.filter(|total| *total > 0) {
            let percent = have * 100 / total;
            if last.replace(percent) != percent {
                on_progress(&format!("{:.1} of {:.1} MB: {percent}%", have as f64 / 1048576.0, total as f64 / 1048576.0));
            }
        }
    })?;
    let got = sha256_bytes(&bytes);
    if got != wanted {
        return Err(err("helper_checksum", format!("The downloaded helper does not match the checksum its project published (got {got}, expected {wanted})."),
                       "It was thrown away. Try again; if it repeats, do not install it."));
    }
    let target = own_path(&env.data);
    std::fs::create_dir_all(target.parent().expect("a file in a folder")).map_err(|error| io("Could not create the tools folder", error))?;
    write_atomic(&target, &bytes)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&target, std::fs::Permissions::from_mode(0o755)).map_err(|error| io("Could not mark the helper as a program", error))?;
    }
    on_progress("Checking that it runs");
    let version = version_of(&target).ok_or_else(|| {
        let _ = std::fs::remove_file(&target);
        err("helper_broken", "The helper was downloaded and matches its checksum, but does not start on this computer.",
            "It was removed. Install yt-dlp another way (the app will find it), or add each song file yourself.")
    })?;
    Ok(HelperStatus { found: true, path: target.to_string_lossy().to_string(), version, managed: true, problem: String::new(), installable: true })
}

/// Bring the helper up to date. The app's own copy is fetched again; a copy the user installed is theirs to update.
pub fn update(env: &Env, on_progress: &dyn Fn(&str)) -> Result<HelperStatus> {
    update_with(env, None, on_progress)
}

pub fn update_with(env: &Env, cancel: Option<&AtomicBool>, on_progress: &dyn Fn(&str)) -> Result<HelperStatus> {
    let current = status(env);
    if current.found && !current.managed {
        return Err(err("helper_not_ours", format!("This yt-dlp ({}) was not installed by Gunkata.", current.path),
                       "Update it the way you installed it (for example \"brew upgrade yt-dlp\" or \"yt-dlp -U\"), then try again."));
    }
    install_with(env, cancel, on_progress)
}

/// Remove the copy the app installed. A yt-dlp the user installed themselves is never touched.
pub fn remove(env: &Env) -> Result<bool> {
    let own = own_path(&env.data);
    if !own.is_file() {
        return Ok(false);
    }
    std::fs::remove_file(&own).map_err(|error| io("Could not remove the helper", error))?;
    Ok(true)
}

// ---------------------------------------------------------------- the cache of fetched songs

fn cache_key(url: &str) -> String {
    sha256_bytes(url.as_bytes())[..20].to_string()
}

/// A song already fetched from `url`.
pub fn cached(data: &Path, url: &str) -> Option<PathBuf> {
    let key = cache_key(url);
    let mut found: Vec<PathBuf> = std::fs::read_dir(cache_dir(data)).ok()?.filter_map(|entry| entry.ok()).map(|entry| entry.path())
        .filter(|path| path.is_file() && path.file_stem().and_then(|stem| stem.to_str()) == Some(&key)
            && !matches!(path.extension().and_then(|extension| extension.to_str()), Some("part" | "ytdl" | "tmp")))
        .collect();
    found.sort();
    found.into_iter().next()
}

/// Forget the song fetched from `url`: it turned out to be the wrong recording.
pub fn forget(data: &Path, url: &str) {
    while let Some(path) = cached(data, url) {
        if std::fs::remove_file(&path).is_err() {
            break;
        }
    }
}

/// Bytes and files in the song cache.
pub fn cache_size(data: &Path) -> (u64, usize) {
    std::fs::read_dir(cache_dir(data)).map(|entries| entries.filter_map(|entry| entry.ok()).filter_map(|entry| entry.metadata().ok())
        .filter(|meta| meta.is_file()).fold((0, 0), |(bytes, files), meta| (bytes + meta.len(), files + 1))).unwrap_or((0, 0))
}

pub fn clear_cache(data: &Path) -> Result<()> {
    let folder = cache_dir(data);
    if folder.is_dir() {
        std::fs::remove_dir_all(&folder).map_err(|error| io("Could not clear the song cache", error))?;
    }
    Ok(())
}

// ---------------------------------------------------------------- fetching

#[cfg(unix)]
fn elevated() -> bool {
    extern "C" {
        fn geteuid() -> u32;
    }
    // SAFETY: geteuid takes no arguments, cannot fail and touches no memory.
    unsafe { geteuid() == 0 }
}

#[cfg(not(unix))]
fn elevated() -> bool {
    false
}

/// What the helper's complaint means for the person, as (code, message, hint).
///
/// `region_blocked`: the site will not play it in this country. `link_dead`: the link no longer leads to the recording. `helper_outdated`: the site changed and the
/// helper needs its update. `no_network`: this computer is offline. `no_audio_format`: the page has
/// no audio this app reads. Anything else is `fetch_failed` with the helper's own last line.
pub fn classify(output: &str) -> AppError {
    let text = output.to_lowercase();
    let has = |needles: &[&str]| needles.iter().any(|needle| text.contains(needle));
    let last = output.lines().rev().map(str::trim).find(|line| !line.is_empty()).unwrap_or("no reason given").to_string();
    if has(&["getaddrinfo", "name or service not known", "nodename nor servname", "temporary failure in name resolution", "network is unreachable",
             "timed out", "connection refused", "connection reset", "no route to host", "failed to resolve"]) {
        return err("no_network", "The song could not be fetched: this computer could not reach the site.",
                   "Check your internet connection and try again, or add the song file yourself.");
    }
    if has(&["requested format is not available", "no video formats found", "no formats found"]) {
        return err("no_audio_format", "The link has no audio this app can read.", "Add the song file yourself.");
    }
    // Before "not available": a video blocked in this country is not gone, and another upload may play here.
    if has(&["your country", "geo restrict", "geo-restrict", "georestrict", "not available in your region", "blocked it in your"]) {
        return err("region_blocked", "The video is not available in your country.",
                   "The same link can work elsewhere. Add the song file yourself.");
    }
    if has(&["video unavailable", "private video", "has been removed", "is not available", "no longer available", "http error 404", "http error 410",
             "unsupported url", "is not a valid url", "account associated with this video has been terminated", "does not exist", "been deleted"]) {
        return err("link_dead", "The link this level was built with no longer leads to the song.",
                   "Add the song file yourself, and report the broken link so it can be fixed.");
    }
    if has(&["sign in to confirm", "not a bot", "nsig", "unable to extract", "please report this issue", "outdated", "http error 403", "update yt-dlp", "signature extraction failed"]) {
        return err("helper_outdated", "The helper could not read the page. Sites change, and the helper has to be updated to follow them.",
                   "Update the helper and try again, or add the song file yourself.");
    }
    err("fetch_failed", format!("The helper could not fetch the song: {last}"), "Try again, or add the song file yourself.")
}

/// The arguments the helper is run with. Audio only, one item, into the cache, with no settings of the user's own.
pub fn arguments(url: &str, folder: &Path, key: &str) -> Vec<String> {
    let template = folder.join(format!("{key}.%(ext)s")).to_string_lossy().to_string();
    ["--ignore-config", "--no-playlist", "--no-warnings", "--format", FORMATS, "--max-filesize", MAX_SONG, "--match-filter", "!is_live",
     "--socket-timeout", "30", "--retries", "3", "--no-mtime", "--no-cache-dir", "--newline", "--progress",
     "--progress-template", &format!("download:{PROGRESS_MARK}%(progress._percent_str)s"), "--output", &template, "--", url]
        .iter().map(|part| part.to_string()).collect()
}

/// Save the audio at `url` into the cache with the helper, and return the file. A song already there is not fetched again.
pub fn fetch(env: &Env, url: &str, cancel: Option<&AtomicBool>, on_progress: &dyn Fn(&str)) -> Result<PathBuf> {
    if let Some(problem) = link_problem(url) {
        return Err(err("link_dead", format!("The level's link is not a usable address: {problem}."), "Add the song file yourself, and report the link."));
    }
    if let Some(found) = cached(&env.data, url) {
        return Ok(found);
    }
    let helper = status(env);
    if !helper.found {
        return Err(err("no_helper", helper.problem, "Install the helper, or add the song file yourself."));
    }
    if elevated() {
        return Err(err("helper_elevated", "Gunkata is running as an administrator, and it never runs the song helper that way.",
                       "Start Gunkata normally, or add the song file yourself."));
    }
    let folder = cache_dir(&env.data);
    std::fs::create_dir_all(&folder).map_err(|error| io("Could not create the song cache", error))?;
    let key = cache_key(url);
    let mut command = platform::command(Path::new(&helper.path));
    command.args(arguments(url, &folder, &key));
    let said = |line: &str| {
        if let Some(percent) = line.trim().strip_prefix(PROGRESS_MARK) {
            on_progress(&format!("Fetching the song: {}", percent.trim()));
        }
    };
    let leftovers = || {
        for entry in std::fs::read_dir(&folder).into_iter().flatten().flatten() {
            if entry.file_name().to_string_lossy().starts_with(&key) {
                let _ = std::fs::remove_file(entry.path());
            }
        }
    };
    let output = proc::run(&mut command, Limits { timeout: Some(Duration::from_secs(900)), cancel, on_line: Some(&said), on_tick: None }).map_err(|error| {
        // Cancelled or stopped: the part of the song that had arrived is not kept.
        leftovers();
        match error.code.as_str() {
            "timeout" => err("no_network", "Fetching the song took too long and was stopped.", "Check your internet connection and try again, or add the song file yourself."),
            _ => error,
        }
    })?;
    if !output.ok {
        leftovers();
        return Err(classify(&format!("{}\n{}", output.stdout, output.stderr)));
    }
    match cached(&env.data, url) {
        Some(found) if std::fs::metadata(&found).map(|meta| meta.len() > 0).unwrap_or(false) => Ok(found),
        _ => {
            leftovers();
            // The helper leaves quietly when the file is over the size limit or the item is a live stream.
            Err(err("no_audio_format", "The link gave no song: it is a live stream, far too large, or has no audio this app can read.", "Add the song file yourself."))
        }
    }
}

/// The hash of the helper in use, for the Settings page.
pub fn helper_sha256(status: &HelperStatus) -> Option<String> {
    status.found.then(|| sha256_file(Path::new(&status.path)).ok()).flatten()
}
