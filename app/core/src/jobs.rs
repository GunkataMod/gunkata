//! Long operations are a list of named steps. Between any two steps the user may cancel.
use crate::error::{err, Result};
use serde::Serialize;
use std::sync::atomic::{AtomicBool, Ordering};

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
