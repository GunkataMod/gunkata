//! The Maintainer page's backend (src/intake.rs) against a stand-in GitHub: the queue read from issues, labels and
//! the bot's intake comment; the attachment's host and sha256 rules; the review folder it writes; the commands
//! composed and posted; the reply read back. Nothing reaches GitHub.

use gunkata_core::audio::levelzip::{self, Entry};
use gunkata_core::error::{err, Result};
use gunkata_core::hashing::sha256_bytes;
use gunkata_core::intake::{self, Hub, Marker};
use serde_json::{json, Value};
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::sync::Mutex;

const REPO: &str = "owner/levels";
/// The session (what was played, the command waiting) is one per process; tests that use it take turns.
static SESSION: Mutex<()> = Mutex::new(());

/// The real intake comment on issue #2 of the library repository (2026-11-30), as GitHub's API returns its body.
const SAMPLE: &str = "<!-- gunkata-intake sha256=d613be204ab2749e55533cd6d7fd7806ca4a142049f90ca25e8e0a96b204a3af ok=1 -->\n### Automatic check: ready to play\n\nThe attached file passes every automatic check: `share_level.py validate --strict` (Gunkata `0571d9cbb7d9`), against the library as it stands. The maintainer plays it on a headset next. Nothing more is needed from you unless they ask.\n\n- A new level: no level with this slug is listed.\n\n**The submission**\n\n- File: ` intake-test-delete-me.gunkata-submission.zip `, 293,746 bytes\n- sha256: `d613be204ab2749e55533cd6d7fd7806ca4a142049f90ca25e8e0a96b204a3af`\n- Title: Intake Test \\- Delete Me (version 1\\.0\\.0), slug ` intake-test-delete-me `\n- Song: Daft Punk \u{2013} Derezzed, 1:45 long, 120 BPM\n- Mapper: Gunkata\n- Link to the recording: ` https://www.youtube.com/watch?v=m4Ikg-vdsgY `\n- Tags: test\n- Description: Race rival light cycles and outrun the fall of the city\\'s relay carrier\\.\n- Needs the Gunkata mod kit for: hidden obstacles inside themed shells; the enemy set Programs (from the mod kit); flat-colour materials; painted materials\n- Workout: about 7.4 squats, 20.6 leans and 17.1 hand strikes a minute (intensity 52.5; squats count double)\n- Its own enemies: none\n- Audio: not included (players fetch the song from the link)\n- Pictures in the file: ` cover.png ` 180\u{d7}320, ` preview-1.png ` 960\u{d7}540, ` preview-2.png ` 960\u{d7}540, ` preview-3.png ` 960\u{d7}540. They are shown here once the level is accepted and published; until then the maintainer looks at them in the fetched copy.\n\n**For the maintainer**: after a good playtest, comment\n\n```\n/accept d613be204ab2749e\n```\n\nor `/reject` followed by the reason. Only the maintainer's comments do anything.\n";

/// intake.py's `text`: a stranger's string as inert markdown.
fn escaped(value: &str) -> String {
    let mut out = String::new();
    for character in value.chars() {
        if character.is_ascii_punctuation() {
            out.push('\\');
        }
        out.push(character);
        if character == '@' || character == '#' {
            out.push('\u{200b}');
        }
    }
    out
}

fn bot(id: u64, body: &str) -> Value {
    json!({ "id": id, "user": { "login": "github-actions[bot]", "type": "Bot" }, "body": body })
}

fn person(id: u64, login: &str, body: &str) -> Value {
    json!({ "id": id, "user": { "login": login, "type": "User" }, "body": body })
}

fn intake_body(sha: &str, replace: bool, lines: &[&str]) -> String {
    format!("<!-- gunkata-intake sha256={sha} ok=1{} -->\n### Automatic check: ready to play\n\n{}\n", if replace { " replace=1" } else { "" }, lines.join("\n"))
}

fn issue(number: u64, labels: &[&str], body: &str) -> Value {
    json!({ "number": number, "title": format!("Submission: Level {number}"), "state": "open", "html_url": format!("https://github.com/{REPO}/issues/{number}"),
            "user": { "login": format!("mapper{number}"), "type": "User" }, "created_at": "2026-11-30T19:48:46Z", "body": body,
            "labels": labels.iter().map(|name| json!({ "name": name })).collect::<Vec<_>>() })
}

