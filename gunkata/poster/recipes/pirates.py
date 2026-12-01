"""Pirates poster, house style: the black ship under a huge moon, tattered sails against it, the beast's tentacles
rearing out of a black sea round her; indigo night, bone-gold moon, a weathered serif title."""

import numpy as np
from gunkata.modelkit import Node
from gunkata.levels import pirates_ships as SH, pirates_beast as B
from gunkata.levels.pirates_palette import Palette

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    p = Palette(True)
    paints = pr.Paints(main='36507A', glow='E8F4FF', packs=[pr.REPO / 'gunkata/levels/pirates/packs'])
    SHIP, TENT, TENT2, SEA, FLASH = 1, 2, 3, 4, 5
    m = []
    ship = Node('S'); SH.black_ship(ship, p, holes=True)
    m += pr.node_mesh(ship, paints, at=(2, -1.0, 74), yaw=-62, roll=-6, layer=SHIP)
    rng = np.random.default_rng(7)
    for i, (x, z, high, out, layer) in enumerate([(-9, 58, 30, (.95, -.2), TENT), (24, 80, 30, (-.9, -.1), TENT),
                                                   (-34, 100, 24, (.9, .1), TENT2), (40, 104, 26, (-.9, .1), TENT2),
                                                   (-12, 40, 13, (.9, -.3), TENT), (13, 44, 14, (-.9, -.3), TENT)]):
        n = Node(f't{i}')
        pts = B.curl((0, 0, 0), None, out, high, turns=.68 + .06 * (i % 2), steps=16)
        B.limb(n.shape(p.iron), n.shape(p.bone), pts, .9 + high * .035, .06, (-out[0], 0, -out[1]), shine=n.shape(p.moon))
        m += pr.node_mesh(n, paints, at=(x, -3, z), layer=layer)
    sea = np.array([[[-600, 0, -10], [600, 0, -10], [600, 0, 900]], [[-600, 0, -10], [600, 0, 900], [-600, 0, 900]]])
    m.append(pr.Mesh(sea, (20, 30, 50), 0, SEA, 'sea', rim=0))

    cam = pr.Camera((0, 2.0, 0), (0, 16, 60), fov=56, size=(W, H), shift=(0, .14))
    o = pr.shade(cam, m, ssaa=2, key=(.2, .6, 1), key_amt=.7, ambient=.4)

    (hx, hy), _ = cam.project(np.array([0, 0, 4000.0]))
    hf = hy / H
    bg = hs.vgrad([(0, '05061A'), (.3, '161A48'), (hf - .1, '2E3A78'), (hf, '6A7AB0'), (1, '05061A')])
    (mx, my), _ = cam.project(np.array([4, 70, 74 + 260]))
    moonl, disc = hs.sun((mx / W, my / H), 390, 'FFF0C8', glow=1.7, core=0)
    moon_fill = hs.ramp(np.clip((np.arange(H)[:, None] - (my - 390)) / 780, 0, 1) * np.ones((1, W)), [(0, 'FFF6DA'), (1, 'E8C27A')])
    crater = hs.halftone(np.clip(hs.noise((H, W), 9, octaves=(6, 12, 24)) * 1.5, 0, 1) * .5, cell=11, angle=20)
    moon_fill = moon_fill * (1 - .12 * crater[..., None])
    bg = bg * (1 - disc[..., None]) + disc[..., None] * moon_fill
    bg += moonl * .35
    cl = np.clip(hs.noise((H, W), 13, octaves=(3, 6, 12, 24)) * 1.6 - .2, 0, 1) * pr.vgrad((W, H), [(0, (255, 0, 0)), (hf * .8, (160, 0, 0)), (hf, (0, 0, 0)), (1, (0, 0, 0))])[..., 0]
    bg = bg * (1 - .55 * cl[..., None]) + .55 * cl[..., None] * C('0E1236')
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (120, 0, 0)), (.35, (30, 0, 0)), (.55, (0, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1), cell=14, angle=45)
    bg = bg * (1 - .3 * ht[..., None])

    rgb = hs.paint(o, cam, bg, {
        SHIP: dict(stops=[(0, '03040C'), (.6, '080A1A'), (1, '141A34')], rim=((.3, .6, 1), 'FFE6B0', .5), rim_pow=4, glow='FFC060'),
        TENT: dict(stops=[(0, '04050C'), (.6, '0A0E20'), (1, '161E3C')], rim=((-.6, .6, 0), 'C8F0FF', .7), rim_pow=3, glow='9FD8F0'),
        TENT2: dict(stops=[(0, '1E2652'), (1, '34407A')], haze=.3, haze_col='3E4A8A', glow='D8F8FF'),
        SEA: dict(stops=[(0, '05061A'), (1, '0E1436')], n=2),
    })
    # Moonlight on the water: a broken column of glints under the moon.
    yy, xx = np.mgrid[0:H, 0:W]
    sea_a = pr.layer_alpha(o, SEA)
    streak = np.exp(-((xx - mx) / (40 + (yy - hy) * .9)) ** 2) * (yy > hy)
    from PIL import Image as _I, ImageDraw as _D
    gi = _I.new('L', (W, H), 0); gd = _D.Draw(gi)
    for k in range(260):
        yv = hy + (rng.random() ** 1.6) * (H * .74 - hy)
        spread = 30 + (yv - hy) * .55
        xv = mx + rng.normal(0, spread * .45)
        ln = rng.uniform(8, 40) * (1 + (yv - hy) / 300)
        gd.line((xv - ln, yv, xv + ln, yv), fill=int(rng.uniform(120, 255)), width=max(1, int(1 + (yv - hy) / 220)))
    glint = np.asarray(gi, float) / 255 * sea_a
    rgb += glint[..., None] * C('FFE8B0') * .7
    rgb = pr.bloom(rgb, hs.glow_of(o, 'FFC060', [SHIP], 1.2) + hs.glow_of(o, 'B8F4FF', [TENT, TENT2], .4), radii=(3, 12), weights=(.7, .4))
    spray = pr.particles((W, H), 300, 15, radius=(1, 3.5), region=(0, hf - .05, 1, hf + .04), bright=(.2, .8), soft=1)
    rgb += spray[..., None] * C('C8E8FF') * .5

    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.66, (0, 0, 0)), (.74, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .75 * dark[..., None]) + .75 * dark[..., None] * C('04050F')
    fn = 'serif-italic'
    y = int(H * .79)
    size = hs.fit('Black Tide', fn, W * .88, 230)
    tm = hs.title_mask('Black Tide', fn, size, (W / 2, y))
    am = hs.title_mask('BLASTERJAXX', 'serif', 46, (W / 2, y - size * .88), tracking=16)
    sub = hs.title_mask("HE'S  A  PIRATE", 'serif', 40, (W / 2, y + size * .72), tracking=12)
    wear = (hs.noise((H, W), 101, octaves=(48, 96, 192)) > .5).astype(float) * (pr.blur(tm, 3) < .95)
    rgb = rgb * (1 - .55 * pr.blur(tm, 22)[..., None])
    rgb = pr.over(rgb, np.ones_like(rgb) * C('020208'), pr.stroke_mask(tm, 5))
    gold = pr.metal_fill(tm, (255, 246, 214), (230, 190, 110), (150, 100, 40), y - size * .6, y + size * .45, bevel=.9, bevel_radius=3, horizon=.55)
    rgb = pr.over(rgb, gold, tm * (1 - .85 * wear))
    rgb = pr.over(rgb, np.ones_like(rgb) * C('E8D8B0'), am)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('C8B080'), sub)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     BLASTERJAXX  "HE\'S A PIRATE"',
                           'THE BEACH    THE TOWN    THE HARBOUR BURNING    THE CAVE    THE SHIP BATTLE    THE MAELSTROM',
                           'THE BEAST    CHARTED AT 135 BPM    NO MUSIC INCLUDED'], '8A90B0', y=.89, size=34)
    rgb = hs.finish(rgb, 61, wear=.16)
    return rgb
