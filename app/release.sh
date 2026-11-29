#!/bin/sh
# Make everything a Gunkata release needs for the system this runs on, up to but not including publishing it:
# the installer, the signed update file the app's updater downloads, and the update manifest (latest.json).
# It creates no GitHub release and uploads nothing: it leaves the files in target/release/dist/ and prints
# the `gh release create` command for the owner to run. RELEASING.md explains each step.
#
#   sh app/release.sh [--bump X.Y.Z] [--notes FILE] [--skip-tests] [--package-only] [--merge-only]
#
#   --bump X.Y.Z     set the version in tauri.conf.json, both Cargo.toml files, package.json and package-lock.json first
#   --notes FILE     release notes (plain text) for the manifest; the app shows them under "What's new"
#   --skip-tests     do not run the Rust and UI tests before building
#   --package-only   do not build: package and sign what is already in target/release/bundle
#                    (after stapling a notarisation ticket to the macOS app, for example)
#   --merge-only     only join the per-platform manifest pieces in target/release/dist/ into latest.json
#                    (after copying in the pieces and files built on other systems)
#
# Environment:
#   TAURI_SIGNING_PRIVATE_KEY            the updater private key itself (CI). Otherwise the key file below is used.
#   TAURI_SIGNING_PRIVATE_KEY_PATH       default ~/.gunkata/updater/gunkata-updater.key
#   TAURI_SIGNING_PRIVATE_KEY_PASSWORD   default: the contents of <key file>.password
#   GUNKATA_RELEASE_REPO                 owner/name the files will be uploaded to. Default mikecerisano/gunkata
#   APPLE_SIGNING_IDENTITY, GUNKATA_TIMESTAMP, GUNKATA_HELPER_PYTHON   passed on to release-macos.sh
# Neither the private key nor its password is ever printed.
set -eu
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"

BUMP="" NOTES="" TESTS=1 BUILD=1 MERGE_ONLY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --bump) BUMP="$2"; shift 2 ;;
    --notes) NOTES="$2"; shift 2 ;;
    --skip-tests) TESTS=0; shift ;;
    --package-only) BUILD=0; TESTS=0; shift ;;
    --merge-only) MERGE_ONLY=1; shift ;;
    *) echo "Unknown option: $1 (see the top of app/release.sh)" >&2; exit 2 ;;
  esac
done
REPO="${GUNKATA_RELEASE_REPO:-mikecerisano/gunkata}"
DIST="target/release/dist"
mkdir -p "$DIST"

# ---- the version: one number in four files
if [ -n "$BUMP" ]; then
  echo "$BUMP" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || { echo "--bump takes a version like 0.2.0" >&2; exit 2; }
  NEW="$BUMP" node -e '
    const fs = require("fs");
    for (const file of ["src-tauri/tauri.conf.json", "package.json"]) {
      const json = JSON.parse(fs.readFileSync(file, "utf8"));
      json.version = process.env.NEW;
      fs.writeFileSync(file, JSON.stringify(json, null, 2) + "\n");
    }
    if (fs.existsSync("package-lock.json")) {
      const lock = JSON.parse(fs.readFileSync("package-lock.json", "utf8"));
      lock.version = process.env.NEW;
      if (lock.packages && lock.packages[""]) lock.packages[""].version = process.env.NEW;
      fs.writeFileSync("package-lock.json", JSON.stringify(lock, null, 2) + "\n");
    }
    for (const file of ["src-tauri/Cargo.toml", "core/Cargo.toml"]) {
      const text = fs.readFileSync(file, "utf8");
      fs.writeFileSync(file, text.replace(/^version = ".*"$/m, `version = "${process.env.NEW}"`));
    }'
  cargo update --quiet --offline -p gunkata-app -p gunkata-core 2>/dev/null || cargo metadata --format-version 1 > /dev/null
  echo "Version set to $BUMP."
fi
VERSION="$(node -p 'require("./src-tauri/tauri.conf.json").version')"
for found in "$(node -p 'require("./package.json").version')" \
             "$(sed -n 's/^version = "\(.*\)"$/\1/p' src-tauri/Cargo.toml | head -1)" \
             "$(sed -n 's/^version = "\(.*\)"$/\1/p' core/Cargo.toml | head -1)"; do
  [ "$found" = "$VERSION" ] || { echo "The version is $VERSION in tauri.conf.json but $found elsewhere. Run with --bump $VERSION." >&2; exit 1; }
done

