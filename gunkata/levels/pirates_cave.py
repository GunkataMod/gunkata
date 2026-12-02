"""2. The treasure cave under the fort.

A sea cave: a floor of wet rock and shallow pools, walls of rock close either side, a low roof broken by holes
through which the moon throws shafts of light, and heaped along the walls the cursed treasure: hills of coins,
chests spilling over, goblets, crowns, candles guttering. On the right, on a stepped dais under the brightest shaft
of moonlight, the stone chest of cursed coins: a heavy carved chest with a face on its front, its lid ajar, gold
inside. In the hush the crew walk across the shafts of moonlight and show as skeletons only while they are in the
light; when the drums come back they rise out of the heaps of gold. At the far end the cave opens on the sea, and a
gangway runs out onto the ship's deck.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from . import pirates_crowd as K
from .pirates_palette import AWAY, FULL, SPEED, TINY

WALL = 8.4                       # the cave's walls stand this far from the lane
ROOF = 9.5
CHEST_X = 3.4                    # the chest stands just right of the lane's line, ahead: in the middle of the view as it comes
CHEST_SCALE = 1.45               # the chest is the hero of the cave: half as big again as life


def _floor(node, p):
    """Eight metres of the cave's floor: rock, a pool of still water with the moon in it, scattered coins."""
    rock, navy, gold, moon = node.shape(p.rock), node.shape(p.navy), node.shape(p.gold), node.shape(p.moon)
    rock.box((0, -.09, 0), (WALL * 2 + 2, .16, 8.0))
    navy.box((-5.5, .005, 1.5), (3.0, .02, 3.5))
    moon.box((-5.2, .02, 1.0), (.8, .01, .15))
    for x, z in ((3.8, -2.5), (6.5, 1.0), (-3.6, -2.8), (4.4, 2.8), (-6.8, -1.0)):
        gold.box((x, .01, z), (.3, .02, .25))


def _wall(node, p, variant=0):
    """Eight metres of the cave's wall (face on +x): leaning slabs of rock, a ledge, weed at the foot, and the roof
    running in over the lane as far as the shafts of light allow."""
    rock, green = node.shape(p.rock), node.shape(p.green)
    for k, (dz, w, h, lean) in enumerate(((-2.5, 3.6, ROOF + 1, 8), (1.2, 4.0, ROOF, -6), (3.4, 2.4, ROOF + 1.5, 4))):
        rock.box((0, 0, 0), (2.4, h, w), taper=(.7, .8), rot=euler(z=lean + variant * 3), at=(-1.0, h / 2, dz))
    rock.box((.2, 2.2, 0), (1.0, .5, 7.5), taper=(.8, .9))
    green.box((.3, .25, 0), (.5, .5, 8.0), taper=(.6, 1))
    rock.box((3.0, ROOF + .6, 0), (7.0, 1.6, 8.0), taper=(.8, 1))                       # the roof over the side
    iron, flame, bone = node.shape(p.iron), node.shape(p.flame), node.shape(p.bone)
    z = -1.5 + variant * 3.0                                                            # a torch in an iron bracket
    iron.tube((.2, 3.0, z), (.7, 3.3, z), .04, sides=3)
    iron.lathe((.7, 3.25, z), (.7, 3.55, z), ((0, .06), (1, .12)), sides=5)
    flame.lathe((.7, 3.55, z), (.7, 4.05, z), ((0, .12), (.6, .1), (1, .01)), sides=5)
    for k in range(5):                                                                  # a chain hanging from the rock
        iron.box((.25, 6.5 - k * .3, z + 2.5), (.05, .22, .1))


def _roof(node, p):
    """The roof over the lane between two shafts of light: a slab of rock with stalactites."""
    rock = node.shape(p.rock)
    rock.box((0, ROOF + 1.2, 0), (WALL * 2, 2.0, 6.0), taper=(1, .9))
    for x, z, h in ((-3.0, -1.5, 1.4), (1.5, 1.0, 1.1), (4.5, -2.0, 1.7), (-5.5, 2.0, 1.2), (0.0, -.5, .7)):
        rock.lathe((x, ROOF + .3, z), (x, ROOF + .3 - h, z), ((0, .32), (1, .02)), sides=5)


