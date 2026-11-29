#!/bin/sh
# Copy adb from the Android SDK on this computer into app/vendor/platform-tools/, where the
# app's bundle picks it up. Nothing is downloaded.
#   sh app/vendor/fetch-adb.sh [/path/to/platform-tools]
# Without an argument it looks in ANDROID_HOME, ANDROID_SDK_ROOT and the usual SDK folders.
# On Windows (Git Bash) it also copies the two DLLs adb.exe needs.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/platform-tools"
SOURCE="${1:-}"
if [ -z "$SOURCE" ]; then
  for candidate in "${ANDROID_HOME:-}/platform-tools" "${ANDROID_SDK_ROOT:-}/platform-tools" \
      "$HOME/Library/Android/sdk/platform-tools" "$HOME/Android/Sdk/platform-tools" \
      "${LOCALAPPDATA:-}/Android/Sdk/platform-tools" "$HOME/platform-tools"; do
    if [ -f "$candidate/adb" ] || [ -f "$candidate/adb.exe" ]; then SOURCE="$candidate"; break; fi
  done
fi
[ -n "$SOURCE" ] || { echo "No platform-tools folder found. Get \"SDK Platform-Tools\" from https://developer.android.com/tools/releases/platform-tools and pass its path." >&2; exit 1; }
[ -f "$SOURCE/NOTICE.txt" ] || { echo "$SOURCE has no NOTICE.txt; it must ship with adb." >&2; exit 1; }
rm -rf "$OUT"
mkdir -p "$OUT"
for name in adb adb.exe AdbWinApi.dll AdbWinUsbApi.dll NOTICE.txt source.properties; do
  [ -f "$SOURCE/$name" ] && cp -p "$SOURCE/$name" "$OUT/$name"
done
echo "Copied from $SOURCE:"
ls -l "$OUT"
grep Pkg.Revision "$OUT/source.properties"
