"""Three detectors for a built level (faults a player found in the headset), desk measurement only.

    python3 -m gunkata.gates.fire ZIP [--json OUT.json]      exit status 1 if any fault

A  FIRES BEFORE SEEN   an enemy's first shot (from its sequence) comes while he is unseen from the upright head, or
                       after under 0.5 s of continuous sight (>= half his body points, glass and doors solid).
B  STOPS JUST OUT OF REACH AND FIRES
                       a firing non-guard enemy stands still (< 0.5 m/s) 1.2-5.0 m from the head in the second after
                       max(stop, due), and fires there (FIRES) or still has shots to come (ARMED). Punch targets
                       (|x| <= 0.6, 0.6-1.4 m ahead on the due beat) are exempt. Also: pop-ins that appear within 5 m
                       and fire.
C  STACKED ON ONE SIGHT LINE
                       two enemies due within 0.6 s, seen from the upright head at the first one's due time: under 6 deg
                       apart (overlap), or the same bearing (yaw within 6 deg) at different depth or height (in front /
                       on top).

Read-only: the ZIP, the repo's tools (imported, never edited), the eyes instrument. Writes only --json if asked.
"""
import argparse, json, math, sys, zipfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO / 'tools') not in sys.path:
    sys.path.insert(0, str(REPO / 'tools'))
from tools import check_paths as CPth          # noqa: E402  (read only)
from tools.check_sightlines import identity   # noqa: E402
from tools.target_pose import target_position  # noqa: E402
from gunkata.body import eyes as E             # noqa: E402

SPEED = 3.0
EYE = 1.65
DT = 0.05
FIRES = ('EnemyActionFire', 'EnemyActionAimAndFire')
AIM_Y = {'humanoid': 1.2, 'heavy': 1.35, 'bomb': 0.0, 'rider': 1.4}
# rule thresholds
A_SEEN = 0.5          # s of continuous sight before the first shot
A_HALF = 0.5          # share of body points
REZ = 0.15            # s after spawning before a figure counts as seen (spawn-in; calibrated on the owner's genesis report)
REACT = 0.25          # s from first sight to the earliest honest shot (eyes.REACT)
B_SPEED = 0.5         # m/s: standing still
B_NEAR, B_FAR = 1.2, 5.0
C_DT, C_DEG = 0.6, 6.0


def head(t):
    return np.array([0.0, EYE, SPEED * t])


# ------------------------------------------------------------------------------------------------ enemies
def fire_offsets(zip_path):
    """{sequence: [seconds after spawn of each Fire]} from the level's own .pw_seq, on the running clock that
    check_paths uses for movement (each action starts when the one before has run its Duration)."""
    with zipfile.ZipFile(zip_path) as z:
        level = json.loads(z.read('level.pw'))
        recs = json.loads(z.read(level['sequenceDictionary']))['sequences']
    out = {}
    for s in recs:
        clock, fs = 0.0, []
        for a in s.get('enemySequence', ()):
            if a['enemyAction'] in FIRES:
                fs.append(round(clock, 3))
            clock += float(a.get('properties', {}).get('Duration', 0) or 0)
        out[s['name']] = fs
    return out


class Foe:
    def __init__(self, i, target, cue, path, fires, tempo, grid):
        self.i, self.target, self.cue = i, target, cue
        self.etype = target['enemyType']
        self.seq = target['enemySequence']
        self.foot, self.facing = target_position(target, cue)
        self.path = path
        self.lead = path.lead if path else 0.0
        self.spawn = cue - self.lead
        self.who = identity(target, cue, tempo)
        self.due = max(cue, self.who['written'])
        self.fires = [self.spawn + f for f in fires]
        self.shape = E.shape_of(self.etype)
        self.grid = grid
        self.despawn = (self.spawn + path.despawn) if (path and path.despawn is not None) else None
        self.move_end = self.spawn + (path.motion_end if path else 0.0)

    def pos(self, t):
        if not self.path:
            return self.foot.copy()
        local = self.path.at(max(t, self.spawn) - self.spawn) - self.path.at(self.lead)
        return self.foot + self.facing @ local

    def aim(self, t):
        return self.pos(t) + np.array([0, AIM_Y[self.shape], 0])

    def label(self, t=None):
        w = self.who
        bar = CPth.bar_of(t if t is not None else self.due, self.grid)
        return f"{w['token']} {self.etype} {self.seq}" + (f" [{bar}]" if bar else '')


