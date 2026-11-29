//! The ownership and platform check: the released app works only with a copy of Pistol Whip bought from the
//! Meta Quest Store, on a Meta Quest, in the one supported version, with a game data file it knows.
//!
//! It runs when a headset is found and again before every install and every patch. Five checks:
//!   1. device       the headset reports a Meta manufacturer and a Quest model (`data/quest_models.json`);
//!   2. game         the game is installed in the supported version;
//!   3. installer    the system recorded the Quest Store as the package's install source;
//!   4. certificate  the package is signed with the official certificate;
//!   5. game_file    the game data file is the original or a build the mod kit made.
//! The reference values for 3 and 4 are in `data/ownership.json`. While a list there is empty its check is
//! skipped and the result is logged as "ownership check not configured"; it never blocks anybody.
//!
//! Everything is read with a handful of quick adb queries: device properties, `dumpsys package`,
//! `pm list packages -i`. The certificate is normally taken from the short hash `dumpsys package` prints.
//! Only when a system does not print it does the app read the APK's signing block from the headset (a few
//! kilobytes from the end of base.apk, held in memory, never written to disk). The APK is never pulled.
//!
//! This is open source: someone determined can build the app without the check. It is here so that the
//! released app does what its owner intends, not as copy protection. A source build made with the
//! `dev-override` feature skips it when GUNKATA_SKIP_OWNERSHIP_CHECK=1; a release build has no such switch.
use crate::adb::{quote, Adb, QUICK};
use crate::error::{err, AppError, Result};
use crate::hashing::sha256_bytes;
use crate::{modkit, Env};
use serde::{Deserialize, Serialize};

/// The one sentence a blocked user is shown. The reason for this headset goes under it, smaller.
pub const MESSAGE: &str = "Gunkata works only with a copy of the game bought from the Meta Quest Store (version 1.6.0.2).";
/// The sentence when the copy of the game passed and only its data file on the headset is not a known one.
pub const GAME_FILE_MESSAGE: &str = "The game file on this headset is not one Gunkata knows, so nothing is sent to it until it is put right.";
pub const NOT_CONFIGURED: &str = "ownership check not configured";
pub const OVERRIDE_VARIABLE: &str = "GUNKATA_SKIP_OWNERSHIP_CHECK";

#[derive(Debug, Clone, Deserialize, PartialEq)]
pub struct Reference {
    pub package: String,
    pub version_name: String,
    #[serde(default)]
    pub version_code: Option<u64>,
    pub store_installers: Vec<String>,
    pub sideload_installers: Vec<String>,
    pub signature_hashes: Vec<String>,
    pub signing_certificate_sha256: Vec<String>,
}

impl Reference {
    /// The values the app was built with.
    pub fn bundled() -> Self {
        serde_json::from_str(include_str!("../data/ownership.json")).expect("ownership.json is valid")
    }

    /// The same with the store values taken out: what the file looked like before they were known.
    pub fn without_store_values(mut self) -> Self {
        self.store_installers.clear();
        self.signature_hashes.clear();
        self.signing_certificate_sha256.clear();
        self
    }

    pub fn installer_configured(&self) -> bool {
        !self.store_installers.is_empty()
    }

    pub fn certificate_configured(&self) -> bool {
        !self.signature_hashes.is_empty() || !self.signing_certificate_sha256.is_empty()
    }
}

#[derive(Debug, Clone, Deserialize)]
struct QuestModel {
    model: String,
}

#[derive(Debug, Clone, Deserialize)]
pub struct QuestModels {
    manufacturers: Vec<String>,
    model_prefix: String,
    models: Vec<QuestModel>,
}

impl QuestModels {
    pub fn bundled() -> Self {
        serde_json::from_str(include_str!("../data/quest_models.json")).expect("quest_models.json is valid")
    }