fn attachment(number: u64) -> String {
    format!("https://github.com/user-attachments/files/{number}/level-{number}.gunkata-submission.zip")
}

/// A stand-in for GitHub: answers by path, records downloads and posts.
#[derive(Default)]
struct Fake {
    issues: Vec<Value>,
    comments: RefCell<BTreeMap<u64, Vec<Value>>>,
    files: BTreeMap<String, Vec<u8>>,
    downloaded: RefCell<Vec<String>>,
    posted: RefCell<Vec<(u64, String)>>,
    can_post: bool,
}

impl Hub for Fake {
    fn get(&self, path: &str) -> Result<Value> {
        let path = path.strip_prefix(&format!("repos/{REPO}/")).ok_or_else(|| err("github", format!("unexpected {path}"), ""))?;
        if path.starts_with("issues?") {
            return Ok(Value::Array(self.issues.clone()));
        }
        let rest = path.strip_prefix("issues/").unwrap();
        let (number, tail) = rest.split_once('/').map(|(number, tail)| (number, Some(tail))).unwrap_or((rest, None));
        let number: u64 = number.parse().unwrap();
        match tail {
            None => self.issues.iter().find(|issue| issue["number"] == number).cloned().ok_or_else(|| err("github", "HTTP 404", "")),
            Some(tail) if tail.starts_with("comments?") => Ok(if tail.contains("page=1") { Value::Array(self.comments.borrow().get(&number).cloned().unwrap_or_default()) } else { json!([]) }),
            _ => Err(err("github", "HTTP 404", "")),
        }
    }

    fn download(&self, url: &str) -> Result<Vec<u8>> {
        self.downloaded.borrow_mut().push(url.to_string());
        self.files.get(url).cloned().ok_or_else(|| err("download_failed", "HTTP 404", ""))
    }

    fn post_comment(&self, repository: &str, issue: u64, body: &str) -> Result<Value> {
        assert_eq!(repository, REPO);
        self.posted.borrow_mut().push((issue, body.to_string()));
        // GitHub numbers comments in the order they are made.
        let mut comments = self.comments.borrow_mut();
        let list = comments.entry(issue).or_default();
        let id = list.iter().filter_map(|comment| comment["id"].as_u64()).max().unwrap_or(0) + 1;
        list.push(person(id, "maintainer", body));
        Ok(json!({ "id": id }))
    }

    fn can_post(&self) -> bool {
        self.can_post
    }
}

fn manifest(title: &str) -> Vec<u8> {
    json!({ "format": 3, "title": title, "slug": "test-level", "version": "1.0.0", "duration_seconds": 105.0, "song": { "title": "Song", "artist": "Artist" },
            "counts": { "enemies": { "Hard": 200 } }, "workout": { "squats_per_minute": 7.4, "leans_per_minute": 20.6, "strikes_per_minute": 17.1 },
            "files": { "level": "level.gunkata.zip", "cover": "cover.png", "previews": ["preview-1.png"] } }).to_string().into_bytes()
}

fn level_zip(extra: &[(&str, &[u8])]) -> Vec<u8> {
    let manifest = manifest("Test Level");
    let mut entries = vec![Entry::new("test-level/manifest.json", &manifest, 8), Entry::new("test-level/level.gunkata.zip", b"PK level", 0),
                           Entry::new("test-level/cover.png", b"\x89PNG cover", 0), Entry::new("test-level/preview-1.png", b"\x89PNG preview", 0)];
    entries.extend(extra.iter().map(|(name, body)| Entry::new(name, body, 0)));
    levelzip::write(&entries)
}

/// One ready submission (#7) whose attachment is `file`, as checked when `checked` is its sha256.
fn ready_world(file: Vec<u8>, checked: &str, replace: bool) -> Fake {
    let label = if replace { "needs-maintainer" } else { "ready-to-play" };
    let fake = Fake { issues: vec![issue(7, &["submission", label], &format!("### Submission file\n\n[level-7.gunkata-submission.zip]({})", attachment(7)))],
                      files: BTreeMap::from([(attachment(7), file)]), can_post: true, ..Default::default() };
    fake.comments.borrow_mut().insert(7, vec![bot(100, &intake_body(checked, replace, &["- A new level: no level with this slug is listed."]))]);
    fake
}

// ---------------------------------------------------------------- the intake comment

