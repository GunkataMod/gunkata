#!/usr/bin/env python3
"""Compose branding/final-sheet.png from branding/logo/ and branding/build/.

    python3 branding/final_sheet.py

Needs rsvg-convert and Pillow.  Run build_brand.py and make_icons.py first.
"""
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(HERE, "logo")
BUILD = os.path.join(HERE, "build")
ORIGINAL = os.path.join(HERE, "concepts", "a-muzzle-g", "icon.svg")
INK, PAPER, PANEL, RULE = "#0B0D12", "#F4F5F1", "#12151C", "#2A303B"
TEXT, SUB = "#F3F7FA", "#8D97A5"


def font(size, bold=False):
    for cand in ("/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(cand, size, index=1 if bold else 0)
        except Exception:
            pass
    return ImageFont.load_default()


def svg(path, width=None, height=None):
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "r.png")
        cmd = ["rsvg-convert", path, "-o", out]
        if width:
            cmd += ["-w", str(width)]
        if height:
            cmd += ["-h", str(height)]
        subprocess.check_call(cmd)
        im = Image.open(out).convert("RGBA")
        im.load()
    return im


def logo(name, **kw):
    return svg(os.path.join(LOGO, name), **kw)


def png(name):
    return Image.open(os.path.join(BUILD, name)).convert("RGBA")


def up(im, k=8):
    return im.resize((im.width * k, im.height * k), Image.NEAREST)