    pub fn accepts(&self, manufacturer: &str, model: &str) -> bool {
        let (manufacturer, model) = (manufacturer.trim().to_lowercase(), model.trim().to_lowercase());
        let prefix = self.model_prefix.to_lowercase();
        self.manufacturers.iter().any(|known| known.to_lowercase() == manufacturer)
            && (self.models.iter().any(|known| known.model.to_lowercase() == model) || (!prefix.is_empty() && model.starts_with(&prefix)))
    }
}

/// What `dumpsys package <package>` says about the package. Every field is "" or empty when the system did not print it.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct PackageDump {
    pub installed: bool,
    pub version_name: String,
    pub version_code: Option<u64>,
    /// installerPackageName, initiatingPackageName and originatingPackageName. "null" is kept as the system prints it.
    pub installer: String,
    pub initiating: String,
    pub originating: String,
    pub signing_version: String,
    /// The short hashes in `signatures:[...]`, lower case.
    pub signature_hashes: Vec<String>,
}

/// Parse `dumpsys package <package>`. Only the lines of that package's own entry are read: the dump also
/// lists other packages (queries, shared users) whose fields must not be mistaken for the game's.
/// Android versions differ in what they print and where; fields are found by name, wherever they are on a line.
pub fn parse_dump(text: &str, package: &str) -> PackageDump {
    let mut dump = PackageDump::default();
    let header = format!("Package [{package}]");
    let mut inside = false;
    for line in text.lines() {
        let trimmed = line.trim();
        if trimmed.starts_with("Package [") {
            // Another package's entry ends ours; a second entry for ours (a hidden system copy) is not read.
            if inside {
                break;
            }
            inside = trimmed.starts_with(&header);
            dump.installed |= inside;
            continue;
        }
        if !inside {
            continue;
        }
        // A heading at the left margin ("Queries:", "Shared users:") ends the entry.
        if !line.starts_with(' ') && !trimmed.is_empty() {
            break;
        }
        if let Some(rest) = trimmed.strip_prefix("signatures=") {
            dump.signature_hashes = signature_hashes(rest);
            continue;
        }
        for word in trimmed.split_whitespace() {
            let Some((key, value)) = word.split_once('=') else { continue };
            match key {
                "versionName" if dump.version_name.is_empty() => dump.version_name = value.to_string(),
                "versionCode" if dump.version_code.is_none() => dump.version_code = value.parse().ok(),
                "installerPackageName" if dump.installer.is_empty() => dump.installer = value.to_string(),
                "initiatingPackageName" if dump.initiating.is_empty() => dump.initiating = value.to_string(),
                "originatingPackageName" if dump.originating.is_empty() => dump.originating = value.to_string(),
                "apkSigningVersion" if dump.signing_version.is_empty() => dump.signing_version = value.to_string(),
                _ => {}
            }
        }
    }
    dump.installed &= !dump.version_name.is_empty();
    dump
}

/// The hashes in `PackageSignatures{1a2b3c version:2, signatures:[e1f8fb05], past signatures:[]}`.
fn signature_hashes(text: &str) -> Vec<String> {
    let Some(start) = text.find(" signatures:[").map(|at| at + " signatures:[".len()).or_else(|| text.find("{signatures:[").map(|at| at + "{signatures:[".len())) else {
        return Vec::new();
    };
    let Some(end) = text[start..].find(']') else { return Vec::new() };
    text[start..start + end].split(',').map(|hash| hash.trim().to_lowercase())
        .filter(|hash| !hash.is_empty() && hash.len() <= 8 && hash.chars().all(|c| c.is_ascii_hexdigit())).collect()
}

/// The installer in `pm list packages -i <package>`: a line "package:<package>  installer=<name>".
/// None when the system printed no such line. Other packages whose name merely starts the same are skipped.
pub fn parse_listed_installer(text: &str, package: &str) -> Option<String> {
    text.lines().find_map(|line| {
        let mut words = line.split_whitespace();
        if words.next()?.strip_prefix("package:")? != package {
            return None;
        }
        words.find_map(|word| word.strip_prefix("installer=")).map(str::to_string)
    })
}

