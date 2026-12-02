"""Rapture poster, house style: the diving-suit guardian as a black silhouette with amber portholes, the girl at its
side, a deco sunburst behind, the city's towers in teal haze planes, light falling from the surface."""

import math
import numpy as np
from gunkata.modelkit import Node, euler
from gunkata.levels import rapture_models as M, rapture_guardian as G, rapture_palette as RP

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    p = RP.Palette(True)
    paints = pr.Paints(main='4E6A6E', glow='A8FFF0', packs=[pr.REPO / 'gunkata/levels/rapture/packs/sunkencity.revellers'])
    GUARD, GIRL, NEAR, MIDT, FAR, WHALE, FLOOR = 1, 2, 3, 4, 5, 6, 7
    m = []
    g = G.guardian('Guard', p)
    pose = {'GuardBit': {'scale': (1, 1, .42)}, 'GuardArm': {'rot': euler(x=50, y=35)}}
    m += pr.node_mesh(g.root, paints, at=(-.4, 0, 8.6), yaw=188, layer=GUARD, pose=pose)
    girl = Node('Girl'); G.girl(girl, p)
    m += pr.node_mesh(girl, paints, at=(1.25, 0, 7.4), yaw=196, layer=GIRL)
    rng = np.random.default_rng(4)
    for x, z, high, sign, v, layer in [(-12, 30, 34, 'pink', 0, NEAR), (13, 32, 30, 'teal', 1, NEAR),
                                       (-20, 45, 44, 'green', 2, MIDT), (22, 50, 40, 'pink', 3, MIDT), (-4, 70, 52, 'teal', 1, MIDT),
                                       (-36, 80, 46, 'pink', 2, FAR), (34, 90, 56, 'green', 1, FAR), (12, 110, 62, 'pink', 0, FAR),
                                       (-18, 120, 58, 'teal', 3, FAR)]:
        n = Node('T'); M.tower(n, p, high=high, wide=7 + v, sign=sign, variant=v, below=4)
        m += pr.node_mesh(n, paints, at=(x, 0, z), yaw=(40 if x < 0 else 140) + rng.uniform(-10, 10), layer=layer)
    wh = Node('Whale'); M.whale(wh, p)
    m += pr.node_mesh(wh, paints, at=(-1, 21, 66), yaw=-80, pitch=-6, roll=8, scale=1.3, layer=WHALE)
    floor = np.array([[[-200, 0, -10], [200, 0, -10], [200, 0, 400]], [[-200, 0, -10], [200, 0, 400], [-200, 0, 400]]])
    m.append(pr.Mesh(floor, (30, 50, 50), 0, FLOOR, 'floor', rim=0))

    cam = pr.Camera((0, .9, 0), (0, 7.5, 30), fov=60, size=(W, H), shift=(0, .19))
    o = pr.shade(cam, m, ssaa=2, key=(.2, 1, .2), key_amt=.8, ambient=.4)

    # The sea: bright teal at the surface, deep below; a deco sunburst of light behind the guardian.
    bg = hs.vgrad([(0, 'BFFFF0'), (.12, '5FD6CC'), (.35, '1F8C8C'), (.62, '0E4A52'), (.75, '072A30'), (1, '021216')])
    (gx, gy), _ = cam.project(np.array([-.4, 2.6, 8.6]))
    yy, xx = np.mgrid[0:H, 0:W]
    ang = np.arctan2(xx - gx, gy - yy)
    burst = ((np.floor((ang + math.pi) / (math.pi / 18)) % 2) == 0).astype(float)
    burst *= np.clip(1 - np.hypot(xx - gx, yy - gy) / (H * .55), 0, 1) ** 1.2
    bg = bg + .16 * burst[..., None] * C('FFE6A8')
    bg += .3 * pr.rays((W, H), (.5, -.05), 18, 3, spread=(-.45, .45), width=(.01, .03), length=1.1)[..., None] * C('C8FFF4')
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (0, 0, 0)), (.3, (160, 0, 0)), (.7, (40, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1), cell=14, angle=20)
    bg = bg * (1 - .22 * ht[..., None])

    rgb = hs.paint(o, cam, bg, {
        GUARD: dict(stops=[(0, '0A0604'), (.6, '1E120C'), (1, '4A2E1A')], rim=((0, 1, .6), 'FFD38A', 1.0), rim_pow=3, glow='FFC860'),
        GIRL: dict(stops=[(0, '0A0808'), (1, '28201C')], rim=((0, 1, .6), 'FFE0A0', 1.0), glow='FFE8A0'),
        NEAR: dict(stops=[(0, '06262A'), (1, '0F3E42')], rim=((0, 1, 0), '7FF0E0', .35), glow='C08A4A', haze=.05, haze_col='0E4A52'),
        MIDT: dict(stops=[(0, '0D4A50'), (1, '1A6468')], glow='FFC070', haze=.25, haze_col='1F8C8C'),
        FAR: dict(stops=[(0, '2A8A8A'), (1, '3FA6A0')], glow='FFE0A0', haze=.45, haze_col='5FD6CC'),
        WHALE: dict(stops=[(0, '2E8E8C'), (1, '4AAAA4')], haze=.4, haze_col='7FE6DA'),
        FLOOR: dict(stops=[(0, '041418'), (1, '082228')], n=2),
    })
    glowsrc = hs.glow_of(o, 'FFB860', [GUARD, GIRL], 1.5) + hs.glow_of(o, 'FF9AC8', [NEAR, MIDT], .5)
    rgb = pr.bloom(rgb, glowsrc, radii=(3, 12, 36), weights=(.9, .6, .4))
    snow = pr.particles((W, H), 700, 7, radius=(.8, 2.4), bright=(.15, .6))
    rgb += snow[..., None] * C('C8FFF4') * .5
    bub = pr.particles((W, H), 50, 11, radius=(3, 9), region=(.25, .1, .75, .45), bright=(.25, .6), soft=1.5)
    rgb += bub[..., None] * C('D8FFFF') * .4

    # Title: deco gold capitals, dark outline; the artist line above.
    fut, fut_light = fonts.face('deco'), fonts.face('deco-light')
    y = int(H * .765)
    size = hs.fit('SUNKEN', fut, W * .9, 236, tracking_em=.06)
    y = int(H * .715)
    tm = np.maximum(hs.title_mask('SUNKEN', fut, size, (W / 2, y), tracking=int(size * .06)),
                    hs.title_mask('CITY', fut, size, (W / 2, y + size * .92), tracking=int(size * .3)))
    am = hs.title_mask('CARAVAN PALACE', fut_light, 50, (W / 2, y - size * .66), tracking=18)
    out = pr.stroke_mask(tm, 7)
    rgb = rgb * (1 - .6 * pr.blur(out, 20)[..., None])
    rgb = pr.over(rgb, np.ones_like(rgb) * C('120804'), out)
    gold = pr.metal_fill(tm, (255, 244, 200), (230, 176, 80), (160, 100, 36), y - size * .5, y + size * 1.4, bevel=.9, bevel_radius=3, horizon=.5)
    rgb = pr.over(rgb, gold, tm)
    rule = np.zeros((H, W)); ry = int(y + size * 1.48)
    rule[ry - 2:ry + 2, int(W * .2):int(W * .8)] = 1
    rgb = pr.over(rgb, np.ones_like(rgb) * C('E0B060'), rule)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('F4E2B8'), am)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     CARAVAN PALACE  "CLASH"',
                           'THE LIGHTHOUSE    THE DIVE    THE CITY    THE WELCOME HALL    THE ARCADE    THE THEATRE',
                           'THE PROMENADE    THE CORE    NO MUSIC INCLUDED'], 'C0A070', y=.905, size=34)
    rgb = hs.finish(rgb, 31, wear=.12)
    return rgb
