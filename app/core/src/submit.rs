//! "Submit a level": a built level becomes one file to attach to an issue on the index repository.
//!
//! The level is packed without its audio and without the game's data by the share helper (the frozen
//! `tools/share_level.py`: one implementation of the format, not two), checked by the same helper's
//! `validate --strict`, and zipped as `<slug>.gunkata-submission.zip`. The app computes the audio
//! fingerprint itself, since the helper carries no audio decoder. Nothing is uploaded: the person
//! attaches the file in their browser, signed in as themselves. The app holds no GitHub token.
use crate::audio::decode::decode_file;
use crate::audio::fingerprint::{self, SR};
use crate::audio::levelzip::{self, Entry};
use crate::audio::resample::resample;
use crate::audio::vorbis;
use crate::error::{err, io, AppError, Result};
use crate::library::link_problem;
use crate::packs::PackRef;
use crate::platform;
use crate::proc::{self, Limits};
use crate::sequences;
use crate::settings::write_atomic;
use crate::Env;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use std::sync::atomic::AtomicBool;
use std::time::Duration;

/// The rules tools/share_level.py enforces on hosted audio.
pub const MAX_AUDIO_BYTES: usize = 12 * 1024 * 1024;
pub const MAX_AUDIO_BITS_PER_SECOND: f64 = 192_000.0;
pub const LICENCES: [&str; 11] = ["own work", "permission", "CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "CC-BY-SA-3.0", "CC-BY-SA-4.0",
                                  "CC-BY-NC-3.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-3.0", "CC-BY-NC-SA-4.0"];
pub const ISSUE_TEMPLATE: &str = "level-submission.yml";
/// The two answers of the issue form's `audio_declaration` field, as the form's own help text spells them.
/// The form now asks this as an optional two-option choice, which GitHub does not fill from the address: the
/// value sent here is ignored there, and the library's automatic check reads the answer from the file.
pub const AUDIO_NOT_INCLUDED: &str = "No audio in the file (players fetch it from the link)";
pub const AUDIO_INCLUDED: &str = "Audio included, I have the right to share it";

/// What the person filled in on the Submit page.
#[derive(Debug, Clone, Deserialize, Default)]
#[serde(default)]
pub struct Draft {
    /// The built level, with its song inside.
    pub level_zip: PathBuf,
    pub source_url: String,
    pub start_offset_hint: Option<f64>,
    /// Other uploads of the same recording, tried in order when `source_url` does not give it (blocked in a
    /// country, taken down). Each "URL" or "URL SECONDS" (that upload's start-offset hint). At most five.
    pub backup_urls: Vec<String>,
    /// Which release of the song the level was charted to, in a few words (an album, a year). Optional.
    pub release_note: String,
    pub song_title: String,
    pub artist: String,
    pub mapper: String,
    pub description: String,
    pub tags: Vec<String>,
    /// The submitter declares the right to share the audio, and it travels with the level.
    pub include_audio: bool,
    pub licence: String,
    pub licence_note: String,
    /// The level's own version, three numbers. Empty: 1.0.0.
    pub level_version: String,
    /// The pull request on the Gunkata repository that adds what this level needs from the mod kit. Empty: none.
    pub kit_pull_request: String,
}

#[derive(Debug, Clone, Serialize, Default, PartialEq)]
pub struct Problem {
    pub code: String,
    pub message: String,
}

#[derive(Debug, Clone, Serialize, Default)]
pub struct Submission {
    /// The level passed every check and the submission file was written.
    pub ok: bool,
    pub slug: String,
    pub title: String,
    /// The packed folder, kept so the person can look at what would be sent.
    pub folder: String,
    /// `<slug>.gunkata-submission.zip`; empty when the checks failed.
    pub file: String,
    pub problems: Vec<Problem>,
    /// The new-issue page on the index repository, with the form filled in.
    pub issue_url: String,
    pub previews: u64,
}

