"""Halo slice T: a test build, OFF unless GUNKATA_HALO_SLICE names a slice file.

Two stretches of Ringfall carry a whole passage of one of the game's own levels, moved onto our beats and timed to our
song's measured onsets (the file is written by a script outside the repository; it holds first-party chart data, so
it lives under local-scenes/ and is never committed). Inside a stretch every enemy row of the take that is not
locked (the horn guards, the approved punches; obstacles and set pieces all stay) is kept only as a GHOST: the place
builders still see it, so the stretch keeps the place it had, but the chart leaves it out. The file's rows are added
with `front: {'type': 'slice'}` (no other builder of the level touches them), and build() gives each the floor, deck
or opening the source gave him:

  * a raised man stands on a steel deck along his run (a gantry over the lane at 3.6 m or more; legs outside it);
  * a man below the floor runs along a ledge in a pit that opens under the hall (the floor's void, a walkway across);
  * a rider over the shaft gallops on a deck from the shaft wall to the bridge;
  * every raised or rider path is carved through whatever solid it crosses (a ground runner's is carved by paths());
  * a man who pops in on the floor rises from a lit hatch.

The file may also carry `drop_ghosts` (nkeys whose ghost geometry hid a transplanted man) and `gates` (a gate set
piece opened earlier so the men behind it are seen).
"""
import copy
import json
import os
from math import atan2, degrees, floor, hypot

PATH = os.environ.get('GUNKATA_HALO_SLICE')
ON = bool(PATH)
FILE = json.loads(open(PATH).read()) if ON else {}
SLICE = 16.0                     # gunkata.terrain.SLICE: the ground's void is cut in halves of it


def spans():
    return [(s['t0'], s['t1']) for s in FILE.get('slices', ())]


def apply(data):
    """Ghost the take's unlocked rows inside each stretch; add the stretch's rows and obstacles."""
    drop = set(FILE.get('drop_ghosts', ()))
    keep = []
    for e in data['enemies']:
        inside = any(t0 <= e['t'] < t1 for t0, t1 in spans())
        if inside and e.get('lift'):
            if e.get('nkey') in drop or ((e.get('front') or e['kind'].startswith('cover')) and
                                         any(a <= e['bar'] <= b for a, b in FILE.get('drop_fronts', ()))):
                continue          # his door, perch or ledge hid a transplanted man: the stretch's scenery changes
            e['slice_ghost'] = True
        keep.append(e)
    data['enemies'][:] = keep + [copy.deepcopy(e) for e in FILE.get('enemies', ())]
    data['enemies'].sort(key=lambda e: (e['bar'], e['beat']))
    data['obstacles'] = list(data['obstacles']) + [copy.deepcopy(o) for o in FILE.get('obstacles', ())]


def gate_lead(name):
    """Seconds a gate set piece opens earlier in slice T (the transplanted men stand behind it sooner)."""
    return float(FILE.get('gates', {}).get(name, 0.0)) if ON else 0.0


def gate_half(name, half):
    """A gate's opening half-width in slice T (wider: the transplanted men run in from beside it)."""
    return float(FILE.get('gate_half', {}).get(name, half)) if ON else half


def inside(e):
    return ON and any(t0 <= e['t'] < t1 for t0, t1 in spans())


def rows():
    return [e for e in FILE.get('enemies', ())]


def _pit_rows():
    return [e for e in rows() if e['y'] < -.05]


def voids():
    """z ranges where the ground drops away: the pit under the hall (the men below the floor)."""
    out = []
    for e in _pit_rows():
        a = min(e['z'], e['start'][1]) - 10.0       # the floor opens far enough ahead that he is seen over its edge
        b = max(e['z'], e['start'][1]) + 2.5
        out.append((floor(a / (SLICE / 2)) * SLICE / 2 + .01, (floor(b / (SLICE / 2)) + 1) * SLICE / 2 - .01))
    out.sort()
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1] + .1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def _deck(G, x0, z0, x1, z1, y, wide=1.4, mat='steel', edge='glow', past=.7):
    dx, dz = x1 - x0, z1 - z0
    n = hypot(dx, dz)
    if n < .2:
        G.shape(mat, (x1, y - .2, z1), (1.8, .4, 1.8))
        G.panel(edge, (x1 - .9, x1 + .9, y - .45, y - .4, z1 - .9, z1 + .9))
        return
    ux, uz = dx / n, dz / n
    a = (x0 - ux * .6, z0 - uz * .6)
    b = (x1 + ux * past, z1 + uz * past)
    length = hypot(b[0] - a[0], b[1] - a[1])
    cx, cz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    yaw = degrees(atan2(ux, uz))
    G.shape(mat, (cx, y - .2, cz), (wide, .4, length), yaw=yaw)
    G.shape(edge, (cx, y - .43, cz), (wide + .04, .05, length), yaw=yaw)


