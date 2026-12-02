"""3. The lava works: a causeway of black rock through rivers of lava, among the mining machinery.

The causeway is the lane and eight metres either side; past its broken edges the lava runs, crusted, with embers
rising off it. Mining gantries stand on rock islands in the flow, collector booms reach out over it, conveyors
cross high overhead. On the drop a gantry beside the lane buckles and goes down into the lava; through the second
movement platforms ride the flow past the player; cranes overhead let droids down; on the last drop a geyser of
lava bursts under the control tower beside the lane, the tower falls, and the rank of droids it was driving folds
up where it stands (fates_crowd).
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .fates_palette import AWAY, FULL, SPEED, TINY, behind, passed

CAUSEWAY = 3.0                       # the causeway: the lane and a kerb; lava beyond, both sides


def _causeway(node, p):
    """Sixteen metres of the causeway through the river: black rock only as wide as the lane and a kerb (three metres
    either side of the middle), the lava either side of it out to twenty-eight metres, the brightest thing in the
    place, with hot channels streaming along it and plates of crust on it."""
    black, lava, steel, ember = node.shape(p.black), node.shape(p.lava), node.shape(p.steel), node.shape(p.ember)
    black.box((0, -.1, 0), (CAUSEWAY * 2, .2, 16.0))
    steel.box((0, .005, 0), (3.4, .01, 16.0))
    for x in (-1.1, 1.1):
        steel.box((x, .012, 0), (.12, .02, 16.0))                                      # rails of the ore line
    for side in (-1, 1):
        black.box((side * (CAUSEWAY - .15), .15, 0), (.35, .3, 16.0))                   # the kerb
        lava.box((side * (CAUSEWAY + 12.5), .0, 0), (25.0, .02, 16.0))
        for k, (x, w, l) in enumerate(((.7, .7, 16.0), (2.2, 1.3, 12.0), (4.5, .9, 16.0), (7.0, 1.8, 10.0), (10.5, 1.0, 16.0), (14.0, 2.2, 12.0), (19.0, 1.4, 16.0))):
            ember.box((side * (CAUSEWAY + x), .015, (k % 3 - 1) * 2.0), (w, .012, l))     # the hottest of it, streaming
        for k, (x, z, w, l) in enumerate(((3.2, -5.0, 1.6, 1.2), (8.5, 2.0, 2.2, 1.6), (12.0, -2.0, 1.4, 1.0), (17.0, 5.0, 2.4, 1.8))):
            black.box((side * (CAUSEWAY + x), .03, z), (w, .05, l), rot=euler(y=25 * k))   # crust floating on it


def _island(node, p, size=4.0):
    """A dark rock island standing out of the lava, to carry machinery (centred on its origin): a broken, stepped
    crag with lava in its cracks, a crust skirt where it meets the flow, a pump housing and a pipe going down."""
    black, rock, ember, lava, steel = (node.shape(m) for m in (p.black, p.rock, p.ember, p.lava, p.steel))
    h = size / 2
    black.hull([[(-h, 0, -h * .9), (h * .9, 0, -h), (h, 0, h * .8), (-h * .85, 0, h)],
                [(-h * .8, .6, -h * .7), (h * .7, .7, -h * .85), (h * .85, .55, h * .6), (-h * .7, .65, h * .8)],
                [(-h * .55, .95, -h * .45), (h * .5, 1.0, -h * .6), (h * .6, .9, h * .35), (-h * .45, .92, h * .55)]])
    rock.box((h * .55, .7, h * .55), (h * .6, .8, h * .5), taper=(.5, .6), rot=euler(y=25))
    rock.box((-h * .6, .55, -h * .3), (h * .5, .6, h * .7), taper=(.6, .5), rot=euler(y=-20))
    for x0, z0, x1, z1 in ((-h * .9, -.2, -h * .3, .4), (h * .2, -h * .95, h * .5, -h * .3), (h * .95, .3, h * .4, h * .1)):
        lava.plate([(x0, .05, z0), (x1, .6, z1), (x1, .62, z1 + .08), (x0, .07, z0 + .1)], .05)   # lava in the cracks
    ember.box((0, .02, 0), (size + .6, .02, size + .6))
    ember.box((0, .04, 0), (size + 1.4, .02, size * .5), rot=euler(y=30))                         # a crust tongue
    steel.box((-h * .2, 1.4, h * .1), (1.0, .9, .8))                                                # a pump housing
    steel.tube((-h * .2 + .5, 1.6, h * .1), (h * .9, .3, h * .1), .12, sides=5)                    # and its pipe into the flow
    lava.box((-h * .2, 1.6, h * .1 + .41), (.6, .08, .02))


def _gangway(node, p):
    """A gangway from the causeway's kerb out over the lava to an island (face on +x: it runs toward -x, out), on
    which droids come running in."""
    steel, black, ember = node.shape(p.steel), node.shape(p.black), node.shape(p.ember)
    steel.box((-3.6, .0, 0), (7.4, .16, 1.4))
    for x in (-1.0, -3.6, -6.2):
        black.box((x, -.5, 0), (.3, 1.0, .3))
    steel.box((-7.6, .2, 0), (2.4, .6, 2.4), taper=(.8, .8))
    ember.box((-3.6, .09, -.71), (7.2, .03, .03))


def piers(world, where):
    """Under every droid who stands or runs in over the lava: a gangway from the kerb for a runner (its run starts
    out on it), a pier for one who appears in place."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    start = where['lava'][0]
    seen = set()
    for seconds, row in world.chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            x, z = col * 3 + offset[0], seconds * SPEED + reach[target['distance']] + offset[2]
            if level or abs(offset[1]) > .5 or z < start or abs(x) < CAUSEWAY - .4 or (round(x), round(z)) in seen:
                continue
            if any(a < z < b and side * x > 0 for a, b, side, *_ in getattr(world, 'aprons', ())):
                continue                    # it stands on, or runs out of, a block of the facility (fates_facility)
            seen.add((round(x), round(z)))
            if target['enemySequence'].startswith(('BeatSpawn', '__RobotLand')):
                world.put(world.model('FatesLavaPier', _lava_pier), x, z)
            else:
                world.side(world.model('FatesGangway', _gangway), 1 if x > 0 else -1, CAUSEWAY - .1, z, turn=0)


