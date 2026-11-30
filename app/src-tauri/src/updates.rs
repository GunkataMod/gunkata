//! Updates, through Tauri's updater plugin: look at the manifest, download, verify the signature, install.
//!
//! The manifest is `latest.json` of the newest GitHub release (`gunkata_core::remote::Remote::update_manifest`).
//! The plugin refuses any download whose signature was not made with the private half of the public key in
//! `tauri.conf.json`, and (`requireSignedVersion`) any whose signed version is not the one the manifest
//! announces, so an old release cannot be served as a new one. When to look and when it is safe to install
//! are decided in `gunkata_core::update` and `gunkata_core::jobs::Gate`.
use gunkata_core::jobs::Gate;
use serde::Serialize;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use tauri::{AppHandle, Runtime};
use tauri_plugin_updater::{Update, UpdaterExt};

/// What the banner shows about a newer version.
#[derive(Debug, Clone, Serialize, PartialEq, Default)]
pub struct Offer {
    pub version: String,
    /// "0.2" for 0.2.0: the name in the banner.
    pub name: String,
    /// The release notes from the manifest, as plain text.
    pub notes: String,
    pub date: String,
}

pub fn offer(update: &Update) -> Offer {
    Offer { name: gunkata_core::update::short_version(&update.version), version: update.version.clone(),
            notes: update.body.clone().unwrap_or_default().chars().take(8000).collect(),
            date: update.date.map(|date| date.date().to_string()).unwrap_or_default() }
}

/// Ask the manifest at `endpoint` whether there is a version newer than `current`. `target` names the
/// platform entry to read; None: this system's. An error is a reason in plain words.
pub async fn check<R: Runtime>(app: &AppHandle<R>, endpoint: &str, current: &str, target: Option<&str>) -> Result<Option<Update>, String> {
    let url = endpoint.parse().map_err(|_| format!("The update address is not valid: {endpoint}"))?;
    let current = current.to_string();
    let mut builder = app.updater_builder().timeout(Duration::from_secs(30))
        .version_comparator(move |_, remote| gunkata_core::update::is_newer(&current, &remote.version.to_string()))
        .endpoints(vec![url]).map_err(|error| format!("The update address was refused: {error}"))?;
    if let Some(target) = target {
        builder = builder.target(target);
    }
    let updater = builder.build().map_err(|error| format!("The updater could not start: {error}"))?;
    updater.check().await.map_err(|error| format!("The update server could not be read: {error}"))
}

/// Download the update and verify its signature. Only verified bytes are returned.
pub async fn download(update: &Update, mut on_progress: impl FnMut(u64, Option<u64>)) -> Result<Vec<u8>, String> {
    let mut received = 0u64;
    update.download(|chunk, total| {
        received += chunk as u64;
        on_progress(received, total);
    }, || {}).await.map_err(|error| format!("The update was not installed: {error}"))
}

/// Install once no transfer to the headset and no patch is running, and keep any from starting meanwhile.
/// `deferred` is called once if it has to wait. On failure the app is released again and the reason returned.
pub fn apply(gate: &Gate, give_up: &AtomicBool, deferred: &dyn Fn(), install: impl FnOnce() -> Result<(), String>) -> Result<(), String> {
    if !gate.begin_update_when_idle(Duration::from_millis(500), give_up, deferred) {
        return Err("The update was called off.".into());
    }
    install().inspect_err(|_| gate.end_update())
}

#[cfg(test)]
mod tests {
    use super::*;
    use base64::Engine;
    use std::io::{BufRead, BufReader, Cursor, Write};
    use std::sync::atomic::Ordering;
    use std::sync::{Arc, Mutex};

    const TARGET: &str = "test-target";

    fn encode(text: String) -> String {
        base64::engine::general_purpose::STANDARD.encode(text)
    }

    struct Key {
        pair: minisign::KeyPair,
    }

    impl Key {
        fn new() -> Key {
            Key { pair: minisign::KeyPair::generate_unencrypted_keypair().unwrap() }
        }

        /// The public key as `tauri.conf.json` holds it.
        fn public(&self) -> String {
            encode(self.pair.pk.to_box().unwrap().to_string())
        }

        /// A signature of `bytes` as `tauri signer sign --app-version` writes it.
        fn sign(&self, bytes: &[u8], version: &str) -> String {
            let comment = format!("timestamp:1700000000\tfile:Gunkata.app.tar.gz\tversion:{version}");
            encode(minisign::sign(Some(&self.pair.pk), &self.pair.sk, Cursor::new(bytes), Some(&comment), Some("signature from tauri secret key")).unwrap().to_string())
        }
    }

