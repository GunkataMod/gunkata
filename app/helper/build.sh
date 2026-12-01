#!/bin/sh
# Build the mod-kit helper for this system into app/helper/dist/gunkata-modkit/.
#   sh app/helper/build.sh [/path/to/python3.12]
# The Python decides which systems the helper runs on. On macOS use one built for old systems
# (python.org, or `uv python install 3.12`); Homebrew's only runs on the macOS version it was built on.
# Without an argument or GUNKATA_HELPER_PYTHON, the first of these that exists is used:
#   1. uv's own folder: ~/.local/share/uv/python/cpython-3.12-*/bin/python3.12 (`uv python install 3.12`)
#   2. python.org's:    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12
#   3. python3.12 on the PATH (not on macOS if it is Homebrew's)
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${1:-${GUNKATA_HELPER_PYTHON:-}}"
if [ -z "$PYTHON" ]; then
  for candidate in "${XDG_DATA_HOME:-$HOME/.local/share}"/uv/python/cpython-3.12-*/bin/python3.12 \
                   /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12; do
    if [ -x "$candidate" ]; then PYTHON="$candidate"; break; fi
  done
fi
if [ -z "$PYTHON" ]; then
  PYTHON="$(command -v python3.12 || true)"
  [ -n "$PYTHON" ] || { echo "No Python 3.12 found. Run \`uv python install 3.12\`, or install python.org's, or set GUNKATA_HELPER_PYTHON." >&2; exit 1; }
  if [ "$(uname -s)" = Darwin ]; then
    case "$("$PYTHON" -c 'import sys; print(sys.base_prefix)')" in
      /opt/homebrew/*|/usr/local/Cellar/*|/usr/local/opt/*)
        echo "The only Python 3.12 found is Homebrew's ($PYTHON); a helper frozen from it does not start on older macOS versions." >&2
        echo "Run \`uv python install 3.12\` or install python.org's; to use this one anyway, set GUNKATA_HELPER_PYTHON." >&2
        exit 1 ;;
    esac
  fi
fi
VENV="$HERE/build/venv"
"$PYTHON" -c 'import sys; assert sys.version_info[:2] == (3, 12), "the helper is built with Python 3.12"'
BASE="$("$PYTHON" -c 'import sys; print(sys.base_prefix)')"
echo "Helper Python: $("$PYTHON" -c 'import platform; print(platform.python_version())') in $BASE"
# A venv made from another Python (one that has since moved or gone, say) is made again from this one.
if [ -x "$VENV/bin/python" ] && [ "$("$VENV/bin/python" -c 'import sys; print(sys.base_prefix)' 2>/dev/null || true)" != "$BASE" ]; then
  rm -rf "$VENV"
fi
[ -x "$VENV/bin/python" ] || "$PYTHON" -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --disable-pip-version-check -r "$HERE/requirements.txt"
rm -rf "$HERE/dist/gunkata-modkit"
# PYTHONHASHSEED fixes the order PyInstaller writes its archive in, so two builds give the same files.
PYTHONHASHSEED=1 "$VENV/bin/python" -m PyInstaller --noconfirm --clean --log-level WARN \
    --distpath "$HERE/dist" --workpath "$HERE/build/work" "$HERE/gunkata-modkit.spec"
"$HERE/dist/gunkata-modkit/gunkata-modkit" version
# The kit's own asset packs travel as data; a helper without them refuses every build (missing_builtin_packs).
for pack in marines programs; do
  [ -f "$HERE/dist/gunkata-modkit/_internal/packs/$pack/pack.json" ] || { echo "gunkata-modkit is missing packs/$pack" >&2; exit 1; }
  "$HERE/dist/gunkata-modkit/gunkata-modkit" packs validate "$HERE/dist/gunkata-modkit/_internal/packs/$pack" | grep -q '"ok": true' \
    || { echo "gunkata-modkit cannot read its own pack $pack" >&2; exit 1; }
done
"$HERE/dist/gunkata-modkit/gunkata-modkit" packs key | grep -q '"ok": true' || { echo "gunkata-modkit cannot name the default build" >&2; exit 1; }
echo "gunkata-modkit: packs ok"
# The descriptions of the game's builds (kit/platforms/) are a package the kit binds to when it starts.
"$HERE/dist/gunkata-modkit/gunkata-modkit" platforms | grep -q '"default": "quest-1.6.0.2"' || { echo "gunkata-modkit does not carry the build descriptions (kit/platforms)" >&2; exit 1; }
"$HERE/dist/gunkata-modkit/gunkata-modkit" platforms | grep -q '"id": "steam-windows-1.6.0.3", "status": "supported"' || { echo "gunkata-modkit does not carry the Steam description as supported" >&2; exit 1; }
# Every gun of the kit's list (pw_gun.GUNS) is built from its OBJ, which travels as data beside the kit's modules.
for obj in boltgun.obj magnum.obj boltgun_mk2.obj blaster.obj lasersword.obj flintlock.obj revolver.obj magnum_shot_cc0.wav magnum_reload_cc0.wav boltgun_reload_cc0.wav \
           flintlock_shot_pan_cc0.wav flintlock_shot_flash_cc0.wav flintlock_shot_musket_cc0.wav flintlock_reload_ratchet_cc0.wav flintlock_reload_halfcock_cc0.wav revolver_shot_service_cc0.wav revolver_shot_blackpowder_cc0.wav revolver_shot_range_cc0.wav revolver_reload_break_cc0.wav revolver_reload_clicks_cc0.wav; do
  [ -f "$HERE/dist/gunkata-modkit/_internal/$obj" ] || { echo "gunkata-modkit is missing $obj" >&2; exit 1; }
done
"$HERE/dist/gunkata-modkit/gunkata-modkit" guns | grep -q '"default": \["Boltgun", "Magnum", "Blaster", "Laser Sword", "Flintlock", "Revolver"\]' || { echo "gunkata-modkit cannot list its guns" >&2; exit 1; }
echo "gunkata-modkit: guns and build descriptions ok"
"$HERE/dist/gunkata-modkit/gunkata-share" validate --help > /dev/null && echo "gunkata-share: ok"
# The share helper draws preview frames with files it loads from their paths; a missing one only shows when a level is packed.
for name in preview_scene.py target_pose.py enemy_models.py scene.py; do
  [ -f "$HERE/dist/gunkata-modkit/_internal/$name" ] || { echo "gunkata-share is missing $name" >&2; exit 1; }
done
du -sh "$HERE/dist/gunkata-modkit"
