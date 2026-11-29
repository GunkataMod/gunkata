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
use gunkata_core::{device, install, library, modkit, platform, settings, tools, Env};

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
}

#[tauri::command]
async fn overview() -> Result<Overview> {
    blocking(|| {
        let env = Env::load();
        Ok(Overview { adb: tools::adb_status(&env.settings), public_library: settings::default_library_configured(), data_dir: env.data.to_string_lossy().to_string(),
                      settings: env.settings, version: env!("CARGO_PKG_VERSION") })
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

#[tauri::command]
async fn load_library() -> Result<library::Index> {
    blocking(|| library::load_index(&library::parse_source(Env::load().settings.library_source())?)).await
}

/// A cover or preview frame from the library, as a data: URL the page can show.
#[tauri::command]
async fn library_image(path: String) -> Result<String> {
    blocking(move || {
        let source = library::parse_source(Env::load().settings.library_source())?;
        let bytes = library::read_image(&source, &path)?;
        let kind = if path.to_lowercase().ends_with(".jpg") || path.to_lowercase().ends_with(".jpeg") { "jpeg" } else { "png" };
        Ok(format!("data:image/{kind};base64,{}", base64::engine::general_purpose::STANDARD.encode(bytes)))
    }).await
}

#[tauri::command]
async fn check_audio(slug: String, audio: PathBuf) -> Result<install::AudioReport> {
    blocking(move || {
        let env = Env::load();
        let source = library::parse_source(env.settings.library_source())?;
        let index = library::load_index(&source)?;
        let folder = library::prepare_level(&source, library::find(&index, &slug)?, &env.data.join("levels"))?;
        install::check_audio(&env, &folder, &audio)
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
        .setup(|app| {
            // Where the bundled adb and mod-kit helper are, on every system.
            if let Ok(dir) = app.path().resource_dir() {
                platform::set_resource_dir(dir);
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![overview, save_settings, devices, load_library, library_image, check_audio,
                                                 installed, remove_installed, modkit_status, start_job, cancel_job])
        .run(tauri::generate_context!())
        .expect("the window could not be opened");
}