#[test]
fn the_marker_is_read_only_as_the_intake_writes_it() {
    let sha = "d613be204ab2749e55533cd6d7fd7806ca4a142049f90ca25e8e0a96b204a3af";
    assert_eq!(intake::parse_marker(SAMPLE), Some(Marker { sha256: Some(sha.into()), ok: true, replace: false }));
    assert_eq!(intake::parse_marker(&format!("<!-- gunkata-intake sha256={sha} ok=1 replace=1 -->\n")), Some(Marker { sha256: Some(sha.into()), ok: true, replace: true }));
    assert_eq!(intake::parse_marker("<!-- gunkata-intake sha256=none ok=0 -->\nx"), Some(Marker { sha256: None, ok: false, replace: false }));
    for bad in [format!("x<!-- gunkata-intake sha256={sha} ok=1 -->"), format!("<!-- gunkata-intake sha256={} ok=1 -->", &sha[..63]),
                format!("<!-- gunkata-intake sha256={} ok=1 -->", sha.to_uppercase()), format!("<!-- gunkata-intake sha256={sha} ok=2 -->"),
                format!("<!-- gunkata-intake sha256={sha} ok=1 replace=0 -->"), format!("<!-- gunkata-intake sha256={sha} ok=1")] {
        assert_eq!(intake::parse_marker(&bad), None, "{bad}");
    }
    // Only the bot's comment counts, and its newest; anyone can type the marker.
    let spoof = person(3, "stranger", &format!("<!-- gunkata-intake sha256={} ok=1 -->", "a".repeat(64)));
    let pretend_bot = json!({ "id": 4, "user": { "login": "github-actions[bot]", "type": "User" }, "body": spoof["body"] });
    let comments = vec![bot(1, SAMPLE), spoof, pretend_bot];
    assert_eq!(intake::intake_comment(&comments).unwrap()["id"], 1);
}

#[test]
fn the_facts_come_from_the_bots_own_wording() {
    let facts = intake::parse_facts(SAMPLE);
    assert_eq!((facts.heading.as_str(), facts.title.as_str(), facts.version.as_str(), facts.slug.as_str()), ("ready to play", "Intake Test - Delete Me", "1.0.0", "intake-test-delete-me"));
    assert_eq!((facts.length_seconds, facts.tempo_bpm, facts.squats_per_minute, facts.leans_per_minute, facts.strikes_per_minute),
               (Some(105.0), Some(120.0), Some(7.4), Some(20.6), Some(17.1)));
    assert_eq!((facts.brings_pack, facts.kind.as_str(), facts.file_bytes, facts.mapper.as_str()), (Some(false), "new", Some(293_746), "Gunkata"));
    assert_eq!(facts.song, "Daft Punk \u{2013} Derezzed");

    // A title made to look like the bot's words stays a title: its punctuation is escaped in the comment.
    let hostile = "Evil (version 9.9.9), slug ` other ` @someone #1";
    let song = "Fake, 9:59 long";
    let body = format!("- Title: {} (version 1\\.2\\.0), slug ` real-slug `\n- Song: {} \u{2013} T, 2:05 long\n- **Brings its own enemies**: pack ` me.pack `\n\
                        - **This would replace a level submitted by someone else** ({}). It is accepted only if…",
                       escaped(hostile), escaped(song), escaped("other) person"));
    let facts = intake::parse_facts(&body);
    assert_eq!(facts.title, hostile);
    assert_eq!((facts.version.as_str(), facts.slug.as_str(), facts.length_seconds), ("1.2.0", "real-slug", Some(125.0)));
    assert_eq!(facts.song, format!("{song} \u{2013} T"));
    assert_eq!((facts.brings_pack, facts.kind.as_str(), facts.whose.as_str()), (Some(true), "other update", "other) person"));

    // An update from the same account, and what a failing check asks for.
    let facts = intake::parse_facts("- **An update: it would replace the listed level** Old \\(one\\) (version 1.0.0 by x) with version 1.1.0.\n\
                                     - The update comes from the account that submitted the listed level (mapper\\_1).\n\n**What to fix**\n\n- no link (`no_source`): source is null\n");
    assert_eq!((facts.kind.as_str(), facts.replaces.as_str(), facts.whose.as_str()), ("own update", "Old (one)", "mapper_1"));
    assert_eq!(facts.problems, ["no link (no_source): source is null"]);
}

