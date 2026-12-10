"""Prefabs placed by LevelData (props, set pieces) and the obstacle sets' prefabs, from data.unity3d.

    .venv/bin/python -m gunkata study --only world

For every prefab GameObject named in prefab_refs.json (written by s2_leveldata.py) and every prefab of every obstacle
set, walks the prefab hierarchy and writes prefabs.json:
  parts       mesh parts: part (GameObject) name, mesh id in meshlib/, 4x4 matrix part->prefab root, LOD, whether it is
              the representative LOD and outside a 'Colliders' branch
  colliders   BoxColliders (centre, size, matrix)
  listeners   MonoBehaviours that name a Koreography event: GameObject path, script id, the event id and the other
              strings it holds (trigger / method names), and the objects it points at (type and name)
  animators   Animator components: GameObject path, controller, trigger -> state -> clip (from the controller's state
              machine: transitions whose condition is that parameter), and every clip's transform curves decoded from
              the Mecanim streamed/dense/constant clip data: keys (time, value) per animated path and attribute
  legacy      legacy Animation components and their clips (if any)
  particles   number of ParticleSystems (effects that a desk view cannot draw)
and obstacle_sets.json (each set's prefab slots resolved to prefab names and parts).
Curve attributes: 1 position (local, metres), 2 rotation quaternion, 3 scale, 4 Euler angles (degrees); bindings with
other attributes (material/script properties) are kept with their raw attribute hash.
"""
import collections, json, re, struct, sys, zlib
from pathlib import Path

import numpy as np
import UnityPy

from . import common as C
from .geosets import mesh_to_lib, tr_matrix, v3

U = struct.unpack_from
LISTEN_SCRIPTS = {1765, 2247}


def event_texts():
    texts = set()
    for p in (C.CHARTS).glob('*_Hard.json'):
        d = json.load(open(p))
        for t in (d.get('koreography') or {}).get('tracks', []):
            for e in t['events']:
                x = (e.get('payload') or {}).get('text')
                if x:
                    texts.add(x)
    return texts


def decode_clip(clip):
    """Transform curves of a Mecanim clip: {(pathHash, attribute): [(t, [values...]), ...]} plus duration."""
    mc = clip.m_MuscleClip
    cd = mc.m_Clip.data if hasattr(mc.m_Clip, 'data') else mc.m_Clip
    sc, dc, cc = cd.m_StreamedClip, cd.m_DenseClip, cd.m_ConstantClip
    n_stream = sc.curveCount
    words = np.array(sc.data, np.uint32)
    fl = words.view(np.float32)
    keys = collections.defaultdict(list)          # curve index -> [(t, value, slope coeffs)]
    p = 0
    while p + 1 < len(words):
        t = float(fl[p]); n = int(words[p + 1]); p += 2
        for _ in range(n):
            idx = int(words[p]); c = fl[p + 1:p + 5]; p += 5
            if np.isfinite(t):
                keys[idx].append((t, float(c[3])))
    n_dense = dc.m_CurveCount
    if n_dense and dc.m_FrameCount:
        arr = np.array(dc.m_SampleArray, np.float32).reshape(dc.m_FrameCount, n_dense)
        for j in range(n_dense):
            for f in range(dc.m_FrameCount):
                keys[n_stream + j].append((dc.m_BeginTime + f / dc.m_SampleRate, float(arr[f, j])))
    consts = list(cc.data)
    for j, v in enumerate(consts):
        keys[n_stream + n_dense + j].append((mc.m_StartTime, float(v)))
        keys[n_stream + n_dense + j].append((mc.m_StopTime, float(v)))
    dims = {1: 3, 2: 4, 3: 3, 4: 3}
    out = []
    ci = 0
    for b in clip.m_ClipBindingConstant.genericBindings:
        k = dims.get(b.attribute, 1) if b.typeID == 4 else 1
        chans = [keys.get(ci + j, []) for j in range(k)]
        ci += k
        times = sorted({round(t, 4) for ch in chans for t, _ in ch})

        def at(ch, t):
            if not ch:
                return None
            best = min(ch, key=lambda kv: abs(kv[0] - t))
            return round(best[1], 5)
        out.append(dict(path=b.path, attribute=b.attribute, typeID=b.typeID, customType=b.customType,
                        keys=[[t] + [at(ch, t) for ch in chans] for t in times][:400]))
    return dict(name=clip.m_Name, start=mc.m_StartTime, stop=mc.m_StopTime, loop=bool(getattr(mc, 'm_LoopTime', False)),
                curves=out, events=[dict(time=e.time, function=e.functionName, data=e.data) for e in clip.m_Events])


