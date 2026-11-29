#!/usr/bin/env python3
"""Source of the Gunkata identity: the refined Muzzle G mark, the wordmark,
the lockups, the small-size masters, the banner and the social preview.

    python3 branding/build_brand.py            # writes branding/logo/*.svg
    python3 branding/make_icons.py             # rasterises them into branding/build/
    python3 branding/build_brand.py --sheet    # also writes branding/final-sheet.png

Everything is polygons, so the SVGs carry no fonts and no external files.
Writing the SVGs needs only Python.  The sheet needs rsvg-convert and Pillow
and expects make_icons.py to have run.
"""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(HERE, "logo")
BUILD = os.path.join(HERE, "build")
sys.path.insert(0, HERE)

# ----------------------------------------------------------------- colours --
INK = "#0B0D12"
PAPER = "#F4F5F1"
TILE_TOP, TILE_BOTTOM, TILE_FLAT = "#1A1F2B", "#07080C", "#12161F"
PALETTES = {
    # p / p2 / p3: lit, side and shadow facets.  n / n2: pistol slide and grip.
    "cyan": dict(p="#2BE4FF", p2="#14B4DA", p3="#0C86AA", acc="#FF5A24",
                 n="#F3F7FA", n2="#C5D0DA", fog="#18C8F0"),
    "orange": dict(p="#FF6A36", p2="#EE4614", p3="#B92D08", acc="#2BE4FF",
                   n="#F3F7FA", n2="#D8CFCA", fog="#FF4A1A"),
    "cyan-light": dict(p="#00A3C9", p2="#0088AB", p3="#006D8C", acc="#F0420C",
                       n=INK, n2="#2B313C", fog="#00A3C9"),
    "orange-light": dict(p="#F0420C", p2="#CC3206", p3="#A32604", acc="#00A3C9",
                         n=INK, n2="#2B313C", fog="#F0420C"),
}


def mono(colour):
    return dict(p=colour, p2=colour, p3=colour, acc=colour, n=colour, n2=colour, fog=colour)


# -------------------------------------------------------------------- mark --
# The mark is drawn in its own box: 560 units tall, origin at the top left of
# the G.  All right-hand terminals lie on one leaning line, x = XR + LEAN * y.
MARK_H = 560.0
STROKE = 120.0      # the G's stroke, everywhere
CHAMFER = 150.0     # outer corner cut
LEAN = 0.10
XR = 496.0
SLIDE_Y0, SLIDE_Y1 = 232.0, 328.0   # pistol slide (the G's bar)
MUZZLE = 272.0
GRIP_W = 102.0
WEB = 64.0          # the trigger-guard web between slide and grip
GAP = 30.0          # slot between the C and the grip
HEEL = 30.0         # cut at the grip's heel
BEAT_R = 46.0


