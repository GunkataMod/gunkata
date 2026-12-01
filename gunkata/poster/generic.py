"""The generic poster: any registered level, from its own models and its lighting family.

    generic.poster('KEY', hero='gunkata.levels.KEY:hero_builder',
                   layers=['gunkata.levels.KEY:tower@-12,0,40,30,1.5'], lettering='chrome', enemies=True)

Layout: the picture fills the top two thirds; the hero model stands near, in flat dark silhouette with a rim lit
in the level's glow colour; layers stand behind it, toned toward the haze; optionally the level's own enemies (its
pack's one-, two- and four-hit tiers) stand in a rank in the middle distance. Behind everything a gradient made
from the family's colours (dark main at the top, fog and glow at the horizon), with a halftone screen; glow parts
bloom; dust and grain go over all. The lower third darkens for the lettering: the artist in small spaced
capitals, the title huge in one of LETTERING, and a credits block at the foot with the Gunkata mark.

A model is a function that returns a modelkit Node, named MODULE:FUNCTION. Each layer may carry a placement after
`@`: x, y, z (metres; the camera stands at the origin looking down +z), yaw (degrees) and scale. Without one,
layers are set out to either side behind the hero.
"""
import colorsys
import importlib
import math

import numpy as np

from . import fonts, render as pr, style as hs

LETTERING = ('chrome', 'metal', 'outline', 'neon', 'tall', 'glitch')
SMALL = (576, 1024)


# ---------------------------------------------------------------- the level
def level_info(key):
    """(title, artist, family, pack folders, enemy set) of a registered level."""
    from .. import productions, scenes
    from ..levels import install
    install()
    if key not in scenes.SONGS:
        raise ValueError(f'No level named {key}. Registered: {", ".join(sorted(scenes.SONGS))}.')
    title, artist = scenes.SONGS[key]
    family = productions.FAMILIES.get(key)
    folders, enemy_set = [], scenes.MODKIT_ENEMY_SETS.get(key)
    if scenes.LEVEL_PACKS.get(key):
        try:
            from .. import packkit
            for pack in packkit.resolve(scenes.LEVEL_PACKS[key], enemy_set, key=key):
                if not pack.get('builtin'):
                    folders.append(pack['path'])
        except Exception:                       # a missing or invalid pack: the poster goes without its enemies
            folders = []
    return title, artist, family, folders, enemy_set


def builder(spec):
    """A Node from 'module:function' (the function takes no required arguments)."""
    module, _, name = spec.partition(':')
    if not name:
        raise ValueError(f'{spec}: give a model as MODULE:FUNCTION, for example gunkata.levels.KEY:hero.')
    node = getattr(importlib.import_module(module), name)()
    if not hasattr(node, 'world_triangles'):
        raise ValueError(f'{spec} did not return a modelkit Node.')
    return node


def parse_layer(text):
    """'module:function@x,y,z,yaw,scale' -> (spec, placement or None)."""
    spec, _, where = text.partition('@')
    if not where:
        return spec, None
    numbers = [float(v) for v in where.split(',')]
    if len(numbers) < 3:
        raise ValueError(f'{text}: a placement is x,y,z[,yaw[,scale]].')
    x, y, z = numbers[:3]
    return spec, (x, y, z, numbers[3] if len(numbers) > 3 else 0.0, numbers[4] if len(numbers) > 4 else 1.0)


# ---------------------------------------------------------------- colour
def _rgb(hexa):
    return np.asarray(pr.hexrgb(hexa), float) / 255


def _hex(rgb):
    return ''.join(f'{int(round(min(1, max(0, c)) * 255)):02X}' for c in rgb)


def _tone(hexa, value=None, saturation=None, scale_value=None):
    h, s, v = colorsys.rgb_to_hsv(*_rgb(hexa))
    if saturation is not None:
        s = max(s, saturation)
    if scale_value is not None:
        v = v * scale_value
    if value is not None:
        v = value
    return _hex(colorsys.hsv_to_rgb(h, min(1, s), min(1, v)))


