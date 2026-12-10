"""ONE measuring script for built-in levels and our builds: what is on screen through the reviewers' desk camera.

    python3 measure_look.py Religion saga ...        -> data/<name>.json

See fplib.py for the camera. Definitions (the same for every level):
  alive      an enemy exists from the pack's t_appear to t_due + 0.15 s (preview_scene's own rule for when it stops drawing)
  seen       at a 0.05 s sample: 0.3-26 m ahead (fog), body centre inside the 94 x 62 deg frame, and at least half of five
             body points not blocked along rays from the camera. Blockers: the level's opaque geometry; the game's
             obstacles as collider boxes in a built-in level (stand-ins for their real models) and the real shells in
             ours (the mod-kit obstacle itself is invisible); see-through materials do not block.
  readable   seen and at least 2.5 deg tall
  deg, px    apparent height of the whole body (1.8 m; heavy 2.0; rider 2.1; bomb 0.45): degrees, and pixels in the
             800 x 450 desk frame (x 0.4 for the 320-wide contact sheet)
  shot target  an enemy the skeleton shoots (how != punch/strike)
"""
import json, math, statistics as st, sys, time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import fplib as F
E, S, PS = F.E, F.S, F.PS

DT = 0.05
READ_DEG = 2.5
MW, MH = 160, 90
MF = MW / (2 * F.TANX)


def q(v, p):
    v = sorted(x for x in v if x is not None)
    if not v:
        return None
    return round(float(np.percentile(v, p)), 2)


def summ(v):
    v = [x for x in v if x is not None]
    return {'n': len(v), 'p10': q(v, 10), 'p25': q(v, 25), 'med': q(v, 50), 'p75': q(v, 75), 'p90': q(v, 90)}


def hist(v, edges, labels=None):
    v = [x for x in v if x is not None]
    n = max(1, len(v))
    out = {}
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        lab = labels[i] if labels else f'{a:g}-{b:g}'
        out[lab] = round(100 * sum(1 for x in v if a <= x < b) / n, 1)
    return out


def poly_clip_near(P, zn=0.15):
    out = []
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        ia, ib = a[2] >= zn, b[2] >= zn
        if ia:
            out.append(a)
        if ia != ib:
            f = (zn - a[2]) / (b[2] - a[2])
            out.append(a + f * (b - a))
    return out


def draw_poly(dr, P):
    P = poly_clip_near(P)
    if len(P) < 3:
        return
    pts = [(MW / 2 + MF * p[0] / p[2], MH / 2 - MF * p[1] / p[2]) for p in P]
    dr.polygon(pts, fill=1)


BOXF = ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5))


def box_corners(lo, hi):
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)


