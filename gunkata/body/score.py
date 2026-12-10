"""Score pack charts against study reference windows and model coefficients.

Pooled references ship in gunkata/data/reference/body_score.json and body_score_legacy.json.
Recompute them from a local study with `python3 -m gunkata study calibrate` (docs/study.md).
Use --song-map MAP.json to supply music for a ZIP or design folder.
The same-recording versus comparison is unavailable because its source was not supplied.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from gunkata import reference
from . import pack
from . import phrases as P
from . import skeleton as S

FAV = []
TENS = []
WIN_BARS = 8
BODY_T = ('lean', 'reach-lean', 'gate', 'squat', 'bow')
HAND_T = ('shot', 'punch', 'strike')

# Effort components (per minute inside a window). arm_m: a whip is ARM_SWING m of swing plus the sideways distance
# from the right shoulder (head + SHOULDER) to the target's centre line (assumed; no measured arm path exists).
ARM_SWING = 0.6
LEGACY_COMPONENTS = ['shots', 'pulls', 'aim_deg', 'head_m', 'leans', 'lean_m', 'squats', 'squat_m', 'gates', 'whips',
                     'arm_m']
# Measured profile: aim travel beyond AIM_TORSO_FROM degrees a switch is turned with the torso, AIM_TORSO_SHARE of it
# counts as torso work and the rest as gun work.
MEASURED_COMPONENTS = LEGACY_COMPONENTS + ['aim_gun_deg', 'aim_torso_deg']
COMPONENTS = MEASURED_COMPONENTS


def load(path_or_dict):
    """Load a pack chart from a path or dict."""
    return pack.load(path_or_dict)


def run(chart):
    """skeleton + bodies. Returns (res, bodies, grid)."""
    res = S.analyse(chart)
    bod = S.analyse_bodies(chart, res)
    return res, bod, S.Grid(chart)


def actions(res):
    return [e for e in res['score'] if e['type'] in HAND_T or
            (e['type'] in BODY_T and not (e['type'] == 'reach-lean' and e.get('m', 0) < 0.12))]


def active_span(res, grid):
    acts = actions(res)
    if not acts:
        return 0, 0
    return grid.pos(acts[0]['t'])[0], grid.pos(acts[-1]['t'])[0]


def windows(chart, res, grid):
    """8-bar windows on the music's bar grid that overlap the chart's active span by at least half a window.

    The window holding the last action is kept even when less than half of it is inside the span, so a short
    coda is not lost; it is marked 'partial' and left out of the scoring statistics."""
    b0, b1 = active_span(res, grid)
    out = []
    k = (b0 // WIN_BARS) * WIN_BARS
    while k <= b1:
        lo, hi = k, k + WIN_BARS
        inside = min(hi, b1 + 1) - max(lo, b0)
        t0, t1 = grid.bar_t(lo), grid.bar_t(hi)
        if t1 is None and t0 is not None:
            t1 = t0 + WIN_BARS * grid.bpb * grid.beat_len(t0)
        coda = lo <= b1 < hi and 0 < inside < WIN_BARS // 2
        if t0 is not None and (inside >= WIN_BARS // 2 or coda):
            dbs = [grid.db(b) for b in range(lo, hi) if grid.db(b) is not None]
            out.append({'bar0': lo, 'bar1': hi, 't0': t0, 't1': t1, 'db': float(np.mean(dbs)) if dbs else None,
                        'partial': inside < WIN_BARS // 2})
        k += WIN_BARS
    return out


def _head_travel(res, t0, t1):
    tr = res['trace']
    dt = tr['dt']
    i0, i1 = int(t0 / dt), int(t1 / dt) + 1
    x = np.array(tr['x'][i0:i1])
    y = np.array(tr['y'][i0:i1])
    if len(x) < 2:
        return 0.0
    return float(np.abs(np.diff(x)).sum() + np.abs(np.diff(y)).sum())


def effort_counts(res, t0, t1, tgt_by_id):
    es = [e for e in res['score'] if t0 <= e['t'] < t1]
    shots = [e for e in es if e['type'] == 'shot']
    leans = [e for e in es if e['type'] in ('lean', 'reach-lean') and e.get('m', 0) >= 0.12]
    sq = [e for e in es if e['type'] in ('squat', 'bow')]
    whips = [e for e in es if e['type'] in ('punch', 'strike')]
    arm = 0.0
    for e in whips:
        t = tgt_by_id.get(e['id'], {})
        h = (t.get('head') or (0, 0))[0]
        arm += ARM_SWING + abs((t.get('x_act') or 0) - (h + S.C['SHOULDER']))
    return {'shots': len(shots), 'pulls': sum(e['hits'] for e in shots),
            'aim_deg': float(sum(e.get('aim_travel', 0) for e in shots)), 'head_m': _head_travel(res, t0, t1),
            **({} if S.profile() == 'legacy' else {'aim_gun_deg': _aim_split(shots)[0],
                                                   'aim_torso_deg': _aim_split(shots)[1]}),
            'leans': len(leans), 'lean_m': float(sum(e['m'] for e in leans)),
            'squats': len(sq), 'squat_m': float(sum(e['m'] for e in sq)),
            'gates': sum(e['type'] == 'gate' for e in es), 'whips': len(whips), 'arm_m': arm,
            'punches': sum(e['type'] == 'punch' for e in whips), 'strikes': sum(e['type'] == 'strike' for e in whips),
            'deep_squats': sum(e['type'] == 'squat' for e in sq), 'bows': sum(e['type'] == 'bow' for e in sq)}


LEGACY_EFFECTORS = {'gun': ['pulls', 'aim_deg'], 'torso': ['head_m', 'lean_m', 'squat_m', 'gates'],
                    'arm': ['whips', 'arm_m']}
MEASURED_EFFECTORS = {'gun': ['pulls', 'aim_gun_deg'], 'torso': ['head_m', 'lean_m', 'squat_m', 'gates', 'aim_torso_deg'],
                      'arm': ['whips', 'arm_m']}
EFFECTORS = MEASURED_EFFECTORS


def set_profile(name):
    """Switch the body model and the exertion components together: 'measured' (default) or 'legacy'."""
    global COMPONENTS, EFFECTORS
    S.set_profile(name)
    COMPONENTS = LEGACY_COMPONENTS if name == 'legacy' else MEASURED_COMPONENTS
    EFFECTORS = LEGACY_EFFECTORS if name == 'legacy' else MEASURED_EFFECTORS
    return name


def _aim_split(shots):
    """(gun degrees, torso degrees) of the aim travel of these shots, by the measured torso share."""
    edge, share = S.C['AIM_TORSO_FROM'], S.C['AIM_TORSO_SHARE']
    torso = float(sum(share * max(0.0, e.get('aim_travel', 0) - edge) for e in shots))
    return float(sum(e.get('aim_travel', 0) for e in shots)) - torso, torso


def effector_load(rates, ref):
    """Each effector's load in favourite-mean units: the mean over its components of rate / favourite window mean."""
    m = ref['exertion']['mean']
    return {e: float(np.mean([rates[k] / m[k] if m[k] > 0 else 0.0 for k in ks])) for e, ks in EFFECTORS.items()}


