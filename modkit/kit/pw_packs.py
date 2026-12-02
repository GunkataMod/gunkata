#!/usr/bin/env python3
"""pw_packs.py - apply asset packs to the game data (Pistol Whip Quest 1.6.0.2). Local files only.

The one code path that adds enemy sets. It is driven by pack data alone (packs.py reads and checks a pack;
pack_bases.py is the allow-list of stock objects a pack may build on); nothing here knows "Marines" or "Programs".
`pw_modkit.py build` calls apply() after the kit's own base steps, `pw_modkit.py verify` calls verify().

  apply(bf, packs) -> ledger     adds everything the packs hold to the opened bundle and says which pathIDs
                                 belong to which pack
  verify(A, B, new_ids, packs)   structural checks of a reloaded build against the original

Layout. Every object goes to sharedassets1.assets above what exists. Packs are applied group by group: first the
kit's own packs together, then every other pack on its own, in the order of their ids. So one SET of packs always
gives one file, whatever order they were named in, and a pack that is added to a build moves no object of the
packs before it. Within a group:
  stage 1  the shared meshes (guns, shields), the materials and the enemies, in the order they stand in the pack
           (meshes, materials, enemies); then the group's sets are appended to EnemyDB and one profile per enemy to
           RagdollDB;
  stage 2  set by set: shots (projectile, cheap projectile, muzzle flash), then the death options of its enemies;
  stage 3  prop materials.
The kit's own packs carry a `rank` on every stage-1 object and are written together in rank order, with identical
materials shared: that reproduces, byte for byte, the layout of the kit before it had packs (the build that was
played in a headset), where the two sets were made by one piece of code. No other pack may carry a rank.

The cloning itself (which objects, which references move, which material arrays grow) is the code of pw_marine.py
and pw_fx.py that the kit has always used; this module feeds it from pack data instead of from tables.
"""
import copy
import struct

import numpy as np

import pack_bases as B
import packs as PK
import pw_modkit as K

M = K.import_marine()                                             # cloning helpers; its model tables are not used here
F = K.import_fx()

U = struct.unpack_from
SA1, RES = K.SA1, K.RES
LIKE_MESH = K.P.obj('mesh.enm_1SH_Henchmen_geo_LOD2')                                                   # any Mesh of sharedassets1: the type entry new meshes get
ROLE_OF_KEY = {'armour': 'body', 'glow': 'glow'}
CUBE_NAME = 'DerezCube_'


# ------------------------------------------------------------------ the plan: what goes where, from the packs alone
def groups(packs):
    """the packs in the groups they are applied in: the kit's own together, then each other pack alone, by id"""
    packs = PK.apply_order(packs); own = [p for p in packs if p.builtin]
    return ([own] if own else []) + [[p] for p in packs if not p.builtin]


def set_order(packs):
    return [(p, s) for p in PK.apply_order(packs) for s in p.sets]


def enemy_key(s, e):
    return '%s/%s' % (s['name'], e['slot'])


def material_key(mat):
    return (mat['kind'], tuple(mat['colour']), tuple(mat['edge']) if mat['edge'] else None, mat['unity_name'])


def stage1(packs):
    """[(pack, set, kind, thing)] of one group of packs, for kind 'mesh' (a gun or shield mesh), 'material', 'enemy', in
    the order they are written."""
    items = []
    for p in packs:
        n = 0
        for s in p.sets:
            for msh in s['meshes'].values():
                if msh.kind in ('gun', 'shield'): items.append(((msh.rank, p.id, n), p, s, 'mesh', msh)); n += 1
            for mat in s['materials'].values(): items.append(((mat['rank'], p.id, n), p, s, 'material', mat)); n += 1
            for e in s['enemies']: items.append(((e['rank'], p.id, n), p, s, 'enemy', e)); n += 1
    items.sort(key=lambda x: x[0]); at = {id(x[4]): i for i, x in enumerate(items)}
    for i, (_, p, s, kind, e) in enumerate(items):               # an enemy is written after what it uses
        if kind == 'enemy':
            uses = [s['materials'][r] for r in (e.get('slots') or []) + (e.get('mount_slots') or []) + list(e['static_materials'].values()) if r in s['materials']]
            uses += [x for x in ((e['gun'] or {}).get('mesh'), e['shield']) if x is not None]
            if any(at[id(x)] > i for x in uses):
                raise PK.PackError('bad_rank', '%s: the enemy %s/%s is ranked before a mesh or material it uses' % (p.id, s['name'], e['slot']))
    return [x[1:] for x in items]


