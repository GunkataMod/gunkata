#!/usr/bin/env python3
"""Is any man to be shot hidden behind, or run through by, another enemy while he is in view?

    python3 tools/check_runner_blocks.py "local-scenes/Name.zip" [--step 0.05] [--all]

Found in a headset (Derezzed take 21, a playtest): "the shield guys that are running run through the people that I
have to shoot ... I can't really shoot the guy once he clips through him because he's running towards me blocking the
shot"; "the first couple shootable enemies are right on the diagonal line of these runners". His fix: move the men to
be shot inboard of the runners' line, or above or below it.

For each shot target (anything but a punch target: a shield guard, or an enemy whose run ends 2 m ahead or nearer),
every --step s from when he is first in view to his due time, from the enemy paths the game's sequences give
(gunkata.body.pack.from_zip): the sight line from the player's eye (x 0, 1.65 m up, moving 3 m/s) to his chest is tested
against the body of every other enemy alive then (in view and not yet due; a body is an upright cylinder, radius 0.35 m,
from his feet to 1.95 m above them; a shield guard 0.45 m for his shield; a four-hit 0.45 m and 2.3 m), and his own body against theirs (one runs through the
other when their feet come within 0.6 m at the same height).

--taken S (default 0.15 s) leaves out a punch target in the last S s before his own due as a blocker: he is at arm's
length and being punched (the swing itself), not a runner crossing the shot; those moments are listed as `behind the
punch` for reading. --taken 0 counts them too (strict).

MUST FIX when he is blocked at his due time, for 0.1 s or more in total, or run through at any moment.
Exit status 1 while any MUST FIX remains. --all lists the clean ones too.
"""
import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gunkata.body import pack  # noqa: E402

SPEED, EYE = 3.0, 1.65
CHEST = 1.05


def is_punch(e):
    return e['etype'] == 'Shield' or e['ahead_due'] <= 2.0


def body(e):
    if e['etype'] == 'ChuckNorris':
        return .45, 2.3
    return (.45, 1.95) if e['etype'] == 'Shield' else (.35, 1.95)     # a guard carries his shield in front of him


def _seg_vs_cylinder(a, b, c, r, y0, y1):
    """Does the segment a-b pass within r of the vertical axis through c (x, z) between heights y0 and y1?
    Sampled along the segment (fine enough at 0.1 m)."""
    n = max(2, int(math.dist(a, b) / .1))
    for i in range(1, n):            # the ends are the eye and the target himself
        f = i / n
        x = a[0] + (b[0] - a[0]) * f
        y = a[1] + (b[1] - a[1]) * f
        z = a[2] + (b[2] - a[2]) * f
        if y0 <= y <= y1 and math.hypot(x - c[0], z - c[1]) < r:
            return True
    return False


def alive(o, t):
    return o['t_appear'] - 1e-6 <= t <= o['t_due'] + 1e-6


def check(e, others, step=.05, taken=.15):
    t0, t1 = max(e['t_visible'], e['t_appear']), e['t_due']
    blocked, through, at_due, by, punched = 0, [], False, set(), 0
    n = max(1, int(round((t1 - t0) / step)))
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        px, py, pz = pack.pos(e['path'], t)
        eye = (0.0, EYE, SPEED * t)
        target = (px, py + CHEST, pz)
        hit = hidden_by_punch = False
        for o in others:
            if o is e or not alive(o, t):
                continue
            being_hit = is_punch(o) and o['t_due'] - t < taken
            ox, oy, oz = pack.pos(o['path'], t)
            r, h = body(o)
            if abs(oy - py) < 1.0 and math.hypot(ox - px, oz - pz) < .6:
                through.append((round(t, 2), o['id'], o['t_due']))
            if _seg_vs_cylinder(eye, target, (ox, oz), r, oy, oy + h):
                if being_hit:
                    hidden_by_punch = True
                    continue
                hit = True
                by.add((o['id'], o['etype'], o['t_due']))
        punched += hidden_by_punch and not hit
        if hit:
            blocked += 1
            if i == n:
                at_due = True
    return dict(id=e['id'], t=e['t_due'], x=e['x_due'], y=e['y_due'], ahead=e['ahead_due'], view=t1 - t0,
                blocked_s=round(blocked * (t1 - t0) / max(n, 1), 2), at_due=at_due, through=through,
                by=sorted(by, key=lambda b: b[2]), behind_punch_s=round(punched * (t1 - t0) / max(n, 1), 2))


def report(path, step=.05, taken=.15):
    events = [e for e in pack.from_zip(path)['events'] if 'path' in e]
    return [check(e, events, step, taken) for e in events if not is_punch(e)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('zip')
    ap.add_argument('--step', type=float, default=.05)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--taken', type=float, default=.15)
    a = ap.parse_args(argv)
    rows = report(a.zip, a.step, a.taken)
    bad = 0
    for r in rows:
        faults = []
        if r['at_due']:
            faults.append('blocked at due')
        if r['blocked_s'] >= .1 - 1e-6:
            faults.append(f'blocked {r["blocked_s"]:.2f} s of {r["view"]:.2f} s in view')
        if r['through']:
            t, oid, od = r['through'][0]
            faults.append(f'run through by {oid} (due {od:.2f}) at {t:.2f}')
        if faults:
            bad += 1
        if faults or a.all or r['behind_punch_s']:
            who = ', '.join(f'{i} {k} due {d:.2f}' for i, k, d in r['by'])
            print(f'{r["t"]:7.2f} {r["id"]:>5} x {r["x"]:+5.1f} y {r["y"]:+4.1f} {r["ahead"]:5.1f} m  '
                  f'{"MUST FIX " + "; ".join(faults) if faults else "ok"}' + (f'  [by {who}]' if who else '')
                  + (f'  (behind the punch {r["behind_punch_s"]:.2f} s)' if r['behind_punch_s'] else ''))
    print(f'{len(rows)} shot targets; {bad} MUST FIX')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
