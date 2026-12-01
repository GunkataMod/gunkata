"""Fates poster, house style: the black helmet hanging over the lava works like a storm, its lenses lit red; a rank of
droids small on the causeway below; lava rivers; title in tall tracked capitals."""

import numpy as np
from gunkata.modelkit import Node
from gunkata.levels import fates_finale as F, fates_lava as L, fates_crowd as K
from gunkata.levels.fates_palette import Palette

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    p = Palette(True)
    paints = pr.Paints(main='4A2016', glow='FF7040', packs=[pr.REPO / 'gunkata/levels/fates/packs'])
    HELM, CONE, TOWER, DROID, GROUND, LAVA = 1, 2, 3, 4, 5, 6
    m = []
    m += pr.node_mesh(F.view_helmet(modkit=True), paints, at=(0, 17.5, 64), scale=3.0, pitch=-14, layer=HELM)
    for x, z, s in ((-34, 120, 1.3), (36, 140, 1.5), (-6, 190, 1.9)):
        n = Node('c'); L._cone(n, p)
        m += pr.node_mesh(n, paints, at=(x, -1, z), yaw=(0 if x < 0 else 180), scale=s, layer=CONE)
    for x, z, yaw, f in ((-13, 50, 30, L._tower), (14, 46, -20, L._gantry), (-22, 80, 0, L._gantry)):
        n = Node('t'); f(n, p)
        m += pr.node_mesh(n, paints, at=(x, 0, z), yaw=yaw, layer=TOWER)
    for i, x in enumerate((-3.3, 3.3)):
        m += pr.node_mesh(K.view_rank(modkit=True), paints, at=(x, 0, 22), yaw=180, scale=1.0, layer=DROID)
    g = np.array([[[-400, 0, -10], [400, 0, -10], [400, 0, 600]], [[-400, 0, -10], [400, 0, 600], [-400, 0, 600]]])
    m.append(pr.Mesh(g, (60, 30, 24), 0, GROUND, 'ground', rim=0))
    # Lava rivers: glowing ribbons winding toward the cones.
    rng = np.random.default_rng(3)
    lava = []
    for side in (-1, 1):
        x = side * 6.0
        for z in np.arange(8, 260, 4.0):
            x2 = x + rng.uniform(-1.6, 1.6) + side * .5
            w = .7 + z * .01
            lava += [[[x - w, .01, z], [x + w, .01, z], [x2 + w, .01, z + 4]], [[x - w, .01, z], [x2 + w, .01, z + 4], [x2 - w, .01, z + 4]]]
            x = x2

    # A causeway under the droids.
    cw = np.array([[[-4.5, .02, 4], [4.5, .02, 4], [4.5, .02, 40]], [[-4.5, .02, 4], [4.5, .02, 40], [-4.5, .02, 40]]])
    m.append(pr.Mesh(cw, (40, 24, 22), 0, GROUND, 'causeway', rim=0))

    cam = pr.Camera((0, 1.6, 0), (0, 14, 40), fov=64, size=(W, H), shift=(0, .15))
    o = pr.shade(cam, m, ssaa=2, key=(-.3, .6, -.7), key_amt=.8, ambient=.35)

    # Background: ash sky, red to black, a glow behind the helmet.
    bg = hs.vgrad([(0, '0A0204'), (.25, '3A0806'), (.48, 'A0200C'), (.6, 'E0501C'), (.66, 'FF9A40'), (1, '200604')])
    bg += .5 * pr.radial((W, H), (.5, .3), .5, 2.0)[..., None] * C('FF3018')
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (0, 0, 0)), (.45, (180, 0, 0)), (.62, (0, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1),
                     cell=16, angle=35)
    bg = bg * (1 - .35 * ht[..., None])

    rgb = hs.paint(o, cam, bg, {
        HELM: dict(stops=[(0, '030203'), (.6, '0A0607'), (1, '24100F')], rim=((0, -1, -.4), 'FF5A28', .7), rim_pow=3, glow='FF2A1A'),
        CONE: dict(stops=[(0, '1A0604'), (1, '4A1208')], haze=.45, haze_col='B02810', rim=((0, 1, 0), 'FF7A30', .5)),
        TOWER: dict(stops=[(0, '0C0404'), (1, '2A0E0A')], haze=.15, haze_col='A02010', rim=((0, .3, 1), 'FF9040', .7), glow='FFB050'),
        DROID: dict(stops=[(0, '0A0404'), (1, '22100C')], rim=((0, .6, 1), 'FFA050', 1.0), glow='FF3020'),
        GROUND: dict(stops=[(0, '120404'), (1, '2E0C08')], n=2, haze=.1, haze_col='A02010'),
        LAVA: dict(stops=[(0, 'FF6A20'), (1, 'FFC060')], n=0, glow='FFB050'),
    })
    # Depth haze on the ground toward the horizon glow.
    f = (1 - np.exp(-(np.maximum(o['depth'] - 20, 0) / 160))) * o['mask'] * (1 - pr.layer_alpha(o, HELM))
    rgb = rgb * (1 - f[..., None]) + C('C0361A') * f[..., None]
    glowsrc = hs.glow_of(o, 'FF4020', [HELM, DROID], 1.4) + hs.glow_of(o, 'FF8A30', [LAVA, TOWER], .9)
    rgb = pr.bloom(rgb, glowsrc, radii=(3, 12, 40), weights=(.9, .6, .45))
    # Embers.
    emb = pr.particles((W, H), 500, 5, radius=(1, 3.5), region=(0, .3, 1, .9), bright=(.3, 1), soft=1)
    rgb += emb[..., None] * C('FF8A40') * .8

    # Title: tall tracked capitals, white-hot to red.
    fn = 'tall'
    y = int(H * .765)
    size = hs.fit('DARKNESS', fn, W * .9, 300, tracking_em=.12)
    tm = hs.title_mask('DARKNESS', fn, size, (W / 2, y), tracking=int(size * .12))
    sm = hs.title_mask('FALL  TO', fn, int(size * .42), (W / 2, y - size * .62), tracking=int(size * .42 * .5))
    am = hs.title_mask('APASHE', 'artist', 46, (W / 2, y - size * .98), tracking=24)
    both = np.maximum(tm, sm)
    rgb = rgb * (1 - .5 * pr.blur(both, 26)[..., None])
    rgb = pr.glow(rgb, both, (255, 60, 30), 22, .9)
    fill = hs.ramp(np.clip((np.arange(H)[:, None] - (y - size * .5)) / size, 0, 1) * np.ones((1, W)), [(0, 'FFF4E0'), (.55, 'FF9A70'), (1, 'E02818')])
    rgb = pr.over(rgb, fill, both)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('FFD0B0'), am)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     APASHE  "DUEL OF THE FATES"',
                           'THE LASER GATES    THE GENERATOR SHAFT    THE SEA CITY    THE LAVA WORKS    THE HELMET',
                           'CHARTED IN GUNKATA    A LEVEL OF EIGHT PLACES    NO MUSIC INCLUDED'], 'B05040', y=.875, size=34)
    rgb = hs.finish(rgb, 21, wear=.16)
    return rgb
