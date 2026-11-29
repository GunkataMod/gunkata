//! The addresses the app is built with. They are the defaults: `crate::remote` reads a small document
//! at start that can replace them, so a server can move without a new version of the app.

/// The project's repository: "Star on GitHub" opens it, and releases (updates) are published there.
pub const REPOSITORY_URL: &str = "https://github.com/mikecerisano/gunkata";
/// Where "Leave a tip" leads. Empty: there is no tip button.
pub const TIP_URL: &str = "";
/// The public level library: the index of the `mikecerisano/gunkata-levels` repository's Pages site.
/// It answers once that repository is public; until then the Library page says it could not be reached.
pub const INDEX_URL: &str = "https://mikecerisano.github.io/gunkata-levels/index.json";
/// The list of third-party components and their licences, on the repository's page.
pub const LICENCES_PATH: &str = "/blob/main/app/THIRD_PARTY.md";
/// The update manifest, under the repository's address: the newest release's `latest.json`.
pub const UPDATE_MANIFEST_PATH: &str = "/releases/latest/download/latest.json";

/// The remote config document (`app/remote-config.json` on the repository's default branch), and where
/// to look when that address does not answer. Only these two addresses are compiled in for it.
pub const CONFIG_URL: &str = "https://raw.githubusercontent.com/mikecerisano/gunkata/main/app/remote-config.json";
pub const CONFIG_FALLBACK_URL: &str = "https://mikecerisano.github.io/gunkata-levels/app-config.json";

pub fn licences_url(repository: &str) -> String {
    format!("{}{LICENCES_PATH}", repository.trim_end_matches('/'))
}
