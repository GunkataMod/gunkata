//! One error type for the whole app: what happened, and what the person can do about it.
use serde::Serialize;

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct AppError {
    /// Stable identifier the UI and tests switch on.
    pub code: String,
    /// What happened, in a sentence.
    pub message: String,
    /// What to do next. May be empty.
    pub hint: String,
}

pub type Result<T> = std::result::Result<T, AppError>;

pub fn err(code: &str, message: impl Into<String>, hint: impl Into<String>) -> AppError {
    AppError { code: code.into(), message: message.into(), hint: hint.into() }
}

impl std::fmt::Display for AppError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{} {}", self.message, self.hint)
    }
}

impl std::error::Error for AppError {}

pub fn io(what: &str, error: std::io::Error) -> AppError {
    err("io", format!("{what}: {error}"), "Check the path exists, is writable and the disk is not full.")
}
