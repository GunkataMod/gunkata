#!/bin/sh
# Copy the pictures the page uses into site/assets, so the site folder can be published on its own.
# Run from anywhere after regenerating docs/media or the brand files.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
mkdir -p "$here/assets"
for name in three-worlds.jpg grid-1.jpg grid-2.jpg grid-3.jpg grid-4.jpg hotel-1.jpg hotel-2.jpg hotel-3.jpg hotel-4.jpg \
  basilica-1.jpg basilica-2.jpg basilica-3.jpg basilica-4.jpg models-marines.png models-programs.png models-setpieces.png \
  how-it-works.svg modkit.svg listen.png app-library.png app-send.png app-make.png flythrough.mp4 flythrough-poster.jpg; do
  cp "$repo/docs/media/$name" "$here/assets/$name"
done
cp "$repo/branding/build/social-preview.png" "$repo/branding/build/favicon/favicon.ico" "$repo/branding/build/favicon/favicon.svg" "$here/assets/"
cp "$repo/branding/build/png/icon-256.png" "$repo/branding/logo/lockup.svg" "$here/assets/"
