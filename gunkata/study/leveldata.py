"""Decode each built-in level's LevelData (data.unity3d -> resources.assets) beyond what the study decoded.

    .venv/bin/python -m gunkata study --only world

Writes levels/<Scene>/leveldata.json and prefab_refs.json (every prefab a level places, for s3_prefabs.py).

LevelData layout after the GameMap list (field names from the study's earlier record of the class, recovered/cmds.txt;
byte layout read from the data and checked by walking every level to exactly the 84 trailing bytes the study decodes):
  sections            n x 184 B: colour HSV x4 (main, fog, glow, enemy), flags, extent ints ... (cross-checked below
                      against the BinaryFormatter copy in sectionData, which names every field)
  volumes             n x 40 B: centre Vector3i, min Vector3i, max Vector3i, int  (0.5 m voxels; purpose not named)
  colors              n x 88 B ColorShiftPoint: start, end (0.5 m voxels), secondsStart, secondsEnd (-1 = unused),
                      main RGBA, fog RGBA, glow RGBA, int useEnemyColour, enemy RGBA, lerpTime (-1 = default)
  worldObjects        n x {instances list, 4 x Vector3, prefab asset path}
  simpleStaticWorldObjects   instances (56 B: position, rotation, PPtr<GameObject> prefab, scale, int)
  simpleDynamicWorldObjects  instances
  staticCullingRanges        n x {lo, hi (16 m slices), instances}
  dynamicCullingRanges       n x {lo, hi, instances}
  PersistentStatic/DynamicWorldObjects  (empty in every level)
  sectionData          byte[]: .NET BinaryFormatter list of TrackSection subclasses (read with nrbf.py)
"""
import collections, json, re, struct, sys
from pathlib import Path

import UnityPy

from . import common as C
from . import nrbf

U = struct.unpack_from
S_LEVEL = 743     # MonoScript path id of LevelData in globalgamemanagers.assets (1.6.0.2), as in the study's decoder


def rstr(b, p):
    n = U('<I', b, p)[0]
    return b[p + 4:p + 4 + n].decode('utf8', 'replace'), p + 4 + (n + 3) // 4 * 4


def insts(b, q):
    n = U('<i', b, q)[0]; q += 4
    out = []
    for _ in range(n):
        px, py, pz, rx, ry, rz, rw, fid, pid, sx, sy, sz, tail = U('<3f4fiq3fi', b, q)
        out.append(dict(pos=[px, py, pz], rot=[rx, ry, rz, rw], prefab=[fid, pid], scale=[sx, sy, sz], word=tail))
        q += 56
    return out, q


def ranges(b, q):
    n = U('<i', b, q)[0]; q += 4
    out = []
    for _ in range(n):
        lo, hi = U('<2i', b, q)
        m, q = insts(b, q + 8)
        out.append(dict(lo=lo, hi=hi, members=m))
    return out, q


def decode(b, own_pid):
    m = re.search(re.escape(struct.pack('<iq', 0, own_pid)), b)
    p = m.start() - 4
    nm = U('<i', b, p)[0]; q = p + 4
    maps = []
    for _ in range(nm):
        tf, tp = U('<iq', b, q + 12); q += 24
        g, q = rstr(b, q); s1, q = rstr(b, q); s2, q = rstr(b, q)
        maps.append(dict(trackData=[tf, tp], geoSetGuid=g, words=list(U('<9i', b, q)))); q += 36
    ns = U('<i', b, q)[0]; q += 4
    sections = []
    for _ in range(ns):
        f = U('<46f', b, q); w = U('<46i', b, q)
        sections.append(dict(hsv=[f[0:3], f[3:6], f[6:9], f[9:12]], words12_18=list(w[12:19]), start=w[19], end=w[20],
                             extent=[w[21], w[22], w[23], w[24], w[25], w[26]], f32=f[32], words33_46=list(w[33:46])))
        q += 184
    nv = U('<i', b, q)[0]; q += 4
    volumes = [list(U('<10i', b, q + 40 * i)) for i in range(nv)]; q += 40 * nv
    nc = U('<i', b, q)[0]; q += 4
    colors = []
    for _ in range(nc):
        s, e, ss, se = U('<2i2f', b, q)
        cols = U('<12f', b, q + 16); ue = U('<i', b, q + 64)[0]; en = U('<4f', b, q + 68); lerp = U('<f', b, q + 84)[0]
        colors.append(dict(start=s, end=e, secondsStart=ss, secondsEnd=se, main=cols[0:4], fog=cols[4:8], glow=cols[8:12],
                           useEnemyColor=ue, enemy=en, lerpTime=lerp))
        q += 88
    nw = U('<i', b, q)[0]; q += 4
    world_objects = []
    for _ in range(nw):
        kids, q = insts(b, q)
        vecs = U('<12f', b, q); q += 48
        path, q = rstr(b, q)
        world_objects.append(dict(path=path, vectors=[vecs[0:3], vecs[3:6], vecs[6:9], vecs[9:12]], instances=kids))
    static, q = insts(b, q)
    dynamic, q = insts(b, q)
    scull, q = ranges(b, q)
    dcull, q = ranges(b, q)
    pst, pdy = U('<2i', b, q); q += 8
    if pst or pdy:
        raise ValueError('persistent world objects present: layout unknown')
    bl = U('<i', b, q)[0]
    blob = b[q + 4:q + 4 + bl]
    q += 4 + (bl + 3) // 4 * 4
    if len(b) - q != 84:
        raise ValueError(f'walk ended {len(b) - q} bytes before the end, expected 84')
    o_, m_, e_, mv, uc = U('<5i', b, q)
    menu = [list(U('<4f', b, q + 20 + 16 * i)) for i in range(4)]
    sec_nrbf, used = nrbf.load(blob) if bl else ([], 0)
    return dict(maps=maps, sections=sections, volumes=volumes, colors=colors, worldObjects=world_objects,
                simpleStatic=static, simpleDynamic=dynamic, staticCulling=scull, dynamicCulling=dcull,
                sectionData=sec_nrbf, sectionDataBytes=bl, sectionDataRead=used,
                obstacleSetIndex=o_, materialPropertiesSetIndex=m_, enemySetIndex=e_, moveMode=mv,
                useCustomMainMenuColor=uc, mainMenuColors=menu)