/// What the level file says about itself, to fill the form before the person types.
#[derive(Debug, Clone, Serialize, Default)]
pub struct Described {
    pub title: String,
    pub song_title: String,
    pub artist: String,
    pub mapper: String,
    pub description: String,
    pub seconds: f64,
    /// The kit features the level uses. Never empty: a stock-game level is refused.
    pub requires: Vec<String>,
    /// The enemy packs the level says it needs (its `gunkata.pw_meta`), the kit's own included.
    pub packs: Vec<PackRef>,
    /// The folder beside the ZIP that holds the level's own packs (`Name.packs`), and whether every one is in it.
    pub packs_dir: String,
    pub packs_found: bool,
    /// The level uses something neither Gunkata nor its own packs provide: only then is a change to the kit
    /// (and the "Kit pull request link" field) called for.
    pub needs_kit_change: bool,
}

/// The features a level may use without bringing anything: the kit's own, as known_builds.json lists them.
fn kit_features() -> Vec<String> {
    crate::modkit::kit_features()
}

/// What a level needs that packs cannot express and this Gunkata does not have.
pub fn beyond_packs(requires: &[String], packs: &[PackRef]) -> Vec<String> {
    let kit = kit_features();
    crate::packs::beyond(requires, packs).into_iter().filter(|feature| !kit.contains(feature) && !feature.starts_with("material:")).collect()
}

/// The folder a level's own packs are kept in, beside its ZIP: `Name.zip` -> `Name.packs`.
pub fn packs_dir(level_zip: &Path) -> PathBuf {
    level_zip.with_extension("packs")
}

fn not_a_level(why: &str) -> AppError {
    err("not_a_level", format!("This is not a built Pistol Whip level: {why}."), "Choose the ZIP the level builder wrote, the one with the song in it.")
}

/// A built level as read from its ZIP. Shared with "My levels" (`crate::mine`), which takes stock levels too.
pub(crate) struct Opened {
    pub(crate) level: serde_json::Value,
    pub(crate) song: Vec<u8>,
    has_sequences: bool,
    /// Kit features the level uses, found the way `tools/share_level.py` finds them.
    pub(crate) requires: Vec<String>,
    pub(crate) packs: Vec<PackRef>,
}

/// The library and this app carry Gunkata (mod-kit) levels only. A level that uses nothing the kit adds is
/// refused when it is chosen, with the reason and the way to rebuild it.
fn stock_level() -> AppError {
    err("stock_level", "This is a stock-game level, and the library only takes Gunkata levels.",
        "It uses nothing Gunkata adds to the game (its enemies, colours or hidden obstacles), so it is a plain remix: players can already make and share those with the game's own tools. \
         To submit it, rebuild it as a Gunkata level: run the builder without --stock (python3 -m gunkata cinematic OUT.zip --track KEY --audio SONG), with the level using at least one kit feature, and choose that ZIP. No file was made.")
}

fn open(level_zip: &Path) -> Result<Opened> {
    let bytes = std::fs::read(level_zip).map_err(|error| io(&format!("Could not read {}", level_zip.display()), error))?;
    let entries = levelzip::read(&bytes).map_err(|_| not_a_level("it is not a ZIP this app can read"))?;
    opened_from(&entries, true)
}