def _hoard(node, p, variant=0):
    """A hill of treasure against the wall (face on +x): coins heaped high, a chest spilling over, a goblet, a
    crown, a candelabra, a broken oar, all low enough to hide nobody."""
    gold, wood, flame, iron, red, bone = (node.shape(m) for m in (p.gold, p.wood, p.flame, p.iron, p.red, p.bone))
    gold.dome((-.6, 0, 0), (2.2, 1.5 + .3 * (variant % 2), 3.0), sides=8, bands=3, sweep=90)
    gold.dome((.6, 0, 1.8 - variant), (1.2, .7, 1.2), sides=7, bands=2, sweep=90)
    wood.box((.2, .45, -1.6 + variant * .6), (1.0, .9, .7))
    gold.box((.2, .95, -1.6 + variant * .6), (.95, .15, .65))
    wood.box((-.15, 1.25, -1.6 + variant * .6), (.2, .7, .7))                          # its lid, thrown back
    gold.lathe((.9, 0, -.4), (.9, .55, -.4), ((0, .14), (.15, .04), (.6, .04), (.7, .16), (1, .2)), sides=6)     # a goblet
    gold.lathe((-.2, 1.5, .6), (-.2, 1.75, .6), ((0, .22), (1, .25)), sides=8)                                    # a crown on the heap
    for k in range(5):
        a = radians(k * 72)
        gold.box((-.2 + cos(a) * .22, 1.85, .6 + sin(a) * .22), (.06, .14, .06))
    red.dome((-.2 + .22, 1.6, .6), (.05, .05, .05), sides=4, bands=2, sweep=180)
    iron.tube((1.0, 0, 1.0), (1.0, 1.3, 1.0), .04, sides=4)                             # a candelabra and its candles
    iron.box((1.0, 1.3, 1.0), (.06, .06, .6))
    for dz in (-.25, 0, .25):
        bone.tube((1.0, 1.3, 1.0 + dz), (1.0, 1.55, 1.0 + dz), .03, sides=3)
        flame.box((1.0, 1.62, 1.0 + dz), (.05, .1, .05))
    wood.tube((-.4, 1.0, -2.6), (1.5, 0, -2.0), .06, sides=3)                           # an oar in the heap
    bone.dome((.5, .9, 1.2), (.16, .18, .18), sides=5, bands=2, sweep=180)              # a skull among the coins
    for u, v in ((.3, .2), (.6, -.5), (.1, .7), (.75, .4), (.45, -.15)):                # glints on the coins: on the heap's skin
        a, e = v * 1.4, u * 1.2
        hx, hy, hz = .88 * 2.2 * cos(e) * cos(a) - .6, .88 * (1.5 + .3 * (variant % 2)) * sin(e), .88 * 3.0 * cos(e) * sin(a)   # just inside the faceted skin
        node.shape(p.flame).box((hx, hy + .02, hz), (.1, .06, .1))


def _shaft(node, p, high=ROOF + 3.0, top=.5, foot=1.1, blades=4, pool=1.3, floor=0.0):
    """A shaft of moonlight from a hole in the roof: a few blades of the palest light, hair-thin from the front, each
    a little apart, widening as they fall; motes of dust hanging in it; a bright pool where it lands. Beside the
    lane, never across it."""
    moon, glow = node.shape(p.moon), node.shape(p.glow)
    for k in range(blades):
        a = radians(k * 180 / blades + 20)
        w = (-sin(a) * .025, 0, cos(a) * .025)                                          # thin: light, not a slat
        t0 = (cos(a) * top, high, sin(a) * top)
        f0 = (cos(a) * foot, floor, sin(a) * foot)
        moon.plate([tuple(t - d for t, d in zip(t0, w)), tuple(t + d for t, d in zip(t0, w)),
                    tuple(f + d * 3 for f, d in zip(f0, w)), tuple(f - d * 3 for f, d in zip(f0, w))], .005)
    for k in range(14):                                                                 # dust in the light
        f = (k * .37) % 1.0
        u = radians(k * 77)
        r = top + (foot - top) * (1 - f)
        glow.box((cos(u) * r * .6, floor + .3 + f * (high - floor - .6), sin(u) * r * .6), (.03, .03, .03))
    moon.lathe((0, floor + .01, 0), (0, floor + .03, 0), ((0, pool), (1, pool)), sides=10)
    glow.lathe((0, floor + .015, 0), (0, floor + .035, 0), ((0, pool * .6), (1, pool * .6)), sides=10)