def main():
    W, M = 2400, 60
    sheet = Image.new("RGBA", (W, 4000), INK)
    d = ImageDraw.Draw(sheet)

    def label(x, y, text, size=20, fill=SUB, bold=False):
        d.text((x, y), text, font=font(size, bold), fill=fill)

    def section(y, text):
        d.line([(M, y), (W - M, y)], fill=RULE, width=1)
        label(M, y + 16, text, 24, TEXT, True)
        return y + 64

    def panel(x, y, w, h, colour):
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=colour)

    label(M, 44, "GUNKATA  identity: the refined Muzzle G", 44, TEXT, True)
    label(M, 104, "Desktop renders. Small sizes are shown at actual pixels and enlarged 8x (nearest neighbour).", 22)

    # ---- the mark, large; before and after
    y = section(160, "App icon (primary) and what changed from concept A")
    sheet.alpha_composite(logo("icon.svg", width=760), (M - 40, y - 30))
    bx = 860
    before, after = svg(ORIGINAL, width=420), logo("icon.svg", width=420)
    sheet.alpha_composite(before, (bx, y - 10))
    sheet.alpha_composite(after, (bx + 440, y - 10))
    label(bx + 44, y + 400, "before: concept A as chosen")
    label(bx + 484, y + 400, "after: refined")
    notes = ["One stroke weight for the whole G (120 of 560); pistol slide 96, grip 102.",
             "Grip narrower, with a cut heel: less mass at lower right.",
             "Light from 11 o'clock: upper-left cut joins the lit top arm, lower-left cut the shadow.",
             "Longer barrel; beat diamond centred between the G's stroke and the muzzle.",
             "Placed by visual weight, not bounding box: up and left of the old position."]
    for i, line in enumerate(notes):
        label(bx + 44, y + 450 + i * 32, line, 21, "#C5D0DA")
    sx = bx + 900
    label(sx, y, "actual pixels")
    yy = y + 40
    for s in (256, 128, 64, 48):
        sheet.alpha_composite(png("png/icon-%d.png" % s), (sx, yy))
        label(sx + s + 16, yy + s // 2 - 12, str(s))
        yy += s + 24
    y += 740

    # ---- small sizes
    y = section(y, "Small sizes: hand-drawn masters (used) against the large art scaled down (not used)")
    x = M
    for n in (32, 24, 16):
        master = png("png/icon-%d.png" % n)
        scaled = logo("icon.svg", width=n, height=n)
        sheet.alpha_composite(up(master), (x, y + 40))
        sheet.alpha_composite(up(scaled), (x + n * 8 + 30, y + 40))
        label(x, y, "%d px master" % n, 20, TEXT)
        label(x + n * 8 + 30, y, "%d px scaled" % n)
        # actual pixels, on dark and on light
        ay = y + 40 + n * 8 + 20
        panel(x, ay, n * 8, 56, PANEL)
        panel(x + n * 8 + 30, ay, n * 8, 56, PAPER)
        for px, im in ((x + 14, master), (x + 14 + n + 16, scaled)):
            sheet.alpha_composite(im, (px, ay + (56 - n) // 2))
        for px, im in ((x + n * 8 + 44, master), (x + n * 8 + 44 + n + 16, scaled)):
            sheet.alpha_composite(im, (px, ay + (56 - n) // 2))
        x += 2 * n * 8 + 30 + 70
    label(x - 20, y + 60, "Under each pair: master then", 20)
    label(x - 20, y + 88, "scaled, at actual pixels,", 20)
    label(x - 20, y + 116, "on dark and on light.", 20)
    y += 40 + 256 + 20 + 56 + 50

    # ---- lockups
    y = section(y, "Lockups: the wordmark's cap height is the G's counter")
    half = (W - 2 * M - 40) // 2
    panel(M, y, half, 330, PANEL)
    panel(M + half + 40, y, half, 330, PAPER)
    lk = logo("lockup.svg", width=half - 80)
    sheet.alpha_composite(lk, (M + 40, y + (330 - lk.height) // 2))
    lk = logo("lockup-light.svg", width=half - 80)
    sheet.alpha_composite(lk, (M + half + 80, y + (330 - lk.height) // 2))
    y += 330 + 40

    # ---- one colour, marks, alternate colourway
    y = section(y, "One colour, the mark without its tile, and the red-orange alternate")
    q = (W - 2 * M - 3 * 30) // 4
    cells = ((PANEL, "lockup-white.svg", "mark-white.svg"), (PAPER, "lockup-black.svg", "mark-black.svg"),
             (PANEL, None, "mark.svg"), (PAPER, None, "mark-light.svg"))
    for i, (bg, lock, mark) in enumerate(cells):
        x = M + i * (q + 30)
        panel(x, y, q, 300, bg)
        if lock:
            mk = logo(mark, height=150)
            sheet.alpha_composite(mk, (x + 20, y + 14))
            lk = logo(lock, width=q - 190)
            sheet.alpha_composite(lk, (x + 170, y + 174))
        else:
            mk = logo(mark, height=250)
            sheet.alpha_composite(mk, (x + (q - mk.width) // 2, y + 25))
    y += 300 + 30
    panel(M, y, W - 2 * M, 300, PANEL)
    sheet.alpha_composite(logo("icon-orange.svg", width=300), (M + 10, y))
    x = M + 330
    for s in (128, 64):
        sheet.alpha_composite(logo("icon-orange.svg", width=s), (x, y + 150 - s // 2))
        x += s + 24
    for n in (32, 16):
        sheet.alpha_composite(logo("small/icon-orange-%d.svg" % n, width=n), (x, y + 150 - n // 2))
        x += n + 24
    lk = logo("lockup-orange.svg", width=900)
    sheet.alpha_composite(lk, (x + 60, y + (300 - lk.height) // 2))
    mk = logo("mark-orange-light.svg", height=220)
    panel(W - M - 300, y, 300, 300, PAPER)
    sheet.alpha_composite(mk, (W - M - 150 - mk.width // 2, y + 40))
    y += 300 + 40

    # ---- banner and social preview
    y = section(y, "README banner (2560 x 640, shown at half size)")
    banner = png("readme-banner.png").resize((W - 2 * M, (W - 2 * M) // 4), Image.LANCZOS)
    sheet.alpha_composite(banner, (M, y))
    y += banner.height + 40
    y = section(y, "Social preview (1280 x 640, actual pixels)")
    social = png("social-preview.png")
    sheet.alpha_composite(social, (M, y))
    d.rectangle([M, y, M + social.width - 1, y + social.height - 1], outline=RULE)
    fx = M + 1280 + 60
    label(fx, y, "Favicon", 22, TEXT, True)
    sheet.alpha_composite(up(png("favicon/favicon-32.png"), 4), (fx, y + 44))
    sheet.alpha_composite(png("favicon/favicon-32.png"), (fx + 150, y + 44))
    sheet.alpha_composite(png("png/icon-16.png"), (fx + 200, y + 44))
    label(fx, y + 200, "Colours", 22, TEXT, True)
    swatches = (("#2BE4FF", "cyan"), ("#14B4DA", "cyan side"), ("#0C86AA", "cyan shadow"), ("#FF5A24", "beat"),
                ("#F3F7FA", "bone"), ("#C5D0DA", "bone shade"), ("#12161F", "tile"), ("#0B0D12", "ink"),
                ("#00A3C9", "cyan on light"), ("#F0420C", "beat on light"))
    for i, (hexa, name) in enumerate(swatches):
        cx, cy = fx + (i % 2) * 480, y + 244 + (i // 2) * 76
        d.rectangle([cx, cy, cx + 60, cy + 60], fill=hexa, outline=RULE)
        label(cx + 76, cy + 4, hexa, 22, TEXT)
        label(cx + 76, cy + 32, name, 18)
    y += 640 + M

    out = os.path.join(HERE, "final-sheet.png")
    sheet.crop((0, 0, W, y)).convert("RGB").save(out, optimize=True)
    print("final sheet", out, (W, y))


if __name__ == "__main__":
    main()
