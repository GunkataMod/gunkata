#!/usr/bin/env python3
"""preview_pack.py - draw the enemies of an asset pack from its data alone (no game file).

    python modkit/tools/preview_pack.py PACK OUT.png [--set NAME] [--slot Normal]

Each skinned mesh is drawn in its bind pose, front and three-quarter view, with the kit's own rasteriser
(kit/pw_marine.py: z-buffered flat shading, back faces culled with the game's winding). Colours are the pack's
materials; "stock:glow" is drawn in a stand-in for the level's glow colour and "stock:keep" in grey. It shows
that a pack is well formed and what it looks like on a desk. It does not show how it looks or moves in the game.

In the headset an enemy is a shimmering silhouette that a paint only tints. Inside the repository the body colours
are therefore drawn through tools/enemy_models.py (`headset_tint`), and the picture carries that module's caption.
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kit'))
import packs as PK              # noqa: E402


def _look():
    """tools/enemy_models.py, for the headset tint and the caption; None in a copy of the kit without the tools."""
    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools', 'enemy_models.py')
    if not os.path.isfile(path):
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location('gunkata_enemy_models', path)
    module = sys.modules.get('gunkata_enemy_models') or importlib.util.module_from_spec(spec)
    if 'gunkata_enemy_models' not in sys.modules:
        sys.modules['gunkata_enemy_models'] = module
        spec.loader.exec_module(module)
    return module


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pack'); ap.add_argument('out'); ap.add_argument('--set'); ap.add_argument('--slot')
    ap.add_argument('--size', type=int, default=640)
    a = ap.parse_args()
    import json
    known = json.load(open(os.path.join(os.path.dirname(HERE), 'known_builds.json')))
    pack = PK.load(a.pack, kit_version='99.0.0', builtin_hashes={e['sha256'] for e in known['builtin_packs']})
    import pw_modkit as K
    M = K.import_marine()
    from PIL import Image, ImageDraw
    look = _look()
    shots = []
    for s in pack.sets:
        if a.set and s['name'] != a.set: continue
        for e in s['enemies']:
            if (a.slot and e['slot'] != a.slot) or e['mesh'] is None: continue
            mesh = e['mesh']; cols = []
            for (ref, n) in mesh.submeshes:
                if ref == PK.STOCK_GLOW: rgb = M.STOCK_GLOW_RGB
                elif ref == PK.STOCK_KEEP: rgb = (150, 150, 158)
                else:
                    mat = s['materials'][ref]; boost = 1.0
                    rgb = tuple(min(255, int(255 * c ** (1 / 2.2) * boost)) for c in mat['colour'])
                    if look and mat.get('kind') != 'enemy_glow': rgb = look.headset_tint(rgb)
                cols += [rgb] * n
            tris = mesh.P[mesh.T]; lo, hi = mesh.P.min(0), mesh.P.max(0); centre = (lo + hi) / 2; span = float((hi - lo).max()) * 1.12
            views = [M._raster(tris, cols, yaw, a.size, span, centre) for yaw in (0, 35, 180)]
            sheet = Image.new('RGB', (a.size * len(views), a.size), M.BG)
            for i, v in enumerate(views): sheet.paste(v, (a.size * i, 0))
            shots.append(sheet); print('%s/%s: %s, %d vertices, %d triangles, bones %s' % (s['name'], e['slot'], mesh.unity_name, len(mesh.P), mesh.tris, len(mesh.bones)))
    assert shots, 'nothing to draw'
    strip = 26 if look else 0
    out = Image.new('RGB', (shots[0].width, sum(s.height for s in shots) + strip), M.BG); y = 0
    for s in shots: out.paste(s, (0, y)); y += s.height
    if look: ImageDraw.Draw(out).text((6, y + 7), look.CAPTION, fill=(220, 226, 236))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); out.save(a.out); print('wrote', a.out)


if __name__ == '__main__':
    main()
