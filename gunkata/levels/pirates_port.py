"""1. The port at night, under bombardment.

The beach below the town, the surf on the right, palms and rocks and beached longboats, skeletons climbing out of
the surf in the moonlight; then the street through the colonial town (white and cream plastered houses with red
tiled roofs, wooden balconies, shutters, lit windows, an arcade, market stalls, barrels, street lanterns, the
gallows); then the harbour front under the fort (warehouses, the fort's stone wall and its guns, the church's bell
tower, a treadwheel crane on the quay, moored boats), to the cave's mouth in the rock under the fort.

Out in the bay on the right, all the way, the black ship keeps pace with the player and fires on the orchestra's
hits and the drop's downbeats: rolling broadsides, cannonballs arcing in, and what they hit blows apart (a stall,
a palm, the bell tower, the crane).
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from . import pirates_crowd as K
from . import pirates_ships as B
from .pirates_palette import AWAY, FULL, SPEED, TINY
from . import pirates_town as T

STREET = 4.6                         # the house fronts stand this far from the lane (pirates_town.FRONT)
QUAY = 6.6                           # the quay's edge on the right
SHIP_X, SHIP_SCALE, SHIP_Y, SHIP_AHEAD = 18.5, .72, -.5, 19.0      # the black ship out in the bay, riding with the player


def ground_at(world, x, z):
    """The height of the ground at (x, z): the town's terrace above the beach is 4 m up."""
    return max([y for x0, x1, z0, z1, y in getattr(world, 'port_ground', ()) if x0 <= x <= x1 and z0 <= z <= z1] or [0.0])


def put_back(script, fired, z, margin=6.0):
    """Seconds to wait after `script` (fired at `fired`) before its part is put back at rest (Node.tween's restore):
    once the player is `margin` metres past z, out of view behind them (docs/worlds.md, "Set pieces must survive a
    replay")."""
    length = sum(step[-1] for step in script)
    return max(.5, (z + margin) / SPEED - fired - length)


# ---------------------------------------------------------------- the beach
def _sand(node, p):
    """Sixteen metres of beach: golden sand from the town's wall to the surf, ripples, the wet sand's dark edge."""
    sand, wet, rock, navy, moon = node.shape(p.sand), node.shape(p.wet_sand), node.shape(p.rock), node.shape(p.navy), node.shape(p.moon)
    sand.box((-6.0, -.1, 0), (24.0, .16, 16.0))                                        # sand, golden tan (a little under the street, which runs on over it)
    wet.box((5.2, -.07, 0), (1.6, .14, 16.0))                                           # wet sand
    for z in (-6.0, -1.0, 4.0):
        wet.box((0, 0, 0), (10.0, .02, .2), rot=euler(y=8), at=(-3.0, .01, z))
    navy.box((24.0, -.25, 0), (36.0, .2, 16.0))                                        # the sea
    for x, z, w in ((9.0, -5.0, 3.0), (13.0, 3.0, 4.0), (18.0, -2.0, 5.0), (11.5, 6.5, 2.0)):
        moon.box((x, -.14, z), (.15, .02, w))                                           # moonlight on the water


def _surf(node, p, name, at, seconds):
    """Lines of foam that run up the sand and draw back, over and over, from `at` for `seconds`."""
    for k, (dz, w) in enumerate(((-5.0, 5.0), (1.5, 6.0), (6.0, 3.5))):
        line = node.child(f'{name}Foam{k}', at=(7.5, -.1, dz))
        line.shape(p.moon).box((0, 0, 0), (.5, .08, w))
        line.shape(p.white).box((.6, -.02, 0), (.9, .06, w * .8))
        out, up = (7.5, -.1, dz), (5.3, -.02, dz)
        steps = [('W', .01 + k * .9)]
        for _ in range(int(seconds / 3.2)):
            steps += [('T', out, up, 1.4), ('T', up, out, 1.8)]
        line.tween(name + 'Rolls', steps)


def _palm(node, p, lean=12.0, high=8.0):
    """A palm: a ringed trunk curving up and out, a crown of drooping fronds, coconuts."""
    wood, green, bone = node.shape(p.wood), node.shape(p.green), node.shape(p.bone)
    x, y, last = 0.0, 0.0, None
    for k in range(6):
        nx, ny = x + sin(radians(lean)) * high / 6 * (1 + k * .15), y + high / 6
        wood.tube((x, y, 0), (nx, ny, 0), .26 - k * .025, .24 - k * .025, sides=5)
        x, y = nx, ny
    for k in range(8):
        a = radians(k * 45 + 10)
        mid = (x + cos(a) * 1.6, y + .5, sin(a) * 1.6)
        tip = (x + cos(a) * 3.2, y - .9, sin(a) * 3.2)
        side = (-sin(a) * .35, 0, cos(a) * .35)
        green.plate([(x, y + .1, 0), (mid[0] + side[0], mid[1], mid[2] + side[2]), tip, (mid[0] - side[0], mid[1], mid[2] - side[2])], .04)
    for k in range(3):
        bone.dome((x + .25 * cos(k * 2.1), y - .3, .25 * sin(k * 2.1)), (.18, .18, .18), sides=5, bands=2, sweep=180)


def _rocks(node, p, variant=0):
    rock = node.shape(p.rock)
    rock.box((0, 0, 0), (2.4, 1.6, 2.0), taper=(.5, .6), rot=euler(y=25 + variant * 40), at=(0, .7, 0))
    rock.box((0, 0, 0), (1.4, 1.0, 1.4), taper=(.4, .5), rot=euler(y=-15), at=(1.2, .45, 1.1))


def _longboat(node, p):
    """A longboat drawn up on the sand, bow toward the land (-x): a planked hull, thwarts, oars shipped."""
    wood, bone, iron = node.shape(p.wood), node.shape(p.bone), node.shape(p.iron)
    rings = [[(x, y, z * w) for x, y, z in ((0, 0, 0), (.0, .25, -.85), (0, .75, -1.0), (0, .75, 1.0), (0, .25, .85))]
             for w in (.1, .8, 1.0, .9, .2)]
    stations = (-3.0, -1.8, 0.0, 1.8, 3.2)
    wood.hull([[(sx + st, y, z) for sx, y, z in ring] for ring, st in zip(rings, stations)])
    for x in (-1.5, 0.0, 1.5):
        wood.box((x, .55, 0), (.3, .08, 1.8))
    for z in (-.4, .4):
        bone.tube((-2.4, .8, z), (2.6, .7, z * 1.6), .05, sides=3)
    iron.box((-3.0, .9, 0), (.15, .3, .15))


