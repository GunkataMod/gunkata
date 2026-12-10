"""Check a paper design without building a level."""
import json
import math
from collections import Counter
from dataclasses import dataclass, fields
from gunkata import reference

@dataclass
class Rules:
    min_visible_before_fire_s: float = 0.5
    shoot_appear_max_deg: float = 45.0
    shoot_due_max_deg: float = 60.0
    firing_stop_min_m: float = 4.0
    punch_path_max_x_m: float = 0.5
    punch_path_max_ahead_m: float = 1.25
    separable_window_s: float = 0.6
    separable_min_az_deg: float = 6.0
    separable_min_el_deg: float = 12.0
    motif_window_s: float = 0.33
    guard_clear_after_s: float = 1.9
    shot_before_guard_s: float = 0.25
    wide_floor_x_m: float = 3.6
    punch_run_gap_s: float = 1.2
    punch_min_gap_s: float = 0.5
    one_instant_s: float = 0.05
    one_instant_max: int = 2
    one_instant_max_sep_deg: float = 25.0
    shot_punch_gap_beats: float = 2.0
    punch_then_dodge_beats: float = 3.0
    magazine: int = 15
    reload_seam_s: float = 1.2
    magazine_note_at: int = 2
    heavy_dodge_window_s: float = 0.6
    brute_alone_s: float = 1.0
    occlusion_samples: int = 8
    hidden_share_max: float = 0.5
    air_gap_s: float = 2.0
    long_gap_s: float = 4.0
    hidden_start_words: tuple = ('door', 'behind', 'bay', 'gap', 'cover')
    near_band_m: float = 6.0
    crossing_min_deg: float = 25.0

@dataclass
class Report:
    problems: list
    notes: list
    stats: dict
    per_section: dict
    seams: list
    bounded: list
    descriptive: list
    reload_rows: list

def at(r):
    return f"{r['bar']}.{r['beat']:g}"

def bearing(x, y, ahead, feet_to=1.2):
    return math.degrees(math.atan2(x, ahead)), math.degrees(math.atan2(y + feet_to - 1.6, math.hypot(x, ahead)))

def _enemy_checks(design, rules, EN, P):
    """Port compose.py E5, E1, E6, E3 and punch path."""
    for r in EN:
        if not r['anchor']: P(f"E5 unanchored {at(r)}")
        az, el = bearing(r['x'], r['y'], r['ahead'])
        r['az'], r['el'] = round(az, 1), round(el, 1)
        saz = math.degrees(math.atan2(r['start_x'], r['start_ahead']))
        r['az_appear'] = round(saz, 1)
        dist = math.hypot(r['x'], r['ahead'])
        r['dist'] = round(dist, 2)
        f = r['fires_s_from_due']
        if f is not None:
            vis = r['appears_s_before'] + f
            if vis < rules.min_visible_before_fire_s - 1e-6:
                P(f"E1 fires {vis:.2f} s after appearing {at(r)} {r['what']} {r['seq']}")
        if r['role'] == 'shoot':
            if abs(saz) > rules.shoot_appear_max_deg: P(f"E6 appears at {saz:.0f} deg {at(r)}")
            if abs(az) > rules.shoot_due_max_deg: P(f"E6 due at {az:.0f} deg {at(r)}")
            if f is not None and dist < rules.firing_stop_min_m: P(f"E3 firing enemy stops {dist:.1f} m away {at(r)}")
        else:
            if not design.behaviours[r['seq']].get('punch_ok'): P(f"E3 punch target with seq {r['seq']} {at(r)}")
            if abs(r['x']) > rules.punch_path_max_x_m or r['ahead'] > rules.punch_path_max_ahead_m:
                P(f"punch target not in his path {at(r)}")

def _separable(rules, SH, P):
    """Port compose.py E4."""
    # separable
    for i, a in enumerate(SH):
        for b in SH[i + 1:]:
            if b['t'] - a['t'] > rules.separable_window_s: break
            daz, de = abs(a['az'] - b['az']), abs(a['el'] - b['el'])
            if daz < rules.separable_min_az_deg and de < rules.separable_min_el_deg:
                P(f"E4 not separable {at(a)} / {at(b)}: {daz:.1f} deg apart, {de:.1f} in height")

