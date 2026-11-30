#!/usr/bin/env python3
"""pw_meshpatch.py - read / replace a Mesh inside Pistol Whip's data.unity3d (Unity 2022.3, UnityFS) and
splice the result back into a COPY of the OBB.  Works on local files only; never touches a device.

Needs: UnityPy 1.25, numpy.   All commands take the big data.unity3d taken from the user's own OBB.

  info    <bundle> <pathID> [--file sharedassets1.assets]
  export  <bundle> <pathID> <out.obj>                       (mesh space, raw Unity coords, no handedness flip)
  scale   <bundle> <pathID> <factor> <out.unity3d>          (round-trip test: scales positions about origin)
  replace <bundle> <pathID> <in.obj> <out.unity3d> [--bone N | --bone-map grp=N,grp=N,default=N]
          [--no-flip] [--uv-default U,V]
          OBJ: Y up, barrel/forward = +Z in Unity mesh space. By default X is negated and winding reversed
          (what Unity's importer does for right-handed OBJ files); --no-flip keeps raw coords.
          Keeps the original vertex-channel layout (so the same shader/material keeps working), rigid 1-bone
          skinning for meshes whose BlendIndices channel has dimension 1 (all guns).
  verify  <orig bundle> <new bundle>                        (every object hashed; lists objects that differ)
  obb     <orig.obb> <new data.unity3d> <out.obb>           (byte-level splice, entry stays STORED, CRC fixed)
"""
import sys, os, struct, time, hashlib, zlib, argparse
import math
from fractions import Fraction
import numpy as np

FMT = {0: ('<f4', 4), 1: ('<f2', 2), 2: ('u1', 1), 3: ('i1', 1), 4: ('<u2', 2), 5: ('<i2', 2), 6: ('u1', 1), 7: ('i1', 1),
       8: ('<u2', 2), 9: ('<i2', 2), 10: ('<u4', 4), 11: ('<i4', 4)}
CH = ['pos', 'normal', 'tangent', 'color', 'uv0', 'uv1', 'uv2', 'uv3', 'uv4', 'uv5', 'uv6', 'uv7', 'bw', 'bi']


def load(p):
    import UnityPy
    env = UnityPy.load(p)
    return env, list(env.files.values())[0]


def layout(vd, n=None):
    """Unity vertex buffer: streams stored one after another, each stream start aligned to 16 bytes;
    inside a stream vertices are interleaved with stride = sum of channel sizes rounded up to 4."""
    n = vd['m_VertexCount'] if n is None else n
    strides = {}
    for c in vd['m_Channels']:
        d = c['dimension'] & 0xF
        if d:
            strides[c['stream']] = max(strides.get(c['stream'], 0), c['offset'] + FMT[c['format']][1] * d)
    offs, o = {}, 0
    for s in sorted(strides):
        strides[s] = (strides[s] + 3) // 4 * 4
        o = (o + 15) // 16 * 16
        offs[s] = o
        o += strides[s] * n
    return strides, offs, o


def decode(d):
    vd = d['m_VertexData']; n = vd['m_VertexCount']; raw = bytes(vd['m_DataSize'])
    strides, offs, _ = layout(vd); out = {}
    for i, c in enumerate(vd['m_Channels']):
        dim = c['dimension'] & 0xF
        if dim:
            dt, sz = FMT[c['format']]
            out[CH[i]] = np.ndarray((n, dim), dtype=dt, buffer=raw, offset=offs[c['stream']] + c['offset'],
                                    strides=(strides[c['stream']], sz)).copy()
    out['idx'] = np.frombuffer(bytes(d['m_IndexBuffer']), dtype='<u2' if d['m_IndexFormat'] == 0 else '<u4')
    return out


def encode(d, arrs):
    """write arrays back using the mesh's existing channel table (formats/streams unchanged)."""
    vd = d['m_VertexData']; n = len(arrs['pos']); vd['m_VertexCount'] = n
    strides, offs, total = layout(vd, n)
    buf = bytearray(total)
    for i, c in enumerate(vd['m_Channels']):
        dim = c['dimension'] & 0xF
        if dim:
            dt, sz = FMT[c['format']]
            v = np.ndarray((n, dim), dtype=dt, buffer=buf, offset=offs[c['stream']] + c['offset'],
                           strides=(strides[c['stream']], sz))
            v[:] = arrs[CH[i]]
    vd['m_DataSize'] = bytes(buf)


