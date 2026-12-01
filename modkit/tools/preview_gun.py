#!/usr/bin/env python3
"""preview_gun.py - draw the kit's guns from their OBJ files alone (no game file needed).

    python modkit/tools/preview_gun.py OUT_FOLDER [--gun magnum] [--game ORIGINAL.obb] [--size 720]

For each gun of the kit's gun list (kit/pw_gun.py, GUNS) it writes
    NAME_case.png      side on, as a gun lies in the gun case
    NAME_in_hand.png   from behind and above the hand, as the player holds it, and from the front quarter
    NAME_top.png       from above
    NAME_silhouette.png  side on, as a black shape: what the outline alone says
and one sheet, compare.png: every gun side on and from behind at one scale, with the hand (grip pivot), the stock
muzzle, the gun's own muzzle point and the ammunition counter marked. With --game (the player's own original game
file, only read; needs UnityPy) the stock pistol is drawn on that sheet too, as a grey silhouette to compare sizes
with, and nothing of it is written anywhere else. The sheet also says how long each gun is against the stock pistol.

Drawn with the kit's own rasteriser (kit/pw_marine.py: z-buffered flat shading, back faces culled with the game's
winding), so a face that is inside out shows as a hole. A gun's colours in the game are the player's gun skin: a
frame tint and a base tint through a pattern. The mesh only says which faces take which, so the pictures use
stand-in colours for the two zones (LOOKS; by default grey for the frame zone and a glow colour for the pattern).
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), 'kit')
sys.path.insert(0, KIT)

BODY, MAG, LUMEN, STOCK = (104, 110, 124), (78, 84, 98), (110, 245, 235), (150, 150, 158)
# How a gun's two colour zones are drawn: (frame zone, magazine, pattern zone). The Magnum is drawn as it is meant
# to be worn, a dark frame tint under a light steel base tint; the Blaster as gunmetal with a wooden grip, the Flintlock
# as steel and walnut, the Revolver as blued steel with dark grips. The game
# shows the player's gun skin instead.
SWORD_LOOK = {'body': (196, 200, 210), 'lumen': (34, 34, 38), 'core': (225, 243, 255), 'glow': (70, 150, 255), 'button': (225, 30, 25)}
LOOKS = {'magnum': ((52, 56, 66), (42, 45, 54), (188, 194, 206)),
         'blaster': ((96, 99, 108), (112, 115, 124), (74, 46, 30)),     # the Blaster: gunmetal, a lighter cell floor, dark walnut grip
         'flintlock': ((112, 115, 124), (196, 156, 66), (96, 58, 32)),  # the Flintlock: bright steel (and brass), the ramrod, walnut
         'revolver': ((70, 74, 84), (196, 156, 66), (60, 36, 24))}      # the Revolver: blued steel, brass cartridges, dark grips
GRIP = np.array([0.0, -0.021, -0.059])
STOCK_MUZZLE = np.array([0.0, 0.052, 0.106])
AMMO = np.array([0.0, 0.040, -0.100])


def read_gun(path, look=None):
    """-> (triangles (n, 3, 3), colours) of an OBJ in the pistol's mesh space, by its groups."""
    import pw_meshpatch as pm
    P, N, UV, I, G = pm.read_obj(path, flip=False)
    body, mag, lumen = look or (BODY, MAG, LUMEN)
    col = {'magazine': mag, 'rounds': mag, 'lumen': lumen}      # 'rounds': a revolver's cartridges (their own bone)
    if set(G) <= set(SWORD_LOOK) and 'core' in G:          # a sword-based gun: its own materials' colours (fixed in the game)
        col = dict(SWORD_LOOK); body = col['body']
    return P[I], [col.get(G[i[0]], body) for i in I]


def silhouette(tris, size, span, centre):
    """the gun side on as a black shape on white: what its outline alone says."""
    from PIL import Image
    im = np.array(view(tris, [(255, 0, 255)] * len(tris), (-1, 0, 0), size, span, centre).convert('RGB')).astype(int)
    other = np.array(view(tris, [(255, 0, 255)] * len(tris), (1, 0, 0), size, span, centre).convert('RGB')).astype(int)[:, ::-1]
    def shape(a): return (a[..., 0] > a[..., 1] + 30) & (a[..., 2] > a[..., 1] + 30)
    out = np.full(im.shape, 255, np.uint8); out[shape(im) | shape(other)] = 0
    return Image.fromarray(out)


def stock_pistol(game):
    """the default pistol's mesh out of the player's own game file -> triangles. Only read."""
    import tempfile
    import pw_modkit as K
    import pw_meshpatch as pm
    with tempfile.TemporaryDirectory() as tmp:
        data = game if game.endswith('.unity3d') else K.extract_data(game, os.path.join(tmp, 'data.unity3d'))
        env, bf = pm.load(data)
        m = pm.decode(bf.files[K.SA1].objects[K.BOLT_MESH].read_typetree())
        return np.array(m['pos'], 'f8')[np.array(m['idx']).reshape(-1, 3).astype(int)]