def chest(node, p):
    """The stone chest on its hill of gold (face on +x, toward the lane): a rough stone plinth sunk in a heap of
    coins, and on it the chest: squat, carved all over, four stubby feet, corner posts, a raised border round each
    face, and on the front a great carved face, a skull with deep sockets, a nose cavity and a row of teeth. The lid
    is stepped like a temple's roof, carved round its band, lifted a hand's width; gold glows inside."""
    stone, gold, flame, black, bone = node.shape(p.stone), node.shape(p.gold), node.shape(p.flame), node.shape(p.black), node.shape(p.bone)
    gold.dome((-.6, 0, 0), (2.3, 1.0, 3.0), sides=10, bands=3, sweep=90)               # the hill of coins
    gold.dome((1.6, 0, 1.8), (1.4, .5, 1.2), sides=7, bands=2, sweep=90)
    gold.dome((1.2, 0, -2.2), (1.1, .45, 1.0), sides=7, bands=2, sweep=90)
    stone.box((0, .85, 0), (1.9, .5, 2.4), taper=(.95, .95))                            # the plinth
    y, w, d, h = 1.1, 1.3, 1.9, .95                                                      # the chest: depth, width, height
    for x, z in ((-.5, -.8), (-.5, .8), (.5, -.8), (.5, .8)):
        stone.box((x, y + .06, z), (.26, .12, .26))                                     # its feet
    stone.box((0, y + .12 + h / 2, 0), (w, h, d))
    for x, z in ((-w / 2, -d / 2), (-w / 2, d / 2), (w / 2, -d / 2), (w / 2, d / 2)):
        stone.box((x, y + .12 + h / 2, z), (.16, h + .04, .16))                         # corner posts
    front = w / 2 + .02
    for yy in (y + .2, y + h + .04):                                                     # the raised border of the front
        stone.box((front, yy, 0), (.05, .08, d - .1))
    for zz in (-d / 2 + .1, d / 2 - .1):
        stone.box((front, y + .12 + h / 2, zz), (.05, h - .1, .08))
    for zz in (-.6, .6):                                                                # carved panels either side of the face
        stone.box((front, y + .6, zz), (.04, .5, .3))
        black.box((front + .01, y + .6, zz), (.03, .3, .12))
    stone.box((front + .02, y + .62, 0), (.06, .66, .66), taper=(1, .8))               # the face: a skull
    for zz in (-.14, .14):
        black.box((front + .055, y + .74, zz), (.03, .16, .16))                         # its sockets
    black.box((front + .055, y + .58, 0), (.03, .1, .08))                               # the nose
    for k in range(5):
        bone.box((front + .055, y + .42, -.16 + k * .08), (.03, .08, .05))              # the teeth
    lid = (-.06, y + .12 + h + .22, 0)
    stone.box((0, 0, 0), (w + .12, .14, d + .12), rot=euler(z=12), at=(lid[0], lid[1] - .06, 0))
    stone.box((0, 0, 0), (w - .1, .14, d - .1), rot=euler(z=12), at=(lid[0] - .03, lid[1] + .08, 0))
    stone.box((0, 0, 0), (w - .4, .14, d - .5), rot=euler(z=12), at=(lid[0] - .06, lid[1] + .22, 0))
    gold.box((.1, y + .12 + h - .02, 0), (w - .2, .08, d - .2))                         # the coins inside, glowing
    flame.box((.35, y + .12 + h + .02, 0), (.3, .04, d - .4))
    for k in range(5):                                                                  # spilt down the front
        gold.box((w / 2 + .25 + k * .22, 1.0 - k * .17, -.4 + .2 * k), (.4, .05, .3))
    for z in (-2.0, 2.0):                                                               # skulls in the heap
        bone.dome((1.9, .45, z), (.16, .18, .18), sides=5, bands=2, sweep=180)


