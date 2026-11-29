//! adb, the one outside program the app drives: an installed copy when there is one, otherwise the copy inside the app.
use crate::adb::Adb;
use crate::error::{err, Result};
use crate::platform;
use crate::proc::{self, Limits};
use crate::settings::Settings;
use serde::Serialize;
use std::path::{Path, PathBuf};
use std::time::Duration;

#[derive(Debug, Clone, Serialize, Default)]
pub struct ToolStatus {
    pub name: String,
    pub found: bool,
    pub path: String,
    pub version: String,
    pub problem: String,
    pub help: Vec<String>,
    /// The copy that ships inside the app is the one in use.
    pub bundled: bool,
}

fn first_line(program: &Path, args: &[&str]) -> Option<String> {
    let mut command = platform::command(program);
    command.args(args);
    let output = proc::run(&mut command, Limits { timeout: Some(Duration::from_secs(15)), ..Default::default() }).ok()?;
    if !output.ok {
        return None;
    }
    let text = if output.stdout.trim().is_empty() { output.stderr } else { output.stdout };
    text.lines().next().map(|line| line.trim().to_string())
}

/// Which adb to run, and whether it is the app's own copy. A file the user chose comes first and is
/// never silently replaced; then an adb already installed on this computer (so the app shares its
/// server with SideQuest or Android Studio instead of restarting it); then the copy inside the app.
pub fn pick_adb(setting: &str, system: Option<PathBuf>, bundled: Option<PathBuf>) -> Option<(PathBuf, bool)> {
    if !setting.trim().is_empty() {
        return Some(PathBuf::from(setting.trim())).filter(|path| path.is_file()).map(|path| (path, false));
    }
    system.map(|path| (path, false)).or_else(|| bundled.map(|path| (path, true)))
}

pub fn adb_status(settings: &Settings) -> ToolStatus {
    let mut status = ToolStatus { name: "adb".into(), help: platform::adb_install_help(), ..Default::default() };
    let custom = !settings.adb_path.trim().is_empty();
    let system = if custom { None } else { platform::find_tool("adb") };
    // A system adb that does not answer (a broken install) falls back to the bundled copy.
    let mut candidates: Vec<(PathBuf, bool)> = pick_adb(&settings.adb_path, system, None).into_iter().collect();
    if !custom {
        candidates.extend(platform::bundled_adb().map(|path| (path, true)));
    }
    if candidates.is_empty() {
        status.problem = if custom { format!("There is no file at {}.", settings.adb_path) }
                         else { "adb (Android platform-tools) was not found in the app or on this computer.".into() };
        return status;
    }
    for (path, bundled) in candidates {
        status.path = path.to_string_lossy().to_string();
        if let Some(version) = first_line(&path, &["version"]) {
            status.found = true;
            status.bundled = bundled;
            status.version = version;
            status.help.clear();
            status.problem.clear();
            return status;
        }
        status.problem = "That file did not answer like adb.".into();
    }
    status
}

pub fn adb(settings: &Settings) -> Result<Adb> {
    let status = adb_status(settings);
    if status.found {
        Ok(Adb::new(status.path))
    } else {
        Err(err("no_adb", status.problem, "Open the Device page: it shows how to get adb."))
    }
}