def view(tris, cols, forward, size, span, centre, up=(0, 1, 0), marks=()):
    """one picture: the camera looks along `forward` (mesh space, left-handed) with `up` up."""
    import pw_marine as M
    from PIL import ImageDraw
    f = np.array(forward, 'f8'); f /= np.linalg.norm(f)
    r = np.cross(np.array(up, 'f8'), f); r /= np.linalg.norm(r); u = np.cross(f, r)
    R = np.array([-r, u, -f])                              # a proper rotation into the rasteriser's frame
    im = M._raster((tris - centre) @ R.T, cols, 0, size, span, np.zeros(3))
    d = ImageDraw.Draw(im)
    for point, colour, label in marks:
        v = (np.array(point) - centre) @ R.T; x, y = size / 2 - v[0] * size / span, size / 2 - v[1] * size / span
        d.line([(x - 9, y), (x + 9, y)], fill=colour, width=2); d.line([(x, y - 9), (x, y + 9)], fill=colour, width=2)
        if label: d.text((x + 8, y + 6), label, fill=colour)
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out'); ap.add_argument('--gun', action='append'); ap.add_argument('--game')
    ap.add_argument('--size', type=int, default=720)
    a = ap.parse_args()
    from PIL import Image, ImageDraw
    import pw_marine as M
    import pw_gun as G
    os.makedirs(a.out, exist_ok=True); s = a.size
    guns = [g for g in G.GUNS if not a.gun or g['name'].lower() in [x.lower() for x in a.gun]]
    assert guns, 'no such gun; the kit has: ' + ', '.join(g['name'] for g in G.GUNS)
    drawn = []
    for g in guns:
        tris, cols = read_gun(os.path.join(KIT, g['obj']), LOOKS.get(g['name'].lower())); P = tris.reshape(-1, 3); lo, hi = P.min(0), P.max(0)
        muzzle = np.array(g['muzzle']) if g.get('muzzle') else STOCK_MUZZLE
        centre = (lo + hi) / 2; span = float((hi - lo).max()) * 1.18; name = g['name'].lower().replace(' ', '_')
        sword = G.base_of(g) == 'sword'      # in the stock sword's mesh space: no muzzle, its own hand, not on the pistol sheet
        marks = [] if sword else [(GRIP, (70, 255, 90), 'hand'), (muzzle, (255, 70, 70), 'muzzle')]
        view(tris, cols, (-1, 0, 0), s, span, centre, marks=marks).save(os.path.join(a.out, name + '_case.png'))
        sheet = Image.new('RGB', (2 * s, s), M.BG)
        sheet.paste(view(tris, cols, (0.16, -0.30, 1.0), s, span, centre), (0, 0))        # the player's eye
        sheet.paste(view(tris, cols, (-0.65, -0.22, -1.0), s, span, centre), (s, 0))      # front quarter
        sheet.save(os.path.join(a.out, name + '_in_hand.png'))
        view(tris, cols, (0, -1, 0), s, span, centre, up=(0, 0, 1)).save(os.path.join(a.out, name + '_top.png'))
        silhouette(tris, s, span, centre).save(os.path.join(a.out, name + '_silhouette.png'))
        if sword:
            print('%s: %d triangles, y %.4f..%.4f (length %.3f m), in the stock sword\'s mesh space (blade along +y); not on compare.png'
                  % (g['name'], len(tris), lo[1], hi[1], hi[1] - lo[1]))
            continue
        drawn.append((g['name'], tris, cols, muzzle))
        print('%s: %d triangles, x %.4f..%.4f  y %.4f..%.4f  z %.4f..%.4f (length %.3f m), muzzle point z %.4f%s'
              % (g['name'], len(tris), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], hi[2] - lo[2], muzzle[2],
                 '' if g.get('muzzle') else ' (the stock pistol\'s: not moved)'))
    if a.game:
        st = stock_pistol(a.game); drawn.insert(0, ('stock pistol (silhouette)', st, [STOCK] * len(st), STOCK_MUZZLE))
    if not drawn:
        print('wrote', a.out); return
    # one scale and one frame for all, so sizes and the hand / muzzle alignment compare directly
    allp = np.concatenate([t.reshape(-1, 3) for _, t, _, _ in drawn]); lo, hi = allp.min(0), allp.max(0)
    centre = (lo + hi) / 2; span = float((hi - lo).max()) * 1.15; w = max(360, s * 2 // 3)
    sheet = Image.new('RGB', (2 * w, w * len(drawn)), M.BG)
    for i, (name, tris, cols, muzzle) in enumerate(drawn):
        marks = [(GRIP, (70, 255, 90), 'hand'), (STOCK_MUZZLE, (255, 200, 60), 'stock muzzle'), (AMMO, (200, 200, 255), 'ammo'),
                 (muzzle, (255, 70, 70), '')]
        sheet.paste(view(tris, cols, (-1, 0, 0), w, span, centre, marks=marks), (0, w * i))
        sheet.paste(view(tris, cols, (0, 0, 1), w, span, centre, marks=[(GRIP, (70, 255, 90), ''), (AMMO, (200, 200, 255), '')]), (w, w * i))
        ImageDraw.Draw(sheet).text((8, w * i + 6), '%s   side, and from behind (the player\'s side). Red cross: its muzzle point. 1 px = %.2f mm'
                                   % (name, 1000 * span / w), fill=(235, 238, 245))
    sheet.save(os.path.join(a.out, 'compare.png')); print('wrote', a.out)


if __name__ == '__main__':
    main()
