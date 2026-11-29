//! Drive the app's own jobs against a real headset, without the window: the same core functions
//! `app/src-tauri/src/main.rs` calls, with the same progress and cancel plumbing.
//!
//! It refuses to run unless GUNKATA_REAL_DEVICE=1 and GUNKATA_APP_DATA names a folder (so the owner's
//! real app data is never used by accident). GUNKATA_RESOURCES should name the Resources folder of a
//! built app, so the bundled mod-kit helper is the one that runs. The headset is found the way the
//! window finds it (`devices` and `pickHeadset`): no serial is passed in, and none is printed.
//!
//!   cargo run --release -p gunkata-core --example real_device -- <command>
//!
//!   status                          devices, ownership, mod-kit status, installed levels
//!   sequences <slug>                the install job's "read the enemy movements" step on its own
//!   restore | patch                 the job, as "start_job" runs it
//!       --kill-push-at <0..1>       kill the adb push once it is that far (a pulled cable)
//!       --cancel-at-push            press Cancel as the push starts
//!       --without-missing-packs     patch: "Rebuild without it", after `packs_unavailable`
//!   install <slug> <audio> [--replace] [--allow-rebuild]
//!       --allow-rebuild             the answer yes to "This level adds new enemies to your game…"
//!   remove <name> <mix|zip>         "Remove" on the Installed page; prints the enemies left in the game file
//!   remove-pack <sha256>            Settings, "Enemy packs", "Remove": take a pack out of the store on this computer
//!   packs-sync                      "Take them out of my game"
//!   --library <folder or address>   the level library for this run (the settings file is not changed)
//!   remove-older <stem>             "Remove older versions of this level"
use gunkata_core::adb::Adb;
use gunkata_core::error::{err, Result};
use gunkata_core::jobs::{done, skipped, Job, Progress};
use gunkata_core::{device, install, library, modkit, ownership, packs, sequences, tools, Env};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::Instant;

/// The window's `pickHeadset` (ui/view.js) with nothing chosen before: the first usable Quest with the game.
fn pick(env: &Env) -> Result<(Adb, String)> {
    let status = tools::adb_status(&env.settings);
    if !status.found {
        return Err(err("no_adb", status.problem, ""));
    }
    let adb = Adb::new(&status.path);
    let devices = device::list_devices(&adb)?;
    let with_game = |quest: bool| devices.iter().filter(|found| found.usable && (found.is_quest || !quest))
        .find(|found| device::game_info(&adb.device(&found.serial)).is_ok_and(|game| game.installed));
    let chosen = with_game(true).or_else(|| with_game(false))
        .ok_or_else(|| err("no_device", "No usable headset with the game was found.", ""))?;
    Ok((adb.device(&chosen.serial), chosen.serial.clone()))
}

fn main() {
    if std::env::var("GUNKATA_REAL_DEVICE").as_deref() != Ok("1") {
        eprintln!("This talks to a real headset. Set GUNKATA_REAL_DEVICE=1 to run it.");
        std::process::exit(2);
    }
    if std::env::var_os("GUNKATA_APP_DATA").is_none() {
        eprintln!("Set GUNKATA_APP_DATA to a scratch data folder: this never runs on the app's real data by default.");
        std::process::exit(2);
    }
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut env = Env::load();
    // "--library <folder or address>": the level library for this run only; the settings file is not written.
    if let Some(library) = option(&args, "--library") {
        env.settings.index_source = library;
    }
    let started = Instant::now();
    let serial_holder: Mutex<String> = Mutex::new(String::new());
    // Nothing printed may carry the headset's serial number.
    let clean = |text: &str| {
        let serial = serial_holder.lock().unwrap().clone();
        if serial.is_empty() { text.to_string() } else { text.replace(&serial, "<headset>") }
    };
    let outcome = run(&env, &args, started, &serial_holder, &clean);
    let seconds = started.elapsed().as_secs_f64();
    match outcome {
        Ok(value) => println!("{}\nOK in {seconds:.1} s", clean(&serde_json::to_string_pretty(&value).unwrap())),
        Err(error) => {
            println!("{}\nFAILED in {seconds:.1} s", clean(&serde_json::to_string_pretty(&error).unwrap()));
            std::process::exit(1);
        }
    }
}

fn flag(args: &[String], name: &str) -> bool {
    args.iter().any(|arg| arg == name)
}

fn option(args: &[String], name: &str) -> Option<String> {
    args.iter().position(|arg| arg == name).and_then(|at| args.get(at + 1)).cloned()
}

fn json<T: serde::Serialize>(value: T) -> Result<serde_json::Value> {
    serde_json::to_value(value).map_err(|error| err("internal", error.to_string(), ""))
}