/// Read a level from the entries of its ZIP. `refuse_stock`: a level that uses nothing the kit adds is refused
/// (`stock_level`), as the Submit page does; "My levels" takes it.
pub(crate) fn opened_from(entries: &[Entry], refuse_stock: bool) -> Result<Opened> {
    let find = |name: &str| entries.iter().find(|entry| entry.name == name);
    let text = find("level.pw").ok_or_else(|| not_a_level("it has no level.pw"))?.content()?;
    let level: serde_json::Value = serde_json::from_str(String::from_utf8_lossy(&text).trim_start_matches('\u{feff}')).map_err(|_| not_a_level("level.pw is not JSON"))?;
    let song_name = level["songLocation"].as_str().filter(|name| !name.is_empty()).unwrap_or("song.ogg");
    let song = find(song_name).ok_or_else(|| err("no_audio", format!("This ZIP has no {song_name}. It looks like a level that was already packed for sharing."),
        "Choose the built level, the one with the song in it."))?.content()?;
    let mut has_sequences = false;
    for entry in entries.iter().filter(|entry| entry.name.ends_with(sequences::SUFFIX)) {
        let parsed: serde_json::Value = serde_json::from_slice(&entry.content()?).unwrap_or_default();
        has_sequences |= parsed["sequences"].as_array().is_some_and(|list| !list.is_empty());
    }
    let mut requires = crate::device::requires_from_level(&level);
    for family in ["Flat", "Paint"] {
        let material = format!("(DoNotEdit)LiveMat_{family}_");
        for entry in entries.iter().filter(|entry| entry.name.ends_with(".pw_art")) {
            if String::from_utf8_lossy(&entry.content()?).contains(&material) {
                requires.push(format!("materials:{family}"));
                break;
            }
        }
    }
    if requires.is_empty() && refuse_stock {
        return Err(stock_level());
    }
    // The packs the builder recorded (gunkata.pw_meta, "requires.packs"). Their files are beside the ZIP, never in it.
    let mut packs: Vec<PackRef> = match find("gunkata.pw_meta") {
        Some(entry) => serde_json::from_slice::<serde_json::Value>(&entry.content()?).ok()
            .and_then(|meta| serde_json::from_value(meta["requires"]["packs"].clone()).ok()).unwrap_or_default(),
        None => Vec::new(),
    };
    crate::packs::mark(&mut packs);
    Ok(Opened { level, song, has_sequences, requires, packs })
}

/// Read the names a built level carries, for the form.
pub fn describe(level_zip: &Path) -> Result<Described> {
    Ok(described_from(&open(level_zip)?, level_zip))
}

/// What a level read from `level_zip` says about itself (its packs folder is looked for beside that file).
pub(crate) fn described_from(opened: &Opened, level_zip: &Path) -> Described {
    let text = |key: &str| opened.level[key].as_str().unwrap_or("").to_string();
    let title = if text("sceneDisplayName").is_empty() { level_zip.file_stem().map(|stem| stem.to_string_lossy().to_string()).unwrap_or_default() } else { text("sceneDisplayName") };
    let song_title = title.split_once(" - ").map_or(title.clone(), |(song, _)| song.trim().to_string());
    let seconds = vorbis::ogg_info(&opened.song).map(|info| info.seconds).unwrap_or(0.0);
    let dir = packs_dir(level_zip);
    let own = crate::packs::needed(&opened.packs);
    let packs_found = own.iter().all(|pack| crate::device::safe_name(&pack.id).is_ok_and(|id| dir.join(id).join("pack.json").is_file()));
    Described { title, song_title, artist: text("songArtist"), mapper: text("mapper"), description: text("description"), seconds,
                needs_kit_change: !beyond_packs(&opened.requires, &opened.packs).is_empty(), requires: opened.requires.clone(),
                packs: opened.packs.clone(), packs_dir: dir.to_string_lossy().to_string(), packs_found }
}

/// The share helper: the one named in Settings (tests, development), else the one inside the app.
pub fn helper(env: &Env) -> Result<PathBuf> {
    let custom = env.settings.share_helper.trim();
    let found = if custom.is_empty() { platform::bundled_share_helper() } else { Some(PathBuf::from(custom)).filter(|path| path.is_file()) };
    found.ok_or_else(|| err("no_share_helper", "The part of the app that packs and checks levels is missing.", "Download the app again."))
}

/// Run the share helper and return (exit ok, the JSON object it printed last).
fn run_helper(env: &Env, args: &[&std::ffi::OsStr], cancel: Option<&AtomicBool>) -> Result<(bool, serde_json::Value)> {
    let mut command = platform::command(&helper(env)?);
    command.args(args);
    let output = proc::run(&mut command, Limits { timeout: Some(Duration::from_secs(1800)), cancel, on_line: None, on_tick: None })?;
    let answer = output.stdout.lines().rev().find_map(|line| serde_json::from_str::<serde_json::Value>(line).ok().filter(|value| value.is_object()));
    match answer {
        Some(value) => Ok((output.ok, value)),
        None => Err(err("share_helper_failed", format!("The level could not be packed: {}", output.last_line()), "Try again; if it repeats, download the app again.")),
    }
}

