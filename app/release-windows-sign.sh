#!/bin/sh
# Sign the Windows installer of a release for the updater, on this Mac, and add Windows to the release's latest.json.
#
#   sh app/release-windows-sign.sh v0.2.1 [--dry-run] [--skip-run-check]
#
# The Windows installer is built by GitHub Actions (.github/workflows/windows-build.yml), which has no secrets and
# attaches the installer to the release unsigned. The updater signing key never leaves this computer, so the
# signature is made here:
#
#   1. download Gunkata-<version>-windows-x64-setup.exe and latest.json from the release;
#   2. check the installer: a 64-bit Windows program, an NSIS installer, of this version, and the very file the
#      workflow built (its sha256 is in the log of a successful run of that workflow);
#   3. sign it with the updater key, for this version (`tauri signer sign --app-version`), as release.sh signs
#      the macOS update file. The key is named by its path; its contents are never printed or copied;
#   4. take the file and its signature through the app's own check, download and verification, with the public
#      key the app is built with (`cargo test -p gunkata-app a_release_artifact -- --ignored`);
#   5. add `windows-x86_64` to the release's latest.json, leaving every other entry exactly as it is;
#   6. upload the signature and the new latest.json (`gh release upload --clobber`), then read both back.
#
#   --dry-run          do everything up to the upload, and upload nothing
#   --skip-run-check   do not look for the installer's sha256 in the workflow's log (for an installer built another
#                      way; say so in the release notes)
#
# On Windows the NSIS installer is itself the update file: the updater downloads it, verifies the signature and
# runs it in passive mode. Nothing else has to be built.
#
# Environment:
#   TAURI_SIGNING_PRIVATE_KEY_PATH       default ~/.gunkata/updater/gunkata-updater.key
#   TAURI_SIGNING_PRIVATE_KEY_PASSWORD   default: the contents of <key file>.password
#   GUNKATA_RELEASE_REPO                 owner/name of the release. Default mikecerisano/gunkata
set -eu
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"

TAG="" DRY=0 RUN_CHECK=1
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --skip-run-check) RUN_CHECK=0; shift ;;
    v[0-9]*) TAG="$1"; shift ;;
    *) echo "Unknown argument: $1 (see the top of app/release-windows-sign.sh)" >&2; exit 2 ;;
  esac
done
[ -n "$TAG" ] || { echo "Which release? For example: sh app/release-windows-sign.sh v0.2.1" >&2; exit 2; }
VERSION="${TAG#v}"
echo "$VERSION" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || { echo "$TAG is not a tag like v0.2.1" >&2; exit 2; }
REPO="${GUNKATA_RELEASE_REPO:-mikecerisano/gunkata}"
TARGET="windows-x86_64"
NAME="Gunkata-$VERSION-windows-x64-setup.exe"
WORK="target/release/dist/windows-$VERSION"

# ---- the updater key: on this computer only, named by its path, never printed
unset TAURI_SIGNING_PRIVATE_KEY || true
KEY_PATH="${TAURI_SIGNING_PRIVATE_KEY_PATH:-$HOME/.gunkata/updater/gunkata-updater.key}"
[ -f "$KEY_PATH" ] || { echo "The updater private key is not at $KEY_PATH. Restore it from your backup (RELEASING.md); without it no update can be signed." >&2; exit 1; }
[ -n "${TAURI_SIGNING_PRIVATE_KEY_PASSWORD:-}" ] || [ -f "$KEY_PATH.password" ] || { echo "No password for the updater key: set TAURI_SIGNING_PRIVATE_KEY_PASSWORD or restore $KEY_PATH.password." >&2; exit 1; }
if [ -f "$KEY_PATH.pub" ]; then
  [ "$(tr -d '\n' < "$KEY_PATH.pub")" = "$(node -p 'require("./src-tauri/tauri.conf.json").plugins.updater.pubkey')" ] \
    || { echo "The public key in src-tauri/tauri.conf.json is not the one beside $KEY_PATH. Installed copies would refuse this signature." >&2; exit 1; }
fi
[ -d node_modules ] || npm install