def load(zip_path, world):
    sc = world.scene
    paths = CPth.read_paths(zip_path)
    fo = fire_offsets(zip_path)
    with zipfile.ZipFile(zip_path) as z:
        tempo = float(json.loads(z.read('level.pw'))['tempo'])
    grid = CPth.tempo_grid(zip_path)
    foes = []
    for group in sc.beat_data:
        cue = float(group['time'])
        for target in group['targets']:
            seq = target['enemySequence']
            foes.append(Foe(len(foes), target, cue, paths.get(seq), fo.get(seq, []), tempo, grid))
    return foes, grid


def dense_path(f, t0, t1):
    ts = np.arange(t0, t1 + 1e-6, DT)
    return [[float(t), *map(float, f.pos(t))] for t in ts]


def is_guard(f):
    return f.etype == 'Shield'


def shots_alive(f):
    """Fire times while he is alive on a perfect run: up to his due beat (+0.15 s), before any despawn."""
    end = f.due + 0.15
    if f.despawn is not None:
        end = min(end, f.despawn)
    return [t for t in f.fires if t <= end + 1e-6]


# ------------------------------------------------------------------------------------------------ A
def rule_a(world, foes):
    jobs, meta = [], {}
    for f in foes:
        if not f.fires:
            continue
        tf = min(f.fires)
        t0 = max(f.spawn, tf - 4.0)
        jobs.append((f.i, dense_path(f, f.spawn, max(tf, f.due) + .1), f.shape, t0, tf))
        meta[f.i] = (f, tf, t0)
    out_s = E._sample(world, jobs, None, variants=False) if jobs else {}
    faults, notes = [], []
    for i, (f, tf, t0) in meta.items():
        d = out_s[i]
        rows = d['rows']
        fr = d['f_visg']            # glass opaque: eyes, glass, doors and scenery all solid
        if not len(rows):
            continue
        ts = np.array([r[0] for r in rows])
        ok = (fr >= A_HALF) & (ts >= f.spawn + REZ - 1e-6)
        # continuous sight ending at the shot (samples run from t0 to the shot, DT apart)
        k = len(rows) - 1
        j = k
        while j >= 0 and ok[j]:
            j -= 1
        seen_s = 0.0 if j == k else float(tf - ts[j + 1])
        first_seen = next((float(ts[q]) for q in range(len(ts)) if ok[q]), None)
        if first_seen is None:          # not seen before the shot: look on to the due beat for when he is
            first_seen = None
        t_kill = max(f.due, (first_seen if first_seen is not None else tf) + REACT)
        blk = [b for b in d['block'][k] if b]
        ahead = rows[k][1]
        foot = f.pos(tf)
        dist = float(np.linalg.norm(f.aim(tf) - head(tf)))
        hid = not ok[k]
        rec = {'seq': f.seq, 'etype': f.etype, 't_fire': round(tf, 2), 'due': round(f.due, 2), 'spawn': round(f.spawn, 2), 'who': f.label(tf),
               'x': round(float(foot[0]), 2), 'y': round(float(foot[1]), 2), 'ahead': round(float(foot[2] - SPEED * tf), 2),
               'dist': round(dist, 1), 'seen_s': round(seen_s, 2), 'frac_at_fire': round(float(fr[k]), 2),
               'after_spawn': round(tf - f.spawn, 2),
               'first_seen': None if first_seen is None else round(first_seen, 2),
               'blocker': sorted(set(blk))[:3], 'before_kill': tf <= t_kill + 0.15, 'kill': round(t_kill, 2),
               'in_fog': bool(ahead <= E.FOG)}
        if seen_s < A_SEEN:
            first_ok = next((q for q in range(len(ts)) if ts[q] >= f.spawn + REZ - 1e-6), None)
            if hid and tf - f.spawn >= REZ:
                why = 'HIDDEN at his first shot' + (' (seen earlier, then lost)' if ok.any() else '')
                rec['sub'] = 'hidden'
            elif hid or (first_ok is not None and j + 1 <= first_ok and t0 <= f.spawn + 1e-6):
                why, rec['sub'] = f'fires {tf - f.spawn:.2f}s after he appears (in view from his first moment)', 'pops and fires'
            else:
                why, rec['sub'] = f'comes out from cover only {seen_s:.2f}s before his first shot', 'emerges late'
            if rec['first_seen'] is None:
                why += '; never seen before it'
            if rec['blocker']:
                why += '; blocked by ' + ', '.join(rec['blocker'])
            if not rec['in_fog']:
                why += '; beyond the haze (>26 m)'
            rec['why'] = why
            (faults if rec['before_kill'] else notes).append(rec)
    faults.sort(key=lambda r: r['t_fire']); notes.sort(key=lambda r: r['t_fire'])
    return faults, notes


