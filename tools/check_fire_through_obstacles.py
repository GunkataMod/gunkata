#!/usr/bin/env python3
"""Do the game's obstacle colliders stop the player's shots? The line from the gun to each shot target, every 0.1 s
of his shootable window, tested against every pillar and bar collider present at that moment, whether or not the
prop over it has arrived yet.

    python3 tools/check_fire_through_obstacles.py "local-scenes/Name.zip" [--all] [--final 95]

Found in a headset (Derezzed take 22, a playtest), where the player died twice: "I can't shoot through to where
they're going to be ... because they're going to land there, it automatically blocks the shots". The game's obstacle
stands in the lane from far off unless it is written as rising (Rocks and Hidden sets bury a rising one 4.5 m down
until the last 0.4 s for a pillar, 0.2 s for a bar), so a prop that drops in later leaves an invisible collider where
the player aims. tools/check_line_of_fire.py leaves obstacles out on purpose (a shot into a pillar the player sees is
his choice); this check counts them, seen or not.

The gun follows the dodging player of the desk tools (Scene.player: half a metre away from each post, under each
bar): 0.25 m right of the eye and 0.35 m below it. The shootable window runs from when the man can first be seen to
0.3 s after he is due; punch targets (under 2 m ahead when due) are left out. A line is BLOCKED when it passes
through a collider box (a box round the gun itself is the post he is passing, not counted). MUST FIX: blocked at his due time, or for 0.3 s or more of the 0.9 s he is shot in (0.6 s before his
due time to 0.3 s after it). WARN: any other blocked sample (a post he is seen past before he is shot, a bar he is seen under).

--final START also lists, from START to the end, each shot target's aim step: the angle from the previous shot
target's direction (or from straight ahead when a dodge came between), seen from the dodging pose at his due time.
REACH if over 35 degrees or more than 40 degrees off straight ahead. Exit status 1 while any MUST FIX or REACH is.
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))

SPEED = 3.0
EYE = 1.65
GUN = (.25, -.35)
BODY_UP = .9
STEP = .1
AFTER = .3
LAST = .6
STEP_LIMIT, AHEAD_LIMIT = 35.0, 40.0


def colliders(scene):
    """[(lo, hi, from_time, contact, label)] for every obstacle collider."""
    from preview_scene import Scene
    rises = scene.level.get('obstacleSet') in ('Rocks', 'Hidden')
    out = []
    for row in scene.beat_data:
        c = float(row['time'])
        z = c * SPEED + .5
        for o, rising in [(o, False) for o in row['obstacles']] + [(o, True) for o in row.get('dynamicObstacles', ())]:
            start = c - (.4 if o['type'] == 'Sidestep' else .2) if rising and rises else -1e9
            label = o['type'] + ('/' + o['placement'] if 'placement' in o else '') + (' rising' if rising else '')
            for lo, hi in Scene.collider_boxes(o, z):
                out.append((np.asarray(lo, float), np.asarray(hi, float), start, c, label))
    return out


def _segment_hits_box(a, b, lo, hi):
    d = b - a
    t0, t1 = 0.0, 1.0
    for k in range(3):
        if abs(d[k]) < 1e-12:
            if a[k] < lo[k] or a[k] > hi[k]:
                return False
            continue
        u0, u1 = (lo[k] - a[k]) / d[k], (hi[k] - a[k]) / d[k]
        if u0 > u1:
            u0, u1 = u1, u0
        t0, t1 = max(t0, u0), min(t1, u1)
        if t0 > t1:
            return False
    return t0 < 1 - 1e-4 and t1 > 1e-4


def gun_at(scene, t):
    lean, eye_y = scene.player(t, EYE)
    return np.array((lean + GUN[0], eye_y + GUN[1], t * SPEED)), lean, eye_y


def blocker(boxes, gun, body, t):
    for lo, hi, start, contact, label in boxes:
        if t < start or hi[2] < gun[2] or lo[2] > body[2]:
            continue
        if (lo - .05 <= gun).all() and (gun <= hi + .05).all():
            continue        # the desk pose's gun inside the post he is passing: he is dodging it, not shooting past it
        if _segment_hits_box(gun, body, lo, hi):
            return f'{label} {contact:.2f}s'
    return None


def check(scene, events, boxes):
    from gunkata.body.pack import pos
    rows = []
    for e in events:
        if e.get('kind') in ('obstacle', 'guard') or e['ahead_due'] < 2.0:
            continue
        t0, due = e.get('t_visible', e['t_due']), e['t_due']
        t1 = due + AFTER
        samples, bad, hits, late, at_due = 0, 0, set(), 0, False
        t = t0
        while t <= t1 + 1e-6:
            x, y, z = pos(e['path'], min(t, due))
            gun, _, _ = gun_at(scene, t)
            body = np.array((x, y + BODY_UP, z))
            hit = blocker(boxes, gun, body, t) if z - gun[2] > .5 else None
            samples += 1
            if hit:
                bad += 1
                hits.add(hit)
                if due - LAST - 1e-6 <= t:
                    late += 1
                if abs(t - due) < STEP / 2 + 1e-6:
                    at_due = True
            t += STEP
        verdict = 'MUST FIX' if at_due or late >= 3 else 'WARN' if bad else 'ok'
        rows.append({'id': e['id'], 't_due': e['t_due'], 'x': e['x_due'], 'y': e['y_due'], 'ahead': e['ahead_due'],
                     'samples': samples, 'blocked': bad, 'late': late, 'by': sorted(hits), 'verdict': verdict})
    return rows


def reach(scene, events, start, obstacle_times):
    from gunkata.body.pack import pos
    shots = sorted((e for e in events if e.get('kind') not in ('obstacle', 'guard') and e['t_due'] >= start
                    and e['ahead_due'] >= 2.0),
                   key=lambda e: e['t_due'])
    out, previous = [], None
    for e in shots:
        due = e['t_due']
        gun, lean, eye_y = gun_at(scene, due)
        x, y, z = pos(e['path'], due)
        d = np.array((x, y + BODY_UP, z)) - gun
        az = math.degrees(math.atan2(d[0], d[2]))
        el = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
        dodge_between = previous is None or any(previous[0] < c < due for c in obstacle_times)
        ref = (0.0, 0.0) if dodge_between else previous[1:]
        step = math.hypot(az - ref[0], el - ref[1])
        off = math.hypot(az, el)
        verdict = 'REACH' if step > STEP_LIMIT or off > AHEAD_LIMIT else 'ok'
        out.append({'t_due': due, 'x': x, 'y': y, 'ahead': z - gun[2], 'az': az, 'el': el, 'step': step,
                    'from': 'ahead' if dodge_between else f'{previous[0]:.2f}s', 'verdict': verdict})
        previous = (due, az, el)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zip')
    ap.add_argument('--all', action='store_true', help='list every shot target, not only those blocked')
    ap.add_argument('--final', type=float, default=None, help='aim-step report from this time to the end')
    a = ap.parse_args(argv)
    from preview_scene import Scene
    from gunkata.body.pack import from_zip
    scene = Scene(a.zip, encounters=True)
    boxes = colliders(scene)
    events = from_zip(a.zip)['events']
    rows = check(scene, events, boxes)
    must = [r for r in rows if r['verdict'] == 'MUST FIX']
    warn = [r for r in rows if r['verdict'] == 'WARN']
    print(f'{len(rows)} shot targets, {len(boxes)} obstacle collider boxes (obstacle set {scene.level.get("obstacleSet")})')
    for r in rows:
        if a.all or r['verdict'] != 'ok':
            print(f"  {r['verdict']:8s} {r['t_due']:8.2f}s  x {r['x']:+5.1f}  y {r['y']:+5.1f}  {r['ahead']:5.1f} m ahead  "
                  f"blocked {r['blocked']}/{r['samples']} ({r['late']} when shot)  by {'; '.join(r['by'][:3])}")
    print(f'MUST FIX {len(must)}, WARN {len(warn)}')
    bad_reach = []
    if a.final is not None:
        times = sorted({contact for _, _, _, contact, _ in boxes})
        print(f'\nAim steps from {a.final:.1f} s (from the dodging pose at each due time; limit {STEP_LIMIT:.0f} deg step, '
              f'{AHEAD_LIMIT:.0f} deg off ahead):')
        for r in reach(scene, events, a.final, times):
            print(f"  {r['verdict']:5s} {r['t_due']:8.2f}s  x {r['x']:+5.1f} y {r['y']:+4.1f} {r['ahead']:4.1f} m  "
                  f"az {r['az']:+5.1f} el {r['el']:+5.1f}  step {r['step']:4.1f} from {r['from']}")
            if r['verdict'] != 'ok':
                bad_reach.append(r)
        print(f'REACH {len(bad_reach)}')
    return 1 if must or bad_reach else 0


if __name__ == '__main__':
    sys.exit(main())