def mark_pieces(flat=False):
    """List of (palette key, polygon) in mark units.

    flat=True merges the facets: one polygon for the C and one for the pistol,
    for the one-colour versions (no seams to show through).
    """
    H, S, C = MARK_H, STROKE, CHAMFER
    k = C + 0.4142 * S                      # inner corner cut that keeps the stroke constant
    xr = lambda y: XR + LEAN * y            # the leaning terminal line
    front = lambda y: xr(y) - GRIP_W        # front of the grip
    y0, y1 = SLIDE_Y0, SLIDE_Y1
    c_shape = [
        # lit: top arm and the upper-left cut (light from 11 o'clock)
        ("p", [(0, C), (C, 0), (xr(0), 0), (xr(S), S), (k, S), (S, k)]),
        # side
        ("p2", [(0, C), (S, k), (S, H - k), (0, H - C)]),
        # shadow: lower-left cut and bottom arm
        ("p3", [(0, H - C), (S, H - k), (k, H - S), (front(H - S) - GAP, H - S),
                (front(H) - GAP, H), (C, H)]),
    ]
    muzzle = lambda y: MUZZLE + LEAN * (y - y0)
    pistol = [
        ("n", [(muzzle(y0), y0), (xr(y0), y0), (xr(y1), y1), (muzzle(y1), y1)]),
        ("n2", [(front(y1) - WEB, y1), (xr(y1), y1), (xr(H - HEEL), H - HEEL), (xr(H) - HEEL, H),
                (front(H), H), (front(y1 + WEB), y1 + WEB)]),
    ]
    if flat:
        c_shape = [("p", [(0, C), (C, 0), (xr(0), 0), (xr(S), S), (k, S), (S, k), (S, H - k), (k, H - S),
                          (front(H - S) - GAP, H - S), (front(H) - GAP, H), (C, H), (0, H - C)])]
        pistol = [("n", [(muzzle(y0), y0), (xr(y0), y0), (xr(H - HEEL), H - HEEL), (xr(H) - HEEL, H),
                         (front(H), H), (front(y1 + WEB), y1 + WEB), (front(y1) - WEB, y1), (muzzle(y1), y1)])]
    cy = (y0 + y1) / 2
    cx = (S + muzzle(cy)) / 2
    beat = [("acc", [(cx, cy - BEAT_R), (cx + BEAT_R, cy), (cx, cy + BEAT_R), (cx - BEAT_R, cy)])]
    return c_shape + pistol + beat


def area_centroid(pts):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        f = x0 * y1 - x1 * y0
        a += f
        cx += (x0 + x1) * f
        cy += (y0 + y1) * f
    a /= 2
    return abs(a), cx / (6 * a), cy / (6 * a)


# How strongly each tone pulls the eye on the dark tile.
WEIGHT = dict(p=1.0, p2=0.78, p3=0.55, n=1.1, n2=0.9, acc=0.9)


def visual_centre(pieces):
    sw = sx = sy = 0.0
    for key, pts in pieces:
        a, cx, cy = area_centroid(pts)
        w = a * WEIGHT[key]
        sw, sx, sy = sw + w, sx + cx * w, sy + cy * w
    return sx / sw, sy / sw


def bbox(pieces):
    xs = [x for _, pts in pieces for x, _ in pts]
    ys = [y for _, pts in pieces for _, y in pts]
    return min(xs), min(ys), max(xs), max(ys)


def place(pieces, scale, dx, dy):
    return [(key, [(x * scale + dx, y * scale + dy) for x, y in pts]) for key, pts in pieces]


ICON_SCALE = 0.96   # mark height on the 1024 canvas: 538 of the 824 tile


def icon_pieces():
    """The mark on the 1024 canvas, its visual centre (not its box) on the tile centre."""
    pieces = mark_pieces()
    vx, vy = visual_centre(pieces)
    x0, y0, x1, y1 = bbox(pieces)
    # Halfway between the box centre and the weighted centre: the eye reads both.
    tx = ((x0 + x1) / 2 + vx) / 2
    ty = ((y0 + y1) / 2 + vy) / 2
    return place(pieces, ICON_SCALE, 512 - tx * ICON_SCALE, 512 - ty * ICON_SCALE)


# ---------------------------------------------------------------- lettering --
CAP = 100.0