def view_chest(modkit=True):
    from .pirates_palette import Palette
    root = Node('PiratesChestView')
    chest(root, Palette(modkit))
    return root


def _idol(node, p):
    """A gold idol on the treasure (face on +x): a squat seated figure with a fan of feathers for a headdress, its
    hands on its knees, on a stepped block."""
    gold, flame = node.shape(p.gold), node.shape(p.flame)
    gold.box((0, .3, 0), (1.0, .6, 1.0))
    gold.box((0, .75, 0), (.8, .3, .8))
    gold.box((0, 1.25, 0), (.5, .7, .6), taper=(.8, .9))
    gold.box((.1, 1.75, 0), (.42, .4, .42))
    for k in range(7):
        u = radians(-60 + k * 20)
        gold.box((0, 0, 0), (.06, .55, .16), rot=euler(x=k * 20 - 60), at=(-.1, 2.1 + cos(u) * .25, sin(u) * .35))
    for z in (-.2, .2):
        gold.box((.3, .95, z), (.4, .12, .14))
    flame.box((.32, 1.8, -.09), (.03, .06, .06))
    flame.box((.32, 1.8, .09), (.03, .06, .06))


def _wreck(node, p):
    """A wrecked longboat full of treasure (face on +x): its hull broken open, heeled over, gold heaped in it and
    spilling, a chest on the thwart, an oar standing."""
    wood, gold, flame = node.shape(p.wood), node.shape(p.gold), node.shape(p.flame)
    stations = (-3.0, -1.8, 0.0, 1.8, 3.2)
    rings = [[(0, 0, 0), (0, .3, -.95 * w), (0, .9, -1.1 * w), (0, .9, 1.1 * w), (0, .3, .95 * w)] for w in (.1, .8, 1.0, .9, .2)]
    wood.hull([[(x, y, z) for _, y, z in [(0, yy, zz) for _, yy, zz in ring]] for ring, x in zip(rings, stations)])
    gold.dome((0, .6, 0), (2.4, .7, .9), sides=8, bands=2, sweep=90)
    wood.box((.6, 1.4, 0), (.8, .5, .6))
    gold.box((.6, 1.7, 0), (.82, .1, .62))
    wood.tube((-1.5, 0, .6), (-1.2, 2.6, 1.2), .05, sides=3)
    for x in (-1.2, .1, 1.2):
        flame.box((x, 1.15, .3), (.12, .05, .12))                                         # glints on the heap


def _glints(node, p):
    """Glints in the gold: points of light scattered over a heap (face on +x)."""
    flame = node.shape(p.flame)
    for k, (x, y, z) in enumerate(((-.2, 1.2, -1.0), (.4, .9, .5), (-.6, 1.5, .2), (.6, .5, -1.6), (.1, .7, 1.8), (-.9, 1.3, 1.2))):
        flame.box((x, y, z), (.07, .07, .07), rot=euler(y=45, x=45))


def _sitting_bones(node, p):
    """A skeleton sitting against the treasure in a pool of moonlight (face on +x), its legs out, its skull hung."""
    from . import pirates_crowd as K
    sit = node.child(node.name + 'Sit', at=(0, -.95, 0), rot=euler(x=-15, y=90))
    K.figure(sit, p, 'deckhand', body=p.moon)


def _far_end(node, p):
    """The cave's far end (face toward -z): rock either side of a wide opening on the night sea, and the gangway
    from the rock out to the ship's deck."""
    rock, wood, bone = node.shape(p.rock), node.shape(p.wood), node.shape(p.bone)
    for sign in (-1, 1):
        rock.box((sign * 12.0, 7.0, 0), (12.0, 14.0, 3.0), taper=(.9, 1))
    rock.box((0, 12.5, 0), (14.0, 5.0, 3.0))
    for k in range(7):
        a = pi * k / 7
        rock.box((cos(a) * 6.4, 8.0 + sin(a) * 2.5, -1.0), (1.6, 1.4, 1.0))
    wood.box((0, -.08, 4.0), (4.2, .14, 8.0))                                          # the gangway's planks
    for sign in (-1, 1):
        wood.box((sign * 2.1, .5, 4.0), (.1, 1.0, 8.0))
        bone.tube((sign * 2.1, 1.05, 0), (sign * 2.1, 1.05, 8.0), .03, sides=3)


