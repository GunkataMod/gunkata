//! The maintainer's queue, read from the library repository on GitHub, and the one line that accepts or rejects.
//!
//! The library's intake (docs/sharing.md, "The maintainer's side"; docs/index-repo/tools/intake.py) checks every
//! submission by itself: one comment by the bot whose first line is the marker
//! `<!-- gunkata-intake sha256=<64 hex> ok=1 [replace=1] -->`, and a label, `ready-to-play`, `needs-fixes` or
//! `needs-maintainer`. The maintainer plays the file and comments `/accept <first 16 hex>` (with ` replace` for a
//! `needs-maintainer` one) or `/reject <reason>`; a workflow does the rest and replies.
//!
//! This module reads that state (`queue`), downloads the attachment by the intake's own host rules and refuses a
//! file whose sha256 is not the checked one (`fetch`), writes it as a review folder that the ordinary install reads
//! (`review::read`), and composes and posts the command (`post`). Posting goes through the maintainer's own GitHub
//! CLI (`gh`), only after they agreed in this session; the app never sees or keeps a token. Without it the page
//! shows the line to copy. Reads go through `gh` once agreed, else through GitHub's public API without a token.
//!
//! What a stranger wrote (titles, logins, reasons, the bot's text about them) is data: the window shows it as text.
use crate::audio::levelzip;
use crate::error::{err, io, AppError, Result};
use crate::hashing::sha256_bytes;
use crate::review;
use serde::Serialize;
use serde_json::Value;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

pub const SUBMISSION: &str = "submission";
pub const READY: &str = "ready-to-play";
pub const NEEDS_FIXES: &str = "needs-fixes";
pub const NEEDS_MAINTAINER: &str = "needs-maintainer";
/// Who the workflows comment as, in the REST API.
pub const BOT: &str = "github-actions[bot]";
pub const MARKER: &str = "<!-- gunkata-intake sha256=";
pub const ACCEPT_PREFIX: usize = 16;
/// As review.py and intake.py: GitHub itself takes ZIP attachments up to 25 MB.
pub const MAX_DOWNLOAD_BYTES: usize = 32 << 20;
pub const MAX_UNPACKED_BYTES: u64 = 32 << 20;
pub const MAX_ENTRIES: usize = 16 + 4 * 65;
pub const MAX_REDIRECTS: usize = 3;
pub const ATTACHMENT_HOST: &str = "github.com";
pub const DOWNLOAD_HOSTS: [&str; 2] = ["github.com", "objects.githubusercontent.com"];
/// The longest reason the app posts. The workflow quotes at most 1500 characters of it.
pub const MAX_REASON: usize = 1000;
/// How long Accept and Reject stay off after a command, when no reply comes.
pub const PENDING_SECONDS: u64 = 600;
pub const SUFFIX: &str = ".gunkata-submission.zip";

/// At most `limit` characters, with an ellipsis when cut.
pub fn clip(text: &str, limit: usize) -> String {
    if text.chars().count() <= limit { text.to_string() } else { text.chars().take(limit.saturating_sub(1)).collect::<String>() + "\u{2026}" }
}

/// YYYY-MM-DD of a Unix time, in UTC.
pub fn date(seconds: u64) -> String {
    let days = (seconds / 86_400) as i64 + 719_468;
    let era = days.div_euclid(146_097);
    let day_of_era = days - era * 146_097;
    let year_of_era = (day_of_era - day_of_era / 1460 + day_of_era / 36_524 - day_of_era / 146_096) / 365;
    let day_of_year = day_of_era - (365 * year_of_era + year_of_era / 4 - year_of_era / 100);
    let month_index = (5 * day_of_year + 2) / 153;
    let day = day_of_year - (153 * month_index + 2) / 5 + 1;
    let month = if month_index < 10 { month_index + 3 } else { month_index - 9 };
    let year = year_of_era + era * 400 + if month <= 2 { 1 } else { 0 };
    format!("{year:04}-{month:02}-{day:02}")
}

fn now() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|elapsed| elapsed.as_secs()).unwrap_or(0)
}

// ---------------------------------------------------------------- GitHub, real or stood in for

/// Everything the page needs of GitHub. `Live` is the real one; the tests use their own.
pub trait Hub {
    /// GET a path of the REST API, relative to its root: `repos/o/r/issues/2`.
    fn get(&self, path: &str) -> Result<Value>;
    /// The bytes of an attachment address `find_attachment` returned.
    fn download(&self, url: &str) -> Result<Vec<u8>>;
    /// Post a comment on an issue of `repository`. Returns GitHub's record of the comment.
    fn post_comment(&self, repository: &str, issue: u64, body: &str) -> Result<Value>;
    /// Whether `post_comment` can work: the maintainer's `gh` is in use, signed in with write access.
    fn can_post(&self) -> bool;
}

/// GitHub itself. `gh` is the maintainer's GitHub CLI, once they agreed to its use in this session.
pub struct Live {
    pub gh: Option<PathBuf>,
    /// The account `gh` is signed in as may write to the library repository.
    pub may_post: bool,
}

impl Live {
    /// GitHub as this session may use it: through the agreed `gh`, else without signing in.
    pub fn now() -> Live {
        let account = account();
        Live { gh: account.as_ref().map(|account| PathBuf::from(&account.gh)), may_post: account.is_some_and(|account| account.can_write) }
    }
}

const API: &str = "https://api.github.com/";

impl Hub for Live {
    fn get(&self, path: &str) -> Result<Value> {
        if let Some(gh) = &self.gh {
            let output = gh_run(gh, &["api", path])?;
            return serde_json::from_str(&output).map_err(|_| err("github", "GitHub's answer could not be read.", "Press Refresh."));
        }
        let response = crate::library::agent().get(&format!("{API}{path}")).set("Accept", "application/vnd.github+json")
            .set("X-GitHub-Api-Version", "2022-11-28").call().map_err(|error| match error {
                ureq::Error::Status(403 | 429, _) => err("rate_limited", "GitHub's limit for reading without signing in is reached (60 requests an hour).",
                    "Wait a while, or use your GitHub CLI (the button on this page): signed in, the limit is far higher."),
                ureq::Error::Status(code, _) => err("github", format!("GitHub answered with HTTP {code}."), "Press Refresh. If it repeats, check the repository in Settings."),
                other => err("unreachable", format!("GitHub could not be reached: {other}"), "Check your internet connection and press Refresh."),
            })?;
        let mut bytes = Vec::new();
        response.into_reader().take(8 << 20).read_to_end(&mut bytes).map_err(|error| err("github", format!("GitHub's answer stopped: {error}"), "Press Refresh."))?;
        serde_json::from_slice(&bytes).map_err(|_| err("github", "GitHub's answer could not be read.", "Press Refresh."))
    }

