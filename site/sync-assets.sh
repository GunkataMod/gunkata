#!/bin/sh
# Copy the brand files the page uses into site/assets, so the site folder can be published on its own.
# The posters, stills, clips and the trailer's poster frame are made by site/make_media.py; the page by site/build.py.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
mkdir -p "$here/assets"
cp "$repo/branding/build/social-preview.png" "$repo/branding/build/favicon/favicon.ico" "$repo/branding/build/favicon/favicon.svg" "$here/assets/"
cp "$repo/branding/build/png/icon-256.png" "$repo/branding/logo/lockup.svg" "$here/assets/"