def model_spec(s, e):
    """the dict pw_marine's cloning code reads for one enemy: the pack's choices over the allow-listed base."""
    b = B.BASES[e['base']]; own = 'share' not in e
    m = dict(key=enemy_key(s, e), set=s['name'], slot=B.SLOTS.index(e['slot']), from_set=b['set'], live=b['live'], rag=b['rag'],
             src_mesh=b.get('src_mesh'), rag_mesh=b.get('rag_mesh'), objects=(b['objects'][0], b['objects'][1] if own else 0),
             live_name=e['prefab_name'], rag_name=e.get('ragdoll_name'), scale=e['scale'], gun=None,
             mesh=e['mesh'].unity_name if e['mesh'] else None,
             main=e['static_materials'].get('body'), glow=e['static_materials'].get('glow'), shield_glow=e['static_materials'].get('shield_glow'))
    if b['bones'] is None: m['kind'] = 'static'
    if b.get('rig'): m['rig'] = b['rig']
    if not own: m['rag_share'] = '%s/%s' % (s['name'], e['share'])
    if 'gun_src' in b: m['gun_src'] = b['gun_src']
    if e['gun'] and e['gun']['mode'] == 'main': m['gun'] = e['gun']['mesh'].name; m['muzzle'] = [float(v) for v in e['gun']['muzzle']]
    if e['gun'] and e['gun']['mode'] == 'swap': m['gun_swap'] = True
    if e['shield']: m['shield'] = e['shield'].name; m['shield_src'] = b['shield_src'][0]
    if e['mount']: m['mount'] = dict(mesh=b['mount']['mesh'], name=e['mount'].unity_name)
    if e['parts']: m['statics'] = (None, {part: b['statics'][part] for part in b['statics'] if part in e['parts']})
    return m


def describe(packs):
    """what a build with these packs offers a level: features and names (for the JSON beside the build)."""
    sets = [s['name'] for _, s in set_order(packs)]
    props = [x['material'] for p in PK.apply_order(packs) for x in p.prop_materials]
    return dict(enemy_sets=sets, prop_materials=props)


# ------------------------------------------------------------------ meshes from pack data
def planar_uv(P, N):
    """the kit's own UVs: each vertex projected along the dominant axis of its normal (a pack carries none)."""
    ax = np.argmax(np.abs(N), axis=1); pick = np.array([(2, 1), (0, 2), (0, 1)])[ax]
    return np.clip(np.take_along_axis(P, pick, 1) * .45 + .5, .02, .98)


def static_mesh(src, mesh):
    """-> (typetree dict, info) of a static Mesh with the vertex layout of the stock mesh object `src` (pos, normal,
    tangent, uv0) and the pack mesh's geometry, one submesh per stock submesh."""
    pm = M.meshpatch(); d = copy.deepcopy(src.read_typetree()); old = pm.decode(d)
    assert set(old) == {'pos', 'normal', 'tangent', 'uv0', 'idx'} and d['m_IndexFormat'] == 0, (mesh.name, 'stock layout')
    assert len(d['m_SubMeshes']) == len(mesh.submeshes), (mesh.name, 'the stock mesh has %d submeshes' % len(d['m_SubMeshes']))
    assert not d['m_BindPose'] and d['m_StreamData']['size'] == 0
    P, N = mesh.P, mesh.N; UV = planar_uv(P, N); idx = mesh.sub_triangles(); allI = np.concatenate(idx)
    pm.encode(d, dict(pos=P.astype('f4'), normal=N.astype('f4'), tangent=pm.tangents(P, N, UV, allI).astype('f4'), uv0=UV.astype('f4')))
    d['m_IndexBuffer'] = allI.reshape(-1).astype('<u2').tobytes(); first = 0
    for sm, I in zip(d['m_SubMeshes'], idx):
        used = np.unique(I)
        sm.update(firstByte=first * 2, indexCount=int(I.size), topology=0, baseVertex=0, firstVertex=int(used.min()),
                  vertexCount=int(used.max() - used.min() + 1), localAABB=pm.aabb(P[used])); first += I.size
    d['m_LocalAABB'] = pm.aabb(P); d['m_Name'] = mesh.unity_name
    return d, dict(verts=len(P), tris=len(allI))


