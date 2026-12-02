"""The town's architecture for the level `pirates`, and the kit the harbour front shares with it.

A Caribbean colonial port of the late seventeenth century: plastered houses of two storeys whose fronts stand on
the street line, a timber balcony on carved brackets in front of the upper floor, an open loggia (an upper room
with its front open to the street) where the house has one, a deep arched entrance passage at the ground floor,
iron grilles over the low windows, green shutters, red tiled roofs; a town gate with a carriage arch and two
footways; arches carrying a room or a walk across the street; arcades (portales) along the plaza with a terrace on
top. Everything an enemy stands on or comes out of is built where the chart puts the enemy: the decks follow the
raised enemies (World.seat), the doors and passages follow the floor enemies and the runners. Nothing is built
between the player's eye and an enemy or across a run (Kit.ok).

Geometry that depends on the chart is generated per building (one model each, few boxes). Models built here are
world-aligned: placed at x 0 with no yaw, x in the model is x in the world, z is measured from the placement.
"""
from math import cos, pi, sin

from ..modelkit import Node, euler
from . import pirates_places as L
from .pirates_palette import SPEED

FRONT = 4.6                         # the house fronts stand this far from the lane's middle
LANE = 2.25                         # nothing below 2.6 m nearer the middle than this
UNDER = 2.6


# ---------------------------------------------------------------- what the chart asks, and what may be built
def _hits(p0, p1, box):
    """Whether the segment p0-p1 passes through the box (x0, x1, y0, y1, z0, z1), short of its far end."""
    t0, t1 = 0.0, 1.0
    for a, b, lo, hi in ((p0[0], p1[0], box[0], box[1]), (p0[1], p1[1], box[2], box[3]), (p0[2], p1[2], box[4], box[5])):
        d = b - a
        if abs(d) < 1e-9:
            if a < lo or a > hi:
                return False
            continue
        ta, tb = (lo - a) / d, (hi - a) / d
        if ta > tb:
            ta, tb = tb, ta
        t0, t1 = max(t0, ta), min(t1, tb)
        if t0 > t1:
            return False
    return t0 < .96


class Kit:
    """The chart's enemies as the builders need them, and the test every piece of dressing passes: not in the lane
    below 2.6 m, not between the player's eye and an enemy while it is in view, not across anybody's run."""

    def __init__(self, world):
        self.world, self.p, chart = world, world.p, world.chart
        seen, self.raised = set(), []
        for x, y, z in chart.raised:
            key = (round(x, 1), round(y, 1), round(z, 1))
            if key not in seen:
                seen.add(key)
                self.raised.append((x, y, z))
        self.pops = list(L.pop_ins(chart))
        self.runs = list(L.runners(chart))
        self.spots = [(x, z) for x, _, z in L.floor_spots(chart)]
        # Every enemy as the sight-line check sees it: where it stands and how far ahead the player is at its row's
        # time (when it appears, or arrives) and half a second later.
        reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
        targets = []
        for seconds, row in chart.rows.items():
            for target in row['targets']:
                if target['enemyType'] in ('FlyingBomb', 'Mounted Enemy'):
                    continue
                col, level = (int(v) for v in target['placement'].split(','))
                off = [float(v) for v in target['enemyOffset'].split(',')]
                ahead = reach[target['distance']] + off[2]
                targets.append((col * 3 + off[0], level * 4.0 + off[1], seconds * SPEED + ahead, ahead))
        for appears, x0, z0, x1, z1, kind in self.runs:
            targets.append((x0, 0.0, z0, max(4.0, z0 - appears * SPEED)))
        self.targets = sorted(targets, key=lambda t: t[2])
        self.paths = [(x0, z0, x1, z1) for _, x0, z0, x1, z1, _ in self.runs]
        self.count = 0
        if not hasattr(world, 'port_doors'):
            world.port_doors = {}       # (x, z) of a pop-in -> (x, z) of the door it runs out of
        if not hasattr(world, 'port_ground'):
            world.port_ground = []      # (x0, x1, z0, z1, y): raised ground (the town's terrace above the beach)

    def name(self, stem):
        self.count += 1
        return f'Pirates{stem}{self.count}'

    # -- tests
    def blocks(self, box, pad=.08):
        """The enemies this box would hide from the eye while they are in view (None when it hides nobody)."""
        b = (box[0] - pad, box[1] + pad, box[2] - pad, box[3] + pad, box[4] - pad, box[5] + pad)
        for x, y, z, far in self.targets:
            if z < b[4] - .3 or z - far - .5 > b[5]:
                continue
            if b[0] <= x <= b[1] and b[4] <= z <= b[5] and b[2] <= y + .1 <= b[3]:
                continue                                    # what it stands on, or stands in
            for h in (1.04, 1.64):
                for d in (far + .4, far, far - .75, far - 1.5, far - 1.9):
                    if d > 1.0 and _hits((0.0, 1.65, z - d), (x, y + h, z), b):
                        return (x, y, z)
        return None

    def hides(self, box, pad=.1):
        """How many enemies the box would hide."""
        n = 0
        for t in self.targets:
            saved, self.targets = self.targets, [t]
            n += self.blocks(box, pad) is not None
            self.targets = saved
        return n

    def crosses(self, box, radius=.5):
        """Whether the box stands across a run (a runner's, or a figure's run out of a door)."""
        if box[2] > 2.0:
            return False
        for x0, z0, x1, z1 in self.paths:
            for k in range(9):
                f = k / 8
                x, z = x0 + (x1 - x0) * f, z0 + (z1 - z0) * f
                if box[0] - radius <= x <= box[1] + radius and box[4] - radius <= z <= box[5] + radius:
                    return True
        return False

    def lane(self, box):
        return box[2] < UNDER and box[0] < LANE and box[1] > -LANE

    def ok(self, box, lane=True):
        return not (lane and self.lane(box)) and not self.crosses(box) and self.blocks(box) is None

    def profile(self, s, za, zb, edges, at, y0, y1, stands=(), step=.5):
        """Where along za..zb a deck on side s (from an edge out to `at`, y0..y1 thick) may reach, slice by slice:
        the first of `edges` (deepest first) that hides nobody. Where somebody stands on it (`stands`, (x, z) on
        side s), the slice reaches the figure's feet whatever: as little past them as hides nobody. Returns
        [(a, b, edge)], edge None where nothing may be built."""
        n = max(1, int(round((zb - za) / step)))
        out = []
        for i in range(n):
            a, b = za + (zb - za) * i / n, za + (zb - za) * (i + 1) / n
            feet = [s * x for x, z in stands if z - .03 < b and z + .5 > a]
            if feet:
                reach = min(feet)
                tries = [e for e in edges if e <= reach - .45] + [reach - .8, reach - .45]
                pick = reach - .45
            else:
                tries, pick = edges, None
            for e in tries:
                x0, x1 = sorted((s * e, s * at))
                if self.blocks((x0, x1, y0, y1, a, b), pad=.1) is None:
                    pick = e
                    break
            if out and out[-1][2] == pick:
                out[-1] = (out[-1][0], b, pick)
            else:
                out.append((a, b, pick))
        return out

    def spot_near(self, x, z, rx=.9, rz=.9):
        return any(abs(x - a) < rx and abs(z - b) < rz for a, b in self.spots)

    # -- what stands where
    def raised_in(self, z0, z1, side=None, y=4.0):
        out = [(x, yy, z) for x, yy, z in self.raised if z0 <= z < z1 and (y is None or abs(yy - y) < .5)]
        if side is None:
            return out
        return [r for r in out if (r[0] < -1.5 if side < 0 else r[0] > 1.5)]

    def central_in(self, z0, z1):
        return [(x, y, z) for x, y, z in self.raised if z0 <= z < z1 and abs(x) <= 1.5]

    def pops_in(self, z0, z1, side=None):
        out = [(a, x, z, k) for a, x, z, k in self.pops if z0 <= z < z1 and k != 'ChuckNorris']
        if side is None:
            return out
        return [q for q in out if (q[1] < -1.0 if side < 0 else q[1] > 1.0)]

    def runs_in(self, z0, z1):
        return [r for r in self.runs if z0 <= r[2] < z1]

    def door(self, x, z, dx, dz):
        """A pop-in at (x, z) runs out of the door at (dx, dz): runs_out finds it there, and its run is kept clear."""
        self.world.port_doors[(round(x, 1), round(z, 1))] = (dx, dz)
        self.paths.append((dx, dz, x, z))