# ------------------------------------------------------------------------------------------------ B
def rule_b(foes):
    faults, popins = [], []
    for f in foes:
        if not f.fires or is_guard(f):
            continue
        p_due = f.pos(f.due)
        ah_due = p_due[2] - SPEED * f.due
        punch = abs(p_due[0]) <= 0.6 and 0.6 <= ah_due <= 1.4
        # pop-ins appearing within 5 m that fire
        moves = bool(f.path and f.path.length >= 0.3)
        if f.seq.startswith('BeatSpawn') or not moves:
            d0 = float(np.linalg.norm(f.aim(f.spawn) - head(f.spawn)))
            if d0 < B_FAR and not punch:
                popins.append({'t': round(f.spawn, 2), 'due': round(f.due, 2), 'who': f.label(f.spawn), 'dist_at_appear': round(d0, 1),
                               'x': round(float(f.pos(f.spawn)[0]), 2), 'ahead': round(float(f.pos(f.spawn)[2] - SPEED * f.spawn), 2),
                               'first_fire_after_appear': round(min(f.fires) - f.spawn, 2)})
        if punch:
            continue
        t_ref = max(f.move_end if moves else f.spawn, f.due)
        zone = []
        for t in np.arange(t_ref, t_ref + 1.0 + 1e-6, DT):
            if f.despawn is not None and t > f.despawn:
                break
            v = float(np.linalg.norm(f.pos(t + DT / 2) - f.pos(t - DT / 2)) / DT)
            d = float(np.linalg.norm(f.aim(t) - head(t)))
            if v < B_SPEED and B_NEAR <= d <= B_FAR:
                zone.append((float(t), d))
        if not zone:
            continue
        z0, z1 = zone[0][0], zone[-1][0]
        fires_there = [t for t in f.fires if z0 - DT <= t <= z1 + DT]
        armed = [t for t in f.fires if t >= z0 - DT]
        if not armed:
            continue
        p = f.pos(t_ref)
        d_ref = float(np.linalg.norm(f.aim(t_ref) - head(t_ref)))
        if d_ref >= 6.0:
            continue                    # standing 6 m or more away when he stops or is due
        stopped = 'stops' if moves and f.move_end >= f.due - 1e-6 and f.move_end > f.spawn + .05 else 'due'
        arrival = 'runs in' if moves and not f.seq.startswith('BeatSpawn') else ('pop-in runner' if moves else 'pop-in/stands')
        faults.append({'seq': f.seq, 'etype': f.etype, 't': round(t_ref, 2), 'due': round(f.due, 2), 'who': f.label(t_ref), 'arrival': arrival, 'ref': stopped,
                       'x': round(float(p[0]), 2), 'y': round(float(p[1]), 2), 'ahead': round(float(p[2] - SPEED * t_ref), 2),
                       'dist': round(d_ref, 1), 'zone_s': [round(z0, 2), round(z1, 2)], 'min_dist': round(min(d for _, d in zone), 1),
                       'fires': [round(t, 2) for t in fires_there], 'kind': 'FIRES' if fires_there else 'ARMED',
                       'next_fire': round(min(armed), 2), 'fires_before_due': any(t <= f.due + .15 for t in f.fires)})
    faults.sort(key=lambda r: r['t']); popins.sort(key=lambda r: r['t'])
    return faults, popins


# ------------------------------------------------------------------------------------------------ C
def bearing(v):
    yaw = math.degrees(math.atan2(v[0], v[2]))
    pitch = math.degrees(math.atan2(v[1], math.hypot(v[0], v[2])))
    return yaw, pitch