def _sea_wall(node, p):
    """The town's sea wall on the left of the beach (face on +x): stone, a parapet, steps up, a lantern."""
    stone, flame, iron = node.shape(p.stone), node.shape(p.flame), node.shape(p.iron)
    stone.box((-1.0, 1.4, 0), (2.0, 2.8, 16.0))
    for z in (-6.0, -2.0, 2.0, 6.0):
        stone.box((.05, 3.05, z), (.6, .5, 1.4))
    stone.box((.8, .2, 3.5), (1.6, .4, 2.0))
    stone.box((.5, .6, 3.5), (1.0, .4, 2.0))
    iron.tube((.2, 2.8, -4.0), (.2, 4.6, -4.0), .05, sides=4)
    flame.box((.2, 4.75, -4.0), (.22, .3, .22))


# ---------------------------------------------------------------- the town
def house(node, p, variant=0, width=7.0, storeys=2):
    """A colonial house on the street (face on +x, front at x = 0): plastered walls, a red tiled roof whose ridge
    runs along the street, an arched door, tall shuttered windows (some lit), a wooden balcony across the upper floor
    on brackets, a chimney. `variant` changes the plaster, the roof's height and which windows are lit."""
    wall = node.shape(p.white if variant % 2 == 0 else p.bone)
    wood, red, flame, iron, black = node.shape(p.wood), node.shape(p.red), node.shape(p.flame), node.shape(p.iron), node.shape(p.black)
    high = 3.4 * storeys + .4
    wall.box((-3.0, high / 2, 0), (6.0, high, width))
    wall.box((.02, high - .2, 0), (.2, .3, width + .1))                                 # the cornice
    # The roof: a ridge along the street, tiled courses as steps, overhanging the front.
    rise = 2.2 + .4 * (variant % 3)
    for k in range(5):
        y = high + rise * k / 5
        depth = 7.0 * (1 - k / 5)
        red.box((-3.0 + .4 * (1 - k / 5), y + rise / 10, 0), (depth, rise / 5 + .04, width + .3))
    red.box((-3.0, high + rise + .1, 0), (.4, .25, width + .3))
    wood.box((-4.2, high + rise * .7, width * .3), (.7, rise * .9, .7))                 # the chimney, through the roof
    # Ground floor: the arched door, a window either side; upper floors: tall shuttered windows over a balcony.
    door = (variant % 3 - 1) * width * .25
    black.box((.03, 1.2, door), (.06, 2.4, 1.2))
    wood.box((.06, 1.15, door), (.05, 2.2, 1.05))
    black.dome((.03, 2.4, door), (.03, .6, .6), sides=6, bands=2, sweep=180)
    for z in (door - 2.0, door + 2.0):
        if abs(z) < width / 2 - .6:
            (flame if (variant + int(z)) % 3 == 0 else black).box((.04, 1.6, z), (.05, 1.4, .9))
            wood.box((.08, 1.6, z - .65), (.05, 1.5, .4))
            wood.box((.08, 1.6, z + .65), (.05, 1.5, .4))
    for s in range(1, storeys):
        y = s * 3.4
        wood.box((.55, y + .05, 0), (1.1, .14, width - .6))                               # the balcony
        for k in range(int((width - .6) / .5) + 1):
            wood.box((1.06, y + .55, -width / 2 + .3 + k * .5), (.05, .9, .05))
        wood.box((1.06, y + 1.0, 0), (.08, .08, width - .6))
        for z in (-width * .28, 0.0, width * .28):
            lit = (variant + s + int(z * 3)) % 3 == 0
            (flame if lit else black).box((.04, y + 1.4, z), (.05, 2.0, 1.0))
            wood.box((.08, y + 1.4, z - .7), (.05, 2.0, .45))
            wood.box((.08, y + 1.4, z + .7), (.05, 2.0, .45))
        for z in (-width / 2 + .5, width / 2 - .5):
            wood.box((0, 0, 0), (.8, .12, .12), rot=euler(z=30), at=(.4, y - .3, z))
    if variant % 4 == 3:                                                                 # an arcade along the front
        for z in (-width / 2 + .4, -width / 6, width / 6, width / 2 - .4):
            wall.box((.9, 1.6, z), (.6, 3.2, .6))
        wall.box((.9, 3.3, 0), (.6, .3, width))
    iron.tube((.1, 2.9, door + .9), (.7, 2.9, door + .9), .03, sides=3)                  # a lantern by the door
    flame.box((.7, 2.65, door + .9), (.18, .28, .18))


def _stall(node, p, name=None, blown_at=None, back=None):
    """A market stall (face on +x): four posts, an awning striped red and white sloping toward the street, a
    counter piled with fruit and a barrel beside it. If `name` is given, the awning and the counter are children
    that are thrown apart when the stall is hit."""
    wood, red, white, gold, green, bone = (node.shape(m) for m in (p.wood, p.red, p.white, p.gold, p.green, p.bone))
    for x, z in ((-.9, -1.3), (-.9, 1.3), (.9, -1.3), (.9, 1.3)):
        wood.box((x, 1.2, z), (.12, 2.4 + (.4 if x < 0 else 0), .12))
    top = node.child(f'{name}Awning') if name else node
    for k in range(6):
        stripe = top.shape(p.red if k % 2 else p.white)
        z = -1.5 + k * .5 + .25
        stripe.box((0, 0, 0), (2.3, .05, .5), rot=euler(z=-12), at=(0, 2.55, z))
    counter = node.child(f'{name}Counter') if name else node
    counter.shape(p.wood).box((.3, .5, 0), (1.0, 1.0, 2.6))
    for k, z in enumerate((-.9, -.3, .3, .9)):
        counter.shape((p.gold, p.red, p.green, p.gold)[k]).dome((.5, 1.0, z), (.3, .2, .25), sides=6, bands=2, sweep=90)
    bone.lathe((1.0, 0, 1.8), (1.0, .9, 1.8), ((0, .32), (.5, .37), (1, .32)), sides=7)
    if name and blown_at is not None:
        flung = [('T', (0, 0, 0), (-1.0, 4.0, 1.0), .5), ('T', (-1.0, 4.0, 1.0), (-.9, -.4, 2.6), .6)]       # up and over, along the street
        knocked = [('T', (0, 0, 0), (-.6, 1.4, -.6), .3), ('T', (-.6, 1.4, -.6), (-.8, -.2, -1.0), .4)]
        top.tween(name + 'Blown', flung, restore=back)
        counter.tween(name + 'Blown', knocked, restore=back)


def _barrels(node, p):
    wood, iron = node.shape(p.wood), node.shape(p.iron)
    for x, z, y in ((0, 0, 0), (.75, .2, 0), (.35, .1, .9), (-.2, .8, 0)):
        wood.lathe((x, y, z), (x, y + .9, z), ((0, .32), (.5, .38), (1, .32)), sides=7)
        iron.lathe((x, y + .2, z), (x, y + .26, z), ((0, .35), (1, .35)), sides=7)
    wood.box((-.6, .45, -.9), (.9, .9, .9))


