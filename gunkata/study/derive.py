"""Derived tables the study can use directly: every chart enemy against the named places, and a timeline per level.

    python3 -m gunkata study --only derive      (plain Python 3 + numpy + scipy)

Inputs: levels/<Scene>/{world.npz, props.json, geoset_props.json, setpieces.json, palette.json, markers.json},
prefabs.json + meshlib/ (prop meshes), and the pack chart pack/<Scene>.json (enemy
paths in the same frame; music sections). Geometry is sampled to points 0.2 m apart: the baked world (both visible
submeshes) and the representative-LOD meshes of every static prop (LevelData and GeoSet). Moving props are not in
the point cloud; they enter the "nearest prop" search with their AABB moved by the decoded clip (rest pose before the
first firing of their event, end pose after it has played).

Writes levels/<Scene>/enemies_place.json (one row per enemy, guard, turret; bombs excluded as in place.py):
  at 'appear' (first path point, t_appear) and 'due' (position at t_due):
    nearest_prop       {name, source, id, dist_m (point to AABB, 0 = inside)} within 3 m, else null
    props_within_3m    names of every prop within 3 m (nearest first, up to 6)
    gapL/gapR_m        first solid (world or static prop) left / right at feet + 0.4..1.8 m, |dz| <= 0.3 m, up to 8 m
    left_by/right_by   what that solid is: 'world' or the prop name
    opening            both gaps <= 2.5 m (the study's definition); opening_w_m = gapL + gapR
    stands_on          {surface_y, drop_m (feet - surface), by ('world' / prop name)} under the feet (|dx|,|dz| <= 0.35)
    section            the world-generator section at that z (class, index)
and levels/<Scene>/timeline.json: lane per 4 m (L, R, roof, class4 = the study's tight/street/edge/open,
class3 = REPORT W1's tight/hall/open/other), stretches of one class, hue changes, set-piece firings, world sections,
music sections from the pack chart with enemies due and enemies a minute in each.
"""
import json, math, sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import common as C

PREFABS = None
MESH = {}


def mesh(mid):
    if mid not in MESH:
        d = np.load(C.OUT / 'meshlib' / f'{mid}.npz')
        MESH[mid] = (d['v'].astype(np.float64), d['t'].astype(np.int64))
    return MESH[mid]


def tri_samples(tris, step=0.2):
    if not len(tris):
        return np.zeros((0, 3))
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    longest = np.max(np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)]), 0)
    k = np.clip(np.ceil(longest / step).astype(int), 1, 300)
    out = []
    for n in np.unique(k):
        sel = k == n
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
        keep = (i + j) <= n
        u = (i[keep] / n)[None, :, None]; v = (j[keep] / n)[None, :, None]
        A, B, Cc = a[sel][:, None], b[sel][:, None], c[sel][:, None]
        out.append((A + (B - A) * u + (Cc - A) * v).reshape(-1, 3))
    return np.concatenate(out)


def world_points(scene):
    w = np.load(C.level_dir(scene) / 'world.npz')
    pts = []
    for k in ('vis0', 'vis1'):
        V = w[f'{k}_v'].astype(np.float64) / 2.0
        T = w[f'{k}_t']
        if len(T):
            tris = V[T]
            keep = (np.abs(tris[:, :, 0]).min(1) < 24) & (tris[:, :, 1].min(1) < 30)
            pts.append(tri_samples(tris[keep]))
    return np.concatenate(pts) if pts else np.zeros((0, 3))


def prop_parts(p, gp_by_pos):
    """World-space triangles of a static prop's representative mesh parts."""
    tris = []
    if p['source'].startswith('geoset'):
        g = gp_by_pos.get(tuple(p['pos']))
        if not g:
            return None
        for q in g['parts']:
            v, t = mesh(q['mesh'])
            M = np.array(q['m']).reshape(4, 4)
            tris.append((np.c_[v, np.ones(len(v))] @ M.T)[:, :3][t])
    else:
        pf = PREFABS.get(p['ref'], {})
        M0 = C.trs(p['pos'], p['rot'], p['scale'])
        for q in pf.get('parts', []):
            if not q.get('representative'):
                continue
            v, t = mesh(q['mesh'])
            M = M0 @ np.array(q['m']).reshape(4, 4)
            tris.append((np.c_[v, np.ones(len(v))] @ M.T)[:, :3][t])
    return np.concatenate(tris) if tris else None


def box_dist(P, lo, hi):
    d = np.maximum(np.maximum(lo - P, 0), P - hi)
    return float(np.linalg.norm(d))


def pos_at(path, t):
    a = np.asarray(path, float)
    if len(a) == 1:
        return a[0, 1:].copy()
    return np.array([np.interp(t, a[:, 0], a[:, i]) for i in (1, 2, 3)])


class Cloud:
    def __init__(self, pts, src):
        o = np.argsort(pts[:, 2])
        self.p, self.s = pts[o], src[o]
        self.z = self.p[:, 2]

    def window(self, z, dz):
        a, b = np.searchsorted(self.z, z - dz), np.searchsorted(self.z, z + dz)
        return self.p[a:b], self.s[a:b]