def skinned_mesh(f, smr_id, stock_mesh, mesh, slots):
    """-> (typetree dict, info) of a skinned Mesh for the stock SkinnedMeshRenderer `smr_id`: the pack mesh's geometry
    on the layout and bind poses of the stock mesh, every vertex on ONE bone (named in the pack, looked up here) with
    weight 1. slots = material slot per submesh, or None to keep the stock submesh count and materials."""
    pm = M.meshpatch(); sk = M.read_skeleton(f, smr_id); assert (sk['mesh_file'], sk['mesh_id']) == stock_mesh, (mesh.name, 'stock mesh')
    d = copy.deepcopy(sk['mesh']); old = pm.decode(d); nsub = len(d['m_SubMeshes'])
    assert set(old) - {'bw'} == {'pos', 'normal', 'tangent', 'uv0', 'bi', 'idx'}, set(old)
    assert d['m_IndexFormat'] == 0 and d['m_MeshCompression'] == 0 and not d['m_VariableBoneCountWeights']['m_Data']
    assert not d['m_Shapes']['channels'] and d['m_StreamData']['size'] == 0
    t = old['idx'].reshape(-1, 3); P0 = old['pos'].astype('f8')
    agree = (np.cross(P0[t[:, 1]] - P0[t[:, 0]], P0[t[:, 2]] - P0[t[:, 0]]) * old['normal'][t].mean(1)).sum(1)
    assert (agree > 0).mean() > .88, 'stock winding is not cross(b-a,c-a) = outward'
    bone_of = {n: i for i, n in enumerate(sk['names'])}
    assert all(b in bone_of for b in mesh.bones), (mesh.name, 'bone not on the stock skeleton', [b for b in mesh.bones if b not in bone_of])
    if slots is None: assert nsub == len(mesh.submeshes), (mesh.name, 'stock submeshes', nsub)
    else:
        nsub = len(slots); d['m_SubMeshes'] = [copy.deepcopy(d['m_SubMeshes'][0]) for _ in range(nsub)]
    P, N = mesh.P, mesh.N; UV = planar_uv(P, N); bone = np.array([bone_of[b] for b in mesh.bones])[mesh.bone]
    I = mesh.sub_triangles(); ntri = sum(len(x) for x in I); allI = np.concatenate(I); assert len(P) < 65536 and len(I) == nsub
    arrs = dict(pos=P.astype('f4'), normal=N.astype('f4'), tangent=pm.tangents(P, N, UV, allI).astype('f4'), uv0=UV.astype('f4'))
    bi = np.zeros((len(P), old['bi'].shape[1]), old['bi'].dtype); bi[:, 0] = bone; arrs['bi'] = bi
    if 'bw' in old:
        bw = np.zeros((len(P), old['bw'].shape[1]), 'f4'); bw[:, 0] = 1; arrs['bw'] = bw
    pm.encode(d, arrs)
    d['m_IndexBuffer'] = allI.reshape(-1).astype('<u2').tobytes(); first = 0
    for sub, sm in enumerate(d['m_SubMeshes']):
        used = np.unique(I[sub])
        sm.update(firstByte=first * 2, indexCount=int(I[sub].size), topology=0, baseVertex=0,
                  firstVertex=int(used.min()), vertexCount=int(used.max() - used.min() + 1), localAABB=pm.aabb(P[used]))
        first += I[sub].size
    d['m_LocalAABB'] = pm.aabb(P); d['m_Name'] = mesh.unity_name
    assert len(d['m_BonesAABB']) == len(sk['bps'])
    for b, bp in enumerate(sk['bps']):
        sel = bone == b
        if sel.any():
            Q = P[sel] @ bp[:3, :3].T + bp[:3, 3]; d['m_BonesAABB'][b] = {'m_Min': pm.v3(Q.min(0)), 'm_Max': pm.v3(Q.max(0))}
        else:
            d['m_BonesAABB'][b] = {'m_Min': pm.v3([np.inf] * 3), 'm_Max': pm.v3([-np.inf] * 3)}
    rb = sk['bps'][sk['root']]
    return d, dict(sk=sk, verts=len(P), tris=ntri, slots=slots, smr_aabb=pm.aabb(P @ rb[:3, :3].T + rb[:3, 3]))


def kit_slots(slots):
    """pack material references -> the slot names pw_marine's code uses ('glow' = the stock palette glow)."""
    return None if slots is None else ['glow' if r == PK.STOCK_GLOW else r for r in slots]


# ------------------------------------------------------------------ materials
def add_material(bf, mat, next_id):
    """a fixed-colour clone of the stock enemy body (or glow) material and of its dissolve twin. They are not
    LiveMaterial entries, so the level palette never writes them. -> ({'mat', 'dis', 'glow'}, next free pathID)"""
    f, res = bf.files[SA1], bf.files[RES]; sa1_ext = K.ext_names(f); like = f.objects[M.SRC_BODY_DIS]; glow = mat['kind'] == 'enemy_glow'
    rgb = tuple(mat['colour'])
    cols = {'_Color': rgb} if glow else {'_HueMaster': rgb, '_Edgelight_Tint': tuple(mat['edge']) if mat['edge'] else tuple(c + (1.0 - c) * M.EDGE_MIX for c in rgb)}
    out = []
    for sf, pid, name in ((res, M.SRC_GLOW if glow else M.SRC_BODY, mat['unity_name']), (f, M.SRC_GLOW_DIS if glow else M.SRC_BODY_DIS, mat['unity_name'] + '_Dissolve')):
        so = sf.objects[pid]; d = so.read_typetree(); s_ext = K.ext_names(sf)
        assert so.type.name == 'Material' and K.write_tree(so, d) == K.raw_of(so), 'Material typetree round trip is not byte exact'

        def fix(pp):                                              # PPtrs of the source file -> PPtrs valid in sharedassets1
            if pp['m_PathID'] == 0: return
            name_ = sf.name if pp['m_FileID'] == 0 else s_ext[pp['m_FileID'] - 1]
            pp['m_FileID'] = 0 if name_ == SA1 else sa1_ext.index(name_) + 1
        K.walk_pptrs(d, fix); d['m_Name'] = name; cl = d['m_SavedProperties']['m_Colors']; hit = 0
        for i, (k, v) in enumerate(cl):
            if k in cols: c = cols[k]; cl[i] = (k, {'r': c[0], 'g': c[1], 'b': c[2], 'a': v['a']}); hit += 1
        assert hit == len(cols), (name, hit)
        K.add_object(f, like, K.write_tree(like, d), next_id); out.append(next_id); next_id += 1
    return dict(mat=out[0], dis=out[1], glow=glow), next_id


