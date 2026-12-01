"""Genesis poster, house style: the black helicopter bursting through the atrium glass after hours, glass flying,
its searchlight raking the dance floor where the party goes on in silhouette under the mirrorball."""

import math
import numpy as np
from gunkata.modelkit import Node
from gunkata.hotel_stunts import _helicopter
from gunkata.hotel_life import _dancer
from gunkata.hotel_dressing import Palette

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    p = Palette(True)
    paints = pr.Paints(main='5B3A66', glow='F0B4FF')
    sc = ctx.scene('Genesis - Hotel After Hours.zip')
    HELI, GLASS, BALL, CROWD, SKY, FLOOR, SHARD = 1, 2, 3, 4, 5, 6, 7
    m = []
    heli = Node('H'); _helicopter(heli, p, 'H', 'x', 1.0)
    m += pr.node_mesh(heli, paints, at=(1.6, 10.5, 19), yaw=118, pitch=-4, roll=18, scale=1.5, layer=HELI)
    # The atrium's glass wall behind: mullions in a grid, a gap where the helicopter broke through.
    bars = []
    def box(c, s):
        x, y, z = c; a, b, d = s[0] / 2, s[1] / 2, s[2] / 2
        v = [(x + i * a, y + j * b, z + k * d) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        out = []
        for f in faces:
            q = [v[i] for i in f]
            out += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
        return out
    for x in np.arange(-24, 25, 3.0):
        bars += box((x, 14, 24), (.25, 28, .25))
    for y in np.arange(0, 29, 3.0):
        bars += box((0, y, 24), (50, .22, .25))
    bars = np.array(bars)
    hole = np.hypot(bars[..., 0].mean(1) - 1.5, (bars[..., 1].mean(1) - 10) * 1.3) > 4.6
    m.append(pr.Mesh(bars[hole], (20, 10, 26), 0, GLASS, 'mullions', rim=0))
    # The mirrorball, from the level, hung up to the left.
    for name in ('HotelMirrorballLeft', 'HotelMirrorballRight', 'HotelMirrorballMount'):
        ms, _ = pr.prop_meshes(sc, name, 150.0, layer=BALL)
        m += pr.moved(ms, (-3.0, 4.4, 15 - 509), layer=BALL)
    # The dance floor crowd.
    rng = np.random.default_rng(5)
    for i in range(40):
        d = Node(f'D{i}'); _dancer(d, p, (rng.uniform(60, 175), rng.uniform(60, 175)))
        x = rng.uniform(-10, 10); z = rng.uniform(11, 20)
        m += pr.node_mesh(d, paints, at=(x, 0, z), yaw=90 + rng.uniform(-30, 30), scale=rng.uniform(.95, 1.08), layer=CROWD)
    floor = np.array([[[-60, 0, -5], [60, 0, -5], [60, 0, 24]], [[-60, 0, -5], [60, 0, 24], [-60, 0, 24]]])
    m.append(pr.Mesh(floor, (60, 40, 70), 0, FLOOR, 'floor', rim=0))
    # Glass shards flying out from the hole toward the viewer.
    sh = []
    for i in range(160):
        c = np.array([1.5, 10, 23.5]) + rng.normal(0, 1, 3) * np.array([4.5, 3.5, 3.5]) - np.array([0, 0, abs(rng.normal(0, 4))])
        a, b = rng.normal(0, .5, 3), rng.normal(0, .5, 3)
        s = rng.uniform(.15, .6)
        sh.append([c, c + a * s, c + b * s])
    m.append(pr.Mesh(np.array(sh), (255, 220, 250), .85, SHARD, 'shards', rim=0))

    cam = pr.Camera((0, 1.0, 0), (0, 8.0, 24), fov=64, size=(W, H), shift=(0, .1))
    o = pr.shade(cam, m, ssaa=2, key=(.2, -.4, -1), key_amt=.8, ambient=.35)

    # Beyond the glass: a magenta night over the city, a golden moon of light where the searchlight looks out.
    bg = hs.vgrad([(0, '12061E'), (.2, '3A0F4E'), (.45, 'A0287A'), (.6, 'FF6AA0'), (.66, 'FFC08A'), (1, '200A24')])
    skyline = np.zeros((H, W))
    x0 = 0
    while x0 < W:
        w = rng.integers(30, 90); h = rng.uniform(.05, .16) * H
        skyline[int(.64 * H - h):int(.66 * H), x0:x0 + w] = 1
        x0 += w + rng.integers(0, 10)
    bg = bg * (1 - skyline[..., None]) + skyline[..., None] * C('4A1446')
    lit = (hs.halftone(np.full((H, W), .25), cell=9, angle=0) > .5) * skyline * (rng.random((H, W)) > .6)
    bg += lit[..., None] * C('FFC870') * .5
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (0, 0, 0)), (.25, (140, 0, 0)), (.55, (30, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1), cell=14, angle=40)
    bg = bg * (1 - .3 * ht[..., None])

    rgb = hs.paint(o, cam, bg, {
        HELI: dict(stops=[(0, '040206'), (.6, '0C0612'), (1, '1E1026')], rim=((0, 1, 0), 'FFB0E0', .7), rim_pow=4, glow='9FE0FF'),
        GLASS: dict(stops=[(0, '120618'), (1, '200C2A')], n=0),
        BALL: dict(stops=[(0, '3A2040'), (.5, 'B080B0'), (1, 'FFF0FF')], n=4, glow='FFE6A0'),
        CROWD: dict(stops=[(0, '07030A'), (1, '12081A')], rim=((0, .5, 1), 'FF8AC8', .7), rim_pow=3),
        FLOOR: dict(stops=[(0, '1A0A20'), (1, '2A1232')], n=2),
        SHARD: dict(stops=[(0, 'FFE0F4'), (1, 'FFFFFF')], n=0, glow='FFE8F8'),
    })
    # The searchlight: a cone from the helicopter's nose down onto the crowd.
    (hx, hy), _ = cam.project(np.array([.2, 9.6, 17.5]))
    (fx, fy), _ = cam.project(np.array([-2.5, 0, 14]))
    yy, xx = np.mgrid[0:H, 0:W]
    dx, dy = fx - hx, fy - hy
    L = math.hypot(dx, dy)
    t = ((xx - hx) * dx + (yy - hy) * dy) / L ** 2
    perp = np.abs((xx - hx) * dy - (yy - hy) * dx) / L
    cone = np.clip(1 - perp / (30 + t * 260), 0, 1) * (t > 0) * np.clip(1.25 - t, 0, 1)
    rgb += .45 * cone[..., None] * C('E8F4FF')
    pool = np.exp(-(((xx - fx) / 300) ** 2 + ((yy - fy) / 70) ** 2))
    rgb += .35 * pool[..., None] * C('E8F4FF') * (1 - pr.layer_alpha(o, CROWD))[..., None]
    rgb = pr.bloom(rgb, hs.glow_of(o, 'FFD8F0', [SHARD, BALL, HELI], 1.0), radii=(2, 8, 30), weights=(.8, .5, .35))
    sparks = pr.particles((W, H), 260, 9, radius=(1, 3), region=(0, .05, .55, .45), bright=(.3, 1), soft=.8)
    rgb += sparks[..., None] * C('FFE0A0') * .6

    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.66, (0, 0, 0)), (.74, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .8 * dark[..., None]) + .8 * dark[..., None] * C('14061A')
    # Title: a hotel sign. HOTEL in tall gold didone capitals, "After Hours" in pink neon script across it.
    y = int(H * .79)
    t1 = hs.title_mask('HOTEL', 'didone', 250, (W / 2, y - 40), tracking=34)
    t2 = hs.title_mask('After Hours', 'script', 168, (W / 2 + 30, y + 92), skew=-.05)
    am = hs.title_mask('JUSTICE', 'didone', 52, (W / 2, y - 220), tracking=26)
    rgb = rgb * (1 - .5 * pr.blur(t1, 18)[..., None])
    gold = pr.metal_fill(t1, (255, 246, 210), (236, 186, 96), (170, 108, 40), y - 160, y + 80, bevel=.8, bevel_radius=3, horizon=.5)
    rgb = pr.over(rgb, gold, t1)
    out2 = np.clip(pr.stroke_mask(t2, 6), 0, 1)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('14061A'), out2 * .9)
    rgb = pr.glow(rgb, t2, (255, 70, 170), 26, 1.0)
    rgb = pr.glow(rgb, t2, (255, 120, 200), 6, .9)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('FFE4F4'), t2)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('F0C890'), am)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     JUSTICE  "GENESIS"',
                           'THE LOBBY    THE BALLROOM    THE CLUB    THE GALLERY    THE SERVICE CORRIDORS    THE GARAGE',
                           'CHARTED AT 117 BPM    NO MUSIC INCLUDED'], 'B07898', y=.89, size=34)
    rgb = hs.finish(rgb, 51, wear=.12)
    return rgb
