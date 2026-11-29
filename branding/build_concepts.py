#!/usr/bin/env python3
"""Generate the Gunkata logo concepts: SVGs, PNG renders and the contact sheet.

Everything is drawn as polygons (the wordmark included), so the SVGs carry no
fonts and no external references.  Rendering needs `rsvg-convert` and Pillow.

    python3 branding/build_concepts.py
"""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "concepts")

# ---------------------------------------------------------------- palettes --
INK = "#0B0D12"
PAPER = "#F4F5F1"
PALETTES = {
    "cyan": dict(p="#2BE4FF", p2="#14B4DA", p3="#0C86AA", acc="#FF5A24",
                 n="#F3F7FA", n2="#C5D0DA", fog="#18C8F0"),
    "orange": dict(p="#FF5A24", p2="#E03C0E", p3="#B02A08", acc="#2BE4FF",
                   n="#F3F7FA", n2="#D8CFCA", fog="#FF4A1A"),
    # for use on light paper, without the dark tile
    "cyan-light": dict(p="#00A3C9", p2="#0088AB", p3="#006D8C", acc="#F0420C",
                       n=INK, n2="#2B313C", fog="#00A3C9"),
    "orange-light": dict(p="#F0420C", p2="#CC3206", p3="#A32604", acc="#00A3C9",
                         n=INK, n2="#2B313C", fog="#F0420C"),
}


def mono(colour):
    return dict(p=colour, p2=colour, p3=colour, acc=colour, n=colour, n2=colour, fog=colour)


