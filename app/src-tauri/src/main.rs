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
use gunkata_core::{config, device, fetcher, install, library, modkit, platform, review, settings, submit, tools, welcome, Env};

/// At most one long operation runs at a time. `cancel` is read between its steps.
#[derive(Default)]
struct Running {
    busy: Mutex<bool>,
    cancel: Arc<AtomicBool>,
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
    song_cache_bytes: u64,
    song_cache_files: usize,
    /// "owner/name" of the index repository submissions go to.
    repository: String,
    licences: Vec<&'static str>,
    /// This is the very first launch on this computer: show the welcome note. True at most once, ever.
    welcome: bool,
    /// The project's repository, the tip page ("" when there is none) and the list of licences (core/src/config.rs).
    repository_url: &'static str,
    tip_url: &'static str,
    licences_url: String,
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
        Ok(Overview { adb: tools::adb_status(&env.settings), public_library: settings::default_library_configured(), data_dir: env.data.to_string_lossy().to_string(),
                      song_helper: fetcher::status(&env), song_cache_bytes, song_cache_files, repository: env.settings.repository().to_string(),
                      licences: submit::LICENCES.to_vec(), welcome, repository_url: config::REPOSITORY_URL, tip_url: config::TIP_URL,
                      licences_url: config::licences_url(), settings: env.settings, version: env!("CARGO_PKG_VERSION") })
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
                let (game, error) = if found.usable {
                    match device::game_info(&adb.device(&found.serial)) {
                        Ok(game) => (Some(game), None),
                        Err(error) => (None, Some(error)),
                    }
                } else {
                    (None, None)
                };
                connected.push(Connected { device: found, game, error });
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
}

fn library_cache(env: &Env) -> PathBuf {
    env.data.join("library-cache")
}

/// The index and the ratings: two files, each fetched once and afterwards only asked about (ETag, date).
#[tauri::command]
async fn load_library() -> Result<LibraryView> {
    blocking(|| {
        let env = Env::load();
        let source = library::parse_source(env.settings.library_source())?;
        let (index, how) = library::load_index_cached(&source, Some(&library_cache(&env)))?;
        let ratings = library::load_ratings(&source, Some(&library_cache(&env)));
        let mut index = index;
        // Each level's page on the library's site, as a whole address, where the library is on the web.
        for level in &mut index.levels {
            level.page = library::page_url(&source, level);
        }
        let has_pages = index.levels.first().is_some_and(|level| level.page.is_some());
        Ok(LibraryView { index, ratings, how, has_pages })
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
            library::read_image(&library::parse_source(env.settings.library_source())?, &path)?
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
    let source = library::parse_source(env.settings.library_source())?;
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
                let source = library::parse_source(env.settings.library_source())?;
                let (index, _) = library::load_index_cached(&source, Some(&library_cache(&env)))?;
                library::find(&index, &slug)?.clone()
            }
        };
        Ok(install::song_plan(&env, &entry))
    }).await
}

#[derive(Serialize, Clone)]
struct Note {
    kind: &'static str,
    text: String,
}

/// "install" (the user pressed Install: download the helper from its project's releases and check it),
/// "update" (fetch the current release again) or "remove". The app never does any of these unasked.
#[tauri::command]
async fn song_helper(app: AppHandle, action: String) -> Result<fetcher::HelperStatus> {
    blocking(move || {
        let env = Env::load();
        let say = |text: &str| {
            let _ = app.emit("note", Note { kind: "helper", text: text.to_string() });
        };
        match action.as_str() {
            "install" => fetcher::install(&env, &say),
            "update" => fetcher::update(&env, &say),
            "remove" => fetcher::remove(&env).map(|_| fetcher::status(&env)),
            _ => Ok(fetcher::status(&env)),
        }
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
        if let Some(problem) = library::link_problem(&url) {
            return Err(err("bad_link", format!("That link cannot be opened: {problem}."), ""));
        }
        platform::open_external(&url).map_err(|error| err("open_failed", format!("The browser could not be opened: {error}"), "Copy the link and open it yourself."))
    }).await
}

