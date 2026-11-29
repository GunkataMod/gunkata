# Gunkata app

A desktop app that installs shared Pistol Whip levels on a Quest: it finds the headset, shows a level library, puts your own copy of the song into a level, pushes it and checks the copy. It can also patch your own game file with the mod kit and put the original back.

Built with Tauri 2: a Rust backend and a plain HTML/JS window. No framework and no bundler; the only Node dependency is the Tauri command-line tool.

## One download

The player installs nothing besides the app. They need their own copy of Pistol Whip on a Quest, and developer mode on the headset; the first start walks through that (developer mode, USB cable, allowing this computer, game version) and then opens the library.

| Inside the app | Used for | Notes |
|---|---|---|
| Audio decoding (mp3, m4a/AAC/ALAC, flac, wav, aiff, ogg), fingerprint matching, Ogg Vorbis encoding | Putting your audio into a level | Compiled into the program (`core/src/audio/`). No Python, no ffmpeg. Same fingerprint as `tools/share_level.py`, so manifests packed by that tool are what the app reads. |
| `adb` (Android platform-tools) | Everything on the headset | An adb already on this computer is preferred (`ANDROID_HOME`, PATH, the SDK and SideQuest folders), so the app shares its server with other tools. Otherwise the copy inside the app is used. Settings can name another. |
| `gunkata-modkit`, the mod kit from `modkit/` frozen with its own Python | The Mod kit page, and the first install of a level (reading the enemy sequences from your game file) | Driven through `version`, `build`, `verify` and `sequences`, which print JSON lines. |

Every bundled component and its licence is in `THIRD_PARTY.md`.

The app contacts one address only: the level library. No public library exists yet, so `DEFAULT_INDEX_SOURCE` in `core/src/settings.rs` is an empty, clearly marked placeholder; until it is set the Library page says so and works with a folder (or an address) chosen in Settings. There is no telemetry and no update check.

## Build and run

Needs Rust (1.87 or newer), a C compiler (libvorbis is compiled in) and Node 18 or newer. On Linux also the WebKitGTK development packages Tauri lists; on Windows the WebView2 runtime, which Windows 11 has.

```sh
cd app
npm install
sh helper/build.sh               # once: freeze the mod-kit helper into helper/dist/ (needs Python 3.12)
sh vendor/fetch-adb.sh           # once: copy adb from the Android SDK on this computer into vendor/
npm run dev                      # run from source
sh release-macos.sh              # macOS: build, sign with your Developer ID, verify, make the DMG
npx tauri build                  # Windows, Linux: installers in target/release/bundle/
```

The two "once" steps fill folders the bundle needs; they are not in the repository. Tauri builds for the system it runs on. `RELEASING.md` has the release steps for each system, signing, and the notarisation commands.

## Tests

```sh
cd app
cargo test -p gunkata-core       # backend against a fake adb and a fake mod-kit helper; the audio code against generated songs
node --test ui/                  # the window's pure helpers
```

`core/tests/fake_adb.py` stands in for adb. Its "headset" is a temporary folder, and shell lines run in the local `/bin/sh` with `/sdcard` mapped into it, so a quoting mistake fails in the test as it would on a headset. `core/tests/fake_patcher.py` stands in for the mod-kit helper and speaks the same JSON lines; its `sequences` command hands over the synthetic sequences of `tests/sequence_fixture.py`. The tests never start the real adb. `tests/backend.rs` covers: device listing and its problem states, game version detection, choosing between an installed and the bundled adb, listing and removing levels, names that could escape the level folder, hash verification of pushes (including a damaged copy), the whole patch and restore flow with resume, cancel, a refused game version, a wrong or missing original, a failing or missing helper, a helper for another game version, rebuilding when the gun option changes, the library from a folder and from a local HTTP server, level installs with real audio matching, and the enemy sequences: read once from the pulled game file, which is then gone; read from the backup when the game is patched; not read again; refused for a file that is not the original; and the built level's dictionary equal to the one the level was built with.

`tests/audio.rs` covers the audio code. Nine tests need nothing but Rust. Four more use `tools/share_level.py` with numpy and ffmpeg, when the test machine has them, as an independent check: the same files must give the same offsets and scores in both, and a level built by the app must check as aligned in the Python tool. They print `SKIPPED` otherwise. The backend tests run on macOS and Linux only (`#![cfg(unix)]`).

These prove the app's logic against the fakes. Nothing here has been run against a real headset.

## Layout

