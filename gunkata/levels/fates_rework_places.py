"""Bare Fates architecture, built from the stands and approaches in the paper design."""
from collections import defaultdict
from math import cos, hypot, pi, sin, floor, ceil

from ..modelkit import Node
from ..places import Geo
from ..places.geo import sub_box
from .fates_palette import Palette
from .fates_places import World

STEEL = 'steel'
DARK = 'black'
PALE = 'pale'


def box(g, x0, x1, y0, y1, z0, z1, material=STEEL):
    g.solid((x0, x1, y0, y1, z0, z1), material)


def stand(row):
    return row['x'], row['y'], row['world_z']


def deck(g, row, width=2.2, depth=2.1, thickness=.35, material=STEEL):
    x, y, z = stand(row)
    box(g, x - width / 2, x + width / 2, y - thickness, y, z - .16, z + depth, material)


def return_bay(g, row):
    """The inside lip is open above a runner. Only the outer end meets a pier.

    Leave the route below a balcony clear all the way to the side wall. The two
    staggered landings can overlap in depth without a post through either one.
    A pickup on the ground instead uses a recessed doorway with a low outer
    cheek. The opening stays on the side facing the approaching player.
    """
    x, y, z = stand(row)
    side = 1 if x > 0 else -1
    u = abs(x)
    if y > 0:
        wall = max(u + 1.25, 5.65)
        g.side_solid(side, u - .85, wall, y - .24, y, z - .12, z + 1.52, STEEL)
        g.side_solid(side, wall - .32, wall + .12, -.25, y + 1.1, z + .35, z + 1.52, DARK)
        g.side_solid(side, u + .65, wall, y - .55, y - .24, z + .82, z + 1.35, DARK)
    else:
        g.side_solid(side, u + .8, u + 1.22, -.1, 2.45, z + .18, z + 1.04, STEEL)
        g.side_solid(side, u + .55, u + 1.22, 0, .65, z - .55, z + .18, DARK)
        if row['arrival'] != 'drop':
            g.side_solid(side, u - .7, u + 1.22, 2.18, 2.45, z + .54, z + 1.04, STEEL)


def frame(g, row, opening=1.75, height=2.65, pier=.65, depth=.75):
    """Two jambs and a head across the route, with the stand at the front of the opening."""
    x, y, z = stand(row)
    left, right = x - opening / 2, x + opening / 2
    box(g, left - pier, left, y, y + height, z - .12, z + depth)
    box(g, right, right + pier, y, y + height, z - .12, z + depth)
    box(g, left - pier, right + pier, y + height, y + height + .35, z - .12, z + depth)
    g.openings.append((row['anchor'], 'door', opening, height, x, z))


def overlook(g, a, b):
    for side in (-1, 1):
        g.side_solid(side, 3.8, 5, -.45, .38, a, b - 3, DARK)
        g.side_solid(side, 4.3, 5.3, 0, 3.8, b - 5, b - 3, STEEL)
    box(g, -5.3, 5.3, 3.45, 3.8, b - 5, b - 3)


def gates(g, rows):
    for row in rows:
        frame(g, row)
        deck(g, row, width=3.15, depth=1.3)


def shaft(g, rows):
    for row in rows:
        x, y, z = stand(row)
        deck(g, row, width=3.0, depth=3.5, thickness=.5)
        side = 1 if x > 0 else -1
        g.side_solid(side, abs(x) + .75, abs(x) + 1.5, -5, y, z + .65, z + 2.8, DARK)
        if row['seq'] == 'bs':
            g.side_solid(side, abs(x) + .95, abs(x) + 1.45, y, y + 1.7, z + .18, z + 2.8, STEEL)


def lift(g, rows, moving):
    low = next((row for row in rows if row['seq'] == 'def'), None)
    if low is None:
        # Take 5: the lift's bars are the rest and its pickup guard; the car rides on as scenery only.
        return
    x, _, z = stand(low)
    deck(g, low, width=2.8, depth=3.7)
    z0, z1 = min(r['world_z'] for r in rows), max(r['world_z'] for r in rows)
    box(g, x + 1.65, x + 2.2, -1, 7, z0, z1 + 2.8, DARK)
    box(g, x + 1.4, x + 2.2, 6.65, 7, z0 - .5, z1 + 2.8, STEEL)
    # The high and middle deck are the two timed positions of the car.
    for row in rows:
        if row is not low and not moving:
            deck(g, row, width=2.6, depth=2.0)