    fn download(&self, url: &str) -> Result<Vec<u8>> {
        download(url)
    }

    fn post_comment(&self, repository: &str, issue: u64, body: &str) -> Result<Value> {
        let gh = self.gh.as_ref().filter(|_| self.may_post).ok_or_else(no_poster)?;
        let path = format!("repos/{repository}/issues/{issue}/comments");
        let field = format!("body={body}");
        let output = gh_run(gh, &["api", "--method", "POST", &path, "-f", &field])?;
        serde_json::from_str(&output).map_err(|_| err("github", "GitHub took the comment but its answer could not be read.",
            "Open the submission to see whether it is there before you try again."))
    }

    fn can_post(&self) -> bool {
        self.gh.is_some() && self.may_post
    }
}

fn no_poster() -> AppError {
    err("no_poster", "The app cannot post on GitHub for you.", "Copy the line and paste it as a comment on the submission yourself.")
}

/// Whether an address may be fetched while downloading an attachment: https, one of GitHub's own hosts, no
/// user name, the standard port. `first` is the address in the issue: that one must be on github.com itself.
pub fn download_hop_ok(url: &str, first: bool) -> bool {
    let Some(rest) = url.strip_prefix("https://") else { return false };
    let authority = rest.split(['/', '?', '#']).next().unwrap_or("");
    if authority.contains('@') {
        return false;
    }
    let host = match authority.rsplit_once(':') {
        Some((host, "443")) => host,
        Some(_) => return false,
        None => authority,
    };
    let host = host.to_ascii_lowercase();
    if first { host == ATTACHMENT_HOST } else { DOWNLOAD_HOSTS.contains(&host.as_str()) }
}

/// The attachment's bytes: https from github.com, redirects only to GitHub's own hosts and at most three, at most
/// MAX_DOWNLOAD_BYTES. No token is sent.
pub fn download(url: &str) -> Result<Vec<u8>> {
    if !download_hop_ok(url, true) {
        return Err(err("bad_host", "Only an attachment address on github.com is downloaded.", "Nothing was downloaded."));
    }
    let agent = ureq::AgentBuilder::new().timeout_connect(Duration::from_secs(15)).timeout_read(Duration::from_secs(60))
        .redirects(0).user_agent("gunkata-app").build();
    let mut address = url.to_string();
    for _ in 0..=MAX_REDIRECTS {
        let response = match agent.get(&address).call() {
            Ok(response) => response,
            Err(ureq::Error::Status(code, _)) => return Err(err("download_failed", format!("GitHub answered the attachment with HTTP {code}."),
                "Press Refresh: the submitter may have attached a new file.")),
            Err(other) => return Err(err("unreachable", format!("The attachment could not be downloaded: {other}"), "Check your internet connection and try again.")),
        };
        if (300..400).contains(&response.status()) {
            let next = response.header("Location").unwrap_or("").to_string();
            if !download_hop_ok(&next, false) {
                return Err(err("bad_host", "The attachment address sent the download to a host that is not GitHub's file store.", "Nothing was downloaded."));
            }
            address = next;
            continue;
        }
        if let Some(declared) = response.header("Content-Length").and_then(|value| value.parse::<usize>().ok()) {
            if declared > MAX_DOWNLOAD_BYTES {
                return Err(err("too_large", format!("The attached file is {declared} bytes; the limit is {MAX_DOWNLOAD_BYTES}."), "Nothing was kept."));
            }
        }
        let mut bytes = Vec::new();
        response.into_reader().take(MAX_DOWNLOAD_BYTES as u64 + 1).read_to_end(&mut bytes)
            .map_err(|error| err("download_failed", format!("The download stopped: {error}"), "Try again."))?;
        if bytes.len() > MAX_DOWNLOAD_BYTES {
            return Err(err("too_large", format!("The attached file is larger than {MAX_DOWNLOAD_BYTES} bytes."), "Nothing was kept."));
        }
        return Ok(bytes);
    }
    Err(err("bad_host", "The attachment address redirected too many times.", "Nothing was downloaded."))
}

// ---------------------------------------------------------------- the maintainer's GitHub CLI

/// The account `gh` is signed in as, and whether it may write to the library repository (and so give commands).
#[derive(Debug, Clone, Serialize, Default, PartialEq)]
pub struct Account {
    pub login: String,
    pub can_write: bool,
    pub gh: String,
}

/// Where the GitHub CLI is: the setting, else PATH and the usual places. Nothing is run.
pub fn find_gh(setting: &str) -> Option<PathBuf> {
    if !setting.trim().is_empty() {
        return Some(PathBuf::from(setting.trim())).filter(|path| path.is_file());
    }
    let mut dirs = crate::platform::search_dirs();
    if cfg!(windows) {
        for variable in ["ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"] {
            if let Some(base) = std::env::var_os(variable) {
                dirs.push(PathBuf::from(&base).join("GitHub CLI"));
                dirs.push(PathBuf::from(base).join("Programs\\GitHub CLI"));
            }
        }
    } else {
        dirs.extend(["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/home/linuxbrew/.linuxbrew/bin"].map(PathBuf::from));
    }
    crate::platform::find_in("gh", &dirs)
}

fn gh_run(gh: &Path, args: &[&str]) -> Result<String> {
    let mut command = crate::platform::command(gh);
    command.args(args).env("GH_PROMPT_DISABLED", "1").env("GH_NO_UPDATE_NOTIFIER", "1").env("NO_COLOR", "1").env("GH_PAGER", "");
    let output = crate::proc::run(&mut command, crate::proc::Limits { timeout: Some(Duration::from_secs(45)), ..Default::default() })?;
    if !output.ok {
        let line = output.last_line();
        let signed_out = line.contains("auth login") || line.contains("not logged");
        return Err(if signed_out {
            err("gh_signed_out", "Your GitHub CLI is not signed in.", "Run \"gh auth login\" in a terminal, then press \"Use my GitHub CLI\" again.")
        } else {
            err("github", format!("The GitHub CLI said: {}", clip(&line, 300)), "Press Refresh and try again.")
        });
    }
    Ok(output.stdout)
}

