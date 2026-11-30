//! A thin, typed wrapper around the `adb` program. Nothing here knows about Pistol Whip.
use crate::error::{err, AppError, Result};
use crate::adbserver;
use crate::platform;
use crate::proc::{self, Limits, Output};
use std::path::{Path, PathBuf};
use std::time::Duration;

pub const QUICK: Duration = Duration::from_secs(20);
pub const HASH: Duration = Duration::from_secs(300);
pub const TRANSFER: Duration = Duration::from_secs(3600);

/// How often a copy in progress is measured.
const WATCH_EVERY: Duration = Duration::from_millis(700);

/// What a long copy is watched with: a cancel switch (only for copies that are safe to abandon) and
/// a callback given (bytes arrived, bytes in all).
#[derive(Default, Clone, Copy)]
pub struct Watch<'a> {
    pub cancel: Option<&'a std::sync::atomic::AtomicBool>,
    pub on_bytes: Option<&'a dyn Fn(u64, u64)>,
}

#[derive(Debug, Clone)]
pub struct Adb {
    pub path: PathBuf,
    pub serial: Option<String>,
}

/// Quote one argument for the headset's shell. `adb shell` joins its arguments into one line,
/// so every path is wrapped here and the whole command is sent as a single string.
pub fn quote(text: &str) -> String {
    format!("'{}'", text.replace('\'', "'\\''"))
}

impl Adb {
    pub fn new(path: impl Into<PathBuf>) -> Self {
        Adb { path: path.into(), serial: None }
    }

    pub fn device(&self, serial: &str) -> Self {
        Adb { path: self.path.clone(), serial: Some(serial.to_string()) }
    }

    /// Every command here needs the adb server and starts it when none runs. Whether one was already running is
    /// noted before the first (`adbserver`), so that the app can stop, when it closes, a server it started.
    fn server_wanted(&self) -> Result<()> {
        let port = adbserver::port();
        if adbserver::tracker().before(&self.path, &|| adbserver::listening(port)) {
            Ok(())
        } else {
            Err(err("closing", "The app is closing.", "Start it again."))
        }
    }

    fn server_seen(&self, output: &Output) {
        adbserver::tracker().after(&self.path, &output.stderr);
        adbserver::tracker().after(&self.path, &output.stdout);
    }

    pub fn run(&self, args: &[&str], timeout: Duration) -> Result<Output> {
        let mut command = platform::command(&self.path);
        if let Some(serial) = &self.serial {
            command.args(["-s", serial]);
        }
        command.args(args);
        self.server_wanted()?;
        let output = proc::run(&mut command, Limits { timeout: Some(timeout), ..Default::default() })?;
        self.server_seen(&output);
        if !output.ok {
            if let Some(problem) = connection_problem(&output.stderr).or_else(|| connection_problem(&output.stdout)) {
                return Err(problem);
            }
        }
        Ok(output)
    }

    /// Run a shell line on the headset. Fails when the line exits non-zero.
    pub fn shell(&self, line: &str, timeout: Duration) -> Result<Output> {
        let output = self.run(&["shell", line], timeout)?;
        if output.ok {
            Ok(output)
        } else {
            Err(err("device_command_failed", format!("The headset refused a command: {}", output.last_line()),
                    "Check the headset is awake and still connected, then try again."))
        }
    }

    /// Like `shell`, but a non-zero exit is an answer (used for tests such as "does this file exist").
    pub fn shell_status(&self, line: &str, timeout: Duration) -> Result<Output> {
        self.run(&["shell", line], timeout)
    }

    pub fn push(&self, local: &Path, remote: &str) -> Result<()> {
        self.push_watched(local, remote, &Watch::default())
    }

    pub fn pull(&self, remote: &str, local: &Path) -> Result<()> {
        self.pull_watched(remote, local, &Watch::default())
    }

    /// Size in bytes of a file on the headset, when it is there.
    pub fn size(&self, remote: &str) -> Option<u64> {
        let output = self.shell_status(&format!("stat -c %s {}", quote(remote)), QUICK).ok()?;
        output.ok.then(|| output.stdout.split_whitespace().next()?.parse().ok()).flatten()
    }