def rings(g, rows):
    for number in range(1, 4):
        arc = [r for r in rows if r['anchor'].startswith(f'ring {number},')]
        back = max(r['world_z'] for r in arc) + 1.2
        front = min(r['world_z'] for r in arc) - .16
        for row in arc:
            x, y, z = stand(row)
            if y == 6:
                side = 1 if x > 0 else -1
                g.side_solid(side, abs(x) + 1.02, abs(x) + 1.38, 5.65, 7.44,
                             z + .62, back, DARK)
            w = 2.45 if y > 4 else 3.0
            box(g, x - w, x + w, y - .38, y, z - .16, back)
        # The arch rises from two feet through its shoulders to the rear of its crown.
        for side in (-1, 1):
            g.side_solid(side, 4.7, 5.35, 0, 3, front, back, DARK)
            g.side_solid(side, 3.85, 5.35, 2.6, 3, back - .55, back, STEEL)
            g.side_solid(side, 2.8, 3.85, 2.7, 4.15, back - .55, back, STEEL)
            g.side_solid(side, 1.6, 2.8, 3.77, 5.25, back - .55, back, STEEL)
            g.side_solid(side, .25, 1.6, 4.87, 6, back - .55, back, STEEL)


def tiers(g, rows):
    for number in range(1, 5):
        girder = [r for r in rows if r['anchor'].startswith(f'girder {number},')]
        if not girder:
            continue
        front = min(r['world_z'] for r in girder) - .16
        back = max(r['world_z'] for r in girder) + 1.6
        # Take 5: the girder carries its men at their own height (the rank at 2 m, the high girders at 4 m).
        top = max(r['y'] for r in girder)
        if top >= 3:
            box(g, -6.6, 6.6, top - .48, top, front, back)
        else:
            # A low girder (the rank at 2 m) would cross the lane at head height: two arms from the sides instead.
            for side in (-1, 1):
                g.side_solid(side, 1.2, 6.6, top - .48, top, front, back, STEEL)
        for side in (-1, 1):
            g.side_solid(side, 6.15, 6.6, -2, 5.4, back - .8, back, DARK)
    for row in rows:
        if row['anchor'].startswith('tier front'):
            deck(g, row, width=3.4, thickness=1.2)
            x, y, z = stand(row)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + .8, abs(x) + 1.7, 0, y + 1.2, z + .3, z + 2.1, DARK)


def pit_span(song):
    return song.t(44) * song.speed - 1, song.t(48) * song.speed + 9


def pit(g, rows, song):
    a, b = pit_span(song)
    box(g, -1.12, 1.12, -.5, 0, a - 6, b + 10, DARK)
    centre = (a + b) / 2
    for index in range(12):
        angle = index * pi / 6
        g.shape(DARK, (7.5 * sin(angle), -2.2, centre + 11.8 * cos(angle)),
                (4.2, .65, 1.1), yaw=-index * 30)
    for row in rows:
        x, y, z = stand(row)
        if row['what'] == 'brute':
            # Take 5: he runs out from behind cover onto the raised threshold (no jambs across his run).
            side = 1 if row['start_x'] > x else -1
            far = row['start_x'] + side * .9
            box(g, min(x - 1.3, far), max(x + 1.3, far), y - .35, y, z - .6, z + 1.6)
            continue
        deck(g, row, width=2.5, depth=3.7, thickness=.48)
        side = 1 if x > 0 else -1
        g.side_solid(side, abs(x) + 1.25, abs(x) + 2.1, -2.65, -1.87, z - .16, z + 3.7, DARK)


def gallery(g, rows):
    for row in rows:
        x, _, z = stand(row)
        # Keep the visible gap between two floor-to-ceiling ribs.
        frame(g, row, opening=1.9, pier=.35, depth=.4)
        if row['y'] > 0:
            # Take 5: a raised man in a rib gap stands on a ledge built into the rib.
            deck(g, row, width=2.0, depth=1.4, thickness=.3)
        elif row['ahead'] <= 5:
            # Give the near file a threshold that joins the two feet of its rib.
            deck(g, row, width=2.6, depth=1.15, thickness=.2, material=PALE)
        side = 1 if x > 0 else -1
        # The runner's gap cuts through the inner rib. Tie the head back to
        # the outer rib so the entire opening reads as one piece.
        g.side_solid(side, abs(x) + .94, abs(x) + 1.32, 0, 3.0, z + .28, z + .84, STEEL)
        g.side_solid(side, abs(x) + 1.15, abs(x) + 1.42, -.2, .25, z - 1.1, z + 1.6, DARK)


