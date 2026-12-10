#!/usr/bin/env python3
"""Place-and-placement gates (the study of the built-in levels (docs/gates.md): W1-W7, P1-P9) for one built custom level ZIP.

    python3 -m gunkata.gates.place_gates ZIP [--kind built|open|punch] [--json OUT] [--declare DECL.json]
                             [--set KEY=VALUE ...] [--all] [--no-cache]
    (python3 -m gunkata gates runs it with the shipped bounds, gunkata/data/reference/gates.json after_build)

Desk measurement only. Every measure is the study's own code, imported (never edited):
  place      gunkata/gates/place.py      (gaps at body height, lane walls and roof per 4 m, on the study's 0.5 m grid:
                                          layout/tools/grids.OursGrid, moving props posed at the enemy's moment)
  staging    layout/tools/analyze.enemy_record via pack/build_pack.enemy_event (hidden at spawn, nearest 1 m tall thing)
  look       gunkata/gates/measure_look.py   (the reviewers' desk camera: seen/readable, yaw at appear/due, air gaps,
                                          runner angles, groups on one beat)
  rules      gunkata/gates/fire.py + the finer cuts the study made of it (shots on a perfect run, first
                                          shots, C pairs with 'both on screen')
The ZIP's own tempo grid (check_paths.tempo_grid) stands in for the study's music table (no audio is read).

Kinds: built (a built-world level; default); punch (built-world, and P3's "end in the lane" cap is waived);
open (an open stage, the study, open stages, which supersedes section 7: W2 becomes "no wall within 4 m for half the
route" plus drawn path edges / ground marks / a populated middle distance / eight places, which cannot be measured
yet; P1's "out of nothing" is not used to gate it; P2 and P3 are reported only; P4 gates symmetry about the path, not
width; P6 is the arm's-length punch figure on the centre line, or none; P8 asks for one 15 s passage that drops the
obstacles and the arm's-length enemies together instead of three 4 s gaps).
Statuses: PASS / FAIL (a gate), REPORT (measured, no gate), CHECK (a human must look), N/A, and "cannot be measured
yet" (the gate depends on props, slabs, path edges, colour or the music, which neither the ZIP's voxel grid nor the
chart holds).
Writes only the cache (placegate/cache/) and --json. Exit status 0 always (it is a report).
"""
import argparse, hashlib, io, json, math, os, statistics as st, sys, time
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
HERE = REPO / 'local-scenes' / '.gates-cache'      # measurements of built ZIPs (derived from them; git-ignored)

# ----------------------------------------------------------------------------------------------- gate defaults
# Defaults from the study of the built-in levels; gunkata/data/reference/gates.json (after_build) overrides them.
CFG = {
    # W1 classes (section 7, W1)
    'tight_both': 4.0, 'tight_one': 2.0, 'hall_both': 8.0, 'hall_roof': 0.5, 'open_none': 12.0,
    'w1_decl_tol': 10.0,            # percentage points per class
    'w1_merge_s': 4.0,              # stretches shorter than this merge into a neighbour in the printed sequence
    # W2
    'w2_street_max': 35.0, 'w2_wall2_min': 15.0, 'w2_open12_min': 50.0,
    # W5
    'w5_open_lo': 1.0, 'w5_open_hi': 2.0,
    # P1
    'p1_tighthall_max': 10.0, 'p1_level_max': 25.0, 'p1_open_free_max': 10.0, 'p1_anchor_m': 2.0,
    'p1_formation': 'centre',       # 'centre' (study: on the centre line / a row across it) or 'row' (proposed: any row at one depth)
    'p1c_min_n': 0,                 # gate P1c only with this many enemies in open stretches (proposed: 20)
    # W2b, P1b, P2a, P2b: 'route' = over the whole route (study) or 'nonopen' = over the stretches that are not open (proposed)
    'built_scope': 'route',
    # P2
    'p2_hidden_min': 30.0, 'p2_run_min': 55.0,
    # P3
    'p3_cross_min': 30.0, 'p3_cross_deg': 25.0, 'p3_endx_lo': 2.0, 'p3_endx_hi': 4.0, 'p3_lane_max': 35.0,
    # P4
    'p4_both_min': 30.0, 'p4_width_min': 4.0, 'p4_depth_min': 50.0,
    # P5
    'p5_wide_min': 3.0, 'p5_wide_x': 7.5,
    # P6
    'p6_near_lo': 10.0, 'p6_near_hi': 45.0, 'p6_near_m': 6.0, 'p6_beside_min': 45.0,     # beside_min: (proposed)
    # P7
    'p7_appear_deg': 45.0, 'p7_appear_max': 5.0, 'p7_due45_max': 15.0, 'p7_due60_max': 2.0,
    # P8
    'p8_air_min': 13.0, 'p8_gaps4_min': 3,
    # P9 (section 3.2)
    'p9_pop25_none_m': 4.0, 'p9_pop25_m': 6.0, 'p9_pop25_max': 2,
    'p9_pop50_none_m': 7.5,
    'p9_pop5m_max': 2, 'p9_pop5m_wait': 1.0,
    'p9_run05_m': 9.0,
    'p9_stand25_max': 0,
    'p9_run25_max': 0, 'p9_run5_max': 6,
    # open-stage variants (the study, open stages); numbers marked (proposed) are calibrated on Nobody Wants You alone
    'open_w2_clear4_min': 50.0,     # no wall at body height within 4 m, % of the route
    'open_p4_sym_min': 40.0,        # groups symmetric about the path or files on it, % (proposed: NWY 44)
    'open_p6_near_none': 3.0,       # below this % of enemies at arm's length on the centre line = 'no near band'
    'open_p6_first_s': 20.0,        # the near figure stated within this many s of the first enemy
    'open_p8_passage_s': 15.0,      # one passage at least this long with no arm's-length enemy and few obstacles
    'open_p8_obst_frac': 0.34,      # 'few obstacles' = at most this share of the level's obstacle rate (proposed)
    'p9_pairs_min_max': 2.5, 'p9_files_max': 8, 'p9_towers_max': 2, 'p9_tower_pitch': 8.0,
}

CACHE_VERSION = 6


# ----------------------------------------------------------------------------------------------- measuring
def _imports():
    from . import fplib as F
    from . import place as PL
    from . import measure_look as ML
    from . import fire as R
    from gunkata.study import pack as BP
    from gunkata.study.layout import analyze, grids, layout_lib as L
    from tools import check_paths as CPth
    return F, PL, ML, R, BP, analyze, grids, L, CPth


from gunkata.body import pack as BODY