def glyphs(s=18.0, c=20.0):
    """Angular capitals on a 100-unit cap height: stem s, 45-degree corner cut c.

    The cut is to the stem what the mark's cut is to its stroke (about 1.2).
    Returns {letter: (advance width, [rings])}.
    """
    H = CAP
    k = c + 0.4142 * s          # inner cut for a constant stroke
    ki = max(k - s, 0.0)
    m0, m1 = (H - s) / 2, (H + s) / 2   # the middle bar
    g = {}

    W = 80
    g["G"] = (W, [[(c, 0), (W - 3, 0), (W - 3, s), (k, s), (s, k), (s, H - k), (k, H - s), (W - k, H - s),
                   (W - s, H - k), (W - s, m1), (W * 0.5, m1), (W * 0.5, m0), (W, m0), (W, H - c),
                   (W - c, H), (c, H), (0, H - c), (0, c)]])
    W = 80
    g["U"] = (W, [[(0, 0), (s, 0), (s, H - k), (k, H - s), (W - k, H - s), (W - s, H - k), (W - s, 0),
                   (W, 0), (W, H - c), (W - c, H), (c, H), (0, H - c)]])
    W, t = 82, 21
    yu = H * (W - s - t) / (W - t)
    yl = H * s / (W - t)
    g["N"] = (W, [[(0, H), (0, 0), (t, 0), (W - s, yu), (W - s, 0), (W, 0), (W, H), (W - t, H),
                   (s, yl), (s, H)]])
    W = 80
    g["K"] = (W, [[(0, 0), (s, 0), (s, 40), (54, 0), (78, 0), (38.5, 44), (W, H), (57, H),
                   (25.5, 57.5), (s, 66), (s, H), (0, H)]])
    W, a, t = 88, 6, 20
    xa = W / 2 - a
    xin = lambda y: t + xa * (1 - y / H)
    yt, yb = 64, 81
    apex = H * (1 - (W / 2 - t) / xa)
    g["A"] = (W, [[(0, H), (xa, 0), (W - xa, 0), (W, H), (W - t, H), (W - xin(yb), yb), (xin(yb), yb), (t, H)],
                  [(xin(yt), yt), (W - xin(yt), yt), (W / 2, apex)]])
    W = 78
    g["T"] = (W, [[(0, 0), (W, 0), (W, s), (W / 2 + s / 2, s), (W / 2 + s / 2, H), (W / 2 - s / 2, H),
                   (W / 2 - s / 2, s), (0, s)]])
    # -- the rest of the tagline alphabet
    W = 64
    g["L"] = (W, [[(0, 0), (s, 0), (s, H - s), (W, H - s), (W, H), (0, H)]])
    W = 68
    g["E"] = (W, [[(0, 0), (W, 0), (W, s), (s, s), (s, m0), (W - 8, m0), (W - 8, m1), (s, m1),
                   (s, H - s), (W, H - s), (W, H), (0, H)]])
    W, a, t = 88, 6, 20
    xa = W / 2 - a
    g["V"] = (W, [[(0, 0), (t, 0), (W / 2, H * (W / 2 - t) / xa), (W - t, 0), (W, 0), (W / 2 + a, H), (W / 2 - a, H)]])
    W = 76
    g["S"] = (W, [[(c, 0), (W - 3, 0), (W - 3, s), (k, s), (s, k), (s, m0 - ki), (s + ki, m0), (W - c, m0),
                   (W, m0 + c), (W, H - c), (W - c, H), (3, H), (3, H - s), (W - k, H - s), (W - s, H - k),
                   (W - s, m1 + ki), (W - s - ki, m1), (c, m1), (0, m1 - c), (0, c)]])
    W = 72
    g["C"] = (W, [[(c, 0), (W, 0), (W, s), (k, s), (s, k), (s, H - k), (k, H - s), (W, H - s), (W, H),
                   (c, H), (0, H - c), (0, c)]])
    W = 80
    g["H"] = (W, [[(0, 0), (s, 0), (s, m0), (W - s, m0), (W - s, 0), (W, 0), (W, H), (W - s, H),
                   (W - s, m1), (s, m1), (s, H), (0, H)]])
    W = 82
    g["O"] = (W, [[(c, 0), (W - c, 0), (W, c), (W, H - c), (W - c, H), (c, H), (0, H - c), (0, c)],
                  [(k, s), (W - k, s), (W - s, k), (W - s, H - k), (W - k, H - s), (k, H - s), (s, H - k), (s, k)]])
    W = 80
    g["D"] = (W, [[(0, 0), (W - c, 0), (W, c), (W, H - c), (W - c, H), (0, H)],
                  [(s, s), (W - k, s), (W - s, k), (W - s, H - k), (W - k, H - s), (s, H - s)]])
    W, b0, b1 = 76, 44, 62
    g["P"] = (W, [[(0, 0), (W - c, 0), (W, c), (W, b1 - c), (W - c, b1), (s, b1), (s, H), (0, H)],
                  [(s, s), (W - k, s), (W - s, k), (W - s, b0 - ki), (W - s - ki, b0), (s, b0)]])
    g["R"] = (W, [[(0, 0), (W - c, 0), (W, c), (W, b1 - c), (W - c, b1), (50, b1), (W + 2, H), (W - 21, H),
                   (27, b1), (s, b1), (s, H), (0, H)],
                  [(s, s), (W - k, s), (W - s, k), (W - s, b0 - ki), (W - s - ki, b0), (s, b0)]])
    W = 78
    g["B"] = (W, [[(0, 0), (W - c - 4, 0), (W - 4, c), (W - 4, m0 - 2), (W - 4 + 4, m0 + 4), (W, H - c), (W - c, H), (0, H)],
                  [(s, s), (W - k - 4, s), (W - s - 4, k), (W - s - 4, m0), (s, m0)],
                  [(s, m1), (W - s - 2, m1), (W - s, m1 + 4), (W - s, H - k), (W - k, H - s), (s, H - s)]])
    return g


