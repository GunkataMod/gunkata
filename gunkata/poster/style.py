"""The poster style, as compositing helpers.

The style, in our words: a full-bleed picture in the top two thirds; one hero shape in flat dark silhouette with a
lit rim, two or three haze planes behind it, all over a two- or three-colour gradient; a halftone dot screen in the
gradient, glow and bloom on lit parts, grain and print wear over everything; small spaced capitals for the artist;
a huge title lettered to suit the song; a tiny credits block at the foot with the Gunkata mark.

Helpers: colour ramps, toon bands from the rendered normals, rims, outlines, halftone, noise and wear, a sun, the
credits block (`billing`), title masks, and `paint`, which tones each rendered layer. The canvas is W x H pixels
(1152 x 2048, 9:16); `canvas(w, h)` changes it for a smaller poster.
"""
from contextlib import contextmanager
import math

import numpy as np
from PIL import Image, ImageDraw

from . import fonts as _fonts
from . import render as pr

W, H = 1152, 2048


@contextmanager
def canvas(width, height):
    """Draw at another size inside the block (the helpers read W and H when called)."""
    global W, H
    old = W, H
    W, H = int(width), int(height)
    try:
        yield
    finally:
        W, H = old


def C(h):
    return np.asarray(pr.hexrgb(h), float) / 255 if isinstance(h, str) else np.asarray(h, float) / (255 if max(h) > 1 else 1)


def ramp(values, stops):
    """Map 0..1 values through [(pos, colour), ...] -> (...,3)."""
    ps = [p for p, _ in stops]
    cs = np.array([C(c) for _, c in stops])
    return np.stack([np.interp(values, ps, cs[:, k]) for k in range(3)], -1)


def lum(rgb):
    return rgb[..., 0] * .3 + rgb[..., 1] * .59 + rgb[..., 2] * .11


def bands(x, n=3, soft=.04):
    """Posterize 0..1 into n flat bands with soft steps."""
    x = np.clip(x, 0, 1) * n
    f = np.floor(x)
    r = x - f
    s = np.clip((r - (1 - soft * n)) / (soft * n), 0, 1)
    return np.clip((f + s) / n, 0, 1)


def toon(o, cam, key=(-.4, .8, -.5), n=3):
    """A per-pixel shading value 0..1 from the rendered normals, in n bands."""
    k = np.asarray(key, float); k /= np.linalg.norm(k)
    s = np.clip((o['normal'] @ k) * .5 + .5, 0, 1)
    return bands(s, n)


def rim(o, cam, direction=(0, 1, 0), power=3.0):
    """Light on the edges facing `direction`, from the normals (0..1)."""
    d = np.asarray(direction, float); d /= np.linalg.norm(d)
    n = o['normal']
    ln = np.linalg.norm(n, axis=-1)
    facing = np.clip((n @ d) / np.maximum(ln, 1e-6), 0, 1)
    return facing ** power


def outline(o, depth_jump=.08, normal_jump=.5, width=1.5):
    """Lines where depth or normals jump. -> mask 0..1"""
    d = np.where(o['depth'] < 1e5, o['depth'], 1e5)
    m = o['mask']
    inv = 1 / np.maximum(d, .1)
    e = np.zeros_like(d)
    for ax in (0, 1):
        a = np.diff(inv, axis=ax, prepend=np.take(inv, [0], axis=ax))
        rel = np.abs(a) / np.maximum(inv, 1e-6)
        e = np.maximum(e, (rel > depth_jump).astype(float))
        nd = np.diff(o['normal'], axis=ax, prepend=np.take(o['normal'], [0], axis=ax))
        e = np.maximum(e, (np.linalg.norm(nd, axis=-1) > normal_jump).astype(float) * m)
        mm = np.abs(np.diff(m, axis=ax, prepend=np.take(m, [0], axis=ax)))
        e = np.maximum(e, (mm > .3).astype(float))
    if width > 1:
        e = pr.stroke_mask(e, width - 1)
    return pr.blur(e, .6)


