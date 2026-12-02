"""Decode the built-in levels' worlds (GeoSets) from the player's own game file into small occupancy grids.

    .venv/bin/python -I tools/official_study/geosets.py OBB STUDY/layout/geo --scenes TheFall,Shred --diff both

OBB is the player's own main.2105.com.cloudheadgames.pistolwhip.obb (1.6.0.2), read only; each scene's bundle is
copied to a temporary folder and deleted after reading. The output is game-derived and stays in the study folder
outside the repository (tools/official_study/layout_study.py reads it). Needs the mod kit's .venv (UnityPy).

A GeoSet (one per scene and difficulty, in assets/aa/Android/geosets_assets_<scene>[_easy|_hard].bundle)
is the same structure the custom-level .pw_geo carries: chunkSize 32 voxels at scale 0.5 m (16 m chunks),
chunkSlices (visible mesh per 16 m slice along z; x, y absolute, z relative to slice*16; two submeshes),
chunkData (collider mesh per 16 m cube chunk id x,y,z), staticProps/dynamicProps (prefab instances),
decoratorCubes (floating cubes, restPoint in world space).

Writes OUTDIR/<Scene>_<Diff>.npz:
  vis   uint8 [z, y, x] surface occupancy of the visible mesh, 0.5 m cells; bit 1 submesh 0, bit 2 submesh 1
  col   uint8 [z, y, x] collider-mesh surface occupancy
  prop  uint8 [z, y, x] prop bounding boxes (filled)
  far   float16 [z1m, x1m] top of visible geometry per 1 m column over |x| <= 48 (-99 none)
  meta  json: origin, cell, prop list (name, pos, rot, scale), cube count/positions summary
The grid covers x -16..16, y -6..26, z -16..L+32 m.
"""
import json, math, os, subprocess, sys, tempfile, zipfile
import numpy as np
import UnityPy

CELL = 0.5
X0, X1 = -16.0, 16.0
Y0, Y1 = -6.0, 26.0
FARX = 48