def _street_lamp(node, p):
    iron, flame = node.shape(p.iron), node.shape(p.flame)
    iron.tube((0, 0, 0), (0, 3.4, 0), .07, .05, sides=5)
    iron.tube((0, 3.4, 0), (.6, 3.5, 0), .04, sides=3)
    flame.lathe((.6, 2.95, 0), (.6, 3.4, 0), ((0, .12), (.5, .2), (1, .1)), sides=5)


def _cobbles(node, p):
    """Eight metres of the street: dark cobbles, a pale gutter each side, kerbs."""
    stone, bone = node.shape(p.stone), node.shape(p.bone)
    stone.box((0, -.07, 0), (STREET * 2 + 2, .14, 8.0))
    for x in (-5.6, 5.6):
        bone.box((x, .005, 0), (.25, .01, 8.0))
    for z in (-3.0, -1.0, 1.0, 3.0):
        stone.box((0, .006, z), (9.0, .01, .05))


# ---------------------------------------------------------------- the harbour front
def _quay(node, p):
    """Sixteen metres of the quay: flagstones, the stone edge on the right, bollards, the harbour water below."""
    stone, iron, navy, moon, bone = (node.shape(m) for m in (p.stone, p.iron, p.navy, p.moon, p.bone))
    stone.box((-3.0, -.11, 0), (19.2, .16, 16.0))
    stone.box((QUAY - .2, -1.2, 0), (.8, 2.4, 16.0))
    bone.box((QUAY - .25, .02, 0), (.7, .04, 16.0))
    for z in (-5.0, 3.0):
        iron.lathe((QUAY - .3, 0, z), (QUAY - .3, .7, z), ((0, .2), (.6, .15), (.8, .24), (1, .2)), sides=6)
    navy.box((24.0, -1.9, 0), (34.0, .2, 16.0))
    for x, z, w in ((10.0, -4.0, 3.0), (15.0, 4.0, 4.5), (20.0, -1.0, 3.5)):
        moon.box((x, -1.78, z), (.15, .02, w))


def _warehouse(node, p, variant=0):
    """A warehouse on the harbour (face on +x): stone below, timber above, a hoist beam and great doors."""
    stone, wood, red, black, flame, bone = (node.shape(m) for m in (p.stone, p.wood, p.red, p.black, p.flame, p.bone))
    stone.box((-4.0, 2.0, 0), (8.0, 4.0, 10.0))
    wood.box((-4.0, 5.5, 0), (8.0, 3.0, 10.0))
    for k in range(4):
        red.box((-4.0 + .5 * (1 - k / 4), 7.15 + k * .5, 0), (8.0 * (1 - k / 4), .56, 10.3))
    black.box((.03, 1.7, -2.0), (.06, 3.4, 2.6))
    wood.box((.06, 1.7, -2.0), (.06, 3.2, .1))
    black.box((.03, 5.5, 2.0), (.06, 1.8, 1.6))
    wood.box((.8, 6.8, 2.0), (1.6, .25, .25))
    bone.tube((1.5, 6.7, 2.0), (1.5, 4.2, 2.0), .03, sides=3)
    wood.box((1.5, 4.0, 2.0), (.6, .4, .6))
    flame.box((.04, 5.5, -2.5), (.05, 1.0, .7))
    flame.box((.04, 5.5, 4.0), (.05, 1.0, .7))


def _fort_wall(node, p):
    """The fort's curtain wall above the harbour (face on +x): a sloping stone face, a cordon, crenellations with
    embrasures and the black muzzles of its guns, a sentry's lantern."""
    stone, iron, flame, bone = node.shape(p.stone), node.shape(p.iron), node.shape(p.flame), node.shape(p.bone)
    stone.box((-2.0, 4.5, 0), (4.0, 9.0, 16.0), taper=(.8, 1), top_shift=(-.4, 0))
    bone.box((-.3, 9.1, 0), (.3, .3, 16.0))
    for z in (-6.0, -2.0, 2.0, 6.0):
        stone.box((-.6, 9.9, z), (1.0, 1.4, 2.4))
        iron.tube((-1.4, 9.6, z + 2.0), (.5, 9.65, z + 2.0), .2, .17, sides=6)
    stone.box((-1.6, 9.5, 0), (1.6, .8, 16.0))
    stone.box((-.9, 9.25, 0), (1.6, .5, 16.0))                                         # the parapet's footing
    iron.tube((0, 9.2, -7.5), (0, 11.0, -7.5), .04, sides=3)
    flame.box((0, 11.15, -7.5), (.2, .3, .2))


def _bastion(node, p):
    """A corner bastion of the fort (face on +x): a sloping stone tower with a sentry box, and the flagstaff with a
    red flag."""
    stone, red, iron, wood = node.shape(p.stone), node.shape(p.red), node.shape(p.iron), node.shape(p.wood)
    stone.box((-4.0, 6.0, 0), (8.0, 12.0, 8.0), taper=(.85, .85))
    for x, z in ((-.4, -3.4), (-.4, 3.4), (-4.0, 3.4), (-7.6, 3.4)):
        stone.box((x, 12.6, z), (.8, 1.2, .8))
    stone.dome((-.3, 12.0, -3.6), (.8, 1.6, .8), sides=6, bands=2, sweep=180)
    wood.tube((-4.0, 12.0, 0), (-4.0, 19.0, 0), .08, sides=4)
    red.plate([(-4.0, 18.9, 0), (-4.0, 18.9, 2.4), (-4.0, 17.4, 2.6), (-4.0, 17.4, 0)], .04)


def _church_base(node, p):
    """The church's tower below the belfry (face on +x): a square plastered shaft with quoins and a round window."""
    white, stone, flame = node.shape(p.white), node.shape(p.stone), node.shape(p.flame)
    white.box((0, 3.5, 0), (4.0, 7.0, 4.0))
    for y in range(0, 7, 2):
        for x, z in ((2.0, 2.0), (2.0, -2.0), (-2.0, 2.0), (-2.0, -2.0)):
            stone.box((x, y + .5, z), (.3, .9, .3))
    flame.lathe((2.02, 5.0, 0), (2.06, 5.0, 0), ((0, .6), (1, .6)), sides=8)
    stone.box((0, 7.1, 0), (4.4, .3, 4.4))


