"""Saga poster, house style: a walker striding at the viewer over the snow field, a second in the haze, snow speeders
banking in low with their bolts; ice-blue and white with the title in heavy yellow outline capitals."""

import numpy as np
from gunkata.modelkit import Node
from gunkata.levels import saga_models as S
from gunkata.levels.saga_palette import Palette

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    p = Palette(True)
    paints = pr.Paints(main='C6D6E6', glow='FFFFFF', packs=[pr.REPO / 'gunkata/levels/saga/packs'])
    WALK, WALK2, SPEED, RIDGE, SNOW, BOLT = 1, 2, 3, 4, 5, 6
    m = []
    m += pr.node_mesh(S.view_walker(), paints, at=(1.0, 0, 34), yaw=152, layer=WALK)
    m += pr.node_mesh(S.view_walker(), paints, at=(-22, 0, 75), yaw=165, layer=WALK2)
    m += pr.node_mesh(S.view_walker(), paints, at=(26, 0, 110), yaw=190, scale=1.0, layer=RIDGE)
    for at, yaw, roll in (((-9, 17, 44), 125, 30), ((-17, 22, 60), 132, 24)):
        n = Node('s'); S.snow_speeder(n, p)
        m += pr.node_mesh(n, paints, at=at, yaw=yaw, roll=roll, scale=1.05, layer=SPEED)
    for i, (x, z, v, s) in enumerate([(-40, 140, 0, 2.6), (30, 160, 1, 2.8), (-5, 190, 2, 3.0), (60, 130, 1, 2.2), (-70, 120, 2, 2.4)]):
        n = Node(f'r{i}'); S.ridge(n, p, variant=v)
        m += pr.node_mesh(n, paints, at=(x, 0, z), yaw=i * 47, scale=s, layer=RIDGE)
    g = np.array([[[-400, 0, -10], [400, 0, -10], [400, 0, 600]], [[-400, 0, -10], [400, 0, 600], [-400, 0, 600]]])
    m.append(pr.Mesh(g, (230, 236, 244), 0, SNOW, 'snow', rim=0))
    # Bolts from the speeders' guns and the walker's chin guns.
    bolts = []
    def bolt(a, b, w=.08):
        a, b = np.array(a, float), np.array(b, float)
        d = b - a; up = np.array([0, w, 0])
        return [[a - up, a + up, b + up], [a - up, b + up, b - up]]
    bolts += bolt((-7.2, 16.5, 46), (-1, 12.5, 58), .07)
    bolts += bolt((-15, 21.5, 62), (-9, 17.5, 74), .07)
    bolts += bolt((-2.2, 7.4, 24), (-6.5, 3.0, 10), .07)
    bolts += bolt((-1.0, 7.3, 24.2), (-4.0, 2.6, 8), .07)
    m.append(pr.Mesh(np.array(bolts), (255, 70, 50), 1.0, BOLT, 'bolts', rim=0))

    cam = pr.Camera((0, .8, 0), (0, 7.5, 30), fov=62, size=(W, H), shift=(0, .17))
    o = pr.shade(cam, m, ssaa=2, key=(-.6, .6, -.5), key_amt=.85, ambient=.4)

    bg = hs.vgrad([(0, '1C2E4A'), (.2, '3E5A80'), (.42, '8AA6C8'), (.56, 'DCE8F4'), (.6, 'FFFFFF'), (1, 'FFFFFF')])
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (150, 0, 0)), (.35, (40, 0, 0)), (.55, (0, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1), cell=15, angle=-30)
    bg = bg * (1 - .3 * ht[..., None])

    rgb = hs.paint(o, cam, bg, {
        WALK: dict(stops=[(0, '0C1420'), (.55, '1E2C40'), (1, '42587A')], rim=((-.5, .6, 1), 'FFFFFF', .7), rim_pow=3, glow='FF5A3A'),
        WALK2: dict(stops=[(0, '3E5674'), (1, '5A7494')], haze=.3, haze_col='8AA6C8'),
        RIDGE: dict(stops=[(0, '8AA0BE'), (1, 'B4C6DC')], haze=.45, haze_col='DCE8F4'),
        SPEED: dict(stops=[(0, '101822'), (.6, '24324A'), (1, '5A6E8A')], rim=((0, 1, .5), 'FFFFFF', .6), glow='FF8A40'),
        SNOW: dict(stops=[(0, 'C8D8EA'), (1, 'F4F8FF')], n=2),
        BOLT: dict(stops=[(0, 'FF5A3A'), (1, 'FFB0A0')], n=0, glow='FF5A3A'),
    })
    f = (1 - np.exp(-(np.maximum(o['depth'] - 20, 0) / 160))) * pr.layer_alpha(o, SNOW)
    rgb = rgb * (1 - f[..., None]) + C('FFFFFF') * f[..., None]
    sh = hs.halftone(np.clip((np.arange(H)[:, None] / H - .6) * 2.2, 0, 1) * np.ones((1, W)) * pr.layer_alpha(o, SNOW) * .45, cell=12, angle=15)
    rgb = rgb * (1 - .25 * sh[..., None]) + .0
    rgb = pr.bloom(rgb, hs.glow_of(o, 'FF4A30', [BOLT, WALK, SPEED], 1.2), radii=(2, 8, 24), weights=(.9, .6, .35))
    flakes = pr.particles((W, H), 700, 3, radius=(.8, 2.8), bright=(.3, .9), soft=.8)
    rgb = rgb * (1 - flakes[..., None] * .5) + flakes[..., None] * .5

    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.57, (0, 0, 0)), (.66, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .88 * dark[..., None]) + .88 * dark[..., None] * C('0E1626')
    bow = 'heavy'
    y = int(H * .79)
    y = int(H * .70)
    size = hs.fit('REBEL', bow, W * .8, 270, tracking_em=.02)
    tm = np.maximum(hs.title_mask('REBEL', bow, size, (W / 2, y), tracking=int(size * .02)),
                    hs.title_mask('RUN', bow, size, (W / 2, y + size * .9), tracking=int(size * .06)))
    am = hs.title_mask('WAVES GREY', 'artist', 50, (W / 2, y - size * .78), tracking=20)
    sub = hs.title_mask('MAIN  THEME', 'artist', 42, (W / 2, y + size * 1.45), tracking=16)
    inner = np.clip(tm - pr.blur(1 - tm, 1) * 0, 0, 1)
    ring = np.clip(pr.stroke_mask(tm, 7) - tm, 0, 1)
    ring2 = np.clip(pr.stroke_mask(tm, 13) - pr.stroke_mask(tm, 7), 0, 1)
    rgb = pr.glow(rgb, pr.stroke_mask(tm, 7), (255, 200, 40), 26, .5)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('FFD21A'), ring)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('0A0A10'), ring2)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('0A0A10'), tm)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('DCE8F4'), am)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('FFD21A'), sub)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     WAVES GREY  "MAIN THEME"',
                           'THE DESERT    THE ICE    THE WALKERS    THE FOREST    THE CHASE    THE BUNKER',
                           'CHARTED IN GUNKATA    NO MUSIC INCLUDED'], '7A90B0', y=.905, size=34)
    rgb = hs.finish(rgb, 81, wear=.12)
    return rgb