fn run(env: &Env, args: &[String], started: Instant, serial_holder: &Mutex<String>, clean: &dyn Fn(&str) -> String) -> Result<serde_json::Value> {
    let command = args.first().map(String::as_str).unwrap_or("status");
    if command == "status" {
        // The window's `devices` command, then `modkit_status` and `installed` for the headset it would pick.
        let status = tools::adb_status(&env.settings);
        let adb = Adb::new(&status.path);
        let mut listed = Vec::new();
        for found in device::list_devices(&adb)? {
            let headset = adb.device(&found.serial);
            let game = if found.usable { device::game_info(&headset).ok() } else { None };
            let owned = if game.as_ref().is_some_and(|game| game.installed) {
                Some(ownership::check(env, &headset, ownership::Purpose::Install))
            } else {
                None
            };
            listed.push(serde_json::json!({ "serial": if found.is_quest { "<headset>" } else { "<other device>" }, "state": found.state, "model": found.model,
                "is_quest": found.is_quest, "usable": found.usable, "game": game,
                "ownership": owned.map(|report| report.map(json).map_err(json)) .map(|report| match report { Ok(value) | Err(value) => value.ok() }) }));
        }
        let (headset, serial) = pick(env)?;
        *serial_holder.lock().unwrap() = serial;
        let mut levels = device::list_levels(&headset)?;
        packs::flag_installed(env, &headset, &mut levels);
        let records = packs::load_records(&env.data, &serial_holder.lock().unwrap());
        return Ok(serde_json::json!({ "adb": { "path": status.path, "version": status.version, "bundled": status.bundled },
            "devices": listed, "modkit": modkit::status(env, &headset)?, "installed": levels,
            "packs": packs::list(env, Some(&headset))?, "records": records }));
    }

    let (headset, serial) = pick(env)?;
    *serial_holder.lock().unwrap() = serial.clone();
    match command {
        // The window's `remove_installed`: the level goes, and the enemies it leaves in the game file are named.
        "remove" => {
            device::remove_level(&headset, &args[1], &args[2])?;
            return json(serde_json::json!({ "left_in_game": packs::after_removal(env, &headset, &args[1])? }));
        }
        // Settings, "Enemy packs", Remove: refused while a level needs the pack or the game file holds it.
        "remove-pack" => return json(packs::remove(env, Some(&headset), &args[1])?),
        "remove-older" => return json(device::remove_older(&headset, &args[1])?),
        _ => {}
    }

    let request = install::Request { slug: args.get(1).cloned().unwrap_or_default(), audio: PathBuf::from(args.get(2).cloned().unwrap_or_default()),
                                     serial: serial.clone(), replace_existing: flag(args, "--replace"), allow_rebuild: flag(args, "--allow-rebuild"), ..Default::default() };
    let labels: Vec<&str> = match command {
        "patch" => modkit::PATCH_STEPS.to_vec(),
        "restore" => modkit::RESTORE_STEPS.to_vec(),
        "packs-sync" => packs::SYNC_STEPS.to_vec(),
        "install" => install::steps(&request).to_vec(),
        "sequences" => vec![install::SEQUENCES_STEP],
        other => return Err(err("internal", format!("Unknown command {other}."), "")),
    };
    let cancel = AtomicBool::new(false);
    let kill_at: Option<f64> = option(args, "--kill-push-at").and_then(|text| text.parse().ok());
    let cancel_at_push = flag(args, "--cancel-at-push");
    let killed = AtomicBool::new(false);
    let events = Mutex::new((0usize, -1i64, 0usize));            // events in all, last tenth printed, step it was for
    let report = |progress: Progress| {
        let mut seen = events.lock().unwrap();
        seen.0 += 1;
        let copying = progress.label.contains("copy the") || progress.detail.starts_with("Copying to the headset");
        if copying && progress.state == "running" && cancel_at_push {
            cancel.store(true, Ordering::SeqCst);
            println!("[{:7.1}s] -- Cancel pressed as the copy starts", started.elapsed().as_secs_f64());
        }
        if let (true, Some(at), Some(fraction)) = (copying, kill_at, progress.fraction) {
            if fraction >= at && !killed.swap(true, Ordering::SeqCst) {
                // What a pulled cable does to the copy: adb stops in the middle of the file.
                let status = std::process::Command::new("pkill").args(["-f", " push .*main\\.2105\\.com\\.cloudheadgames\\.pistolwhip\\.obb"]).status();
                println!("[{:7.1}s] -- killed the adb push at {:.0}% ({status:?})", started.elapsed().as_secs_f64(), fraction * 100.0);
            }
        }
        if progress.state == "note" {
            if let Some(fraction) = progress.fraction {
                let tenth = (fraction * 10.0).floor() as i64;
                if seen.2 == progress.step && seen.1 == tenth {
                    return;
                }
                seen.1 = tenth;
                seen.2 = progress.step;
            }
        } else {
            seen.1 = -1;
        }
        println!("[{:7.1}s] {}/{} {:8} {}{}{}", started.elapsed().as_secs_f64(), progress.step, progress.total, progress.state, progress.label,
                 progress.fraction.map(|fraction| format!(" [{:.0}%]", fraction * 100.0)).unwrap_or_default(),
                 if progress.detail.is_empty() { String::new() } else { format!(" :: {}", clean(&progress.detail)) });
    };
    let mut job = Job::new(&labels, &cancel, &report);
    let outcome = match command {
        "patch" => modkit::patch(env, &headset, &mut job, flag(args, "--without-missing-packs")).and_then(json),
        "restore" => modkit::restore(env, &headset, &mut job).and_then(json),
        "packs-sync" => packs::sync(env, &headset, &mut job).and_then(json),
        "install" => install::install(env, Some(&headset), &request, &mut job).and_then(json),
        _ => {
            // The level's sequence names, read the way `install::run` reads them.
            let source = library::parse_source(env.library_source())?;
            let (index, _) = library::load_index_cached(&source, Some(&env.data.join("library-cache")))?;
            let entry = library::find(&index, &request.slug)?.clone();
            let folder = library::prepare_level(&source, &entry, &env.data.join("levels"))?;
            let names = sequences::needed(&folder.join("level.gunkata.zip"))?;
            job.step(|job| {
                let (cache, detail, already) = sequences::ensure(env, Some(&headset), &names, job)?;
                let value = serde_json::json!({ "needed": names.len(), "read": cache.len(), "already": already });
                if already { skipped(value, detail) } else { done(value, detail) }
            })
        }
    };
    println!("-- {} progress events", events.lock().unwrap().0);
    outcome
}