def _lava_pier(node, p):
    """A small steel pier standing in the lava for a droid who appears beside the causeway: a grated deck on a
    braced leg, a handrail behind, a warning lamp, a crust collar where the leg meets the flow."""
    steel, black, ember, lava, laser = (node.shape(m) for m in (p.steel, p.black, p.ember, p.lava, p.laser))
    steel.box((0, -.1, 0), (1.6, .2, 1.6))
    for z in (-.5, 0.0, .5):
        black.box((0, .005, z), (1.5, .02, .08))                                     # the grating
    black.box((0, -.7, 0), (.5, 1.2, .5))
    for sx, sz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        steel.tube((sx * .7, -.2, sz * .7), (sx * .2, -1.2, sz * .2), .05, sides=4)  # braces
    steel.tube((-.75, 0, -.75), (-.75, .9, -.75), .03, sides=4)
    steel.tube((.75, 0, -.75), (.75, .9, -.75), .03, sides=4)
    steel.tube((-.75, .9, -.75), (.75, .9, -.75), .03, sides=4)                      # a rail behind the droid
    laser.dome((.75, .95, -.75), (.07, .07, .07), sides=5, bands=2, sweep=180)
    ember.box((0, -.25, 0), (1.66, .04, 1.66))
    lava.lathe((0, -1.25, 0), (0, -1.1, 0), ((0, .5), (1, .35)), sides=6)


def _gantry(node, p, high=14.0):
    """A mining gantry on a rock island (centred on its origin): four legs of lattice, a cab and a hoist at the top, a
    furnace glow at its foot."""
    steel, rock, lava, black, pale = (node.shape(m) for m in (p.steel, p.rock, p.lava, p.black, p.pale))
    rock.box((0, .4, 0), (5.0, 1.2, 5.0), taper=(.7, .7))
    for sx in (-1, 1):
        for sz in (-1, 1):
            steel.tube((sx * 1.8, .8, sz * 1.8), (sx * .9, high, sz * .9), .16, .12, sides=4)
    for y in range(3, int(high), 3):
        k = 1.8 - (y - .8) / (high - .8) * .9
        for a, b in (((-k, -k), (k, -k)), ((k, -k), (k, k)), ((k, k), (-k, k)), ((-k, k), (-k, -k))):
            steel.tube((a[0], y, a[1]), (b[0], y, b[1]), .07, sides=4)
            steel.tube((a[0], y, a[1]), (b[0], y + 3.0, b[1]), .05, sides=3)
    steel.box((0, high + 1.0, 0), (3.0, 2.0, 2.6))
    pale.box((0, high + 1.2, -1.32), (2.2, .5, .04))
    steel.box((2.0, high + 2.2, 0), (6.0, .4, .4))
    steel.tube((4.6, high + 2.0, 0), (4.6, high - 4.0, 0), .03, sides=3)
    black.box((4.6, high - 4.5, 0), (.9, 1.0, .9), taper=(.6, .6))         # the hook block, on its cable
    lava.box((0, 1.05, 0), (3.0, .1, 3.0))


def _boom(node, p):
    """A collector boom reaching out over the lava from the causeway's edge (face on +x: it reaches toward -x, away
    from the lane), with a bucket dipped in the flow: a turret housing, a lattice arm, a counterweight behind, a
    cable down to a toothed bucket."""
    steel, black, lava, gold = node.shape(p.steel), node.shape(p.black), node.shape(p.lava), node.shape(p.gold)
    steel.box((0, 1.0, 0), (2.0, 2.0, 2.0), taper=(.8, .8))
    steel.lathe((0, 2.0, 0), (0, 2.4, 0), ((0, 1.0), (1, .9)), sides=8)                 # the slewing ring
    gold.box((.86, 1.5, 0), (.1, .3, 1.4))
    black.box((1.4, 2.8, 0), (1.2, 1.0, 1.4))                                           # the counterweight
    for z in (-.35, .35):                                                                # the lattice arm: two chords
        steel.tube((0, 2.6, z), (-9.0, 6.2, z * .4), .12, .08, sides=4)
        steel.tube((.2, 2.2, z), (-9.0, 5.8, z * .4), .1, .07, sides=4)
    for z in (-.35, .35):                                                                # and their web, on each side
        for k in range(1, 9):
            f0, f1 = k / 9, (k - .5) / 9
            w0, w1 = z * (1 - .6 * f0), z * (1 - .6 * f1)
            steel.tube((-9.0 * f0, 2.6 + 3.6 * f0, w0), (.2 - 9.2 * f1, 2.2 + 3.6 * f1, w1), .04, sides=3)
    steel.tube((-9.0, 6.0, 0), (-10.0, 1.6, 0), .05, sides=3)                           # the cable
    steel.box((-9.0, 6.0, 0), (.6, .6, .8))                                              # the sheave
    black.box((-10.0, .7, 0), (1.6, 1.0, 1.4), taper=(1.3, 1.0))
    for z in (-.5, -.17, .17, .5):                                                       # its teeth
        black.box((-10.85, .2, z), (.15, .3, .16), taper=(.3, .5))
    lava.box((-10.0, 1.22, 0), (1.4, .04, 1.2))
    lava.box((-10.0, .02, 0), (3.0, .03, 2.4))                                           # the stirred lava


def _stack(node, p, high=9.0):
    """A smelter stack on the causeway's edge (face on +x): a fat chimney with a glowing mouth and bands."""
    steel, lava, black = node.shape(p.steel), node.shape(p.lava), node.shape(p.black)
    black.lathe((-1.4, 0, 0), (-1.4, high, 0), ((0, 1.6), (.2, 1.3), (1, 1.1)), sides=8)
    for y in (2.0, 5.0, 8.0):
        if y < high - .5:
            steel.lathe((-1.4, y - .15, 0), (-1.4, y + .15, 0), ((0, 1.5), (1, 1.4)), sides=8)
    lava.lathe((-1.4, high - .05, 0), (-1.4, high + .1, 0), ((0, 1.0), (1, .9)), sides=8)
    lava.box((-.27, .8, 0), (.04, .8, 1.0))
    steel.box((-.1, .5, 0), (.6, 1.0, 1.6))


def _overhead(node, p, span=30.0):
    """A conveyor crossing high over the route (along x), on legs that stand out in the lava."""
    steel, black, lava = node.shape(p.steel), node.shape(p.black), node.shape(p.lava)
    steel.box((0, 11.0, 0), (span, 1.2, 2.0))
    for x in range(-int(span / 2) + 1, int(span / 2), 3):
        black.box((x, 11.85, 0), (1.0, .5, 1.0), taper=(.6, .6))                        # ore on the belt
    lava.box((0, 10.38, -1.0), (span - 2, .06, .04))
    for side in (-1, 1):
        steel.box((side * (span / 2 - 1.0), 5.5, 0), (1.0, 11.0, 1.0))
        steel.tube((side * (span / 2 - 1.0), 0, -2.0), (side * (span / 2 - 1.0), 10.5, 0), .2, sides=4)


