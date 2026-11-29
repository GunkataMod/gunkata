#!/bin/sh
# Copy the generated icon set and the in-app artwork into the desktop app.
#   python3 branding/build_brand.py && python3 branding/make_icons.py && sh branding/install_app.sh
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
APP="$HERE/../app"
cp "$HERE"/build/tauri/* "$APP/src-tauri/icons/"
cp "$HERE/build/png/icon-1024.png" "$APP/src-tauri/app-icon.png"
mkdir -p "$APP/ui/brand"
cp "$HERE/logo/lockup.svg" "$HERE/logo/mark.svg" "$HERE/logo/favicon.svg" "$APP/ui/brand/"
echo "Installed icons into app/src-tauri/icons and artwork into app/ui/brand"
