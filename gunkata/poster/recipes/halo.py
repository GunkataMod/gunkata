"""Halo poster, house style: the walker astride the snow canyon against a setting sun, the ring arcing over it, the
armed car charging in front; flat violet silhouettes on an orange-to-violet gradient."""

import math
import numpy as np
from gunkata.modelkit import Node
from gunkata.levels import halo_raiders as C, halo_allies as U, halo_relics as R
from gunkata.levels.halo_palette import Palette

from .. import fonts, render as pr, style as hs


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    W, H = 1152, 2048
    p = Palette(True)
    MAIN, FOG, GLOW = '6B3F92', 'B8643C', 'FFB866'
    paints = pr.Paints(main=MAIN, glow=GLOW, packs=[pr.REPO / 'gunkata/levels/halo/packs/ringassault.raiders'])
    rock_paints = pr.Paints(main='5A3A6E', glow=GLOW)
    FG, MID, BACK, SKY, FAR, SNOW, SHIP = 1, 2, 3, 4, 5, 6, 7

    meshes = []
    car = U.view_scout_car()
    meshes += pr.node_mesh(car, paints, at=(-2.6, .5, 17), yaw=148, pitch=-8, roll=-7, layer=FG)
    walker = C.view_walker()
    meshes += pr.node_mesh(walker, paints, at=(2.5, 0, 46), yaw=212, scale=1.25, layer=MID)
    ship = U.view_dropship()
    meshes += pr.node_mesh(ship, paints, at=(-15, 30, 80), yaw=120, roll=-18, pitch=-4, layer=SHIP)
    # Ground: snow, with drifts and crags framing the canyon.
    snow = (226, 214, 226)
    g = np.array([[[-400, 0, -20], [400, 0, -20], [400, 0, 900]], [[-400, 0, -20], [400, 0, 900], [-400, 0, 900]]])
    meshes.append(pr.Mesh(g, snow, 0, SNOW, 'snow', rim=0))
    rng = np.random.default_rng(2)
    for i, (x, z, yaw, v, s) in enumerate([(-30, 50, 0, 0, 2.2), (-42, 90, 0, 1, 2.8), (-36, 140, 0, 2, 3.2),
                                           (34, 60, 180, 1, 2.4), (48, 110, 180, 0, 3.0), (40, 170, 180, 2, 3.4),
                                           (-80, 220, 0, 1, 4.0), (90, 240, 180, 0, 4.0)]):
        n = Node(f'C{i}'); R.cliff(n, p, variant=v)
        meshes += pr.node_mesh(n, rock_paints, at=(x, 0, z), yaw=yaw, scale=s, layer=BACK if z < 100 else FAR)
    for i, (x, z, v, s) in enumerate([(-13, 26, 0, .9), (14, 30, 1, .8), (-19, 62, 1, 1.4), (22, 70, 0, 1.3)]):
        n = Node(f'I{i}'); R.ice_crag(n, p, variant=v)
        meshes += pr.node_mesh(n, rock_paints, at=(x, 0, z), yaw=rng.uniform(0, 360), scale=s, layer=BACK)
    for i, (x, z, v) in enumerate([(-1.2, 15.5, 0), (3.5, 11, 1), (-6, 19, 1)]):
        n = Node(f'D{i}'); R.snow_drift(n, p, variant=v)
        meshes += pr.node_mesh(n, pr.Paints(main='F2E8F0'), at=(x, 0, z), yaw=rng.uniform(0, 360), scale=.9, layer=FG)

    cam = pr.Camera((0.4, .9, 0), (1.0, 9.0, 40), fov=58, size=(W, H), shift=(0, .16))
    o = pr.shade(cam, meshes, ssaa=2, key=(.55, .35, .8), key_amt=.9, ambient=.42)
    (hx, hy), _ = cam.project(np.array([0, 0, 3000.0]))
    hf = hy / H
    sky = hs.vgrad([(0, '1A0C2E'), (hf * .35, '4A1E62'), (hf * .7, 'A03A6A'), (hf * .92, 'F07848'), (hf, 'FFC070'), (1, 'FFC070')])
    (sx, sy), _ = cam.project(np.array([2.5, 9, 400.0]))
    sunl, disc = hs.sun((sx / W, sy / H), 230, 'FFD890', glow=2.2, core=.0)
    sky = sky * (1 - disc[..., None]) + disc[..., None] * hs.ramp(np.clip((np.arange(hs.H)[:, None] - (sy - 230)) / 460, 0, 1) * np.ones((1, hs.W)), [(0, 'FFF0B0'), (1, 'FF8A40')])
    sky += sunl * .5
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (90, 0, 0)), (hf * .5, (10, 0, 0)), (hf, (0, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1), cell=15, angle=45)
    sky = sky * (1 - .3 * ht[..., None])
    # The ring, as in the level: a pale band with a broken line of sea and flecks of land.
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy, rx, ry, tilt = W * .95, H * .98, W * 1.25, H * .9, math.radians(-12)
    X, Y = xx - cx, yy - cy
    Xr, Yr = X * math.cos(tilt) - Y * math.sin(tilt), X * math.sin(tilt) + Y * math.cos(tilt)
    r = np.hypot(Xr / rx, Yr / ry)
    ang = np.arctan2(Yr, Xr)
    width = .012 + .008 * np.clip((-ang - 1.6) / 1.4, 0, 1)
    band = np.clip(1 - np.abs(r - 1) / width, 0, 1) ** .3 * (ang < -.2)
    sea = np.clip(1 - np.abs(r - 1 + width * .1) / (width * .25), 0, 1) * ((np.floor(ang * 25) % 5) != 4)
    land = np.clip(1 - np.abs(r - 1 - width * .45) / (width * .16), 0, 1) * ((np.floor(ang * 40) % 4) == 1)
    fade = np.clip((hy - yy) / (H * .1), 0, 1)
    ring = np.ones((H, W, 3)) * hs.C('FFF2EA')
    ring = pr.over(ring, np.ones_like(ring) * hs.C('3A5AA8'), sea * .9)
    ring = pr.over(ring, np.ones_like(ring) * hs.C('5A9A60'), land * .85)
    sky = pr.over(sky, ring, band * fade * .95)
    stars = pr.particles((W, H), 200, 9, radius=(.6, 1.6), region=(0, 0, 1, .25), bright=(.2, .9), soft=.5)
    sky += stars[..., None] * .5

    rgb = hs.paint(o, cam, sky, {
        MID: dict(stops=[(0, '120A20'), (.6, '24143A'), (1, '402460')], rim=((.2, .3, 1), 'FFA060', 1.1), rim_pow=3, glow='FFC070'),
        SHIP: dict(stops=[(0, '2A1A3A'), (1, '4A2E5A')], haze=.3, haze_col='A03A6A', glow='FFE0A0'),
        FG: dict(stops=[(0, '0C0A12'), (.6, '1C1828'), (1, '34304A')], rim=((.3, .3, 1), 'FFB070', 1.0), glow='FFE8B0'),
        BACK: dict(stops=[(0, '2A1438'), (1, '4A2450')], haze=.25, haze_col='C05A6A', rim=((0, 1, .5), 'FF9A70', .4)),
        FAR: dict(stops=[(0, '6A3060'), (1, '8A4466')], haze=.45, haze_col='E07A6A'),
        SNOW: dict(stops=[(0, 'B898C0'), (1, 'E8C8D8')], n=2),
    })
    f = (1 - np.exp(-(np.maximum(o['depth'] - 20, 0) / 220))) * pr.layer_alpha(o, SNOW)
    rgb = rgb * (1 - f[..., None]) + hs.C('F0A880') * f[..., None]
    sh = hs.halftone(np.clip(1 - pr.layer_alpha(o, SNOW) * 0 - (np.arange(H)[:, None] / H - hf) * 3, 0, 1) * pr.layer_alpha(o, SNOW) * .5, cell=12, angle=15)
    rgb = rgb * (1 - .25 * sh[..., None])
    rgb = pr.bloom(rgb, hs.glow_of(o, 'FFC070', [MID, FG, SHIP], 1.0), radii=(3, 10, 30), weights=(.8, .5, .35))
    spray = pr.particles((W, H), 400, 3, radius=(1, 4), region=(.0, .55, .45, .7), bright=(.2, .8), soft=1.2)
    rgb += spray[..., None] * hs.C('FFE8F0') * .5

    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.58, (0, 0, 0)), (.68, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .82 * dark[..., None]) + .82 * dark[..., None] * hs.C('1C0E2A')
    xol = 'sci'
    y = int(H * .775)
    y = int(H * .705)
    size = hs.fit('ASSAULT', xol, W * .92, 260, tracking_em=.02)
    tm = np.maximum(hs.title_mask('RING', xol, int(size * 1.15), (W / 2, y), tracking=int(size * .3)),
                    hs.title_mask('ASSAULT', xol, size, (W / 2, y + size * 1.02), tracking=int(size * .02)))
    am = hs.title_mask('JOHN B', 'artist', 54, (W / 2, y - size * .9), tracking=14)
    sub = hs.title_mask('HALO  THEME', 'artist', 42, (W / 2, y + size * 1.72), tracking=12)
    out = pr.stroke_mask(tm, 6)
    rgb = rgb * (1 - .55 * pr.blur(out, 24)[..., None])
    rgb = pr.over(rgb, np.ones_like(rgb) * hs.C('1A0C24'), out)
    steel = pr.metal_fill(tm, (255, 255, 255), (190, 196, 214), (110, 112, 140), y - size * .6, y + size * 1.5, bevel=1.1, bevel_radius=2, horizon=.52)
    rgb = pr.over(rgb, steel, tm)
    rgb = pr.over(rgb, np.ones_like(rgb) * hs.C('FFD8A8'), am)
    rgb = pr.over(rgb, np.ones_like(rgb) * hs.C('FFB890'), sub)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     JOHN B  "HALO THEME"',
                           'THE BEACH    THE LANDING ZONE    THE VAULT    THE BRIDGE OF LIGHT    THE HALL    THE SNOW CANYON',
                           'THE WALKER    THE ESCAPE    NO MUSIC INCLUDED'], 'C08A9A', y=.905, size=34)
    rgb = hs.finish(rgb, 41, wear=.12)
    return rgb