def _leg(G, x, z, y_top, y_bottom=0.0, mat='steel'):
    G.shape(mat, (x, (y_top + y_bottom) / 2, z), (.3, y_top - y_bottom, .3), taper=(1, .8))


def _carve_path(G, e, y):
    sx, sz = e['start']
    dx, dz = e['x'] - sx, e['z'] - sz
    n = hypot(dx, dz)
    steps = max(2, int(n / .45))
    for k in range(-1, steps + 2):
        d = n * k / steps if n > .1 else 0.0
        cx, cz = (sx + dx / n * d, sz + dz / n * d) if n > .1 else (e['x'], e['z'])
        G.carve((cx - .7, cx + .7, y, y + 2.6, cz - .7, cz + .7))


def build(G):
    pit = voids()
    for e in rows():
        x, y, z = e['x'], e['y'], e['z']
        sx, sz = e['start']
        in_shaft = 248.5 < z < 347.4 or 248.5 < sz < 347.4
        in_pit = any(a < z < b for a, b in pit)
        if y > .05:
            _deck(G, sx, sz, x, z, y)
            _carve_path(G, e, y)
            # no legs: the decks are the builders' hard-light gantries (a leg stood in the next man's line of sight)
        elif y < -.05:
            _deck(G, sx, sz, x, z, y, wide=1.6, mat='steel', edge='ember')
        elif e['arrival'] == 'rider' and in_shaft:
            _deck(G, sx, sz, x, z, 0.0, wide=1.8, past=4.0)
            _carve_path(G, e, 0.0)
        elif e['arrival'] == 'run' and in_shaft:
            _deck(G, sx, sz, x, z, 0.0, wide=1.4)
        elif in_pit and e['role'] == 'shoot':
            _deck(G, sx, sz, x, z, 0.0, wide=1.2)                  # the hall's floor is gone here: a plate under him
        elif e['arrival'] == 'pop':
            G.panel('glow', (x - .5, x + .5, 0.0, .02, z - .5, z + .5))                  # the lit hatch he rises from
            G.panel('black', (x - .4, x + .4, .02, .03, z - .4, z + .4))
    # what stood between the player and each transplanted man is opened along his line of sight (a window cut in a
    # wall, a pier's corner cut back); over a man 7 m up or more in the hall the roof is open (a skylight slot)
    for e in rows():
        if e['role'] == 'punch':
            continue
        x, y, z = e['x'], e['y'], e['z']
        sx, sz = e['start']
        lead = max(e['t'] - e['appear'], .01)
        tall = 3.0 if e['arrival'] == 'rider' else 2.2
        tt = e['t'] - min(1.5, lead)
        while tt <= e['t'] + .01:
            f = 1.0 if e['arrival'] in ('pop', 'drop') else max(0.0, min(1.0, 1 - (e['t'] - tt) / lead))
            px, pz = sx + (x - sx) * f, sz + (z - sz) * f
            eye = (0.0, 1.5, tt * 3.0)
            k = .3
            while k < .97:
                cx, cz = eye[0] + (px - eye[0]) * k, eye[2] + (pz - eye[2]) * k
                cy = eye[1] + (y + 1.0 - eye[1]) * k
                G.carve((cx - .55, cx + .55, cy - tall / 2, cy + tall / 2, cz - .55, cz + .55))
                k += .06
            tt += .25
        if y >= 6.5 and 347.4 < z < 413.9:
            G.carve((min(x, 0.0) - 1.6, max(x, 0.0) + 1.6, 7.9, 9.0, z - 16.0, max(z, sz) + 1.0))
    # the pit under the hall: a walkway across it, its rims lit, the hall's floor ends at its edges
    for a, b in pit:
        G.panel('steel', (-.9, .9, -.35, 0.0, a - .5, b + .5))
        for s in (-1, 1):
            G.panel('glow', (s * .86, s * .92, -.05, .0, a - .5, b + .5))
            G.panel('steel', (s * 9.0, s * 9.4, -14.0, 0.0, a, b))                          # the pit's far walls
        for zz in (a, b):
            G.panel('amber', (-9.0, 9.0, -.12, 0.0, zz - .06, zz + .06))


def report_only(chart):
    """Inside the stretches the chart's spacing rules are reported, not obeyed: a problem whose time falls in a
    stretch is printed as a note (the transplant itself already keeps what one pistol cannot do)."""
    import re
    original = chart.report

    def report():
        text, problems = original()
        keep, noted = [], []
        for p in problems:
            m = re.match(r'\s*([\d.]+)s:', p)
            if m and any(t0 - .5 <= float(m.group(1)) < t1 + .5 for t0, t1 in spans()):
                noted.append(p)
            else:
                keep.append(p)
        if noted:
            text += '\n' + '\n'.join(f'  slice T, reported not obeyed: {p.strip()}' for p in noted)
        return text, keep
    chart.report = report