def controller_map(ctrl):
    tos = dict(ctrl.m_TOS) if not isinstance(ctrl.m_TOS, dict) else ctrl.m_TOS
    clips = []
    for c in ctrl.m_AnimationClips:
        try:
            clips.append(c.read())
        except Exception:
            clips.append(None)
    out = dict(name=ctrl.m_Name, clips=[c.m_Name if c else None for c in clips], triggers={}, states=[])
    for li, smw in enumerate(ctrl.m_Controller.m_StateMachineArray):
        sm = smw.data if hasattr(smw, 'data') else smw
        states = []
        for st in sm.m_StateConstantArray:
            st = st.data if hasattr(st, 'data') else st
            cl = []
            for b in st.m_BlendTreeConstantArray:
                b = b.data if hasattr(b, 'data') else b
                for n in b.m_NodeArray:
                    n = n.data if hasattr(n, 'data') else n
                    if n.m_ClipID < len(clips) and n.m_ClipID != 0xFFFFFFFF:
                        cl.append(n.m_ClipID)
            states.append(dict(name=tos.get(st.m_NameID), clips=[out['clips'][i] for i in cl], speed=st.m_Speed, loop=bool(st.m_Loop)))
        out['states'].append(dict(layer=li, default=sm.m_DefaultState, states=states))
        trans = []
        for si, st in enumerate(sm.m_StateConstantArray):
            st = st.data if hasattr(st, 'data') else st
            for tr in st.m_TransitionConstantArray:
                trans.append((tos.get(st.m_NameID), tr.data if hasattr(tr, 'data') else tr))
        for tr in sm.m_AnyStateTransitionConstantArray:
            trans.append(('AnyState', tr.data if hasattr(tr, 'data') else tr))
        for src, tr in trans:
            dst = tr.m_DestinationState
            dst_state = states[dst] if 0 <= dst < len(states) else None
            for cc in tr.m_ConditionConstantArray:
                cc = cc.data if hasattr(cc, 'data') else cc
                name = tos.get(cc.m_EventID)
                if name:
                    out['triggers'].setdefault(name, []).append(dict(layer=li, src=src, state=dst_state['name'] if dst_state else dst,
                                                                    clips=dst_state['clips'] if dst_state else [],
                                                                    speed=dst_state['speed'] if dst_state else None))
    return out, clips


BUILTIN = {10202: 'Cube', 10206: 'Cylinder', 10207: 'Sphere', 10209: 'Plane', 10210: 'Quad'}


