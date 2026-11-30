#!/usr/bin/env python3
"""pw_fx.py - per-set PROJECTILES, MUZZLE FLASH and DEATH for the added enemy sets (Pistol Whip Quest 1.6.0.2).
Local files only. Part of the kit: `pw_modkit.py build` runs fx_steps() right after the enemy sets exist (switch it
off with --no-fx) and `pw_modkit.py verify` calls Allowance / verify_fx below. The commands here are conveniences:

  python pw_fx.py build   [original.obb] [out.obb] [--no-sound] [--no-boltgun] [--work DIR]   (= pw_modkit.py build)
  python pw_fx.py verify  [original.obb] [out.obb] [--work DIR]    (rebuild-and-compare, then pw_modkit.py verify)
  python pw_fx.py preview [original.obb] [--dir DIR]          (PNG sheets of the new meshes and the death layouts)

Run with the UnityPy venv (SCRATCH/modprobe/venv/bin/python).

What the functions add (all new objects go to sharedassets1.assets above everything that exists; the only objects
that existed before and change are EnemyDB - the NEW sets' entries and appended projectilePoolSizes entries - and the
ragdoll clones that pw_marine made for the new sets):

  add_marine_fx(bf)   set "Marines"
    projectiles[0]   clone of EnemyProjectile          mesh "BolterRound": the stock two-submesh bullet re-shaped
                                                       into a fat pointed slug + a short rocket trail (same
                                                       vertices/UVs/materials as stock, so it shades like stock)
    cheapProjectile  clone of EnemyProjectile_Cheap_Normal, mesh "BolterRound_Cheap" (pool size 200 as stock)
    muzzleFlash      clone of EnemyMuzzleFlash_Normal  drawn as a mesh particle (four-pointed star + tongue), the
                                                       way the player's own flashes are drawn
    death            trooper and sergeant ragdolls: the helmet (everything skinned to Head, all its submeshes and
                     so its colours) becomes a stock `Detachable` that breaks off with an impulse. Warlord (bare
                     head, no helmet): the LEFT PAULDRON (everything skinned to LeftShoulder) breaks off instead;
                     the head stays on. Heavier bodies on all three (mass x MARINE_MASS). See MARINE_BREAK.
  add_program_fx(bf)  set "Programs" (skipped with a message if the set does not exist)
    projectiles[0]   clone of EnemyProjectile_Laser_Spiral, thinner bolt mesh, red/orange copy of its material
    cheapProjectile  clone of EnemyProjectile_Cheap_Laser, same (pool size 200 as stock)
    muzzleFlash      clone of EnemyMuzzleFlash_Robots as a mesh particle (eight thin needles), red/orange gradient
    death            the Program ragdoll shatters: its skinned mesh is replaced by CUBES cubes spread over the
                     ragdoll's own submeshes (so they keep the Program's materials: black body, palette glow, red and
                     orange circuit glow, and their dissolve twins), each on its own bone + kinematic Rigidbody +
                     BoxCollider registered as a stock `Detachable` (the mechanism that shatters the shooting-range
                     Targets). One fixed step after the ragdoll spawns the game detaches them with an outward impulse
                     and spin; the stock ragdoll dissolve fades them.
Speeds, lifespans, sounds and the hit effects are not touched. See FX_NOTES.md.
"""
import sys, os, struct, argparse, zipfile, time, copy, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = HERE
if HERE not in sys.path: sys.path.insert(0, HERE)
import pw_modkit as K                                             # noqa: E402  (never edited from here)
M = K.import_marine()                                             # pw_marine, as it is when this runs
import pack_bases as _B                                           # noqa: E402  (the stock shots, by symbol)

U = struct.unpack_from
SA1, RES = K.SA1, K.RES
P = K.P                                                           # the active build description (platforms/)
STOCK_TOP = P.layout('stock_top')['path_id']                      # highest pathID of sharedassets1 in the original

# ---- stock objects (sharedassets1 unless noted). Every one is asserted by name / layout before it is used.
PROJ = {k: P.obj('projectile.' + k) for k in ('Normal', 'Cheap_Normal', 'Laser', 'Cheap_Laser')}    # Projectile MonoBehaviours
PROJ_NAMES = {pid: P.name('projectile.' + k) for k, pid in PROJ.items()}     # root GameObject names: EnemyProjectile, ..._Cheap_Normal, ..._Laser_Spiral, ..._Cheap_Laser
FLASH = {k: P.obj('muzzle_flash.' + k) for k in ('Normal', 'Robots')}       # ParticleSystems (EnemySet.muzzleFlash)
FLASH_NAMES = {pid: P.name('muzzle_flash.' + k) for k, pid in FLASH.items()}  # EnemyMuzzleFlash_Normal, EnemyMuzzleFlash_Robots
MESH_FLASH_PSR = P.obj('flash_renderer_like')                                            # stock mesh-mode flash renderer (player BackFlash)
MESH_FLASH_MAT = P.obj('material.Player_MuzzleFlashSingleFire')                                               # Player_MuzzleFlashSingleFire (URP particles unlit)
MESH_FLASH_MESH = P.obj('mesh.MuzzleFlash_02')                                             # MuzzleFlash_02: layout pos, normal, uv0
LASER_MAT = P.ref('material.EnemyProjectileMat_laser')                                            # "EnemyProjectileMat laser"
# script classes on the cloned prefabs: reference object -> offsets of the same-prefab PPtrs (pinned, asserted)
# Projectile (204 bytes): m_GameObject, renderer, soundSource, originalArtGO, grazeProjectileGO
SCRIPTS = {kind: (P.obj(s['ref']), s['size'], list(s['pptr_offsets'])) for kind, s in P.layout('fx_scripts').items()}
NATIVE = {'GameObject', 'Transform', 'MeshFilter', 'MeshRenderer', 'ParticleSystem', 'ParticleSystemRenderer'}

# ---- look
PROGRAM_BOLT = dict(_Base_Tint=(1.0, 0.22, 0.0), _Tint=(1.0, 0.30, 0.0), _Frame_Tint=(0.60, 0.10, 0.0),
                    _Fresnel_Tint=(1.0, 0.78, 0.35), _EmissionColor=(1.0, 0.25, 0.0))
PROGRAM_FLASH_KEYS = [(1.0, 1.0, 1.0), (1.0, 0.55, 0.10), (1.0, 0.08, 0.0)]      # gradient colours key0..key2
FLASH_BASE = 0.8                                                  # _BaseColor of the untextured flash material
STAR_R, NEEDLE_R = 0.62, (0.66, 0.36)                             # tip radius in particle units (a stock quad is +-0.5)


def pm():
    return K.import_meshpatch(os.path.join(HOME, 'pw_meshpatch.py'))


def go_name(f, go):
    return f.objects[go].read_typetree()['m_Name']


def go_of(f, pid):
    o = f.objects[pid]
    return K.mb_head(K.raw_of(o))[0][1] if o.type.name == 'MonoBehaviour' else o.read_typetree()['m_GameObject']['m_PathID']


# ------------------------------------------------------------------ EnemyDB: the tail of one set
def parse_sets(raw):
    """M.parse_enemy_db plus the offsets of projectiles / cheapProjectile / muzzleFlash / hitEffects."""
    sets = M.parse_enemy_db(raw)
    for s in sets:
        p = s['prefab_at'] + 120; k = U('<I', raw, p)[0]; assert 1 <= k < 16
        s['proj_at'] = p + 4; s['projectiles'] = [U('<iq', raw, p + 4 + 12 * i) for i in range(k)]; p += 4 + 12 * k
        s['cheap_at'], s['cheap'] = p, U('<iq', raw, p); s['flash_at'], s['flash'] = p + 12, U('<iq', raw, p + 12); p += 24
        k = U('<I', raw, p)[0]; s['hit'] = [U('<iq', raw, p + 4 + 12 * i) for i in range(k)]; assert p + 4 + 12 * k == s['end']
    return sets


def new_set(f, name):
    """-> (EnemyDB object, raw, entry) of an ADDED set, or None. Refuses stock sets."""
    assert name not in M.STOCK_SETS, 'pw_fx never edits a stock enemy set'
    edb = f.objects[M.ENEMY_DB]; raw = K.raw_of(edb); sets = parse_sets(raw); names = [s['name'] for s in sets]
    assert names[:len(M.STOCK_SETS)] == M.STOCK_SETS
    if name not in names: return None
    assert names.index(name) >= len(M.STOCK_SETS)
    return edb, raw, sets[names.index(name)]


def repoint(f, name, projectile=None, cheap=None, flash=None):
    edb, raw, s = new_set(f, name); b = bytearray(raw)
    if projectile: struct.pack_into('<iq', b, s['proj_at'], 0, projectile)
    if cheap: struct.pack_into('<iq', b, s['cheap_at'], 0, cheap)
    if flash: struct.pack_into('<iq', b, s['flash_at'], 0, flash)
    assert len(b) == len(raw); edb.set_raw_data(bytes(b)); f.mark_changed()


def grow_pool(f, proj_mb, like_mb):
    """EnemyDatabase.projectilePoolSizes (prefab -> pool size; a prefab that is not listed gets 100): if the stock
    prefab like_mb has an entry, append a copy of it for its clone proj_mb. -> the size, or None (not listed)."""
    edb = f.objects[M.ENEMY_DB]; raw = K.raw_of(edb); pool = M.pool_sizes(raw); src = [e for e in pool if e[:2] == (0, like_mb)]
    if not src: return None
    assert len(src) == 1 and (0, proj_mb) not in [e[:2] for e in pool] and proj_mb > STOCK_TOP
    end = M.POOL_AT + 4 + 20 * len(pool); b = bytearray(raw); b[end:end] = struct.pack('<iqii', 0, proj_mb, src[0][2], src[0][3])
    struct.pack_into('<I', b, M.POOL_AT, len(pool) + 1); edb.set_raw_data(bytes(b)); f.mark_changed()
    assert M.pool_sizes(bytes(b))[-1] == (0, proj_mb, src[0][2], src[0][3]) and len(M.parse_enemy_db(bytes(b))) == len(M.parse_enemy_db(raw))
    return src[0][2]


# ------------------------------------------------------------------ cloning
def script_kinds(f):
    out = {}
    for kind, (ref, size, slots) in SCRIPTS.items():
        raw = K.raw_of(f.objects[ref]); assert len(raw) == size, (kind, len(raw))
        out[K.mb_head(raw)[2]] = (kind, size, slots)
    assert len(out) == len(SCRIPTS); return out


def clone_tree(f, root_go, next_id, edit):
    """clone the prefab under GameObject root_go inside f. edit(old id, type name, typetree, idmap) may change the copy
    of a native object. -> ({old: new}, next free pathID)"""
    kinds = script_kinds(f); ids = K.collect_prefab(f, root_go); idmap = {old: next_id + i for i, old in enumerate(ids)}
    for old in ids:
        src = f.objects[old]; tn = src.type.name; raw = K.raw_of(src)
        if tn == 'MonoBehaviour':
            script = K.mb_head(raw)[2]; assert script in kinds, ('unknown script on prefab object', old, script)
            kind, size, slots = kinds[script]; assert len(raw) == size, (kind, len(raw))
            b = bytearray(raw); found = [p for p in range(0, len(b) - 11, 4) if U('<i', b, p)[0] == 0 and U('<q', b, p + 4)[0] in idmap]
            assert found == slots, ('unexpected reference layout', kind, old, found)
            for p in found: struct.pack_into('<q', b, p + 4, idmap[U('<q', b, p + 4)[0]])
            data = bytes(b)
        else:
            assert tn in NATIVE, (old, tn)
            d = src.read_typetree(); assert K.write_tree(src, d) == raw, ('typetree round trip is not byte exact', old, tn)

            def fix(pp):
                if pp['m_FileID'] == 0 and pp['m_PathID'] in idmap: pp['m_PathID'] = idmap[pp['m_PathID']]
            K.walk_pptrs(d, fix)
            if tn == 'Transform': assert (d['m_Father']['m_PathID'] == 0) == (old == ids[1]), 'prefab root / parent'
            edit(old, tn, d, idmap); data = K.write_tree(src, d)
        K.add_object(f, src, data, idmap[old])
    return idmap, next_id + len(ids)


def like_mesh(f):
    o = f.objects[MESH_FLASH_MESH]; assert o.type.name == 'Mesh'; return o


def add_mesh(f, src_obj, d, pid):
    """new Mesh in sharedassets1 from a typetree dict that has the node layout of src_obj (any file)."""
    return K.add_object(f, like_mesh(f), K.write_tree(src_obj, d), pid)


