"""Matrix poster, house style: an agent in a black suit drawing on the viewer at the foot of the glass towers, the
helicopter over them, everything raining green code; black and green with a glitched monospace title."""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from gunkata.modelkit import Node
from gunkata.levels import matrix_crowd as K, matrix_models as M, matrix_vehicles as V
from gunkata.levels.matrix_palette import Palette

from .. import fonts, render as pr, style as hs
from ..style import C


def poster(ctx):
    """The master, 1152 x 2048, as a float image."""
    W, H = hs.W, hs.H
    p = Palette(True)
    paints = pr.Paints(main='3E6C5A', glow='B0FFC4', packs=[pr.REPO / 'gunkata/levels/matrix/packs'])
    AGENT, TOWER, FAR, HELI, GROUND, BOOTH = 1, 2, 3, 4, 5, 6
    m = []
    m += pr.pack_enemy(pr.REPO / 'gunkata/levels/matrix/packs/overdrive.enforcers', 'Enforcers', 'ChuckNorris',
                       at=(.2, 0, 3.9), yaw=162, layer=AGENT, glow=(120, 255, 160))
    for mm in m:
        if mm.name == 'Enforcers:Lens':
            mm.colour[:] = (210, 255, 220); mm.emissive[:] = 1.0
        if mm.name == 'Enforcers:Skin':
            mm.emissive[:] = .25; mm.colour[:] = (40, 70, 50)
    for x, z, yaw, layer in ((-11, 26, 18, TOWER), (12, 30, 168, TOWER), (-16, 60, 30, FAR), (18, 70, 150, FAR), (2, 95, 95, FAR)):
        n = Node('t'); M.glass_tower(n, p, wide=10, high=70, long=26)
        m += pr.node_mesh(n, paints, at=(x, 0, z), yaw=yaw, layer=layer)
    h = Node('h'); V.helicopter(h, p)
    m += pr.node_mesh(h, paints, at=(5, 30, 48), yaw=225, roll=-14, pitch=6, scale=1.25, layer=HELI)
    b = Node('b'); M.phone_booth(b, p)
    m += pr.node_mesh(b, paints, at=(-3.4, 0, 11), yaw=200, layer=BOOTH)
    g = np.array([[[-300, 0, -10], [300, 0, -10], [300, 0, 500]], [[-300, 0, -10], [300, 0, 500], [-300, 0, 500]]])
    m.append(pr.Mesh(g, (20, 30, 24), 0, GROUND, 'ground', rim=0))

    cam = pr.Camera((0, .55, 0), (0, 9.5, 30), fov=64, size=(W, H), shift=(0, .13))
    o = pr.shade(cam, m, ssaa=2, key=(-.5, .6, -.6), key_amt=.8, ambient=.35)

    # Background: black to code-green, then the rain itself drawn as glyph columns.
    bg = hs.vgrad([(0, '010603'), (.35, '03140A'), (.55, '0C3A1A'), (.62, '2AA04A'), (.66, '0A2A12'), (1, '010402')])
    rng = np.random.default_rng(23)
    glyphs = 'ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜ0123456789Z:.=*+<>'
    def rain(size, cols, seed, alpha, length=(8, 40)):
        img = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(img)
        f = fonts.face('japanese').truetype(size)
        r = np.random.default_rng(seed)
        for _ in range(cols):
            x = r.uniform(0, W)
            y0 = r.uniform(-H * .3, H * .9)
            n = int(r.uniform(*length))
            for k in range(n):
                ch = glyphs[r.integers(len(glyphs))]
                v = int(255 * (k / n) ** 1.6) if k < n - 1 else 255
                d.text((x, y0 + k * size * 1.05), ch, font=f, fill=v)
        m_ = np.asarray(img.transpose(Image.FLIP_LEFT_RIGHT), float) / 255
        return m_ * alpha
    far_rain = rain(22, 90, 1, .35)
    near_rain = rain(34, 40, 2, .8, (6, 22))
    bg = bg + far_rain[..., None] * C('2AFF6A') * .7

    rgb = hs.paint(o, cam, bg, {
        AGENT: dict(stops=[(0, '010201'), (.6, '040806'), (1, '0E1A12')], rim=((-.7, .6, 0), '9AFFB0', .9), rim_pow=3, glow='E0FFE8'),
        TOWER: dict(stops=[(0, '02100A'), (.5, '06261A'), (1, '0E4A2E')], glow='60FF90', rim=((0, 1, 0), '4AFF80', .25)),
        FAR: dict(stops=[(0, '0A3A1E'), (1, '14602E')], glow='80FFA0', haze=.4, haze_col='1A7A3A'),
        HELI: dict(stops=[(0, '020804'), (1, '0A2014')], rim=((0, 1, 0), '9AFFB0', .5), glow='FF6A3A'),
        GROUND: dict(stops=[(0, '010402'), (1, '04100A')], n=2),
        BOOTH: dict(stops=[(0, '020A04'), (1, '0A2414')], rim=((0, 1, 1), '9AFFB0', .5), glow='80FFA0'),
    })
    f = (1 - np.exp(-(np.maximum(o['depth'] - 10, 0) / 140))) * o['mask'] * (1 - pr.layer_alpha(o, AGENT))
    rgb = rgb * (1 - f[..., None]) + C('0E4A22') * f[..., None]
    rgb = rgb + near_rain[..., None] * C('6AFF9A') * (1 - .85 * pr.layer_alpha(o, AGENT))[..., None]
    rgb = pr.bloom(rgb, hs.glow_of(o, '40FF80', [TOWER, FAR, BOOTH], .7) + near_rain[..., None] * C('2AFF6A') * .3,
                   radii=(2, 8, 26), weights=(.6, .45, .3))
    # Scan lines.
    rgb = rgb * (1 - .08 * ((np.arange(H) % 4) < 1))[:, None, None]

    dark = pr.vgrad((W, H), [(0, (0, 0, 0)), (.66, (0, 0, 0)), (.74, (255, 255, 255)), (1, (255, 255, 255))])[..., 0]
    rgb = rgb * (1 - .85 * dark[..., None]) + .85 * dark[..., None] * C('010402')
    mono = 'mono'
    y = int(H * .785)
    size = hs.fit('FAILURE', mono, W * .84, 230, tracking_em=0)
    t1 = hs.title_mask('FAILURE', mono, size, (W / 2, y))
    t0 = hs.title_mask('SYSTEM', mono, int(size * .62), (W / 2, y - size * .78), tracking=int(size * .62 * .35))
    am = hs.title_mask('JUNO REACTOR', 'mono-light', 40, (W / 2, y - size * 1.33), tracking=14)
    both = np.maximum(t0, t1)
    # Glitch: horizontal slices shifted, red and blue ghosts.
    gl = both.copy()
    for k in range(9):
        y0 = int(rng.uniform(y - size * 1.1, y + size * .5)); hgt = int(rng.uniform(6, 26)); sh = int(rng.uniform(-28, 28))
        gl[y0:y0 + hgt] = np.roll(both[y0:y0 + hgt], sh, 1)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('FF2A4A'), np.clip(np.roll(gl, -6, 1) - gl, 0, 1) * .8)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('2A8AFF'), np.clip(np.roll(gl, 6, 1) - gl, 0, 1) * .8)
    rgb = pr.glow(rgb, gl, (40, 255, 110), 22, .8)
    fill = hs.ramp(np.clip((np.arange(H)[:, None] - (y - size)) / (size * 1.5), 0, 1) * np.ones((1, W)), [(0, 'E8FFE8'), (.5, '7AFF9A'), (1, '1AC04A')])
    rgb = pr.over(rgb, fill, gl)
    rgb = pr.over(rgb, np.ones_like(rgb) * C('8AFFA8'), am)
    rgb = hs.billing(rgb, ['GUNKATA  PRESENTS  A  CUSTOM  LEVEL  FOR  PISTOL  WHIP     JUNO REACTOR  "MONA LISA OVERDRIVE"',
                           'THE LOBBY    THE ROOF    THE HELICOPTER    THE FREEWAY    THE TWINS    THE PHONE',
                           'CHARTED AT 137 BPM    NO MUSIC INCLUDED'], '4A9A62', y=.888, size=34)
    rgb = hs.finish(rgb, 91, wear=.1)
    return rgb