```text
core/                 Rust library with no window: all logic and all tests
  src/platform.rs       the only file with per-system code (tool and resource locations, data folder, no console window on Windows)
  src/proc.rs           run a program with a time limit, cancellation and line output
  src/adb.rs            adb wrapper, shell quoting, adb's errors turned into advice
  src/device.rs         devices, game version, levels on the headset, push and verify
  src/library.rs        index.json from a folder or URL, downloads checked by hash
  src/audio/            decode, resample, fingerprint, Vorbis encode, level ZIP: the native port of share_level.py install/check
  src/install.rs        check_audio / assemble and the install job
  src/modkit.rs         game-file status, patch and restore jobs, driving the helper
                        (the hashes it recognises are ../modkit/known_builds.json, shared with the helper)
  src/jobs.rs           steps, progress, cancel between steps
src-tauri/            the window: thin commands over core, one event stream for job progress
ui/                   index.html, style.css, view.js (pure helpers), app.js
helper/               freezes ../modkit into the helper program (PyInstaller spec and build scripts)
vendor/               fetch-adb.sh copies adb from this computer's Android SDK
release-macos.sh      build, sign and verify the macOS app
```

## How it behaves

**Installing a level.** Pick a level, pick your audio file. The app compares it with the level's fingerprint and tells you whether it is the charted recording and how far its start is off. "Install on headset" then: gets the level (downloads are checked against the library's hash), checks the headset has the game and any mod-kit features the level needs, reads the game's enemy movements from your own game file if this computer has not read them yet (below), builds the ZIP with your audio lined up and those movements put back, closes the game, copies the ZIP to `CustomLevels/zip`, and compares the sha256 on the headset with the local file. A damaged copy is deleted from the headset. Then it asks you to start the game. "Save as ZIP" does the same without a headset, once the enemy movements have been read.

**Enemy sequences.** A shared level carries no game data. Its sequence dictionary lists the names of the game's enemy sequences; the definitions (what each enemy does and when) are read from the player's own game. `core/src/sequences.rs` does it: the first install that needs them runs the helper's `sequences` command on the original game file and keeps the result as `sequences/sequences.json` in the data folder. The game file is the mod kit's backup when this computer has one. Otherwise the app copies the file from the headset (1.6 GB), reads it and deletes the copy at once, whether or not the reading worked; it does not become a mod-kit backup. Only the original 1.6.0.2 file is read: a patched or unknown file on the headset is refused before anything is copied. The app refuses a downloaded level whose dictionary is anything but a list of names, so it never passes a definition from a download on to the headset. The definitions are written into the built ZIP with the bytes `tools/share_level.py install` writes.

**Audio.** `core/src/audio/` is a port of `tools/share_level.py install`: the same fingerprint (version 1), thresholds, refusal codes and messages. The file is decoded by symphonia, resampled by a windowed-sinc resampler, cut or padded to the charted length at the charted sample rate, and encoded by libvorbis at quality 6. Files with more than two channels keep the first two. An m4a measures about 20 ms later than ffmpeg reports because the decoder keeps the AAC encoder's padding; that padding is trimmed with the rest, so the result lines up.

**Mod kit.** The status compares the sha256 of the game file on the headset with `known_game_files.json` and with builds made on this computer (`modkit/known.json` in the data folder, filled from what the helper reports about each build). "Patch my game" runs six steps: check the headset, that the game is exactly 1.6.0.2 and that the helper answers for that version; pull your game file and keep it as a backup; run the helper's `build`, which writes the patched file and a JSON description beside it; run its `verify`; close the game and push; compare sha256. Building needs about 5 GB free; the helper's scratch files are removed once the check passes. Each step looks for its own finished result first, so after a cancel or a failure the next run continues. The backup is written once, made read-only, and no code path deletes or replaces it. A file that is not the known original is never accepted as a backup. Any other game version is refused before anything is touched.

**Cancel.** A job stops before its next step. The audio tool and the patcher are also stopped mid-step, since they only write on this computer. A copy to the headset that has started is finished and verified.

**Data folder.** `~/Library/Application Support/Gunkata` on macOS, `%APPDATA%\Gunkata` on Windows, `~/.local/share/gunkata` on Linux. `GUNKATA_APP_DATA` overrides it.

## Not done yet

- Not run against a real headset: every adb interaction is tested against the fake only. Unconfirmed on a device: the exact text of `adb devices -l` and `dumpsys package` on current Horizon OS, `sha256sum` and `stat -c` in the headset's shell, write access to the game's `obb` and `CustomLevels` folders over adb, how long hashing and copying the 1.5 GB game file take, that the game imports a ZIP into `mix/<ZIP name without .zip>`, and that deleting that folder removes the level cleanly.
- The real helper has been run from a terminal on the real game file (it reproduces the kit's reference builds), and the app has been run against the fake helper. The app has not yet driven the real helper through a whole patch.
- Windows and Linux builds have not been made or run; only macOS (Apple silicon) was built here. The per-system code is in `platform.rs`; the helper and adb are picked up by the same two scripts on each system.
- The macOS build is signed but not notarised (`RELEASING.md`).
- The audio code has been measured on generated songs and against the Python tool, not yet on a catalogue of real recordings.
- Levels already on the headset are checked for mod-kit obstacle and enemy sets only; prop materials are not scanned there.