def exertion(rates, ref):
    """EXERTION = sum over effectors (gun, torso, arm) of weight x load, load in favourite-mean units. The weights are
    the mix that the favourites hold most constant across their loud windows (build_reference.py). 1.0 = a typical
    favourite window."""
    ld = effector_load(rates, ref)
    return float(sum(w * ld[e] for e, w in ref['exertion']['effector_weights'].items()))


def loud_class(db, ref):
    if db is None:
        return 'mid'
    q, l = ref['loudness']['quiet_below'], ref['loudness']['loud_above']
    return 'quiet' if db < q else ('loud' if db >= l else 'mid')


def _bag(es, grid):
    ref = None
    for e in es:
        sd = P.side_of(e)
        if sd in ('L', 'R'):
            ref = sd
            break
    toks, prev = [], None
    for e in es:
        g = None if prev is None else (e['t'] - prev) / grid.beat_len(e['t'])
        toks.append(P.gapcode(g) + P.tok(e, ref))
        prev = e['t']
    bag = {}
    for i, t in enumerate(toks):
        bag[t] = bag.get(t, 0) + 1
        if i:
            k = toks[i - 1] + '>' + t
            bag[k] = bag.get(k, 0) + 1
    return bag


def cos(a, b):
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    return dot / (math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values())))


def on_grid(grid, t, div):
    b = grid.beat(t) * div
    fr = b % 1.0
    return min(fr, 1 - fr) * grid.beat_len(t) / div <= S.C['ONBEAT_TOL']


def rank(a):
    a = np.asarray(a, float)
    o = np.argsort(a, kind='mergesort')
    r = np.empty(len(a))
    r[o] = np.arange(len(a))
    # average ties
    for v in np.unique(a):
        m = a == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(a, b):
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return 0.0
    ra, rb = rank(a), rank(b)
    v = float(np.corrcoef(ra, rb)[0, 1])
    return v if math.isfinite(v) else 0.0


def _music_idx(chart, t):
    m = chart.get('music') or {}
    st = m.get('step_t')
    if not st:
        return None
    i = int(np.searchsorted(st, t))
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(st) and abs(st[j] - t) <= S.C['ONBEAT_TOL'] and (best is None or abs(st[j] - t) \
            < abs(st[best] - t)):
            best = j
    return best


def _on_drum(chart, t):
    j = _music_idx(chart, t)
    if j is None:
        return False
    m = chart['music']
    return max(m['kick'][j] if j < len(m['kick']) else 0, m['snare'][j] if j < len(m['snare']) else 0) >= 0.3


def _on_any(chart, t):
    j = _music_idx(chart, t)
    if j is None:
        return False
    m = chart['music']
    return max((m[k][j] if j < len(m.get(k, [])) else 0) for k in ('kick', 'snare', 'hats', 'bass', \
        'other', 'vocals')) >= 0.3