def builtin_mesh(ptr, fobj):
    """A MeshFilter pointing into 'unity default resources' (Unity's built-in primitives, not stored in the game
    file): identified by Unity's fixed path id and written to meshlib with the engine's standard dimensions."""
    if ptr.file_id <= 0 or ptr.file_id > len(fobj.externals):
        return None
    if 'unity default resources' not in fobj.externals[ptr.file_id - 1].path or ptr.path_id not in BUILTIN:
        return None
    name = BUILTIN[ptr.path_id]
    mid = f'builtin_{name}'
    path = C.OUT / 'meshlib' / f'{mid}.npz'
    if name == 'Cube':
        v = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)], np.float32)
        t = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6],
                      [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]], np.int32)
    elif name in ('Plane', 'Quad'):
        h = 5.0 if name == 'Plane' else 0.5
        v = (np.array([[-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h]], np.float32) if name == 'Plane' else
             np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]], np.float32))
        t = np.array([[0, 1, 2], [0, 2, 3]], np.int32)
    else:   # Sphere radius 0.5; Cylinder radius 0.5, y -1..1: 16-sided approximations
        a = np.linspace(0, 2 * np.pi, 17)[:-1]
        if name == 'Cylinder':
            ring = np.c_[0.5 * np.cos(a), np.zeros(16), 0.5 * np.sin(a)]
            v = np.r_[ring + [0, -1, 0], ring + [0, 1, 0], [[0, -1, 0], [0, 1, 0]]].astype(np.float32)
            t = []
            for i in range(16):
                j = (i + 1) % 16
                t += [[i, j, 16 + j], [i, 16 + j, 16 + i], [32, j, i], [33, 16 + i, 16 + j]]
            t = np.array(t, np.int32)
        else:
            lat = np.linspace(0, np.pi, 9)
            v = np.array([[0.5 * np.sin(p) * np.cos(q), 0.5 * np.cos(p), 0.5 * np.sin(p) * np.sin(q)] for p in lat for q in a], np.float32)
            t = []
            for i in range(8):
                for k in range(16):
                    p0, p1, p2, p3 = i * 16 + k, i * 16 + (k + 1) % 16, (i + 1) * 16 + k, (i + 1) * 16 + (k + 1) % 16
                    t += [[p0, p1, p3], [p0, p3, p2]]
            t = np.array(t, np.int32)
    if not path.exists():
        np.savez_compressed(path, v=v, t=t, name=np.array(f'Unity built-in {name} (standard dimensions; not in the game file)'))
    return (mid, v.min(0).tolist(), v.max(0).tolist(), len(t))


def strings_of(raw):
    return [s.decode('utf8', 'replace') for s in re.findall(rb'[\x20-\x7e]{3,}', raw[32:])]


def pptrs_of(raw, fobj, files, start=32):
    """Every 12-byte PPtr in a MonoBehaviour that resolves to an object in a loaded file."""
    out = []
    for p in range(start, len(raw) - 11, 4):
        fid, pid = U('<iq', raw, p)
        if pid <= 0 or pid > 10 ** 7 or not (0 <= fid <= len(fobj.externals)):
            continue
        tgt = fobj if fid == 0 else files.get(Path(fobj.externals[fid - 1].path.replace('\\', '/')).name)
        if tgt is None or pid not in tgt.objects:
            continue
        o = tgt.objects[pid]
        nm = None
        try:
            r = o.read()
            nm = getattr(r, 'm_Name', None)
            if not nm and hasattr(r, 'm_GameObject'):
                nm = r.m_GameObject.read().m_Name
        except Exception:
            pass
        out.append(dict(at=p, type=o.type.name, name=nm, pid=pid))
    return out


