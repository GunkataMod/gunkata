"""The freeway's structures of System Failure: sign bridges with walkways, roadside furniture, the flyover, the
trailer's load, placed round the chart's own enemies. Called from matrix.world_of before matrix_places.freeway.

- Sign bridges (and cantilever sign structures) carry every raised enemy of the freeway: a grating walkway at 4.0 m
  on the near side of the truss, the green signs lifted above and behind it, so a figure reads against a sign.
  Spots less than 1.6 m apart share one bridge with a deeper walkway; spots of a few metres apart on opposite sides
  get two cantilevers from either side, staggered, rather than two bridges in a row. The overpass's deck is a deck
  too.
- The trailer's roof is left bare (the film's fight on top of a truck): its enemies land on it from a leap off a car
  alongside (matrix.world_of).
- The roadside: a tall concrete barrier along the raised lane's inner edge (gaps where the police riders and the
  leaps are), crash cushions at the bridges' median legs, call boxes, and an interchange flyover high over the road
  where the guards of the long run start.
"""
from . import matrix_models as M
from .matrix_palette import ROAD, SPEED

LANDS = 1.8                 # the trailer is under the player this long before bar 96 (the leap lands on it; its guards appear on it)

WALK_Y = 4.0                    # the walkway's top: a raised enemy's feet
RIGHT_LEG = M.RAMP_OUT + .6     # the right legs stand beyond the raised lane, as the stock gantry's do
TRUSS_DEEP = .9                 # the box truss behind the walkway, along z
SIGN_LOW, SIGN_HIGH = 4.6, 6.4
FLYOVER_LOW = 8.5               # the flyover's underside


# ---------------------------------------------------------------- models
def _sign(node, p, x, wide, z, variant=0):
    """A green guide sign facing the approaching player (-z), its face at `z`: a white border, lines of white
    lettering, an arrow tab."""
    middle, high = (SIGN_LOW + SIGN_HIGH) / 2, SIGN_HIGH - SIGN_LOW
    node.shape(p.green).box((x, middle, z + .04), (wide, high, .08))
    node.shape(p.white).box((x, middle, z - .005), (wide - .12, high - .12, .01))
    node.shape(p.green).box((x, middle, z - .012), (wide - .22, high - .22, .01))
    white = node.shape(p.white)
    for k in range(3 if variant % 2 else 2):
        white.box((x - .25 + .2 * (k % 2), SIGN_HIGH - .45 - .38 * k, z - .02), (wide * (.62 - .1 * k), .15, .01))
    tab = x + (wide / 2 - .45) * (1 if variant % 3 else -1)
    white.box((tab, SIGN_LOW + .35, z - .02), (.12, .4, .01))                       # the arrow: a shaft and a head
    white.box((tab, SIGN_LOW + .58, z - .02), (.34, .1, .01))
    node.shape(p.steel).box((x, SIGN_HIGH + .06, z + .06), (wide + .1, .06, .06))  # the sign's top rail
    node.shape(p.amber).box((x, SIGN_LOW - .08, z - .1), (wide * .6, .04, .1))      # the sign lights under its foot


def _leg(node, p, x, foot, top):
    """A sign structure's leg: two square posts (front and back of the truss) braced between, a base plate."""
    s = node.shape(p.steel)
    for z in (.12, TRUSS_DEEP - .12):
        s.box((x, (foot + top) / 2, z), (.26, top - foot, .26))
    y = foot + .9
    while y < top - .6:
        s.box((x, y, TRUSS_DEEP / 2), (.08, .08, TRUSS_DEEP))
        y += 1.4
    node.shape(p.concrete).box((x, foot + .2, TRUSS_DEEP / 2), (.9, .4, TRUSS_DEEP + .5))