def zip_chart(zp, grid):
    """Pack chart of a ZIP (build_pack.build_zip's path) on the ZIP's own tempo grid."""
    F, PL, ML, R, BP, analyze, grids, L, CPth = _imports()
    en = grid.enemies()
    recs = json.loads(json.dumps([analyze.enemy_record(grid, e) for e in en], default=float))
    obst = grid.obstacles()
    dur = grid.scene.duration
    tg = CPth.tempo_grid(str(zp))
    start, spb = tg if tg else (0.0, 0.5)
    k0 = int(math.ceil(start / spb)) + 4
    n = int((dur + 8 - start) / spb) + k0 + 8
    bt = [round(start + (i - k0) * spb, 4) for i in range(n)]
    bars = [{'bar': (i - k0) // 4, 'beat': i, 't': bt[i]} for i in range(k0 % 4, n, 4)]
    g = {'bpm': 60.0 / spb, 'beat_times': bt, 'bars': bars, 'beats_per_bar': 4, 'note': 'ZIP tempo grid'}
    clock = BP.Clock(g)
    lead = max(1, math.ceil(.5 / spb - .05))      # Chart.pop_lead: the same rule as gunkata.body.pack.from_zip

    marks = BODY.due_marks(zp)

    def due_rule(e, seq, cue, snapped, clk):
        # the designer's time (a measured, off-grid note stays where it was put), not the next grid beat
        key = (round(cue, 3), '%d,%d' % (round(e['col']), round(e['row'])), seq)
        if key in marks:
            return marks[key]       # a lead of its own, recorded by the level
        if seq.startswith(('BeatSpawn', '__RobotLand')):
            return clk.time(clk.beat(cue) + lead)
        return cue
    evs = [BP.enemy_event(e, r, clock, i, due_rule) for i, (e, r) in enumerate(zip(en, recs))]
    evs += BP.obstacle_events(obst, clock, 0)
    evs.sort(key=lambda v: (v.get('t_due', v.get('t_contact')), v['id']))
    return {'id': Path(zp).stem, 'origin': 'ours', 'duration': round(dur, 2), 'grid': g, 'music': {}, 'events': evs}


def place_measures(chart, grid):
    """place.py run(), on a given chart and grid (same code path, returned instead of written)."""
    F, PL, ML, R, BP, analyze, grids, L, CPth = _imports()
    recs = []
    for e in chart['events']:
        if e['kind'] == 'obstacle' or not e.get('path') or e['kind'] == 'bomb':
            continue
        p0 = np.array(e['path'][0][1:], float); t0 = e['path'][0][0]
        pd = F.pos_at(e['path'], e['t_due']); td = e['t_due']
        r = {'id': e['id'], 'arrival': e['arrival'], 'hits': e['hits'], 't_due': td, 't_appear': e['t_appear'],
             'x_due': e['x_due'], 'y_due': e['y_due'], 'ahead_due': e['ahead_due'], 'run_m': e.get('run_m'),
             'stand': e['staging'].get('stand'), 'staging': e['staging'].get('staging'), 'hidden': e['staging'].get('hidden_at_spawn'),
             'near_spawn': e['staging'].get('near_spawn'), 'near_action': e['staging'].get('near_action'),
             'emerge': e['staging'].get('emerge'), 'ahead_spawn': float(p0[2] - 3 * t0),
             'x_spawn': float(p0[0]), 'y_spawn': float(p0[1]), 'z_spawn': float(p0[2]), 'etype': e.get('etype'), 'seq': e.get('seq')}
        for lab, P, t in (('s', p0, t0), ('d', pd, td)):
            g, off, _ = grid.window(min(P[2], 3 * t) - 4, P[2] + 34, t)
            gl, gr = PL.gaps(g, off, P)
            r[f'gapL_{lab}'], r[f'gapR_{lab}'] = gl, gr
            r[f'behind_{lab}'] = PL.behind(g, off, np.array([0, 1.65, 3 * t]), P)
        recs.append(r)
    C = L.CELL
    solid = grid.solid
    y0, y1 = PL.iy(0.75), PL.iy(2.5) + 1
    r0, r1 = PL.iy(2.6), PL.iy(15.0)
    x_l, x_r = PL.ix(-1.0), PL.ix(1.0) + 1
    body = solid[:, y0:y1, :].any(1)
    lane = []
    zend = chart['duration'] * 3
    cx0 = PL.ix(0.0)
    for z in np.arange(0, zend, 4.0):
        a = int((z - L.Z0) / C); b = int((z + 4 - L.Z0) / C)
        if b > body.shape[0]:
            break
        L_, R_ = [], []
        for k in range(a, b):
            row = body[k]
            right = np.nonzero(row[cx0:])[0]; left = np.nonzero(row[:cx0][::-1])[0]
            R_.append(min(16.0, (right[0] + .5) * C) if len(right) else 16.0)
            L_.append(min(16.0, (left[0] + .5) * C) if len(left) else 16.0)
        roof = float(solid[a:b, r0:r1, x_l:x_r].any(axis=(1, 2)).mean())
        lane.append({'z': float(z), 't': float(z / 3), 'L': float(np.median(L_)), 'R': float(np.median(R_)), 'roof': roof})
    return {'enemies': recs, 'lane': lane, 'duration': chart['duration']}


def look_measures(name, chart, world):
    """measure_look.measure() on a given chart and world (fplib's loaders swapped for the call; output to cache/)."""
    F, PL, ML, R, BP, analyze, grids, L, CPth = _imports()
    saved = (F.load_chart, F.load_world, list(F.OURS), F.HERE)
    (HERE / 'data').mkdir(parents=True, exist_ok=True)
    try:
        F.load_chart = lambda n: chart
        F.load_world = lambda n, c: world
        F.OURS.append(name)
        F.HERE = HERE
        ML.measure(name)
    finally:
        F.load_chart, F.load_world, F.HERE = saved[0], saved[1], saved[3]
        F.OURS[:] = saved[2]
    p = HERE / 'data' / f'{name}.json'
    d = json.load(open(p))
    p.unlink()
    return d


def deep_measures(foes):
    """The study's per-level cuts of the fire rules (copied unchanged) + fire.rule_b's pop-ins within 5 m."""
    from . import fire as R
    span = max(f.due for f in foes) - min(f.due for f in foes)
    shots, firsts = [], []
    for f in foes:
        if not f.fires or R.is_guard(f):
            continue
        moves = bool(f.path and f.path.length >= .3)
        popin = f.seq.startswith('BeatSpawn') or not moves
        p_due = f.pos(f.due); ah_due = p_due[2] - 3 * f.due
        punch = abs(p_due[0]) <= 0.6 and 0.6 <= ah_due <= 1.4
        for t in R.shots_alive(f):
            p = f.pos(t); v = float(np.linalg.norm(f.pos(t + .025) - f.pos(t - .025)) / .05)
            shots.append({'i': f.i, 't': float(t), 'due': float(f.due), 'seq': f.seq, 'etype': f.etype, 'd': float(np.linalg.norm(f.aim(t) - R.head(t))),
                          'x': float(p[0]), 'y': float(p[1]), 'ahead': float(p[2] - 3 * t),
                          'still': v < 0.5, 'after_spawn': t - f.spawn, 'before_due': f.due - t, 'popin': popin,
                          'punch': punch, 'first': t == min(f.fires)})
        tf = min(f.fires)
        firsts.append({'i': f.i, 'seq': f.seq, 'after_spawn': tf - f.spawn, 'd': float(np.linalg.norm(f.aim(tf) - R.head(tf))),
                       'popin': popin, 'alive': tf <= f.due + .15})
    fs = sorted(foes, key=lambda f: f.due); pairs = []
    for i, a in enumerate(fs):
        for b in fs[i + 1:]:
            if b.due - a.due > R.C_DT:
                break
            if R.is_guard(a) and R.is_guard(b):
                continue
            t = max(a.due, b.spawn, a.spawn)
            h = R.head(t); va, vb = a.aim(t) - h, b.aim(t) - h
            if va[2] < .3 or vb[2] < .3:
                continue
            ya, pa = R.bearing(va); yb, pb = R.bearing(vb)
            ang = math.degrees(math.acos(max(-1, min(1, float(np.dot(va, vb) / np.linalg.norm(va) / np.linalg.norm(vb))))))
            dyaw = abs(ya - yb)
            if ang >= 12 and dyaw >= 12:
                continue
            pairs.append({'ia': a.i, 'ib': b.i, 'ang': ang, 'dyaw': dyaw, 'dpitch': abs(pa - pb),
                          'ddist': abs(float(np.linalg.norm(va) - np.linalg.norm(vb))), 'dh': abs(float(va[1] - vb[1])),
                          'together': b.spawn <= a.due - 0.1, 't': float(a.due), 't2': float(b.due),
                          'pa': [round(float(x), 1) for x in (a.pos(t)[0], a.pos(t)[1], a.pos(t)[2] - 3 * t)],
                          'pb': [round(float(x), 1) for x in (b.pos(t)[0], b.pos(t)[1], b.pos(t)[2] - 3 * t)]})
    _, pops = R.rule_b(foes)
    labels = {}
    for f in foes:
        try:
            labels[f.i] = f.label()
        except Exception:
            labels[f.i] = f'{f.etype} {f.seq}'
    return {'span': span, 'shots': shots, 'firsts': firsts, 'pairs': pairs, 'popins5': pops, 'labels': labels,
            'foe_cue': {f.i: float(f.cue) for f in foes}}


def measure_zip(zp, use_cache=True, log=print):
    zp = Path(zp).resolve()
    stt = zp.stat()
    key = hashlib.sha1(f'{zp}|{stt.st_size}|{stt.st_mtime}|{CACHE_VERSION}'.encode()).hexdigest()[:16]
    cache = HERE / f'{zp.stem.replace(" ", "_")}_{key}.json'
    if use_cache and cache.exists():
        return json.load(open(cache))
    F, PL, ML, R, BP, analyze, grids, L, CPth = _imports()
    E = F.E
    t0 = time.time()
    quiet = io.StringIO()
    with redirect_stdout(quiet):
        grid = grids.OursGrid(str(zp))
    log(f'  [{time.time() - t0:5.0f}s] grid')
    chart = zip_chart(zp, grid)
    log(f'  [{time.time() - t0:5.0f}s] staging ({sum(e["kind"] != "obstacle" for e in chart["events"])} enemies)')
    place = place_measures(chart, grid)
    log(f'  [{time.time() - t0:5.0f}s] place')
    del grid
    with redirect_stdout(quiet):
        world = E.World(str(zp))
    name = 'pg_' + key
    with redirect_stdout(quiet):
        look = look_measures(name, chart, world)
    log(f'  [{time.time() - t0:5.0f}s] look')
    foes, _g = R.load(str(zp), world)
    deep = deep_measures(foes)
    log(f'  [{time.time() - t0:5.0f}s] rules')
    # pack event id e{i} <-> fire.py foe i (both enumerate beat_data in order); keep labels only where the cues agree
    lab = {}
    for e in chart['events']:
        if e['kind'] == 'obstacle':
            continue
        i = int(e['id'][1:])
        if i in deep['labels'] and abs(deep['foe_cue'][i] - e['t_cue']) < 0.02:
            lab[e['id']] = deep['labels'][i]
    M = {'zip': str(zp), 'title': zp.stem, 'duration': chart['duration'], 'place': place,
         'obstacles': [o['t_contact'] for o in chart['events'] if o['kind'] == 'obstacle'],
         'look': {'summary': look['summary'], 'targets': look['targets'], 'frames': look['frames']},
         'deep': {k: v for k, v in deep.items() if k not in ('labels', 'foe_cue')}, 'labels': lab,
         'deep_labels': {str(k): v for k, v in deep['labels'].items()},
         'chart': {k: chart[k] for k in ('id', 'duration', 'grid', 'events')}}     # for gunkata/gates/rules.py
    cache.parent.mkdir(parents=True, exist_ok=True)
    json.dump(M, open(cache, 'w'), default=float, separators=(',', ':'))
    return json.loads(json.dumps(M, default=float))


# ----------------------------------------------------------------------------------------------- gates
def lane_rows(M, cfg):
    E = M['place']['enemies']
    t0 = min(e['t_due'] for e in E); t1 = max(e['t_due'] for e in E)
    rows = [dict(w) for w in M['place']['lane'] if t0 - 2 <= w['t'] <= t1 + 2]
    for w in rows:
        w['c'] = w1_class(w, cfg)
        w['pc'] = pt_class(w)
    return rows


def w1_class(w, cfg):
    l, r = w['L'], w['R']
    if l <= cfg['tight_both'] and r <= cfg['tight_both'] and min(l, r) <= cfg['tight_one']:
        return 'tight'
    if l <= cfg['hall_both'] and r <= cfg['hall_both'] and w['roof'] >= cfg['hall_roof']:
        return 'hall'
    if min(l, r) > cfg['open_none']:
        return 'open'
    if l <= cfg['hall_both'] and r <= cfg['hall_both']:
        return 'street'
    return 'side'


def pt_class(w):
    """place_tables.py's enclosure class (used by W2's 'street' share)."""
    if w['L'] <= 4 and w['R'] <= 4:
        return 'tight'
    if w['L'] <= 8 and w['R'] <= 8:
        return 'street'
    if min(w['L'], w['R']) <= 6:
        return 'edge'
    return 'open'


SLAB_S = 4.0 / 3.0


def stretches(rows, merge_s):
    runs = []
    for w in rows:
        if runs and runs[-1][0] == w['c']:
            runs[-1][2] += SLAB_S
        else:
            runs.append([w['c'], w['t'], SLAB_S])
    if merge_s > 0:
        changed = True
        while changed and len(runs) > 1:
            changed = False
            i = min(range(len(runs)), key=lambda k: runs[k][2])
            if runs[i][2] >= merge_s:
                break
            nb = [j for j in (i - 1, i + 1) if 0 <= j < len(runs)]
            j = max(nb, key=lambda k: runs[k][2])
            if j < i:
                runs[j][2] += runs[i][2]
            else:
                runs[j][1] = runs[i][1]; runs[j][2] += runs[i][2]
            del runs[i]
            # join equal neighbours
            k = 0
            while k < len(runs) - 1:
                if runs[k][0] == runs[k + 1][0]:
                    runs[k][2] += runs[k + 1][2]; del runs[k + 1]
                else:
                    k += 1
            changed = True
    return [{'class': c, 't': round(t, 1), 's': round(s, 1)} for c, t, s in runs]


def seq_str(seq):
    return ' > '.join(f"{s['class']} {s['s']:.0f}s" for s in seq)


def pct(a, b):
    return 100.0 * a / b if b else float('nan')


def fmt(v, nd=1):
    if v is None or (isinstance(v, float) and v != v):
        return '-'
    if isinstance(v, (int, np.integer)):
        return str(v)
    return f'{v:.{nd}f}'


class Gate:
    def __init__(self, gid, name, value, rng, status, offenders=None, detail=''):
        self.d = {'id': gid, 'name': name, 'value': value, 'range': rng, 'status': status,
                  'offenders': offenders or [], 'detail': detail}


def enemy_line(M, rec_or_id, t, what, x=None, y=None, ahead=None, kind=None):
    return {'t': round(float(t), 2), 'kind': kind, 'x': None if x is None else round(float(x), 1),
            'y': None if y is None else round(float(y), 1), 'ahead': None if ahead is None else round(float(ahead), 1),
            'who': M.get('labels', {}).get(rec_or_id) if isinstance(rec_or_id, str) else None, 'what': what}


def evaluate(M, kind='built', cfg=None, decl=None):
    cfg = dict(CFG, **(cfg or {}))
    built = kind in ('built', 'punch')
    G = []
    P = M['place']['enemies']
    rows = lane_rows(M, cfg)
    nl = len(rows)
    cls = Counter(w['c'] for w in rows)
    share = {k: pct(cls[k], nl) for k in ('tight', 'hall', 'street', 'side', 'open')}
    seq = stretches(rows, cfg['w1_merge_s'])
    raw = stretches(rows, 0)
    longest = {k: max([s['s'] for s in raw if s['class'] == k], default=0.0) for k in ('tight', 'hall', 'open')}
    M['_route'] = {'shares': share, 'sequence': seq, 'longest_raw': longest,
                   'changes_per_min': 60 * (len(raw) - 1) / max(1.0, nl * SLAB_S)}
    # ---- W1
    det = ('shares % tight {tight:.0f} / hall {hall:.0f} / open {open:.0f} / street {street:.0f} / side {side:.0f}; '.format(**share)
           + 'longest unbroken tight {:.0f}s hall {:.0f}s open {:.0f}s'.format(longest['tight'], longest['hall'], longest['open']))
    if isinstance(decl, list):
        names = '; '.join(f"{p['name']} ({p['kind']}, {p['t0']:.1f}-{p['t1']:.1f}s)" for p in decl)
        G.append(Gate('W1', 'route: design places', names, 'reported', 'REPORT', [], det).d)
        seq = [dict(t=p['t0'], s=p['t1'] - p['t0'],
                    **{'class': p['kind'].split()[0].rstrip(',')}) for p in decl]
        M['_route']['sequence'] = seq
    elif decl:
        ds = decl.get('shares')
        if not ds:
            tot = sum(s for _, s in decl['stretches'])
            ds = defaultdict(float)
            for c, s in decl['stretches']:
                ds[c] += 100 * s / tot
        bad = [f"{c}: declared {ds.get(c, 0):.0f}% built {share.get(c, 0):.0f}%" for c in ('tight', 'hall', 'open')
               if abs(ds.get(c, 0) - share.get(c, 0)) > cfg['w1_decl_tol']]
        G.append(Gate('W1', 'route matches declared places', '; '.join(f"{c} {share[c]:.0f}%" for c in ('tight', 'hall', 'open')),
                      f"within {cfg['w1_decl_tol']:.0f} pts of declared", 'FAIL' if bad else 'PASS',
                      [{'what': b} for b in bad], det).d)
    else:
        G.append(Gate('W1', 'route: places (no declaration given)', seq_str(seq), 'tight/hall/open stretches 15-45 s', 'REPORT', [], det).d)
    # ---- W2
    pc = Counter(w['pc'] for w in rows)
    street = pct(pc['street'], nl)
    wall2 = pct(sum(1 for w in rows if min(w['L'], w['R']) <= 2), nl)
    open12 = pct(sum(1 for w in rows if min(w['L'], w['R']) > 12), nl)
    G.append(Gate('W2a', 'street-width share (both sides 4-8 m) %', street, f"<= {cfg['w2_street_max']:.0f}",
                  'PASS' if street <= cfg['w2_street_max'] else 'FAIL').d)
    nonopen = [w for w in rows if w['c'] != 'open']
    wall2_no = pct(sum(1 for w in nonopen if min(w['L'], w['R']) <= 2), len(nonopen))
    scoped = cfg['built_scope'] == 'nonopen'
    if built:
        v = wall2_no if scoped else wall2
        G.append(Gate('W2b', 'wall within 2 m, % of ' + ('the non-open route' if scoped else 'the route'), v, f">= {cfg['w2_wall2_min']:.0f} (built world)",
                      'PASS' if v >= cfg['w2_wall2_min'] else 'FAIL', [],
                      f'nothing within 12 m: {open12:.0f}%; ' + (f'over the whole route {wall2:.0f}%' if scoped else f'over the non-open route {wall2_no:.0f}%')).d)
    else:
        G.append(Gate('W2b', 'route with nothing within 12 m %', open12, f">= {cfg['w2_open12_min']:.0f} (open stage)",
                      'PASS' if open12 >= cfg['w2_open12_min'] else 'FAIL', [], f'wall within 2 m: {wall2:.0f}%').d)
    # ---- W3
    rank = {'tight': 0, 'hall': 1, 'street': 1.5, 'side': 2, 'open': 3, 'void': 3, 'mixed': 1.5}
    ch = [f"{b['t']:.0f}s {a['class']}->{b['class']}" for a, b in zip(seq, seq[1:]) if abs(rank[a['class']] - rank[b['class']]) >= 2]
    G.append(Gate('W3', 'changes of scale (merged route)', len(ch), '2-3 on the biggest moments (needs the music)', 'REPORT',
                  [], '; '.join(ch) if ch else 'none').d)
    # ---- W4, W6, W7
    G.append(Gate('W4', 'repeated anchor positions per place (bays, gaps, door, centre mark)', None, 'checklist', 'CHECK', [],
                  'a tight stretch offers one anchor per bay on a fixed pitch; a hall gaps in a partition and a lit door; an open stretch a marked centre line and one tall object').d)
    # ---- W5
    def kind_of(e, s):
        l, r = e[f'gapL_{s}'], e[f'gapR_{s}']
        if l is not None and r is not None and l <= 2.5 and r <= 2.5:
            return 'opening'
        if (l is not None and l <= 2) or (r is not None and r <= 2):
            return 'beside'
        if (l is None or l > 4) and (r is None or r > 4):
            return 'open'
        return 'near'
    ops = [e for e in P if kind_of(e, 's') == 'opening']
    if ops:
        wmed = float(np.median([e['gapL_s'] + e['gapR_s'] for e in ops]))
        off = [enemy_line(M, e['id'], e['t_appear'], f"opening {e['gapL_s'] + e['gapR_s']:.1f} m wide",
                          e.get('x_spawn', e['x_due']), e.get('y_spawn', e['y_due']), e['ahead_spawn'], e['arrival'])
               for e in ops if e['gapL_s'] + e['gapR_s'] > cfg['w5_open_hi']]
        G.append(Gate('W5', f'median opening width where an enemy appears in one (n {len(ops)}) m', wmed,
                      f"{cfg['w5_open_lo']}-{cfg['w5_open_hi']}", 'PASS' if cfg['w5_open_lo'] <= wmed <= cfg['w5_open_hi'] else 'FAIL', off).d)
    else:
        G.append(Gate('W5', 'median opening width where an enemy appears in one', None, f"{cfg['w5_open_lo']}-{cfg['w5_open_hi']}", 'N/A', [], 'no enemy appears in an opening').d)
    G.append(Gate('W6', 'obstacles in the place\'s own material, a step darker; a frame-filling wall <= ~5 s with a brighter opening ahead', None, 'checklist', 'CHECK').d)
    G.append(Gate('W7', 'set pieces in rests and at seams; the emptiest place holds the quietest passage or the biggest formation', None, 'checklist', 'CHECK').d)

    # ---- P1
    zrow = {}
    for w in rows:
        zrow[int(round(w['z'] / 4))] = w

    def stretch_at(e):
        z = e.get('z_spawn', e['ahead_spawn'] + 3 * e['t_appear'])
        w = zrow.get(int(math.floor(z / 4)))
        return w['c'] if w else None

    def nothing(e):
        return ((e['hidden'] or 0) < .67 and (e['near_spawn'] is None or e['near_spawn'] > cfg['p1_anchor_m'])
                and e['ahead_spawn'] <= 18 and e['arrival'] != 'drops')
    beat = defaultdict(list)
    for e in P:
        beat[round(e['t_due'] / 0.12)].append(e)

    def in_formation(e):
        if abs(e['x_due']) <= 0.75:
            return True
        g = beat[round(e['t_due'] / 0.12)]
        if cfg['p1_formation'] == 'row':
            return len(g) >= 2 and max(q['ahead_due'] for q in g) - min(q['ahead_due'] for q in g) < 2
        if len(g) >= 2:
            xs = [q['x_due'] for q in g]
            return min(xs) < -0.75 and max(xs) > 0.75 and abs(float(np.mean(xs))) <= 1.0
        return False
    for e in P:
        e['_st'] = stretch_at(e); e['_nothing'] = nothing(e)
    th = [e for e in P if e['_st'] in ('tight', 'hall')]
    th_n = [e for e in th if e['_nothing']]
    v = pct(len(th_n), len(th))
    off = [enemy_line(M, e['id'], e['t_appear'], f"appears in a {e['_st']} stretch with nothing 1 m tall within 2 m (nearest {fmt(e['near_spawn'])} m)",
                      e.get('x_spawn', e['x_due']), e.get('y_spawn', e['y_due']), e['ahead_spawn'], e['arrival']) for e in th_n]
    G.append(Gate('P1a', f'out of nothing in tight/hall stretches % (n {len(th)})', v if th else None, f"<= {cfg['p1_tighthall_max']:.0f}",
                  'N/A' if not th else ('PASS' if v <= cfg['p1_tighthall_max'] else 'FAIL'), off).d)
    PB = [e for e in P if e['_st'] != 'open'] if scoped else P
    PO = P if scoped else [e for e in P if e['_st'] != 'open']
    alln = [e for e in PB if e['_nothing']]
    v = pct(len(alln), len(PB))
    v_other = pct(sum(1 for e in PO if e['_nothing']), len(PO))
    off = [enemy_line(M, e['id'], e['t_appear'], f"no anchor within 2 m ({e['_st']} stretch)", e.get('x_spawn', e['x_due']),
                      e.get('y_spawn', e['y_due']), e['ahead_spawn'], e['arrival']) for e in alln]
    G.append(Gate('P1b', 'out of nothing, % of ' + ('enemies outside open stretches' if scoped else 'the whole level'), v, f"<= {cfg['p1_level_max']:.0f} (built world)",
                  ('PASS' if v <= cfg['p1_level_max'] else 'FAIL') if built else 'REPORT', off if built else [],
                  ('whole level' if scoped else 'outside open stretches') + f' {v_other:.0f}%').d)
    op = [e for e in P if e['_st'] == 'open']
    opf = [e for e in op if e['_nothing'] and not in_formation(e)]
    v = pct(len(opf), len(op))
    off = [enemy_line(M, e['id'], e['t_appear'], 'free-standing in an open stretch, not in a centre-line formation',
                      e.get('x_spawn', e['x_due']), e.get('y_spawn', e['y_due']), e['ahead_spawn'], e['arrival']) for e in opf]
    G.append(Gate('P1c', f'open stretches: free-standing out of a formation ({cfg["p1_formation"]}) % (n {len(op)})', v if op else None,
                  f"<= {cfg['p1_open_free_max']:.0f}", 'N/A' if len(op) < max(1, cfg['p1c_min_n']) else ('PASS' if v <= cfg['p1_open_free_max'] else 'FAIL'), off).d)
    # ---- P2
    hid = pct(sum(1 for e in PB if (e['hidden'] or 0) >= .67), len(PB))
    hid_o = pct(sum(1 for e in PO if (e['hidden'] or 0) >= .67), len(PO))
    run = [e for e in PB if e['arrival'] == 'runs_in']
    run_o = [e for e in PO if e['arrival'] == 'runs_in']
    rv_o = pct(sum(1 for e in run_o if kind_of(e, 's') in ('opening', 'beside') or (e['hidden'] or 0) >= .67), len(run_o))
    run_ok = [e for e in run if kind_of(e, 's') in ('opening', 'beside') or (e['hidden'] or 0) >= .67]
    rv = pct(len(run_ok), len(run))
    G.append(Gate('P2a', 'hidden from the player when it appears, % of ' + ('enemies outside open stretches' if scoped else 'all'), hid, f">= {cfg['p2_hidden_min']:.0f} (built world)",
                  ('PASS' if hid >= cfg['p2_hidden_min'] else 'FAIL') if built else 'REPORT', [],
                  f"{sum(1 for e in PB if (e['hidden'] or 0) >= .67)} of {len(PB)} hidden; " + ('all' if scoped else 'outside open stretches') + f' {hid_o:.0f}%').d)
    off = [enemy_line(M, e['id'], e['t_appear'], 'runner starts in view, not at structure', e.get('x_spawn', e['x_due']),
                      e.get('y_spawn', e['y_due']), e['ahead_spawn'], 'runs_in') for e in run if e not in run_ok]
    G.append(Gate('P2b', f'runners starting hidden or at structure % (n {len(run)})', rv if run else None, f">= {cfg['p2_run_min']:.0f} (built world)",
                  'N/A' if not run else (('PASS' if rv >= cfg['p2_run_min'] else 'FAIL') if built else 'REPORT'), off if built else [],
                  ('all runners' if scoped else 'outside open stretches') + f' {rv_o:.0f}%').d)
    if M.get('look'):
        _look_gates(M, cfg, G, kind, seq, share)
    if M.get('deep'):
        _rule_gates(M, cfg, G)
    if kind == 'open':
        G = _open_variants(M, cfg, G, rows, seq)
    for g in G:
        g['offenders'].sort(key=lambda o: o.get('t') or 0)
    return G


def _look_gates(M, cfg, G, kind, seq, share):
    # ---- P3
    T = M['look']['targets']
    tgt_by = {t['id']: t for t in T}
    rr = [t for t in T if t['arrival'] in ('runs_in', 'rides') and t.get('run_angle') is not None]
    cross = [t for t in rr if t['run_angle'] >= cfg['p3_cross_deg']]
    cv = pct(len(cross), len(rr))
    endx = float(np.median([abs(t['x_due']) for t in cross])) if cross else None
    off = [enemy_line(M, t['id'], t['t_due'], f"runner {t['run_angle']:.0f} deg off the lane's axis (straight down the lane)",
                      t['x_due'], t['y_due'], t['ahead_due'], t['arrival']) for t in rr if t['run_angle'] < cfg['p3_cross_deg']]
    G.append(Gate('P3a', f'runners crossing (>= {cfg["p3_cross_deg"]:.0f} deg) % (n {len(rr)})', cv if rr else None, f">= {cfg['p3_cross_min']:.0f}",
                  'N/A' if not rr else ('PASS' if cv >= cfg['p3_cross_min'] else 'FAIL'), off).d)
    G.append(Gate('P3b', 'crossing runners: median end |x| m', endx, f"{cfg['p3_endx_lo']}-{cfg['p3_endx_hi']}",
                  'N/A' if endx is None else ('PASS' if cfg['p3_endx_lo'] <= endx <= cfg['p3_endx_hi'] else 'FAIL'),
                  [enemy_line(M, t['id'], t['t_due'], f"crossing runner ends at |x| {abs(t['x_due']):.1f} m", t['x_due'], t['y_due'], t['ahead_due'], t['arrival'])
                   for t in cross if not cfg['p3_endx_lo'] <= abs(t['x_due']) <= cfg['p3_endx_hi']]).d)
    lane_end = [t for t in rr if abs(t['x_due']) <= 1.5 and t['ahead_due'] <= 2.0]
    lv = pct(len(lane_end), len(rr))
    G.append(Gate('P3c', 'runners ending in the lane within 2 m %', lv if rr else None, f"<= {cfg['p3_lane_max']:.0f}" + (' (waived: punch)' if kind == 'punch' else ''),
                  'N/A' if not rr else ('REPORT' if kind == 'punch' else ('PASS' if lv <= cfg['p3_lane_max'] else 'FAIL')),
                  [] if kind == 'punch' else [enemy_line(M, t['id'], t['t_due'], 'runner ends in the lane within 2 m', t['x_due'], t['y_due'], t['ahead_due'], t['arrival']) for t in lane_end]).d)
    # ---- P4
    by = defaultdict(list)
    for t in T:
        by[round(t['t_due'] / 0.12)].append(t)
    grp = [v for v in by.values() if len(v) >= 2]
    def sides(v):
        return {(d['x_due'] > 0.75) - (d['x_due'] < -0.75) for d in v} - {0}
    both = [v for v in grp if len(sides(v)) == 2]
    widths = [max(d['x_due'] for d in v) - min(d['x_due'] for d in v) for v in grp]
    depth1 = [v for v in grp if max(d['ahead_due'] for d in v) - min(d['ahead_due'] for d in v) < 2]
    def gline(v, what):
        xs = ', '.join(f"{d['x_due']:+.1f}/{d['ahead_due']:.0f}" for d in sorted(v, key=lambda d: d['x_due']))
        return {'t': round(min(d['t_due'] for d in v), 2), 'kind': f'group of {len(v)}', 'x': None, 'y': None, 'ahead': None,
                'who': None, 'what': f'{what} (x/ahead: {xs})'}
    bv = pct(len(both), len(grp)); wv = float(np.median(widths)) if widths else None; dv = pct(len(depth1), len(grp))
    G.append(Gate('P4a', f'groups on one beat spanning both sides % (n {len(grp)})', bv if grp else None, f">= {cfg['p4_both_min']:.0f}",
                  'N/A' if not grp else ('PASS' if bv >= cfg['p4_both_min'] else 'FAIL'),
                  [gline(v, 'one-sided group') for v in grp if len(sides(v)) < 2]).d)
    G.append(Gate('P4b', 'group width m (median)', wv, f">= {cfg['p4_width_min']:.0f}", 'N/A' if not grp else ('PASS' if wv >= cfg['p4_width_min'] else 'FAIL'),
                  [gline(v, f"narrow group {max(d['x_due'] for d in v) - min(d['x_due'] for d in v):.1f} m") for v in grp
                   if max(d['x_due'] for d in v) - min(d['x_due'] for d in v) < cfg['p4_width_min']]).d)
    G.append(Gate('P4c', 'groups at one depth (< 2 m apart) %', dv if grp else None, f">= {cfg['p4_depth_min']:.0f}",
                  'N/A' if not grp else ('PASS' if dv >= cfg['p4_depth_min'] else 'FAIL'),
                  [gline(v, f"staggered {max(d['ahead_due'] for d in v) - min(d['ahead_due'] for d in v):.1f} m in depth") for v in grp if v not in depth1]).d)
    # ---- P5
    has_wide = any(s['class'] in ('hall', 'open') for s in seq) or share['hall'] + share['open'] >= 10
    wide = pct(sum(1 for t in T if abs(t['x_due']) >= cfg['p5_wide_x']), len(T))
    G.append(Gate('P5', f'enemies at |x| >= {cfg["p5_wide_x"]} m %', wide, f">= {cfg['p5_wide_min']:.0f} (level has a hall/open stretch)" if has_wide else 'no hall/open stretch: not required',
                  ('PASS' if wide >= cfg['p5_wide_min'] else 'FAIL') if has_wide else 'N/A', [],
                  f"widest |x| at due {max(abs(t['x_due']) for t in T):.1f} m").d)
    # ---- P6
    shots = [t for t in T if t['how'] not in ('punch', 'strike')]
    near = [t for t in shots if t.get('due_ahead') is not None and t['due_ahead'] < cfg['p6_near_m']]
    nv = pct(len(near), len(shots))
    side = [t for t in near if 2 <= abs(t['x_due']) <= 4 and t['due_ahead'] >= 3.5]
    sv = pct(len(side), len(near))
    G.append(Gate('P6a', f'shot targets due inside {cfg["p6_near_m"]:.0f} m % (n {len(shots)})', nv, f"{cfg['p6_near_lo']:.0f}-{cfg['p6_near_hi']:.0f}",
                  'PASS' if cfg['p6_near_lo'] <= nv <= cfg['p6_near_hi'] else 'FAIL').d)
    G.append(Gate('P6b', 'of those, beside the lane (|x| 2-4 m, >= 3.5 m ahead) %', sv if near else None, f">= {cfg['p6_beside_min']:.0f} (proposed)",
                  'N/A' if not near else ('PASS' if sv >= cfg['p6_beside_min'] else 'FAIL'),
                  [enemy_line(M, t['id'], t['t_due'], 'near shot target not beside the lane' + (' (in the lane)' if abs(t['x_due']) < 2 else '') + (' (closer than 3.5 m)' if t['due_ahead'] < 3.5 else ''),
                              t['x_due'], t['y_due'], t['due_ahead'], t['arrival']) for t in near if t not in side]).d)
    # ---- P7
    fa = [t for t in shots if t.get('first_az') is not None]
    da = [t for t in shots if t.get('due_az') is not None]
    a45 = [t for t in fa if abs(t['first_az']) > cfg['p7_appear_deg']]
    d45 = [t for t in da if abs(t['due_az']) > 45]
    d60 = [t for t in da if abs(t['due_az']) > 60]
    G.append(Gate('P7a', 'shot targets beyond 45 deg when first seen %', pct(len(a45), len(fa)), f"<= {cfg['p7_appear_max']:.0f}",
                  'PASS' if pct(len(a45), len(fa)) <= cfg['p7_appear_max'] else 'FAIL',
                  [enemy_line(M, t['id'], t['first_t'], f"first seen {abs(t['first_az']):.0f} deg to the side", t['x_due'], t['y_due'], t['first_ahead'], t['arrival']) for t in a45]).d)
    G.append(Gate('P7b', 'beyond 45 deg at the beat %', pct(len(d45), len(da)), f"<= {cfg['p7_due45_max']:.0f}",
                  'PASS' if pct(len(d45), len(da)) <= cfg['p7_due45_max'] else 'FAIL',
                  [enemy_line(M, t['id'], t['t_due'], f"{abs(t['due_az']):.0f} deg to the side at its beat", t['x_due'], t['y_due'], t['due_ahead'], t['arrival']) for t in d45]).d)
    G.append(Gate('P7c', 'beyond 60 deg at the beat %', pct(len(d60), len(da)), f"<= {cfg['p7_due60_max']:.0f}",
                  'PASS' if pct(len(d60), len(da)) <= cfg['p7_due60_max'] else 'FAIL',
                  [enemy_line(M, t['id'], t['t_due'], f"{abs(t['due_az']):.0f} deg to the side at its beat", t['x_due'], t['y_due'], t['due_ahead'], t['arrival']) for t in d60]).d)
    # ---- P8
    fr = M['look']['frames']; S = M['look']['summary']['frames']
    air = S['gap_s_per_min_over_2s']; g4 = S['gaps_over_4s']
    # the longest spans with no air gap over 2 s (where to make room)
    spans, cur, gap0 = [], None, None
    gaps = []
    run_ = None
    for f in fr:
        if f['n_read'] == 0:
            run_ = [f['t'], f['t']] if run_ is None else [run_[0], f['t']]
        else:
            if run_ is not None:
                gaps.append((run_[0], run_[1] + 0.5)); run_ = None
    if run_ is not None:
        gaps.append((run_[0], run_[1] + 0.5))
    big = [g for g in gaps if g[1] - g[0] > 2.0]
    edges = [fr[0]['t']] + [x for g in big for x in g] + [fr[-1]['t'] + 0.5]
    busy = sorted(((edges[i + 1] - edges[i], edges[i]) for i in range(0, len(edges) - 1, 2)), reverse=True)[:5]
    off = [{'t': round(a, 1), 'kind': 'span', 'x': None, 'y': None, 'ahead': None, 'who': None,
            'what': f'{d:.0f} s ({a:.0f}-{a + d:.0f} s) with no gap over 2 s without a readable enemy'} for d, a in busy]
    G.append(Gate('P8a', 'air: s a minute in gaps over 2 s with no readable enemy', air, f">= {cfg['p8_air_min']:.0f}",
                  'PASS' if air >= cfg['p8_air_min'] else 'FAIL', off if air < cfg['p8_air_min'] else []).d)
    G.append(Gate('P8b', 'gaps over 4 s', g4, f">= {cfg['p8_gaps4_min']}", 'PASS' if g4 >= cfg['p8_gaps4_min'] else 'FAIL',
                  off if g4 < cfg['p8_gaps4_min'] else [], 'longest gaps: ' + ', '.join(f"{d:.1f}s at {a:.0f}" for d, a in S['longest_gaps'][:4])).d)


def _rule_gates(M, cfg, G):
    # ---- P9
    D = M['deep']; span = D['span']
    dl = M.get('deep_labels', {})
    def sl(s, what):
        return {'t': round(s['t'], 2), 'kind': s['seq'], 'x': round(s['x'], 1), 'y': round(s['y'], 1), 'ahead': round(s['ahead'], 1),
                'who': dl.get(str(s['i'])), 'what': what}
    sh = D['shots']
    p25 = [s for s in sh if s['popin'] and 0.2 <= s['after_spawn'] <= 0.3]
    p25a = [s for s in p25 if s['d'] < cfg['p9_pop25_none_m']]; p25b = [s for s in p25 if s['d'] < cfg['p9_pop25_m']]
    ok = not p25a and len(p25b) <= cfg['p9_pop25_max']
    G.append(Gate('P9a', f'0.25 s pop-fire: inside {cfg["p9_pop25_none_m"]:.0f} m / inside {cfg["p9_pop25_m"]:.0f} m', f'{len(p25a)} / {len(p25b)}',
                  f"0 / <= {cfg['p9_pop25_max']}", 'PASS' if ok else 'FAIL',
                  [sl(s, f"pop-in fires {s['after_spawn']:.2f} s after appearing from {s['d']:.1f} m") for s in p25b]).d)
    p50 = [s for s in sh if s['popin'] and 0.45 <= s['after_spawn'] <= 0.55 and s['d'] < cfg['p9_pop50_none_m']]
    G.append(Gate('P9b', f'0.5 s pop-fire inside {cfg["p9_pop50_none_m"]} m', len(p50), '0', 'PASS' if not p50 else 'FAIL',
                  [sl(s, f"pop-in fires {s['after_spawn']:.2f} s after appearing from {s['d']:.1f} m") for s in p50]).d)
    pops = D['popins5']
    slow = [p for p in pops if p['first_fire_after_appear'] < cfg['p9_pop5m_wait'] - 1e-6]
    G.append(Gate('P9c', 'firing pop-ins appearing inside 5 m (count / of them firing under 1 s)', f'{len(pops)} / {len(slow)}',
                  f"<= {cfg['p9_pop5m_max']} / 0", 'PASS' if len(pops) <= cfg['p9_pop5m_max'] and not slow else 'FAIL',
                  [{'t': p['t'], 'kind': 'pop-in', 'x': p['x'], 'y': None, 'ahead': p['ahead'], 'who': p['who'],
                    'what': f"appears {p['dist_at_appear']} m away, first shot {p['first_fire_after_appear']} s after"} for p in pops]).d)
    r05 = [s for s in sh if not s['popin'] and s['after_spawn'] < 0.5 and s['d'] < cfg['p9_run05_m']]
    G.append(Gate('P9d', f'runners firing < 0.5 s after spawning inside {cfg["p9_run05_m"]:.0f} m', len(r05), '0', 'PASS' if not r05 else 'FAIL',
                  [sl(s, f"runner fires {s['after_spawn']:.2f} s after spawning from {s['d']:.1f} m") for s in r05]).d)
    s25 = [s for s in sh if s['still'] and s['d'] < 2.5 and not s['punch']]
    G.append(Gate('P9e', 'standing shots (to the beat) from inside 2.5 m', len(s25), f"<= {cfg['p9_stand25_max']}",
                  'PASS' if len(s25) <= cfg['p9_stand25_max'] else 'FAIL', [sl(s, f"stands and fires from {s['d']:.1f} m") for s in s25]).d)
    m25 = [s for s in sh if not s['still'] and s['d'] < 2.5 and not s['punch']]
    m5 = [s for s in sh if not s['still'] and 2.5 <= s['d'] < 5 and not s['punch']]
    G.append(Gate('P9f', 'running shots inside 2.5 m / at 2.5-5 m', f'{len(m25)} / {len(m5)}', f"<= {cfg['p9_run25_max']} / <= {cfg['p9_run5_max']}",
                  'PASS' if len(m25) <= cfg['p9_run25_max'] and len(m5) <= cfg['p9_run5_max'] else 'FAIL',
                  [sl(s, f"fires while running from {s['d']:.1f} m") for s in m25 + m5]).d)
    pr = D['pairs']
    def pl(p, what):
        return {'t': round(p['t'], 2), 'kind': 'pair', 'x': None, 'y': None, 'ahead': None,
                'who': f"{dl.get(str(p['ia']), '?')} @ {p['pa']} | {dl.get(str(p['ib']), '?')} @ {p['pb']}", 'what': what}
    tog = [p for p in pr if p['ang'] < 6 and p['together']]
    pm = 60 * len(tog) / span if span else 0
    G.append(Gate('P9g', 'pairs < 6 deg apart, both on screen, a minute', pm, f"<= {cfg['p9_pairs_min_max']}",
                  'PASS' if pm <= cfg['p9_pairs_min_max'] else 'FAIL', [pl(p, f"{p['ang']:.1f} deg apart, {p['ddist']:.1f} m apart in depth") for p in tog]).d)
    files = [p for p in tog if p['ddist'] >= 1]
    G.append(Gate('P9h', 'files in depth (< 6 deg, >= 1 m apart, both on screen)', len(files), f"<= {cfg['p9_files_max']}",
                  'PASS' if len(files) <= cfg['p9_files_max'] else 'FAIL', [pl(p, f"file: {p['ang']:.1f} deg apart, {p['ddist']:.1f} m apart in depth") for p in files]).d)
    tw = [p for p in pr if p['ang'] >= 6 and p['dyaw'] < 6 and p['dpitch'] < cfg['p9_tower_pitch'] and p['together']]
    G.append(Gate('P9i', f'towers (same yaw, < {cfg["p9_tower_pitch"]:.0f} deg pitch apart)', len(tw), f"<= {cfg['p9_towers_max']}",
                  'PASS' if len(tw) <= cfg['p9_towers_max'] else 'FAIL', [pl(p, f"tower: yaw {p['dyaw']:.1f} deg, pitch {p['dpitch']:.1f} deg apart") for p in tw]).d)


UNM = 'CANNOT'      # status: depends on data a ZIP or the voxel grid does not hold (printed "cannot be measured yet")


def _open_variants(M, cfg, G, rows, seq):
    """the study, open stages: the open-stage forms of W2, W3, W4, P1, P3, P4, P6, P8 (P2 is reported, P5/P7/P9 unchanged)."""
    by = {g['id']: g for g in G}
    out = []
    nl = len(rows)
    clear4 = pct(sum(1 for w in rows if min(w['L'], w['R']) > 4), nl)
    T = (M.get('look') or {}).get('targets') or []
    obst = sorted(M.get('obstacles') or [])
    for g in G:
        gid = g['id']
        if gid == 'W2b':
            out.append(Gate('W2b', 'open stage: no wall at body height within 4 m, % of the route', clear4, f">= {cfg['open_w2_clear4_min']:.0f}",
                            'PASS' if clear4 >= cfg['open_w2_clear4_min'] else 'FAIL', [], g['detail']).d)
            out.append(Gate('W2c', 'open stage: a path with drawn edges (kerb, stripe, deck edge within 2.5 m) for the whole route', None, 'whole route', UNM, [],
                            'path edges are paint/kerbs, not in the grid').d)
            out.append(Gate('W2d', 'open stage: ground marks or converging lines on every plain', None, 'every plain', UNM).d)
            out.append(Gate('W2e', 'open stage: a populated middle distance (crowd, towers, skyline) for >= 80 % of the route', None, '>= 80', UNM, [],
                            'beyond the 16 m lane cap and props/crowds are not in the voxel grid').d)
            out.append(Gate('W2f', 'open stage: at least eight distinct places, each 15-30 s', None, '>= 8 places', UNM, [],
                            f"a place is hue + props; the enclosure classes give {len(seq)} merged stretches, not places").d)
            continue
        if gid == 'W3':
            g = dict(g); g['detail'] += '; a drop staged by colour alone (palette changing every 0.5 s for 2-4 s) cannot be measured yet'
        if gid == 'W4':
            g = dict(g); g['detail'] = ('open stage anchors: the centre line beyond each gate, ground marks, floating slabs and block tops at 4 m beside '
                                        'the path (sets of three or more alike), terraces below the path edge, the spot behind each slab')
        if gid in ('P1a', 'P1b', 'P1c'):
            g = dict(g); g['status'] = UNM; g['offenders'] = []
            g['detail'] = (f"grid value {fmt(g['value'])} shown for information only; 'out of nothing' must not gate an open stage until props, "
                           'slabs and ground marks are in the geometry (the grid reads Nobody Wants You as 64 % out of nothing)')
        if gid == 'P1c':
            out.append(g)
            off = [t for t in T if abs(t['x_due']) > 2.5 and abs(t['y_due']) < 0.5]
            out.append(Gate('P1d', 'open stage: off-path enemies (|x| > 2.5 m) at path level, % (each must be on a declared anchor)', pct(len(off), len(T)) if T else None,
                            'none on bare ground', UNM, [], 'whether such a spot is a ground mark, slab, terrace or bare ground is not in the grid').d)
            continue
        if gid in ('P3a', 'P3b', 'P3c'):
            g = dict(g); g['status'] = 'REPORT' if g['status'] in ('PASS', 'FAIL') else g['status']; g['offenders'] = []
            g['detail'] = (g['detail'] + '; ' if g['detail'] else '') + 'built-world gate; on an open stage runners come straight down the path by design'
        if gid == 'P4a' and T:
            byb = defaultdict(list)
            for t in T:
                byb[round(t['t_due'] / 0.12)].append(t)
            grp = [v for v in byb.values() if len(v) >= 2]
            sym = [v for v in grp if abs(float(np.mean([d['x_due'] for d in v]))) <= 0.75 or all(abs(d['x_due']) <= 0.75 for d in v)]
            v = pct(len(sym), len(grp))
            offs = [{'t': round(min(d['t_due'] for d in q), 2), 'kind': f'group of {len(q)}', 'x': None, 'y': None, 'ahead': None, 'who': None,
                     'what': 'not symmetric about the path (x/ahead: ' + ', '.join(f"{d['x_due']:+.1f}/{d['ahead_due']:.0f}" for d in sorted(q, key=lambda d: d['x_due'])) + ')'}
                    for q in grp if q not in sym]
            out.append(Gate('P4a', f'open stage: groups symmetric about the path or files on it % (n {len(grp)})', v if grp else None,
                            f">= {cfg['open_p4_sym_min']:.0f} (proposed)", 'N/A' if not grp else ('PASS' if v >= cfg['open_p4_sym_min'] else 'FAIL'), offs).d)
            continue
        if gid == 'P4b':
            g = dict(g); g['status'] = 'N/A'; g['offenders'] = []; g['detail'] = 'group width is not gated on an open stage'
        if gid == 'P4c':
            g = dict(g); g['status'] = 'REPORT' if g['status'] in ('PASS', 'FAIL') else g['status']; g['offenders'] = []
        if gid == 'P6a' and T:
            near = sorted((t for t in T if t['ahead_due'] <= 2 and abs(t['x_due']) <= 0.75), key=lambda t: t['t_due'])
            share = pct(len(near), len(T))
            t0 = min(t['t_due'] for t in T); t1 = max(t['t_due'] for t in T)
            last = [t for t in T if t['t_due'] >= t1 - (t1 - t0) / 5]
            last_share = pct(sum(1 for t in last if t in near), len(last))
            behind = sum(1 for t in near if any(0 <= t['t_due'] - o <= 1.0 for o in obst)) if obst else None
            if share < cfg['open_p6_near_none']:
                st_, why = 'PASS', 'no near band (a choice)'
            else:
                early = near[0]['t_due'] - t0 <= cfg['open_p6_first_s']
                carry = last_share >= share
                st_ = 'PASS' if early and carry else 'FAIL'
                why = f"first stated {near[0]['t_due'] - t0:.0f} s after the first enemy ({'ok' if early else 'late'}); last fifth {last_share:.0f} % ({'carries it' if carry else 'does not carry it'})"
            if behind is not None and near:
                why += f"; {behind} of {len(near)} due within 1 s after an obstacle contact"
            out.append(Gate('P6a', 'open stage: arm\'s-length punch targets on the centre line (<= 2 m ahead) % of enemies', share,
                            f"< {cfg['open_p6_near_none']:.0f} (none) or stated in the first {cfg['open_p6_first_s']:.0f} s and carrying the last fifth", st_, [], why).d)
            continue
        if gid == 'P6b':
            continue
        if gid == 'P8b' and T:
            dur = max(t['t_due'] for t in T) - min(t['t_due'] for t in T)
            rate = len([o for o in obst if min(t['t_due'] for t in T) <= o <= max(t['t_due'] for t in T)]) / max(dur, 1)
            close = sorted(t['t_due'] for t in T if t['ahead_due'] <= 2)
            best = (0.0, None)
            ts = np.arange(min(t['t_due'] for t in T), max(t['t_due'] for t in T), 0.5)
            for a in ts:
                b = a
                while b < ts[-1]:
                    nb = b + 0.5
                    if any(a <= c <= nb for c in close):
                        break
                    no = sum(1 for o in obst if a <= o <= nb)
                    if no > cfg['open_p8_obst_frac'] * rate * (nb - a) + 1:
                        break
                    b = nb
                if b - a > best[0]:
                    best = (b - a, a)
            ok = best[0] >= cfg['open_p8_passage_s']
            out.append(Gate('P8b', f'open stage: longest passage with no arm\'s-length enemy and obstacles at <= {cfg["open_p8_obst_frac"]:.0%} of the level rate, s',
                            best[0], f">= {cfg['open_p8_passage_s']:.0f}", 'PASS' if ok else 'FAIL', [],
                            (f"{best[1]:.0f}-{best[1] + best[0]:.0f} s" if best[1] is not None else '') + f"; gaps over 4 s: {by['P8b']['value']} (not required on an open stage)").d)
            continue
        out.append(g)
    return out


# ----------------------------------------------------------------------------------------------- output
def offender_text(o):
    pos = ''
    if o.get('x') is not None:
        pos = f" x {o['x']:+.1f}" + (f" y {o['y']:.1f}" if o.get('y') is not None else '') + (f" ahead {o['ahead']:.1f}" if o.get('ahead') is not None else '')
    who = f"  [{o['who']}]" if o.get('who') else ''
    t = f"{o['t']:7.2f}s " if o.get('t') is not None else '         '
    return f"{t}{o.get('kind') or '':<10}{pos}: {o['what']}{who}"


def print_report(M, G, kind, show_all=False, limit=10):
    print(f"{M['title']}  ({M['zip']})  kind: {kind}")
    r = M['_route']
    print('route (merged under %.0f s): ' % CFG['w1_merge_s'] + seq_str(r['sequence']))
    print(f"{'gate':5s} {'status':6s} {'value':>22s}  range   - measure")
    for g in G:
        v = g['value']
        vs = fmt(v) if not isinstance(v, str) else v
        if g['id'] == 'W1' and g['status'] == 'REPORT':
            vs = f"{len(r['sequence'])} stretches"
        stat = 'cannot be measured yet' if g['status'] == UNM else g['status']
        if g['status'] == UNM:
            print(f"{g['id']:5s} {stat}  - {g['name']} ({g['range']})" + (f"  [{g['detail']}]" if g['detail'] else ''))
        else:
            print(f"{g['id']:5s} {stat:6s} {vs:>22s}  {g['range']}  - {g['name']}" + (f"  [{g['detail']}]" if g['detail'] else ''))
        if g['status'] == 'FAIL' and g['offenders'] and g['id'].startswith(('P', 'W5', 'W1')):
            offs = g['offenders'] if show_all else g['offenders'][:limit]
            for o in offs:
                print('        ' + offender_text(o))
            if len(g['offenders']) > len(offs):
                print(f"        ... {len(g['offenders']) - len(offs)} more (--all)")
    if r['sequence']:
        print('\nW4 / W6 / W7: for a human (cannot be measured from a ZIP): see the CHECK lines.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zip')
    ap.add_argument('--kind', choices=('built', 'open', 'punch'), default='built')
    ap.add_argument('--json')
    ap.add_argument('--declare', help='JSON {"stretches": [["tight", 30], ["open", 20], ...]} or {"shares": {"tight": 40, ...}}')
    ap.add_argument('--set', action='append', default=[], metavar='KEY=VALUE', help='override a gate number (see CFG)')
    ap.add_argument('--all', action='store_true', help='print every offender')
    ap.add_argument('--no-cache', action='store_true')
    a = ap.parse_args()
    cfg = {}
    for kv in a.set:
        k, v = kv.split('=', 1)
        if k not in CFG:
            sys.exit(f'unknown gate number {k}')
        cfg[k] = type(CFG[k])(float(v)) if isinstance(CFG[k], (int, float)) else v
    CFG.update(cfg)
    decl = json.load(open(a.declare)) if a.declare else None
    print(f'measuring {a.zip} ...', file=sys.stderr)
    M = measure_zip(a.zip, use_cache=not a.no_cache, log=lambda s: print(s, file=sys.stderr))
    G = evaluate(M, a.kind, CFG, decl)
    print_report(M, G, a.kind, a.all)
    if a.json:
        json.dump({'zip': M['zip'], 'kind': a.kind, 'route': M['_route'], 'gates': G, 'config': CFG}, open(a.json, 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