# ---- join the pieces: one manifest for every platform that has a piece for this version
merge_manifest() {
  VERSION="$VERSION" DIST="$DIST" node -e '
    const fs = require("fs"), path = require("path");
    const dist = process.env.DIST, version = process.env.VERSION;
    const pieces = fs.readdirSync(dist).filter((name) => /^latest-.*\.json$/.test(name)).map((name) => JSON.parse(fs.readFileSync(path.join(dist, name), "utf8")));
    const current = pieces.filter((piece) => piece.version === version);
    if (!current.length) { console.error("No manifest piece for version " + version + " in " + dist); process.exit(1); }
    const manifest = { version, notes: current[0].notes, pub_date: current.map((piece) => piece.pub_date).sort().pop(), platforms: {} };
    for (const piece of current) Object.assign(manifest.platforms, piece.platforms);
    fs.writeFileSync(path.join(dist, "latest.json"), JSON.stringify(manifest, null, 2) + "\n");
    console.log("latest.json: version " + version + " for " + Object.keys(manifest.platforms).sort().join(", "));
    const skipped = pieces.length - current.length;
    if (skipped) console.log("(" + skipped + " piece(s) of other versions in " + dist + " were left out)");'
}

publish_help() {
  FILES=""
  for file in "$DIST"/latest.json "$DIST"/Gunkata-"$VERSION"-*; do
    case "$file" in *.sig) ;; *) [ -f "$file" ] && FILES="$FILES \"app/$file\"" ;; esac
  done
  echo
  echo "Nothing has been published. The files are in app/$DIST/."
  echo "Check them, back up the updater key if you have not (RELEASING.md), then, from the repository root:"
  echo
  echo "  gh release create v$VERSION --repo $REPO --title \"Gunkata $VERSION\" --notes-file \"app/$DIST/notes.txt\" \\"
  echo "   $FILES"
  echo
  echo "Installed copies find it through https://github.com/$REPO/releases/latest/download/latest.json once the release is published (not a draft, not a pre-release)."
}

if [ "$MERGE_ONLY" = 1 ]; then
  merge_manifest
  publish_help
  exit 0
fi

# ---- the updater key: outside the repository, never printed
KEY_PATH="${TAURI_SIGNING_PRIVATE_KEY_PATH:-$HOME/.gunkata/updater/gunkata-updater.key}"
if [ -z "${TAURI_SIGNING_PRIVATE_KEY:-}" ]; then
  [ -f "$KEY_PATH" ] || { echo "The updater private key is not at $KEY_PATH. Restore it from your backup (RELEASING.md); without it no update can be signed." >&2; exit 1; }
  export TAURI_SIGNING_PRIVATE_KEY_PATH="$KEY_PATH"
  if [ -z "${TAURI_SIGNING_PRIVATE_KEY_PASSWORD:-}" ]; then
    [ -f "$KEY_PATH.password" ] || { echo "No password for the updater key: set TAURI_SIGNING_PRIVATE_KEY_PASSWORD or restore $KEY_PATH.password." >&2; exit 1; }
    TAURI_SIGNING_PRIVATE_KEY_PASSWORD="$(cat "$KEY_PATH.password")"
    export TAURI_SIGNING_PRIVATE_KEY_PASSWORD
  fi
  if [ -f "$KEY_PATH.pub" ]; then
    [ "$(tr -d '\n' < "$KEY_PATH.pub")" = "$(node -p 'require("./src-tauri/tauri.conf.json").plugins.updater.pubkey')" ] \
      || { echo "The public key in src-tauri/tauri.conf.json is not the one beside $KEY_PATH. Installed copies would refuse this release." >&2; exit 1; }
  fi
else
  : "${TAURI_SIGNING_PRIVATE_KEY_PASSWORD:?Set TAURI_SIGNING_PRIVATE_KEY_PASSWORD with TAURI_SIGNING_PRIVATE_KEY}"
fi

# ---- test, then build for this system
[ -d node_modules ] || npm install
if [ "$TESTS" = 1 ]; then
  cargo test -p gunkata-core -p gunkata-app
  node --test ui/