#[test]
fn labels_and_comment_must_agree_before_a_submission_is_playable() {
    let ready = Marker { sha256: Some("a".repeat(64)), ok: true, replace: false };
    let replace = Marker { replace: true, ..ready.clone() };
    let failed = Marker { ok: false, ..ready.clone() };
    let names = |list: &[&str]| list.iter().map(|name| name.to_string()).collect::<Vec<_>>();
    assert_eq!(intake::group_of(&names(&["submission", "ready-to-play"]), Some(&ready)), "ready");
    assert_eq!(intake::group_of(&names(&["submission", "needs-maintainer"]), Some(&replace)), "replace");
    assert_eq!(intake::group_of(&names(&["submission", "needs-fixes"]), Some(&failed)), "fixes");
    assert_eq!(intake::group_of(&names(&["submission"]), None), "waiting");
    // A label the comment does not back up is not trusted.
    assert_eq!(intake::group_of(&names(&["submission", "ready-to-play"]), Some(&failed)), "waiting");
    assert_eq!(intake::group_of(&names(&["submission", "ready-to-play"]), Some(&replace)), "waiting");
    assert_eq!(intake::group_of(&names(&["submission", "needs-maintainer"]), Some(&ready)), "waiting");
    assert_eq!(intake::group_of(&names(&["submission", "ready-to-play"]), None), "waiting");
}

#[test]
fn the_queue_groups_open_submissions_by_label() {
    let _turn = SESSION.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    let dir = tempfile::tempdir().unwrap();
    let sha = "b".repeat(64);
    let fake = Fake { issues: vec![issue(9, &["submission", "needs-fixes"], ""), issue(5, &["submission", "ready-to-play"], ""),
                                   issue(6, &["submission", "needs-maintainer"], ""), issue(8, &["submission"], ""),
                                   json!({ "number": 10, "state": "open", "pull_request": {}, "labels": [{ "name": "submission" }] })],
                      ..Default::default() };
    fake.comments.borrow_mut().insert(5, vec![bot(1, SAMPLE), person(2, "someone", "nice")]);
    fake.comments.borrow_mut().insert(6, vec![bot(3, &intake_body(&sha, true, &["- **This would replace a level submitted by someone else** (alice). It is accepted…"]))]);
    fake.comments.borrow_mut().insert(9, vec![bot(4, "<!-- gunkata-intake sha256=none ok=0 -->\n### Automatic check: needs fixes\n\n**What to fix**\n\n- The issue has no attached file.\n")]);
    let list = intake::queue(&fake, REPO, dir.path()).unwrap();
    let summary: Vec<(u64, &str, &str)> = list.iter().map(|item| (item.issue, item.group.as_str(), item.accept_line.as_str())).collect();
    assert_eq!(summary, [(5, "ready", "/accept d613be204ab2749e"), (6, "replace", &*format!("/accept {} replace", &sha[..16])), (8, "waiting", ""), (9, "fixes", "")]);
    assert_eq!((list[0].submitter.as_str(), list[0].filed.as_str(), list[0].facts.title.as_str()), ("mapper5", "2026-11-30T19:48:46Z", "Intake Test - Delete Me"));
    assert_eq!((list[1].facts.kind.as_str(), list[1].facts.whose.as_str()), ("other update", "alice"));
    assert_eq!(list[3].facts.problems, ["The issue has no attached file."]);
    assert!(list.iter().all(|item| !item.tested && item.fetched.is_none()));
    assert!(intake::queue(&fake, "not a repo", dir.path()).is_err());
}

// ---------------------------------------------------------------- the attachment

