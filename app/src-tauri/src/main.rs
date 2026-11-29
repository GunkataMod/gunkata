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
use gunkata_core::{config, device, fetcher, install, library, modkit, ownership, packs, platform, remote, review, settings, submit, tools, update, welcome, Env};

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
                      motd: remote.motd, api_base: remote.api_base, features: remote.features,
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
            review::read_image(&PathBuf::from(env.settings.review_dir.trim()), &path)?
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

#[tauri::command]
async fn submit_describe(level: PathBuf) -> Result<submit::Described> {
    blocking(move || submit::describe(&level)).await
}

/// Submissions fetched for review, for the Maintainer page.
#[tauri::command]
async fn review_list() -> Result<Vec<review::Item>> {
    blocking(|| {
        let env = Env::load();
        if !env.settings.maintainer {
            return Err(err("not_maintainer", "The Maintainer page is switched off.", "Switch it on in Settings."));
        }
        review::list(&PathBuf::from(env.settings.review_dir.trim()))
    }).await
}

#[tauri::command]
async fn installed(serial: String) -> Result<Vec<device::InstalledLevel>> {
    blocking(move || {
        let env = Env::load();
        let adb = headset(&env, &serial)?;
        device::require_game(&adb)?;
        let mut levels = device::list_levels(&adb)?;
        packs::flag_installed(&env, &adb, &mut levels);
        Ok(levels)
    }).await
}

/// Remove a level from the headset. Returns the enemy packs in the game file that no level on the headset needs
/// any more: they stay unless the person asks for them to be taken out (the "packs_sync" job).
#[tauri::command]
async fn remove_installed(serial: String, name: String, location: String) -> Result<Vec<packs::PackRef>> {
    blocking(move || {
        let env = Env::load();
        let adb = headset(&env, &serial)?;
        device::remove_level(&adb, &name, &location)?;
        // The level is gone either way; not knowing what it leaves behind is not a failure of the removal.
        Ok(packs::after_removal(&env, &adb, &name).unwrap_or_default())
    }).await
}

/// The enemy packs the app knows of, for the Settings page: on this computer, and in the game of the headset in use.
#[tauri::command]
async fn enemy_packs(serial: String) -> Result<Vec<packs::Listed>> {
    blocking(move || {
        let env = Env::load();
        let adb = if serial.is_empty() { None } else { headset(&env, &serial).ok() };
        // With no headset to ask (unplugged, asleep), the packs on this computer are still listed.
        packs::list(&env, adb.as_ref()).or_else(|_| packs::list(&env, None))
    }).await
}

#[tauri::command]
async fn remove_pack(serial: String, sha256: String) -> Result<()> {
    blocking(move || {
        let env = Env::load();
        let adb = if serial.is_empty() { None } else { Some(headset(&env, &serial)?) };
        packs::remove(&env, adb.as_ref(), &sha256)
    }).await
}

/// "Remove older versions of this level": every copy of the level that a newer copy on the headset replaces.
#[tauri::command]
async fn remove_older(serial: String, stem: String) -> Result<Vec<String>> {
    blocking(move || device::remove_older(&headset(&Env::load(), &serial)?, &stem)).await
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

/// Start a long operation: "install" (send or save a level), "patch", "restore", "helper_install", "helper_update"
/// (the song helper) or "submit" (pack and check a level). Returns the step names at once; progress and the
/// result arrive as "job-progress" and "job-finished" events. One runs at a time, and each can be cancelled.
#[tauri::command]
fn start_job(app: AppHandle, running: State<'_, Running>, kind: String, serial: String, request: Option<install::Request>,
             draft: Option<submit::Draft>) -> Result<Vec<String>> {
    let request = request.unwrap_or_default();
    let labels: Vec<String> = match kind.as_str() {
        "install" => install::steps(&request).iter().map(|label| label.to_string()).collect(),
        "patch" => modkit::PATCH_STEPS.iter().map(|label| label.to_string()).collect(),
        "restore" => modkit::RESTORE_STEPS.iter().map(|label| label.to_string()).collect(),
        "packs_sync" => packs::SYNC_STEPS.iter().map(|label| label.to_string()).collect(),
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
                    "install" if serial.is_empty() => json(serde_json::to_value(install::install(&env, None, &request, &mut job)?)),
                    "install" => json(serde_json::to_value(install::install(&env, Some(&headset(&env, &serial)?), &request, &mut job)?)),
                    "patch" => json(serde_json::to_value(modkit::patch(&env, &headset(&env, &serial)?, &mut job, request.without_missing_packs)?)),
                    "packs_sync" => json(serde_json::to_value(packs::sync(&env, &headset(&env, &serial)?, &mut job)?)),
                    _ => json(serde_json::to_value(modkit::restore(&env, &headset(&env, &serial)?, &mut job)?)),
                }
            }
        })();
        app.state::<Running>().gate.end_job();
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
                        found.install(&bytes).map_err(|error| format!("The update could not be installed: {error}"))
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
            start_background(app.handle().clone());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![overview, save_settings, devices, load_library, library_image, check_audio, song_plan, song_helper,
                                                 clear_song_cache, open_url, reveal, submit_describe, review_list,
                                                 installed, remove_installed, remove_older, modkit_status, enemy_packs, remove_pack, start_job, job_status, cancel_job,
                                                 update_status, update_check, update_install])
        .run(tauri::generate_context!())
        .expect("the window could not be opened");
}