def measure(name):
    T0 = time.time()
    chart = F.load_chart(name)
    builtin = name not in F.OURS
    world = F.load_world(name, chart)
    cam = F.Camera(chart)
    res = S.analyse(chart)
    tg = {t['id']: t for t in res['targets']}
    en = [e for e in chart['events'] if e['kind'] != 'obstacle' and e.get('t_due') is not None and e.get('path')]
    ob = [o for o in chart['events'] if o['kind'] == 'obstacle']
    bars = [b['t'] for b in chart['grid']['bars'] if b['t'] < chart['duration']]
    beat = st.median([b - a for a, b in zip(bars, bars[1:])]) / 4

    # ------------------------------------------------------------------ sample every enemy
    O, EN, TM, own = [], [], [], []
    samp = {}
    eye_cache = {}

    def eye_at(i):
        if i not in eye_cache:
            eye_cache[i] = cam.eye(i * DT)
        return eye_cache[i]

    for e in en:
        sh, h = F.shape_h(e)
        i0 = int(math.ceil(max(e['t_appear'], e['t_due'] - 10.0) / DT - 1e-6))
        i1 = int(math.floor((e['t_due'] + 0.15) / DT + 1e-6))
        rows = {}
        for i in range(i0, i1 + 1):
            t = i * DT
            eye = eye_at(i)
            foot = F.pos_at(e['path'], t)
            dz = foot[2] - eye[2]
            dx = foot[0] - eye[0]
            if dz <= 0.3:
                rows[i] = None
                continue
            top = foot[1] + (h if sh != 'bomb' else h / 2)
            bot = foot[1] - (0 if sh != 'bomb' else h / 2)
            dist = math.hypot(dx, dz)
            deg = math.degrees(math.atan2(top - eye[1], dist) - math.atan2(bot - eye[1], dist))
            px = F.FOCAL * (top - bot) / dz
            cy = (top + bot) / 2 - eye[1]
            inframe = abs(dx) <= dz * F.TANX and abs(cy) <= dz * F.TANY
            az = math.degrees(math.atan2(dx, dz)); el = math.degrees(math.atan2(cy, dz))
            r = {'t': t, 'ahead': dz, 'x': dx, 'y': foot[1], 'deg': deg, 'px': px, 'az': az, 'el': el,
                 'in': inframe, 'fog': dz <= F.FOG, 'frac': 0.0}
            rows[i] = r
            if inframe and dz <= F.FOG:
                pts = E.points_for(sh, foot, eye)
                r['n'] = len(pts)
                for p in pts:
                    O.append(eye); EN.append(p); TM.append(t); own.append((e['id'], i))
        samp[e['id']] = rows
    if O:
        op, _gl = world.cast(np.array(O), np.array(EN), np.array(TM), colliders=True if builtin else None)
        for k, (eid, i) in enumerate(own):
            if op[k] < 0:
                r = samp[eid][i]
                r['frac'] += 1.0 / r['n']
    for rows in samp.values():
        for r in rows.values():
            if r is not None:
                r['seen'] = bool(r['in'] and r['fog'] and r['frac'] >= 0.5 - 1e-9)
    print(f'[{name} {time.time() - T0:4.0f}s] sampled {len(en)} enemies, {len(O)} rays', flush=True)

    # ------------------------------------------------------------------ 1. per target
    per = []
    for e in en:
        rows = samp[e['id']]
        idx = sorted(i for i, r in rows.items() if r is not None)
        t = tg.get(e['id'], {})
        how = t.get('how', 'shoot')
        d = {'id': e['id'], 'kind': e['kind'], 'etype': e['etype'], 'hits': e['hits'], 'arrival': e['arrival'], 'how': how,
             't_due': e['t_due'], 't_appear': e['t_appear'], 'x_due': e['x_due'], 'y_due': e['y_due'],
             'ahead_due': e['ahead_due'], 'seq': e['seq'], 'fire': e.get('t_first_fire'),
             'spawn_ahead': e['path'][0][3] - F.SPEED * e['path'][0][0], 'spawn_x': e['path'][0][1],
             'spawn_y': e['path'][0][2], 'run_m': e.get('run_m'), 'lead': e['t_due'] - e['t_appear']}
        idue = int(math.floor(e['t_due'] / DT + 1e-6))
        ipre = int(round((e['t_due'] - 0.5) / DT))
        seen_idx = [i for i in idx if i <= idue and rows[i]['seen']]
        if seen_idx:
            f = rows[seen_idx[0]]
            d.update(first_t=f['t'], first_ahead=f['ahead'], first_deg=f['deg'], first_px=f['px'], first_az=f['az'],
                     first_el=f['el'], seen_total=len(seen_idx) * DT, seen_lead=e['t_due'] - f['t'])
            # continuous sight ending at due (gaps up to 0.3 s forgiven, as eyes.py)
            c, gap, i = 0, 0, idue
            while i >= idx[0]:
                r = rows.get(i)
                if r is not None and r['seen']:
                    c += 1 + gap; gap = 0
                else:
                    gap += 1
                    if gap * DT > 0.30:
                        break
                i -= 1
            d['seen_cont'] = c * DT
        else:
            d.update(first_t=None, seen_total=0.0, seen_lead=0.0, seen_cont=0.0)
        for lab, i in (('pre', ipre), ('due', idue)):
            r = rows.get(i)
            if r is not None:
                d.update({f'{lab}_ahead': r['ahead'], f'{lab}_deg': r['deg'], f'{lab}_px': r['px'], f'{lab}_seen': r['seen'],
                          f'{lab}_az': r['az'], f'{lab}_el': r['el'], f'{lab}_frac': r['frac'], f'{lab}_in': r['in']})
            else:
                d.update({f'{lab}_ahead': None, f'{lab}_deg': None, f'{lab}_px': None, f'{lab}_seen': False})
        # runner path: world-frame approach angle (0 = straight down the lane at the player, 90 = across it)
        p = np.asarray(e['path'], float)
        if e['arrival'] in ('runs_in', 'rides') and len(p) > 1:
            mv = p[-1, 1:] - p[0, 1:]
            horiz = math.hypot(mv[0], mv[2])
            d['run_angle'] = math.degrees(math.atan2(abs(mv[0]), -mv[2])) if horiz > 0.3 else None
            d['run_inward'] = bool(abs(p[-1, 1]) < abs(p[0, 1]) - 0.2)
            d['run_s'] = float(p[-1, 0] - p[0, 0])
            # player-frame approach: bearing change
            d['az_start'] = math.degrees(math.atan2(p[0, 1], max(0.3, p[0, 3] - 3 * p[0, 0])))
        per.append(d)

    shots = [d for d in per if d['how'] not in ('punch', 'strike')]
    R = {'name': name, 'builtin': builtin, 'duration': chart['duration'], 'bpm': chart['grid'].get('bpm'),
         'enemies': len(en), 'obstacles': len(ob), 'shot_targets': len(shots)}
    t_first_due = min(e['t_due'] for e in en); t_last_due = max(e['t_due'] for e in en)
    span = t_last_due - t_first_due
    R['active_s'] = round(span, 1)
    R['enemies_per_min'] = round(60 * len(en) / span, 1)
    R['obstacles_per_min'] = round(60 * len(ob) / span, 1)

    def tsum(rows_, key):
        return summ([d.get(key) for d in rows_])

    R['shot'] = {
        'first_ahead': tsum(shots, 'first_ahead'), 'first_deg': tsum(shots, 'first_deg'), 'first_px': tsum(shots, 'first_px'),
        'pre_ahead': tsum(shots, 'pre_ahead'), 'pre_deg': tsum(shots, 'pre_deg'), 'pre_px': tsum(shots, 'pre_px'),
        'due_ahead': tsum(shots, 'due_ahead'), 'due_deg': tsum(shots, 'due_deg'), 'due_px': tsum(shots, 'due_px'),
        'seen_lead': tsum(shots, 'seen_lead'), 'seen_cont': tsum(shots, 'seen_cont'), 'lead_alive': tsum(shots, 'lead'),
        'never_seen_pct': round(100 * sum(1 for d in shots if d['first_t'] is None) / max(1, len(shots)), 1),
        'unseen_at_due_pct': round(100 * sum(1 for d in shots if not d.get('due_seen')) / max(1, len(shots)), 1),
        'seen_under_045_pct': round(100 * sum(1 for d in shots if d['seen_cont'] < 0.45 - 1e-6) / max(1, len(shots)), 1),
        'due_deg_hist': hist([d.get('due_deg') for d in shots], [0, 2.5, 5, 7.5, 10, 15, 25, 200],
                             ['<2.5', '2.5-5', '5-7.5', '7.5-10', '10-15', '15-25', '25+']),
        'due_10_13m_pct': round(100 * sum(1 for d in shots if d.get('due_ahead') and 9.5 <= d['due_ahead'] < 13) / max(1, len(shots)), 1),
        'due_under_6m_pct': round(100 * sum(1 for d in shots if d.get('due_ahead') and d['due_ahead'] < 6) / max(1, len(shots)), 1),
    }
    mid = [d for d in shots if d.get('due_ahead') and 9.5 <= d['due_ahead'] < 13]
    R['shot_mid'] = {'n': len(mid), 'due_deg': tsum(mid, 'due_deg'), 'due_px': tsum(mid, 'due_px'),
                     'seen_lead': tsum(mid, 'seen_lead'), 'seen_cont': tsum(mid, 'seen_cont'),
                     'raised_pct': round(100 * sum(1 for d in mid if d['y_due'] >= 1) / max(1, len(mid)), 1),
                     'abs_az_due': summ([abs(d['due_az']) for d in mid if d.get('due_az') is not None]),
                     'unseen_at_due_pct': round(100 * sum(1 for d in mid if not d.get('due_seen')) / max(1, len(mid)), 1),
                     'arrival': dict(Counter(d['arrival'] for d in mid))}

    # ------------------------------------------------------------------ obstacles on screen (masks) + frames
    boxes = []
    for o in ob:
        for lo, hi in F.obstacle_boxes(o):
            boxes.append((lo[2], hi[2], box_corners(lo, hi)))
    shell_tri = None
    if not builtin:
        ids = [k for k, n in enumerate(world.names) if E.is_obstacle(n) and n.startswith('Shell')]
        sel = np.isin(world.name, ids) & ~world.collider
        shell_tri = world.tri[sel].astype(float)
        shell_glass = world.glass[sel]
        shell_z = shell_tri[:, :, 2]
        R['shell_triangles'] = int(len(shell_tri))
    frames = []
    f0 = int(math.floor((t_first_due - 2.0) * 2)); f1 = int(math.ceil((t_last_due + 1.0) * 2))
    for fi in range(max(0, f0), f1 + 1):
        t = fi * 0.5
        i = fi * 10
        eye = eye_at(i)
        vis = []
        for e in en:
            r = samp[e['id']].get(i)
            if r is not None and r['seen']:
                vis.append((e, r))
        rd = [(e, r) for e, r in vis if r['deg'] >= READ_DEG]
        # obstacle mask
        m = Image.new('1', (MW, MH), 0); dr = ImageDraw.Draw(m)
        nearest = None
        for zlo, zhi, C in boxes:
            if zhi < eye[2] + 0.15 or zlo > eye[2] + F.FOG:
                continue
            nearest = min(nearest, zlo - eye[2]) if nearest is not None else zlo - eye[2]
            Cc = C - eye
            for f in BOXF:
                draw_poly(dr, [Cc[k] for k in f])
        coll_cover = float(np.asarray(m).mean())
        shell_cover = shell_opaque = None
        if shell_tri is not None:
            k = (shell_z.max(1) > eye[2] + 0.15) & (shell_z.min(1) < eye[2] + F.FOG)
            m2 = Image.new('1', (MW, MH), 0); d2 = ImageDraw.Draw(m2)
            m3 = Image.new('1', (MW, MH), 0); d3 = ImageDraw.Draw(m3)
            for tri, g in zip(shell_tri[k], shell_glass[k]):
                P = [p - eye for p in tri]
                draw_poly(d2, P)
                if not g:
                    draw_poly(d3, P)
            shell_cover = float(np.asarray(m2).mean()); shell_opaque = float(np.asarray(m3).mean())
        # enemy silhouettes (0.5 m wide)
        areas = []
        for e, r in vis:
            wpx = MF * 0.5 / r['ahead']; hpx = MF * (r['px'] / F.FOCAL)
            areas.append(min(1.0, wpx * hpx / (MW * MH)))
        frames.append({'t': t, 'n_seen': len(vis), 'n_read': len(rd),
                       'ids': [e['id'] for e, r in rd],
                       'az': [round(r['az'], 1) for e, r in rd], 'el': [round(r['el'], 1) for e, r in rd],
                       'ahead': [round(r['ahead'], 1) for e, r in rd], 'deg': [round(r['deg'], 1) for e, r in rd],
                       'coll': round(coll_cover, 4), 'shell': None if shell_cover is None else round(shell_cover, 4),
                       'shell_opaque': None if shell_opaque is None else round(shell_opaque, 4),
                       'en_area': round(sum(areas), 5), 'en_max': round(max(areas, default=0.0), 5),
                       'obst_ahead': None if nearest is None else round(nearest, 1)})
    NF = len(frames)

    # density classes from the chart alone: 4-bar blocks by enemies due
    def block_of(t):
        b = max(0, int(np.searchsorted(bars, t + 1e-3, 'right')) - 1)
        return b // 4
    cnt = Counter(block_of(e['t_due']) for e in en)
    blocks = sorted({block_of(f['t']) for f in frames})
    vals = [cnt.get(b, 0) for b in blocks]
    nz = [v for v in vals if v > 0]
    med = st.median(nz) if nz else 0
    cls = {b: ('dense' if cnt.get(b, 0) >= med else 'thin' if cnt.get(b, 0) < 0.5 * med else 'mid') for b in blocks}
    for f in frames:
        f['cls'] = cls[block_of(f['t'])]

    def share(fs, pred):
        return round(100 * sum(1 for f in fs if pred(f)) / max(1, len(fs)), 1)

    def gaps(fs_all):
        out, cur = [], None
        for f in fs_all:
            if f['n_read'] == 0:
                cur = [f['t'], f['t']] if cur is None else [cur[0], f['t']]
            elif cur is not None:
                out.append(cur); cur = None
        if cur is not None:
            out.append(cur)
        return sorted(((round(b - a + 0.5, 1), a) for a, b in out), reverse=True)

    g = gaps(frames)
    R['frames'] = {
        'n': NF,
        'readable_share': share(frames, lambda f: f['n_read'] >= 1),
        'seen_share': share(frames, lambda f: f['n_seen'] >= 1),
        'readable_share_dense': share([f for f in frames if f['cls'] == 'dense'], lambda f: f['n_read'] >= 1),
        'readable_share_mid': share([f for f in frames if f['cls'] == 'mid'], lambda f: f['n_read'] >= 1),
        'readable_share_thin': share([f for f in frames if f['cls'] == 'thin'], lambda f: f['n_read'] >= 1),
        'class_share': {c: share(frames, lambda f, c=c: f['cls'] == c) for c in ('dense', 'mid', 'thin')},
        'longest_gaps': g[:6],
        'gaps_over_2s': sum(1 for d, _ in g if d > 2.0), 'gaps_over_4s': sum(1 for d, _ in g if d > 4.0),
        'gap_s_per_min_over_2s': round(60 * sum(d for d, _ in g if d > 2.0) / (NF * 0.5), 1),
        'longest_gap_in_dense': max((d for d, a in g if cls[block_of(a)] == 'dense'), default=0),
        'n_read_hist': {str(k) if k < 5 else '5+': share(frames, (lambda f, k=k: f['n_read'] == k) if k < 5 else (lambda f: f['n_read'] >= 5)) for k in range(6)},
        'n_read_mean_when_any': round(float(np.mean([f['n_read'] for f in frames if f['n_read']] or [0])), 2),
        'n_read_p90': q([f['n_read'] for f in frames], 90),
        'tallest_deg_when_any': summ([max(f['deg']) for f in frames if f['n_read']]),
        'nearest_m_when_any': summ([min(f['ahead']) for f in frames if f['n_read']]),
    }
    # 3. arrangement when two or more readable
    arr = Counter(); azs, els, dps, same = [], [], [], 0
    multi = [f for f in frames if f['n_read'] >= 2]
    for f in multi:
        a = max(f['az']) - min(f['az']); el = max(f['el']) - min(f['el']); dp = max(f['ahead']) - min(f['ahead'])
        azs.append(a); els.append(el); dps.append(dp)
        sides = {(-1 if x < -3 else 1 if x > 3 else 0) for x in f['az']}
        one_side = len(sides - {0}) <= 1
        same += one_side
        if a < 8 and el < 6:
            k = 'cluster (one spot)'
        elif a < 8:
            k = 'column (stacked)'
        elif el < 5:
            k = 'row (one height)'
        else:
            k = 'spread (both)'
        arr[k] += 1
    R['arrange'] = {'frames_multi_share': round(100 * len(multi) / max(1, NF), 1),
                    'az_spread': summ(azs), 'el_spread': summ(els), 'depth_spread': summ(dps),
                    'one_side_share': round(100 * same / max(1, len(multi)), 1),
                    'kinds': {k: round(100 * v / max(1, len(multi)), 1) for k, v in arr.most_common()}}
    # groups due on one beat
    by = defaultdict(list)
    for d in per:
        by[round(d['t_due'] / 0.12)].append(d)
    sizes = Counter(min(4, len(v)) for v in by.values())
    ng = sum(sizes.values())
    grp = [v for v in by.values() if len(v) >= 2]
    R['groups'] = {'moments': ng, 'size_share': {str(k) if k < 4 else '4+': round(100 * v / ng, 1) for k, v in sorted(sizes.items())},
                   'enemies_in_groups_pct': round(100 * sum(len(v) for v in grp) / max(1, len(per)), 1),
                   'group_x_spread_m': summ([max(d['x_due'] for d in v) - min(d['x_due'] for d in v) for v in grp]),
                   'group_one_side_pct': round(100 * sum(1 for v in grp if len({(d['x_due'] > 0.75) - (d['x_due'] < -0.75) for d in v} - {0}) <= 1) / max(1, len(grp)), 1),
                   'group_same_height_pct': round(100 * sum(1 for v in grp if max(d['y_due'] for d in v) - min(d['y_due'] for d in v) < 1) / max(1, len(grp)), 1),
                   'group_same_depth_pct': round(100 * sum(1 for v in grp if max(d['ahead_due'] for d in v) - min(d['ahead_due'] for d in v) < 2) / max(1, len(grp)), 1)}

    # 4. obstacles
    cov_key = 'coll'
    R['obst'] = {
        'coll_mean_pct': round(100 * float(np.mean([f['coll'] for f in frames])), 2),
        'coll_over5_share': share(frames, lambda f: f['coll'] > 0.05),
        'coll_over15_share': share(frames, lambda f: f['coll'] > 0.15),
        'coll_any_share': share(frames, lambda f: f['coll'] > 0.002),
        'coll_largest_share': share(frames, lambda f: f['coll'] > 0.01 and f['coll'] > f['en_area']),
        'coll_largest_share_of_enemy_frames': share([f for f in frames if f['n_seen']], lambda f: f['coll'] > 0.01 and f['coll'] > f['en_area']),
        'enemy_area_mean_pct': round(100 * float(np.mean([f['en_area'] for f in frames])), 3),
        'enemy_frames_with_obstacle_within_8m': share([f for f in frames if f['n_read']], lambda f: f['obst_ahead'] is not None and f['obst_ahead'] < 8),
    }
    if not builtin:
        R['obst'].update({
            'shell_mean_pct': round(100 * float(np.mean([f['shell'] for f in frames])), 2),
            'shell_opaque_mean_pct': round(100 * float(np.mean([f['shell_opaque'] for f in frames])), 2),
            'shell_over5_share': share(frames, lambda f: f['shell'] > 0.05),
            'shell_over15_share': share(frames, lambda f: f['shell'] > 0.15),
            'shell_largest_share': share(frames, lambda f: f['shell'] > 0.01 and f['shell'] > f['en_area']),
            'shell_largest_share_of_enemy_frames': share([f for f in frames if f['n_seen']], lambda f: f['shell'] > 0.01 and f['shell'] > f['en_area']),
        })

    # 5. arrivals and runners
    ar = Counter(d['arrival'] for d in per)
    R['arrival'] = {k: round(100 * v / len(per), 1) for k, v in ar.most_common()}
    run = [d for d in per if d['arrival'] in ('runs_in', 'rides') and d.get('run_angle') is not None]
    def rshare(pred, base=None):
        base = run if base is None else base
        return round(100 * sum(1 for d in base if pred(d)) / max(1, len(base)), 1)
    R['runners'] = {
        'n': len(run), 'per_min': round(60 * len(run) / span, 1),
        'angle': summ([d['run_angle'] for d in run]),
        'angle_hist': hist([d['run_angle'] for d in run], [0, 10, 25, 50, 75, 181], ['straight <10', '10-25', 'diagonal 25-50', '50-75', 'across 75+']),
        'run_m': summ([d['run_m'] for d in run]), 'run_s': summ([d['run_s'] for d in run]),
        'stop_ahead': summ([d['ahead_due'] for d in run]), 'stop_abs_x': summ([abs(d['x_due']) for d in run]),
        'stop_in_lane_pct': rshare(lambda d: abs(d['x_due']) <= 1.5 and d['ahead_due'] <= 2.0),
        'stop_1p2_5_pct': rshare(lambda d: 1.2 <= d['ahead_due'] <= 5.0),
        'stop_1p2_5_fire_pct': rshare(lambda d: 1.2 <= d['ahead_due'] <= 5.0 and d['fire'] is not None),
        'stop_1p2_5_fire_n': sum(1 for d in run if 1.2 <= d['ahead_due'] <= 5.0 and d['fire'] is not None),
        'stop_5_9_pct': rshare(lambda d: 5.0 < d['ahead_due'] <= 9.0),
        'stop_9_13_pct': rshare(lambda d: 9.0 < d['ahead_due'] <= 13.0),
        'stop_over13_pct': rshare(lambda d: d['ahead_due'] > 13.0),
        'inward_pct': rshare(lambda d: d['run_inward']),
        'fire_before_due_pct': rshare(lambda d: d['fire'] is not None and d['fire'] < d['t_due'] - 0.05),
        'punched_pct': rshare(lambda d: d['how'] in ('punch', 'strike')),
    }
    close = [d for d in per if d['ahead_due'] is not None and d['ahead_due'] <= 5.0]
    R['close'] = {'n': len(close), 'per_min': round(60 * len(close) / span, 1),
                  'share_of_enemies': round(100 * len(close) / len(per), 1),
                  'in_lane_pct': round(100 * sum(1 for d in close if abs(d['x_due']) <= 1.5) / max(1, len(close)), 1),
                  'fires_pct': round(100 * sum(1 for d in close if d['fire'] is not None) / max(1, len(close)), 1),
                  'arrival': dict(Counter(d['arrival'] for d in close))}
    R['how'] = dict(Counter(d['how'] for d in per))
    R['hits'] = {str(k): round(100 * v / len(per), 1) for k, v in sorted(Counter(d['hits'] for d in per).items())}

    # 6. histograms (all enemies)
    de = [0, 2, 5, 8, 9.5, 13, 17, 22, 200]
    dl = ['<2', '2-5', '5-8', '8-9.5', '9.5-13', '13-17', '17-22', '22+']
    R['hist'] = {
        'depth_due': hist([d['ahead_due'] for d in per], de, dl),
        'depth_due_shot': hist([d['ahead_due'] for d in shots], de, dl),
        'depth_first_seen': hist([d.get('first_ahead') for d in per], de, dl),
        'depth_spawn': hist([d['spawn_ahead'] for d in per], de, dl),
        'height_due': hist([d['y_due'] for d in per], [-50, -0.5, 0.5, 3, 5, 7, 50], ['below', 'floor', '1-3 m', '4 m', '5-7 m', '8 m+']),
        'abs_x_due': hist([abs(d['x_due']) for d in per], [0, 0.75, 2.25, 3.75, 5.25, 7.5, 50], ['0', '1.5', '3', '4.5', '6', '9+']),
        'side': {'left': round(100 * sum(1 for d in per if d['x_due'] < -0.75) / len(per), 1),
                 'centre': round(100 * sum(1 for d in per if abs(d['x_due']) <= 0.75) / len(per), 1),
                 'right': round(100 * sum(1 for d in per if d['x_due'] > 0.75) / len(per), 1)},
        'due_az_abs': summ([abs(d['due_az']) for d in shots if d.get('due_az') is not None]),
        'due_el': summ([d['due_el'] for d in shots if d.get('due_el') is not None]),
    }
    # 7. figures
    R['figures'] = {'error': 'figure counts are not part of the gates'}
    nb = Counter(max(0, int(np.searchsorted(bars, e['t_due'] + 1e-3, 'right')) - 1) for e in en)
    ob_b = Counter(max(0, int(np.searchsorted(bars, o['t_contact'] + 1e-3, 'right')) - 1) for o in ob)
    b0 = min(nb); b1 = max(nb)
    R['bars'] = {'span': b1 - b0 + 1,
                 'no_enemy_pct': round(100 * sum(1 for b in range(b0, b1 + 1) if nb.get(b, 0) == 0) / (b1 - b0 + 1), 1),
                 'empty_pct': round(100 * sum(1 for b in range(b0, b1 + 1) if nb.get(b, 0) == 0 and ob_b.get(b, 0) == 0) / (b1 - b0 + 1), 1),
                 'obstacle_only_pct': round(100 * sum(1 for b in range(b0, b1 + 1) if nb.get(b, 0) == 0 and ob_b.get(b, 0) > 0) / (b1 - b0 + 1), 1)}
    out = Path(F.HERE) / 'data' / f'{name}.json'
    json.dump({'summary': R, 'targets': per, 'frames': frames}, open(out, 'w'), default=float, separators=(',', ':'))
    print(f'[{name} {time.time() - T0:4.0f}s] done', flush=True)
    return R


if __name__ == '__main__':
    for n in sys.argv[1:]:
        measure(n)