def profile(chart, res, bod, grid, ref=None):
    """Per-window effort and features. ref (reference.json) adds exertion, loudness class and percentiles."""
    tgt = {t['id']: t for t in res['targets']}
    wins = windows(chart, res, grid)
    acts_all = actions(res)
    ev_by_id = {e['id']: e for e in chart['events']}
    body_ts = np.array([e['t'] for e in acts_all if e['type'] in BODY_T])
    clump_t = np.array([c['t'] for c in bod['clumps']])
    clump3_t = np.array([c['t'] for c in bod['clumps'] if c['n'] >= 3])
    storm_t = np.array([s['t'] for s in bod['storms']])
    dts, dsh = bod['_demand_series']
    bags = []
    out = []
    for w in wins:
        t0, t1 = w['t0'], w['t1']
        mins = max((t1 - t0) / 60.0, 1e-6)
        cnt = effort_counts(res, t0, t1, tgt)
        rates = {k: cnt[k] / mins for k in COMPONENTS}
        es = [e for e in acts_all if t0 <= e['t'] < t1]
        es.sort(key=lambda e: e['t'])
        bars = [b for b in res['bars'] if w['bar0'] <= b['bar'] < w['bar1']]
        n_bars = max(1, w['bar1'] - w['bar0'])
        busy_bars = set(grid.pos(e['t'])[0] for e in es)
        gun = sum(e['type'] == 'shot' for e in es)
        whip = sum(e['type'] in ('punch', 'strike') for e in es)
        dodge = sum(e['type'] in BODY_T for e in es)
        nact = max(1, gun + whip + dodge)
        sh = np.array([gun, whip, dodge], float) / nact
        ent = -sum(p * math.log(p) for p in sh if p > 0) / math.log(3)
        ts = np.array([e['t'] for e in es])
        ioi = np.diff(np.unique(np.round(ts, 2))) if len(ts) > 2 else np.zeros(0)
        q_on = np.mean([on_grid(grid, t, 1) for t in ts]) if len(ts) else 0.0
        e_on = np.mean([on_grid(grid, t, 2) for t in ts]) if len(ts) else 0.0
        shots = [e for e in es if e['type'] == 'shot']
        pulls = sum(e['hits'] for e in shots)
        yaws = [e['yaw'] for e in es if e['type'] in HAND_T]
        whips = [e for e in es if e['type'] in ('punch', 'strike')]
        w_dodge = 0
        gaps = []
        for e in whips:
            bl = grid.beat_len(e['t'])
            if len(body_ts) and (np.abs(body_ts - e['t']) <= bl * 1.05).any():
                w_dodge += 1
            prev = body_ts[(body_ts < e['t']) & (body_ts >= e['t'] - 1.5)] if len(body_ts) else []
            if len(prev):
                gaps.append(e['t'] - prev.max())
        appr = [tgt.get(e['id'], {}).get('approach') or '' for e in whips]
        tgts_w = [tgt[e['id']] for e in es if e['type'] in HAND_T and e.get('id') in tgt]
        arr = [ev_by_id.get(t['id'], {}).get('arrival') for t in tgts_w]
        raised = [(ev_by_id.get(t['id'], {}).get('y_due') or 0) > 1.0 for t in tgts_w]
        dmask = (dts >= t0) & (dts < t1) if len(dts) else np.zeros(0, bool)
        slk = [e['slack'] for e in es if e['type'] in BODY_T and e.get('slack') is not None]
        aslk = [e['aim_slack'] for e in shots if e.get('aim_slack') is not None]
        bag = _bag(es, grid)
        sims = [cos(bag, b) for b in bags]
        # habits that separated favourites from our builds in the skeleton's first reading (LATER.md 2026-12-05)
        wx = [tgt.get(e['id'], {}).get('x_act') for e in whips]
        wx = [x for x in wx if x is not None]
        lms = [e['m'] for e in es if e['type'] in ('lean', 'reach-lean') and e.get('m', 0) >= 0.12]
        bar_verbs = {}
        for e in es:
            v = 'g' if e['type'] == 'shot' else ('w' if e['type'] in ('punch', 'strike') else 'd')
            bar_verbs.setdefault(grid.pos(e['t'])[0], set()).add(v)
        pops_ahead = sum(1 for t in tgts_w if ev_by_id.get(t['id'], {}).get('arrival') == 'pops_in'
                         and abs(ev_by_id[t['id']].get('x_due') or 9) < 2.0 and \
                             (ev_by_id[t['id']].get('ahead_due') or 99) < 10)
        body_w = [e for e in es if e['type'] not in ('shot',)]
        drum_hit = [_on_drum(chart, e['t']) for e in body_w]
        shot_hit = [_on_any(chart, e['t']) for e in shots]
        sts = np.array([e['t'] for e in shots])
        heavy = [e for e in shots if e['hits'] >= 2]
        heavy_crowd = sum(1 for e in heavy if ((np.abs(sts - e['t']) <= 0.6).sum() - 1) > 0)
        feat = {
            'act_pm': len(es) / mins, 'act_per_bar': len(es) / n_bars,
            'share_gun': sh[0], 'share_whip': sh[1], 'share_dodge': sh[2], 'verb_entropy': ent,
            'one_verb': float(sh.max()), 'rest_bars': 1 - len(busy_bars & set(range(w['bar0'], w['bar1']))) / n_bars,
            'ioi_cv': float(np.std(ioi) / np.mean(ioi)) if len(ioi) > 1 and np.mean(ioi) > 0 else 0.0,
            'on_quarter': float(q_on), 'on_eighth_only': float(e_on - q_on), 'off_grid': float(1 - \
                e_on) if len(ts) else 0.0,
            'multi_share': (sum(e['hits'] for e in shots if e['hits'] > 1) / pulls) if pulls else 0.0,
            'cross_share': float(np.mean([bool(e.get('cross')) for e in es if e['type'] in HAND_T])) if yaws else 0.0,
            'yaw_abs': float(np.mean(np.abs(yaws))) if yaws else 0.0, 'yaw_std': float(np.std(yaws)) if \
                len(yaws) > 1 else 0.0,
            'aim_per_shot': (sum(e.get('aim_travel', 0) for e in shots) / len(shots)) if shots else 0.0,
            'lean_size': (cnt['lean_m'] / cnt['leans']) if cnt['leans'] else 0.0,
            'slack_min': min(slk) if slk else 1.5, 'aim_slack_min': min(aslk) if aslk else 1.5,
            'simul_mean': float(np.mean([b['simul_max'] for b in bars])) if bars else 0.0,
            'alive_max': float(max([b['alive_max'] for b in bars] + [0])),
            'bullets_max': float(max([b['bullets_max'] for b in bars] + [0])),
            'clumps': float(((clump_t >= t0) & (clump_t < t1)).sum()) if len(clump_t) else 0.0,
            'clump3': float(((clump3_t >= t0) & (clump3_t < t1)).sum()) if len(clump3_t) else 0.0,
            'storms': float(((storm_t >= t0) & (storm_t < t1)).sum()) if len(storm_t) else 0.0,
            'demand_max': float(dsh[dmask].max()) if dmask.any() else 0.0,
            'whip_dodge_share': (w_dodge / len(whips)) if whips else 0.0,
            'dodge_to_whip_min': min(gaps) if gaps else 1.5,
            'appr_diag': (sum(a.startswith('diagonal') for a in appr) / len(appr)) if appr else 0.0,
            'appr_side': (sum(a.startswith('sideways') for a in appr) / len(appr)) if appr else 0.0,
            'pop_share': (sum(a == 'pops_in' for a in arr) / len(arr)) if arr else 0.0,
            'run_share': (sum(a == 'runs_in' for a in arr) / len(arr)) if arr else 0.0,
            'raised_share': float(np.mean(raised)) if raised else 0.0,
            'sim_prev': sims[-1] if sims else 0.0, 'sim_best_earlier': max(sims) if sims else 0.0,
            'whip_centre': (sum(abs(x) <= 0.35 for x in wx) / len(wx)) if wx else 0.0,
            'sway_small': (sum(m < 0.3 for m in lms) / len(lms)) if lms else 0.0,
            'bars_all3': sum(len(v) == 3 for v in bar_verbs.values()) / n_bars,
            'pops_ahead_pm': pops_ahead / mins,
            'drum_body': float(np.mean(drum_hit)) if drum_hit else 0.0,
            'drum_gun': float(np.mean(shot_hit)) if shot_hit else 0.0,
            'heavy_crowd': (heavy_crowd / len(heavy)) if heavy else 0.0,
            'reloads_nobeat': float(sum(1 for e in res['score'] if e['type'] == 'reload' and not \
                e['free_beat'] and t0 <= e['t'] < t1)),
        }
        bags.append(bag)
        row = {'bar0': w['bar0'], 'bar1': w['bar1'], 't0': round(t0, 2), 't1': round(t1, 2),
               'rest_offsets': sorted(b - w['bar0'] for b in range(w['bar0'], w['bar1']) if b not in busy_bars),
               'db': None if w['db'] is None else round(w['db'], 2), 'counts': cnt,
               'rates': {k: round(v, 2) for k, v in rates.items()}, 'feat': feat, '_bag': bag}
        row['partial'] = w.get('partial', False)
        out.append(row)
    if ref is not None:
        full = [w for w in out if not w['partial']]
        add_reference(full, ref)
        for w in out:
            if w['partial']:
                _reference_fields(w, ref)      # its own numbers only: it is not part of the level's statistics
    return out