def clone_material(bf, src_file, src_id, name, pid, colours=None, drop_textures=()):
    """copy a Material (from any file of the bundle) into sharedassets1 with its PPtrs re-based."""
    f = bf.files[SA1]; sf = bf.files[src_file]; so = sf.objects[src_id]; d = so.read_typetree()
    assert so.type.name == 'Material' and K.write_tree(so, d) == K.raw_of(so), 'Material typetree round trip is not byte exact'
    s_ext, f_ext = K.ext_names(sf), K.ext_names(f)

    def fix(pp):
        if pp['m_PathID'] == 0: return
        nm = src_file if pp['m_FileID'] == 0 else s_ext[pp['m_FileID'] - 1]
        pp['m_FileID'] = 0 if nm == SA1 else f_ext.index(nm) + 1
    K.walk_pptrs(d, fix); d['m_Name'] = name
    cols = d['m_SavedProperties']['m_Colors']; hit = set()
    for i, (k, v) in enumerate(cols):
        if colours and k in colours:
            c = colours[k]; cols[i] = (k, {'r': c[0], 'g': c[1], 'b': c[2], 'a': v['a']}); hit.add(k)
    assert hit == set(colours or ()), ('colour properties missing on the material', set(colours or ()) - hit)
    tex = d['m_SavedProperties']['m_TexEnvs']; dropped = set()
    for k, v in tex:
        if k in drop_textures: v['m_Texture'] = {'m_FileID': 0, 'm_PathID': 0}; dropped.add(k)
    assert dropped == set(drop_textures)
    like = next(o for o in f.objects.values() if o.type.name == 'Material')
    K.add_object(f, like, K.write_tree(so, d), pid); return d


# ------------------------------------------------------------------ meshes
def deform_mesh(src_obj, name, fn):
    """copy of a stock static mesh with its vertices moved by fn(P, sub) -> (P', S) where sub = submesh index per
    vertex and S = per-vertex (radial, axial) stretch used to carry normals and tangents along. Topology, UVs,
    colours and the channel layout are the stock ones."""
    p = pm(); d = copy.deepcopy(src_obj.read_typetree()); m = p.decode(d)
    assert d['m_IndexFormat'] == 0 and d['m_StreamData']['size'] == 0 and not d['m_BindPose'] and d['m_MeshCompression'] == 0
    I = m.pop('idx').astype(int); sub = np.full(len(m['pos']), -1); o = 0
    for i, s in enumerate(d['m_SubMeshes']):
        assert s['topology'] == 0 and s['firstByte'] == o * 2 and s['baseVertex'] == 0
        used = np.unique(I[o:o + s['indexCount']]); assert (sub[used] == -1).all(), 'submeshes share vertices'
        sub[used] = i; o += s['indexCount']
    assert (sub >= 0).all()
    P, S = fn(m['pos'].astype('f8'), sub); sr, sz = S[:, 0:1], S[:, 1:2]
    N = m['normal'].astype('f8') / np.concatenate([sr, sr, sz], 1); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    m['pos'] = P.astype('f4'); m['normal'] = N.astype('f4')
    if 'tangent' in m:
        T = m['tangent'].astype('f8'); t = T[:, :3] * np.concatenate([sr, sr, sz], 1)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; T[:, :3] = t; m['tangent'] = T.astype('f4')
    p.encode(d, m); o = 0
    for i, s in enumerate(d['m_SubMeshes']):
        s['localAABB'] = p.aabb(P[sub == i]); o += s['indexCount']
    d['m_LocalAABB'] = p.aabb(P); d['m_Name'] = name
    return d, dict(P=P, I=I.reshape(-1, 3), sub=sub, verts=len(P), tris=len(I) // 3)


def bolter_round(P, sub):
    """stock bullet (nose cone z .051...089 r .025 = submesh 0, streak back to z -3.55 r .074 = submesh 1) ->
    slug: the nose cone grown to r .085 and 0.26 long; trail: the streak shortened to 1.3 and narrowed to r .06."""
    Q = P.copy(); S = np.ones((len(P), 2)); a, b = sub == 0, sub == 1
    z0, z1 = P[a][:, 2].min(), P[a][:, 2].max(); assert 0.04 < z0 < z1 < 0.1 and np.abs(P[a][:, :2]).max() < 0.03
    kr, kz = 0.085 / np.abs(P[a][:, :2]).max(), 0.26 / (z1 - z0)
    Q[a, :2] *= kr; Q[a, 2] = 0.09 - (z1 - P[a][:, 2]) * kz; S[a] = (kr, kz)
    zf, zb = P[b][:, 2].max(), P[b][:, 2].min(); assert zb < -3 and abs(zf - z0) < 0.01
    kz2 = 1.3 / (zf - zb); Q[b, :2] *= 0.8; Q[b, 2] = -0.12 + (P[b][:, 2] - zf) * kz2; S[b] = (0.8, kz2)
    return Q, S


def bolter_round_cheap(P, sub):
    z1, zb = P[:, 2].max(), P[:, 2].min(); assert zb < -2 and z1 < 0.1
    kz = 1.5 / (z1 - zb); Q = P.copy(); Q[:, :2] *= 1.15; Q[:, 2] = 0.09 - (z1 - P[:, 2]) * kz
    return Q, np.tile([1.15, kz], (len(P), 1))


def thin_bolt(k):
    def fn(P, sub):
        Q = P.copy(); Q[:, :2] *= k; return Q, np.tile([k, 1.0], (len(P), 1))
    return fn


def star_triangles(radii, valley, front=0.14, back=0.05, tongue=None):
    """a star in the xy plane (z = the muzzle direction): len(radii) points with tip radius radii[i], valleys at
    `valley`, raised to an apex in front and behind so it has body from the side. Optional tongue = (radius, length).
    -> (n,3,3) triangles wound so that cross(b-a, c-a) points outward (the stock convention)."""
    n = len(radii); tris = []
    tip = [np.array([np.cos(2 * np.pi * i / n + np.pi / 2), np.sin(2 * np.pi * i / n + np.pi / 2), 0]) * radii[i] for i in range(n)]
    val = [np.array([np.cos(2 * np.pi * (i + .5) / n + np.pi / 2), np.sin(2 * np.pi * (i + .5) / n + np.pi / 2), 0]) * valley for i in range(n)]
    for z in (front, -back):
        apex = np.array([0, 0, z])
        for i in range(n):
            for t in ((apex, val[i - 1], tip[i]), (apex, tip[i], val[i])): tris.append(t if z > 0 else t[::-1])
    if tongue:
        r, ln = tongue; ring = [np.array([np.cos(a) * r, np.sin(a) * r, front * .5]) for a in np.arange(6) * np.pi / 3]
        for i in range(6): tris.append((np.array([0, 0, ln]), ring[i], ring[(i + 1) % 6]))
    tris = np.array(tris, float); c = tris.mean(1); nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    flip = (nrm * (c - np.array([0, 0, 0.02]))).sum(1) < 0; tris[flip] = tris[flip][:, ::-1]
    return tris


def flash_mesh(f, name, tris):
    """static mesh with the layout of the stock MuzzleFlash_02 (pos, normal, uv0), flat shaded, one submesh."""
    p = pm(); src = like_mesh(f); d = copy.deepcopy(src.read_typetree()); old = p.decode(d)
    assert set(old) == {'pos', 'normal', 'uv0', 'idx'} and len(d['m_SubMeshes']) == 1 and d['m_IndexFormat'] == 0 and d['m_Name'] == 'MuzzleFlash_02'
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]); nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    P = tris.reshape(-1, 3); N = np.repeat(nrm, 3, 0); UV = np.full((len(P), 2), 0.5); I = np.arange(len(P))
    p.encode(d, dict(pos=P.astype('f4'), normal=N.astype('f4'), uv0=UV.astype('f4')))
    d['m_IndexBuffer'] = I.astype('<u2').tobytes()
    d['m_SubMeshes'][0].update(firstByte=0, indexCount=len(I), topology=0, baseVertex=0, firstVertex=0, vertexCount=len(P), localAABB=p.aabb(P))
    d['m_LocalAABB'] = p.aabb(P); d['m_Name'] = name
    return d, dict(P=P, I=I.reshape(-1, 3), verts=len(P), tris=len(tris))


# ------------------------------------------------------------------ projectile and flash prefabs
def add_projectile(f, src_mb, name, mesh_id, material=None, next_id=None):
    """clone a stock Projectile prefab; the MeshFilter of its art object (Projectile.originalArtGO) gets mesh_id and,
    if given, material replaces material 0 of that renderer. -> (new Projectile pathID, next free id)"""
    raw = K.raw_of(f.objects[src_mb]); root = K.mb_head(raw)[0][1]; assert go_name(f, root) == PROJ_NAMES[src_mb]
    rend, art = U('<q', raw, 64)[0], U('<q', raw, 184)[0]; assert go_of(f, rend) == art and f.objects[rend].type.name == 'MeshRenderer'
    hit = set()

    def edit(old, tn, d, idmap):
        if old == root: d['m_Name'] = name; hit.add('name')
        if tn == 'MeshFilter' and d['m_GameObject']['m_PathID'] == idmap[art]:
            d['m_Mesh'] = {'m_FileID': 0, 'm_PathID': mesh_id}; hit.add('mesh')
        if old == rend and material:
            d['m_Materials'][0] = {'m_FileID': 0, 'm_PathID': material}; hit.add('material')
    idmap, nxt = clone_tree(f, root, next_id, edit)
    assert hit == {'name', 'mesh'} | ({'material'} if material else set()), hit
    return idmap[src_mb], nxt


def add_flash(f, src_ps, name, mesh_id, mat_id, next_id, keys=None):
    """clone a stock enemy muzzle flash (one ParticleSystem; the game Emit(1)s it at the muzzle) and draw it as a mesh
    particle aligned to the muzzle, with the renderer settings of a stock mesh flash."""
    root = go_of(f, src_ps); assert go_name(f, root) == FLASH_NAMES[src_ps]
    ref = f.objects[MESH_FLASH_PSR].read_typetree(); assert ref['m_RenderMode'] == 4 and ref['m_RenderAlignment'] == 2
    hit = set()

    def edit(old, tn, d, idmap):
        if old == root: d['m_Name'] = name; hit.add('name')
        if tn == 'ParticleSystemRenderer':
            keep = dict(m_GameObject=d['m_GameObject'], m_SortingOrder=d['m_SortingOrder'], m_MaxParticleSize=d['m_MaxParticleSize'])
            n = len(d['m_Materials']); d.clear(); d.update(copy.deepcopy(ref)); d.update(keep)
            d['m_Materials'] = [{'m_FileID': 0, 'm_PathID': mat_id}] + [{'m_FileID': 0, 'm_PathID': 0}] * (n - 1)
            d['m_Mesh'] = {'m_FileID': 0, 'm_PathID': mesh_id}; hit.add('renderer')
        if tn == 'ParticleSystem':
            im = d['InitialModule']; r = im['startRotation']; r['minMaxState'] = 0; r['scalar'] = 0.0; r['minScalar'] = 0.0
            assert not im['rotation3D'] and not im['size3D']
            d['RotationModule']['enabled'] = False; d['UVModule']['enabled'] = False
            if keys:
                g = d['ColorModule']['gradient']['maxGradient']; assert d['ColorModule']['enabled']
                for i, c in enumerate(keys): g['key%d' % i].update(r=c[0], g=c[1], b=c[2])
            hit.add('system')
    idmap, nxt = clone_tree(f, root, next_id, edit); assert hit == {'name', 'renderer', 'system'}, hit
    return idmap[src_ps], nxt


def flash_material(bf, name, pid):
    d = clone_material(bf, SA1, MESH_FLASH_MAT, name, pid, colours={'_BaseColor': (FLASH_BASE,) * 3, '_Color': (FLASH_BASE,) * 3},
                       drop_textures=('_BaseMap',))
    assert sorted(d['m_ValidKeywords']) == ['_COLORADDSUBDIFF_ON', '_SURFACE_TYPE_TRANSPARENT']


FX_BUILDERS = {}                                                  # set name -> death function, filled below