/// Who `gh` is signed in as, and whether that account can write to `repository`. Two read-only requests.
pub fn gh_account(gh: &Path, repository: &str) -> Result<Account> {
    let user: Value = serde_json::from_str(&gh_run(gh, &["api", "user"])?).map_err(|_| err("github", "The GitHub CLI's answer could not be read.", ""))?;
    let login = user["login"].as_str().unwrap_or("").to_string();
    if login.is_empty() {
        return Err(err("gh_signed_out", "Your GitHub CLI is not signed in.", "Run \"gh auth login\" in a terminal, then try again."));
    }
    let repo: Value = serde_json::from_str(&gh_run(gh, &["api", &format!("repos/{repository}")])?).unwrap_or_default();
    let permissions = &repo["permissions"];
    let can_write = ["admin", "maintain", "push"].iter().any(|name| permissions[name].as_bool() == Some(true));
    Ok(Account { login, can_write, gh: gh.to_string_lossy().into() })
}

// ---------------------------------------------------------------- the intake comment

/// The first line of the bot's intake comment.
#[derive(Debug, Clone, Serialize, PartialEq, Default)]
pub struct Marker {
    /// None: the check found no file ("sha256=none").
    pub sha256: Option<String>,
    pub ok: bool,
    pub replace: bool,
}

fn is_sha(text: &str) -> bool {
    text.len() == 64 && text.bytes().all(|byte| matches!(byte, b'0'..=b'9' | b'a'..=b'f'))
}

/// The marker at the very start of a comment body, exactly as intake.py writes it.
pub fn parse_marker(body: &str) -> Option<Marker> {
    let rest = body.strip_prefix(MARKER)?;
    let (sha, rest) = if let Some(rest) = rest.strip_prefix("none") { (None, rest) } else {
        let sha = rest.get(..64)?;
        if !is_sha(sha) {
            return None;
        }
        (Some(sha.to_string()), &rest[64..])
    };
    let rest = rest.strip_prefix(" ok=")?;
    let ok = match rest.as_bytes().first()? { b'1' => true, b'0' => false, _ => return None };
    let rest = &rest[1..];
    let (replace, rest) = match rest.strip_prefix(" replace=1") { Some(rest) => (true, rest), None => (false, rest) };
    rest.starts_with(" -->").then_some(Marker { sha256: sha, ok, replace })
}

fn by_bot(comment: &Value) -> bool {
    comment["user"]["login"].as_str() == Some(BOT) && comment["user"]["type"].as_str() == Some("Bot")
}

/// The newest intake comment: written by the bot and starting with the marker. A marker anyone else types is ignored.
pub fn intake_comment(comments: &[Value]) -> Option<&Value> {
    comments.iter().rev().find(|comment| by_bot(comment) && parse_marker(comment["body"].as_str().unwrap_or("")).is_some())
}

/// What the intake comment says about the level, where its wording makes that certain. Every stranger's string in
/// that comment has each ASCII punctuation mark backslash-escaped, so a delimiter without a backslash is the bot's.
#[derive(Debug, Clone, Serialize, PartialEq, Default)]
pub struct Facts {
    pub heading: String,
    pub title: String,
    pub version: String,
    pub slug: String,
    pub song: String,
    pub mapper: String,
    pub length_seconds: Option<f64>,
    pub tempo_bpm: Option<f64>,
    pub squats_per_minute: Option<f64>,
    pub leans_per_minute: Option<f64>,
    pub strikes_per_minute: Option<f64>,
    /// Some(true): it brings an enemy pack of its own. None: the comment does not say.
    pub brings_pack: Option<bool>,
    /// "new", "own update" (an update from the account that submitted the listed level), "other update" (it would
    /// replace a level someone else submitted), or "" when the comment does not say.
    pub kind: String,
    /// For an update: the listed level it replaces, and whose it is.
    pub replaces: String,
    pub whose: String,
    pub file_bytes: Option<u64>,
    /// "What to fix", one line each.
    pub problems: Vec<String>,
}

/// The bot's markdown of a stranger's text, as plain text: escapes and zero-width breaks removed.
pub fn unescape(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut chars = text.chars().peekable();
    while let Some(character) = chars.next() {
        if character == '\u{200b}' {
            continue;
        }
        if character == '\\' {
            if let Some(&next) = chars.peek() {
                if next.is_ascii_punctuation() {
                    out.push(next);
                    chars.next();
                    continue;
                }
            }
        }
        out.push(character);
    }
    out
}

/// A code span's content: ` x ` or `` x ``.
fn uncode(text: &str) -> String {
    let trimmed = text.trim();
    let fence = trimmed.len() - trimmed.trim_start_matches('`').len();
    if fence > 0 && trimmed.len() > 2 * fence && trimmed.ends_with(&"`".repeat(fence)) {
        return trimmed[fence..trimmed.len() - fence].trim().to_string();
    }
    trimmed.to_string()
}

/// The first place `needle` occurs in `hay` with its first character not backslash-escaped.
fn find_plain(hay: &str, needle: &str) -> Option<usize> {
    let mut from = 0;
    while let Some(found) = hay[from..].find(needle) {
        let at = from + found;
        let slashes = hay[..at].bytes().rev().take_while(|&byte| byte == b'\\').count();
        if slashes % 2 == 0 {
            return Some(at);
        }
        from = at + 1;
    }
    None
}

fn number(text: &str) -> Option<f64> {
    let text = text.trim().replace(',', "");
    (!text.is_empty() && text.bytes().all(|byte| byte.is_ascii_digit() || byte == b'.')).then(|| text.parse().ok()).flatten()
}

fn clock(text: &str) -> Option<f64> {
    let (minutes, seconds) = text.split_once(':')?;
    if minutes.is_empty() || !minutes.bytes().all(|byte| byte.is_ascii_digit()) || seconds.len() != 2 || !seconds.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    Some(minutes.parse::<f64>().ok()? * 60.0 + seconds.parse::<f64>().ok()?)
}

