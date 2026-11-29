# Gunkata app

A desktop app that installs shared Pistol Whip levels on a Quest: plug in the headset, pick a level, press Send. It finds the headset, shows a level library, gets the song, checks it is the recording the level was charted to, lines it up, pushes the level and checks the copy. It can also patch your own game file with the mod kit and put the original back, and pack a level you built for submission to the library.

Built with Tauri 2: a Rust backend and a plain HTML/JS window. No framework and no bundler; the only Node dependency is the Tauri command-line tool.

## One download

The player installs nothing besides the app. They need their own copy of Pistol Whip 1.6.0.2, bought from the Meta Quest Store, on a Quest, and developer mode on the headset ("Who this is for" in the repository's README: the released app works with nothing else); the first start walks through that (developer mode, USB cable, allowing this computer, game version) and then opens the library.

| Inside the app | Used for | Notes |
|---|---|---|
| Audio decoding (mp3, m4a/AAC/ALAC, flac, wav, aiff, ogg), fingerprint matching, Ogg Vorbis encoding | Putting your audio into a level | Compiled into the program (`core/src/audio/`). No Python, no ffmpeg. Same fingerprint as `tools/share_level.py`, so manifests packed by that tool are what the app reads. |
| `adb` (Android platform-tools) | Everything on the headset | An adb already on this computer is preferred (`ANDROID_HOME`, PATH, the SDK and SideQuest folders), so the app shares its server with other tools. Otherwise the copy inside the app is used. Settings can name another. |
| `gunkata-modkit`, the mod kit from `modkit/` frozen with its own Python | The Mod kit page, and the first install of a level (reading the enemy sequences from your game file) | Driven through `version`, `build`, `verify` and `sequences`, which print JSON lines. |
| `gunkata-share`, `tools/share_level.py` frozen in the same folder | The Submit page: packing a level, drawing its preview frames, `validate --strict` | One implementation of the sharing format, not two. It has no audio decoder; the app computes the fingerprint and hands it over. |

**Not inside the app: the song helper.** The app can fetch a level's song from the link the level was built with. That is done by yt-dlp, a separate third-party program that this project does not make, bundle or ship. The app downloads it from the yt-dlp project's own releases only when the user presses "Install" (or uses a yt-dlp already on the computer), keeps it in the data folder, and works without it: a song file can always be added by hand. Users are responsible for having the right to the audio they fetch. "The song" below has the details.

Every bundled component and its licence is in `THIRD_PARTY.md`.

What the app contacts: the level library (`index.json`, `ratings.json`, covers, levels and any audio a level hosts); and, only after the user presses "Install" or "Update helper", the yt-dlp project's release files on GitHub. The helper, once installed, contacts the links levels were built with. Links the user presses (a level's source, its rating thread, the submission form, the repository) open in the browser. At start it also reads two small files from the project's own pages: the remote config (`app/remote-config.json` on the repository's default branch, with a second address to fall back on) and, unless switched off in Settings, the update manifest of the newest release. An update is downloaded only when the user chooses "Install and restart". The public library's address is compiled in but its repository is not public yet; until it is, the Library page says the library could not be reached and works with a folder (or an address) chosen in Settings. There is no telemetry: none of these requests carries anything about the user or the headset. The app holds no account and no token of any kind.

## Build and run

Needs Rust (1.87 or newer), a C compiler (libvorbis is compiled in) and Node 18 or newer. On Linux also the WebKitGTK development packages Tauri lists; on Windows the WebView2 runtime, which Windows 11 has.

```sh
cd app
npm install
sh helper/build.sh               # once: freeze the mod-kit helper into helper/dist/ (needs Python 3.12)
sh vendor/fetch-adb.sh           # once: copy adb from the Android SDK on this computer into vendor/
npm run dev                      # run from source
sh release-macos.sh              # macOS: build, sign with your Developer ID, verify, make the DMG
sh release.sh                    # a release for this system: the above, the signed update file and the update manifest (publishes nothing)
npx tauri build                  # Windows, Linux: installers in target/release/bundle/
```

The two "once" steps fill folders the bundle needs; they are not in the repository. Tauri builds for the system it runs on. `RELEASING.md` has the release steps for each system, signing, and the notarisation commands.

## Tests

```sh
cd app
cargo test -p gunkata-core       # backend against a fake adb and a fake mod-kit helper; the audio code against generated songs
cargo test -p gunkata-app        # the updater plugin against a local update server and a throwaway signing key
node --test ui/                  # the window's pure helpers
```

