//! The Gunkata app without its window. Every function here can be driven from a test.
pub mod adb;
pub mod adbserver;
pub mod audio;
pub mod config;
pub mod device;
pub mod error;
pub mod fetcher;
pub mod hashing;
pub mod install;
pub mod intake;
pub mod jobs;
pub mod library;
pub mod mine;
pub mod log;
pub mod modkit;
pub mod ownership;
pub mod packs;
pub mod platform;
pub mod proc;
pub mod remote;
pub mod review;
pub mod sequences;
pub mod settings;
pub mod steam;
pub mod submit;
pub mod target;
pub mod tools;
pub mod update;
pub mod versions;
pub mod welcome;

use std::path::PathBuf;

/// Where the app keeps its files, and what the user has chosen.
#[derive(Debug, Clone)]
pub struct Env {
    pub data: PathBuf,
    /// The person's Downloads folder: where a submission file is written, so that it is easy to find.
    pub downloads: PathBuf,
    pub settings: settings::Settings,
    /// The addresses in use: the remote config kept from the last fetch, or the compiled values.
    pub remote: remote::Remote,
}

impl Env {
    pub fn load() -> Self {
        let data = platform::data_dir();
        let settings = settings::load(&data);
        let remote = remote::cached(&data);
        Env { data, downloads: platform::downloads_dir(), settings, remote }
    }

    /// The library to open: the user's choice, or the public one when they have made none.
    pub fn library_source(&self) -> &str {
        let chosen = self.settings.index_source.trim();
        if chosen.is_empty() { self.remote.index_url.trim() } else { chosen }
    }

    /// A public library address is known. False: only a folder or address the user sets works.
    pub fn public_library(&self) -> bool {
        !self.remote.index_url.trim().is_empty()
    }
}