    /// A local update server: `latest.json` and one artifact, both replaceable, and a log of what was asked for.
    #[derive(Clone)]
    struct Server {
        address: String,
        files: Arc<Mutex<std::collections::BTreeMap<String, Vec<u8>>>>,
        asked: Arc<Mutex<Vec<String>>>,
    }

    impl Server {
        fn start() -> Server {
            let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
            let server = Server { address: format!("http://{}", listener.local_addr().unwrap()), files: Default::default(), asked: Default::default() };
            let seen = server.clone();
            std::thread::spawn(move || {
                for stream in listener.incoming().flatten() {
                    let mut reader = BufReader::new(stream.try_clone().unwrap());
                    let mut line = String::new();
                    let _ = reader.read_line(&mut line);
                    loop {
                        let mut header = String::new();
                        if reader.read_line(&mut header).unwrap_or(0) == 0 || header.trim().is_empty() {
                            break;
                        }
                    }
                    let path = line.split_whitespace().nth(1).unwrap_or("/").trim_start_matches('/').to_string();
                    seen.asked.lock().unwrap().push(path.clone());
                    let mut stream = stream;
                    let found = seen.files.lock().unwrap().get(&path).cloned();
                    let _ = match found {
                        Some(body) => stream.write_all(format!("HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", body.len()).as_bytes())
                            .and_then(|_| stream.write_all(&body)),
                        None => stream.write_all(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"),
                    };
                }
            });
            server
        }

        fn manifest(&self) -> String {
            format!("{}/latest.json", self.address)
        }

        /// Publish a release: the artifact and a manifest that names it.
        fn publish(&self, version: &str, artifact: &[u8], signature: &str) {
            self.publish_as(TARGET, "Gunkata.app.tar.gz", version, artifact, signature)
        }

        /// The same, for the platform `target` (a key of the manifest's `platforms`) and under the file's own name.
        fn publish_as(&self, target: &str, name: &str, version: &str, artifact: &[u8], signature: &str) {
            let manifest = serde_json::json!({ "version": version, "notes": "Faster installs.\nA new level filter.", "pub_date": "2026-12-01T10:00:00Z",
                "platforms": { target: { "signature": signature, "url": format!("{}/{name}", self.address) } } });
            let mut files = self.files.lock().unwrap();
            files.insert("latest.json".into(), manifest.to_string().into_bytes());
            files.insert(name.into(), artifact.to_vec());
        }
    }

    /// An app with the updater plugin, trusting `public`. Plain http is allowed here only because the server is local.
    fn app(public: &str) -> tauri::App<tauri::test::MockRuntime> {
        let mut context = tauri::test::mock_context(tauri::test::noop_assets());
        context.config_mut().plugins.0.insert("updater".into(), serde_json::json!({
            "pubkey": public, "requireSignedVersion": true, "dangerousInsecureTransportProtocol": true }));
        tauri::test::mock_builder().plugin(tauri_plugin_updater::Builder::new().build()).build(context).unwrap()
    }

    fn wait<T>(future: impl std::future::Future<Output = T>) -> T {
        tauri::async_runtime::block_on(future)
    }

    #[test]
    fn a_newer_signed_release_is_offered_downloaded_and_verified() {
        let (key, server) = (Key::new(), Server::start());
        let artifact = b"THE NEW APP, PACKED".to_vec();
        server.publish("0.2.0", &artifact, &key.sign(&artifact, "0.2.0"));
        let app = app(&key.public());
        let update = wait(check(app.handle(), &server.manifest(), "0.1.0", Some(TARGET))).unwrap().expect("0.2.0 is newer than 0.1.0");
        assert_eq!(offer(&update), Offer { version: "0.2.0".into(), name: "0.2".into(), notes: "Faster installs.\nA new level filter.".into(), date: "2026-12-01".into() });
        // Looking downloads nothing: the artifact is fetched only when the user says so.
        assert_eq!(*server.asked.lock().unwrap(), ["latest.json"]);
        let mut progress = Vec::new();
        let bytes = wait(download(&update, |received, total| progress.push((received, total)))).unwrap();
        assert_eq!(bytes, artifact);
        assert_eq!(progress.last().map(|last| last.0), Some(artifact.len() as u64));
    }