pub fn parse_facts(body: &str) -> Facts {
    let mut facts = Facts::default();
    let mut in_problems = false;
    for line in body.lines() {
        if let Some(heading) = line.strip_prefix("### Automatic check: ") {
            facts.heading = heading.trim().to_string();
            continue;
        }
        if line.starts_with("**") {
            in_problems = line.starts_with("**What to fix**") || line.starts_with("**What happened**");
            continue;
        }
        if in_problems {
            if let Some(item) = line.strip_prefix("- ") {
                facts.problems.push(unescape(item).replace('`', ""));
            }
            continue;
        }
        if let Some(rest) = line.strip_prefix("- Title: ") {
            let (head, slug) = match find_plain(rest, ", slug ") { Some(at) => (&rest[..at], Some(&rest[at + 7..])), None => (rest, None) };
            match find_plain(head, "(version ").filter(|&at| at > 0 && head[..at].ends_with(' ')) {
                Some(at) => {
                    facts.title = unescape(head[..at].trim_end());
                    let version = unescape(head[at + 9..].trim_end_matches(')'));
                    if version.split('.').count() == 3 && version.split('.').all(|part| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_digit())) {
                        facts.version = version;
                    }
                }
                None => facts.title = unescape(head),
            }
            if facts.title == "(none)" {
                facts.title.clear();
            }
            if let Some(slug) = slug {
                let slug = uncode(slug);
                if !slug.is_empty() && slug.len() <= 80 && slug.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-') {
                    facts.slug = slug;
                }
            }
        } else if let Some(rest) = line.strip_prefix("- Song: ") {
            let mut head = rest;
            if let Some(at) = rest.rfind(", ").filter(|&at| find_plain(&rest[at..], ", ") == Some(0) && rest.ends_with(" BPM")) {
                facts.tempo_bpm = number(&rest[at + 2..rest.len() - 4]);
                if facts.tempo_bpm.is_some() {
                    head = &rest[..at];
                }
            }
            if let Some(before) = head.strip_suffix(" long") {
                if let Some(at) = before.rfind(", ") {
                    let slashes = before[..at].bytes().rev().take_while(|&byte| byte == b'\\').count();
                    if slashes % 2 == 0 {
                        facts.length_seconds = clock(&before[at + 2..]);
                        if facts.length_seconds.is_some() {
                            facts.song = unescape(&before[..at]);
                        }
                    }
                }
            }
        } else if let Some(rest) = line.strip_prefix("- Mapper: ") {
            facts.mapper = unescape(rest);
        } else if let Some(rest) = line.strip_prefix("- Workout: about ") {
            // "7.4 squats, 20.6 leans and 17.1 hand strikes a minute (…)": all the bot's own words and numbers.
            let words: Vec<&str> = rest.split_whitespace().collect();
            if words.len() >= 7 && words[1] == "squats," && words[3] == "leans" && words[4] == "and" && words[6] == "hand" {
                facts.squats_per_minute = number(words[0]);
                facts.leans_per_minute = number(words[2]);
                facts.strikes_per_minute = number(words[5]);
            }
        } else if line.starts_with("- **Brings its own enemies**") {
            facts.brings_pack = Some(true);
        } else if line.starts_with("- Its own enemies: none") {
            facts.brings_pack.get_or_insert(false);
        } else if line.starts_with("- A new level:") {
            facts.kind = "new".into();
        } else if let Some(rest) = line.strip_prefix("- **An update: it would replace the listed level** ") {
            if facts.kind.is_empty() {
                facts.kind = "update".into();
            }
            facts.replaces = unescape(find_plain(rest, "(version ").map(|at| rest[..at].trim_end()).unwrap_or(rest));
        } else if let Some(rest) = line.strip_prefix("- The update comes from the account that submitted the listed level (") {
            facts.kind = "own update".into();
            facts.whose = unescape(rest.trim_end_matches(").").trim_end_matches(')'));
        } else if let Some(rest) = line.strip_prefix("- **This would replace a level submitted by someone else** (") {
            facts.kind = "other update".into();
            facts.whose = unescape(find_plain(rest, ")").map(|at| &rest[..at]).unwrap_or(rest));
        } else if let Some(rest) = line.strip_prefix("- File: ") {
            if let Some(at) = rest.rfind(", ") {
                facts.file_bytes = number(rest[at + 2..].trim_end_matches(" bytes")).map(|value| value as u64);
            }
        }
    }
    facts
}

// ---------------------------------------------------------------- the queue

#[derive(Debug, Clone, Serialize)]
pub struct Submission {
    pub issue: u64,
    /// The issue's own title, as the submitter's form wrote it.
    pub issue_title: String,
    pub url: String,
    pub submitter: String,
    /// When it was filed (GitHub's ISO time).
    pub filed: String,
    pub labels: Vec<String>,
    /// "ready", "replace" (passes, but replaces a level someone else submitted), "fixes", or "waiting" (no check
    /// yet, the check could not run, or its label and comment disagree).
    pub group: String,
    pub marker: Option<Marker>,
    pub facts: Facts,
    /// The line the maintainer would post after a good playtest: `/accept <prefix>` or with ` replace`.
    pub accept_line: String,
    /// The checked file was fetched to this computer: the level as the install reads it.
    pub fetched: Option<review::Item>,
    /// That exact file was installed as a test level in this session.
    pub tested: bool,
}

fn labels_of(issue: &Value) -> Vec<String> {
    issue["labels"].as_array().map(|labels| labels.iter().filter_map(|label| label["name"].as_str().map(String::from)).collect()).unwrap_or_default()
}

/// Where a submission belongs. A ready label with a comment that does not say "ok" (or says otherwise about
/// replacing) is not trusted: it waits for the check to settle.
pub fn group_of(labels: &[String], marker: Option<&Marker>) -> &'static str {
    let has = |name: &str| labels.iter().any(|label| label == name);
    let passed = marker.is_some_and(|marker| marker.ok && marker.sha256.is_some());
    if has(NEEDS_FIXES) {
        "fixes"
    } else if has(READY) && !has(NEEDS_MAINTAINER) && passed && !marker.unwrap().replace {
        "ready"
    } else if has(NEEDS_MAINTAINER) && !has(READY) && passed && marker.unwrap().replace {
        "replace"
    } else {
        "waiting"
    }
}

/// `/accept <first 16 hex>`, with ` replace` when the intake said it replaces someone else's level.
pub fn accept_line(marker: &Marker) -> Option<String> {
    let sha = marker.sha256.as_deref().filter(|_| marker.ok)?;
    Some(format!("/accept {}{}", &sha[..ACCEPT_PREFIX], if marker.replace { " replace" } else { "" }))
}