def walk_through_light(world, name, at, x, z, seconds=6.0):
    """Two of the crew walk out of the dark, across a shaft of moonlight beside the lane (x, z), and back into the
    dark: in the dark they are dressed men, in the light bare skeletons, changing as they cross its edge."""
    p = world.p
    root = Node(name)
    for k, (dx, delay) in enumerate(((-.5, 0.0), (.6, 1.4))):
        walker = root.child(f'{name}Walk{k}', at=AWAY)
        man = walker.child(f'{name}Man{k}')
        K.figure(man, p, 'sailor' if k else 'officer', body=p.wood)
        bones = walker.child(f'{name}Bones{k}', scale=.001)
        K.figure(bones, p, 'deckhand', body=p.moon)
        a, b = (dx, 0, -3.6), (dx, 0, 3.6)
        enter, leave = seconds * .5 * (1 - 1.0 / 3.6), seconds * .5 * (1 + 1.0 / 3.6)
        walker.tween(name + 'Walks', [('W', .01 + delay), ('T', AWAY, a, .01), ('T', a, b, seconds), ('T', b, AWAY, .01)])
        man.tween(name + 'Walks', [('W', .02 + delay + enter), ('S', FULL, TINY, .05), ('W', leave - enter - .05), ('S', TINY, FULL, .05)])
        bones.tween(name + 'Walks', [('W', .02 + delay + enter), ('S', TINY, FULL, .05), ('W', leave - enter - .05), ('S', FULL, TINY, .05)])
    world.stage(root, name + 'Walks', at, x, z, wake=2.0, until=at + seconds + 3)


def rises_from_gold(world, index, appears, x, z, kind='deckhand'):
    """One of the crew comes up out of the coins on its spot and becomes the enemy on its second: a mound of gold
    swells, bursts, and the skeleton stands up out of it."""
    p = world.p
    name = f'PiratesGoldRise{index}'
    root = Node(name)
    mound = root.child(name + 'Mound', scale=(1, .05, 1))
    mound.shape(p.gold).dome((0, 0, 0), (1.0, .8, 1.0), sides=7, bands=2, sweep=90)
    swell = [('S', (1, .05, 1), (1.1, 1.0, 1.1), .6), ('S', (1.1, 1.0, 1.1), (1.4, .1, 1.4), .3), ('S', (1.4, .1, 1.4), TINY, .1)]
    fired = appears - 1.1
    mound.tween(name + 'Rises', swell, restore=max(.3, (z + 4.0) / SPEED - fired - 1.0))      # flat again once passed
    body = root.child(name + 'Body', at=AWAY)
    K.figure(body, p, kind, arms_up=True)
    deep, up = (0, -1.9, 0), (0, 0, 0)
    body.tween(name + 'Rises', [('W', .5), ('T', AWAY, deep, .01), ('T', deep, up, .45), ('S', FULL, TINY, .02), ('T', up, AWAY, .01)])
    for k in range(5):
        coin = root.child(f'{name}Coin{k}', at=AWAY)
        coin.shape(p.flame).box((0, 0, 0), (.14, .03, .14))
        a = radians(k * 72 + 20)
        out = (cos(a) * 1.4, 2.0 + .3 * (k % 2), sin(a) * 1.4 - .6)
        coin.tween(name + 'Rises', [('W', .1), ('T', AWAY, (0, .3, 0), .01), ('T', (0, .3, 0), out, .35), ('T', out, (out[0] * 1.6, 0, out[2] * 1.6), .4), ('T', (0, 0, 0), AWAY, .01)])
    world.stage(root, name + 'Rises', fired, x, z, wake=2.0, until=max(appears + 2, (z + 8.0) / SPEED))


