#!/usr/bin/env python3
"""export_packs.py - write the kit's own enemy sets as asset packs (developer tool; never part of a build).

    python modkit/tools/export_packs.py ORIGINAL_DATA_OR_OBB [--out modkit/packs] [--work DIR]

The Marines and the Programs were made by Python code (kit/pw_marine.py, pw_models.py and pw_fx.py, on the
model code pinned in kit/pinned_models/). This tool runs that code once, against the player's own game file for
the skeletons the models are fitted to, and writes what it produced as two packs of plain data:

    modkit/packs/marines/     id gunkata.marines     enemy set "Marines"
    modkit/packs/programs/    id gunkata.programs    enemy set "Programs"

After that the patcher builds from the packs alone and the model code is only needed to make them again (and by
`verify`'s deep check, which compares the two). A pack holds our own geometry and numbers: vertex positions,
normals, triangles, bone names, colours, options. No mesh, texture or sound of the game goes into it.

It prints each pack's sha256; `modkit/known_builds.json` lists them under "builtin_packs".
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), 'kit')
sys.path.insert(0, KIT)
import pw_modkit as K           # noqa: E402
import pack_bases as B          # noqa: E402
import packs as PK              # noqa: E402

M = K.import_marine()
F = K.import_fx()

PACKS = {'Marines': dict(id='gunkata.marines', folder='marines', name='Marines',
                         description='Armoured marines with boltguns: trooper, sergeant, warlord, servo-skull, storm shield, '
                                     'jump-pack assault, trap, and two turrets. Bolter rounds, a star muzzle flash, helmets and pauldrons that break off.'),
         'Programs': dict(id='gunkata.programs', folder='programs', name='Programs',
                          description='Neon-circuit programs with arc pistols: three tiers, a hovering bit, hard-light shield, light cycle, trap, '
                                      'and two turrets. Thin orange bolts, a needle muzzle flash, bodies that shatter into cubes.')}
BASE_OF_LIVE = {b['live']: name for name, b in B.BASES.items()}
RANK_GUNS, RANK_MATERIALS, RANK_MODELS = 0, 5, 13          # the layout of the kit before it had packs (pw_marine.add_marine_set)
FLOAT = 'f8'                                               # the model code works in float64; the packs keep every bit


def flat(groups):
    """welded flat-shaded arrays of [(n,3,3) triangles per submesh] -> positions, normals, triangle counts, indices"""
    P, N, UV, T, idx = M._flat_arrays(list(enumerate(groups)))
    return P, N, [len(i) for i in idx], np.concatenate(idx)


class SetWriter:
    def __init__(self, name):
        self.name, self.files, self.meshes, self.enemies = name, {}, {}, []

    def mesh(self, name, unity, P, N, counts, T, materials, bones=None, bone=None, rank=None):
        spec = {'file': 'meshes/%s.mesh' % name.lower(), 'float': FLOAT, 'vertices': len(P), 'triangles': len(T), 'unity_name': unity}
        if rank is not None: spec['rank'] = rank
        if bones is not None: spec['bones'] = bones
        spec['submeshes'] = [{'material': m, 'triangles': int(n)} for m, n in zip(materials, counts)]
        assert spec['file'] not in self.files and name not in self.meshes
        self.files[spec['file']] = PK.mesh_bytes(P, N, T, bone, FLOAT); self.meshes[name] = spec
        return name


def refs(slots, nsub):
    return [PK.STOCK_KEEP] * nsub if slots is None else [PK.STOCK_GLOW if s == 'glow' else s for s in slots]


def skinned(w, f, m, smr, name, unity_check, mount=False):
    d, info = M.skinned_mesh(f, m, smr, True, mount=mount); assert d['m_Name'] == unity_check
    used = sorted(set(info['bone'].tolist())); names = [info['sk']['names'][b] for b in used]
    bone = np.array([used.index(b) for b in info['bone'].tolist()])
    return w.mesh(name, d['m_Name'], info['P'], info['N'], [len(x) for x in info['I']], np.concatenate(info['I']),
                  refs(info['slots'], len(d['m_SubMeshes'])), names, bone), info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('data', help="the original game file (.obb) or its data.unity3d")
    ap.add_argument('--out', default=os.path.join(os.path.dirname(HERE), 'packs'))
    ap.add_argument('--work', default=None, help='folder for the unpacked game data when an .obb is given')
    a = ap.parse_args()
    data = a.data
    if not data.endswith('.unity3d'):
        assert a.work, '--work DIR is needed to unpack an .obb'
        data = K.extract_data(a.data, os.path.join(a.work, 'orig', 'data.unity3d'))
    assert K.sha256(data) == K.DATA_SHA256, 'not the data.unity3d of the original 1.6.0.2 game file'
    pm = M.meshpatch(); env, bf = pm.load(data); f, res = bf.files[K.SA1], bf.files[K.RES]
    writers = {n: SetWriter(n) for n, _ in M.NEW_SETS}; set_of = lambda m: writers[m['set']]
    # ---- shared static meshes, in the order the kit wrote them: guns by scale, the arc pistol, shields by kind
    rank = RANK_GUNS; gun_name = {}
    for sc in M.GUN_SCALES:
        name = 'boltgun' if sc == M.GUN_SCALES[0] else 'boltgun_%d' % round(sc * 100)
        unity = M.GUN_NAME if sc == M.GUN_SCALES[0] else '%s_%d' % (M.GUN_NAME, round(sc * 100))
        gun_name[sc] = writers['Marines'].mesh(name, unity, *flat([M.boltgun_triangles(sc)]), [PK.STOCK_KEEP], rank=rank); rank += 1
    writers['Programs'].mesh('arc_pistol', M.ARC_NAME, *flat([M._models().arc_pistol()]), [PK.STOCK_KEEP], rank=rank); rank += 1
    shield_name = {}
    for kind in M.SHIELD_KINDS:
        stock, stock_name, unity, build = M.SHIELDS[kind]
        users = {m['set'] for m in M.MODELS if m.get('shield') == kind}; (owner,) = users
        base = [B.BASES[BASE_OF_LIVE[m['live']]] for m in M.MODELS if m.get('shield') == kind][0]; assert base['shield_src'] == (stock, stock_name)
        shield_name[kind] = writers[owner].mesh('shield_' + kind, unity, *flat(build()), ['role:' + r for r in base['shield']], rank=rank); rank += 1
    assert rank == RANK_MATERIALS
    # ---- materials: every set lists the ones it uses, with the rank of the kit's one shared list
    mat_rank = {}; mat_spec = {}
    for n, rgb, edge in M.ENEMY_PAINTS:
        mat_spec[n] = {'name': n, 'kind': 'enemy_body', 'colour': list(rgb), 'unity_name': M.MAT_NAME(n)}
        if edge: mat_spec[n]['edge'] = list(edge)
    for n, rgb in M.ENEMY_GLOWS: mat_spec[n] = {'name': n, 'kind': 'enemy_glow', 'colour': list(rgb), 'unity_name': M.MAT_NAME(n)}
    for i, n in enumerate(mat_spec): mat_spec[n]['rank'] = RANK_MATERIALS + i
    assert RANK_MATERIALS + len(mat_spec) == RANK_MODELS
    used_mats = {n: set() for n in writers}
    # ---- the enemies
    for i, m in enumerate(M.MODELS):
        w = set_of(m); base_name = BASE_OF_LIVE[m['live']]; base = B.BASES[base_name]; src = M.resolve(f, m)
        assert base['slot'] == B.SLOTS[m['slot']]          # (the turrets sit in the same slots of "Normal" and "Robots")
        assert all(base.get(k) == m.get(k) for k in ('rag', 'src_mesh') + (('rag_mesh',) if M.own_rag(m) else ())) and base['objects'][0] == m['objects'][0], m['key']
        assert m['objects'][1] in (base['objects'][1], 0) and base.get('rig') == m.get('rig') and (not m['gun'] or base.get('gun_src') == m.get('gun_src'))
        e = {'slot': B.SLOTS[m['slot']], 'base': base_name, 'rank': RANK_MODELS + i, 'prefab_name': m['live_name']}
        if M.own_rag(m): e['ragdoll_name'] = m['rag_name']
        else: e['ragdoll'] = {'share': B.SLOTS[M.MODEL[m['rag_share']]['slot']]}
        if m['scale'] != 1.0: e['scale'] = m['scale']
        if not M.is_static(m):
            e['mesh'], info = skinned(w, f, m, src['live']['smr'], m['key'], m['mesh'])
            assert sorted(info['sk']['names']) == base['bones'] and len(info['sk']['mesh']['m_SubMeshes']) == base['submeshes'], m['key']
            used_mats[m['set']] |= set(info['slots'] or []) - {'glow'}
        if m['gun']: e['gun'] = {'mode': 'main', 'mesh': gun_name[m['gun']], 'muzzle': [float(v) for v in M.muzzle_of(m['gun'])]}
        if m.get('gun_swap'): assert not m['gun']; e['gun'] = {'mode': 'swap', 'mesh': 'arc_pistol'}
        if m.get('shield'): e['shield'] = shield_name[m['shield']]
        if m.get('mount'):
            e['mount'], xinfo = skinned(w, f, m, src['live']['mount'], m['key'] + '_mount', m['mount']['name'], mount=True)
            assert sorted(xinfo['sk']['names']) == base['mount']['bones'] and len(xinfo['sk']['mesh']['m_SubMeshes']) == base['mount']['submeshes']
            used_mats[m['set']] |= set(xinfo['slots'] or []) - {'glow'}
        if m.get('statics'):
            builder, table = m['statics']; e['parts'] = {}; assert {k: table[k] for k in table} == base['statics'] and list(table) == list(base['statics'])
            for part, (flt, rend) in src['live']['statics'].items():
                keys = [M._mat_key(f, pp) for pp in f.objects[rend].read_typetree()['m_Materials']]
                assert [{'armour': 'body', 'glow': 'glow'}[k] for k in keys] == base['parts'][part], (m['key'], part, keys)
                geo = M._models().TURRETS[builder]()[part]
                e['parts'][part] = w.mesh('%s_%s' % (m['key'], part), M.part_name(m, part), *flat([geo[k] for k in keys]), ['role:' + r for r in base['parts'][part]])
        if m.get('shield') or m.get('statics'):
            sm = {k: m[v] for k, v in (('body', 'main'), ('glow', 'glow'), ('shield_glow', 'shield_glow')) if m.get(v)}
            if sm: e['static_materials'] = sm; used_mats[m['set']] |= set(sm.values())
        key = m['key']
        if key in F.CUBE_MODELS:
            e['death'] = {'cubes': {'count': F.CUBES, 'edge': list(F.CUBE_EDGE_OF.get(key, F.CUBE_EDGE))}}
        elif key in F.BREAK:
            e['death'] = {'detach': [{'bone': p['bone'], 'name': p['name'], 'impulse': list(p['impulse']), 'spin': p['spin'], 'variance': p['variance'], 'mass': p['mass']}
                                     for p in F.BREAK[key]]}
            if key in F.MASS_MODELS: e['death']['mass_scale'] = F.MARINE_MASS
        w.enemies.append(e)
    # ---- shots
    shapes = {'Marines': ({'kind': 'slug', 'nose_radius': 0.085, 'nose_length': 0.26, 'tip_z': 0.09, 'trail_length': 1.3, 'trail_radius': 0.8, 'trail_z': -0.12},
                          {'kind': 'streak', 'radius': 1.15, 'length': 1.5, 'tip_z': 0.09}),
              'Programs': ({'kind': 'radial', 'scale': 0.6}, {'kind': 'radial', 'scale': 0.8})}
    tint_key = {v: k for k, v in B.TINTS.items()}
    out = {}
    for set_name, source in M.NEW_SETS:
        w = writers[set_name]; spec = F.SPECS[set_name](); stock = B.SHOTS[source]
        assert (spec['proj'], spec['cheap'], spec['flash']) == (stock['projectile']['mb'], stock['cheap']['mb'], stock['flash'])
        shots = {}
        for (key, mb, mesh, fn, mname, pname), shape in zip(spec['shots'], shapes[set_name]):
            assert (mb, mesh) == (stock[key]['mb'], stock[key]['mesh']); shots[key] = {'shape': shape, 'mesh_name': mname, 'prefab_name': pname}
        tris = spec['flash_tris']; nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]); nrm /= np.linalg.norm(nrm, axis=1)[:, None]
        fm = w.mesh('flash', spec['flash_mesh'], tris.reshape(-1, 3), np.repeat(nrm, 3, 0), [len(tris)], np.arange(3 * len(tris)).reshape(-1, 3), [PK.STOCK_KEEP])
        shots['flash'] = {'mesh': fm, 'material_name': spec['flash_material'], 'prefab_name': spec['flash_name']}
        if spec.get('flash_keys'): shots['flash']['gradient'] = [list(c) for c in spec['flash_keys']]
        if spec.get('bolt_colours'):
            shots['tint'] = dict({'material_name': spec['bolt_material']}, **{tint_key[k]: list(v) for k, v in spec['bolt_colours'].items()})
        meta = PACKS[set_name]
        manifest = {'format': PK.FORMAT, 'id': meta['id'], 'name': meta['name'], 'version': '1.0.0', 'author': 'Gunkata',
                    'license': 'MIT', 'description': meta['description'],
                    'requires': {'game': '1.6.0.2', 'kit': '0.8.0', 'features': ['enemy-set/1']},
                    'provides': {'enemy_sets': [set_name]},
                    'files': None,
                    'enemy_sets': [{'name': set_name, 'based_on': source,
                                    'materials': [mat_spec[n] for n in mat_spec if n in used_mats[set_name]],
                                    'meshes': w.meshes, 'enemies': w.enemies, 'shots': shots}]}
        folder = os.path.join(a.out, meta['folder'])
        if os.path.isdir(folder):
            import shutil
            shutil.rmtree(folder)
        PK.write_pack(folder, manifest, w.files)
        import hashlib
        digest = hashlib.sha256(open(os.path.join(folder, 'pack.json'), 'rb').read()).hexdigest()
        pack = PK.load(folder, kit_version='0.8.0', builtin_hashes={digest}); out[meta['id']] = pack
        print('%s %s  sha256 %s  %d bytes, %d meshes, %d triangles, %d enemies -> %s'
              % (pack.id, pack.version, pack.sha256, pack.bytes, len(w.meshes), pack.triangles, len(w.enemies), folder))
    unused = set(mat_spec) - set().union(*used_mats.values()); assert not unused, ('a material of the kit that no enemy uses', unused)


if __name__ == '__main__':
    main()
