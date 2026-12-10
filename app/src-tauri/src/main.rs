//! The window. Every command here is a few lines over `gunkata_core`, where the logic and its tests live.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use base64::Engine;
use serde::Serialize;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use tauri::{AppHandle, Emitter, Manager, State};
use gunkata_core::error::{err, AppError, Result};
use gunkata_core::jobs::{Job, Progress};
use gunkata_core::jobs::Gate;
use gunkata_core::{adbserver, config, device, fetcher, install, library, intake, mine, modkit, ownership, packs, platform, remote, review, settings, steam, submit, target, tools, update, welcome, Env};
use gunkata_core::target::Target;

mod updates;

/// At most one long operation runs at a time, and an update is installed only when none does (`Gate`).
/// `cancel` is read between a job's steps.
#[derive(Default)]
struct Running {
    gate: Arc<Gate>,
    cancel: Arc<AtomicBool>,
    view: Arc<Mutex<JobView>>,
}

async fn blocking<T: Send + 'static>(work: impl FnOnce() -> Result<T> + Send + 'static) -> Result<T> {
    tauri::async_runtime::spawn_blocking(work).await
        .unwrap_or_else(|error| Err(err("internal", format!("The app hit an internal error: {error}"), "Try again; if it repeats, restart the app.")))
}

/// Run `work` on the target the window names: "steam" (the Steam copy of the game on this PC) or a headset's serial.
fn on_target<T>(env: &Env, target: &str, serial: &str, work: impl FnOnce(&dyn Target) -> Result<T>) -> Result<T> {
    if target == "steam" {
        if !steam::supported() {
            return Err(target::refuse_steam_here());
        }
        let kit = steam::HelperKit { env };
        return work(&target::Steam { system: &steam::RealSystem, kit: &kit });
    }
    let adb = headset(env, serial)?;
    work(&target::Quest { adb: &adb })
}

/// Install a level from "My levels" on the target the window names, through the same checks as a library level.
fn install_mine(env: &Env, target: &str, serial: &str, request: &install::Request, job: &mut Job) -> Result<install::Installed> {
    if target == "steam" {
        if !steam::supported() {
            return Err(target::refuse_steam_here());
        }
        let kit = steam::HelperKit { env };
        return mine::install_to(env, install::Dest::Steam(&steam::RealSystem, &kit), request, job);
    }
    let adb = headset(env, serial)?;
    mine::install_to(env, install::Dest::Quest(&adb), request, job)
}

fn headset(env: &Env, serial: &str) -> Result<gunkata_core::adb::Adb> {
    if serial.is_empty() {
        return Err(err("no_device", "No headset is selected.", "Open the Device page and connect your headset."));
    }
    Ok(tools::adb(&env.settings)?.device(serial))
}

#[derive(Serialize)]
struct Overview {
    settings: settings::Settings,
    data_dir: String,
    adb: tools::ToolStatus,
    /// A public library address is compiled in. False: only a folder or address the user sets works.
    public_library: bool,
    version: &'static str,
    /// The song helper (yt-dlp), which is not part of the app: found on this computer, installed at the user's request, or absent.
    song_helper: fetcher::HelperStatus,
    /// Where a helper the app installs is kept, and where fetched songs are kept.
    song_helper_home: String,
    song_cache_dir: String,
    song_cache_bytes: u64,
    song_cache_files: usize,
    /// "owner/name" of the index repository submissions go to.
    repository: String,
    licences: Vec<&'static str>,
    /// This is the very first launch on this computer: show the welcome note. True at most once, ever.
    welcome: bool,
    /// The project's repository, the tip page ("" when there is none) and the list of licences (core/src/config.rs).
    repository_url: String,
    tip_url: String,
    licences_url: String,
    /// From the remote config: a line to show ("" for none), the backend ("" for none) and its feature switches,
    /// and whether this version is older than the config allows.
    motd: String,
    api_base: String,
    features: std::collections::BTreeMap<String, bool>,
    update_required: bool,
    /// Levels may bring enemy packs of their own (the remote config can switch this off; on when it says nothing).
    packs_enabled: bool,
    /// The Steam copy of the game can be used here (the Windows app). Elsewhere the app says only that Windows has it.
    steam_supported: bool,
    /// From the remote config: news about the library, shown once per id (`settings.notes_seen`). None: nothing.
    notes: Option<remote::Notes>,
    /// From the remote config: library levels listed first with a label on their cards. None: none.
    featured: Option<remote::Featured>,
}

/// Whether this start is the first one ever, decided once in `main` before anything writes to the data folder.
struct FirstLaunch(Mutex<bool>);

#[tauri::command]
async fn overview(first: State<'_, FirstLaunch>) -> Result<Overview> {
    // Handed out once: a page reload within the same run does not bring the note back.
    let welcome = std::mem::replace(&mut *first.0.lock().unwrap(), false);
    blocking(move || {
        let env = Env::load();
        let (song_cache_bytes, song_cache_files) = fetcher::cache_size(&env.data);
        let remote = env.remote.clone();
        Ok(Overview { adb: tools::adb_status(&env.settings), public_library: env.public_library(), data_dir: env.data.to_string_lossy().to_string(),
                      song_helper: fetcher::status(&env), song_helper_home: fetcher::own_path(&env.data).to_string_lossy().to_string(),
                      song_cache_dir: fetcher::cache_dir(&env.data).to_string_lossy().to_string(), song_cache_bytes, song_cache_files, repository: env.settings.repository().to_string(),
                      licences: submit::LICENCES.to_vec(), welcome, licences_url: config::licences_url(&remote.repository_url),
                      update_required: remote.too_old(VERSION), packs_enabled: remote.packs_enabled(), repository_url: remote.repository_url, tip_url: remote.tip_url,
                      motd: remote.motd, api_base: remote.api_base, features: remote.features, steam_supported: steam::supported(), notes: remote.notes, featured: remote.featured,
                      settings: env.settings, version: VERSION })
    }).await
}