def _add_shots(bf, set_name, spec):
    """the projectile / cheap projectile / muzzle flash part, shared by both sets."""
    f, res = bf.files[SA1], bf.files[RES]
    got = new_set(f, set_name); assert got, set_name
    _, _, s = got
    assert s['projectiles'][0] == (0, spec['proj']) and s['cheap'] == (0, spec['cheap']) and s['flash'] == (0, spec['flash']), \
        ('set "%s" does not hold the stock prefabs this was written for (already patched?)' % set_name)
    nid = max(f.objects) + 1; first = nid; out = {}
    material = None
    if spec.get('bolt_colours'):
        material = nid; nid += 1; clone_material(bf, LASER_MAT[0], LASER_MAT[1], spec['bolt_material'], material, colours=spec['bolt_colours'])
    for key, src_mb, (mfile, mid), fn, mname, pname in spec['shots']:
        so = bf.files[mfile].objects[mid]; d, info = deform_mesh(so, mname, fn); add_mesh(f, so, d, nid); mesh = nid; nid += 1
        out[key], nid = add_projectile(f, src_mb, pname, mesh, material, nid); out[key + '_mesh'] = mesh
    d, info = flash_mesh(f, spec['flash_mesh'], spec['flash_tris']); add_mesh(f, like_mesh(f), d, nid); fmesh = nid; nid += 1
    fmat = nid; nid += 1; flash_material(bf, spec['flash_material'], fmat)
    out['flash'], nid = add_flash(f, spec['flash'], spec['flash_name'], fmesh, fmat, nid, spec.get('flash_keys'))
    repoint(f, set_name, projectile=out['projectile'], cheap=out['cheap'], flash=out['flash'])
    pools = {key: grow_pool(f, out[key], src_mb) for key, src_mb in (('projectile', spec['proj']), ('cheap', spec['cheap']))}
    print('fx "%s": projectile %d (pool %s), cheap projectile %d (pool %s), muzzle flash %d (mesh %d, %d tris), %d new objects (pathID %d..%d)'
          % (set_name, out['projectile'], pools['projectile'] or 'default 100, as its source', out['cheap'], pools['cheap'] or 'default 100, as its source',
             out['flash'], fmesh, info['tris'], nid - first, first, nid - 1))
    return out


def marine_spec():
    return dict(proj=PROJ['Normal'], cheap=PROJ['Cheap_Normal'], flash=FLASH['Normal'],
                shots=[('projectile', PROJ['Normal'], _B.SHOTS['Normal']['projectile']['mesh'], bolter_round, 'BolterRound', 'EnemyProjectile_Bolter'),
                       ('cheap', PROJ['Cheap_Normal'], _B.SHOTS['Normal']['cheap']['mesh'], bolter_round_cheap, 'BolterRound_Cheap', 'EnemyProjectile_Cheap_Bolter')],
                flash_mesh='MuzzleFlash_BolterStar', flash_material='MuzzleFlash_Bolter', flash_name='EnemyMuzzleFlash_Marines',
                flash_tris=star_triangles([STAR_R] * 4, 0.085, tongue=(0.07, 0.5)))


def program_spec():
    return dict(proj=PROJ['Laser'], cheap=PROJ['Cheap_Laser'], flash=FLASH['Robots'],
                bolt_colours=PROGRAM_BOLT, bolt_material='EnemyProjectileMat program',
                shots=[('projectile', PROJ['Laser'], _B.SHOTS['Robots']['projectile']['mesh'], thin_bolt(0.6), 'ProgramBolt', 'EnemyProjectile_Program'),
                       ('cheap', PROJ['Cheap_Laser'], _B.SHOTS['Robots']['cheap']['mesh'], thin_bolt(0.8), 'ProgramBolt_Cheap', 'EnemyProjectile_Cheap_Program')],
                flash_mesh='MuzzleFlash_ProgramBurst', flash_material='MuzzleFlash_Program', flash_name='EnemyMuzzleFlash_Programs',
                flash_tris=star_triangles([NEEDLE_R[i % 2] for i in range(8)], 0.045, front=0.10, back=0.04),
                flash_keys=PROGRAM_FLASH_KEYS)


SPECS = {'Marines': marine_spec, 'Programs': program_spec}


def add_set_fx(bf, name, death=True):
    f = bf.files[SA1]
    if new_set(f, name) is None:
        print('fx "%s": the enemy set does not exist in this build (pw_marine did not add it) - nothing done' % name); return None
    out = _add_shots(bf, name, SPECS[name]())
    if death and name in FX_BUILDERS: out['death'] = FX_BUILDERS[name](bf)
    return out


def add_marine_fx(bf, death=True): return add_set_fx(bf, 'Marines', death)
def add_program_fx(bf, death=True): return add_set_fx(bf, 'Programs', death)


# ------------------------------------------------------------------ death: stock `Detachable` pieces on a skinned ragdoll
# Ragdoll (MonoBehaviour, hand parsed): Transform[] bones | Rigidbody[] bodies | Detachable[] detachables | int 0
# Detachable = PPtr<Rigidbody> body | Collider[] colliders | Collider[] ignoreCollision | Vector3 impulse (body space)
#              | float spin | float variance | PPtr<Rigidbody> parentBody | float inheritVelocity
# Ragdoll.Awake -> Detachable.Init (remembers parent + local pose, Physics.IgnoreCollision for every pair);
# Ragdoll.OnInstantiate -> one WaitForFixedUpdate -> Detachable.Detach (unparent, isKinematic = false, velocity =
# parentBody velocity (clamped) * inheritVelocity + rotation * impulse * random, angular velocity = random * spin);
# Ragdoll.OnUninstantiate -> Detachable.Attach (kinematic again, back under its parent at the remembered pose).
CUBES = 28                                                        # cubes of the Program shatter
CUBE_EDGE = (0.09, 0.16)                                          # metres, min / max
CUBE_IMPULSE, CUBE_SPIN, CUBE_VARIANCE, CUBE_MASS, CUBE_DRAG = 3.4, 8.0, 0.5, 0.5, 0.2
# the piece that breaks off a Marine: everything skinned to ONE bone that carries nothing else (pw_marine.marine_parts).
# impulse in bind space (+y up, the enemy faces +z, its left is -x), m/s.
HELMET = dict(bone='Head', name='Helmet_Detach', impulse=(0.0, 3.2, -1.6), spin=6.0, variance=0.5, mass=2.0)          # up and back
PAULDRON = dict(bone='LeftShoulder', name='Pauldron_Detach', impulse=(-2.2, 2.6, -0.8), spin=4.0, variance=0.5, mass=3.0)  # up, out to its left
# per pw_marine model key. The warlord has a bare head (Head = cranium, eyes, laurel): nothing may come off there, so
# its left clavicle pauldron (the only geometry on LeftShoulder) breaks off instead. Models not listed keep the kit's
# ragdoll (servo-skull; the storm-shield Marine, whose stock ragdoll prefab is not a plain 11-bone one).
SHOULDER = dict(bone='LeftShoulder', name='Pauldron_Detach', impulse=(-2.0, 2.4, -0.6), spin=5.0, variance=0.5, mass=1.5)   # a trooper's left pauldron
JAW = dict(bone='Jaw', name='Jaw_Detach', impulse=(0.0, -0.9, 1.4), spin=6.0, variance=0.5, mass=0.3)                 # the skull breaks in two
# per pw_marine model key: the pieces that break off its ragdoll, each = everything the kit skins to that bone.
# trooper / sergeant / assault Marine: helmet AND left pauldron (pw_marine skins the pauldrons to the clavicles);
# warlord: bare head, so only its layered left pauldron; servo-skull and Programs "bit": the lower jaw / lower prongs
# drop away from the tumbling skull. Not listed: the storm-shield Marine (its stock ragdoll prefab holds a second,
# unrelated skinned enemy) and the turrets (static ragdolls of three or four rigid parts, which already fall apart).
BREAK = {'marine': [HELMET, SHOULDER], 'sergeant': [HELMET, SHOULDER], 'assault': [HELMET, SHOULDER], 'warlord': [PAULDRON],
         'skull': [JAW], 'bit': [JAW]}
CUBE_EDGE_OF = {'ptough': (0.10, 0.19), 'pheavy': (0.12, 0.23)}     # larger cubes for the larger tiers
CUBE_MODELS = ('program', 'ptough', 'pheavy')                     # Programs humanoids whose ragdoll shatters into cubes
MARINE_MASS = 1.8                                                 # ragdoll body masses of the Marine humanoids, x stock
MASS_MODELS = ('marine', 'sergeant', 'assault', 'warlord')
FX_PIECE_NAMES = ('DerezCube_', HELMET['name'], PAULDRON['name'], JAW['name'])
RAGDOLL_LAYER = 12


def rtree(o):
    """typetree of an object, also for objects added to the file in this session (their bytes live in o.data)."""
    if o.data is None: return o.read_typetree()
    from UnityPy.streams import EndianBinaryReader
    from UnityPy.helpers import TypeTreeHelper
    return TypeTreeHelper.read_typetree(o._get_typetree_node(), EndianBinaryReader(o.data, endian=o.reader.endian), as_dict=True,
                                        byte_size=len(o.data), assetsfile=o.assets_file)


def wtree(o, d):
    data = K.write_tree(o, d)
    if o.data is not None: o.data = data
    else: o.set_raw_data(data)
    o.assets_file.mark_changed()


def collect(f, root_go):
    """K.collect_prefab for prefabs that may have been added in this session. -> ids in order, {id: typetree or None}"""
    out = []; trees = {}

    def rec(gop):
        g = f.objects[gop]; assert g.type.name == 'GameObject'; d = rtree(g); trees[gop] = d; out.append(gop)
        comps = [c['component']['m_PathID'] for c in d['m_Component']]; out.extend(comps)
        for c in comps:
            if f.objects[c].type.name != 'MonoBehaviour': trees[c] = rtree(f.objects[c])
        assert f.objects[comps[0]].type.name == 'Transform'
        for ch in trees[comps[0]]['m_Children']: rec(trees[ch['m_PathID']]['m_GameObject']['m_PathID'] if ch['m_PathID'] in trees else rtree(f.objects[ch['m_PathID']])['m_GameObject']['m_PathID'])
    rec(root_go); assert len(out) == len(set(out)); return out, trees


def parse_ragdoll(raw):
    """-> dict(bones, bodies, det_at, ndet) of a Ragdoll MonoBehaviour without detachables (asserted)."""
    assert K.mb_head(raw)[4] == 32
    nb = U('<I', raw, 32)[0]; bones = [U('<iq', raw, 36 + 12 * i)[1] for i in range(nb)]; p = 36 + 12 * nb
    nbod = U('<I', raw, p)[0]; bodies = [U('<iq', raw, p + 4 + 12 * i)[1] for i in range(nbod)]; p += 4 + 12 * nbod
    return dict(bones=bones, bodies=bodies, det_at=p, ndet=U('<I', raw, p)[0], plain=len(raw) == p + 8 and raw[p:] == bytes(8))


def ragdoll_ctx(f, rag_mb):
    assert rag_mb > STOCK_TOP, 'pw_fx only edits ragdoll prefabs that were added for a new set'
    p = pm(); raw = K.raw_of(f.objects[rag_mb]); rd = parse_ragdoll(raw); root = K.mb_head(raw)[0][1]
    ids, trees = collect(f, root); tn = {i: f.objects[i].type.name for i in ids}
    smrs = [i for i in ids if tn[i] == 'SkinnedMeshRenderer']
    c = dict(mb=rag_mb, raw=raw, rd=rd, root=root, ids=ids, trees=trees, tn=tn, smrs=smrs, name=trees[root]['m_Name'])
    if len(smrs) != 1 or not rd['plain']: return c
    smr = trees[smrs[0]]; c['smr_id'] = smrs[0]; c['smr'] = smr; c['bone_tr'] = [b['m_PathID'] for b in smr['m_Bones']]
    c['bone_names'] = [trees[trees[t]['m_GameObject']['m_PathID']]['m_Name'] for t in c['bone_tr']]
    mo = f.objects[smr['m_Mesh']['m_PathID']]; assert smr['m_Mesh']['m_FileID'] == 0 and mo.type.name == 'Mesh'
    md = rtree(mo); c['mesh_obj'] = mo; c['md'] = md; c['m'] = p.decode(md); c['bps'] = p.bindposes(md)
    assert len(c['bps']) == len(c['bone_tr']) and len(md['m_BoneNameHashes']) in (0, len(c['bps'])) and len(md['m_SubMeshes']) >= 2 and md['m_IndexFormat'] == 0
    assert set(c['m']) - {'bw'} == {'pos', 'normal', 'tangent', 'uv0', 'bi', 'idx'} and ('bw' not in c['m'] or (c['m']['bw'][:, 0] == 1).all()), 'expected rigid skinning'
    assert (c['m']['bi'][:, 1:] == 0).all()
    for b in c['bps']: assert np.allclose(b[:3, :3] @ b[:3, :3].T, np.eye(3), atol=1e-4), 'bind pose with scale'
    c['colliders'] = [i for i in ids if tn[i] in ('CapsuleCollider', 'SphereCollider', 'BoxCollider')]
    c['rb_of_go'] = {trees[i]['m_GameObject']['m_PathID']: i for i in ids if tn[i] == 'Rigidbody'}
    assert sorted(c['rb_of_go'].values()) == sorted(rd['bodies']) and len(c['colliders']) >= 1
    return c


def _stock(f, type_name, pred=lambda d: True):
    for pid in sorted(f.objects):
        if pid > STOCK_TOP: break
        o = f.objects[pid]
        if o.type.name == type_name:
            d = o.read_typetree()
            if pred(d): assert K.write_tree(o, d) == K.raw_of(o); return o, d
    raise AssertionError(type_name)