def domes(g, rows):
    for row in rows:
        x, y, z = stand(row)
        # Tiered shells are built out and back from the exposed crown.
        deck(g, row, width=2.4, depth=2.1)
        for step in range(1, 4):
            width = 1.0 + step * .45      # take 8: narrower shells keep the lane edge clear
            top = y * (4 - step) / 4
            box(g, x - width, x + width, -.7 if step == 3 else top - y / 4,
                top + .03, z - step * .55, z + 2.1 + step * .32, DARK)
        box(g, x - 1.2, x + 1.2, y * .75, y, z + .1, z + 2.1)


def hunt(g, rows):
    for row in rows:
        if row['y'] > 0:
            # Take 5 (the walking arc): the high men stand on gallery ledges along the walkways.
            x, y, z = stand(row)
            deck(g, row, width=2.0, depth=1.6, thickness=.35)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + .7, abs(x) + 1.2, -.5, y + .9, z - .16, z + 1.6, DARK)
    for side in (-1, 1):
        walk = [r for r in rows if r['x'] * side > 0]
        a, b = min(r['world_z'] for r in walk), max(r['world_z'] for r in walk)
        g.side_solid(side, 2.3, 4.5, -.5, 0, a - 4, b + 3, PALE)
        g.side_solid(side, 4.55, 4.9, -.5, 2.4, a - 4, b + 3, DARK)


def terraces(g, rows):
    pods = [r for r in rows if r['seq'] == 'drop']
    front = min(r['world_z'] for r in pods) + .95
    back = max(r['world_z'] for r in pods) + 1.4
    box(g, -5.6, 5.6, 6.82, 7.16, front, back)
    for side in (-1, 1):
        g.side_solid(side, 5.4, 6.0, 0, 7.16, front, back, DARK)
    for row in rows:
        x, y, z = stand(row)
        if row['seq'] == 'drop':
            box(g, x - .87, x + .87, 5.15, 6.8, z - .3, z + 1.15, DARK)
            box(g, x - .87, x + .87, 6.8, 7.15, z - .3, z + 2.4)
        elif row['anchor'] == 'dock hatch':
            frame(g, row, height=2.9, pier=1.15)
        else:
            deck(g, row, width=2.55, depth=3.25, thickness=.55)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + .8, abs(x) + 1.55, -.35, y + .8, z + .35, z + 3.25, DARK)


def causeway(g, rows, a, b):
    box(g, -2.2, 2.2, -.4, 0, a, b, DARK)
    for row in rows:
        x, y, z = stand(row)
        if y > 0 and abs(x) < 1.6:
            # Take 5: a high man over the causeway stands on a gantry bridge across it, footed beyond its edges.
            box(g, -2.9, 2.9, y - .35, y, z - .16, z + 1.9)
            for side in (-1, 1):
                g.side_solid(side, 2.45, 2.9, 0, y, z + .4, z + 1.9, DARK)
        elif y > 0:
            deck(g, row, width=3.0)
            outward = 1 if x > 0 else -1
            box(g, *sorted((x + outward * .45, x + outward * 1.4)), 0, y, z + .5, z + 2.2, material=DARK)
        elif row['seq'] == 'drop':
            box(g, x - 1.1, x + 1.1, 5.05, 5.7, z - .15, z + 1.8)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + 1.15, abs(x) + 1.8, 0, 5.35, z + 1.1, z + 1.8, DARK)


def works(g, rows):
    for row in rows:
        x, y, z = stand(row)
        if 'cab' in row['anchor']:
            deck(g, row, width=3.0, depth=2.4, thickness=.55)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + .95, abs(x) + 1.85, -.35, y + 1.47, z + .45, z + 2.4, DARK)
        elif 'boom' in row['anchor']:
            deck(g, row, width=6.2, depth=2.15, thickness=.42, material=PALE)
        else:
            deck(g, row, width=2.15, depth=1.65, thickness=.38)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + .58, abs(x) + 1.05, -.3, y, z + .44, z + 1.65, DARK)