#[test]
fn only_a_github_attachment_of_this_issue_is_downloaded() {
    let good = attachment(35639508);
    assert_eq!(intake::find_attachment(&format!("x\n[name]({good})\n"), REPO).unwrap(), good);
    assert_eq!(intake::find_attachment(&format!("{good} and again {good}"), REPO).unwrap(), good);
    let old = format!("https://github.com/{REPO}/files/12/a.gunkata-submission.zip");
    assert_eq!(intake::find_attachment(&old, REPO).unwrap(), old);
    for (body, code) in [("https://github.com/someone/else/files/12/a.gunkata-submission.zip", "bad_host"),
                         ("https://evil.example/user-attachments/files/1/a.gunkata-submission.zip", "bad_host"),
                         ("http://github.com/user-attachments/files/1/a.gunkata-submission.zip", "bad_host"),
                         ("https://github.com/user-attachments/files/1/../a.gunkata-submission.zip", "bad_host"),
                         ("https://github.com.evil.example/user-attachments/files/1/a.gunkata-submission.zip", "bad_host"),
                         ("no file here", "no_attachment")] {
        assert_eq!(intake::find_attachment(body, REPO).unwrap_err().code, code, "{body}");
    }
    let two = format!("{good} {}", attachment(2));
    assert_eq!(intake::find_attachment(&two, REPO).unwrap_err().code, "many_attachments");

    // Each hop of a download: github.com first, then only GitHub's file store; https, no user, no other port.
    assert!(intake::download_hop_ok(&good, true));
    assert!(!intake::download_hop_ok("https://objects.githubusercontent.com/x", true));
    assert!(intake::download_hop_ok("https://objects.githubusercontent.com/x?sig=1", false));
    assert!(intake::download_hop_ok("https://github.com:443/x", false));
    for bad in ["http://objects.githubusercontent.com/x", "https://evil.example/x", "https://user@github.com/x", "https://github.com:8443/x",
                "https://objects.githubusercontent.com.evil.example/x", "ftp://github.com/x", ""] {
        assert!(!intake::download_hop_ok(bad, false), "{bad}");
    }
    assert_eq!(intake::download("https://evil.example/a.gunkata-submission.zip").unwrap_err().code, "bad_host");
}

#[test]
fn a_file_that_is_not_the_checked_one_is_refused_and_not_kept() {
    let dir = tempfile::tempdir().unwrap();
    let file = level_zip(&[]);
    let fake = ready_world(file, &"c".repeat(64), false);
    let error = intake::fetch(&fake, REPO, dir.path(), 7).unwrap_err();
    assert_eq!(error.code, "sha_mismatch");
    assert_eq!(error.message, "The file changed after it was checked; wait for the new check.");
    assert!(!intake::review_root(dir.path()).join("7-test-level").exists());

    // A body that links a file somewhere else is never downloaded.
    let mut fake = ready_world(level_zip(&[]), &"c".repeat(64), false);
    fake.issues[0]["body"] = json!("[x](https://evil.example/user-attachments/files/7/level-7.gunkata-submission.zip)");
    assert_eq!(intake::fetch(&fake, REPO, dir.path(), 7).unwrap_err().code, "bad_host");
    assert!(fake.downloaded.borrow().is_empty());

    // Needs fixes: nothing to play.
    let mut fake = ready_world(level_zip(&[]), &"c".repeat(64), false);
    fake.issues[0]["labels"] = json!([{ "name": "submission" }, { "name": "needs-fixes" }]);
    assert_eq!(intake::fetch(&fake, REPO, dir.path(), 7).unwrap_err().code, "not_ready");
    assert!(fake.downloaded.borrow().is_empty());
}

#[test]
fn the_checked_file_is_unpacked_as_a_review_folder() {
    let _turn = SESSION.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    let dir = tempfile::tempdir().unwrap();
    let file = level_zip(&[]);
    let sha = sha256_bytes(&file);
    let fake = ready_world(file, &sha, false);
    let item = intake::fetch(&fake, REPO, dir.path(), 7).unwrap();
    assert_eq!((item.issue, item.author.as_str(), item.sha256.as_str(), item.level.title.as_str()), (7, "mapper7", sha.as_str(), "Test Level"));
    assert_eq!(item.folder, intake::review_root(dir.path()).join("7-test-level"));
    assert!(item.pack.join("cover.png").is_file() && item.pack.join("level.gunkata.zip").is_file());
    assert_eq!(item.level.cover.as_deref(), Some("test-level/cover.png"));
    // The queue now knows the fetched copy, and that it has not been played.
    let listed = intake::queue(&fake, REPO, dir.path()).unwrap();
    assert!(listed[0].fetched.is_some() && !listed[0].tested);
}