def _belfry(node, p):
    """The belfry: four arched openings, the bell inside, a tiled cap and a cross. Built about its own base."""
    white, gold, red, stone, black = node.shape(p.white), node.shape(p.gold), node.shape(p.red), node.shape(p.stone), node.shape(p.black)
    for x, z in ((1.7, 1.7), (1.7, -1.7), (-1.7, 1.7), (-1.7, -1.7)):
        white.box((x, 1.6, z), (.6, 3.2, .6))
    for sign in (-1, 1):
        white.box((sign * 1.7, 3.0, 0), (.6, .4, 2.8))
        white.box((0, 3.0, sign * 1.7), (2.8, .4, .6))
    black.box((0, 1.6, 0), (2.6, 3.0, 2.6))
    gold.lathe((0, 1.0, 0), (0, 2.6, 0), ((0, .8), (.3, .6), (1, .25)), sides=8)
    stone.box((0, 3.35, 0), (4.4, .3, 4.4))
    red.lathe((0, 3.5, 0), (0, 6.2, 0), ((0, 2.3), (1, .1)), sides=4)
    gold.tube((0, 6.1, 0), (0, 7.4, 0), .06, sides=4)
    gold.box((0, 7.0, 0), (.7, .08, .08))


def _crane_base(node, p):
    """The treadwheel crane's housing on the quay: a timber frame and the great wheel a man walks inside."""
    wood, iron = node.shape(p.wood), node.shape(p.iron)
    for x, z in ((-1.2, -1.2), (-1.2, 1.2), (1.2, -1.2), (1.2, 1.2)):
        wood.box((x, 2.0, z), (.25, 4.0, .25))
    wood.box((0, 4.1, 0), (2.8, .3, 2.8))
    for k in range(12):
        a, b = 2 * pi * k / 12, 2 * pi * (k + 1) / 12
        wood.tube((-1.6, 2.2 + 1.9 * sin(a), 1.9 * cos(a)), (-1.6, 2.2 + 1.9 * sin(b), 1.9 * cos(b)), .1, sides=3)
        wood.tube((-1.6, 2.2, 0), (-1.6, 2.2 + 1.9 * sin(a), 1.9 * cos(a)), .04, sides=3)
    iron.tube((0, 4.2, 0), (0, 6.5, 0), .2, sides=6)
    wood.tube((-1.75, 2.2, 0), (1.2, 2.2, 0), .09, sides=5)                             # the wheel's axle
    wood.box((-1.2, 2.2, 0), (.2, .2, 2.6))                                             # and the beam it turns in


def _crane_jib(node, p):
    """The crane's jib, from its pivot out over the water and up, with its rope, hook and a net of cargo."""
    wood, bone, iron = node.shape(p.wood), node.shape(p.bone), node.shape(p.iron)
    wood.tube((0, 0, 0), (5.5, 5.5, 0), .22, .14, sides=5)
    wood.tube((0, -1.2, 0), (5.5, 5.5, 0), .1, sides=4)
    bone.tube((5.5, 5.5, 0), (5.5, 1.0, 0), .03, sides=3)
    iron.box((5.5, .9, 0), (.2, .25, .1))
    bone.dome((5.5, -.2, 0), (.8, 1.0, .8), sides=6, bands=2, sweep=180)
    wood.box((5.5, -.5, 0), (1.0, .8, 1.0))


def _cave_mouth(node, p):
    """The rock under the fort and the cave's mouth in it, across the lane (face toward -z): a ragged arch ten
    metres wide, the rock rising to the fort's wall above it, weed at the waterline, a lantern either side."""
    rock, green, flame, iron, stone = node.shape(p.rock), node.shape(p.green), node.shape(p.flame), node.shape(p.iron), node.shape(p.stone)
    for sign in (-1, 1):
        rock.box((sign * 13.0, 7.0, 0), (16.0, 14.0, 4.0), taper=(.9, 1))
        rock.box((sign * 6.0, 3.0, -1.0), (2.4, 6.0, 2.0), taper=(.6, .8), top_shift=(-sign * .4, 0))
        green.box((sign * 7.0, .3, -2.05), (6.0, .6, .1))
        iron.tube((sign * 5.4, 3.0, -2.1), (sign * 5.4, 4.2, -2.1), .04, sides=3)
        flame.box((sign * 5.4, 4.35, -2.1), (.25, .35, .25))
    for k in range(9):                                                                   # the arch, ragged
        a, b = pi * k / 9, pi * (k + 1) / 9
        rx, ry = 5.2, 7.2
        inner = [(rx * cos(a), ry * sin(a)), (rx * cos(b), ry * sin(b))]
        rock.plate([(inner[0][0], inner[0][1], -2.0), (inner[1][0], inner[1][1], -2.0), (inner[1][0] * 1.5, inner[1][1] + 3.5 + (k % 2), -2.0),
                    (inner[0][0] * 1.5, inner[0][1] + 3.5 + ((k + 1) % 2), -2.0)], 4.0)
    stone.box((0, 16.0, 1.0), (30.0, 4.0, 4.0))
    for k in range(-6, 7):
        stone.box((k * 2.2, 18.6, -.6), (1.0, 1.2, 1.2))


# ---------------------------------------------------------------- what moves
def ship_in_the_bay(world, name, start, end, volleys, aims=()):
    """The black ship out in the bay on the right, keeping pace with the player from `start` to `end`, firing a
    rolling broadside from its port side on each of `volleys` (seconds)."""
    p = world.p
    root = Node(name)
    ride = root.child(name + 'Ride', at=AWAY)
    travel = (end - start) * SPEED
    ride.tween(name + 'Rides', [('T', AWAY, (0, 0, 0), .01), ('T', (0, 0, 0), (0, 0, travel), end - start - .02),
                                ('T', (0, 0, travel), AWAY, .01)])
    ship = ride.child(name + 'Ship', at=(SHIP_X, SHIP_Y, SHIP_AHEAD), scale=SHIP_SCALE)
    B.black_ship(ship, p)
    # (Her rocking was a 93 s loop: a restart left it running into the next run, so she rides level.)
    B.broadside(ship, p, name + 'Fires', -1, [at - start for at in volleys], size=1.6, world=world, start=start)
    world.events.append((round(start, 4), name + 'Fires'))
    world.stage(root, name + 'Rides', start, 0, start * SPEED, wake=1.0, until=end + 1)


def gun_on_bay_ship(at):
    """Where a cannonball leaves the black ship in the bay (world x, y, z) at `at`: the middle of its port side."""
    return (SHIP_X - 6.8 * SHIP_SCALE, SHIP_Y + B.PORT_Y * SHIP_SCALE, at * SPEED + SHIP_AHEAD)