def tri_samples(tris, step=0.2):
    """Points on triangles (n,3,3) no further than ~step apart."""
    out = []
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    longest = np.max(np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1),
                               np.linalg.norm(a - c, axis=1)]), axis=0)
    k = np.clip(np.ceil(longest / step).astype(int), 1, 400)
    for n in np.unique(k):
        sel = k == n
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
        keep = (i + j) <= n
        u = (i[keep] / n)[None, :, None]
        v = (j[keep] / n)[None, :, None]
        A, B, C = a[sel][:, None], b[sel][:, None], c[sel][:, None]
        out.append((A + (B - A) * u + (C - A) * v).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


def mark(grid, pts, z0, bit=1):
    ix = np.floor((pts[:, 0] - X0) / CELL).astype(int)
    iy = np.floor((pts[:, 1] - Y0) / CELL).astype(int)
    iz = np.floor((pts[:, 2] - z0) / CELL).astype(int)
    ok = (ix >= 0) & (ix < grid.shape[2]) & (iy >= 0) & (iy < grid.shape[1]) & (iz >= 0) & (iz < grid.shape[0])
    grid[iz[ok], iy[ok], ix[ok]] |= bit


def quat_m(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def trs(pos, rot, scale):
    m = np.eye(4)
    m[:3, :3] = quat_m(rot) * np.asarray(scale)[None, :]
    m[:3, 3] = pos
    return m


def v3(d):
    if isinstance(d, dict):
        return (d['x'], d['y'], d['z'])
    return (d.x, d.y, d.z)


def _tr_m(tr):
    r = tr.m_LocalRotation
    return trs(v3(tr.m_LocalPosition), (r.x, r.y, r.z, r.w), v3(tr.m_LocalScale))


def prefab_boxes(objs, go_pid, cache):
    """(name, [(part name, 8 corners in prefab-root space)]) of every mesh under a prefab GameObject."""
    if go_pid in cache:
        return cache[go_pid]
    boxes = []

    def walk(go, m):
        mf = go.m_MeshFilter
        if mf is not None and go.m_Name != 'Colliders':
            try:
                mesh = mf.read().m_Mesh.read()
                aabb = mesh.m_LocalAABB
                c = np.array([aabb.m_Center.x, aabb.m_Center.y, aabb.m_Center.z])
                e = np.array([aabb.m_Extent.x, aabb.m_Extent.y, aabb.m_Extent.z])
                corners = np.array([[c[0] + sx * e[0], c[1] + sy * e[1], c[2] + sz * e[2]]
                                    for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
                boxes.append((go.m_Name, (np.c_[corners, np.ones(8)] @ m.T)[:, :3]))
            except Exception:
                pass
        tr = go.m_Transform.read()
        for child in tr.m_Children:
            ct = child.read()
            cgo = ct.m_GameObject.read()
            walk(cgo, m @ _tr_m(ct))
    go = objs[go_pid].read()
    walk(go, np.eye(4))
    cache[go_pid] = (go.m_Name, boxes)
    return cache[go_pid]


def decode(bundle, out_path):
    env = UnityPy.load(bundle)
    objs = {o.path_id: o for o in env.objects}
    geo = None
    for o in env.objects:
        if o.type.name == 'MonoBehaviour':
            try:
                if o.read().m_Script.read().m_ClassName == 'GeoSet':
                    geo = o.read_typetree()
            except Exception:
                pass
    if geo is None:
        raise SystemExit(f'no GeoSet in {bundle}')
    zmax = max(s['z'] for s in geo['chunkSlices']) * 16 + 16 if geo['chunkSlices'] else 0
    z0 = -16.0
    nz = int((zmax + 48 - z0) / CELL)
    shape = (nz, int((Y1 - Y0) / CELL), int((X1 - X0) / CELL))
    vis = np.zeros(shape, np.uint8)
    col = np.zeros(shape, np.uint8)
    prop = np.zeros(shape, np.uint8)
    nfz = int(zmax + 48 - z0)
    far = np.full((nfz, 2 * FARX + 1), -99.0, np.float32)
    tri_count = 0
    for sl in geo['chunkSlices']:
        if not sl['verts']:
            continue
        v = np.array([v3(p) for p in sl['verts']], np.float64)
        v[:, 2] += 16 * sl['z']
        idx = np.array(sl['tris'], np.int64)
        sizes = sl['meshSizes']
        start = 0
        for sub, size in enumerate(sizes):
            t = v[idx[start:start + size].reshape(-1, 3)]
            start += size
            if not len(t):
                continue
            tri_count += len(t)
            near = (t[:, :, 0].min(1) < X1 + 1) & (t[:, :, 0].max(1) > X0 - 1)
            pts = tri_samples(t[near])
            mark(vis, pts, z0, 1 << sub)
            # far skyline at 1 m
            pts2 = tri_samples(t, step=0.7)
            fx = np.round(pts2[:, 0]).astype(int) + FARX
            fz = np.floor(pts2[:, 2] - z0).astype(int)
            ok = (fx >= 0) & (fx <= 2 * FARX) & (fz >= 0) & (fz < nfz)
            np.maximum.at(far, (fz[ok], fx[ok]), pts2[ok, 1])
    for ch in geo['chunkData']:
        if not ch['verts']:
            continue
        cid = v3(ch['id'])
        if cid[0] * 16 > X1 + 1 or cid[0] * 16 + 16 < X0 - 1:
            continue
        v = np.array([v3(p) for p in ch['verts']], np.float64) + np.array(cid) * 16
        idx = np.array(ch['tris'], np.int64)
        t = v[idx.reshape(-1, 3)]
        if len(t):
            mark(col, tri_samples(t), z0, 1)
    cache = {}
    props = []
    for kind in ('staticProps', 'dynamicProps'):
        for p in geo[kind]:
            pid = p['prefab']['m_PathID']
            pos = v3(p['point']['position'])
            r = p['point']['rotation']
            rot = (r['x'], r['y'], r['z'], r['w'])
            sc = v3(p['scale'])
            name, boxes = ('?', [])
            if pid in objs:
                try:
                    name, boxes = prefab_boxes(objs, pid, cache)
                except Exception as e:
                    name = f'?{e.__class__.__name__}'
            m = trs(pos, rot, sc)
            lo = np.array([1e9] * 3); hi = -lo
            for _, corners in boxes:
                w = (np.c_[corners, np.ones(8)] @ m.T)[:, :3]
                lo = np.minimum(lo, w.min(0)); hi = np.maximum(hi, w.max(0))
                a = np.floor((w.min(0) - (X0, Y0, z0)) / CELL).astype(int)
                b = np.floor((w.max(0) - (X0, Y0, z0)) / CELL).astype(int)
                a = np.maximum(a, 0); b = np.minimum(b, np.array(shape[::-1]) - 1)
                if (a <= b).all():
                    prop[a[2]:b[2] + 1, a[1]:b[1] + 1, a[0]:b[0] + 1] = 1
            props.append({'kind': kind[:-5], 'name': name, 'pos': [round(x, 3) for x in pos],
                          'rot': [round(x, 4) for x in rot], 'scale': [round(x, 3) for x in sc],
                          'lo': [round(x, 2) for x in lo] if boxes else None,
                          'hi': [round(x, 2) for x in hi] if boxes else None})
    cubes = np.array([v3(q['restPoint']) for q in geo['decoratorCubes']], np.float32).reshape(-1, 3)
    meta = {'name': geo['m_Name'], 'chunkSize': v3(geo['chunkSize']), 'scale': geo['scale'], 'origin': [X0, Y0, z0],
            'cell': CELL, 'slices': len(geo['chunkSlices']), 'chunks': len(geo['chunkData']), 'triangles': tri_count,
            'zmax': zmax, 'props': props, 'far_origin': [-FARX, z0]}
    np.savez_compressed(out_path, vis=np.packbits(vis, axis=None) if False else vis, col=col, prop=prop,
                        far=far.astype(np.float16), cubes=cubes, meta=np.frombuffer(json.dumps(meta).encode(), np.uint8))
    return meta


def main():
    obb, out = sys.argv[1], sys.argv[2]
    scenes = None
    diffs = ['hard']
    for i, a in enumerate(sys.argv):
        if a == '--scenes':
            scenes = sys.argv[i + 1].split(',')
        if a == '--diff':
            diffs = {'hard': ['hard'], 'normal': ['normal'], 'both': ['hard', 'normal']}[sys.argv[i + 1]]
    os.makedirs(out, exist_ok=True)
    z = zipfile.ZipFile(obb)
    names = [n for n in z.namelist() if 'geosets_assets_' in n]
    tmp = tempfile.mkdtemp(dir=os.path.join(out, '..'))
    for scene in scenes:
        for diff in diffs:
            suffix = '_hard' if diff == 'hard' else ''
            member = f'assets/aa/Android/geosets_assets_{scene.lower()}{suffix}.bundle'
            if member not in names:
                print('missing', member); continue
            dst = os.path.join(out, f'{scene}_{diff.title()}.npz')
            if os.path.exists(dst):
                continue
            path = z.extract(member, tmp)
            try:
                meta = decode(path, dst)
                print(scene, diff, meta['slices'], meta['triangles'], len(meta['props']), flush=True)
            finally:
                os.remove(path)
    os.system(f'rm -rf "{tmp}"')


if __name__ == '__main__':
    main()