fn none(name: &str) -> bool {
    name.is_empty() || name == "null"
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Check {
    /// "device", "game", "installer", "certificate" or "game_file".
    pub id: String,
    /// "pass", "fail" or "skipped".
    pub state: String,
    pub detail: String,
}

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Report {
    pub ok: bool,
    /// The reference values for the install source and the certificate are both filled in.
    pub configured: bool,
    /// `MESSAGE` when it did not pass, else "".
    pub message: String,
    /// Why, for this headset: the first check that failed.
    pub reason: String,
    pub checks: Vec<Check>,
    /// A source build with the developer override let it through.
    pub overridden: bool,
}

impl Report {
    pub fn state(&self, id: &str) -> &str {
        self.checks.iter().find(|check| check.id == id).map(|check| check.state.as_str()).unwrap_or("")
    }

    /// The refusal shown when an install or a patch is blocked.
    pub fn error(&self) -> AppError {
        err("ownership", MESSAGE, self.reason.clone())
    }
}

/// Whether the developer override applies: only in a build made with the `dev-override` feature, and only
/// when the variable is exactly "1". `compiled_in` is a parameter so both kinds of build can be tested.
pub fn override_applies(compiled_in: bool, variable: Option<&str>) -> bool {
    compiled_in && variable == Some("1")
}

#[cfg(feature = "dev-override")]
fn overridden() -> bool {
    override_applies(true, std::env::var(OVERRIDE_VARIABLE).ok().as_deref())
}

/// A build without the feature (every release) does not even read the variable.
#[cfg(not(feature = "dev-override"))]
fn overridden() -> bool {
    false
}

/// What the check is for. A patch or a restore decides about the game file itself (it needs the original
/// or a checked backup of it, and it is how a damaged copy is repaired), so check 5 is left to it.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Purpose {
    /// A headset was found, or a level is about to be installed.
    Install,
    /// The game file is about to be patched or restored.
    Patch,
}

struct Checks(Vec<Check>);

impl Checks {
    fn add(&mut self, id: &str, state: &str, detail: impl Into<String>) {
        self.0.push(Check { id: id.into(), state: state.into(), detail: detail.into() });
    }
}

/// Run the checks against the bundled reference values.
pub fn check(env: &Env, adb: &Adb, purpose: Purpose) -> Result<Report> {
    check_with(env, adb, purpose, &Reference::bundled())
}

/// Run the checks and refuse with the one plain message when they do not pass.
pub fn require(env: &Env, adb: &Adb, purpose: Purpose) -> Result<Report> {
    let report = check(env, adb, purpose)?;
    if report.ok { Ok(report) } else { Err(report.error()) }
}

