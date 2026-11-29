#!/usr/bin/env python3
"""make_sentinels.py - write the example pack "Sentinels": proof that an enemy set needs no kit code.

    python modkit/tools/make_sentinels.py ORIGINAL_DATA_UNITY3D [--out modkit/examples/sentinels]

One enemy, in the Normal slot: a humanoid of thirteen boxes on the henchman skeleton, teal with an amber visor
and a chest light in the level's own glow colour. Nothing else: the other slots, the gun, the shots and the
ragdoll behaviour are those of the stock set "Normal" it is based on. This script is all there is to it. It
uses the kit only to read where the joints of the stock skeleton are (from your own game file) and to write
the pack's files; the patcher then applies the pack like any other, from its data.
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kit'))
import packs as PK              # noqa: E402

FACES = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]   # corners x-, x+, y-, y+, z-, z+


def box(centre, x, y, z):
    """a box from its centre and three half-axis vectors -> (24 positions, 24 normals, 12 triangles), flat shaded,
    wound so that cross(b - a, c - a) points outward."""
    centre, x, y, z = (np.asarray(v, float) for v in (centre, x, y, z))
    corner = [centre + sx * x + sy * y + sz * z for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    P, N, T = [], [], []
    for quad in FACES:
        p = [corner[i] for i in quad]; n = np.cross(p[1] - p[0], p[2] - p[0]); n /= np.linalg.norm(n)
        if n @ (p[0] - centre) < 0: p = p[::-1]; n = -n
        k = len(P); P += p; N += [n] * 4; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return np.array(P), np.array(N), np.array(T)


def limb(a, b, width, depth):
    """a box from joint a to joint b"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = (b - a) / 2
    side = np.cross(d, [0, 0, 1.0]); side = side / np.linalg.norm(side) if np.linalg.norm(side) > 1e-6 else np.array([1.0, 0, 0])
    front = np.cross(side, d); front /= np.linalg.norm(front)
    return box((a + b) / 2, side * width, d, front * depth)


def joints(data):
    """bind-space joint positions of the stock one-shot henchman, read from the player's own game data"""
    import pw_modkit as K
    M = K.import_marine()
    env, bf = M.meshpatch().load(data); f = bf.files[K.SA1]
    return M.read_skeleton(f, M.resolve(f, M.MODEL['marine'])['live']['smr'])['J']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('data'); ap.add_argument('--out', default=os.path.join(os.path.dirname(HERE), 'examples', 'sentinels'))
    a = ap.parse_args(); J = joints(a.data); up = np.array([0, 1.0, 0])
    parts = []                                                    # (material, bone, box)
    add = lambda material, bone, geometry: parts.append((material, bone, geometry))
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    add('Teal', 'Hips', box(hips + [0, .02, 0], [.17, 0, 0], [0, .10, 0], [0, 0, .11]))
    add('Teal', 'Spine', limb(hips + [0, .10, 0], chest - [0, .06, 0], .13, .09))
    add('Teal', 'Spine2', box((chest + neck) / 2 + [0, -.02, 0], [.21, 0, 0], [0, .17, 0], [0, 0, .13]))
    add('Teal', 'Head', box(head + [0, .11, .01], [.10, 0, 0], [0, .12, 0], [0, 0, .11]))
    add('Amber', 'Head', box(head + [0, .12, .115], [.085, 0, 0], [0, .025, 0], [0, 0, .012]))          # visor
    add(PK.STOCK_GLOW, 'Spine2', box((chest + neck) / 2 + [0, 0, .135], [.06, 0, 0], [0, .06, 0], [0, 0, .012]))   # chest light
    for side in ('Left', 'Right'):
        add('Teal', side + 'Arm', limb(J[side + 'Arm'], J[side + 'ForeArm'], .065, .065))
        add('Teal', side + 'ForeArm', limb(J[side + 'ForeArm'], J[side + 'Hand'], .055, .055))
        add('Amber', side + 'ForeArm', limb(J[side + 'ForeArm'] * .35 + J[side + 'Hand'] * .65, J[side + 'Hand'], .062, .062))   # cuff
        add('Teal', side + 'UpLeg', limb(J[side + 'UpLeg'], J[side + 'Leg'], .085, .085))
        add('Teal', side + 'Leg', limb(J[side + 'Leg'], J[side + 'Foot'], .07, .07))
        foot = J[side + 'Foot']
        add('Teal', side + 'Foot', box([foot[0], foot[1] / 2, foot[2] + .05], [.06, 0, 0], [0, max(foot[1] / 2, .03), 0], [0, 0, .13]))
    # one submesh per material, vertices submesh after submesh. Submesh 0 is the body and submesh 1 the level's
    # glow, as on every stock humanoid (the game swaps its "shielded" materials in by those two indices).
    order = ['Teal', PK.STOCK_GLOW, 'Amber']; bones = sorted({bone for _, bone, _ in parts})
    P, N, T, bone, counts = [], [], [], [], []
    for material in order:
        n = 0
        for mat, b, (p, nrm, tri) in parts:
            if mat != material: continue
            k = sum(len(x) for x in P); P.append(p); N.append(nrm); T.append(tri + k); bone += [bones.index(b)] * len(p); n += len(tri)
        counts.append(n)
    P, N, T = np.concatenate(P), np.concatenate(N), np.concatenate(T)
    manifest = {
        'format': 1, 'id': 'example.sentinels', 'name': 'Sentinels', 'version': '1.0.0', 'author': 'Gunkata', 'license': 'MIT',
        'description': 'An example pack: one box-built sentinel in the Normal slot. Every other enemy is the stock one.',
        'requires': {'game': '1.6.0.2', 'kit': '0.8.0', 'features': ['enemy-set/1']},
        'provides': {'enemy_sets': ['Sentinels']},
        'files': None,
        'enemy_sets': [{
            'name': 'Sentinels', 'based_on': 'Normal',
            'materials': [{'name': 'Teal', 'kind': 'enemy_body', 'colour': [0.04, 0.42, 0.45]},
                          {'name': 'Amber', 'kind': 'enemy_glow', 'colour': [1.0, 0.62, 0.08]}],
            'meshes': {'sentinel': {'file': 'meshes/sentinel.mesh', 'float': 'f4', 'vertices': len(P), 'triangles': len(T),
                                    'unity_name': 'enm_1SH_Sentinel_geo', 'bones': bones,
                                    'submeshes': [{'material': m, 'triangles': n} for m, n in zip(order, counts)]}},
            'enemies': [{'slot': 'Normal', 'base': 'henchman_1sh', 'prefab_name': 'Enemy_Sentinel_1SH',
                         'ragdoll_name': 'Ragdoll_Enemy_Sentinel_1SH', 'mesh': 'sentinel'}]}]}
    PK.write_pack(a.out, manifest, {'meshes/sentinel.mesh': PK.mesh_bytes(P, N, T, bone, 'f4')})
    pack = PK.load(a.out, kit_version='0.8.0')
    print('%s %s  sha256 %s  %d bytes, %d vertices, %d triangles on %d bones -> %s' % (pack.id, pack.version, pack.sha256, pack.bytes, len(P), len(T), len(bones), a.out))


if __name__ == '__main__':
    main()