/// `/reject <reason>`, as one line. Control, format and line-separator characters become spaces and runs of space
/// collapse, so the reason cannot start a second line, and the workflow reads only a comment's first line as a
/// command: whatever the reason says ("/accept …" included) is the reason. Empty is refused.
pub fn reject_line(reason: &str) -> Result<String> {
    let plain: String = reason.chars().map(|character| if character.is_control() || is_format(character) { ' ' } else { character }).collect();
    let plain = plain.split_whitespace().collect::<Vec<_>>().join(" ");
    if plain.is_empty() {
        return Err(err("no_reason", "Write the reason first: the submitter reads it.", ""));
    }
    if plain.chars().count() > MAX_REASON {
        return Err(err("long_reason", format!("The reason is longer than {MAX_REASON} characters."), "Shorten it; the submission's page is the place for a longer note."));
    }
    Ok(format!("/reject {plain}"))
}

/// Unicode format characters and line and paragraph separators (bidirectional marks, zero-width joiners…).
fn is_format(character: char) -> bool {
    matches!(character, '\u{00ad}' | '\u{061c}' | '\u{180e}' | '\u{200b}'..='\u{200f}' | '\u{2028}'..='\u{202e}' | '\u{2060}'..='\u{206f}' | '\u{feff}' | '\u{fff9}'..='\u{fffb}')
}

fn repository_ok(repository: &str) -> Result<()> {
    if crate::submit::repository_ok(repository) { Ok(()) } else {
        Err(err("bad_repository", format!("\"{repository}\" is not a GitHub repository name."), "Check the index repository in Settings."))
    }
}

fn comments(hub: &dyn Hub, repository: &str, issue: u64) -> Result<Vec<Value>> {
    let mut all = Vec::new();
    for page in 1..=10 {
        let batch = hub.get(&format!("repos/{repository}/issues/{issue}/comments?per_page=100&page={page}"))?;
        let batch = batch.as_array().cloned().unwrap_or_default();
        let full = batch.len() == 100;
        all.extend(batch);
        if !full {
            break;
        }
    }
    Ok(all)
}

/// The review folders the app writes: `<data>/review/<issue>-<slug>/`.
pub fn review_root(data: &Path) -> PathBuf {
    data.join("review")
}

fn fetched_copy(data: &Path, issue: u64, sha256: Option<&str>) -> Option<review::Item> {
    let sha = sha256?;
    let prefix = format!("{issue}-");
    std::fs::read_dir(review_root(data)).ok()?.flatten()
        .filter(|entry| entry.file_name().to_string_lossy().starts_with(&prefix))
        .filter_map(|entry| review::read(&entry.path()).ok())
        .find(|item| item.issue == issue && item.sha256 == sha)
}

fn submission(issue: &Value, comments: &[Value], data: &Path) -> Submission {
    let labels = labels_of(issue);
    let intake = intake_comment(comments);
    let body = intake.and_then(|comment| comment["body"].as_str()).unwrap_or("");
    let marker = parse_marker(body);
    let group = group_of(&labels, marker.as_ref()).to_string();
    let number = issue["number"].as_u64().unwrap_or(0);
    let accept = marker.as_ref().filter(|_| group == "ready" || group == "replace").and_then(accept_line).unwrap_or_default();
    let fetched = fetched_copy(data, number, marker.as_ref().and_then(|marker| marker.sha256.as_deref()));
    let tested = marker.as_ref().and_then(|marker| marker.sha256.as_deref()).is_some_and(|sha| is_tested(number, sha));
    Submission { issue: number, issue_title: issue["title"].as_str().unwrap_or("").to_string(), url: issue["html_url"].as_str().unwrap_or("").to_string(),
                 submitter: issue["user"]["login"].as_str().unwrap_or("").to_string(), filed: issue["created_at"].as_str().unwrap_or("").to_string(),
                 labels, group, facts: parse_facts(body), marker, accept_line: accept, fetched, tested }
}

/// The open submissions, oldest first.
pub fn queue(hub: &dyn Hub, repository: &str, data: &Path) -> Result<Vec<Submission>> {
    repository_ok(repository)?;
    let issues = hub.get(&format!("repos/{repository}/issues?labels={SUBMISSION}&state=open&per_page=100"))?;
    let mut list = Vec::new();
    for issue in issues.as_array().into_iter().flatten() {
        if issue.get("pull_request").is_some_and(|value| !value.is_null()) || issue["state"].as_str() != Some("open") {
            continue;
        }
        let number = issue["number"].as_u64().unwrap_or(0);
        if number == 0 {
            continue;
        }
        list.push(submission(issue, &comments(hub, repository, number)?, data));
    }
    list.sort_by_key(|item| item.issue);
    Ok(list)
}

/// One submission, read again now.
pub fn one(hub: &dyn Hub, repository: &str, data: &Path, issue: u64) -> Result<Submission> {
    repository_ok(repository)?;
    let record = hub.get(&format!("repos/{repository}/issues/{issue}"))?;
    if !labels_of(&record).iter().any(|label| label == SUBMISSION) {
        return Err(err("not_a_submission", format!("Issue #{issue} is not a level submission."), "Press Refresh."));
    }
    if record["state"].as_str() != Some("open") {
        return Err(err("closed", format!("Submission #{issue} is closed."), "Press Refresh."));
    }
    Ok(submission(&record, &comments(hub, repository, issue)?, data))
}

// ---------------------------------------------------------------- the attachment