# ---------------------------------------------------------------- generated buildings
def _box(shape, s, xa, xb, ya, yb, za, zb, **more):
    """A box between xa..xb outward from the lane on side s (positive numbers), ya..yb up, za..zb along."""
    x0, x1 = sorted((s * xa, s * xb))
    shape.box(((x0 + x1) / 2, (ya + yb) / 2, (za + zb) / 2), (max(x1 - x0, .01), max(yb - ya, .01), max(zb - za, .01)), **more)


def _roof(node, p, s, front, deep, high, z0, z1, rise=2.4):
    red = node.shape(p.red)
    for k in range(5):
        y = high + rise * k / 5
        a, b = front - .45 + deep * .5 * k / 5, front + deep - deep * .5 * k / 5
        _box(red, s, a, b, y, y + rise / 5 + .04, z0 - .15, z1 + .15)
    _box(red, s, front + deep / 2 - .2, front + deep / 2 + .2, high + rise, high + rise + .22, z0 - .15, z1 + .15)


def front(world, kit, s, z0, z1, style='house', variant=0, high=7.8, at=FRONT, ground=(), upper=(), terrace=False):
    """One building on side s from z0 to z1, its front `at` metres out. `ground` and `upper`: openings (kind, za, zb)
    in the ground floor (0-4 m) and the upper floor (4 m up): 'passage' (a deep arched entrance, 3 m deep), 'door'
    (a door standing open), 'window' (a barred window); 'loggia' (an open upper room, 2.8 m deep, floor at 4 m: a
    figure stands in it), 'loading' (a warehouse's loading door, the same depth), 'shutters' (a tall window with
    shutters and a little balcony). Every other stretch of the front is wall. `terrace`: a flat roof at the top of
    the front with a parapet at the back, instead of tiles."""
    p = world.p
    root = Node(kit.name('Front'))
    kit.__dict__.setdefault('log', []).append((root.name, s, round(z0, 1), round(z1, 1), ground, upper))
    zc = (z0 + z1) / 2
    lo, hi = z0 - zc, z1 - zc
    deep = 7.0
    plaster = root.shape(p.white if variant % 2 == 0 else p.bone)
    stone, wood, black, flame, iron, green = (root.shape(m) for m in (p.stone, p.wood, p.black, p.flame, p.iron, p.green))
    low_wall = stone if style in ('warehouse', 'fort') else plaster
    up_wall = wood if style == 'warehouse' else stone if style == 'fort' else plaster

    def band(wall, ya, yb, openings, recess_top):
        cuts = sorted((za - zc, zb - zc, kind) for kind, za, zb in openings)
        z = lo
        for a, b, kind in cuts + [(hi, hi, None)]:
            if a > z:
                _box(wall, s, at, at + deep, ya, yb, z, a)
            if kind is None:
                break
            if kind == 'alley':                                                       # no wall at all: a gap
                _box(wall, s, at + 4.5, at + deep, ya, yb, a, b)
                z = b
                continue
            if kind in ('passage', 'loggia', 'loading'):
                top = ya + recess_top
                back = 3.0 if kind == 'passage' else 2.8
                _box(wall, s, at, at + deep, top, yb, a, b)                          # over the opening
                _box(wall, s, at + back, at + deep, ya, top, a, b)                    # its back wall
                _box(black, s, at + back - .05, at + back, ya + .1, top - .1, a + .2, b - .2)
                if kind == 'passage':                                                  # an arch to the opening
                    for k in range(4):
                        h = .55 * sin(pi * (k + .5) / 4)
                        w = (b - a) / 4
                        _box(wall, s, at, at + .5, top - .6 + h, top, a + k * w, a + (k + 1) * w)
                    _box(wood, s, at + back - .4, at + back - .1, ya, top - .7, a + .25, (a + b) / 2 - .05)   # gates open
                    _box(wood, s, at + .2, at + .9, ya, ya + 2.6, b - .25, b - .1, rot=None)
                else:
                    _box(wood, s, at + .35, at + back, ya - .15, ya, a, b)            # the floor, timber, set back
                    _box(flame, s, at + back - .1, at + back - .05, ya + 1.2, ya + 2.0, (a + b) / 2 - .3, (a + b) / 2 + .3)
                    if kind == 'loading':                                              # the hoist beam over it
                        m = (a + b) / 2
                        _box(wood, s, at - 1.4, at + .3, top + .5, top + .75, m - .12, m + .12)
                        _box(root.shape(p.bone), s, at - 1.25, at - 1.2, top - .9, top + .5, m - .02, m + .02)
                        _box(iron, s, at - 1.35, at - 1.1, top - 1.1, top - .9, m - .1, m + .1)
            else:
                _box(wall, s, at, at + deep, ya, yb, a, b)
                m, w = (a + b) / 2, b - a
                if kind == 'door':
                    _box(stone, s, at - .1, at, ya, ya + 2.9, a, b)                  # the surround
                    _box(black, s, at - .12, at - .1, ya, ya + 2.6, a + .2, b - .2)
                    _box(wood, s, at - .9, at - .12, ya + .05, ya + 2.5, b - .3, b - .22)   # the leaf, swung open
                    _box(flame, s, at - .35, at - .1, ya + 2.75, ya + 3.0, b + .05, b + .25)
                elif kind == 'window':
                    _box(stone, s, at - .06, at, ya + .9, ya + 2.7, a, b)
                    _box(black if (int(zc) + int(m)) % 3 else flame, s, at - .08, at - .06, ya + 1.0, ya + 2.6, a + .15, b - .15)
                    for k in range(1, 5):                                              # the iron grille, proud
                        _box(iron, s, at - .25, at - .2, ya + .95, ya + 2.65, a + k * w / 5 - .02, a + k * w / 5 + .02)
                    _box(iron, s, at - .25, at - .06, ya + .9, ya + .95, a, b)
                    _box(iron, s, at - .25, at - .06, ya + 2.65, ya + 2.7, a, b)
                elif kind == 'shutters':
                    lit = (int(zc * 3) + int(m * 7)) % 3 == 0
                    _box(flame if lit else black, s, at - .06, at, ya + .3, ya + 2.5, a + .45, b - .45)
                    _box(green, s, at - .1, at - .04, ya + .3, ya + 2.5, a + .05, a + .45)
                    _box(green, s, at - .1, at - .04, ya + .3, ya + 2.5, b - .45, b - .05)
                    _box(wood, s, at - .9, at, ya - .12, ya, a + .1, b - .1)               # a little balcony on two brackets
                    _box(iron, s, at - .9, at - .85, ya, ya + .95, a + .1, b - .1)
                    _box(iron, s, at - .9, at, ya + .9, ya + .95, a + .1, a + .15)
                    _box(iron, s, at - .9, at, ya + .9, ya + .95, b - .15, b - .1)
                    for zz in (a + .25, b - .25):
                        _box(wood, s, at - .7, at, ya - .5, ya - .12, zz - .06, zz + .06)
            z = b

    band(low_wall, 0.0, 3.8, ground, 3.2)
    z = lo
    for kind, a, b in sorted([(k, a - zc, b - zc) for k, a, b in upper if k in ('loggia', 'loading')] +
                             [('alley', a - zc, b - zc) for k, a, b in ground if k == 'alley']) + [(None, hi, hi)]:
        if a > z:
            _box(low_wall, s, at, at + deep, 3.8, 4.0, z, a)                                  # the top of the ground floor
        if b > a and kind != 'alley':
            _box(low_wall, s, at + .4, at + deep, 3.8, 4.0, max(z, a), max(z, b))
        z = max(z, b)
    band(up_wall, 4.0, high, _tidy(list(upper) + [o for o in ground if o[0] == 'alley']), 2.8)
    if style == 'warehouse':
        _box(stone, s, at - .05, at + deep, 3.9, 4.15, lo, hi)                             # the string course
    else:
        z = lo
        for kind, a, b in sorted([(k, a - zc, b - zc) for k, a, b in upper if k in ('loggia', 'loading')] +
                                 [('alley', a - zc, b - zc) for k, a, b in ground if k == 'alley']) + [(None, hi, hi)]:
            if a > z:
                _box(stone, s, at - .12, at + deep, 3.88, 4.0, z, a)                     # the string course
            z = max(z, b)
        z = lo
        for a, b in sorted((a - zc, b - zc) for k, a, b in ground if k in ('alley', 'passage')) + [(hi, hi)]:
            if a > z:
                _box(stone, s, at - .05, at + deep, 0, .45, z, a)                         # the plinth
            z = max(z, b)
        for z in (lo, hi):                                                                 # quoins at the corners
            for y in range(0, int(high), 1):
                if any(min(abs(a - zc - z), abs(b - zc - z)) < .6 for k, a, b in (ground if y < 4 else upper)):
                    continue
                _box(stone, s, at - .06, at + .4, y + .05, y + .5, z - .3 if z == hi else z, z if z == hi else z + .3)
    if terrace or style == 'fort':
        _box(up_wall, s, at - .1, at + deep, high, high + .3, lo, hi)
        _box(up_wall, s, at + deep - .6, at + deep, high + .3, high + 1.2, lo, hi)
        if style == 'fort':                                                                # merlons along the top
            z = lo + .4
            while z < hi - 1:
                _box(stone, s, at, at + .9, high + .3, high + 1.3, z, z + 1.1)
                z += 2.2
    else:
        gaps = sorted((a - zc, b - zc) for k, a, b in ground if k == 'alley')
        z = lo
        for a, b in gaps + [(hi, hi)]:
            if a - z > .3:
                _box(up_wall, s, at - .25, at + deep, high - .25, high, z, a)               # the cornice
                _roof(root, p, s, at, deep, high, z, a, 2.0 + .4 * (variant % 3))
            z = max(z, b)
    name = root.name
    world.models[name] = root
    world.put(name, 0.0, zc)
    for kind, za, zb in upper:
        if kind in ('loggia', 'loading'):
            world.seat(s * at, s * (at + 2.8), za + .1, zb - .1, 4.0)
    return name


