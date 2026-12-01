"""Derezzed poster, house style: the blue light cycle leaning out of a hard diagonal, its wall of light running
to the horizon, red rivals behind, the carrier a black wedge overhead; cyan to violet with halftone."""

import numpy as np

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    sc = ctx.scene('Derezzed - Grid Pursuit.zip')
    HERO, RIVAL, SHIP, WORLD = 1, 2, 3, 4
    CYAN = np.array([.55, 1.0, 1.0])
    RED = np.array([1.0, .3, .2])


    def place(name, t, front, x, layer, yaw=0.0):
        ms, (lo, hi) = pr.prop_meshes(sc, name, t, layer=layer)
        for m in ms:
            if m.emissive[0] > 0:
                m.colour[:] = (80, 215, 255) if layer == HERO else (255, 80, 40)
        cx = (lo[0] + hi[0]) / 2
        for m in ms:                                   # stretch the light wall behind the bike four times longer
            z = m.tris[..., 2]
            cut = hi[2] - 3.3
            m.tris[..., 2] = np.where(z < cut, cut + (z - cut) * 4.0, z)
        return pr.moved(ms, (x - cx, 0, front - hi[2]), layer=layer) if not yaw else \
            pr.moved(pr.moved(ms, (x - cx, 0, front - hi[2])), yaw=yaw, pivot=(x, 0, front), layer=layer)


    meshes = []
    if sc is not None:          # the cycles and the carrier are taken from the built level, as they stand then
        meshes += place('GridLightCycle2', 34.6, 0.0, .5, HERO, yaw=10)
        meshes += place('GridLightCycle3', 51.2, -9.0, -2.4, RIVAL, yaw=-4)
        meshes += place('GridLightCycle9', 97.5, -22.0, 4.2, RIVAL, yaw=3)
        ship, (lo, hi) = pr.prop_meshes(sc, 'GridRelayCarrier', 97.5, layer=SHIP)
        c = (lo + hi) / 2
        meshes += pr.moved(ship, (-c[0] + 4, -c[1] + 21, -c[2] - 52), layer=SHIP)
    # The grid floor: a dark plane and lines of light every four metres.
    floor = np.array([[[-300, 0, 40], [300, 0, 40], [300, 0, -600]], [[-300, 0, 40], [300, 0, -600], [-300, 0, -600]]])
    meshes.append(pr.Mesh(floor, (4, 9, 16), 0, 0, 'floor', rim=0))
    lines = []
    wd = .022
    for x in np.arange(-120, 121, 4.0):
        lines += [[[x - wd, .004, 40], [x + wd, .004, 40], [x + wd, .004, -600]], [[x - wd, .004, 40], [x + wd, .004, -600], [x - wd, .004, -600]]]
    for z in np.arange(-600, 41, 4.0):
        lines += [[[-300, .004, z - wd], [300, .004, z - wd], [300, .004, z + wd]], [[-300, .004, z - wd], [300, .004, z + wd], [-300, .004, z + wd]]]
    meshes.append(pr.Mesh(np.array(lines), (40, 150, 190), 1.0, WORLD, 'grid', rim=0))

    FLOOR = 0
    cam = pr.Camera((-.7, .9, 3.6), (1.6, 2.6, -30), fov=62, size=(W, H), shift=(0, .1), roll=-9)
    o = pr.shade(cam, meshes, ssaa=2, key=(-.3, .8, -.4), key_amt=.8, ambient=.35)
    (hx, hy), _ = cam.project(np.array([0, 0, -3000.0]))
    hf = hy / H
    sky = hs.vgrad([(0, '05030F'), (.2, '1A0A3A'), (hf * .8, '3A1A7A'), (hf - .03, '1AA6D0'), (hf, 'B8FFFF'), (1, '05030F')])
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (0, 0, 0)), (hf * .5, (60, 0, 0)), (hf, (200, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1), cell=13, angle=-25)
    sky = sky + .25 * ht[..., None] * hs.C('7FE8FF')
    # Speed streaks in the sky, along the diagonal.
    streak = pr.rays((W, H), (1.4, -.6), 30, 8, spread=(.75, 1.05), width=(.002, .006), length=3.0, falloff=.4)
    sky += .25 * streak[..., None] * hs.C('9FD8FF')
    rgb = hs.paint(o, cam, sky, {
        HERO: dict(stops=[(0, '020308'), (.6, '060C1C'), (1, '0E1C3A')], rim=((0, 1, 0), '7FF0FF', .45), rim_pow=4, glow='6FE8FF'),
        RIVAL: dict(stops=[(0, '0A0408'), (1, '24101A')], rim=((0, .5, 1), 'FF6A40', .9), glow='FF5A2A', haze=.1, haze_col='3A1A7A'),
        SHIP: dict(stops=[(0, '06040C'), (.6, '0E0A1C'), (1, '1A1430')], rim=((0, 1, .3), '9F80FF', .5), glow='FF4A2A'),
        FLOOR: dict(stops=[(0, '02030A'), (1, '060A18')], n=2),
        WORLD: dict(stops=[(0, '30C8F0'), (1, '60E0FF')], n=0, glow='30C8F0'),
    })
    f = (1 - np.exp(-(np.maximum(o['depth'] - 10, 0) / 120))) * o['mask'] * (1 - pr.layer_alpha(o, SHIP))
    rgb = rgb * (1 - f[..., None]) + hs.C('2A2A8A') * f[..., None]
    rgb = pr.bloom(rgb, hs.glow_of(o, '3FC8FF', [HERO, WORLD], .8) + hs.glow_of(o, 'FF5030', [RIVAL, SHIP], 1.0),
                   radii=(2, 8, 26, 70), weights=(.8, .55, .4, .25))
    rgb += .5 * np.exp(-((np.arange(H) - hy) / 5) ** 2)[:, None, None] * hs.C('B8FFFF')
    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.62, (0, 0, 0)), (.7, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .7 * dark[..., None]) + .7 * dark[..., None] * hs.C('05030F')

    orb = 'tech'
    y = int(H * .79)
    size = hs.fit('PURSUIT', orb, W * .86, 220, tracking_em=.02)
    t1 = hs.title_mask('PURSUIT', orb, size, (W / 2 + 10, y), tracking=int(size * .02), skew=-.18)
    t0 = hs.title_mask('GRID', orb, int(size * .62), (W / 2 - 40, y - size * .78), tracking=int(size * .1), skew=-.18)
    am = hs.title_mask('DAFT PUNK', 'tech-light', 44, (W / 2, y - size * 1.32), tracking=16)
    both = np.maximum(t1, t0)
    off = np.roll(np.roll(both, 9, 0), 9, 1)
    rgb = pr.over(rgb, np.ones_like(rgb) * hs.C('FF3A6A'), np.clip(off - both, 0, 1))
    out = np.clip(pr.stroke_mask(both, 4) - both, 0, 1)
    rgb = pr.glow(rgb, both, (60, 220, 255), 24, .9)
    fill = hs.ramp(np.clip((np.arange(H)[:, None] - (y - size * 1.1)) / (size * 1.6), 0, 1) * np.ones((1, W)), [(0, 'FFFFFF'), (.5, 'A8F4FF'), (1, '3AA8FF')])
    rgb = pr.over(rgb, fill, both)
    rgb = pr.over(rgb, np.ones_like(rgb) * hs.C('0A1A3A'), out)
    rgb = pr.over(rgb, np.ones_like(rgb) * hs.C('FFB08A'), am)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     DAFT PUNK  "DEREZZED"',
                           'THE ARRIVAL    THE PURSUIT    THE BLACKOUT    THE FINALE    THE CARRIER',
                           'CHARTED AT 120 BPM    NO MUSIC INCLUDED'], '4A8AB0', y=.885, size=34)
    rgb = hs.finish(rgb, 11, wear=.1)
    return rgb