#[tauri::command]
async fn save_settings(settings: settings::Settings) -> Result<()> {
    blocking(move || settings::save(&platform::data_dir(), &settings)).await
}

#[derive(Serialize)]
struct Connected {
    #[serde(flatten)]
    device: device::Device,
    game: Option<device::GameInfo>,
    /// The ownership and platform check, run as soon as a headset with the game is found. Installs and patches run it again.
    ownership: Option<ownership::Report>,
    error: Option<AppError>,
}

#[derive(Serialize)]
struct Devices {
    adb: tools::ToolStatus,
    devices: Vec<Connected>,
    /// Shown when nothing is connected.
    help: Vec<String>,
    supported_modkit_version: String,
}

#[tauri::command]
async fn devices() -> Result<Devices> {
    blocking(|| {
        let env = Env::load();
        let status = tools::adb_status(&env.settings);
        let mut connected = Vec::new();
        if status.found {
            let adb = gunkata_core::adb::Adb::new(&status.path);
            for found in device::list_devices(&adb)? {
                let headset = adb.device(&found.serial);
                let (game, mut error) = if found.usable {
                    match device::game_info(&headset) {
                        Ok(game) => (Some(game), None),
                        Err(error) => (None, Some(error)),
                    }
                } else {
                    (None, None)
                };
                let mut owned = None;
                if game.as_ref().is_some_and(|game| game.installed) {
                    match ownership::check(&env, &headset, ownership::Purpose::Install) {
                        Ok(report) => owned = Some(report),
                        Err(problem) => error = Some(problem),
                    }
                }
                connected.push(Connected { device: found, game, ownership: owned, error });
            }
        }
        Ok(Devices { adb: status, devices: connected, help: device::nothing_connected_help(), supported_modkit_version: modkit::supported_version() })
    }).await
}

#[derive(Serialize)]
struct LibraryView {
    #[serde(flatten)]
    index: library::Index,
    ratings: library::Ratings,
    /// "fresh", "unchanged" (the server said the kept copy is current) or "offline" (the kept copy, unchecked).
    how: &'static str,
    /// The library is on the web, so each level has a page that can be opened in the browser.
    has_pages: bool,
    /// With how == "offline": why the library itself could not be read, in plain terms.
    problem: Option<AppError>,
}

fn library_cache(env: &Env) -> PathBuf {
    env.data.join("library-cache")
}

/// The index and the ratings: two files, each fetched once and afterwards only asked about (ETag, date).
#[tauri::command]
async fn load_library() -> Result<LibraryView> {
    blocking(|| {
        let env = Env::load();
        let source = library::parse_source(env.library_source())?;
        // The built-in public library not answering is not the user's mistake: the reason says so, and what still works.
        let library::Loaded { index, how, problem } = library::load_index_saved(&source, &library_cache(&env), env.settings.index_source.trim().is_empty())?;
        let ratings = library::load_ratings(&source, Some(&library_cache(&env)));
        let mut index = index;
        // Each level's page on the library's site, as a whole address, where the library is on the web.
        for level in &mut index.levels {
            level.page = library::page_url(&source, level);
        }
        let has_pages = index.levels.first().is_some_and(|level| level.page.is_some());
        Ok(LibraryView { index, ratings, how, has_pages, problem })
    }).await
}

/// A cover or preview frame from the library, as a data: URL the page can show.
#[tauri::command]
async fn library_image(path: String, review: Option<bool>) -> Result<String> {
    blocking(move || {
        let env = Env::load();
        let bytes = if review == Some(true) {
            review::read_image(&intake::review_root(&env.data), &path)?
        } else {
            library::read_image(&library::parse_source(env.library_source())?, &path)?
        };
        let kind = if path.to_lowercase().ends_with(".jpg") || path.to_lowercase().ends_with(".jpeg") { "jpeg" } else { "png" };
        Ok(format!("data:image/{kind};base64,{}", base64::engine::general_purpose::STANDARD.encode(bytes)))
    }).await
}

/// The library entry and local folder of a level: from the library, or a submission under review.
fn level_of(env: &Env, slug: &str, review_folder: Option<&PathBuf>) -> Result<(library::LevelEntry, PathBuf)> {
    if let Some(folder) = review_folder {
        let item = review::read(folder)?;
        return Ok((item.level, item.pack));
    }
    let source = library::parse_source(env.library_source())?;
    let (index, _) = library::load_index_cached(&source, Some(&library_cache(env)))?;
    let entry = library::find(&index, slug)?.clone();
    let folder = library::prepare_level(&source, &entry, &env.data.join("levels"))?;
    Ok((entry, folder))
}

#[tauri::command]
async fn check_audio(slug: String, audio: PathBuf, review: Option<PathBuf>) -> Result<install::AudioReport> {
    blocking(move || {
        let env = Env::load();
        let (_, folder) = level_of(&env, &slug, review.as_ref())?;
        install::check_audio(&env, &folder, &audio)
    }).await
}

/// How the song of a level would be had, without doing anything: the window decides from this whether to ask.
#[tauri::command]
async fn song_plan(slug: String, review: Option<PathBuf>) -> Result<install::SongPlan> {
    blocking(move || {
        let env = Env::load();
        let entry = match &review {
            Some(folder) => review::read(folder)?.level,
            None => {
                let source = library::parse_source(env.library_source())?;
                let (index, _) = library::load_index_cached(&source, Some(&library_cache(&env)))?;
                library::find(&index, &slug)?.clone()
            }
        };
        Ok(install::song_plan(&env, &entry))
    }).await
}