/// The level's own audio as it may be hosted: unchanged when it is within the limits, otherwise encoded again, smaller.
fn hosted_audio(song: &[u8], cancel: Option<&AtomicBool>, work: &Path) -> Result<Vec<u8>> {
    let within = |bytes: &[u8]| vorbis::ogg_info(bytes).map(|info| bytes.len() <= MAX_AUDIO_BYTES
        && bytes.len() as f64 * 8.0 / info.seconds.max(0.001) <= MAX_AUDIO_BITS_PER_SECOND).unwrap_or(false);
    if within(song) {
        return Ok(song.to_vec());
    }
    let file = work.join("song.ogg");
    let decoded = decode_file(&file)?;
    let stereo = decoded.stereo();
    for quality in [0.4f32, 0.2, 0.0] {
        let smaller = vorbis::encode_at(&stereo, 2, decoded.rate, quality, cancel)?;
        if within(&smaller) {
            return Ok(smaller);
        }
    }
    Err(err("audio_too_large", "The song is too long to be hosted with the level, even at the lowest quality the index accepts.",
            "Submit the level without its audio; players fetch it from the link."))
}

fn check_draft(draft: &Draft) -> Result<()> {
    if !draft.level_zip.is_file() {
        return Err(err("no_level", "Choose the built level (.zip) first.", ""));
    }
    if let Some(problem) = link_problem(draft.source_url.trim()) {
        return Err(err("bad_source", format!("The link to the recording is not usable: {problem}."),
                       "Paste the https address where the exact recording you charted to can be found. Normally that is its YouTube page."));
    }
    backup_problem(draft)?;
    if draft.release_note.trim().chars().count() > 200 || draft.release_note.chars().any(char::is_control) {
        return Err(err("bad_release", "The release note is too long or holds a line break.", "Say in a few words which release you charted to (an album, a year, \"radio edit\"), or leave it empty."));
    }
    if let Some(problem) = kit_pull_request_problem(draft.kit_pull_request.trim()) {
        return Err(err("bad_kit_pull_request", format!("The kit pull request link is not usable: {problem}."),
                       "Paste the address of the pull request, like https://github.com/GunkataMod/gunkata/pull/12, or leave the field empty."));
    }
    if draft.include_audio {
        if !LICENCES.contains(&draft.licence.as_str()) {
            return Err(err("bad_audio_licence", "Say why you may share the audio.", "Choose one of the listed reasons, or leave the audio out."));
        }
        if draft.licence_note.trim().chars().count() < 20 {
            return Err(err("bad_audio_licence", "Say in a sentence why you may share this recording.",
                           "For example: \"I wrote and recorded this piece myself.\" Or leave the audio out."));
        }
    }
    Ok(())
}

/// The backup links, each checked like the primary: https, a proper host, no repeats, at most five. A number after
/// a space is that upload's start-offset hint.
fn backup_problem(draft: &Draft) -> Result<()> {
    let links: Vec<&str> = draft.backup_urls.iter().map(|line| line.trim()).filter(|line| !line.is_empty()).collect();
    let hint = "One link per line: another upload of the exact recording you charted to, for players the first link does not play for. A number after a space says where the music starts in it.";
    if links.len() > crate::library::MAX_BACKUP_SOURCES {
        return Err(err("bad_source", format!("There are {} backup links; at most {} are kept.", links.len(), crate::library::MAX_BACKUP_SOURCES), hint));
    }
    let mut seen = vec![draft.source_url.trim().to_string()];
    for (number, line) in links.iter().enumerate() {
        let mut parts = line.split_whitespace();
        let url = parts.next().unwrap_or("");
        let offset = parts.next();
        if parts.next().is_some() || offset.is_some_and(|text| !text.parse::<f64>().is_ok_and(|value| value.is_finite() && value.abs() <= 600.0)) {
            return Err(err("bad_source", format!("Backup link {} is not a link, or a link and a number of seconds.", number + 1), hint));
        }
        if let Some(problem) = link_problem(url) {
            return Err(err("bad_source", format!("Backup link {} is not usable: {problem}.", number + 1), hint));
        }
        if seen.iter().any(|known| known == url) {
            return Err(err("bad_source", format!("Backup link {} repeats a link already given.", number + 1), hint));
        }
        seen.push(url.to_string());
    }
    Ok(())
}

