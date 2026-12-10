"""A kinematic skeleton that plays a Pistol Whip pack chart and DESCRIBES what it makes a body do.

    python3 -m gunkata.body.skeleton CHART [--json OUT] [--strip OUT]

CHART is a pack JSON, design folder, or built ZIP.

It is not physics and it does not grade. One torso (head lateral lean h and vertical drop v, which share one budget),
two arms with guns, a policy that picks one plausible way to play, and for every target the windows in which it could
be taken another way. Every constant is in CONST with where it came from (repo = repository docs, data = measured in
the pack, judge = the owner's two reach facts, assumed = a guess a headset recording should replace).

Outputs (analyse(chart) -> dict):
  targets   per enemy: windows (visible, shootable, punchable), fire and bullet times, the policy's choice, the
            alternatives, reach margin, approach (diagonal / straight / sideways / pop / drop), slack
  score     the movement score: time-ordered body events in plain tokens, aligned to bar:beat
  bars      per-bar load: slack, simultaneous demands, bullets in the air, idle tolerance, head and aim travel
  flags     named pathologies with times (plain words)
  uncertain where the policy's choice is least certain
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

from gunkata import reference
from . import pack

# ------------------------------------------------------------------------------------------------------------------
# Constants. (source) in the comment. Changing one changes descriptions, never a score: there is no score.
# ------------------------------------------------------------------------------------------------------------------
CONST = {
    # the ride
    'SPEED': 3.0,            # m/s rail speed (repo, charting.md)
    'EYE': 1.6,              # standing eye height (assumed; one body for everyone)
    # obstacles
    'PILLAR_HALF': 0.375,    # pillars 0.75 m wide (repo, format.md)
    'HEAD_CLEAR': 0.17,      # head radius 0.12 + 0.05 margin from a pillar edge (assumed)
    'DUCK_MARGIN': 0.20,     # eye this far under a bar's underside (assumed, as sim v1)
    'HOLD_BEFORE': 0.165, 'HOLD_AFTER': 0.165,  # clear while the 0.75 m deep pillar/beam passes a 0.24 m head at 3 m/s
                             # = 0.33 s, centred on contact (repo: worlds.md collider 0.75 x 0.75)
    'LEAN_MAX': 0.75,
    # head sideways with a step, the most any obstacle asks (assumed; centre pillar needs 0.645)
    'LEAN_EASY': 0.38,
    # head sideways a player gives voluntarily to reach a whip (judge-calibrated: a built-in level's left
                             # slalom strikes need 0.37 and he makes them; F's right-side targets needed 0.42 and he
                             # could not; the boundary is pinned to within 5 cm, given the other reach constants)
    'SQUAT_DEEP': 0.43,      # eye drop for a deep bar (1.375 underside) (repo underside + assumed margin)
    'BUDGET': 1.15,
    # |h|/LEAN_MAX + |v|/SQUAT_DEEP above this = a lean and a squat fighting for one torso (assumed)
    # moving the head
    'V_HEAD': 1.5,
    # m/s peak head speed of a comfortable dodge; a min-jerk move of d m takes 1.875 d / V (assumed)
    'MOVE_MIN': 0.15,        # s, the shortest deliberate head move (assumed)
    'RELAX_GAP': 1.0,        # more free time than this and the body returns to neutral (assumed)
    'REVERSAL_GAP': 0.9,     # a side change of the head within this many s of the last hold = a reversal (assumed)
    'LONG_HOLD': 2.5,
    # s on one side (head beyond 0.2 m) counts as a held lean (assumed; judge: "long one-side holds")
    # reach (REACH): calibrated on two judge facts and the first-party distribution, see REPORT.md
    'SHOULDER': 0.18,        # half shoulder width from the head line (assumed, anthropometric ~0.18-0.20)
    'ARM_LAT': 0.40,
    # sideways reach of a whip from the shoulder to the enemy's centre line at speed (judge-calibrated)
    'PUNCH_NEAR': 0.3, 'PUNCH_FAR': 1.5,       # m ahead in which a whip can land (assumed; enemies pass at 3 m/s)
    # seeing, aiming, shooting
    'SEE': 0.25,             # s from first visible to first useful action (assumed reaction)
    # Aim and pull timing: MEASURED from three headset recordings of one player with a single pistol (2026-12-07).
    # He aims by turning his torso (the view turns 85-100 % of the angle); a switch between targets takes
    # max(AIM_MIN, AIM_SETTLE + angle / AIM_SPEED), at most AIM_CAP (wide switches of 33-115 degrees cost a flat
    # 0.40-0.50 s when rushing). Medium confidence. set_profile('legacy') restores the earlier assumed values.
    'AIM_SPEED': 250.0,      # deg/s (measured; legacy 300, assumed)
    'AIM_SETTLE': 0.15,      # s (measured; legacy 0.10, assumed)
    'AIM_MIN': 0.18,         # s, the shortest switch between targets (measured; legacy none)
    'AIM_CAP': 0.55,         # s, the longest a rushed switch takes, however wide (measured; legacy none)
    'PULL_GAP': 0.18,        # s between pulls on a multi-hit: a burst, first pull on the beat (measured: 36 gaps on
                             # 2- and 4-hit enemies, median 0.167, IQR 0.167-0.20; a 4-hit takes about 0.53 s at any
                             # tempo; not one pull per beat or half-beat). Legacy 0.12 (assumed)
    'PULL_BURST': True,      # the pulls of a multi-hit are one burst PULL_GAP apart (measured); legacy: on the beat grid
    'AIM_TORSO_FROM': 15.0,  # deg: aim travel beyond this per switch is turned with the torso (measured)
    'AIM_TORSO_SHARE': 0.9,  # share of that travel counted as torso exertion (measured, about 90 %); legacy 0
    'HAND_DEAD': 6.0,        # deg either side of straight ahead where either hand is natural (assumed)
    'CROSS_DEG': 12.0,       # a hand aiming more than this across the midline is cross-body (assumed)
    'PINGPONG_DEG': 40.0,
    # consecutive aim jumps this big, alternating sign, within PINGPONG_GAP s = ping-pong (assumed)
    'PINGPONG_GAP': 0.75,
    # threats
    'BULLET_CLOSE': 6.0,
    # m/s closing speed of an enemy bullet (assumed: bullets are slow and dodgeable; unmeasured)
    'REFIRE': 1.5,           # s between shots of an enemy left alive (repo)
    'SLIP': 0.25,            # m the head must be off a bullet's aim point when it arrives (assumed)
    'FOG': 17.0,             # m: nothing further is seen (repo); the pack's t_visible already applies it
    # weapons, ammo and reload (Cloudhead, "Two Years of Pistol Whip": pistol 15, revolver 6, boomstick 2; reload
    # needs a beat). WEAPON picks the variant; the gesture time is assumed.
    'WEAPON': 'single_pistol',  # the judge's setup (confirmed 2026-12-05): ONE semi-auto pistol, 15 rounds, right hand,
                             # other hand empty. Variants for comparison only: dual_pistol | dual_revolver
    'GUN_HAND': 'R',         # judge, confirmed 2026-12-05: single pistol in his RIGHT hand
    'OFFHAND_STRIKES': False,  # judge, confirmed: "empty hand can't do anything": every shot and whip is the right arm
    'REACH_CROSS': 0.45,
    # m: the gun hand reaching across to the other side of the head line, to the enemy's centre (assumed)
    'MAG': {'dual_pistol': 15, 'single_pistol': 15, 'dual_revolver': 6},
    'RELOAD_TIME': 0.40,
    # s for the reload gesture (assumed: point the gun down and back); needs this free AND one beat
    'RELOAD_BELOW': 1 / 3,
    # a hand idle for a beat reloads when at most this share of its magazine is left (assumed habit)
    'ONBEAT_TOL': 0.06,      # s: a moment this close to a beat (or eighth) is "on the beat" (assumed)
    # phrases
    'PHRASE_GAP': 2.0,       # s with no action splits a phrase (assumed)
    # a ROW of shield men side by side is one sweep of the arm (judge, 2026-12-05: "three shield men side by side ...
    # one big sweep of the arm"; alternating ones are "a one-arm punch each way", i.e. separate strikes as before).
    'SWEEP_DT': 0.10,        # s: shield men whose strike moments are this close are a row. In the 43 the gaps between
                             # successive shield men are either <= 0.04 s (side by side) or >= 0.21 s (a sixteenth or
                             # more apart: alternating runs); 0.10 sits in the empty band (data)
    'SWEEP_MIN_SPREAD': 0.30,
    # m: members must stand at least this far apart sideways (else one stacked target) (assumed)
    'SWEEP_EXTRA': 0.20,     # m: a sweep carries the hand this much further each way than one whip (shoulder turn,
                             # arm swung straight). Judge-calibrated LOWER bound: the least that makes a built-in
                             # level's row at
                             # 66:2 (x = -0.65, 0, +0.77, span 1.42 m) reachable from one head position, which he makes.
                             # A row is reachable when its span <= 1.03 + 2 x 0.20 = 1.43 m.
}
C = CONST

# The values that reproduce the model's outputs before the 2026-12-07 measurements exactly (`--legacy`).
LEGACY = {'AIM_SPEED': 300.0, 'AIM_SETTLE': 0.10, 'AIM_MIN': 0.0, 'AIM_CAP': 9.0, 'PULL_GAP': 0.12,
          'PULL_BURST': False, 'AIM_TORSO_FROM': 15.0, 'AIM_TORSO_SHARE': 0.0}
MEASURED = {key: CONST[key] for key in LEGACY}


def set_profile(name):
    """Switch the timing constants: 'measured' (the default) or 'legacy' (the earlier assumed values)."""
    if name not in ('measured', 'legacy'):
        raise ValueError('profile must be measured or legacy')
    CONST.update(LEGACY if name == 'legacy' else MEASURED)
    return name


def profile():
    """The timing profile in force."""
    return 'legacy' if all(CONST[key] == value for key, value in LEGACY.items()) else 'measured'
REACH_EASY = C['SHOULDER'] + C['ARM_LAT']            # 0.58 m: from a centred head, no lean
REACH_MAX = C['LEAN_EASY'] + REACH_EASY              # 0.93 m: with the voluntary lean


def strike_hands():
    if C['WEAPON'] == 'single_pistol' and not C['OFFHAND_STRIKES']:
        return (C['GUN_HAND'],)
    return ('L', 'R')


def reach_interval(x):
    """Head positions h from which an enemy passing at lateral x can be struck by some striking hand."""
    out = []
    for k in strike_hands():
        if k == 'R':
            out.append((x - REACH_EASY, x + C['REACH_CROSS']))     # x - h in [-cross, easy]
        else:
            out.append((x - C['REACH_CROSS'], x + REACH_EASY))
    lo, hi = min(a for a, b in out), max(b for a, b in out)
    return (lo, hi)


def reach_interval_sweep(xs):
    """Head positions from which one sweep of a striking hand reaches every x in xs (a row side by side)."""
    lo = max(reach_interval(x)[0] for x in xs) - C['SWEEP_EXTRA']
    hi = min(reach_interval(x)[1] for x in xs) + C['SWEEP_EXTRA']
    return (lo, hi)


def find_rows(targets):
    """Mark shield men side by side: strike moments within SWEEP_DT, sideways spread >= SWEEP_MIN_SPREAD. Each member
    gets t['row'] = {'id', 'n', 'xs', 'span', 'lead'}; the row is struck at its members' mean time by one sweep."""
    g = sorted([t for t in targets if t['how'] == 'strike' and 'punch_lat' in t['w']], key=lambda t: t['t_act'])
    rows, cur = [], []
    for t in g:
        if cur and t['t_act'] - cur[0]['t_act'] > C['SWEEP_DT']:
            rows.append(cur)
            cur = []
        cur.append(t)
    if cur:
        rows.append(cur)
    k = 0
    for r in rows:
        xs = [t['w']['punch_lat'] for t in r]
        if len(r) < 2 or max(xs) - min(xs) < C['SWEEP_MIN_SPREAD']:
            continue
        tm = float(np.mean([t['t_act'] for t in r]))
        for i, t in enumerate(r):
            t['t_act'] = tm
            t['row'] = {'id': k, 'n': len(r), 'xs': sorted(round(x, 2) for x in xs), 'span': round(max(xs) - \
                min(xs), 2),
                        'lead': i == 0}
        k += 1
    return targets


def reach_need(x):
    """Lean the head needs from the centre to strike x (0 if none)."""
    lo, hi = reach_interval(x)
    if lo <= 0 <= hi:
        return 0.0
    return min(abs(lo), abs(hi))


def move_time(d):
    return max(C['MOVE_MIN'], 1.875 * abs(d) / C['V_HEAD'])