def _reference_fields(w, ref):
    w['exertion'] = round(exertion(w['rates'], ref), 3)
    w['effectors'] = {k: round(v, 3) for k, v in effector_load(w['rates'], ref).items()}
    w['loud'] = loud_class(w['db'], ref)
    dist = np.array(ref['exertion']['fav_by_class'][w['loud']])
    w['pct_fav'] = round(float((dist < w['exertion']).mean() * 100), 1)


def add_reference(wins, ref):
    for w in wins:
        _reference_fields(w, ref)
    ex = np.array([w['exertion'] for w in wins])
    db = np.array([w['db'] if w['db'] is not None else -10 for w in wins])
    med = float(np.median(ex)) if len(ex) else 1.0
    rho = spearman(db, ex)
    for i, w in enumerate(wins):
        f = w['feat']
        f['exertion'] = w['exertion']
        f['ex_rel_level'] = w['exertion'] / med if med > 0 else 0.0
        f['ex_delta_prev'] = math.log((w['exertion'] + 0.05) / (wins[i - 1]['exertion'] + 0.05)) if i else 0.0
        f['level_arc_rho'] = rho
        f['level_ex_cv'] = float(np.std(ex) / np.mean(ex)) if np.mean(ex) > 0 else 0.0
        f['pct_fav'] = w['pct_fav'] / 100.0
        for e, v in w['effectors'].items():
            f['eff_' + e] = v
    return wins


