"""The project's play rules (FIRM) and the chart-level bounds (BOUNDED) on a built level's event chart.

Input: the event chart place_gates.measure_zip makes from a ZIP (one event per enemy and obstacle: kind, etype,
arrival, t_cue, t_due, x_due, ahead_due, t_first_fire, hits; obstacles with t_contact, otype). Each function returns
gate dicts in place_gates' shape: id, name, value, range, status (PASS / FAIL / REPORT / N/A), offenders, detail.

The play rules are this project's rules for a good level, from a player's verdicts in the headset; where the built-in
levels differ, docs/gates.md says how.
"""
import bisect
import csv
import math
from collections import Counter

REACH_X, REACH_LO, REACH_HI = 0.6, 0.6, 1.4      # arm's reach on the due beat: |x| <= 0.6 m, 0.6-1.4 m ahead
PUNCH_GAP = 0.35            # s between two punches with one gun hand (one beat to about 170 BPM)
SHOT_TO_PUNCH = 0.30        # s from a shot to the next punch
BRUTE_ALONE = 0.60          # s: nobody else due this close to a 4-hit enemy that is shot
BESIDE_MAX = 6              # stops 1.2-4 m beside the player and fires from there: built-in levels 0-6 a level


def _gate(gid, name, value, rng, ok, offenders=(), detail='', status=None):
    return {'id': gid, 'name': name, 'value': value, 'range': rng,
            'status': status or ('PASS' if ok else 'FAIL'), 'offenders': list(offenders), 'detail': detail}


def _off(t, what, e=None):
    o = {'t': round(float(t), 2), 'kind': None, 'what': what, 'who': None, 'x': None, 'y': None, 'ahead': None}
    if e is not None:
        o.update(x=round(float(e.get('x_due') or 0), 1), y=round(float(e.get('y_due') or 0), 1),
                 ahead=round(float(e.get('ahead_due') or 0), 1), who='%s %s' % (e.get('etype'), e.get('seq') or ''))
    return o


def enemies(chart):
    return [e for e in chart['events'] if e['kind'] != 'obstacle']


def obstacles(chart):
    return [e for e in chart['events'] if e['kind'] == 'obstacle']


def is_guard(e):
    return e['kind'] == 'guard' or e.get('etype') == 'Shield'


def in_reach(e):
    return abs(e.get('x_due') or 0) <= REACH_X and REACH_LO <= (e.get('ahead_due') or 0) <= REACH_HI


def punches(chart):
    """What the player strikes: shield guards and anything due in arm's reach."""
    return sorted((e for e in enemies(chart) if is_guard(e) or in_reach(e)), key=lambda e: e['t_due'])


ONE_SWING_GAP = 0.30        # s: two shield guards this close (or closer) can be one swing through both
ONE_SWING_SIDE, ONE_SWING_DEPTH = 0.70, 0.30      # m: they end this close sideways and in depth


def one_swing_ok(pu, i, pair_times, tol=0.06):
    """Is the close pair pu[i], pu[i+1] inside a declared one-swing group? Only when the level declares it (a design's
    two or three guards sharing a run_tag, or `gates --one-swing`): every guard of the group is a shield guard in reach,
    the group spans at most ONE_SWING_GAP, side by side its neighbours end within ONE_SWING_SIDE of each other and all
    within ONE_SWING_DEPTH in depth (two shoulder to shoulder, or three across on one instant: one sweep of the arm takes
    them), and no other strike falls within PUNCH_GAP of the group. Anything else under PUNCH_GAP still fails."""
    a, b = pu[i], pu[i + 1]
    for times in pair_times:
        times = sorted(times)
        members = [p for p in pu if times[0] - tol <= p['t_due'] <= times[-1] + tol]
        if a not in members or b not in members or len(members) != len(times):
            continue
        if not all(is_guard(m) and in_reach(m) for m in members):
            return False
        if members[-1]['t_due'] - members[0]['t_due'] > ONE_SWING_GAP + 1e-3:
            return False
        across = sorted(members, key=lambda m: m.get('x_due') or 0)
        if any(abs((q.get('x_due') or 0) - (p.get('x_due') or 0)) > ONE_SWING_SIDE + 1e-6 for p, q in zip(across, across[1:])):
            return False
        depth = [m.get('ahead_due') or 0 for m in members]
        if max(depth) - min(depth) > ONE_SWING_DEPTH:
            return False
        if not all(any(abs(m['t_due'] - t) <= tol for m in members) for t in times):
            return False
        first, last = pu.index(members[0]), pu.index(members[-1])
        if first > 0 and members[0]['t_due'] - pu[first - 1]['t_due'] < PUNCH_GAP - 1e-3:
            return False
        if last + 1 < len(pu) and pu[last + 1]['t_due'] - members[-1]['t_due'] < PUNCH_GAP - 1e-3:
            return False
        return True
    return False