def sign_bridge(node, p, x0, x1, deep, legs=(True, True), signs=(), variant=0):
    """A sign structure across the freeway from x0 to x1: a box truss whose near face is at z = 0, the walkway of
    `deep` metres in front of it (z -deep to 0, its grating top at WALK_Y), green signs hung on the truss above and
    behind the walkway (`signs`: (x, width)). `legs`: a leg at x0, at x1 (one of them alone: a cantilever, its arm
    reaching out over the lanes). Nothing stands on the walkway's open front edge: a figure there shows its feet."""
    s = node.shape(p.steel)
    top = SIGN_HIGH + .5
    span, middle = x1 - x0, (x0 + x1) / 2
    # The truss: four chords, verticals and diagonals on the front and back faces.
    for y in (WALK_Y + .25, top):
        for z in (.06, TRUSS_DEEP - .06):
            s.box((middle, y, z), (span, .12, .12))
    k, step = 0, 1.5
    x = x0 + .3
    while x < x1 - .2:
        for z in (.06, TRUSS_DEEP - .06):
            s.box((x, (WALK_Y + .25 + top) / 2, z), (.07, top - WALK_Y - .25, .07))
        s.box((x, top, TRUSS_DEEP / 2), (.06, .06, TRUSS_DEEP))
        k += 1
        x += step
    # The walkway: a grating deck on brackets cantilevered from the truss's bottom chord.
    w0, w1 = x0 + (.35 if legs[0] else 0), x1 - (.35 if legs[1] else 0)
    s.box(((w0 + w1) / 2, WALK_Y - .04, -deep / 2), (w1 - w0, .08, deep))
    grate = node.shape(p.black)
    z = -deep + .12
    while z < -.05:
        grate.box(((w0 + w1) / 2, WALK_Y + .001, z), (w1 - w0 - .08, .002, .05))   # the grating's bars
        z += .22
    x = w0 + .2
    while x < w1:
        s.box((x, WALK_Y - .2, -deep / 2 + .05), (.08, .2, deep + .1))               # brackets under the deck
        x += 2.4
    node.shape(p.amber).box(((w0 + w1) / 2, WALK_Y - .05, -deep - .005), (w1 - w0, .03, .01))   # its lit edge
    # A rail at the back of the walkway, against the signs (behind the figures, never in front of them).
    x = w0 + .1
    while x < w1:
        s.box((x, WALK_Y + .5, -.06), (.04, 1.0, .04))
        x += 1.8
    s.box(((w0 + w1) / 2, WALK_Y + 1.0, -.06), (w1 - w0, .04, .04))
    # Legs, with a crash cushion in front of a median leg (yellow and black, the nose toward the traffic).
    for end, (x, has) in enumerate(((x0, legs[0]), (x1, legs[1]))):
        if not has:
            continue
        foot = ROAD if x < 0 else 0.0
        _leg(node, p, x, foot, top + .06)
        for rung in range(int((WALK_Y - foot) / .35)):
            s.box((x + (.22 if end == 0 else -.22), foot + .3 + rung * .35, -.05), (.3, .03, .03))   # the ladder
        if x < 0:
            node.shape(p.gold).box((x, foot + .45, -1.3), (.62, .8, 2.2), taper=(.9, .9))
            for k in range(3):
                node.shape(p.black).box((x, foot + .45, -1.0 - .7 * k), (.64, .82, .12))
            node.shape(p.gold).box((x, foot + .45, -2.45), (.4, .6, .1))
    if not all(legs):                                                  # a cantilever's arm: braced back to its pole
        x = x0 if legs[0] else x1
        tip = x1 if legs[0] else x0
        s.tube((x, top + 1.0, TRUSS_DEEP / 2), ((x + tip) / 2, top, TRUSS_DEEP / 2), .05, sides=4)
        s.box((x, top + .5, TRUSS_DEEP / 2), (.3, 1.0, .3))
    for index, (x, wide) in enumerate(signs):
        _sign(node, p, x, wide, -.02, variant + index)


def flyover(node, p, wide=12.0, x0=-46.0, x1=40.0, piers=(-20.6, 12.8)):
    """An interchange flyover crossing high over the freeway (its underside at FLYOVER_LOW): a deep box girder deck
    `wide` metres along z, barriers on its edges, lamps on it, and hammerhead piers beyond the lanes."""
    c = node.shape(p.concrete)
    span, middle = x1 - x0, (x0 + x1) / 2
    c.box((middle, FLYOVER_LOW + .9, 0), (span, 1.8, wide), taper=(1, 1))
    node.shape(p.black).box((middle, FLYOVER_LOW + .01, 0), (span, .02, wide - 2.0))        # the shadowed soffit
    for z in (-wide / 2 + .3, wide / 2 - .3):
        c.box((middle, FLYOVER_LOW + 2.25, z), (span, .9, .4), taper=(1, .5))                 # its barriers
    node.shape(p.concrete).box((middle, FLYOVER_LOW + 1.0, -wide / 2 - .03), (span, 1.6, .06))
    node.shape(p.green).box((-4.0, FLYOVER_LOW + .9, -wide / 2 - .08), (3.6, 1.2, .04))         # a route sign on its face
    node.shape(p.white).box((-4.0, FLYOVER_LOW + 1.1, -wide / 2 - .1), (2.4, .14, .01))
    node.shape(p.amber).box((middle, FLYOVER_LOW + .12, -wide / 2 + .4), (span, .05, .06))     # lights under its edge
    for x in piers:
        c.box((x, (ROAD + FLYOVER_LOW) / 2, 0), (1.6, FLYOVER_LOW - ROAD, 2.4))
        c.box((x, FLYOVER_LOW - .5, 0), (3.6, 1.0, wide - 1.0), taper=(1, 1))                 # the hammerhead
    for x in range(int(x0) + 6, int(x1), 14):
        node.shape(p.steel).tube((x, FLYOVER_LOW + 2.7, wide / 2 - .5), (x, FLYOVER_LOW + 7.0, wide / 2 - .5), .08, sides=4)
        node.shape(p.amber).box((x, FLYOVER_LOW + 7.0, wide / 2 - 1.2), (.5, .1, 1.2))