/// "remove" the copy of the song helper the app installed, or just say what there is. Installing and updating
/// download a program, so they are jobs (`start_job`, "helper_install" and "helper_update"): shown with progress
/// and stoppable. The app never does any of these unasked.
#[tauri::command]
async fn song_helper(action: String) -> Result<fetcher::HelperStatus> {
    blocking(move || {
        let env = Env::load();
        if action == "remove" {
            fetcher::remove(&env)?;
        }
        Ok(fetcher::status(&env))
    }).await
}

#[tauri::command]
async fn clear_song_cache() -> Result<()> {
    blocking(|| fetcher::clear_cache(&platform::data_dir())).await
}

/// Open an address in the browser. Only plain https links: a level's source link, its page on the index,
/// its rating thread, the new-issue page. Nothing is sent by the app itself.
#[tauri::command]
async fn open_url(url: String) -> Result<()> {
    blocking(move || {
        if let Some(problem) = library::browser_link_problem(&url) {
            return Err(err("bad_link", format!("That link cannot be opened: {problem}."), ""));
        }
        platform::open_external(&url).map_err(|error| err("open_failed", format!("The browser could not be opened: {error}"), "Copy the link and open it yourself."))
    }).await
}

/// Show a file the app wrote (a submission, in the Downloads folder) in the system's file manager, selected,
/// ready to be dragged; or a folder inside the app's data folder.
#[tauri::command]
async fn reveal(path: PathBuf) -> Result<()> {
    blocking(move || {
        let folder = if path.is_dir() { path.clone() } else { path.parent().map(PathBuf::from).unwrap_or_default() };
        if !platform::may_reveal(&path, &platform::data_dir(), &platform::downloads_dir()) {
            return Err(err("bad_path", "Only folders and files the app wrote can be shown.", ""));
        }
        let shown = if path.is_file() { platform::reveal_file(&path) } else { platform::open_external(&folder.to_string_lossy()) };
        shown.map_err(|error| err("open_failed", format!("The folder could not be opened: {error}"), ""))
    }).await
}

#[derive(Serialize)]
struct ImportedLevel {
    id: String,
    title: String,
    outcome: String,
}

#[derive(Serialize)]
struct MyLevels {
    levels: Vec<mine::Entry>,
    rejected: Vec<mine::Rejected>,
    /// What this call took in from the inbox (left there by tools/add_to_app.py): "added", "updated" or "same".
    imported: Vec<ImportedLevel>,
    inbox: String,
}

/// "My levels": the levels the person built, after taking in whatever waits in the inbox. Called at launch and
/// whenever the window regains focus. Nothing here is sent anywhere.
#[tauri::command]
async fn my_levels() -> Result<MyLevels> {
    blocking(|| {
        let env = Env::load();
        // The hand-off tool reads which app made the folder, to tell whether it is new enough.
        mine::mark_ready(&env.data, VERSION);
        let imported = mine::import_inbox(&env);
        for rejected in &imported.rejected {
            gunkata_core::log::line(&env.data, &format!("my levels: refused {} from the inbox: {} — {}", rejected.name, rejected.code, rejected.message));
        }
        Ok(MyLevels { levels: mine::list(&env), rejected: mine::rejected(&env),
                      imported: imported.added.into_iter().map(|added| ImportedLevel { id: added.entry.id, title: added.entry.title, outcome: added.outcome }).collect(),
                      inbox: mine::inbox(&env.data).to_string_lossy().to_string() })
    }).await
}

/// "Add a level I built": the ZIP the person chose, checked and kept by the app. Their file is only read.
#[tauri::command]
async fn my_level_add(path: PathBuf) -> Result<mine::Added> {
    blocking(move || mine::add(&Env::load(), &path)).await
}

/// "Remove from My levels": the app's copy only; the person's file and any copy in a game stay.
#[tauri::command]
async fn my_level_remove(id: String) -> Result<()> {
    blocking(move || mine::remove(&Env::load(), &id)).await
}

/// "Put back the previous build": the build an update replaced becomes the current one again (pressing again undoes it).
#[tauri::command]
async fn my_level_restore(id: String) -> Result<mine::Entry> {
    blocking(move || mine::restore_previous(&Env::load(), &id)).await
}

/// A kept level's cover, as a data: URL the page can show.
#[tauri::command]
async fn my_level_cover(id: String) -> Result<String> {
    blocking(move || {
        let bytes = mine::cover(&Env::load(), &id)?;
        let kind = if bytes.starts_with(b"\xff\xd8\xff") { "jpeg" } else { "png" };
        Ok(format!("data:image/{kind};base64,{}", base64::engine::general_purpose::STANDARD.encode(bytes)))
    }).await
}

/// Forget one refused inbox file, or all of them.
#[tauri::command]
async fn my_levels_dismiss(name: Option<String>) -> Result<()> {
    blocking(move || {
        mine::dismiss_rejected(&Env::load(), name.as_deref());
        Ok(())
    }).await
}

#[tauri::command]
async fn submit_describe(level: PathBuf) -> Result<submit::Described> {
    blocking(move || submit::describe(&level)).await
}

fn maintainer(env: &Env) -> Result<()> {
    if env.settings.maintainer { Ok(()) } else { Err(err("not_maintainer", "The Maintainer page is switched off.", "Switch it on in Settings.")) }
}

fn review_session_of(env: &Env) -> intake::SessionView {
    intake::SessionView { account: intake::account(), gh_found: intake::find_gh(&env.settings.gh_path).is_some(), pending: intake::pending(),
                          repository: env.settings.repository().to_string(), tested: intake::tested() }
}