# How far a regenerated mesh's float data may be from the written one and still be "the same mesh" in verify: an absolute
# 1e-6 plus two units in the last place of the channel's own type. The noise this absorbs is rounding that depends on
# the CPU and the math libraries (measured on Windows x64 against macOS: at most 6.6e-16, in normal and tangent
# components that are zero in exact arithmetic); a real difference (a vertex moved by 0.1 mm is 1e-4) is far above it.
MESH_ATOL = 1e-6
# Two normal components this close (as float32 unit vectors) are a tie: the face's UV projection may go either way.
TIE = 1e-6


def _float_close(a, b):
    """-> (worst absolute difference, all within tolerance) for two float arrays of one type."""
    a = np.asarray(a); b = np.asarray(b)
    x = a.astype('f8'); y = b.astype('f8')
    same = (x == y) | (np.isnan(x) & np.isnan(y))          # equal values, infinities included, and NaN against NaN
    with np.errstate(invalid='ignore'):
        diff = np.where(same, 0.0, np.abs(x - y))
    allowed = MESH_ATOL + 2 * np.spacing(np.abs(a).astype(a.dtype)).astype('f8')
    worst = float(np.nanmax(diff)) if diff.size else 0.0
    with np.errstate(invalid='ignore'):
        ok = np.all(same | (diff <= allowed))
    return worst, bool(ok)