def palette(family):
    """Poster colours from a lighting Family (or a default night blue): sky stops, glow, accent, title tones."""
    if family is None:
        main, fog, glow, accent = '2A3550', '1C2438', 'A8D8FF', 'FF6A4A'
    else:
        look = family.acts[0][1]
        main, fog, glow = look.main, look.fog, look.glow
        accent = family.accent.glow if family.accent else glow
    return dict(
        sky=[(0, _tone(main, value=.06, saturation=.5)), (.22, _tone(main, value=.22, saturation=.55)),
             (.45, _tone(main, value=.55, saturation=.5)), (.56, _tone(fog, value=.85, saturation=.45)),
             (.6, _tone(glow, value=1.0)), (1, _tone(main, value=.05, saturation=.5))],
        hero=[(0, _tone(main, value=.02)), (.6, _tone(main, value=.06)), (1, _tone(main, value=.16))],
        haze=_tone(fog, value=.6, saturation=.45), far=_tone(main, value=.4, saturation=.45),
        glow=_tone(glow, value=1.0), accent=_tone(accent, value=1.0, saturation=.6),
        dark=_tone(main, value=.05, saturation=.5), ground=_tone(main, value=.08, saturation=.4),
        credits=_tone(glow, value=.62, saturation=.3), main=main, glow_raw=glow)


# ---------------------------------------------------------------- lettering
def lettering(rgb, top, big, artist, style, colours, y, k):
    """Draw the artist line, a smaller first line (`top`, may be empty) and the big title line. y: centre of the big
    line in pixels; k: the canvas scale against 1152 wide."""
    W, H = hs.W, hs.H
    C = hs.C
    role = {'chrome': 'tech', 'metal': 'gothic', 'outline': 'heavy', 'neon': 'script', 'tall': 'tall',
            'glitch': 'mono'}[style]
    face = fonts.face(role)
    tracking = {'tall': .12, 'metal': .04, 'outline': .02, 'chrome': .02}.get(style, 0)
    size = hs.fit(big, face, W * .88, int(260 * k), tracking_em=tracking)
    skew = -.18 if style == 'chrome' else (-.05 if style == 'neon' else 0.0)
    main = hs.title_mask(big, face, size, (W / 2, y), tracking=int(size * tracking), skew=skew)
    small = int(size * .55)
    upper = hs.title_mask(top, face, small, (W / 2, y - size * .8), tracking=int(small * .2), skew=skew) if top \
        else np.zeros_like(main)
    both = np.maximum(main, upper)
    first = y - size * (1.3 if top else .8)
    am = hs.title_mask(artist.upper(), fonts.face('artist'), int(46 * k), (W / 2, first), tracking=int(16 * k))
    accent, glow = colours['accent'], colours['glow']
    rgb = rgb * (1 - .5 * pr.blur(both, 22 * k)[..., None])
    span = lambda a, b, stops: hs.ramp(np.clip((np.arange(H)[:, None] - a) / max(1, b - a), 0, 1) * np.ones((1, W)), stops)
    if style == 'chrome':
        off = np.roll(np.roll(both, int(9 * k), 0), int(9 * k), 1)
        rgb = pr.over(rgb, np.ones_like(rgb) * C(accent), np.clip(off - both, 0, 1))
        rgb = pr.glow(rgb, both, pr.hexrgb(glow), 24 * k, .9)
        rgb = pr.over(rgb, span(y - size * 1.1, y + size * .5, [(0, 'FFFFFF'), (.5, glow), (1, colours['far'])]), both)
        rgb = pr.over(rgb, np.ones_like(rgb) * C(colours['dark']), np.clip(pr.stroke_mask(both, 4 * k) - both, 0, 1))
    elif style == 'metal':
        rgb = pr.over(rgb, np.ones_like(rgb) * C('0A0605'), pr.stroke_mask(both, 5 * k))
        gold = pr.metal_fill(both, (255, 240, 196), (226, 170, 80), (140, 80, 30), y - size * 1.2, y + size * .5,
                             bevel=1.0, bevel_radius=3 * k, horizon=.62)
        rgb = pr.over(rgb, gold, both)
    elif style == 'outline':
        ring = np.clip(pr.stroke_mask(both, 7 * k) - both, 0, 1)
        ring2 = np.clip(pr.stroke_mask(both, 13 * k) - pr.stroke_mask(both, 7 * k), 0, 1)
        rgb = pr.glow(rgb, pr.stroke_mask(both, 7 * k), pr.hexrgb(accent), 26 * k, .5)
        rgb = pr.over(rgb, np.ones_like(rgb) * C(accent), ring)
        rgb = pr.over(rgb, np.ones_like(rgb) * C('0A0A10'), ring2)
        rgb = pr.over(rgb, np.ones_like(rgb) * C('0A0A10'), both)
    elif style == 'neon':
        rgb = pr.over(rgb, np.ones_like(rgb) * C(colours['dark']), np.clip(pr.stroke_mask(both, 6 * k), 0, 1) * .9)
        rgb = pr.glow(rgb, both, pr.hexrgb(accent), 26 * k, 1.0)
        rgb = pr.glow(rgb, both, pr.hexrgb(glow), 6 * k, .9)
        rgb = pr.over(rgb, np.ones_like(rgb) * .95, both)
    elif style == 'tall':
        rgb = pr.glow(rgb, both, pr.hexrgb(accent), 22 * k, .9)
        rgb = pr.over(rgb, span(y - size * .5, y + size * .5, [(0, 'FFF4E0'), (.55, glow), (1, accent)]), both)
    else:                                       # glitch
        rng = np.random.default_rng(7)
        gl = both.copy()
        for _ in range(9):
            y0 = int(rng.uniform(y - size * 1.1, y + size * .5))
            hgt = int(rng.uniform(6, 26) * k)
            gl[y0:y0 + hgt] = np.roll(both[y0:y0 + hgt], int(rng.uniform(-28, 28) * k), 1)
        rgb = pr.over(rgb, np.ones_like(rgb) * C('FF2A4A'), np.clip(np.roll(gl, int(-6 * k), 1) - gl, 0, 1) * .8)
        rgb = pr.over(rgb, np.ones_like(rgb) * C('2A8AFF'), np.clip(np.roll(gl, int(6 * k), 1) - gl, 0, 1) * .8)
        rgb = pr.glow(rgb, gl, pr.hexrgb(glow), 22 * k, .8)
        rgb = pr.over(rgb, span(y - size, y + size * .5, [(0, 'FFFFFF'), (.5, glow), (1, accent)]), gl)
    return pr.over(rgb, np.ones_like(rgb) * C(_tone(colours['glow_raw'], value=.95, saturation=.25)), am)