def arc(wins, chart, grid):
    """Does effort follow loudness? Spearman over windows, and the loudest music segment's fullness rank."""
    ex = [w['exertion'] for w in wins]
    db = [w['db'] if w['db'] is not None else -10 for w in wins]
    rho = spearman(db, ex)
    segs = []
    for s in (chart.get('music') or {}).get('segments') or []:
        if s['endBar'] - s['startBar'] < 4:
            continue
        ws = [w for w in wins if w['bar0'] < s['endBar'] and w['bar1'] > s['startBar']]
        if not ws:
            continue
        sdb = [grid.db(b) for b in range(s['startBar'], s['endBar']) if grid.db(b) is not None]
        if not sdb:
            continue
        # fullness = exertion of the windows it overlaps, weighted by overlap
        wt = [min(w['bar1'], s['endBar']) - max(w['bar0'], s['startBar']) for w in ws]
        segs.append({'start': s['startBar'], 'end': s['endBar'], 'label': s['label'], 'db': float(np.mean(sdb)),
                     'exertion': float(np.average([w['exertion'] for w in ws], weights=wt))})
    loud_rank = None
    if len(segs) >= 2:
        loudest = max(segs, key=lambda s: s['db'])
        order = sorted(segs, key=lambda s: -s['exertion'])
        loud_rank = order.index(loudest) + 1
        loud_top = (loudest['exertion'] >= np.percentile([s['exertion'] for s in segs], 75))
    else:
        loudest, loud_top = None, None
    return {'rho': round(rho, 3), 'n_segments': len(segs), 'loudest_segment': loudest and
            {'bars': '%d-%d' % (loudest['start'], loudest['end']), 'db': round(loudest['db'], 1),
             'exertion': round(loudest['exertion'], 2)},
            'loudest_rank': loud_rank, 'loudest_in_top_quarter': None if loud_top is None else bool(loud_top)}


FEATURES = None   # filled by build_reference: the ordered list of window features the discriminator reads


def feature_vector(w, names):
    return [float(w['feat'].get(k, 0.0)) for k in names]


_REF = None
_MODEL = None

# skeleton flag kinds that are faults in their own right (any occurrence), whatever the favourites' rate
REACH_KINDS = ('guard-out-of-reach', 'punch-just-out-of-reach')


def _reference_data():
    """The reference windows and model for the profile in force: body_score (measured) or body_score_legacy."""
    name = 'body_score_legacy' if S.profile() == 'legacy' else 'body_score'
    try:
        return reference.load(name)
    except FileNotFoundError as exc:
        directory = Path(os.environ.get('GUNKATA_STUDY_DIR', reference.LOCAL.parent))
        path = directory / 'reference' / (name + '.json')
        if path.is_file():
            return json.loads(path.read_text())
        raise FileNotFoundError('the scorer needs reference windows (gunkata/data/reference/%s.json, or your own '
                                'study: python3 -m gunkata study calibrate)' % name) from exc


def ref():
    return _reference_data()['reference']


def model():
    return _reference_data()['model']


def _predict(m, X):
    Z = (np.asarray(X, float) - np.array(m['mu'])) / np.array(m['sd'])
    s = Z @ np.array(m['w'][:-1]) + m['w'][-1]
    return 1 / (1 + np.exp(-s))


def _load(p):
    if isinstance(p, dict):
        return p
    return pack.load(p)


def analyse_pack(chart):
    """Skeleton, bodies, windows with reference numbers: the shared base of score_pack and versus."""
    R = ref()
    res, bod, grid = run(chart)
    wins = profile(chart, res, bod, grid, R)
    return {'chart': chart, 'res': res, 'bod': bod, 'grid': grid,
            'wins': [w for w in wins if not w['partial']], 'coda': [w for w in wins if w['partial']]}