# ------------------------------------------------------------------ shots
def shape_fn(shape):
    """the allow-listed re-shapings of a stock projectile mesh: fn(P, sub) -> (P', per-vertex (radial, axial) stretch)."""
    kind = shape['kind']
    if kind == 'slug':                # stock bullet: nose cone = submesh 0, streak = submesh 1
        def fn(P, sub):
            Q = P.copy(); S = np.ones((len(P), 2)); a, b = sub == 0, sub == 1
            z0, z1 = P[a][:, 2].min(), P[a][:, 2].max(); assert 0.04 < z0 < z1 < 0.1 and np.abs(P[a][:, :2]).max() < 0.03
            kr, kz = shape['nose_radius'] / np.abs(P[a][:, :2]).max(), shape['nose_length'] / (z1 - z0)
            Q[a, :2] *= kr; Q[a, 2] = shape['tip_z'] - (z1 - P[a][:, 2]) * kz; S[a] = (kr, kz)
            zf, zb = P[b][:, 2].max(), P[b][:, 2].min(); assert zb < -3 and abs(zf - z0) < 0.01
            kz2 = shape['trail_length'] / (zf - zb); Q[b, :2] *= shape['trail_radius']; Q[b, 2] = shape['trail_z'] + (P[b][:, 2] - zf) * kz2
            S[b] = (shape['trail_radius'], kz2)
            return Q, S
    elif kind == 'streak':            # stock cheap bullet: one streak
        def fn(P, sub):
            z1, zb = P[:, 2].max(), P[:, 2].min(); assert zb < -2 and z1 < 0.1
            kz = shape['length'] / (z1 - zb); Q = P.copy(); Q[:, :2] *= shape['radius']; Q[:, 2] = shape['tip_z'] - (z1 - P[:, 2]) * kz
            return Q, np.tile([shape['radius'], kz], (len(P), 1))
    else:
        fn = F.thin_bolt(shape['scale'])
    return fn


def shots_spec(s):
    stock = B.SHOTS[s['based_on']]; sh = s['shots']; fm = sh['flash']['mesh']
    spec = dict(proj=stock['projectile']['mb'], cheap=stock['cheap']['mb'], flash=stock['flash'],
                shots=[(key, stock[key]['mb'], stock[key]['mesh'], shape_fn(sh[key]['shape']), sh[key]['mesh_name'], sh[key]['prefab_name'])
                       for key in ('projectile', 'cheap')],
                flash_mesh=fm.unity_name, flash_material=sh['flash']['material_name'], flash_name=sh['flash']['prefab_name'],
                flash_tris=fm.P[fm.T])
    if sh['flash']['gradient']: spec['flash_keys'] = [tuple(c) for c in sh['flash']['gradient']]
    if sh['tint']:
        spec['bolt_material'] = sh['tint']['material_name']
        spec['bolt_colours'] = {B.TINTS[k]: tuple(v) for k, v in sh['tint']['colours'].items()}
    return spec


def add_death(f, key, e, rag):
    """the death options of one enemy on its own ragdoll clone: Detachable pieces by bone (with heavier bodies), or
    the whole mesh as cubes. -> F.attach_pieces result"""
    death = e['death']; c = F.ragdoll_ctx(f, rag); assert 'smr' in c, (key, 'is not a plain skinned ragdoll')
    if 'cubes' in death:
        assert len(c['rd']['bones']) == 11, (key, 'is not a plain skinned ragdoll')
        pieces, arrays, sub_tris = F.cube_layout(c, n=death['cubes']['count'], edge_range=tuple(death['cubes']['edge']))
        return F.attach_pieces(f, c, pieces, arrays, sub_tris, 'Derez_' + c['md']['m_Name'])
    got = F.bone_pieces(c, [dict(p, impulse=tuple(p['impulse'])) for p in death['detach']]); assert got, (key, 'a piece has no geometry on its bone')
    if death['mass_scale'] is not None:
        for rb in c['rd']['bodies']:
            d = c['trees'][rb]; d['m_Mass'] = float(d['m_Mass']) * death['mass_scale']; F.wtree(f.objects[rb], d)
    pieces, arrays, sub_tris = got
    return F.attach_pieces(f, c, pieces, arrays, sub_tris, 'Rag_' + c['md']['m_Name'])