pub fn check_with(env: &Env, adb: &Adb, purpose: Purpose, reference: &Reference) -> Result<Report> {
    let mut checks = Checks(Vec::new());
    let package = reference.package.as_str();

    // 1. A Meta Quest.
    let properties = adb.shell("getprop ro.product.manufacturer; getprop ro.product.model; getprop ro.product.device", QUICK)?;
    let mut lines = properties.stdout.lines().map(str::trim);
    let (manufacturer, model) = (lines.next().unwrap_or(""), lines.next().unwrap_or(""));
    if QuestModels::bundled().accepts(manufacturer, model) {
        checks.add("device", "pass", format!("{manufacturer} {model}"));
    } else {
        let name = format!("{manufacturer} {model}");
        checks.add("device", "fail", format!("This device ({}) is not a Meta Quest headset.", if name.trim().is_empty() { "unknown" } else { name.trim() }));
    }

    // 2. The game, in the supported version.
    let dump = parse_dump(&adb.shell_status(&format!("dumpsys package {package}"), QUICK)?.stdout, package);
    if !dump.installed {
        checks.add("game", "fail", "Pistol Whip is not installed on this headset.");
        for id in ["installer", "certificate", "game_file"] {
            checks.add(id, "skipped", "The game is not installed.");
        }
        return Ok(finish(env, reference, checks));
    }
    let code_differs = matches!((reference.version_code, dump.version_code), (Some(wanted), Some(found)) if wanted != found);
    if dump.version_name != reference.version_name || code_differs {
        checks.add("game", "fail", format!("This headset has Pistol Whip {}; Gunkata supports version {} only.", dump.version_name, reference.version_name));
    } else {
        checks.add("game", "pass", format!("Pistol Whip {}", dump.version_name));
    }

    // 3. Installed by the Quest Store.
    if !reference.installer_configured() {
        checks.add("installer", "skipped", NOT_CONFIGURED);
    } else {
        let listed = parse_listed_installer(&adb.shell_status(&format!("pm list packages -i {package}"), QUICK)?.stdout, package).unwrap_or_default();
        checks.add("installer", if installer_problem(reference, &dump, &listed).is_none() { "pass" } else { "fail" },
                   installer_problem(reference, &dump, &listed).unwrap_or_else(|| format!("Installed by {}.", if none(&dump.installer) { &listed } else { &dump.installer })));
    }

    // 4. Signed with the official certificate.
    if !reference.certificate_configured() {
        checks.add("certificate", "skipped", NOT_CONFIGURED);
    } else if !dump.signature_hashes.is_empty() && !reference.signature_hashes.is_empty() {
        // The normal path: the short hash the system prints. Every signer must be a known one.
        if dump.signature_hashes.iter().all(|hash| reference.signature_hashes.contains(hash)) {
            checks.add("certificate", "pass", "Signed with the official certificate.");
        } else {
            checks.add("certificate", "fail", "This copy of the game is not signed with the official certificate: it has been modified or repackaged.");
        }
    } else {
        // The system printed no short hash: read the signing block of the APK on the headset.
        match device_certificates(adb, package) {
            Ok(found) if !found.is_empty() && found.iter().all(|digest| reference.signing_certificate_sha256.contains(digest)) =>
                checks.add("certificate", "pass", "Signed with the official certificate (read from the game's package)."),
            Ok(found) if !found.is_empty() =>
                checks.add("certificate", "fail", "This copy of the game is not signed with the official certificate: it has been modified or repackaged."),
            Ok(_) => checks.add("certificate", "fail", "The signing certificate of the game on this headset could not be read."),
            Err(error) => checks.add("certificate", "fail", format!("The signing certificate of the game on this headset could not be read: {}", error.message)),
        }
    }

    // 5. A game data file the app knows.
    if purpose == Purpose::Patch {
        checks.add("game_file", "skipped", "The mod kit checks the game file itself.");
    } else {
        // A build another computer made is known from the record it left beside the file (`game_file_hinted`).
        let file = modkit::game_file_hinted(env, adb)?;
        match file.kind.as_str() {
            "stock" | "patched" => checks.add("game_file", "pass", file.label),
            // With the original saved here, the file is missing because a copy to the headset was cut off.
            "missing" if modkit::paths(&env.data).backup.is_file() => checks.add("game_file", "fail", "The game's data file is not on the headset: a copy to the headset did not finish. \
                                                  Press \"Patch my game\" on the Setup page to copy it again, or \"Restore original game\" in Settings."),
            "missing" => checks.add("game_file", "fail", "The game's data file is not on the headset. Start Pistol Whip once so it finishes installing."),
            // With the original saved here, one press puts a known file back: never a dead end.
            _ if modkit::paths(&env.data).backup.is_file() => checks.add("game_file", "fail", "The game's data file on this headset is not one this app has a record of: another tool, or another computer, changed it. \
                                                  Press \"Patch my game\" on the Setup page: Gunkata rebuilds it from the backup of your original on this computer and copies it to the headset (about 1.5 GB, one to two minutes). \
                                                  \"Restore original game\" in Settings puts the original back instead."),
            _ => checks.add("game_file", "fail", "The game's data file on this headset is neither the original nor a file Gunkata's mod kit built, and this computer has no backup of the original. \
                                                  Reinstall Pistol Whip from the Meta Quest Store (the game's cloud save keeps your scores), start it once, then set Gunkata up again."),
        }
    }
    Ok(finish(env, reference, checks))
}