#[derive(Serialize)]
struct ReviewQueue {
    items: Vec<intake::Submission>,
    session: intake::SessionView,
}

/// The library's open submissions, read from GitHub now, for the Maintainer page.
#[tauri::command]
async fn review_queue() -> Result<ReviewQueue> {
    blocking(|| {
        let env = Env::load();
        maintainer(&env)?;
        let items = intake::queue(&intake::Live::now(), env.settings.repository(), &env.data)?;
        Ok(ReviewQueue { items, session: review_session_of(&env) })
    }).await
}

/// What this session holds (the agreed GitHub account, the command waiting for a reply). Reads nothing from GitHub.
#[tauri::command]
async fn review_session() -> Result<intake::SessionView> {
    blocking(|| {
        let env = Env::load();
        maintainer(&env)?;
        Ok(review_session_of(&env))
    }).await
}

/// The maintainer pressed "Use my GitHub CLI": run it (read-only) to learn the account and its access. `false`
/// forgets it again.
#[tauri::command]
async fn review_use_gh(enable: bool) -> Result<intake::SessionView> {
    blocking(move || {
        let env = Env::load();
        maintainer(&env)?;
        if !enable {
            intake::set_account(None);
            return Ok(review_session_of(&env));
        }
        let gh = intake::find_gh(&env.settings.gh_path).ok_or_else(|| err("no_gh", "The GitHub CLI (gh) was not found on this computer.",
            "Install it from cli.github.com and sign in with \"gh auth login\", or copy the lines this page shows."))?;
        intake::set_account(Some(intake::gh_account(&gh, env.settings.repository())?));
        Ok(review_session_of(&env))
    }).await
}

/// Download a submission's checked file and keep it as a review folder; refused unless it is the checked file.
#[tauri::command]
async fn review_fetch(issue: u64) -> Result<review::Item> {
    blocking(move || {
        let env = Env::load();
        maintainer(&env)?;
        intake::fetch(&intake::Live::now(), env.settings.repository(), &env.data, issue)
    }).await
}

/// The `/reject` line a reason makes, to copy.
#[tauri::command]
async fn review_reject_line(reason: String) -> Result<String> {
    blocking(move || intake::reject_line(&reason)).await
}

/// Post "/accept …" (action "accept") or "/reject <reason>" on a submission through the maintainer's gh.
#[tauri::command]
async fn review_post(issue: u64, action: String, reason: Option<String>) -> Result<String> {
    blocking(move || {
        let env = Env::load();
        maintainer(&env)?;
        let line = intake::post(&intake::Live::now(), env.settings.repository(), &env.data, issue, &action, reason.as_deref().unwrap_or(""))?;
        gunkata_core::log::line(&env.data, &format!("review: posted \"{line}\" on #{issue}"));
        Ok(line)
    }).await
}

/// The workflow's reply to the command comment `after` (0: the newest command on the issue).
#[tauri::command]
async fn review_reply(issue: u64, after: u64) -> Result<intake::Reply> {
    blocking(move || {
        let env = Env::load();
        maintainer(&env)?;
        intake::reply(&intake::Live::now(), env.settings.repository(), issue, after)
    }).await
}

#[tauri::command]
async fn installed(serial: String, target: Option<String>) -> Result<Vec<device::InstalledLevel>> {
    blocking(move || {
        let env = Env::load();
        on_target(&env, target.as_deref().unwrap_or(""), &serial, |place| place.list_installed(&env))
    }).await
}

/// Remove a level from the headset or the Steam game. Returns the enemy packs in the game that no installed level needs
/// any more: they stay unless the person asks for them to be taken out (the "packs_sync" job).
#[tauri::command]
async fn remove_installed(serial: String, name: String, location: String, target: Option<String>) -> Result<Vec<packs::PackRef>> {
    blocking(move || {
        let env = Env::load();
        on_target(&env, target.as_deref().unwrap_or(""), &serial, |place| place.remove_level(&env, &name, &location))
    }).await
}

/// The enemy packs the app knows of, for the Settings page: on this computer, and in the game in use.
#[tauri::command]
async fn enemy_packs(serial: String, target: Option<String>) -> Result<Vec<packs::Listed>> {
    blocking(move || {
        let env = Env::load();
        let target = target.unwrap_or_default();
        if target.is_empty() && serial.is_empty() {
            return packs::list(&env, None);
        }
        // With no game to ask (an unplugged headset, a missing Steam copy), the packs on this computer are still listed.
        on_target(&env, &target, &serial, |place| place.packs(&env)).or_else(|_| packs::list(&env, None))
    }).await
}

#[tauri::command]
async fn remove_pack(serial: String, sha256: String, target: Option<String>) -> Result<()> {
    blocking(move || {
        let env = Env::load();
        let target = target.unwrap_or_default();
        if target.is_empty() && serial.is_empty() {
            return packs::remove(&env, None, &sha256);
        }
        on_target(&env, &target, &serial, |place| place.remove_pack(&env, &sha256))
    }).await
}

/// "Remove older versions of this level": every copy of the level that a newer copy replaces.
#[tauri::command]
async fn remove_older(serial: String, stem: String, target: Option<String>) -> Result<Vec<String>> {
    blocking(move || {
        if target.as_deref() == Some("steam") {
            return steam::remove_older(&steam::RealSystem, &stem);
        }
        device::remove_older(&headset(&Env::load(), &serial)?, &stem)
    }).await
}

/// Pistol Whip on Steam: found or not, whether it is a copy Gunkata works with, and Gunkata on it.
#[tauri::command]
async fn steam_status() -> Result<steam::Status> {
    blocking(|| {
        let env = Env::load();
        if !steam::supported() {
            return Ok(steam::Status { supported: false, state: "unsupported".into(), ..Default::default() });
        }
        steam::status(&env, &steam::RealSystem, &steam::HelperKit { env: &env })
    }).await
}