`ui/app.test.js` runs the window's own code (`app.js`) against a small stand-in document (`ui/testdom.js`) and a stand-in backend: the song dialog (no helper: both ways offered; Install chosen: later sends go straight through; a file with "don't ask again": later sends open the picker; a failed fetch: the file half with the reason), the single progress bar, a library of 250 levels drawn as a window of cards with search, filters and sorting, the level page, the Submit and Maintainer pages, the helper controls in Settings, and the welcome note. `ui/view.test.js` covers the pure helpers.

`core/tests/fake_adb.py` stands in for adb. Its "headset" is a temporary folder, and shell lines run in the local `/bin/sh` with `/sdcard` mapped into it, so a quoting mistake fails in the test as it would on a headset. `core/tests/fake_patcher.py` stands in for the mod-kit helper and speaks the same JSON lines; its `sequences` command hands over the synthetic sequences of `tests/sequence_fixture.py`. The tests never start the real adb. `tests/backend.rs` covers: device listing and its problem states, game version detection, choosing between an installed and the bundled adb, listing and removing levels, names that could escape the level folder, hash verification of pushes (including a damaged copy), the whole patch and restore flow with resume, cancel, a refused game version, a wrong or missing original, a failing or missing helper, a helper for another game version, rebuilding when the gun option changes, the library from a folder and from a local HTTP server, level installs with real audio matching, and the enemy sequences: read once from the pulled game file, which is then gone; read from the backup when the game is patched; not read again; refused for a file that is not the original; and the built level's dictionary equal to the one the level was built with. Also: the index kept and asked about with its ETag, served from a local port (fresh, unchanged, changed, offline), ratings, audio hosted with a level; the song helper against `core/tests/fake_ytdlp.py` and a stand-in release page on a local port (install only with a matching checksum, update, remove, a user's own copy left alone; a song fetched once into the cache; each failure named); a send that fetches its song, one that needs the user, one whose link is dead or gives another recording, one whose level includes its audio; a submission packed, checked and wrapped by `core/tests/fake_share.py` (the real `tools/share_level.py`, with only the preview drawing stood in for) and read back by the index repository's `review.py`; a submission under review sent as `REVIEW – …`; and the welcome note's first-launch rule. **No test downloads anything from the internet or starts a real yt-dlp**: the test settings point the helper at a file that does not exist unless a test writes a fake one.

`tests/audio.rs` covers the audio code. Nine tests need nothing but Rust. Four more use `tools/share_level.py` with numpy and ffmpeg, when the test machine has them, as an independent check: the same files must give the same offsets and scores in both, and a level built by the app must check as aligned in the Python tool. They print `SKIPPED` otherwise. The backend tests run on macOS and Linux only (`#![cfg(unix)]`).