/// Why the recorded install source is not the Quest Store, or None when it is.
fn installer_problem(reference: &Reference, dump: &PackageDump, listed: &str) -> Option<String> {
    let store = |name: &str| reference.store_installers.iter().any(|known| known == name);
    let sideload = |name: &str| reference.sideload_installers.iter().any(|known| known == name);
    let sideloaded = "This copy of the game was not installed by the Meta Quest Store (it was sideloaded).";
    // Whatever each query reports must be the store; at least one of them must report something.
    let reported: Vec<&str> = [dump.installer.as_str(), listed].into_iter().filter(|name| !name.is_empty()).collect();
    if reported.is_empty() {
        return Some("The headset did not say how the game was installed.".into());
    }
    if reported.iter().any(|name| none(name) || sideload(name)) {
        return Some(sideloaded.into());
    }
    if let Some(other) = reported.iter().find(|name| !store(name)) {
        return Some(format!("This copy of the game was installed by {other}, not by the Meta Quest Store."));
    }
    // An installer name can be claimed at install time (`adb install -i`); who started the install cannot.
    if [dump.initiating.as_str(), dump.originating.as_str()].into_iter().any(|name| !none(name) && sideload(name)) {
        return Some(sideloaded.into());
    }
    None
}

fn finish(env: &Env, reference: &Reference, checks: Checks) -> Report {
    let checks = checks.0;
    let configured = reference.installer_configured() && reference.certificate_configured();
    let failed = checks.iter().find(|check| check.state == "fail");
    let mut report = Report { ok: failed.is_none(), configured, message: String::new(), reason: failed.map(|check| check.detail.clone()).unwrap_or_default(),
                              checks: Vec::new(), overridden: false };
    if !configured {
        // For whoever maintains the app; a user is never told, and never blocked by a check that cannot run.
        crate::log::line(&env.data, &format!("{NOT_CONFIGURED}: the install source and certificate checks were skipped (app/core/data/ownership.json has empty lists)"));
    }
    if !report.ok && overridden() {
        crate::log::line(&env.data, &format!("ownership check overridden by {OVERRIDE_VARIABLE}: {}", report.reason));
        report.ok = true;
        report.overridden = true;
    }
    if !report.ok {
        // The copy of the game passed every check and only its data file is in question: that is not about where the game came from.
        report.message = if failed.is_some_and(|check| check.id == "game_file") { GAME_FILE_MESSAGE.into() } else { MESSAGE.into() };
        crate::log::line(&env.data, &format!("ownership check failed: {}", report.reason));
    }
    report.checks = checks;
    report
}

// ---------------------------------------------------------------- the certificate, from the APK's signing block

const SIGNING_BLOCK_MAGIC: &[u8; 16] = b"APK Sig Block 42";
/// APK Signature Scheme v2, v3 and v3.1 blocks: each starts with the signers and their certificates.
const SCHEME_IDS: [u32; 3] = [0x7109_871a, 0xf053_68c0, 0x1b93_ad61];
/// A signing block larger than this is not read. Real ones are a few kilobytes, at most a few hundred.
const BLOCK_LIMIT: u64 = 8 << 20;

/// Bytes `from..from + count` of a file on the headset, read as hex text so no binary passes through the shell.
fn read_range(adb: &Adb, path: &str, from: u64, count: u64) -> Result<Vec<u8>> {
    let output = adb.shell(&format!("tail -c +{} {} | head -c {count} | od -An -v -tx1", from + 1, quote(path)), crate::adb::HASH)?;
    let bytes: Option<Vec<u8>> = output.stdout.split_whitespace().map(|pair| u8::from_str_radix(pair, 16).ok()).collect();
    bytes.filter(|bytes| bytes.len() as u64 == count)
        .ok_or_else(|| err("device_command_failed", "The headset did not return the bytes that were asked for.", "Try again."))
}

fn le32(bytes: &[u8], at: usize) -> Option<u64> {
    bytes.get(at..at + 4).map(|found| u32::from_le_bytes(found.try_into().unwrap()) as u64)
}