def barge(g, rows):
    deck_rows = [r for r in rows if r['anchor'].startswith('barge deck')]
    a, b = min(r['world_z'] for r in deck_rows), max(r['world_z'] for r in deck_rows)
    box(g, -6.25, -1.45, 1.1, 1.5, a - .2, b + 4.8, PALE)
    box(g, -6.05, -2.25, -1.2, 1.1, a, b + 5.2, DARK)
    stern = min(r['world_z'] for r in rows) - .4
    bow = max(r['world_z'] for r in rows) + 2.0
    box(g, -6.3, -5.3, -.86, .39, stern, bow, DARK)
    for row in rows:
        x, y, z = stand(row)
        if 'boom' in row['anchor']:
            deck(g, row, width=3.8, depth=1.7)
            box(g, -5.8, -5.2, .05, y, z + .45, z + 1.7, DARK)
        elif 'mast' in row['anchor']:
            deck(g, row, width=2.0, depth=1.5)
            box(g, x + .38, x + 1.03, 0, y, z + .35, z + 1.5, DARK)
        elif row['seq'] == 'drop':
            # Take 5: a drop may land on a raised deck; the rig hangs 4.75 m over where he lands.
            if y > 0:
                deck(g, row, width=2.4, depth=2.0)
            box(g, -5.5, x + 1.2, y + 4.75, y + 5.13, z - .15, z + 1.6)
            box(g, -5.82, -5.22, .25, y + 4.9, z + .95, z + 1.6, DARK)


def tower(g, rows):
    for row in rows:
        x, y, z = stand(row)
        if 'balcony' in row['anchor']:
            deck(g, row, width=7.3, depth=2.0)
            box(g, 7.35, 8.2, -.45, y + 1.25, z + .45, z + 2.0, DARK)
        elif 'tower' in row['anchor']:
            deck(g, row, width=3.15, depth=2.15, thickness=.55)
            box(g, x + .85, x + 1.5, -.45, y, z + 1.25, z + 2.15, DARK)
        else:
            deck(g, row, width=2.4, depth=2.3)
            box(g, x - 1.2, x - .8, -.45, y + 1.2, z + .45, z + 2.3, DARK)


def shutters(g, rows):
    for row in rows:
        x, y, z = stand(row)
        deck(g, row, width=3.0, depth=1.8)
        frame(g, row, height=2.45, pier=.48)
        if y:
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + 1.05, abs(x) + 1.5, 0, y, z + .45, z + 1.8, DARK)


BUILDERS = {
    'gates': gates, 'shaft': shaft, 'rings': rings, 'tiers': tiers,
    'glass': gallery, 'domes': domes, 'hunt': hunt, 'terraces': terraces,
    'works': works, 'barge': barge, 'tower': tower, 'exit': shutters,
}


def approaches(g, rows, song):
    """Reserve space for the stock straight runs, then place return machinery behind their starts."""
    for row in rows:
        x, y, z = stand(row)
        if row['seq'] == 'drop':
            g.carve((x - .58, x + .58, y + .01, y + 6.5, z - .58, z + .58))
        if row['arrival'] not in ('run', 'guard'):
            continue
        sx = row['start_x']
        sz = song.t(row['bar'], row['beat']) * song.speed + row['start_ahead']
        length = hypot(sx - x, sz - z)
        ux, uz = (sx - x) / length, (sz - z) / length
        close = row['role'] == 'punch'
        # Default shot runners still move after their cue. Shield/rfs approaches
        # do nearly all their travel before their cue.
        start, stop = (-.55, 5.2) if close else (-4.15, 1.85)
        for step in range(round((stop - start) / .27) + 1):
            at = min(stop, start + step * .27)
            xx, zz = x + ux * at, z + uz * at
            g.carve((xx - .48, xx + .48, y + .01, y + 2.45, zz - .48, zz + .48))
        if close:
            side = 1 if ux > 0 else -1
            g.side_solid(side, abs(sx) + .58, abs(sx) + 1.6, -.32, 1.45, sz - .2, sz + 1.65, DARK)
        elif row['seq'] in ('def', 'rss'):
            # Take 5: a runner starts behind cover. A jamb stub stands between the player and his spawn, a little
            # outward of it, so he steps out sideways from behind it (cover to cover).
            side = (1 if sx > x else -1) if abs(sx - x) > .3 else (1 if x >= 0 else -1)
            if abs(sx - x) > 2.5:
                # A runner from the side: the stub stands between the player and his spawn; he steps out sideways.
                box(g, sx - .45 + side * .2, sx + .45 + side * .2, y - .1, y + 2.3, sz - 1.15, sz - .5, DARK)
            else:
                # A runner coming forward: a jamb beside his spawn on the outer side, clear of his run.
                box(g, *sorted((sx + side * .55, sx + side * 1.25)), y - .1, y + 2.3, sz - .6, sz + .6, material=DARK)


