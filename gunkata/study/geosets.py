"""World triangles, GeoSet props (with their meshes) and decorator cubes for every built-in level (Hard).

    .venv/bin/python -m gunkata study --only world   (or geosets.main([Scene, ...]))

Reads assets/aa/Android/geosets_assets_<scene>_hard.bundle from the game file (copied to a temp folder, deleted after),
with UnityPy's typetree read of the GeoSet MonoBehaviour (the same reader as the study's decode_geosets.py).

Writes per level, under levels/<Scene>/:
  world.npz        the baked world in the level's own frame (= the chart frame: x right, y up, z along the route,
                   the player at z = 3 t), vertices as int16 half-metres (the GeoSet is on a 0.5 m grid; exact):
                     vis0_v (N,3) int16, vis0_t (M,3) int32   visible mesh, submesh 0
                     vis0_c (N,4) uint8                        its vertex colours (as stored)
                     vis1_v, vis1_t, vis1_c                    visible mesh, submesh 1
                     col_v, col_t                              collider mesh (chunkData)
  geoset_props.json   static and dynamic prop instances of the GeoSet: prefab name, position, rotation (x,y,z,w),
                      scale, world AABB, mesh parts (mesh id in meshlib/, part name, 4x4 matrix prefab->world)
  cubes.npz        decoratorCubes: rest (n,3) float32 metres, moveScale (n,), phase (n,)
and meshlib/<id>.npz (shared across levels): v (n,3) float32, t (m,3) int32, in the mesh's own space.
"""
import hashlib, json, re, sys
from pathlib import Path

import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler

from . import common as C



def v3(d):
    return (d['x'], d['y'], d['z']) if isinstance(d, dict) else (d.x, d.y, d.z)


def mesh_to_lib(mesh, cache):
    """Store a Mesh object in meshlib once; return (mesh id, local AABB lo, hi) or None."""
    key = (mesh.assets_file.name if hasattr(mesh, 'assets_file') else '', mesh.object_reader.path_id)
    if key in cache:
        return cache[key]
    try:
        h = MeshHandler(mesh); h.process()
        v = np.asarray(h.m_Vertices, np.float32).reshape(-1, 3)
        tri = np.concatenate([np.asarray(t, np.int32).reshape(-1, 3) for t in h.get_triangles()]) if len(v) else np.zeros((0, 3), np.int32)
    except Exception as e:
        cache[key] = None
        return None
    mid = re.sub(r'[^A-Za-z0-9_.-]', '_', mesh.m_Name)[:60] + '_' + hashlib.sha1(v.tobytes() + tri.tobytes()).hexdigest()[:10]
    p = C.OUT / 'meshlib' / f'{mid}.npz'
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        np.savez_compressed(p, v=v, t=tri, name=np.array(mesh.m_Name))
    res = (mid, v.min(0).tolist() if len(v) else [0, 0, 0], v.max(0).tolist() if len(v) else [0, 0, 0], len(tri))
    cache[key] = res
    return res


def tr_matrix(tr):
    r = tr.m_LocalRotation
    return C.trs(v3(tr.m_LocalPosition), (r.x, r.y, r.z, r.w), v3(tr.m_LocalScale))


def prefab_parts(go, cache, mcache):
    """Mesh parts of a prefab GameObject: (part name, mesh id, 4x4 local->prefab-root, lo, hi, in_colliders)."""
    pid = go.object_reader.path_id
    if pid in cache:
        return cache[pid]
    parts, colliders = [], []

    def walk(g, m, in_col):
        in_col = in_col or g.m_Name == 'Colliders'
        tr = None
        for c in g.m_Component:
            ptr = c.component if hasattr(c, 'component') else c[1]
            try:
                obj = ptr.deref()
            except Exception:
                continue
            t = obj.type.name
            if t == 'Transform':
                tr = obj.read()
            elif t in ('MeshFilter',):
                try:
                    mesh = obj.read().m_Mesh.read()
                except Exception:
                    continue
                r = mesh_to_lib(mesh, mcache)
                if r:
                    parts.append(dict(part=g.m_Name, mesh=r[0], m=m.tolist(), lo=r[1], hi=r[2], tris=r[3], collider_branch=in_col))
            elif t == 'BoxCollider':
                bc = obj.read()
                colliders.append(dict(part=g.m_Name, center=list(v3(bc.m_Center)), size=list(v3(bc.m_Size)), m=m.tolist()))
        if tr is None:
            return
        for ch in tr.m_Children:
            ct = ch.read()
            walk(ct.m_GameObject.read(), m @ tr_matrix(ct), in_col)

    walk(go, np.eye(4), False)
    # LODs: keep the lowest LOD index per part stem for the "representative" set
    stems = {}
    for p in parts:
        mm = re.match(r'(.*)_LOD(\d+)$', p['part']) or re.match(r'(.*)_LOD(\d+)$', p['mesh'].rsplit('_', 1)[0])
        stem, lod = (mm.group(1), int(mm.group(2))) if mm else (p['part'], 0)
        p['lod'] = lod
        stems[stem] = min(stems.get(stem, 99), lod)
    for p in parts:
        mm = re.match(r'(.*)_LOD(\d+)$', p['part']) or re.match(r'(.*)_LOD(\d+)$', p['mesh'].rsplit('_', 1)[0])
        stem = mm.group(1) if mm else p['part']
        p['representative'] = p['lod'] == stems[stem] and not p['collider_branch']
    cache[pid] = (go.m_Name, parts, colliders)
    return cache[pid]


