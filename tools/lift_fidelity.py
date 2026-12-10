#!/usr/bin/env python3
"""Does a passage lifted from a source chart still resemble its source once built into a level?

It catches a "lift" that kept only the name: a passage said to be taken from a built-in level's chart whose built
enemies no longer fall on the source's beats, sides, families, tiers, groups, mirrored pairs and obstacles. The
source window's items are matched one to one to the built part's (scipy's linear_sum_assignment on the beat
difference, pairs within half a beat, a small cost for a side, family or tier mismatch), over every uniform shift in
quarter beats and both mirrorings; the best is kept. Components, each a share of the source items or figures:
  C matched; T within a quarter beat; S same side (after mirroring); M same family; H same tier;
  G groups (2+ due within 0.1 s) kept as groups; P mirrored pairs kept mirrored; O obstacle instants kept.
F = 100 x the mean of the components present (G, P and O only when the source has them). POS, the best share whose
positions agree at some distance scale (ahead within 3 m, x within 1.5 m), is reported beside it, not in F.

With --baseline-dir (other pack charts), bar-aligned windows of the same length from other charts with an enemy
count within 30 % of the source's are scored against the part the same way: F above their maximum is REAL LIFT,
above their mean + 1 sd LOOSE, otherwise NAME ONLY. --control scores the source window against itself mirrored,
shifted two beats and at 0.8 of its distances (should be near 100).

    python3 tools/lift_fidelity.py "local-scenes/Name.zip" --at 61.2 --beats 32 \\
        --source local-data/study/pack/Scene.json --source-beat 128 --source-beats 24 \\
        --baseline-dir local-data/study/pack --baseline 20 --seed 7 --control

The built level is a ZIP (gunkata.body.pack.from_zip) or a pack JSON; the source and the baseline are pack-format
charts (events with beat_due / beat, grid.bpm and grid.beat_times), such as the study's local-data/study/pack/.
They are read only; nothing from them is written anywhere.
"""
import argparse
import math
import os
import random
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SCALES = (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.6)
BIG = 1e3


def side(x):
    return 0 if abs(x) < .75 else (1 if x > 0 else -1)


def family(e):
    kind = e.get('kind')
    if kind in ('guard', 'rider', 'bomb'):
        return kind
    arrival = e.get('arrival', '')
    if arrival in ('drops', 'rises'):
        return 'drop'
    if 'Walk' in str(e.get('seq', '')):
        return 'walk'
    if arrival == 'runs_in':
        run = e.get('run_m')
        if run is None:
            path = e.get('path') or [[0, 0, 0, 0]]
            run = math.hypot(path[-1][1] - path[0][1], path[-1][3] - path[0][3])
        return 'run' if run >= 3 else 'walk'
    if arrival == 'rides':
        return 'rider'
    return 'pop'


def _beat_of(chart):
    grid = chart.get('grid') or {}
    bt = grid.get('beat_times')
    if bt and len(bt) > 1:
        from gunkata.body.pack import Clock
        return Clock(grid).beat
    bpm = float(grid.get('bpm') or 120)
    return lambda t: t * bpm / 60.0


def items(chart, b0, beats):
    """(enemy items, obstacle beats) of a pack chart between beat b0 and b0 + beats, beats relative to b0."""
    beat = _beat_of(chart)
    S, O = [], []
    for e in chart['events']:
        if e.get('kind') == 'obstacle':
            b = e.get('beat')
            b = beat(e['t']) if b is None else b
            if b0 - 1e-6 <= b < b0 + beats:
                O.append(b - b0)
            continue
        b = e.get('beat_due')
        b = beat(e['t_due']) if b is None else b
        if not b0 - 1e-6 <= b < b0 + beats:
            continue
        fam = family(e)
        S.append({'b': b - b0, 't': e['t_due'], 'x': float(e.get('x_due') or 0), 'y': float(e.get('y_due') or 0),
                  'a': float(e.get('ahead_due') or 0), 'fam': fam,
                  'tier': fam if fam in ('guard', 'rider', 'bomb') else str(e.get('hits', 1))})
    return S, O


def _groups(S):
    order = sorted(range(len(S)), key=lambda i: S[i]['t'])
    groups, cur = [], order[:1]
    for i in order[1:]:
        if S[i]['t'] - S[cur[-1]]['t'] <= .1:
            cur.append(i)
        else:
            groups.append(cur)
            cur = [i]
    if cur:
        groups.append(cur)
    return [g for g in groups if len(g) >= 2]


