#!/bin/sh
# Build Gunkata.app for macOS and sign it, inside out, with a Developer ID identity.
#   sh app/release-macos.sh
# Environment:
#   APPLE_SIGNING_IDENTITY  the identity to sign with. Default: the one "Developer ID Application"
#                           identity in the keychain. "-" signs ad hoc (runs on this Mac only).
#   GUNKATA_TIMESTAMP=none  sign without Apple's timestamp server (for a local check; a build
#                           that will be notarised needs timestamps, which is the default).
#   GUNKATA_HELPER_PYTHON   the Python 3.12 to freeze the helper with (see helper/build.sh).
# It does not notarise. RELEASING.md has those commands.
set -eu
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"
IDENTITY="${APPLE_SIGNING_IDENTITY:-}"
if [ -z "$IDENTITY" ]; then
  IDENTITY="$(security find-identity -v -p codesigning | sed -n 's/.*"\(Developer ID Application: [^"]*\)".*/\1/p' | head -1)"
fi
[ -n "$IDENTITY" ] || { echo "No \"Developer ID Application\" identity in the keychain. Set APPLE_SIGNING_IDENTITY." >&2; exit 1; }
STAMP="--timestamp"
[ "${GUNKATA_TIMESTAMP:-}" = "none" ] && STAMP="--timestamp=none"
[ "$IDENTITY" = "-" ] && STAMP="--timestamp=none"

[ -x helper/dist/gunkata-modkit/gunkata-modkit ] && [ -z "${GUNKATA_REBUILD_HELPER:-}" ] || sh helper/build.sh
[ -f vendor/platform-tools/adb ] || sh vendor/fetch-adb.sh
[ -d node_modules ] || npm install
# Keep this machine's folders out of the program: rustc writes source paths into panic messages. The most
# specific prefix goes last (the last match wins). The separator is 0x1f because the paths may hold spaces.
US="$(printf '\037')"
REMAP="--remap-path-prefix=$HOME=/build/home${US}--remap-path-prefix=$HOME/.rustup=/build/rustup${US}--remap-path-prefix=$HOME/.cargo=/build/cargo${US}--remap-path-prefix=$(dirname "$APP_DIR")=/build/gunkata"
export CARGO_ENCODED_RUSTFLAGS="${CARGO_ENCODED_RUSTFLAGS:+$CARGO_ENCODED_RUSTFLAGS$US}$REMAP"
npx tauri build --bundles app --no-sign

APP="target/release/bundle/macos/Gunkata.app"
! grep -aqF "$HOME" "$APP/Contents/MacOS/gunkata-app" || { echo "The program still contains paths under $HOME (see the path remapping above)." >&2; exit 1; }
VERSION="$(sed -n 's/^ *"version": "\(.*\)",/\1/p' src-tauri/tauri.conf.json | head -1)"
# Every program and library inside, deepest first, then the app itself. No --deep: each file is signed by name.
find "$APP/Contents/Resources" -type f | while read -r file; do
  if file -b "$file" | grep -q "Mach-O"; then echo "$file"; fi
done | awk '{ print gsub("/", "/") " " $0 }' | sort -rn | cut -d' ' -f2- > target/release/sign-list.txt
while read -r file; do
  codesign --force --options runtime $STAMP --sign "$IDENTITY" "$file"
done < target/release/sign-list.txt
codesign --force --options runtime $STAMP --entitlements src-tauri/entitlements.plist --sign "$IDENTITY" "$APP"
echo "Signed $(wc -l < target/release/sign-list.txt | tr -d ' ') nested files and the app with: $IDENTITY"

codesign --verify --deep --strict --verbose=2 "$APP"
# Notarisation checks every Mach-O file, wherever it is; so does this.
while read -r file; do codesign --verify --strict "$file"; done < target/release/sign-list.txt
"$APP/Contents/Resources/helper/gunkata-modkit/gunkata-modkit" version
"$APP/Contents/Resources/helper/gunkata-modkit/gunkata-share" validate --help > /dev/null && echo "gunkata-share: ok"
# The song helper (yt-dlp) is never part of the app: it is installed by the user, into the data folder.
! find "$APP" -iname "*yt-dlp*" | grep -q . || { echo "yt-dlp must not be inside the app" >&2; exit 1; }
"$APP/Contents/Resources/platform-tools/adb" version | head -2

DMG="target/release/bundle/Gunkata-$VERSION-macos-$(uname -m).dmg"
rm -f "$DMG"
STAGE="$(mktemp -d)"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname "Gunkata" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
rm -rf "$STAGE"
codesign --force $STAMP --sign "$IDENTITY" "$DMG"
du -sh "$APP" "$DMG"
echo "Gatekeeper (expected until notarised: rejected, Unnotarized Developer ID):"
spctl --assess --type execute --verbose=2 "$APP" || true
