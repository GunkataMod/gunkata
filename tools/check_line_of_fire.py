#!/usr/bin/env python3
"""Can the player's shots reach every enemy? The line from the gun to each enemy's body, every 0.1 s from when he can
first be seen to when he is due, tested against the level's collider geometry (the `chunkData` of its .pw_geo: the
floor the game's shots stop on).

    python3 tools/check_line_of_fire.py "local-scenes/Name.zip" [--step 0.1] [--all]

Found in a headset (Halo, 2026-12-09): men standing below the track could not be shot, "it stops at floor level". The
floor collider ran on under the pit where the visible floor had been taken away. This check reads the colliders the
level writes; the game's obstacles (pillars, bars) are left out: they are meant to be dodged, and a shot into one is
the player's choice.

A line is BLOCKED when a collider triangle crosses it between the gun and the enemy. An enemy is MUST FIX when his
line is blocked at his due time or for more than half of the time he is in view. Exit status 1 while any is.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SLICE = 16.0
GUN = (0.25, 1.3)                   # the gun hand: a little right of the eye, at chest height
BODY_UP = 0.9                       # aim at the middle of the body, this far above his feet


def colliders(geometry):
    """Triangles of the collider chunks, in world metres: [((x, y, z), (x, y, z), (x, y, z))]."""
    tris = []
    for chunk in geometry.get('chunkData', ()):
        verts = chunk.get('verts') or []
        if not verts:
            continue
        cx, cy, index = (float(v) for v in str(chunk['id']).split(','))
        origin = (cx * SLICE, cy * SLICE, index * SLICE)
        points = [tuple(float(v) + o for v, o in zip(p.split(','), origin)) for p in verts]
        t = chunk.get('tris') or []
        for i in range(0, len(t) - 2, 3):
            tris.append((points[t[i]], points[t[i + 1]], points[t[i + 2]]))
    return tris


def _hits(a, b, tri, eps=1e-9):
    """Does the segment a-b cross the triangle (Moller-Trumbore), strictly between its ends?"""
    p0, p1, p2 = tri
    d = tuple(bb - aa for aa, bb in zip(a, b))
    e1 = tuple(q - p for p, q in zip(p0, p1))
    e2 = tuple(q - p for p, q in zip(p0, p2))
    h = (d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0])
    det = sum(x * y for x, y in zip(e1, h))
    if abs(det) < eps:
        return False
    f = 1.0 / det
    s = tuple(x - y for x, y in zip(a, p0))
    u = f * sum(x * y for x, y in zip(s, h))
    if u < 0 or u > 1:
        return False
    q = (s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0])
    v = f * sum(x * y for x, y in zip(d, q))
    if v < 0 or u + v > 1:
        return False
    t = f * sum(x * y for x, y in zip(e2, q))
    return 1e-4 < t < 1 - 1e-4


def blocked(a, b, tris):
    lo = [min(p, q) for p, q in zip(a, b)]
    hi = [max(p, q) for p, q in zip(a, b)]
    for tri in tris:
        if any(max(v[k] for v in tri) < lo[k] or min(v[k] for v in tri) > hi[k] for k in range(3)):
            continue
        if _hits(a, b, tri):
            return True
    return False


def check(events, tris, step=0.1, speed=3.0):
    """[{id, t_due, x, y, ahead, samples, blocked, at_due, verdict}] for every enemy that can be shot."""
    from gunkata.body.pack import pos
    out = []
    for e in events:
        if e.get('kind') in ('obstacle', 'guard'):
            continue
        t0, t1 = e.get('t_visible', e['t_due']), e['t_due']
        samples, bad, t = 0, 0, t0
        at_due = False
        while t <= t1 + 1e-6:
            x, y, z = pos(e['path'], t)
            gun = (GUN[0], GUN[1], speed * t)
            body = (x, y + BODY_UP, z)
            hit = z - speed * t > .5 and blocked(gun, body, tris)
            samples += 1
            bad += hit
            if abs(t - t1) < step / 2 + 1e-6:
                at_due = hit
            t += step
        verdict = 'MUST FIX' if at_due or bad > samples / 2 else 'WARN' if bad else 'ok'
        out.append({'id': e['id'], 't_due': e['t_due'], 'x': e['x_due'], 'y': e['y_due'], 'ahead': e['ahead_due'],
                    'samples': samples, 'blocked': bad, 'at_due': at_due, 'verdict': verdict})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zip')
    ap.add_argument('--step', type=float, default=0.1)
    ap.add_argument('--all', action='store_true', help='list every enemy, not only those blocked')
    a = ap.parse_args(argv)
    from gunkata.body.pack import from_zip
    with zipfile.ZipFile(a.zip) as archive:
        name = next(n for n in archive.namelist() if n.endswith('.pw_geo'))
        tris = colliders(json.loads(archive.read(name)))
    events = from_zip(a.zip)['events']
    rows = check(events, tris, a.step)
    must = [r for r in rows if r['verdict'] == 'MUST FIX']
    warn = [r for r in rows if r['verdict'] == 'WARN']
    below = [r for r in rows if r['y'] < -0.05]
    print(f'{len(rows)} enemies that can be shot, {len(tris)} collider triangles; {len(below)} stand below y 0')
    for r in rows:
        if a.all or r['verdict'] != 'ok' or r['y'] < -0.05:
            print(f"  {r['verdict']:8s} {r['t_due']:8.2f}s  x {r['x']:+5.1f}  y {r['y']:+5.1f}  {r['ahead']:5.1f} m ahead  "
                  f"line blocked {r['blocked']}/{r['samples']} samples{', at his due time' if r['at_due'] else ''}")
    print(f'MUST FIX {len(must)}, WARN {len(warn)}')
    return 1 if must else 0


if __name__ == '__main__':
    sys.exit(main())
