//! A made-up Steam library and stand-ins for the system and the mod kit, for the Steam tests (tests/steam.rs, and
//! the level installs in tests/backend.rs). Nothing here reads the registry, lists programs or runs a helper.
#![allow(dead_code)]

use gunkata_core::error::{err, Result};
use gunkata_core::jobs::Job;
use gunkata_core::modkit::Extra;
use gunkata_core::steam::{self, Kit, KitInfo, System};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

pub struct FakeSystem {
    pub roots: Mutex<Vec<PathBuf>>,
    pub running: AtomicBool,
    pub public: PathBuf,
}

impl System for FakeSystem {
    fn steam_roots(&self) -> Vec<PathBuf> {
        self.roots.lock().unwrap().clone()
    }
    fn game_running(&self) -> bool {
        self.running.load(Ordering::SeqCst)
    }
    fn public_dir(&self) -> Option<PathBuf> {
        Some(self.public.clone())
    }
}

/// The original bytes of each changed file in the made-up game.
pub fn original(relative: &str) -> Vec<u8> {
    format!("ORIGINAL {relative} OF PISTOL WHIP 1.6.0.3").into_bytes()
}

pub struct FakeKit {
    pub version: Mutex<String>,
    /// The next patch writes the first file, then stops as if it had been killed.
    pub die_after_first: AtomicBool,
    /// Refuse to work on Steam at all (an older helper).
    pub no_steam: AtomicBool,
    /// A file to hand over as "the sequences read from the game".
    pub sequences: Mutex<Option<PathBuf>>,
    pub calls: Mutex<Vec<String>>,
    /// The gun layout of the builds it makes ("gun-case" from kit 0.9.0; "pistol-swap" for an older build).
    pub layout: Mutex<String>,
}

impl Default for FakeKit {
    fn default() -> Self {
        FakeKit { version: Mutex::new("0.9.0".into()), die_after_first: AtomicBool::new(false), no_steam: AtomicBool::new(false),
                  sequences: Mutex::new(None), calls: Mutex::new(Vec::new()), layout: Mutex::new("gun-case".into()) }
    }
}

fn backup(game: &Path) -> PathBuf {
    PathBuf::from(format!("{}.gunkata-backup", game.display()))
}

impl FakeKit {
    fn log(&self, line: String) {
        self.calls.lock().unwrap().push(line);
    }

    pub fn calls(&self) -> Vec<String> {
        self.calls.lock().unwrap().clone()
    }

    fn patched(&self, relative: &str, extra: &Extra) -> Vec<u8> {
        let mut bytes = original(relative);
        let ids: Vec<&str> = extra.refs.iter().map(|pack| pack.id.as_str()).collect();
        bytes.extend(format!(" PATCHED BY KIT {} WITH {}", self.version.lock().unwrap(), ids.join(",")).into_bytes());
        bytes
    }
}

impl Kit for FakeKit {
    fn info(&self) -> Result<KitInfo> {
        Ok(KitInfo { kit_version: self.version.lock().unwrap().clone(), steam: !self.no_steam.load(Ordering::SeqCst) })
    }

    fn originals(&self) -> Vec<(String, String)> {
        steam::FILES.iter().map(|(path, _)| (path.to_string(), gunkata_core::hashing::sha256_bytes(&original(path)))).collect()
    }

    /// As the kit's own `status`: a folder whose files are the ones recorded in `installed.json` beside it (written
    /// at patch time) is that build, whatever its hashes; anything else it does not vouch for.
    fn status(&self, game: &Path) -> Result<Option<serde_json::Value>> {
        let record: serde_json::Value = match fs::read_to_string(backup(game).join("installed.json")) {
            Ok(text) => serde_json::from_str(&text).unwrap(),
            Err(_) => return Ok(None),
        };
        let matches = steam::FILES.iter().all(|(relative, _)| {
            let now = gunkata_core::hashing::sha256_file(&steam::file_path(game, relative)).unwrap_or_default();
            record["files"][*relative].as_str() == Some(now.as_str())
        });
        Ok(matches.then(|| serde_json::json!({"state": "patched", "kit_version": record["kit_version"], "gun_layout": record["gun_layout"],
                                                  "features": record["features"], "packs": [], "build_key": "key"})))
    }

    fn patch(&self, game: &Path, _work: &Path, extra: &Extra, job: &Job) -> Result<serde_json::Value> {
        self.log(format!("patch {}", extra.refs.iter().map(|pack| pack.id.clone()).collect::<Vec<_>>().join(" ")));
        let originals = self.originals();
        let mut files = serde_json::Map::new();
        for (index, (relative, _)) in steam::FILES.iter().enumerate() {
            let path = steam::file_path(game, relative);
            let saved = steam::file_path(&backup(game).join("files"), relative);
            let now = gunkata_core::hashing::sha256_file(&path)?;
            if !saved.is_file() {
                if originals.iter().all(|(path, sha)| path != relative || *sha != now) {
                    return Err(err("patcher_not_original", format!("The patcher refused: {relative} is not the original"), ""));
                }
                fs::create_dir_all(saved.parent().unwrap()).unwrap();
                fs::copy(&path, &saved).unwrap();
            }
            job.note("Installing");
            let bytes = self.patched(relative, extra);
            fs::write(&path, &bytes).unwrap();
            files.insert(relative.to_string(), gunkata_core::hashing::sha256_bytes(&bytes).into());
            if index == 0 && self.die_after_first.swap(false, Ordering::SeqCst) {
                return Err(err("patcher_failed", "The patcher stopped without an answer: killed", ""));
            }
        }
        let mut packs: Vec<serde_json::Value> = gunkata_core::modkit::builtin_packs().iter().map(|pack| serde_json::json!({
            "id": pack.id, "version": pack.version, "sha256": pack.sha256, "name": pack.id, "provides": {"enemy_sets": [], "prop_materials": []}})).collect();
        packs.extend(extra.refs.iter().map(|pack| serde_json::json!({"id": pack.id, "version": pack.version, "sha256": pack.sha256, "name": pack.name,
            "author": pack.author, "provides": {"enemy_sets": pack.enemy_sets, "prop_materials": pack.prop_materials}})));
        let mut features = gunkata_core::modkit::kit_features();
        features.extend(extra.refs.iter().flat_map(|pack| pack.features()));
        let layout = self.layout.lock().unwrap().clone();
        fs::write(backup(game).join("installed.json"), serde_json::json!({"files": files, "kit_version": self.version.lock().unwrap().clone(),
            "gun_layout": layout, "features": features}).to_string()).unwrap();
        Ok(serde_json::json!({"files": files, "kit_version": self.version.lock().unwrap().clone(), "features": features, "packs": packs, "build_key": "key",
                              "gun_layout": layout}))
    }