def _tidy(openings):
    """Openings that overlap become one, of the kind that matters most."""
    rank = {'alley': 0, 'passage': 1, 'loggia': 1, 'loading': 1, 'door': 2, 'window': 3, 'shutters': 3}
    out = []
    for kind, a, b in sorted(openings, key=lambda o: o[1]):
        if out and a < out[-1][2] + .3:
            k0, a0, b0 = out[-1]
            out[-1] = (k0 if rank.get(k0, 5) <= rank.get(kind, 5) else kind, a0, max(b0, b))
        else:
            out.append((kind, a, b))
    return out


def openings(kit, s, z0, z1, wants_ground, wants_upper, at=FRONT, step=2.6, fill_ground='window', fill_upper='shutters'):
    """Openings for a front: those asked for, then windows wherever a stretch of wall is long enough."""
    def fill(wants, kind, width):
        got = sorted(wants, key=lambda o: o[1])
        free, z = [], z0 + .6
        for k, a, b in got + [(None, z1 - .6, z1)]:
            while z + width <= a - .5:
                free.append((kind, z, z + width))
                z += width + step - 1.2
            z = max(z, b + .6)
        return got + free
    return fill(wants_ground, fill_ground, 1.3), fill(wants_upper, fill_upper, 1.5)


def deck(world, kit, s, spans, at=FRONT, style='timber', y=4.0):
    """Balconies and galleries at y on side s: spans (za, zb, edge) reach from the front out to `edge` metres from
    the lane's middle. Timber decks on carved brackets (on posts where they reach far), or stone ones on corbels."""
    p = world.p
    pieces = []
    for za, zb, edge in spans:
        stands = [(x, z) for x, yy, z in kit.raised_in(za - .1, zb + .1, None, y) if s * x >= edge - .01]
        mid = (edge + at) / 2
        for a, b, e in kit.profile(s, za, zb, [edge, mid, at - .7] if at - edge > 1.4 else [edge], at, y - .45, y + .05, stands):
            held = any(z - .03 < b and z + .5 > a for x, z in stands)
            if e is not None and (b - a > .4 or held):
                pieces.append((a, b, e))
    for za, zb, edge in pieces:
        root = Node(kit.name('Deck'))
        kit.__dict__.setdefault('log', []).append((root.name, s, round(za, 2), round(zb, 2), edge, at))
        zc = (za + zb) / 2
        a, b = za - zc, zb - zc
        mat = p.stone if style == 'stone' else p.wood
        top, beam, flame, bone = root.shape(mat), root.shape(p.wood), root.shape(p.flame), root.shape(p.bone)
        _box(top, s, edge, at + .1, y - .13, y - .04, a, b)                                  # thin planks: no lip to hide feet
        for k in range(1, int((at - edge) / .5)):
            _box(bone, s, edge + k * .5 - .015, edge + k * .5 + .015, y - .04, y - .034, a + .05, b - .05)   # plank seams
        z = a + .3
        while z < b - .1:                                                                    # joists or corbels under it
            if style == 'stone':
                for k in range(3):
                    _box(top, s, at - .2 - k * .5 * (at - edge) / 1.5, at, y - .4 - k * .35, y - .18 - k * .35, z - .2, z + .2)
            else:
                _box(beam, s, min(at, edge + .8), at, y - .35, y - .13, z - .08, z + .08)
            z += 1.2 if style != 'stone' else 1.6
        reach = at - edge
        for zz in (a + .25, b - .25):                                                       # brackets at its ends
            if reach > .6:
                low = max(UNDER + .1, y - .4 - reach * .8)
                box = (min(s * at, s * (edge + .9)), max(s * at, s * (edge + .9)), low, y - .35, zc + zz - .1, zc + zz + .1)
                if kit.ok(box):
                    beam.tube((s * at, low, zz), (s * (edge + .9), y - .35, zz), .09, sides=4)
        if reach > 1.0:
            m = (edge + .5)
            box = (min(s * m, s * (m + .3)), max(s * m, s * (m + .3)), y - 1.3, y - .4, zc - .2, zc + .2)
            if kit.ok(box):                                                                   # a lantern hung under it
                flame.box((s * (m + .15), y - 1.0, 0), (.22, .3, .22))
                root.shape(p.iron).tube((s * (m + .15), y - .85, 0), (s * (m + .15), y - .42, 0), .02, sides=3)
        world.models[root.name] = root
        world.put(root.name, 0.0, zc)
        world.seat(s * edge, s * at, za, zb, y)