def attach_pieces(f, c, pieces, arrays, sub_tris, mesh_name):
    """give the ragdoll in ctx c a new skinned mesh (arrays, triangles per submesh; bone indices >= len(stock bones)
    address the pieces in order) and one stock Detachable per piece. piece = dict(name, parent = bone index,
    local = position in the parent bone's space, box = (centre, size) in piece space, impulse (bind space), spin,
    variance, mass, drag)."""
    p = pm(); trees = c['trees']; nb = len(c['bone_tr']); nid = max(f.objects) + 1; first = nid
    go_o, go_d = _stock(f, 'GameObject'); tr_o, tr_d = _stock(f, 'Transform')
    rb_o, rb_d = _stock(f, 'Rigidbody', lambda d: d['m_UseGravity'] and d['m_Constraints'] == 0)
    bc_o, bc_d = _stock(f, 'BoxCollider', lambda d: not d['m_IsTrigger'] and d['m_Material']['m_PathID'] == 0)
    made = []; new_bps = []; kids = {}
    for pc in pieces:
        ptr = c['bone_tr'][pc['parent']]; bp = c['bps'][pc['parent']]
        go, tr, rb, bc = nid, nid + 1, nid + 2, nid + 3; nid += 4
        g = copy.deepcopy(go_d); g.update(m_Component=[{'component': {'m_FileID': 0, 'm_PathID': x}} for x in (tr, rb, bc)],
                                          m_Layer=RAGDOLL_LAYER, m_Name=pc['name'], m_Tag=0, m_IsActive=True)
        t = copy.deepcopy(tr_d); t.update(m_GameObject={'m_FileID': 0, 'm_PathID': go}, m_LocalRotation=dict(x=0.0, y=0.0, z=0.0, w=1.0),
                                          m_LocalPosition=p.v3(pc['local']), m_LocalScale=dict(x=1.0, y=1.0, z=1.0), m_Children=[],
                                          m_Father={'m_FileID': 0, 'm_PathID': ptr})
        r = copy.deepcopy(rb_d); r.update(m_GameObject={'m_FileID': 0, 'm_PathID': go}, m_Mass=float(pc['mass']), m_Drag=float(pc['drag']),
                                          m_AngularDrag=0.05, m_UseGravity=True, m_IsKinematic=True, m_ImplicitCom=True, m_ImplicitTensor=True,
                                          m_Interpolate=0, m_Constraints=0, m_CollisionDetection=0)
        b = copy.deepcopy(bc_d); b.update(m_GameObject={'m_FileID': 0, 'm_PathID': go}, m_IsTrigger=False, m_Enabled=True,
                                          m_Center=p.v3(pc['box'][0]), m_Size=p.v3(pc['box'][1]))
        for o, d, i in ((go_o, g, go), (tr_o, t, tr), (rb_o, r, rb), (bc_o, b, bc)): K.add_object(f, o, K.write_tree(o, d), i)
        kids.setdefault(ptr, []).append(tr)
        Tm = np.eye(4); Tm[:3, 3] = -np.array(pc['local'], float); new_bps.append(p.matmul(Tm, bp))
        # parentBody: the Rigidbody the piece rides on (first one at or above its parent bone)
        x = ptr
        while trees[x]['m_GameObject']['m_PathID'] not in c['rb_of_go']: x = trees[x]['m_Father']['m_PathID']; assert x
        d_local = p.matvec(bp[:3, :3], np.array(pc['impulse'], float))
        made.append(dict(go=go, tr=tr, rb=rb, bc=bc, parent_rb=c['rb_of_go'][trees[x]['m_GameObject']['m_PathID']], impulse=d_local, pc=pc))
    for ptr, ch in kids.items():
        d = trees[ptr]; d['m_Children'] = d['m_Children'] + [{'m_FileID': 0, 'm_PathID': x} for x in ch]; wtree(f.objects[ptr], d)
    # ---- mesh
    md = copy.deepcopy(c['md']); P = np.asarray(arrays['pos'], 'f8'); bi = np.asarray(arrays['bi']); allbp = c['bps'] + new_bps
    assert bi.max() < len(allbp) and (bi[:, 1:] == 0).all() and len(P) < 65536
    p.encode(md, {k: np.asarray(v) for k, v in arrays.items()})
    I = np.concatenate([np.asarray(t, int).reshape(-1) for t in sub_tris]); md['m_IndexBuffer'] = I.astype('<u2').tobytes(); o = 0
    for sm, t in zip(md['m_SubMeshes'], sub_tris):
        t = np.asarray(t, int).reshape(-1); used = np.unique(t) if len(t) else np.array([0])
        sm.update(firstByte=o * 2, indexCount=int(t.size), topology=0, baseVertex=0, firstVertex=int(used.min()),
                  vertexCount=int(used.max() - used.min() + 1) if len(t) else 0, localAABB=p.aabb(P[used])); o += t.size
    md['m_LocalAABB'] = p.aabb(P); md['m_Name'] = mesh_name
    md['m_BindPose'] = [{'e%d%d' % (r, q): float(bpm[r, q]) for r in range(4) for q in range(4)} for bpm in allbp]
    boxes = []
    for i, bpm in enumerate(allbp):
        sel = bi[:, 0] == i
        if sel.any():
            Q = p.matmul(P[sel], bpm[:3, :3].T) + bpm[:3, 3]; boxes.append({'m_Min': p.v3(Q.min(0)), 'm_Max': p.v3(Q.max(0))})
        else: boxes.append({'m_Min': p.v3([np.inf] * 3), 'm_Max': p.v3([-np.inf] * 3)})
    md['m_BonesAABB'] = boxes
    if md['m_BoneNameHashes']:                                    # CRC32 of the bone's path below the animated root (the stock skull mesh carries them)
        for x in made:
            t = c['bone_tr'][x['pc']['parent']]; path = ''; want = md['m_BoneNameHashes'][x['pc']['parent']]
            for _ in range(8):
                nm = trees[trees[t]['m_GameObject']['m_PathID']]['m_Name']; path = nm + ('/' + path if path else '')
                if zlib.crc32(path.encode()) & 0xffffffff == want: break
                t = trees[t]['m_Father']['m_PathID']; assert t, 'bone path for m_BoneNameHashes not found'
            assert zlib.crc32(path.encode()) & 0xffffffff == want
            md['m_BoneNameHashes'] = md['m_BoneNameHashes'] + [zlib.crc32((path + '/' + x['pc']['name']).encode()) & 0xffffffff]
    mesh_id = nid; nid += 1; add_mesh(f, c['mesh_obj'], md, mesh_id)
    smr = c['smr']; smr['m_Mesh'] = {'m_FileID': 0, 'm_PathID': mesh_id}
    smr['m_Bones'] = smr['m_Bones'] + [{'m_FileID': 0, 'm_PathID': x['tr']} for x in made]; wtree(f.objects[c['smr_id']], smr)
    # ---- Ragdoll.detachables
    raw = c['raw']; at = c['rd']['det_at']; ent = b''
    for x in made:
        pc = x['pc']; ent += struct.pack('<iq', 0, x['rb']) + struct.pack('<Iiq', 1, 0, x['bc'])
        ent += struct.pack('<I', len(c['colliders'])) + b''.join(struct.pack('<iq', 0, k) for k in c['colliders'])
        ent += struct.pack('<3f2f', *[float(v) for v in x['impulse']], pc['spin'], pc['variance']) + struct.pack('<iq', 0, x['parent_rb']) + struct.pack('<f', 1.0)
    nraw = raw[:at] + struct.pack('<I', len(made)) + ent + bytes(4); assert raw[at:] == bytes(8)
    o = f.objects[c['mb']]
    if o.data is not None: o.data = nraw
    else: o.set_raw_data(nraw)
    f.mark_changed()
    return dict(mesh=mesh_id, pieces=made, first=first, last=nid - 1, verts=len(P), tris=len(I) // 3)


CUBE_TRIS = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]


def cube_layout(c, n=CUBES, seed=7, edge_range=CUBE_EDGE):
    """n cubes over the silhouette of the ragdoll's own mesh: k-means over its bind-pose vertices (farthest-point
    start, fixed seed). Each cube takes the bone and the submesh most of its vertices use, sits axis aligned in that
    bone's space and gets an outward + upward impulse. -> (pieces, arrays, sub_tris)"""
    p = pm(); m = c['m']; P = m['pos'].astype('f8'); bone = m['bi'][:, 0].astype(int); md = c['md']
    I = m['idx'].astype(int); nsub = len(md['m_SubMeshes']); sub = np.zeros(len(P), int); o = 0
    for i, sm in enumerate(md['m_SubMeshes']): sub[np.unique(I[o:o + sm['indexCount']])] = i; o += sm['indexCount']
    rng = np.random.RandomState(seed); cen = [P[rng.randint(len(P))]]
    for _ in range(n - 1):
        dmin = np.min([((P - x) ** 2).sum(1) for x in cen], 0); cen.append(P[int(np.argmax(dmin))])
    cen = np.array(cen)
    for _ in range(25):
        lab = np.argmin(((P[:, None, :] - cen[None]) ** 2).sum(2), 1)
        cen = np.array([P[lab == k].mean(0) if (lab == k).any() else cen[k] for k in range(n)])
    body = (P.min(0) + P.max(0)) / 2; order = np.argsort(cen[:, 1]); pieces = []
    for j, k in enumerate(order):
        sel = lab == k; assert sel.any()
        b = int(np.bincount(bone[sel]).argmax()); share = np.bincount(sub[sel], minlength=nsub) / sel.sum()
        # submesh 0 is the body material, 1 the stock palette glow, any further ones the fixed-colour accents: a
        # cube takes the accent / glow its part of the body shows and the others are body, so the shatter reads in the
        # model's own colours (about half black, half circuit glow). With only the two stock submeshes every second
        # remaining cube glows as well, as before.
        glow = int(np.argmax(share[1:])) + 1 if share[1:].max() >= 0.2 else (j % 2 if nsub == 2 else 0)
        ext = P[sel].max(0) - P[sel].min(0); edge = float(np.clip(np.cbrt(max(np.prod(np.maximum(ext, 0.03)), 1e-9)) * 0.9, *edge_range))
        bp = c['bps'][b]; local = p.matvec(bp[:3, :3], cen[k]) + bp[:3, 3]
        d = (cen[k] - body) * np.array([1.0, 0.35, 1.0]) + np.array([0, 0.25, 0]); d /= max(p._norm3(d), 1e-6)
        d = d * 0.8 + np.array([0, 0.6, 0]); d *= CUBE_IMPULSE / p._norm3(d)
        uvs = m['uv0'][sel & (sub == glow)]; uv = uvs.mean(0) if len(uvs) else m['uv0'][sel].mean(0)
        pieces.append(dict(name='DerezCube_%02d' % j, parent=b, local=local, box=((0, 0, 0), (edge,) * 3), impulse=d, spin=CUBE_SPIN,
                           variance=CUBE_VARIANCE, mass=CUBE_MASS, drag=CUBE_DRAG, edge=edge, centre=cen[k], sub=glow, uv=uv, share=share))
    for s_ in range(nsub):                                         # no submesh may end up empty
        if not any(pc['sub'] == s_ for pc in pieces):
            free = [pc for pc in pieces if sum(q['sub'] == pc['sub'] for q in pieces) > 1]
            pc = max(free, key=lambda q: q['share'][s_]); pc['sub'] = s_
            uvs = m['uv0'][sub == s_]; pc['uv'] = uvs.mean(0)
    nb = len(c['bone_tr']); Pn, Nn, UVn, Bn = [], [], [], []; tris = {i: [] for i in range(nsub)}
    for want in range(nsub):                                       # vertices in submesh order, as the stock meshes have it
        for j, pc in enumerate(pieces):
            if pc['sub'] != want: continue
            bp = c['bps'][pc['parent']]; R = bp[:3, :3].T          # bone space -> bind space
            corners = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * pc['edge']
            W = p.matmul(pc['local'] + corners - bp[:3, 3], R.T)
            for a, b_, c_ in CUBE_TRIS:
                t = W[[a, b_, c_]]; nrm = np.cross(t[1] - t[0], t[2] - t[0]); nrm /= p._norm3(nrm)
                if p._dot3(nrm, t.mean(0) - pc['centre']) < 0: t = t[::-1]; nrm = -nrm
                base = len(Pn); Pn.extend(t); Nn.extend([nrm] * 3); UVn.extend([pc['uv']] * 3); Bn.extend([nb + j] * 3)
                tris[want].append((base, base + 1, base + 2))
    Pn, Nn, UVn = np.array(Pn), np.array(Nn), np.array(UVn); allI = np.array(sum((tris[i] for i in range(nsub)), []))
    bw = np.zeros((len(Pn), 4), 'f4'); bw[:, 0] = 1; bi = np.zeros((len(Pn), 4), '<u4'); bi[:, 0] = Bn
    arrays = dict(pos=Pn.astype('f4'), normal=Nn.astype('f4'), tangent=p.tangents(Pn, Nn, UVn, allI).astype('f4'), uv0=UVn.astype('f4'), bw=bw, bi=bi)
    return pieces, arrays, [np.array(tris[i], int).reshape(-1, 3) for i in range(nsub)]