/// "Choose folder…": the game folder (or a Steam library) the person picked, remembered when Steam's record agrees.
/// An empty folder goes back to finding the game through Steam.
#[tauri::command]
async fn steam_choose(folder: String) -> Result<steam::Status> {
    blocking(move || {
        if !steam::supported() {
            return Err(target::refuse_steam_here());
        }
        let data = platform::data_dir();
        let mut chosen = settings::load(&data);
        chosen.steam_game_dir = if folder.trim().is_empty() { String::new() } else { steam::from_chosen(std::path::Path::new(folder.trim()))?.game_dir.to_string_lossy().to_string() };
        settings::save(&data, &chosen)?;
        let env = Env::load();
        steam::status(&env, &steam::RealSystem, &steam::HelperKit { env: &env })
    }).await
}

/// "Let Steam verify the game files": Steam's own repair, which puts the original files back. Only when pressed.
#[tauri::command]
async fn steam_validate() -> Result<()> {
    blocking(|| {
        if !steam::supported() {
            return Err(target::refuse_steam_here());
        }
        platform::open_external(steam::VALIDATE_URL).map_err(|error| err("open_failed", format!("Steam could not be asked to verify the game: {error}"),
            "In Steam: right-click Pistol Whip, Properties, Installed Files, \"Verify integrity of game files\"."))
    }).await
}

/// "Start Pistol Whip": Steam's own link. Only when the person presses it.
#[tauri::command]
async fn steam_launch() -> Result<()> {
    blocking(|| {
        if !steam::supported() {
            return Err(target::refuse_steam_here());
        }
        platform::open_external(steam::LAUNCH_URL).map_err(|error| err("open_failed", format!("Steam could not be asked to start the game: {error}"), "Start Pistol Whip from your Steam library."))
    }).await
}

#[tauri::command]
async fn modkit_status(serial: String) -> Result<modkit::Status> {
    blocking(move || {
        let env = Env::load();
        modkit::status(&env, &headset(&env, &serial)?)
    }).await
}

#[derive(Serialize, Clone)]
struct JobEvent {
    kind: String,
    #[serde(flatten)]
    progress: Progress,
}

#[derive(Serialize, Clone)]
struct JobEnd {
    kind: String,
    ok: bool,
    result: serde_json::Value,
    error: Option<AppError>,
}

/// One step of the job that is running, as the window draws it.
#[derive(Serialize, Clone, Default)]
struct StepView {
    label: String,
    state: String,
    detail: String,
    fraction: Option<f64>,
}

/// The job that is running or ran last, kept so a window that was reloaded can draw it again.
#[derive(Serialize, Clone, Default)]
struct JobView {
    kind: String,
    running: bool,
    steps: Vec<StepView>,
}

fn remember_progress(view: &Mutex<JobView>, progress: &Progress) {
    let mut view = view.lock().unwrap();
    let Some(step) = view.steps.get_mut(progress.step.wrapping_sub(1)) else { return };
    if progress.state == "note" {
        step.detail = progress.detail.clone();
        step.fraction = progress.fraction;
    } else {
        step.state = progress.state.clone();
        step.fraction = None;
        if !progress.detail.is_empty() || progress.state != "running" {
            step.detail = progress.detail.clone();
        }
    }
}

/// What is running now, for a window that has just (re)started.
#[tauri::command]
fn job_status(running: State<'_, Running>) -> JobView {
    let mut view = running.view.lock().unwrap().clone();
    view.running = running.gate.job_running();
    view
}

const HELPER_STEPS: [&str; 3] = fetcher::INSTALL_STAGES;