def lane_barrier(node, p, length):
    """A tall concrete barrier along the raised lane's inner edge (1.07 m, an F-shape), `length` metres along z."""
    c = node.shape(p.concrete)
    c.box((0, .3, 0), (.6, .6, length), taper=(.55, 1))
    c.box((0, .84, 0), (.22, .46, length), taper=(.7, 1))
    node.shape(p.amber).box((-.12, .75, -length / 2 + .2), (.02, .08, .12))               # a delineator at its end


def call_box(node, p):
    """An emergency call box on a post at the road's edge (1.5 m): a yellow box with a dark door and a blue lamp."""
    node.shape(p.steel).box((0, .6, 0), (.12, 1.2, .12))
    node.shape(p.gold).box((0, 1.3, 0), (.45, .6, .32))
    node.shape(p.black).box((-.231, 1.3, 0), (.02, .4, .22))
    node.shape(p.cyan).box((0, 1.66, 0), (.12, .12, .12))


# ---------------------------------------------------------------- placing
def _clusters(spots, gap):
    """Raised spots grouped along z: neighbours closer than `gap` share a group."""
    groups = []
    for spot in sorted(spots, key=lambda s: s[2]):
        if groups and spot[2] - groups[-1][-1][2] < gap:
            groups[-1].append(spot)
        else:
            groups.append([spot])
    return groups


def _signs(xs, x0, x1):
    """Signs on a truss from x0 to x1: one behind every standing figure (x in xs), and a standard one on each side
    where it does not overlap them."""
    signs = [(x, 3.0) for x in sorted(set(xs))]
    for x, wide in ((-5.6, 3.4), (6.8, 3.2), (-1.4, 2.6)):
        if x0 + wide / 2 + .3 < x < x1 - wide / 2 - .3 and all(abs(x - a) > (wide + b) / 2 + .2 for a, b in signs):
            signs.append((x, wide))
    return signs


def _box_hits(box, x0, x1, z0, z1):
    a0, a1, b0, b1 = box
    return a0 < x1 and x0 < a1 and b0 < z1 and z0 < b1