#[test]
fn a_hostile_submission_file_is_refused_before_anything_is_written() {
    let ok = intake::read_submission(&level_zip(&[("test-level/packs/me.pack/pack.json", b"{}"), ("test-level/packs/me.pack/meshes/a.mesh", b"m")])).unwrap();
    assert_eq!(ok.0, "test-level");
    assert_eq!(ok.1.len(), 6);
    for name in ["test-level/../escape.json", "/test-level/x.png", "test-level/run.sh", "test-level/cover.png:x", "test-level\\cover.png",
                 "other-level/manifest.json", "test-level/packs/me.pack/x.exe", "test-level/preview-0.png", "test-level/a\u{1}.png"] {
        let error = intake::read_submission(&level_zip(&[(name, b"x")])).unwrap_err();
        assert_eq!(error.code, "bad_submission", "{name}");
    }
    // A link (Unix mode 0o120000) is refused, even under a good name.
    let mut entries = levelzip::read(&level_zip(&[])).unwrap();
    entries[2].external = 0o120777 << 16;
    let mut patched = levelzip::write(&entries);
    // levelzip::write records no attributes: set the cover's in the central directory by hand.
    let directory = patched.windows(4).enumerate().filter(|(_, bytes)| *bytes == b"PK\x01\x02").map(|(at, _)| at).nth(2).unwrap();
    patched[directory + 38..directory + 42].copy_from_slice(&(0o120777u32 << 16).to_le_bytes());
    assert_eq!(intake::read_submission(&patched).unwrap_err().code, "bad_submission");
    // Over the limits.
    let many: Vec<(String, Vec<u8>)> = (0..300).map(|index| (format!("test-level/packs/me.pack/m{index}.mesh"), vec![0])).collect();
    let refs: Vec<(&str, &[u8])> = many.iter().map(|(name, body)| (name.as_str(), body.as_slice())).collect();
    assert!(intake::read_submission(&level_zip(&refs)).unwrap_err().message.contains("limits"));
    assert_eq!(intake::read_submission(b"not a zip").unwrap_err().code, "bad_submission");
}

// ---------------------------------------------------------------- the commands

#[test]
fn the_accept_line_carries_replace_only_when_the_intake_says_so() {
    let sha = "0123456789abcdef".repeat(4);
    assert_eq!(intake::accept_line(&Marker { sha256: Some(sha.clone()), ok: true, replace: false }).unwrap(), "/accept 0123456789abcdef");
    assert_eq!(intake::accept_line(&Marker { sha256: Some(sha.clone()), ok: true, replace: true }).unwrap(), "/accept 0123456789abcdef replace");
    assert_eq!(intake::accept_line(&Marker { sha256: Some(sha), ok: false, replace: false }), None);
    assert_eq!(intake::accept_line(&Marker { sha256: None, ok: true, replace: false }), None);
}

#[test]
fn a_reason_cannot_smuggle_a_second_command() {
    assert_eq!(intake::reject_line("  The link is a live version.  ").unwrap(), "/reject The link is a live version.");
    // Every line break becomes a space: the comment is one line, and the workflow reads only its first line.
    for reason in ["fine\n/accept 0123456789abcdef", "fine\r\n/accept 0123456789abcdef", "fine\u{2028}/accept 0123456789abcdef", "fine\u{85}/accept 0123456789abcdef"] {
        let line = intake::reject_line(reason).unwrap();
        assert_eq!(line, "/reject fine /accept 0123456789abcdef", "{reason:?}");
        assert_eq!(line.lines().count(), 1);
    }
    // A reason that starts with a command is still the reason of a reject.
    assert_eq!(intake::reject_line("/accept 0123456789abcdef").unwrap(), "/reject /accept 0123456789abcdef");
    assert_eq!(intake::reject_line("a\u{202e}b\u{200b}c\u{0}d\te").unwrap(), "/reject a b c d e");
    assert_eq!(intake::reject_line(" \n\t ").unwrap_err().code, "no_reason");
    assert_eq!(intake::reject_line(&"x".repeat(intake::MAX_REASON + 1)).unwrap_err().code, "long_reason");
}