/// Start a long operation: "install" (send or save a level), "install_mine" (install a level from My levels), "patch", "restore", "helper_install", "helper_update"
/// (the song helper) or "submit" (pack and check a level). Returns the step names at once; progress and the
/// result arrive as "job-progress" and "job-finished" events. One runs at a time, and each can be cancelled.
#[tauri::command]
fn start_job(app: AppHandle, running: State<'_, Running>, kind: String, serial: String, request: Option<install::Request>,
             draft: Option<submit::Draft>, target: Option<String>) -> Result<Vec<String>> {
    let mut request = request.unwrap_or_default();
    let target = target.unwrap_or_default();
    if target == "steam" {
        request.target = "steam".into();
    }
    if target == "steam" && !steam::supported() {
        return Err(target::refuse_steam_here());
    }
    let labels: Vec<String> = match kind.as_str() {
        "install" | "patch" | "restore" | "packs_sync" => target::steps(&kind, &target, &request).unwrap_or_default(),
        "install_mine" => mine::steps(&request).iter().map(|label| label.to_string()).collect(),
        "helper_install" | "helper_update" => HELPER_STEPS.iter().map(|label| label.to_string()).collect(),
        "submit" => submit::STAGES.iter().map(|label| label.to_string()).collect(),
        _ => return Err(err("internal", "Unknown job.", "Restart the app and try again.")),
    };
    // Refused while another job runs, or while an update is replacing the app.
    running.gate.begin_job()?;
    running.cancel.store(false, Ordering::SeqCst);
    let cancel = running.cancel.clone();
    let view = running.view.clone();
    *view.lock().unwrap() = JobView { kind: kind.clone(), running: true,
                                      steps: labels.iter().map(|label| StepView { label: label.clone(), ..Default::default() }).collect() };
    let names = labels.clone();
    std::thread::spawn(move || {
        let report = |progress: Progress| {
            remember_progress(&view, &progress);
            let _ = app.emit("job-progress", JobEvent { kind: kind.clone(), progress });
        };
        let label_refs: Vec<&str> = names.iter().map(String::as_str).collect();
        let env = Env::load();
        let json = |value: serde_json::Result<serde_json::Value>| value.map_err(|error| err("internal", format!("The result could not be read: {error}"), "Try again."));
        let outcome: Result<serde_json::Value> = (|| match kind.as_str() {
            "helper_install" | "helper_update" => {
                let stages = gunkata_core::jobs::Stages::new(&label_refs, &cancel, &report);
                let result = if kind == "helper_install" { fetcher::install_with(&env, Some(&cancel), &|text| stages.say(text)) }
                             else { fetcher::update_with(&env, Some(&cancel), &|text| stages.say(text)) };
                stages.finish(&result);
                json(serde_json::to_value(result?))
            }
            "submit" => {
                let stages = gunkata_core::jobs::Stages::new(&label_refs, &cancel, &report);
                let result = submit::prepare(&env, &draft.unwrap_or_default(), Some(&cancel), &|text| stages.say(text));
                stages.finish(&result);
                json(serde_json::to_value(result?))
            }
            _ => {
                let mut job = Job::new(&label_refs, &cancel, &report);
                match kind.as_str() {
                    "install" if serial.is_empty() && target != "steam" => json(serde_json::to_value(install::install(&env, None, &request, &mut job)?)),
                    "install" => json(serde_json::to_value(on_target(&env, &target, &serial, |place| place.install_level(&env, &request, &mut job))?)),
                    "install_mine" => json(serde_json::to_value(install_mine(&env, &target, &serial, &request, &mut job)?)),
                    "patch" => json(serde_json::to_value(on_target(&env, &target, &serial, |place| place.setup(&env, &mut job, request.without_missing_packs))?)),
                    "packs_sync" => json(serde_json::to_value(on_target(&env, &target, &serial, |place| place.sync_packs(&env, &mut job))?)),
                    _ => json(serde_json::to_value(on_target(&env, &target, &serial, |place| place.restore(&env, &mut job))?)),
                }
            }
        })();
        app.state::<Running>().gate.end_job();
        // What a job came to, in the log: a failed setup or send says why there, for a report.
        let target_word = if target == "steam" { " (Steam)" } else { "" };
        match &outcome {
            Ok(_) => gunkata_core::log::line(&env.data, &format!("job {kind}{target_word}: done")),
            Err(error) => gunkata_core::log::line(&env.data, &format!("job {kind}{target_word}: {} — {} {}", error.code, error.message, error.hint)),
        }
        let end = match outcome {
            Ok(result) => JobEnd { kind: kind.clone(), ok: true, result, error: None },
            Err(error) => JobEnd { kind: kind.clone(), ok: false, result: serde_json::Value::Null, error: Some(error) },
        };
        let _ = app.emit("job-finished", end);
    });
    Ok(labels)
}

/// Ask the running job to stop. It stops before its next step; a copy to the headset in progress is finished first.
#[tauri::command]
fn cancel_job(running: State<'_, Running>) {
    running.cancel.store(true, Ordering::SeqCst);
}

// ---------------------------------------------------------------- updates and the remote config

const VERSION: &str = env!("CARGO_PKG_VERSION");

/// What the window knows about updates: for the banner and the Settings page.
#[derive(Serialize, Clone, Default)]
struct UpdateView {
    current: &'static str,
    /// The setting: look at start and once a day.
    automatic: bool,
    /// False in a development build, which is not installed anywhere an update could replace.
    supported: bool,
    /// "idle", "checking", "downloading", "waiting" (for a transfer or patch to finish) or "installing".
    phase: &'static str,
    available: Option<updates::Offer>,
    /// Seconds since 1970 of the last look, 0 for never; and why the last look or install failed, "" if it did not.
    last_check: u64,
    last_error: String,
    downloaded: u64,
    total: Option<u64>,
}

#[derive(Default)]
struct Updates {
    found: Mutex<Option<tauri_plugin_updater::Update>>,
    phase: Mutex<&'static str>,
    progress: Mutex<(u64, Option<u64>)>,
    /// Set when the app is closing, so a deferred install stops waiting.
    give_up: AtomicBool,
}

fn update_view(app: &AppHandle) -> UpdateView {
    let data = platform::data_dir();
    let status = update::load_status(&data);
    let state = app.state::<Updates>();
    let phase = *state.phase.lock().unwrap();
    let (downloaded, total) = *state.progress.lock().unwrap();
    let available = state.found.lock().unwrap().as_ref().map(updates::offer);
    UpdateView { current: VERSION, automatic: settings::load(&data).auto_update, supported: !cfg!(debug_assertions),
                 phase: if phase.is_empty() { "idle" } else { phase }, available, last_check: status.last_check, last_error: status.last_error, downloaded, total }
}

fn set_phase(app: &AppHandle, phase: &'static str) {
    *app.state::<Updates>().phase.lock().unwrap() = phase;
    let _ = app.emit("update", update_view(app));
}

/// Look for a newer version once. Whatever happens is recorded (log, Settings page); nothing is shown elsewhere on failure.
async fn look_for_update(app: &AppHandle) {
    let state = app.state::<Updates>();
    if *state.phase.lock().unwrap() != "" && *state.phase.lock().unwrap() != "idle" {
        return;
    }
    set_phase(app, "checking");
    let data = platform::data_dir();
    let endpoint = remote::cached(&data).update_manifest();
    match updates::check(app, &endpoint, VERSION, None).await {
        Ok(found) => {
            update::record(&data, Ok(found.as_ref().map(|update| update.version.as_str())));
            *state.found.lock().unwrap() = found;
        }
        Err(reason) => {
            update::record(&data, Err(&reason));
        }
    }
    set_phase(app, "idle");
}