# ---- 1. the installer and the manifest, as the release holds them
rm -rf "$WORK"
mkdir -p "$WORK"
gh release download "$TAG" --repo "$REPO" --pattern "$NAME" --dir "$WORK" \
  || { echo "Release $TAG has no $NAME yet. Run the workflow first: gh workflow run windows-build.yml --repo $REPO -f tag=$TAG" >&2; exit 1; }
gh release download "$TAG" --repo "$REPO" --pattern latest.json --dir "$WORK/published" \
  || { echo "Release $TAG has no latest.json. Publish the macOS files first (release.sh); this script only adds Windows to it." >&2; exit 1; }
ARTIFACT="$WORK/$NAME"

# ---- 2. is it what it should be
SUM="$(shasum -a 256 "$ARTIFACT" | cut -d' ' -f1)"
VERSION="$VERSION" ARTIFACT="$ARTIFACT" MANIFEST="$WORK/published/latest.json" node -e '
  const fs = require("fs");
  const stop = (text) => { console.error(text); process.exit(1); };
  const file = fs.readFileSync(process.env.ARTIFACT), version = process.env.VERSION;
  if (file.length < 20e6 || file.length > 400e6) stop("The installer is " + file.length + " bytes: not a plausible size.");
  if (file.toString("latin1", 0, 2) !== "MZ") stop("The installer is not a Windows program (no MZ header).");
  const header = file.readUInt32LE(0x3c);
  if (file.toString("latin1", header, header + 4) !== "PE\u0000\u0000") stop("The installer is not a Windows program (no PE header).");
  const machine = file.readUInt16LE(header + 4);
  // The NSIS stub is a 32-bit program whatever it installs; the app inside is checked by the workflow that built it.
  if (machine !== 0x014c && machine !== 0x8664) stop("The installer is for machine 0x" + machine.toString(16) + ".");
  if (file.indexOf(Buffer.from("NullsoftInst", "latin1")) < 0) stop("The installer is not an NSIS installer.");
  if (file.indexOf(Buffer.from(version, "utf16le")) < 0) stop("The installer does not say it is version " + version + ".");
  const manifest = JSON.parse(fs.readFileSync(process.env.MANIFEST, "utf8"));
  if (manifest.version !== version) stop("The latest.json of this release is for version " + manifest.version + ", not " + version + ".");
  console.log("Installer: " + file.length + " bytes, NSIS, version " + version + ", machine 0x" + machine.toString(16) + ".");
  console.log("Manifest before: " + Object.keys(manifest.platforms).sort().join(", "));'
echo "sha256 $SUM"
LISTED="$(gh release view "$TAG" --repo "$REPO" --json assets --jq ".assets[] | select(.name == \"$NAME\") | .digest // \"\"" 2>/dev/null || true)"
if [ -n "$LISTED" ]; then
  [ "$LISTED" = "sha256:$SUM" ] || { echo "GitHub lists $LISTED for $NAME, but the download is sha256:$SUM." >&2; exit 1; }
  echo "The download is the file GitHub lists."
fi
if [ "$RUN_CHECK" = 1 ]; then
  FOUND=""
  for run in $(gh run list --repo "$REPO" --workflow windows-build.yml --status success --limit 10 --json databaseId --jq '.[].databaseId'); do
    if gh run view "$run" --repo "$REPO" --log 2>/dev/null | grep -q "sha256 $SUM"; then FOUND="$run"; break; fi
  done
  [ -n "$FOUND" ] || { echo "No successful run of windows-build.yml printed this sha256: the file on the release is not one that workflow built." >&2
                       echo "If you built it another way and trust it, run again with --skip-run-check." >&2; exit 1; }
  echo "Built by workflow run $FOUND: https://github.com/$REPO/actions/runs/$FOUND"
fi

# ---- 3. sign, for this version
export TAURI_SIGNING_PRIVATE_KEY_PATH="$KEY_PATH"
if [ -z "${TAURI_SIGNING_PRIVATE_KEY_PASSWORD:-}" ]; then
  TAURI_SIGNING_PRIVATE_KEY_PASSWORD="$(cat "$KEY_PATH.password")"