def structures(world, where, cars=(), clear=()):
    """Build the freeway's structures round the chart's enemies; append every walkable deck to world.decks.
    Records the z of each sign structure in world.freeway_bridges (matrix_places.freeway keeps its stock gantries
    off them)."""
    start, end = where['freeway']
    dissolve = where['code'] + 10.0
    overpass = where['overpass']
    world.freeway_bridges = []
    world.decks.append((-24.0, 24.0, overpass - 5.0, overpass + 5.0, WALK_Y))       # the overpass's deck
    spots = [s for s in world.chart.raised if start < s[2] < dissolve and abs(s[1] - WALK_Y) < .05
             and not abs(s[2] - overpass) < 5.0]
    variant = 0
    for group in _clusters(spots, 8.0):
        zs = [s[2] for s in group]
        if max(zs) - min(zs) < 1.6:
            parts = [group]                                  # one bridge, its walkway deep enough for them all
        else:
            parts = [[s] for s in group]
        for part in parts:
            xs = [s[0] for s in part]
            near, far = min(s[2] for s in part) - .5, max(s[2] for s in part) + .5
            deep = far - near
            if len(parts) > 1 and all(x != 0 for x in xs) and len({x > 0 for x in xs}) == 1:
                # A cantilever from the side the figure is on, its arm out over the lanes to beyond him.
                if xs[0] > 0:
                    x0, x1, legs = min(xs) - 1.6, RIGHT_LEG, (False, True)
                else:
                    x0, x1, legs = M.MEDIAN, max(xs) + 1.6, (True, False)
            else:
                x0, x1, legs = M.MEDIAN, RIGHT_LEG, (True, True)
            name = world.model(f'MatrixSignBridge{variant}', sign_bridge, x0, x1, deep, legs, _signs(xs, x0, x1), variant)
            world.put(name, 0, far)
            world.decks.append((x0 + (.35 if legs[0] else 0), x1 - (.35 if legs[1] else 0), near, far, WALK_Y))
            world.freeway_bridges.append(far)
            for x in (x0, x1):
                world.dressed.append((x, far))
            variant += 1

    # The trailer's roof stays bare, as in the film (the owner: "riding on top of a truck was kind of cool"): the
    # enemies who appear on it land there from a leap off a car alongside (matrix.world_of, trailer leaps).

    # Stalled cars on the overpass's road behind the figures who stand on its deck, nose along it.
    for x, y, z in world.chart.raised:
        if abs(z - overpass) < 5.0 and abs(y - WALK_Y) < .05:
            side = 1 if x > 0 else -1
            world.put(world.model(f'MatrixOverpassCar{"R" if side > 0 else "L"}', M.sedan, None, 2 if side > 0 else 0),
                      x + side * .8, z + 1.9, WALK_Y, yaw=90 * side + 4)

    # The interchange flyover, over where the guards of the long run in the fills come from.
    guards = sorted(_spawn_z(t) for t in _targets(world.chart, 'Shield') if overpass + 20 < _spawn_z(t) < dissolve - 30)
    if guards:
        run = [guards[0]]
        for z in guards[1:]:
            if z - run[-1] < 4.0:
                run.append(z)
        near = run[0] - 2.0
        for z in world.freeway_bridges:                     # clear of a sign bridge's truss
            if z - 1.0 < near + 12.0 and z + TRUSS_DEEP + .6 > near:
                near = z + TRUSS_DEEP + .6
        world.put(world.model('MatrixFlyover', flyover), 0, near + 6.0)
        world.dressed.append((-20.6, near + 6.0))

    # The raised lane's inner barrier, in 8 m lengths, open where the police riders ride and the agents leap.
    riders = [(z - 8.0, z + 40.0) for z in (_action_z(t) for t in _targets(world.chart, 'Mounted Enemy'))
              if start < z < dissolve]
    barrier = world.model('MatrixLaneBarrier', lane_barrier, 8.0)
    x = M.RAMP_IN + .3
    z = start + 6.0
    while z + 8.0 < dissolve:
        mid = z + 4.0
        if not any(a < mid + 4 and mid - 4 < b for a, b in riders) and \
                not any(_box_hits(box, x - .3, x + .3, z, z + 8.0) for box in clear):
            world.put(barrier, x, mid)
        z += 9.0
    # Call boxes on the raised lane's outer edge, every 48 m, and one at the foot of every right leg.
    box = world.model('MatrixCallBox', call_box)
    z = start + 20.0
    while z < dissolve - 4:
        if world.free(9.3, z, 1.0):
            world.put(box, 9.3, z, yaw=90)
        z += 48.0


def _targets(chart, kind):
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] == kind:
                yield seconds, target


def _action_z(item):
    seconds, target = item
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}[target['distance']]
    dz = float(target.get('enemyOffset', '0,0,0').split(',')[2])
    return seconds * SPEED + reach + dz


def _spawn_z(item):
    """Where a guard is first seen: five metres beyond where it ends its run, one metre ahead of the player."""
    return _action_z(item) + 5.0


# ---------------------------------------------------------------- views (tools/model_view.py)
def view_bridges(modkit=True):
    """A full sign bridge with a deep walkway, a right cantilever and a left one, staggered as they are placed."""
    return M._view('ViewSignBridges', [
        (sign_bridge, (0, 0, 0), (M.MEDIAN, RIGHT_LEG, 1.0, (True, True), _signs([0.0], M.MEDIAN, RIGHT_LEG), 0)),
        (sign_bridge, (0, 0, 10.0), (1.4, RIGHT_LEG, 1.0, (False, True), _signs([3.0], 1.4, RIGHT_LEG), 1)),
        (sign_bridge, (0, 0, 14.0), (M.MEDIAN, -1.4, 1.0, (True, False), _signs([-3.0], M.MEDIAN, -1.4), 2)),
        (M.road_tile, (0, 0, 0), ()), (M.road_tile, (0, 0, 16.0), ())])


def view_trailer(modkit=True):
    """The bare flatbed, a car beside it."""
    return M._view('ViewTrailer', [(M.flatbed, (0, 0, 0), ()),
                                   (M.sedan, (3.0, ROAD, 12.0), (None, 1)), (M.road_tile, (0, 0, 6.0), ())])


def view_roadside(modkit=True):
    """The flyover, the raised lane's barrier and a call box."""
    return M._view('ViewRoadside', [(flyover, (0, 0, 0), ()), (lane_barrier, (M.RAMP_IN + .3, 0, -14.0), (8.0,)),
                                    (call_box, (9.3, 0, -10.0), ()), (M.road_tile, (0, 0, -8.0), ()),
                                    (M.road_tile, (0, 0, 8.0), ())])