def _motif_answers(design, rules, ROWS, T, P):
    """Port compose.py E7."""
    # horn exclusivity
    for motif in design.motifs:
        if not motif['answer'] or motif['status'] == 'rejected':
            continue
        b, bt = motif['bar'], motif['beat']
        here = [r for r in ROWS if r['kind'] != 'setpiece' and abs(r['t'] - T(b, bt)) < rules.motif_window_s]
        answer = motif['answer']
        mine = [r for r in here if abs(r['t'] - T(b, bt)) < 1e-3 and (answer == 'any' or r['role'] == \
            answer or (answer == 'dodge' and r['kind'] == 'obstacle'))]
        if len(mine) != 1: P(f"E7 motif {motif['motif']} {b}.{bt:g} has {len(mine)} answers")
        if len(here) != len(mine):
            extra = [at(r) + ' ' + r['what'] for r in here if r not in mine]
            P(f"E7 something else due within {rules.motif_window_s:g} s of motif "
              f"{motif['motif']} {b}.{bt:g}: {extra}")

def _guards(design, rules, EN, OB, SH, P):
    """Port compose.py E9 and guard shot rules."""
    # guards: clear lane after, no shot just before, no wide shooter near
    for g in [r for r in EN if design.behaviours[r['seq']].get('guard')]:
        for o in OB:
            d = o['t'] - g['t']
            if 0 <= d < rules.guard_clear_after_s:
                sp = {'L': (-0.75, 0.0), 'R': (0.0, 0.75), 'C': (-0.375, 0.375), 'EL': (-1.075, -0.325), \
                    'ER': (0.325, 1.075)}.get(o['where']); same_half = o['what'] != 'pillar' or (sp[0] - \
                    0.5 <= g['x'] <= sp[1] + 0.5)
                if same_half: P(f"E9 obstacle {at(o)} {o['what']}{o['where']} {d:.2f} s after guard {at(g)}")
        for s in SH:
            d = g['t'] - s['t']
            if 0 < d < rules.shot_before_guard_s: P(f"shot {at(s)} due {d:.2f} s before guard {at(g)}")
            if abs(d) < 0.6 - 1e-6 and abs(s['x']) > rules.wide_floor_x_m and s['y'] == 0:
                P(f"wide floor shooter {at(s)} within 0.6 s of guard {at(g)}")

def _punch_spacing(design, rules, PU, SH, OB, BEAT, P):
    """Port compose.py E12, one-hand rules and punch then dodge."""
    # punches: spacing, shots just before, obstacle after on its half
    for a, b in zip(PU, PU[1:]):
        d = b['t'] - a['t']
        if d < rules.punch_run_gap_s - 1e-6 and not (a['run_tag'] and a['run_tag'] == b['run_tag']):
            P(f"E12 punches {at(a)} and {at(b)} {d:.2f} s apart, not one run")
        if d < rules.punch_min_gap_s: P(f"E12 punches {at(a)} / {at(b)} under half a second")
    for p in PU:
        for s in SH:
            d = p['t'] - s['t']
            if 0 <= d < rules.shot_before_guard_s: P(f"shot {at(s)} due {d:.2f} s before punch {at(p)}")
        if not design.behaviours[p['seq']].get('guard'):
            for o in OB:
                d = o['t'] - p['t']
                sp = {'L': (-0.75, 0.0), 'R': (0.0, 0.75), 'C': (-0.375, 0.375), 'EL': (-1.075, -0.325), \
                    'ER': (0.325, 1.075)}.get(o['where']); on_half = (o['what'] in ('duck', 'bow')) or \
                    (o['what'] == 'gate' and abs(p['x']) > 0.02) or (o['what'] == 'pillar' and sp[0] - \
                    0.3 < p['x'] < sp[1] + 0.3)
                if -0.2 < d < 0.5 and on_half and abs(d) > 1e-6:
                    P(f"E9 obstacle {at(o)} on the half of punch target {at(p)} ({d:+.2f} s)")
                if abs(d) < 1e-6 and on_half: P(f"E9 obstacle on punch target's own half {at(p)}")
    # ---- revision 3: the one-hand rules the outside reviewers asked for
    for i, a in enumerate(SH):
        same = [b for b in SH[i + 1:] if abs(b['t'] - a['t']) < rules.one_instant_s]
        if len(same) >= rules.one_instant_max: P(f"more than two shot targets on one instant at {at(a)}")
        for b in same:
            sep = math.hypot(a['az'] - b['az'], a['el'] - b['el'])
            if sep > rules.one_instant_max_sep_deg: P(f"two on one instant {sep:.0f} deg apart {at(a)} / {at(b)}")
    GAP_SP = []
    for p in PU:
        for s in SH:
            d = abs(p['t'] - s['t'])
            if d < rules.shot_punch_gap_beats * BEAT - 2e-3:
                P(f"shot {at(s)} and punch {at(p)} {d:.2f} s apart (two beats needed)")
        GAP_SP.append(min((abs(p['t'] - s['t']) for s in SH), default=0))
    motif_at = {}
    for m in design.motifs:
        if m['answer'] == 'punch' and m['status'] != 'rejected':
            motif_at.setdefault((m['bar'], m['beat']), set()).add(m['motif'])
    GAP_PP = []
    for a, b in zip(PU, PU[1:]):
        d = b['t'] - a['t']
        if a['bar'] == b['bar'] and bool(motif_at.get((a['bar'], a['beat']), set()) & \
            motif_at.get((b['bar'], b['beat']), set())): continue
        GAP_PP.append((round(d, 2), at(a), at(b)))
        if d < rules.punch_run_gap_s - 1e-6:
            P(f"same-hand punches {at(a)} and {at(b)} {d:.2f} s apart outside a horn triple")
    for p in PU:
        for o in OB:
            d = o['t'] - p['t']
            if 1e-6 < d < rules.punch_then_dodge_beats * BEAT - 2e-3:
                P(f"punch {at(p)} then dodge {at(o)} {d:.2f} s later (dodge first)")
    return GAP_SP, GAP_PP