/// Show a file the app wrote (a submission) in the system's file manager.
#[tauri::command]
async fn reveal(path: PathBuf) -> Result<()> {
    blocking(move || {
        let data = platform::data_dir();
        let folder = if path.is_dir() { path.clone() } else { path.parent().map(PathBuf::from).unwrap_or_default() };
        if !folder.starts_with(&data) || !folder.is_dir() {
            return Err(err("bad_path", "Only folders the app wrote can be shown.", ""));
        }
        platform::open_external(&folder.to_string_lossy()).map_err(|error| err("open_failed", format!("The folder could not be opened: {error}"), ""))
    }).await
}

#[tauri::command]
async fn submit_describe(level: PathBuf) -> Result<submit::Described> {
    blocking(move || submit::describe(&level)).await
}

/// Pack, check and wrap a level for submission. Nothing leaves this computer.
#[tauri::command]
async fn submit_prepare(app: AppHandle, draft: submit::Draft) -> Result<submit::Submission> {
    blocking(move || {
        let say = |text: &str| {
            let _ = app.emit("note", Note { kind: "submit", text: text.to_string() });
        };
        submit::prepare(&Env::load(), &draft, None, &say)
    }).await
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
        let adb = headset(&Env::load(), &serial)?;
        device::require_game(&adb)?;
        device::list_levels(&adb)
    }).await
}

#[tauri::command]
async fn remove_installed(serial: String, name: String, location: String) -> Result<()> {
    blocking(move || device::remove_level(&headset(&Env::load(), &serial)?, &name, &location)).await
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

/// Start "install", "patch" or "restore". Returns the step names at once; progress and the
/// result arrive as "job-progress" and "job-finished" events.
#[tauri::command]
fn start_job(app: AppHandle, running: State<'_, Running>, kind: String, serial: String, request: Option<install::Request>) -> Result<Vec<String>> {
    let request = request.unwrap_or_default();
    let labels: Vec<String> = match kind.as_str() {
        "install" => install::steps(&request).iter().map(|label| label.to_string()).collect(),
        "patch" => modkit::PATCH_STEPS.iter().map(|label| label.to_string()).collect(),
        "restore" => modkit::RESTORE_STEPS.iter().map(|label| label.to_string()).collect(),
        _ => return Err(err("internal", "Unknown job.", "")),
    };
    {
        let mut busy = running.busy.lock().unwrap();
        if *busy {
            return Err(err("busy", "Another operation is still running.", "Wait for it to finish, or cancel it."));
        }
        *busy = true;
    }
    running.cancel.store(false, Ordering::SeqCst);
    let cancel = running.cancel.clone();
    let names = labels.clone();
    std::thread::spawn(move || {
        let report = |progress: Progress| {
            let _ = app.emit("job-progress", JobEvent { kind: kind.clone(), progress });
        };
        let label_refs: Vec<&str> = names.iter().map(String::as_str).collect();
        let mut job = Job::new(&label_refs, &cancel, &report);
        let env = Env::load();
        let outcome: Result<serde_json::Value> = (|| match kind.as_str() {
            "install" if serial.is_empty() => Ok(serde_json::to_value(install::install(&env, None, &request, &mut job)?).unwrap()),
            "install" => Ok(serde_json::to_value(install::install(&env, Some(&headset(&env, &serial)?), &request, &mut job)?).unwrap()),
            "patch" => Ok(serde_json::to_value(modkit::patch(&env, &headset(&env, &serial)?, &mut job)?).unwrap()),
            _ => Ok(serde_json::to_value(modkit::restore(&env, &headset(&env, &serial)?, &mut job)?).unwrap()),
        })();
        *app.state::<Running>().busy.lock().unwrap() = false;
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

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Running::default())
        .manage(FirstLaunch(Mutex::new(welcome::first_launch(&platform::data_dir()))))
        .setup(|app| {
            // Where the bundled adb and mod-kit helper are, on every system.
            if let Ok(dir) = app.path().resource_dir() {
                platform::set_resource_dir(dir);
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![overview, save_settings, devices, load_library, library_image, check_audio, song_plan, song_helper,
                                                 clear_song_cache, open_url, reveal, submit_describe, submit_prepare, review_list,
                                                 installed, remove_installed, modkit_status, start_job, cancel_job])
        .run(tauri::generate_context!())
        .expect("the window could not be opened");
}
