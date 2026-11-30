#!/bin/sh
# Copy the pictures the page uses into site/assets, so the site folder can be published on its own.
# Run from anywhere after regenerating docs/media or the brand files.
# The videos (gameplay.mp4, loop-*.mp4) are written straight into assets/ by docs/media/src/make_captures.py.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
mkdir -p "$here/assets"
for name in three-worlds.jpg capture-grid-1.jpg capture-grid-2.jpg capture-grid-3.jpg capture-grid-4.jpg capture-grid-5.jpg capture-grid-6.jpg \
  capture-hotel-1.jpg capture-hotel-2.jpg capture-hotel-3.jpg capture-hotel-4.jpg \
  capture-basilica-1.jpg capture-basilica-2.jpg capture-basilica-3.jpg capture-basilica-4.jpg capture-basilica-5.jpg \
  gameplay-poster.jpg cover-halo.png \
  models-marines.png models-programs.png how-it-works.svg app-send.png; do
  cp "$repo/docs/media/$name" "$here/assets/$name"
done
cp "$repo/branding/build/social-preview.png" "$repo/branding/build/favicon/favicon.ico" "$repo/branding/build/favicon/favicon.svg" "$here/assets/"
cp "$repo/branding/build/png/icon-256.png" "$repo/branding/logo/lockup.svg" "$here/assets/"
