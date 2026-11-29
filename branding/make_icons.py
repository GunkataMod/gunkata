#!/usr/bin/env python3
"""Rasterise the Gunkata identity in branding/logo/ into a full icon set.

    python3 branding/build_brand.py     # first: writes branding/logo/*.svg
    python3 branding/make_icons.py [logo folder] [output folder]

Defaults: branding/logo and branding/build.  Writes:

  png/icon-{16,24,32,48,64,128,256,512,1024}.png
  icon.icns                    macOS, all ten members including the @2x ones
  icon.ico                     Windows: 16/24/32/48/64/256, PNG payloads
  linux/hicolor/NxN/apps/gunkata.png
  favicon/favicon.ico, favicon-32.png, favicon.svg
  tauri/                       the file names app/src-tauri/icons/ uses
  social-preview.png           1280 x 640, for the GitHub repository settings
  readme-banner.png            2560 x 640 (shown at 1280 x 320)
  lockup*.png, mark*.png       ready-made renders of the lockups and marks

16, 24 and 32 px come from the hand-drawn masters in logo/small/ (so does the
16x16@2x member of the .icns, which is 32 px).  48 px and up are rasterised
from logo/icon.svg.  Nothing is resampled from a bitmap.

Needs rsvg-convert (brew install librsvg).  The .icns needs iconutil, which
only macOS has; it is skipped elsewhere.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SMALL_MASTERS = (16, 24, 32)
PNG_SIZES = (16, 24, 32, 48, 64, 128, 256, 512, 1024)
ICO_SIZES = (16, 24, 32, 48, 64, 256)
LINUX_SIZES = (16, 24, 32, 48, 64, 128, 256, 512)
ICONSET = (("icon_16x16.png", 16), ("icon_16x16@2x.png", 32), ("icon_32x32.png", 32),
           ("icon_32x32@2x.png", 64), ("icon_128x128.png", 128), ("icon_128x128@2x.png", 256),
           ("icon_256x256.png", 256), ("icon_256x256@2x.png", 512), ("icon_512x512.png", 512),
           ("icon_512x512@2x.png", 1024))
# Names Tauri's bundler and the Windows Store templates expect, with their pixel size.
TAURI = (("32x32.png", 32), ("64x64.png", 64), ("128x128.png", 128), ("128x128@2x.png", 256),
         ("icon.png", 512), ("Square30x30Logo.png", 30), ("Square44x44Logo.png", 44),
         ("Square71x71Logo.png", 71), ("Square89x89Logo.png", 89), ("Square107x107Logo.png", 107),
         ("Square142x142Logo.png", 142), ("Square150x150Logo.png", 150), ("Square284x284Logo.png", 284),
         ("Square310x310Logo.png", 310), ("StoreLogo.png", 50))
# (output name, source svg, width, background or None)
RENDERS = (("social-preview.png", "social-preview.svg", 1280, None),
           ("readme-banner.png", "banner.svg", 2560, None),
           ("lockup-on-dark.png", "lockup.svg", 1600, "#0B0D12"),
           ("lockup-on-light.png", "lockup-light.svg", 1600, "#F4F5F1"),
           ("lockup.png", "lockup.svg", 1600, None),
           ("lockup-light.png", "lockup-light.svg", 1600, None),
           ("lockup-white.png", "lockup-white.svg", 1600, None),
           ("lockup-black.png", "lockup-black.svg", 1600, None),
           ("lockup-orange.png", "lockup-orange.svg", 1600, None),
           ("mark.png", "mark.svg", 1024, None),
           ("mark-light.png", "mark-light.svg", 1024, None),
           ("mark-white.png", "mark-white.svg", 1024, None),
           ("mark-black.png", "mark-black.svg", 1024, None),
           ("mark-orange.png", "mark-orange.svg", 1024, None),
           ("icon-orange-1024.png", "icon-orange.svg", 1024, None))


def raster(svg, png, width, height=None, bg=None):
    cmd = ["rsvg-convert", "-w", str(width), svg, "-o", png]
    if height:
        cmd += ["-h", str(height)]
    if bg:
        cmd += ["-b", bg]
    subprocess.check_call(cmd)


def source_for(logo, size):
    """The SVG that a given pixel size is drawn from."""
    if size in SMALL_MASTERS:
        return os.path.join(logo, "small", "icon-%d.svg" % size)
    return os.path.join(logo, "icon.svg")


def write_ico(path, pngs):
    """pngs: list of (size, png bytes).  ICO with PNG payloads (Vista and later)."""
    head = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, blobs = b"", b""
    for size, data in pngs:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        blobs += data
    with open(path, "wb") as f:
        f.write(head + entries + blobs)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def main(argv):
    if len(argv) > 3 or "-h" in argv or "--help" in argv:
        sys.exit("usage: make_icons.py [logo folder] [output folder]")
    logo = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.join(HERE, "logo")
    out = os.path.abspath(argv[2]) if len(argv) > 2 else os.path.join(HERE, "build")
    if not shutil.which("rsvg-convert"):
        sys.exit("rsvg-convert not found (brew install librsvg)")
    if not os.path.isfile(os.path.join(logo, "icon.svg")):
        sys.exit("no icon.svg in %s: run branding/build_brand.py first" % logo)
    for sub in ("png", "tauri", "favicon"):
        os.makedirs(os.path.join(out, sub), exist_ok=True)
    cache = {}

    def png(size):
        """Path of the icon at `size` px, rendered once."""
        if size not in cache:
            folder = os.path.join(out, "png") if size in PNG_SIZES else tmp
            cache[size] = os.path.join(folder, "icon-%d.png" % size)
            raster(source_for(logo, size), cache[size], size, size)
        return cache[size]

    with tempfile.TemporaryDirectory() as tmp:
        for s in PNG_SIZES:
            png(s)
        for name, s in TAURI:
            shutil.copyfile(png(s), os.path.join(out, "tauri", name))
        write_ico(os.path.join(out, "icon.ico"), [(s, read(png(s))) for s in ICO_SIZES])
        for s in LINUX_SIZES:
            d = os.path.join(out, "linux", "hicolor", "%dx%d" % (s, s), "apps")
            os.makedirs(d, exist_ok=True)
            shutil.copyfile(png(s), os.path.join(d, "gunkata.png"))

        # Favicon: full-bleed small masters.  48 px is the 24 px master at 2x.
        fav = os.path.join(out, "favicon")
        fav48 = os.path.join(tmp, "fav48.png")
        raster(source_for(logo, 24), fav48, 48, 48)
        write_ico(os.path.join(fav, "favicon.ico"), [(16, read(png(16))), (32, read(png(32))), (48, read(fav48))])
        shutil.copyfile(png(32), os.path.join(fav, "favicon-32.png"))
        shutil.copyfile(os.path.join(logo, "favicon.svg"), os.path.join(fav, "favicon.svg"))

        if shutil.which("iconutil"):
            iconset = os.path.join(tmp, "icon.iconset")
            os.makedirs(iconset)
            for name, s in ICONSET:
                shutil.copyfile(png(s), os.path.join(iconset, name))
            subprocess.check_call(["iconutil", "-c", "icns", iconset, "-o", os.path.join(out, "icon.icns")])
            shutil.copyfile(os.path.join(out, "icon.icns"), os.path.join(out, "tauri", "icon.icns"))
        else:
            print("iconutil not found: skipped icon.icns")
        shutil.copyfile(os.path.join(out, "icon.ico"), os.path.join(out, "tauri", "icon.ico"))

    for name, svg, width, bg in RENDERS:
        raster(os.path.join(logo, svg), os.path.join(out, name), width, bg=bg)

    for root, _, files in sorted(os.walk(out)):
        for name in sorted(files):
            p = os.path.join(root, name)
            print("%8d  %s" % (os.path.getsize(p), os.path.relpath(p, out)))


if __name__ == "__main__":
    main(sys.argv)