def first_tempo_gate(zip_path):
    """FIRM R6: the first tempo section starts within the first beat of the song. All 153 built-in charts start at sample
    0 and every ZIP of ours that loaded starts inside the first beat; one that started 2.4 beats in froze on load in
    the headset (unproven cause, but a safe rule). Reads the ZIP's chart file; the sample rate is not needed."""
    import json
    import zipfile
    start = beat_len = None
    try:
        with zipfile.ZipFile(zip_path) as archive:
            names = [n for n in archive.namelist() if n.endswith('.pw_event')]
            sections = json.loads(archive.read(names[0])).get('tempoSections') if names else None
            if sections:
                start, beat_len = float(sections[0]['startSample']), float(sections[0]['samplesPerBeat'])
    except (OSError, ValueError, KeyError, IndexError, zipfile.BadZipFile):
        pass
    if start is None:
        return _gate('R6', 'the first tempo section starts within the first beat of the song', 'n/a', '<= 1 beat', True,
                     status='N/A', detail='no tempo section found in the ZIP')
    beats = start / beat_len
    return _gate('R6', 'the first tempo section starts within the first beat of the song', round(beats, 2), '<= 1 beat',
                 beats <= 1.0 + 1e-9, [_off(0.0, 'first tempo section at sample %d = %.2f beats in' % (start, beats))]
                 if beats > 1.0 + 1e-9 else [])