def rule_c(foes):
    fs = sorted([f for f in foes], key=lambda f: f.due)
    faults = []
    for a_i, a in enumerate(fs):
        for b in fs[a_i + 1:]:
            if b.due - a.due > C_DT:
                break
            if is_guard(a) and is_guard(b):
                continue                # a file of shield guards is punched one after the other at contact
            t = max(a.due, b.spawn, a.spawn)
            if a.despawn is not None and t > a.despawn:
                continue
            h = head(t)
            va, vb = a.aim(t) - h, b.aim(t) - h
            if va[2] < 0.3 or vb[2] < 0.3:
                continue
            ya, pa = bearing(va); yb, pb = bearing(vb)
            cosang = float(np.dot(va, vb) / np.linalg.norm(va) / np.linalg.norm(vb))
            ang = math.degrees(math.acos(max(-1, min(1, cosang))))
            dyaw = abs(ya - yb)
            ddist = abs(float(np.linalg.norm(va) - np.linalg.norm(vb)))
            dh = abs(float(va[1] - vb[1]))
            kind = None
            if ang < C_DEG:
                kind = 'overlap' if ddist < 1.0 else 'in front (overlap)'
            elif dyaw < C_DEG and ddist >= 1.0:
                kind = 'in front' if dh < 1.0 else 'on top / in front'
            elif dyaw < C_DEG and dh >= 1.0:
                kind = 'on top'
            if not kind:
                continue
            pa_, pb_ = a.pos(t), b.pos(t)
            faults.append({'t': round(a.due, 2), 't2': round(b.due, 2), 'kind': kind, 'ang': round(ang, 1), 'dyaw': round(dyaw, 1),
                           'dpitch': round(abs(pa - pb), 1), 'ddist': round(ddist, 1), 'dh': round(dh, 1),
                           'a': a.label(a.due), 'b': b.label(b.due),
                           'pa': [round(float(pa_[0]), 1), round(float(pa_[1]), 1), round(float(pa_[2] - SPEED * t), 1)],
                           'pb': [round(float(pb_[0]), 1), round(float(pb_[1]), 1), round(float(pb_[2] - SPEED * t), 1)]})
    return faults


# ------------------------------------------------------------------------------------------------ main
def run(zip_path):
    world = E.World(str(zip_path))
    foes, grid = load(str(zip_path), world)
    a, a_late = rule_a(world, foes)
    b, pops = rule_b(foes)
    c = rule_c(foes)
    return {'zip': str(zip_path), 'enemies': len(foes), 'firing': sum(bool(f.fires) for f in foes),
            'A': a, 'A_after_due': a_late, 'B': b, 'B_popins_within_5m': pops, 'C': c}


def bar(t, grid):
    return CPth.bar_of(t, grid)


def print_report(r):
    print(f"{r['zip']}: {r['enemies']} enemies, {r['firing']} with shots in their sequence")
    print(f"\nA  FIRES BEFORE SEEN: {len(r['A'])}  (first shot before the earliest honest kill; glass and doors solid)")
    for x in r['A']:
        print(f"  {x['t_fire']:7.2f}s  {x['who']}  due {x['due']:.2f}  at x {x['x']:+.1f} y {x['y']:.1f} ahead {x['ahead']:.1f} ({x['dist']} m): {x['why']}")
    print(f"   (also {len(r['A_after_due'])} whose first shot comes after the earliest honest kill: a fault only if missed)")
    for x in r['A_after_due']:
        print(f"     {x['t_fire']:7.2f}s  {x['who']}  due {x['due']:.2f}: {x['why']}")
    print(f"\nB  STOPS JUST OUT OF REACH AND FIRES: {len(r['B'])}")
    for x in r['B']:
        print(f"  {x['t']:7.2f}s  {x['who']}  ({x['arrival']}, ref={x['ref']}) at x {x['x']:+.1f} y {x['y']:.1f} ahead {x['ahead']:.1f} = {x['dist']} m; "
              f"still in 1.2-5 m {x['zone_s'][0]:.2f}-{x['zone_s'][1]:.2f}s; {x['kind']} {x['fires'] or 'next shot %.2fs' % x['next_fire']}"
              + ('; fires before his due beat' if x['fires_before_due'] else ''))
    print(f"   pop-ins appearing within 5 m that fire: {len(r['B_popins_within_5m'])}")
    for x in r['B_popins_within_5m']:
        print(f"     {x['t']:7.2f}s  {x['who']}  appears {x['dist_at_appear']} m (x {x['x']:+.1f}, ahead {x['ahead']:.1f}); first shot {x['first_fire_after_appear']}s after")
    print(f"\nC  STACKED ON ONE SIGHT LINE: {len(r['C'])}")
    for x in r['C']:
        print(f"  {x['t']:7.2f}s/{x['t2']:.2f}s  {x['kind']}: {x['ang']} deg apart (yaw {x['dyaw']}, pitch {x['dpitch']}, depth {x['ddist']} m, height {x['dh']} m)  "
              f"{x['a']} @ {x['pa']}  |  {x['b']} @ {x['pb']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('zip')
    ap.add_argument('--json')
    args = ap.parse_args()
    r = run(args.zip)
    print_report(r)
    if args.json:
        json.dump(r, open(args.json, 'w'), indent=1, default=float)
    sys.exit(1 if (r['A'] or r['B'] or r['C']) else 0)


if __name__ == '__main__':
    main()