KERN = {"KA": -11, "AT": -17, "TA": -17, "GU": 0, "UN": 1, "NK": 1,
        "LE": -1, "EV": -4, "VE": -6, "EL": 0, "LS": -3, "RA": -4, "AP": -3, "PH": 0, "TO": -5, "OT": -5,
        "TH": -2, "EA": -4, "RE": -2, "OG": -1, "GR": 0, "HO": -1, "OR": -1, "ED": 0, "BE": -1, "CH": -1,
        "HE": 0}


def set_text(text, track=21.0, s=18.0, c=20.0, space=46.0):
    """Lay a line out.  Returns ([rings], width) in 100-unit cap-height space."""
    table = glyphs(s, c)
    x, rings = 0.0, []
    for i, ch in enumerate(text):
        if ch == " ":
            x += space
            continue
        W, rs = table[ch]
        rings.append([[(px + x, py) for px, py in r] for r in rs])
        x += W
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if nxt and nxt != " ":
            x += track + KERN.get(ch + nxt, 0)
    return rings, x


# --------------------------------------------------------------------- svg --
def fmt(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


def poly(pts, fill, seam=1.0):
    d = " ".join("%s,%s" % (fmt(x), fmt(y)) for x, y in pts)
    if seam:
        return '<polygon points="%s" fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round"/>' % (d, fill, fill, seam)
    return '<polygon points="%s" fill="%s"/>' % (d, fill)


def pieces_svg(pieces, pal, seam=1.0, indent="    "):
    return ("\n" + indent).join(poly(pts, pal[key], seam) for key, pts in pieces)


def text_svg(rings, fill, x, y, scale, indent="  "):
    out = ['%s<g transform="translate(%s %s) scale(%s)" fill="%s" fill-rule="evenodd">' % (indent, fmt(x), fmt(y), "%.5f" % scale, fill)]
    for letter in rings:
        d = " ".join("M" + " L".join("%s,%s" % (fmt(px), fmt(py)) for px, py in r) + "Z" for r in letter)
        out.append('%s  <path d="%s"/>' % (indent, d))
    out.append("%s</g>" % indent)
    return "\n".join(out)


def squircle(cx=512, cy=512, a=412, n=5.0, steps=360):
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ct, st = math.cos(t), math.sin(t)
        x = cx + a * math.copysign(abs(ct) ** (2 / n), ct)
        y = cy + a * math.copysign(abs(st) ** (2 / n), st)
        pts.append("%s,%s" % (fmt(x), fmt(y)))
    return "M" + " L".join(pts) + "Z"


HEAD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" width="%s" height="%s">'


def head(w, h, title):
    return [HEAD % (fmt(w), fmt(h), fmt(w), fmt(h)), "  <title>%s</title>" % title]


def icon_svg(pal, title="Gunkata"):
    """App icon: the mark on the dark tile (1024 canvas, 824 tile)."""
    tile = squircle()
    body = pieces_svg(icon_pieces(), pal)
    return "\n".join(head(1024, 1024, title) + [
        "  <defs>",
        '    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">',
        '      <stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>' % (TILE_TOP, TILE_BOTTOM),
        "    </linearGradient>",
        '    <radialGradient id="fog" cx="512" cy="980" r="620" gradientUnits="userSpaceOnUse">',
        '      <stop offset="0" stop-color="%s" stop-opacity="0.32"/><stop offset="1" stop-color="%s" stop-opacity="0"/>' % (pal["fog"], pal["fog"]),
        "    </radialGradient>",
        '    <clipPath id="tile"><path d="%s"/></clipPath>' % tile,
        '    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="24"/></filter>',
        "  </defs>",
        '  <path d="%s" fill="url(#bg)"/>' % tile,
        '  <g clip-path="url(#tile)">',
        '    <rect x="100" y="100" width="824" height="824" fill="url(#fog)"/>',
        '    <g filter="url(#glow)" opacity="0.36">',
        "    " + body,
        "    </g>",
        "  </g>",
        '  <path d="%s" fill="none" stroke="#FFFFFF" stroke-opacity="0.07" stroke-width="3"/>' % tile,
        "  <g>",
        "    " + body,
        "  </g>",
        "</svg>", ""])


MARK_PAD = 40.0


def mark_svg(pal, title="Gunkata", flat=False):
    """The mark alone, transparent, cropped to its box plus a small margin."""
    pieces = mark_pieces(flat)
    x0, y0, x1, y1 = bbox(pieces)
    w, h = x1 - x0 + 2 * MARK_PAD, y1 - y0 + 2 * MARK_PAD
    return "\n".join(head(w, h, title) + [
        '  <g transform="translate(%s %s)">' % (fmt(MARK_PAD - x0), fmt(MARK_PAD - y0)),
        "    " + pieces_svg(pieces, pal, seam=0 if flat else 1.0),
        "  </g>", "</svg>", ""])


# Lockup, in mark units.  The wordmark's cap height is the G's counter: its top
# sits on the underside of the top arm and its baseline on top of the bottom arm.
WORD_SCALE = (MARK_H - 2 * STROKE) / CAP
LOCK_GAP = STROKE
LOCK_PAD = 40.0


def lockup_parts(pal, ink, x=0.0, y=0.0, scale=1.0, flat=False):
    """SVG fragments of the lockup with its top-left at (x, y).  Returns (svg, width, height)."""
    pieces = mark_pieces(flat)
    x0, y0, x1, y1 = bbox(pieces)
    rings, ww = set_text("GUNKATA")
    out = ['  <g transform="translate(%s %s) scale(%s)">' % (fmt(x), fmt(y), "%.5f" % scale),
           "    " + pieces_svg(pieces, pal, seam=0 if flat else 1.0),
           "  </g>",
           text_svg(rings, ink, x + (x1 + LOCK_GAP) * scale, y + STROKE * scale, WORD_SCALE * scale)]
    return "\n".join(out), (x1 + LOCK_GAP + ww * WORD_SCALE) * scale, MARK_H * scale


def lockup_svg(pal, ink, title="Gunkata", flat=False):
    body, w, h = lockup_parts(pal, ink, LOCK_PAD, LOCK_PAD, flat=flat)
    return "\n".join(head(w + 2 * LOCK_PAD, h + 2 * LOCK_PAD, title) + [body, "</svg>", ""])


def wordmark_svg(ink, title="Gunkata"):
    rings, ww = set_text("GUNKATA")
    return "\n".join(head(ww, CAP, title) + [text_svg(rings, ink, 0, 0, 1), "</svg>", ""])


# ------------------------------------------------------- small-size masters --
# Drawn on the pixel grid of each size, not scaled from the large art: flat
# colour, thicker strokes, the pistol as an L-shaped bar, the beat as a dot.
# Units are pixels.  box = (x, y, size) of the G; stroke s; outer cut c, inner
# cut ci; slide = (x0, y0, thickness); grip = (x0, y0); arm = right end of the
# bottom arm; top = right end of the top arm; beat = (cx, cy, r).
SMALL = {
    16: dict(inset=0, radius=3.5, box=(2, 2, 12), s=3, c=3, ci=1, top=11,
             slide=(7, 5, 2), grip=(9, 7), arm=8, beat=(5, 6, 1.0, "square")),
    24: dict(inset=0, radius=5.5, box=(3, 3, 17), s=4, c=4, ci=1, top=16,
             slide=(9, 7, 3), grip=(13, 10), arm=12, beat=(6.5, 8.5, 2.0, "diamond")),
    32: dict(inset=1, radius=7.0, box=(5, 5, 22), s=5, c=6, ci=2, top=21,
             slide=(12, 9, 4), grip=(17, 13), arm=15, beat=(8.5, 11, 2.5, "diamond")),
}


def small_pieces(n):
    """(tile rect, pieces) for the n-pixel master, in pixels."""
    d = SMALL[n]
    bx, by, B = d["box"]
    s, c, ci = d["s"], d["c"], d["ci"]
    R = B  # right edge of the box
    g = [(c, 0), (d["top"], 0), (d["top"], s), (s + ci, s), (s, s + ci), (s, B - s - ci), (s + ci, B - s),
         (d["arm"], B - s), (d["arm"], B), (c, B), (0, B - c), (0, c)]
    sx, sy, st = d["slide"]
    gx, gy = d["grip"]
    pistol = [(sx, sy), (R, sy), (R, B), (gx, B), (gx, gy), (sx, sy + st)] if gy == sy + st else \
             [(sx, sy), (R, sy), (R, B), (gx, B), (gx, gy), (gx - (gy - sy - st), sy + st), (sx, sy + st)]
    cx, cy, r, kind = d["beat"]
    if kind == "square":
        beat = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
    else:
        beat = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    pieces = [("p", g), ("n", pistol), ("acc", beat)]
    return [(key, [(x + bx, y + by) for x, y in pts]) for key, pts in pieces]


def small_svg(n, pal, title="Gunkata", size=None):
    d = SMALL[n]
    i = d["inset"]
    size = size or n
    return "\n".join([HEAD % (n, n, size, size), "  <title>%s</title>" % title,
                      '  <rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>' % (i, i, n - 2 * i, n - 2 * i, d["radius"], TILE_FLAT),
                      "  " + pieces_svg(small_pieces(n), pal, seam=0, indent="  "),
                      "</svg>", ""])


# ----------------------------------------------------- banner and social --
TAGLINE = "LEVELS CHOREOGRAPHED TO THE BEAT"


def figure_pieces():
    """The two-pistol figure from concept B, as a supporting illustration."""
    from build_concepts import mark_kata
    return mark_kata()


def backdrop(w, h, fig_cx, fig_cy, fig_r):
    return "\n".join([
        "  <defs>",
        '    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">',
        '      <stop offset="0" stop-color="#141821"/><stop offset="1" stop-color="%s"/>' % TILE_BOTTOM,
        "    </linearGradient>",
        '    <radialGradient id="warm" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse">' % (fmt(fig_cx), fmt(fig_cy), fmt(fig_r)),
        '      <stop offset="0" stop-color="#FF4A1A" stop-opacity="0.26"/><stop offset="1" stop-color="#FF4A1A" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <radialGradient id="cool" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse">' % (fmt(w * 0.16), fmt(h * 1.25), fmt(h * 1.25)),
        '      <stop offset="0" stop-color="#18C8F0" stop-opacity="0.20"/><stop offset="1" stop-color="#18C8F0" stop-opacity="0"/>',
        "    </radialGradient>",
        "  </defs>",
        '  <rect width="%s" height="%s" fill="url(#bg)"/>' % (fmt(w), fmt(h)),
        '  <rect width="%s" height="%s" fill="url(#cool)"/>' % (fmt(w), fmt(h)),
        '  <rect width="%s" height="%s" fill="url(#warm)"/>' % (fmt(w), fmt(h)),
    ])


def figure_svg(height, right, base, opacity=0.82):
    """The figure scaled to `height`, its box's right edge at `right` and feet at `base`."""
    pieces = figure_pieces()
    x0, y0, x1, y1 = bbox(pieces)
    sc = height / (y1 - y0)
    placed = place(pieces, sc, right - x1 * sc, base - y1 * sc)
    return "\n".join(['  <g opacity="%s">' % opacity, "    " + pieces_svg(placed, PALETTES["orange"], seam=0.6), "  </g>"])


def tagline_svg(x, y, cap, fill, width):
    """The tagline, tracked out so that it is exactly as wide as the lockup above it."""
    measure = lambda t: set_text(TAGLINE, track=t, s=15.0, c=17.0, space=t + 64.0)
    w0, w1 = measure(0.0)[1], measure(100.0)[1]
    track = 100.0 * (width * CAP / cap - w0) / (w1 - w0)
    rings, w = measure(track)
    return text_svg(rings, fill, x, y, cap / CAP), w * cap / CAP


def composition_svg(w, h, lock_h, left, lock_y, tag_cap, tag_gap, fig_h, fig_right, fig_base, title):
    pal = PALETTES["cyan"]
    scale = lock_h / MARK_H
    body, lw, lh = lockup_parts(pal, pal["n"], left, lock_y, scale)
    tag, tw = tagline_svg(left, lock_y + lh + tag_gap, tag_cap, "#9AA6B5", lw)
    return "\n".join(head(w, h, title) + [
        backdrop(w, h, fig_right - fig_h * 0.42, fig_base - fig_h * 0.35, fig_h * 0.95),
        figure_svg(fig_h, fig_right, fig_base),
        body, tag, "</svg>", ""])


def banner_svg():
    return composition_svg(1280, 320, lock_h=118, left=72, lock_y=72, tag_cap=15, tag_gap=42,
                           fig_h=204, fig_right=1190, fig_base=268, title="Gunkata")


def social_svg():
    return composition_svg(1280, 640, lock_h=136, left=104, lock_y=208, tag_cap=17, tag_gap=56,
                           fig_h=264, fig_right=1168, fig_base=472, title="Gunkata")


# ------------------------------------------------------------------- write --
def write(name, text):
    path = os.path.join(LOGO, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


def build():
    cy, og = PALETTES["cyan"], PALETTES["orange"]
    write("icon.svg", icon_svg(cy))
    write("icon-orange.svg", icon_svg(og))
    write("mark.svg", mark_svg(cy))
    write("mark-light.svg", mark_svg(PALETTES["cyan-light"]))
    write("mark-orange.svg", mark_svg(og))
    write("mark-orange-light.svg", mark_svg(PALETTES["orange-light"]))
    write("mark-white.svg", mark_svg(mono("#FFFFFF"), flat=True))
    write("mark-black.svg", mark_svg(mono("#000000"), flat=True))
    write("lockup.svg", lockup_svg(cy, cy["n"]))
    write("lockup-light.svg", lockup_svg(PALETTES["cyan-light"], INK))
    write("lockup-orange.svg", lockup_svg(og, og["n"]))
    write("lockup-white.svg", lockup_svg(mono("#FFFFFF"), "#FFFFFF", flat=True))
    write("lockup-black.svg", lockup_svg(mono("#000000"), "#000000", flat=True))
    write("wordmark-white.svg", wordmark_svg("#F3F7FA"))
    write("wordmark-black.svg", wordmark_svg(INK))
    for n in SMALL:
        write("small/icon-%d.svg" % n, small_svg(n, cy))
        write("small/icon-orange-%d.svg" % n, small_svg(n, og))
    write("favicon.svg", small_svg(32, cy, size=64))
    write("banner.svg", banner_svg())
    write("social-preview.svg", social_svg())
    print("wrote", LOGO)


if __name__ == "__main__":
    build()
    if "--sheet" in sys.argv:
        import final_sheet
        final_sheet.main()