def play_rules(chart, motifs=None, beat=None, one_swing=()):
    """FIRM: the project's play rules. `one_swing`: (t0, t1) seconds of the pairs of guards a design declares one swing."""
    en = enemies(chart)
    G = []
    pu = punches(chart)
    allowed = [i for i in range(len(pu) - 1) if pu[i + 1]['t_due'] - pu[i]['t_due'] < PUNCH_GAP - 1e-3
               and one_swing_ok(pu, i, one_swing)]
    close = [(a, b) for i, (a, b) in enumerate(zip(pu, pu[1:]))
             if b['t_due'] - a['t_due'] < PUNCH_GAP - 1e-3 and i not in allowed]
    G.append(_gate('R1a', 'single pistol: two punches closer than %.2f s (one gun hand)' % PUNCH_GAP, len(close), '0',
                   not close, [_off(b['t_due'], 'punch %.2f s after the last' % (b['t_due'] - a['t_due']), b)
                               for a, b in close],
                   detail=('%d one-swing pairs allowed (declared by the design, shoulder to shoulder, one swing takes both)'
                           % len(allowed)) if allowed else ''))
    shots = sorted((e for e in en if not is_guard(e) and not in_reach(e) and e['kind'] != 'bomb'), key=lambda e: e['t_due'])
    sp = []
    for s in shots:
        for p in pu:
            if 0 < p['t_due'] - s['t_due'] < SHOT_TO_PUNCH - 1e-3:
                sp.append(_off(p['t_due'], 'punch %.2f s after a shot' % (p['t_due'] - s['t_due']), p))
    G.append(_gate('R1b', 'single pistol: a punch closer than %.2f s after a shot' % SHOT_TO_PUNCH, len(sp), '0', not sp, sp))
    G.append(shield_gate(chart, motifs, beat))
    brutes = [e for e in en if (e.get('hits') or 1) >= 4 and not is_guard(e) and not in_reach(e)]      # a brute in reach is punched, not shot
    crowd = []
    for b in brutes:
        others = [e for e in en if e is not b and abs(e['t_due'] - b['t_due']) < BRUTE_ALONE]
        if others:
            crowd.append(_off(b['t_due'], '%d other enemies due within %.1f s' % (len(others), BRUTE_ALONE), b))
    G.append(_gate('R3', 'a brute to be shot stands alone (nobody else due within %.1f s)' % BRUTE_ALONE, len(crowd), '0',
                   not crowd, crowd))
    movers = [e for e in en if e.get('arrival') in ('runs_in', 'drops', 'rises', 'rides') and not is_guard(e)]
    beside = [e for e in movers
              if 1.2 <= math.hypot(e.get('x_due') or 0, e.get('ahead_due') or 0) <= 4.0 and abs(e.get('x_due') or 0) > 0.75
              and e.get('t_first_fire') is not None and e['t_due'] - 0.05 <= e['t_first_fire'] <= e['t_due'] + 1.5]
    G.append(_gate('R4', 'close runners keep coming: movers that stop 1.2-4 m beside the player and fire from there',
                   len(beside), '<= %d' % BESIDE_MAX, len(beside) <= BESIDE_MAX,
                   [_off(e['t_due'], 'stops %.1f m away, beside the path, fires at %.2f s' % (
                       math.hypot(e['x_due'], e['ahead_due']), e['t_first_fire']), e) for e in beside]))
    G.append(motif_gate(chart, motifs, beat))
    return G


def read_motifs(path):
    """Motif statements from a design's motifs.csv (gunkata/design format): rows with time_s, status, answer."""
    with open(path, newline='') as f:
        return [r for r in csv.DictReader(f)]


def _confirmed(motifs):
    return [m for m in motifs if (m.get('status') or '').lower() in ('confirmed', 'sure', 'by ear')]


def shield_gate(chart, motifs, beat):
    """A punch the level depends on is a shield guard: every motif statement the design answers with a punch has a
    shield guard on it. (Any other enemy in reach can also be shot, so its punch is the player's choice.)"""
    if motifs is None:
        return _gate('R2', 'a punch the level depends on is a shield guard', '-', 'all', True,
                     detail='no motif table given: the punches the design depends on are not known', status='N/A')
    beat = beat or 0.5
    rows = [m for m in _confirmed(motifs) if (m.get('answer') or '').lower() == 'punch']
    guards = [e for e in enemies(chart) if is_guard(e)]
    bad = [m for m in rows if not any(abs(e['t_cue'] - float(m['time_s'])) <= beat / 2 + 1e-3 for e in guards)]
    return _gate('R2', 'a punch the level depends on is a shield guard (motif statements answered by a punch)',
                 '%d / %d' % (len(rows) - len(bad), len(rows)), 'all', not bad,
                 [_off(float(m['time_s']), 'motif %s (bar %s beat %s): no shield guard on it' % (
                     m.get('motif'), m.get('bar'), m.get('beat'))) for m in bad])


def optional_punches(chart):
    """DESCRIPTIVE: enemies due in arm's reach that are not shield guards (the player may strike or shoot them)."""
    bare = [e for e in enemies(chart) if in_reach(e) and not is_guard(e) and e['kind'] != 'bomb']
    return _gate('D2', "enemies due in arm's reach that are not shield guards (optional punches)", len(bare), 'reported',
                 True, status='REPORT')