def run(scene):
    d = C.level_dir(scene)
    props = json.load(open(d / 'props.json'))['props']
    gp = json.load(open(d / 'geoset_props.json'))['props']
    gp_by_pos = {tuple(g['pos']): g for g in gp}
    sp = json.load(open(d / 'setpieces.json'))['setpieces']
    pal = json.load(open(d / 'palette.json'))
    mk = json.load(open(d / 'markers.json'))
    chart = json.load(open(C.PACK / f'{scene}.json'))
    # point cloud: world (source -1) + static props (source = prop index)
    W = world_points(scene)
    pts, src = [W], [np.full(len(W), -1)]
    names = {}
    for i, p in enumerate(props):
        names[i] = p['prefab']
        if p['source'] in ('simpleDynamic', 'dynamicCulling') or p['animated']:
            continue
        if not p['aabb'] or abs((p['aabb'][0][0] + p['aabb'][1][0]) / 2) > 30:
            continue
        tr = prop_parts(p, gp_by_pos)
        if tr is None or not len(tr):
            continue
        s = tri_samples(tr)
        pts.append(s); src.append(np.full(len(s), i))
    cloud = Cloud(np.concatenate(pts), np.concatenate(src))
    # moving props: AABB before / after their event
    moves = {}
    for s in sp:
        disp, t_fire = None, None
        for l in s['listeners']:
            for a in l['actions']:
                for m in a['moves']:
                    if m.get('attribute') == 'position' and m.get('world_start') and disp is None:
                        disp = np.array(m['world_end']) - np.array(m['world_start'])
                        t_fire = (l['fires'][0]['t'] + (a['played_s'] or 0)) if l['fires'] else None
        moves[s['prop']] = (disp, t_fire)
    boxes = []
    for i, p in enumerate(props):
        if p['aabb']:
            boxes.append((i, np.array(p['aabb'][0]), np.array(p['aabb'][1])))
    bi = np.array([b[0] for b in boxes], int); blo = np.array([b[1] for b in boxes]).reshape(-1, 3); bhi = np.array([b[2] for b in boxes]).reshape(-1, 3)
    secs = mk['sections']

    def section_at(z):
        for k, s in enumerate(secs):
            if s['z0_m'] <= z < s['z1_m']:
                return dict(index=k, cls=s['__class__'])
        return None

    def near_props(P, t):
        if not len(bi):
            return []
        lo, hi = blo.copy(), bhi.copy()
        for k, i in enumerate(bi):
            mv = moves.get(props[i]['id'])
            if mv and mv[0] is not None and mv[1] is not None and t >= mv[1]:
                lo[k] += mv[0]; hi[k] += mv[0]
        dv = np.linalg.norm(np.maximum(np.maximum(lo - P, 0), P - hi), axis=1)
        o = np.argsort(dv)
        out = []
        for k in o[:12]:
            if dv[k] > 3.0:
                break
            p = props[bi[k]]
            out.append(dict(name=p['prefab'], source=p['source'], id=p['id'], dist_m=round(float(dv[k]), 2)))
        return out

    def gaps(P):
        q, s = cloud.window(P[2], 0.3)
        band = (q[:, 1] >= P[1] + 0.4) & (q[:, 1] <= P[1] + 1.8)
        q, s = q[band], s[band]
        res = []
        for sgn in (-1, 1):
            dx = (q[:, 0] - P[0]) * sgn
            m = (dx > 0.05) & (dx <= 8.0)
            if m.any():
                k = np.argmin(np.where(m, dx, 99))
                res.append((round(float(dx[k]), 2), 'world' if s[k] < 0 else names[int(s[k])]))
            else:
                res.append((None, None))
        return res

    def stands(P):
        q, s = cloud.window(P[2], 0.35)
        m = (np.abs(q[:, 0] - P[0]) <= 0.35) & (q[:, 1] <= P[1] + 0.3)
        if not m.any():
            return dict(surface_y=None, drop_m=None, by=None)
        k = np.argmax(np.where(m, q[:, 1], -1e9))
        return dict(surface_y=round(float(q[k, 1]), 2), drop_m=round(float(P[1] - q[k, 1]), 2),
                    by='world' if s[k] < 0 else names[int(s[k])])

    rows = []
    for e in chart['events']:
        if e['kind'] in ('obstacle', 'bomb') or not e.get('path'):
            continue
        r = dict(id=e['id'], kind=e['kind'], etype=e.get('etype'), seq=e.get('seq'), arrival=e.get('arrival'),
                 t_appear=e['t_appear'], t_due=e['t_due'], beat_due=e.get('beat_due'), bar=e.get('bar'))
        for lab, t in (('appear', e['path'][0][0]), ('due', e['t_due'])):
            P = pos_at(e['path'], t)
            near = near_props(P, t)
            (gl, lb), (gr, rb) = gaps(P)
            rec = dict(t=round(t, 3), pos=C.rnd(P.tolist(), 2), nearest_prop=near[0] if near else None,
                       props_within_3m=[n['name'] for n in near[:6]], gapL_m=gl, gapR_m=gr, left_by=lb, right_by=rb,
                       opening=bool(gl is not None and gr is not None and gl <= 2.5 and gr <= 2.5),
                       stands_on=stands(P), section=section_at(P[2]))
            rec['opening_w_m'] = round(gl + gr, 2) if rec['opening'] else None
            r[lab] = rec
        rows.append(r)
    C.dump(dict(scene=scene, frame='metres, level frame; pos = feet', rows=rows), d / 'enemies_place.json')

    # ---------------- timeline
    dur = chart['duration']
    lane = []
    for z in np.arange(0, dur * C.SPEED, 4.0):
        Ls, Rs, roof = [], [], []
        for zz in np.arange(z, z + 4, 0.5):
            q, _ = cloud.window(zz + 0.25, 0.25)
            b = q[(q[:, 1] >= 0.75) & (q[:, 1] <= 2.5)]
            r_ = b[b[:, 0] > 0.0][:, 0]; l_ = -b[b[:, 0] < 0.0][:, 0]
            Rs.append(min(16.0, r_.min()) if len(r_) else 16.0)
            Ls.append(min(16.0, l_.min()) if len(l_) else 16.0)
            o = q[(np.abs(q[:, 0]) <= 1.0) & (q[:, 1] >= 2.6) & (q[:, 1] <= 15.0)]
            roof.append(len(o) > 0)
        L, R, rf = float(np.median(Ls)), float(np.median(Rs)), float(np.mean(roof))
        c4 = 'tight' if L <= 4 and R <= 4 else 'street' if L <= 8 and R <= 8 else 'edge' if min(L, R) <= 6 else 'open'
        if L <= 4 and R <= 4 and min(L, R) <= 2:
            c3 = 'tight'
        elif L <= 8 and R <= 8 and rf >= 0.5:
            c3 = 'hall'
        elif L >= 12 and R >= 12:
            c3 = 'open'
        else:
            c3 = 'other'
        lane.append(dict(z=float(z), t=round(z / C.SPEED, 3), L=round(L, 2), R=round(R, 2), roof=round(rf, 2), class4=c4, class3=c3))

    def stretches(key):
        out = []
        for w in lane:
            if out and out[-1]['cls'] == w[key]:
                out[-1]['t1'] = round(w['t'] + 4 / C.SPEED, 3)
            else:
                out.append(dict(cls=w[key], t0=w['t'], t1=round(w['t'] + 4 / C.SPEED, 3)))
        return out
    due = sorted(r['t_due'] for r in rows)
    music = []
    for s in chart['music'].get('segments', []):
        n = sum(1 for t in due if s['start'] <= t < s['end'])
        span = max(1e-6, s['end'] - s['start'])
        music.append(dict(label=s['label'], t0=s['start'], t1=s['end'], startBar=s.get('startBar'), endBar=s.get('endBar'),
                          enemies_due=n, per_min=round(n / span * 60, 1)))
    fires = []
    for s in sp:
        for l in s['listeners']:
            for f in l['fires']:
                fires.append(dict(t=f['t'], beat=f['beat'], event=l['event'], prefab=s['prefab'], prop=s['prop'],
                                  moves=any(m.get('max_disp_m') for a in l['actions'] for m in a['moves'])))
    fires.sort(key=lambda x: (x['t'], x['event']))
    # firings grouped by (t, event): one entry with the listening prefabs
    grouped = {}
    for f in fires:
        k = (f['t'], f['event'])
        g = grouped.setdefault(k, dict(t=f['t'], beat=f['beat'], event=f['event'], prefabs=set(), moves=False))
        g['prefabs'].add(f['prefab']); g['moves'] = g['moves'] or f['moves']
    fires_g = [dict(g, prefabs=sorted(g['prefabs'])) for g in sorted(grouped.values(), key=lambda g: g['t'])]
    C.dump(dict(scene=scene, duration=dur, lane=lane, stretches3=stretches('class3'), stretches4=stretches('class4'),
                hue_changes=pal['changes'], palette_source=pal['source'], setpiece_firings=fires_g,
                koreo_text=[e for e in mk['koreography'] if e['text'] and e['track'] != 'Beat'],
                world_sections=[dict(cls=s['__class__'], t0=s['t0'], t1=s['t1'], laneWidth=s.get('laneWidth')) for s in secs],
                music_sections=music), d / 'timeline.json')
    n = len(rows)
    print(scene, 'enemies', n, 'near prop due', sum(1 for r in rows if r['due']['nearest_prop']),
          'opening due', sum(1 for r in rows if r['due']['opening']), 'lane', len(lane), 'fires', len(fires_g), flush=True)


def main(scenes):
    global PREFABS
    PREFABS = json.load(open(C.OUT / 'prefabs.json'))
    for s in scenes:
        run(s)


if __name__ == '__main__':
    main(sys.argv[1:] or C.LEVELS)
