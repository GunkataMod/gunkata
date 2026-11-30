//! Run a child process with a time limit, optional cancellation and line-by-line output.
use crate::error::{err, io, Result};
use std::io::{BufRead, BufReader, Read};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc;
use std::time::{Duration, Instant};

#[derive(Debug, Clone)]
pub struct Output {
    pub ok: bool,
    pub stdout: String,
    pub stderr: String,
}

impl Output {
    /// The last non-empty line the process wrote, for error messages.
    pub fn last_line(&self) -> String {
        let pick = |text: &str| text.lines().rev().find(|line| !line.trim().is_empty()).map(|line| line.trim().to_string());
        pick(&self.stderr).or_else(|| pick(&self.stdout)).unwrap_or_else(|| "no output".into())
    }
}

#[derive(Default)]
pub struct Limits<'a> {
    pub timeout: Option<Duration>,
    /// When set and it becomes true, the child is killed. Only pass this for work that is safe to abandon.
    pub cancel: Option<&'a AtomicBool>,
    pub on_line: Option<&'a dyn Fn(&str)>,
    /// Called about ten times a second while the child runs, for progress the child does not print.
    pub on_tick: Option<&'a dyn Fn()>,
}

pub fn run(command: &mut Command, limits: Limits) -> Result<Output> {
    let name = command.get_program().to_string_lossy().to_string();
    let mut child = command.stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()
        .map_err(|error| io(&format!("Could not start {name}"), error))?;
    let stdout = child.stdout.take().expect("piped");
    let mut stderr = child.stderr.take().expect("piped");
    let (sender, receiver) = mpsc::channel::<String>();
    let reader = std::thread::spawn(move || {
        for line in BufReader::new(stdout).split(b'\n').map_while(|line| line.ok()) {
            if sender.send(String::from_utf8_lossy(&line).trim_end_matches('\r').to_string()).is_err() {
                break;
            }
        }
    });
    // What the child writes to stderr is kept as it arrives: a background process the child started (the adb
    // server, the first time) may hold that pipe open for ever too, and what adb itself said must not be lost.
    let said = std::sync::Arc::new(std::sync::Mutex::new(Vec::<u8>::new()));
    let (error_sender, error_receiver) = mpsc::channel::<()>();
    let keep = said.clone();
    std::thread::spawn(move || {
        let mut chunk = [0u8; 4096];
        loop {
            match stderr.read(&mut chunk) {
                Ok(0) | Err(_) => break,
                Ok(count) => keep.lock().unwrap().extend_from_slice(&chunk[..count]),
            }
        }
        let _ = error_sender.send(());
    });
    let started = Instant::now();
    let mut lines = Vec::new();
    let mut stopped: Option<&str> = None;
    let mut exited = None;
    loop {
        match receiver.recv_timeout(Duration::from_millis(if exited.is_some() { 300 } else { 100 })) {
            Ok(line) => {
                if let Some(callback) = limits.on_line {
                    callback(&line);
                }
                lines.push(line);
                continue;
            }
            Err(mpsc::RecvTimeoutError::Disconnected) => break,
            // The child is gone and nothing more arrived: a background process it started (the adb
            // server, the first time) may hold the pipe open for ever, so stop listening.
            Err(mpsc::RecvTimeoutError::Timeout) if exited.is_some() => break,
            Err(mpsc::RecvTimeoutError::Timeout) => {
                if let Some(tick) = limits.on_tick {
                    tick();
                }
            }
        }
        if let Ok(Some(status)) = child.try_wait() {
            exited = Some(status);
            continue;
        }
        if limits.cancel.is_some_and(|flag| flag.load(Ordering::SeqCst)) {
            stopped = Some("cancelled");
        } else if limits.timeout.is_some_and(|limit| started.elapsed() > limit) {
            stopped = Some("timeout");
        }
        if stopped.is_some() {
            crate::platform::kill_tree(&mut child);
            break;
        }
    }
    let status = match exited {
        Some(status) => status,
        None => child.wait().map_err(|error| io(&format!("Could not wait for {name}"), error))?,
    };
    drop(reader);
    let _ = error_receiver.recv_timeout(Duration::from_millis(500));
    let stderr = String::from_utf8_lossy(&said.lock().unwrap()).to_string();
    match stopped {
        Some("cancelled") => Err(err("cancelled", "Cancelled.", "")),
        Some(_) => Err(err("timeout", format!("{name} did not answer in time."),
                           "Check the USB cable and that the headset is awake, then try again.")),
        None => Ok(Output { ok: status.success(), stdout: lines.join("\n"), stderr }),
    }
}
