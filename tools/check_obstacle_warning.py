#!/usr/bin/env python3
"""Can the player see every obstacle coming? For each pillar and bar (and the prop or set piece over it): how long
before contact its visible shape is in its final blocking position, inside the forward view and not hidden, without a
break up to contact; and whether its shape arrived from overhead.

    python3 tools/check_obstacle_warning.py "local-scenes/Name.zip" [--need 1.0] [--first 1.3] [--all]

Found in a headset (Derezzed take 22, a playtest): duck gates that hovered 6 m over their own spot and dropped in the
last 0.8 s "just drop straight down ... You can't see them coming because they're right above you when they drop".
They killed the player on every run. The gates passed every desk check: none asked when the thing to dodge can be seen.

How it is measured, every 0.05 s back from contact:
- The visible shape: the props whose posed triangles at contact touch the obstacle's collider (grown by 0.1 m). With
  none (a stock build, or a bare collider), the collider itself, which on the Rocks and Hidden sets rises only in the
  last 0.4 s (pillar) or 0.2 s (bar) when it is written as rising.
- Settled: every vertex of those props' triangles that touch the collider at contact within 0.08 m of where it is
  at contact (the rest of a prop, a ship that sets a gate down and flies off, is not the obstacle's shape).
- In view: points on the collider's near face (a pillar's middle and upper part, a bar's beam) inside the forward
  view of the dodging player's eye (`Scene.player`): within 45 degrees sideways, 40 below to 35 above.
- Seen: at least one of those points has a clear line from one eye, ignoring the obstacle's own props and anything
  within 0.6 m of the eye (the post being passed, beside the head).
The last 0.25 s before contact are not asked (the player is at the obstacle and it leaves the view). WARNING is the
unbroken time, measured to contact, for which all three hold. The first obstacle of a group (none in the 1.5 s before
it) needs --first, the rest --need.

OVERHEAD: in the 3 s before contact a prop of its shape moved while more than 50 degrees above the eye's horizon.
MUST FIX is WARNING under the need, or OVERHEAD. Exit status 1 while any is.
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
STEP = .05
LOOK = 5.0                  # seconds before contact that are examined
TAIL = .25                  # the last moments before contact are not asked
GROUP_GAP = 1.5
AZ, EL_DOWN, EL_UP = 45.0, 40.0, 35.0
OVERHEAD_EL = 50.0


def _pose(node_transform, node, scripts, events, at):
    from preview_scene import transformed, tween_values
    changes = tween_values(scripts, events, at)
    parts = [tri for tri, _ in transformed(node, node_transform, changes) if tri.size]
    return np.concatenate(parts) if parts else np.zeros((0, 3, 3))


def _near_face_points(o, z):
    if o['type'] == 'Sidestep':
        from preview_scene import Scene
        x = Scene.PILLAR_X[o['placement']] if 'placement' in o else float(o['localOffset'].split(',')[0])
        return [np.array((x, y, z - .375)) for y in (1.0, 1.6, 2.2)]
    low = 1.375 if o['type'] == 'LimboShort' else 1.525
    return [np.array((x, low + .35, z - .375)) for x in (-1.2, 0.0, 1.2)]


def _in_view(eye, p):
    d = p - eye
    if d[2] <= .05:
        return False
    az = math.degrees(math.atan2(d[0], d[2]))
    el = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
    return abs(az) <= AZ and -EL_DOWN <= el <= EL_UP


def obstacles(scene):
    out = []
    for row in scene.beat_data:
        c = float(row['time'])
        for o in row['obstacles']:
            out.append((c, o, False))
        for o in row.get('dynamicObstacles', ()):
            out.append((c, o, True))
    return sorted(out, key=lambda item: item[0])


def check(scene, geo, need=1.0, first=1.3):
    from preview_scene import Scene
    rows = []
    items = obstacles(scene)
    previous = -99.0
    moving = [(name, transform, node, scripts) for name, _, transform, node, scripts, _ in scene.placements if scripts]
    statics = [(name, transform, node) for name, _, transform, node, scripts, _ in scene.placements if not scripts]
    for c, o, rising in items:
        z = c * SPEED + .5
        group_first = c - previous > GROUP_GAP
        previous = c
        boxes = Scene.collider_boxes(o, z)
        lo = np.min([b[0] for b in boxes], axis=0) - .1
        hi = np.max([b[1] for b in boxes], axis=0) + .1
        lo[1] = max(lo[1], .15)         # the road under it is not its shape

        def touching(tris):
            if not len(tris):
                return np.zeros(0, bool)
            tmin, tmax = tris.min(axis=1), tris.max(axis=1)
            return ((tmin <= hi) & (tmax >= lo)).all(axis=1)

        def touches(tris):
            return bool(touching(tris).any())

        cover = []          # (name, transform, node, scripts, triangles at contact)
        for name, transform, node, scripts in moving:
            if abs(transform[2, 3] - z) > 60:
                continue
            tris = _pose(transform, node, scripts, scene.events, c)
            mask = touching(tris)
            if mask.any():
                # only the triangles over the collider at contact are its shape (a ship that sets a gate down and
                # flies off is not part of the gate)
                cover.append((name, transform, node, scripts, (mask, tris[mask])))
        static_cover = [name for name, transform, node in statics
                        if abs(transform[2, 3] - z) < 30 and touches(_pose(transform, node, (), {}, c))]
        names = {item[0] for item in cover} | set(static_cover)
        bare = not names
        points = _near_face_points(o, z)
        warn, overhead, broke = 0.0, False, ''
        t = c - TAIL
        while t >= c - LOOK - 1e-9:
            lean, eye_y = scene.player(t, EYE)
            eye = np.array((lean, eye_y, t * SPEED))
            settled = True
            for name, transform, node, scripts, (mask, final) in cover:
                now = _pose(transform, node, scripts, scene.events, t)
                now = now[mask] if len(now) == len(mask) else now
                if now.shape != final.shape or np.abs(now - final).max() > .08:
                    settled = False
                    centre = now.reshape(-1, 3).mean(axis=0) if len(now) else None
                    if centre is not None and t >= c - 3.0:
                        d = centre - eye
                        el = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
                        if el > OVERHEAD_EL:
                            overhead = True
            if bare and rising:
                settled = t >= c - (.4 if o['type'] == 'Sidestep' else .2)
            if not settled:
                broke = broke or 'moving'
                break
            view = [p for p in points if _in_view(eye, p)]
            if not view:
                broke = broke or 'out of view'
                break
            seen, by = False, set()
            for p in view:
                for dx in (-.032, .032):
                    hit = geo.between(eye + (dx, 0, 0), p, round(t, 3), float(eye[2]))
                    if hit is None or hit['object'] in names or hit['object'].startswith('Obstacle') or hit['distance'] < .6:
                        seen = True
                        break
                    by.add(hit['object'])
                if seen:
                    break
            if not seen:
                broke = broke or 'hidden by ' + ', '.join(sorted(by)[:2])
                break
            warn = c - t
            t -= STEP
        else:
            broke = 'longer than %.1f s' % LOOK
        # keep looking for an overhead arrival further back than the break
        if not overhead:
            for name, transform, node, scripts, (mask, final) in cover:
                for back in np.arange(TAIL, 3.0, .1):
                    at = c - back
                    now = _pose(transform, node, scripts, scene.events, at)
                    now = now[mask] if len(now) == len(mask) else now
                    if now.shape == final.shape and np.abs(now - final).max() <= .08:
                        continue
                    lean, eye_y = scene.player(at, EYE)
                    centre = now.reshape(-1, 3).mean(axis=0) if len(now) else None
                    if centre is None:
                        continue
                    d = centre - np.array((lean, eye_y, at * SPEED))
                    if math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))) > OVERHEAD_EL:
                        overhead = True
                        break
        bound = first if group_first else need
        verdict = 'MUST FIX' if warn + 1e-6 < bound or overhead else 'ok'
        kind = o['type'] + ('/' + o['placement'] if 'placement' in o else '')
        rows.append({'t': round(c, 3), 'kind': kind, 'rising': rising, 'first': group_first, 'warning': round(warn, 2),
                     'need': bound, 'overhead': overhead, 'break': broke, 'shape': sorted(names) or ['(collider)'],
                     'verdict': verdict})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zip')
    ap.add_argument('--need', type=float, default=1.0)
    ap.add_argument('--first', type=float, default=1.3)
    ap.add_argument('--all', action='store_true', help='list every obstacle, not only the failures')
    a = ap.parse_args(argv)
    from preview_scene import Scene
    from check_sightlines import GeometryIndex
    scene = Scene(a.zip, encounters=True)
    geo = GeometryIndex(scene)
    rows = check(scene, geo, a.need, a.first)
    must = [r for r in rows if r['verdict'] != 'ok']
    print(f'{len(rows)} obstacles; need {a.need:.1f} s seen and settled before contact ({a.first:.1f} s for the first of a group)')
    for r in rows:
        if a.all or r['verdict'] != 'ok':
            print(f"  {r['verdict']:8s} {r['t']:7.2f}s  {r['kind']:18s} {'rising ' if r['rising'] else ''}"
                  f"{'first ' if r['first'] else ''}warning {r['warning']:.2f} s (need {r['need']:.1f}; before: {r['break']})"
                  f"{'  OVERHEAD arrival' if r['overhead'] else ''}  shape: {', '.join(r['shape'][:3])}")
    print(f'MUST FIX {len(must)}')
    return 1 if must else 0


if __name__ == '__main__':
    sys.exit(main())