class Walker:
    def __init__(self, files, texts):
        self.files, self.texts = files, texts
        self.mcache, self.clipcache = {}, {}

    def clip(self, c):
        k = c.object_reader.path_id
        if k not in self.clipcache:
            try:
                self.clipcache[k] = decode_clip(c)
            except Exception as e:
                self.clipcache[k] = dict(name=c.m_Name, error=f'{type(e).__name__}: {e}')
        return self.clipcache[k]

    def prefab(self, go):
        res = dict(name=go.m_Name, parts=[], colliders=[], listeners=[], animators=[], legacy=[], particles=0, paths={})
        fobj = go.assets_file

        def walk(g, m, path, in_col):
            in_col = in_col or g.m_Name == 'Colliders'
            tr = None
            comps = []
            for c in g.m_Component:
                ptr = c.component if hasattr(c, 'component') else c[1]
                try:
                    comps.append(ptr.deref())
                except Exception:
                    pass
            for obj in comps:
                if obj.type.name == 'Transform':
                    tr = obj.read()
            res['paths'][path] = dict(m=C.rnd(m.ravel().tolist(), 5), crc=zlib.crc32(path.encode()) if path else 0)
            for obj in comps:
                t = obj.type.name
                if t in ('MeshFilter',):
                    mf = obj.read()
                    try:
                        mesh = mf.m_Mesh.read()
                        r = mesh_to_lib(mesh, self.mcache)
                    except Exception:
                        r = builtin_mesh(mf.m_Mesh, obj.assets_file)
                        if r is None:
                            res.setdefault('unread_meshes', []).append(dict(path=path, file_id=mf.m_Mesh.file_id, path_id=mf.m_Mesh.path_id))
                            continue
                    if r:
                        res['parts'].append(dict(part=g.m_Name, path=path, mesh=r[0], m=m.tolist(), lo=r[1], hi=r[2], tris=r[3],
                                                 collider_branch=in_col))
                elif t == 'SkinnedMeshRenderer':
                    try:
                        mesh = obj.read().m_Mesh.read()
                        r = mesh_to_lib(mesh, self.mcache)
                        if r:
                            res['parts'].append(dict(part=g.m_Name, path=path, mesh=r[0], m=m.tolist(), lo=r[1], hi=r[2], tris=r[3],
                                                     collider_branch=in_col, skinned=True))
                    except Exception:
                        pass
                elif t == 'BoxCollider':
                    bc = obj.read()
                    res['colliders'].append(dict(part=g.m_Name, path=path, center=list(v3(bc.m_Center)), size=list(v3(bc.m_Size)),
                                                 m=C.rnd(m.ravel().tolist(), 5)))
                elif t == 'ParticleSystem':
                    res['particles'] += 1
                elif t == 'MonoBehaviour':
                    raw = obj.get_raw_data()
                    sid = U('<q', raw, 20)[0]
                    strs = strings_of(raw)
                    first = None
                    ln = U('<I', raw, 36)[0] if len(raw) > 40 else 0
                    if 0 < ln < 80:
                        first = raw[40:40 + ln].decode('utf8', 'replace')
                    if sid in LISTEN_SCRIPTS or (first in self.texts):
                        res['listeners'].append(dict(path=path, script=sid, event=first, strings=strs,
                                                     targets=pptrs_of(raw, obj.assets_file, self.files)))
                elif t == 'Animator':
                    a = obj.read()
                    try:
                        ctrl_obj = a.m_Controller.read()
                    except Exception:
                        continue
                    if ctrl_obj is None:
                        continue
                    if ctrl_obj.object_reader.type.name == 'AnimatorOverrideController':
                        res['animators'].append(dict(path=path, controller=ctrl_obj.m_Name, note='override controller not resolved'))
                        continue
                    cmap, clips = controller_map(ctrl_obj)
                    cmap['clipData'] = [self.clip(c) for c in clips if c is not None]
                    res['animators'].append(dict(path=path, **cmap))
                elif t == 'Animation':
                    a = obj.read()
                    cl = []
                    for c in a.m_Animations:
                        try:
                            c = c.read()
                            cl.append(dict(name=c.m_Name, pos=len(c.m_PositionCurves), rot=len(c.m_RotationCurves),
                                           euler=len(c.m_EulerCurves), scale=len(c.m_ScaleCurves)))
                        except Exception:
                            pass
                    res['legacy'].append(dict(path=path, clips=cl))
            if tr is None:
                return
            for ch in tr.m_Children:
                ct = ch.read()
                cg = ct.m_GameObject.read()
                walk(cg, m @ tr_matrix(ct), (path + '/' if path else '') + cg.m_Name, in_col)

        walk(go, np.eye(4), '', False)
        stems = {}
        for p in res['parts']:
            mm = re.match(r'(.*)_LOD(\d+)$', p['part'])
            p['stem'], p['lod'] = (mm.group(1), int(mm.group(2))) if mm else (p['path'], 0)
            stems[p['stem']] = min(stems.get(p['stem'], 99), p['lod'])
        for p in res['parts']:
            p['representative'] = p['lod'] == stems[p['stem']] and not p['collider_branch']
            p['m'] = C.rnd(np.array(p['m']).ravel().tolist(), 5)
        lo = np.full(3, 1e9); hi = -lo
        for p in res['parts']:
            if not p['representative']:
                continue
            a, b = np.array(p['lo']), np.array(p['hi'])
            M = np.array(p['m']).reshape(4, 4)
            corners = np.array([[x, y, z, 1] for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])])
            w = corners @ M.T
            lo = np.minimum(lo, w[:, :3].min(0)); hi = np.maximum(hi, w[:, :3].max(0))
        res['aabb'] = [C.rnd(lo.tolist(), 3), C.rnd(hi.tolist(), 3)] if (hi >= lo).all() else None
        return res


