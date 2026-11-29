//! The addresses the app shows to people, in one place.
//!
//! TODO(owner): check `REPOSITORY_URL` once the repository is public, and set `TIP_URL` when there is
//! a tip page. While `TIP_URL` is empty the app shows no tip button and leaves the tip sentence out.

/// The project's repository: "Star on GitHub" opens it.
pub const REPOSITORY_URL: &str = "https://github.com/mikecerisano/gunkata";
/// Where "Leave a tip" leads. Empty: there is no tip button.
pub const TIP_URL: &str = "";
/// The list of third-party components and their licences, on the repository's page.
pub const LICENCES_PATH: &str = "/blob/main/app/THIRD_PARTY.md";

pub fn licences_url() -> String {
    format!("{REPOSITORY_URL}{LICENCES_PATH}")
}