/// Why `url` is not the address of a pull request on GitHub (`https://github.com/<owner>/<name>/pull/<number>`),
/// or None. Empty is fine: most levels need no change to the kit.
pub fn kit_pull_request_problem(url: &str) -> Option<&'static str> {
    if url.is_empty() {
        return None;
    }
    let Some(rest) = url.strip_prefix("https://github.com/") else { return Some("it does not start with https://github.com/") };
    let parts: Vec<&str> = rest.split('/').collect();
    let name = |part: &str| !part.is_empty() && part.len() <= 100 && part.bytes().all(|byte| byte.is_ascii_alphanumeric() || b"-_.".contains(&byte));
    let number = |part: &str| !part.is_empty() && part.len() <= 9 && !part.starts_with('0') && part.bytes().all(|byte| byte.is_ascii_digit());
    if parts.len() != 4 || !name(parts[0]) || !name(parts[1]) || parts[2] != "pull" || !number(parts[3]) {
        return Some("it is not the address of a pull request (https://github.com/owner/name/pull/number)");
    }
    None
}

fn percent(text: &str) -> String {
    text.bytes().map(|byte| match byte {
        b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => (byte as char).to_string(),
        other => format!("%{other:02X}"),
    }).collect()
}

fn clip(text: &str, limit: usize) -> String {
    text.chars().take(limit).collect()
}

/// The longest address `issue_url` makes: within what the app's opener takes (`library::MAX_BROWSER_LINK`)
/// and what GitHub answers.
pub const MAX_ISSUE_URL: usize = 6000;

/// The new-issue page of the index repository with the "Level submission" form filled in. The person
/// attaches the submission file there themselves and presses the button. A long description is cut
/// shorter until the address fits; the whole description is in the manifest either way.
pub fn issue_url(repository: &str, title: &str, draft: &Draft) -> String {
    let mut description = 1500;
    loop {
        let url = issue_url_with(repository, title, draft, description);
        if url.len() <= MAX_ISSUE_URL || description == 0 {
            return url;
        }
        description /= 2;
    }
}

fn issue_url_with(repository: &str, title: &str, draft: &Draft, description: usize) -> String {
    let backups: Vec<&str> = draft.backup_urls.iter().map(|line| line.trim()).filter(|line| !line.is_empty()).collect();
    let fields: [(&str, String); 12] = [
        ("template", ISSUE_TEMPLATE.to_string()),
        ("title", format!("Submission: {}", clip(title, 120))),
        ("level_title", clip(title, 120)),
        ("song_title", clip(&draft.song_title, 120)),
        ("artist", clip(&draft.artist, 120)),
        ("mapper", clip(&draft.mapper, 120)),
        ("source_url", draft.source_url.trim().to_string()),
        ("backup_urls", clip(&backups.join("\n"), 2000)),
        ("description", clip(&draft.description, description)),
        ("tags", clip(&draft.tags.join(", "), 200)),
        ("audio_declaration", if draft.include_audio { AUDIO_INCLUDED } else { AUDIO_NOT_INCLUDED }.to_string()),
        ("kit_pull_request", draft.kit_pull_request.trim().to_string()),
    ];
    let mut query: Vec<String> = fields.iter().filter(|(_, value)| !value.is_empty()).map(|(name, value)| format!("{name}={}", percent(value))).collect();
    if draft.include_audio {
        query.push(format!("licence={}", percent(&format!("{}: {}", draft.licence, clip(draft.licence_note.trim(), 400)))));
    }
    format!("https://github.com/{repository}/issues/new?{}", query.join("&"))
}