fn le64(bytes: &[u8], at: usize) -> Option<u64> {
    bytes.get(at..at + 8).map(|found| u64::from_le_bytes(found.try_into().unwrap()))
}

/// Where the ZIP central directory starts, from the last bytes of the file (`tail_start` is their offset in it).
pub fn central_directory_offset(tail: &[u8]) -> Option<u64> {
    (0..=tail.len().checked_sub(22)?).rev().find(|&at| tail[at..at + 4] == [0x50, 0x4b, 0x05, 0x06]).and_then(|at| le32(tail, at + 16))
}

/// A length-prefixed (u32) slice at the front of `bytes`: (the slice, what follows it).
fn prefixed(bytes: &[u8]) -> Option<(&[u8], &[u8])> {
    let length = le32(bytes, 0)? as usize;
    Some((bytes.get(4..4 + length)?, &bytes[4 + length..]))
}

/// SHA-256 of each signer's first certificate in an APK signing block (the bytes before the central
/// directory, from the block's first size field to its magic). v2 and v3 signers start the same way.
pub fn certificates_in_block(block: &[u8]) -> Vec<String> {
    let mut found = Vec::new();
    let Some(end) = block.len().checked_sub(24) else { return found };
    let mut at = 8;
    while at + 12 <= end {
        let Some(length) = le64(block, at).map(|length| length as usize) else { break };
        let Some(pair) = at.checked_add(8).and_then(|start| block.get(start..start.checked_add(length)?)).filter(|pair| pair.len() >= 4) else { break };
        if SCHEME_IDS.contains(&(le32(pair, 0).unwrap_or(0) as u32)) {
            // value = signers; signer = signed data, ...; signed data = digests, certificates, ...
            let mut signers = prefixed(&pair[4..]).map(|(signers, _)| signers).unwrap_or(&[]);
            while let Some((signer, rest)) = prefixed(signers) {
                signers = rest;
                let certificate = prefixed(signer).and_then(|(signed, _)| prefixed(signed)).and_then(|(_, after_digests)| prefixed(after_digests))
                    .and_then(|(certificates, _)| prefixed(certificates)).map(|(certificate, _)| certificate);
                if let Some(certificate) = certificate {
                    let digest = sha256_bytes(certificate);
                    if !found.contains(&digest) {
                        found.push(digest);
                    }
                }
            }
        }
        at += 8 + length;
    }
    found
}

/// The signing certificates of the installed package, read from the signing block of its base.apk on the
/// headset. Three small reads; nothing is written to this computer.
pub fn device_certificates(adb: &Adb, package: &str) -> Result<Vec<String>> {
    let unreadable = |what: &str| err("device_command_failed", what.to_string(), "Try again.");
    let listed = adb.shell(&format!("pm path {package}"), QUICK)?;
    let path = listed.stdout.lines().filter_map(|line| line.trim().strip_prefix("package:")).find(|path| path.ends_with("/base.apk"))
        .ok_or_else(|| unreadable("The headset did not say where the game's package is."))?.to_string();
    let size: u64 = adb.shell(&format!("wc -c < {}", quote(&path)), QUICK)?.stdout.trim().parse()
        .map_err(|_| unreadable("The headset did not say how large the game's package is."))?;
    let tail_length = size.min(65_557);
    let tail = read_range(adb, &path, size - tail_length, tail_length)?;
    let directory = central_directory_offset(&tail).filter(|&offset| offset >= 32 && offset <= size)
        .ok_or_else(|| unreadable("The game's package on the headset is not a readable APK."))?;
    let footer = read_range(adb, &path, directory - 24, 24)?;
    if &footer[8..] != SIGNING_BLOCK_MAGIC {
        return Ok(Vec::new());
    }
    let block_size = le64(&footer, 0).unwrap_or(0).saturating_add(8);
    if block_size < 32 || block_size > BLOCK_LIMIT || block_size > directory {
        return Ok(Vec::new());
    }
    Ok(certificates_in_block(&read_range(adb, &path, directory - block_size, block_size)?))
}