# Thresholds for 'rushed' and 'overload' are read from calib.json, written by calibrate.py from the 43 first-party
# charts: an action is RUSHED when its slack is below the first-party 2nd percentile for its kind, a bar is OVERLOADED
# when its load is above the first-party 99th percentile. By construction about 2% of first-party actions are rushed.
CALIB = {'lean': -9, 'squat': -9, 'aim': -9, 'simul': 99, 'alive': 99, 'bullets': 99,
         'lean_tight': -9, 'squat_tight': -9, 'aim_tight': -9}
CALIB.update(reference.load('body'))


# ------------------------------------------------------------------------------------------------------------------
# loading and the grid
# ------------------------------------------------------------------------------------------------------------------

def load(name, music=None):
    """Load a chart from a pack, design folder, or ZIP."""
    p = Path(name)
    if p.is_dir():
        return pack.from_design(p, music=music)
    if p.suffix.lower() == '.zip':
        return pack.from_zip(p, music=music)
    return pack.load(p)


class Grid:
    def __init__(self, chart):
        g = chart['grid']
        self.bt = np.array(g['beat_times'], float)
        self.bpb = g.get('beats_per_bar', 4) or 4
        self.bpm = g.get('bpm') or 120
        bars = g.get('bars') or []
        self.bar_beat = {b['bar']: b['beat'] for b in bars}
        # bar number = (beat - offset) / bpb, offset from the first listed bar
        if bars:
            self.off = bars[0]['beat'] - bars[0]['bar'] * self.bpb
        else:
            self.off = 0
        m = chart.get('music', {})
        self.segments = m.get('segments', [])
        self.bar_db = m.get('bar_db', [])

    def beat(self, t):
        bt = self.bt
        if len(bt) < 2:
            return t / 0.5
        if t <= bt[0]:
            return (t - bt[0]) / (bt[1] - bt[0])
        if t >= bt[-1]:
            return len(bt) - 1 + (t - bt[-1]) / (bt[-1] - bt[-2])
        i = int(np.searchsorted(bt, t)) - 1
        return i + (t - bt[i]) / (bt[i + 1] - bt[i])

    def beat_len(self, t):
        b = int(max(0, min(len(self.bt) - 2, self.beat(t))))
        d = float(self.bt[b + 1] - self.bt[b])
        if d <= 0.1:
            d = 60.0 / (self.bpm or 120)
        return d

    def pos(self, t):
        """(bar, beat-in-bar 0-based) of time t."""
        b = self.beat(t) - self.off
        bar = int(math.floor(b / self.bpb + 1e-6))
        return bar, b - bar * self.bpb

    def label(self, t):
        bar, beat = self.pos(t)
        return '%d:%s' % (bar, ('%.2f' % beat).rstrip('0').rstrip('.'))

    def bar_t(self, bar):
        b = bar * self.bpb + self.off
        if 0 <= b < len(self.bt):
            return float(self.bt[b])
        return None

    def section(self, bar):
        for s in self.segments:
            if s['startBar'] <= bar < s['endBar']:
                return s['label']
        return '?'

    def db(self, bar):
        if 0 <= bar < len(self.bar_db):
            return self.bar_db[bar]
        return None