def impact(world, name, at, x, z, y=0.0, debris=None, size=1.0, rise=5.0):
    """A cannonball strikes: it arcs in from the ship, and where it lands a flash, a spray of earth or water and
    pieces thrown up. `debris` is the paint of what is broken."""
    p = world.p
    if y > -.2:
        y = max(y, ground_at(world, x, z))
    B.ball_arc(world, name + 'Ball', at - 1.0, gun_on_bay_ship(at - 1.0), (x, y + .3, z), seconds=1.0, rise=rise)
    root = Node(name)
    blast = root.child(name + 'Flash', scale=.001)
    blast.shape(p.flame).dome((0, 0, 0), (1.0 * size, 1.1 * size, 1.0 * size), sides=7, bands=3, sweep=180)
    for k in range(7):                                                                  # tongues of fire thrown out from it
        u = radians(k * 51.4)
        tip = (cos(u) * 2.2 * size, (1.6 + .5 * (k % 2)) * size, sin(u) * 2.2 * size)
        blast.shape(p.fire).tube((0, .3 * size, 0), tip, .45 * size, .05, sides=4)
    blast.shape(p.bone).lathe((0, -.2, 0), (0, .5 * size, 0), ((0, 2.0 * size), (1, 1.4 * size)), sides=8)      # a ring of smoke and dust
    blast.tween(name + 'Hits', [('S', TINY, FULL, .08), ('S', FULL, (1.3, 1.6, 1.3), .3), ('S', (1.3, 1.6, 1.3), TINY, .3)])
    for k in range(6):
        a = radians(k * 60 + 15)
        piece = root.child(f'{name}Bit{k}', at=AWAY)
        piece.shape(debris or p.rock).box((0, 0, 0), (.35 * size, .25 * size, .3 * size))
        away = abs(cos(a)) * (1 if x > 0 else -1)                                       # everything thrown out, away from the lane
        out = (away * 3.0 * size, 3.5 * size + (k % 3), sin(a) * 3.0 * size)
        land = (away * 4.5 * size, 0, sin(a) * 4.5 * size)
        piece.tween(name + 'Hits', [('T', AWAY, (0, .4, 0), .01), ('T', (0, .4, 0), out, .45), ('T', out, land, .5), ('T', land, AWAY, .01)])
    world.stage(root, name + 'Hits', at, x, z, wake=2.0, until=at + 2, y=y)


def blown_stall(world, name, at, side, z):
    """A market stall beside the street that a ball hits on `at`: the awning thrown up and over, the counter
    knocked back, fruit and a flash."""
    p = world.p
    kit = getattr(world, 'port_kit', None)
    x = side * 3.65
    if kit is not None:                                               # the nearest place along the street that is free
        for dz in (0, -1.5, 1.5, -3, 3, -4.5, 4.5, -6, 6):
            box = (min(x - .95, x + .95), max(x - .95, x + .95), 0, 2.8, z + dz - 1.6, z + dz + 1.6)
            if kit.ok(box):
                z += dz
                break
    root = Node(name)
    back = put_back([(0, 1.1)], at, z)
    _stall(root, p, name, at, back)
    world.stage(root, name + 'Blown', at, x, z, wake=8.0, until=at + 1.1 + back + 1.0, yaw=0 if side < 0 else 180)
    impact(world, name + 'Hit', at, x, z, debris=p.red, size=.8)


def bell_tower(world, name, at, side, z):
    """The church tower on the harbour front; on `at` a ball takes its belfry: a fireball three times the tower's
    width, the cap thrown up and spinning away, the bell flung out and falling, the four piers and stones of the
    arches flying apart, a column of fire and smoke left standing on the shaft."""
    p = world.p
    world.side(world.model('PiratesChurchBase', _church_base), side, 11.0, z)
    root = Node(name)
    base = (0, 7.25, 0)
    top = root.child(name + 'Top', at=base)
    spin = top.child(name + 'Tumble')
    _belfry(spin, p)
    away = (side * 6.0, 2.0, 5.0)
    goes = [('W', .05), ('T', base, (side * 2.0, 16.0, 2.0), .5), ('T', (side * 2.0, 16.0, 2.0), (side * 7.0, -3.0, 7.0), 1.1),
            ('T', (side * 7.0, -3.0, 7.0), AWAY, .01)]
    back = put_back(goes, at, z, 8.0)
    top.tween(name + 'Goes', goes, restore=back)
    spin.tween(name + 'Goes', [('R', (0, 0, 0), (70, 40, -side * 110), 1.6)], restore=put_back([(0, 1.6)], at, z, 8.0))
    burst = root.child(name + 'Burst', at=(0, 8.5, 0), scale=.001)
    burst.shape(p.flame).dome((0, 0, 0), (4.5, 4.0, 4.5), sides=10, bands=4, sweep=180)
    for k in range(10):                                                                 # tongues of fire thrown out all round
        u = radians(k * 36)
        burst.shape(p.fire).tube((0, 0, 0), (cos(u) * 7.5, 2.5 + 3.0 * (k % 3), sin(u) * 7.5), 1.3, .1, sides=4)
    burst.tween(name + 'Goes', [('S', TINY, FULL, .12), ('S', FULL, (1.3, 1.3, 1.3), .45), ('S', (1.3, 1.3, 1.3), TINY, .5)])
    bell = root.child(name + 'Bell', at=AWAY)                                           # the bell, flung out and falling
    bell.shape(p.gold).lathe((0, -.8, 0), (0, .8, 0), ((0, 1.0), (.3, .75), (1, .3)), sides=8)
    fall = [('W', .08), ('T', AWAY, (0, 8.5, 0), .01), ('T', (0, 8.5, 0), (-side * 3.0, 12.5, 2.0), .5), ('T', (-side * 3.0, 12.5, 2.0), (-side * 5.0, 4.8, 3.0), .9),
            ('W', 3.0), ('T', (-side * 5.0, 4.8, 3.0), AWAY, .01)]
    bell.tween(name + 'Goes', fall)
    for k in range(6):                                                                  # stones of the arches
        u = radians(k * 60 + 20)
        stone = root.child(f'{name}Stone{k}', at=AWAY)
        stone.shape(p.white).box((0, 0, 0), (.7, .5, .6))
        up = (cos(u) * 4.0, 12.5 + (k % 3), sin(u) * 4.0)
        down = (cos(u) * 6.0 * (1 if cos(u) * side > 0 else .3), -1.0, sin(u) * 6.0)
        stone.tween(name + 'Goes', [('W', .05), ('T', AWAY, (0, 8.5, 0), .01), ('T', (0, 8.5, 0), up, .45), ('T', up, down, .8), ('T', down, AWAY, .01)])
    fire = root.child(name + 'Fire', at=(0, 7.4, 0), scale=.001)
    for k in range(5):
        u = radians(k * 72 + 45)
        fire.shape(p.fire).lathe((cos(u) * 1.2, 0, sin(u) * 1.2), (cos(u) * .8, 3.5 + k % 2, sin(u) * .8), ((0, 1.0), (1, .05)), sides=5)
    fire.shape(p.flame).lathe((0, 0, 0), (0, 4.5, 0), ((0, 1.6), (1, .05)), sides=6)
    fire.shape(p.iron).lathe((0, 4.0, 0), (0, 12.0, 0), ((0, 1.4), (.5, 2.4), (1, 1.2)), sides=6)        # the smoke going up
    fire.tween(name + 'Goes', [('W', .1), ('S', TINY, FULL, .3)], restore=put_back([(0, .4)], at, z, 8.0))
    world.stage(root, name + 'Goes', at, side * 11.0, z, wake=10.0, until=max(at + 12, (z + 8.0) / SPEED + 1.5), yaw=0 if side < 0 else 180)
    B.ball_arc(world, name + 'Ball', at - 1.1, gun_on_bay_ship(at - 1.1), (side * 11.0, 8.5, z), seconds=1.1, rise=4.0)