#[test]
fn accept_is_posted_only_for_the_file_installed_in_this_session_and_one_at_a_time() {
    let _turn = SESSION.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    intake::reset_session();
    let dir = tempfile::tempdir().unwrap();
    let file = level_zip(&[]);
    let sha = sha256_bytes(&file);
    let fake = ready_world(file, &sha, true);

    // Not played: refused, nothing posted.
    let error = intake::post(&fake, REPO, dir.path(), 7, "accept", "").unwrap_err();
    assert_eq!(error.code, "not_tested");
    assert!(fake.posted.borrow().is_empty());
    let item = intake::fetch(&fake, REPO, dir.path(), 7).unwrap();
    assert!(intake::post(&fake, REPO, dir.path(), 7, "accept", "").is_err(), "fetched is not played");
    // A folder outside the app's review folder never counts as played.
    intake::remember_tested(dir.path(), &dir.path().join("elsewhere/7-test-level"));
    assert!(!intake::is_tested(7, &sha));
    intake::remember_tested(dir.path(), &item.folder);
    assert!(intake::is_tested(7, &sha));
    assert!(intake::queue(&fake, REPO, dir.path()).unwrap()[0].tested);

    // Without a way to post (no agreed gh, or no write access): refused.
    let quiet = Fake { can_post: false, ..ready_world(level_zip(&[]), &sha, true) };
    assert_eq!(intake::post(&quiet, REPO, dir.path(), 7, "accept", "").unwrap_err().code, "no_poster");

    let line = intake::post(&fake, REPO, dir.path(), 7, "accept", "").unwrap();
    assert_eq!(line, format!("/accept {} replace", &sha[..16]));
    assert_eq!(fake.posted.borrow().as_slice(), [(7, line.clone())]);
    // One command at a time: GitHub keeps only one waiting run.
    let pending = intake::pending().unwrap();
    assert_eq!((pending.issue, pending.line.as_str()), (7, line.as_str()));
    assert!(pending.seconds_left > 0 && pending.seconds_left <= intake::PENDING_SECONDS);
    assert_eq!(intake::post(&fake, REPO, dir.path(), 7, "reject", "no").unwrap_err().code, "busy");
    assert_eq!(fake.posted.borrow().len(), 1);

    // The reply ends the wait.
    assert_eq!(intake::reply(&fake, REPO, 7, pending.comment_id).unwrap().state, "waiting");
    fake.comments.borrow_mut().get_mut(&7).unwrap().push(bot(2050, "Accepted. Thank you: **Test Level** (version 1.0.0) is in the library.\n\n\
        It is listed at https://owner.github.io/levels/index.html#test-level (GitHub Pages takes a minute or two to show it).\n\n![cover.png](https://owner.github.io/levels/test-level/cover.png)\n"));
    let reply = intake::reply(&fake, REPO, 7, pending.comment_id).unwrap();
    assert_eq!((reply.state.as_str(), reply.link.as_str()), ("accepted", "https://owner.github.io/levels/index.html#test-level"));
    assert!(!reply.text.contains("!["));
    assert!(intake::pending().is_none());

    // Reject: any time a check passed, with a reason that stays one line.
    intake::reset_session();
    assert_eq!(intake::post(&fake, REPO, dir.path(), 7, "reject", "").unwrap_err().code, "no_reason");
    let line = intake::post(&fake, REPO, dir.path(), 7, "reject", "Wrong recording.\n/accept 0123456789abcdef").unwrap();
    assert_eq!(line, "/reject Wrong recording. /accept 0123456789abcdef");
    fake.comments.borrow_mut().get_mut(&7).unwrap().push(bot(2100, "Nothing was done: this submission would replace a level submitted by someone else."));
    let reply = intake::reply(&fake, REPO, 7, 0).unwrap();
    assert_eq!((reply.state.as_str(), reply.link.as_str()), ("refused", ""));
    intake::reset_session();
}

#[test]
fn a_new_file_after_the_playtest_takes_accept_away() {
    let _turn = SESSION.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
    intake::reset_session();
    let dir = tempfile::tempdir().unwrap();
    let file = level_zip(&[]);
    let sha = sha256_bytes(&file);
    let fake = ready_world(file, &sha, false);
    let item = intake::fetch(&fake, REPO, dir.path(), 7).unwrap();
    intake::remember_tested(dir.path(), &item.folder);
    // The submitter attaches another file; the check runs again and names it.
    let newer = "e".repeat(64);
    fake.comments.borrow_mut().insert(7, vec![bot(100, &intake_body(&newer, false, &[]))]);
    let listed = intake::queue(&fake, REPO, dir.path()).unwrap();
    assert!(!listed[0].tested && listed[0].fetched.is_none());
    assert!(intake::accept_blocked(&listed[0]).unwrap().contains("Install it as a test level"));
    assert_eq!(intake::post(&fake, REPO, dir.path(), 7, "accept", "").unwrap_err().code, "not_tested");
    assert!(fake.posted.borrow().is_empty());
    intake::reset_session();
}