def _pairs(S):
    out = []
    for i in range(len(S)):
        for j in range(i + 1, len(S)):
            a, b = S[i], S[j]
            if (abs(a['b'] - b['b']) <= 1 and abs(a['x']) >= 1 and abs(b['x']) >= 1 and a['x'] * b['x'] < 0
                    and abs(a['x'] + b['x']) <= 1):
                out.append((i, j))
    return out


def score_alignment(S, SO, T, TO, shift, mirror):
    """(F, POS, components, mean beat offset of the matches) of the source items S (obstacle beats SO) shifted by
    `shift` beats and mirrored (-1) or not (+1), against the target items T (obstacle beats TO)."""
    from scipy.optimize import linear_sum_assignment
    n = len(S)
    if not n:
        return 0.0, 0.0, {}, 1.0
    match = {}
    if T:
        cost = np.full((n, len(T)), BIG)
        for i, s in enumerate(S):
            for j, t in enumerate(T):
                d = abs(s['b'] + shift - t['b'])
                if d <= .5:
                    cost[i, j] = (d + .05 * (side(mirror * s['x']) != side(t['x'])) + .05 * (s['fam'] != t['fam'])
                                  + .05 * (s['tier'] != t['tier']))
        for i, j in zip(*linear_sum_assignment(cost)):
            if cost[i, j] < BIG:
                match[int(i)] = T[int(j)]
    comp = {
        'C': len(match) / n,
        'T': sum(abs(S[i]['b'] + shift - t['b']) <= .25 for i, t in match.items()) / n,
        'S': sum(side(mirror * S[i]['x']) == side(t['x']) for i, t in match.items()) / n,
        'M': sum(S[i]['fam'] == t['fam'] for i, t in match.items()) / n,
        'H': sum(S[i]['tier'] == t['tier'] for i, t in match.items()) / n,
    }
    groups = _groups(S)
    if groups:
        kept = 0
        for g in groups:
            ts = sorted(match[i]['t'] for i in g if i in match)
            kept += any(b - a <= .1 for a, b in zip(ts, ts[1:]))
        comp['G'] = kept / len(groups)
    pairs = _pairs(S)
    if pairs:
        comp['P'] = sum(i in match and j in match and abs(match[i]['x']) >= .75 and abs(match[j]['x']) >= .75
                        and match[i]['x'] * match[j]['x'] < 0 for i, j in pairs) / len(pairs)
    instants = sorted({round(b * 4) / 4 for b in SO})
    if instants:
        comp['O'] = sum(any(abs(b + shift - o) <= .25 for o in TO) for b in instants) / len(instants)
    F = 100 * statistics.mean(comp.values())
    POS = max(sum(abs(k * S[i]['a'] - t['a']) <= 3 and abs(k * mirror * S[i]['x'] - t['x']) <= 1.5
                  for i, t in match.items()) / n for k in SCALES)
    off = statistics.mean(abs(S[i]['b'] + shift - t['b']) for i, t in match.items()) if match else 1.0
    return F, 100 * POS, comp, off


def best_alignment(S, SO, T, TO, source_beats, target_beats):
    """The best (F, POS, components, shift, mirror) over uniform quarter-beat shifts and both mirrorings. The source
    window slides over the part when the part is longer; otherwise the part slides over the source, and only the
    source items that fall inside the part are scored. Ties go to the smaller mean beat offset."""
    lo, hi = min(0.0, target_beats - source_beats), max(0.0, target_beats - source_beats)
    best, key = (-1.0, -1.0, {}, 0.0, 1), (-1.0, -1.0, 0.0)
    for k in range(int(round((hi - lo) * 4)) + 1):
        shift = lo + k / 4
        inside = [s for s in S if -1e-6 <= s['b'] + shift < target_beats]
        inside_o = [b for b in SO if -1e-6 <= b + shift < target_beats]
        if not inside:
            continue
        for mirror in (1, -1):
            F, POS, comp, off = score_alignment(inside, inside_o, T, TO, shift, mirror)
            if (round(F, 6), round(POS, 6), -off) > key:
                best, key = (F, POS, comp, shift, mirror), (round(F, 6), round(POS, 6), -off)
    return best


def control_items(S, SO, shift=2.0, scale=.8):
    """The source window mirrored, shifted and at a distance scale: a positive control."""
    T = [dict(s, b=s['b'] + shift, x=-s['x'] * scale, a=s['a'] * scale) for s in S]
    return T, [b + shift for b in SO]