def halftone(intensity, cell=14, angle=30, gain=1.0):
    """Dots on a rotated grid, radius from intensity 0..1 -> mask 0..1 (antialiased)."""
    h, w = intensity.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    a = math.radians(angle)
    u = xx * math.cos(a) + yy * math.sin(a)
    v = -xx * math.sin(a) + yy * math.cos(a)
    fu = (u / cell) % 1 - .5
    fv = (v / cell) % 1 - .5
    dist = np.hypot(fu, fv) * cell
    r = np.sqrt(np.clip(intensity * gain, 0, 1)) * cell * .62
    return np.clip(r - dist + .5, 0, 1)


def noise(shape, seed, octaves=(4, 8, 16, 32, 64), weights=None):
    from scipy.ndimage import zoom
    h, w = shape
    rng = np.random.default_rng(seed)
    out = np.zeros(shape)
    weights = weights or [1 / (i + 1) for i in range(len(octaves))]
    for o, wt in zip(octaves, weights):
        g = rng.normal(0, 1, (o + 2, int(o * w / h) + 2))
        z = zoom(g, (h / o, w / (int(o * w / h))), order=3)[:h, :w]
        out += wt * z
    return out / sum(weights)


def grunge(rgb, seed, amount=.18, scratches=40, specks=600, tint=(0, 0, 0)):
    """Print wear: blotchy darkening, scratches and specks (light and dark)."""
    h, w = rgb.shape[:2]
    n = noise((h, w), seed)
    blotch = np.clip((n - .15) * 1.6, 0, 1) * amount
    out = rgb * (1 - blotch[..., None])
    img = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed + 1)
    for _ in range(scratches):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        ang, ln = rng.uniform(-.4, .4) + (math.pi / 2 if rng.random() < .5 else 0), rng.uniform(30, 260)
        d.line((x, y, x + math.cos(ang) * ln, y + math.sin(ang) * ln), fill=int(rng.uniform(60, 160)), width=1)
    for _ in range(specks):
        x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(.5, 2.2)
        d.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(80, 220)))
    m = np.asarray(img, float) / 255
    light = m * (rng.random() > .5)
    out = out * (1 - .35 * m[..., None]) + .25 * m[..., None]
    return out


def vgrad(stops):
    return pr.vgrad((W, H), [(p, tuple(int(c * 255) for c in C(col))) for p, col in stops])


def sun(centre, radius, colour, glow=2.5, core=1.0):
    """A disc with a glow, as an additive (H,W,3) layer. centre in fractions, radius in pixels."""
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.hypot(xx - centre[0] * W, yy - centre[1] * H)
    disc = np.clip(radius - d + 1, 0, 1)
    halo = np.exp(-(d / (radius * glow)) ** 2) * .6
    return (disc * core + halo)[..., None] * C(colour), disc


def billing(rgb, lines, colour, *, y=.885, size=34, gap=1.12, mark=True, width=.74):
    """The billing block: condensed tall caps, centred, the Gunkata mark at the left."""
    size = int(size * .8)
    face = _fonts.face('billing')
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)
    yy = y * H
    for i, line in enumerate(lines):
        s = size if i else int(size * 1.0)
        fnt = face.truetype(s)
        tw = d.textlength(line, font=fnt)
        scale = min(1.0, width * W / max(tw, 1))
        if scale < 1:
            fnt = face.truetype(max(10, int(s * scale)))
            tw = d.textlength(line, font=fnt)
        d.text(((W - tw) / 2, yy), line, font=fnt, fill=255)
        yy += s * gap
    m = np.asarray(img, float) / 255
    out = pr.over(rgb, np.ones_like(rgb) * C(colour), m)
    if mark:
        out = gunkata_mark(out, (W * .08, y * H + size * .1), size * 2.6, colour)
    return out


