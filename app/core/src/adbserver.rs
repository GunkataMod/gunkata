//! The adb server: a background process the first adb command starts, and which outlives that command.
//!
//! Left alone it also outlives the app. On Windows it then keeps `platform-tools\adb.exe` open, so an update
//! or an uninstall cannot replace the file. So the app stops the server when it closes, but only a server it
//! started itself: one that was already running (Android Studio's, SideQuest's, the person's own) is not the
//! app's to stop.
//!
//! How "did we start it" is decided, and where it is recorded (`Tracker`):
//!   - before the app's first command to a device, the server's port is tried (`listening`). Nothing answering
//!     means the command about to run starts the server: it is ours. Something answering: it is not.
//!   - after every command, adb's own words are read. "daemon started successfully" means this command started
//!     a server (the first time, after the old one died, or after adb replaced a server of another version):
//!     ours from then on.
//!
//! A server that is ours is stopped with `kill-server`, by the adb that started it.
use crate::platform;
use crate::proc::{self, Limits};
use std::net::{Ipv4Addr, SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::Duration;

/// How long `kill-server` may take when the app closes.
pub const STOP_TIMEOUT: Duration = Duration::from_secs(5);

/// What adb prints (to stderr) when a command had to start the server.
const STARTED: &str = "daemon started successfully";

/// The port the adb server listens on: 5037, or what `ANDROID_ADB_SERVER_PORT` says, as adb itself reads it.
pub fn port() -> u16 {
    std::env::var("ANDROID_ADB_SERVER_PORT").ok().and_then(|text| text.trim().parse().ok()).filter(|port| *port != 0).unwrap_or(5037)
}

/// Whether something accepts connections on this computer's `port`. A short limit: on Windows a refused
/// connection to this computer is retried for a second or two before it is reported.
pub fn listening(port: u16) -> bool {
    TcpStream::connect_timeout(&SocketAddr::from((Ipv4Addr::LOCALHOST, port)), Duration::from_millis(300)).is_ok()
}

/// What `Tracker::stop` did.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Stopped {
    /// The app ran no adb command, or the server was running before it did: left alone.
    NotOurs,
    /// The app started a server, and it is no longer running.
    Gone,
    /// `kill-server` was run with this adb.
    Stopped(PathBuf),
    /// `kill-server` was run and failed, with the reason.
    Failed(PathBuf, String),
}

#[derive(Default)]
struct State {
    /// The port has been tried before a first command.
    asked: bool,
    /// The adb whose command started the server that is running, when the app started it.
    ours: Option<PathBuf>,
    /// The app is closing: no further command may start a server again.
    closed: bool,
}

/// The record of whether the adb server is the app's own. One for the whole app (`tracker()`); tests make their own.
#[derive(Default)]
pub struct Tracker {
    state: Mutex<State>,
}

impl Tracker {
    pub const fn new() -> Self {
        Tracker { state: Mutex::new(State { asked: false, ours: None, closed: false }) }
    }

    /// Call before a command that needs the server. The first time, `listening` is asked whether a server is
    /// already there. Returns false when the app is closing and the command must not run.
    pub fn before(&self, adb: &Path, listening: &dyn Fn() -> bool) -> bool {
        let mut state = self.state.lock().unwrap();
        if state.closed {
            return false;
        }
        if !state.asked {
            state.asked = true;
            state.ours = if listening() { None } else { Some(adb.to_path_buf()) };
        }
        true
    }

    /// Call after a command with everything adb wrote.
    pub fn after(&self, adb: &Path, said: &str) {
        if said.contains(STARTED) {
            self.state.lock().unwrap().ours = Some(adb.to_path_buf());
        }
    }

    /// The adb that started the running server, when the app did.
    pub fn ours(&self) -> Option<PathBuf> {
        self.state.lock().unwrap().ours.clone()
    }

    /// Refuse further commands (`before` returns false), or allow them again.
    pub fn close(&self, closed: bool) {
        self.state.lock().unwrap().closed = closed;
    }