def _rocks(node, p, variant=0):
    """Black rocks at the causeway's edge with lava in their cracks (face on +x): low, broken and faceted."""
    black, lava, rock = node.shape(p.black), node.shape(p.lava), node.shape(p.rock)
    turn = 15 + variant * 40
    black.hull([[(-1.3, 0, -1.4), (.7, 0, -1.2), (.8, 0, 1.3), (-1.2, 0, 1.2)],
                [(-1.0, .7, -1.0), (.5, .9, -.9), (.55, .75, .9), (-.8, .8, 1.0)],
                [(-.6, 1.05, -.4), (.1, 1.15, -.5), (.2, 1.0, .4), (-.5, 1.0, .5)]], rot=euler(y=turn), at=(-.3, 0, 0))
    black.box((-.1, .35, 2.0), (1.2, .7, 1.4), taper=(.5, .6), rot=euler(y=-30))
    rock.box((.2, .25, -1.6), (.7, .5, .6), taper=(.4, .5), rot=euler(y=50))
    lava.box((.55, .3, .2), (.04, .5, .08), rot=euler(z=20))
    lava.box((.4, .25, 1.6), (.04, .4, .06), rot=euler(z=-25))
    lava.box((.45, .55, -.5), (.04, .3, .05), rot=euler(z=35))
    lava.box((.2, .02, .4), (1.6, .03, .5), rot=euler(y=20))                             # pooled at its foot


def _channel(node, p):
    """A channel of lava running across under the causeway, under a grating: the lava shows between its bars."""
    lava, ember, steel, black = node.shape(p.lava), node.shape(p.ember), node.shape(p.steel), node.shape(p.black)
    lava.box((0, .012, 0), (CAUSEWAY * 2 + 1.0, .01, 2.6))
    for x in (-5.0, -1.5, 2.0, 5.5):
        ember.box((x, .02, .2 * x), (1.8, .01, .14), rot=euler(y=10 * x))
    for z in (-1.2, -.6, 0.0, .6, 1.2):
        steel.box((0, .05, z), (CAUSEWAY * 2, .05, .12))                              # the grating's bars
    for side in (-1, 1):
        steel.box((side * (CAUSEWAY - .1), .06, 0), (.25, .1, 2.8))
        black.box((0, .04, side * 1.45), (CAUSEWAY * 2, .1, .3))                    # its lips


def _lava_fall(node, p):
    """A cliff of black rock with lava pouring down its face into the river (face on +x): a stepped crag with ledges
    the flow breaks over, crust plates riding the falls, a splash basin and boulders at its foot, a crown of broken
    rock on top."""
    black, rock, lava, ember = node.shape(p.black), node.shape(p.rock), node.shape(p.lava), node.shape(p.ember)
    black.box((-2.0, 7.0, 0), (4.0, 14.0, 9.0), taper=(.7, .8))
    for y, z, w in ((4.0, -3.6, 1.6), (8.5, 3.6, 1.8), (11.5, -.3, 1.2)):              # ledges standing out of the face
        black.box((-.2, y, z), (1.4, .6, w), taper=(.5, 1))
    for x, z, h in ((-2.6, -3.0, 2.2), (-1.6, 2.4, 1.6), (-3.0, .6, 2.8)):              # a broken crown
        black.box((0, 14.0 + h / 2 - .1, 0), (1.6, h, 1.8), taper=(.3, .4), rot=euler(y=25 * x), at=(x, 0, z))
    for z, w in ((-2.2, 1.4), (1.5, 2.2)):
        lava.plate([(-.6, 13.0, z - w / 2), (-.6, 13.0, z + w / 2), (.6, 0, z + w * .7), (.6, 0, z - w * .7)], .1)
        ember.plate([(-.5, 12.5, z - .1), (-.5, 12.5, z + .1), (.68, 0, z + .2), (.68, 0, z - .2)], .04)
        for k, y in enumerate((10.0, 6.5, 3.0)):                                       # crust plates riding the fall
            f = y / 13.0
            x = .6 - 1.2 * f + .02
            black.box((0, 0, 0), (.08, .7, w * .35), rot=euler(z=5), at=(x, y, z + (k - 1) * w * .2))
        lava.box((-.4, 13.1, z), (1.0, .2, w * 1.1))                                   # where it spills over
    lava.dome((1.0, 0, 0), (2.2, .6, 4.0), sides=8, bands=2, sweep=90)
    for x, z, r in ((2.6, -3.2, .7), (3.2, 2.8, .9), (1.8, 3.9, .5)):                  # boulders at its foot
        black.box((0, r * .45, 0), (r * 1.6, r * .9, r * 1.4), taper=(.5, .6), rot=euler(y=40 * z), at=(x, 0, z))
    ember.box((2.4, .02, 0), (3.0, .03, 8.0))                                          # the splash across the river


def works(world, where, keep_clear=()):
    """The causeway from the dock hatch to the end, and the machinery of the works either side of it. `keep_clear`:
    (z from, z to, side) stretches where a set piece stands, which the dressing leaves alone."""
    p = world.p
    start, end = where['lava']
    way = world.model('FatesCauseway', _causeway)
    z = start - 4.0
    while z < end + 16:
        world.put(way, 0, z + 8.0)
        z += 16.0
    gantries = [world.model(f'FatesGantry{h}', _gantry, h) for h in (11.0, 14.0)]
    boom, stacks = world.model('FatesBoom', _boom), [world.model(f'FatesStack{h}', _stack, h) for h in (7.0, 10.0)]
    over, rocks = world.model('FatesOverhead', _overhead), [world.model(f'FatesRocks{v}', _rocks, v) for v in range(2)]
    clear = lambda zz, side: any(a <= zz <= b and s == side for a, b, s in keep_clear)
    index = 0
    z = start + 4.0
    while z < end - 4:
        for side in (-1, 1):
            if clear(z + 4, side):
                continue
            pick = (index + (side > 0)) % 4
            island = world.model('FatesIsland', _island)
            if pick == 0:
                world.put(gantries[index % 2], side * 14.0, z + 3.0, yaw=20 * index)
                world.side(rocks[index % 2], side, 8.6, z + 6.0)
            elif pick == 1:
                world.put(island, side * 9.6, z + 4.0)
                world.side(boom, side, 8.8, z + 4.0)
            elif pick == 2:
                world.put(island, side * 10.2, z + 4.0)
                world.side(stacks[index % 2], side, 9.4, z + 4.0)
            else:
                world.side(rocks[(index + 1) % 2], side, 8.8, z + 2.0)
                world.put(gantries[(index + 1) % 2], side * 16.0, z + 6.0, yaw=35 * index)
        if index % 3 == 1 and z < where['helmet'] - 34:                       # nothing overhead where the helmet comes down
            world.put(over, 0, z + 4.0)
        if index % 2 == 0:
            world.put(world.model('FatesChannel', _channel), 0, z + 5.0)
        if index % 3 == 2:
            side = -1 if index % 2 else 1
            if not clear(z + 4, side):
                world.side(world.model('FatesLavaFall', _lava_fall), side, 15.0, z + 4.0)
        index += 1
        z += 8.0
    embers(world, start, end)


