//! Long operations are a list of named steps. Between any two steps the user may cancel.
use crate::error::{err, Result};
use serde::Serialize;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::Duration;

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Progress {
    /// Position of the step in the job, from 1.
    pub step: usize,
    pub total: usize,
    pub label: String,
    /// "running", "done", "skipped", "failed" or "note" (a line of detail under the running step).
    pub state: String,
    pub detail: String,
}

pub struct Job<'a> {
    labels: Vec<String>,
    current: usize,
    cancel: &'a AtomicBool,
    report: &'a dyn Fn(Progress),
}

impl<'a> Job<'a> {
    pub fn new(labels: &[&str], cancel: &'a AtomicBool, report: &'a dyn Fn(Progress)) -> Self {
        Job { labels: labels.iter().map(|label| label.to_string()).collect(), current: 0, cancel, report }
    }

    pub fn cancel_flag(&self) -> &'a AtomicBool {
        self.cancel
    }

    fn emit(&self, state: &str, detail: &str) {
        (self.report)(Progress {
            step: self.current, total: self.labels.len(),
            label: self.labels.get(self.current.wrapping_sub(1)).cloned().unwrap_or_default(),
            state: state.into(), detail: detail.into(),
        });
    }

    /// Run the next step. A cancel request made before it starts stops the job here.
    pub fn step<T>(&mut self, work: impl FnOnce(&Self) -> Result<StepResult<T>>) -> Result<T> {
        self.current += 1;
        if self.cancel.load(Ordering::SeqCst) {
            self.emit("failed", "Cancelled before this step. Nothing in it was started.");
            return Err(err("cancelled", "Cancelled.", "Start again whenever you like: finished steps are not repeated."));
        }
        self.emit("running", "");
        match work(self) {
            Ok(StepResult::Done(value, detail)) => {
                self.emit("done", &detail);
                Ok(value)
            }
            Ok(StepResult::Skipped(value, detail)) => {
                self.emit("skipped", &detail);
                Ok(value)
            }
            Err(error) => {
                self.emit("failed", &error.message);
                Err(error)
            }
        }
    }

    /// A line of detail under the running step.
    pub fn note(&self, detail: &str) {
        self.emit("note", detail);
    }
}

pub enum StepResult<T> {
    Done(T, String),
    /// The step's result already existed from an earlier run.
    Skipped(T, String),
}

pub fn done<T>(value: T, detail: impl Into<String>) -> Result<StepResult<T>> {
    Ok(StepResult::Done(value, detail.into()))
}

pub fn skipped<T>(value: T, detail: impl Into<String>) -> Result<StepResult<T>> {
    Ok(StepResult::Skipped(value, detail.into()))
}

/// What the app is in the middle of. One long operation at a time; an update is installed only when there is none.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
enum Busy {
    #[default]
    Idle,
    /// A transfer to the headset, a game-file patch or a restore.
    Job,
    /// An update is replacing the app. Nothing else may start.
    Updating,
}

/// The one switch every long operation and the updater pass through, so an update never interrupts a
/// transfer to the headset or a patch, and neither starts while the app is being replaced.
#[derive(Default)]
pub struct Gate {
    state: Mutex<Busy>,
}

impl Gate {
    /// Claim the app for a job. Refused while another job runs or an update is being installed.
    pub fn begin_job(&self) -> Result<()> {
        let mut state = self.state.lock().unwrap();
        match *state {
            Busy::Idle => {
                *state = Busy::Job;
                Ok(())
            }
            Busy::Job => Err(err("busy", "Another operation is still running.", "Wait for it to finish, or cancel it.")),
            Busy::Updating => Err(err("updating", "Gunkata is installing an update and will restart in a moment.", "Try again after it has restarted.")),
        }
    }

    pub fn end_job(&self) {
        let mut state = self.state.lock().unwrap();
        if *state == Busy::Job {
            *state = Busy::Idle;
        }
    }

    pub fn job_running(&self) -> bool {
        *self.state.lock().unwrap() == Busy::Job
    }

    /// Claim the app for installing an update. False while a job runs: the install must wait.
    pub fn begin_update(&self) -> bool {
        let mut state = self.state.lock().unwrap();
        if *state == Busy::Idle {
            *state = Busy::Updating;
            true
        } else {
            false
        }
    }

    /// The install failed or was called off: jobs may run again.
    pub fn end_update(&self) {
        let mut state = self.state.lock().unwrap();
        if *state == Busy::Updating {
            *state = Busy::Idle;
        }
    }

    /// Wait until no job runs, then claim the app for the update. `deferred` is called once if it has to
    /// wait. Returns false, without claiming, when `give_up` becomes true first.
    pub fn begin_update_when_idle(&self, poll: Duration, give_up: &AtomicBool, deferred: &dyn Fn()) -> bool {
        let mut told = false;
        loop {
            if give_up.load(Ordering::SeqCst) {
                return false;
            }
            if self.begin_update() {
                return true;
            }
            if !told {
                deferred();
                told = true;
            }
            std::thread::sleep(poll);
        }
    }
}