def split_title(title):
    """The world name of 'Song - World' (else the title), as (smaller first line, big last word), in capitals."""
    name = title.split(' - ', 1)[1] if ' - ' in title else title
    words = name.upper().split()
    if len(words) == 1:
        return '', words[0]
    return ' '.join(words[:-1]), words[-1]


# ---------------------------------------------------------------- the poster
def _bounds(node):
    pts = np.array([p for _, tri in node.world_triangles() for p in tri], float).reshape(-1, 3)
    return pts.min(0), pts.max(0)


def poster(key, *, hero=None, layers=(), title=None, artist=None, lettering_style='chrome', enemies=False,
           size=None, seed=1, song=None):
    """The master (H, W, 3) floats. `size` is (width, height), default 1152 x 2048; `SMALL` is half that."""
    if lettering_style not in LETTERING:
        raise ValueError(f'Lettering {lettering_style!r}: choose one of {", ".join(LETTERING)}.')
    level_title, level_artist, family, packs, enemy_set = level_info(key)
    title, artist = title or level_title, artist or level_artist
    song = song or (level_title.split(' - ', 1)[0] if ' - ' in level_title else level_title)
    colours = palette(family)
    width, height = size or (1152, 2048)
    k = width / 1152
    with hs.canvas(width, height):
        return _draw(key, hero, layers, title, artist, lettering_style, enemies, packs, enemy_set, colours, k,
                     seed, song)