def covered(world, x, y, z):
    """Whether a deck recorded with World.seat really is under the feet at (x, y, z) (no margin)."""
    return any(x0 - .05 <= x <= x1 + .05 and z0 + .2 <= z <= z1 - .2 and abs(y - top) < .3 for x0, x1, z0, z1, top in world.decks)


def spans_for(kit, s, items, at=FRONT, least=None, before=.05, after=1.6, merge=1.2):
    """The deck spans (za, zb, edge) that carry the raised enemies `items` on side s, one span per group."""
    spans = []
    for x, y, z in sorted(items, key=lambda r: r[2]):
        edge = max(.9, min(abs(x) - .8, at - 1.2 if least is None else least))
        za, zb = z - before, z + after
        if spans and za - spans[-1][1] < merge:
            pa, pb, pe = spans[-1]
            spans[-1] = (pa, max(pb, zb), min(pe, edge))
        else:
            spans.append((za, zb, edge))
    return spans


def cover(world, kit, x, y, z, model, size=(1.2, 1.4, 1.2), behind=True):
    """Something solid within 2 m of an enemy at (x, y, z), beside or behind it: the first place that hides nobody
    and crosses no run. Returns whether it found one."""
    s = -1 if x < 0 else 1
    w, h, d = size
    tries = [(abs(x) + 1.15, z + .9), (abs(x) + 1.15, z + .1), (abs(x) + .2, z + 1.5), (abs(x) + 1.4, z - .6),
             (abs(x) - .6, z + 1.6)]
    for ax, az in tries:
        box = (s * ax - w / 2, s * ax + w / 2, y, y + h, az - d / 2, az + d / 2)
        box = (min(box[0], box[1]), max(box[0], box[1])) + box[2:]
        if kit.ok(box):
            world.put(model, s * ax, az, y, 0 if s < 0 else 180)
            return True
    return False