def gunkata_mark(rgb, xy, height, colour):
    try:
        from gunkata.cover import mark_polygons
        shapes, (mw, mh) = mark_polygons()
    except Exception:
        return rgb
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)
    s = height / mh
    for pts, _ in shapes:
        d.polygon([(xy[0] + x * s, xy[1] + y * s) for x, y in pts], fill=255)
    m = np.asarray(img, float) / 255
    return pr.over(rgb, np.ones_like(rgb) * C(colour), m * .9)


def title_mask(text, fontfile, size, centre, *, tracking=0, scale_x=1.0, skew=0.0):
    f = _fonts.as_face(fontfile).truetype(size)
    m = pr.text_mask((W, H), text, f, centre, tracking=tracking, scale_x=scale_x)
    if skew:
        img = Image.fromarray((m * 255).astype(np.uint8))
        cy = centre[1]
        img = img.transform(img.size, Image.AFFINE, (1, skew, -skew * cy, 0, 1, 0), resample=Image.BICUBIC)
        m = np.asarray(img, float) / 255
    return m


def fit(text, fontfile, maxw, start, *, tracking_em=0.0, scale_x=1.0):
    size = start
    face = _fonts.as_face(fontfile)
    d = ImageDraw.Draw(Image.new('L', (4, 4)))
    while size > 10:
        f = face.truetype(size)
        tw = sum(d.textlength(ch, font=f) for ch in text) + tracking_em * size * (len(text) - 1)
        if tw * scale_x <= maxw:
            return size
        size -= 2
    return size


def finish(rgb, seed, *, grain=.035, vignette=.45, wear=.14):
    rgb = grunge(rgb, seed, amount=wear)
    rgb = pr.vignette(rgb, vignette, 2.0)
    rgb = pr.grain(rgb, grain, seed)
    return np.clip(rgb, 0, 1)


def paint(o, cam, base, specs, *, key=(-.4, .8, -.5), default=None):
    """Flat-tone the rendered layers over `base` (H,W,3).

    specs: {layer: dict(stops=[(0, dark), (1, light)], n=3, haze=0..1 (toward haze colour), haze_col=None,
                         glow=colour or None (emissive parts), rim=(direction, colour, strength), keep=0..1
                         (how much of the model's own colour to keep, multiplied by the ramp))}
    Layers are composited by the z-buffer already: each pixel belongs to one layer."""
    out = base.copy()
    s = toon(o, cam, key, 3)
    L = lum(o['rgb'])
    for layer, sp in specs.items():
        a = pr.layer_alpha(o, layer)
        if not a.any():
            continue
        n = sp.get('n', 3)
        t = bands(np.clip(.25 + .75 * (s * .7 + .3 * np.clip(L * 1.4, 0, 1)), 0, 1), n) if n else s
        col = ramp(t, sp['stops'])
        if sp.get('keep'):
            own = np.clip(o['rgb'] / np.maximum(L[..., None], .05) * .5, 0, 1.5)
            col = col * (1 - sp['keep']) + col * own * sp['keep'] * 2
        if sp.get('rim'):
            d, rc, st = sp['rim']
            r = rim(o, cam, d, sp.get('rim_pow', 4))
            col = col + st * r[..., None] * C(rc)
        if sp.get('glow') is not None:
            em = o['emissive']
            col = col * (1 - em[..., None]) + em[..., None] * C(sp['glow'])
        if sp.get('haze'):
            hc = C(sp['haze_col']) if sp.get('haze_col') is not None else base
            col = col * (1 - sp['haze']) + hc * sp['haze']
        out = out * (1 - a[..., None]) + col * a[..., None]
    return out


def glow_of(o, colour, layers=None, strength=1.0):
    em = o['emissive'].copy()
    if layers is not None:
        em *= sum(pr.layer_alpha(o, l) for l in layers)
    return em[..., None] * C(colour) * strength