def likeness(A):
    R, M = ref(), model()
    song = A['chart'].get('song') or ''
    key = song if song in M['models'] else '__all__'
    m = M['models'][key]
    X = [feature_vector(w, M['features']) for w in A['wins']]
    X = np.nan_to_num(np.array(X, float)) if X else np.zeros((0, len(M['features'])))
    p = _predict(m, X) if len(X) else np.zeros(0)
    for w, v in zip(A['wins'], p):
        w['p_first_party'] = round(float(v), 3)
    lk = float(np.percentile(p, 25)) if len(p) else 0.0
    bl = R['likeness_builtin_cv']
    return {'likeness': round(lk, 3), 'mean_window_p': round(float(p.mean()), 3) if len(p) else 0.0,
            'worst_windows': [{'bars': '%d-%d' % (w['bar0'], w['bar1'] - 1), 'p': w['p_first_party']}
                              for w in sorted(A['wins'], key=lambda w: w['p_first_party'])[:3]],
            'model': 'fitted without song group %r' % key if key != '__all__' else \
                'fitted on everything (unknown song)',
            'first_party_cv': {'P10': bl['10'], 'P25': bl['25'], 'P50': bl['50']},
            'favourites_cv': R['likeness_fav_cv']}


def faults(A):
    R = ref()
    res, bod, grid, wins = A['res'], A['bod'], A['grid'], A['wins']
    out = []

    def add(kind, t, words, **kw):
        out.append(dict({'kind': kind, 't': round(float(t), 2), 'at': grid.label(t), 'bar': grid.pos(t)[0],
                         'words': words}, **kw))
    for f in bod['flags']:
        add(f['kind'], f['t'], f['words'])
    # effort: loud windows below the favourites' loud P10
    P = R['exertion']['fav_pct']['loud']
    for w in wins:
        if w['loud'] == 'loud' and w['exertion'] < P['10']:
            add('EFFORT', w['t0'], 'bars %d-%d are loud (%.1f dB) and the body works %.2f (favourites\' loud windows: '
                'P10 %.2f, P25 %.2f, median %.2f); gun %.2f torso %.2f arm %.2f' % (
                    w['bar0'], w['bar1'] - 1, w['db'], w['exertion'], P['10'], P['25'], P['50'],
                    w['effectors']['gun'], w['effectors']['torso'], w['effectors']['arm']), \
                        bars='%d-%d' % (w['bar0'], w['bar1'] - 1))
    for f in res['flags']:
        if f['kind'] in REACH_KINDS:
            add('REACH', f['t'], f['words'])
    cal = S.CALIB
    for e in res['score']:
        if e['type'] in ('lean', 'gate', 'squat', 'bow') and e.get('slack') is not None:
            thr = cal['squat'] if e['type'] in ('squat', 'bow') else cal['lean']
            if e['type'] == 'bow':
                thr = R['dodge_slack_fav']['bow']['2']
            if e['slack'] < thr:
                add('SLACK', e['t'], \
                    'a %s with %.2f s to spare (first-party 2nd percentile %.2f): too little time to get '
                    'there' % (e['type'], e['slack'], thr))
    # dodge contact to the next whip
    d2w = R['dodge_to_whip_fav']['5']
    acts = actions(res)
    body_ts = np.array([e['t'] for e in acts if e['type'] in BODY_T])
    for e in acts:
        if e['type'] in ('punch', 'strike') and len(body_ts):
            prev = body_ts[(body_ts < e['t']) & (body_ts >= e['t'] - 1.5)]
            if len(prev) and e['t'] - prev.max() < d2w:
                add('DODGE-TO-WHIP', e['t'], \
                    'a whip %.2f s after a dodge\'s contact (favourites\' 5th percentile %.2f s)'
                    % (e['t'] - prev.max(), d2w))
    out.sort(key=lambda f: f['t'])
    return out


def flag_excess(A, minutes):
    """Skeleton flag kinds whose rate per minute exceeds the favourites' 90th percentile."""
    R = ref()
    cnt = {}
    for f in A['res']['flags']:
        cnt[f['kind']] = cnt.get(f['kind'], 0) + 1
    out = {}
    for k, n in sorted(cnt.items()):
        fr = R['flag_rates_pm'].get(k)
        pm = n / minutes
        row = {'n': n, 'per_min': round(pm, 2)}
        if fr:
            row.update({'fav_p50': fr['fav_p50'], 'fav_p90': fr['fav_p90'], 'over_fav_p90': pm > fr['fav_p90']})
        out[k] = row
    return out


