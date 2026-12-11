#!/usr/bin/env python3
"""Can a body get from one lean pillar to the next one on the other side?

    python3 tools/check_pillar_gap.py "local-scenes/Name.zip" [--min-gap 0.45]

Found in a headset (Derezzed take 21, a playtest): "two pillars that have no gap between them. It is a lean right and
left ... I can't pass through ... Impossible" (0.28 s apart, just before a flyer), and in a weave of three 0.37 s apart
"it is a tight fit".

Reads every Sidestep (static, by its placement; rising, by its offset) from the ZIP's beat data. A Sidestep collider is
0.75 m square; the player moves 3 m/s. For each pair of consecutive pillars on opposite sides of the lane centre:
- gap: time between their contacts;
- z gap: free road between the back face of the first and the front face of the second (3 m/s x gap - 0.75 m);
- free width: the narrowest free lane (m, across x -1.5..1.5) that a body 0.3 m deep meets at any instant while
  passing them; 0 means the two collider faces overlap the body at once: a wall;
- body slack: for a body 0.5 m wide moving sideways at 1.5 m/s, the time left over once it has cleared the first and
  shifted to clear the second (negative: a strict 0.5 m body cannot do it; the built-in levels' tightest inner
  Left/Right weaves, 0.46 s, score -0.22 s here, so this is shown for comparison, not judged).

Calibration (the 43 built-in Hard charts, read locally): no Left/Right (inner) pair on opposite sides closer than
0.46 s; pairs closer than that all use the far placements, which leave the centre open.
MUST FIX when the lane closes (free width under 0.5 m at an instant) or the gap is under --min-gap s.
Exit status 1 while any MUST FIX remains.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SPEED, SIZE, BODY_D, BODY_W, LAT = 3.0, .75, .3, .5, 1.5
PLACE_X = {'Left': -.375, 'Right': .375, 'Center': 0.0, 'FarLeft': -.6, 'FarRight': .6,
           'EvenMoreLeft': -.7, 'EvenMoreRight': .7}


def pillars(path):
    from tools.preview_scene import Scene
    scene = Scene(path, encounters=True)
    out = []
    for row in scene.beat_data:
        t = float(row['time'])
        for o in row.get('obstacles', ()):
            if o['type'] == 'Sidestep':
                out.append((t, PLACE_X.get(o.get('placement', 'Center'), 0.0), o.get('placement'), 'static'))
        for o in row.get('dynamicObstacles', ()) or ():
            if o['type'] == 'Sidestep':
                x = float(str(o.get('localOffset', '0,0,0')).split(',')[0])
                out.append((t, x, f'rising x {x:+.3f}', 'rising'))
    return sorted(out)


def free_width(a, b):
    """Narrowest free lane width over the instants the body passes the pair (x range -1.5..1.5)."""
    (ta, xa), (tb, xb) = a, b
    t, end, worst = ta - .4, tb + .4, 3.0
    while t <= end:
        z = SPEED * t
        blocks = []
        for tc, xc in (a, b):
            zc = SPEED * tc
            if abs(z - zc) < (SIZE + BODY_D) / 2:
                blocks.append((xc - SIZE / 2, xc + SIZE / 2))
        edges = [-1.5] + sorted(v for blk in blocks for v in blk) + [1.5]
        # free intervals between the union of blocks
        blocks.sort()
        free, cur = [], -1.5
        for x0, x1 in blocks:
            if x0 > cur:
                free.append(x0 - cur)
            cur = max(cur, x1)
        free.append(1.5 - cur)
        # the free interval that contains or touches the centre region a body must use between the two sides
        if len(blocks) == 2 and blocks[0][1] >= blocks[1][0] - 1e-6:
            worst = min(worst, 0.0)
        elif len(blocks) == 2:
            worst = min(worst, blocks[1][0] - blocks[0][1])
        t += .01
    return worst


def slack(a, b):
    (ta, xa), (tb, xb) = a, b
    h = (SIZE / 2 + BODY_D / 2) / SPEED
    if xa < 0:          # left pillar first: the body must stand right of its inner edge, then left of the next's
        need = (xa + SIZE / 2 + BODY_W / 2) - (xb - SIZE / 2 - BODY_W / 2)
    else:
        need = (xb + SIZE / 2 + BODY_W / 2) - (xa - SIZE / 2 - BODY_W / 2)
    return (tb - ta - 2 * h) - max(need, 0) / LAT


def report(path, min_gap=.45):
    ps = [p for p in pillars(path) if abs(p[1]) > .05]
    rows = []
    for a, b in zip(ps, ps[1:]):
        if (a[1] > 0) == (b[1] > 0):
            continue
        gap = b[0] - a[0]
        fw = free_width((a[0], a[1]), (b[0], b[1]))
        faults = []
        if fw < BODY_W - 1e-6:
            faults.append(f'lane closes (free {fw:.2f} m)')
        if gap < min_gap - 1e-6:
            faults.append(f'gap {gap:.2f} s under {min_gap:.2f}')
        rows.append(dict(t0=a[0], t1=b[0], p0=a[2], p1=b[2], gap=gap, zgap=SPEED * gap - SIZE, free=fw,
                         slack=slack((a[0], a[1]), (b[0], b[1])), faults=faults))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('zip')
    ap.add_argument('--min-gap', type=float, default=.45)
    a = ap.parse_args(argv)
    rows = report(a.zip, a.min_gap)
    print(f'{"first":>7} {"second":>7} {"gap s":>6} {"z gap m":>7} {"free m":>6} {"slack s":>7}  placements  verdict')
    bad = 0
    for r in rows:
        bad += bool(r['faults'])
        print(f'{r["t0"]:7.2f} {r["t1"]:7.2f} {r["gap"]:6.2f} {r["zgap"]:7.2f} {r["free"]:6.2f} {r["slack"]:+7.2f}  '
              f'{r["p0"]}/{r["p1"]}  ' + ('MUST FIX ' + '; '.join(r['faults']) if r['faults'] else 'ok'))
    print(f'{len(rows)} opposite-side pillar pairs; {bad} MUST FIX')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