def _draw(key, hero, layers, title, artist, style, enemies, packs, enemy_set, colours, k, seed, song):
    W, H = hs.W, hs.H
    C = hs.C
    paints = pr.Paints(main=colours['main'], glow=colours['glow_raw'], packs=packs)
    HERO, MID, FAR, GROUND, ENEMY = 1, 2, 3, 4, 5
    meshes = []
    tall = 2.0
    distance = 8.0
    if hero:
        node = builder(hero)
        lo, hi = _bounds(node)
        tall = max(1.0, hi[1] - lo[1])
        across = max(hi[0] - lo[0], hi[2] - lo[2], 1.0)
        distance = max(tall * 1.4, across * 1.3) * 1.5
        centre = (lo + hi) / 2
        meshes += pr.node_mesh(node, paints, at=(-centre[0] * 1, -lo[1], distance), yaw=180 + 18, layer=HERO)
    for index, text in enumerate(layers):
        spec, where = parse_layer(text)
        node = builder(spec)
        if where is None:
            side = -1 if index % 2 == 0 else 1
            where = (side * (distance * .8 + 4 * (index // 2)), 0, distance * (3.0 + index * .8), 180 + side * 25, 1.0)
        x, y, z, yaw, scale = where
        meshes += pr.node_mesh(node, paints, at=(x, y, z), yaw=yaw, scale=scale, layer=FAR if z > distance * 2.5 else MID)
    if enemies and packs and enemy_set:
        types = ('Normal', 'Tough', 'ChuckNorris')
        for i, kind in enumerate(types):
            try:
                side = -1 if i % 2 else 1
                meshes += pr.pack_enemy(packs[0], enemy_set, kind, at=(side * (distance * .45 + i * 1.6), 0, distance * 1.6),
                                        yaw=180 + (i - 1) * 12, layer=ENEMY, glow=pr.hexrgb(colours['glow']))
            except Exception:
                break
    g = np.array([[[-400, 0, -10], [400, 0, -10], [400, 0, 900]], [[-400, 0, -10], [400, 0, 900], [-400, 0, 900]]])
    meshes.append(pr.Mesh(g, (40, 40, 48), 0, GROUND, 'ground', rim=0))
    cam = pr.Camera((0, max(.8, tall * .1), 0), (0, tall * .62, distance), fov=60, size=(W, H), shift=(0, .14))
    o = pr.shade(cam, meshes, ssaa=2, key=(-.4, .6, -.6), key_amt=.85, ambient=.38)
    (_, hy), _ = cam.project(np.array([0, 0, 3000.0]))
    hf = min(.95, max(.2, hy / H))
    stops = [(p * hf / .6 if p <= .6 else hf + (p - .6) / .4 * (1 - hf), c) for p, c in colours['sky']]
    bg = hs.vgrad(stops)
    sunl, _ = hs.sun((.5, hf - .02), 60 * k, colours['glow'], glow=6, core=0)
    bg += sunl * .6
    shade = pr.vgrad((W, H), [(0, (120, 0, 0)), (hf * .6, (30, 0, 0)), (hf, (0, 0, 0)), (1, (0, 0, 0))])[..., 0]
    bg = bg * (1 - .3 * hs.halftone(np.clip(shade, 0, 1), cell=max(4, 15 * k), angle=30)[..., None])
    rgb = hs.paint(o, cam, bg, {
        HERO: dict(stops=colours['hero'], rim=((0, .5, 1), colours['glow'], 1.0), rim_pow=3.5, glow=colours['glow']),
        ENEMY: dict(stops=colours['hero'], rim=((0, .5, 1), colours['accent'], .8), rim_pow=3, glow=colours['glow']),
        MID: dict(stops=[(0, colours['dark']), (1, colours['far'])], haze=.25, haze_col=colours['haze'],
                  rim=((0, 1, .5), colours['glow'], .4), glow=colours['glow']),
        FAR: dict(stops=[(0, colours['far']), (1, colours['haze'])], haze=.5, haze_col=colours['haze'], glow=colours['glow']),
        GROUND: dict(stops=[(0, colours['dark']), (1, colours['ground'])], n=2),
    })
    fog = (1 - np.exp(-(np.maximum(o['depth'] - distance * 2, 0) / (distance * 12)))) * pr.layer_alpha(o, GROUND)
    rgb = rgb * (1 - fog[..., None]) + C(colours['haze']) * fog[..., None]
    rgb = pr.bloom(rgb, hs.glow_of(o, colours['glow'], [HERO, MID, FAR, ENEMY], 1.0),
                   radii=(2 * k, 8 * k, 26 * k), weights=(.8, .5, .35))
    dust = pr.particles((W, H), int(500 * k), seed + 2, radius=(.8 * k, 3 * k), region=(0, 0, 1, .7), bright=(.2, .8), soft=k)
    rgb += dust[..., None] * C(colours['glow']) * .4
    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.62, (0, 0, 0)), (.7, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .85 * dark[..., None]) + .85 * dark[..., None] * C(colours['dark'])
    top, big = split_title(title)
    rgb = lettering(rgb, top, big, artist, style, colours, int(H * .79), k)
    rgb = hs.billing(rgb, [f'GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     {artist.upper()}  "{song.upper()}"',
                           'MADE WITH GUNKATA    NO MUSIC INCLUDED'], colours['credits'], y=.9, size=int(34 * k))
    return hs.finish(rgb, seed, wear=.12, grain=.035)