def crane(world, name, at, z):
    """The treadwheel crane on the quay (right); on `at` a ball breaks its jib, which falls into the harbour."""
    p = world.p
    world.put(world.model('PiratesCraneBase', _crane_base), QUAY + 1.6, z)
    root = Node(name)
    jib = root.child(name + 'Jib', at=(0, 6.5, 0))
    _crane_jib(jib, p)
    breaks = [('W', .05), ('R', (0, 0, 0), (0, 0, -70), .9), ('T', (0, 6.5, 0), (2.5, -3.0, 0), .5), ('T', (2.5, -3.0, 0), AWAY, .01)]
    jib.tween(name + 'Breaks', breaks, restore=put_back(breaks, at, z))
    splash = root.child(name + 'Splash', at=(7.0, -1.8, 0), scale=.001)
    splash.shape(p.moon).lathe((0, 0, 0), (0, 4.0, 0), ((0, 1.6), (.5, 1.0), (1, .1)), sides=7)
    splash.shape(p.white).lathe((0, 0, 0), (0, 1.5, 0), ((0, 2.6), (1, 1.6)), sides=7)
    rises = [('W', 1.4), ('S', TINY, FULL, .2), ('S', FULL, (1.2, .1, 1.2), .8)]
    splash.tween(name + 'Breaks', rises, restore=put_back(rises, at, z))
    world.stage(root, name + 'Breaks', at, QUAY + 1.6, z, wake=10.0, until=max(at + 4, (z + 6.0) / SPEED + 1.5))
    impact(world, name + 'Hit', at, QUAY + 1.6, z, y=6.5, debris=p.wood, size=.9)


def palm_falls(world, name, at, side, z):
    """A palm beside the beach that a ball cuts down."""
    p = world.p
    root = Node(name)
    trunk = root.child(name + 'Trunk')
    _palm(trunk, p, lean=side * 10)
    falls = [('W', .1), ('R', (0, 0, 0), (0, 0, -side * 80), 1.1)]
    trunk.tween(name + 'Falls', falls, restore=put_back(falls, at, z, 8.0))                       # away from the lane
    y = ground_at(world, side * 9.0, z)
    world.stage(root, name + 'Falls', at, side * 9.0, z, wake=8.0, until=max(at + 6, (z + 8.0) / SPEED + 1.5), y=y)
    impact(world, name + 'Hit', at, side * 9.0, z, y=y, debris=p.wood, size=.7, rise=9.0)


def longboat_lands(world, name, at, z, x_from=21.0, x_to=8.6, seconds=4.0):
    """A longboat full of the cursed crew rows in out of the dark on the right and runs up onto the sand on `at`:
    skeletons at the thwarts, oars swinging, one standing in the bow with a lantern."""
    p = world.p
    root = Node(name)
    boat = root.child(name + 'Boat', at=AWAY, rot=euler(y=-80))
    _longboat(boat, p)
    for k, x in enumerate((-1.5, 0.0, 1.5)):
        crew = boat.child(f'{name}Crew{k}', at=(x, -.3, 0), rot=euler(y=90), scale=.9)
        K.figure(crew, p, 'deckhand', arms_up=k == 1)
    bow = boat.child(name + 'Bow', at=(-2.6, .4, 0), rot=euler(y=90))
    K.figure(bow, p, 'officer')
    bow.shape(p.flame).box((.6, 1.6, .4), (.2, .3, .2))
    a, b = (x_from, -.3, 0), (x_to, -.05, 0)
    boat.tween(name + 'Rows', [('T', AWAY, a, .01), ('T', a, b, seconds), ('W', 6.0), ('T', b, AWAY, .01)])
    for k, side in enumerate((-1, 1)):
        oar = boat.child(f'{name}Oar{k}', at=(.5, .7, side * .9))
        oar.shape(p.wood).tube((0, 0, 0), (0, -.6, side * 2.2), .05, sides=3)
        stroke = [('R', (0, 0, 0), (0, 35, 0), .5), ('R', (0, 35, 0), (0, -10, 0), .5)]
        oar.tween(name + 'Rows', stroke * int(seconds))
    world.stage(root, name + 'Rows', at - seconds, 0, z, wake=2.0, until=at + 7)


def rises_from_surf(world, index, appears, x, z, kind='deckhand'):
    """A skeleton climbs up out of the surf (or the sand) onto its spot and becomes the enemy on its second: it comes
    up from under the water in a second, streaming foam, and is scaled away as the enemy appears."""
    p = world.p
    quay = getattr(world, 'port_quay', None)
    if quay and quay[0] <= z < quay[1]:
        if (round(x, 1), round(z, 1)) in getattr(world, 'port_doors', {}):
            return runs_out(world, index, appears, x, z, kind)
        return climbs_out(world, index, appears, x, z, kind)
    name = f'PiratesSurfRise{index}'
    root = Node(name)
    body = root.child(name + 'Body', at=AWAY)
    K.figure(body, p, kind, arms_up=True)
    deep, up = (0, -2.3, .3), (0, -.05, 0)
    body.tween(name + 'Rises', [('T', AWAY, deep, .01), ('T', deep, up, .95), ('S', FULL, TINY, .02), ('T', up, AWAY, .01)])
    foam = root.child(name + 'Foam', at=(0, -.05, .5), scale=.001)
    foam.shape(p.moon).lathe((0, 0, 0), (0, .6, 0), ((0, .9), (1, .4)), sides=6)
    foam.tween(name + 'Rises', [('W', .2), ('S', TINY, FULL, .2), ('S', FULL, (1.5, .2, 1.5), .5), ('S', (1.5, .2, 1.5), TINY, .1)])   # under a second: a restart's stale tail ends in the loading gap
    world.stage(root, name + 'Rises', appears - 1.1, x, z, wake=2.0, until=appears + 2)