# ---------------------------------------------------------------- what moves
def embers(world, start, end, every=12.0, prefix='FatesEmbers', out=10.5, both=False, stop=None):
    """Embers rising off the lava either side, a column every `every` metres, side to side (or both sides). Nothing
    of them moves after `stop` seconds (the level's end)."""
    p = world.p
    z, index = start + 6.0, 0
    while z < end and (z - 22.0) / SPEED < world.chart.duration - 3.0:
        side = (-1 if index % 2 else 1) if not both else (1 if index % 2 else -1)
        name = f'{prefix}{index}'
        root = Node(name)
        at = max(0.1, (z - 22.0) / SPEED)
        stop = stop or getattr(world, 'ends', None)
        last = min(z / SPEED + 1.5, stop - .2) if stop else z / SPEED + 1.5
        for k in range(5):
            e = root.child(f'{name}E{k}', at=(0, 0, 0))
            e.shape(p.lava).box((0, 0, 0), (.14, .14, .14), rot=euler(x=30 * k, y=45 * k))
            # As many rises as end while the column is awake and the level runs (it was nine, running on long after it
            # was culled and past the end), then back to rest: replay-safe (docs/worlds.md, "Set pieces must survive a
            # replay").
            loops = max(1, min(9, int((last - at - .01 - k * .5) / 2.4)))
            rise = [('W', .01 + k * .5)] + [('T', ((k - 2) * .6, 0, (k % 2) * .8), ((k - 2) * .9 + .5, 8.0, (k % 2) * .8 + .6), 2.4)] * loops
            e.tween(name + 'Rises', rise, restore=.01)
        world.stage(root, name + 'Rises', at, side * (out + (index % 3)), z, wake=1.0, until=z / SPEED + 2)
        index += 1
        z += every / (2 if both else 1)


def collapse(world, name, at, side, z, high=16.0):
    """A gantry beside the lane buckles on `at` and goes over away from the lane into the lava, which bursts up
    where it lands."""
    p = world.p
    root = Node(name)
    _island = root.child(name + 'Island')
    _island.shape(p.rock).box((0, .4, 0), (5.0, 1.2, 5.0), taper=(.7, .7))
    tower = root.child(name + 'Tower', at=(side * 1.8, 0, 0))          # the pivot: its foot away from the lane
    inner = tower.child(name + 'Frame', at=(-side * 1.8, 0, 0))
    _gantry(inner, p, high)
    # It leans first, then falls: positive z tips toward -x (the left), so a tower on the right falls with -z.
    lean, fall = -side * 8, -side * 84
    falls = [('R', (0, 0, 0), (0, 0, lean), .4), ('W', .2), ('R', (0, 0, lean), (0, 0, fall), 1.3),
             ('T', (side * 1.8, 0, 0), (side * 1.8, -6.0, 0), 2.5)]
    tower.tween(name + 'Falls', falls, restore=behind(falls, at, z))                       # up again once passed
    for k in range(3):                                                    # the lava thrown up where it lands
        splash = root.child(f'{name}Splash{k}', at=(side * (8.0 + 4 * k), .5, (k - 1) * 2.0), scale=.001)
        splash.shape(p.lava).dome((0, 0, 0), (2.4, 3.0, 2.4), sides=7, bands=2, sweep=90)
        splash.shape(p.hot).tube((0, 0, 0), (0, 5.5, 0), 1.0, .1, sides=5)
        splash.tween(name + 'Falls', [('W', 1.6 + k * .15), ('S', TINY, FULL, .12), ('S', FULL, (1.3, 1.6, 1.3), .4), ('S', (1.3, 1.6, 1.3), TINY, .6)])
    for k in range(4):                                                    # pieces of it thrown into the lava
        chunk = root.child(f'{name}Debris{k}', at=AWAY)
        chunk.shape(p.steel).box((0, 0, 0), (.7 + .2 * k, .4, 1.0), rot=euler(x=25 * k, z=40))
        q = radians(20 + k * 35)
        start_, top, land = (side * 1.8, high * .7, 0), (side * (5 + k), high * .7 + 2, (k - 1.5) * 2.0), (side * (8 + 2 * k), 0, (k - 1.5) * 3.0)
        chunk.tween(name + 'Falls', [('W', 1.2 + k * .1), ('T', AWAY, start_, .01), ('T', start_, top, .4), ('T', top, land, .6), ('T', land, AWAY, .01)])
    world.stage(root, name + 'Falls', at, side * 10.0, z, wake=6.0, until=max(at + 6, passed(z) + 1.5))