/// The one submission file attached to an issue body, by intake.py's rule: a GitHub attachment address
/// (`https://github.com/user-attachments/files/<n>/<name>.gunkata-submission.zip`, or the older
/// `https://github.com/<this repository>/files/<n>/<name>…`). Any other link to such a file is refused by name.
pub fn find_attachment(body: &str, repository: &str) -> Result<String> {
    let mut found: Vec<String> = Vec::new();
    let lower = body.to_ascii_lowercase();
    let mut from = 0;
    while let Some(at) = lower[from..].find(SUFFIX).map(|at| from + at) {
        let end = at + SUFFIX.len();
        from = end;
        // Back to the start of the address: http or https, through characters an address may hold here.
        let head = &body[..at];
        let stop = head.rfind(|character: char| character.is_whitespace() || "<>()[]\"'`".contains(character)).map(|at| at + 1).unwrap_or(0);
        let url = &body[stop..end];
        if !(url.to_ascii_lowercase().starts_with("http://") || url.to_ascii_lowercase().starts_with("https://")) {
            continue;
        }
        if !attachment_ok(url, repository) {
            return Err(err("bad_host", format!("The issue links a submission file at {}, which is not a file attached to the issue on GitHub.", clip(url, 160)),
                "Nothing was downloaded. Ask the submitter to attach the file itself."));
        }
        if !found.iter().any(|known| known == url) {
            found.push(url.to_string());
        }
    }
    match found.len() {
        0 => Err(err("no_attachment", "The issue has no attached submission file.", "Ask the submitter to attach the file the app made.")),
        1 => Ok(found.remove(0)),
        count => Err(err("many_attachments", format!("The issue has {count} different submission files attached."), "Ask the submitter to leave only the one to check.")),
    }
}

fn name_ok(name: &str) -> bool {
    let Some(stem) = name.strip_suffix(SUFFIX) else { return false };
    !stem.is_empty() && stem.len() <= 200 && stem.bytes().all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b'-'))
}

fn digits(text: &str) -> bool {
    !text.is_empty() && text.len() <= 15 && text.bytes().all(|byte| byte.is_ascii_digit())
}

fn attachment_ok(url: &str, repository: &str) -> bool {
    let Some(path) = url.strip_prefix("https://github.com/") else { return false };
    let parts: Vec<&str> = path.split('/').collect();
    let plain = |part: &str| !part.is_empty() && part.len() <= 100 && part.bytes().all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'.' | b'-'));
    match parts.as_slice() {
        ["user-attachments", "files", number, name] => digits(number) && name_ok(name),
        [owner, repo, "files", number, name] => plain(owner) && plain(repo) && !owner.eq_ignore_ascii_case("user-attachments")
            && format!("{owner}/{repo}").eq_ignore_ascii_case(repository) && digits(number) && name_ok(name),
        _ => false,
    }
}

// ---------------------------------------------------------------- reading the file

fn slug_ok(slug: &str) -> bool {
    !slug.is_empty() && slug.len() <= 80 && slug.split('-').all(|part| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit()))
}

fn pack_id_ok(id: &str) -> bool {
    !id.is_empty() && id.split(['.', '-']).all(|part| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit()))
}

fn lower_name(text: &str, first_max: usize, rest: &[u8]) -> bool {
    let bytes = text.as_bytes();
    !bytes.is_empty() && bytes.len() <= first_max && (bytes[0].is_ascii_lowercase() || bytes[0].is_ascii_digit())
        && bytes[1..].iter().all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || rest.contains(byte))
}

/// review.py's PACK_FILE: what a packed level folder holds. `poster.jpg` is the larger poster a folder may carry
/// (docs/sharing.md); review.py needs it in its list too before a submission with one can be fetched there.
fn level_file_ok(inside: &str) -> bool {
    let parts: Vec<&str> = inside.split('/').collect();
    match parts.as_slice() {
        [name] => {
            if ["manifest.json", "level.gunkata.zip", "cover.png", "poster.jpg", "audio.ogg", "audio.opus", "audio.mp3"].contains(name) {
                return true;
            }
            if let Some(number) = name.strip_prefix("preview-").and_then(|rest| rest.strip_suffix(".png")) {
                return matches!(number.len(), 1 | 2) && digits(number) && !number.starts_with('0');
            }
            name.strip_prefix("pack-").and_then(|rest| rest.strip_suffix(".png")).is_some_and(pack_id_ok)
        }
        ["packs", id, "pack.json"] => pack_id_ok(id),
        ["packs", id, file] => pack_id_ok(id) && mesh_ok(file),
        ["packs", id, folder, file] => pack_id_ok(id) && lower_name(folder, 32, b"_-") && mesh_ok(file),
        _ => false,
    }
}

fn mesh_ok(file: &str) -> bool {
    file.strip_suffix(".mesh").is_some_and(|stem| lower_name(stem, 64, b"_.-"))
}

fn folder_ok(inside: &str) -> bool {
    let parts: Vec<&str> = inside.split('/').collect();
    match parts.as_slice() {
        ["packs"] => true,
        ["packs", id] => pack_id_ok(id),
        ["packs", id, folder] => pack_id_ok(id) && lower_name(folder, 32, b"_-"),
        _ => false,
    }
}

/// A submission's files: (path inside the level folder, bytes).
pub type Files = Vec<(String, Vec<u8>)>;

fn refused(what: String) -> AppError {
    err("bad_submission", what, "Nothing was unpacked. Tell the submitter; the automatic check should have refused it.")
}