    /// Stop the server if the app started it. Afterwards nothing is known again: a later command asks afresh.
    pub fn stop(&self, listening: &dyn Fn() -> bool, timeout: Duration) -> Stopped {
        let adb = {
            let mut state = self.state.lock().unwrap();
            state.asked = false;
            state.ours.take()
        };
        let Some(adb) = adb else { return Stopped::NotOurs };
        if !listening() {
            return Stopped::Gone;
        }
        // `platform::command`: no console window on Windows.
        let mut command = platform::command(&adb);
        command.arg("kill-server");
        match proc::run(&mut command, Limits { timeout: Some(timeout), ..Default::default() }) {
            Ok(output) if output.ok => Stopped::Stopped(adb),
            Ok(output) => Stopped::Failed(adb, output.last_line()),
            Err(error) => Stopped::Failed(adb, error.message),
        }
    }
}

static TRACKER: Tracker = Tracker::new();

/// The app's own record. `Adb` reports every command to it.
pub fn tracker() -> &'static Tracker {
    &TRACKER
}

/// When the app closes, and before an update replaces it: stop the adb server if the app started it, and say
/// what was done in a line for the log. `closing`: also refuse any further adb command, so that none starts
/// the server again behind the installer's back (`reopen` undoes that).
pub fn stop_ours(closing: bool) -> String {
    if closing {
        TRACKER.close(true);
    }
    let port = port();
    match TRACKER.stop(&|| listening(port), STOP_TIMEOUT) {
        Stopped::NotOurs => "adb server: not started by the app, left alone".into(),
        Stopped::Gone => "adb server: started by the app, already gone".into(),
        Stopped::Stopped(adb) => format!("adb server: started by the app, stopped ({})", adb.display()),
        Stopped::Failed(adb, reason) => format!("adb server: started by the app, could not be stopped with {}: {reason}", adb.display()),
    }
}

/// Allow adb commands again after `stop_ours(true)` (an update that failed to install).
pub fn reopen() {
    TRACKER.close(false);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_server_that_was_already_running_is_not_ours() {
        let tracker = Tracker::new();
        assert!(tracker.before(Path::new("adb"), &|| true));
        assert_eq!(tracker.ours(), None);
        // Asked once only: what the port says later (our own commands keep the server up) changes nothing.
        assert!(tracker.before(Path::new("adb"), &|| panic!("asked twice")));
        tracker.after(Path::new("adb"), "List of devices attached\n");
        assert_eq!(tracker.stop(&|| true, STOP_TIMEOUT), Stopped::NotOurs);
    }

    #[test]
    fn a_server_the_first_command_starts_is_ours() {
        let tracker = Tracker::new();
        assert!(tracker.before(Path::new("/app/adb"), &|| false));
        assert_eq!(tracker.ours(), Some(PathBuf::from("/app/adb")));
        // It has gone by the time the app closes: nothing is run (the path does not exist, so running it would fail).
        assert_eq!(tracker.stop(&|| false, STOP_TIMEOUT), Stopped::Gone);
        assert_eq!(tracker.stop(&|| true, STOP_TIMEOUT), Stopped::NotOurs, "stopped once");
    }

    #[test]
    fn a_server_adb_says_it_started_is_ours_whatever_was_there_before() {
        let tracker = Tracker::new();
        tracker.before(Path::new("/app/adb"), &|| true);
        tracker.after(Path::new("/app/adb"), "adb server version (39) doesn't match this client (41); killing...\n* daemon started successfully\n");
        assert_eq!(tracker.ours(), Some(PathBuf::from("/app/adb")));
    }

    #[test]
    fn a_closing_app_runs_no_more_commands_until_reopened() {
        let tracker = Tracker::new();
        tracker.close(true);
        assert!(!tracker.before(Path::new("adb"), &|| panic!("not asked while closing")));
        tracker.close(false);
        assert!(tracker.before(Path::new("adb"), &|| true));
    }

    #[test]
    fn the_port_is_tried_for_real() {
        let listener = std::net::TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
        let port = listener.local_addr().unwrap().port();
        assert!(listening(port));
        drop(listener);
        assert!(!listening(port));
    }
}