def _tree_close(a, b, path=''):
    """Compare two mesh typetrees: numbers within tolerance, everything else exactly. -> (worst, problem or '')."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return 0.0, '%s: fields %s' % (path or 'mesh', sorted(set(a) ^ set(b)))
        worst = 0.0
        for k in a:
            w, why = _tree_close(a[k], b[k], path + '.' + str(k))
            worst = max(worst, w)
            if why:
                return worst, why
        return worst, ''
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return 0.0, '%s: %d items, %d expected' % (path, len(a), len(b))
        worst = 0.0
        for i, (x, y) in enumerate(zip(a, b)):
            w, why = _tree_close(x, y, '%s[%d]' % (path, i))
            worst = max(worst, w)
            if why:
                return worst, why
        return worst, ''
    if isinstance(a, (bool, np.bool_)) or isinstance(b, (bool, np.bool_)):
        return 0.0, ('' if a == b else '%s: %r, %r expected' % (path, a, b))
    if isinstance(a, (float, np.floating)) or isinstance(b, (float, np.floating)):
        # A mesh's float fields are stored as float32: compare what would be written.
        w, ok = _float_close(np.float32(a), np.float32(b))
        return w, ('' if ok else '%s: %r, %r expected' % (path, a, b))
    if isinstance(a, (bytes, bytearray, memoryview)) or isinstance(b, (bytes, bytearray, memoryview)):
        return 0.0, ('' if bytes(a) == bytes(b) else '%s: bytes differ' % path)
    return 0.0, ('' if a == b else '%s: %r, %r expected' % (path, a, b))


def mesh_close(written, expected):
    """Is the mesh typetree `written` (as read back from the built file) the mesh `expected` (regenerated in verify)?

    Everything that is not float vertex data must be identical: the name, the counts, the channel table, the submeshes,
    the index buffer, every integer channel (bone indices). Float channels and float fields (positions, normals,
    tangents, uvs, weights, bind poses, bounds) may differ by rounding noise within MESH_ATOL. -> (worst, problem or '').
    The noise exists because a build regenerates its meshes from numbers: macOS and Windows round a few operations
    differently, so a build made on Windows is not byte for byte the one made on a Mac; this is what says it is the same."""
    def body(d):
        d = dict(d); vd = dict(d['m_VertexData']); vd['m_DataSize'] = len(bytes(vd['m_DataSize'])); d['m_VertexData'] = vd
        return d
    worst, why = _tree_close(body(written), body(expected))
    if why:
        return worst, why
    a, b = decode(written), decode(expected)
    if set(a) != set(b):
        return worst, 'channels %s' % sorted(set(a) ^ set(b))
    # A flat-shaded face takes its UVs by projecting onto the plane of its normal's largest component. When two components
    # are equal in exact arithmetic (a 45-degree face) either projection is that rule, and which one rounding picks
    # differs between computers: the build writes the kit's own enemies from their pack data, verify regenerates them from
    # the model code, and on Windows the two may pick differently. On those vertices only, the uv and the tangent (which
    # follows the uv) may be either; positions, normals and everything else must still match.
    either = np.zeros(len(a['pos']) if 'pos' in a else 0, bool)
    if 'normal' in a and 'normal' in b and a['normal'].shape == b['normal'].shape and _float_close(a['normal'], b['normal'])[1]:
        top = np.sort(np.abs(a['normal'].astype('f8')), axis=1)
        either = top[:, -1] - top[:, -2] <= TIE
    for name in sorted(a):
        x, y = a[name], b[name]
        if x.shape != y.shape or x.dtype != y.dtype:
            return worst, '%s: shape %s %s, %s %s expected' % (name, x.shape, x.dtype, y.shape, y.dtype)
        if x.dtype.kind == 'f':
            if name in ('uv0', 'tangent') and either.any():
                keep = ~either
                if not np.isfinite(x[either]).all():
                    return worst, '%s is not a number on a vertex' % name
                x, y = x[keep], y[keep]
            w, ok = _float_close(x, y)
            worst = max(worst, w)
            if not ok:
                i = int(np.argmax(np.abs(x.astype('f8') - y.astype('f8')).reshape(-1)))
                return worst, '%s differs by %.3g (element %d: %r, %r expected)' % (name, w, i, x.reshape(-1)[i], y.reshape(-1)[i])
        elif not np.array_equal(x, y):
            return worst, '%s differs (integers must be identical)' % name
    return worst, ''


def bindposes(d):
    return [np.array([[m['e%d%d' % (r, c)] for c in range(4)] for r in range(4)]) for m in d['m_BindPose']]


def v3(a): return {'x': float(a[0]), 'y': float(a[1]), 'z': float(a[2])}


def aabb(P):
    mn, mx = P.min(0), P.max(0)
    return {'m_Center': v3((mn + mx) / 2), 'm_Extent': v3((mx - mn) / 2)}


def fix_bounds(bf, fname, pid, d, arrs):
    """recompute mesh AABB, submesh AABBs, per-bone AABBs and the m_AABB of every SkinnedMeshRenderer using it."""
    P = arrs['pos'].astype('f8'); idx = arrs['idx']
    d['m_LocalAABB'] = aabb(P)
    for sm in d['m_SubMeshes']:
        w = 2 if d['m_IndexFormat'] == 0 else 4
        used = idx[sm['firstByte'] // w: sm['firstByte'] // w + sm['indexCount']] + sm['baseVertex']
        sm['firstVertex'] = int(used.min()); sm['vertexCount'] = int(used.max() - used.min() + 1)
        sm['localAABB'] = aabb(P[used])
    bps = bindposes(d)
    if bps:
        bi = arrs['bi']; bw = arrs.get('bw')
        for b, bp in enumerate(bps):
            mask = (bi == b) if bw is None else ((bi == b) & (bw > 0))
            sel = mask.any(1)
            if sel.any():
                Q = (bp[:3, :3] @ P[sel].T).T + bp[:3, 3]
                d['m_BonesAABB'][b] = {'m_Min': v3(Q.min(0)), 'm_Max': v3(Q.max(0))}
            else:
                d['m_BonesAABB'][b] = {'m_Min': v3([np.inf] * 3), 'm_Max': v3([-np.inf] * 3)}
    n = 0
    for fn, f in bf.files.items():
        if not hasattr(f, 'objects'): continue
        ext = [e.path.split('/')[-1] for e in f.externals]
        for o in f.objects.values():
            if o.type.name != 'SkinnedMeshRenderer': continue
            s = o.read_typetree(); m = s['m_Mesh']
            tgt = fn if m['m_FileID'] == 0 else ext[m['m_FileID'] - 1]
            if tgt != fname or m['m_PathID'] != pid: continue
            # m_AABB is expressed in root-bone space
            root = None
            for i, b in enumerate(s['m_Bones']):
                if b['m_PathID'] == s['m_RootBone']['m_PathID'] and b['m_FileID'] == s['m_RootBone']['m_FileID']: root = i
            if root is not None and bps:
                bp = bps[root]; Q = (bp[:3, :3] @ P.T).T + bp[:3, 3]
            else:
                Q = P
            s['m_AABB'] = aabb(Q); o.save_typetree(s); n += 1
    return n


def describe(d, a):
    vd = d['m_VertexData']; strides, offs, total = layout(vd)
    print('name', d['m_Name'], '| verts', vd['m_VertexCount'], '| tris', len(a['idx']) // 3, '| submeshes',
          [(s['indexCount'], s['topology']) for s in d['m_SubMeshes']], '| idxfmt', 'u16' if d['m_IndexFormat'] == 0 else 'u32')
    print('channels', [(CH[i], 'stream%d' % c['stream'], 'off%d' % c['offset'], FMT[c['format']][0], c['dimension'])
                       for i, c in enumerate(vd['m_Channels']) if c['dimension']])
    print('stream strides', strides, 'stream offsets', offs, 'buffer bytes', len(bytes(vd['m_DataSize'])), '(computed %d)' % total)
    print('pos min', a['pos'].min(0), 'max', a['pos'].max(0), '| bindposes', len(d['m_BindPose']), '| blendshapes',
          len(d['m_Shapes']['channels']), '| readable', d['m_IsReadable'], '| compression', d['m_MeshCompression'],
          '| streamData', d['m_StreamData']['size'])


def read_obj(path, flip=True):
    V, VT, VN, faces, grp = [], [], [], [], 'default'
    for line in open(path):
        t = line.split()
        if not t: continue
        if t[0] == 'v': V.append([float(x) for x in t[1:4]])
        elif t[0] == 'vt': VT.append([float(x) for x in t[1:3]])
        elif t[0] == 'vn': VN.append([float(x) for x in t[1:4]])
        elif t[0] in ('g', 'o'): grp = t[1] if len(t) > 1 else 'default'
        elif t[0] == 'f':
            c = []
            for w in t[1:]:
                p = (w.split('/') + ['', ''])[:3]
                c.append((int(p[0]) - 1 if int(p[0]) > 0 else len(V) + int(p[0]),
                          (int(p[1]) - 1) if p[1] else -1, (int(p[2]) - 1) if p[2] else -1))
            for k in range(1, len(c) - 1): faces.append((grp, c[0], c[k], c[k + 1]))
    V = np.array(V, 'f8'); VT = np.array(VT, 'f8').reshape(-1, 2); VN = np.array(VN, 'f8').reshape(-1, 3)
    key, P, N, UV, G, I = {}, [], [], [], [], []
    for g, *tri in faces:
        fn = np.cross(V[tri[1][0]] - V[tri[0][0]], V[tri[2][0]] - V[tri[0][0]]); fn /= (np.linalg.norm(fn) or 1)
        for c in tri:
            k = (g,) + c + (() if c[2] >= 0 else tuple(np.round(fn, 4)))
            if k not in key:
                key[k] = len(P); P.append(V[c[0]]); N.append(VN[c[2]] if c[2] >= 0 else fn)
                UV.append(VT[c[1]] if c[1] >= 0 else [np.nan, np.nan]); G.append(g)
            I.append(key[k])
    P = np.array(P); N = np.array(N); UV = np.array(UV); I = np.array(I).reshape(-1, 3)
    if flip:
        P[:, 0] *= -1; N[:, 0] *= -1; I = I[:, ::-1]
    else:
        pass
    return P, N, UV, I, G


def _dot3(a, b):
    """a . b of two 3-vectors as plain IEEE double arithmetic, left to right, never fused: the same bits on every
    computer. `a @ b` goes through the BLAS dot kernel, which rounds differently from one platform to the next (and
    on x64 OpenBLAS even with the arrays' alignment); the tangents of near-perpendicular vectors are cancellation
    noise around 1e-17 that float32 keeps, so that changed the bytes of a build. On macOS (Accelerate) `a @ b` is
    exactly this sum for every input tried, so the reference builds are unchanged."""
    return (float(a[0]) * float(b[0]) + float(a[1]) * float(b[1])) + float(a[2]) * float(b[2])


def _norm3(a):
    return math.sqrt(_dot3(a, a))


def _fma(a, b, c):
    """a * b + c rounded once (IEEE fused multiply-add), exactly, in plain Python: the same bits everywhere."""
    exact = Fraction(a) * Fraction(b) + Fraction(c)
    if exact == 0:
        return -0.0 if math.copysign(1.0, a * b) < 0 and math.copysign(1.0, c) < 0 else 0.0
    return float(exact)


def matvec(M, v):
    """M @ v for a 3x3 (or 4x4) matrix and a vector, row by row as plain left-to-right sums, never fused: on macOS
    that is exactly what `@` gives for a matrix times a vector."""
    M = np.asarray(M, dtype=float); v = [float(x) for x in np.asarray(v, dtype=float)]
    out = np.empty(M.shape[0])
    for i in range(M.shape[0]):
        acc = float(M[i, 0]) * v[0]
        for k in range(1, len(v)):
            acc = acc + float(M[i, k]) * v[k]
        out[i] = acc
    return out


def matmul(A, B):
    """A @ B for the small matrices of a build (bind poses, a piece's corners), as the same numbers on every computer.
    `@` goes through the BLAS, whose arithmetic differs by platform: on macOS (Accelerate) a product of rows by a 3x3
    (or a translation by a bind pose) gives each element as the fused chain fma(a[k], b[k], ... fma(a[1], b[1],
    a[0] * b[0])), which this reproduces exactly (tested for those shapes; a general 4x4 product is not the same
    chain), so the reference builds are unchanged; on Windows `@` rounded differently and the meshes differed."""
    A = np.asarray(A, dtype=float); B = np.asarray(B, dtype=float)
    if B.ndim == 1:
        return matvec(A, B)
    vector = False
    B2 = B[:, None] if vector else B
    out = np.empty((A.shape[0], B2.shape[1]))
    for i in range(A.shape[0]):
        row = [float(x) for x in A[i]]
        for j in range(B2.shape[1]):
            col = [float(x) for x in B2[:, j]]
            acc = row[0] * col[0]
            for k in range(1, len(row)):
                acc = _fma(row[k], col[k], acc)
            out[i, j] = acc
    return out[:, 0] if vector else out


def tangents(P, N, UV, I):
    T = np.zeros((len(P), 3))
    uv = np.nan_to_num(UV)
    for a, b, c in I:
        e1, e2 = P[b] - P[a], P[c] - P[a]; d1, d2 = uv[b] - uv[a], uv[c] - uv[a]
        det = d1[0] * d2[1] - d2[0] * d1[1]
        if abs(det) > 1e-12:
            t = (e1 * d2[1] - e2 * d1[1]) / det
            T[a] += t; T[b] += t; T[c] += t
    out = np.zeros((len(P), 4)); out[:, 3] = -1
    for i in range(len(P)):
        t = T[i] - N[i] * _dot3(N[i], T[i])
        if _norm3(t) < 1e-9:
            t = np.cross(N[i], [0, 1, 0] if abs(N[i][1]) < 0.9 else [1, 0, 0])
        out[i, :3] = t / _norm3(t)
    return out


def cmd_info(a):
    env, bf = load(a.bundle); d = bf.files[a.file].objects[a.pid].read_typetree(); describe(d, decode(d))
    for i, bp in enumerate(bindposes(d)): print(' bindpose', i, 'scale', np.round(np.linalg.norm(bp[:3, :3], axis=0), 4), 'T', np.round(bp[:3, 3], 4))


def cmd_export(a):
    env, bf = load(a.bundle); d = bf.files[a.file].objects[a.pid].read_typetree(); m = decode(d)
    with open(a.out, 'w') as f:
        for p in m['pos']: f.write('v %.6f %.6f %.6f\n' % tuple(p))
        if 'uv0' in m:
            for u in m['uv0'].astype('f8'): f.write('vt %.6f %.6f\n' % tuple(u[:2]))
        for n in m['normal']: f.write('vn %.6f %.6f %.6f\n' % tuple(n))
        w = 2 if d['m_IndexFormat'] == 0 else 4
        for k, sm in enumerate(d['m_SubMeshes']):
            f.write('g submesh%d\n' % k)
            tri = m['idx'][sm['firstByte'] // w: sm['firstByte'] // w + sm['indexCount']].reshape(-1, 3) + sm['baseVertex'] + 1
            for t in tri: f.write('f %d/%d/%d %d/%d/%d %d/%d/%d\n' % tuple(np.repeat(t, 3)))
    print('wrote', a.out)


def save(bf, out):
    # UnityPy re-serialises every SerializedFile (objects re-ordered by pathID) even when untouched; keep the
    # untouched ones byte-identical by handing back their original bytes.
    for fn, f in bf.files.items():
        if hasattr(f, 'objects') and not getattr(f, 'is_changed', False):
            f.save = (lambda packer=None, r=f.reader: bytes(r.bytes))
            print('  keeping', fn, 'verbatim')
    t = time.time(); data = bf.save(packer='original'); open(out, 'wb').write(data)
    print('saved %s  %d bytes  %.1fs' % (out, len(data), time.time() - t))


def cmd_scale(a):
    env, bf = load(a.bundle); o = bf.files[a.file].objects[a.pid]; d = o.read_typetree(); m = decode(d)
    describe(d, m); m['pos'] = (m['pos'] * np.float32(a.factor)).astype('f4'); encode(d, m)
    print('SMRs updated:', fix_bounds(bf, a.file, a.pid, d, m)); o.save_typetree(d); save(bf, a.out)


def cmd_replace(a):
    env, bf = load(a.bundle); o = bf.files[a.file].objects[a.pid]; d = o.read_typetree(); old = decode(d)
    describe(d, old)
    P, N, UV, I, G = read_obj(a.obj, flip=not a.no_flip)
    assert len(P) < 65536 and d['m_IndexFormat'] == 0, 'keep it under 65k vertices (u16 indices)'
    ud = [float(x) for x in a.uv_default.split(',')]
    UV = np.where(np.isnan(UV), np.array(ud), UV)
    arrs = dict(pos=P.astype('f4'), normal=N.astype('f4'), tangent=tangents(P, N, UV, I).astype('f4'), uv0=UV)
    for k in ('uv1', 'uv2', 'uv3'):
        if k in old: arrs[k] = np.tile(old[k][:1].astype('f8'), (len(P), 1))
    if 'color' in old: arrs['color'] = np.tile(old['color'][:1], (len(P), 1))
    if 'bi' in old:
        assert old['bi'].shape[1] == 1 and 'bw' not in old, 'this command only does rigid 1-bone meshes (guns); enemies need real weights'
        bm = dict(x.split('=') for x in a.bone_map.split(',')) if a.bone_map else {}
        default = int(bm.get('default', a.bone))
        arrs['bi'] = np.array([[int(bm.get(g, default))] for g in G], '<u4')
        assert arrs['bi'].max() < len(d['m_BindPose'])
    idx = I.reshape(-1).astype('<u2'); arrs['idx'] = idx
    encode(d, arrs); d['m_IndexBuffer'] = idx.tobytes()
    sm = d['m_SubMeshes'][0]; sm.update(firstByte=0, indexCount=len(idx), topology=0, baseVertex=0)
    d['m_SubMeshes'] = [sm] + [dict(s, firstByte=0, indexCount=0, firstVertex=0, vertexCount=0) for s in d['m_SubMeshes'][1:]]
    for s in d['m_SubMeshes'][1:]: s['localAABB'] = aabb(P[:1])
    d['m_SubMeshes'] = d['m_SubMeshes'][:1] + d['m_SubMeshes'][1:]
    sub0 = d['m_SubMeshes'][0]; rest = d['m_SubMeshes'][1:]; d['m_SubMeshes'] = [sub0]
    print('SMRs updated:', fix_bounds(bf, a.file, a.pid, d, arrs)); d['m_SubMeshes'] = [sub0] + rest
    o.save_typetree(d); print('new mesh: %d verts %d tris' % (len(P), len(I))); save(bf, a.out)


def hashes(p):
    env, bf = load(p); H = {}
    for fn, f in bf.files.items():
        if hasattr(f, 'objects'):
            for pid, o in f.objects.items(): H[(fn, pid)] = (o.type.name, hashlib.md5(o.get_raw_data()).digest(), o.byte_size)
        else:
            H[(fn, None)] = ('resS', hashlib.md5(bytes(f.bytes)).digest(), len(f.bytes))
    return H, bf


def cmd_verify(a):
    t = time.time(); A, _ = hashes(a.orig); B, bf = hashes(a.new)
    print('objects orig %d new %d missing %d extra %d' % (len(A), len(B), len(set(A) - set(B)), len(set(B) - set(A))))
    for k in A:
        if k in B and A[k] != B[k]: print('  CHANGED', k, A[k][0], 'size', A[k][2], '->', B[k][2])
    err = n = 0
    for fn, f in bf.files.items():
        if hasattr(f, 'objects'):
            for o in f.objects.values():
                if o.type.name in ('Mesh', 'SkinnedMeshRenderer', 'MeshFilter', 'GameObject', 'Transform', 'Material'):
                    n += 1
                    try: o.read_typetree()
                    except Exception: err += 1
    print('typetree parse of %d objects in new file: %d errors   (%.1fs)' % (n, err, time.time() - t))


def cmd_obb(a):
    NAME = b'assets/bin/Data/data.unity3d'
    src = open(a.obb, 'rb'); size = os.path.getsize(a.obb)
    src.seek(size - 22); eocd = src.read(22); assert eocd[:4] == b'PK\x05\x06', 'zip comment/zip64 not supported'
    n, cdsize, cdoff = struct.unpack('<HII', eocd[10:20])
    src.seek(cdoff); cd = src.read(cdsize); ents = []; p = 0
    for _ in range(n):
        assert cd[p:p + 4] == b'PK\x01\x02'
        nl, el, cl = struct.unpack('<HHH', cd[p + 28:p + 34]); rec = bytearray(cd[p:p + 46 + nl + el + cl])
        ents.append(rec); p += len(rec)
    off = lambda r: struct.unpack('<I', r[42:46])[0]
    tgt = [r for r in ents if bytes(r[46:46 + struct.unpack('<H', r[28:30])[0]]) == NAME][0]
    method, = struct.unpack('<H', tgt[10:12]); flags, = struct.unpack('<H', tgt[8:10])
    assert method == 0 and not flags & 8, 'expected a STORED entry without data descriptor'
    t_off = off(tgt); nxt = min([off(r) for r in ents if off(r) > t_off] + [cdoff])
    src.seek(t_off); lh = bytearray(src.read(30)); nl, el = struct.unpack('<HH', lh[26:30]); tail = src.read(nl + el)
    new = open(a.data, 'rb'); nsize = os.path.getsize(a.data); crc = 0
    while True:
        b = new.read(1 << 24)
        if not b: break
        crc = zlib.crc32(b, crc)
    assert nsize < 0xFFFFFFFF
    lh[14:26] = struct.pack('<III', crc, nsize, nsize); tgt[16:28] = struct.pack('<III', crc, nsize, nsize)
    delta = (t_off + 30 + nl + el + nsize) - nxt
    with open(a.out, 'wb') as out:
        def copy(f, start, length):
            f.seek(start)
            while length:
                b = f.read(min(length, 1 << 24)); out.write(b); length -= len(b)
        copy(src, 0, t_off); out.write(lh); out.write(tail); copy(new, 0, nsize); copy(src, nxt, cdoff - nxt)
        for r in ents:
            if off(r) > t_off: r[42:46] = struct.pack('<I', off(r) + delta)
        newcd = b''.join(bytes(r) for r in ents)
        out.write(newcd); out.write(eocd[:12] + struct.pack('<II', len(newcd), cdoff + delta) + eocd[20:])
    print('wrote %s (%d bytes, delta %+d), data.unity3d crc %08x size %d' % (a.out, os.path.getsize(a.out), delta, crc, nsize))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    def common(p, pid=True):
        p.add_argument('bundle')
        if pid: p.add_argument('pid', type=int)
        p.add_argument('--file', default='sharedassets1.assets')
    common(sp.add_parser('info'))
    p = sp.add_parser('export'); common(p); p.add_argument('out')
    p = sp.add_parser('scale'); common(p); p.add_argument('factor', type=float); p.add_argument('out')
    p = sp.add_parser('replace'); common(p); p.add_argument('obj'); p.add_argument('out'); p.add_argument('--bone', type=int, default=0)
    p.add_argument('--bone-map', default=''); p.add_argument('--no-flip', action='store_true'); p.add_argument('--uv-default', default='0,1')
    p = sp.add_parser('verify'); p.add_argument('orig'); p.add_argument('new')
    p = sp.add_parser('obb'); p.add_argument('obb'); p.add_argument('data'); p.add_argument('out')
    a = ap.parse_args(); globals()['cmd_' + a.cmd](a)
