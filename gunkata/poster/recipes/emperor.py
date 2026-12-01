"""Emperor poster, house style: a marine seen from behind, bolter raised, facing the Warhound titan that stands
before the basilica; the rose window burning behind; blood-red sky, bone and gold, gothic capitals."""

import numpy as np
from gunkata import imperium as I

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    sc = ctx.scene('For The Emperor - Scrap Basilica.zip')
    paints = pr.Paints(main='5E636B', glow='F5D2A2')
    MARINE, TITAN, CHURCH, RUIN, GROUND, ROSE = 1, 2, 3, 4, 5, 6
    m = []
    m += pr.node_mesh(I.marine(aiming=True, modkit=True), paints, at=(-1.5, 0, 6.5), yaw=172, layer=MARINE)
    m += pr.node_mesh(I.titan(modkit=True), paints, at=(0, 0, 62), yaw=0, scale=1.35, layer=TITAN)
    if sc is not None:          # the basilica, its rose window and the ruins come from the built level
        for name, layer in (('BasilicaSanctuary', CHURCH), ('BasilicaRoseHeart', ROSE)):
            ms, _ = pr.prop_meshes(sc, name, 255.0, layer=layer)
            m += pr.moved(pr.moved(ms, (0, 0, -814.5)), scale=3.3, layer=layer)
            m[-len(ms):] = pr.moved(m[-len(ms):], (0, 0, 175), layer=layer)
        ms, (lo, hi) = pr.prop_meshes(sc, 'BasilicaBrokenChantry', 100.0, layer=RUIN)
        cc = (lo + hi) / 2
        for x, z, yaw in ((-15, 34, 20), (16, 40, -30), (-30, 80, 10), (32, 90, -20)):
            one = [pr.Mesh(mm.tris, mm.colour, mm.emissive, RUIN, mm.name) for mm in ms]
            m += pr.moved(pr.moved(one, (-cc[0], 0, -cc[2])), yaw=yaw, layer=RUIN)
            m[-len(one):] = pr.moved(m[-len(one):], (x, 0, z), layer=RUIN)
    g = np.array([[[-300, 0, -10], [300, 0, -10], [300, 0, 500]], [[-300, 0, -10], [300, 0, 500], [-300, 0, 500]]])
    m.append(pr.Mesh(g, (70, 60, 56), 0, GROUND, 'ground', rim=0))

    cam = pr.Camera((0, 1.0, 0), (0, 14, 40), fov=58, size=(W, H), shift=(0, .13))
    o = pr.shade(cam, m, ssaa=2, key=(.3, .5, 1), key_amt=.8, ambient=.35)

    bg = hs.vgrad([(0, '0E0304'), (.18, '3A0808'), (.42, '8A1A14'), (.56, 'E0502A'), (.62, 'FFB060'), (1, '1A0606')])
    (rx, ry), _ = cam.project(np.array([0, 17.5 * 3.3, 175]))
    halo, _ = hs.sun((rx / W, ry / H), 10, 'FFB060', glow=40, core=0)
    bg += halo * 1.3
    ht = hs.halftone(np.clip(pr.vgrad((W, H), [(0, (120, 0, 0)), (.4, (30, 0, 0)), (.6, (0, 0, 0)), (1, (0, 0, 0))])[..., 0], 0, 1), cell=15, angle=30)
    bg = bg * (1 - .35 * ht[..., None])
    smoke = np.clip(hs.noise((H, W), 4) * 1.4, 0, 1) * pr.vgrad((W, H), [(0, (255, 0, 0)), (.55, (120, 0, 0)), (.6, (0, 0, 0)), (1, (0, 0, 0))])[..., 0]
    bg = bg * (1 - .45 * smoke[..., None]) + .45 * smoke[..., None] * C('2A0606')

    rgb = hs.paint(o, cam, bg, {
        MARINE: dict(stops=[(0, '050304'), (.6, '100A0A'), (1, '2A1C18')], rim=((0, .4, 1), 'FFC080', 1.0), rim_pow=3.5, glow='A04018'),
        TITAN: dict(stops=[(0, '080304'), (.6, '140808'), (1, '2A100C')], rim=((0, .5, 1), 'FFA060', .9), rim_pow=3.5, glow='FF5A28'),
        CHURCH: dict(stops=[(0, '4A1410'), (1, '6A2418')], haze=.55, haze_col='D85A2A', glow='FFC070'),
        ROSE: dict(stops=[(0, 'FFD890'), (1, 'FFF0C0')], n=0, glow='FFE0A0'),
        RUIN: dict(stops=[(0, '160606'), (1, '2E0E0C')], haze=.2, haze_col='8A1A14', rim=((0, 1, 1), 'FF7040', .4)),
        GROUND: dict(stops=[(0, '120404'), (1, '200808')], n=2),
    })
    f = (1 - np.exp(-(np.maximum(o['depth'] - 15, 0) / 200))) * pr.layer_alpha(o, GROUND)
    rgb = rgb * (1 - f[..., None]) + C('C04020') * f[..., None]
    rgb = pr.bloom(rgb, hs.glow_of(o, 'FFB060', [CHURCH, ROSE], 1.0) + hs.glow_of(o, 'C04A20', [TITAN], .6), radii=(3, 12, 40), weights=(.8, .5, .35))
    emb = pr.particles((W, H), 600, 5, radius=(1, 3.5), region=(0, 0, 1, .75), bright=(.3, 1), soft=1)
    rgb += emb[..., None] * C('FF9A50') * .7

    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.66, (0, 0, 0)), (.74, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .82 * dark[..., None]) + .82 * dark[..., None] * C('120404')
    cin = 'gothic'
    y = int(H * .79)
    size = hs.fit('BASILICA', cin, W * .86, 230, tracking_em=.04)
    t1 = hs.title_mask('BASILICA', cin, size, (W / 2, y), tracking=int(size * .04))
    t0 = hs.title_mask('SCRAP', cin, int(size * .6), (W / 2, y - size * .82), tracking=int(size * .6 * .3))
    am = hs.title_mask('NERDBURGLARS', 'gothic-light', 44, (W / 2, y - size * 1.4), tracking=14)
    both = np.maximum(t0, t1)
    # Engraved gold with chipped edges.
    chips = (hs.noise((H, W), 61, octaves=(64, 128)) > .55).astype(float)
    both_c = both * (1 - .8 * chips * (pr.blur(both, 2) < .97))
    rgb = rgb * (1 - .5 * pr.blur(both, 20)[..., None])
    rgb = pr.over(rgb, np.ones_like(rgb) * C('0A0202'), pr.stroke_mask(both, 5))
    gold = pr.metal_fill(both, (255, 240, 196), (226, 170, 80), (140, 80, 30), y - size * 1.2, y + size * .5, bevel=1.0, bevel_radius=3, horizon=.62)
    rgb = pr.over(rgb, gold, both_c)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('E8D2A8'), am)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     NERDBURGLARS  "FOR THE EMPEROR"',
                           'THE TRENCHES    THE FALLEN CROSSING    THE SCRAP YARD    THE BREACH    THE GATE TITAN    THE BASILICA',
                           'CHARTED AT 150 BPM    NO MUSIC INCLUDED'], 'A0705A', y=.888, size=34)
    rgb = hs.finish(rgb, 71, wear=.2)
    return rgb