def bridge(world, kit, z0, z1, y=4.0, left=FRONT, right=FRONT, style='stone', parapet=True, arch=3.4, walls=True):
    """A walk across the street at y from z0 to z1 (bridge_piece), in pieces where a whole one would hide somebody
    beyond it: a deck across the lane hides a raised enemy three to six metres further on."""
    for x, yy, z in kit.raised_in(z0, z1):
        if x < 0:
            left = max(left, -x + .8)
        else:
            right = max(right, x + .8)
    central = [z for x, yy, z in kit.raised_in(z0 - .1, z1 + .1, None, y) if abs(x) <= 1.5]
    n = max(1, int(round((z1 - z0) / .5)))
    kinds, chosen = [], {}
    for i in range(n):
        a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        clear = kit.blocks((-left, right, 2.75 if arch and style == 'stone' else y - .5, y + .05, a, b), pad=.03) is None
        full = clear
        if not clear:
            for x, yy, z in kit.raised_in(a - .45, b + .45, None, y):
                if abs(x) <= 1.5:                                     # a figure over the lane: reach it from one side
                    if (x, z) not in chosen:                                   # the side that hides fewest
                        chosen[(x, z)] = sorted((kit.hides(box + (y - .5, y + .05, z - .3, z + .6)), side) for side, box
                                                in ((-1, (-left, x + .45)), (1, (x - .45, right))))[0][1]
                    full = ('one', chosen[(x, z)], x)
        if kinds and kinds[-1][2] == full:
            kinds[-1] = (kinds[-1][0], b, full)
        else:
            kinds.append((a, b, full))
    widths = {-1: 2.3, 1: 2.3}
    for a, b, full in kinds:
        arch_here = arch if style == 'stone' else None
        if isinstance(full, tuple):                                 # a gallery thrust out over the street on beams
            _, side, x = full
            near = [z for xx, yy, z in kit.raised_in(a - .45, b + .45, None, y) if side * xx >= side * x - .8]
            a, b = min([a] + [z - .05 for z in near]), max([b] + [z + .6 for z in near])
            deck(world, kit, side, [(a, b, side * x - .8)], at=left if side < 0 else right,
                 style='stone' if style == 'stone' else 'timber', y=y)
            continue
        if full and (b - a >= .9 or any(z - .45 < b and z + .45 > a for z in central)):
            widths = bridge_piece(world, kit, a, b, y, left, right, style, parapet and b >= z1 - .01, arch_here, walls)
    for side, out in ((-1, left), (1, right)):                  # and what the figures at its sides stand on
        items = [(x, yy, z) for x, yy, z in kit.raised_in(z0 - .1, z1 + .1, side, y) if not covered(world, x, yy, z)]
        if items:
            deck(world, kit, side, [(z - .05, z + .6, abs(x) - .8) for x, yy, z in items], at=out,
                 style='stone' if style == 'stone' else 'timber', y=y)
    return widths


def bridge_piece(world, kit, z0, z1, y=4.0, left=FRONT, right=FRONT, style='stone', parapet=True, arch=3.4, walls=True):
    """A walk across the street at y, from z0 to z1, carried on an arch: the town gate, a room over the street, the
    fort's gate. The arch's piers stand outside the lane and outside every floor spot and run; the side walls of the
    passage close in to 2.3 m where nothing stands."""
    p = world.p
    root = Node(kit.name('Bridge'))
    zc = (z0 + z1) / 2
    a, b = z0 - zc, z1 - zc
    mat = root.shape({'stone': p.stone, 'timber': p.wood}.get(style, p.white))
    wood, flame, iron = root.shape(p.wood), root.shape(p.flame), root.shape(p.iron)
    spring = 2.75
    widths = {}
    for s, out in ((-1, left), (1, right)):
        need = [abs(x) for x, z in kit.spots if z0 - 1.2 <= z <= z1 + 1.2 and x * s > 1.0]
        need += [abs(x) for x0, zz0, x1, zz1 in kit.paths for x, z in ((x0, zz0), (x1, zz1)) if z0 - 1.5 <= z <= z1 + 1.5 and x * s > 1.0]
        inner = max([2.3] + [n + .75 for n in need])
        widths[s] = inner
        if walls and inner < out - .3:
            for pa, pb, e in kit.profile(s, z0, z1, [inner], out, 0, y - .45):                # the passage's walls
                if e is not None:
                    _box(mat, s, inner, out + .3, 0, y - .2, pa - zc, pb - zc)
                else:
                    _box(mat, s, out - .6, out + .3, 0, y - .2, pa - zc, pb - zc)
        else:
            n = max(1, int(round((b - a - .6) / 4.0)))
            for j in range(n + 1):
                zz = a + .3 + (b - a - .6) * j / n                                          # trestles at the front line only
                box = (min(s * (out - .6), s * (out + .3)), max(s * (out - .6), s * (out + .3)), 0, y, zc + zz - .3, zc + zz + .3)
                if kit.ok(box, lane=False):
                    _box(mat, s, out - .6, out + .3, 0, y - .2, zz - .3, zz + .3)
        iron.tube((s * (inner - .05), spring + .2, a + .4), (s * (inner - .5), spring + .2, a + .4), .03, sides=3)
        flame.box((s * (inner - .5), spring - .05, a + .4), (.2, .3, .2))
    span = widths[-1] + widths[1]
    for k in range(8 if arch else 0):                                                       # the arch's soffit and face
        u0, u1 = pi * k / 8, pi * (k + 1) / 8
        xa, xb = -cos(u0) * span / 2 + (widths[1] - widths[-1]) / 2, -cos(u1) * span / 2 + (widths[1] - widths[-1]) / 2
        h = max(arch - spring, .2)
        ya, yb = spring + h * sin(u0), spring + h * sin(u1)
        x0, x1 = min(xa, xb), max(xa, xb)
        bottom = min(ya, yb)
        mat.box(((x0 + x1) / 2, (bottom + y - .2) / 2, 0), (x1 - x0 + .02, y - .2 - bottom, b - a))
        root.shape(p.stone).box(((x0 + x1) / 2, bottom + .2, a - .06), (x1 - x0 + .05, .4, .12))      # the archivolt
    if not arch:                                                                             # a timber deck on beams
        zz = a + .2
        while zz < b:
            wood.box(((right - left) / 2, y - .42, zz), (left + right + .4, .25, .22))
            zz += 1.1
        wood.box(((right - left) / 2, y - .5, a + .1), (left + right + .4, .35, .2))
    mat.box(((right - left) / 2, y - .1, 0), (left + right + .6, .2, b - a))                                  # the walk
    mat.box(((right - left) / 2, y - .3, a + .05), (left + right + .6, .2, .2))                                # a cordon on its face
    if parapet:
        box = (-left, right, y, y + 1.0, z1 - .5, z1)
        if kit.blocks(box) is None:
            mat.box(((right - left) / 2, y + .5, b - .25), (left + right + .6, 1.0, .5))
        else:
            for s, out in ((-1, left), (1, right)):
                mat.box((s * (out - .6), y + .5, b - .25), (1.8, 1.0, .5))
    world.models[root.name] = root
    world.put(root.name, 0.0, zc)
    world.seat(-left, right, z0, z1, y)
    return widths