def chest_wakes(world, name, at, z):
    """On `at` the chest's gold flares and a ring of light runs out over the cave's floor: the curse wakes."""
    p = world.p
    root = Node(name)
    flare = root.child(name + 'Flare', at=(0, 2.0, 0), scale=.001)
    flare.shape(p.flame).dome((0, 0, 0), (1.2, 1.8, 1.4), sides=8, bands=3, sweep=180)
    flare.tween(name + 'Wakes', [('S', TINY, FULL, .1), ('S', FULL, (1.3, 1.3, 1.3), .4), ('S', (1.3, 1.3, 1.3), TINY, .5)])
    ring = root.child(name + 'Ring', at=(0, .04, 0), scale=.001)
    ring.shape(p.moon).lathe((0, 0, 0), (0, .03, 0), ((0, 2.0), (1, 2.0)), sides=12)
    ring.tween(name + 'Wakes', [('S', TINY, (1, 1, 1), .05), ('S', (1, 1, 1), (4.0, 1, 4.0), .9), ('S', (4.0, 1, 4.0), TINY, .05)])
    world.stage(root, name + 'Wakes', at, CHEST_X, z, wake=3.0, until=at + 3)


def _shelf(node, p, length):
    """A shelf of rock along the cave wall (face on +x, its front edge at x = 0, its top at 4.0 m): the rock bulges
    out of the wall and overhangs, the crew's timber boardwalk along its lip, a rope ladder down its back, a lantern
    and spilt coins. Nothing stands on its front edge: the figure's feet are seen from below."""
    rock, wood, bone, gold, flame, iron = (node.shape(m) for m in (p.rock, p.wood, p.bone, p.gold, p.flame, p.iron))
    rock.box((-3.6, 2.0, 0), (3.4, 4.0, length), taper=(1, .9))                       # the rock mass against the wall
    rock.box((-1.9, 3.35, 0), (3.8, 1.3, length - .4), taper=(.75, .95))              # the overhang, thinning outward
    rock.box((-6.2, 6.0, 0), (1.6, 4.0, length + .6), taper=(.7, .8), top_shift=(-.5, 0))   # the wall goes on up behind it
    wood.box((-1.9, 4.0 - .06, 0), (3.8, .12, length - .2))                          # the boardwalk, flush on the rock
    for k in range(int(length / .9)):
        bone.box((-3.6, 4.005, -length / 2 + .45 + k * .9), (3.3, .01, .04))
    for sign in (-1, 1):                                                             # the rope ladder down the back
        bone.tube((-3.3, 4.0, sign * .25 + length / 4), (-3.4, 0, sign * .25 + length / 4), .03, sides=3)
    for k in range(7):
        wood.box((-3.35, .4 + k * .5, length / 4), (.06, .05, .55))
    iron.tube((-3.6, 4.0, -length / 4), (-3.6, 5.4, -length / 4), .04, sides=3)
    flame.box((-3.5, 5.5, -length / 4), (.22, .3, .22))
    gold.box((-2.8, 4.02, length / 5), (.7, .05, .5))


def _stalagmites(node, p):
    """Stalagmites in a cluster, 1.4 to 2.2 m high, coins round their feet."""
    rock, gold = node.shape(p.rock), node.shape(p.gold)
    for x, z, high, r in ((0, 0, 2.2, .45), (.45, .4, 1.4, .3), (-.3, .45, 1.6, .32)):
        rock.lathe((x, 0, z), (x, high, z), ((0, r), (.6, r * .55), (1, .04)), sides=6)
    gold.box((.1, .03, .1), (1.0, .06, .9))


def staging(world, where):
    """Where the cursed crew stand and come from in the cave: shelves of rock along the walls for the raised (their
    boardwalks are World.seat floors), and stalagmites beside each spot the crew rise out of the gold."""
    from .pirates_places import pop_ins
    start, end = where['cave']
    # A shelf's lip is just in front of the figure's feet: a deep shelf hides the feet of whoever stands at its back.
    bands = {}
    for x, y, z in world.chart.raised:
        if start <= z < end and abs(x) > 1.5 and abs(y - 4.0) < .3:
            bands.setdefault((-1 if x < 0 else 1, abs(x) > 4.5), []).append((z, abs(x)))
    for (side, outer), spots in bands.items():
        runs = []
        for z, out in sorted(spots):
            if runs and z - runs[-1][1] < 4.0:
                runs[-1][1], runs[-1][2] = z, min(runs[-1][2], out)
            else:
                runs.append([z, z, out])
        for a, b, out in runs:
            length, lip = round(max(3.0, b - a + 2.6)), out - .8
            world.side(world.model(f'PiratesCaveShelf{length}', _shelf, length), side, lip, (a + b) / 2)
            world.seat(side * lip, side * (lip + 3.6), (a + b) / 2 - length / 2, (a + b) / 2 + length / 2, 4.0)
    rocks = world.model('PiratesStalagmites', _stalagmites)
    for appears, x, z, kind in pop_ins(world.chart):
        if start <= z < end:
            out = -1 if x <= 0 else 1
            world.put(rocks, x + out * (1.5 if abs(x) > 1.5 else 2.6), z + .9, yaw=40 * out)