#[tauri::command]
fn update_status(app: AppHandle) -> UpdateView {
    update_view(&app)
}

/// "Check now" on the Settings page.
#[tauri::command]
async fn update_check(app: AppHandle) -> Result<UpdateView> {
    if cfg!(debug_assertions) {
        return Err(err("no_updates", "A development build does not update itself.", "Build a release, or pull the newer source."));
    }
    look_for_update(&app).await;
    Ok(update_view(&app))
}

/// "Install and restart": download in the background, verify the signature, wait until no transfer to the
/// headset and no patch is running, install, start the new version. Progress arrives as "update" events.
#[tauri::command]
fn update_install(app: AppHandle) -> Result<()> {
    let state = app.state::<Updates>();
    let Some(found) = state.found.lock().unwrap().clone() else {
        return Err(err("no_update", "There is no update to install.", "Press \"Check now\" in Settings."));
    };
    {
        let mut phase = state.phase.lock().unwrap();
        if *phase != "" && *phase != "idle" {
            return Ok(());                          // already on its way
        }
        *phase = "downloading";
    }
    *state.progress.lock().unwrap() = (0, None);
    tauri::async_runtime::spawn(async move {
        let data = platform::data_dir();
        let progress_app = app.clone();
        let mut last = 0u64;
        let downloaded = updates::download(&found, move |received, total| {
            *progress_app.state::<Updates>().progress.lock().unwrap() = (received, total);
            if received - last >= 2_000_000 {
                last = received;
                let _ = progress_app.emit("update", update_view(&progress_app));
            }
        }).await;
        let outcome = match downloaded {
            Err(reason) => Err(reason),
            Ok(bytes) => {
                let worker = app.clone();
                tauri::async_runtime::spawn_blocking(move || {
                    let gate = worker.state::<Running>().gate.clone();
                    let updates = worker.state::<Updates>();
                    updates::apply(&gate, &updates.give_up, &|| set_phase(&worker, "waiting"), || {
                        set_phase(&worker, "installing");
                        gunkata_core::log::line(&platform::data_dir(), &format!("update: installing version {}", found.version));
                        // The installer replaces the app's files, its adb among them: a server the app started must
                        // not hold that file open, and nothing may start it again meanwhile. (On Windows `install`
                        // starts the installer and ends this process, so this is the last chance.)
                        gunkata_core::log::line(&platform::data_dir(), &adbserver::stop_ours(true));
                        found.install(&bytes).map_err(|error| {
                            adbserver::reopen();
                            format!("The update could not be installed: {error}")
                        })
                    })
                }).await.unwrap_or_else(|error| Err(format!("The update could not be installed: {error}")))
            }
        };
        match outcome {
            Ok(()) => app.restart(),
            Err(reason) => {
                update::record(&data, Err(&reason));
                set_phase(&app, "idle");
            }
        }
    });
    Ok(())
}

/// At start: read the remote config (so a moved server is found), then look for an update, and again every 24 hours.
fn start_background(app: AppHandle) {
    tauri::async_runtime::spawn(async move {
        let data = platform::data_dir();
        let before = remote::cached(&data);
        let refreshed = {
            let data = data.clone();
            tauri::async_runtime::spawn_blocking(move || remote::refresh_default(&data).0).await.unwrap_or_else(|_| before.clone())
        };
        if refreshed != before {
            let _ = app.emit("config", ());
        }
        let mut last_look = 0u64;
        loop {
            let now = gunkata_core::log::now();
            if !cfg!(debug_assertions) && update::due(settings::load(&data).auto_update, last_look, now) {
                last_look = now;
                look_for_update(&app).await;
            }
            tokio_sleep(std::time::Duration::from_secs(600)).await;
        }
    });
}

/// Sleep without a timer dependency: a blocking thread that sleeps.
async fn tokio_sleep(time: std::time::Duration) {
    let _ = tauri::async_runtime::spawn_blocking(move || std::thread::sleep(time)).await;
}

/// Make the window fit the screen it opened on: on a 1024 x 768 display the size asked for in tauri.conf.json
/// is larger than the screen. The sizes are worked out in `platform::fit_window`.
fn fit_to_screen(window: &tauri::WebviewWindow) {
    let monitor = window.current_monitor().ok().flatten().or_else(|| window.primary_monitor().ok().flatten());
    let (Some(monitor), Ok(inner), Ok(outer)) = (monitor, window.inner_size(), window.outer_size()) else { return };
    let work = monitor.work_area();
    let frame = (outer.width.saturating_sub(inner.width), outer.height.saturating_sub(inner.height));
    let fit = platform::fit_window((inner.width, inner.height), frame, (work.position.x, work.position.y, work.size.width, work.size.height));
    if !fit.smaller {
        return;
    }
    // The smallest size the window may be given (tauri.conf.json) must not be larger than what fits.
    let scale = monitor.scale_factor();
    let (least_wide, least_high) = ((MIN_WIDTH * scale) as u32, (MIN_HEIGHT * scale) as u32);
    if fit.width < least_wide || fit.height < least_high {
        let _ = window.set_min_size(Some(tauri::PhysicalSize::new(fit.width.min(least_wide), fit.height.min(least_high))));
    }
    let _ = window.set_size(tauri::PhysicalSize::new(fit.width, fit.height));
    let _ = window.set_position(tauri::PhysicalPosition::new(fit.x, fit.y));
}