def rank_frames(g, rows, song):
    """Take 7: each return's guard rank comes out of its own frame, one new element each time: R3 through a gateway
    the player then passes, R4 down steps on the left, R5 off a plinth on the right, R6 under a tall arch."""
    ranks = defaultdict(list)
    for row in rows:
        if row.get('run_tag') in ('R3', 'R4', 'R5', 'R6'):
            ranks[row['run_tag']].append(row)
    for tag, members in ranks.items():
        starts = [(r['start_x'], song.t(r['bar'], r['beat']) * song.speed + r['start_ahead']) for r in members]
        xs, zs = [x for x, _ in starts], [z for _, z in starts]
        x0, x1, z = min(xs), max(xs), sum(zs) / len(zs)
        if tag in ('R3', 'R6'):
            high = 2.9 if tag == 'R3' else 4.4
            half = max(1.5, max(abs(x0), abs(x1)) + .9)
            for side in (-1, 1):
                g.side_solid(side, half, half + (.6 if tag == 'R3' else 1.0), 0, high, z + .4, z + 1.2, DARK)
            box(g, -half - .6, half + .6, high, high + (.4 if tag == 'R3' else .7), z + .4, z + 1.2, STEEL)
        elif tag == 'R4':
            for step in range(3):
                box(g, x0 - 2.2 - step * .8, x0 - 1.4 - step * .8, -.3, .3 + step * .45, z - 1.5, z + 1.5, STEEL)
        # R5: the gantry the rank walks out from under is the causeway bridge its volley row stands on.


def sight_windows(rows, song):
    """Eye-to-stand corridors at arrival, due and the subsequent half beat."""
    for row in rows:
        x, y, z = stand(row)
        due = song.t(row['bar'], row['beat'])
        yield due * song.speed, x, y, z, -.02, 2.1, .31
        if row['seq'] in ('bs', 'drop'):
            yield (due - .82) * song.speed, x, y, z, .63, 1.78, .18
            yield (due - .32) * song.speed, x, y, z, .4, 1.90, .28
        else:
            yield (due + .5) * song.speed, x, y, z, .35, 1.95, .34
            if row['arrival'] in ('run', 'guard'):
                sx = row['start_x']
                sz = due * song.speed + row['start_ahead']
                if row['role'] == 'punch':
                    start = due - 1.25
                else:
                    start = due - .3375
                    sx, sz = x + (sx - x) * .27, z + (sz - z) * .27
                yield start * song.speed, sx, y, sz, .64, 1.8, .22


def keep_stands_open(g, rows, song):
    """Splay a jamb or ledge where it cuts across an adjacent stand's view."""
    windows = list(sight_windows(rows, song))
    solids, g.solids = g.solids, []
    footings = [(x - .32, x + .32, y - .19, y, z - .12, z + .42)
                for x, y, z in map(stand, rows)]
    for bounds, material in solids:
        x0, x1, y0, y1, z0, z1 = bounds
        pads = [p for p in footings if x0 <= (p[0] + p[1]) / 2 <= x1
                and y0 < p[3] <= y1 and z0 <= p[4] + .12 <= z1]
        parts = [bounds]
        for eye, x, y, z, lo, hi, width in windows:
            near, far = sorted((eye, z))
            a, b = max(z0, near + .01), min(z1, far - .01)
            if a >= b:
                continue
            fa, fb = (a - eye) / (z - eye), (b - eye) / (z - eye)
            left = min(fa * (x - width), fb * (x - width)) - .08
            right = max(fa * (x + width), fb * (x + width)) + .08
            bottom = 1.65 + min(fa * (y + lo - 1.65), fb * (y + lo - 1.65)) - .03
            top = 1.65 + max(fa * (y + hi - 1.65), fb * (y + hi - 1.65)) + .03
            if left >= x1 or right <= x0 or bottom >= y1 or top <= y0:
                continue
            cuts = [(left, right, bottom, top, a - .02, b + .02)]
            for pad in pads:
                cuts = [remaining for cut in cuts for remaining in sub_box(cut, pad)]
            for cut in cuts:
                parts = [remaining for part in parts for remaining in sub_box(part, cut)]
        g.solids.extend((part, material) for part in parts)