# ---------------------------------------------------------------- geometry --
def limb(p0, w0, p1, w1):
    """Tapered quad along the segment p0-p1."""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    d = math.hypot(dx, dy)
    nx, ny = -dy / d, dx / d
    return [(x0 + nx * w0 / 2, y0 + ny * w0 / 2), (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
            (x1 - nx * w1 / 2, y1 - ny * w1 / 2), (x0 - nx * w0 / 2, y0 - ny * w0 / 2)]


def shift(pts, dx, dy):
    return [(x + dx, y + dy) for x, y in pts]


def mirror_x(pts, cx=512):
    return [(2 * cx - x, y) for x, y in pts]


def skew_x(pts, deg, cy=512):
    k = math.tan(math.radians(deg))
    return [(x + k * (y - cy), y) for x, y in pts]


def bbox(pieces):
    xs = [x for _, pts in pieces for x, _ in pts]
    ys = [y for _, pts in pieces for _, y in pts]
    return min(xs), min(ys), max(xs), max(ys)


# ------------------------------------------------------------------- marks --
# Each mark is a list of (palette key, polygon) drawn on a 1024 canvas whose
# icon tile occupies 100..924.

def mark_g():
    """A - Muzzle G: an octagonal G whose bar and spur are a pistol."""
    S, C = 124, 150
    k = C + 0.4142 * S
    o = 232  # origin of the 560 box
    c = [
        ("p",  [(150, 0), (492, 0), (508.5, S), (k, S)]),                     # top arm
        ("p2", [(150, 0), (k, S), (S, k), (0, 150)]),                         # top-left chamfer
        ("p2", [(0, 150), (S, k), (S, 560 - k), (0, 410)]),                   # left side
        ("p3", [(0, 410), (S, 560 - k), (k, 436), (150, 560)]),               # bottom-left chamfer
        ("p3", [(150, 560), (k, 436), (393.5, 436), (410, 560)]),             # bottom arm
    ]
    pistol = [
        ("n",  [(286, 225), (515.3, 225), (530, 335), (300.7, 335)]),         # slide
        ("n2", [(350, 335), (530, 335), (560, 560), (440, 560), (418.7, 400)]),  # grip + guard
    ]
    beat = [("acc", [(207, 232), (255, 280), (207, 328), (159, 280)])]
    return [(key, shift(pts, o, o)) for key, pts in c + pistol + beat]


def mark_bars():
    """C - Waveform pistol: level-meter bars hanging from one line, then the shot."""
    bw, pitch, top, x0 = 76, 100, 338, 172
    lengths = [380, 356, 214, 150, 122, 150]
    keys = ["p3", "p3", "p2", "p", "p", "p"]
    cut = 22
    out = []
    for i, (ln, key) in enumerate(zip(lengths, keys)):
        x = x0 + i * pitch
        c = cut if i < 2 else 0
        out.append((key, [(x, top), (x + bw, top), (x + bw, top + ln + c), (x, top + ln)]))
    cx, cy, r = x0 + 6 * pitch + 46, top + 68, 50
    out.append(("acc", [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]))
    return [(key, skew_x(pts, -7, 505)) for key, pts in out]


def mark_chevrons():
    """D - Dodge / shot: two opposed chevrons around the beat."""
    h, d, th = 222, 136, 104
    xi = 512 - 34 - d            # inner vertex of the left chevron at mid height
    xo = xi - th
    y = 512
    up = [(xo, y), (xo + d, y - h), (xo + d + th, y - h), (xi, y)]
    dn = [(xo, y), (xi, y), (xo + d + th, y + h), (xo + d, y + h)]
    r = 62
    pieces = [("p", up), ("p2", dn), ("p", mirror_x(up)), ("p2", mirror_x(dn)),
              ("acc", [(512, y - r), (512 + r, y), (512, y + r), (512 - r, y)])]
    return pieces


def mark_kata():
    """B - Kata stance: a faceted figure, one pistol levelled, one raised."""
    P = []
    # legs
    P.append(("p3", limb((560, 590), 84, (672, 700), 60)))
    P.append(("p3", limb((660, 688), 60, (778, 806), 40)))
    P.append(("p3", [(762, 790), (850, 826), (768, 826)]))
    P.append(("p2", limb((484, 590), 86, (368, 676), 66)))
    P.append(("p3", [(338, 640), (412, 690), (377, 806), (335, 806), (330, 690)]))
    P.append(("p3", [(292, 826), (372, 792), (380, 826)]))
    # torso
    P.append(("p",  [(428, 348), (612, 348), (520, 452)]))
    P.append(("p2", [(428, 348), (520, 452), (470, 560)]))
    P.append(("p3", [(612, 348), (574, 560), (520, 452)]))
    P.append(("p2", [(470, 560), (520, 452), (574, 560), (600, 612), (440, 612)]))
    # head
    P.append(("p",  [(520, 208), (566, 236), (560, 298), (520, 322), (482, 298), (474, 236)]))
    # arms
    P.append(("p2", limb((440, 366), 52, (268, 366), 36)))
    P.append(("p2", limb((602, 366), 52, (706, 404), 42)))
    P.append(("p",  limb((706, 404), 40, (716, 292), 34)))
    # pistols
    P.append(("n",  [(160, 344), (278, 344), (278, 376), (160, 376)]))
    P.append(("n",  [(238, 376), (278, 376), (284, 420), (250, 420)]))
    P.append(("n",  [(700, 170), (732, 170), (732, 296), (700, 296)]))
    P.append(("n",  [(732, 256), (776, 262), (772, 294), (732, 294)]))
    f = 0.92
    return [(key, [(512 + (x - 505) * f, 512 + (y - 498) * f) for x, y in pts]) for key, pts in P]


# ---------------------------------------------------------------- wordmark --
def wordmark():
    """GUNKATA as polygons, cap height 100.  Returns (list of rings per letter, width)."""
    H, s, c = 100.0, 18.0, 14.0
    k = c + 0.4142 * s

    def G():
        W = 80
        return W, [[(c, 0), (W, 0), (W, s), (k, s), (s, k), (s, H - k), (k, H - s), (W - s, H - s),
                    (W - s, 59), (W * 0.5, 59), (W * 0.5, 41), (W, 41), (W, H - c), (W - c, H),
                    (c, H), (0, H - c), (0, c)]]

    def U():
        W = 78
        return W, [[(0, 0), (s, 0), (s, H - k), (k, H - s), (W - k, H - s), (W - s, H - k), (W - s, 0),
                    (W, 0), (W, H - c), (W - c, H), (c, H), (0, H - c)]]

    def N():
        W, t = 80, 21
        yu = H * (W - s - t) / (W - t)
        yl = H * s / (W - t)
        return W, [[(0, H), (0, 0), (t, 0), (W - s, yu), (W - s, 0), (W, 0), (W, H), (W - t, H),
                    (s, yl), (s, H)]]

    def K():
        W = 80
        return W, [[(0, 0), (s, 0), (s, 38.5), (53, 0), (78, 0), (38.9, 43), (80, 100), (57.5, 100),
                    (26.4, 56.8), (s, 66), (s, 100), (0, 100)]]

    def A():
        W, a, t = 88, 5, 20
        xa = W / 2 - a
        xin = lambda y: t + xa * (1 - y / H)
        yt, yb = 66, 82
        apex = H * (1 - (W / 2 - t) / xa)
        outer = [(0, H), (xa, 0), (W - xa, 0), (W, H), (W - t, H), (W - xin(yb), yb), (xin(yb), yb), (t, H)]
        hole = [(xin(yt), yt), (W - xin(yt), yt), (W / 2, apex)]
        return W, [outer, hole]

    def T():
        W = 76
        return W, [[(0, 0), (W, 0), (W, s), (W / 2 + s / 2, s), (W / 2 + s / 2, H), (W / 2 - s / 2, H),
                    (W / 2 - s / 2, s), (0, s)]]

    track = 21
    kern = {"KA": -9, "AT": -15, "TA": -15, "GU": 1, "NK": 1}
    word = "GUNKATA"
    glyph = dict(G=G, U=U, N=N, K=K, A=A, T=T)
    x, letters = 0.0, []
    for i, ch in enumerate(word):
        W, rings = glyph[ch]()
        letters.append([shift(r, x, 0) for r in rings])
        x += W
        if i < len(word) - 1:
            x += track + kern.get(word[i:i + 2], 0)
    return letters, x


# --------------------------------------------------------------------- svg --
def fmt(v):
    return ("%.1f" % v).rstrip("0").rstrip(".")


def poly(pts, fill, seam=1.2):
    d = " ".join("%s,%s" % (fmt(x), fmt(y)) for x, y in pts)
    return '<polygon points="%s" fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round"/>' % (d, fill, fill, seam)


def pieces_svg(pieces, pal):
    return "\n    ".join(poly(pts, pal[key]) for key, pts in pieces)


def squircle(cx=512, cy=512, a=412, n=5.0, steps=360):
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ct, st = math.cos(t), math.sin(t)
        x = cx + a * math.copysign(abs(ct) ** (2 / n), ct)
        y = cy + a * math.copysign(abs(st) ** (2 / n), st)
        pts.append("%s,%s" % (fmt(x), fmt(y)))
    return "M" + " L".join(pts) + "Z"


SVG_HEAD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" width="%s" height="%s">'


def icon_svg(pieces, pal, title):
    tile = squircle()
    return "\n".join([
        SVG_HEAD % (1024, 1024, 1024, 1024),
        "  <title>%s</title>" % title,
        "  <defs>",
        '    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">',
        '      <stop offset="0" stop-color="#1A1F2B"/><stop offset="1" stop-color="#07080C"/>',
        "    </linearGradient>",
        '    <radialGradient id="fog" cx="512" cy="980" r="620" gradientUnits="userSpaceOnUse">',
        '      <stop offset="0" stop-color="%s" stop-opacity="0.34"/><stop offset="1" stop-color="%s" stop-opacity="0"/>' % (pal["fog"], pal["fog"]),
        "    </radialGradient>",
        '    <clipPath id="tile"><path d="%s"/></clipPath>' % tile,
        '    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="26"/></filter>',
        "  </defs>",
        '  <path d="%s" fill="url(#bg)"/>' % tile,
        '  <g clip-path="url(#tile)">',
        '    <rect x="100" y="100" width="824" height="824" fill="url(#fog)"/>',
        '    <g filter="url(#glow)" opacity="0.42">',
        "    " + pieces_svg(pieces, pal),
        "    </g>",
        "  </g>",
        '  <path d="%s" fill="none" stroke="#FFFFFF" stroke-opacity="0.07" stroke-width="3"/>' % tile,
        "  <g>",
        "    " + pieces_svg(pieces, pal),
        "  </g>",
        "</svg>", ""])


def mark_svg(pieces, pal, title):
    return "\n".join([SVG_HEAD % (1024, 1024, 1024, 1024), "  <title>%s</title>" % title,
                      "  <g>", "    " + pieces_svg(pieces, pal), "  </g>", "</svg>", ""])


def lockup_svg(pieces, pal, ink, title, mark_h=236, cap=112, gap=64, pad=42):
    x0, y0, x1, y1 = bbox(pieces)
    sc = mark_h / (y1 - y0)
    mw = (x1 - x0) * sc
    letters, ww = wordmark()
    ws = cap / 100.0
    Hh = mark_h + 2 * pad
    Wd = pad + mw + gap + ww * ws + pad
    out = [SVG_HEAD % (fmt(Wd), fmt(Hh), fmt(Wd), fmt(Hh)), "  <title>%s</title>" % title]
    out.append('  <g transform="translate(%s %s) scale(%s) translate(%s %s)">' % (fmt(pad), fmt(pad), "%.5f" % sc, fmt(-x0), fmt(-y0)))
    out.append("    " + pieces_svg(pieces, pal))
    out.append("  </g>")
    out.append('  <g transform="translate(%s %s) scale(%s)" fill="%s" fill-rule="evenodd">' % (fmt(pad + mw + gap), fmt((Hh - cap) / 2), "%.5f" % ws, ink))
    for rings in letters:
        d = " ".join("M" + " L".join("%s,%s" % (fmt(x), fmt(y)) for x, y in r) + "Z" for r in rings)
        out.append('    <path d="%s"/>' % d)
    out.append("  </g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ render --
def render(svg, png, width=None, height=None, bg=None):
    cmd = ["rsvg-convert", svg, "-o", png]
    if width:
        cmd += ["-w", str(width)]
    if height:
        cmd += ["-h", str(height)]
    if bg:
        cmd += ["-b", bg]
    subprocess.check_call(cmd)


# (folder, letter, title, mark function, primary colourway)
CONCEPTS = [
    ("a-muzzle-g", "A", "Muzzle G", mark_g, "cyan"),
    ("b-kata-stance", "B", "Kata Stance", mark_kata, "orange"),
    ("c-waveform-pistol", "C", "Waveform Pistol", mark_bars, "cyan"),
    ("d-dodge-shot", "D", "Dodge Shot", mark_chevrons, "cyan"),
]


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def build(only=None):
    for folder, letter, title, fn, way in CONCEPTS:
        if only and letter not in only:
            continue
        d = os.path.join(OUT, folder)
        os.makedirs(d, exist_ok=True)
        pieces = fn()
        alt = "orange" if way == "cyan" else "cyan"
        name = "Gunkata - %s" % title
        write(os.path.join(d, "icon.svg"), icon_svg(pieces, PALETTES[way], name))
        write(os.path.join(d, "icon-alt.svg"), icon_svg(pieces, PALETTES[alt], name))
        write(os.path.join(d, "lockup.svg"), lockup_svg(pieces, PALETTES[way], PALETTES[way]["n"], name))
        write(os.path.join(d, "lockup-light.svg"), lockup_svg(pieces, PALETTES[way + "-light"], INK, name))
        write(os.path.join(d, "mono-white.svg"), mark_svg(pieces, mono("#FFFFFF"), name))
        write(os.path.join(d, "mono-black.svg"), mark_svg(pieces, mono("#000000"), name))
        write(os.path.join(d, "lockup-mono-white.svg"), lockup_svg(pieces, mono("#FFFFFF"), "#FFFFFF", name))
        write(os.path.join(d, "lockup-mono-black.svg"), lockup_svg(pieces, mono("#000000"), "#000000", name))
        for size in (1024, 128, 32, 16):
            render(os.path.join(d, "icon.svg"), os.path.join(d, "icon-%d.png" % size), width=size)
        render(os.path.join(d, "icon-alt.svg"), os.path.join(d, "icon-alt-1024.png"), width=1024)
        render(os.path.join(d, "lockup.svg"), os.path.join(d, "lockup.png"), height=320, bg=INK)
        render(os.path.join(d, "lockup-light.svg"), os.path.join(d, "lockup-light.png"), height=320, bg=PAPER)
        print("built", folder)


# ----------------------------------------------------------- contact sheet --
def contact_sheet(path, only=None):
    from PIL import Image, ImageDraw, ImageFont

    def font(size, bold=False):
        for cand, idx in (("/System/Library/Fonts/HelveticaNeue.ttc", 1 if bold else 0),
                          ("/System/Library/Fonts/Helvetica.ttc", 1 if bold else 0)):
            try:
                return ImageFont.truetype(cand, size, index=idx)
            except Exception:
                pass
        return ImageFont.load_default()

    chosen = [c for c in CONCEPTS if not only or c[1] in only]
    CW, PH, M = 760, 1010, 40
    head = 110
    sheet = Image.new("RGB", (CW * len(chosen), head + PH * 2), INK)
    dr = ImageDraw.Draw(sheet)
    dr.text((M, 30), "GUNKATA  logo and app-icon concepts", font=font(40, True), fill="#F3F7FA")
    dr.text((M, 78), "Top: on dark.  Bottom: on light.  Small sizes are shown at actual pixels and enlarged 8x (nearest neighbour).",
            font=font(19), fill="#8D97A5")

    def rsvg_img(svg, **kw):
        tmp = os.path.join(OUT, ".tmp.png")
        render(svg, tmp, **kw)
        im = Image.open(tmp).convert("RGBA")
        im.load()
        os.remove(tmp)
        return im

    for ci, (folder, letter, title, fn, way) in enumerate(chosen):
        d = os.path.join(OUT, folder)
        for pi, (bgc, fg, sub, lock, monof) in enumerate((
                (INK, "#F3F7FA", "#8D97A5", "lockup.svg", "lockup-mono-white.svg"),
                (PAPER, INK, "#5B6470", "lockup-light.svg", "lockup-mono-black.svg"))):
            ox, oy = ci * CW, head + pi * PH
            panel = Image.new("RGBA", (CW, PH), bgc)
            pd = ImageDraw.Draw(panel)
            pd.text((M, 26), "%s  %s" % (letter, title), font=font(34, True), fill=fg)
            big = rsvg_img(os.path.join(d, "icon.svg"), width=420)
            panel.alpha_composite(big, (M - 30, 70))
            altim = rsvg_img(os.path.join(d, "icon-alt.svg"), width=200)
            panel.alpha_composite(altim, (470, 86))
            pd.text((486, 282), "alternate colourway", font=font(16), fill=sub)
            # actual-pixel sizes
            x = 486
            for size in (128, 32, 16):
                im = Image.open(os.path.join(d, "icon-%d.png" % size)).convert("RGBA")
                panel.alpha_composite(im, (x, 330 + (128 - size)))
                pd.text((x, 464), str(size), font=font(15), fill=sub)
                x += size + 18
            # enlarged
            y = 520
            pd.text((M, y), "32 px and 16 px, enlarged 8x", font=font(16), fill=sub)
            im32 = Image.open(os.path.join(d, "icon-32.png")).convert("RGBA").resize((256, 256), Image.NEAREST)
            im16 = Image.open(os.path.join(d, "icon-16.png")).convert("RGBA").resize((128, 128), Image.NEAREST)
            panel.alpha_composite(im32, (M, y + 28))
            panel.alpha_composite(im16, (M + 256 + 30, y + 28 + 128))
            mono_mark = rsvg_img(os.path.join(d, "mono-white.svg" if pi == 0 else "mono-black.svg"), width=210)
            panel.alpha_composite(mono_mark, (M + 256 + 30 + 128 + 40, y + 28 + 30))
            pd.text((M + 256 + 30 + 128 + 80, y + 28 + 236), "one colour", font=font(16), fill=sub)
            # lockups
            lw = CW - 2 * M
            lk = rsvg_img(os.path.join(d, lock), width=lw)
            if lk.height > 150:
                lk = rsvg_img(os.path.join(d, lock), height=150)
            panel.alpha_composite(lk, (M - 10, 822))
            sheet.paste(panel.convert("RGB"), (ox, oy))
        dr.line([(ci * CW, head), (ci * CW, head + 2 * PH)], fill="#2A303B", width=1)
    sheet.save(path)
    print("contact sheet", path, sheet.size)


if __name__ == "__main__":
    only = set(sys.argv[1:]) or None
    build(only)
    contact_sheet(os.path.join(HERE, "contact-sheet.png"), only)