def mmss(t):
    return '%d:%04.1f' % (int(t // 60), t % 60)


# ------------------------------------------------------------------------------------------------------------------
# enemy motion in the player's frame
# ------------------------------------------------------------------------------------------------------------------

class Path3:
    def __init__(self, path):
        a = np.array(path, float)
        if a.ndim != 2 or len(a) == 0:
            a = np.zeros((1, 4))
        self.t, self.x, self.y, self.z = a[:, 0], a[:, 1], a[:, 2], a[:, 3]

    def at(self, t):
        t = np.asarray(t, float)
        if len(self.t) == 1:
            return (np.full_like(t, self.x[0]), np.full_like(t, self.y[0]), np.full_like(t, self.z[0]))
        return (np.interp(t, self.t, self.x), np.interp(t, self.t, self.y), np.interp(t, self.t, self.z))

    def rel(self, t):
        x, y, z = self.at(t)
        return x, y, z - C['SPEED'] * np.asarray(t, float)


def approach(e, p):
    """How the enemy comes: the world-frame direction of its last run (0 deg = straight down the lane at the player,
    90 = sideways across it), and a word."""
    arr = e.get('arrival')
    if arr in ('pops_in', 'stands'):
        return None, 'pops' if arr == 'pops_in' else 'stands'
    if arr in ('drops', 'rises', 'flies', 'rides'):
        return None, {'drops': 'drops', 'rises': 'rises', 'flies': 'flies', 'rides': 'rides'}[arr]
    if len(p.t) < 2:
        return None, 'stands'
    dx = p.x[-1] - p.x[0]
    dz = p.z[-1] - p.z[0]
    if abs(dx) < 0.3 and abs(dz) < 0.3:
        return None, 'stands'
    ang = math.degrees(math.atan2(abs(dx), max(-dz, 0.0) + 1e-9)) if dz < 0.3 else 90.0 + \
        math.degrees(math.atan2(dz, abs(dx) + 1e-9))
    # inward? (towards the lane centre)
    inward = abs(p.x[-1]) < abs(p.x[0]) - 0.3
    if ang < 20:
        w = 'straight'
    elif ang <= 62:
        w = 'diagonal'
    else:
        w = 'sideways'
    if w != 'straight' and not inward:
        w += '-outward'
    return round(ang, 1), w


# ------------------------------------------------------------------------------------------------------------------
# targets: windows and the policy's choice
# ------------------------------------------------------------------------------------------------------------------

def target_windows(e, grid):
    p = Path3(e.get('path') or [[e.get('t_due') or 0, e.get('x_due') or 0, e.get('y_due') or 0, 0]])
    t_vis = e.get('t_visible')
    if t_vis is None:
        t_vis = e.get('t_appear') or e.get('t_cue') or 0
    t0 = max(t_vis, e.get('t_appear') or t_vis)
    # sample from appearance for up to 40 s (turrets are reached slowly)
    ts = np.arange(t0, t0 + 40.0, 0.02)
    x, y, a = p.rel(ts)
    gone_i = np.nonzero(a < C['PUNCH_NEAR'] - 0.1)[0]
    t_gone = float(ts[gone_i[0]]) if len(gone_i) else float(ts[-1])
    keep = ts <= t_gone
    ts, x, y, a = ts[keep], x[keep], y[keep], a[keep]
    w = {'t_visible': round(t_vis, 3), 't_gone': round(t_gone, 3)}
    # punch window: ahead within [NEAR, FAR], feet low
    pm = (a >= C['PUNCH_NEAR']) & (a <= C['PUNCH_FAR']) & (y < 1.0) & (ts >= t_vis + C['SEE'])
    if pm.any():
        idx = np.nonzero(pm)[0]
        lat = np.abs(x[idx])
        j = idx[int(np.argmin(lat))]
        w['punch_open'] = round(float(ts[idx[0]]), 3)
        w['punch_close'] = round(float(ts[idx[-1]]), 3)
        w['punch_best_t'] = round(float(ts[j]), 3)
        w['punch_lat'] = round(float(x[j]), 3)
    # shoot window: visible + see, before it passes
    w['shoot_open'] = round(min(t_vis + C['SEE'], t_gone), 3)
    w['shoot_close'] = round(t_gone, 3)
    return p, w


def analyse_targets(chart, grid):
    out = []
    for e in chart['events']:
        if e['kind'] == 'obstacle':
            continue
        p, w = target_windows(e, grid)
        ang, appr = approach(e, p)
        hits = e.get('hits') or 1
        fire = e.get('t_first_fire')
        tgt = {'id': e['id'], 'kind': e['kind'], 'etype': e.get('etype'), 'hits': hits, 'seq': e.get('seq'),
               'arrival': e.get('arrival'), 'approach': appr, 'approach_deg': ang,
               't_due': e.get('t_due'), 'fire': fire, 'x_end': round(float(p.x[-1]), 2),
               'ahead_due': e.get('ahead_due'), 'y_due': e.get('y_due'), 'x_due': e.get('x_due'),
               'out_of_nothing': (e.get('staging') or {}).get('out_of_nothing'), 'w': w, '_p': p, '_e': e}
        # Can it be punched at all (ignoring posture)? need lean = |lat| - REACH_EASY
        if 'punch_lat' in w and e['kind'] in ('enemy', 'guard') and (e.get('y_due') or 0) < 1.0 \
                and e.get('arrival') != 'flies':
            need = reach_need(w['punch_lat'])
            tgt['punch_need_lean'] = round(need, 3)
            tgt['close'] = abs(w['punch_lat']) <= 1.6     # comes within what looks like arm's length
        else:
            tgt['close'] = False
        out.append(tgt)
    return out


def decide(targets, pull_gap=None):
    """The policy (stated in REPORT.md):
    - a shield guard is struck (it must be);
    - a low enemy that comes within PUNCH_FAR ahead and within REACH_MAX sideways is whipped (the judge punches when
      he can), at the moment its sideways distance is least (its 'best' moment), not before its due beat if it is
      already there;
    - everything else is shot on its due beat, or earlier if it would otherwise fire first and an earlier shot fits
      (the judge kills shooters before they fire when he can), never before it is visible + SEE;
    - a close enemy that is out of reach is shot and flagged.
    Alternatives are recorded on each target."""
    for t in targets:
        w = t['w']
        alts = []
        due = t['t_due'] if t['t_due'] is not None else w['shoot_open']
        if t['kind'] == 'guard':
            t['how'] = 'strike'
            tt = w.get('punch_best_t', due)
            if 'punch_open' in w:
                tt = min(max(due, w['punch_open']), w['punch_close'])
            t['t_act'] = tt
            if t.get('punch_need_lean', 0) > C['LEAN_EASY']:
                t['reach'] = 'out'
            elif t.get('punch_need_lean', 0) > 0:
                t['reach'] = 'lean'
            else:
                t['reach'] = 'easy'
            alts.append('must be struck (shield)')
        elif t.get('close') and t.get('punch_need_lean') is not None and t['punch_need_lean'] <= C['LEAN_EASY'] + 1e-6:
            t['how'] = 'punch'
            tt = min(max(due, w['punch_open']), w['punch_close'])
            t['t_act'] = tt
            t['reach'] = 'easy' if t['punch_need_lean'] == 0 else 'lean'
            # could it be shot instead, before it fires?
            if t['fire'] is not None and t['fire'] - w['shoot_open'] > (t['hits'] - 1) * (C['PULL_GAP'] if \
                pull_gap is None else pull_gap) + 0.15:
                alts.append('can be shot before it fires (%.2f s window)' % (t['fire'] - w['shoot_open']))
            else:
                alts.append('can be shot while it comes in')
        else:
            t['how'] = 'shoot'
            if t.get('close') and t.get('punch_need_lean') is not None:
                t['reach'] = 'out'
                alts.append('ends %.2f m to the side: looks like a punch target, needs a %.2f m lean (easy lean %.2f)'
                            % (abs(t['w']['punch_lat']), t['punch_need_lean'], C['LEAN_EASY']))
            need = (t['hits'] - 1) * (C['PULL_GAP'] if pull_gap is None else pull_gap)
            tt = min(max(due, w['shoot_open']), max(w['shoot_close'] - need, w['shoot_open']))
            if t['fire'] is not None and tt + need > t['fire'] and t['fire'] - need - 0.05 >= w['shoot_open']:
                tt = t['fire'] - need - 0.05
                alts.append('shot early to beat its fire')
            t['t_act'] = tt
        t['alts'] = alts
    return targets


# ------------------------------------------------------------------------------------------------------------------
# posture: lateral and vertical holds
# ------------------------------------------------------------------------------------------------------------------

def intersect(A, B):
    out = []
    for a, b in A:
        for c, d in B:
            lo, hi = max(a, c), min(b, d)
            if lo <= hi:
                out.append((lo, hi))
    return out


def obstacle_demands(chart):
    """Pillar groups -> lateral allowed sets; ducks -> vertical; walls/tunnels -> recorded, no demand."""
    lat, vert, other = [], [], []
    groups = {}
    for e in chart['events']:
        if e['kind'] != 'obstacle':
            continue
        if e['otype'] == 'pillar':
            groups.setdefault(round(e['t_contact'], 3), []).append(e)
        elif e['otype'].startswith('duck'):
            v = min(0.0, (e.get('underside_m') or 1.375) - C['DUCK_MARGIN'] - C['EYE'])
            vert.append({'t': e['t_contact'], 'v': v, 'deep': e['otype'] == 'duck_deep', 'ids': [e['id']]})
        else:
            other.append({'t': e['t_contact'], 'otype': e['otype'], 'ids': [e['id']]})
    for tc, ps in sorted(groups.items()):
        allowed = [(-C['LEAN_MAX'], C['LEAN_MAX'])]
        for p in ps:
            lo = p['x_center'] - C['PILLAR_HALF'] - C['HEAD_CLEAR']
            hi = p['x_center'] + C['PILLAR_HALF'] + C['HEAD_CLEAR']
            nxt = []
            for a, b in allowed:
                if b <= lo or a >= hi:
                    nxt.append((a, b))
                    continue
                if a < lo:
                    nxt.append((a, lo))
                if b > hi:
                    nxt.append((hi, b))
            allowed = nxt
        kind = 'gate' if any(p.get('gate') for p in ps) else 'pillar'
        impossible = not allowed
        if impossible:
            allowed = [(0.0, 0.0)]
        lat.append({'t': tc, 't0': tc - C['HOLD_BEFORE'], 't1': tc + C['HOLD_AFTER'], 'allowed': allowed,
                    'src': kind, 'ids': [p['id'] for p in ps], 'impossible': impossible,
                    'placements': [p.get('placement') for p in ps]})
    vert.sort(key=lambda d: d['t'])
    return lat, vert, other


def plan_lateral(lat_obs, targets, t_end):
    """Choose a head position for every lateral demand (pillars, gates, and the lean a punch needs), sided by what comes
    next. Returns knots [(t0, t1, value, demand)] and the demand records."""
    dem = [dict(d) for d in lat_obs]
    rows = {}
    for t in targets:
        if t.get('row'):
            rows.setdefault(t['row']['id'], []).append(t)
    for rid, r in rows.items():
        lo, hi = reach_interval_sweep([t['w']['punch_lat'] for t in r])
        if lo > hi:            # too wide for one sweep: the head goes to the middle of the row's needs
            lo = hi = 0.5 * (lo + hi)
        lo, hi = max(lo, -C['LEAN_MAX']), min(hi, C['LEAN_MAX'])
        if lo > hi:
            lo = hi = max(-C['LEAN_MAX'], min(C['LEAN_MAX'], lo))
        dem.append({'t': r[0]['t_act'], 't0': r[0]['t_act'] - 0.08, 't1': r[0]['t_act'] + 0.08, 'allowed': [(lo, hi)],
                    'src': 'reach', 'ids': [t['id'] for t in r], 'impossible': False, 'x_target': None, 'sweep': True})
    for t in targets:
        if t['how'] in ('punch', 'strike') and 'punch_lat' in t['w'] and not t.get('row'):
            x = t['w']['punch_lat']
            lo, hi = reach_interval(x)
            allowed = intersect([(lo, hi)], [(-C['LEAN_MAX'], C['LEAN_MAX'])])
            if not allowed:
                continue
            dem.append({'t': t['t_act'], 't0': t['t_act'] - 0.08, 't1': t['t_act'] + 0.08, 'allowed': allowed,
                        'src': 'reach', 'ids': [t['id']], 'impossible': False, 'x_target': x})
    dem.sort(key=lambda d: d['t0'])
    merged = []
    for d in dem:
        if merged and d['t0'] <= merged[-1]['t1']:
            m = merged[-1]
            inter = intersect(m['allowed'], d['allowed'])
            if inter:
                m['allowed'] = inter
                m['t1'] = max(m['t1'], d['t1'])
                m['ids'] = m['ids'] + d['ids']
                m['srcs'] = m.get('srcs', [m['src']]) + [d['src']]
                continue
            d = dict(d, conflict_with=m['ids'])
            m['conflict'] = True
        d.setdefault('srcs', [d['src']])
        merged.append(d)
    shots = sorted((t['t_act'], t['w'].get('punch_lat', t['x_due'] or 0)) for t in targets if t['how'] == 'shoot')
    shot_t = np.array([s[0] for s in shots]) if shots else np.zeros(0)
    knots, cur, alt = [], 0.0, 1
    obst_lean = {}
    prev_t1 = -99.0
    for i, d in enumerate(merged):
        hint, hint_src = None, None
        # the body relaxes back to the middle in a long free gap (as trace() draws it); without this a later demand that
        # allows the middle inherited an old lean (found 2026-12-05: centre punches read as cross-body)
        if d['t0'] - prev_t1 > C['RELAX_GAP'] + move_time(cur):
            cur = 0.0
        prev_t1 = d['t1']
        if len(d['allowed']) > 1:
            # two sides (a centre pillar): choose the side that costs least head travel now plus to the next lateral
            # demand within 1.5 s; the next shot's side (within 1 s) breaks near-ties; with nothing ahead, stay.
            nxt = None
            for n in merged[i + 1:]:
                if n['t0'] - d['t1'] > 1.5:
                    break
                nxt = n
                break
            j = np.searchsorted(shot_t, d['t1']) if len(shot_t) else 0
            nshot = shots[j][1] if (len(shot_t) and j < len(shots) and shots[j][0] - d['t1'] < 1.0) else None
            opts = []
            for a2, b2 in d['allowed']:
                v0 = min(max(cur, a2), b2)
                c = abs(v0 - cur)
                if nxt is not None:
                    c += min(abs(min(max(v0, c0), c1) - v0) for c0, c1 in nxt['allowed'])
                if nshot is not None and abs(nshot) > 0.5 and np.sign(nshot) != np.sign(v0):
                    c += 0.05
                opts.append((c, v0))
            opts.sort()
            v = opts[0][1]
            if len(opts) > 1 and opts[1][0] - opts[0][0] < 0.06:
                hint_src = 'near-tie'
            else:
                hint_src = 'least travel' + (' (next %s)' % nxt['src'] if nxt is not None else '')
            best = (0, v)
        else:
            a2, b2 = d['allowed'][0]
            best = (0, min(max(cur, a2), b2))
        v = best[1]
        # a punch wants the hand side's shoulder nearer: pull toward the target inside the allowed set
        if 'reach' in d['srcs'] and len(d['srcs']) == 1:
            pass
        d['value'] = v
        if 'reach' in d['srcs'] and len(set(d['srcs'])) > 1:
            for tid in d['ids']:
                obst_lean[tid] = abs(v)
        d['side_hint'] = hint_src
        d['two_sides'] = len(d['allowed']) > 1
        knots.append((d['t0'], d['t1'], v, d))
        cur = v
    for t in targets:
        if t['id'] in obst_lean:
            t['_obst_lean'] = obst_lean[t['id']]
    return knots, merged


def plan_vertical(vert):
    knots = []
    for d in vert:
        t0, t1 = d['t'] - C['HOLD_BEFORE'], d['t'] + C['HOLD_AFTER']
        if knots and t0 <= knots[-1][1]:
            k = knots[-1]
            knots[-1] = (k[0], max(t1, k[1]), min(d['v'], k[2]), k[3] + [d])
        else:
            knots.append((t0, t1, d['v'], [d]))
    return knots


def trace(knots, t_end, dt=0.01):
    """Min-jerk moves between holds; back to 0 when there is more than RELAX_GAP free; each move gets its comfortable
    time or all the time there is. Returns ts, values and per-knot (available, needed) move times."""
    segs, info = [], []
    cur, tcur = 0.0, -10.0
    for k in knots:
        t0, t1, v = k[0], k[1], k[2]
        free = t0 - tcur
        if free > C['RELAX_GAP'] + move_time(cur) and abs(cur) > 1e-3:
            mt = move_time(cur)
            segs.append((tcur, tcur + mt, cur, 0.0))
            cur, tcur = 0.0, tcur + mt
            free = t0 - tcur
        need = move_time(v - cur) if abs(v - cur) > 1e-3 else 0.0
        avail = max(free, 0.0)
        if abs(v - cur) > 1e-3:
            mt = min(need, max(free, 0.05))
            segs.append((t0 - mt, t0, cur, v))
        info.append({'from': cur, 'to': v, 'avail': avail, 'need': need, 'slack': (avail - need) if need else None})
        cur, tcur = v, t1
    if abs(cur) > 1e-3:
        segs.append((tcur, tcur + move_time(cur), cur, 0.0))
    ts = np.arange(0, t_end, dt)
    out = np.zeros_like(ts)
    segs.sort(key=lambda s: s[0])
    level, j = 0.0, 0
    for i, t in enumerate(ts):
        while j < len(segs) and t >= segs[j][1]:
            level = segs[j][3]
            j += 1
        if j < len(segs) and segs[j][0] <= t < segs[j][1]:
            ta, tb, va, vb = segs[j]
            s = (t - ta) / (tb - ta) if tb > ta else 1
            s = 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5
            out[i] = va + (vb - va) * s
        else:
            out[i] = level
    return ts, out, info


# ------------------------------------------------------------------------------------------------------------------
# hands and aim
# ------------------------------------------------------------------------------------------------------------------

def angdist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def assign_hands(targets, hx, hy, grid=None, dt=0.01, pull_gap=None):
    """Each action gets a hand. Shots: the hand on the target's side (beyond HAND_DEAD deg), else the hand free
    longer; if that hand is still busy (pulling, punching, or cannot swing there in time) and the other can, the other
    takes it (cross-body if the target is across the midline). Punches: the hand on the target's side."""
    acts = sorted([t for t in targets], key=lambda t: t['t_act'])
    weapon = C['WEAPON']
    mag = C['MAG'][weapon]
    hand = {'L': {'aim': (-15.0, 0.0), 'free': -10.0, 'last': -10.0, 'ammo': mag},
            'R': {'aim': (15.0, 0.0), 'free': -10.0, 'last': -10.0, 'ammo': mag}}
    gun_hands = (C['GUN_HAND'],) if weapon == 'single_pistol' else ('L', 'R')
    reloads = []
    n = len(hx)
    def try_reload(k, now):
        """A hand reloads in its free time: when it has been idle a beat (and RELOAD_TIME) and is below RELOAD_BELOW,
        or whenever it is empty and the gap allows. Returns True if it is (now) loaded."""
        hs = hand[k]
        gap = now - hs['free']
        bl = grid.beat_len(now) if grid else 0.5
        if hs['ammo'] < mag and gap >= max(C['RELOAD_TIME'], bl) + 0.05 and \
                (hs['ammo'] <= mag * C['RELOAD_BELOW'] or hs['ammo'] == 0):
            reloads.append({'t': round(hs['free'] + 0.05, 3), 'hand': k, 'had': hs['ammo'], 'free_beat': True})
            hs['ammo'] = mag
        return hs['ammo'] > 0
    for t in acts:
        i = min(max(int(t['t_act'] / dt), 0), n - 1)
        h, v = float(hx[i]), float(hy[i])
        p = t['_p']
        x, y, a = p.rel(np.array([t['t_act']]))
        x, y, a = float(x[0]), float(y[0]), float(a[0])
        t['x_act'], t['y_act'], t['ahead_act'] = round(x, 2), round(y, 2), round(a, 2)
        d = max(a, 0.3)
        chest = y + (1.2 if t['kind'] not in ('bomb',) else 0.0)
        yaw = math.degrees(math.atan2(x - h, d))
        pitch = math.degrees(math.atan2(chest - (C['EYE'] + v), d))
        t['yaw'], t['pitch'] = round(yaw, 1), round(pitch, 1)
        t['head'] = (round(h, 2), round(v, 2))
        pulls = t['hits'] if t['how'] == 'shoot' else 1
        busy_for = (pulls - 1) * (C['PULL_GAP'] if pull_gap is None else pull_gap)
        def cost(k):
            hs = hand[k]
            travel = angdist(hs['aim'], (yaw, pitch))
            need = min(C['AIM_CAP'], max(C['AIM_MIN'], C['AIM_SETTLE'] + travel / C['AIM_SPEED']))
            avail = t['t_act'] - hs['free']
            return avail - need, travel, avail
        if t['how'] in ('punch', 'strike'):
            nat = 'R' if x - h > 0 else 'L'
            if abs(x - h) < 0.12:
                nat = 'L' if hand['L']['last'] < hand['R']['last'] else 'R'
            if nat not in strike_hands():
                nat = strike_hands()[0]
        else:
            nat = 'R' if yaw > C['HAND_DEAD'] else ('L' if yaw < -C['HAND_DEAD'] else
                                                    ('L' if hand['L']['free'] < hand['R']['free'] else 'R'))
        if t['how'] == 'shoot' and nat not in gun_hands:
            nat = gun_hands[0]
        other = 'L' if nat == 'R' else 'R'
        s_nat, tr_nat, av_nat = cost(nat)
        s_oth, tr_oth, av_oth = cost(other)
        chosen, why = nat, 'side'
        if t['how'] == 'shoot':
            for k in gun_hands:
                try_reload(k, t['t_act'])
            if len(gun_hands) == 2 and s_nat < 0 and s_oth > s_nat + 0.15:
                chosen, why = other, 'natural hand busy'
            if hand[chosen]['ammo'] < pulls and len(gun_hands) == 2:
                o2 = 'L' if chosen == 'R' else 'R'
                if hand[o2]['ammo'] >= pulls:
                    chosen, why = o2, 'dry, no beat to reload'
            if hand[chosen]['ammo'] < pulls:
                # both dry (or one gun): a forced reload with whatever time there is
                gap = t['t_act'] - hand[chosen]['free']
                reloads.append({'t': round(t['t_act'] - min(gap, C['RELOAD_TIME']), 3), 'hand': chosen,
                                'had': hand[chosen]['ammo'], 'free_beat': False, 'short_by': round(max(0.0, \
                                    C['RELOAD_TIME'] - gap), 3)})
                hand[chosen]['ammo'] = mag
                why = 'forced reload'
            hand[chosen]['ammo'] -= pulls
            t['ammo_left'] = hand[chosen]['ammo']
        s, tr, av = (s_nat, tr_nat, av_nat) if chosen == nat else (s_oth, tr_oth, av_oth)
        cross = (chosen == 'R' and yaw < -C['CROSS_DEG']) or (chosen == 'L' and yaw > C['CROSS_DEG'])
        if t['how'] in ('punch', 'strike'):
            cross = (chosen == 'R' and x - h < -0.15) or (chosen == 'L' and x - h > 0.15)
        t['hand'], t['hand_why'], t['cross'] = chosen, why, bool(cross)
        t['aim_travel'] = round(tr, 1)
        t['aim_slack'] = round(s, 3)
        t['hand_alt'] = (other if (s_oth >= 0 and t['how'] == 'shoot') else None)
        hand[chosen]['aim'] = (yaw, pitch) if t['how'] == 'shoot' else (yaw, -25.0)
        hand[chosen]['free'] = t['t_act'] + busy_for + (0.15 if t['how'] != 'shoot' else 0.0)
        hand[chosen]['last'] = t['t_act']
    return acts, reloads


# ------------------------------------------------------------------------------------------------------------------
# bullets
# ------------------------------------------------------------------------------------------------------------------

def bullets(targets, ts, hx, hy, dt=0.01, pull_gap=None):
    """Every enemy still alive at its fire time fires (and again every REFIRE s). A bullet flies at the head's position
    when it was fired, closing at BULLET_CLOSE; it is slipped if the planned head is SLIP m away when it arrives,
    otherwise it is an extra dodge the plan does not make (a 'slip' token). Bullets are assumed to stay in the air
    after their enemy dies (unverified)."""
    out = []
    n = len(ts)
    for t in targets:
        if t['fire'] is None or t['kind'] == 'guard':
            continue
        kill = t['t_act'] + ((t['hits'] - 1) * (C['PULL_GAP'] if pull_gap is None else pull_gap) if t['how'] \
            == 'shoot' else 0)
        f = t['fire']
        while f < kill - 1e-3:
            i = min(max(int(f / dt), 0), n - 1)
            x, y, a = t['_p'].rel(np.array([f]))
            dist = math.sqrt(max(float(a[0]), 0.2) ** 2 + (float(x[0]) - hx[i]) ** 2 + (float(y[0]) + 1.3 - \
                C['EYE']) ** 2)
            arr = f + dist / C['BULLET_CLOSE']
            j = min(max(int(arr / dt), 0), n - 1)
            off = math.hypot(hx[j] - hx[i], hy[j] - hy[i])
            out.append({'id': t['id'], 't_fire': round(f, 3), 't_arrive': round(arr, 3), 'from_x': \
                round(float(x[0]), 2),
                        'slipped_by_plan': off >= C['SLIP'], 'time_to_react': round(arr - f, 3)})
            f += C['REFIRE']
    out.sort(key=lambda b: b['t_fire'])
    return out


# ------------------------------------------------------------------------------------------------------------------
# the analysis
# ------------------------------------------------------------------------------------------------------------------

def analyse(chart, pull_gap=None):
    grid = Grid(chart)
    dur = float(chart.get('duration') or 0) + 3
    tgts = find_rows(decide(analyse_targets(chart, grid), pull_gap))
    lat_obs, vert, other = obstacle_demands(chart)
    t_end = max([dur] + [t['t_act'] + 2 for t in tgts] + [d['t'] + 2 for d in lat_obs] + [d['t'] + 2 for d in vert])
    kx, lat_dem = plan_lateral(lat_obs, tgts, t_end)
    ky = plan_vertical(vert)
    ts, hx, infox = trace(kx, t_end)
    _, hy, infoy = trace(ky, t_end)
    # reach check against the planned head (a punch whose demand lost a conflict may be out)
    for t in tgts:
        if t['how'] in ('punch', 'strike') and 'punch_lat' in t['w']:
            i = min(int(t['t_act'] / 0.01), len(ts) - 1)
            h = hx[i]
            lo, hi = reach_interval(t['w']['punch_lat'])
            need = t.get('punch_need_lean', 0)
            if t.get('row'):                            # one sweep of the arm reaches further each way
                lo, hi = lo - C['SWEEP_EXTRA'], hi + C['SWEEP_EXTRA']
                need = 0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
            gap = max(lo - h, h - hi)
            t['reach_margin'] = round(-gap, 3)          # >= 0: in reach from where the head is
            # the lean the obstacles already ask at that moment
            if gap > 0.02:
                t['reach'] = 'out'
            elif need == 0:
                t['reach'] = 'easy'
            elif need <= C['LEAN_EASY'] or abs(h) >= need - 0.02 and t.get('_obst_lean', 0) >= need - 0.02:
                t['reach'] = 'lean'
            else:
                t['reach'] = 'out'
    acts, reloads = assign_hands(tgts, hx, hy, grid, pull_gap=pull_gap)
    armour_rhythm(grid, tgts, pull_gap)
    clusters = pistol_clusters(grid, tgts)
    aps = action_points(grid, tgts)
    buls = bullets(tgts, ts, hx, hy, pull_gap=pull_gap)
    for d, inf in zip(lat_dem, infox):
        d.update(inf)
    for k, inf in zip(ky, infoy):
        for d in k[3]:
            d.update(inf)
    score = build_score(grid, tgts, lat_dem, ky, other, buls, hx, hy, ts, reloads)
    bars = bar_load(grid, chart, tgts, lat_dem, ky, buls, score, ts, hx, hy, t_end, pull_gap)
    idle = idle_tolerance(grid, tgts, lat_obs, vert, t_end, pull_gap)
    for b in bars:
        b.update(idle['per_bar'].get(b['bar'], {}))
    flags = find_flags(grid, tgts, lat_dem, ky, buls, score, bars, ts, hx, hy, idle, clusters)
    unc = uncertainty(grid, tgts, lat_dem)
    res = {'id': chart.get('id'), 'origin': chart.get('origin'), 'duration': chart.get('duration'),
           'bpm': chart['grid'].get('bpm'), 'constants': dict(CONST, PULL_GAP=CONST['PULL_GAP'] if pull_gap \
               is None else pull_gap),
           'targets': [clean_target(t, grid) for t in tgts], 'score': score, 'bars': bars, 'bullets': buls,
           'idle': {'stretches_still': idle['stretches_still'], 'stretches_none': idle['stretches_none']},
           'flags': flags, 'uncertain': unc, 'reloads': reloads, 'clusters': clusters, 'action_points': aps,
           'trace': {'dt': 0.05, 'x': [round(float(v), 3) for v in hx[::5]], 'y': [round(float(v), 3) for v \
               in hy[::5]]},
           'totals': totals(tgts, score, lat_dem, ky, buls, ts, hx, hy, chart)}
    return res


def clean_target(t, grid):
    d = {k: v for k, v in t.items() if not k.startswith('_')}
    d['at'] = grid.label(t['t_act'])
    return d



# ------------------------------------------------------------------------------------------------------------------
# armour is rhythm; clusters a pistol cannot clear on the beat; the action point
# ------------------------------------------------------------------------------------------------------------------

def armour_rhythm(grid, tgts, pull_gap=None):
    """Cloudhead: a 2-shot enemy is two beats of gun rhythm on one aim point, a 4-shot four. For every shot target the
    beats it is GIVEN = time from its first pull to the next thing the same hand must do (or the moment it fires /
    passes, whichever comes first, if that is later than the first pull), in beats. It needs hits-1 beats after its
    first pull to put each pull on its own beat. given: 'beats' if it has them, 'eighths' if its pulls fit on eighth
    notes, 'stacked' if they must be rattled faster than eighths (or the hand's next job arrives first)."""
    shots = sorted([t for t in tgts if t['how'] in ('shoot', 'punch', 'strike')], key=lambda t: t['t_act'])
    by_hand = {}
    for t in shots:
        by_hand.setdefault(t['hand'], []).append(t)
    for k, lst in by_hand.items():
        for i, t in enumerate(lst):
            if t['how'] != 'shoot':
                continue
            bl = grid.beat_len(t['t_act'])
            nxt = lst[i + 1]['t_act'] if i + 1 < len(lst) else t['t_act'] + 60
            end = min(nxt, t['w']['shoot_close'])
            room = max(0.0, end - t['t_act'])
            t['beats'] = round(room / bl, 2)
            need = t['hits'] - 1
            if need == 0:
                t['given'] = 'beats' if room >= 0.5 * bl else 'eighths' if room >= 0.25 * bl else 'stacked'
            elif room >= need * bl - C['ONBEAT_TOL']:
                t['given'] = 'beats'
            elif room >= need * bl / 2 - C['ONBEAT_TOL']:
                t['given'] = 'eighths'
            else:
                t['given'] = 'stacked'
            # where the pulls land if each goes on the next beat (or eighth) of the grid
            step = bl if t['given'] == 'beats' else (bl / 2 if t['given'] == 'eighths' else (C['PULL_GAP'] if \
                pull_gap is None else pull_gap))
            if C['PULL_BURST']:
                step = C['PULL_GAP'] if pull_gap is None else pull_gap
            t['pulls_on_beat'] = [round(t['t_act'] + j * step, 3) for j in range(t['hits'])]


def pistol_clusters(grid, tgts):
    """Groups of shot targets due within one beat of each other. A semi-automatic pistol pair clears a group 'on the
    beat' if its pulls fit two hands pulling on eighth notes before the group's first deadline (the earliest fire, or
    the last moment it can be shot). Cloudhead: from 2089, burst-fire levels made clusters of four or more common;
    those exceed a pistol pair on the beat."""
    sh = sorted([t for t in tgts if t['how'] == 'shoot'], key=lambda t: t['t_due'] if t['t_due'] is not None \
        else t['t_act'])
    out, cur = [], []
    def flush():
        if len(cur) >= 2:
            due0 = min((t['t_due'] if t['t_due'] is not None else t['t_act']) for t in cur)
            bl = grid.beat_len(due0)
            nxt = next_due[0] if next_due else due0 + 99
            # the group owns the time until the next group, at most two beats, never past the last moment one can shoot
            dl = min(nxt, due0 + 2 * bl, max(t['w']['shoot_close'] for t in cur))
            pulls = sum(t['hits'] for t in cur)
            guns = 1 if C['WEAPON'] == 'single_pistol' else 2
            window = max(dl - due0, 0.0)
            slots = guns * (int(window / (bl / 2) + 1e-6) + 1)   # one pull per eighth per gun, from the due beat
            out.append({'t': round(due0, 3), 'at': grid.label(due0), 'n': len(cur), 'pulls': pulls,
                        'hits': sorted([t['hits'] for t in cur], reverse=True), 'window_beats': round(window / bl, 2),
                        'onbeat_slots': slots, 'exceeds_pistol': pulls > slots, 'ids': [t['id'] for t in cur]})
    next_due = []
    for t in sh:
        d = t['t_due'] if t['t_due'] is not None else t['t_act']
        if cur and d - (cur[0]['t_due'] if cur[0]['t_due'] is not None else cur[0]['t_act']) > grid.beat_len(d) + 0.02:
            next_due[:] = [d]
            flush()
            cur = []
        cur.append(t)
    next_due[:] = []
    flush()
    return out


def action_points(grid, tgts):
    """Cloudhead: which moment sits on the Action Point (spawn, shot, settle) was chosen per target. The pack's t_cue is
    the chart's own time for the event. For each target: is the spawn, the settle (end of its movement), its first
    fire, its due moment on a beat (or eighth)? The 'anchor' is the moment that coincides with the cue."""
    def on_grid(t):
        if t is None:
            return None
        b = grid.beat(t)
        frac = (b * 2) % 1.0
        d = min(frac, 1 - frac) * grid.beat_len(t) / 2
        return d <= C['ONBEAT_TOL']
    out = []
    for t in tgts:
        e = t['_e']
        p = t['_p']
        cue = e.get('t_cue')
        spawn = e.get('t_appear')
        settle = float(p.t[-1]) if len(p.t) > 1 else spawn
        mom = {'spawn': spawn, 'settle': settle, 'fire': t['fire'], 'due': t['t_due']}
        anchor = None
        if cue is not None:
            best = None
            for k in ('settle', 'spawn', 'fire'):
                v = mom[k]
                if v is not None and abs(v - cue) <= C['ONBEAT_TOL'] and (best is None or abs(v - cue) < best[0]):
                    best = (abs(v - cue), k)
            anchor = best[1] if best else 'other'
            if anchor in ('settle', 'spawn') and abs((settle or 0) - (spawn or 0)) < 0.05:
                anchor = 'spawn=settle'
        t['anchor'] = anchor
        out.append({'id': t['id'], 'anchor': anchor, 'on_beat': {k: on_grid(v) for k, v in mom.items()}})
    return out

# ------------------------------------------------------------------------------------------------------------------
# the movement score
# ------------------------------------------------------------------------------------------------------------------

def side_word(v):
    return 'R' if v > 0 else 'L'


def build_score(grid, tgts, lat_dem, ky, other, buls, hx, hy, ts, reloads=()):
    ev = []
    for r in reloads:
        ev.append({'t': r['t'], 'type': 'reload', 'hand': r['hand'], 'free_beat': r['free_beat'], 'had': r['had']})
    dt = 0.01
    # leans / gates
    prev_side, prev_t1 = 0, -10
    for d in lat_dem:
        v = d['value']
        srcs = d.get('srcs', [d['src']])
        if srcs == ['reach'] and abs(v) < 0.12:
            continue                                  # a punch that needs no lean adds no body event
        side = 0 if abs(v) < 0.12 else (1 if v > 0 else -1)
        # hold: how long the head stays beyond 0.2 m on this side around the demand
        i0 = int(d['t0'] / dt)
        hold = 0.0
        if side:
            j = i0
            while j > 0 and side * hx[j] > 0.16:
                j -= 1
            k = i0
            while k < len(hx) - 1 and side * hx[k] > 0.16:
                k += 1
            hold = (k - j) * dt
        kind = 'gate' if 'gate' in srcs else ('lean' if side else 'centre')
        if srcs == ['reach']:
            kind = 'reach-lean'
        rev = bool(side and prev_side and side != prev_side and d['t0'] - prev_t1 < C['REVERSAL_GAP'])
        tok = {'t': round(d['t'], 3), 'type': kind, 'side': side_word(v) if side else 'C', 'm': round(abs(v), 2),
               'from': round(d.get('from', 0.0), 2), 'hold': round(hold, 2), 'reversal': rev,
               'slack': None if d.get('slack') is None else round(d['slack'], 3), 'two_sides': \
                   d.get('two_sides', False),
               'side_hint': d.get('side_hint'), 'ids': d['ids'], 'conflict': bool(d.get('conflict') or \
                   d.get('conflict_with')),
               'impossible': d.get('impossible', False), 'placements': d.get('placements')}
        ev.append(tok)
        if side:
            prev_side, prev_t1 = side, d['t1']
    # squats / bows
    for k in ky:
        t0, t1, v, ds = k
        deep = v <= -0.4
        i = int((t0 + C['HOLD_BEFORE']) / dt)
        lean_then = float(hx[min(i, len(hx) - 1)])
        ev.append({'t': round(t0 + C['HOLD_BEFORE'], 3), 'type': 'squat' if deep else 'bow', 'm': round(-v, 2),
                   'n_bars': len(ds), 'hold': round(t1 - t0, 2), 'slack': None if ds[0].get('slack') is None \
                       else round(ds[0]['slack'], 3),
                   'ids': [x['ids'][0] for x in ds], 'with_lean': round(lean_then, 2),
                   'budget': round(abs(lean_then) / C['LEAN_MAX'] + (-v) / C['SQUAT_DEEP'], 2)})
    for o in other:
        ev.append({'t': round(o['t'], 3), 'type': 'wall', 'otype': o['otype'], 'ids': o['ids']})
    # hands
    for t in tgts:
        if t.get('row') and not t['row']['lead']:
            continue                                  # a row side by side is one sweep: one arm action, on its lead
        tok = {'t': round(t['t_act'], 3), 'type': {'shoot': 'shot', 'punch': 'punch', 'strike': 'strike'}[t['how']],
               'hand': t['hand'], 'cross': t['cross'], 'hits': t['hits'], 'yaw': t['yaw'], 'pitch': t['pitch'],
               'aim_travel': t['aim_travel'], 'aim_slack': t['aim_slack'], 'id': t['id'], 'kind': t['kind'],
               'approach': t['approach'], 'reach': t.get('reach'), 'fires': t['fire'] is not None,
               'fires_before': (t['fire'] is not None and t['fire'] < t['t_act'] - 0.02),
               'hand_why': t.get('hand_why'), 'beats': t.get('beats'), 'given': t.get('given'),
               'pulls_on_beat': t.get('pulls_on_beat')}
        if t.get('row'):
            mem = [u for u in tgts if u.get('row') and u['row']['id'] == t['row']['id']]
            tok['row_sweep'] = {'n': t['row']['n'], 'span': t['row']['span'], 'xs': t['row']['xs'],
                                'reach': [u.get('reach') for u in sorted(mem, key=lambda u: u['w']['punch_lat'])]}
            tok['reach'] = 'out' if any(u.get('reach') == 'out' for u in mem) else \
                ('lean' if any(u.get('reach') == 'lean' for u in mem) else 'easy')
        ev.append(tok)
    for b in buls:
        if not b['slipped_by_plan']:
            ev.append({'t': b['t_arrive'], 'type': 'slip', 'id': b['id'], 'react': b['time_to_react']})
    ev.sort(key=lambda e: (e['t'], e['type']))
    # sweeps, ping-pong, both hands, hand repeats
    shots = [e for e in ev if e['type'] in ('shot', 'punch', 'strike')]
    for a, b in zip(shots, shots[1:]):
        b['gap'] = round(b['t'] - a['t'], 3)
        b['dyaw'] = round(b['yaw'] - a['yaw'], 1)
        if b['t'] - a['t'] <= 0.12 and a['hand'] != b['hand']:
            a['both'] = b['both'] = True
    run = []
    def close_run(run):
        if len(run) >= 3:
            d = 'L->R' if run[-1]['yaw'] > run[0]['yaw'] else 'R->L'
            for e in run:
                e['sweep'] = d
    for e in [s for s in shots if s['type'] == 'shot']:
        if run and (e['t'] - run[-1]['t'] > 0.8 or (len(run) >= 2 and np.sign(e['yaw'] - run[-1]['yaw']) != \
            np.sign(run[-1]['yaw'] - run[-2]['yaw'])) or abs(e['yaw'] - run[-1]['yaw']) < 4):
            close_run(run)
            run = [run[-1]] if (run and e['t'] - run[-1]['t'] <= 0.8 and abs(e['yaw'] - run[-1]['yaw']) >= 4) else []
        run.append(e)
    close_run(run)
    for e in ev:
        e['at'] = grid.label(e['t'])
    return ev


# ------------------------------------------------------------------------------------------------------------------
# per-bar load
# ------------------------------------------------------------------------------------------------------------------

def bar_load(grid, chart, tgts, lat_dem, ky, buls, score, ts, hx, hy, t_end, pull_gap=None):
    dt = 0.05
    grid_t = np.arange(0, t_end, dt)
    alive = np.zeros_like(grid_t)
    for t in tgts:
        a, b = t['w']['t_visible'], t['t_act'] + ((t['hits'] - 1) * (C['PULL_GAP'] if pull_gap is None else \
            pull_gap) if t['how'] == 'shoot' else 0)
        alive[(grid_t >= a) & (grid_t <= b)] += 1
    obst = np.zeros_like(grid_t)
    for d in lat_dem:
        if d['src'] != 'reach':
            obst[(grid_t >= d['t'] - 1.0) & (grid_t <= d['t'])] += 1
    for k in ky:
        obst[(grid_t >= k[0] + C['HOLD_BEFORE'] - 1.0) & (grid_t <= k[0] + C['HOLD_BEFORE'])] += 1
    inair = np.zeros_like(grid_t)
    for b in buls:
        inair[(grid_t >= b['t_fire']) & (grid_t <= b['t_arrive'])] += 1
    # executions: each action occupies an interval: a move (lean/squat) its move time before the hold to its end,
    # a shot its aim swing + pulls, a punch 0.25 s
    execs = []
    for e in score:
        if e['type'] in ('lean', 'gate', 'reach-lean', 'centre') and e.get('slack') is not None:
            mt = move_time(e['m'] - e.get('from', 0))
            execs.append((e['t'] - mt, e['t'] + C['HOLD_AFTER'], 'body'))
        elif e['type'] in ('squat', 'bow'):
            execs.append((e['t'] - move_time(e['m']), e['t'] + C['HOLD_AFTER'], 'body'))
        elif e['type'] == 'shot':
            sw = min(C['AIM_CAP'], C['AIM_SETTLE'] + e['aim_travel'] / C['AIM_SPEED'])
            execs.append((e['t'] - sw, e['t'] + (e['hits'] - 1) * (C['PULL_GAP'] if pull_gap is None else \
                pull_gap), 'hand' + e['hand']))
        elif e['type'] in ('punch', 'strike'):
            execs.append((e['t'] - 0.25, e['t'] + 0.05, 'hand' + e['hand']))
    simul = np.zeros_like(grid_t)
    kinds = {}
    for a, b, k in execs:
        m = (grid_t >= a) & (grid_t <= b)
        simul[m] += 1
    nbars = int(grid.pos(t_end)[0]) + 1
    first_bar = grid.pos(0.01)[0]
    by_bar = {}
    for e in score:
        by_bar.setdefault(grid.pos(e['t'])[0], []).append(e)
    rows = []
    bars_seen = sorted(set(list(by_bar.keys())))
    lo_bar = min([b for b in bars_seen] + [max(first_bar, 0)]) if bars_seen else 0
    hi_bar = max(bars_seen) if bars_seen else 0
    for bar in range(max(lo_bar, 0), hi_bar + 1):
        t0 = grid.bar_t(bar)
        t1 = grid.bar_t(bar + 1)
        if t0 is None or t1 is None:
            continue
        m = (grid_t >= t0) & (grid_t < t1)
        es = by_bar.get(bar, [])
        sl = [e['slack'] for e in es if e.get('slack') is not None] + \
             [e['aim_slack'] for e in es if e['type'] == 'shot' and e.get('aim_slack') is not None]
        i0, i1 = int(t0 / 0.01), int(t1 / 0.01)
        seg_x = hx[i0:i1]
        seg_y = hy[i0:i1]
        aim = sum(e.get('aim_travel', 0) for e in es if e['type'] == 'shot')
        rows.append({
            'bar': bar, 't': round(t0, 2), 'sec': grid.section(bar), 'db': grid.db(bar),
            'leans': sum(e['type'] in ('lean', 'reach-lean') for e in es),
            'gates': sum(e['type'] == 'gate' for e in es),
            'squats': sum(e['type'] in ('squat', 'bow') for e in es),
            'punches': sum(e['type'] in ('punch', 'strike') for e in es),
            'shots': sum(e['type'] == 'shot' for e in es),
            'pulls': sum(e['hits'] for e in es if e['type'] == 'shot'),
            'cross': sum(bool(e.get('cross')) for e in es),
            'slips': sum(e['type'] == 'slip' for e in es),
            'slack_min': round(min(sl), 3) if sl else None,
            'slack_med': round(float(np.median(sl)), 3) if sl else None,
            'simul_max': int(simul[m].max()) if m.any() else 0,
            'alive_max': int(alive[m].max()) if m.any() else 0,
            'obst_max': int(obst[m].max()) if m.any() else 0,
            'bullets_max': int(inair[m].max()) if m.any() else 0,
            'head_m': round(float(np.abs(np.diff(seg_x)).sum() + np.abs(np.diff(seg_y)).sum()), 2) if \
                len(seg_x) > 1 else 0.0,
            'aim_deg': round(aim, 0),
            'hands': ''.join(e['hand'] for e in es if e['type'] in ('shot', 'punch', 'strike')),
        })
    return rows


# ------------------------------------------------------------------------------------------------------------------
# idle tolerance
# ------------------------------------------------------------------------------------------------------------------

def idle_tolerance(grid, tgts, lat_obs, vert, t_end, pull_gap=None):
    """still: the player stands upright and centred and never moves his body, but his guns still work perfectly. He
    is hurt by an obstacle that excludes the centre, any duck, a shield guard he cannot reach from the centre, a
    bullet from an enemy that cannot be shot before it fires. none: he does nothing at all: hurt by the first of those,
    any guard reaching him, any first bullet."""
    still, none = [], []
    for d in lat_obs:
        if not any(a <= 0 <= b for a, b in d['allowed']) or d['impossible']:
            still.append(d['t'])
            none.append(d['t'])
    for d in vert:
        still.append(d['t'])
        none.append(d['t'])
    for t in tgts:
        if t['kind'] == 'guard':
            none.append(t['t_act'])
            if reach_need(t['w'].get('punch_lat', 0)) > 0:
                still.append(t['t_act'])
        elif t['fire'] is not None:
            hit = t['fire'] + 0.6
            none.append(hit)
            if t['w']['shoot_open'] + (t['hits'] - 1) * (C['PULL_GAP'] if pull_gap is None else pull_gap) > t['fire']:
                still.append(hit)
        elif t['kind'] == 'bomb':
            none.append(t['t_act'])
    def stretches(evts):
        evts = sorted(set(round(x, 2) for x in evts))
        out, prev = [], 0.0
        for x in evts + [t_end]:
            if x - prev >= 4.0:
                out.append((round(prev, 2), round(x, 2), round(x - prev, 2)))
            prev = x
        return out, evts
    s_st, ev_st = stretches(still)
    s_no, ev_no = stretches(none)
    per_bar = {}
    a_st, a_no = np.array(ev_st + [t_end]), np.array(ev_no + [t_end])
    bar = grid.pos(0.01)[0]
    while True:
        t0 = grid.bar_t(bar)
        if t0 is None:
            if bar < 0:
                bar += 1
                continue
            break
        if t0 > t_end:
            break
        nxt_st = a_st[a_st >= t0]
        nxt_no = a_no[a_no >= t0]
        per_bar[bar] = {'idle_still': round(float(nxt_st[0] - t0), 2) if len(nxt_st) else None,
                        'idle_none': round(float(nxt_no[0] - t0), 2) if len(nxt_no) else None}
        bar += 1
    return {'stretches_still': [s for s in s_st], 'stretches_none': [s for s in s_no], 'per_bar': per_bar}


# ------------------------------------------------------------------------------------------------------------------
# flags: named pathologies, plain words
# ------------------------------------------------------------------------------------------------------------------

def find_flags(grid, tgts, lat_dem, ky, buls, score, bars, ts, hx, hy, idle, clusters=()):
    F = []
    def add(kind, t, words, **kw):
        F.append(dict({'kind': kind, 't': round(t, 2), 'at': grid.label(t), 'words': words}, **kw))
    # out-of-reach punch targets: close enemies that end just beyond a whip
    for t in tgts:
        if t.get('reach') == 'out' and t.get('close'):
            if t['how'] == 'strike':
                add('guard-out-of-reach', t['t_act'], \
                    'a shield guard passes %.2f m to the side: past a whip from where '
                    'the body is' % abs(t['w']['punch_lat']), id=t['id'])
            elif abs(t['w']['punch_lat']) <= 1.3 and (t['ahead_due'] or 99) <= 2.0 and t['arrival'] == 'runs_in':
                add('punch-just-out-of-reach', t['t_act'], 'a close enemy stops %.2f m to the side, %.1f m ahead: it '
                    'looks like a punch target but is past the arm (it has to be shot)%s' % (
                        abs(t['w']['punch_lat']), t['ahead_due'] or 0, ', and it fires first' if t['fire'] else ''),
                    id=t['id'])
    # parked close enemies: run in sideways (or out of a doorway beside him) and stop beside him
    for t in tgts:
        if t['kind'] == 'enemy' and t['close'] and t['approach'] and t['approach'].startswith('sideways') \
                and abs(t['x_end']) >= 0.4 and (t['ahead_due'] or 99) <= 2.0:
            add('parked-beside', t['t_act'], 'a close enemy runs in from the side and stops %.1f m beside the lane '
                '(it comes across, not at you)' % abs(t['x_end']), id=t['id'])
    # held leans
    run_side, run_start, last = 0, None, None
    i_step = 5
    side = np.where(hx > 0.16, 1, np.where(hx < -0.16, -1, 0))
    k = 0
    n = len(side)
    while k < n:
        if side[k] != 0:
            j = k
            while j < n and side[j] == side[k]:
                j += 1
            dur = (j - k) * 0.01
            if dur >= C['LONG_HOLD']:
                busy = [e for e in score if ts[k] <= e['t'] <= ts[j - 1] and e['type'] == 'shot']
                add('held-lean', ts[k], 'the head stays %s for %.1f s%s' % ('left' if side[k] < 0 else 'right', dur,
                    (' while shooting %d targets' % len(busy)) if busy else ''), dur=round(dur, 2),
                    side='L' if side[k] < 0 else 'R')
            k = j
        else:
            k += 1
    # side bias per stretch of 8 bars: where the targets are (for a right-handed single pistol, left = across the body)
    hands = [e for e in score if e['type'] in ('shot', 'punch', 'strike')]
    if hands and len(bars) > 1:
        barlen = bars[1]['t'] - bars[0]['t']
        last = -99
        for b in bars[::2]:
            if b['t'] < last:
                continue
            win = [e for e in hands if b['t'] <= e['t'] < b['t'] + 8 * barlen and abs(e['yaw']) > 4]
            if len(win) >= 8:
                l = sum(e['yaw'] < 0 for e in win) / len(win)
                if l >= 0.85 or l <= 0.15:
                    add('one-side', b['t'], 'for eight bars %d of %d targets are on the %s%s' % (
                        round(max(l, 1 - l) * len(win)), len(win), 'left' if l >= 0.85 else 'right',
                        ' (across the body for the right-hand gun)' if l >= 0.85 and C['GUN_HAND'] == 'R' else ''),
                        share=round(max(l, 1 - l), 2), side='L' if l >= 0.85 else 'R')
                    last = b['t'] + 8 * barlen
    # ping-pong
    shots = [e for e in score if e['type'] == 'shot']
    streak = []
    for a, b in zip(shots, shots[1:]):
        if b['t'] - a['t'] <= C['PINGPONG_GAP'] and abs(b['yaw'] - a['yaw']) >= C['PINGPONG_DEG']:
            if streak and np.sign(b['yaw'] - a['yaw']) == -np.sign(streak[-1]):
                streak.append(b['yaw'] - a['yaw'])
            else:
                if len(streak) >= 3:
                    add('ping-pong', a['t'], 'the aim swings back and forth across the lane %d times running' \
                        % len(streak))
                streak = [b['yaw'] - a['yaw']]
        else:
            if len(streak) >= 3:
                add('ping-pong', a['t'], 'the aim swings back and forth across the lane %d times running' % len(streak))
            streak = []
    if len(streak) >= 3:
        add('ping-pong', shots[-1]['t'], 'the aim swings back and forth across the lane %d times running' % len(streak))
    # heavy over a dodge: a 4-hit (or 2-hit) shot whose pulls overlap a lean/squat move within 0.6 s
    body = [e for e in score if e['type'] in ('lean', 'gate', 'squat', 'bow')]
    bt = np.array([e['t'] for e in body]) if body else np.zeros(0)
    for e in shots:
        if e['hits'] >= 4 and len(bt):
            near = np.abs(bt - e['t']) <= 0.6
            if near.any():
                add('heavy-over-dodge', e['t'], \
                    'a four-hit enemy has to be emptied while the body is dodging (%d dodge%s '
                    'within 0.6 s)' % (near.sum(), '' if near.sum() == 1 else 's'), id=e['id'])
    # overload bars: three or more things executing at once, or negative slack
    for b in bars:
        why = []
        if b['simul_max'] > CALIB['simul']:
            why.append('%d actions executing at once' % b['simul_max'])
        if b['alive_max'] > CALIB['alive']:
            why.append('%d targets in view and alive at once' % b['alive_max'])
        if b['bullets_max'] > CALIB['bullets']:
            why.append('%d bullets in the air' % b['bullets_max'])
        if why:
            add('overload', b['t'], 'bar %d: %s (more than 99%% of first-party bars)' % (b['bar'], ', '.join(why)),
                bar=b['bar'], simul=b['simul_max'], alive=b['alive_max'], bullets=b['bullets_max'])
    # posture conflicts and impossible obstacle sets
    for d in lat_dem:
        if d.get('conflict_with') and not d.get('impossible'):
            add('conflict', d['t'], 'two things want the head in different places at once (%s)' % \
                '+'.join(d.get('srcs', [d['src']])))
        if d.get('impossible'):
            add('obstacle-geometry-unknown', d['t'], \
                'the pillars on this beat leave no gap by the documented positions '
                '(the real shape is not known; treated as the middle)')
    for e in score:
        if e['type'] in ('squat', 'bow') and e['budget'] > C['BUDGET']:
            add('lean-and-squat', e['t'], 'a %s while the head is %.2f m to the side' % ('squat' if e['type'] \
                == 'squat' else 'bow', abs(e['with_lean'])))
    # idle stretches
    for a, b, d in idle['stretches_still']:
        if d >= 8:
            add('idle-body', a, 'for %.0f s the body could stand still and only the guns are needed' % d, dur=d)
    for a, b, d in idle['stretches_none']:
        if d >= 8:
            add('idle-all', a, 'for %.0f s nothing would hurt a player who did nothing' % d, dur=d)
    # armour stacked: multi-hit enemies not given their beats
    for t in tgts:
        if t['how'] == 'shoot' and t['hits'] >= 2 and t.get('given') == 'stacked':
            add('armour-stacked', t['t_act'], 'a %d-hit enemy gets %.1f beats of the %s hand before its next job: its '
                'shots cannot each have a beat' % (t['hits'], t.get('beats') or 0, 'left' if t['hand'] == 'L' \
                    else 'right'),
                id=t['id'], hits=t['hits'])
        if t.get('hand_why') == 'forced reload' and C['WEAPON'] == 'single_pistol':
            pass
        if t.get('hand_why') == 'dry, no beat to reload':
            add('dry-switch', t['t_act'], 'the %s gun is empty with no beat to reload: the other hand takes it%s' % (
                'right' if t['hand'] == 'L' else 'left', ' across the body' if t['cross'] else ''), id=t['id'])
        if t.get('hand_why') == 'forced reload':
            add('reload-no-beat', t['t_act'], 'the gun is empty and there was no free beat to reload: the reload is '
                'squeezed in between shots', id=t['id'])
    for c in clusters:
        if c['exceeds_pistol']:
            add('cluster-over-pistol', c['t'], '%d targets, %d shots due together: more than the gun can put on '
                'beats and eighths before the next thing (a burst-weapon cluster)' % (c['n'], c['pulls']), \
                    n=c['n'], pulls=c['pulls'])
    F.sort(key=lambda f: f['t'])
    return F


def uncertainty(grid, tgts, lat_dem):
    U = []
    for t in tgts:
        if t['how'] == 'punch' and t.get('punch_need_lean', 0) > 0.6 * C['LEAN_EASY']:
            U.append({'t': round(t['t_act'], 2), 'at': grid.label(t['t_act']), 'what': 'punch or shoot',
                      'why': 'reachable only with a %.2f m lean; a player may shoot it instead' % \
                          t['punch_need_lean'], 'id': t['id']})
        if t['how'] == 'punch' and t['fire'] is not None and t['fire'] - t['w']['shoot_open'] > 0.6:
            U.append({'t': round(t['t_act'], 2), 'at': grid.label(t['t_act']), 'what': 'punch or shoot',
                      'why': 'it can be shot %.1f s before it fires; the policy waits to punch it' % \
                          (t['fire'] - t['w']['shoot_open']), 'id': t['id']})
        if C['WEAPON'] != 'single_pistol' and t['how'] == 'shoot' and t.get('hand_alt') and abs(t['yaw']) < 10:
            U.append({'t': round(t['t_act'], 2), 'at': grid.label(t['t_act']), 'what': 'which hand',
                      'why': 'dead ahead; either hand', 'id': t['id']})
        if t['how'] == 'shoot' and t['t_act'] - t['w']['shoot_open'] > 1.5 and t['fire'] is None:
            U.append({'t': round(t['t_act'], 2), 'at': grid.label(t['t_act']), 'what': 'when to shoot',
                      'why': 'shootable %.1f s before its beat and harmless; the policy shoots on the beat' % \
                          (t['t_act'] - t['w']['shoot_open']), 'id': t['id']})
    for d in lat_dem:
        if d.get('two_sides') and d.get('side_hint') == 'near-tie':
            U.append({'t': round(d['t'], 2), 'at': grid.label(d['t']), 'what': 'which side',
                      'why': 'a centre obstacle where either side costs the same travel', 'id': d['ids'][0]})
    U.sort(key=lambda u: u['t'])
    return U


def totals(tgts, score, lat_dem, ky, buls, ts, hx, hy, chart):
    dur = max(float(chart.get('duration') or 1), 1) / 60
    hands = [e for e in score if e['type'] in ('shot', 'punch', 'strike')]
    L = sum(e['hand'] == 'L' for e in hands)
    leans = [e for e in score if e['type'] == 'lean']
    w2s, w2a = [], []
    for a, b in zip(hands, hands[1:]):
        if a['type'] in ('punch', 'strike') and b['type'] == 'shot':
            w2s.append(b['t'] - a['t'])
            w2a.append(b.get('aim_travel', 0))
    return {
        'minutes': round(dur, 2),
        'leans_pm': round(len(leans) / dur, 1), 'reversals_pm': round(sum(e['reversal'] for e in leans) / dur, 1),
        'gates_pm': round(sum(e['type'] == 'gate' for e in score) / dur, 1),
        'squats_pm': round(sum(e['type'] in ('squat', 'bow') for e in score) / dur, 1),
        'punches_pm': round(sum(e['type'] in ('punch', 'strike') for e in score) / dur, 1),
        'shots_pm': round(sum(e['type'] == 'shot' for e in score) / dur, 1),
        'pulls_pm': round(sum(e['hits'] for e in score if e['type'] == 'shot') / dur, 1),
        'left_share': round(L / len(hands), 2) if hands else None,
        'targets_left_share': round(sum(e['yaw'] < -4 for e in hands) / max(1, sum(abs(e['yaw']) > 4 for e in \
            hands)), 2),
        'punch_left_share': round(sum(e['yaw'] < -4 for e in hands if e['type'] != 'shot') /
                                  max(1, sum(abs(e['yaw']) > 4 for e in hands if e['type'] != 'shot')), 2),
        'whip_to_shot_s': round(float(np.median(w2s)), 3) if w2s else None,
        'whip_to_shot_aim': round(float(np.median(w2a)), 1) if w2a else None,
        'cross_share': round(sum(bool(e['cross']) for e in hands) / len(hands), 3) if hands else None,
        'head_m_pm': round(float(np.abs(np.diff(hx)).sum() + np.abs(np.diff(hy)).sum()) / dur, 1),
        'aim_deg_pm': round(sum(e.get('aim_travel', 0) for e in hands if e['type'] == 'shot') / dur, 0),
        'slips_pm': round(sum(e['type'] == 'slip' for e in score) / dur, 1),
        'mean_hold': round(float(np.mean([e['hold'] for e in leans])) if leans else 0, 2),
        'reloads': sum(e['type'] == 'reload' for e in score),
        'reloads_no_beat': sum(e['type'] == 'reload' and not e['free_beat'] for e in score),
        'dry_switches': sum(1 for t in tgts if t.get('hand_why') == 'dry, no beat to reload'),
        'multi_given': {g: sum(1 for t in tgts if t['how'] == 'shoot' and t['hits'] >= 2 and t.get('given') == g)
                        for g in ('beats', 'eighths', 'stacked')},
        'anchors': {a: sum(1 for t in tgts if t.get('anchor') == a) for a in sorted(set(str(t.get('anchor')) \
            for t in tgts))},
        'punch_approach': {k: sum(1 for t in tgts if t['how'] in ('punch', 'strike') and t['approach'] == k)
                           for k in sorted(set(t['approach'] for t in tgts if t['how'] in ('punch', 'strike')))},
    }


# ------------------------------------------------------------------------------------------------------------------
# the readable strip
# ------------------------------------------------------------------------------------------------------------------

def tok_text(e):
    t = e['type']
    if t in ('lean', 'reach-lean'):
        s = 'lean%s %.2f' % (e['side'], e['m'])
        if e['hold'] >= 1.0:
            s += ' hold%.1f' % e['hold']
        if e['reversal']:
            s += ' REV'
        if t == 'reach-lean':
            s = 'reach' + s[4:]
        if e.get('two_sides'):
            s += '(either)'
        if e['slack'] is not None and e['slack'] < CALIB['lean']:
            s += ' RUSH'
        elif e['slack'] is not None and e['slack'] < CALIB['lean_tight']:
            s += ' tight'
        return s
    if t == 'centre':
        return 'centre'
    if t == 'gate':
        s = 'gate'
        if e['slack'] is not None and e['slack'] < CALIB['lean']:
            s += ' RUSH'
        elif e['slack'] is not None and e['slack'] < CALIB['lean_tight']:
            s += ' tight'
        return s
    if t in ('squat', 'bow'):
        s = t + ('x%d' % e['n_bars'] if e['n_bars'] > 1 else '')
        if abs(e['with_lean']) > 0.2:
            s += '+lean%s' % ('R' if e['with_lean'] > 0 else 'L')
        if e['slack'] is not None and e['slack'] < CALIB['squat']:
            s += ' RUSH'
        return s
    if t == 'wall':
        return '[%s]' % e['otype'].split(':')[-1]
    if t == 'slip':
        return 'slip-bullet'
    if t == 'reload':
        return 'reload%s%s' % (e['hand'], '' if e['free_beat'] else '!NOBEAT')
    if t in ('punch', 'strike'):
        s = '%s%s' % ('PUNCH' if t == 'punch' else 'STRIKE', e['hand'])
        if e.get('row_sweep'):
            s = 'SWEEP%s(%d shields, %.1fm)' % (e['hand'], e['row_sweep']['n'], e['row_sweep']['span'])
        if e['cross'] and not e.get('row_sweep'):
            s += 'x'
        if e['hits'] > 1 and t == 'punch':
            s += '(%dh)' % e['hits']
        if e.get('reach') == 'out':
            s += '!REACH'
        if e.get('approach') and e['approach'].startswith('sideways'):
            s += '~side'
        return s
    if t == 'shot':
        s = 'shot%s%s%d' % (e['hand'], 'x' if e['cross'] else '', e['hits'])
        s += '@%+.0f' % e['yaw']
        if e.get('both'):
            s += '&'
        if e['hits'] > 1 and e.get('given'):
            s += {'beats': '', 'eighths': '/8', 'stacked': ' STACKED'}.get(e['given'], '')
        if e.get('hand_why') == 'dry, no beat to reload':
            s += ' DRY-SWITCH'
        if e['aim_slack'] < CALIB['aim']:
            s += ' RUSH'
        elif e['aim_slack'] < CALIB['aim_tight']:
            s += ' tight'
        return s
    return t


def strip_text(res, grid, lo=None, hi=None):
    lines = []
    lines.append('%s  (%s)  %.0f BPM  %.1f min' % (res['id'], res['origin'], res['bpm'] or 0, res['totals']['minutes']))
    lines.append('tokens: leanR/L m = head sideways (m), hold = s on that side, REV = side reversal, (either) = centre '
                 'pillar, side chosen; squat/bow = deep/shallow bar; gate = head to the middle; PUNCH/STRIKE L/R (x = '
                 'cross-body, ~side = came in sideways, !REACH = beyond the arm); shotRx2@+30 = right hand, cross, '
                 '2 pulls, aim 30 deg right; & = both hands together; slip-bullet = a bullet the plan does not already '
                 'avoid; RUSH = less time to spare than 98% of the same kind of action in the 43 first-party charts, '
                 'tight = than 90%.')
    lines.append('load: slack = least time to spare in the bar (s); at-once = most actions executing together; alive = '
                 'most targets in view and not yet dealt with; air = bullets in flight; still = s a player could stand '
                 'still from the bar start (guns only).')
    by = {}
    for e in res['score']:
        by.setdefault(grid.pos(e['t'])[0], []).append(e)
    for b in res['bars']:
        if lo is not None and b['bar'] < lo or hi is not None and b['bar'] > hi:
            continue
        es = by.get(b['bar'], [])
        toks = ['%s %s' % (('%.2f' % grid.pos(e['t'])[1]).rstrip('0').rstrip('.'), tok_text(e)) for e in es \
            if e['type'] != 'centre']
        load = 'slack %s at-once %d alive %d air %d still %s' % (
            '%+.2f' % b['slack_min'] if b['slack_min'] is not None else '  -  ', b['simul_max'], b['alive_max'],
            b['bullets_max'], ('%.0f' % b['idle_still']) if b.get('idle_still') is not None else '-')
        db = ('%4.0f' % b['db']) if b['db'] is not None else '   ?'
        lines.append('%4d %s %sdB %s | %-34s | %s' % (b['bar'], mmss(b['t']), db, b['sec'], load,
                                                     '  '.join(toks) if toks else '(rest)'))
    return '\n'.join(lines)


# ------------------------------------------------------------------------------------------------------------------
# Bodies, not points (added 2026-12-05; additive: analyse() is unchanged).
#   analyse_bodies(chart, res) -> {'clumps', 'storms', 'demand', 'flags'}
# CLUMP  two or more enemy bodies within CLUMP_LAT sideways and CLUMP_DEPTH along the lane (and CLUMP_DY in height) of
#        each other for at least CLUMP_MIN_S while both are visible and alive. Alive = until the later of the skeleton's
#        kill and the enemy's charted due moment, plus CLUMP_LATE s: a player who takes each enemy on its beat and is up
#        to CLUMP_LATE late. (With the skeleton's optimistic kills alone the c5 bridge triples never touch, because the
#        policy shoots each one just before it fires; the owner did not.) A clump of three or more bodies is CLUMP3.
# STORM  STORM_MIN or more armed enemies whose first shots fall within STORM_WIN s of each other, all within
# STORM_CONE/2
#        degrees (yaw and pitch, as seen from the head when they fire) of one of them, all alive at one moment under the
#        skeleton's kills and still alive within STORM_LIVE s of firing, with no dodge (lean >= 0.12 m, gate, squat,
#        bow) within STORM_DODGE_PAD s of the window: the only answer is the trigger.
# DEMAND the share of a sliding DEMAND_WIN s window the one gun hand is busy (settle + swing + pulls for a shot,
#        PUNCH_BUSY for a whip). Above DEMAND_MAX the hand cannot do it at the skeleton's speeds.
# Thresholds: calibrated in score/calibrate_bodies.py against the 43 first-party charts (rates printed there and in
# score/VALIDATION_SCORE.md).
# ------------------------------------------------------------------------------------------------------------------
BODY = {
    'CLUMP_LAT': 0.6, 'CLUMP_DEPTH': 0.6, 'CLUMP_DY': 1.0, 'CLUMP_MIN_S': 0.20, 'CLUMP_DT': 0.05, 'CLUMP_LATE': 0.6,
    'STORM_WIN': 1.0, 'STORM_CONE': 6.0, 'STORM_MIN': 3, 'STORM_LIVE': 0.6, 'STORM_DODGE_PAD': 0.25,
    'DEMAND_WIN': 1.0, 'DEMAND_STEP': 0.05, 'PUNCH_BUSY': 0.30,
    'DEMAND_MAX': 2.6,
    # just above the highest of the 12 favourites (a built-in level 2.51): no favourite exceeds it (calibrated)
}


def body_tracks(chart, res):
    """One record per enemy body: its path, and the interval it is visible and alive under the skeleton's policy."""
    ev = {e['id']: e for e in chart['events'] if e['kind'] != 'obstacle'}
    out = []
    for t in res['targets']:
        e = ev.get(t['id'])
        if e is None:
            continue
        p = Path3(e.get('path') or [[e.get('t_due') or 0, e.get('x_due') or 0, e.get('y_due') or 0, 0]])
        kill = t['t_act'] + ((t['hits'] - 1) * C['PULL_GAP'] if t['how'] == 'shoot' else 0.0)
        t0 = t['w']['t_visible']
        t1 = min(kill, t['w']['t_gone'])
        due = t.get('t_due')
        t1_late = min(max(t1, due if due is not None else t1) + BODY['CLUMP_LATE'], t['w']['t_gone'])
        out.append({'id': t['id'], 'kind': t['kind'], 'etype': t.get('etype'), 'how': t['how'], 'hits': t['hits'],
                    't0': float(t0), 't1': float(t1), 't1_late': float(t1_late), 't_act': float(t['t_act']),
                    'fire': t.get('fire'), 'p': p})
    return out


def _runs(mask):
    """Longest run of True in a boolean array, and the index where it starts."""
    best, start, cur, cs = 0, 0, 0, 0
    for i, v in enumerate(mask):
        if v:
            if cur == 0:
                cs = i
            cur += 1
            if cur > best:
                best, start = cur, cs
        else:
            cur = 0
    return best, start


def clumps(chart, res, tracks=None):
    B = BODY
    tr = [dict(x, t1=x['t1_late']) for x in (tracks or body_tracks(chart, res)) if x['kind'] != 'bomb']
    tr = [x for x in tr if x['t1'] - x['t0'] >= B['CLUMP_MIN_S']]
    tr.sort(key=lambda x: x['t0'])
    pairs = []
    for i, a in enumerate(tr):
        for b in tr[i + 1:]:
            if b['t0'] >= a['t1']:
                break
            lo, hi = max(a['t0'], b['t0']), min(a['t1'], b['t1'])
            if hi - lo < B['CLUMP_MIN_S']:
                continue
            ts = np.arange(lo, hi, B['CLUMP_DT'])
            xa, ya, za = a['p'].at(ts)
            xb, yb, zb = b['p'].at(ts)
            dx, dz, dy = np.abs(xa - xb), np.abs(za - zb), np.abs(ya - yb)
            m = (dx < B['CLUMP_LAT']) & (dz < B['CLUMP_DEPTH']) & (dy < B['CLUMP_DY']) & \
                (np.minimum(za, zb) - C['SPEED'] * ts > 0)
            n, s = _runs(m)
            if n * B['CLUMP_DT'] >= B['CLUMP_MIN_S']:
                sep = np.hypot(dx, dz)[s:s + n]
                pairs.append({'ids': (a['id'], b['id']), 't': float(ts[s]), 'dur': round(n * B['CLUMP_DT'], 2),
                              'min_sep': round(float(sep.min()), 2),
                              'x': round(float(xa[s]), 2), 'ahead': round(float(za[s] - C['SPEED'] * ts[s]), 1)})
    # group pairs that share a body and overlap in time into one clump
    groups = []
    for pr in sorted(pairs, key=lambda p: p['t']):
        hit = None
        for g in groups:
            if (set(pr['ids']) & g['ids']) and pr['t'] <= g['t_end'] + 0.1:
                hit = g
                break
        if hit is None:
            groups.append({'ids': set(pr['ids']), 't': pr['t'], 't_end': pr['t'] + pr['dur'], 'pairs': [pr]})
        else:
            hit['ids'] |= set(pr['ids'])
            hit['t_end'] = max(hit['t_end'], pr['t'] + pr['dur'])
            hit['pairs'].append(pr)
    grid = Grid(chart)
    out = []
    for g in groups:
        out.append({'t': round(g['t'], 2), 'at': grid.label(g['t']), 'bar': grid.pos(g['t'])[0], 'n': len(g['ids']),
                    'ids': sorted(g['ids']), 'dur': round(g['t_end'] - g['t'], 2),
                    'min_sep': min(p['min_sep'] for p in g['pairs']), 'x': g['pairs'][0]['x'],
                    'ahead': g['pairs'][0]['ahead']})
    return out


def storms(chart, res, tracks=None):
    B = BODY
    tr = tracks or body_tracks(chart, res)
    ts_tr = res.get('trace') or {}
    hx = np.array(ts_tr.get('x') or [0.0])
    hy = np.array(ts_tr.get('y') or [0.0])
    hdt = ts_tr.get('dt') or 0.05
    armed = []
    for x in tr:
        if x['how'] != 'shoot' or x['fire'] is None or x['kind'] == 'guard':
            continue
        f = float(x['fire'])
        if x['t1'] < f - B['STORM_LIVE']:
            continue                                      # dealt with well before it fires: no threat
        rx, ry, ra = x['p'].rel(np.array([f]))
        i = min(max(int(f / hdt), 0), len(hx) - 1)
        d = max(float(ra[0]), 0.3)
        yaw = math.degrees(math.atan2(float(rx[0]) - float(hx[i]), d))
        pit = math.degrees(math.atan2(float(ry[0]) + 1.2 - (C['EYE'] + float(hy[i])), d))
        armed.append({'id': x['id'], 'fire': f, 'yaw': yaw, 'pit': pit, 'hits': x['hits'], 't0': x['t0'], \
            't1': x['t1']})
    armed.sort(key=lambda a: a['fire'])
    body_t = np.array(sorted(e['t'] for e in res['score'] if e['type'] in ('gate', 'squat', 'bow') or
                             (e['type'] in ('lean', 'reach-lean') and e.get('m', 0) >= 0.12)))
    cands = []
    for i, a in enumerate(armed):
        win = [b for b in armed[i:] if b['fire'] - a['fire'] <= B['STORM_WIN']]
        if len(win) < B['STORM_MIN']:
            continue
        best = []
        for c in win:
            sub = [b for b in win if math.hypot(b['yaw'] - c['yaw'], b['pit'] - c['pit']) <= B['STORM_CONE'] / 2]
            if len(sub) >= B['STORM_MIN'] and max(b['t0'] for b in sub) < min(b['t1'] for b in sub) \
                    and len(sub) > len(best):
                best = sub
        if len(best) < B['STORM_MIN']:
            continue
        t0 = min(b['fire'] for b in best)
        t1 = max(b['fire'] for b in best)
        if len(body_t) and ((body_t >= t0 - B['STORM_DODGE_PAD']) & (body_t <= t1 + B['STORM_DODGE_PAD'])).any():
            continue
        cands.append({'ids': set(b['id'] for b in best), 't0': t0, 't1': t1, 'members': best})
    grid = Grid(chart)
    out = []
    for c in cands:
        if out and (c['ids'] & out[-1]['_ids'] or c['t0'] <= out[-1]['_t1'] + 0.5):
            o = out[-1]
            o['_ids'] |= c['ids']
            o['_t1'] = max(o['_t1'], c['t1'])
            o['_m'].update({m['id']: m for m in c['members']})
            continue
        out.append({'_ids': set(c['ids']), '_t0': c['t0'], '_t1': c['t1'], '_m': {m['id']: m for m in c['members']}})
    res_out = []
    for o in out:
        ms = list(o['_m'].values())
        yw = [m['yaw'] for m in ms]
        pt = [m['pit'] for m in ms]
        res_out.append({'t': round(o['_t0'], 2), 'at': grid.label(o['_t0']), 'bar': grid.pos(o['_t0'])[0],
                        'n': len(ms), 'pulls': sum(m['hits'] for m in ms), 'ids': sorted(o['_ids']),
                        'span_s': round(o['_t1'] - o['_t0'], 2), 'yaw_mean': round(float(np.mean(yw)), 1),
                        'yaw_spread': round(max(yw) - min(yw), 1), 'pitch_spread': round(max(pt) - min(pt), 1)})
    return res_out


def hand_demand(chart, res):
    """Busy share of the one gun hand in a sliding window (one entry per DEMAND_STEP)."""
    B = BODY
    iv = []
    for e in res['score']:
        if e['type'] == 'shot':
            sw = C['AIM_SETTLE'] + (e.get('aim_travel') or 0) / C['AIM_SPEED']
            iv.append((e['t'] - sw, e['t'] + (e['hits'] - 1) * C['PULL_GAP'], e['hits']))
        elif e['type'] in ('punch', 'strike'):
            iv.append((e['t'] - B['PUNCH_BUSY'], e['t'], 0))
    if not iv:
        return {'max': 0.0, 'p95': 0.0, 'over': [], 'series_t': np.zeros(0), 'series': np.zeros(0), 'max_pulls_2s': 0}
    a = np.array(iv)
    t_end = float(a[:, 1].max()) + 1
    starts = np.arange(max(0.0, float(a[:, 0].min()) - 0.5), t_end, B['DEMAND_STEP'])
    W = B['DEMAND_WIN']
    busy = np.zeros(len(starts))
    for s0, s1, _ in iv:
        busy += np.clip(np.minimum(starts + W, s1) - np.maximum(starts, s0), 0, None)
    share = busy / W
    pt = np.array([e['t'] for e in res['score'] if e['type'] == 'shot'])
    ph = np.array([e['hits'] for e in res['score'] if e['type'] == 'shot'])
    mp2 = 0
    if len(pt):
        for t in pt:
            mp2 = max(mp2, int(ph[(pt >= t) & (pt < t + 2.0)].sum()))
    grid = Grid(chart)
    over = []
    k = 0
    while k < len(share):
        if share[k] > B['DEMAND_MAX']:
            j = k
            while j < len(share) and share[j] > B['DEMAND_MAX']:
                j += 1
            pk = int(k + np.argmax(share[k:j]))
            over.append({'t': round(float(starts[pk]), 2), 'at': grid.label(float(starts[pk])),
                         'bar': grid.pos(float(starts[pk]))[0], 'share': round(float(share[pk]), 2)})
            k = j
        else:
            k += 1
    return {'max': round(float(share.max()), 3), 'p95': round(float(np.percentile(share, 95)), 3), 'over': over,
            'series_t': starts, 'series': share, 'max_pulls_2s': mp2}


def analyse_bodies(chart, res=None):
    """CLUMP, STORM and DEMAND for a pack chart; res is analyse(chart) (computed if not given). Flags use the same
    record shape as find_flags (kind, t, at, words)."""
    if res is None:
        res = analyse(chart)
    tr = body_tracks(chart, res)
    cl = clumps(chart, res, tr)
    st = storms(chart, res, tr)
    dm = hand_demand(chart, res)
    F = []
    for c in cl:
        F.append({'kind': 'CLUMP3' if c['n'] >= 3 else 'CLUMP', 't': c['t'], 'at': c['at'], 'bar': c['bar'],
                  'words': \
                      '%d enemy bodies within %.1f m of each other for %.1f s (%.1f m to the %s, %.0f m ahead): they '
                           'clip into each other' % (c['n'], c['min_sep'], c['dur'], abs(c['x']),
                                                     'left' if c['x'] < 0 else 'right', c['ahead']), 'ids': c['ids']})
    for s in st:
        F.append({'kind': 'STORM', 't': s['t'], 'at': s['at'], 'bar': s['bar'],
                  'words': \
                      '%d armed enemies fire within %.1f s from one %.0f-degree cone (%d pulls) with no dodge: dump '
                           'the magazine' % (s['n'], s['span_s'], max(s['yaw_spread'], 1), s['pulls']), \
                               'ids': s['ids']})
    for o in dm['over']:
        F.append({'kind': 'DEMAND', 't': o['t'], 'at': o['at'], 'bar': o['bar'],
                  'words': 'the gun hand is asked for %.0f%% of a second: more than one hand can do' % (100 * \
                      o['share'])})
    F.sort(key=lambda f: f['t'])
    dm_out = {k: v for k, v in dm.items() if k not in ('series_t', 'series')}
    return {'clumps': cl, 'storms': st, 'demand': dm_out, 'flags': F, '_demand_series': (dm['series_t'], dm['series'])}


def compare_pull_gaps(chart, fast=0.12, slow=0.25):
    """Report new flags and targets whose gun-hand timing becomes late at the slower gap."""
    a = analyse(chart, fast)
    b = analyse(chart, slow)
    old_flags = {(f['kind'], f.get('id'), f['t']) for f in a['flags']}
    flags = [f for f in b['flags'] if (f['kind'], f.get('id'), f['t']) not in old_flags]
    old = {t['id']: t for t in a['targets']}
    targets = []
    for index, target in enumerate(b['targets']):
        before = old[target['id']]
        # A negative hand slack means the gun cannot settle by the chosen action time.
        prior = [t for t in b['targets'][:index] if t['how'] == 'shoot' and t['hand'] == target['hand']]
        available = target['t_due'] - prior[-1]['t_due'] if prior and target['t_due'] is not None else None
        tight_armour = (target['how'] == 'shoot' and available is not None and
                        (target['hits'] - 1) * fast <= available < (target['hits'] - 1) * slow)
        if tight_armour:
            targets.append({'id': target['id'], 'fast': before, 'slow': target,
                            'reason': 'pulls cannot fit between the previous shot and due time'})
        elif target.get('aim_slack', 0) < 0 <= before.get('aim_slack', 0):
            targets.append({'id': target['id'], 'fast': before, 'slow': target})
        elif target['how'] == 'shoot' and before['how'] == 'shoot':
            fast_finish = before['t_act'] + (before['hits'] - 1) * fast
            slow_finish = target['t_act'] + (target['hits'] - 1) * slow
            if fast_finish <= before['t_due'] < slow_finish:
                targets.append({'id': target['id'], 'fast': before, 'slow': target})
    return {'fast': fast, 'slow': slow, 'flags': flags, 'targets': targets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('chart')
    parser.add_argument('--json')
    parser.add_argument('--strip')
    parser.add_argument('--song-map', help='song map JSON from hear map')
    parser.add_argument('--from', dest='lo', type=int)
    parser.add_argument('--to', dest='hi', type=int)
    parser.add_argument('--pull-gap', type=float)
    parser.add_argument('--compare-gaps', action='store_true')
    parser.add_argument('--legacy', action='store_true',
                        help='Use the timing assumed before the headset measurements (pull gap 0.12 s, aim 0.10 s + '
                             'angle/300): reproduces the earlier outputs exactly.')
    args = parser.parse_args()
    if args.legacy:
        set_profile('legacy')
    from gunkata.hear.song_map import load_map
    music = load_map(args.song_map) if args.song_map else None
    chart = load(args.chart, music=music)
    res = analyse(chart, args.pull_gap)
    if args.compare_gaps:
        res['pull_gap_comparison'] = compare_pull_gaps(chart)
    if args.json:
        Path(args.json).write_text(json.dumps(res, separators=(',', ':'), default=lambda value: value.item()))
    txt = strip_text(res, Grid(chart), args.lo, args.hi)
    if args.strip:
        Path(args.strip).write_text(txt + '\n')
    else:
        print(txt)
        print('\nflags:')
        for f in res['flags']:
            print('  %s %-24s %s' % (f['at'], f['kind'], f['words']))
    if args.compare_gaps:
        print(json.dumps(res['pull_gap_comparison'], indent=2, default=lambda value: value.item()))


if __name__ == '__main__':
    main()