# ------------------------------------------------------------------ apply
def apply(bf, packs):
    """add everything `packs` hold to the opened bundle. -> ledger = [(pack id, what, first pathID, last pathID)]:
    every object this call adds is in exactly one entry."""
    packs = PK.check_together(packs); f = bf.files[SA1]; ledger = []; names = {}
    opaque = K.standins(packs)                                  # see-through kinds as stand-ins: no sources, or the option
    if opaque:
        print('%d see-through prop materials built OPAQUE on %s, %s: %s (each a flat unlit material of the same name and colour)'
              % (len(opaque), K.P.id, 'as --opaque-see-through asks' if K.OPAQUE_SEE_THROUGH else 'which has no see-through materials',
                 ', '.join(opaque)))
    for p, s in set_order(packs):                               # object names: no two packs may write the same prefab name
        for n in [e['prefab_name'] for e in s['enemies']] + [e['ragdoll_name'] for e in s['enemies'] if 'ragdoll_name' in e]:
            if names.setdefault(n, p.id) != p.id:
                raise PK.PackError('pack_conflict', 'the packs %s and %s both name a prefab "%s"' % (names[n], p.id, n))
    added = []
    for group in groups(packs):
        apply_group(bf, group, added, ledger)
        added += [s['name'] for p in group for s in p.sets]
    spans = sorted((a, b_) for _, _, a, b_ in ledger)
    assert all(x[1] + 1 == y[0] for x, y in zip(spans, spans[1:])), 'the packs\' objects are not one contiguous block'
    return ledger