# ---------------------------------------------------------------- small pieces (face on +x)
def crates(node, p, variant=0):
    """Cargo on the quay or a gallery: crates, a sack and a barrel, about 1.2 x 1.2 m and 1.4 m high."""
    wood, bone, iron = node.shape(p.wood), node.shape(p.bone), node.shape(p.iron)
    wood.box((0, .35, -.25), (.75, .7, .7))
    wood.box((.05, .35, .4), (.7, .7, .55), rot=euler(y=12))
    wood.box((0, 1.0, -.1), (.65, .6, .65), rot=euler(y=-8 + variant * 20))
    for z in (-.25,):
        iron.box((-.38, .35, z), (.02, .7, .06))
    bone.dome((.05, .7, .4), (.3, .25, .25), sides=5, bands=2, sweep=180)
    if variant % 2:
        wood.lathe((-.1, 1.3, -.1), (-.1, 1.75, -.1), ((0, .2), (.5, .24), (1, .2)), sides=6)


def barrels(node, p, variant=0):
    wood, iron = node.shape(p.wood), node.shape(p.iron)
    for x, z, y in ((0, -.35, 0), (0, .35, 0), (.05, 0, .88)):
        wood.lathe((x, y, z), (x, y + .88, z), ((0, .3), (.5, .36), (1, .3)), sides=7)
        iron.lathe((x, y + .2, z), (x, y + .26, z), ((0, .33), (1, .33)), sides=7)


def screen(node, p):
    """A louvred timber screen across the end of a gallery, the way neighbours' galleries are parted."""
    wood, green = node.shape(p.wood), node.shape(p.green)
    wood.box((0, 1.1, 0), (1.3, 2.2, .12))
    for k in range(7):
        green.box((0, .25 + k * .3, -.07), (1.15, .06, .03))
    wood.box((0, 2.25, 0), (1.4, .1, .2))


def wall_lantern(node, p):
    iron, flame = node.shape(p.iron), node.shape(p.flame)
    iron.tube((0, 0, 0), (-.55, 0, 0), .03, sides=3)
    iron.tube((-.55, 0, 0), (-.55, -.25, 0), .015, sides=3)
    flame.lathe((-.55, -.65, 0), (-.55, -.25, 0), ((0, .1), (.5, .17), (1, .08)), sides=5)


def stair(node, p, rise=4.0, run=4.4, wide=1.2, mat='stone'):
    """A straight stair along +z up to a landing at `rise`, against a wall on its -x... built as solid steps."""
    m = node.shape(p.stone if mat == 'stone' else p.wood)
    steps = 10
    for k in range(steps):
        y = rise * (k + 1) / steps
        m.box((0, y / 2, -run / 2 + run * (k + .5) / steps), (wide, y, run / steps + .01))
    node.shape(p.iron).tube((wide / 2, 1.0, -run / 2), (wide / 2, rise + 1.0, run / 2), .03, sides=3)


# ---------------------------------------------------------------- the town
def town(world, kit, z0, z1, quay=None):
    """The street from the gate (z0) to the plaza's arcades and on to the harbour gate (z1). Returns the stretches
    (z from, z to) the arcades take, so the harbour can carry them on."""
    from .pirates_port import _cobbles
    p = world.p
    cobbles = world.model('PiratesCobbles', _cobbles)
    z = z0 - 6.0
    while z < z1:
        world.put(cobbles, 0, z + 4.0)
        z += 8.0
    crate = [world.model(f'PiratesCrates{v}', crates, v) for v in range(2)]
    cask = world.model('PiratesCasks', barrels)
    scr = world.model('PiratesScreen', screen)
    lamp = world.model('PiratesWallLantern', wall_lantern)

    # Arches over the street: the gate (the first raised enemy over the lane), each other raised enemy over the
    # lane, and each cluster of guards' starts (they charge out from under it).
    arches = []
    for x, y, z in kit.central_in(z0, z1):
        arches.append([z - .9, z + 3.0 if not arches else z + 1.8, y])
    for appears, x0, zs, x1, ze, kind in kit.runs_in(z0, z1):
        if kind == 'Shield' or abs(x0) < 1.0:
            arches.append([zs - 1.5, zs + .8, 4.0])
    arches.sort()
    merged = []
    for a in arches:
        if merged and a[0] < merged[-1][1] + 2.5:
            merged[-1][1] = max(merged[-1][1], a[1])
        else:
            merged.append(list(a))
    gate = merged[0] if merged and merged[0][0] < z0 + 12 else [z0 + 3.0, z0 + 8.0, 4.0]
    if merged and merged[0] is not gate and gate not in merged:
        merged.insert(0, gate)
    elif not merged:
        merged = [gate]
    for appears, x, z, kind in kit.pops_in(z0 - 6.0, gate[0]):                  # out through the gate's footways
        if (round(x, 1), round(z, 1)) not in kit.world.port_doors:
            kit.door(x, z, (-1 if x < 0 else 1) * 3.4, gate[0] + .5)
    # The arcades of the plaza: from the first obstacle after the last arch to z1.
    obstacles = [float(r['time']) * SPEED + .5 for r in world.chart.beat_data() if r['obstacles']]
    arcade0 = min([z for z in obstacles if z > merged[-1][1] + 1.0 and z > z0 + 30] or [z1]) - 3.0
    built = []
    for k, (a, b, y) in enumerate(merged):
        if a >= arcade0 - 1:
            break
        widths = bridge(world, kit, a, b, y=4.0, style='stone' if k == 0 else 'plaster', arch=3.6 if k == 0 else 3.4)
        built.append((a, b))
        if k == 0:                                                                      # the gate's towers and wall
            for s in (-1, 1):
                world.put(world.model('PiratesGateTower', _gate_tower), s * 6.5, a + 2.2, 0, 0 if s < 0 else 180)
    # The fronts between the arches, each side: buildings of 6-9 m, openings where the chart needs them.
    for s in (-1, 1):
        z = built[0][1] if built else z0
        k = 0
        edges = [b for a, b in built[1:]] + [arcade0]
        starts = [a for a, b in built[1:]] + [arcade0]
        for stop, resume in zip(starts, edges):
            while z < stop - 2.0:
                width = min((7.0, 6.0, 8.5, 6.5)[(k + (s > 0)) % 4], stop - z)
                if stop - (z + width) < 3.0:
                    width = stop - z
                width = _fit(kit, s, z, width, stop)
                _street_front(world, kit, s, z, z + width, k, crate, cask, scr, lamp)
                z += width
                k += 1
            z = resume
        end = z1 if quay is None or s < 0 else min(z1, quay)
        _arcade_side(world, kit, s, arcade0, end, crate, scr, lamp)
        if end < z1:                                                              # a low market hall on the quay
            _arcade_side(world, kit, s, end, z1, crate, scr, lamp, high=5.4, terrace=True)
    return built, (arcade0, z1)