    #[test]
    fn the_same_or_an_older_release_is_not_offered_and_a_dead_server_is_a_quiet_reason() {
        let (key, server) = (Key::new(), Server::start());
        let artifact = b"AN APP".to_vec();
        let app = app(&key.public());
        for (published, running) in [("0.2.0", "0.2.0"), ("0.1.9", "0.2.0"), ("0.2.0", "1.0.0")] {
            server.publish(published, &artifact, &key.sign(&artifact, published));
            assert!(wait(check(app.handle(), &server.manifest(), running, Some(TARGET))).unwrap().is_none(), "{published} offered to {running}");
        }
        // A release with nothing for this platform, a manifest that is not one, and no server at all: each is an
        // error value for the log and the Settings page, never a panic and never an offer.
        server.publish("0.3.0", &artifact, &key.sign(&artifact, "0.3.0"));
        assert!(wait(check(app.handle(), &server.manifest(), "0.2.0", Some("some-other-system"))).is_err());
        server.files.lock().unwrap().insert("latest.json".into(), b"<html>Not Found</html>".to_vec());
        assert!(wait(check(app.handle(), &server.manifest(), "0.2.0", Some(TARGET))).is_err());
        let nowhere = wait(check(app.handle(), "http://127.0.0.1:9/latest.json", "0.2.0", Some(TARGET)));
        assert!(nowhere.err().unwrap().starts_with("The update server could not be read"));
        assert!(wait(check(app.handle(), "not an address", "0.2.0", Some(TARGET))).is_err());
        assert!(!server.asked.lock().unwrap().iter().any(|path| path.ends_with(".tar.gz")));
    }

    #[test]
    fn a_download_whose_signature_does_not_match_is_rejected() {
        let (key, stranger, server) = (Key::new(), Key::new(), Server::start());
        let (genuine, tampered) = (b"THE NEW APP, PACKED".to_vec(), b"THE NEW APP, WITH SOMETHING ADDED".to_vec());
        let app = app(&key.public());
        let attempt = |version: &str, artifact: &[u8], signature: String| {
            server.publish(version, artifact, &signature);
            let update = wait(check(app.handle(), &server.manifest(), "0.1.0", Some(TARGET))).unwrap().expect("offered");
            wait(download(&update, |_, _| {}))
        };
        // The file was changed after it was signed.
        assert!(attempt("0.2.0", &tampered, key.sign(&genuine, "0.2.0")).is_err());
        // It is signed, but not with this app's key.
        assert!(attempt("0.2.0", &tampered, stranger.sign(&tampered, "0.2.0")).is_err());
        // No signature, or not one at all.
        assert!(attempt("0.2.0", &genuine, String::new()).is_err());
        assert!(attempt("0.2.0", &genuine, encode("not a signature".into())).is_err());
        // A genuine older release offered under a newer version number: its signature names the version it was made for.
        assert!(attempt("0.9.0", &genuine, key.sign(&genuine, "0.2.0")).is_err());
        // And the genuine one passes.
        assert_eq!(attempt("0.2.0", &genuine, key.sign(&genuine, "0.2.0")).unwrap(), genuine);
    }

    #[test]
    fn an_install_is_deferred_while_a_transfer_or_patch_runs() {
        let gate = Arc::new(Gate::default());
        gate.begin_job().unwrap();
        let (installed, deferred) = (Arc::new(AtomicBool::new(false)), Arc::new(AtomicBool::new(false)));
        let worker = {
            let (gate, installed, deferred) = (gate.clone(), installed.clone(), deferred.clone());
            std::thread::spawn(move || apply(&gate, &AtomicBool::new(false), &|| deferred.store(true, Ordering::SeqCst), || {
                installed.store(true, Ordering::SeqCst);
                Ok(())
            }))
        };
        std::thread::sleep(Duration::from_millis(700));
        assert!(deferred.load(Ordering::SeqCst) && !installed.load(Ordering::SeqCst), "the job is still running: nothing is replaced");
        gate.end_job();
        worker.join().unwrap().unwrap();
        assert!(installed.load(Ordering::SeqCst));
        assert_eq!(gate.begin_job().unwrap_err().code, "updating", "no transfer starts while the app is being replaced");

        // An install that fails gives the app back.
        let gate = Gate::default();
        assert_eq!(apply(&gate, &AtomicBool::new(false), &|| {}, || Err("disk full".into())), Err("disk full".to_string()));
        gate.begin_job().unwrap();
    }