    fn restore(&self, game: &Path, _job: &Job) -> Result<serde_json::Value> {
        self.log("restore".into());
        for (relative, _) in steam::FILES {
            let saved = steam::file_path(&backup(game).join("files"), relative);
            if !saved.is_file() {
                return Err(err("patcher_failed", "The patcher refused: no backup", ""));
            }
            fs::copy(&saved, steam::file_path(game, relative)).unwrap();
        }
        let _ = fs::remove_file(backup(game).join("installed.json"));
        Ok(serde_json::json!({}))
    }

    fn sequences(&self, game: &Path, out: &Path, _job: &Job) -> Result<()> {
        self.log(format!("sequences {}", game.display()));
        let source = self.sequences.lock().unwrap().clone().ok_or_else(|| err("patcher_failed", "The patcher refused: no sequences", ""))?;
        fs::copy(source, out).unwrap();
        Ok(())
    }
}

pub const MANIFEST: &str = "\"AppState\"\n{\n\t\"appid\"\t\t\"1079800\"\n\t\"name\"\t\t\"Pistol Whip\"\n\t\"StateFlags\"\t\t\"FLAGS\"\n\t\"installdir\"\t\t\"Pistol Whip\"\n\t\"buildid\"\t\t\"BUILD\"\n\t\"LastOwner\"\t\t\"76561198000000042\"\n}\n";

/// A computer with Steam in `<dir>/Steam` and a second library `<dir>/Games/SteamLibrary` that holds the game.
pub struct SteamWorld {
    pub dir: PathBuf,
    pub system: FakeSystem,
    pub kit: FakeKit,
}

impl SteamWorld {
    pub fn new(dir: &Path) -> SteamWorld {
        let root = dir.join("Steam");
        let library = dir.join("Games").join("SteamLibrary");
        fs::create_dir_all(root.join("steamapps")).unwrap();
        let vdf = format!("\"libraryfolders\"\n{{\n\t\"0\"\n\t{{\n\t\t\"path\"\t\t\"{}\"\n\t}}\n\t\"1\"\n\t{{\n\t\t\"path\"\t\t\"{}\"\n\t\t\"apps\"\n\t\t{{\n\t\t\t\"1079800\"\t\t\"3000000000\"\n\t\t}}\n\t}}\n}}\n",
                          escape(&root), escape(&library));
        fs::write(root.join("steamapps").join("libraryfolders.vdf"), vdf).unwrap();
        let world = SteamWorld { dir: dir.to_path_buf(), system: FakeSystem { roots: Mutex::new(vec![root]), running: AtomicBool::new(false), public: dir.join("Public") },
                                 kit: FakeKit::default() };
        world.install_game(&library, "4", steam::BUILD_ID);
        world
    }

    pub fn install_game(&self, library: &Path, flags: &str, build: &str) {
        let game = library.join("steamapps").join("common").join("Pistol Whip");
        fs::create_dir_all(game.join(steam::DATA).join("Plugins").join("x86_64")).unwrap();
        fs::write(game.join(steam::EXE), b"MZ").unwrap();
        fs::write(game.join(steam::DATA).join("Plugins").join("x86_64").join(steam::STEAM_API), b"MZ").unwrap();
        for (relative, _) in steam::FILES {
            let path = steam::file_path(&game, relative);
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(path, original(relative)).unwrap();
        }
        self.set_manifest(library, flags, build);
    }

    pub fn set_manifest(&self, library: &Path, flags: &str, build: &str) {
        fs::write(library.join("steamapps").join(format!("appmanifest_{}.acf", steam::APP_ID)), MANIFEST.replace("FLAGS", flags).replace("BUILD", build)).unwrap();
    }

    pub fn library(&self) -> PathBuf {
        self.dir.join("Games").join("SteamLibrary")
    }

    pub fn game(&self) -> PathBuf {
        self.library().join("steamapps").join("common").join("Pistol Whip")
    }

    pub fn file(&self, index: usize) -> PathBuf {
        steam::file_path(&self.game(), steam::FILES[index].0)
    }

    /// What Steam's "Verify integrity of game files" does: the original files back.
    pub fn steam_verifies(&self) {
        for (relative, _) in steam::FILES {
            fs::write(steam::file_path(&self.game(), relative), original(relative)).unwrap();
        }
    }

    pub fn sideloads(&self) -> PathBuf {
        self.dir.join("Public").join("PistolWhip").join("Sideloads")
    }

    pub fn set_running(&self, running: bool) {
        self.system.running.store(running, Ordering::SeqCst);
    }
}

/// A path as it is written inside a .vdf file (backslashes doubled).
pub fn escape(path: &Path) -> String {
    path.to_string_lossy().replace('\\', "\\\\")
}
