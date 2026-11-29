#!/usr/bin/env python3
"""bolter_export.py - build the gunkata low-poly boltgun and write it as an OBJ sized/placed to replace
Pistol Whip's Glock mesh (Mesh pathID 742, sharedassets1.assets, build 1.6.0.2).

  python bolter_export.py <gunkata repo root> <out.obj> [--length 0.28]

The OBJ is written in RAW UNITY MESH SPACE of the Glock mesh (left-handed, +Z barrel, +Y up, front face =
cross(b-a, c-a) pointing at the viewer), so feed it to pw_meshpatch.py with --no-flip:

  python pw_meshpatch.py replace data.unity3d 742 boltgun.obj out.unity3d --no-flip --bone-map magazine=0,default=2

Groups: body (uv 0,1 = flat frame tint), magazine (same uv, bone 0), lumen (accent, planar uv inside the skin area).
Nothing is written into the repo (bytecode writing is disabled).
"""
import sys, argparse
sys.dont_write_bytecode = True
import numpy as np

# Glock reference points in mesh space (from the 1.6.0.2 prefab: TrueMuzzle (0,.073,.165) and mesh node (0,.021,.059)
# relative to the grip pivot).
GLOCK_MUZZLE = np.array([0.0, 0.052, 0.106])      # barrel axis height y = 0.052
GLOCK_GRIP = np.array([0.0, -0.021, -0.059])      # grip pivot (where the hand is)

# Source-model landmarks (gunkata.imperium.boltgun: muzzle toward -z, grip top at origin)
SRC_BARREL_Y = 0.135
SRC_GRIP_MID_Z = 0.199       # middle of the raked grip, half way down
SRC_LEN = 0.385 + 0.592
UV_CENTRE = np.array([0.0, 0.05, 0.03])   # mesh-space point mapped to uv (.5,.5)
UV_PER_M = 6.0               # texel density of the accent (skin) triangles


def build(repo, length):
    sys.path.insert(0, repo)
    from gunkata.imperium import boltgun
    from gunkata.modelkit import Shape
    steel, lumen = Shape(), Shape()
    boltgun(steel, lumen)
    s = length / SRC_LEN
    def xf(tris):
        a = np.array(tris, 'f8').reshape(-1, 3, 3)
        a = a * [-1, 1, -1]                      # 180 deg about Y: muzzle -> +Z (proper rotation, winding kept)
        a = a * s
        a[:, :, 1] += GLOCK_MUZZLE[1] - SRC_BARREL_Y * s          # barrel axis on the Glock's barrel axis
        a[:, :, 2] += GLOCK_GRIP[2] + SRC_GRIP_MID_Z * s          # grip over the Glock's grip pivot
        return a
    src = np.array(steel.triangles, 'f8').reshape(-1, 3, 3)
    # the sickle magazine: the only primitive entirely at y<=0 with z in [-.225,-.02] (source coords)
    mag = (src[:, :, 1].max(1) <= 1e-9) & (src[:, :, 2].min(1) >= -0.2251) & (src[:, :, 2].max(1) <= -0.0199)
    return {'body': xf(src[~mag]), 'magazine': xf(src[mag]), 'lumen': xf(lumen.triangles)}, s


def write(groups, path, header):
    V, VN, VT = {}, {}, {}
    def idx(tab, key):
        key = tuple(np.round(key, 6) + 0.0)
        return tab.setdefault(key, len(tab) + 1)
    faces = []
    for g, tris in groups.items():
        for t in tris:
            n = np.cross(t[1] - t[0], t[2] - t[0]); ln = np.linalg.norm(n)
            if ln < 1e-12: continue
            n /= ln
            if g == 'lumen':
                ax = int(np.argmax(np.abs(n)))                 # planar projection along the dominant normal axis
                u_ax, v_ax = [(2, 1), (2, 0), (0, 1)][ax]
                uv = np.clip(0.5 + (t[:, [u_ax, v_ax]] - UV_CENTRE[[u_ax, v_ax]]) * UV_PER_M, 0.12, 0.88)   # stay clear of the (0,1) frame corner
            else:
                uv = np.tile([0.0, 1.0], (3, 1))
            faces.append((g, [(idx(V, p), idx(VT, q), idx(VN, n)) for p, q in zip(t, uv)]))
    with open(path, 'w') as f:
        f.write(header)
        for k in V: f.write('v %.6f %.6f %.6f\n' % k)
        for k in VT: f.write('vt %.6f %.6f\n' % k)
        for k in VN: f.write('vn %.6f %.6f %.6f\n' % k)
        cur = None
        for g, c in faces:
            if g != cur: f.write('g %s\n' % g); cur = g
            f.write('f ' + ' '.join('%d/%d/%d' % x for x in c) + '\n')
    return len(V), len(faces)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('repo'); ap.add_argument('out'); ap.add_argument('--length', type=float, default=0.28)
    a = ap.parse_args()
    groups, s = build(a.repo, a.length)
    allp = np.concatenate([g.reshape(-1, 3) for g in groups.values()])
    hdr = ('# gunkata boltgun as a Pistol Whip Glock replacement. RAW UNITY MESH SPACE (left-handed, +Z muzzle, +Y up);\n'
           '# use pw_meshpatch.py replace ... --no-flip --bone-map magazine=0,default=2\n# scale %.5f, length %.4f m\n' % (s, a.length))
    nv, nf = write(groups, a.out, hdr)
    print('scale %.5f' % s, '| tris', {k: len(v) for k, v in groups.items()}, '| unique positions', nv, 'faces', nf)
    print('bounds min', allp.min(0).round(4), 'max', allp.max(0).round(4), 'size', (allp.max(0) - allp.min(0)).round(4))
    for k, v in groups.items(): print(' ', k, v.reshape(-1, 3).min(0).round(4), v.reshape(-1, 3).max(0).round(4))
    print('wrote', a.out)