def bar_starts(chart):
    grid = chart.get('grid') or {}
    bars = grid.get('bars') or []
    if bars:
        return [b['beat'] for b in bars]
    n = len(grid.get('beat_times') or [])
    return list(range(0, n, 4))


def baseline_scores(charts, n_source, source_beats, T, TO, target_beats, count=20, seed=7):
    """F of `count` random bar-aligned windows of other charts (enemy count within 30 % of n_source)."""
    pool = []
    for chart in charts:
        for b0 in bar_starts(chart):
            S, SO = items(chart, b0, source_beats)
            if S and abs(len(S) - n_source) <= .3 * n_source:
                pool.append((S, SO))
    random.Random(seed).shuffle(pool)
    return [best_alignment(S, SO, T, TO, source_beats, target_beats)[0] for S, SO in pool[:count]]


def verdict(F, base):
    if not base:
        return None
    mean = statistics.mean(base)
    sd = statistics.pstdev(base) if len(base) > 1 else 0.0
    if F > max(base):
        return 'REAL LIFT'
    if F > mean + sd:
        return 'LOOSE'
    return 'NAME ONLY'


def load_chart(path):
    from gunkata.body import pack
    return pack.from_zip(path) if str(path).lower().endswith('.zip') else pack.load(path)


def _components(comp):
    return '  '.join(f'{k} {v * 100:.0f}' for k, v in comp.items())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('level', help='the built level: a ZIP or a pack JSON')
    ap.add_argument('--at', type=float, required=True, help='start of the lifted part in the level, seconds')
    ap.add_argument('--beats', type=float, required=True, help='length of the part, beats')
    ap.add_argument('--source', required=True, help='the source chart, pack JSON')
    ap.add_argument('--source-beat', type=float, required=True, help='first beat of the source window')
    ap.add_argument('--source-beats', type=float, default=24, help='length of the source window, beats (default 24)')
    ap.add_argument('--baseline-dir', help='folder of other pack charts for a random-passage baseline')
    ap.add_argument('--baseline', type=int, default=20, help='number of baseline windows (default 20)')
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--control', action='store_true', help='also score the positive control')
    a = ap.parse_args(argv)
    level = load_chart(a.level)
    b_at = _beat_of(level)(a.at)
    T, TO = items(level, b_at, a.beats)
    source = load_chart(a.source)
    S, SO = items(source, a.source_beat, a.source_beats)
    print(f'source: {len(S)} enemies, {len(SO)} obstacles in beats {a.source_beat:g}-{a.source_beat + a.source_beats:g}; '
          f'part: {len(T)} enemies, {len(TO)} obstacles in {a.beats:g} beats from {a.at:g} s (beat {b_at:.2f})')
    if not S:
        print('the source window holds no enemies')
        return 1
    F, POS, comp, shift, mirror = best_alignment(S, SO, T, TO, a.source_beats, a.beats)
    print(f'F {F:.1f}  POS {POS:.1f}  (shift {shift:+g} beats, {"mirrored" if mirror < 0 else "not mirrored"})')
    print('  ' + _components(comp))
    if a.control:
        CT, CTO = control_items(S, SO)
        cF, cPOS, ccomp, _, _ = best_alignment(S, SO, CT, CTO, a.source_beats, a.source_beats + 2)
        print(f'control (mirrored, +2 beats, distances x0.8): F {cF:.1f}  POS {cPOS:.1f}  {_components(ccomp)}')
    if a.baseline_dir:
        src = Path(a.source).resolve()
        charts = []
        for p in sorted(Path(a.baseline_dir).glob('*.json')):
            if p.resolve() == src:
                continue
            try:
                c = load_chart(p)
            except (OSError, ValueError):
                continue
            if isinstance(c, dict) and isinstance(c.get('events'), list):
                charts.append(c)          # anything that is not a pack chart is skipped
        base = baseline_scores(charts, len(S), a.source_beats, T, TO, a.beats, a.baseline, a.seed)
        if base:
            print(f'baseline: {len(base)} random windows, F mean {statistics.mean(base):.1f}, '
                  f'sd {statistics.pstdev(base):.1f}, max {max(base):.1f}')
            print('verdict:', verdict(F, base))
        else:
            print('baseline: no window of a comparable size found')
    return 0


if __name__ == '__main__':
    sys.exit(main())