def motif_gate(chart, motifs, beat):
    if motifs is None:
        return _gate('R5', 'every confirmed motif statement answered', '-', 'all', True,
                     detail='no motif table given (--motifs, or --design with a motifs.csv)', status='N/A')
    rows = _confirmed(motifs)
    beat = beat or 0.5
    en = enemies(chart)
    missing = []
    for m in rows:
        t = float(m['time_s'])
        want = (m.get('answer') or 'any').lower()
        near = [e for e in en if abs((e['t_cue'] if is_guard(e) else e['t_due']) - t) <= beat / 2 + 1e-3]
        if want == 'punch':
            near = [e for e in near if is_guard(e) or in_reach(e)]
        if want == 'dodge':
            near = [o for o in obstacles(chart) if abs(o['t_contact'] - t) <= beat / 2 + 1e-3]
        if not near:
            missing.append(_off(t, 'motif %s (bar %s beat %s) has no %s answer within half a beat' % (
                m.get('motif'), m.get('bar'), m.get('beat'), want)))
    return _gate('R5', 'every confirmed motif statement answered (within half a beat)', '%d / %d' % (len(rows) - len(missing), len(rows)),
                 'all', not missing, missing)


def chart_bounds(chart, beat):
    """BOUNDED: what the built-in levels essentially always do (pooled; docs/gates.md)."""
    en = sorted(enemies(chart), key=lambda e: e['t_due'])
    ob = obstacles(chart)
    G = []
    if not en:
        return G
    grid = chart.get('grid') or {}
    bt = grid.get('beat_times') or []

    def on_beat(t):
        if not bt:
            return True
        j = bisect.bisect_left(bt, t)
        return min(abs(bt[k] - t) for k in (j - 1, j) if 0 <= k < len(bt)) <= 0.03
    times = sorted({round(o['t_contact'], 3) for o in ob})
    whole = sum(on_beat(t) for t in times)
    share = 100.0 * whole / len(times) if times else 100.0
    G.append(_gate('C1', 'obstacles on whole beats %', round(share, 1), '>= 95', share >= 95,
                   [_off(t, 'obstacle off the beat') for t in times if not on_beat(t)][:20]))
    acts = sorted([e['t_due'] for e in en] + [o['t_contact'] for o in ob])
    gaps = [(b - a, a) for a, b in zip(acts, acts[1:])]
    longest = max(gaps, default=(0.0, 0.0))
    G.append(_gate('C2', 'longest stretch with nothing to do, s', round(longest[0], 1), '<= 17', longest[0] <= 17,
                   [] if longest[0] <= 17 else [_off(longest[1], '%.1f s with nothing' % longest[0])]))
    over8 = [g for g in gaps if g[0] > 8]
    G.append(_gate('C3', 'stretches over 8 s with nothing to do', len(over8), '<= 4', len(over8) <= 4,
                   [_off(a, '%.1f s with nothing' % g) for g, a in over8] if len(over8) > 4 else []))
    armed = sum(1 for e in en if e.get('t_first_fire') is not None or is_guard(e) or e['kind'] == 'bomb')
    ash = 100.0 * armed / len(en)
    G.append(_gate('C4', 'enemies that threaten (fire, strike or fly at the player) %', round(ash, 1), '>= 85', ash >= 85))
    t0 = en[0]['t_due']
    bar = 4 * (beat or 0.5)
    first = [e for e in en if e['t_due'] < t0 + 8 * bar]
    per = Counter(round(e['t_due'], 2) for e in first)
    most = max(per.values(), default=0)
    G.append(_gate('C5', 'gentle opening: most enemies due on one beat in the first 8 bars', most, '<= 4', most <= 4))
    bars = Counter()
    dodges = Counter()
    for e in en:
        bars[int((e['t_due'] - t0) // bar)] += 1
    for o in ob:
        dodges[int((o['t_contact'] - t0) // bar)] += 1
    heavy = [b for b in bars if bars[b] >= 4 and dodges.get(b, 0) >= 3]
    G.append(_gate('C6', 'bars with 3 or more dodges and 4 or more enemies', len(heavy), '<= 6', len(heavy) <= 6,
                   [_off(t0 + b * bar, '%d enemies, %d dodges in one bar' % (bars[b], dodges[b])) for b in sorted(heavy)]
                   if len(heavy) > 6 else []))
    return G