/// The page that lists open submissions, for a repository name that is safe to put in an address.
pub fn repository_ok(repository: &str) -> bool {
    let mut parts = repository.split('/');
    let name = |part: Option<&str>| part.is_some_and(|part| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_alphanumeric() || b"-_.".contains(&byte)));
    name(parts.next()) && name(parts.next()) && parts.next().is_none()
}

/// Every file under `folder`, as paths with forward slashes: the packed level's files, and its packs in `packs/<id>/`.
fn files_under(folder: &Path, prefix: &str, depth: usize, names: &mut Vec<String>) -> Result<()> {
    for entry in std::fs::read_dir(folder).map_err(|error| io("Could not read the packed level", error))?.filter_map(|entry| entry.ok()) {
        let name = format!("{prefix}{}", entry.file_name().to_string_lossy());
        let kind = entry.file_type().map_err(|error| io("Could not read the packed level", error))?;
        if kind.is_file() {
            names.push(name);
        } else if kind.is_dir() && depth < 4 && (depth > 0 || name == "packs") {
            files_under(&entry.path(), &format!("{name}/"), depth + 1, names)?;
        }
    }
    Ok(())
}

/// What the checks say about a level's packs, in words for the person who made the level. None: not about packs.
pub fn pack_problem(code: &str, message: &str) -> Option<(String, String)> {
    let (plain, hint) = match code {
        "missing_pack" => ("The level's enemy pack is not beside the ZIP.",
                           "The builder writes it next to the level: for \"Name.zip\" the folder \"Name.packs\". Keep the two together (or build the level again) and choose the ZIP again."),
        "bad_pack" => ("The level's enemy pack is not one Gunkata can use.",
                       "Build the pack again with the builder (python3 -m gunkata pack build) and check it (python3 -m gunkata pack validate); then build the level again."),
        "pack_mismatch" => ("The enemy pack beside the ZIP is not the one this level was built with.",
                            "Build the level again, so that the ZIP and its \"Name.packs\" folder belong together."),
        "pack_validator_unavailable" => ("This copy of the app cannot check enemy packs.", "Download the app again."),
        "pack_collision" => ("The library already has enemies with this name, or this pack in another version.",
                             "Give your pack and its enemy set a name of their own (or use exactly the pack that is in the library), then build the level again."),
        "unexpected_pack_file" => ("The enemy pack holds a file that does not belong in a pack.",
                                   "A pack is pack.json and the mesh files it lists, nothing else. Build the pack again with the builder."),
        "executable_in_pack" => ("The enemy pack holds a program. A pack is data only.", "Remove it: build the pack again with the builder."),
        "packs_too_large" => ("The level's enemy packs are too large.", "A level may bring at most 4 packs and 8 MB of them. Use fewer triangles or fewer packs."),
        _ => return None,
    };
    Some((plain.to_string(), format!("{hint} (The check said: {})", message.trim())))
}

/// `folder` as a ZIP whose one top folder is the slug: the submission file.
fn zip_folder(folder: &Path, slug: &str) -> Result<Vec<u8>> {
    let mut names = Vec::new();
    files_under(folder, "", 0, &mut names)?;
    names.sort();
    let mut entries = Vec::new();
    for name in names {
        let content = std::fs::read(folder.join(&name)).map_err(|error| io(&format!("Could not read {name}"), error))?;
        // Stored: the level ZIP, the images and the audio are already compressed; the manifest is small.
        entries.push(Entry::new(&format!("{slug}/{name}"), &content, if name.ends_with(".json") { 8 } else { 0 }));
    }
    Ok(levelzip::write(&entries))
}

/// The stages `prepare` names through `on_progress`, in order ("Preparing the audio" only when audio is included).
pub const STAGES: [&str; 6] = ["Reading the level", "Listening to the song", "Preparing the audio",
                               "Packing the level and drawing its preview pictures", "Checking the level", "Writing the submission file"];