fi
case "$(uname -m)" in arm64|aarch64) ARCH=aarch64 ;; x86_64|amd64) ARCH=x86_64 ;; *) ARCH="$(uname -m)" ;; esac
case "$(uname -s)" in
  Darwin)
    TARGET="darwin-$ARCH"
    [ "$BUILD" = 0 ] || sh release-macos.sh
    APP="target/release/bundle/macos/Gunkata.app"
    [ -d "$APP" ] || { echo "$APP is missing: build first (run without --package-only)." >&2; exit 1; }
    codesign --verify --deep --strict "$APP"
    # The developer override of the ownership check is a compile-time feature no release enables: prove it is not in this build.
    ! grep -aq "GUNKATA_SKIP_OWNERSHIP_CHECK" "$APP/Contents/MacOS/gunkata-app" || { echo "This build contains the ownership override (dev-override feature). Do not release it." >&2; exit 1; }
    INSTALLER="target/release/bundle/Gunkata-$VERSION-macos-$(uname -m).dmg"
    ARTIFACT="$DIST/Gunkata-$VERSION-macos-$ARCH.app.tar.gz"
    # The updater unpacks this over the installed app: the signed (and, if you notarised, stapled) bundle, nothing else.
    COPYFILE_DISABLE=1 tar -czf "$ARTIFACT" -C "$(dirname "$APP")" Gunkata.app
    [ "$(tar -tzf "$ARTIFACT" | head -1 | cut -d/ -f1)" = "Gunkata.app" ] || { echo "The update archive does not start with Gunkata.app" >&2; exit 1; }
    [ -f "$INSTALLER" ] && cp "$INSTALLER" "$DIST/Gunkata-$VERSION-macos-$ARCH.dmg"
    ;;
  Linux)
    TARGET="linux-$ARCH"
    if [ "$BUILD" = 1 ]; then
      [ -x helper/dist/gunkata-modkit/gunkata-modkit ] || sh helper/build.sh
      [ -f vendor/platform-tools/adb ] || sh vendor/fetch-adb.sh
      npx tauri build --bundles appimage
    fi
    BUILT="$(ls target/release/bundle/appimage/*.AppImage | head -1)"
    ARTIFACT="$DIST/Gunkata-$VERSION-linux-$ARCH.AppImage"
    cp "$BUILT" "$ARTIFACT"
    ;;
  MINGW*|MSYS*|CYGWIN*)
    TARGET="windows-$ARCH"
    if [ "$BUILD" = 1 ]; then
      [ -f helper/dist/gunkata-modkit/gunkata-modkit.exe ] || powershell -ExecutionPolicy Bypass -File helper/build.ps1
      [ -f vendor/platform-tools/adb.exe ] || sh vendor/fetch-adb.sh
      npx tauri build --bundles nsis
    fi
    BUILT="$(ls target/release/bundle/nsis/*-setup.exe | head -1)"
    ARTIFACT="$DIST/Gunkata-$VERSION-windows-$ARCH-setup.exe"
    cp "$BUILT" "$ARTIFACT"
    ;;
  *) echo "No release recipe for $(uname -s)." >&2; exit 1 ;;
esac

# ---- sign the update file with the updater key, for this version, and prove the app as built accepts it
rm -f "$ARTIFACT.sig"
npx tauri signer sign --app-version "$VERSION" "$ARTIFACT" > /dev/null
[ -s "$ARTIFACT.sig" ] || { echo "Signing $ARTIFACT failed: no signature was written." >&2; exit 1; }
GUNKATA_RELEASE_ARTIFACT="$APP_DIR/$ARTIFACT" GUNKATA_RELEASE_SIGNATURE="$APP_DIR/$ARTIFACT.sig" \
  cargo test --quiet -p gunkata-app a_release_artifact_is_accepted_by_the_app_as_built -- --ignored
echo "Signed and verified: $ARTIFACT"

# ---- this platform's piece of the manifest, then the manifest
if [ -n "$NOTES" ]; then cp "$NOTES" "$DIST/notes.txt"; elif [ ! -f "$DIST/notes.txt" ]; then echo "Gunkata $VERSION." > "$DIST/notes.txt"; fi
VERSION="$VERSION" TARGET="$TARGET" ARTIFACT="$ARTIFACT" DIST="$DIST" REPO="$REPO" node -e '
  const fs = require("fs"), path = require("path");
  const env = process.env;
  const piece = { version: env.VERSION, notes: fs.readFileSync(path.join(env.DIST, "notes.txt"), "utf8").trim(), pub_date: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
    platforms: { [env.TARGET]: { signature: fs.readFileSync(env.ARTIFACT + ".sig", "utf8").trim(),
      url: "https://github.com/" + env.REPO + "/releases/download/v" + env.VERSION + "/" + path.basename(env.ARTIFACT) } } };
  fs.writeFileSync(path.join(env.DIST, "latest-" + env.TARGET + ".json"), JSON.stringify(piece, null, 2) + "\n");'
merge_manifest
( cd "$DIST" && { command -v shasum > /dev/null && shasum -a 256 Gunkata-"$VERSION"-* || sha256sum Gunkata-"$VERSION"-*; } | grep -v '\.sig$' )
publish_help