def _fit(kit, s, z, width, stop):
    """A front's width moved so that its end does not cut through the loggia or passage of an enemy standing
    deeper than the fronts (they are 4 m long round the enemy)."""
    deep = [zz for x, y, zz in kit.raised_in(z - 5, stop + 5, s) if abs(x) > FRONT - .5]
    deep += [zz for x, zz in kit.spots if z - 5 <= zz < stop + 5 and x * s > FRONT - .6]
    for _ in range(6):
        end = z + width
        bad = [d for d in deep if d - 5.4 < end < d + 1.6]
        if not bad or end >= stop - .01:
            break
        d = bad[0]
        width = (d + 1.7 - z) if d + 1.7 - z <= stop - z else (d - 5.5 - z)
        if width < 3.0:
            width = min(stop - z, d + 1.7 - z)
    return max(1.0, min(width, stop - z))


def _gate_tower(node, p):
    """A tower of the town wall beside the gate (face on +x): stone, a cordon, merlons, a lantern; the wall going
    off from its back."""
    stone, flame, iron = node.shape(p.stone), node.shape(p.flame), node.shape(p.iron)
    stone.box((-2.5, 3.7, 0), (5.0, 7.4, 5.2), taper=(.92, .92))
    stone.box((-2.5, 7.5, 0), (5.4, .3, 5.6))
    for x, z in ((-.2, -2.4), (-.2, 0), (-.2, 2.4), (-2.5, -2.6), (-4.8, -2.6), (-2.5, 2.6), (-4.8, 2.6)):
        stone.box((x, 8.2, z), (.6, 1.1, .7))
    stone.box((-8.0, 2.6, 0), (6.0, 5.2, 3.0))                                             # the wall running off
    iron.tube((.05, 5.0, 1.8), (.6, 5.0, 1.8), .03, sides=3)
    flame.box((.6, 4.75, 1.8), (.22, .3, .22))
    node.shape(p.black).box((.02, 5.5, -1.0), (.05, .9, .25))                                # an arrow slit


def _street_front(world, kit, s, z0, z1, k, crate, cask, scr, lamp, style='house', high=None):
    """One house on the street, and what the chart needs of it: a balcony out to every raised enemy in front of
    it, a loggia for one standing deeper than the front, a passage for a floor enemy standing deeper, a door for
    each pop-in (it runs out of it) and beside each runner's start."""
    ground, upper, spans = [], [], []
    shallow = []
    deep_kind = 'loading' if style == 'warehouse' else 'loggia'
    for x, y, z in kit.raised_in(z0 - 1.5, z1 + 5.5, s):                   # loggias, also for a neighbour's figure
        if abs(x) > FRONT - .5:
            a, b = max(z0, z - 5.0), min(z1, z + 1.0)
            if b - a > .3:
                upper.append((deep_kind, a, b))
        elif z0 - .4 <= z < z1 + .4 and not covered(world, x, y, z):
            shallow.append((x, y, z))
    popped = {(round(x, 1), round(z, 1)) for _, x, z, _ in kit.pops}
    for x, z in kit.spots:                                                  # passages (an alley for one who drops)
        if z0 - 3.0 <= z < z1 + 4.8 and x * s > FRONT - .6:
            a, b = max(z0, z - 4.4), min(z1, z + 1.2)
            if b - a > .3:
                ground.append(('passage', a, b) if (round(x, 1), round(z, 1)) in popped else ('alley', a, min(z1, z + 3.0)))
    for appears, x, z, kind in kit.pops_in(z0 - .5, z1 + .5, s):
        if abs(x) > FRONT - .6:
            kit.door(x, z, s * (FRONT + 2.5), z)
        else:
            dz = max(z0 + .6, min(z1 - 1.8, z - 1.6))
            if not any(a - .3 < dz + 1.2 and dz < b + .3 for _, a, b in ground):
                ground.append(('door', dz, dz + 1.2))
                kit.door(x, z, s * (FRONT - .4), dz + .6)
    pops = {(round(x, 1), round(z, 1)) for _, x, z, _ in kit.pops}
    ground, upper = _tidy(ground), _tidy(upper)
    for appears, x0, zs, x1, ze, kind in kit.runs_in(z0 - .5, z1 + .5):
        if x0 * s > 1.5 and kind != 'Shield':
            dz = max(z0 + .6, min(z1 - 1.8, zs - .6))
            if not any(a - .3 < dz + 1.2 and dz < b + .3 for _, a, b in ground):
                ground.append(('door', dz, dz + 1.2))
    g, u = openings(kit, s, z0, z1, ground, upper, fill_ground='window' if style in ('house', 'warehouse') else 'none')
    g = [o for o in g if o[0] != 'none']
    # Upper windows' little balconies must not hide anybody, nor stand where a gallery goes.
    keep = []
    for kind, a, b in u:
        if kind == 'shutters':
            if style == 'fort' or kit.blocks((min(s * FRONT, s * (FRONT - .9)), max(s * FRONT, s * (FRONT - .9)), 3.8, 5.0, a, b)) is not None:
                kind = 'plain'
        keep.append((kind, a, b))
    u = [(kind, a, b) for kind, a, b in keep if kind != 'plain']
    variant = k + (s > 0)
    front(world, kit, s, z0, z1, style, variant, high=high or (7.8, 8.4, 7.6, 9.0)[variant % 4], ground=g, upper=u)
    spans = [sp for sp in spans_for(kit, s, shallow) if True]
    deck(world, kit, s, spans, style='stone' if style == 'fort' else 'timber')
    for x, y, z in shallow:
        if abs(x) < FRONT - 2.0:
            cover(world, kit, x, y, z, scr, size=(1.3, 2.3, .3))
    for appears, x, z, kind in kit.pops_in(z0 - .5, z1 + .5, s):
        if abs(x) < FRONT - 2.0:
            cover(world, kit, x, 0.0, z, crate[k % 2])
    # Lanterns on the front between the openings, out of everybody's way.
    for zz in (z0 + 1.0, z1 - 1.0):
        box = (min(s * FRONT, s * (FRONT - .7)), max(s * FRONT, s * (FRONT - .7)), 2.5, 3.2, zz - .2, zz + .2)
        if kit.ok(box):
            world.put(lamp, s * FRONT, zz, 3.2, 0 if s < 0 else 180)