def effort_summary(A, minutes):
    R = ref()
    wins = A['wins']
    tot = {}
    for w in wins:
        for k, v in w['counts'].items():
            tot[k] = tot.get(k, 0) + v
    per_min = {k: round(v / minutes, 1) for k, v in tot.items()}
    lw = [w for w in wins if w['loud'] == 'loud']
    P = R['exertion']['fav_pct']['loud']
    LV = R['level']
    loud_med = float(np.median([w['exertion'] for w in lw])) if lw else None
    below25 = (sum(w['exertion'] < P['25'] for w in lw) / len(lw)) if lw else None
    below10 = (sum(w['exertion'] < P['10'] for w in lw) / len(lw)) if lw else None
    arc_result = arc(wins, A['chart'], A['grid'])
    level_fault = bool(lw) and (below10 > LV['fav']['loud_below_p10']['90'] or loud_med < \
        LV['fav']['loud_median']['10'])
    return {'per_min': per_min,
            'exertion_mean': round(float(np.mean([w['exertion'] for w in wins])), 3) if wins else None,
            'loud': {'n_windows': len(lw), 'median_exertion': None if loud_med is None else round(loud_med, 3),
                     'share_below_fav_P25': None if below25 is None else round(below25, 2),
                     'share_below_fav_P10': None if below10 is None else round(below10, 2),
                     'favourites_level_spread': {'median_exertion': LV['fav']['loud_median'],
                                                 'share_below_P10': LV['fav']['loud_below_p10']},
                     'EFFORT_LEVEL_FAULT': level_fault},
            'effectors_loud_median': {e: round(float(np.median([w['effectors'][e] for w in lw])), 2) \
                for e in ('gun', 'torso', 'arm')} if lw else None,
            'arc': dict(arc_result, favourites_rho=LV['arc_rho']['fav'], \
                favourites_loudest_in_top_quarter=LV['loudest_in_top_quarter']['fav'])}


def window_table(A):
    rows = []
    for w in A['wins'] + A.get('coda', []):
        c = w['counts']
        rows.append({'bars': '%d-%d' % (w['bar0'], w['bar1'] - 1), 't': S.mmss(w['t0']), 'db': w['db'], \
            'loud': w['loud'],
                     'exertion': w['exertion'], 'pct_fav_same_loudness': w['pct_fav'], 'effectors': w['effectors'],
                     'shots': c['shots'], 'pulls': c['pulls'], 'aim_deg': round(c['aim_deg']), \
                         'head_m': round(c['head_m'], 2),
                     'leans': c['leans'], 'lean_m': round(c['lean_m'], 2), 'squats': c['deep_squats'], \
                         'bows': c['bows'],
                     'gates': c['gates'], 'punches': c['punches'], 'strikes': c['strikes'], 'arm_m': \
                         round(c['arm_m'], 2),
                     'p_first_party': w.get('p_first_party'), 'partial': w['partial']})
    return rows


def score_pack(path, versus=None):
    """path: pack path, pack id or a pack dict. versus: optional reference chart of the same recording."""
    t0 = time.time()
    chart = _load(path)
    A = analyse_pack(chart)
    grid = A['grid']
    span = active_span(A['res'], grid)
    ts, te = grid.bar_t(span[0]) or 0.0, grid.bar_t(span[1] + 1) or float(chart.get('duration') or 60)
    minutes = max((te - ts) / 60.0, 0.1)
    lk = likeness(A)
    F = faults(A)
    counts = {}
    for f in F:
        counts[f['kind']] = counts.get(f['kind'], 0) + 1
    eff = effort_summary(A, minutes)
    if eff['loud']['EFFORT_LEVEL_FAULT']:
        counts['EFFORT_LEVEL'] = 1
    R = ref()
    out = {'id': chart.get('id'), 'song': chart.get('song'), 'origin': chart.get('origin'),
           'active_bars': list(span), 'minutes': round(minutes, 2),
           'hard_faults': {'counts': counts, 'n': sum(counts.values()), 'list': F},
           'flag_excess': flag_excess(A, minutes),
           'effort': eff, 'windows': window_table(A),
           'likeness': lk,
           'bodies': {'clumps': A['bod']['clumps'], 'storms': A['bod']['storms'], 'demand': A['bod']['demand']},
           'reference_rates': {k: R['flag_rates_pm'].get(k) for k in ('CLUMP', 'CLUMP3', 'STORM', 'DEMAND')}}
    if versus is not None:
        from . import versus as V
        B = analyse_pack(_load(versus))
        likeness(B)
        vs = V.compare(A, B)
        vs['ceiling'] = R.get('versus_ceiling')
        vs['floor'] = R.get('versus_floor')
        vs['reference_id'] = B['chart'].get('id')
        out['versus'] = vs
    out['seconds'] = round(time.time() - t0, 2)
    return out


def _np(o):
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o))


