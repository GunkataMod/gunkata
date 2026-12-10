# Releasing the Gunkata app

One download per system, with adb and the mod-kit patcher inside. The player installs nothing else; they need their own copy of the game, bought from the Meta Quest Store, and developer mode on the headset.

## What a release build contains

| Part | Built by | Ends up in |
|---|---|---|
| The app (Rust + the system web view), with audio decoding and Ogg Vorbis encoding compiled in | `npx tauri build` | the program itself |
| `gunkata-modkit`, the mod kit frozen with its Python | `helper/build.sh` (`build.ps1` on Windows) | `helper/gunkata-modkit/` in the app's resources |
| `adb` | `vendor/fetch-adb.sh`, copied from the Android SDK on the build machine (`fetch-adb.ps1` on Windows, which downloads Google's own archive) | `platform-tools/` in the app's resources |
| `THIRD_PARTY.md` | hand-kept | the app's resources |

`helper/dist/` and `vendor/platform-tools/` are not in the repository; both scripts must have run before `tauri build`, or the bundle step fails because the folders are missing.

A release is made with `release.sh` ("Making a release" below), which bumps the version, runs the tests, builds, signs the update file and writes the update manifest. It publishes nothing. The Windows installer is built afterwards by a GitHub Actions workflow and signed for the updater on the release Mac ("Windows" below).

## The updater key

Installed copies update themselves (Tauri's updater plugin). They accept a download only if it was signed with the private half of the public key in `src-tauri/tauri.conf.json` (`plugins.updater.pubkey`). That key pair was made with `npx tauri signer generate` and lives **outside the repository**:

| File | What it is |
|---|---|
| `~/.gunkata/updater/gunkata-updater.key` | The private key, encrypted with a password. Mode 600. |
| `~/.gunkata/updater/gunkata-updater.key.password` | Its password (random, 48 characters). Mode 600. |
| `~/.gunkata/updater/gunkata-updater.key.pub` | The public key: the same text as in `tauri.conf.json`. Not secret. |

**The private key never leaves the release Mac.** It is not a GitHub secret, it is not given to GitHub Actions or any other build service, and no script here copies it, prints it or sends it anywhere: `release.sh` and `release-windows-sign.sh` pass the key's *path* to the Tauri command-line tool, on this computer. That is why the Windows build has two halves: a runner that holds no secret builds the installer, and this Mac signs it. Anything that would need the key somewhere else is the wrong design; change the design, not this rule.

**Back up the first two files now**, somewhere that survives this computer: a password manager entry holding both, or an encrypted disk kept elsewhere. Keep the key and the password apart from the repository and out of any chat, issue or commit.

- **If the key is lost**, no update can be signed that existing installs will accept. There is no recovery: you would make a new key, put its public half in `tauri.conf.json`, and every user would have to download and install the app by hand once. Updates work again from that version on.
- **If the key leaks**, whoever has it and can also change what the release page serves can ship code to every install. Make a new key, release with it (again a manual reinstall for everyone), and say so.
- The key is not the Apple signing identity and not a GitHub credential. It signs update files and nothing else.

## How updates work

- **The manifest.** The app reads `latest.json` from the newest published release of the main repository: `https://github.com/GunkataMod/gunkata/releases/latest/download/latest.json` (built in since 0.4.0; 0.3.1 and earlier have `mikecerisano/gunkata` built in and follow `repository_url` in the remote config). The remote config (below) can name another address. The manifest lists the version, the release notes, and for each platform (`darwin-aarch64`, `darwin-x86_64`, `windows-x86_64`, `linux-x86_64`) a download address and its signature.
- **When.** At start and every 24 hours while the app runs, unless "Look for a new version" is switched off in Settings; "Check now" looks at once. A development build never looks.
- **What the user sees.** A small banner, not a dialog: "Gunkata X.Y is available", with "Install and restart", "Later" and "What's new" (the notes from the manifest). Nothing is downloaded until they choose to install.
- **Installing.** The download runs in the background. The plugin verifies the signature against the public key, and (`requireSignedVersion`) that the signature was made for the version the manifest announces, so an old signed release cannot be served as a new one. The install then waits until no level is being sent and no game file is being patched or restored (`gunkata_core::jobs::Gate`); while it installs, no such job can start. Then the app restarts.
- **Failures are quiet.** A look or an install that fails is written to `gunkata.log` in the data folder and shown on the Settings page ("The last look did not work: ..."). Nothing else changes.
- **The update file per platform.** macOS: `Gunkata-<version>-macos-<arch>.app.tar.gz`, the signed app bundle, which replaces the installed one. Windows: the installer itself, `Gunkata-<version>-windows-x64-setup.exe` (NSIS). The updater downloads it, verifies the signature, starts it with `/P /R /UPDATE` (passive: a progress bar and no questions; then it starts the app again) and leaves. Linux: the AppImage.

What is tested: against a local update server, with a throwaway key, the real plugin offers a newer version, does not offer the same or an older one, rejects a changed file, a file signed with another key, a missing signature and an old release under a new version number; the install waits for a running job; and `release.sh` takes the file it built through the same verification with the real public key.

**Proven on macOS (Apple silicon), 0.1.0 to 0.1.1.** A notarised 0.1.0 in `/Applications` found 0.1.1 at start from the real release (`update: version 0.1.1 is available` in `gunkata.log`, `"available": "0.1.1"` in `update-status.json`), showed the banner, and on "Install and restart" downloaded the file from GitHub, replaced the app and started again as 0.1.1, about six seconds after the click. The installed bundle was then file-for-file the published one: `spctl` still said Notarized Developer ID, the stapled ticket validated, `codesign --verify --deep --strict` passed, and the new copy logged `update: up to date`. The data folder (settings, the welcome flag, the song helper in `tools/`, the mod-kit files) was untouched; only `update-status.json` and the kept remote config changed.

**Again, 0.1.2 to 0.2.0.** The installed 0.1.2 logged `update: version 0.2.0 is available` one second after it started and showed "Gunkata 0.2 is available". "Install and restart", pressed through accessibility scripting, logged `update: installing version 0.2.0`; four seconds after the click the app was running again as 0.2.0, file for file the published bundle (`diff -rq` against the stapled build), Notarized Developer ID, and logged `update: up to date`. In the data folder only `gunkata.log`, `update-status.json`, the kept remote config and the library cache changed. Before the click, 0.1.2 listed the three levels of the index that had just been rebuilt with the 0.2.0 tools (still format 3); 0.2.0 listed the same three, and recognised the headset's game file, its three levels and the kit's two packs.

**Again, 0.2.0 to 0.2.1.** The installed 0.2.0 logged `update: version 0.2.1 is available` one second after it started. "Install and restart", pressed through accessibility scripting, logged `update: installing version 0.2.1`; four seconds after the click the app was running again as 0.2.1, file for file the published bundle, Notarized Developer ID, the stapled ticket valid, and logged `update: up to date`. In the data folder only `gunkata.log` and `update-status.json` changed. 0.2.1 was built in a separate `git worktree` of the released commit; its helper is frozen from kit source `581ce700…` and, run on the original game file, builds the default game file `57a87be0…` as before.

To repeat that check after a release: install the previous version's DMG from its release page, open it, read the two files above, press the button, then run `defaults read /Applications/Gunkata.app/Contents/Info.plist CFBundleShortVersionString` and the `spctl` and `codesign` lines from the notarisation section against `/Applications/Gunkata.app`. There is no way to start the install without the window: the button can be pressed by hand or through macOS accessibility scripting (the banner's buttons are ordinary `AXButton` elements of the process `gunkata-app`).

**What is not tested.** An install that has to wait for a running transfer or patch on a real headset, an update across more than one version, an update installed by a real Windows install ("Windows" below says what has and has not been checked there), and everything on Linux and Intel Macs.

## Checking a release against a real headset

`core/examples/real_device.rs` runs the jobs the window runs, with the same core functions, against the headset that is plugged in. Do this with the signed build **before** notarising and publishing: a defect found here costs a rebuild, not a second release (0.2.0 was done in this order; two defects were fixed before anything was uploaded).

```sh
cd app && cargo build --release -p gunkata-core --example real_device
export GUNKATA_REAL_DEVICE=1
export GUNKATA_APP_DATA="$HOME/Library/Application Support/Gunkata"      # or a scratch folder
export GUNKATA_RESOURCES="$PWD/target/release/bundle/macos/Gunkata.app/Contents/Resources"
target/release/examples/real_device status
target/release/examples/real_device patch
target/release/examples/real_device install <slug> <audio> --library <folder with the packed level> [--allow-rebuild] [--replace]
target/release/examples/real_device remove <name> <mix|zip>
target/release/examples/real_device packs-sync
```

- Close the game first (`adb shell am force-stop com.cloudheadgames.pistolwhip`) and check it stays closed. With more than one Android device attached, the driver picks the Quest that has the game, as the window does.
- `--library` names the level library for that run only; the settings file is not written. With the real data folder, a level sent for a test leaves its song choice in `songs.json`, its ZIP in `builds/` and its pack in `packs/`: take them out afterwards (`remove-pack <sha256>` for the pack).
- Read the sha256 of the game file back after every job (`adb shell sha256sum /sdcard/Android/obb/com.cloudheadgames.pistolwhip/main.2105.com.cloudheadgames.pistolwhip.obb`), and end on the default build: `known_builds.json` lists it, so every copy of the app recognises it.
- Timings on the owner's Mac and Quest 3: the default build from an unknown file 88 s; a send that adds a pack 73 to 92 s; the same send again 3 to 7 s; taking a pack out 75 to 120 s. The 1.5 GB copy is about 35 s of each.
- The default build can be checked without a headset: `helper/dist/gunkata-modkit/gunkata-modkit build ORIGINAL OUT --work DIR` gives sha256 `547e0637…` (kit 0.9.1, the gun case; 0.9.0 gave `d6332506…`; `57a87be0…` was the pistol-swap default of kits up to 0.8.0) in about 25 seconds, from the original 1.6.0.2 file.

## Before a release that touches setup

Unit tests run on fakes: a made-up Steam library, a fake adb, a stand-in helper. Two failures of one-click setup on Windows passed every one of them and were found only by running the real installer against the real Steam game in a Windows virtual machine: the kit compared regenerated meshes byte for byte across platforms, and it replaced game files its own process still held open ([../modkit/README.md](../modkit/README.md), "The same input gives the same output" and "A game folder"). So before any release that changes setup, restore, the kit or the helper, run this end to end with the built installer, on each target the release changes (Steam on Windows; a headset for Quest, "Checking a release against a real headset" above):

1. Install the new version **over the previous one**, as a player's update would.
2. **Set up** on the original game files.
3. **Install a level that brings its own pack**, so setup runs again with a third pack.
4. **Put the original files back by hand** (on Steam, copy the originals over the patched ones: the state Steam's "Verify integrity of game files" leaves) and check that the app says "Steam restored your game files" and sets up again.
5. **Restore** from the app.
6. **Update from the previous kit**: set up with the previous version, install the new one, accept the update.
7. **Finish with the originals verified**: every file the kit replaces hashes to the original.

Also check the states with no way back: a build copied in by hand has no backup record, so the only answer is Steam's own "Verify integrity of game files". The app must offer that, not buttons that cannot work. Write down what was run and on what in "What was checked for Windows" below.

## Keep release material somewhere durable

Everything a release needs (the staged installers and update files, `latest.json` and its pieces, notes, logs, the hashes you will compare against) lives in the checkout or another folder that survives a reboot, never only in a temporary or scratch folder. A reboot emptied such a folder half way through one release; it was finished only because a copy had been kept elsewhere. The scripts write into `app/target/release/dist/` for this reason: keep it until the release is published and checked.

## The remote config

At start the app also reads a small document, so that addresses can change without a release: `app/remote-config.json` on the default branch, fetched from `https://raw.githubusercontent.com/GunkataMod/gunkata/main/app/remote-config.json`; if that does not answer, `https://gunkatamod.github.io/gunkata-levels/app-config.json`: the same document, kept as `levels/app-config.json` in the `gunkata-levels` repository (published with the library; `share_level.py validate --all` accepts that one extra file). Keep the two copies equal. These are the addresses built in since 0.4.0; 0.3.1 and earlier read the same file from `mikecerisano/gunkata` main and `mikecerisano.github.io/gunkata-levels/app-config.json`, so keep both of those serving the current document too (they move old installs to the current addresses). Then the copy kept from the last fetch; then the values compiled in (`core/src/config.rs`). Fields: `index_url` (the level library), `repository_url`, `tip_url` (empty: no tip button), `api_base` and `features` (the optional backend, `server/API.md`; nothing in the app uses them yet), `min_app_version` (older apps show a line asking to update: the text is compiled into each app, "This version of Gunkata is too old for the library’s online features. Install the update to get them back.", above the update offer; nothing else is switched off), `motd` (a line of plain text), `update_url` (another manifest address), and optionally `notes`: `{"id": "2026-12-levels-2", "title": "…", "body": "…", "levels": ["slug", …]}`, news about the library shown once in the app's banner until the person closes it (a new `id` shows again; `body` may have line breaks, at most 2000 characters; `levels` are the slugs "Show these levels" opens the Library on). Leave it out when there is no news: apps before 0.4.2 ignore it, and the shipped file carries none. Optionally `featured`: `{"label": "Reworked", "levels": ["slug", …]}`, library levels the app lists first under its default order ("Newest"), in the order given, each card carrying the label (at most 24 characters; empty: listed first without a label). Apps before 0.4.3 ignore it and keep their own order. An address is used only if it is plain https; anything else falls back to the compiled value. To move a server, edit that file on the default branch: no release is needed. Both addresses of the document itself are compiled in, so keep at least one of them alive.

The compiled-in library address is `https://gunkatamod.github.io/gunkata-levels/index.json` (`https://mikecerisano.github.io/gunkata-levels/index.json` in 0.3.1 and earlier). Until the `gunkata-levels` repository is public and its Pages site is on, the Library page says the public library could not be reached and works with a folder chosen in Settings.

## Making a release

```sh
sh app/release.sh --bump 0.2.0 --notes notes.txt      # on the release Mac
```

1. **Version.** `--bump` writes the version into `src-tauri/tauri.conf.json`, `package.json`, `package-lock.json` and both `Cargo.toml` files (and so `Cargo.lock`). Without it the script only checks that the four agree. Commit the bump and tag it `v<version>` yourself. To bump without building, add `--merge-only`: it sets the version, then stops because no manifest piece of that version exists yet, which is harmless.
2. **Tests.** The Rust and UI suites (`--skip-tests` leaves them out).
3. **Build for this system.** macOS: `release-macos.sh` (below), so `APPLE_SIGNING_IDENTITY`, `GUNKATA_TIMESTAMP` and `GUNKATA_HELPER_PYTHON` apply. Linux: the helper, adb, then `tauri build`. Each platform is built on that platform; nothing is cross-compiled. Windows is not built by this script: see "Windows" below.
4. **The update file.** The script packs it (on macOS a `.tar.gz` of the signed `Gunkata.app`) into `target/release/dist/` and signs it with the updater key: `tauri signer sign --app-version <version>`, with the key named by its path under `~/.gunkata/updater/`. It refuses to go on if the public key in `tauri.conf.json` is not the one beside the private key.
5. **Proof.** It serves that file from a local server and takes it through the app's own check, download and signature verification with the app's public key (`cargo test -p gunkata-app a_release_artifact -- --ignored`). A file an install would refuse stops the script here.
6. **The manifest.** It writes this platform's piece, `latest-<platform>.json`, and joins every piece of the same version in `target/release/dist/` into `latest.json`. A platform missing from `latest.json` simply gets no update. Windows joins the published manifest later (`release-windows-sign.sh`, below), which leaves the other entries as they are and also writes its piece into `target/release/dist/`, so `sh app/release.sh --merge-only` gives the same manifest again.
7. **Publishing is yours.** The script creates no release and uploads nothing. It prints the command, of this shape:

```sh
gh release create v0.2.0 --repo mikecerisano/gunkata --title "Gunkata 0.2.0" --notes-file app/target/release/dist/notes.txt \
    app/target/release/dist/latest.json app/target/release/dist/Gunkata-0.2.0-macos-aarch64.app.tar.gz app/target/release/dist/Gunkata-0.2.0-macos-aarch64.dmg
```

Add `--target <commit>` so the tag lands on the pushed commit that holds the version bump; push that commit first. The file names in `latest.json` and on the release must match, and the release must be published as the latest one (not a draft, not a pre-release) for `releases/latest/download/latest.json` to resolve to it. The repository must be public: the app sends no credentials.

**macOS and notarisation.** Notarise before publishing (below). Stapling changes the app bundle, and the update file must hold the stapled app, so after `xcrun stapler staple .../Gunkata.app` run `sh app/release.sh --package-only`: it packs, signs and verifies again without building.

A release build never contains the developer override of the ownership check: that is the `dev-override` cargo feature, which neither `release-macos.sh` nor `release.sh` enables.

## macOS

Needs: Rust 1.87+, Node 18+, Xcode command-line tools, the Android SDK platform-tools, and a Python 3.12 **built for old macOS versions** for the helper: python.org's installer or `uv python install 3.12`. Homebrew's Python only runs on the macOS version it was built on, and a helper frozen from it would not start on older systems. The numpy wheel sets the floor at macOS 14, which is what `bundle.macOS.minimumSystemVersion` says.

**Which Python the helper is built with.** `helper/build.sh` takes, in this order: its argument; `GUNKATA_HELPER_PYTHON`; uv's own folder, `~/.local/share/uv/python/cpython-3.12-*/bin/python3.12`; python.org's, `/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12`; `python3.12` on the PATH, which on macOS it refuses if it is Homebrew's. It prints the one it chose ("Helper Python: ...") and makes `helper/build/venv` again if that venv came from a different Python. On the owner's Mac it is CPython 3.12.16 in uv's folder, installed with `uv python install 3.12.16`; 0.1.1 was built from it with nothing set. (0.1.0 was built with the same Python version kept in a temporary folder, which is why this is now written down.) uv itself is only needed to install that Python, not to build.

```sh
cd app
sh release-macos.sh                                            # the Python found as above
GUNKATA_HELPER_PYTHON=/path/to/python3.12 sh release-macos.sh  # or a named one
```

The script builds the helper and the app, then signs inside out with the "Developer ID Application" identity in the keychain (`APPLE_SIGNING_IDENTITY` overrides it): each of the Mach-O files (68 in the 0.1.0 build) under `Contents/Resources` by name (the helper's Python, its libraries, and adb), then the app, all with the hardened runtime and a secure timestamp. No entitlements are needed (`src-tauri/entitlements.plist` is empty on purpose). It verifies with `codesign --verify --deep --strict`, runs the signed helper and adb once, and writes `target/release/bundle/Gunkata-<version>-macos-arm64.dmg`, signed.

Tauri's own signing is switched off (`--no-sign`) because it does not sign programs kept in resources.

The script also keeps this machine's folders out of the program. rustc writes the paths of source files into panic messages, which put the builder's home folder and the checkout's path into the binary; the script passes `--remap-path-prefix` (through `CARGO_ENCODED_RUSTFLAGS`, since the paths may hold spaces) so they read `/build/cargo/...` and `/build/gunkata/...`, and it stops if the home folder still appears in the program. The helper's libraries carry only the paths of the machines their wheels were built on (`/Users/runner/...`). The Windows workflow and the Linux recipe in `release.sh` do not remap: a Windows build carries the runner's folder names (`D:\a\gunkata\...`, `C:\Users\runneradmin\.cargo\...`), which say nothing about anyone.

The build is for Apple silicon. An Intel or universal build needs the `x86_64-apple-darwin` Rust target and a helper frozen with an x86_64 (or universal2) Python and wheels; that has not been set up.

### Notarisation (not done by the script; run these yourself)

A signed build that is not notarised is refused by Gatekeeper on other Macs ("rejected, Unnotarized Developer ID"). Notarising uploads the app and the DMG to Apple.

Once, store credentials in the keychain. Create an app-specific password at account.apple.com (Sign-In and Security > App-Specific Passwords); the team ID is the ten characters in brackets in the identity name:

```sh
xcrun notarytool store-credentials "gunkata-notary" \
    --apple-id "YOUR_APPLE_ID_EMAIL" --team-id "YOUR_TEAM_ID" --password "APP_SPECIFIC_PASSWORD"
```

A profile is tied to the Apple account and team, not to an app, so one made for another app of the same team works. On the owner's Mac that profile is called `bitmatch-notary`, and 0.1.0 was notarised with it; `xcrun notarytool history --keychain-profile <name>` shows whether a profile works.

The sequence below is the one 0.1.0 and 0.1.1 were made with, in this order, from the repository root. The app is notarised and stapled first, so that it passes Gatekeeper offline once copied out of the DMG; the DMG is then made again from the stapled app, and the update file last, so that all three hold the same stapled bundle. Both submissions came back "Accepted" with no change to the signing.

```sh
PROFILE=bitmatch-notary                      # or the name you stored
VERSION=0.1.0
APP=app/target/release/bundle/macos/Gunkata.app
DMG=app/target/release/bundle/Gunkata-$VERSION-macos-arm64.dmg
IDENTITY="Developer ID Application: NAME (TEAMID)"     # the one release-macos.sh printed

# 1. Tests, then build and sign (with timestamps: do not set GUNKATA_TIMESTAMP=none).
python3 -m unittest discover -s tests
(cd app && cargo test -p gunkata-core -p gunkata-app && node --test ui/)
(cd app && GUNKATA_REBUILD_HELPER=1 sh release-macos.sh)        # GUNKATA_HELPER_PYTHON=... to name the Python

# 2. Notarise the app and staple it.
ditto -c -k --keepParent "$APP" /tmp/Gunkata.zip
xcrun notarytool submit /tmp/Gunkata.zip --keychain-profile "$PROFILE" --wait      # status: Accepted
# If it says "Invalid", read why:  xcrun notarytool log <submission-id> --keychain-profile "$PROFILE"
xcrun stapler staple "$APP"

# 3. Make the DMG again from the stapled app, sign it, notarise it, staple it.
rm -f "$DMG"; STAGE="$(mktemp -d)"
ditto "$APP" "$STAGE/Gunkata.app"; ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname "Gunkata" -srcfolder "$STAGE" -ov -format UDZO "$DMG"; rm -rf "$STAGE"
codesign --force --timestamp --sign "$IDENTITY" "$DMG"
xcrun notarytool submit "$DMG" --keychain-profile "$PROFILE" --wait                # status: Accepted
xcrun stapler staple "$DMG"

# 4. Check. Both spctl lines must say: accepted, source=Notarized Developer ID.
xcrun stapler validate "$APP" && xcrun stapler validate "$DMG"
spctl --assess --type execute -vv "$APP"
spctl --assess --type open --context context:primary-signature -vv "$DMG"
codesign --verify --deep --strict "$APP"

# 5. The update file and the manifest, from the stapled app. Copies the stapled DMG into dist/ too.
sh app/release.sh --package-only --notes notes.txt
```

**From a fresh checkout** (0.1.2 was made in a separate `git worktree`, because the main tree held unfinished work): there is no `helper/dist/`, `vendor/platform-tools/` or `node_modules/` yet, and `cargo test` fails at the app's build script until the first two exist. Before step 1 run `sh app/helper/build.sh`, `sh app/vendor/fetch-adb.sh` and `(cd app && npm install)`. The Python tests need the sequence cache, which is git-ignored: `GUNKATA_SEQUENCES=/path/to/local-data/sequences.json python3 -m unittest discover -s tests`. Everything else is as above; the helper's `source_sha256` (printed by `gunkata-modkit version`) says which kit source was frozen.

**The order that worked for 0.2.0.** Step 1 (tests, build, sign); then the headset run with the signed bundle ("Checking a release against a real headset" above); then steps 2 to 5; then the scan of the update file and of the commit; then push the commit, the website and the release; then the level index (below); then the update from the installed previous version.

**The commit and the level index.** The public commit is built on the local branch `publish` with `git commit-tree` and the GitHub no-reply identity, never with plain `git commit`: the address in this computer's git configuration is a personal one. Before pushing, `git grep -lI` the commit for the home folder, the personal address and key markers, and list its files for game data and audio. In the `gunkata-levels` repository, set `GUNKATA_REF` in both workflows to the released commit, commit and push, then run `tools/publish_site.sh`. That script makes two commits of its own (the rebuilt `levels/` on main, and the site on `gh-pages`); since 0.2.0 it takes the no-reply identity from `gh` itself and stops if it cannot. Check `git log -1 --format=%ae` on both branches after it has run.

After step 5, unpack the update file somewhere and look through it before uploading: no path under your home folder and no key should be in it. Two things that search does find and that are expected: the name of the Developer ID certificate in every signed file, and the e-mail addresses of library authors in the Python standard library's credits. Each notarisation took under two minutes for 0.1.1.

What notarisation is most likely to object to, and where to look: a Mach-O file without a signature or timestamp (the script signs every one it finds with `file`; the log names any it missed), or a file signed without the hardened runtime.

## Windows

**Experimental.** The Windows build is made and tested on a GitHub runner and has never been used by a person with a headset. It is one file, `Gunkata-<version>-windows-x64-setup.exe`: an NSIS installer for 64-bit Windows 10 and 11 that installs for the current user, without administrator rights, into `%LOCALAPPDATA%\Gunkata`, and is also what the updater downloads.

It is made in two halves, because the updater key never leaves the release Mac:

| Half | Where | Holds the key | Does |
|---|---|---|---|
| `.github/workflows/windows-build.yml` | a GitHub `windows-latest` runner | no (it has no secrets at all) | builds, tests, installs the result on the runner, attaches the installer to the release |
| `app/release-windows-sign.sh` | the release Mac | yes, by path | downloads the installer, signs it for the updater, verifies it, adds `windows-x86_64` to the release's `latest.json` |

### The procedure

After the macOS release is published (the tag exists and the release has its `latest.json`):

```sh
gh workflow run windows-build.yml --repo mikecerisano/gunkata -f tag=v0.2.1
gh run watch --repo mikecerisano/gunkata        # about 16 minutes
sh app/release-windows-sign.sh v0.2.1          # on the release Mac; --dry-run uploads nothing
```

Between the two, the release already offers the installer for download, and Windows installs are not offered the update (their platform is not in `latest.json` yet, which the app logs as a failed look and shows nowhere else). macOS installs are not affected at any point: the script changes nothing in the manifest but the Windows entry, and stops if anything else would change.

**What the workflow does** (started by hand only; `tag` empty means the latest release):

1. Checks out the tag with line endings untouched (`core.autocrlf false`: the mod kit knows its own asset packs by their sha256), and refuses a release tag that is not the version in the source.
2. `vendor/fetch-adb.ps1`: downloads Google's "SDK Platform-Tools" for Windows from `dl.google.com`, requires `adb.exe` to carry a valid signature of Google's, keeps `adb.exe`, `AdbWinApi.dll`, `AdbWinUsbApi.dll`, `NOTICE.txt` and `source.properties`, and starts adb from that folder alone.
3. `helper/build.ps1`: freezes `gunkata-modkit.exe` and `gunkata-share.exe` with Python 3.12 and the pinned numpy, UnityPy and PyInstaller, then makes the checks `build.sh` makes (the helper answers, carries and reads the kit's two packs, names the default build; the share helper starts and has its drawing files).
4. Runs the Rust tests of `gunkata-core` and `gunkata-app` and the UI tests, on Windows, and stops if one fails. `GUNKATA_REQUIRE_TEST_TOOLS` and `GUNKATA_REQUIRE_FROZEN_HELPER` are set, so a test that would pass with "SKIPPED" for want of Python, numpy, ffmpeg or the frozen helper fails instead.
5. `npx tauri build --bundles nsis`, then checks the program does not contain the ownership override and that yt-dlp is nowhere in the build.
6. Installs the installer silently on the runner, checks the installed files, runs the installed helper and adb, starts the app and waits for its log to say it looked for an update, then runs the installer over the installed copy the way the updater does (`/P /UPDATE`).
7. If the tag is a release's, uploads the installer to it with `gh release upload --clobber` and the job's own token (`permissions: contents: write`). A branch or commit as `tag` is built and tested and nothing is uploaded: that is how the workflow itself is tried out.

It uses only GitHub's own actions (`checkout`, `setup-node`, `setup-python`, `cache`), keeps nothing in Actions artifact storage, and goes on if the crate cache cannot be read or written.

**What the script does:** the six steps at the top of `app/release-windows-sign.sh`. Before it signs, it requires the installer to be a Windows program, an NSIS installer and of the release's version, to be the file GitHub lists for the release, and to have the sha256 that a successful run of the workflow printed in its log. After it signs, the file and signature go through the app's own check, download and verification with the public key in `tauri.conf.json` (`a_release_artifact_is_accepted_by_the_app_as_built`, which also refuses the same file with one byte changed or announced as another version). Signature verification is the same code on every system, so this proves on the Mac what a Windows install will check.

What the signature covers: the installer is exactly the one the workflow built from the tagged source. It does not make the runner trustworthy; whoever can change the workflow on the default branch decides what gets built, as whoever can push a tag decides what the Mac builds.

**Done once, for 0.2.1.** Run 46330523340 of the workflow built `Gunkata-0.2.1-windows-x64-setup.exe` (27,398,139 bytes, sha256 `6f24d57f…`) from the tagged commit in about 16 minutes, with every test passing, and attached it. The script then signed it on the release Mac; the published `latest.json` has `darwin-aarch64` and `windows-x86_64`, the macOS entry, version, notes and date are byte for byte what they were, both addresses answer, and the installer downloaded again from the release verifies against the app's public key with the signature taken from the published manifest. An installed macOS 0.2.1 still logs `update: up to date`.

### Not signed with a Windows certificate

The installer and the programs in it are not Authenticode-signed (adb is: Google signs it). On the first start of the downloaded installer Windows shows "Windows protected your PC" (Microsoft Defender SmartScreen): choose **More info**, then **Run anyway**. The publisher is shown as unknown. Some antivirus products flag unsigned programs made with PyInstaller, which is what the two helpers are. The updater does not go through the browser, so an update does not show the SmartScreen page.

What signing would take, for whoever takes it on: an Authenticode code-signing certificate, which is separate from the Apple account. Since June 2023 the key of a new certificate lives on a hardware token or in a cloud HSM, so the choices are Azure Trusted Signing ("Artifact Signing": a monthly fee, identity validation, usable from a runner) or an OV or EV certificate from a certificate authority on a USB token or a cloud signing service. Every `.exe`, `.dll` and `.pyd` the installer carries would be signed except Google's, then the installer; Tauri signs the app and the installer when `bundle.windows.signCommand` is set, and does not sign files in resources, so the helper folder is signed before `tauri build`. Reputation with SmartScreen then builds with downloads; a new publisher's first releases can still show the page. A certificate on a runner would be a secret on a runner: that is a separate decision from the updater key, which stays where it is.

### What was checked for Windows, and how

"Runner" means the workflow did it on `windows-latest` (Windows Server 2025, 10.0.26100); "read" means the code was read and nothing ran it on Windows.

| What | How it was checked |
|---|---|
| The Rust tests: 80 of the backend against the fake adb and the fake helper, 14 of the audio code, 5 of the updater, and the 63 UI tests | Runner. All pass, none skipped for want of a tool. Ignored as everywhere: the three tests that need a real game file or level, and the release-artifact check, which the signing script runs. `the_frozen_helper_builds_the_proven_game_file` needs the original game file and returns at once without it. The repository's Python tests (`tests/`) are not run on Windows. |
| The frozen helpers | Runner. `gunkata-modkit.exe version` gives the same `source_sha256` as the macOS helper of the same commit; it reads and validates the kit's two packs and a third from the repository; `gunkata-share.exe` starts. They run in Python's UTF-8 mode (`X utf8` in the spec, Windows only), so their output and the files they open do not depend on the system's code page. Building a real game file with the Windows helper has not been done: numpy's arithmetic may give other bytes there than on macOS, which the app allows for (it recognises a build from the JSON the helper writes). |
| The installer | Runner. Silent install into `%LOCALAPPDATA%\Gunkata`; `gunkata-app.exe`, `helper\gunkata-modkit\`, `platform-tools\` and `THIRD_PARTY.md` are there; the installed helper and adb start; installing over the copy with `/P /UPDATE` works. |
| The app starts | Runner. Started from the installed copy, it stayed up, made `%APPDATA%\Gunkata`, read the remote config and logged its look for an update. Nobody looked at the window. |
| Data folder under `%APPDATA%`; resources beside the program; `.exe` names for adb, the helpers and yt-dlp | Runner for the data folder and the bundled files (above); the names by the tests, which run stand-ins called `adb.exe`, `gunkata-modkit.exe`, `gunkata-share.exe` and `yt-dlp.exe`. |
| Finding an installed adb (`ANDROID_HOME`, PATH, the SDK, SideQuest, scoop, chocolatey and winget folders, `C:\platform-tools`), then the bundled copy | Read. The order (chosen file, installed, bundled) is tested on the runner. |
| Child processes without a console window (`CREATE_NO_WINDOW`) | Read: every program is started through `platform::command`. The runner cannot show whether a window flashes. |
| Arguments of `adb shell`: one argument holding the whole line, paths in single quotes | Runner, against the fake adb, whose shell lines go to a real `sh`: a quoting mistake fails there. Real `adb.exe` splitting its command line the same way is read, not run. |
| Paths with spaces and drive letters | Runner in part: the tests run in the runner's temporary folder (`C:\Users\RUNNER~1\...`). A user name with a space or a letter outside ASCII has not been tried. |
| Stopping a job (cancel, time limit) | Read. On Windows the child and everything it started are ended with `taskkill /T /F` (`platform::kill_tree`): `yt-dlp.exe` is two processes, and ending only the first left the second downloading. The tests that cancel pass on the runner. |
| The Downloads folder | Read. Windows is asked for it (`SHGetKnownFolderPath`, `FOLDERID_Downloads`), since it can be moved; `%USERPROFILE%\Downloads` is the fallback. `USERPROFILE` is read before `HOME`, which on Windows belongs to other programs. |
| "Show the file" | Read. `explorer.exe /select,"<path>"`, with the quotes around the path only and backslashes, which is what Explorer needs for a path with a space. |
| Opening an address in the browser | Read. `rundll32 url.dll,FileProtocolHandler <address>`. Very long addresses (the filled-in submission form) may be cut by Windows; not tried. |
| The 1.5 GB copy of the game file | Read. `adb pull` into the data folder with a one-hour limit, sizes as 64-bit numbers, the backup then marked read-only and never renamed over or deleted. Not run: it needs a headset. |

### What is not known until a person tries it

- Whether a real Windows computer sees the headset through the bundled adb (some installs need Meta's "Oculus ADB Drivers"; the Device page says so), and every step that follows: the 1.5 GB copy of the game file, the patch with the frozen helper on the real file, sending a level.
- Whether an installed copy updates itself: the banner, "Install and restart", the installer taking over and the app starting again. The parts are proven separately (the signature, the passive install over an installed copy, the app starting), not the whole.
- SmartScreen and antivirus behaviour on real computers, the look of the window in WebView2, Windows 10, and a computer without the WebView2 runtime (the installer downloads Microsoft's bootstrapper for it).
- The song helper: `yt-dlp.exe` downloaded, started and stopped by the app.

Reports are wanted as issues on the repository.

## Linux

Not built or run yet. `sh app/helper/build.sh`, `sh app/vendor/fetch-adb.sh`, `npx tauri build` on the oldest distribution you mean to support (the helper's Python and the app both link against that system's glibc). There is no signing step for an AppImage or a `.deb` beyond what a repository would add. Talking to the headset needs a udev rule for USB vendor 2833; the Device page explains it.

## Reproducibility

- The mod kit is deterministic: the same original game file and the same kit give the same patched bytes (see `modkit/README.md`). Its output depends on numpy's arithmetic, so helpers for different systems may produce files with different hashes; the app therefore recognises a local build from the JSON the helper writes, not from a fixed list.
- `helper/build.sh` pins numpy, UnityPy and PyInstaller in `helper/requirements.txt`. `gunkata-modkit version` prints the digest of the kit source it was frozen from.