def _arcade_side(world, kit, s, z0, z1, crate, scr, lamp, at=FRONT, style='house', high=None, terrace=False):
    """Arcades (portales) along the plaza on side s from z0 to z1: stone piers at 2.6 m from the lane's middle,
    arches between them, the houses behind, and on top a terrace from the piers to the fronts that carries every
    raised enemy on that side. The piers stand clear of every sight line and run."""
    p = world.p
    z = z0
    k = 0
    while z < z1 - 1.0:
        width = min(8.0, z1 - z)
        if z1 - (z + width) < 3.0:
            width = z1 - z
        za, zb = z, z + width
        g, u = openings(kit, s, za, zb, [], [], at=at, fill_ground='door' if k % 2 else 'window')
        if high is not None and high < 7:
            u = []
        front(world, kit, s, za, zb, style, k + 3 + (s > 0), high=high or (8.2, 9.4)[k % 2], ground=g, at=at, terrace=terrace,
              upper=[o for o in u if kit.blocks((min(s * at, s * (at - .9)), max(s * at, s * (at - .9)), 3.8, 5.0, o[1], o[2])) is None])
        root = Node(kit.name('Arcade'))
        zc = (za + zb) / 2
        stone = root.shape(p.white if (k + (s > 0)) % 2 else p.bone)
        grey = root.shape(p.stone)
        edge = 2.25
        stands = [(x, zz) for x, yy, zz in kit.raised_in(za - .5, zb + .5, s)]
        open_ = []
        for pa, pb, e in kit.profile(s, za, zb, [edge, 3.4, at - .9], at, 2.7, 4.05, stands):
            if e is None:
                open_.append((pa, pb))
                continue
            _box(stone, s, e, at + .1, 3.72, 4.0, pa - zc, pb - zc)                              # the terrace
            _box(grey, s, e - .05, at + .1, 3.95, 4.03, pa - zc, pb - zc)
            if e <= edge + .01:
                _box(stone, s, e, e + .5, 3.4, 3.72, pa - zc, pb - zc)                           # the arcade's beam
            else:
                open_.append((pa, pb))
            world.seat(s * e, s * at, pa, pb, 4.0)
        piers = []
        pz = za + .4
        while pz < zb - .2:
            box = (min(s * 2.5, s * 3.2), max(s * 2.5, s * 3.2), 0, 3.5, pz - .35, pz + .35)
            if kit.ok(box) and not kit.spot_near(s * 2.85, pz, 1.1, 1.3):
                piers.append(pz)
            pz += 3.0
        for pz in piers:
            _box(stone, s, 2.5, 3.2, 0, 3.4, pz - .35 - zc, pz + .35 - zc)
            _box(grey, s, 2.45, 3.25, 0, .4, pz - .4 - zc, pz + .4 - zc)
            _box(grey, s, 2.45, 3.25, 2.55, 2.7, pz - .4 - zc, pz + .4 - zc)                     # the capital
        for pa, pb in [(pa, pb) for pa, pb in zip(piers, piers[1:]) if not any(oa < pb and ob > pa for oa, ob in open_)]:
            for j in range(4):
                u0, u1 = pi * j / 4, pi * (j + 1) / 4
                za_, zb_ = pa + .35 + (pb - pa - .7) * (1 - cos(u0)) / 2, pa + .35 + (pb - pa - .7) * (1 - cos(u1)) / 2
                h = 2.7 + .55 * min(sin(u0), sin(u1))
                _box(stone, s, 2.5, 3.2, h, 3.4, za_ - zc, zb_ - zc)
        world.models[root.name] = root
        world.put(root.name, 0.0, zc)
        for x, y, zz in kit.raised_in(za - .1, zb + .1, s):
            if abs(x) < at - 2.0:
                cover(world, kit, x, y, zz, scr, size=(1.3, 2.3, .3))
        for pz in piers[1::2]:
            box = (min(s * at, s * (at - .7)), max(s * at, s * (at - .7)), 2.4, 3.0, pz - .2, pz + .2)
            if kit.ok(box):
                world.put(lamp, s * at, pz + 1.5, 2.9, 0 if s < 0 else 180)
        k += 1
        z = zb


def finish(world, kit, z0, z1):
    """Last pass over the stretch: something solid beside every enemy that has no wall near it (a cask on a
    gallery, cargo by a door), and cargo stacked either side of the road where guards charge out with no arch over
    them. Each piece only where it hides nobody and crosses no run."""
    cask = world.model('PiratesCasks', barrels)
    crate = [world.model(f'PiratesCrates{v}', crates, v) for v in range(2)]
    fronts = [(e[1], e[2], e[3]) for e in getattr(kit, 'log', ()) if e[0].startswith('PiratesFront')]

    def walled(x, z):
        s = -1 if x < 0 else 1
        return any(fs == s and fa - .5 <= z <= fb + .5 for fs, fa, fb in fronts) and FRONT - abs(x) <= 1.8

    for x, y, z in kit.raised_in(z0, z1, None):
        if not walled(x, z):
            cover(world, kit, x, y, z, cask, size=(1.3, 1.8, 1.3))
    for appears, x, z, kind in kit.pops_in(z0, z1):
        if not walled(x, z):
            cover(world, kit, x, 0.0, z, crate[int(z) % 2])
    for appears, x0, zs, x1, ze, kind in kit.runs_in(z0, z1):
        if kind == 'Shield' and not any(d[2] <= zs <= d[3] and d[0] < 0 < d[1] for d in world.decks):
            for s in (-1, 1):
                for dz in (.4, -.4, 1.2):
                    box = (min(s * 2.35, s * 3.65), max(s * 2.35, s * 3.65), 0, 1.6, zs + dz - .65, zs + dz + .65)
                    if kit.ok(box):
                        world.put(crate[(int(zs) + (s > 0)) % 2], s * 3.0, zs + dz, 0, 0 if s < 0 else 180)
                        break