    fn transfer(&self, args: &[&str], watch: &Watch, arrived: &dyn Fn() -> Option<u64>, total: u64) -> Result<Output> {
        let mut command = platform::command(&self.path);
        if let Some(serial) = &self.serial {
            command.args(["-s", serial]);
        }
        command.args(args);
        let last = std::cell::Cell::new(std::time::Instant::now());
        let tick = || {
            if last.get().elapsed() >= WATCH_EVERY {
                last.set(std::time::Instant::now());
                if let (Some(report), Some(have)) = (watch.on_bytes, arrived()) {
                    report(have.min(total), total);
                }
            }
        };
        let watched = watch.on_bytes.is_some() && total > 0;
        self.server_wanted()?;
        let output = proc::run(&mut command, Limits { timeout: Some(TRANSFER), cancel: watch.cancel, on_line: None,
                                                      on_tick: if watched { Some(&tick) } else { None } })?;
        self.server_seen(&output);
        if !output.ok {
            if let Some(problem) = connection_problem(&output.stderr).or_else(|| connection_problem(&output.stdout)) {
                return Err(problem);
            }
        }
        Ok(output)
    }

    /// Copy a file to the headset. With `watch.cancel`, a cancel stops the copy and removes what had arrived.
    pub fn push_watched(&self, local: &Path, remote: &str, watch: &Watch) -> Result<()> {
        let total = std::fs::metadata(local).map(|meta| meta.len()).unwrap_or(0);
        let output = self.transfer(&["push", &local.to_string_lossy(), remote], watch, &|| self.size(remote), total).map_err(|error| {
            if error.code == "cancelled" {
                // A part of a file must not stay where the game would read it.
                let _ = self.shell_status(&format!("rm -f {}", quote(remote)), QUICK);
            }
            error
        })?;
        if output.ok {
            Ok(())
        } else {
            // adb killed, or a connection that went away without a word, says nothing at all.
            let said = output.last_line();
            let reason = if said == "no output" { "the connection to the headset was lost".to_string() } else { said };
            Err(err("push_failed", format!("Copying to the headset failed: {reason}"),
                    "Check the cable and the free space on the headset, then run the step again."))
        }
    }

    /// Copy a file from the headset. A cancelled or failed copy leaves nothing at `local`.
    pub fn pull_watched(&self, remote: &str, local: &Path, watch: &Watch) -> Result<()> {
        let total = if watch.on_bytes.is_some() { self.size(remote).unwrap_or(0) } else { 0 };
        let result = self.transfer(&["pull", remote, &local.to_string_lossy()], watch,
                                   &|| std::fs::metadata(local).ok().map(|meta| meta.len()), total);
        match result {
            Ok(output) if output.ok => Ok(()),
            Ok(output) => {
                let _ = std::fs::remove_file(local);
                Err(err("pull_failed", format!("Copying from the headset failed: {}", output.last_line()),
                        "Check the cable and the free space on this computer, then run the step again."))
            }
            Err(error) => {
                let _ = std::fs::remove_file(local);
                Err(error)
            }
        }
    }

    /// sha256 of a file on the headset, computed there.
    pub fn sha256(&self, remote: &str) -> Result<String> {
        let output = self.shell(&format!("sha256sum {}", quote(remote)), HASH)?;
        let hash = output.stdout.split_whitespace().next().unwrap_or("").to_lowercase();
        if hash.len() == 64 && hash.chars().all(|c| c.is_ascii_hexdigit()) {
            Ok(hash)
        } else {
            Err(err("device_command_failed", format!("The headset did not return a hash for {remote}."),
                    "Try again. If it keeps happening the file may be missing."))
        }
    }

    pub fn exists(&self, remote: &str) -> Result<bool> {
        Ok(self.shell_status(&format!("[ -e {} ]", quote(remote)), QUICK)?.ok)
    }
}

/// Turn adb's own complaints into something a person can act on.
pub fn connection_problem(text: &str) -> Option<AppError> {
    let lower = text.to_lowercase();
    if lower.contains("unauthorized") {
        Some(err("unauthorized", "The headset has not allowed this computer to use USB debugging.",
                 "Put the headset on and choose \"Allow\" (tick \"Always allow from this computer\"). If no prompt appears, unplug and replug the cable."))
    } else if lower.contains("offline") {
        Some(err("offline", "The headset is connected but not responding.",
                 "Wake the headset, unplug and replug the cable, then look again."))
    } else if lower.contains("no devices/emulators found") || lower.contains("not found") && lower.contains("device") {
        Some(err("no_device", "The headset is no longer connected.",
                 "Plug it in with a data cable, wake it and look again."))
    } else if lower.contains("no permissions") {
        Some(err("no_permissions", "This computer may not talk to the headset over USB.",
                 "On Linux add a udev rule for the headset (or install the android-udev-rules package), replug the cable and look again."))
    } else if lower.contains("more than one device") {
        Some(err("several_devices", "More than one Android device is connected.", "Choose the headset on the Device page."))
    } else {
        None
    }
}