def text(d):
    L = []
    lk, ef = d['likeness'], d['effort']
    L.append('%s  (%s, song %s)  bars %d-%d, %.1f min, scored in %.1f s' % (d['id'], d['origin'], d['song'],
             d['active_bars'][0], d['active_bars'][1], d['minutes'], d['seconds']))
    L.append('FIRST-PARTY-LIKENESS %.2f  (P25 of window probabilities; first-party levels held out: '
             'P10 %.2f, P25 %.2f, '
             'median %.2f; %s)' % (lk['likeness'], lk['first_party_cv']['P10'], lk['first_party_cv']['P25'],
                                   lk['first_party_cv']['P50'], lk['model']))
    L.append('  weakest windows: ' + ', '.join('%s (%.2f)' % (w['bars'], w['p']) for w in lk['worst_windows']))
    hf = d['hard_faults']
    L.append('HARD FAULTS %d: %s' % (hf['n'], ', '.join('%s %d' % kv for kv in sorted(hf['counts'].items())) or 'none'))
    for f in hf['list'][:40]:
        L.append('  %7s bar %-4d %-14s %s' % (f['at'], f['bar'], f['kind'], f['words']))
    if len(hf['list']) > 40:
        L.append('  ... %d more' % (len(hf['list']) - 40))
    ex = [(k, v) for k, v in d['flag_excess'].items() if v.get('over_fav_p90')]
    if ex:
        L.append('skeleton flags above the favourites\' 90th percentile (per min): ' +
                 ', '.join('%s %.2f (fav P90 %.2f)' % (k, v['per_min'], v['fav_p90']) for k, v in ex))
    pm = ef['per_min']
    L.append('EFFORT per min: shots %.1f pulls %.1f aim %.0f deg head %.1f m leans %.1f (%.1f m) squats %.1f bows %.1f '
             'gates %.1f punches %.1f strikes %.1f arm %.1f m' % (pm['shots'], pm['pulls'], pm['aim_deg'], pm['head_m'],
                                                                  pm['leans'], pm['lean_m'], \
                                                                      pm['deep_squats'], pm['bows'],
                                                                  pm['gates'], pm['punches'], \
                                                                      pm['strikes'], pm['arm_m']))
    lo = ef['loud']
    if lo['n_windows']:
        L.append('  loud windows %d: median EXERTION %.2f (favourites\' levels P10 %.2f, median %.2f); '
                 'below favourites\' '
                 'loud P25 %.0f%%, below P10 %.0f%% (favourites\' levels P90 %.0f%%)%s' % (
                     lo['n_windows'], lo['median_exertion'], lo['favourites_level_spread']['median_exertion']['10'],
                     lo['favourites_level_spread']['median_exertion']['50'], 100 * lo['share_below_fav_P25'],
                     100 * lo['share_below_fav_P10'], 100 * lo['favourites_level_spread']['share_below_P10']['90'],
                     '  => EFFORT (level)' if lo['EFFORT_LEVEL_FAULT'] else ''))
        L.append('  loud-window effector loads (1.0 = favourite mean): %s' % ef['effectors_loud_median'])
    a = ef['arc']
    L.append('  arc: effort vs loudness rho %.2f (favourites P25 %.2f, median %.2f); loudest segment %s rank %s of %d '
             'by effort' % (a['rho'], a['favourites_rho']['25'], a['favourites_rho']['50'],
                            a['loudest_segment'] and a['loudest_segment']['bars'], a['loudest_rank'], a['n_segments']))
    L.append('windows (* = partial coda, short of half a window, left out of the statistics): bars  time   dB    class  EXERT  pct  gun/torso/arm  shots pulls aim  head leans '
             'squat gate whip  p(fp)')
    for w in d['windows']:
        e = w['effectors']
        L.append('  %-8s %6s %5.1f %-6s %5.2f %4.0f  %.2f/%.2f/%.2f  %4d %4d %5d %4.1f %4d %4d %4d %4d  %s' % (
            w['bars'] + ('*' if w.get('partial') else ''), w['t'], w['db'] if w['db'] is not None else 0, w['loud'], w['exertion'], \
                w['pct_fav_same_loudness'],
            e['gun'], e['torso'], e['arm'], w['shots'], w['pulls'], w['aim_deg'], w['head_m'], w['leans'],
            w['squats'] + w['bows'], w['gates'], w['punches'] + w['strikes'],
            '%.2f' % w['p_first_party'] if w['p_first_party'] is not None else '-'))
    if 'versus' in d:
        v = d['versus']
        L.append('VERSUS %s: AGREEMENT %.3f  parts %s' % (v['reference_id'], v['agreement'], v['parts']))
        if v.get('ceiling'):
            L.append('  0 = chance. Realistic ceiling (two first-party charters, one recording: %s) %.3f; floor (two '
                     'first-party charts of different songs, window k vs window k) median %.3f, P90 %.3f' % (
                         v['ceiling']['pair'], v['ceiling']['agreement'], (v.get('floor') or \
                             {}).get('median', float('nan')),
                         (v.get('floor') or {}).get('p90', float('nan'))))
        L.append('  bars       verbs gen | ref   exert gen | ref   rests gen | ref   verbs effort rests')
        for r in v['windows']:
            L.append('  %-9s %9s | %-9s %5.2f | %-5.2f %8s | %-8s %5.2f %5.2f %5.2f' % (
                r['bars'], r['verbs_gen'], r['verbs_ref'], r['exertion_gen'], r['exertion_ref'],
                len(r['rest_gen']), len(r['rest_ref']), r['verbs'], r['effort'], r['rests']))
    return '\n'.join(L)


def main():
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'):
        print(__doc__)
        return
    vs = a[a.index('--versus') + 1] if '--versus' in a else None
    from gunkata.hear.song_map import load_map
    music = load_map(a[a.index('--song-map') + 1]) if '--song-map' in a else None
    d = score_pack(S.load(a[0], music=music), versus=vs)
    if '--json' in a:
        json.dump(d, open(a[a.index('--json') + 1], 'w'), indent=1, default=_np)
    if '--quiet' not in a:
        print(text(d))


if __name__ == '__main__':
    main()