def flatten_section(s):
    """TrackSection (BinaryFormatter object) to a flat dict: enums to their value, Vector3i to lists."""
    out = {}
    for k, v in s.items():
        k2 = k.replace('TrackSection+', '')
        if isinstance(v, dict) and set(v) - {'__class__'} == {'value__'}:
            out[k2] = v['value__']
        elif isinstance(v, dict) and v.get('__class__') in ('Vector3i', 'Vector2i'):
            out[k2] = [v[a] for a in 'xyz' if a in v]
        elif isinstance(v, dict) and v.get('__class__') == 'Debris':
            out[k2] = {kk: (vv['value__'] if isinstance(vv, dict) and 'value__' in vv else
                            [vv[a] for a in 'xyz' if a in vv] if isinstance(vv, dict) else vv)
                       for kk, vv in v.items() if kk != '__class__'}
        else:
            out[k2] = v
    return out


def main():
    with C.extracted('assets/bin/Data/data.unity3d') as (data,):
        assert C.sha256(data) == C.DATA_SHA256, 'not the original 1.6.0.2 data.unity3d'
        env = UnityPy.load(data)
        files = C.files_of(env)
        exts = {fn: [fn] + [Path(e.path.replace('\\', '/')).name for e in f.externals] for fn, f in files.items()}
        gonames = {}
        for fname, f in files.items():
            for pid, o in f.objects.items():
                if o.type.name == 'GameObject':
                    raw = o.get_raw_data()
                    nc = U('<I', raw, 0)[0]; p = 4 + 12 * nc + 4
                    ln = U('<I', raw, p)[0]
                    gonames[(fname, pid)] = raw[p + 4:p + 4 + ln].decode('utf8', 'replace')
        found = {}
        for fn, f in files.items():
            for pid, o in f.objects.items():
                if o.type.name != 'MonoBehaviour':
                    continue
                raw = o.get_raw_data()
                if U('<q', raw, 20)[0] != S_LEVEL or exts[fn][U('<i', raw, 16)[0]] != 'globalgamemanagers.assets':
                    continue
                ln = U('<I', raw, 28)[0]
                name = raw[32:32 + ln].decode()
                if name.endswith('_Data') and name[:-5] in C.LEVELS:
                    found[name[:-5]] = (fn, pid, raw)
        refs = collections.defaultdict(set)
        for scene in C.LEVELS:
            fn, pid, raw = found[scene]
            ext = exts[fn]
            d = decode(raw, pid)
            d['scene'] = scene
            d['source'] = f'data.unity3d/{fn} path_id {pid}'

            def nameit(lst, where):
                for it in lst:
                    fid, ppid = it['prefab']
                    fname = ext[fid] if 0 <= fid < len(ext) else f'?{fid}'
                    it['prefabFile'] = fname
                    it['prefabName'] = gonames.get((fname, ppid))
                    refs[(fname, ppid)].add(scene)
            for wo in d['worldObjects']:
                nameit(wo['instances'], 'wo')
            nameit(d['simpleStatic'], 'static'); nameit(d['simpleDynamic'], 'dynamic')
            for r in d['staticCulling'] + d['dynamicCulling']:
                nameit(r['members'], 'cull')
            d['sectionData'] = [flatten_section(s) if isinstance(s, dict) else s for s in d['sectionData']]
            # cross-check: the 184-byte section records and the BinaryFormatter copy agree on start/end and colour
            checks = []
            for a, s in zip(d['sections'], d['sectionData']):
                ok = (a['start'] == s.get('start') and a['end'] == s.get('end') and
                      abs(a['hsv'][0][0] - s.get('colorHue', -9)) < 1e-6 and abs(a['hsv'][1][2] - s.get('fogValue', -9)) < 1e-6)
                checks.append(ok)
            d['sectionCrossCheck'] = dict(records=len(d['sections']), blobSections=len(d['sectionData']),
                                          agree=sum(checks))
            C.dump(d, C.level_dir(scene) / 'leveldata.json')
            print(scene, 'sections', len(d['sections']), 'agree', sum(checks), 'colors', len(d['colors']),
                  'static', len(d['simpleStatic']) + sum(len(w['instances']) for w in d['worldObjects']),
                  'dynamic', len(d['simpleDynamic']), 'cullS', len(d['staticCulling']), 'cullD', len(d['dynamicCulling']),
                  'volumes', len(d['volumes']), flush=True)
        C.dump([dict(file=f, pid=p, name=gonames.get((f, p)), levels=sorted(v)) for (f, p), v in sorted(refs.items())],
               C.OUT / 'prefab_refs.json')


if __name__ == '__main__':
    main()