/// (slug, [(path inside the level folder, bytes)]) of a submission ZIP, by review.py's `read_submission` rules.
/// Nothing is written. Limits are read from the archive's directory before any entry is opened, and each entry is
/// inflated no further than its declared size.
pub fn read_submission(data: &[u8]) -> Result<(String, Files)> {
    let entries = levelzip::read(data).map_err(|_| refused("The submission file is not a ZIP this app can read.".into()))?;
    let (folders, files): (Vec<&levelzip::Entry>, Vec<&levelzip::Entry>) = entries.iter().partition(|entry| entry.name.ends_with('/'));
    let total: u64 = files.iter().map(|entry| entry.uncompressed_size as u64).sum();
    if files.len() > MAX_ENTRIES || total > MAX_UNPACKED_BYTES {
        return Err(refused(format!("The submission holds {} files unpacking to {total} bytes; the limits are {MAX_ENTRIES} and {MAX_UNPACKED_BYTES}.", files.len())));
    }
    let mut slugs: Vec<String> = Vec::new();
    let mut out: Vec<(String, Vec<u8>)> = Vec::new();
    for entry in folders.iter().chain(files.iter()) {
        let name = entry.name.as_str();
        let is_dir = name.ends_with('/');
        let parts: Vec<&str> = name.trim_end_matches('/').split('/').collect();
        let kind = (entry.external >> 16) & 0o170000;
        let link = !(kind == 0 || kind == 0o100000 || kind == 0o040000) || (kind == 0o040000 && !is_dir);
        let plain = !(name.starts_with('/') || name.contains('\\') || name.contains(':') || link || entry.flags & 1 != 0
            || parts.iter().any(|part| part.is_empty() || *part == "." || *part == "..")
            || name.chars().any(|character| (character as u32) < 32 || character as u32 == 127));
        let inside = parts[1..].join("/");
        if is_dir {
            if !plain || entry.uncompressed_size != 0 || (parts.len() != 1 && !folder_ok(&inside)) {
                return Err(refused(format!("The submission holds a folder it should not: {name:?}.")));
            }
        } else {
            if !plain || parts.len() < 2 || !level_file_ok(&inside) || out.iter().any(|(known, _)| *known == inside) {
                return Err(refused(format!("The submission holds something a packed level does not: {name:?}.")));
            }
            let mut body = Vec::new();
            if entry.method == 8 {
                flate2::read::DeflateDecoder::new(&entry.raw[..]).take(entry.uncompressed_size as u64 + 1).read_to_end(&mut body)
                    .map_err(|_| refused(format!("{name:?} in the submission cannot be read.")))?;
            } else {
                body = entry.raw.clone();
            }
            if body.len() != entry.uncompressed_size as usize || levelzip::crc32(&body) != entry.crc32 {
                return Err(refused(format!("{name:?} in the submission is not the size or checksum it declares.")));
            }
            out.push((inside, body));
        }
        if !slugs.iter().any(|slug| slug == parts[0]) {
            slugs.push(parts[0].to_string());
        }
    }
    if slugs.len() != 1 || !slug_ok(&slugs[0]) {
        return Err(refused("The submission must hold exactly one level folder named by its slug.".into()));
    }
    if !out.iter().any(|(name, _)| name == "manifest.json") || !out.iter().any(|(name, _)| name == "level.gunkata.zip") {
        return Err(refused("The submission has no manifest.json or no level.gunkata.zip.".into()));
    }
    Ok((slugs.remove(0), out))
}

/// Download the checked attachment of a submission, refuse it unless its sha256 is the one the intake comment
/// names, unpack it and write it as a review folder the ordinary install reads. Returns that folder's record.
pub fn fetch(hub: &dyn Hub, repository: &str, data: &Path, issue: u64) -> Result<review::Item> {
    let record = hub.get(&format!("repos/{repository}/issues/{issue}"))?;
    let current = one(hub, repository, data, issue)?;
    if current.group != "ready" && current.group != "replace" {
        return Err(err("not_ready", format!("Submission #{issue} has not passed the automatic check, so there is nothing to play yet."),
            "Wait for the check, then press Refresh."));
    }
    let checked = current.marker.as_ref().and_then(|marker| marker.sha256.clone()).ok_or_else(|| err("not_ready", "The automatic check names no file.", "Press Refresh."))?;
    let url = find_attachment(record["body"].as_str().unwrap_or(""), repository)?;
    let bytes = hub.download(&url)?;
    if bytes.len() > MAX_DOWNLOAD_BYTES {
        return Err(err("too_large", format!("The attached file is larger than {MAX_DOWNLOAD_BYTES} bytes."), "Nothing was kept."));
    }
    let got = sha256_bytes(&bytes);
    if got != checked {
        return Err(err("sha_mismatch", "The file changed after it was checked; wait for the new check.",
            format!("The attachment's sha256 starts {}, the checked one {}. Nothing was kept. Press Refresh once the automatic check has run again.", &got[..16], &checked[..16])));
    }
    let (slug, files) = read_submission(&bytes)?;
    let root = review_root(data);
    std::fs::create_dir_all(&root).map_err(|error| io("Could not create the review folder", error))?;
    // Earlier copies of this submission go: only this app writes here.
    let prefix = format!("{issue}-");
    for entry in std::fs::read_dir(&root).map_err(|error| io("Could not read the review folder", error))?.flatten() {
        if entry.file_name().to_string_lossy().starts_with(&prefix) && entry.path().join("review.json").is_file() {
            std::fs::remove_dir_all(entry.path()).map_err(|error| io("Could not remove an earlier copy", error))?;
        }
    }
    let folder = root.join(format!("{issue}-{slug}"));
    let level = folder.join(&slug);
    for (name, body) in &files {
        let target = name.split('/').fold(level.clone(), |path, part| path.join(part));
        if let Some(parent) = target.parent() {
            std::fs::create_dir_all(parent).map_err(|error| io("Could not unpack the submission", error))?;
        }
        std::fs::write(&target, body).map_err(|error| io("Could not unpack the submission", error))?;
    }
    let marker = current.marker.clone().unwrap_or_default();
    let note = serde_json::json!({ "issue": issue, "title": current.issue_title, "author": current.submitter, "url": current.url,
        "attachment": url, "sha256": got, "slug": slug, "fetched": date(now()), "ok": true, "problems": [], "skipped": [],
        "intake": { "sha256": checked, "ok": marker.ok, "replace": marker.replace }, "by": "gunkata-app" });
    crate::settings::write_atomic(&folder.join("review.json"), format!("{note:#}\n").as_bytes())?;
    review::read(&folder)
}

// ---------------------------------------------------------------- this session: what was played, what was said

/// What was installed as a test level, and the command waiting for its reply. Kept in memory only: a new session
/// of the app starts with nothing tested and nothing agreed.
#[derive(Debug, Clone, Default)]
struct Session {
    tested: Vec<(u64, String)>,
    pending: Option<Pending>,
    account: Option<Account>,
}

static SESSION: Mutex<Option<Session>> = Mutex::new(None);

fn session<T>(work: impl FnOnce(&mut Session) -> T) -> T {
    let mut held = SESSION.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    work(held.get_or_insert_with(Session::default))
}

/// A command posted and not answered yet. GitHub keeps only one waiting accept run, so there is one at a time.
#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Pending {
    pub issue: u64,
    pub line: String,
    pub comment_id: u64,
    pub posted_at: u64,
    /// Seconds left until Accept and Reject are offered again without a reply.
    pub seconds_left: u64,
}

/// The review folder of an install that finished on a headset or game (not a saved ZIP): its sha256 now counts as
/// played. Only a folder this app wrote, under `<data>/review`, counts.
pub fn remember_tested(data: &Path, folder: &Path) {
    let root = review_root(data);
    let inside = folder.parent().is_some_and(|parent| parent == root) || folder.starts_with(&root);
    if !inside {
        return;
    }
    if let Ok(item) = review::read(folder) {
        if !item.sha256.is_empty() && item.issue > 0 {
            session(|held| if !held.tested.contains(&(item.issue, item.sha256.clone())) { held.tested.push((item.issue, item.sha256.clone())) });
        }
    }
}