def moving_lift(world, rows, song):
    high, middle, low = rows
    x, y, z = stand(high)
    root = Node('FatesSecondCargoLift')
    car = root.child('FatesSecondLiftCar')
    car.shape(world.p.steel).box((0, -.19, .92), (2.6, .38, 2.18))
    first = (0, 0, 0)
    second, third = ((r['x'] - x, r['y'] - y, r['world_z'] - z) for r in (middle, low))
    starts = song.t(high['bar'], high['beat']) + .34
    pickup = song.t(middle['bar'], middle['beat'])
    arrives = pickup - 2 * song.beat_s - .03
    script = [('T', first, second, arrives - starts), ('W', pickup + .02 - arrives),
              ('T', second, third, .04)]
    car.tween('FatesSecondLiftLowers', script, restore=3.2)
    world.stage(root,
                'FatesSecondLiftLowers', starts, x, z, y=y, wake=3.5, until=pickup + 6)


def opening_leaf(world, row, chart, label):
    """A bare door leaf opens ahead of the stock spawn and resets behind the player."""
    x, y, z = stand(row)
    due = chart.bar(row['bar'], row['beat'])
    at = chart.time(due - chart.pop_lead) - .28
    if row['seq'] in ('rss', 'def'):
        # A runner out of the door: open it before his run (rss 2 s, def 1.25 s).
        at = chart.time(due) - {'rss': 2.0, 'def': 1.25}[row['seq']] - .45
    root = Node(label)
    height = 2.35 if row['what'] != 'brute' else 3.1
    leaf = root.child(label + 'Leaf')
    leaf.shape(world.p.steel).box((0, height / 2, .06), (1.66, height, .20))
    near, open_at = (0, 0, 0), (0, height + .08, 0)
    past = min(z / 3 + .5, chart.duration - .25)
    leaf.tween(label, [('T', near, open_at, .24)], restore=past - at - .24)
    world.stage(root, label, at, x, z, y=y, wake=5, until=past + 1)


def _take6_palette(p):
    """Take 6, the headset colour rules: no cream or white surfaces, gold as trim only, no pale glow, solid panes.
    The registered level's Palette is untouched; this rework's world swaps the pale and gold roles for dark paints."""
    from ..modelkit import FLAT_BLUE, FLAT_RED, PAINT_BLUE, PAINT_GUNMETAL, PAINT_RED
    if p.modkit:
        p.white = PAINT_BLUE          # the sea city's domes and ribs, the reactor's panels: was white
        p.bone = PAINT_GUNMETAL       # sand, machine figures, arcade walls: was cream
        # Brass arches distinguish the sea city from the hot metal in the foundry.
        from ..modelkit import FLAT_GOLD, PAINT_GOLD
        p.gold = PAINT_GOLD           # brass arches and bands
        p.pale = FLAT_BLUE            # white light: a saturated blue light instead
        p.green = PAINT_BLUE          # take 7: kelp and the hunt's monster read pale mint up close (108 s)
        p.lava = FLAT_RED             # take 14: molten rock is a red light again (take 8: dark painted red)
        p.ember = FLAT_GOLD           # take 14: hot metal and embers lit gold (take 6-13: painted red)
        p.see_through = False         # the laser panes draw solid (no see-through barrier)
        p.veil = '(DoNotEdit)LiveMat_Flat_LaserVeil'
        p.haze = '(DoNotEdit)LiveMat_Flat_LaserHeart'
    return p