/// Pack, check and wrap a level for submission. The packed folder is kept under `submissions/` in the data
/// folder; the submission file goes to the person's Downloads folder, where they will look for it (or beside
/// the packed folder if that one cannot be written to).
pub fn prepare(env: &Env, draft: &Draft, cancel: Option<&AtomicBool>, on_progress: &dyn Fn(&str)) -> Result<Submission> {
    check_draft(draft)?;
    if !repository_ok(env.settings.repository()) {
        return Err(err("bad_repository", "The index repository named in Settings is not \"owner/name\".", "Correct it on the Settings page."));
    }
    on_progress("Reading the level");
    let opened = open(&draft.level_zip)?;
    let root = env.data.join("submissions");
    let work = root.join("work");
    let _ = std::fs::remove_dir_all(&work);
    std::fs::create_dir_all(&work).map_err(|error| io("Could not create the submissions folder", error))?;
    let result = (|| {
        std::fs::write(work.join("song.ogg"), &opened.song).map_err(|error| io("Could not write a scratch file", error))?;
        on_progress("Listening to the song");
        let decoded = decode_file(&work.join("song.ogg"))?;
        let print = fingerprint::fingerprint(&resample(&decoded.mono(), 1, decoded.rate, SR))?;
        drop(decoded);
        let print_file = work.join("fingerprint.json");
        std::fs::write(&print_file, serde_json::to_vec(&print).expect("a fingerprint serialises")).map_err(|error| io("Could not write a scratch file", error))?;
        let cache = sequences::any_cache_path(&env.data);
        if opened.has_sequences && !cache.is_file() {
            return Err(err("no_sequences", "The app has not read the enemy movements from your game yet, and it needs them to check that this level uses only the game's own.",
                           if crate::steam::supported() { "Install any level from the Library once, to your headset or to Pistol Whip on Steam. The app reads them then." }
                           else { "Send any level to your headset once (Library page). The app reads them then." }));
        }
        let packs = work.join("packs");
        let mut args: Vec<std::ffi::OsString> = vec!["pack".into(), draft.level_zip.clone().into(), packs.clone().into(), "--json".into(), "--overwrite".into(),
            "--index".into(), "--fingerprint".into(), print_file.into(), "--sequences".into(), cache.into(), "--source-url".into(), draft.source_url.trim().into()];
        let mut option = |name: &str, value: &str| {
            if !value.trim().is_empty() {
                args.push(name.into());
                args.push(value.trim().into());
            }
        };
        option("--song-title", &draft.song_title);
        option("--artist", &draft.artist);
        option("--mapper", &draft.mapper);
        option("--description", &draft.description);
        option("--level-version", &draft.level_version);
        option("--release-note", &draft.release_note);
        for backup in draft.backup_urls.iter().filter(|line| !line.trim().is_empty()) {
            option("--backup-url", backup);
        }
        for tag in &draft.tags {
            option("--tag", tag);
        }
        if let Some(hint) = draft.start_offset_hint.filter(|hint| hint.is_finite() && *hint != 0.0) {
            args.push("--start-offset-hint".into());
            args.push(format!("{hint}").into());
        }
        if draft.include_audio {
            on_progress("Preparing the audio");
            let hosted = work.join("audio.ogg");
            std::fs::write(&hosted, hosted_audio(&opened.song, cancel, &work)?).map_err(|error| io("Could not write a scratch file", error))?;
            args.extend(["--include-audio".into(), "--audio-file".into(), hosted.into(), "--licence".into(), draft.licence.clone().into(),
                         "--licence-note".into(), draft.licence_note.trim().into()]);
        }
        on_progress("Packing the level and drawing its preview pictures");
        let borrowed: Vec<&std::ffi::OsStr> = args.iter().map(|arg| arg.as_os_str()).collect();
        let (ok, packed) = run_helper(env, &borrowed, cancel)?;
        if !ok || packed["ok"] != true {
            if packed["code"] == "stock_level" {
                return Err(stock_level());
            }
            let code = packed["code"].as_str().unwrap_or("");
            if let Some((plain, hint)) = pack_problem(code, packed["message"].as_str().unwrap_or("")) {
                return Err(err(code, plain, format!("{hint} No file was made.")));
            }
            return Err(err(packed["code"].as_str().unwrap_or("share_helper_failed"), packed["message"].as_str().unwrap_or("The level could not be packed.").to_string(), ""));
        }
        let slug = crate::device::safe_name(packed["slug"].as_str().unwrap_or(""))?.to_string();
        let folder = packs.join(&slug);
        on_progress("Checking the level");
        // With the library at hand, names that are taken there (a pack id, an enemy set) are refused here, not after submitting.
        let index = crate::library::parse_source(env.library_source()).ok()
            .and_then(|source| crate::library::local_index(&source, &env.data.join("library-cache"))).filter(|_| !opened.packs.is_empty());
        let mut check: Vec<&std::ffi::OsStr> = vec!["validate".as_ref(), "--strict".as_ref(), "--json".as_ref()];
        if let Some(index) = &index {
            check.push("--index".as_ref());
            check.push(index.as_os_str());
        }
        check.push(folder.as_os_str());
        let (_, report) = run_helper(env, &check, cancel)?;
        let list = |value: &serde_json::Value| value.as_array().map(|problems| problems.iter().map(|problem| {
            let (code, message) = (problem["code"].as_str().unwrap_or(""), problem["message"].as_str().unwrap_or(""));
            Problem { code: code.to_string(), message: pack_problem(code, message).map(|(plain, hint)| format!("{plain} {hint}")).unwrap_or_else(|| message.to_string()) }
        }).collect::<Vec<_>>()).unwrap_or_default();
        let mut problems = list(&report["problems"]);
        problems.extend(list(&report["levels"][0]["problems"]));
        let passed = report["ok"] == true && problems.is_empty();
        if !passed && problems.is_empty() {
            problems.push(Problem { code: "unknown".into(), message: "The check failed without saying why.".into() });
        }
        let title = packed["title"].as_str().unwrap_or(&slug).to_string();
        // The packed folder is kept under its own name, so the person can look at what would be sent.
        let kept = root.join(&slug);
        let _ = std::fs::remove_dir_all(&kept);
        std::fs::rename(&folder, &kept).map_err(|error| io("Could not keep the packed level", error))?;
        let mut submission = Submission { ok: passed, slug: slug.clone(), title: title.clone(), folder: kept.to_string_lossy().to_string(), problems,
                                          previews: packed["previews"].as_u64().unwrap_or(0), ..Default::default() };
        if passed {
            on_progress("Writing the submission file");
            let name = format!("{slug}{}", platform::SUBMISSION_SUFFIX);
            let bytes = zip_folder(&kept, &slug)?;
            let _ = std::fs::create_dir_all(&env.downloads);
            let mut file = env.downloads.join(&name);
            if write_atomic(&file, &bytes).is_err() {
                file = root.join(&name);
                write_atomic(&file, &bytes)?;
            }
            submission.file = file.to_string_lossy().to_string();
            submission.issue_url = issue_url(env.settings.repository(), &title, draft);
        }
        Ok(submission)
    })();
    let _ = std::fs::remove_dir_all(&work);
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_submission_file_carries_the_levels_packs_and_their_pictures_and_nothing_else_from_below() {
        let dir = std::env::temp_dir().join(format!("gunkata-submit-zip-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(dir.join("packs/test.sentinels/meshes")).unwrap();
        std::fs::create_dir_all(dir.join("stray/deep")).unwrap();
        for name in ["manifest.json", "level.gunkata.zip", "cover.png", "pack-test.sentinels.png", "packs/test.sentinels/pack.json",
                     "packs/test.sentinels/meshes/body.mesh", "stray/deep/x.bin"] {
            std::fs::write(dir.join(name), name.as_bytes()).unwrap();
        }
        let names: Vec<String> = levelzip::read(&zip_folder(&dir, "my-level").unwrap()).unwrap().into_iter().map(|entry| entry.name).collect();
        assert_eq!(names, ["my-level/cover.png", "my-level/level.gunkata.zip", "my-level/manifest.json", "my-level/pack-test.sentinels.png",
                           "my-level/packs/test.sentinels/meshes/body.mesh", "my-level/packs/test.sentinels/pack.json"]);
        let _ = std::fs::remove_dir_all(&dir);
    }
}