/// `minWidth` and `minHeight` of the window in tauri.conf.json (a test keeps them the same).
const MIN_WIDTH: f64 = 820.0;
const MIN_HEIGHT: f64 = 560.0;

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .manage(Running::default())
        .manage(Updates::default())
        .manage(FirstLaunch(Mutex::new(welcome::first_launch(&platform::data_dir()))))
        .setup(|app| {
            // Where the bundled adb and mod-kit helper are, on every system.
            if let Ok(dir) = app.path().resource_dir() {
                platform::set_resource_dir(dir);
            }
            if let Some(window) = app.get_webview_window("main") {
                fit_to_screen(&window);
            }
            start_background(app.handle().clone());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![overview, save_settings, devices, load_library, library_image, check_audio, song_plan, song_helper,
                                                 clear_song_cache, open_url, reveal, submit_describe, review_queue, review_session, review_use_gh, review_fetch, review_reject_line, review_post, review_reply,
                                                 installed, remove_installed, remove_older, modkit_status, enemy_packs, remove_pack, start_job, job_status, cancel_job,
                                                 steam_status, steam_choose, steam_launch, steam_validate,
                                                 my_levels, my_level_add, my_level_remove, my_level_restore, my_level_cover, my_levels_dismiss,
                                                 update_status, update_check, update_install])
        .build(tauri::generate_context!())
        .expect("the window could not be opened")
        .run(|app, event| {
            // The window closed, Quit was chosen, or the app restarts after an update: stop the adb server if
            // the app started it (`adbserver`), so that nothing of the app is left running.
            if let tauri::RunEvent::Exit = event {
                app.state::<Updates>().give_up.store(true, Ordering::SeqCst);
                gunkata_core::log::line(&platform::data_dir(), &adbserver::stop_ours(true));
            }
        });
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    fn config() -> serde_json::Value {
        serde_json::from_str(&std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("tauri.conf.json")).unwrap()).unwrap()
    }

    #[test]
    fn the_smallest_window_is_the_one_in_the_config_and_fits_a_small_screen() {
        let window = &config()["app"]["windows"][0];
        assert_eq!((window["minWidth"].as_f64(), window["minHeight"].as_f64()), (Some(super::MIN_WIDTH), Some(super::MIN_HEIGHT)));
        assert!(super::MIN_WIDTH <= 1000.0 && super::MIN_HEIGHT <= 640.0, "a 1024 x 720 screen, less a taskbar and the title bar");
    }

    /// The installer and the uninstaller stop an adb left running from the app's own folder, and only that one.
    #[test]
    fn the_installer_stops_only_the_apps_own_adb() {
        let hooks = config()["bundle"]["windows"]["nsis"]["installerHooks"].as_str().expect("installerHooks").to_string();
        let text = std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join(&hooks)).unwrap();
        for part in ["!macro NSIS_HOOK_PREINSTALL", "!macro NSIS_HOOK_PREUNINSTALL", "GUNKATA_INSTDIR", "$INSTDIR"] {
            assert!(text.contains(part), "{part} in {hooks}");
        }
        let code: String = text.lines().filter(|line| !line.trim_start().starts_with(';')).collect::<Vec<_>>().join("\n").to_lowercase();
        for never in ["taskkill", "kill-server", "/im", "stop-process -name", "nsprocess", "killall"] {
            assert!(!code.contains(never), "{never}: an adb is never stopped by name alone, and no server is asked to stop");
        }
    }

    /// The same command the installer runs, run for real: of two programs called adb.exe, the one inside the
    /// "install folder" is stopped and the one elsewhere is left running.
    #[cfg(windows)]
    #[test]
    fn the_installers_command_stops_the_adb_in_its_folder_and_no_other() {
        use std::process::{Command, Stdio};
        let hooks = config()["bundle"]["windows"]["nsis"]["installerHooks"].as_str().unwrap().to_string();
        let text = std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join(&hooks)).unwrap();
        // The line between the markers, as NSIS passes it on: `$$` is how a `$` is written there.
        let line = text.lines().find(|line| line.contains("-Command \"")).expect("the PowerShell line");
        let script = line.split("-Command \"").nth(1).unwrap().rsplit_once('"').unwrap().0.replace("$$", "$");
        let system = std::env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".into());
        let dir = tempfile::tempdir().unwrap();
        // The folder by its long name, as an installation folder is known (the temporary folder may be a short one).
        let root = gunkata_core::platform::simplified(&dir.path().canonicalize().unwrap());
        let (ours, other) = (root.join("Gunkata App").join("platform-tools"), root.join("Gunkata App elsewhere").join("platform-tools"));
        let start = |folder: &Path| {
            std::fs::create_dir_all(folder).unwrap();
            let program = folder.join("adb.exe");
            // Any program that stays running will do: the command interpreter, waiting on a pipe that is kept open.
            std::fs::copy(Path::new(&system).join("System32").join("cmd.exe"), &program).unwrap();
            Command::new(&program).arg("/k").stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().unwrap()
        };
        let (mut inside, mut outside) = (start(&ours), start(&other));
        std::thread::sleep(std::time::Duration::from_millis(500));
        assert!(inside.try_wait().unwrap().is_none() && outside.try_wait().unwrap().is_none(), "both stand-ins run");
        let status = Command::new(Path::new(&system).join("System32").join("WindowsPowerShell").join("v1.0").join("powershell.exe"))
            .args(["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", &script])
            .env("GUNKATA_INSTDIR", root.join("Gunkata App")).status().unwrap();
        assert!(status.success());
        let mut gone = false;
        for _ in 0..50 {
            gone = inside.try_wait().unwrap().is_some();
            if gone { break; }
            std::thread::sleep(std::time::Duration::from_millis(100));
        }
        let spared = outside.try_wait().unwrap().is_none();
        let _ = (inside.kill(), outside.kill(), inside.wait(), outside.wait());
        assert!(gone, "the adb.exe inside the install folder was stopped");
        assert!(spared, "the adb.exe in another folder, whose name only begins the same, was left running");
    }
}