Also covered: the ownership check against the fake adb (a store install with the right certificate passes; a copy with no installer, `com.android.shell`, `adb`, another installer, a claimed installer started from the shell, or disagreeing queries is refused; so are a wrong certificate, a wrong version, a device that is not a Quest and an unknown game file; a known patched build passes; with the reference values emptied nobody is blocked and the log says "ownership check not configured"; the certificate read from an APK's signing block when the system prints no short hash); the remote config's order (first address, second address, kept copy, built-in values) against two local servers; when an update check is due; and an install waiting for a running job. `src-tauri/src/updates.rs` runs Tauri's updater plugin itself against a local server: a newer release offered, the same or an older one not offered, and a changed file, a foreign key, a missing signature and an old release under a new version number all rejected. `tests/test_read_game_identity.py` in the repository's Python suite runs `tools/read_game_identity.py` against the same fake adb.

These prove the app's logic against the fakes. Nothing here has been run against a real headset, and no update has been installed from a real release.

## Layout

```text
core/                 Rust library with no window: all logic and all tests
  src/platform.rs       the only file with per-system code (tool and resource locations, data folder, no console window on Windows)
  src/proc.rs           run a program with a time limit, cancellation and line output
  src/adb.rs            adb wrapper, shell quoting, adb's errors turned into advice
  src/device.rs         devices, game version, levels on the headset, push and verify
  src/library.rs        index.json and ratings.json from a folder or URL (kept, re-asked with ETag), downloads checked by hash
  src/fetcher.rs        the song helper: find, install, update, remove, fetch into the cache, name each failure
  src/submit.rs         pack, check and wrap a built level for submission; the filled-in issue form address
  src/review.rs         submissions fetched for review (the Maintainer page)
  src/welcome.rs        the welcome note's once-ever rule
  src/config.rs         the addresses compiled into the app
  src/remote.rs         the remote config: addresses read at start, a kept copy, the compiled values
  src/update.rs         when to look for an update and what to remember; src-tauri/src/updates.rs drives the updater plugin
  src/ownership.rs      the ownership and platform check
  data/                 ownership.json (the store copy's reference values, with its schema) and quest_models.json
  src/log.rs            gunkata.log in the data folder
  src/audio/            decode, resample, fingerprint, Vorbis encode, level ZIP: the native port of share_level.py install/check
  src/install.rs        check_audio / assemble and the install job
  src/modkit.rs         game-file status, patch and restore jobs, driving the helper
                        (the hashes it recognises are ../modkit/known_builds.json, shared with the helper)
  src/jobs.rs           steps, progress, cancel between steps; the gate that keeps an update from interrupting a job
src-tauri/            the window: thin commands over core, one event stream for job progress
ui/                   index.html, style.css, view.js (pure helpers), app.js, welcome.js (the welcome note's text: edit it there)
helper/               freezes ../modkit into the helper program (PyInstaller spec and build scripts)
vendor/               fetch-adb.sh copies adb from this computer's Android SDK
release-macos.sh      build, sign and verify the macOS app
release.sh            everything for a release except publishing it: build, signed update file, update manifest
remote-config.json    the remote config the app reads from the repository's default branch
```

## How it behaves

**Sending a level.** Pick a level, press "Send to headset". The app gets the level (downloads are checked against the library's hash), checks the headset has the game and any mod-kit features the level needs, reads the game's enemy movements from your own game file if this computer has not read them yet (below), gets the song (next paragraph), checks it against the level's fingerprint, builds the ZIP with the audio lined up and those movements put back, closes the game, copies the ZIP to `CustomLevels/zip`, and compares the sha256 on the headset with the local file. A damaged copy is deleted from the headset. The window shows one progress bar and the name of the stage; the fingerprint figures appear only when the match fails. "Save as ZIP" does the same without a headset, once the enemy movements have been read.

**The song.** In this order: a file you chose for this send ("Use my own file…", or a file dropped on the window); audio the level hosts because its submitter cleared it (downloaded with the level, checked by hash); a file you chose for this level before (remembered in `songs.json`); a song already fetched from the level's link (`song-cache/`); a fetch from the level's link by the helper. When none of these is possible the app shows one dialog with both ways side by side: **Install the helper** ("Gunkata fetches each song from the link its level was built with. That needs a small free helper (yt-dlp).") and **Get it yourself** (the link with "Open link", "Choose file…" and a drop target). "Don't ask again — I'll always add files myself" makes later sends open the file picker directly; Settings takes that back, and installs the helper later. A yt-dlp already on the computer is used without asking.

- *Install*: `core/src/fetcher.rs` downloads `https://github.com/yt-dlp/yt-dlp/releases/latest/download/<asset>` with `<asset>` one of `yt-dlp_macos`, `yt-dlp.exe`, `yt-dlp_linux`, `yt-dlp_linux_aarch64`, and `…/latest/download/SHA2-256SUMS`; keeps the program only if its SHA-256 is the one that file lists for it; stores it as `tools/yt-dlp` in the data folder, never inside the app; and checks that it starts. "Update helper" does the same again. "Remove helper" deletes that copy. A yt-dlp the user installed is never updated or removed by the app.
- *Fetch*: the helper is run as the user (never when the app itself runs as an administrator) with `--ignore-config --no-playlist --format "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio[ext=mp3]/bestaudio[acodec=vorbis]" --max-filesize 200M --match-filter "!is_live" … --output <song-cache>/<key>.%(ext)s -- <link>`: audio only, in a format the app's decoder reads, one item, no post-processing (so no ffmpeg is needed). The app itself reads no website.
- *Failures*, each back in the same dialog's file half with the reason on top: the link is dead or changed ("report this level's link as broken" opens the level's page on the index in the browser, and does nothing else); the helper could not read the page (offer: update it and try again); no network; the fetched audio is a different recording (it is deleted from the cache; the figures are shown).
- *Cache*: fetched songs stay in `song-cache/` so a level is not fetched twice. Settings shows the size and clears it.

**Enemy sequences.** A shared level carries no game data. Its sequence dictionary lists the names of the game's enemy sequences; the definitions (what each enemy does and when) are read from the player's own game. `core/src/sequences.rs` does it: the first install that needs them runs the helper's `sequences` command on the original game file and keeps the result as `sequences/sequences.json` in the data folder. The game file is the mod kit's backup when this computer has one. Otherwise the app copies the file from the headset (1.6 GB), reads it and deletes the copy at once, whether or not the reading worked; it does not become a mod-kit backup. Only the original 1.6.0.2 file is read: a patched or unknown file on the headset is refused before anything is copied. The app refuses a downloaded level whose dictionary is anything but a list of names, so it never passes a definition from a download on to the headset. The definitions are written into the built ZIP with the bytes `tools/share_level.py install` writes.

**Audio.** `core/src/audio/` is a port of `tools/share_level.py install`: the same fingerprint (version 1), thresholds, refusal codes and messages. The file is decoded by symphonia, resampled by a windowed-sinc resampler, cut or padded to the charted length at the charted sample rate, and encoded by libvorbis at quality 6. Files with more than two channels keep the first two. An m4a measures about 20 ms later than ffmpeg reports because the decoder keeps the AAC encoder's padding; that padding is trimmed with the rest, so the result lines up.

**Mod kit.** The status compares the sha256 of the game file on the headset with `known_game_files.json` and with builds made on this computer (`modkit/known.json` in the data folder, filled from what the helper reports about each build). "Patch my game" runs six steps: check the headset, that the game is exactly 1.6.0.2 and that the helper answers for that version; pull your game file and keep it as a backup; run the helper's `build`, which writes the patched file and a JSON description beside it; run its `verify`; close the game and push; compare sha256. Building needs about 5 GB free; the helper's scratch files are removed once the check passes. Each step looks for its own finished result first, so after a cancel or a failure the next run continues. The backup is written once, made read-only, and no code path deletes or replaces it. A file that is not the known original is never accepted as a backup. Any other game version is refused before anything is touched.

**Cancel.** A job stops before its next step. The audio tool and the patcher are also stopped mid-step, since they only write on this computer. A copy to the headset that has started is finished and verified.

**The library.** The index is one file, fetched once, kept, and afterwards asked about with its ETag and date. Search (title, song, artist, mapper, tags, description), sorting (newest, title, artist, length, tempo, workout intensity, rating) and filters (stock game or mod kit, world tag, difficulty, length, audio included or fetched from a link) work on that one list in the window; only the cards near the visible part are drawn, so hundreds of levels cost no more than a screenful. Ratings come from `ratings.json` beside the index; "Rate this level" opens the level's thread in the browser.

**Submit a level.** Choose a built level ZIP. The app reads the names from it, asks for the link to the recording and the rest, computes the fingerprint, has `gunkata-share` pack it (no song, no game data, preview frames drawn) and run `validate --strict`, and shows either the problems in plain words or `<slug>.gunkata-submission.zip` under `submissions/` in the data folder. "Open submission page" opens the index repository's issue form with the fields filled in; the user attaches the file there. Audio is included only when the user ticks the declaration and gives a reason and a sentence; it is encoded again if it is over 192 kbit/s.

**Maintainer.** Off unless switched on in Settings, where the `review` folder of the index repository's clone is chosen. The page lists what `tools/review.py fetch` put there and sends one to the headset through the ordinary install, named `REVIEW – <title>` in the game and `REVIEW _ <title>.zip` on the headset. Sending it again replaces it without asking.

**Ownership and platform check.** `core/src/ownership.rs`, run when a headset with the game is found and again before every install, patch and restore. Five checks: (1) the device reports manufacturer Oculus or Meta and a Quest model (`core/data/quest_models.json`); (2) Pistol Whip is installed as version 1.6.0.2 (versionCode 2105); (3) the system recorded the Quest Store's installer, `com.oculus.ocms`, as the install source, in both `dumpsys package` (`installerPackageName`) and `pm list packages -i`, and the install was not started from the shell (`initiatingPackageName`), which is what `adb install -i` cannot fake; (4) the short hash of the signing certificate that `dumpsys package` prints is the official one, `e1f8fb05`; (5) the game data file's sha256 is the original's or a build the mod kit made (a patch or restore leaves this one to the mod kit, which is how an unknown file is repaired from the saved original). The reference values are in `core/data/ownership.json`, read with `tools/read_game_identity.py` from a purchased copy; an empty list there switches its check off and the log says "ownership check not configured". The normal path is four quick adb queries and the game-file hash the app already keeps. Only if a system prints no short hash does the app read the certificate from the APK itself: about 70 KB from the end of `base.apk` and its signing block, as hex text through the shell, compared by SHA-256; nothing is written to the computer and the APK is never pulled. When a check fails, installs and patches are blocked with one sentence, "Gunkata works only with a copy of the game bought from the Meta Quest Store (version 1.6.0.2).", the reason for this headset in smaller text, and "Re-check". "Save as ZIP" is not blocked: it does not touch a headset.

This is not copy protection: the source is open and the check can be built out. The short hash is 32 bits, so a deliberately crafted certificate could match it; the deep check does not have that weakness but is not the normal path. A source build made with `--features dev-override` skips the check when `GUNKATA_SKIP_OWNERSHIP_CHECK=1`; without that feature, which no release script enables, the variable is ignored. The Python command-line tools never talk to a headset (they print the adb commands), so there is nothing to mirror there: people running the source are trusted.

**Updates and the remote config.** `RELEASING.md` describes both. In short: the app reads `app/remote-config.json` from the repository at start (addresses, a message of the day, a minimum version), looks for a newer release at start and daily, shows a banner with "Install and restart", "Later" and "What's new", verifies the download's signature, and installs only when no job is running.

**Welcome and About.** The author's note is shown once, on the very first launch: `core/src/welcome.rs` shows it only when the data folder has no `welcome-seen` file and nothing else in it, and writes that file at once. The file names no version, so an update never shows the note again; an installation with data but no file counts as having seen it. "About Gunkata" shows the same note at any time, with the version, the licences link and the not-affiliated notice. The text is `ui/welcome.js`, including the "Who this is for" paragraph under it; the repository and tip addresses are `core/src/config.rs` or the remote config (with no tip address there is no tip button and no tip sentence).

**Data folder.** `~/Library/Application Support/Gunkata` on macOS, `%APPDATA%\Gunkata` on Windows, `~/.local/share/gunkata` on Linux. `GUNKATA_APP_DATA` overrides it.

## Not done yet

- **The song helper has never been downloaded or run for real.** Tests use a stand-in release page and a stand-in program. Unconfirmed: that the project's release file names and `SHA2-256SUMS` format are still as written here; that the macOS program starts when launched by a signed, hardened app (its first start unpacks itself and is slow); that the audio-only formats it saves from a real site (fragmented MP4 in particular) are read by the app's decoder; that current sites work without the JavaScript runtime newer yt-dlp versions ask for; how its real error messages map onto the app's five reasons.
- **No update has ever been installed.** No release exists. The updater plugin is tested against a local server; downloading from GitHub, replacing the installed app, the restart, and all of it on Windows and Linux are unproven. `docs/release-workflow.yml` has never run.
- **The ownership check has not been run by the app against a real headset.** Its reference values were read from one purchased copy on one Quest 3 (Horizon OS as of late 2026). Unconfirmed: that other Quest models and other system versions print the same fields (the parser reads them by name and falls back to `pm list packages -i`); that every store install records `com.oculus.ocms` (an install through the phone app or a family-shared copy may differ, and would be refused until its installer is added to `ownership.json`); that the signing-block read works on a real 110 MB APK through the headset's `tail`, `head` and `od`. The remote config's two addresses do not exist until the repositories are public.
- The app's decoder does not read Opus: a level hosting `audio.opus`, or a link that only offers Opus, cannot be used.
- The issue form, the submission and Pages workflows, `review.py` and `ratings.py` have never run against GitHub. The pre-filled form address follows GitHub's documented query parameters for issue forms and has not been opened.
- The window has been tested through its code and a stand-in document, not looked at: the new pages, the dialog, the virtualised grid and drag and drop in a real window are unseen.
- Not run against a real headset: every adb interaction is tested against the fake only. Unconfirmed on a device: the exact text of `adb devices -l` and `dumpsys package` on current Horizon OS, `sha256sum` and `stat -c` in the headset's shell, write access to the game's `obb` and `CustomLevels` folders over adb, how long hashing and copying the 1.5 GB game file take, that the game imports a ZIP into `mix/<ZIP name without .zip>`, and that deleting that folder removes the level cleanly.
- The real helper has been run from a terminal on the real game file (it reproduces the kit's reference builds), and the app has been run against the fake helper. The app has not yet driven the real helper through a whole patch.
- Windows and Linux builds have not been made or run; only macOS (Apple silicon) was built here. The per-system code is in `platform.rs`; the helper and adb are picked up by the same two scripts on each system.
- The macOS build is signed but not notarised (`RELEASING.md`).
- The audio code has been measured on generated songs and against the Python tool, not yet on a catalogue of real recordings.
- Levels already on the headset are checked for mod-kit obstacle and enemy sets only; prop materials are not scanned there.