def raft(world, name, at, side, seconds=9.0, ahead=26.0, cargo=0):
    """A platform riding the lava toward the player along the river on one side, carrying a load (cargo 0: ore and
    a winch; 1: a broken battle droid and crates), passing within ten metres."""
    p = world.p
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    rock = ride.child(name + 'Rock')
    ride, carrier = rock, ride
    ride.shape(p.steel).box((0, .3, 0), (3.6, .6, 4.6), taper=(.9, .9))
    ride.shape(p.lava).box((0, .02, 0), (4.0, .04, 5.0))
    ride.shape(p.black).box((0, .62, -2.32), (3.0, .3, .04))
    if cargo == 0:
        for k in range(4):
            ride.shape(p.black).box(((k % 2 - .5) * 1.4, .9 + .2 * (k // 2), (k // 2 - .5) * 1.6), (1.0, .6, 1.0), taper=(.6, .6), rot=euler(y=30 * k))
        ride.shape(p.gold).box((1.2, 1.4, 1.6), (.4, 1.6, .4))
    elif cargo == 2:
        from .fates_crowd import figure
        figure(ride.child(name + 'Droid', at=(0, .6, 0), rot=euler(y=-90 * side)), p)
        ride.shape(p.gold).box((-1.2, 1.0, 1.4), (.8, .8, .8))
    else:
        for k in range(2):
            ride.shape(p.gold).box((-1.0 + k * .9, 1.0, 1.4), (.8, .8, .8))
        ride.shape(p.bone).tube((.6, .65, -.8), (.9, .7, .6), .06, sides=4)
        ride.shape(p.bone).box((.6, .75, -1.0), (.26, .3, .14))
        ride.shape(p.bone).box((1.1, .7, .3), (.1, .1, .3))
    x = side * 9.6
    a = (x, -.1, SPEED * seconds + ahead)
    b = (x, -.1, ahead - 14.0)
    carrier.tween(name + 'Rides', [('T', AWAY, a, .01), ('T', a, b, seconds), ('T', b, AWAY, .01)])
    bob = [('R', (0, 0, 0), (2, 0, -2), 1.2), ('R', (2, 0, -2), (-2, 0, 2), 1.4), ('R', (-2, 0, 2), (0, 0, 0), 1.2)]
    rock.tween(name + 'Rides', bob * int(seconds / 3.8 + 1))         # it rocks on the flow as it rides
    world.stage(root, name + 'Rides', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


def crane(world, index, appears, x, z):
    """A crane's claw comes over and lets a droid down: the claw slides in along a rail overhead, opens over the spot
    as the droid drops from it (the :drop sequence brings it down from four metres), and slides away."""
    p = world.p
    name = f'FatesCrane{index}'
    root = Node(name)
    rail = root.child(name + 'Rail')
    rail.shape(p.steel).box((0, 6.2, 0), (.4, .3, 26.0))
    claw = root.child(name + 'Claw', at=(0, 0, 14.0))
    claw.shape(p.steel).box((0, 5.8, 0), (1.2, .6, 1.2))
    claw.shape(p.lava).box((0, 5.45, 0), (.9, .06, .9))
    for side in (-1, 1):
        jaw = claw.child(f'{name}Jaw{"L" if side < 0 else "R"}', at=(side * .45, 5.5, 0))
        jaw.shape(p.steel).box((side * .1, -.5, 0), (.12, 1.0, .9))
        jaw.shape(p.steel).box((-side * .1, -1.0, 0), (.3, .12, .9))
        jaw.tween(name + 'Comes', [('W', 1.2), ('R', (0, 0, 0), (0, 0, side * 50), .25), ('W', 1.2), ('R', (0, 0, side * 50), (0, 0, 0), .3)])
    travel = [('T', (0, 0, 14.0), (0, 0, 0), 1.2), ('W', 1.4), ('T', (0, 0, 0), (0, 0, -14.0), 1.6)]
    claw.tween(name + 'Comes', travel, restore=behind(travel, appears - 1.25, z + 14.0))     # home once passed
    # The rail stands on a post beside the causeway, out of the lane: whoever is let down lands under the claw.
    post = (-7.6 if x < 0 else 7.6) - x
    root.shape(p.steel).box((post, 3.1, 0), (.4, 6.2, .4))
    root.shape(p.steel).box((post / 2, 6.2, 0), (abs(post) + .4, .3, .3))
    world.stage(root, name + 'Comes', appears - 1.25, x, z, wake=3.0, until=max(appears + 4, passed(z + 14.0) + 1.5))


# ---------------------------------------------------------------- the sky, the cones, the machines that move
SKY_DISTANCE = 30.0                  # the ash ceiling rides this far from the eye, all of it more than 40 degrees up


def ash_sky(world, name, start, end, flashes):
    """A ceiling of ash cloud that rides with the player (docs/worlds.md, "Sky objects"): lumps all more than forty
    degrees above the horizon and within thirty-two metres, their undersides lit red by the lava, and forks of
    lightning that flash in them on `flashes` (seconds)."""
    from math import atan2, degrees
    p = world.p
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    ash, glow, pale = ride.shape(p.steel), ride.shape(p.lava), ride.shape(p.pale)
    lumps = []
    for k in range(16):
        a_deg = -56 + k * 7.5                                              # across the sky ahead
        az = radians(a_deg)
        el = radians(35 + abs(a_deg) * .28 + (k % 3) * 5)                  # higher to the sides, where the machines stand
        d = SKY_DISTANCE - (k % 2) * 2.0
        c = (sin(az) * cos(el) * d, 1.65 + sin(el) * d, cos(az) * cos(el) * d)
        r = 4.6 + (k % 3) * .7
        ash.dome(c, (r, r * .45, r), sides=7, bands=2, sweep=180)
        glow.dome((c[0], c[1] - r * .3, c[2]), (r * .9, r * .2, r * .9), sides=7, bands=2, sweep=180)      # lit from below by the lava
        lumps.append(c)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, -travel), .01), ('T', (0, 0, -travel), (0, 0, 0), end - start - .02),
                                ('T', (0, 0, 0), AWAY, .01)])
    for index, at in enumerate(flashes):
        c = lumps[(index * 5) % len(lumps)]
        bolt = ride.child(f'{name}Bolt{index}', at=c, scale=.001)
        pts = [(0, 0, 0), (1.2, -2.0, .3), (-.4, -3.4, -.2), (.9, -5.2, .2), (-.2, -6.8, 0)]
        for a, b in zip(pts, pts[1:]):
            bolt.shape(p.pale).tube(a, b, .12, sides=3)
        bolt.tween(name + f'Bolt{index}Flashes', [('S', TINY, FULL, .03), ('W', .12), ('S', FULL, TINY, .03), ('W', .08),
                                                    ('S', TINY, FULL, .03), ('W', .1), ('S', FULL, TINY, .05)])
        world.events.append((round(at, 4), name + f'Bolt{index}Flashes'))
    world.stage(root, name + 'Rides', start, 0, end * SPEED, wake=1.0, until=end + 1)
    return [degrees(atan2(c[1] - 1.65 - 4.0, (c[0] ** 2 + c[2] ** 2) ** .5)) for c in lumps]