def row_gantries(g, rows, ducks=()):
    """Take 13: the swept rows. A gantry row is a pad under each man on its own leg (outside the lane, or on an arm
    out to a leg beside it), in a line across the whole view, stepping back where the line recedes. A
    trench row stands on decks hung below the track where the ground is cut away (`trench_voids`), the lane crossing it
    on a narrow bridge."""
    lines = defaultdict(list)
    for row in rows:
        lines[row['anchor'].rsplit(' ', 1)[1]].append(row)
    for tag, line in lines.items():
        line.sort(key=lambda r: r['x'])
        trench = line[0]['anchor'].startswith('row trench')
        if trench:
            z0 = min(stand(r)[2] for r in line)
            z1 = max(stand(r)[2] for r in line)
            sump = tag.startswith('S')
            sea = sump and tag in ('S97', 'S107')    # the sea city's sumps are lit water, the foundry's lava
            a = floor((z0 - 1) / 8) * 8 - 1 if sump else z0 - 26
            box(g, -1.12, 1.12, -.5, 0, a, z1 + 6, DARK)          # the lane's bridge over the trench
            for side in (-1, 1):
                if sump:
                    # a sump's bridge has no rail (the men below fire up past its edge), only a lit edge flush with it
                    g.side_solid(side, .98, 1.12, -.03, 0, a, z1 + 6, 'pale' if sea else 'ember')
                    continue
                g.side_solid(side, 1.12, 1.3, -.5, .25, a, z1 + 6, STEEL)
                # The bridge edges glow hot
                g.side_solid(side, 1.3, 1.36, .1, .2, a, z1 + 6, 'pale' if sea else 'ember')
            for dz in ducks if sump else ():
                if a <= dz <= z1 + 6:
                    box(g, -2.1, 2.1, -.5, 0, dz - .6, dz + .6, DARK)    # the duck bar's posts stand on a wider span
            # take 14: lava far below the cut: a red-lit sheet with hot seams, so the drop reads as a drop into the furnace
            # pass 3: the trench row's lava is near (4.5 m down) so the men stand out against its light
            low = -9.2 if sump else -4.7
            box(g, -14, 14, low, low + .2, a, z1 + 6, 'pale' if sea else 'lava')
            for k, xs in enumerate((-9.5, -5.2, -2.6, 3.1, 6.4, 10.2)):
                box(g, xs - .18, xs + .18, low + .22, low + .3, min(a + 2 + 3 * k, z1), z1 + 2 - 2 * k, 'pale' if sea else 'ember')
            for row in line:
                x, y, z = stand(row)
                deck(g, row, width=2.3, depth=1.8, thickness=.3, material=DARK)
                # take 14 pass 2/3 (the trench men were hard to pick out): a lit panel behind each man, hot gold in the
                # foundry (he stands dark against it), and his deck hung from below only (no hanger beside his body)
                if sump:
                    box(g, x - .85, x + .85, y - .3, y + 2.3, z + 1.62, z + 1.7, 'pale')
                else:
                    box(g, x - 1.25, x + 1.25, y - .3, y + 2.7, z + 1.62, z + 1.7, 'ember')
                side = 1 if x > 0 else -1
                g.side_solid(side, abs(x) + 1.15, abs(x) + 1.45, y - 6.0, y - .3, z - .16, z + 1.64, STEEL)
            continue
        for row in line:
            # take 13 round 4: a pad under each man on its own leg, not one staircase deck: the line recedes, and a
            # joined deck hid the farther men's legs behind the nearer men's decks (check_sightlines, S3)
            x, y, z = stand(row)
            box(g, x - .6, x + .6, y - .22, y, z - .3, z + .6, STEEL)
            if abs(x) > 1.4:
                box(g, x - .14, x + .14, 0, y - .22, z + .25, z + .55, DARK)              # its leg, outside the lane
            else:
                side = 1 if x >= 0 else -1                                               # over the lane: an arm out
                box(g, min(x, side * 1.8), max(x, side * 1.8), y - .36, y - .22, z + .3, z + .5, DARK)
                box(g, side * 1.8 - .14, side * 1.8 + .14, 0, y - .22, z + .25, z + .55, DARK)


def trench_voids(rows):
    """Take 13: z spans where the ground is cut for a trench row (visible ground and the floor collider)."""
    lines = defaultdict(list)
    for row in rows:
        if row.get('kind') == 'enemy' and str(row.get('anchor', '')).startswith('row trench (take 13)'):
            lines[row['anchor']].append(row)
    # take 14 pass 2: a sump ('S' lines: one or two tapped shots below the track, seen under a duck bar) opens only 2 m
    # before its man, after the bar, so the bar's posts still stand on the floor and the men round it keep their ground
    out = []
    for line in lines.values():
        z0, z1 = min(r['world_z'] for r in line), max(r['world_z'] for r in line)
        if line[0]['anchor'].rsplit(' ', 1)[1].startswith('S'):
            # the visible ground drops away in whole half-slices of 8 m (halo_ringfall.ground): the sump is the
            # half-slices its men stand in, no more
            out.append((floor((z0 - 1) / 8) * 8, ceil((z1 + 1.7) / 8) * 8))
        else:
            out.append((z0 - 16, z1 + 4))
    return out