def bone_pieces(c, specs):
    """for each spec: everything skinned to the bone spec['bone'] moves to a new bone that sits exactly on it; the
    index buffer and the submeshes stay as they are, so every triangle keeps its material.
    -> (pieces, arrays, sub_tris), or None if a bone is missing or carries (almost) nothing"""
    p = pm(); m = c['m']; names = c['bone_names']; bi = m['bi'].copy(); pieces = []
    T = m['idx'].astype(int).reshape(-1, 3); I = m['idx'].astype(int); cuts = np.cumsum([0] + [sm['indexCount'] for sm in c['md']['m_SubMeshes']])
    for j, spec in enumerate(specs):
        if spec['bone'] not in names: return None
        h = names.index(spec['bone']); sel = m['bi'][:, 0] == h
        if sel.sum() < 12: return None
        on = sel[T]; assert (on.all(1) | ~on.any(1)).all(), 'a triangle straddles the piece'
        bp = c['bps'][h]; Q = p.matmul(m['pos'][sel].astype('f8'), bp[:3, :3].T) + bp[:3, 3]; lo, hi = Q.min(0), Q.max(0)
        bi[sel, 0] = len(names) + j
        pieces.append(dict(name=spec['name'], parent=h, local=np.zeros(3), box=((lo + hi) / 2, (hi - lo) * 0.9), impulse=np.array(spec['impulse']),
                           spin=spec['spin'], variance=spec['variance'], mass=spec['mass'], drag=0.0, verts=int(sel.sum()), bone=spec['bone'],
                           subs=[int(on[a_ // 3:b_ // 3].all(1).sum()) for a_, b_ in zip(cuts, cuts[1:])]))
    assert len({pc['name'] for pc in pieces}) == len(pieces)
    arrays = {k: v for k, v in m.items() if k != 'idx'}; arrays['bi'] = bi
    return pieces, arrays, [I[a_:b_].reshape(-1, 3) for a_, b_ in zip(cuts, cuts[1:])]


def model_of(set_name, slot):
    got = [m for m in M.MODELS if m['set'] == set_name and m['slot'] == slot]; assert len(got) == 1, (set_name, slot); return got[0]


def set_ragdolls(f, set_name):
    """[(model, live script, Ragdoll script)] of the models of this set that have a ragdoll clone of their own (a
    model that shares another one's ragdoll gets that ragdoll's death with it)."""
    _, raw, s = new_set(f, set_name); prof, _ = M.parse_ragdoll_db(K.raw_of(f.objects[M.RAGDOLL_DB])); rag = dict(prof); out = []
    for m in M.MODELS:
        if m['set'] != set_name or not M.own_rag(m): continue
        fid, pid = s['prefabs'][m['slot']]; assert fid == 0 and pid > STOCK_TOP, (m['key'], 'slot is not the kit prefab')
        r = rag[K.mb_head(K.raw_of(f.objects[pid]))[0][1]]; assert r > STOCK_TOP; out.append((m, pid, r))
    return out


def set_death(set_name):
    def run(bf):
        f = bf.files[SA1]; done = []
        for m, live, rag in set_ragdolls(f, set_name):
            key = m['key']; slot = m['slot']
            if key in CUBE_MODELS:
                c = ragdoll_ctx(f, rag); assert 'smr' in c and len(c['rd']['bones']) == 11, (key, 'is not a plain skinned ragdoll')
                pieces, arrays, sub_tris = cube_layout(c, edge_range=CUBE_EDGE_OF.get(key, CUBE_EDGE)); r = attach_pieces(f, c, pieces, arrays, sub_tris, 'Derez_' + c['md']['m_Name'])
                print('  death "%s" slot %d: %s shatters into %d cubes (edge %.2f..%.2f m, cubes per submesh %s), mesh %d %d tris, '
                      '%d bones, objects %d..%d' % (set_name, slot, c['name'], len(pieces), min(x['edge'] for x in pieces), max(x['edge'] for x in pieces),
                                                    [sum(x['sub'] == i for x in pieces) for i in range(len(c['md']['m_SubMeshes']))], r['mesh'], r['tris'],
                                                    len(c['bone_tr']) + len(pieces), r['first'], r['last']))
            elif key in BREAK:
                c = ragdoll_ctx(f, rag); assert 'smr' in c, (key, 'is not a plain skinned ragdoll')
                got = bone_pieces(c, BREAK[key]); assert got, (key, 'a piece of BREAK has no geometry on its bone')
                if key in MASS_MODELS:
                    for rb in c['rd']['bodies']:
                        d = c['trees'][rb]; d['m_Mass'] = float(d['m_Mass']) * MARINE_MASS; wtree(f.objects[rb], d)
                pieces, arrays, sub_tris = got; r = attach_pieces(f, c, pieces, arrays, sub_tris, 'Rag_' + c['md']['m_Name'])
                print('  death "%s" slot %d: %s (%s): %s%s, mesh %d, objects %d..%d'
                      % (set_name, slot, c['name'], key, '; '.join('"%s" = everything on %s (%d vertices, triangles per submesh %s) is a Detachable'
                                                                 % (pc['name'], pc['bone'], pc['verts'], pc['subs']) for pc in pieces),
                         ', body masses x%.1f' % MARINE_MASS if key in MASS_MODELS else '', r['mesh'], r['first'], r['last']))
            else:
                print('  death "%s" slot %d: %s (%s) keeps the kit\'s ragdoll' % (set_name, slot, rtree(f.objects[K.mb_head(K.raw_of(f.objects[rag]))[0][1]])['m_Name'], key)); continue
            done.append(dict(slot=slot, key=key, ragdoll=rag, **r))
        return done
    return run


FX_BUILDERS.update(Marines=set_death('Marines'), Programs=set_death('Programs'))


# ------------------------------------------------------------------ build
SCRATCH = ''
DEFAULT_WORK = os.path.join(SCRATCH, 'fx', 'work') if os.path.isdir(SCRATCH) else os.path.join(HERE, 'work_fx')
ORIG = os.path.join(HOME, 'original', 'main.2105.com.cloudheadgames.pistolwhip.obb')
OUT = os.path.join(HERE, 'out_fx', 'main.2105.com.cloudheadgames.pistolwhip.obb')


def kit_steps(bf, data, boltgun=True):
    """pw_modkit's own additions and pw_marine's, in pw_modkit.cmd_build's order (the default build: no --gun-entry)."""
    if boltgun: K.apply_boltgun(pm(), bf, data, os.path.join(HOME, 'boltgun.obj'))
    K.add_hidden_obstacle_set(bf); K.add_flat_materials(bf); K.add_paint_materials(bf); M.add_marine_set(bf)


def fx_steps(bf):
    return dict(Marines=add_marine_fx(bf), Programs=add_program_fx(bf))


def original_data(obb, work):
    data = os.path.join(work, 'orig', 'data.unity3d')
    if not os.path.exists(data) or K.sha256(data) != K.DATA_SHA256: K.extract_data(obb, data)
    assert K.sha256(data) == K.DATA_SHA256, 'data.unity3d is not the 1.6.0.2 original'
    return data


def cmd_build(a):
    """the one build path is pw_modkit's, driven by modkit/gunkata_modkit.py (which reads the asset packs)."""
    sys.exit('Run modkit/gunkata_modkit.py build: the enemy sets and their fx are applied from asset packs (pw_packs.py).')


# ------------------------------------------------------------------ verify
def _digest(b):
    import hashlib
    return hashlib.blake2b(b, digest_size=16).digest()


def _snapshot(bf):
    return {(fn, pid): _digest(K.raw_of(o)) for fn, fl in bf.files.items() if hasattr(fl, 'objects') for pid, o in fl.objects.items()}


def _quiet(fn, *a):
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()): return fn(*a)


def _check_prefab(B, f, root):
    """every PPtr of the prefab resolves (inside it, to a stock object, or to an added Mesh / Material); back references hold."""
    ids = K.collect_prefab(f, root); inside = set(ids); nref = 0; ext = K.ext_names(f)
    for i in ids:
        o = f.objects[i]; tn = o.type.name
        if tn == 'MonoBehaviour':
            assert K.mb_head(o.get_raw_data())[0] == (0, [g for g in ids if f.objects[g].type.name == 'GameObject' and
                                                         any(c['component']['m_PathID'] == i for c in f.objects[g].read_typetree()['m_Component'])][0])
            continue
        d = o.read_typetree(); assert K.write_tree(o, d) == o.get_raw_data()

        def chk(pp):
            nonlocal nref
            if pp['m_PathID'] == 0: return
            if pp['m_FileID'] == 0:
                assert pp['m_PathID'] in f.objects, ('dangling PPtr', i, pp)
                # outside the prefab only stock objects or added ASSETS (meshes, materials) may be referenced
                assert pp['m_PathID'] in inside or pp['m_PathID'] <= STOCK_TOP or f.objects[pp['m_PathID']].type.name in ('Mesh', 'Material'), ('PPtr leaves the prefab', i, tn, pp)
            else:
                assert pp['m_PathID'] in B.files[ext[pp['m_FileID'] - 1]].objects, ('dangling external PPtr', i, pp)
            nref += 1
        K.walk_pptrs(d, chk)
        if tn == 'GameObject':
            for cpt in d['m_Component']:
                co = f.objects[cpt['component']['m_PathID']]
                gp = K.mb_head(co.get_raw_data())[0][1] if co.type.name == 'MonoBehaviour' else co.read_typetree()['m_GameObject']['m_PathID']
                assert gp == i, 'component does not point back at its GameObject'
        else: assert d['m_GameObject']['m_PathID'] in inside
        if tn == 'Transform': assert all(x['m_PathID'] in inside for x in d['m_Children']) and (d['m_Father']['m_PathID'] in inside or i == ids[1])
    return ids, nref


def _mesh_ok(f, mid, name=None):
    p = pm(); o = f.objects[mid]; assert o.type.name == 'Mesh' and mid > STOCK_TOP; d = o.read_typetree(); m = p.decode(d)
    T = m['idx'].astype(int).reshape(-1, 3); P = m['pos'].astype('f8'); assert T.max() < len(P) and np.isfinite(P).all()
    assert sum(s['indexCount'] for s in d['m_SubMeshes']) == T.size and (name is None or d['m_Name'] == name)
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); agree = float(((g * m['normal'][T].mean(1)).sum(1) > 0).mean())
    return d, m, T, agree


def _tree_diff(a, b, path=''):
    out = []
    if isinstance(a, dict) and isinstance(b, dict) and set(a) == set(b):
        for k in a: out += _tree_diff(a[k], b[k], path + '/' + str(k))
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)): out += _tree_diff(x, y, path + '/%d' % i)
    elif a != b: out.append(path)
    return out


def parse_detachables(raw):
    """-> (parse_ragdoll(raw), [dict(body, cols, ign, imp, spin, var, pb, inh)]) of a Ragdoll MonoBehaviour."""
    rd = parse_ragdoll(raw); q = rd['det_at'] + 4; dets = []
    for _ in range(rd['ndet']):
        body = U('<iq', raw, q); nc = U('<I', raw, q + 12)[0]; assert body[0] == 0 and nc < 64; cols = [U('<iq', raw, q + 16 + 12 * i) for i in range(nc)]; q += 16 + 12 * nc
        ni = U('<I', raw, q)[0]; assert ni < 256; ign = [U('<iq', raw, q + 4 + 12 * i) for i in range(ni)]; q += 4 + 12 * ni
        imp = U('<3f', raw, q); spin, var = U('<2f', raw, q + 12); pb = U('<iq', raw, q + 20); inh = U('<f', raw, q + 32)[0]; q += 36
        dets.append(dict(body=body[1], cols=[x[1] for x in cols], ign=[x[1] for x in ign], imp=imp, spin=spin, var=var, pb=pb[1], inh=inh))
    assert q + 4 == len(raw) and raw[q:] == bytes(4), 'Ragdoll layout after the Detachables'
    return rd, dets


def has_fx(B):
    """did the fx step run on this build? (any new set whose shots differ from its source set, or a grown pool list)"""
    raw = B.files[SA1].objects[M.ENEMY_DB].get_raw_data(); sets = {s['name']: s for s in parse_sets(raw)}
    return len(M.pool_sizes(raw)) != M.POOL_STOCK or any(
        n in sets and (sets[n]['projectiles'], sets[n]['cheap'], sets[n]['flash']) != (sets[src]['projectiles'], sets[src]['cheap'], sets[src]['flash'])
        for n, src in M.NEW_SETS)


class Allowance:
    """what pw_marine.verify_marine_set may accept on top of its own output when the fx step ran. Each method answers
    one narrow question about the produced file; the fx objects themselves are checked by verify_fx."""

    def __init__(self): self._pieces = {}

    def same_tail(self, nraw, ms, ns, new_ids):
        """a new set's projectiles / effects equal its source set's except projectiles[0], cheapProjectile, muzzleFlash,
        and those three point at added objects."""
        sets = {s['name']: s for s in parse_sets(nraw)}; a, b = sets[ms['name']], sets[ns['name']]; base = a['prefab_at'] + 120
        t = bytearray(nraw[base:a['end']])
        for key in ('proj_at', 'cheap_at', 'flash_at'):
            fid, pid = U('<iq', nraw, a[key])
            if fid != 0 or pid not in new_ids: return False
            t[a[key] - base:a[key] - base + 12] = nraw[b[key]:b[key] + 12]
        return bytes(t) == nraw[b['prefab_at'] + 120:b['end']]

    def pieces(self, f, rag_mb, new_ids):
        """pathIDs of the Detachable piece objects (GameObject, Transform, Rigidbody, BoxCollider each) of a ragdoll clone."""
        if rag_mb not in self._pieces:
            raw = f.objects[rag_mb].get_raw_data(); out = set()
            if parse_ragdoll(raw)['ndet']:
                rd, dets = parse_detachables(raw)
                for x in dets:
                    go = f.objects[x['body']].read_typetree()['m_GameObject']['m_PathID']; g = f.objects[go].read_typetree()
                    assert g['m_Name'].startswith(FX_PIECE_NAMES), ('Detachable that pw_fx did not make', rag_mb, g['m_Name'])
                    out |= {go} | {c['component']['m_PathID'] for c in g['m_Component']}
                assert out <= new_ids and len(out) == 4 * len(dets)
            self._pieces[rag_mb] = out
        return self._pieces[rag_mb]

    def without_detachables(self, raw):
        return raw[:parse_ragdoll(raw)['det_at']] + bytes(8)

    def allow(self, m, tn, sd, dd, extra):
        """extra typetree keys in which a native object of a ragdoll clone WITH pieces may differ from its source."""
        if tn == 'Transform' and dd['m_Children'] != sd['m_Children']:
            k = len(sd['m_Children'])
            assert dd['m_Children'][:k] == sd['m_Children'] and all(c['m_FileID'] == 0 and c['m_PathID'] in extra for c in dd['m_Children'][k:])
            return ['m_Children']
        if tn == 'Rigidbody' and m['key'] in MASS_MODELS and abs(dd['m_Mass'] - sd['m_Mass'] * MARINE_MASS) < 1e-5 * sd['m_Mass']: return ['m_Mass']
        return []


# which ragdolls carry which pieces: (set, pw_marine model key) -> (piece GameObject name prefix, count)
EXPECT_DEATH = {(M.MODEL[k]['set'], k): ('bones', v) for k, v in BREAK.items()}
EXPECT_DEATH.update({(M.MODEL[k]['set'], k): ('cubes', CUBES) for k in CUBE_MODELS})


def verify_fx(A, B, new_ids, others=False):
    """the checks of this module on a reloaded build, called by pw_modkit.py verify after pw_marine.verify_marine_set
    (which has already shown that the kit's clones differ from their sources only as Allowance permits).
    A / B = original and produced bundle, new_ids = every pathID B's sharedassets1 has and A's does not.
    -> the set of pathIDs that belong to this step."""
    p = pm(); f = B.files[SA1]; oa = A.files[SA1]
    oraw, nraw = oa.objects[M.ENEMY_DB].get_raw_data(), f.objects[M.ENEMY_DB].get_raw_data()
    sets = parse_sets(nraw); names = [s['name'] for s in sets]; assert names[:8] == M.STOCK_SETS
    opool, pool = M.pool_sizes(oraw), M.pool_sizes(nraw); assert pool[:len(opool)] == opool; want_pool = []
    accounted = set(); seen_death = {}
    prof = dict(M.parse_ragdoll_db(f.objects[M.RAGDOLL_DB].get_raw_data())[0])
    mat_name = lambda pp: (B.files[K.ext_names(f)[pp['m_FileID'] - 1]] if pp['m_FileID'] else f).objects[pp['m_PathID']].read_typetree()['m_Name']
    for name, source in M.NEW_SETS:
        if name not in names: print('fx set "%s": not in this build' % name); continue
        s, src = sets[names.index(name)], sets[names.index(source)]; spec = SPECS[name]()
        assert s['projectiles'][1:] == src['projectiles'][1:] and s['hit'] == src['hit'] and nraw[s['tail_at']:s['prefab_at']] == nraw[src['tail_at']:src['prefab_at']]
        assert src['projectiles'][0] == (0, spec['proj']) and src['cheap'] == (0, spec['cheap']) and src['flash'] == (0, spec['flash'])
        print('fx set "%s" (index %d, copy of "%s"): sound state, projectiles[1..], hitEffects as the source set' % (name, names.index(name), source))
        for label, (fid, pid), src_mb, shot in (('projectiles[0]', s['projectiles'][0], spec['proj'], spec['shots'][0]), ('cheapProjectile', s['cheap'], spec['cheap'], spec['shots'][1])):
            assert fid == 0 and pid in new_ids; raw = f.objects[pid].get_raw_data(); sraw = oa.objects[src_mb].get_raw_data(); root = K.mb_head(raw)[0][1]
            ids, nref = _check_prefab(B, f, root); sids = K.collect_prefab(oa, K.mb_head(sraw)[0][1]); back = dict(zip(ids, sids))
            assert len(ids) == len(sids) and set(ids) <= new_ids and not set(ids) & accounted and f.objects[root].read_typetree()['m_Name'] == shot[5]; accounted |= set(ids)
            ref = bytearray(sraw)
            for q in SCRIPTS['Projectile'][2]: assert back[U('<q', raw, q + 4)[0]] == U('<q', sraw, q + 4)[0]; struct.pack_into('<q', ref, q + 4, U('<q', raw, q + 4)[0])
            assert bytes(ref) == raw, 'Projectile differs from stock outside its own references'
            art = U('<q', raw, 184)[0]; rend = U('<q', raw, 64)[0]; mfs = [i for i in ids if f.objects[i].type.name == 'MeshFilter' and f.objects[i].read_typetree()['m_GameObject']['m_PathID'] == art]
            mid = f.objects[mfs[0]].read_typetree()['m_Mesh']['m_PathID']; d, m, T, agree = _mesh_ok(f, mid, shot[4]); assert mid in new_ids; accounted.add(mid)
            sm = B.files[shot[2][0]].objects[shot[2][1]].read_typetree(); so = p.decode(sm)
            assert len(m['pos']) == len(so['pos']) and (m['idx'] == so['idx']).all() and (m['uv0'] == so['uv0']).all() and d['m_VertexData']['m_Channels'] == sm['m_VertexData']['m_Channels']
            mats = f.objects[rend].read_typetree()['m_Materials']; smats = oa.objects[back[rend]].read_typetree()['m_Materials']; note = 'stock materials'
            if spec.get('bolt_colours'):
                mm = mats[0]['m_PathID']; assert mm in new_ids and mats[1:] == smats[1:]; md_ = f.objects[mm].read_typetree(); accounted.add(mm)
                s0 = B.files[LASER_MAT[0]].objects[LASER_MAT[1]].read_typetree(); cols = dict(md_['m_SavedProperties']['m_Colors'])
                assert md_['m_ValidKeywords'] == s0['m_ValidKeywords'] and md_['m_SavedProperties']['m_Floats'] == s0['m_SavedProperties']['m_Floats']
                sh = md_['m_Shader']; s0h = s0['m_Shader']; assert (K.ext_names(f)[sh['m_FileID'] - 1], sh['m_PathID']) == (K.ext_names(B.files[RES])[s0h['m_FileID'] - 1], s0h['m_PathID'])
                tex = dict(md_['m_SavedProperties']['m_TexEnvs'])['_Skin']['m_Texture']; assert B.files[K.ext_names(f)[tex['m_FileID'] - 1]].objects[tex['m_PathID']].type.name == 'Texture2D'
                assert all(abs(cols[k][c] - v[i]) < 1e-6 for k, v in spec['bolt_colours'].items() for i, c in enumerate('rgb'))
                note = 'material %d "%s" = stock laser material with %d colours changed' % (mm, md_['m_Name'], len(spec['bolt_colours']))
            else: assert mats == smats
            # pool size: the clone is listed exactly when its stock source is, with the same size
            e = [x for x in opool if x[:2] == (0, src_mb)]; mine = [x for x in pool if x[:2] == (0, pid)]
            assert mine == [(0, pid) + x[2:] for x in e], ('projectilePoolSizes entry of the clone', pid); want_pool += mine
            P = m['pos']; print('  %-15s -> Projectile %d "%s": %d objects, %d references resolve; script = stock (speed, lifespan, sounds) apart from its own '
                                'references; pool size %s; mesh %d "%s" %d verts %d tris (stock topology and UVs), z %.2f..%.2f, r %.3f, winding %.0f%% as stock; %s'
                                % (label, pid, shot[5], len(ids), nref, '%d (entry appended, same as "%s")' % (mine[0][2], PROJ_NAMES[src_mb]) if mine else '100 (not listed, as its source)',
                                   mid, d['m_Name'], len(P), len(T), P[:, 2].min(), P[:, 2].max(), np.abs(P[:, :2]).max(), agree * 100, note))
        fid, pid = s['flash']; assert fid == 0 and pid in new_ids and f.objects[pid].type.name == 'ParticleSystem'
        root = f.objects[pid].read_typetree()['m_GameObject']['m_PathID']; ids, nref = _check_prefab(B, f, root); assert set(ids) <= new_ids and not set(ids) & accounted; accounted |= set(ids)
        sroot = oa.objects[spec['flash']].read_typetree()['m_GameObject']['m_PathID']; sids = K.collect_prefab(oa, sroot)
        assert [f.objects[i].type.name for i in ids] == [oa.objects[i].type.name for i in sids] == ['GameObject', 'Transform', 'ParticleSystem', 'ParticleSystemRenderer']
        ps, sps = f.objects[ids[2]].read_typetree(), oa.objects[sids[2]].read_typetree(); dps = _tree_diff(sps, ps)
        okd = {'/m_GameObject/m_PathID', '/InitialModule/startRotation/minMaxState', '/InitialModule/startRotation/scalar', '/InitialModule/startRotation/minScalar',
               '/RotationModule/enabled', '/UVModule/enabled'} | {'/ColorModule/gradient/maxGradient/key%d/%s' % (i, ch) for i in range(3) for ch in 'rgb'}
        assert set(dps) <= okd, set(dps) - okd
        r = f.objects[ids[3]].read_typetree(); ref = oa.objects[MESH_FLASH_PSR].read_typetree(); dr = set(_tree_diff(ref, r))
        assert dr <= {'/m_GameObject/m_PathID', '/m_Materials', '/m_Materials/0/m_PathID', '/m_SortingOrder', '/m_MaxParticleSize', '/m_Mesh/m_PathID'}, dr
        mid, mat = r['m_Mesh']['m_PathID'], r['m_Materials'][0]['m_PathID']; d, m, T, agree = _mesh_ok(f, mid, spec['flash_mesh']); assert {mid, mat} <= new_ids; accounted |= {mid, mat}
        assert agree == 1.0 and d['m_VertexData']['m_Channels'] == oa.objects[MESH_FLASH_MESH].read_typetree()['m_VertexData']['m_Channels']
        md_ = f.objects[mat].read_typetree(); s0 = oa.objects[MESH_FLASH_MAT].read_typetree()
        assert md_['m_Shader'] == s0['m_Shader'] and md_['m_ValidKeywords'] == s0['m_ValidKeywords'] and md_['m_SavedProperties']['m_Floats'] == s0['m_SavedProperties']['m_Floats']
        assert dict(md_['m_SavedProperties']['m_TexEnvs'])['_BaseMap']['m_Texture']['m_PathID'] == 0 and md_['m_CustomRenderQueue'] == s0['m_CustomRenderQueue']
        P = m['pos']; print('  muzzleFlash     -> ParticleSystem %d "%s": system = stock except %d fields (start rotation fixed, rotation/sheet modules off%s); renderer = '
                            'stock mesh flash renderer #%d with mesh %d "%s" (%d tris, span %.2f x %.2f x %.2f) and material %d (shader/keywords of stock #%d, no texture)'
                            % (pid, f.objects[root].read_typetree()['m_Name'], len(dps) - 1, ', gradient recoloured' if spec.get('flash_keys') else '', MESH_FLASH_PSR,
                               mid, d['m_Name'], len(T), *(P.max(0) - P.min(0)), mat, MESH_FLASH_MAT))
        # ---- death
        for slot, (fid, pid) in enumerate(s['prefabs']):
            if pid <= STOCK_TOP: continue
            model = model_of(name, slot); live_go = K.mb_head(f.objects[pid].get_raw_data())[0][1]
            rag = prof[live_go]; raw = f.objects[rag].get_raw_data(); rd, dets = parse_detachables(raw); root = K.mb_head(raw)[0][1]
            rname = f.objects[root].read_typetree()['m_Name']; want = EXPECT_DEATH.get((name, model['key']))
            if not M.own_rag(model):                                  # dies as the model whose ragdoll it shares
                assert want is None and rag == prof[K.mb_head(f.objects[sets[names.index(name)]['prefabs'][M.MODEL[model['rag_share']]['slot']][1]].get_raw_data())[0][1]]
                print('  death slot %d (%s): the ragdoll of "%s" (shared)' % (slot, model['key'], model['rag_share'])); continue
            if not dets:
                assert want is None, ('ragdoll without its Detachables', rname)
                print('  death slot %d (%s): %s is the kit\'s ragdoll, unchanged' % (slot, model['key'], rname)); continue
            assert want is not None and len(dets) == (want[1] if want[0] == 'cubes' else len(want[1])), ('unexpected Detachables', rname, len(dets)); seen_death[(name, model['key'])] = True
            # the Ragdoll script's own bones / bodies and the prefab's colliders are those of the stock ragdoll it is a clone of
            ord_ = parse_ragdoll(oa.objects[model['rag']].get_raw_data()); nb_, nbod_ = len(ord_['bones']), len(ord_['bodies'])
            ncol_ = sum(oa.objects[i].type.name in ('CapsuleCollider', 'SphereCollider', 'BoxCollider') for i in K.collect_prefab(oa, K.mb_head(oa.objects[model['rag']].get_raw_data())[0][1]))
            ids, nref = _check_prefab(B, f, root); inside = set(ids); assert (len(rd['bones']), len(rd['bodies'])) == (nb_, nbod_)
            piece_name = (lambda j: 'DerezCube_') if want[0] == 'cubes' else (lambda j: want[1][j]['name'])
            pieces = set()
            for x in dets:
                go = f.objects[x['body']].read_typetree()['m_GameObject']['m_PathID']
                pieces |= {go} | {c_['component']['m_PathID'] for c_ in f.objects[go].read_typetree()['m_Component']}
            assert pieces <= inside & new_ids and len(pieces) == 4 * len(dets) and not pieces & accounted; accounted |= pieces
            stock_cols = [i for i in ids if f.objects[i].type.name in ('CapsuleCollider', 'SphereCollider', 'BoxCollider') and i not in pieces]
            smr = [f.objects[i].read_typetree() for i in ids if f.objects[i].type.name == 'SkinnedMeshRenderer']; assert len(smr) == 1; smr = smr[0]
            mid = smr['m_Mesh']['m_PathID']; d, m, T, agree = _mesh_ok(f, mid); assert mid in new_ids and mid not in accounted; accounted.add(mid)
            bps = p.bindposes(d); bones = [b['m_PathID'] for b in smr['m_Bones']]
            assert len(bps) == len(bones) == len(d['m_BonesAABB']) and m['bi'][:, 0].max() < len(bones) and ('bw' not in m or (m['bw'][:, 0] == 1).all()) and agree > 0.97
            assert len(d['m_BoneNameHashes']) in (0, len(bps))
            assert all(b in inside for b in bones) and len(set(bones)) == len(bones)
            nstock = len(bones) - len(dets)
            # scale: the clone's root keeps the kit's scale; every piece hangs unscaled and unrotated under a bone of
            # that hierarchy, so it is scaled with the body exactly like the kit's own parts
            rt = f.objects[ids[1]].read_typetree()['m_LocalScale']; assert all(abs(rt[k] - model['scale']) < 1e-6 for k in 'xyz')
            for j, x in enumerate(dets):
                rb = f.objects[x['body']].read_typetree(); go = rb['m_GameObject']['m_PathID']; g = f.objects[go].read_typetree()
                comp = [f.objects[c_['component']['m_PathID']].type.name for c_ in g['m_Component']]; tr = f.objects[g['m_Component'][0]['component']['m_PathID']].read_typetree()
                assert comp == ['Transform', 'Rigidbody', 'BoxCollider'] and rb['m_IsKinematic'] and rb['m_UseGravity'] and g['m_Layer'] == RAGDOLL_LAYER
                assert g['m_Name'].startswith(piece_name(j)) and not tr['m_Children']
                assert tr['m_LocalScale'] == dict(x=1.0, y=1.0, z=1.0) and tr['m_LocalRotation'] == dict(x=0.0, y=0.0, z=0.0, w=1.0)
                assert x['cols'] == [g['m_Component'][2]['component']['m_PathID']] and sorted(x['ign']) == sorted(stock_cols) and len(stock_cols) == ncol_
                assert x['pb'] in rd['bodies'] and x['inh'] == 1.0 and 0 < np.linalg.norm(x['imp']) < 6 and bones[nstock + j] == g['m_Component'][0]['component']['m_PathID']
                par = tr['m_Father']['m_PathID']; assert par in bones[:nstock] and any(c_['m_PathID'] == bones[nstock + j] for c_ in f.objects[par].read_typetree()['m_Children'])
                # the piece's bind pose is its parent's, shifted by the Transform's local position: the rest layout is exact
                Tm = np.eye(4); Tm[:3, 3] = [-tr['m_LocalPosition'][k] for k in 'xyz']; assert np.allclose(Tm @ bps[bones.index(par)], bps[nstock + j], atol=1e-5)
                sel = m['bi'][:, 0] == nstock + j; assert sel.any()
                bc = f.objects[x['cols'][0]].read_typetree(); Q = m['pos'][sel].astype('f8') @ bps[nstock + j][:3, :3].T + bps[nstock + j][:3, 3]
                ctr = np.array([bc['m_Center'][k] for k in 'xyz']); half = np.array([bc['m_Size'][k] for k in 'xyz']) / 2
                assert (Q.min(0) >= ctr - half * 1.15 - 0.01).all() and (Q.max(0) <= ctr + half * 1.15 + 0.01).all(), 'collider does not fit its geometry'
            # materials: the ragdoll keeps the material list of the kit's model (one per submesh), so every piece is
            # drawn in the model's current colours and dissolves with the kit's per-submesh dissolve materials
            lids = K.collect_prefab(f, live_go); lsmr = [f.objects[i].read_typetree() for i in lids if f.objects[i].type.name == 'SkinnedMeshRenderer']
            lsmr = [x for x in lsmr if f.objects[x['m_Mesh']['m_PathID']].read_typetree()['m_Name'] == model['mesh']]; assert len(lsmr) == 1; lsmr = lsmr[0]
            kd = f.objects[lsmr['m_Mesh']['m_PathID']].read_typetree(); km = p.decode(kd); nsub = len(kd['m_SubMeshes'])
            assert smr['m_Materials'] == lsmr['m_Materials'] and len(d['m_SubMeshes']) == nsub == len(smr['m_Materials']) and d['m_BindPose'][:nstock] == kd['m_BindPose']
            mnames = [mat_name(x) for x in smr['m_Materials']]; tri_sub = np.repeat(np.arange(nsub), [sm_['indexCount'] // 3 for sm_ in d['m_SubMeshes']])
            on_piece = m['bi'][:, 0][T[:, 0]] >= nstock
            names_ = [f.objects[f.objects[b].read_typetree()['m_GameObject']['m_PathID']].read_typetree()['m_Name'] for b in bones[:nstock]]
            if want[0] == 'bones':                                    # each listed bone's geometry moved to its piece, nothing else changed
                assert d['m_Name'] == 'Rag_' + kd['m_Name'] and all((m[k] == km[k]).all() for k in ('pos', 'normal', 'tangent', 'uv0', 'bw', 'idx') if k in km) and set(m) == set(km)
                assert [sm_['indexCount'] for sm_ in d['m_SubMeshes']] == [sm_['indexCount'] for sm_ in kd['m_SubMeshes']]
                rest = np.ones(len(km['bi']), bool); bits = []
                for j, spec in enumerate(want[1]):
                    h = names_.index(spec['bone']); moved = km['bi'][:, 0] == h; assert moved.sum() >= 12 and (m['bi'][moved, 0] == nstock + j).all(); rest &= ~moved
                    on_j = m['bi'][:, 0][T[:, 0]] == nstock + j
                    bits.append('"%s" = the %d vertices the kit skins to %s (triangles per material: %s)'
                                % (spec['name'], int(moved.sum()), spec['bone'], ', '.join('%s %d' % (mnames[i], n_) for i, n_ in enumerate(np.bincount(tri_sub[on_j], minlength=nsub)) if n_)))
                assert (m['bi'][rest] == km['bi'][rest]).all()
                what = '%d Detachable(s): %s; the rest of the mesh is the kit\'s' % (len(dets), '; '.join(bits))
            else:                                                     # the whole mesh is cubes
                assert d['m_Name'] == 'Derez_' + kd['m_Name'] and on_piece.all() and all(sm_['indexCount'] for sm_ in d['m_SubMeshes']) and len(T) == 12 * len(dets)
                per = [len(set(m['bi'][:, 0][T[tri_sub == i][:, 0]].tolist())) for i in range(nsub)]
                assert sum(per) == len(dets)
                what = '%d cube Detachables carry the whole mesh (%d tris); cubes per material: %s' % (len(dets), len(T), ', '.join('%s %d' % (mnames[i], n_) for i, n_ in enumerate(per)))
            print('  death slot %d (%s): %s: %d objects, %d references resolve; Ragdoll bones/bodies as the stock ragdoll\'s (%d/%d); %s; each piece = kinematic Rigidbody + '
                  'BoxCollider that fits its geometry, local scale 1 under a bone of the root scaled %.2f, parentBody = a ragdoll body, ignores the %d ragdoll '
                  'collider(s); SkinnedMeshRenderer %d bones = %d bind poses, materials = the live model\'s' % (slot, model['key'], rname, len(ids), nref, nb_, nbod_, what, model['scale'], ncol_, len(bones), len(bps)))
    have = {k for k in EXPECT_DEATH if k[0] in names}
    assert set(seen_death) == have, ('ragdolls that should carry Detachables', sorted(have - set(seen_death)))
    appended = pool[len(opool):]
    if others: appended = [x for x in appended if x in want_pool]          # other packs' entries: pw_packs.verify checks them
    assert appended == want_pool, ('projectilePoolSizes: appended entries', pool[len(opool):], want_pool)
    assert accounted <= new_ids
    print('fx: projectilePoolSizes %d stock entries unchanged + %d appended; %d fx objects, every one inside one of the prefabs above or a mesh / material they use'
          % (len(opool), len(want_pool), len(accounted)))
    return accounted


def cmd_verify(a):
    """(1) the produced data.unity3d equals an independent in-memory rebuild object for object (also with --gun-entry);
    (2) pw_modkit.py verify, which holds every structural check."""
    import UnityPy
    od = original_data(a.obb, a.work); nd = K.extract_data(a.out, os.path.join(a.work, 'verify', 'data.unity3d'))
    A = list(UnityPy.load(od).files.values())[0]; B = list(UnityPy.load(nd).files.values())[0]; assert list(A.files) == list(B.files)
    G = K.import_gun(); gun = G.has_gun_entry(B)
    env, E = pm().load(od)
    boltgun = A.files[SA1].objects[K.BOLT_MESH].get_raw_data() != B.files[SA1].objects[K.BOLT_MESH].get_raw_data()
    assert not (gun and boltgun), 'a gun-entry build must leave the stock pistol mesh alone'
    _quiet(kit_steps, E, od, boltgun)
    if has_fx(B): _quiet(fx_steps, E)
    if gun:                                                  # --gun-entry runs last in pw_modkit.cmd_build; SFX_07 unless --no-sound
        sound = A.files[SA1].objects[G.GUN_PARAMS].get_raw_data() != B.files[SA1].objects[G.GUN_PARAMS].get_raw_data()
        _quiet(lambda bf: G.add_gun_entry(bf, sound_state='SFX_07' if sound else None), E)
    exp = _snapshot(E)
    got = {(fn, pid): _digest(o.get_raw_data()) for fn, fl in B.files.items() if hasattr(fl, 'objects') for pid, o in fl.objects.items()}
    assert set(got) == set(exp), ('object lists differ', len(got), len(exp))
    bad = [k for k in exp if exp[k] != got[k]]; assert not bad, ('reloaded objects differ from the rebuild', bad[:8])
    print('reload: all %d objects of the produced data.unity3d equal an independent rebuild (original -> kit -> fx%s), byte for byte'
          % (len(got), ' -> gun entry' if gun else ''))
    del E, env
    del A, B
    K.cmd_verify(argparse.Namespace(obb=a.obb, out=a.out, work=a.work, compare_mesh=None))


# ------------------------------------------------------------------ previews
def _draw(im, tris, cols, yaw, pitch, box, centre, span, lines=(), wide=False):
    """orthographic painter's render of (n,3,3) triangles into the rectangle box = (x0, y0, w, h) of PIL image im.
    The camera looks along +z of the rotated frame (far = large z is drawn first), so yaw 180 is a true view from
    the front of a model that faces +z: its left (-x) is on the right of the picture."""
    from PIL import ImageDraw
    ya, pa = np.radians(yaw), np.radians(pitch)
    R = np.array([[1, 0, 0], [0, np.cos(pa), -np.sin(pa)], [0, np.sin(pa), np.cos(pa)]]) @ np.array([[np.cos(ya), 0, np.sin(ya)], [0, 1, 0], [-np.sin(ya), 0, np.cos(ya)]])
    x0, y0, w, h = box; sc = (w if wide else min(w, h)) / span; dr = ImageDraw.Draw(im)
    V = (np.asarray(tris, float) - centre) @ R.T; n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    light = np.array([.4, .6, .7]); light /= np.linalg.norm(light)
    for i in np.argsort(-V[:, :, 2].mean(1)):
        sh = .35 + .65 * abs(float(n[i] @ light)); c = tuple(int(min(255, v * sh)) for v in cols[i])
        dr.polygon([(x0 + w / 2 + q[0] * sc, y0 + h / 2 - q[1] * sc) for q in V[i]], fill=c)
    for a_, b_, c in lines:
        a2, b2 = (np.array(a_) - centre) @ R.T, (np.array(b_) - centre) @ R.T
        dr.line([(x0 + w / 2 + a2[0] * sc, y0 + h / 2 - a2[1] * sc), (x0 + w / 2 + b2[0] * sc, y0 + h / 2 - b2[1] * sc)], fill=c, width=1)


def _mesh_tris(d):
    m = pm().decode(d); T = m['idx'].astype(int).reshape(-1, 3); sub = np.zeros(len(T), int); o = 0
    for i, s in enumerate(d['m_SubMeshes']): sub[o:o + s['indexCount'] // 3] = i; o += s['indexCount'] // 3
    return m['pos'].astype('f8')[T], sub, m


def cmd_preview(a):
    from PIL import Image, ImageDraw
    os.makedirs(a.dir, exist_ok=True); data = original_data(a.obb, a.work); env, bf = pm().load(data); f, res = bf.files[SA1], bf.files[RES]
    _quiet(kit_steps, bf, data, False); out = fx_steps(bf); bg = (16, 18, 24); txt = (225, 225, 235)
    # ---- projectiles: side view, stock above new
    rows = [('stock EnemyProjectile (U3DMesh)', res.objects[_B.SHOTS['Normal']['projectile']['mesh'][1]].read_typetree()), ('Marines: BolterRound', rtree(f.objects[out['Marines']['projectile_mesh']])),
            ('stock cheap', res.objects[_B.SHOTS['Normal']['cheap']['mesh'][1]].read_typetree()), ('Marines: BolterRound_Cheap', rtree(f.objects[out['Marines']['cheap_mesh']])),
            ('stock EnemyProjectile_Laser_Spiral (BulletLaser_04)', f.objects[_B.SHOTS['Robots']['projectile']['mesh'][1]].read_typetree())]
    if out['Programs']: rows += [('Programs: ProgramBolt (red/orange material)', rtree(f.objects[out['Programs']['projectile_mesh']])),
                                 ('Programs: ProgramBolt_Cheap', rtree(f.objects[out['Programs']['cheap_mesh']]))]
    W, H = 1500, 150; im = Image.new('RGB', (W, H * len(rows)), bg); dr = ImageDraw.Draw(im)
    for r, (label, d) in enumerate(rows):
        tris, sub, _ = _mesh_tris(d); orange = 'Program' in label
        cols = [((255, 235, 170), (235, 70, 50))[s] if len(d['m_SubMeshes']) == 2 else ((255, 120, 30) if orange else (235, 60, 80)) for s in sub]
        _draw(im, tris, cols, 90, 0, (0, r * H, 1100, H), np.array([0, 0, -1.73]), 3.9, wide=True)   # side view, z across
        _draw(im, tris, cols, 180, 0, (1130, r * H, 160, H), np.array([0, 0, 0]), 0.42)                                         # from the front
        _draw(im, tris, cols, 60, 15, (1300, r * H, 190, H), np.array([0, 0, -0.25]), 0.9)
        P = tris.reshape(-1, 3); dr.text((8, r * H + 6), '%s   %d tris, length %.2f m, radius %.3f m' % (label, len(tris), P[:, 2].max() - P[:, 2].min(), np.abs(P[:, :2]).max()), fill=txt)
    im.save(os.path.join(a.dir, 'fx_projectiles.png'))
    # ---- flashes
    fl = [('stock mesh flash MuzzleFlash_02 (player), x8', f.objects[MESH_FLASH_MESH].read_typetree(), 8.0, (255, 220, 120))]
    for name, col in (('Marines', (255, 215, 110)), ('Programs', (255, 110, 30))):
        if out[name]:
            psr = [o for o in f.objects.values() if o.type.name == 'ParticleSystemRenderer' and o.data is not None and rtree(o)['m_GameObject']['m_PathID'] == rtree(f.objects[out[name]['flash']])['m_GameObject']['m_PathID']][0]
            fl.append(('%s flash' % name, rtree(f.objects[rtree(psr)['m_Mesh']['m_PathID']]), 1.0, col))
    S_ = 330; im = Image.new('RGB', (S_ * 3, S_ * len(fl)), bg); dr = ImageDraw.Draw(im)
    for r, (label, d, k, col) in enumerate(fl):
        tris, sub, _ = _mesh_tris(d); tris = tris * k
        for c_, (yaw, pitch, nm) in enumerate(((180, 0, 'as the player sees it (down the barrel)'), (130, 10, '3/4'), (90, 0, 'from the side'))):
            _draw(im, tris, [col] * len(tris), yaw, pitch, (c_ * S_, r * S_, S_, S_), np.array([0, 0, 0.1]), 1.6)
            dr.text((c_ * S_ + 6, r * S_ + 6), '%s  %s' % (label if c_ == 0 else '', nm), fill=txt)
        dr.text((6, r * S_ + S_ - 16), 'particle units: a stock billboard quad spans -0.5..0.5 (0.6 to 1.1 m at the stock size curve)', fill=(150, 150, 160))
    im.save(os.path.join(a.dir, 'fx_flashes.png'))
    # ---- deaths: one sheet per ragdoll that carries Detachables, in the colours of its own materials
    def sub_colours(smr_tree):
        out = []
        for pp in smr_tree['m_Materials']:
            nm = '' if pp['m_FileID'] else rtree(f.objects[pp['m_PathID']])['m_Name']
            key = nm[len('EnemyPaint_'):] if nm.startswith('EnemyPaint_') else 'Glow' + nm[len('EnemyGlow_'):] if nm.startswith('EnemyGlow_') else None
            out.append((nm or 'stock palette glow', M.STOCK_GLOW_RGB if key is None else (38, 52, 66) if key == 'Black' else tuple(int(255 * v) for v in M.ENEMY_COLOURS[key])))
        return out
    prof = dict(M.parse_ragdoll_db(K.raw_of(f.objects[M.RAGDOLL_DB]))[0]); BURST_T = 0.12
    for name in ('Marines', 'Programs'):
        for dd in (out[name] or {}).get('death') or []:
            rag = dd['ragdoll']; model = model_of(name, dd['slot'])
            nd = rtree(f.objects[dd['mesh']]); tris, sub, m = _mesh_tris(nd); T = m['idx'].astype(int).reshape(-1, 3); vb = m['bi'][:, 0][T[:, 0]]
            bps = pm().bindposes(nd); nstock = len(bps) - len(dd['pieces'])
            live_go = [g for g, r in prof.items() if r == rag][0]; ids, trees = collect(f, live_go)
            lsmr = [trees[i] for i in ids if f.objects[i].type.name == 'SkinnedMeshRenderer' and rtree(f.objects[trees[i]['m_Mesh']['m_PathID']])['m_Name'] == model['mesh']][0]
            otris, osub, _ = _mesh_tris(rtree(f.objects[lsmr['m_Mesh']['m_PathID']]))
            rids, rtrees = collect(f, K.mb_head(K.raw_of(f.objects[rag]))[0][1]); rsmr = [rtrees[i] for i in rids if f.objects[i].type.name == 'SkinnedMeshRenderer'][0]
            mats = sub_colours(rsmr); cols = [c for _, c in mats]; lcols = [c for _, c in sub_colours(lsmr)]
            scale = rtrees[rids[1]]['m_LocalScale']['x']
            # bind-space velocity of each piece = its parent bone's bind rotation applied to the serialized impulse
            vel = {nstock + j: np.linalg.inv(bps[x['pc']['parent']])[:3, :3] @ x['impulse'] for j, x in enumerate(dd['pieces'])}
            burst = tris.copy()
            for i_, b_ in enumerate(vb):
                if b_ >= nstock: burst[i_] += vel[b_] * BURST_T + np.array([0, -4.9 * BURST_T ** 2, 0])
            true = [cols[s_] for s_ in sub]; many = len(dd['pieces']) > 4
            marked = true if many else [(255, 140, 30) if b_ >= nstock else tuple(int(v * 0.5) for v in cols[s_]) for s_, b_ in zip(sub, vb)]
            lines = [(np.linalg.inv(bps[nstock + j])[:3, 3], np.linalg.inv(bps[nstock + j])[:3, 3] + vel[nstock + j] * 0.09, (255, 80, 80)) for j in range(len(dd['pieces']))]
            S_ = 440; im = Image.new('RGB', (S_ * 5, S_ + 60), bg); dr = ImageDraw.Draw(im)
            allp = np.concatenate([otris.reshape(-1, 3), burst.reshape(-1, 3)]); centre = (allp.min(0) + allp.max(0)) / 2; span = float((allp.max(0) - allp.min(0)).max()) * 1.15
            for c_, (yaw, what, tr_, cl_, ln_) in enumerate(((180, 'live mesh, front', otris, [lcols[s_] for s_ in osub], ()),
                                                           (180, 'ragdoll mesh at rest, front (its own materials)', tris, true, ()),
                                                           (125, '3/4, %s, red = impulse' % ('cubes' if many else 'piece marked orange'), tris, marked, lines),
                                                           (180, 'pieces %.2f s after Detach, front' % BURST_T, burst, true, ()),
                                                           (90, 'pieces %.2f s after Detach, side' % BURST_T, burst, true, ()))):
                _draw(im, tr_, cl_, yaw, 0, (c_ * S_, 0, S_, S_), centre, span, ln_); dr.text((c_ * S_ + 8, 6), what, fill=txt)
            tri_sub = sub[vb >= nstock]; per = [(mats[i][0], len(set(vb[(vb >= nstock) & (sub == i)].tolist()))) for i in range(len(mats))]
            dr.text((8, S_ + 8), '%s slot %d (%s): %s  -  %d Detachable piece(s) "%s", impulse %.1f m/s, %d tris in all, %d on pieces; root scale %.2f (drawn unscaled, bind space)'
                    % (name, dd['slot'], model['key'], trees[live_go]['m_Name'], len(dd['pieces']), dd['pieces'][0]['pc']['name'].rstrip('0123456789'),
                       float(np.linalg.norm(dd['pieces'][0]['impulse'])), len(tris), int((vb >= nstock).sum()), scale), fill=txt)
            dr.text((8, S_ + 30), 'materials of the ragdoll (pieces using each): ' + ',  '.join('%s (%d)' % x for x in per), fill=(170, 170, 180))
            im.save(os.path.join(a.dir, 'fx_death_%s.png' % model['key']))
    print('previews written to', a.dir)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    q = sp.add_parser('build'); q.add_argument('obb', nargs='?', default=ORIG); q.add_argument('out', nargs='?', default=OUT)
    q.add_argument('--no-sound', action='store_true'); q.add_argument('--no-boltgun', action='store_true'); q.add_argument('--work', default=DEFAULT_WORK)
    q = sp.add_parser('verify'); q.add_argument('obb', nargs='?', default=ORIG); q.add_argument('out', nargs='?', default=OUT); q.add_argument('--work', default=DEFAULT_WORK)
    q = sp.add_parser('preview'); q.add_argument('obb', nargs='?', default=ORIG); q.add_argument('--dir', default=os.path.join(HERE, 'preview_fx'))
    q.add_argument('--work', default=DEFAULT_WORK)
    a = ap.parse_args(); globals()['cmd_' + a.cmd](a)