pub fn is_tested(issue: u64, sha256: &str) -> bool {
    session(|held| held.tested.iter().any(|(number, sha)| *number == issue && sha == sha256))
}

pub fn pending() -> Option<Pending> {
    session(|held| {
        let elapsed = held.pending.as_ref().map(|pending| now().saturating_sub(pending.posted_at));
        if elapsed.is_some_and(|elapsed| elapsed >= PENDING_SECONDS) {
            held.pending = None;
        }
        held.pending.clone().map(|mut pending| { pending.seconds_left = PENDING_SECONDS.saturating_sub(now().saturating_sub(pending.posted_at)); pending })
    })
}

/// The account agreed to in this session, or None.
pub fn account() -> Option<Account> {
    session(|held| held.account.clone())
}

pub fn set_account(account: Option<Account>) {
    session(|held| held.account = account);
}

/// For tests: forget everything this session holds.
pub fn reset_session() {
    session(|held| *held = Session::default());
}

#[derive(Debug, Clone, Serialize, Default)]
pub struct SessionView {
    pub account: Option<Account>,
    /// A GitHub CLI was found (it has not been run unless `account` is set).
    pub gh_found: bool,
    pub pending: Option<Pending>,
    pub repository: String,
    /// The files installed as test levels in this session.
    pub tested: Vec<Tested>,
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Tested {
    pub issue: u64,
    pub sha256: String,
}

pub fn tested() -> Vec<Tested> {
    session(|held| held.tested.iter().map(|(issue, sha256)| Tested { issue: *issue, sha256: sha256.clone() }).collect())
}

/// Why Accept is not offered for a submission now, in words; None when it is.
pub fn accept_blocked(item: &Submission) -> Option<String> {
    if item.group != "ready" && item.group != "replace" {
        return Some("It has not passed the automatic check.".into());
    }
    if !item.tested {
        return Some("Install it as a test level and play it first: Accept is offered only for the exact file you installed in this session.".into());
    }
    if let Some(pending) = pending() {
        return Some(format!("Waiting for the library's reply to \"{}\" on #{}. GitHub keeps only one waiting command, so the next one waits for that reply.", pending.line, pending.issue));
    }
    None
}

/// Post `/accept …` or `/reject <reason>` on a submission, after checking everything again against GitHub as it is
/// now. Returns the line posted.
pub fn post(hub: &dyn Hub, repository: &str, data: &Path, issue: u64, action: &str, reason: &str) -> Result<String> {
    if !hub.can_post() {
        return Err(no_poster());
    }
    if let Some(waiting) = pending() {
        return Err(err("busy", format!("The library has not replied to \"{}\" on #{} yet.", waiting.line, waiting.issue),
            format!("GitHub keeps only one waiting command. Wait for the reply, or {} minutes.", waiting.seconds_left.div_ceil(60))));
    }
    let current = one(hub, repository, data, issue)?;
    let line = match action {
        "accept" => {
            if let Some(why) = accept_blocked(&current) {
                return Err(err("not_tested", format!("Accept is not offered for #{issue}. {why}"), ""));
            }
            current.accept_line.clone()
        }
        "reject" => {
            if current.group == "fixes" {
                return Err(err("read_only", "This submission needs fixes from its submitter; the page does not reject it.", "Open it on GitHub if you want to say more."));
            }
            reject_line(reason)?
        }
        _ => return Err(err("bad_input", "Unknown command.", "")),
    };
    if line.is_empty() || line.contains('\n') {
        return Err(err("internal", "The command could not be composed.", "Press Refresh."));
    }
    let comment = hub.post_comment(repository, issue, &line)?;
    let id = comment["id"].as_u64().unwrap_or(0);
    session(|held| held.pending = Some(Pending { issue, line: line.clone(), comment_id: id, posted_at: now(), seconds_left: PENDING_SECONDS }));
    Ok(line)
}

/// What the library's workflow answered.
#[derive(Debug, Clone, Serialize, PartialEq, Default)]
pub struct Reply {
    /// "waiting", "accepted", "rejected" or "refused" (the workflow said "Nothing was done" or something else).
    pub state: String,
    pub text: String,
    /// For an accepted level: its place on the library's page.
    pub link: String,
}

/// Look for the bot's reply after the command comment `after` (or, when 0, after the newest command on the issue).
/// A reply ends the waiting.
pub fn reply(hub: &dyn Hub, repository: &str, issue: u64, after: u64) -> Result<Reply> {
    repository_ok(repository)?;
    let all = comments(hub, repository, issue)?;
    let after = if after > 0 { after } else {
        all.iter().rev().find(|comment| !by_bot(comment) && {
            let first = comment["body"].as_str().unwrap_or("").trim_start().to_ascii_lowercase();
            first.starts_with("/accept") || first.starts_with("/reject")
        }).and_then(|comment| comment["id"].as_u64()).unwrap_or(u64::MAX)
    };
    let found = all.iter().find(|comment| comment["id"].as_u64().unwrap_or(0) > after && by_bot(comment)
        && parse_marker(comment["body"].as_str().unwrap_or("")).is_none());
    let Some(found) = found else { return Ok(Reply { state: "waiting".into(), ..Default::default() }) };
    let body = found["body"].as_str().unwrap_or("");
    let text: Vec<String> = body.lines().filter(|line| !line.trim_start().starts_with("![")).map(unescape).collect();
    let text = clip(text.join("\n").trim(), 2000);
    let state = if body.starts_with("Accepted.") { "accepted" } else if body.starts_with("Not accepted this time") { "rejected" } else { "refused" };
    let link = if state == "accepted" {
        body.split_whitespace().find(|word| word.starts_with("https://") && word.contains("index.html"))
            .map(|word| word.trim_end_matches(['.', ',', ')']).to_string()).filter(|url| crate::library::browser_link_problem(url).is_none()).unwrap_or_default()
    } else { String::new() };
    session(|held| if held.pending.as_ref().is_some_and(|pending| pending.issue == issue) { held.pending = None });
    Ok(Reply { state: state.into(), text, link })
}