def climbs_out(world, index, appears, x, z, kind='deckhand'):
    """A skeleton climbs up the ladder out of the harbour over the quay's edge and steps onto its spot: it is
    scaled away as the enemy appears there."""
    p = world.p
    name = f'PiratesRunOut{index}'
    root = Node(name)
    body = root.child(name + 'Body', at=AWAY, rot=euler(y=-90))
    K.figure(body, p, kind, arms_up=True)
    deep, edge, spot = (QUAY + .3 - x, -2.2, .8), (QUAY - .3 - x, 0, .8), (0, 0, 0)
    body.tween(name + 'Runs', [('T', AWAY, deep, .01), ('T', deep, edge, .55), ('T', edge, spot, .4), ('S', FULL, TINY, .02),
                               ('T', spot, AWAY, .01)])
    world.stage(root, name + 'Runs', appears - 1.1, x, z, wake=2.0, until=appears + 2)


def runs_out(world, index, appears, x, z, kind='deckhand'):
    """A pirate runs out of a doorway (pirates_town records the door of each spot it builds one for) onto its spot
    and becomes the enemy there on its second: three strides in a second."""
    p = world.p
    name = f'PiratesRunOut{index}'
    root = Node(name)
    side = -1 if x < 0 else 1
    door = getattr(world, 'port_doors', {}).get((round(x, 1), round(z, 1)))
    if door is not None:
        start = (door[0] - x, 0, door[1] - z)
    elif z > getattr(world, 'port_quay', (0, 1e9))[1]:                  # beyond the port (the deck): from the rail
        start = (side * 7.8 - x, 0, 2.0) if abs(x) > .5 else (0, 0, 6.0)
    else:
        start = (side * (STREET - .4) - x, 0, -1.0) if abs(x) > .5 else (0, 0, 6.0)
    turn = 180 if abs(start[0]) < .3 and start[2] > 0 else (-90 if start[0] > 0 else 90)
    body = root.child(name + 'Body', at=AWAY, rot=euler(y=turn))
    K.figure(body, p, kind)
    body.tween(name + 'Runs', [('T', AWAY, start, .01), ('T', start, (0, 0, 0), .95), ('S', FULL, TINY, .02), ('T', (0, 0, 0), AWAY, .01)])
    world.stage(root, name + 'Runs', appears - 1.1, x, z, wake=2.0, until=appears + 2)


def _battery(node, p, length, guns, face=4.5):
    """Sixteen metres (or `length`) of the sea battery on the left of the beach (world-aligned, the lane's side
    face at x -4.5): a sloping stone wall retaining the town's terrace, its walk 4 m up, a coping along the edge,
    and well back from the edge (behind anybody standing on the walk) a low parapet with guns in its embrasures."""
    stone, bone, iron, dark = node.shape(p.stone), node.shape(p.bone), node.shape(p.iron), node.shape(p.black)
    stone.box((-(14.0 + face) / 2, 2.0, 0), (14.0 - face, 4.0, length))
    stone.box((-face + .15, .7, 0), (.4, 1.4, length))                                  # the batter at its foot
    bone.box((-face - .15, 3.97, 0), (.5, .08, length))                                 # the coping
    for k in range(int(length / 2.0)):
        dark.box((-face + .02, 1.0 + (k % 3) * .9, -length / 2 + 1.0 + k * 2.0), (.04, .06, 1.2))   # courses of masonry
    z = -length / 2 + .8
    k = 0
    while z < length / 2 - 1.0:
        stone.box((-8.0, 4.55, z + .7), (1.2, 1.1, 1.4))                                 # merlon
        if guns and k % 2:
            iron.tube((-9.4, 4.55, z + 2.1), (-7.2, 4.6, z + 2.1), .2, .16, sides=6)     # a gun in the embrasure
            node.shape(p.wood).box((-8.9, 4.25, z + 2.1), (1.4, .5, .9))
        z += 2.8
        k += 1


def _careened(node, p):
    """A ship hove down on the beach to be careened (face on +x): heeled right over away from the lane so that her
    bottom, weed and copper at the waterline, faces the player; her masts lie out over the water, tackle runs from
    her mastheads to posts in the sand on the lane's side."""
    wood, green, bone, black = node.shape(p.wood), node.shape(p.green), node.shape(p.bone), node.shape(p.black)
    hull = node.child('Hull', at=(0, .6, 0), rot=euler(z=68))
    h, g = hull.shape(p.wood), hull.shape(p.green)
    rings = []
    for z, w in ((-10.0, .05), (-8.0, .55), (-4.0, .95), (0.0, 1.0), (4.0, .95), (7.5, .7), (9.5, .15)):
        rings.append([(x * w, y, z) for x, y in ((0, 0), (1.4, .5), (2.4, 1.8), (2.6, 3.6), (-2.6, 3.6), (-2.4, 1.8), (-1.4, .5))])
    h.hull(rings)
    g.box((0, .25, 0), (.4, .5, 19.0))                                                   # the keel, green with weed
    for z in (-6.0, -2.0, 2.0, 6.0):
        g.box((0, 1.1, z), (3.6, .12, 1.6))                                              # copper and weed at the waterline
    hull.shape(p.black).box((1.9, 1.6, 3.0), (.6, .9, 1.8), rot=euler(z=40))              # a breach being mended
    for z in (-3.0, 3.5):                                                                # the masts, lying out over the water
        hull.shape(p.wood).tube((0, 3.6, z), (0, 14.0, z * 1.1), .22, .12, sides=5)
    for z in (-3.0, 3.5):
        bone.tube((-.5, 2.2, z), (2.6, .4, z * 1.2), .04, sides=3)                       # the tackle, to posts in the sand
        wood.box((2.7, .5, z * 1.2), (.3, 1.0, .3))
    for z in (-7.0, 0.0, 6.5):
        wood.tube((-3.6, 0, z), (-1.6, 2.0, z), .12, sides=4)                             # shores propping her

def _gibbet(node, p):
    """A gibbet at the water's edge: a post, an arm, an iron cage with what is left of a hanged pirate."""
    from . import pirates_crowd as K
    wood, iron = node.shape(p.wood), node.shape(p.iron)
    wood.box((0, 2.6, 0), (.25, 5.2, .25))
    wood.box((-.6, 5.0, 0), (1.5, .2, .2))
    wood.box((0, 0, 0), (.1, 1.0, .1), rot=euler(z=45), at=(-.35, 4.6, 0))
    iron.tube((-1.2, 4.9, 0), (-1.2, 4.3, 0), .02, sides=3)
    for k in range(6):
        a = 2 * pi * k / 6
        iron.tube((-1.2 + .35 * cos(a), 4.3, .35 * sin(a)), (-1.2 + .35 * cos(a), 2.4, .35 * sin(a)), .02, sides=3)
    iron.lathe((-1.2, 2.35, 0), (-1.2, 2.45, 0), ((0, .37), (1, .37)), sides=6)
    iron.lathe((-1.2, 4.25, 0), (-1.2, 4.35, 0), ((0, .37), (1, .37)), sides=6)
    bones = node.child('Bones', at=(-1.2, 2.45, 0), scale=.85)
    K.figure(bones, p, 'deckhand')