def places(world, where):
    """The cave from its mouth to its far end."""
    p = world.p
    start, end = where['cave']
    floor_, roof = world.model('PiratesCaveFloor', _floor), world.model('PiratesCaveRoof', _roof)
    walls = [world.model(f'PiratesCaveWall{v}', _wall, v) for v in range(2)]
    hoards = [world.model(f'PiratesHoard{v}', _hoard, v) for v in range(2)]
    shaft = world.model('PiratesMoonShaft', _shaft)
    z, index = start, 0
    while z < end:
        world.put(floor_, 0, z + 4.0)
        world.side(walls[index % 2], -1, WALL, z + 4.0)
        world.side(walls[(index + 1) % 2], 1, WALL, z + 4.0)
        if index % 2 == 0:
            world.put(roof, 0, z + 4.0)
        side = -1 if index % 2 else 1
        world.side(hoards[index % 2], side, WALL - 1.6, z + 2.0)
        if index % 3 == 1:
            world.side(hoards[(index + 1) % 2], -side, WALL - 1.4, z + 5.0)
        if index % 2 == 1:
            world.put(shaft, -side * 6.3, z + 4.0)
        index += 1
        z += 8.0
    zc = where['chest']
    world.side(world.model('PiratesChest', chest), 1, CHEST_X, zc, scale=CHEST_SCALE)
    lid = (1.1 + .12 + .95 + .3) * CHEST_SCALE                                          # the lid's top, in the scaled chest
    world.put(world.model('PiratesChestBeam', _shaft, ROOF + 3.0, 1.2, .9, 6, .8, lid), CHEST_X + .1, zc)   # the hard shaft, its pool on the lid
    world.put(shaft, CHEST_X + .8, zc, scale=1.3)                                       # and the light spilling round it on the gold
    world.put(world.model('PiratesRoofHole', _roof_hole), CHEST_X + .1, zc)
    idol, wreck = world.model('PiratesIdol', _idol), world.model('PiratesWreck', _wreck)
    bones = world.model('PiratesSittingBones', _sitting_bones)
    z, index = start + 4.0, 0
    while z < end - 4:
        side = 1 if index % 2 else -1
        if index % 3 == 0:
            world.dress(idol, side * 6.6, z + 3.0, yaw=0 if side < 0 else 180, radius=1.8)
        index += 1
        z += 6.0
    world.side(wreck, -1, 6.4, zc + 2.0)
    for dz in (-2.6, 2.4):
        world.dress(bones, CHEST_X + 1.6, zc + dz, yaw=180, radius=1.4)
    for k, z in enumerate(range(int(start) + 12, int(end) - 8, 16)):
        side = -1 if k % 2 else 1
        world.dress(bones, side * 6.2, z + 4.0, yaw=0 if side < 0 else 180, radius=1.4)
    world.put(world.model('PiratesCaveEnd', _far_end), 0, where['gangway'] - 4.0)
    staging(world, where)


def _roof_hole(node, p):
    """The hole in the cave's roof the moon shines through: a ragged ring of rock round a gap, high over the chest."""
    rock, moon = node.shape(p.rock), node.shape(p.moon)
    for k in range(8):
        u = radians(k * 45)
        rock.box((0, 0, 0), (1.8, 1.0, 1.0), rot=euler(y=k * 45), at=(cos(u) * 2.3, ROOF + 2.6, sin(u) * 2.3))
    moon.lathe((0, ROOF + 3.2, 0), (0, ROOF + 3.3, 0), ((0, 1.7), (1, 1.7)), sides=8)