def _cone(node, p, high=26.0):
    """A volcanic cone standing out in the lava (face on +x): black slopes, rivers of lava down them, a glowing crater."""
    black, lava, ember = node.shape(p.black), node.shape(p.lava), node.shape(p.ember)
    black.lathe((0, 0, 0), (0, high, 0), ((0, 16.0), (.5, 8.0), (.92, 3.6), (1, 3.0)), sides=10)
    lava.lathe((0, high - .6, 0), (0, high + .2, 0), ((0, 3.0), (1, 2.6)), sides=10)
    for k, a in enumerate((0, 50, -60, 120)):
        q = radians(a)
        top, low = (cos(q) * 3.1, high - .5, sin(q) * 3.1), (cos(q) * 15.5, .3, sin(q) * 15.5)
        (lava if k % 2 == 0 else ember).tube(top, low, .55, 1.3, sides=4)


def eruption(world, name, x, z, high, bursts):
    """A cone's crater bursts and throws lava bombs in arcs on each of `bursts` (seconds)."""
    p = world.p
    root = Node(name)
    for index, at in enumerate(bursts):
        flare = root.child(f'{name}Flare{index}', at=(0, high + 1.0, 0), scale=.001)
        flare.shape(p.lava).dome((0, 0, 0), (4.0, 6.0, 4.0), sides=7, bands=2, sweep=180)
        flare.shape(p.ember).dome((0, 1.0, 0), (2.0, 4.0, 2.0), sides=6, bands=2, sweep=180)
        wait = at - bursts[0]
        flare.tween(name + 'Erupts', [('W', max(.01, wait)), ('S', TINY, FULL, .15), ('S', FULL, (1.2, 1.4, 1.2), .5), ('S', (1.2, 1.4, 1.2), TINY, .6)])
        for k in range(3):
            bomb = root.child(f'{name}Bomb{index}{k}', at=AWAY)
            bomb.shape(p.ember).dome((0, 0, 0), (.7, .7, .7), sides=6, bands=2, sweep=180)
            q = radians(80 + k * 70 + index * 30)
            top = (cos(q) * 5.0, high + 12.0 + 2 * k, sin(q) * 5.0)
            land = (cos(q) * 14.0, 0, sin(q) * 14.0)
            steps = [('W', max(.01, wait)), ('T', AWAY, (0, high, 0), .01), ('T', (0, high, 0), top, .8), ('T', top, land, 1.0), ('T', land, AWAY, .01)]
            bomb.tween(name + 'Erupts', steps)
    world.stage(root, name + 'Erupts', bursts[0], x, z, wake=4.0, until=bursts[-1] + 3)


def dipping_boom(world, name, at, side, z, dips):
    """A collector boom on the causeway's edge that swings out over the lava and dips its bucket in, on `dips`."""
    p = world.p
    root = Node(name)
    root.shape(p.steel).box((0, 1.0, 0), (2.0, 2.0, 2.0), taper=(.8, .8))
    arm = root.child(name + 'Arm', at=(0, 2.0, 0))
    arm.shape(p.steel).tube((0, 0, 0), (-9.0, 4.0, 0), .3, .2, sides=5)
    arm.shape(p.steel).tube((-9.0, 4.0, 0), (-10.0, -1.0, 0), .2, sides=5)
    arm.shape(p.black).box((-10.0, -1.5, 0), (1.6, 1.0, 1.4), taper=(1.3, 1.0))
    arm.shape(p.lava).box((-10.0, -.98, 0), (1.4, .04, 1.2))
    steps, clock = [], 0.0
    for t_ in dips:
        steps += [('W', max(.01, t_ - at - clock)), ('R', (0, 0, 0), (0, 0, 14), .5), ('W', .4), ('R', (0, 0, 14), (0, 0, 0), .8)]
        clock = t_ - at + 1.7
    arm.tween(name + 'Dips', steps)
    world.stage(root, name + 'Dips', at, side * 8.8, z, wake=3.0, yaw=0 if side < 0 else 180, until=dips[-1] + 3)


def _shield_platform(node, p):
    """A control platform out in the lava under a dome of shield (face on +x): a deck on a rock, a cabin, an antenna,
    the dome's ribs of light round it."""
    rock, steel, blue, pale, laser = node.shape(p.rock), node.shape(p.steel), node.shape(p.blue), node.shape(p.pale), node.shape(p.laser)
    rock.box((-4.0, .5, 0), (7.0, 1.4, 7.0), taper=(.7, .7))
    steel.box((-4.0, 1.4, 0), (6.0, .4, 6.0))
    steel.box((-4.5, 2.7, 0), (3.0, 2.2, 3.0))
    pale.box((-2.98, 2.9, 0), (.04, .5, 2.4))
    steel.tube((-5.0, 3.8, 1.0), (-5.0, 7.5, 1.0), .08, sides=4)
    laser.dome((-5.0, 7.6, 1.0), (.2, .2, .2), sides=5, bands=2, sweep=180)
    for k in range(8):
        a = radians(k * 22.5)
        for j in range(5):
            e0, e1 = radians(j * 18), radians((j + 1) * 18)
            q = lambda e: (-4.0 + cos(a) * cos(e) * 4.4, 1.6 + sin(e) * 4.4, sin(a) * cos(e) * 4.4)
            blue.tube(q(e0), q(e1), .06, sides=3)


def flow(world, name, at, side, z, seconds=12.0, x=11.5, stop=None):
    """The river moving: bright streaks and plates of crust drifting along the lava beside the causeway, toward the
    player and past (the river runs back the way the player came), each looping as it goes out of sight. Each piece
    is back at rest (away) before `stop` seconds (the level's end)."""
    p = world.p
    root = Node(name)
    for k in range(6):
        piece = root.child(f'{name}P{k}', at=AWAY)
        if k % 2:
            piece.shape(p.black).box((0, .06, 0), (1.6 + .3 * k, .08, 1.2), rot=euler(y=20 * k))
        else:
            piece.shape(p.ember).box((0, .04, 0), (.3, .03, 2.6 + .4 * k))
        lane_x = side * (x + (k % 3) * 2.2 - 1.5)
        a, b = (lane_x, 0, 24.0 + k * 4.0), (lane_x, 0, -6.0 + k * 4.0)
        loops = int(seconds / 4.5 + 1)
        if stop:
            loops = max(0, min(loops, int((stop - at - .1 - .03 - k * .4) / 4.5)))
        steps = [('W', .01 + k * .4), ('T', AWAY, a, .01)] + [('T', a, b, 4.5)] * loops + [('T', b, AWAY, .01)]
        piece.tween(name + 'Flows', steps)
    world.stage(root, name + 'Flows', at, 0, z, wake=1.0, until=at + seconds + 2)