def world_aabb(parts, M):
    lo = np.full(3, 1e9); hi = -lo
    for p in parts:
        if not p['representative']:
            continue
        a, b = np.array(p['lo']), np.array(p['hi'])
        corners = np.array([[x, y, z, 1] for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])])
        w = corners @ (M @ np.array(p['m'])).T
        lo = np.minimum(lo, w[:, :3].min(0)); hi = np.maximum(hi, w[:, :3].max(0))
    return (lo.tolist(), hi.tolist()) if (hi >= lo).all() else (None, None)


def one(scene):
    member = f'assets/aa/Android/geosets_assets_{scene.lower()}_hard.bundle'
    with C.extracted(member) as (path,):
        if path is None:
            print(scene, 'no bundle'); return
        env = UnityPy.load(path)
        g = None
        for o in env.objects:
            if o.type.name == 'MonoBehaviour':
                try:
                    if o.read().m_Script.read().m_ClassName == 'GeoSet':
                        g = o.read_typetree()
                except Exception:
                    pass
        out = {}
        subs = {0: ([], [], []), 1: ([], [], [])}
        base = {0: 0, 1: 0}
        for sl in g['chunkSlices']:
            if not sl['verts']:
                continue
            v = np.array([v3(p) for p in sl['verts']], np.float64); v[:, 2] += 16 * sl['z']
            col = sl.get('colors') or []
            cols = np.array([(c['r'], c['g'], c['b'], c['a']) if isinstance(c, dict) else c for c in col], np.float64) if col else None
            idx = np.array(sl['tris'], np.int64)
            s = 0
            for k, n in enumerate(sl['meshSizes']):
                k2 = min(k, 1)
                t = idx[s:s + n].reshape(-1, 3); s += n
                if not len(t):
                    continue
                used = np.unique(t)
                remap = np.full(len(v), -1, np.int64); remap[used] = np.arange(len(used)) + base[k2]
                subs[k2][0].append(v[used]); subs[k2][1].append(remap[t])
                subs[k2][2].append(cols[used] if cols is not None and len(cols) == len(v) else np.zeros((len(used), 4)))
                base[k2] += len(used)
        for k in (0, 1):
            V = np.concatenate(subs[k][0]) if subs[k][0] else np.zeros((0, 3))
            out[f'vis{k}_v'] = np.round(V * 2).astype(np.int16)
            out[f'vis{k}_t'] = (np.concatenate(subs[k][1]) if subs[k][1] else np.zeros((0, 3))).astype(np.int32)
            Cc = np.concatenate(subs[k][2]) if subs[k][2] else np.zeros((0, 4))
            out[f'vis{k}_c'] = np.clip(np.round(Cc * 255 if Cc.size and Cc.max() <= 1.0 else Cc), 0, 255).astype(np.uint8)
        cv, ct, cb = [], [], 0
        for ch in g['chunkData']:
            if not ch['verts']:
                continue
            v = np.array([v3(p) for p in ch['verts']], np.float64) + np.array(v3(ch['id'])) * 16
            t = np.array(ch['tris'], np.int64).reshape(-1, 3)
            cv.append(v); ct.append(t + cb); cb += len(v)
        out['col_v'] = np.round(np.concatenate(cv) * 2).astype(np.int16) if cv else np.zeros((0, 3), np.int16)
        out['col_t'] = (np.concatenate(ct) if ct else np.zeros((0, 3))).astype(np.int32)
        d = C.level_dir(scene)
        np.savez_compressed(d / 'world.npz', **out)
        objs = {o.path_id: o for o in env.objects}
        pcache, mcache = {}, {}
        props = []
        for kind in ('staticProps', 'dynamicProps'):
            for p in g[kind]:
                pid = p['prefab']['m_PathID']
                r = p['point']['rotation']
                pos, rot, sc = v3(p['point']['position']), (r['x'], r['y'], r['z'], r['w']), v3(p['scale'])
                M = C.trs(pos, rot, sc)
                name, parts, colliders = ('?', [], [])
                if pid in objs:
                    try:
                        name, parts, colliders = prefab_parts(objs[pid].read(), pcache, mcache)
                    except Exception as e:
                        name = f'?{type(e).__name__}'
                lo, hi = world_aabb(parts, M)
                props.append(dict(kind=kind[:-5], prefab=name, pos=C.rnd(list(pos)), rot=C.rnd(list(rot), 5), scale=C.rnd(list(sc)),
                                  aabb=[C.rnd(lo, 3), C.rnd(hi, 3)] if lo else None,
                                  parts=[dict(part=q['part'], mesh=q['mesh'], m=C.rnd((M @ np.array(q['m'])).ravel().tolist(), 5))
                                         for q in parts if q['representative']],
                                  colliders=[dict(part=c['part'], center=c['center'], size=c['size'],
                                                  m=C.rnd((M @ np.array(c['m'])).ravel().tolist(), 5)) for c in colliders]))
        C.dump(dict(scene=scene, frame='level frame (metres; x right, y up, z along route; player z = 3 t)',
                    props=props), d / 'geoset_props.json')
        cubes = g.get('decoratorCubes', [])
        np.savez_compressed(d / 'cubes.npz', rest=np.array([v3(q['restPoint']) for q in cubes], np.float32).reshape(-1, 3),
                            moveScale=np.array([q['moveScale'] for q in cubes], np.float32),
                            phase=np.array([q['phase'] for q in cubes], np.float32))
        print(scene, 'vis', len(out['vis0_t']) + len(out['vis1_t']), 'col', len(out['col_t']), 'props', len(props),
              'cubes', len(cubes), 'colors', int(out['vis0_c'].any()), flush=True)


def main(scenes=None):
    for s in (scenes or C.LEVELS):
        one(s)


if __name__ == '__main__':
    main(sys.argv[1:])
