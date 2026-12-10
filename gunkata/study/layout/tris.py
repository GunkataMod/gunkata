"""Triangles of each built-in level's baked world (GeoSet), for the eyes instrument and desk renders of a built-in place.

Writes <study>/layout/tris/<Scene>_Hard.npz: t0 and t1 (n, 3, 3) float32 metres, the two visible submeshes, in the level
frame (x right, y up, z along the route), triangles more than 40 m to the side left out. Needs UnityPy (.venv).
"""
import os

import numpy as np
import UnityPy

from .. import common as C


def triangles(bundle_path):
    env = UnityPy.load(bundle_path)
    g = None
    for o in env.objects:
        if o.type.name == 'MonoBehaviour' and o.read().m_Script.read().m_ClassName == 'GeoSet':
            g = o.read_typetree()
    subs = [[], []]
    for sl in g['chunkSlices']:
        if not sl['verts']:
            continue
        v = np.array([(p['x'], p['y'], p['z'] + 16 * sl['z']) for p in sl['verts']], np.float32)
        idx = np.array(sl['tris'], np.int64); s = 0
        for k, n in enumerate(sl['meshSizes']):
            t = v[idx[s:s + n].reshape(-1, 3)]; s += n
            subs[min(k, 1)].append(t[(np.abs(t[:, :, 0]).min(1) < 40)])
    t0 = np.concatenate(subs[0]) if subs[0] else np.zeros((0, 3, 3), np.float32)
    t1 = np.concatenate(subs[1]) if subs[1] else np.zeros((0, 3, 3), np.float32)
    return t0, t1


def main(scenes=None):
    out = C.OUT / 'layout' / 'tris'
    out.mkdir(parents=True, exist_ok=True)
    for scene in scenes or C.LEVELS:
        member = f'assets/aa/Android/geosets_assets_{scene.lower()}_hard.bundle'
        with C.extracted(member) as (path,):
            if path is None:
                print(scene, 'no bundle')
                continue
            t0, t1 = triangles(path)
        np.savez_compressed(os.path.join(out, f'{scene}_Hard.npz'), t0=t0, t1=t1)
        print(scene, 'triangles', len(t0), len(t1), flush=True)