def beach_works(world, kit, z0, z1):
    """The beach under the town (z0 to z1, the town's gate): the sea battery retaining the town's terrace on the
    left, a wharf on piles over the beach and out over the surf to each group of raised enemies on the right (its
    landward end on the battery's walk), stone gun platforms on corbels out from the battery for the raised enemies
    nearer the lane on the left; a careened ship on the right of the first stretch; gibbets at the water's edge."""
    p = world.p
    world.port_ground.append((-40.0, -4.5, z0, z1, 4.0))
    # The wall's face steps back (an embrasure in the walk's edge) where a figure stands deep on the walk: the
    # edge in front of it would hide it.
    deep = [z for x, y, z in kit.raised_in(z0, z1 + 6, -1) if x < -5.2]
    cuts = sorted(set([z0, z1] + [c for d in deep for c in (d - 5.5, d + 1.0) if z0 < c < z1]))
    for a, b in zip(cuts, cuts[1:]):
        face = 5.7 if any(d - 5.5 <= (a + b) / 2 <= d + 1.0 for d in deep) else 4.5
        z = a
        while z < b - .2:
            length = min(16.0, b - z)
            name = world.model(f'PiratesBattery{int(round(length * 10))}_{int(face * 10)}', _battery, length, True, face)
            world.put(name, 0, z + length / 2)
            z += length
    world.seat(-12.5, -4.5, z0, z1, 4.0)
    left = [r for r in kit.raised_in(z0, z1, -1) if not T.covered(world, *r)]
    T.deck(world, kit, -1, T.spans_for(kit, -1, left, at=4.5, least=3.4), at=4.5, style='stone')
    # The wharves: one across for each group on the right, from the battery to past the surf.
    right = sorted(kit.raised_in(z0, z1, 1), key=lambda r: r[2])
    for za, zb, edge in T.spans_for(kit, 1, right, at=9.0, merge=4.0):
        za = min([za] + [z - .9 for x, y, z in kit.raised_in(za - 1, za + .5, -1)])
        T.bridge(world, kit, za, zb, left=4.5, right=9.5, style='timber', walls=False, parapet=False, arch=None)
        world.put(world.model('PiratesWharfDerrick', _wharf_crane), 9.0, zb - .8, 4.0, 180)
    crate = [world.model(f'PiratesCrates{v}', T.crates, v) for v in range(2)]
    rock = world.model('PiratesRocks0', _rocks, 0)
    for appears, x, z, kind in kit.pops_in(z0, z1):
        if not T.cover(world, kit, x, 0.0, z, rock if x > 0 else crate[int(z) % 2], size=(2.0, 1.4, 1.8)):
            T.cover(world, kit, x, 0.0, z, crate[int(z) % 2])
    # The careened ship on the right over the first stretch, the gibbets along the water's edge.
    world.put(world.model('PiratesCareened', _careened), 9.8, z0 + 32.0, 0, 180)
    gibbet = world.model('PiratesGibbet', _gibbet)
    z = z0 + 52.0
    while z < z1 - 4:
        if kit.ok((7.0, 8.5, 0, 5.2, z - .7, z + .7)) and not world.seated(8.0, 4.0, z):
            world.put(gibbet, 8.0, z, 0, 180)
        z += 16.0


def _wharf_crane(node, p):
    """At the wharf's sea end: a post and a swinging derrick with a coil of rope and a lantern."""
    wood, bone, flame = node.shape(p.wood), node.shape(p.bone), node.shape(p.flame)
    wood.box((-.3, 2.0, 0), (.3, 4.0, .3))
    wood.tube((-.3, 3.6, 0), (1.6, 3.2, 0), .08, sides=4)
    bone.tube((1.5, 3.2, 0), (1.5, 1.4, 0), .02, sides=3)
    bone.lathe((-.6, 0, .6), (-.6, .3, .6), ((0, .35), (1, .3)), sides=7)
    flame.box((-.3, 4.15, 0), (.2, .3, .2))


def places(world, where, keep=()):
    """The beach, the town and the harbour front, built round the chart (pirates_town, pirates_harbour). `keep`:
    (z from, z to) stretches of the harbour front on the left given to a set piece (the church under the belfry)."""
    from . import pirates_harbour as H
    from .pirates import plan
    p = world.p
    kit = T.Kit(world)
    world.port_kit = kit
    what = plan(world.chart)
    # The sand of the beach, the palms and houses on the terrace above it, rocks and boats by the surf.
    start, end = where['beach']
    town0, town1 = where['town']
    sand = world.model('PiratesSand', _sand)
    palms = [world.model(f'PiratesPalm{k}', _palm, lean, high) for k, (lean, high) in enumerate(((12.0, 8.0), (-8.0, 9.5)))]
    rocks = [world.model(f'PiratesRocks{v}', _rocks, v) for v in range(2)]
    boat = world.model('PiratesLongboat', _longboat)
    z, index = start, 0
    while z < end + 8:
        world.put(sand, 0, z + 8.0)
        world.dress(palms[index % 2], -9.8 + (index % 2) * 1.0, z + 3.0, yaw=40 * index, y=4.0)
        world.dress(rocks[index % 2], 9.8, z + 12.0, yaw=30 * index, radius=2.0)
        if index % 2 == 1:
            world.dress(boat, 8.4, z + 6.0, yaw=200 + 15 * index, radius=2.5)
        world.side(world.model(f'PiratesHouseBeach{index % 3}', house, index + 1, 8.0), -1, 14.0, z + 8.0, y=4.0)
        index += 1
        z += 16.0
    # The town (its gate first: where it is decides where the battery ends), then the beach works up to it.
    obstacles = sorted(float(r['time']) * SPEED + .5 for r in world.chart.beat_data() if r['obstacles'])
    last = town1 - 12.0
    for z in obstacles:                                         # the arcades go on to the end of the slalom
        if z > last and z - last < 8.0:
            last = z
        elif z > last:
            break
    arc_end = max(town1, last + 3.0)
    built, arcades = T.town(world, kit, town0, arc_end, quay=town1)
    gate = built[0][0] if built else town0
    beach_works(world, kit, start, gate)
    # The harbour front.
    world.port_quay = (arc_end, where['mouth'])
    H.harbour(world, kit, arc_end, where['mouth'], keep, what['crane'] * SPEED + 14.0, where['mouth'])
    T.finish(world, kit, start, where['mouth'])