def apply_group(bf, packs, added, ledger):
    """one group of packs (groups()): `added` = the names of the sets earlier groups appended to EnemyDB."""
    f, res = bf.files[SA1], bf.files[RES]
    order = [(p, s) for p in packs for s in p.sets]
    if order:
        edb = f.objects[M.ENEMY_DB]; raw = K.raw_of(edb); sets = M.parse_enemy_db(raw)
        assert [s['name'] for s in sets] == B.STOCK_SETS + added and B.STOCK_SETS == M.STOCK_SETS, 'enemy sets differ (input is not an original OBB?)'
        rdb = f.objects[M.RAGDOLL_DB]; rraw = K.raw_of(rdb); profiles, rbody = M.parse_ragdoll_db(rraw); assert len(profiles) >= 46
        ragdoll_of = dict(profiles); kinds = M.script_kinds(f)
        like = f.objects[LIKE_MESH]
        assert like.type.name == 'Mesh' and K.write_tree(like, like.read_typetree()) == K.raw_of(like), 'Mesh typetree round trip is not byte exact'
    next_id = max(f.objects) + 1; start = len(ledger)

    def put(d):                                                   # a new Mesh object
        nonlocal next_id
        K.add_object(f, like, K.write_tree(like, d), next_id); next_id += 1; return next_id - 1
    mesh_ids, mats, done, models = {}, {}, {}, []
    for p, s, kind, x in stage1(packs):
        first = next_id
        if kind == 'mesh':
            if x.kind == 'gun':
                src = res.objects[M.SRC_GUN_MESH]; assert src.read_typetree()['m_Name'] == 'EnemyGun'
            else:
                srcs = {B.BASES[e['base']]['shield_src'] for e in s['enemies'] if e['shield'] is x}; assert len(srcs) == 1, (x.name, 'one shield mesh on two kinds of shield')
                (pid, stock_name), = srcs; src = f.objects[pid]; assert src.read_typetree()['m_Name'] == stock_name
            d, info = static_mesh(src, x); mesh_ids[(p.id, s['name'], x.name)] = put(d); what = 'mesh %s' % x.unity_name
        elif kind == 'material':
            k = material_key(x)
            if k not in mats: mats[k], next_id = add_material(bf, x, next_id)
            what = 'material %s' % x['unity_name']
        else:
            e = x; m = model_spec(s, e); key = m['key']; base = B.BASES[e['base']]
            set_mats = {n: mats[material_key(v)] for n, v in s['materials'].items() if material_key(v) in mats}
            src = M.resolve(f, m); stock = sets[B.STOCK_SETS.index(base['set'])]
            assert stock['prefabs'][m['slot']] == (0, m['live']), (key, 'slot does not hold the expected stock prefab')
            assert ragdoll_of.get(src['live']['root']) == m['rag'], (key, 'RagdollDB does not pair these prefabs')
            mesh_id = info = mount = None; part_ids = {}; note = []
            if e['mesh']:
                md, info = skinned_mesh(f, src['live']['smr'], (SA1, m['src_mesh']), e['mesh'], kit_slots(e['slots'])); mesh_id = put(md)
                note.append('mesh %d "%s" %d verts %d tris%s' % (mesh_id, m['mesh'], info['verts'], info['tris'], ', materials %s' % info['slots'] if info['slots'] else ''))
            if e['mount']:
                xd, xinfo = skinned_mesh(f, src['live']['mount'], base['mount']['mesh'], e['mount'], kit_slots(e['mount_slots'])); mount = (put(xd), xinfo)
                note.append('mount mesh %d "%s" %d tris' % (mount[0], m['mount']['name'], xinfo['tris']))
            for part, (flt, rend) in src['live']['statics'].items():
                fn, pid = base['statics'][part][0]; so = M._file(f, 0 if fn == SA1 else K.file_id(f, fn)).objects[pid]
                keys = [ROLE_OF_KEY[M._mat_key(f, pp)] for pp in f.objects[rend].read_typetree()['m_Materials']]
                assert keys == base['parts'][part], (key, part, 'material order of the stock part', keys)
                pd, pinfo = static_mesh(so, e['parts'][part]); part_ids[part] = put(pd)
                if 'rag' in src and part in src['rag']['statics']:  # the ragdoll's part: same frame and material order, so the same mesh
                    rflt, rr = src['rag']['statics'][part]
                    assert [M._mat_key(f, pp) for pp in f.objects[rr].read_typetree()['m_Materials']] == [M._mat_key(f, pp) for pp in f.objects[rend].read_typetree()['m_Materials']]
                    ta, tb = (f.objects[f.objects[x_].read_typetree()['m_GameObject']['m_PathID']].read_typetree()['m_Name'] for x_ in (flt, rflt)); assert ta == tb, (ta, tb)
            if part_ids: note.append('static parts %s' % part_ids)
            gun_ids = {}; shield_ids = {}
            if e['gun']: gun_ids[m['gun'] if e['gun']['mode'] == 'main' else 'arc'] = mesh_ids[(p.id, s['name'], e['gun']['mesh'].name)]
            if e['shield']: shield_ids[m['shield']] = mesh_ids[(p.id, s['name'], e['shield'].name)]
            lmap, next_id = M.clone_model(f, m, 'live', src['live'], next_id, kinds, mesh_id, info, gun_ids, shield_ids, set_mats, mount, part_ids)
            if 'share' not in e:
                rmap, next_id = M.clone_model(f, m, 'rag', src['rag'], next_id, kinds, mesh_id, info, gun_ids, shield_ids, set_mats, None, part_ids)
                ragdoll = rmap[m['rag']]; note.append('ragdoll %s pathID %d' % (m['rag_name'], ragdoll))
            else:
                owner = done[m['rag_share']]; assert owner['m']['rag'] == m['rag'] and owner['m']['scale'] == m['scale'] and 'share' not in owner['e'], (key, 'cannot share that ragdoll')
                ragdoll = owner['ragdoll']; note.append('ragdoll shared with %s (pathID %d)' % (m['rag_share'], ragdoll))
            done[key] = dict(m=m, e=e, enemy=lmap[m['live']], live_go=lmap[src['live']['root']], ragdoll=ragdoll); models.append(key)
            what = 'enemy %s' % key
            print('  %-18s slot %d: prefab %s (clone of %s) script pathID %d%s; %s'
                  % (key, m['slot'], m['live_name'], M._name(f, src['live']['root']), lmap[m['live']], ', root scale %.2f' % m['scale'] if m['scale'] != 1 else '', '; '.join(note)))
        if next_id > first: ledger.append((p.id, what, first, next_id - 1))
    if order:
        b = bytearray(raw); at = M.sets_at(raw)
        for p, s in order:
            source = sets[B.STOCK_SETS.index(s['based_on'])]; tail = bytearray(raw[source['tail_at']:source['end']])
            for e in s['enemies']:
                struct.pack_into('<iq', tail, source['prefab_at'] - source['tail_at'] + 12 * B.SLOTS.index(e['slot']), 0, done[enemy_key(s, e)]['enemy'])
            b += K.wstring(s['name']) + tail
        struct.pack_into('<I', b, at, len(sets) + len(order)); edb.set_raw_data(bytes(b))
        rb = bytearray(rraw)
        for key in models: rb += struct.pack('<iqiqII', 0, done[key]['live_go'], 0, done[key]['ragdoll'], 0, 0)
        struct.pack_into('<I', rb, rbody, len(profiles) + len(models)); rdb.set_raw_data(bytes(rb))
        f.mark_changed()
        print('enemy sets %s (index %d..): %d enemies, %d new objects (pathID %d..%d) in %s'
              % ([s['name'] for _, s in order], len(sets), len(models), sum(l[3] - l[2] + 1 for l in ledger[start:]), ledger[start][2], ledger[-1][3], SA1))
    # ---- stage 2: shots and deaths, set by set
    for p, s in order:
        if s['shots']:
            first = max(f.objects) + 1; F._add_shots(bf, s['name'], shots_spec(s)); ledger.append((p.id, 'shots %s' % s['name'], first, max(f.objects)))
        for e in s['enemies']:
            if e['death']:
                key = enemy_key(s, e); first = max(f.objects) + 1; r = add_death(f, key, e, done[key]['ragdoll'])
                assert (r['first'], r['last']) == (first, max(f.objects)); ledger.append((p.id, 'death %s' % key, first, r['last']))
                print('  death %s: %d Detachable pieces, mesh %d, objects %d..%d' % (key, len(r['pieces']), r['mesh'], r['first'], r['last']))
    # ---- stage 3: prop materials
    for p in packs:
        for kind in PK.PROP_KIND_ORDER:
            cols = [(x['name'], tuple(x['colour'])) + ((x.get('opacity'),) if kind in K.TRANSLUCENT else ())
                    for x in p.prop_materials if x['kind'] == kind]
            if cols:
                first = max(f.objects) + 1
                if kind in K.TRANSLUCENT:
                    K.add_translucent_materials(bf, kind, cols)
                else:
                    (K.add_flat_materials if kind == 'Flat' else K.add_paint_materials)(bf, cols, None)
                ledger.append((p.id, 'prop materials %s' % kind, first, max(f.objects)))


