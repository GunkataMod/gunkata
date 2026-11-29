//! The Gunkata app without its window. Every function here can be driven from a test.
pub mod adb;
pub mod audio;
pub mod device;
pub mod error;
pub mod hashing;
pub mod install;
pub mod jobs;
pub mod library;
pub mod modkit;
pub mod platform;
pub mod proc;
pub mod sequences;
pub mod settings;
pub mod tools;

use std::path::PathBuf;

/// Where the app keeps its files, and what the user has chosen.
#[derive(Debug, Clone)]
pub struct Env {
    pub data: PathBuf,
    pub settings: settings::Settings,
}

impl Env {
    pub fn load() -> Self {
        let data = platform::data_dir();
        let settings = settings::load(&data);
        Env { data, settings }
    }
}
