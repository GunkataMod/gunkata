//! A thin, typed wrapper around the `adb` program. Nothing here knows about Pistol Whip.
use crate::error::{err, AppError, Result};
use crate::platform;
use crate::proc::{self, Limits, Output};
use std::path::{Path, PathBuf};
use std::time::Duration;

pub const QUICK: Duration = Duration::from_secs(20);
pub const HASH: Duration = Duration::from_secs(300);
pub const TRANSFER: Duration = Duration::from_secs(3600);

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

    pub fn run(&self, args: &[&str], timeout: Duration) -> Result<Output> {
        let mut command = platform::command(&self.path);
        if let Some(serial) = &self.serial {
            command.args(["-s", serial]);
        }
        command.args(args);
        let output = proc::run(&mut command, Limits { timeout: Some(timeout), ..Default::default() })?;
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
        let output = self.run(&["push", &local.to_string_lossy(), remote], TRANSFER)?;
        if output.ok {
            Ok(())
        } else {
            Err(err("push_failed", format!("Copying to the headset failed: {}", output.last_line()),
                    "Check the cable and the free space on the headset, then run the step again."))
        }
    }

    pub fn pull(&self, remote: &str, local: &Path) -> Result<()> {
        let output = self.run(&["pull", remote, &local.to_string_lossy()], TRANSFER)?;
        if output.ok {
            Ok(())
        } else {
            Err(err("pull_failed", format!("Copying from the headset failed: {}", output.last_line()),
                    "Check the cable and the free space on this computer, then run the step again."))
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