# ------------------------------------------------------------------ verify
def has_enemy_sets(packs):
    return any(p.sets for p in packs)


def verify(A, B_, new_ids, packs, ledger):
    """structural checks of the reloaded build B_ against the original A for these packs. `ledger` is what apply()
    returned in an independent rebuild (pw_modkit.cmd_verify has already shown that the rebuild and B_ are equal object
    for object), so it says which added object belongs to which pack. -> {pack id: set of pathIDs}"""
    packs = PK.check_together(packs); oa, f = A.files[SA1], B_.files[SA1]; order = set_order(packs)
    owned = {}
    for pid, what, a, b in ledger:
        ids = set(range(a, b + 1)); assert ids <= new_ids and not any(ids & v for v in owned.values()), ('pathIDs of', pid, what)
        owned.setdefault(pid, set()).update(ids)
    oraw, nraw = oa.objects[M.ENEMY_DB].get_raw_data(), f.objects[M.ENEMY_DB].get_raw_data()
    if not order:
        assert oraw == nraw and oa.objects[M.RAGDOLL_DB].get_raw_data() == f.objects[M.RAGDOLL_DB].get_raw_data()
        print('enemySets: EnemyDB and RagdollDB are the stock objects (no pack adds an enemy set)'); return owned
    # --- EnemyDB: the stock part is identical apart from the two counts of the lists that grow
    osets, nsets = M.parse_enemy_db(oraw), F.parse_sets(nraw)
    at = M.sets_at(nraw); grow = at - M.ENEMY_SETS_AT; pool_end = M.POOL_AT + 4 + 20 * M.POOL_STOCK
    assert M.sets_at(oraw) == M.ENEMY_SETS_AT
    assert nraw[:M.POOL_AT] == oraw[:M.POOL_AT] and nraw[M.POOL_AT + 4:pool_end] == oraw[M.POOL_AT + 4:pool_end], 'stock pool sizes changed'
    assert nraw[pool_end + grow:at] == oraw[pool_end:M.ENEMY_SETS_AT] and nraw[at + 4:len(oraw) + grow] == oraw[M.ENEMY_SETS_AT + 4:], 'stock enemy sets changed'
    names = [s['name'] for s in nsets]; assert names == B.STOCK_SETS + [s['name'] for _, s in order], names
    opool, pool = M.pool_sizes(oraw), M.pool_sizes(nraw); assert pool[:len(opool)] == opool
    oprof, _ = M.parse_ragdoll_db(oa.objects[M.RAGDOLL_DB].get_raw_data()); nprof, _ = M.parse_ragdoll_db(f.objects[M.RAGDOLL_DB].get_raw_data())
    enemies = [(p, s, e) for g in groups(packs) for p, s, kind, e in stage1(g) if kind == 'enemy']
    assert nprof[:len(oprof)] == oprof and len(nprof) == len(oprof) + len(enemies), 'RagdollDB: stock profiles moved, or not one new profile per enemy'
    prof = dict(nprof); seen = set(); pool_want = []
    for p, s in order:
        mine = owned.get(p.id, set()); ns, src = nsets[names.index(s['name'])], nsets[names.index(s['based_on'])]
        assert nraw[ns['tail_at']:ns['prefab_at']] == nraw[src['tail_at']:src['prefab_at']], 'sound state differs from the source set'
        assert ns['projectiles'][1:] == src['projectiles'][1:] and ns['hit'] == src['hit'], 'projectiles[1..] / hit effects differ from the source set'
        made = {B.SLOTS.index(e['slot']): e for e in s['enemies']}
        for i, (a_, b_) in enumerate(zip(ns['prefabs'], src['prefabs'])):
            if i not in made:
                assert a_ == b_ and a_[1] in oa.objects, (s['name'], i, 'a slot the pack does not fill must hold the stock prefab')
                continue
            e = made[i]; base = B.BASES[e['base']]; key = enemy_key(s, e)
            assert a_[0] == 0 and a_[1] in mine, (key, 'the slot does not hold an object of its pack')
            assert osets[B.STOCK_SETS.index(base['set'])]['prefabs'][i] == (0, base['live'])
            live_go = K.mb_head(f.objects[a_[1]].get_raw_data())[0][1]; rag = prof[live_go]
            roots = [('prefab', live_go, base['objects'][0], e['prefab_name'])]
            if 'share' in e:
                owner = made[B.SLOTS.index(e['share'])]; assert rag == prof[K.mb_head(f.objects[ns['prefabs'][B.SLOTS.index(e['share'])][1]].get_raw_data())[0][1]], (key, 'shared ragdoll')
            else:
                roots.append(('ragdoll', K.mb_head(f.objects[rag].get_raw_data())[0][1], base['objects'][1], e['ragdoll_name']))
            for label, root, count, name in roots:
                ids, nref = F._check_prefab(B_, f, root); inside = set(ids)
                pieces = 0
                if label == 'ragdoll' and e['death']:
                    rd, dets = F.parse_detachables(f.objects[rag].get_raw_data())
                    want = e['death']['cubes']['count'] if 'cubes' in e['death'] else len(e['death']['detach'])
                    assert len(dets) == want, (key, 'Detachables', len(dets), want); pieces = 4 * want
                    for j, x in enumerate(dets):
                        g = f.objects[f.objects[x['body']].read_typetree()['m_GameObject']['m_PathID']].read_typetree()
                        assert g['m_Name'] == (CUBE_NAME + '%02d' % j if 'cubes' in e['death'] else e['death']['detach'][j]['name'])
                assert len(ids) == count + pieces and inside <= mine and not inside & seen, (key, label, len(ids), count); seen |= inside
                assert f.objects[root].read_typetree()['m_Name'] == name
                rt = f.objects[ids[1]].read_typetree(); assert all(abs(rt['m_LocalScale'][k] - e['scale']) < 1e-6 for k in 'xyz')
                print('  %-18s %-8s %-30s %3d objects, %4d references resolve inside the clone, to stock objects or to added meshes / materials; root scale %.2f%s'
                      % (key, label, name, len(ids), nref, e['scale'], '; %d Detachable pieces' % (pieces // 4) if pieces else ''))
        if s['shots']:
            stock = B.SHOTS[s['based_on']]
            for label, (fid, pid), k in (('projectiles[0]', ns['projectiles'][0], 'projectile'), ('cheapProjectile', ns['cheap'], 'cheap')):
                assert fid == 0 and pid in mine and (src['cheap'] if k == 'cheap' else src['projectiles'][0]) == (0, stock[k]['mb'])
                ids, nref = F._check_prefab(B_, f, K.mb_head(f.objects[pid].get_raw_data())[0][1]); assert set(ids) <= mine and not set(ids) & seen; seen |= set(ids)
                pool_want += [(0, pid) + x[2:] for x in opool if x[:2] == (0, stock[k]['mb'])]
            fid, pid = ns['flash']; assert fid == 0 and pid in mine and f.objects[pid].type.name == 'ParticleSystem' and src['flash'] == (0, stock['flash'])
            ids, nref = F._check_prefab(B_, f, f.objects[pid].read_typetree()['m_GameObject']['m_PathID']); assert set(ids) <= mine and not set(ids) & seen; seen |= set(ids)
            print('  %-18s shots: projectile, cheap projectile and muzzle flash are objects of the pack; the rest of the set\'s entry is its source set\'s' % s['name'])
        else:
            assert (ns['projectiles'], ns['cheap'], ns['flash']) == (src['projectiles'], src['cheap'], src['flash']), (s['name'], 'shots differ from the source set')
        print('enemySets: "%s" (pack %s %s) resolves at index %d = copy of "%s" with slots %s re-made' % (s['name'], p.id, p.version, names.index(s['name']), s['based_on'], sorted(made)))
    assert pool[len(opool):] == pool_want, ('projectilePoolSizes: appended entries', pool[len(opool):], pool_want)
    # every other added object of a pack is an asset (mesh / material) and every reference in it resolves
    for pid, ids in owned.items():
        for i in sorted(ids - seen):
            o = f.objects[i]; assert o.type.name in ('Mesh', 'Material'), (pid, i, o.type.name)
            if o.type.name == 'Material':
                def chk(pp, i=i):
                    if not pp['m_PathID']: return
                    name = K.ext_names(f)[pp['m_FileID'] - 1] if pp['m_FileID'] else SA1     # shaders live outside the bundle
                    assert name not in B_.files or pp['m_PathID'] in B_.files[name].objects, ('dangling PPtr', i)
                K.walk_pptrs(o.read_typetree(), chk)
    print('packs: %s' % '; '.join('%s = %d objects' % (k, len(v)) for k, v in sorted(owned.items())))
    return owned


def public_bases():
    """the allow-list as a pack author needs it (no object ids)."""
    out = {}
    for name, b in B.BASES.items():
        out[name] = {k: (dict(bones=v['bones'], submeshes=v['submeshes']) if k == 'mount' else v) for k, v in b.items()
                     if k in ('slot', 'bones', 'submeshes', 'guns', 'shield', 'parts', 'mount', 'ragdoll', 'death')}
    return dict(slots=B.SLOTS, based_on=B.BASED_ON, bases=out,
                shots={k: dict(projectile=v['projectile']['shapes'], cheap=v['cheap']['shapes'], tint=v['tint']) for k, v in B.SHOTS.items()})