def main():
    refs = json.load(open(C.OUT / 'prefab_refs.json'))
    sets = json.load(open(C.CHARTS / 'sets.json'))['obstacleSets']
    texts = event_texts()
    with C.extracted('assets/bin/Data/data.unity3d', 'assets/bin/Data/sharedassets1.resource') as (data, _res):
        assert C.sha256(data) == C.DATA_SHA256
        env = UnityPy.load(data, _res)
        files = C.files_of(env)
        W = Walker(files, texts)
        byname = collections.defaultdict(list)
        for fn, f in files.items():
            for pid, o in f.objects.items():
                if o.type.name == 'GameObject':
                    try:
                        go = o.read()
                        tr = go.m_Transform if hasattr(go, 'm_Transform') else None
                        byname[go.m_Name].append((fn, pid))
                    except Exception:
                        pass
        out = {}
        for r in refs:
            f = files.get(r['file'])
            if f is None or r['pid'] not in f.objects:
                out[f"{r['file']}:{r['pid']}"] = dict(name=r['name'], error='not found'); continue
            try:
                res = W.prefab(f.objects[r['pid']].read())
            except Exception as e:
                res = dict(name=r['name'], error=f'{type(e).__name__}: {e}')
            res['levels'] = r['levels']
            out[f"{r['file']}:{r['pid']}"] = res
            print(r['name'], len(res.get('parts', [])), 'listen', len(res.get('listeners', [])), 'anim', len(res.get('animators', [])), flush=True)
        C.dump(out, C.OUT / 'prefabs.json')
        osets = []
        for s in sets:
            slots = []
            for i, nm in enumerate(s['prefabSlots']):
                if not nm:
                    slots.append(None); continue
                cands = byname.get(nm, [])
                roots = []
                for fn, pid in cands:
                    go = files[fn].objects[pid].read()
                    try:
                        if go.m_Transform.read().m_Father.path_id == 0:
                            roots.append((fn, pid, go))
                    except Exception:
                        roots.append((fn, pid, go))
                if not roots:
                    slots.append(dict(name=nm, error='prefab root not found')); continue
                fn, pid, go = roots[0]
                res = W.prefab(go)
                res.pop('paths', None)
                res.pop('name', None); slots.append(dict(slot=i, name=nm, ref=f'{fn}:{pid}', candidates=len(roots), **res))
            osets.append(dict(index=s['index'], name=s['name'], slots=slots,
                              slotNote='slots 0-5: sidestep, (unknown), limboTall, limboTall no bar, limboShort, limboShort no bar; '
                                       '6 wall; 8-11 long limbo variants (from the study; order of the set\'s serialized prefab list)'))
            print('obstacle set', s['name'], [x and x.get('name') for x in slots], flush=True)
        C.dump(osets, C.OUT / 'obstacle_sets.json')


if __name__ == '__main__':
    main()
