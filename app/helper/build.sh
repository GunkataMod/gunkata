#!/bin/sh
# Build the mod-kit helper for this system into app/helper/dist/gunkata-modkit/.
#   sh app/helper/build.sh [/path/to/python3.12]
# The Python decides which systems the helper runs on. On macOS use one built for old systems
# (python.org, or `uv python install 3.12`); Homebrew's only runs on the macOS version it was built on.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${1:-${GUNKATA_HELPER_PYTHON:-python3.12}}"
VENV="$HERE/build/venv"
"$PYTHON" -c 'import sys; assert sys.version_info[:2] == (3, 12), "the helper is built with Python 3.12"'
[ -x "$VENV/bin/python" ] || "$PYTHON" -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --disable-pip-version-check -r "$HERE/requirements.txt"
rm -rf "$HERE/dist/gunkata-modkit"
# PYTHONHASHSEED fixes the order PyInstaller writes its archive in, so two builds give the same files.
PYTHONHASHSEED=1 "$VENV/bin/python" -m PyInstaller --noconfirm --clean --log-level WARN \
    --distpath "$HERE/dist" --workpath "$HERE/build/work" "$HERE/gunkata-modkit.spec"
"$HERE/dist/gunkata-modkit/gunkata-modkit" version
"$HERE/dist/gunkata-modkit/gunkata-share" validate --help > /dev/null && echo "gunkata-share: ok"
# The share helper draws preview frames with files it loads from their paths; a missing one only shows when a level is packed.
for name in preview_scene.py target_pose.py enemy_models.py scene.py; do
  [ -f "$HERE/dist/gunkata-modkit/_internal/$name" ] || { echo "gunkata-share is missing $name" >&2; exit 1; }
done
du -sh "$HERE/dist/gunkata-modkit"
