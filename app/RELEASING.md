# Releasing the Gunkata app

One download per system, with adb and the mod-kit patcher inside. The player installs nothing else; they need their own copy of the game and developer mode on the headset.

## What a release build contains

| Part | Built by | Ends up in |
|---|---|---|
| The app (Rust + the system web view), with audio decoding and Ogg Vorbis encoding compiled in | `npx tauri build` | the program itself |
| `gunkata-modkit`, the mod kit frozen with its Python | `helper/build.sh` (`build.ps1` on Windows) | `helper/gunkata-modkit/` in the app's resources |
| `adb` | `vendor/fetch-adb.sh`, copied from the Android SDK on the build machine | `platform-tools/` in the app's resources |
| `THIRD_PARTY.md` | hand-kept | the app's resources |

`helper/dist/` and `vendor/platform-tools/` are not in the repository; both scripts must have run before `tauri build`, or the bundle step fails because the folders are missing.

Before any release: set `DEFAULT_INDEX_SOURCE` in `core/src/settings.rs` if the public library exists, bump `version` in `src-tauri/tauri.conf.json` and the two `Cargo.toml` files, and run the tests (`README.md`).

## macOS

Needs: Rust 1.87+, Node 18+, Xcode command-line tools, the Android SDK platform-tools, and a Python 3.12 **built for old macOS versions** for the helper: python.org's installer or `uv python install 3.12`. Homebrew's Python only runs on the macOS version it was built on, and a helper frozen from it would not start on older systems. The numpy wheel sets the floor at macOS 14, which is what `bundle.macOS.minimumSystemVersion` says.

```sh
cd app
GUNKATA_HELPER_PYTHON=/path/to/python3.12 sh release-macos.sh
```

The script builds the helper and the app, then signs inside out with the "Developer ID Application" identity in the keychain (`APPLE_SIGNING_IDENTITY` overrides it): each of the Mach-O files (67 in this build) under `Contents/Resources` by name (the helper's Python, its libraries, and adb), then the app, all with the hardened runtime and a secure timestamp. No entitlements are needed (`src-tauri/entitlements.plist` is empty on purpose). It verifies with `codesign --verify --deep --strict`, runs the signed helper and adb once, and writes `target/release/bundle/Gunkata-<version>-macos-arm64.dmg`, signed.

Tauri's own signing is switched off (`--no-sign`) because it does not sign programs kept in resources.

The build is for Apple silicon. An Intel or universal build needs the `x86_64-apple-darwin` Rust target and a helper frozen with an x86_64 (or universal2) Python and wheels; that has not been set up.

### Notarisation (not done by the script; run these yourself)

A signed build that is not notarised is refused by Gatekeeper on other Macs ("rejected, Unnotarized Developer ID"). Notarising uploads the DMG to Apple.

Once, store credentials in the keychain. Create an app-specific password at account.apple.com (Sign-In and Security > App-Specific Passwords); the team ID is the ten characters in brackets in the identity name:

```sh
xcrun notarytool store-credentials "gunkata-notary" \
    --apple-id "YOUR_APPLE_ID_EMAIL" --team-id "YOUR_TEAM_ID" --password "APP_SPECIFIC_PASSWORD"
```

For each release, after `release-macos.sh` (run without `GUNKATA_TIMESTAMP=none`: notarisation rejects signatures without a timestamp):

```sh
cd app
DMG=target/release/bundle/Gunkata-0.1.0-macos-arm64.dmg

xcrun notarytool submit "$DMG" --keychain-profile "gunkata-notary" --wait
# If it says "Invalid", read why:
#   xcrun notarytool log <submission-id> --keychain-profile "gunkata-notary"

xcrun stapler staple "$DMG"
xcrun stapler validate "$DMG"
spctl --assess --type open --context context:primary-signature --verbose=2 "$DMG"     # accepted, source=Notarized Developer ID

# The app inside the DMG is covered by the same ticket. To staple the app itself as well
# (so it passes offline after being copied out), notarise a zip of it and staple the app:
#   ditto -c -k --keepParent target/release/bundle/macos/Gunkata.app Gunkata.zip
#   xcrun notarytool submit Gunkata.zip --keychain-profile "gunkata-notary" --wait
#   xcrun stapler staple target/release/bundle/macos/Gunkata.app      # then rebuild and re-sign the DMG, and notarise that
```

What notarisation is most likely to object to, and where to look: a Mach-O file without a signature or timestamp (the script signs every one it finds with `file`; the log names any it missed), or a file signed without the hardened runtime.

## Windows

Not built or run yet. On a Windows machine with Rust, Node, Python 3.12 and the Android SDK platform-tools:

```powershell
powershell -File app\helper\build.ps1
sh app/vendor/fetch-adb.sh            # in Git Bash; copies adb.exe, AdbWinApi.dll, AdbWinUsbApi.dll, NOTICE.txt
cd app; npx tauri build               # NSIS installer and MSI in target\release\bundle\
```

Signing needs an Authenticode code-signing certificate, which is separate from the Apple account:

- **Which certificate.** Since June 2023 new code-signing certificates keep their key on a hardware token or in a cloud HSM. The practical choices are Azure Trusted Signing (now "Artifact Signing"; a monthly fee, identity validation, works from CI), or an OV or EV certificate from a certificate authority on a USB token or a cloud signing service. EV used to give immediate SmartScreen reputation; Microsoft has since said both kinds build reputation with downloads, so an unknown publisher's first releases may still show the SmartScreen prompt.
- **What to sign.** Every `.exe` and `.dll` the installer carries: the app, `gunkata-modkit.exe` and the `.pyd`/`.dll` files beside it, then the installer itself. `adb.exe` and its DLLs are already signed by Google; leave them.
- **How.** Tauri signs the app and the installer when `bundle.windows.signCommand` is set (for example to a `trusted-signing-cli` or `signtool sign /fd SHA256 /tr <timestamp URL> /td SHA256 ...` command), or when `certificateThumbprint`, `digestAlgorithm` and `timestampUrl` are set for a certificate in the Windows store. It does not sign files in resources, so sign the helper folder with the same command before `tauri build`.
- Unsigned builds run, behind a SmartScreen warning ("More info" > "Run anyway"), and some antivirus products flag PyInstaller programs that are not signed.

The headset also needs Meta's Oculus ADB driver on some Windows installs; the Device page says so.

## Linux

Not built or run yet. `sh app/helper/build.sh`, `sh app/vendor/fetch-adb.sh`, `npx tauri build` on the oldest distribution you mean to support (the helper's Python and the app both link against that system's glibc). There is no signing step for an AppImage or a `.deb` beyond what a repository would add. Talking to the headset needs a udev rule for USB vendor 2833; the Device page explains it.

## Reproducibility

- The mod kit is deterministic: the same original game file and the same kit give the same patched bytes (see `modkit/README.md`). Its output depends on numpy's arithmetic, so helpers for different systems may produce files with different hashes; the app therefore recognises a local build from the JSON the helper writes, not from a fixed list.
- `helper/build.sh` pins numpy, UnityPy and PyInstaller in `helper/requirements.txt`. `gunkata-modkit version` prints the digest of the kit source it was frozen from.