def fountain(world, name, at, side, z):
    """A fountain of lava bursting out of the river beside the causeway on a drum hit."""
    p = world.p
    root = Node(name)
    jet = root.child(name + 'Jet', scale=.001)
    jet.shape(p.ember).tube((0, 0, 0), (0, 14.0, 0), 1.3, .5, sides=6)
    jet.shape(p.lava).tube((0, 0, 0), (0, 8.0, 0), 1.8, .9, sides=6)
    jet.shape(p.ember).dome((0, 13.0, 0), (2.0, 1.8, 2.0), sides=6, bands=2, sweep=180)
    jet.tween(name + 'Bursts', [('S', TINY, FULL, .12), ('S', FULL, (1.2, 1.3, 1.2), .3), ('S', (1.2, 1.3, 1.2), TINY, .5)])
    for k in range(3):
        drop = root.child(f'{name}Drop{k}', at=AWAY)
        drop.shape(p.ember).dome((0, 0, 0), (.4, .4, .4), sides=5, bands=2, sweep=180)
        top, land = (side * (k - 1) * 1.2, 7.0 + k, (k - 1) * 2.0), (side * (k - 1) * 3.0 + side * 2.0, 0, (k - 1) * 4.0)
        drop.tween(name + 'Bursts', [('T', AWAY, (0, 1, 0), .01), ('T', (0, 1, 0), top, .45), ('T', top, land, .55), ('T', land, AWAY, .01)])
    world.stage(root, name + 'Bursts', at, side * 6.5, z, wake=3.0, until=at + 2)


def skimmer(world, name, at, side, seconds=7.0):
    """A small hovering work platform skimming across the lava beside the lane, a droid at its rail."""
    from .fates_crowd import figure
    p = world.p
    root = Node(name)
    run = root.child(name + 'Run', at=AWAY)
    run.shape(p.steel).box((0, 0, 0), (2.0, .3, 1.4))
    run.shape(p.lava).box((0, -.2, 0), (1.6, .05, 1.0))
    figure(run.child(name + 'Droid', at=(.3, .15, 0), rot=euler(y=-90 * side)), p)
    a, b = (side * 16.0, 1.0, 26.0), (side * 9.5, .8, SPEED * seconds - 2.0)
    run.tween(name + 'Skims', [('T', AWAY, a, .01), ('T', a, b, seconds), ('T', b, AWAY, .01)])
    world.stage(root, name + 'Skims', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


def breakaway(world, name, start, falls, side, level_at=None, ahead=16.0, x=6.5):
    """The collector arm breaks loose: an eight-metre barge with its ten-metre tower and two droids aboard floats down
    the river beside the causeway. It starts `ahead` metres in front of the player, `x` out; the player draws up on
    it until `level_at`, when it is eight metres ahead and fills the right of the view; from then it pitches forward
    toward the fall (10 to 45 degrees by `falls`), crosses the fall's bright lip and drops out of sight in a spray of
    sparks and a column of lava. Dark body, bright trim. -> (z of the fall's lip, the lip's model)."""
    from .fates_crowd import figure
    p = world.p
    level_at = level_at if level_at is not None else falls - 2.7
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    tilt = ride.child(name + 'Tilt')
    black, steel, pale, ember, laser = (tilt.shape(m) for m in (p.black, p.steel, p.pale, p.ember, p.laser))
    black.box((0, .5, 0), (8.0, 1.6, 8.0))                                           # the barge
    steel.box((0, 1.32, 0), (7.6, .06, 7.6))
    for sx in (-1, 1):                                                               # its pale deck edge and lit rim
        pale.box((sx * 3.85, 1.38, 0), (.14, .1, 7.8))
        pale.box((0, 1.38, sx * 3.85), (7.8, .1, .14))
        ember.box((sx * 4.02, .4, 0), (.04, .25, 7.4))
    tower = tilt.child(name + 'Tower', at=(side * 1.6, 1.3, 1.0))
    tower.shape(p.black).box((0, 5.0, 0), (2.8, 10.0, 2.8), taper=(.45, .45))       # the collector tower
    for k in range(6):                                                               # amber windows down its face
        y = 1.2 + k * 1.5
        w = 2.4 - y * .14
        tower.shape(p.ember).box((0, y, -(w / 2 + .03)), (w * .5, .35, .04))
    tower.shape(p.black).box((0, 10.6, 0), (3.2, 1.6, 2.6))                          # its cabin, lit
    tower.shape(p.ember).box((0, 10.7, -1.33), (2.4, .5, .04))
    tower.shape(p.laser).dome((0, 11.6, 0), (.35, .35, .35), sides=6, bands=2, sweep=180)   # a red beacon on top
    tower.shape(p.steel).box((-side * 3.6, 9.8, 0), (6.0, .4, .5))                   # the collector arm, a boom over the lane side
    tower.shape(p.pale).box((-side * 3.6, 10.02, -.26), (5.8, .06, .04))
    tower.shape(p.steel).tube((-side * 6.4, 9.6, 0), (-side * 6.4, 6.6, 0), .06, sides=3)
    tower.shape(p.black).box((-side * 6.4, 6.0, 0), (1.2, 1.0, 1.0), taper=(1.3, 1.0))   # its bucket, glowing with ore
    tower.shape(p.ember).box((-side * 6.4, 6.52, 0), (1.3, .05, 1.1))
    seconds = falls - start
    for k in range(2):                                                               # two droids on deck, pale against it
        home = (-side * (.4 + k * 1.6), 1.35, k * 2.0 - 1.5)
        droid = tilt.child(f'{name}Droid{k}', at=home, rot=euler(y=-90 * side))
        figure(droid, p)
        slide = (-side * .4 - k * .2, 1.35, 3.4)                                    # sliding forward down the tilted deck
        droid.tween(name + 'Rides', [('W', (level_at - start) + k * .4), ('T', home, slide, falls - level_at - k * .4), ('T', slide, (slide[0], -3.0, 5.5), .5)])
    rel = lambda seconds_, ahead_: (side * x, 0, SPEED * (seconds_ - start) + ahead_)
    a, m, b = rel(start, ahead), rel(level_at, 8.0), rel(falls, 6.0)
    over = (side * x, -10.0, b[2] + 6.0)
    ride.tween(name + 'Rides', [('T', AWAY, a, .01), ('T', a, m, level_at - start), ('T', m, b, falls - level_at), ('T', b, over, 1.0),
                                ('T', over, AWAY, .01)])
    tilt.tween(name + 'Rides', [('R', (0, 0, 0), (10, 0, -side * 3), level_at - start), ('R', (10, 0, -side * 3), (45, 0, -side * 6), falls - level_at),
                                ('R', (45, 0, -side * 6), (80, 0, -side * 8), .9)])
    lip_z = start * SPEED + b[2] + 5.0                                               # the lip, just ahead of where it goes over
    burst = root.child(name + 'Burst', at=AWAY)                                       # sparks and a splash column
    column = burst.child(name + 'Column', scale=(.001, .001, .001))
    column.shape(p.ember).tube((0, 0, 0), (0, 11.0, 0), 1.0, .3, sides=6)
    column.shape(p.lava).tube((0, 0, 0), (0, 6.0, 0), 1.6, .8, sides=6)
    column.tween(name + 'Rides', [('W', seconds + .6), ('S', TINY, FULL, .15), ('S', FULL, (1.2, 1.3, 1.2), .4), ('S', (1.2, 1.3, 1.2), TINY, .5)])
    for k in range(12):
        spark = burst.child(f'{name}Spark{k}', at=AWAY)
        spark.shape(p.ember if k % 3 else p.pale).box((0, 0, 0), (.22, .22, .22), rot=euler(x=30 * k, y=17 * k))
        q = radians(k * 30)
        top = (cos(q) * (2.0 + k % 3), 6.0 + (k % 4) * 1.5, sin(q) * 2.0)
        land = (cos(q) * (5.0 + k % 4), 0, sin(q) * 4.0)
        spark.tween(name + 'Rides', [('W', seconds + .6), ('T', AWAY, (0, .5, 0), .01), ('T', (0, .5, 0), top, .45), ('T', top, land, .6), ('T', land, AWAY, .01)])
    burst.tween(name + 'Rides', [('W', seconds + .55), ('T', AWAY, (side * x, 0, b[2] + 4.0), .01)])
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=2.0, until=falls + 3)
    lip = Node(name + 'Lip')                                            # the fall: a wide glowing edge across the river
    lip.shape(p.black).box((side * (CAUSEWAY + 8.5), -1.6, .7), (16.0, 3.0, 1.2))
    lip.shape(p.ember).plate([(side * (CAUSEWAY + .4), .05, -.4), (side * (CAUSEWAY + 17.0), .05, -.4), (side * (CAUSEWAY + 17.0), -8.0, 3.0), (side * (CAUSEWAY + .4), -8.0, 3.0)], .1)
    lip.shape(p.pale).box((side * (CAUSEWAY + 8.7), .08, -.45), (16.4, .08, .35))
    lip.shape(p.lava).dome((side * (CAUSEWAY + 8.7), -.4, 2.2), (8.5, 3.0, 2.2), sides=8, bands=2, sweep=90)   # its glow and spray
    lip.shape(p.ember).box((side * (CAUSEWAY + 8.7), 1.0, .4), (15.0, 1.6, .06))                               # spray thrown up off the lip
    return lip_z, lip