def world(chart, modkit, design, moving=False, extra=()):
    """Take 11: `design` is the world's design (take 9's stands build the places); `extra` are the chart's own enemy
    rows (take 11), whose runways and sight corridors are kept open as well."""
    w = World(_take6_palette(Palette(modkit)), chart)
    song = design.song
    g = Geo(song.speed)
    shots = defaultdict(list)
    enemies = [r for r in design.rows if r['kind'] == 'enemy']
    for row in enemies:
        if row['role'] == 'shoot':
            shots[row['place']].append(row)

    works_end = next(p.last_bar + 1 for p in design.places if p.key == 'works')
    for place in design.places:
        a, b = song.t(place.first_bar) * song.speed, song.t(place.last_bar + 1) * song.speed
        for side in (-1, 1):
            g.side_solid(side, place.lane_half, place.lane_half + .3, -.2, .1, a, b, STEEL)
            if place.kind != 'open' and (place.kind != 'side' or side < 0) and place.key != 'door':
                g.side_solid(side, 1.75, 2.0, -.05, .68, a, b, DARK)
        if place.key in BUILDERS:
            BUILDERS[place.key](g, shots[place.key])
        if place.key == 'shaft':
            box(g, -1.8, 1.8, -.45, 0, a - 3, b + 3, DARK)
        elif place.key == 'threshold':
            overlook(g, a, b)
        elif place.key == 'door':
            pit(g, shots[place.key], song)
        elif place.key == 'lift':
            lift(g, shots[place.key], moving)
        elif place.key == 'causeway':
            causeway(g, shots[place.key], a, song.t(works_end) * song.speed)
    for row in extra:
        if row['anchor'].startswith(('return balcony (take 15b)', 'recess (take 15b)')):
            return_bay(g, row)
        elif row['anchor'].startswith('raised deck (take 11)'):
            # Take 11: a man raised over an obstacle's shell stands on a ledge built out of a pier on his side.
            x, y, z = stand(row)
            deck(g, row, width=1.8, depth=1.5, thickness=.3)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + .7, abs(x) + 1.15, -.5, y + .9, z - .16, z + 1.5, DARK)
        elif row['anchor'].startswith('lower deck (take 12)'):
            # Take 12: a walkway below the track where the floor collider is cut (the shaft, the round pit): a lit
            # deck hung from the track's edge on its side, open above so the man on it is seen and shot from above.
            x, y, z = stand(row)
            deck(g, row, width=2.4, depth=2.0, thickness=.3, material=DARK)
            side = 1 if x > 0 else -1
            g.side_solid(side, abs(x) + 1.0, abs(x) + 1.3, y - 6.0, y + .1, z - .16, z + 1.84, STEEL)
    ducks = [float(r['time']) * song.speed + .5 for r in chart.beat_data() for o in r['obstacles'] if o['type'].startswith('Limbo')]
    row_gantries(g, [r for r in extra if r['anchor'].startswith(('row gantry (take 13)', 'row trench (take 13)'))], ducks)
    approaches(g, enemies + list(extra), song)
    rank_frames(g, enemies, song)
    keep_stands_open(g, enemies + list(extra), song)
    g.models(w, {name: getattr(w.p, name) for name in (STEEL, DARK, PALE, 'ember', 'lava')}, prefix='FatesBare')
    w.geo = g
    if moving:
        if len(shots['lift']) == 3:
            moving_lift(w, shots['lift'], song)
        brute = next(r for r in shots['door'] if r['what'] == 'brute')
        hatch = next((r for r in shots['terraces'] if r['anchor'] == 'dock hatch'), None)
        opening_leaf(w, brute, chart, 'FatesBareBlastDoor')
        if hatch:
            opening_leaf(w, hatch, chart, 'FatesBareDockHatch')
        for index, row in enumerate(shots['exit'], 1):
            opening_leaf(w, row, chart, f'FatesBareShutter{index}')
    return w


def geometry(duration, song, extra_voids=()):
    from .halo_ringfall import ground

    # The base mesh drops below the shaft and the round pit. The pit retains a
    # narrow bridge at lane height with exposed steps beside it.
    voids = [(song.t(17) * song.speed, song.t(26) * song.speed), pit_span(song), *extra_voids]
    # Take 12: the floor collider (what the game's shots stop on) is cut where the visible ground drops away, so the
    # men on the lower decks under the catwalk and in the round pit can be shot (tools/check_line_of_fire.py).
    return ground(duration, voids, cut=voids)