fi
export TAURI_SIGNING_PRIVATE_KEY_PASSWORD
rm -f "$ARTIFACT.sig"
npx tauri signer sign --app-version "$VERSION" "$ARTIFACT" > /dev/null
unset TAURI_SIGNING_PRIVATE_KEY_PASSWORD
[ -s "$ARTIFACT.sig" ] || { echo "Signing $ARTIFACT failed: no signature was written." >&2; exit 1; }

# ---- 4. the app's own verification, with the public key it is built with
GUNKATA_RELEASE_ARTIFACT="$APP_DIR/$ARTIFACT" GUNKATA_RELEASE_SIGNATURE="$APP_DIR/$ARTIFACT.sig" GUNKATA_RELEASE_TARGET="$TARGET" GUNKATA_RELEASE_VERSION="$VERSION" \
  cargo test --quiet -p gunkata-app a_release_artifact_is_accepted_by_the_app_as_built -- --ignored
echo "Signed and verified: $ARTIFACT"

# ---- 5. Windows joins the manifest; nothing else in it changes
VERSION="$VERSION" TARGET="$TARGET" ARTIFACT="$ARTIFACT" WORK="$WORK" REPO="$REPO" TAG="$TAG" node -e '
  const fs = require("fs"), path = require("path");
  const env = process.env;
  const before = fs.readFileSync(path.join(env.WORK, "published", "latest.json"), "utf8");
  const manifest = JSON.parse(before);
  const entry = { signature: fs.readFileSync(env.ARTIFACT + ".sig", "utf8").trim(),
                  url: "https://github.com/" + env.REPO + "/releases/download/" + env.TAG + "/" + path.basename(env.ARTIFACT) };
  // The piece, in the shape release.sh writes its own, so that `release.sh --merge-only` gives the same manifest.
  const piece = { version: env.VERSION, notes: manifest.notes, pub_date: manifest.pub_date, platforms: { [env.TARGET]: entry } };
  fs.writeFileSync(path.join(env.WORK, "latest-" + env.TARGET + ".json"), JSON.stringify(piece, null, 2) + "\n");
  const others = JSON.stringify(Object.entries(manifest.platforms).filter(([name]) => name !== env.TARGET));
  manifest.platforms[env.TARGET] = entry;
  const after = JSON.parse(JSON.stringify(manifest));
  if (JSON.stringify(Object.entries(after.platforms).filter(([name]) => name !== env.TARGET)) !== others) { console.error("Another platform changed."); process.exit(1); }
  fs.writeFileSync(path.join(env.WORK, "latest.json"), JSON.stringify(manifest, null, 2) + "\n");
  console.log("Manifest after:  " + Object.keys(manifest.platforms).sort().join(", "));'
cp "$WORK/latest-$TARGET.json" "target/release/dist/latest-$TARGET.json"

if [ "$DRY" = 1 ]; then
  echo
  echo "Dry run: nothing was uploaded. The signature and the manifest are in app/$WORK/."
  exit 0
fi

# ---- 6. upload, then read back what the release now serves
gh release upload "$TAG" "$ARTIFACT.sig" "$WORK/latest.json" --clobber --repo "$REPO"
if [ "$(gh release view "$TAG" --repo "$REPO" --json isDraft --jq .isDraft)" = "true" ]; then
  echo "Uploaded. The release is a draft: installed copies see it once it is published as the latest release."
  exit 0
fi
SERVED="$WORK/served.json"
for attempt in 1 2 3 4 5 6; do
  curl -fsSL -o "$SERVED" "https://github.com/$REPO/releases/download/$TAG/latest.json" && cmp -s "$SERVED" "$WORK/latest.json" && break
  [ "$attempt" = 6 ] && { echo "The release does not serve the new latest.json yet. Look at it by hand." >&2; exit 1; }
  sleep 5
done
for url in $(node -p 'Object.values(JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).platforms).map((entry) => entry.url).join(" ")' "$SERVED"); do
  code="$(curl -sIL -o /dev/null -w '%{http_code}' "$url")"
  [ "$code" = 200 ] || { echo "$url answers $code" >&2; exit 1; }
  echo "200 $url"
done
echo "Release $TAG now offers the update to Windows installs."