def _reload(design, rules, ROWS, OFFSET, BEAT, SPEED, sec, plc, P, notes):
    """Port compose.py reload seams and magazine."""
    # Reload at each seam: at least 1.2 seconds without a shot, punch or obstacle.
    EV = sorted([(r['t'], r) for r in ROWS if r['kind'] in ('enemy', 'obstacle')], key=lambda q: q[0])
    SEAMS, mag, worst_mag, since = [], rules.magazine, rules.magazine, None
    prev_t = 0.0
    for tt, r in EV:
        if tt - prev_t >= rules.reload_seam_s - 1e-6:
            SEAMS.append((prev_t, tt)); mag = rules.magazine
        if r['kind'] == 'enemy' and r['role'] == 'shoot':
            mag -= r['tier']
            worst_mag = min(worst_mag, mag)
            if mag <= rules.magazine_note_at: notes.append(f'magazine down to {mag} at {at(r)}')
            if mag < 0:
                last_seam = SEAMS[-1][1] if SEAMS else 0
                P(f"magazine empty at {at(r)} ({-mag} short): no reload seam since {last_seam:.1f} s")
        prev_t = tt
    for a, b in SEAMS:
        bar = int((a - OFFSET) / BEAT // 4) + 1; beat = round(((a - OFFSET) / BEAT) % 4 + 1, 2)
        ROWS.append(dict(kind='reload', bar=max(1, bar), beat=beat, t=round(a, 3), section=sec(max(1, \
            min(design.song.last_bar, bar))), place=plc(max(1, min(design.song.last_bar, bar)))[0], \
            figure='', what='reload seam',
                         note=f'nothing due for {b - a:.2f} s: reload here', world_z=round(a * SPEED, 2), \
                             role='reload'))
    ROWS.sort(key=lambda r: (r['t'], r['kind'] != 'obstacle'))
    return SEAMS, worst_mag

def _heavies(rules, SH, OB, EN, P):
    """Port compose.py E10 and E11."""
    # heavies beside a dodge; brute alone
    for s in SH:
        if s['tier'] >= 2:
            for o in OB:
                if abs(o['t'] - s['t']) < rules.heavy_dodge_window_s - 1e-6:
                    P(f"E10 {s['what']} to be shot {at(s)} within 0.6 s of obstacle {at(o)}")
        if s['tier'] == 4:
            for e in EN:
                if e is not s and abs(e['t'] - s['t']) < rules.brute_alone_s: P(f"E11 brute {at(s)} not alone: {at(e)}")

def _leans(rules, PIL, BEAT, P):
    """Port compose.py opposite leans."""
    # opposite leans
    LEANS = []   # (t, head x the obstacle asks for, row)
    for o in PIL:
        if o['where'] in ('EL', 'ER'): continue
        if o['where'] == 'C':
            mate = next((q for q in PIL if abs(q['t'] - o['t']) < 1e-6 and q['where'] in ('EL', 'ER')), None)
            to_r = (mate['where'] == 'EL') if mate else (o.get('lean_to') == 'R')
            LEANS.append((o['t'], 0.545 if to_r else -0.545, o))
        else:
            LEANS.append((o['t'], 0.17 if o['where'] == 'L' else -0.17, o))
    for (ta, ha, a), (tb, hb, b) in zip(LEANS, LEANS[1:]):
        need = 1.875 * abs(hb - ha) / 1.5        # the body model's own move time for a head move of that size
        if ha * hb < 0 and tb - ta < (2 * BEAT - 2e-3 if abs(hb - ha) < 0.4 else need + 0.33 - 1e-6):
            P(f"opposite leans {at(a)} {at(b)}: {tb - ta:.2f} s for a {abs(hb - ha):.2f} m "
              f"head move (needs {need + 0.33:.2f})")

def _occlusion(rules, PIL, EN, OB, SPEED, P, notes):
    """Port compose.py obstacle occlusion."""
    # occlusion by opaque obstacles (eye at x 0, or leaning 0.45 m away from a pillar within 0.35 s of it)
    def eye_x(t):
        for o in PIL:
            if abs(o['t'] - t) < 0.35:
                if o['where'] == 'C':
                    return 0.6 if (o.get('lean_to') == 'R' or any(abs(q['t'] - o['t']) < 1e-6 and \
                        q['where'] == 'EL' for q in PIL)) else -0.6
                if o['where'] in ('L', 'R'): return 0.45 if o['where'] == 'L' else -0.45
        return 0.0
    for r in EN:
        if r['anchor_kind'].startswith('behind the obstacle'): continue \
            # the figure: he is behind it by design, and never fires early
        hidden = total = 0
        due_hidden = False
        n = rules.occlusion_samples
        for k in range(n + 1):
            t = r['t'] - r['appears_s_before'] * (1 - k / n)
            frac = k / n
            ex = r['start_x'] + (r['x'] - r['start_x']) * frac if r['arrival'] in ('run', 'guard') else r['x']
            ez = (r['t'] * SPEED + r['ahead']) + ((r['start_ahead'] - 1.25 * SPEED - r['ahead']) * (1 - \
                frac) if r['arrival'] in ('run', 'guard') else 0)
            pz, px = t * SPEED, eye_x(t)
            occ = False
            for o in OB:
                if o['see_through'] or not (pz + 0.2 < o['world_z'] < ez - 0.2): continue
                f = (o['world_z'] - pz) / (ez - pz)
                for part_y in (r['y'] + 0.9, r['y'] + 1.6):
                    cx, cy = px + (ex - px) * f, 1.6 + (part_y - 1.6) * f
                    if o['what'] in ('pillar', 'gate'):
                        spans = [{'L': (-0.75, 0.0), 'R': (0.0, 0.75), 'C': (-0.375, 0.375), 'EL':
                            (-1.075, -0.325), 'ER': (0.325, 1.075)}[o['where']]] if o['what'] == \
                            'pillar' else [(-1.075, -0.325), (0.325, 1.075)]
                        if any(lo - 0.12 <= cx <= hi + 0.12 for lo, hi in spans) and cy <= 4.0: occ = True
                    else:
                        under = 1.375 if o['what'] == 'duck' else 1.525
                        if abs(cx) <= 2.0 and under <= cy <= 2.4: occ = True
            total += 1; hidden += occ
            if k == n and occ: due_hidden = True
        r['hidden_share'] = round(hidden / total, 2)
        if due_hidden: P(f"E hidden at its beat behind an obstacle {at(r)} {r['what']}")
        elif hidden / total > rules.hidden_share_max:
            P(f"hidden for {hidden}/{total} of its time in view {at(r)} {r['what']}")
        if r['fires_s_from_due'] is not None and hidden / total > 0.34 and r['role'] == 'punch':
            notes.append(f"punch target {at(r)} partly behind an obstacle while firing ({hidden}/{total})")

def _section_entries(design, EN, SECTIONS, T, BEAT, P):
    """Port compose.py E8."""
    # section entries
    for k, a, b in SECTIONS:
        t0 = T(a, 1)
        seen = [r for r in EN if r['t'] - r['appears_s_before'] <= t0 + 2e-3 <= r['t'] + 4e-3 or -2e-3 <= \
            r['t'] - t0 <= 2 * BEAT + 2e-3]
        if not seen and not next(section.rest for section in design.sections if section.name == k):
            P(f"E8 section {k} ({a}) opens with nobody on screen")


def _statistics(design, rules, EN, OB, SH, PU, T, GAP_SP, GAP_PP, SEAMS, worst_mag):
    """Port compose.py identity statistics."""
    # ---- statistics (the identity numbers of this plan)
    dur = T(design.song.last_bar + 1, 1)
    n = len(EN)
    movers = [r for r in EN if r['arrival'] in ('run', 'guard', 'rider', 'drop')]
    runs = [r for r in EN if r['arrival'] in ('run', 'guard')]
    crossing = [r for r in runs if r['angle'] >= rules.crossing_min_deg]
    hidden_start = [r for r in EN if any(w in r['anchor_kind'] for w in rules.hidden_start_words)]
    near = [r for r in SH if r['dist'] < rules.near_band_m]
    raised = [r for r in EN if r['y'] > 0]
    from collections import Counter, defaultdict
    bybeat = Counter(r['t'] for r in EN)
    grouped = [r for r in EN if bybeat[r['t']] > 1]
    stats = {
        'enemies': n, 'per_minute': round(n / dur * 60, 1), 'obstacles': len(OB), 'obstacles_per_minute':
            round(len(OB) / dur * 60, 1),
        'in_reach_pct': round(100 * len(PU) / (n or 1), 1), 'guards': len([r for r in EN if \
            design.behaviours[r['seq']].get('guard')]), 'punch_runners': len([r for r in PU if not \
            design.behaviours[r['seq']].get('guard')]),
        'movers_pct': round(100 * len(movers) / (n or 1), 1), 'crossing_pct_of_runs': round(100 * \
            len(crossing) / (len(runs) or 1), 1),
        'hidden_or_door_pct': round(100 * len(hidden_start) / (n or 1), 1), 'near_band_pct_of_shot':
            round(100 * len(near) / (len(SH) or 1), 1),
        'raised_pct': round(100 * len(raised) / (n or 1), 1), 'grouped_pct': round(100 * len(grouped) / (n or 1), 1),
        'tiers_pct_1_2_4': [round(100 * len([r for r in EN if r['tier'] == k]) / (len([r for r in EN if \
            r['tier']]) or 1), 1) for k in (1, 2, 4)],
        'punches_per_minute': round(len(PU) / dur * 60, 1), 'smallest_shot_to_punch_s': round(min(GAP_SP, \
            default=0), 2), 'smallest_punch_gap_outside_triples': list(min(GAP_PP, default=())),
        'reload_seams': len(SEAMS), 'fewest_rounds_left_before_a_seam': worst_mag, 'trigger_pulls':
            sum(r['tier'] for r in SH), 'body_moves_per_minute': round((len(PU) + len(OB)) / dur * 60, 1),
    }
    # air: gaps over 2 s with no enemy in view
    iv = sorted((r['t'] - r['appears_s_before'], r['t']) for r in EN)
    air, cur, gaps4 = 0.0, 0.0, 0
    for s, e in iv:
        if s - cur > rules.air_gap_s:
            air += s - cur; gaps4 += (s - cur) > rules.long_gap_s
        cur = max(cur, e)
    stats['air_s_per_minute'] = round(air / dur * 60, 1); stats['gaps_over_4s'] = gaps4


    return stats

def _per_section(EN, OB, SECTIONS, BEAT, LOUD):
    """Port compose.py per-section statistics."""
    persec = {}
    for k, a, b in SECTIONS:
        es = [r for r in EN if a <= r['bar'] <= b]; os_ = [r for r in OB if a <= r['bar'] <= b]
        secs = (b - a + 1) * 4 * BEAT
        persec[k] = dict(bars=f'{a}-{b}', enemies=len(es), per_minute=round(len(es) / secs * 60), \
            punches=len([r for r in es if r['role'] == 'punch']),
                         obstacles=len(os_), loud=Counter(LOUD[x] for x in range(a, b + 1)).most_common(1)[0][0])
    return persec

def _bounded(design, EN, SH, stats, probs, notes, SPEED):
    """Port compose.py bounded gates."""
    def pct(count, total): return round(100 * count / total, 1) if total else 0.0
    moving = [r for r in EN if r['arrival'] in ('run', 'guard', 'rider')]
    def fire(r): return r['fires_s_from_due']
    def fire_distance(r, stand=False):
        f = fire(r)
        frac = max(0.0, min(1.0, 1 + f / r['appears_s_before'])) if r['appears_s_before'] else 1.0
        if stand or r['arrival'] not in ('run', 'guard', 'rider'):
            x, z = r['x'], r['t'] * SPEED + r['ahead']
        else:
            x = r['start_x'] + (r['x'] - r['start_x']) * frac
            z = r['t'] * SPEED + r['ahead'] + (r['start_ahead'] - 1.25 * SPEED - r['ahead']) * (1 - frac)
        return math.hypot(x, z - SPEED * (r['t'] + f))
    excluded = sum(fire(r) is not None and fire(r) < 0 and 2.5 <= fire_distance(r) < 5
                   and r['role'] == 'punch' for r in moving)
    if excluded:
        notes.append(f"P9f': {excluded} punch targets fire on the run from 2.5-5 m "
                     "(allowed: a close runner you punch may fire on the run)")
    values = {
        'P3a': stats['crossing_pct_of_runs'], 'P5': pct(sum(abs(r['x']) >= 7.5 for r in EN), len(EN)),
        'P6a': stats['near_band_pct_of_shot'], 'P6c': stats['in_reach_pct'],
        'P7a': pct(sum(abs(r['az_appear']) > 45 for r in SH), len(SH)),
        'P7b': pct(sum(abs(r['az']) > 45 for r in SH), len(SH)),
        'P7c': pct(sum(abs(r['az']) > 60 for r in SH), len(SH)),
        'P8a': stats['air_s_per_minute'], 'P8b': stats['gaps_over_4s'],
        'P9e': sum(r['arrival'] in ('pop', 'drop') and fire(r) is not None and fire(r) <= 0 and \
            fire_distance(r) < 2.5 for r in EN),
        'P9f': sum(fire(r) is not None and fire(r) < 0 and fire_distance(r) < 2.5 for r in moving),
        "P9f'": sum(fire(r) is not None and fire(r) < 0 and 2.5 <= fire_distance(r) < 5 and r['role'] != \
            'punch' for r in moving),
        'P9j': sum(fire(r) is not None and fire(r) >= 0 and 1.2 <= fire_distance(r, stand=True) < 4 and \
            abs(r['x']) > 0.5 and r['role'] != 'punch' for r in moving),
    }
    bounded = []
    gates = reference.load('gates')['gates']
    for gate, value in values.items():
        info = gates[gate]
        lo, hi = reference.bounds(gate, design.level_kind)
        ok = (lo is None or value >= lo) and (hi is None or value <= hi)
        bounded.append(dict(gate=gate, measure=info['measure'], value=value, lo=lo, hi=hi,
                            all=info['all'], reference_levels=info['reference_levels'], ok=ok, type=info['type']))
        if not ok:
            message = f"{gate} outside bounds: {value} (bounds {lo} to {hi})"
            (probs if info['type'] == 'hard' else notes).append(message)
    return bounded

def check(design, rules=None):
    """Run paper checks and compare the measures to pooled bounds."""
    rules = rules or Rules(**design.rules)
    ROWS = [dict(r) for r in design.rows]
    EN = [r for r in ROWS if r['kind'] == 'enemy']
    OB = [r for r in ROWS if r['kind'] == 'obstacle']
    SH = [r for r in EN if r['role'] == 'shoot']
    PU = [r for r in EN if r['role'] == 'punch']
    PIL = [r for r in OB if r['what'] == 'pillar']
    probs, notes = [], list(design.notes)
    def P(msg): probs.append(msg)
    T, BEAT, OFFSET, SPEED = design.song.t, design.song.beat_s, design.song.offset, design.song.speed
    SECTIONS = [(s.name, s.first, s.last) for s in design.sections]
    LOUD = design.loudness
    def sec(bar): return next((s.name for s in design.sections if s.first <= bar <= s.last), '')
    def plc(bar): return (next((p.key for p in design.places if p.first_bar <= bar <= p.last_bar), ''),)
    _enemy_checks(design, rules, EN, P)
    _separable(rules, SH, P)
    _motif_answers(design, rules, ROWS, T, P)
    _guards(design, rules, EN, OB, SH, P)
    GAP_SP, GAP_PP = _punch_spacing(design, rules, PU, SH, OB, BEAT, P)
    SEAMS, worst_mag = _reload(design, rules, ROWS, OFFSET, BEAT, SPEED, sec, plc, P, notes)
    _heavies(rules, SH, OB, EN, P)
    _leans(rules, PIL, BEAT, P)
    _occlusion(rules, PIL, EN, OB, SPEED, P, notes)
    _section_entries(design, EN, SECTIONS, T, BEAT, P)
    stats = _statistics(design, rules, EN, OB, SH, PU, T, GAP_SP, GAP_PP, SEAMS, worst_mag)
    persec = _per_section(EN, OB, SECTIONS, BEAT, LOUD)
    bounded = _bounded(design, EN, SH, stats, probs, notes, SPEED)
    used = {r.get('figure') for r in design.rows if r.get('figure')}
    def matches(name, figure):
        return any(name.casefold().startswith(prefix.casefold()) for prefix in [figure.name, *figure.aliases])
    unknown = sorted(name for name in used if not any(matches(name, f) for f in design.palette))
    unused = sorted(f.name for f in design.palette if not any(matches(name, f) for name in used))
    if unknown: notes.append(f"{len(unknown)} figures in bars.csv are not in the palette: {'; '.join(unknown)}")
    if unused: notes.append(f"{len(unused)} palette figures are never used: {'; '.join(unused)}")
    from .form import compare
    report = Report(probs, notes, stats, persec, SEAMS, bounded, [], [r for r in ROWS if r['kind'] == 'reload'])
    report.descriptive = compare(design, report)
    return report

def checks_md(design, report):
    lines = ['# Checks on the plan (paper checks: nothing was built)', '',
             f'## Problems ({len(report.problems)})', '',
             *(('- ' + p for p in report.problems) if report.problems else ['none']), '',
             f'## Notes ({len(report.notes)})', '',
             *(('- ' + p for p in report.notes) if report.notes else ['none']), '',
             '## Identity numbers of the plan', '', '```', json.dumps(report.stats, indent=1), '```', '',
             '## Per section', '', '| section | bars | loudness | enemies | a minute | punches | obstacles |',
             '|---|---|---|---|---|---|---|']
    for name, s in report.per_section.items():
        lines.append(f"| {name} | {s['bars']} | {s['loud']} | {s['enemies']} | "
                     f"{s['per_minute']} | {s['punches']} | {s['obstacles']} |")
    lines += ['', '## Bounded', '', 'bounds: ' + reference.source('gates'), '',
              f'| gate | measure | this design | bounds for {design.level_kind} | built-in p10 / median / p90 | '
              'reference levels p10 / median / p90 | |',
              '|---|---|---|---|---|---|---|']
    for b in report.bounded:
        def spread(x): return ' / '.join(str(x[k]) for k in ('p10', 'median', 'p90'))
        status = 'ok' if b['ok'] else ('PROBLEM' if b['type'] == 'hard' else 'outside')
        lines.append(f"| {b['gate']} | {b['measure']} | {b['value']} | {b['lo']}–{b['hi']} | "
                     f"{spread(b['all'])} | {spread(b['reference_levels'])} | {status} |")
    return '\n'.join(lines) + '\n'

def write_checks_md(design, report, path):
    from pathlib import Path
    Path(path).write_text(checks_md(design, report), encoding='utf-8')
