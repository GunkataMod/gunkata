#!/bin/sh
# Screenshots of the desktop app's real pages (app/ui) in headless Chrome, against the stand-in backend in stub.js.
#
#   sh docs/media/src/app_harness/shoot.sh /path/to/gunkata-levels/levels /tmp/raw
#   python3 docs/media/src/make_app.py /tmp/raw
#
# The first argument is a checkout of the level index's "levels" folder (index.json, covers, previews): the
# library shown is the real one. Nothing talks to a headset, and no backend code runs.
set -e
index="$(cd "$1" && pwd)"; out="$2"
here="$(cd "$(dirname "$0")" && pwd)"; ui="$(cd "$here/../../../../app/ui" && pwd)"
chrome="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
work="$(mktemp -d)"; mkdir -p "$out"
python3 - "$ui" "$here" "$index" "$work" <<'PY'
import pathlib, sys, urllib.parse
ui, here, index, work = sys.argv[1:]
address = lambda path: 'file://' + urllib.parse.quote(path)
page = pathlib.Path(ui, 'index.html').read_text()
page = page.replace('<head>', '<head><base href="%s/">' % address(ui), 1)
page = page.replace('<script src="welcome.js">', '<script>window.GK_INDEX = "%s/";</script><script src="%s/stub.js"></script><script src="welcome.js">' % (address(index), address(here)), 1)
pathlib.Path(work, 'harness.html').write_text(page)
PY
for screen in welcome library detail send make settings; do
  "$chrome" --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files --user-data-dir="$work/profile" \
    --force-device-scale-factor=2 --window-size=1240,800 --virtual-time-budget=6000 \
    --screenshot="$out/$screen.png" "file://$work/harness.html#$screen" >/dev/null 2>&1
done
rm -rf "$work"
ls "$out"