# ---------------------------------------------------------------- the control tower
def _tower(node, p, high=17.0):
    """The control tower (centred on its origin): a tapering shaft on a footing, a bulb of a control room with a band
    of lit windows, an antenna mast."""
    steel, black, lava, pale, laser = (node.shape(m) for m in (p.steel, p.black, p.lava, p.pale, p.laser))
    black.box((0, .8, 0), (5.0, 1.6, 5.0), taper=(.8, .8))
    steel.lathe((0, 1.6, 0), (0, high, 0), ((0, 1.6), (.5, 1.0), (1, .9)), sides=8)
    for y in (5.0, 9.0, 13.0):
        lava.lathe((0, y - .1, 0), (0, y + .1, 0), ((0, 1.3), (1, 1.2)), sides=8)
    steel.dome((0, high + 1.2, 0), (3.4, 2.4, 3.4), sides=10, bands=4, sweep=180)
    pale.lathe((0, high + .9, 0), (0, high + 1.6, 0), ((0, 3.42), (1, 3.3)), sides=10)
    steel.tube((0, high + 3.4, 0), (0, high + 7.0, 0), .1, .04, sides=4)
    laser.dome((0, high + 7.0, 0), (.25, .25, .25), sides=6, bands=2, sweep=180)


def tower_falls(world, name, at, side, z, high=17.0):
    """The control tower beside the lane: a geyser of lava bursts under it a beat before `at`, and on `at` it breaks at
    its foot and falls away from the lane."""
    p = world.p
    root = Node(name)
    base = root.child(name + 'Base')
    base.shape(p.black).box((0, .8, 0), (5.0, 1.6, 5.0), taper=(.8, .8))
    pivot = root.child(name + 'Pivot', at=(0, 1.6, 0))
    body = pivot.child(name + 'Body', at=(0, -1.6, 0))
    _tower(body, p, high)
    lean, fall = side * 6, side * 80                                       # on the left (side -1) it falls to -x: positive z
    lean, fall = -lean, -fall
    falls = [('W', .6), ('R', (0, 0, 0), (0, 0, lean), .35), ('R', (0, 0, lean), (0, 0, fall), 1.5),
             ('T', (0, 1.6, 0), (0, -5.0, 0), 2.2)]
    pivot.tween(name + 'Falls', falls, restore=behind(falls, at - .6, z))                  # up again once passed
    for k in range(3):
        geyser = root.child(f'{name}Geyser{k}', at=(side * 1.5 * k, .5, (k - 1) * 1.6), scale=.001)
        geyser.shape(p.lava).tube((0, 0, 0), (0, 9.0, 0), 1.4, .3, sides=6)
        geyser.shape(p.hot).dome((0, 2.0, 0), (2.6, 2.8, 2.6), sides=7, bands=2, sweep=180)
        geyser.tween(name + 'Falls', [('W', k * .12), ('S', TINY, FULL, .2), ('S', FULL, (1.2, 1.3, 1.2), .6), ('S', (1.2, 1.3, 1.2), TINY, .9)])
    blast = root.child(name + 'Blast', at=(side * 9.0, high * .5, 0), scale=.001)
    blast.shape(p.hot).dome((0, 0, 0), (4.0, 3.0, 4.0), sides=8, bands=3, sweep=180)
    blast.shape(p.lava).dome((0, 0, 0), (2.4, 2.0, 2.4), sides=7, bands=2, sweep=180)
    blast.tween(name + 'Falls', [('W', 2.2), ('S', TINY, FULL, .1), ('S', FULL, (1.4, 1.4, 1.4), .5), ('S', (1.4, 1.4, 1.4), TINY, .7)])
    world.stage(root, name + 'Falls', at - .6, side * 11.5, z, wake=6.0, until=max(at + 6, passed(z) + 1.5))