    /// What `app/release.sh` and `app/release-windows-sign.sh` run on the files they made, before anything is uploaded:
    ///   GUNKATA_RELEASE_ARTIFACT=<file> GUNKATA_RELEASE_SIGNATURE=<file>.sig cargo test -p gunkata-app a_release_artifact -- --ignored
    /// The artifact is served from a local server and taken through the same check, download and signature
    /// verification an installed app performs, with the public key the app is built with.
    ///
    /// `GUNKATA_RELEASE_TARGET` names the platform the file is for, as the manifest does (`windows-x86_64`): the
    /// manifest then has that entry and the app is asked for it, as the app on that system asks. A Windows file
    /// must also be what the updater there can run: a program (it is written out as an `.exe` and started as the
    /// NSIS installer). `GUNKATA_RELEASE_VERSION` is the version the file was signed for, when it is not this
    /// source's. Verification is the same code on every system, so a Windows file is proven on the Mac that signs it.
    #[test]
    #[ignore]
    fn a_release_artifact_is_accepted_by_the_app_as_built() {
        let path = std::path::PathBuf::from(std::env::var("GUNKATA_RELEASE_ARTIFACT").expect("GUNKATA_RELEASE_ARTIFACT"));
        let artifact = std::fs::read(&path).unwrap();
        let signature = std::fs::read_to_string(std::env::var("GUNKATA_RELEASE_SIGNATURE").expect("GUNKATA_RELEASE_SIGNATURE")).unwrap();
        let target = std::env::var("GUNKATA_RELEASE_TARGET").unwrap_or_else(|_| TARGET.into());
        let version = std::env::var("GUNKATA_RELEASE_VERSION").unwrap_or_else(|_| env!("CARGO_PKG_VERSION").into());
        let name = path.file_name().unwrap().to_string_lossy().to_string();
        if target.starts_with("windows-") {
            // What the plugin looks at on Windows (`infer`): a zip is unpacked, a program is run as the installer.
            assert!(artifact.starts_with(b"MZ") && name.ends_with("-setup.exe"), "{name} is not a Windows installer");
            let header = u32::from_le_bytes(artifact[0x3c..0x40].try_into().unwrap()) as usize;
            assert_eq!(&artifact[header..header + 4], b"PE\0\0", "{name} is not a Windows program");
            let machine = u16::from_le_bytes(artifact[header + 4..header + 6].try_into().unwrap());
            assert!(matches!((target.as_str(), machine), ("windows-x86_64", 0x8664 | 0x014c) | ("windows-aarch64", 0xaa64)), "{name} is for machine {machine:#x}, not for {target}");
        }
        let config: serde_json::Value = serde_json::from_str(include_str!("../tauri.conf.json")).unwrap();
        let app = app(config["plugins"]["updater"]["pubkey"].as_str().unwrap());
        let server = Server::start();
        server.publish_as(&target, &name, &version, &artifact, signature.trim());
        let update = wait(check(app.handle(), &server.manifest(), "0.0.0", Some(&target))).unwrap().expect("offered to an older app");
        assert_eq!(update.version, version);
        assert!(wait(download(&update, |_, _| {})).unwrap() == artifact, "the artifact verifies against the app's public key and is signed for {version}");
        // An app on another system is not offered this file.
        let other = if target == "darwin-aarch64" { "windows-x86_64" } else { "darwin-aarch64" };
        assert!(wait(check(app.handle(), &server.manifest(), "0.0.0", Some(other))).is_err());
        // The same file with one byte changed, or announced as another version, is refused.
        let mut changed = artifact.clone();
        let middle = changed.len() / 2;
        changed[middle] ^= 1;
        server.publish_as(&target, &name, &version, &changed, signature.trim());
        let update = wait(check(app.handle(), &server.manifest(), "0.0.0", Some(&target))).unwrap().unwrap();
        assert!(wait(download(&update, |_, _| {})).is_err());
        server.publish_as(&target, &name, "99.0.0", &artifact, signature.trim());
        let update = wait(check(app.handle(), &server.manifest(), "0.0.0", Some(&target))).unwrap().unwrap();
        assert!(wait(download(&update, |_, _| {})).is_err());
    }

    #[test]
    fn the_app_is_built_with_the_public_key_only_and_an_https_manifest() {
        let config: serde_json::Value = serde_json::from_str(include_str!("../tauri.conf.json")).unwrap();
        let updater = &config["plugins"]["updater"];
        let public = String::from_utf8(base64::engine::general_purpose::STANDARD.decode(updater["pubkey"].as_str().unwrap()).unwrap()).unwrap();
        assert!(public.contains("minisign public key") && !public.to_lowercase().contains("secret"));
        assert_eq!(updater["requireSignedVersion"], true);
        assert!(updater.get("dangerousInsecureTransportProtocol").is_none());
        assert_eq!(updater["endpoints"][0], gunkata_core::remote::Remote::default().update_manifest());
        assert_eq!(config["version"], env!("CARGO_PKG_VERSION"));
    }
}
