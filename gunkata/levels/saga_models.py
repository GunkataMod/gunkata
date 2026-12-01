"""The models of Rebel Run: the desert's farm, street and ore-crawler; the ice world's trenches, walker, speeders
and shield generator; the forest moon's giant trees, its folk, their gliders and logs, the scout walker and the
bunker. Generic shapes of our own, built from boxes, tubes and domes; nothing is copied from any film or game asset.

Every builder ADDS shapes to the node it is given and returns nothing, so the stage can hang a model on a node it
animates. Vehicles and figures face +z; a building beside the lane has its face on +x (it is placed on the left as
it is and on the right turned 180). Metres; y up. Materials come only from a `Palette` (saga_palette.py). The
`view_*` functions at the foot are for tools/model_view.py.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .halo_covenant import _beam, _loft
from .saga_palette import Palette

# -- attachment points -------------------------------------------------------------------------------------------
CRAWLER_HALF = 4.4                       # the ore-crawler's half width; its tracks are under its sides
CRAWLER_RAMP = (-CRAWLER_HALF - .05, 3.0, 0.0)    # the hinge of its ramp, on its left flank
CRAWLER_RAMP_LONG = 4.2                  # how far the ramp reaches from its hinge
CRAWLER_RAMP_WIDE = 6.4                  # the ramp's width along the hull
WALKER_BELLY = 8.4                       # the big walker's belly above the ground
WALKER_HIPS = {(side, fore): (side * 2.3, 9.2, fore * 4.9) for side in (1, -1) for fore in (1, -1)}
WALKER_SPLAY = .9                        # how far a foot stands out from under its hip toward its end of the body
WALKER_FOOT = 1.1                        # how far a foot stands out from under its hip (sideways)
WALKER_CHIN = (0.0, 9.1, 10.4)           # the mouth of its chin guns
SCOUT_HIP_Y = 4.6                        # the scout walker's hip joint above its feet
SCOUT_HEAD = (0.0, 6.0, 0.4)             # middle of its head
GENERATOR_TOP = 13.5                     # the middle of the shield generator's globe above its foot


def view(name, build, *args, modkit=True, **more):
    node = Node(name)
    build(node, Palette(modkit), *args, **more)
    return node


# ================================================================ 1. the desert
def dune(node, p, variant=0):
    """A dune beside the route: a long low swell of sand with a sharp crest on the side away from the wind."""
    long, wide, high = ((14.0, 7.0, 3.0), (10.0, 6.0, 2.2), (18.0, 9.0, 4.2))[variant % 3]
    node.shape(p.sand).dome((0, 0, 0), (wide, high, long / 2), sides=10, bands=3, sweep=90)
    node.shape(p.gold).hull([[(-wide * .1, high * .98, -long * .36), (wide * .2, high * .98, -long * .36), (wide * .05, high * 1.06, -long * .36)],
                             [(-wide * .2, high * 1.0, 0), (wide * .3, high * 1.0, 0), (wide * .02, high * 1.12, 0)],
                             [(-wide * .1, high * .9, long * .38), (wide * .2, high * .9, long * .38), (wide * .05, high * .96, long * .38)]])


def rock(node, p, variant=0):
    """A wind-cut rock: a block that is wider at the top, as the desert's are."""
    w, h, d = ((2.2, 2.6, 1.8), (1.4, 1.6, 1.6), (3.0, 3.6, 2.4))[variant % 3]
    node.shape(p.sandstone).box((0, h / 2, 0), (w, h, d), taper=(1.3, 1.2), top_shift=(.2 * (variant - 1), 0))
    node.shape(p.sand).box((.1, h + .15, 0), (w * 1.2, .3, d * 1.1), taper=(.8, .8))


def vaporator(node, p, tall=4.6):
    """A moisture vaporator: a thin column on a squat foot, two rings round it, a crown of fins and a spike."""
    steel, pale = node.shape(p.steel), node.shape(p.adobe)
    steel.lathe((0, 0, 0), (0, .6, 0), ((0, .42), (1, .3)), sides=8)
    pale.tube((0, .6, 0), (0, tall - .8, 0), .17, .15, sides=8)
    for y in (1.6, tall - 1.3):
        steel.lathe((0, y - .12, 0), (0, y + .12, 0), ((0, .26), (.5, .3), (1, .26)), sides=8)
    steel.lathe((0, tall - .8, 0), (0, tall - .2, 0), ((0, .2), (1, .34)), sides=8)
    for turn in range(3):
        a = radians(turn * 120 + 30)
        steel.box((0, 0, 0), (.06, .6, .5), rot=euler(y=turn * 120 + 30), at=(.3 * sin(a), tall - .35, .3 * cos(a)))
    steel.tube((0, tall - .2, 0), (0, tall + .5, 0), .05, .01, sides=4)
    node.shape(p.amber).box((0, tall - .5, .32), (.06, .06, .02))


def dome_hut(node, p, big=1.0):
    """A farmstead: a low drum wall under a plaster dome, an arched door on its +x face, a small dome beside it."""
    a, dark, steel = node.shape(p.sandstone), node.shape(p.black), node.shape(p.steel)
    r = 2.6 * big
    a.lathe((0, 0, 0), (0, 1.0, 0), ((0, r + .1), (1, r)), sides=12)
    a.dome((0, 1.0, 0), (r, r * .86, r), sides=12, bands=3, sweep=90)
    a.lathe((0, 1.0 + r * .86 - .1, 0), (0, 1.0 + r * .86 + .3, 0), ((0, .5), (1, .4)), sides=8)     # a vent on top
    dark.box((r - .02, .9, 0), (.12, 1.8, 1.1))                                   # the door
    a.box((r + .12, 1.95, 0), (.3, .3, 1.5), taper=(.8, .7))                       # its lintel
    a.dome((r * .6, 0, r * .9), (1.3, 1.5, 1.3), sides=8, bands=2, sweep=90)       # the small dome
    steel.box((r * .55, 2.2, -r * .7), (.5, .5, .5))                               # a condenser on the roof
    node.shape(p.amber).box((r + .04, 1.3, -.8), (.06, .3, .3))


def courtyard(node, p):
    """The sunken courtyard of a farm, seen as a low ring wall and a dark well, out beside the route."""
    a = node.shape(p.sandstone)
    a.lathe((0, 0, 0), (0, .5, 0), ((0, 4.6), (1, 4.4)), sides=14)
    node.shape(p.black).lathe((0, .01, 0), (0, .52, 0), ((0, 3.8), (1, 3.8)), sides=14)
    for turn in range(4):
        a.box((0, 0, 0), (1.4, .9, .5), rot=euler(y=turn * 90 + 20), at=(4.4 * sin(radians(turn * 90 + 20)), .45, 4.4 * cos(radians(turn * 90 + 20))))


def street_block(node, p, variant=0):
    """A building of the spaceport street (face on +x, its front at x = 0): a plaster block with a rounded parapet,
    a dome over one end, an arched doorway, slit windows, an awning on poles and a vent stack."""
    a, dark, steel = node.shape(p.sandstone), node.shape(p.black), node.shape(p.steel)
    high = (4.6, 5.4, 4.0)[variant % 3]
    a.box((-2.4, high / 2, 0), (4.8, high, 7.2), taper=(.92, .96))
    a.box((-2.4, high + .2, 0), (4.6, .4, 7.0), taper=(.9, .94))                   # the parapet
    a.dome((-2.6, high + .2, -1.6 if variant % 2 else 1.6), (2.0, 1.8, 2.0), sides=10, bands=3, sweep=90)
    dark.box((-.02, 1.2, .9), (.1, 2.4, 1.4))                                      # the doorway
    a.box((.1, 2.6, .9), (.3, .5, 2.0), taper=(.7, .6))
    for z in (-2.4, -1.1):
        dark.box((-.02, 3.1, z), (.08, .9, .35))
    color = (p.red, p.blue, p.gold)[variant % 3]
    node.shape(color).plate([(.0, 3.0, -3.2), (1.6, 2.5, -3.2), (1.6, 2.5, -1.0), (.0, 3.0, -1.0)], .04)    # the awning
    steel.tube((1.55, 0, -3.1), (1.55, 2.5, -3.1), .04, sides=4)
    steel.tube((1.55, 0, -1.1), (1.55, 2.5, -1.1), .04, sides=4)
    steel.tube((-3.8, high, 2.6), (-3.8, high + 1.8, 2.6), .25, .2, sides=6)
    node.shape(p.amber).box((.04, 2.2, -.2), (.04, .2, .5))


def market_stall(node, p):
    """A stall under a cloth, crates in front: low enough to stand beside the lane."""
    a, steel = node.shape(p.sandstone), node.shape(p.steel)
    a.box((0, .45, 0), (1.2, .9, 2.4))
    for z in (-1.1, 1.1):
        steel.tube((.5, 0, z), (.5, 2.2, z), .04, sides=4)
        steel.tube((-.5, 0, z), (-.5, 2.0, z), .04, sides=4)
    node.shape(p.red).plate([(-.7, 2.0, -1.3), (.7, 2.25, -1.3), (.7, 2.25, 1.3), (-.7, 2.0, 1.3)], .04)
    node.shape(p.steel).box((.9, .3, -.5), (.6, .6, .6))
    node.shape(p.gold).box((.9, .25, .5), (.5, .5, .5))


def bay(node, p, length=12.0, half=4.6, high=6.2):
    """The docking bay between the two worlds: a plaster wall with a round-arched mouth on the desert side, a hangar
    tunnel of steel ribs with lit panels and streaks of light along the roof, and a mouth of ice blocks on the far
    side. The lane runs through; nothing is lower than `high` over it or nearer it than `half`."""
    a, steel, dark, white, pale, cyan = (node.shape(m) for m in (p.sandstone, p.steel, p.black, p.white, p.pale, p.cyan))
    z0, z1 = -length / 2, length / 2
    # The desert face: a broad wall with an arch, and two domed towers.
    for side in (-1, 1):
        a.box((side * (half + 4.5), 3.6, z0), (9.0, 7.2, 1.4))
        a.dome((side * (half + 5.5), 7.2, z0), (2.4, 1.8, 2.4), sides=10, bands=3, sweep=90)
        a.box((side * (half + .4), high / 2, z0 - .2), (.8, high, 1.6))
    a.box((0, high + 1.4, z0), (half * 2 + 2, 2.8, 1.4))
    for index in range(8):                                                         # the arch over the mouth: a ring of blocks
        a0, a1 = radians(index * 22.5), radians((index + 1) * 22.5)
        r0, r1 = half + .05, half + .9
        a.plate([(r0 * cos(a0), high - 1.4 + r0 * sin(a0) * .55, z0 - .75), (r1 * cos(a0), high - 1.4 + r1 * sin(a0) * .55, z0 - .75),
                 (r1 * cos(a1), high - 1.4 + r1 * sin(a1) * .55, z0 - .75), (r0 * cos(a1), high - 1.4 + r0 * sin(a1) * .55, z0 - .75)], .3)
    node.shape(p.amber).box((0, high + .5, z0 - .74), (3.0, .2, .04))
    # The tunnel: ribs, walls with lit panels, the roof with streaks of light.
    for z in (z0 + 1.5, z0 + 4.5, z0 + 7.5, z1 - 1.5):
        for side in (-1, 1):
            steel.box((side * (half + .25), high / 2, z), (.5, high, .5))
        steel.box((0, high + .25, z), (half * 2 + 1, .5, .5))
    for side in (-1, 1):
        dark.box((side * (half + .6), high / 2, 0), (.3, high, length))
        for z in (z0 + 3.0, z0 + 6.0, z0 + 9.0):
            cyan.box((side * (half + .44), 2.6, z), (.04, 1.4, 1.6))
        pale.box((side * (half - .2), .05, 0), (.12, .05, length))
    dark.box((0, high + .7, 0), (half * 2 + 1.2, .3, length))
    for x in (-2.4, -.8, .8, 2.4):
        pale.box((x, high + .52, 0), (.08, .04, length - .6))
    # The ice face: blocks of ice heaped round the mouth.
    for index, (x, y, w, h) in enumerate(((-half - 2.2, 2.4, 4.0, 4.8), (half + 2.2, 2.6, 4.0, 5.2), (-half - 5.5, 3.6, 4.2, 7.2),
                                          (half + 5.6, 3.4, 4.4, 6.8), (-2.2, high + 1.6, 5.0, 3.2), (2.6, high + 1.8, 4.6, 3.6))):
        white.box((x, y, z1 + .4), (w, h, 1.6), taper=(.8, .85), top_shift=(.2 * (index % 3 - 1), 0))
    steel.box((0, high + .2, z1), (half * 2, .4, .6))
    node.shape(p.amber).box((0, high - .1, z1 + .32), (2.4, .15, .04))


def ore_crawler(node, p):
    """The ore-crawler: a slab-sided tracked hulk 20 m long and 14 m tall, rusted, its front sloping back from the
    tracks to the roof, a cabin and a crane on top, two long track units under its flanks with tread plates and
    rollers, panels, vents, ladders and a grille of lit slots across its front. Origin on the ground under its middle,
    nose +z. The ramp is a child of the stage (CRAWLER_RAMP)."""
    # Proportions: about 2:1 long to tall, the sides a near-vertical slab, highest toward the front where the hull
    # stops and a long prow slopes down to the tracks; the tracks a third of the length each side, the cabin and crane
    # on the high front deck; rust-brown, the panels in a darker red-brown.
    rust, steel, dark, red, pale = (node.shape(m) for m in (p.rust, p.steel, p.black, p.red, p.adobe))
    w = CRAWLER_HALF
    rings = [(-10.0, w - .2, 3.0, 10.0), (-6.0, w, 3.0, 11.4), (1.0, w, 3.0, 13.4), (5.2, w, 3.0, 13.6), (10.4, w - .5, 3.0, 4.8)]
    rust.hull([[(-hw, y0, z), (hw, y0, z), (hw * .92, y1, z), (-hw * .92, y1, z)] for z, hw, y0, y1 in rings])
    rust.box((0, 14.3, 2.6), (5.4, 1.6, 4.4), taper=(.8, .8))                      # the cabin on the high front deck
    dark.box((0, 14.4, 4.85), (4.2, .5, .1))                                       # its windows
    steel.tube((-1.5, 13.4, -2.0), (-1.5, 17.0, -2.0), .2, sides=6)                # the crane's mast
    steel.tube((-1.5, 16.8, -2.0), (-1.5, 15.5, -8.0), .14, sides=5)               # and its jib, out over the back
    steel.tube((-1.5, 15.5, -8.0), (-1.5, 11.0, -8.2), .03, sides=3)               # the hook's cable
    for side in (-1, 1):
        # Track units under the flanks: a long box, a dark belt of tread plates, rollers.
        steel.box((side * (w - 1.2), 1.5, 0), (2.4, 3.0, 19.0))
        dark.box((side * (w - .02), 1.5, 0), (.1, 2.6, 18.6))
        for k in range(19):
            steel.box((side * (w + .02), .25, -9.0 + k), (.14, .3, .6))            # tread plates along the foot
            steel.box((side * (w + .02), 2.75, -9.0 + k), (.14, .3, .6))
        for z in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5):
            steel.tube((side * (w + .02), 1.5, z), (side * (w + .16), 1.5, z), .95, sides=8)
        # Rust and plates down each flank, a ladder, vents.
        for z0, z1, y in ((-9.0, -6.5, 8.0), (-1.0, 2.5, 8.6), (5.5, 8.5, 6.4), (-5.5, -3.0, 5.0)):
            red.box((side * (w - .16), y, (z0 + z1) / 2), (.1, 3.2, z1 - z0))
        for y in (3.6, 7.0, 10.6):
            steel.box((side * (w - .15), y, 0), (.1, .35, 19.0))
        for y in (4.4, 5.4, 6.4, 7.4, 8.4, 9.4):
            steel.box((side * (w - .1), y, -8.0), (.12, .08, .9))                  # ladder rungs
        for z in (-8.2, -7.8):
            steel.box((side * (w - .1), 7.0, z), (.12, 5.4, .08))
        for z in (6.0, -4.0, 1.0):
            dark.box((side * (w - .14), 10.6, z), (.1, .6, 1.0))
        pale.box((side * (w - .18), 11.6, -2.0), (.08, .3, 14.0))                  # sun-bleached rim
    # The front: a grille of lit slots under the slope, two lamps.
    dark.box((0, 4.2, 10.2), (6.0, 1.6, .2))
    for x in (-2.0, -1.0, 0.0, 1.0, 2.0):
        node.shape(p.amber).box((x, 4.2, 10.32), (.5, .18, .06))
    for x in (-2.8, 2.8):
        node.shape(p.amber).box((x, 6.0, 9.6), (.7, .5, .1))
    red.box((0, 8.0, 7.6), (5.0, .6, .1), rot=None)
    steel.box((0, 12.6, -10.1), (4.0, 2.0, .4))                                    # the exhaust stacks at the back
    for x in (1.6, -1.2):
        steel.tube((x, 12.4, -9.4), (x, 15.4, -9.4), .4, .3, sides=6)
    # The ramp's frame on the left flank, round its opening, lit inside.
    dark.box((-w - .02, 5.1, 0), (.1, 4.2, 4.2))
    node.shape(p.amber).box((-w + .05, 5.1, 0), (.05, 3.0, 3.0))


def scavenger(node, p, load=0, wave=False):
    """One of the small hooded desert scavengers, child-sized (about a metre): a rough brown robe that flares to the
    ground, a deep pointed hood whose face is a black void with two glowing yellow-orange eyes, a bandolier across the
    chest, short arms carrying scrap (a box, a pipe, a wheel) or, with `wave`, one arm raised. Feet at the origin,
    facing +z. Proportions: hood a fifth of its height, robe hem twice as wide as the shoulders."""
    robe, dark, belt = node.shape(p.robe), node.shape(p.black), node.shape(p.steel)
    robe.lathe((0, 0, 0), (0, .66, 0), ((0, .3), (.15, .27), (.6, .2), (1, .15)), sides=8)
    robe.dome((0, .74, -.02), (.18, .2, .19), sides=8, bands=2, sweep=180)
    robe.tube((0, .86, -.06), (0, 1.02, -.16), .1, .02, sides=5)                    # the hood's point, falling back
    robe.lathe((0, .66, .1), (0, .82, .17), ((0, .14), (1, .11)), sides=8)          # the hood's rim round the face
    dark.lathe((0, .7, .155), (0, .78, .175), ((0, .1), (1, .08)), sides=8)          # the face: a black void
    for x in (-.04, .04):
        node.shape(p.amber).box((x, .74, .18), (.035, .03, .012))                  # two glowing eyes
    belt.box((0, 0, 0), (.06, .5, .03), rot=euler(z=40), at=(0, .45, .2))             # the bandolier
    for k in range(3):
        node.shape(p.gold).box((-.06 + k * .06, .45 + (k - 1) * -.05, .22), (.04, .05, .03))
    for x in (-.17, .17):
        if wave and x > 0:
            robe.tube((x * .8, .55, .02), (x * 1.3, .95, .1), .05, sides=4)         # waving
        else:
            robe.tube((x * .8, .5, .02), (x, .38, .22), .05, sides=4)
    scrap = node.shape(p.steel)
    if wave:
        return
    if load == 0:
        scrap.box((0, .4, .3), (.34, .22, .22))
    elif load == 1:
        scrap.tube((-.35, .42, .28), (.35, .46, .26), .05, sides=5)
    elif load == 2:
        scrap.lathe((0, .2, .32), (0, .2, .42), ((0, .22), (1, .22)), sides=8, rot=None)


def carried_droid(node, p):
    """Two scavengers carrying a small droid between them: a squat drum with a domed top and two stubby legs, held
    sideways at waist height."""
    for x in (-.55, .55):
        scavenger(node.child(f'{node.name}Bearer{"L" if x < 0 else "R"}', at=(x, 0, 0)), p, 3)
    body = node.child(node.name + 'Droid', at=(0, .5, .1), rot=euler(z=80))
    body.shape(p.white).lathe((0, -.3, 0), (0, .25, 0), ((0, .2), (1, .2)), sides=8)
    body.shape(p.blue).dome((0, .25, 0), (.2, .16, .2), sides=8, bands=2, sweep=90)
    body.shape(p.blue).box((0, 0, .2), (.12, .2, .02))
    for x in (-.24, .24):
        body.shape(p.white).box((x, -.15, 0), (.08, .5, .12))


def homestead(node, p):
    """A homestead dug into the sand (face on +x): the sunken courtyard's round pit and rim, the domed entrance hut
    on its near side, vaporators round it, a condenser and a parked hover car. About 14 m across."""
    a, dark, steel = node.shape(p.sandstone), node.shape(p.black), node.shape(p.steel)
    a.lathe((-6.0, 0, 0), (-6.0, .6, 0), ((0, 5.6), (1, 5.4)), sides=16)           # the rim
    dark.lathe((-6.0, .02, 0), (-6.0, .62, 0), ((0, 4.7), (1, 4.7)), sides=16)     # the pit, seen as dark
    for turn in range(6):
        a.box((0, 0, 0), (1.2, 1.0, .5), rot=euler(y=turn * 60 + 15), at=(-6.0 + 5.4 * sin(radians(turn * 60 + 15)), .5, 5.4 * cos(radians(turn * 60 + 15))))
    # The entrance hut: a dome with a dark doorway facing the lane.
    a.lathe((-1.0, 0, 0), (-1.0, .8, 0), ((0, 2.1), (1, 2.0)), sides=12)
    a.dome((-1.0, .8, 0), (2.0, 1.9, 2.0), sides=12, bands=3, sweep=90)
    dark.box((.96, .9, 0), (.12, 1.8, 1.1))
    a.box((1.1, 1.9, 0), (.3, .3, 1.5), taper=(.8, .7))
    node.shape(p.amber).box((1.0, 1.4, -.8), (.06, .3, .3))
    steel.box((-1.6, 2.6, -1.0), (.5, .6, .5))


def vaporator_row(node, p, count=3, gap=2.6):
    """A row of vaporators along the route (z), as a farm plants them."""
    for k in range(count):
        sub = node.child(f'{node.name}V{k}', at=(0, 0, (k - (count - 1) / 2) * gap))
        vaporator(sub, p, tall=4.2 + .5 * (k % 2))


def skeleton(node, p):
    """The bones of something enormous, half buried in a dune beside the route (face on +x): a long spine low along the
    sand, ribs that arch up out of it seven metres high toward the lane, and a horned skull at one end."""
    bone, sand = node.shape(p.adobe), node.shape(p.sand)
    sand.dome((-3.0, 0, 0), (5.0, 2.0, 11.0), sides=10, bands=3, sweep=90)
    bone.tube((-2.0, 1.6, -9.0), (-2.0, 1.8, 8.0), .4, .3, sides=6)                 # the spine
    for k, z in enumerate((-6.5, -4.5, -2.5, -.5, 1.5, 3.5, 5.5)):
        high = 6.8 - abs(z + .5) * .35
        bone.tube((-2.0, 1.7, z), (-.6, high * .7, z + .3), .34, .26, sides=6)
        bone.tube((-.6, high * .7, z + .3), (.4, high, z + .5), .26, .14, sides=6)
        bone.tube((.4, high, z + .5), (.6, high - 1.2, z + .6), .1, .04, sides=4)
    bone.box((-1.6, 1.4, 9.6), (1.8, 1.4, 2.4), taper=(.7, .8))                     # the skull
    for side in (-1, 1):
        bone.tube((-1.6 + side * .7, 2.0, 9.4), (-1.6 + side * 1.6, 3.2, 8.4), .2, .04, sides=5)   # horns
    node.shape(p.black).box((-.75, 1.6, 10.2), (.1, .3, .5))


def pack_beast(node, p, rider=True):
    """A shaggy horned beast of burden with a masked rider, to be seen on a dune's crest: a long humped body, a fringe
    of long fur hanging to the knees, four thick legs, a heavy head carried low with great horns curling round beside
    it, a hooded rider sitting high. Nose +z, feet at the origin."""
    fur, horn, dark = node.shape(p.bark), node.shape(p.adobe), node.shape(p.black)
    fur.dome((0, 2.1, 0), (1.1, 1.25, 2.1), sides=10, bands=4, sweep=180)          # the body
    fur.dome((0, 3.0, -.4), (.8, .55, 1.0), sides=8, bands=2, sweep=90)              # the hump
    for k in range(14):                                                               # the fringe: long tassels of fur
        a = radians(k * 360 / 14)
        x, z = 1.05 * sin(a), 2.0 * cos(a)
        fur.tube((x, 1.8, z), (x * 1.15, .7, z * 1.05), .22, .05, sides=4)
    for x in (-.6, .6):
        for z in (-1.2, 1.2):
            fur.tube((x, 1.4, z), (x * 1.05, 0, z), .32, .28, sides=6)
    fur.dome((0, 1.9, 2.5), (.6, .75, .8), sides=8, bands=3, sweep=180)              # the head, low
    for side in (-1, 1):                                                               # horns: up, round, and forward
        horn.tube((side * .45, 2.4, 2.4), (side * 1.05, 2.6, 2.0), .18, .15, sides=6)
        horn.tube((side * 1.05, 2.6, 2.0), (side * 1.25, 1.9, 2.2), .15, .11, sides=6)
        horn.tube((side * 1.25, 1.9, 2.2), (side * .95, 1.5, 2.7), .11, .04, sides=5)
    if rider:
        node.shape(p.adobe).lathe((0, 3.2, -.1), (0, 4.4, 0), ((0, .4), (1, .17)), sides=6)
        node.shape(p.adobe).dome((0, 4.5, .02), (.21, .23, .21), sides=6, bands=2, sweep=180)
        dark.box((0, 4.5, .2), (.16, .08, .04))
        node.shape(p.steel).tube((.35, 3.7, 0), (.6, 5.4, .4), .035, sides=3)        # a staff


def escape_pod(node, p):
    """A crashed escape pod (face on +x): a drum with a domed end tipped into the sand, scorched, with a long furrow
    behind it back along the route."""
    hull, dark, sand = node.shape(p.white), node.shape(p.black), node.shape(p.sand)
    hull.tube((0, .9, 0), (0, 2.6, 1.2), 1.1, 1.0, sides=10)
    hull.dome((0, 2.6, 1.2), (1.0, .8, 1.0), sides=10, bands=2, sweep=90, rot=None)
    dark.box((.95, 1.6, .6), (.1, .9, .6), rot=euler(x=-35))                          # the hatch, blown
    dark.lathe((0, .3, -.4), (0, .9, -.2), ((0, 1.25), (1, 1.12)), sides=10)        # scorched at the foot
    sand.box((0, .1, -9.0), (1.8, .25, 16.0), taper=(.6, .8))                       # the furrow's banks
    dark.box((0, .03, -9.0), (1.0, .06, 16.0))


def arch(node, p, span=4.0, high=4.4):
    """A plaster arch over a side alley (face on +x: across x = 0 at the street front), its two piers along the route."""
    a = node.shape(p.sandstone)
    for z in (-span / 2, span / 2):
        a.box((-.4, high / 2, z), (.8, high, .8))
    for k in range(7):
        a0, a1 = radians(k * 180 / 7), radians((k + 1) * 180 / 7)
        r0, r1 = span / 2 - .4, span / 2 + .4
        a.plate([(-.0, high + r0 * sin(a0) * .6, -r0 * cos(a0)), (-.0, high + r1 * sin(a0) * .6, -r1 * cos(a0)),
                 (-.0, high + r1 * sin(a1) * .6, -r1 * cos(a1)), (-.0, high + r0 * sin(a1) * .6, -r0 * cos(a1))], .8)


def cantina(node, p):
    """The cantina (face on +x): a big low dome with a round doorway spilling light onto the street, a vent tower."""
    a, dark = node.shape(p.sandstone), node.shape(p.black)
    a.lathe((-4.0, 0, 0), (-4.0, 1.4, 0), ((0, 4.2), (1, 4.0)), sides=14)
    a.dome((-4.0, 1.4, 0), (4.0, 3.2, 4.0), sides=14, bands=4, sweep=90)
    a.box((-.3, 1.4, 0), (1.4, 2.8, 3.0), taper=(.9, .8))                          # the porch
    node.shape(p.amber).box((.42, 1.1, 0), (.06, 2.0, 1.4))                       # the doorway, lit
    node.shape(p.amber).plate([(.5, .02, -.9), (3.2, .02, -1.6), (3.2, .02, 1.6), (.5, .02, .9)], .02)   # its light on the street
    a.tube((-4.0, 4.4, 0), (-4.0, 6.4, 0), .5, .4, sides=8)
    node.shape(p.steel).tube((-4.0, 6.4, 0), (-4.0, 8.4, 0), .06, sides=4)


def antenna(node, p, tall=7.0):
    """A thin mast with crossbars and a dish: the spaceport's antennae."""
    steel = node.shape(p.steel)
    steel.tube((0, 0, 0), (0, tall, 0), .08, .05, sides=4)
    for y in (tall * .6, tall * .85):
        steel.box((0, y, 0), (1.4, .06, .06))
    steel.lathe((0, tall - .4, 0), (.4, tall + .2, 0), ((0, .1), (1, .6)), sides=6)
    node.shape(p.ember).box((0, tall + .05, 0), (.12, .12, .12))


def freighter(node, p):
    """A battered freighter landed in a docking bay: a flat saucer with two forked mandibles out front, a cockpit
    tube out on its right side, a dish on top, landing legs; and the bay's round wall low round it. About 12 m across.
    Origin at the middle of the bay floor, the fork pointing +z."""
    hull, steel, dark, a = node.shape(p.white), node.shape(p.steel), node.shape(p.black), node.shape(p.adobe)
    hull.lathe((0, 1.6, 0), (0, 2.4, 0), ((0, 5.6), (.5, 5.8), (1, 5.0)), sides=16)
    hull.dome((0, 2.4, 0), (5.0, .8, 5.0), sides=16, bands=2, sweep=90)
    hull.lathe((0, 1.2, 0), (0, 1.6, 0), ((0, 4.0), (1, 5.6)), sides=16)
    steel.lathe((0, 1.85, 0), (0, 2.15, 0), ((0, 5.84), (1, 5.84)), sides=16)       # the dark band round the rim
    # The fork: two long flat mandibles, straight on their inner faces, tapering to blunt tips, a notch between.
    for side in (-1, 1):
        hull.hull([[(side * .55, 1.55, 4.2), (side * 2.9, 1.55, 4.2), (side * 2.9, 2.45, 4.2), (side * .55, 2.45, 4.2)],
                   [(side * .55, 1.7, 7.4), (side * 2.1, 1.7, 7.4), (side * 2.1, 2.3, 7.4), (side * .55, 2.3, 7.4)],
                   [(side * .55, 1.8, 9.6), (side * 1.25, 1.8, 9.6), (side * 1.25, 2.15, 9.6), (side * .55, 2.15, 9.6)]][::side])
        dark.box((side * .52, 2.0, 7.2), (.06, .3, 4.4))                              # machinery along the inner face
        steel.box((side * 1.5, 2.42, 6.4), (1.0, .08, 2.6), taper=(.7, .5))
        steel.lathe((side * 5.7, 2.0, .0), (side * 6.5, 2.0, .0), ((0, 1.0), (1, .8)), sides=8)   # a docking ring each side
    dark.box((0, 1.9, 4.9), (1.1, .5, 1.6))                                           # the notch's back wall
    # The cockpit: a tube out of the right side that runs forward beside the fork, ending in a glazed cone.
    hull.tube((3.6, 2.3, 1.0), (5.6, 2.3, 2.6), .75, .7, sides=8)
    hull.tube((5.6, 2.3, 2.6), (5.6, 2.3, 5.2), .7, .62, sides=8)
    dark.lathe((5.6, 2.3, 5.2), (5.6, 2.3, 6.0), ((0, .62), (1, .3)), sides=8)
    node.shape(p.cyan).lathe((5.6, 2.3, 5.95), (5.6, 2.3, 6.05), ((0, .3), (1, .2)), sides=8)
    # On top: the gun turret at the middle, the dish forward on the left, vents aft, plating lines.
    steel.lathe((0, 3.1, 0), (0, 3.5, 0), ((0, 1.0), (1, .8)), sides=8)
    for x in (-.25, .25):
        steel.tube((x, 3.6, 0), (x, 3.6, 1.5), .06, sides=4)
    steel.tube((-2.6, 2.9, 2.2), (-2.6, 3.7, 2.2), .12, sides=5)
    steel.lathe((-2.6, 3.7, 2.2), (-2.75, 4.0, 2.9), ((0, .15), (.6, 1.1), (1, 1.2)), sides=10)   # the dish, tilted forward
    for k in range(6):
        ang = radians(180 + (k - 2.5) * 20)
        dark.lathe((3.6 * sin(ang), 2.86, 3.6 * cos(ang)), (3.6 * sin(ang), 2.9, 3.6 * cos(ang)), ((0, .5), (1, .5)), sides=8)   # the vents aft
    for turn in (30, 90, 150, 210, 270, 330):
        dark.box((0, 0, 0), (.08, .06, 2.6), rot=euler(y=turn), at=(3.4 * sin(radians(turn)), 3.02 - .32, 3.4 * cos(radians(turn))))
    node.shape(p.cyan).box((0, 1.95, -5.55), (6.4, .34, .5))                          # the drive's glow at the back
    for turn in (40, 160, 280):
        steel.tube((3.4 * sin(radians(turn)), 1.3, 3.4 * cos(radians(turn))), (3.8 * sin(radians(turn)), 0, 3.8 * cos(radians(turn))), .12, sides=4)
    for k in range(10):
        if k in (3, 4, 6, 7):
            continue                                                               # the bay's wall is open to the street, and behind toward the player so troopers walk out of it in view
        a0, a1 = radians(k * 36 - 90), radians((k + 1) * 36 - 90)
        a.plate([(8.6 * sin(a0), 0, 8.6 * cos(a0)), (8.6 * sin(a1), 0, 8.6 * cos(a1)), (8.6 * sin(a1), 2.6, 8.6 * cos(a1)),
                 (8.6 * sin(a0), 2.6, 8.6 * cos(a0))], .8)


def crawler_ramp(node, p):
    """The ramp, hinged at its foot (the node's origin), standing closed up the flank; it opens outward and down."""
    rust, steel = node.shape(p.rust), node.shape(p.steel)
    rust.box((-.1, CRAWLER_RAMP_LONG / 2, 0), (.2, CRAWLER_RAMP_LONG, CRAWLER_RAMP_WIDE))          # wide enough that the troopers
    for y in (.8, 1.6, 2.4, 3.2):                                                                   # who run out at the drop start on it
        steel.box((-.22, y, 0), (.06, .1, CRAWLER_RAMP_WIDE - .4))
    node.shape(p.amber).box((-.22, CRAWLER_RAMP_LONG - .3, 0), (.04, .12, CRAWLER_RAMP_WIDE - 1.0))


def landspeeder(node, p):
    """An open hover car: a rounded tub, a windscreen, and three turbines at the back. Nose +z."""
    hull, steel, dark = node.shape(p.red), node.shape(p.steel), node.shape(p.black)
    _loft(hull, [(-1.6, .7, .3, .25, .6), (-.8, .9, .35, .3, .6), (.6, .9, .3, .3, .6), (1.6, .55, .2, .25, .55), (2.0, .2, .1, .15, .5)], n=10, power=2.6)
    dark.box((0, .98, -.4), (1.3, .2, 1.4))                                        # the seats
    node.shape(p.cyan).plate([(-.7, .9, .3), (.7, .9, .3), (.6, 1.3, .1), (-.6, 1.3, .1)], .03)
    for x, y in ((-.95, .7), (.95, .7), (0, 1.25)):
        steel.lathe((x, y, -2.4), (x, y, -1.2), ((0, .18), (.3, .26), (1, .22)), sides=8)
        node.shape(p.amber).lathe((x, y, -2.45), (x, y, -2.38), ((0, .16), (1, .16)), sides=8)
    node.shape(p.hot).box((0, .3, .3), (1.0, .06, 2.2))                            # the glow under it


# ================================================================ 2. the ice
def snow_drift(node, p, variant=0):
    w, h, d = ((3.4, .9, 2.4), (2.4, .6, 3.0), (4.4, 1.2, 2.0))[variant % 3]
    node.shape(p.white).dome((0, 0, 0), (w / 2, h, d / 2), sides=8, bands=2, sweep=90)


def trench(node, p, gun=False):
    """Eight metres of a trench line beside the lane (face on +x, the lip of the berm at x = 0): a berm of snow faced
    with a row of sandbags, the dark cut of the trench behind it, timber props, and a gun on a tripod or a rebel
    gunner crouched behind it. Nothing over 1.2 m."""
    white, steel, dark, sand = node.shape(p.white), node.shape(p.steel), node.shape(p.black), node.shape(p.adobe)
    white.box((-.9, .35, 0), (1.8, .7, 8.0), taper=(.6, .96))
    for index, z in enumerate((-3.4, -2.3, -1.2, -.1, 1.0, 2.1, 3.2)):
        sand.box((-.55, .82, z), (.55, .3, 1.0), taper=(.8, .85))
        if index % 2:
            sand.box((-.55, 1.08, z + .5), (.5, .24, .9), taper=(.8, .85))
    dark.box((-2.6, -.02, 0), (1.6, .06, 8.0))
    for z in (-3.6, 0, 3.6):
        steel.box((-1.85, .4, z), (.14, .8, .14))
    if gun:
        steel.tube((-.6, 1.0, -.4), (.4, 1.2, -.4), .07, sides=6)
        steel.box((-.8, .95, -.4), (.3, .25, .3))
        for turn in (0, 120, 240):
            steel.tube((-.8, .95, -.4), (-.8 + .4 * sin(radians(turn)), .4, -.4 + .4 * cos(radians(turn))), .03, sides=4)
    else:
        # A rebel gunner crouched at the berm: a hooded head, a back, a rifle over the bags.
        node.shape(p.adobe).box((-1.2, .7, 1.6), (.45, .7, .4))
        node.shape(p.white).dome((-1.1, 1.08, 1.6), (.17, .2, .17), sides=6, bands=2, sweep=180)
        steel.tube((-1.0, 1.1, 1.5), (-.1, 1.15, 1.5), .03, sides=4)
    node.shape(p.amber).box((-.3, .76, 3.7), (.05, .08, .08))


def ion_dish(node, p):
    """A dish gun on the snow beyond the trench: a drum, a dish turned up, a barrel. Face +x."""
    steel, white, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.blue)
    steel.lathe((0, 0, 0), (0, 1.6, 0), ((0, 1.2), (1, .9)), sides=10)
    white.lathe((0, 1.6, 0), (.8, 3.6, 0), ((0, .3), (.4, 1.6), (1, 2.0)), sides=10)
    blue.tube((0, 2.0, 0), (2.6, 3.0, 0), .16, .1, sides=6)
    node.shape(p.cyan).box((.2, 1.2, 0), (.06, .2, 1.0))


def mast(node, p, tall=7.0):
    """A signal mast: a lattice post with cross-arms and a red light."""
    steel = node.shape(p.steel)
    for x, z in ((-.25, -.25), (.25, -.25), (.25, .25), (-.25, .25)):
        steel.tube((x, 0, z), (x * .4, tall, z * .4), .04, sides=4)
    for y in (2.0, 4.0, 6.0):
        steel.box((0, y, 0), (.6 - y * .05, .06, .6 - y * .05))
    steel.box((0, tall - .6, 0), (1.6, .08, .08))
    node.shape(p.ember).box((0, tall + .1, 0), (.18, .18, .18))


def ridge(node, p, variant=0):
    """A far ridge of snow-covered rock: a long hump with a few crags."""
    w, h, d = ((16.0, 7.0, 20.0), (12.0, 9.0, 16.0), (20.0, 6.0, 24.0))[variant % 3]
    node.shape(p.land).dome((0, 0, 0), (w / 2, h, d / 2), sides=9, bands=3, sweep=90)
    node.shape(p.white).dome((0, h * .55, 0), (w * .36, h * .5, d * .38), sides=8, bands=2, sweep=90)
    node.shape(p.steel).box((w * .1, h * .6, d * .1), (1.6, h * .7, 2.0), taper=(.3, .4))


def generator(node, p):
    """The shield generator: a tapering tower on a wide foot, a huge globe on top with a dark band and a lit ring
    round it, and an aerial. Origin at its foot. Its globe's middle is GENERATOR_TOP up."""
    steel, white, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.black)
    steel.lathe((0, 0, 0), (0, 2.0, 0), ((0, 4.0), (1, 3.0)), sides=12)
    white.lathe((0, 2.0, 0), (0, GENERATOR_TOP - 3.5, 0), ((0, 2.2), (.6, 1.4), (1, 1.6)), sides=10)
    for y in (4.0, 6.5, 9.0):
        steel.lathe((0, y - .2, 0), (0, y + .2, 0), ((0, 2.3 - y * .1), (1, 2.3 - y * .1)), sides=10)
    steel.lathe((0, GENERATOR_TOP - 4.2, 0), (0, GENERATOR_TOP - 3.4, 0), ((0, 1.6), (1, 2.6)), sides=10)    # the cup the globe sits in
    for turn in range(4):
        a = radians(turn * 90 + 45)
        steel.box((0, 0, 0), (.6, 3.0, .6), rot=euler(y=turn * 90 + 45),
                  at=(3.4 * sin(a), 1.4, 3.4 * cos(a)), taper=(.5, .5))


def snow_mount(node, p, rider=True):
    """A shaggy two-legged snow mount with a rider: a deep pear-shaped body that leans forward over two heavy
    haunches, a thick tail held out behind for balance, two small forearms, a long neck and a blunt muzzle with a
    horn that curls down and forward beside each cheek; a saddle with packs, and a hooded rider in goggles holding
    the reins. Nose +z, feet at the origin."""
    fur, horn, dark, kit = node.shape(p.white), node.shape(p.adobe), node.shape(p.black), node.shape(p.robe)
    _loft(fur, [(-1.0, .3, .3, .3, 1.5), (-.5, .6, .6, .6, 1.65), (.1, .68, .75, .7, 1.85), (.6, .5, .6, .5, 2.15), (.95, .3, .4, .3, 2.45)], n=8, power=2.2)
    _loft(fur, [(-1.0, .28, .28, .28, 1.5), (-1.7, .2, .2, .2, 1.3), (-2.5, .1, .1, .1, 1.25), (-3.0, .03, .03, .03, 1.35)], n=6, power=2.0)   # the tail
    for x in (-.42, .42):
        fur.dome((x, 1.45, -.2), (.3, .55, .5), sides=7, bands=2, sweep=180)          # the haunch
        fur.tube((x, 1.2, 0), (x, .7, .45), .2, .14, sides=6)                       # thigh forward to the knee
        fur.tube((x, .7, .45), (x, .16, .0), .13, .1, sides=5)                      # shin back to the ankle
        fur.box((x, .07, .22), (.24, .14, .6), taper=(.8, .6))                       # a long three-toed foot
        fur.tube((x * .8, 2.0, .7), (x * .9, 1.6, 1.0), .08, .05, sides=4)             # the small forearm
    fur.tube((0, 2.4, .9), (0, 3.0, 1.35), .26, .2, sides=7)                        # the neck
    _loft(fur, [(1.2, .22, .22, .2, 3.1), (1.5, .25, .22, .22, 3.08), (1.85, .17, .13, .16, 2.98), (2.0, .12, .08, .1, 2.95)], n=7, power=2.4)   # the head and muzzle
    dark.box((0, 2.9, 2.0), (.16, .04, .04))
    for side in (-1, 1):
        dark.box((side * .21, 3.14, 1.62), (.03, .06, .08))                          # eye
        fur.box((0, 0, 0), (.06, .16, .12), rot=euler(z=-side * 25), at=(side * .2, 3.3, 1.3))       # ear
        # The horn: out from behind the eye, curling down beside the cheek and forward.
        pts = [(side * .22, 3.2, 1.38), (side * .42, 3.08, 1.3), (side * .46, 2.85, 1.42), (side * .36, 2.72, 1.68)]
        for (a, b, r0, r1) in ((pts[0], pts[1], .09, .08), (pts[1], pts[2], .08, .06), (pts[2], pts[3], .06, .02)):
            horn.tube(a, b, r0, r1, sides=5)
    kit.box((0, 0, 0), (.8, .1, .7), rot=euler(x=-14), at=(0, 2.55, -.05))                        # the saddle blanket
    for side in (-1, 1):
        kit.box((side * .62, 2.0, -.5), (.2, .5, .6))                                # a pack each side
    if rider:
        coat = node.shape(p.adobe)
        coat.box((0, 0, 0), (.5, .75, .36), taper=(.85, .9), rot=euler(x=8), at=(0, 3.0, -.05))       # the torso in a parka
        for side in (-1, 1):
            coat.tube((side * .28, 3.25, 0), (side * .22, 2.85, .5), .09, .07, sides=5)       # arms to the reins
            coat.tube((side * .2, 2.7, 0), (side * .6, 2.15, .25), .12, .1, sides=5)          # legs round the body
            dark.tube((side * .2, 2.85, .5), (side * .08, 3.0, 1.5), .015, sides=3)           # reins
        coat.dome((0, 3.55, .0), (.2, .22, .21), sides=7, bands=2, sweep=180)          # the hood
        coat.lathe((0, 3.5, .12), (0, 3.52, .2), ((0, .2), (1, .17)), sides=7)       # its fur rim
        node.shape(p.amber).box((0, 3.57, .21), (.24, .07, .03))                     # goggles
        kit.box((0, 3.42, .2), (.2, .12, .04))                                       # a scarf over the face
        node.shape(p.steel).tube((.3, 3.1, -.3), (.36, 3.9, -.5), .03, sides=4)       # a slung rifle


def ion_cannon(node, p):
    """The great ion cannon: a huge ball on a ringed base, an aperture of light facing up the route. Origin at its foot."""
    steel, white = node.shape(p.steel), node.shape(p.white)
    steel.lathe((0, 0, 0), (0, 2.5, 0), ((0, 4.5), (.5, 3.8), (1, 3.0)), sides=14)
    white.dome((0, 6.2, 0), (4.0, 4.0, 4.0), sides=14, bands=6, sweep=180)
    steel.lathe((0, 6.0, 0), (0, 6.4, 0), ((0, 4.06), (1, 4.06)), sides=14)
    node.shape(p.black).lathe((0, 6.9, 3.4), (0, 7.4, 3.9), ((0, 1.4), (1, 1.2)), sides=10, rot=None)
    node.shape(p.cyan).lathe((0, 7.0, 3.6), (0, 7.1, 3.75), ((0, .9), (1, .9)), sides=10)


def ice_cliff(node, p, gap=5.2, hangar=False):
    """A wall of ice and rock across the route with a pass for the lane (half width `gap`), or, with `hangar`, a cliff
    face along the route (face on +x) with a great hangar mouth lit inside."""
    white, rock, dark = node.shape(p.white), node.shape(p.land), node.shape(p.black)
    if hangar:
        rock.box((-4.0, 8.0, 0), (8.0, 16.0, 30.0), taper=(.7, .9))
        white.box((-3.5, 16.2, 0), (7.0, 1.0, 30.0), taper=(.8, .9))
        dark.box((.05, 4.0, 0), (.2, 8.0, 12.0))                                      # the hangar mouth
        node.shape(p.amber).box((.1, 8.2, 0), (.06, .3, 12.0))
        node.shape(p.cyan).box((.1, .2, 0), (.06, .2, 12.0))
        for z in (-6.2, 6.2):
            node.shape(p.steel).box((.2, 4.0, z), (.4, 8.2, .6))
        return
    for side in (-1, 1):
        rock.box((side * (gap + 12.0), 7.0, 0), (24.0, 14.0, 6.0), taper=(.8, .7))
        white.box((side * (gap + 11.0), 14.2, 0), (22.0, 1.2, 5.0), taper=(.8, .7))
        white.box((side * (gap + .6), 4.0, -2.8), (1.4, 8.0, .6), taper=(.6, 1))
    white.box((0, 16.0, 0), (gap * 2 + 8.0, 4.0, 6.0), taper=(.9, .6))             # the snow bridge over the pass


def transport(node, p):
    """A bulky transport ship: a long clam-shell hull, rounded above and blunt at both ends, open along its belly
    where the cargo pods hang in rows, a small bridge blister above the stern, and a cluster of drives aft. Nose +z,
    origin at its middle."""
    hull, steel, dark = node.shape(p.white), node.shape(p.steel), node.shape(p.black)
    _loft(hull, [(-7.0, 1.2, .8, .3, .2), (-5.5, 2.6, 1.7, .5, .2), (-1.0, 3.3, 2.1, .6, .2), (3.5, 2.9, 1.8, .6, .2), (6.2, 1.8, 1.1, .4, .2), (7.4, .6, .4, .2, .2)], n=10, power=2.4)
    dark.box((0, -.5, 0), (4.6, .5, 11.0), taper=(.8, .85))                          # the open belly
    for z in (-3.6, -1.2, 1.2, 3.6):
        for x in (-1.3, 0, 1.3):
            node.shape(p.rust if (z + x) % 2 else p.steel).box((x, -.95, z), (1.1, .6, 2.0))     # cargo pods
    hull.box((0, 2.5, -4.4), (1.2, .7, 1.6), taper=(.7, .7))                          # the bridge blister
    dark.box((0, 2.6, -3.62), (.9, .25, .06))
    for x in (-1.6, -.55, .55, 1.6):
        steel.lathe((x, .3, -7.6), (x, .3, -6.6), ((0, .5), (1, .42)), sides=7)
        node.shape(p.cyan).lathe((x, .3, -7.66), (x, .3, -7.6), ((0, .38), (1, .4)), sides=7)


def generator_globe(node, p):
    """The generator's globe, centred on the node: a huge white ball with a dark band, a lit ring and an aerial."""
    white, dark = node.shape(p.white), node.shape(p.black)
    white.dome((0, 0, 0), (4.4, 4.2, 4.4), sides=14, bands=5, sweep=180)
    dark.lathe((0, -.35, 0), (0, .35, 0), ((0, 4.42), (1, 4.42)), sides=14)
    node.shape(p.cyan).lathe((0, -.06, 0), (0, .06, 0), ((0, 4.5), (1, 4.5)), sides=14)
    node.shape(p.steel).tube((0, 4.0, 0), (0, 7.5, 0), .15, .05, sides=5)
    node.shape(p.ember).box((0, 7.6, 0), (.3, .3, .3))


def walker_body(node, p):
    """The big walker's body: a tall armoured box in three parts (a long middle and a lower, narrower section at each
    end where the legs hang), slab sides with panel lines, a ridge along the back; a ribbed neck; a boxy head that
    juts forward and droops a little, with a heavy brow, a slit viewport, two chin guns and a cheek gun each side.
    Belly at WALKER_BELLY; head +z."""
    hull, steel, dark = node.shape(p.white), node.shape(p.steel), node.shape(p.black)
    b = WALKER_BELLY
    # The middle: flat slab sides that lean in toward the roof.
    hull.hull([[(-2.6, b + .2, z), (2.6, b + .2, z), (2.75, b + 1.6, z), (1.9, b + 4.0, z), (-1.9, b + 4.0, z), (-2.75, b + 1.6, z)] for z in (-3.6, 3.6)])
    # The end sections: lower and narrower, tapering away from the middle.
    for end in (-1, 1):
        hull.hull([[(-2.45, b + .5, end * 3.6), (2.45, b + .5, end * 3.6), (2.55, b + 1.6, end * 3.6), (1.7, b + 3.6, end * 3.6), (-1.7, b + 3.6, end * 3.6), (-2.55, b + 1.6, end * 3.6)],
                   [(-1.9, b + .9, end * 6.3), (1.9, b + .9, end * 6.3), (2.0, b + 1.7, end * 6.3), (1.3, b + 3.0, end * 6.3), (-1.3, b + 3.0, end * 6.3), (-2.0, b + 1.7, end * 6.3)]][::end])
        dark.box((0, b + 2.0, end * 3.6), (5.3, 3.3, .08))                            # the seam between sections
    steel.box((0, b + 4.1, 0), (2.4, .3, 6.6), taper=(.8, .9))                      # the ridge along the back
    steel.box((0, b + 4.35, -1.0), (1.2, .25, 2.0))
    for side in (-1, 1):
        for z in (-2.4, -.8, .8, 2.4):
            dark.box((side * 2.72, b + 1.3, z), (.05, 2.0, .06))                      # panel lines down the flanks
        dark.box((side * 2.6, b + 2.25, 0), (.3, .06, 7.0))
        dark.box((side * 2.5, b + 2.9, .6), (.3, 1.0, 1.8))                           # side hatch
        steel.box((side * 2.72, b + .8, 0), (.12, .35, 6.8))
        for end in (-1, 1):                                                         # the drive housing over each hip
            steel.box((side * 2.2, b + 1.4, end * 4.9), (.9, 2.2, 2.6), taper=(.85, .8))
    for z in (-3.0, 0.0, 3.0):
        steel.box((0, b + .16, z), (4.4, .12, .5))                                    # ribs under the belly
    # The neck and the head.
    for index in range(4):
        steel.lathe((0, b + 1.7, 6.2 + index * .45), (0, b + 1.7, 6.55 + index * .45), ((0, .85), (.5, 1.0), (1, .85)), sides=8)
    hull.hull([[(-1.3, b + .7, 7.9), (1.3, b + .7, 7.9), (1.5, b + 1.7, 7.9), (1.1, b + 2.9, 7.9), (-1.1, b + 2.9, 7.9), (-1.5, b + 1.7, 7.9)],
               [(-1.35, b + .5, 9.6), (1.35, b + .5, 9.6), (1.5, b + 1.5, 9.6), (1.1, b + 2.7, 9.6), (-1.1, b + 2.7, 9.6), (-1.5, b + 1.5, 9.6)],
               [(-.9, b + .5, 10.7), (.9, b + .5, 10.7), (1.0, b + 1.2, 10.7), (.8, b + 2.0, 10.7), (-.8, b + 2.0, 10.7), (-1.0, b + 1.2, 10.7)]])
    steel.box((0, b + 2.95, 8.9), (2.0, .3, 2.2), taper=(.9, .8))                    # the brow
    dark.box((0, 0, 0), (1.5, .32, .5), rot=euler(x=-34), at=(0, b + 2.25, 10.38))                  # the viewport, on the sloped face
    node.shape(p.ember).box((0, 0, 0), (1.0, .08, .3), rot=euler(x=-34), at=(0, b + 2.29, 10.42))
    for x in (-.55, .55):                                                          # the chin guns
        steel.box((x, WALKER_CHIN[1] - .45, 9.9), (.4, .4, 1.2))
        steel.tube((x, WALKER_CHIN[1] - .45, 10.2), (x, WALKER_CHIN[1] - .45, WALKER_CHIN[2] + 1.3), .13, sides=6)
        steel.tube((x, WALKER_CHIN[1] - .45, WALKER_CHIN[2] + .9), (x, WALKER_CHIN[1] - .45, WALKER_CHIN[2] + 1.3), .19, sides=6)
    for side in (-1, 1):                                                           # the cheek guns on their round mounts
        steel.lathe((side * 1.45, b + 1.5, 9.0), (side * 1.75, b + 1.5, 9.0), ((0, .6), (1, .5)), sides=8)
        steel.tube((side * 1.7, b + 1.5, 9.0), (side * 1.7, b + 1.5, 10.9), .1, sides=5)


def _walker_points(side, fore):
    hip_y = WALKER_HIPS[(1, 1)][1]
    knee = (side * (WALKER_FOOT * .45), -4.0, fore * WALKER_SPLAY * .4)
    foot = (side * WALKER_FOOT, -hip_y + .5, fore * WALKER_SPLAY)
    return knee, foot


def _walker_joint(steel, dark, at, r, side):
    """A big flat disc joint, its axle across the body, with a dark hub cap on the outer face."""
    steel.lathe((at[0] - .55, at[1], at[2]), (at[0] + .55, at[1], at[2]), ((0, r * .86), (.2, r), (.8, r), (1, r * .86)), sides=12)
    dark.lathe((at[0] + side * .55, at[1], at[2]), (at[0] + side * .62, at[1], at[2]), ((0, r * .45), (1, r * .4)), sides=8)


def _walker_shin(hull, steel, dark, knee, foot, side):
    """The lower leg: a flat slab, a ribbed ankle sleeve, and the foot."""
    _beam(hull, knee, (foot[0], foot[1] + 1.5, foot[2]), (1.5, .8), (1.3, .75))
    for k in (.3, .55, .8):                                                        # panel lines across the slab
        y = knee[1] + (foot[1] + 1.5 - knee[1]) * k
        x = knee[0] + (foot[0] - knee[0]) * k
        dark.box((x + side * .41, y, knee[2] + (foot[2] - knee[2]) * k), (.04, .08, 1.3))
    steel.lathe((foot[0], foot[1] + .4, foot[2]), (foot[0], foot[1] + 1.6, foot[2]), ((0, .75), (.3, .62), (.6, .7), (1, .6)), sides=8)
    footpad(steel, dark, foot)


def walker_leg(node, p, side, fore=1):
    """One leg of the big walker with its hip at the node's origin: a great disc joint at the hip, a flat slab of a
    thigh that hangs almost straight down to a second disc at the knee, a slab shin, a ribbed ankle and a wide round
    foot. The slabs are broad seen from the side and thin seen from the front. side: +1 right, -1 left."""
    hull, steel, dark = node.shape(p.white), node.shape(p.steel), node.shape(p.black)
    knee, foot = _walker_points(side, fore)
    _walker_joint(steel, dark, (0, 0, 0), 1.25, side)
    _beam(hull, (0, -.3, 0), knee, (2.0, .9), (1.6, .85))
    hull.box((side * .5, -1.6, 0), (.12, 2.0, 1.5), taper=(.8, .9))               # the armour plate on the thigh
    _walker_joint(steel, dark, knee, 1.0, side)
    _walker_shin(hull, steel, dark, knee, foot, side)


def footpad(steel, dark, foot):
    """The walker's wide round foot: a drum on a broad sole, four toe flaps round it."""
    steel.lathe((foot[0], foot[1] - .5, foot[2]), (foot[0], foot[1] + .4, foot[2]), ((0, 1.35), (.6, 1.2), (1, .7)), sides=10)
    dark.lathe((foot[0], foot[1] - .5, foot[2]), (foot[0], foot[1] - .46, foot[2]), ((0, 1.36), (1, 1.36)), sides=10)
    for turn in (45, 135, 225, 315):
        a = radians(turn)
        steel.box((0, 0, 0), (.7, .3, .9), rot=euler(y=turn), at=(foot[0] + 1.45 * sin(a), foot[1] - .35, foot[2] + 1.45 * cos(a)), taper=(.7, .8))


def walker_jointed_leg(node, p, side, fore=1):
    """The same leg in two parts so that its knee can bend: the thigh on `node` (hip at its origin) and the shin on a
    child at the knee. -> the shin node."""
    hull, steel, dark = node.shape(p.white), node.shape(p.steel), node.shape(p.black)
    knee, foot = _walker_points(side, fore)
    _walker_joint(steel, dark, (0, 0, 0), 1.25, side)
    _beam(hull, (0, -.3, 0), knee, (2.0, .9), (1.6, .85))
    hull.box((side * .5, -1.6, 0), (.12, 2.0, 1.5), taper=(.8, .9))
    shin = node.child(f'{node.name}Shin', at=knee)
    rel = tuple(f - k for f, k in zip(foot, knee))
    _walker_joint(shin.shape(p.steel), shin.shape(p.black), (0, 0, 0), 1.0, side)
    _walker_shin(shin.shape(p.white), shin.shape(p.steel), shin.shape(p.black), (0, 0, 0), rel, side)
    return shin


def snow_speeder(node, p):
    """A two-seat snow speeder. Proportions: about 5 m long and 4 m across the engines; a flat wedge body that is
    thin and widest at the back, a raised two-seat canopy forward of the middle, a long engine pod either side of the
    rear half, the split airbrake flaps at the trailing edge of each pod, and a long laser cannon on the outer side of
    each pod reaching past the nose. Origin at its middle; nose +z."""
    hull, steel, blue, dark = node.shape(p.white), node.shape(p.steel), node.shape(p.blue), node.shape(p.black)
    hull.hull([[(-1.9, -.22, -2.0), (1.9, -.22, -2.0), (1.9, .18, -2.0), (-1.9, .18, -2.0)],
               [(-1.4, -.2, .4), (1.4, -.2, .4), (1.2, .22, .4), (-1.2, .22, .4)],
               [(-.2, -.12, 2.7), (.2, -.12, 2.7), (.12, -.02, 2.7), (-.12, -.02, 2.7)]])
    node.shape(p.cyan).hull([[(-.5, .2, -.7), (.5, .2, -.7), (.34, .62, -.45), (-.34, .62, -.45)],
                             [(-.5, .2, .6), (.5, .2, .6), (.2, .4, .4), (-.2, .4, .4)]])
    dark.box((0, .63, -.58), (.66, .04, .22))
    for side in (-1, 1):
        x = side * 1.85
        steel.lathe((x, -.02, -2.0), (x, -.02, .2), ((0, .4), (.5, .44), (1, .3)), sides=8)
        for flap in (1, -1):                                                         # the split airbrake, opened
            hull.plate([(x - .3, -.02, -2.0), (x + .3, -.02, -2.0), (x + .3, -.02 + flap * .55, -2.5), (x - .3, -.02 + flap * .55, -2.5)], .04)
        steel.tube((x + side * .45, -.05, -1.0), (x + side * .45, -.05, 2.9), .07, sides=5)    # the laser cannon
        steel.box((x + side * .45, -.05, -1.0), (.2, .2, .6))
        blue.box((x, .26, -1.0), (.3, .06, 1.4))
        node.shape(p.amber).lathe((x, -.02, -2.06), (x, -.02, -2.0), ((0, .3), (1, .3)), sides=8)
    blue.box((0, .2, -1.3), (1.8, .03, .5))
    node.shape(p.ember).box((0, -.12, 2.68), (.18, .05, .03))


# ================================================================ 3. the forest moon
def giant_tree(node, p, variant=0):
    """A tree of the forest moon: a trunk three to four metres across that rises out of sight, buttress roots, deep
    grooves in the bark, a few branches with clumps of leaves high up, moss. Origin at the foot of the trunk."""
    bark, moss, dark = node.shape(p.bark), node.shape(p.green), node.shape(p.black)
    r = (1.6, 1.9, 1.4)[variant % 3]
    tall = 30.0
    bark.lathe((0, 0, 0), (0, tall, 0), ((0, r * 1.25), (.05, r), (.4, r * .85), (1, r * .6)), sides=10)
    for turn in range(5):                                                         # buttress roots
        a = radians(turn * 72 + 15 * variant)
        bark.plate([(r * .8 * sin(a), 2.6, r * .8 * cos(a)), ((r + 1.8) * sin(a), 0, (r + 1.8) * cos(a)),
                    (r * .9 * sin(a), 0, r * .9 * cos(a))], .45)
    for turn in range(6):                                                         # grooves
        a = radians(turn * 60 + 20)
        dark.box((0, 0, 0), (.14, 11.0, .1), rot=euler(y=turn * 60 + 20), at=(r * .96 * sin(a), 7.5, r * .96 * cos(a)))
    moss.dome((r * .7, 1.2, -r * .4), (.9, 1.1, .7), sides=6, bands=2, sweep=90)
    # The branches all reach out on the -x side (away from the lane, as the tree is placed): the sky over the route
    # stays open for what rides there.
    for index, (y, turn, reach) in enumerate(((13.0, 215 + 20 * variant, 5.0), (17.0, 285 - 15 * variant, 6.0), (21.0, 320, 4.5))):
        a = radians(turn)
        root, tip = (r * .8 * sin(a), y, r * .8 * cos(a)), ((r + reach) * sin(a), y + 2.2, (r + reach) * cos(a))
        bark.tube(root, tip, .45, .18, sides=6)
        moss.dome(tip, (2.4, 1.3, 2.4), sides=7, bands=2, sweep=180)
        moss.dome(((r + reach * .6) * sin(a), y + 2.6, (r + reach * .6) * cos(a)), (1.6, 1.0, 1.6), sides=6, bands=2, sweep=180)


def fern(node, p, variant=0):
    """A clump of ferns: fronds that arch out from the middle."""
    leaf = node.shape(p.green)
    count = 7 + variant % 3
    for index in range(count):
        a = radians(index * 360 / count + 17 * variant)
        reach, high = 1.1 + .3 * (index % 3), .9 + .25 * (index % 2)
        leaf.plate([(0, .05, 0), (reach * .5 * sin(a) + .15 * cos(a), high, reach * .5 * cos(a) - .15 * sin(a)),
                    (reach * sin(a), high * .5, reach * cos(a)), (reach * .5 * sin(a) - .15 * cos(a), high, reach * .5 * cos(a) + .15 * sin(a))], .02)


def fallen_log(node, p, long=7.0):
    """A fallen trunk lying beside the lane along the route, moss on its top."""
    node.shape(p.bark).tube((0, .7, -long / 2), (0, .7, long / 2), .75, .6, sides=8)
    node.shape(p.green).box((0, 1.38, 0), (.6, .12, long * .7))
    node.shape(p.bark).tube((0, .7, long / 2 - .5), (.9, 1.6, long / 2 + .4), .25, .1, sides=5)


def stump(node, p):
    node.shape(p.bark).lathe((0, 0, 0), (0, 1.1, 0), ((0, 1.0), (.3, .75), (1, .7)), sides=8)
    node.shape(p.adobe).lathe((0, 1.1, 0), (0, 1.13, 0), ((0, .7), (1, .7)), sides=8)
    node.shape(p.green).dome((.4, .9, .3), (.4, .3, .4), sides=6, bands=2, sweep=90)


def hut_platform(node, p, high=8.0, r=3.4):
    """A platform of the folk round a giant tree (centred on the trunk, which it rings): planks on brackets, two
    thatched huts on it, a lantern. Seen from below and from the side."""
    wood, thatch, dark = node.shape(p.adobe), node.shape(p.gold), node.shape(p.black)
    wood.lathe((0, high - .25, 0), (0, high, 0), ((0, r + 2.0), (1, r + 2.0)), sides=12)
    for turn in range(6):
        a = radians(turn * 60)
        wood.tube((r * .95 * sin(a), high - 2.4, r * .95 * cos(a)), ((r + 1.7) * sin(a), high - .2, (r + 1.7) * cos(a)), .12, sides=4)
    for turn in (30, 210):
        a = radians(turn)
        x, z = (r + 1.1) * sin(a), (r + 1.1) * cos(a)
        wood.lathe((x, high, z), (x, high + 1.2, z), ((0, .9), (1, .9)), sides=8)
        thatch.lathe((x, high + 1.2, z), (x, high + 2.8, z), ((0, 1.25), (1, .05)), sides=8)
        dark.box((x + .9 * sin(a), high + .5, z + .9 * cos(a)), (.4, .9, .4))
    node.shape(p.amber).box(((r + 1.6) * sin(radians(120)), high + .15, (r + 1.6) * cos(radians(120))), (.2, .3, .2))


def rope_bridge(node, p, span=16.0, high=11.0):
    """A bridge of planks and ropes across the route, high overhead, from tree to tree (along x)."""
    wood, rope = node.shape(p.adobe), node.shape(p.bark)
    count = 12
    for index in range(count):
        x0, x1 = -span / 2 + index * span / count, -span / 2 + (index + 1) * span / count
        s0, s1 = 1.2 * (1 - (2 * x0 / span) ** 2), 1.2 * (1 - (2 * x1 / span) ** 2)
        wood.plate([(x0, high - s0, -.5), (x1, high - s1, -.5), (x1, high - s1, .5), (x0, high - s0, .5)], .08)
        for z in (-.55, .55):
            rope.tube((x0, high - s0, z), (x0, high - s0 + .9, z), .02, sides=3)
    for z in (-.55, .55):
        for index in range(count):
            x0, x1 = -span / 2 + index * span / count, -span / 2 + (index + 1) * span / count
            s0, s1 = 1.2 * (1 - (2 * x0 / span) ** 2), 1.2 * (1 - (2 * x1 / span) ** 2)
            rope.tube((x0, high - s0 + .9, z), (x1, high - s1 + .9, z), .03, sides=3)


def folk(node, p, pose='stand', spear=True):
    """One of the forest folk: small (under a metre), round-bodied and furry, a hood with ears, big dark eyes, short
    arms; a spear. Feet at the origin, facing +z."""
    fur, hood, dark, wood = node.shape(p.gold), node.shape(p.adobe), node.shape(p.black), node.shape(p.bark)
    fur.dome((0, .38, 0), (.24, .34, .2), sides=8, bands=3, sweep=180)              # the body
    for x in (-.1, .1):
        fur.tube((x, .12, 0), (x, 0, .03), .08, .07, sides=5)
    fur.dome((0, .78, .02), (.17, .16, .16), sides=8, bands=3, sweep=180)          # the head
    hood.dome((0, .82, -.01), (.19, .17, .18), sides=8, bands=2, sweep=95)
    for x in (-.13, .13):
        hood.box((x, .97, -.02), (.07, .1, .05), taper=(.4, .8))                   # ears through the hood
        dark.box((x * .55, .79, .16), (.06, .06, .02))
    fur.box((0, .72, .17), (.08, .06, .06))
    arms = {'stand': ((-.25, .4, .08), (.25, .4, .08)), 'up': ((-.22, .95, .1), (.22, .95, .1)), 'swing': ((-.3, .55, .2), (.12, .9, .25))}[pose]
    for hand in arms:
        fur.tube((hand[0] * .7, .55, .02), hand, .05, .045, sides=5)
    if spear:
        hand = arms[1]
        wood.tube((hand[0], hand[1] - .5, hand[2] - .1), (hand[0], hand[1] + .6, hand[2] + .2), .02, sides=4)
        node.shape(p.steel).box((hand[0], hand[1] + .68, hand[2] + .22), (.04, .14, .04), taper=(.2, 1))


def glider(node, p):
    """A hang-glider of the folk: a triangle of hide on a frame of poles, one of the folk hanging under it holding a
    rock. Origin at the rider's feet; the nose +z."""
    hide, wood = node.shape(p.adobe), node.shape(p.gold)
    hide.plate([(0, 1.9, 1.6), (2.4, 1.6, -1.0), (0, 1.75, -.4), (-2.4, 1.6, -1.0)], .03)
    wood.tube((0, 1.9, 1.6), (0, 1.75, -.6), .04, sides=4)
    wood.tube((-2.4, 1.6, -1.0), (2.4, 1.6, -1.0), .04, sides=4)
    wood.tube((0, 1.85, .4), (0, .9, .1), .03, sides=4)
    rider = node.child(node.name + 'Rider', at=(0, .1, 0), rot=euler(x=60))
    folk(rider, p, 'up', spear=False)


def scout_walker(node, p):
    """The two-legged scout walker, without its legs (they are children the stage swings): a faceted armoured head,
    wider than it is tall, with two square viewports side by side under raised flaps, a twin gun under the chin, a
    gun pod on one cheek and a launcher box on the other, a round hatch on the roof; under it a drum neck on a drive
    box with an axle stub each side for the legs. Origin at the hip joint, head +z."""
    hull, steel, dark = node.shape(p.white), node.shape(p.steel), node.shape(p.black)
    hx, hy, hz = SCOUT_HEAD
    hy -= SCOUT_HIP_Y
    steel.box((0, .15, 0), (1.5, .7, 1.5), taper=(.85, .85))                         # the drive box
    for side in (-1, 1):
        steel.lathe((side * .7, 0, 0), (side * 1.15, 0, 0), ((0, .42), (1, .36)), sides=8)   # axle stubs
    steel.lathe((0, .5, hz * .5), (0, hy - .72, hz), ((0, .42), (.5, .34), (1, .5)), sides=8)   # the neck drum
    # The head: a faceted box, widest at the cheeks, sloped roof, a face that leans back.
    hull.hull([[(-.95, hy - .7, hz - 1.15), (.95, hy - .7, hz - 1.15), (1.05, hy + .1, hz - 1.15), (.8, hy + .75, hz - 1.15), (-.8, hy + .75, hz - 1.15), (-1.05, hy + .1, hz - 1.15)],
               [(-1.0, hy - .75, hz + .5), (1.0, hy - .75, hz + .5), (1.2, hy + .05, hz + .5), (.9, hy + .8, hz + .5), (-.9, hy + .8, hz + .5), (-1.2, hy + .05, hz + .5)],
               [(-.85, hy - .6, hz + 1.25), (.85, hy - .6, hz + 1.25), (1.0, hy - .05, hz + 1.25), (.8, hy + .45, hz + 1.25), (-.8, hy + .45, hz + 1.25), (-1.0, hy - .05, hz + 1.25)]])
    for side in (-1, 1):                                                           # two viewports under raised flaps
        dark.box((side * .42, hy + .12, hz + 1.2), (.56, .36, .2))
        hull.box((0, 0, 0), (.62, .06, .5), rot=euler(x=-25), at=(side * .42, hy + .42, hz + 1.38))
    node.shape(p.ember).box((0, hy + .12, hz + 1.31), (.12, .2, .04))
    steel.lathe((0, hy + .8, hz - .2), (0, hy + .92, hz - .2), ((0, .5), (1, .42)), sides=8)   # the roof hatch
    steel.box((0, hy + .8, hz - 1.0), (1.3, .12, .3))
    steel.box((0, hy - .8, hz + .95), (.7, .3, .7))                                  # the chin mount and twin gun
    for x in (-.16, .16):
        steel.tube((x, hy - .85, hz + 1.2), (x, hy - .85, hz + 2.2), .07, sides=5)
    steel.box((-1.3, hy - .05, hz + .5), (.34, .4, .9))                               # the gun pod on one cheek
    steel.tube((-1.3, hy - .05, hz + .9), (-1.3, hy - .05, hz + 1.6), .08, sides=5)
    steel.box((1.32, hy - .05, hz + .45), (.4, .5, .7))                               # the launcher box on the other
    dark.box((1.32, hy - .05, hz + .81), (.26, .34, .04))
    steel.box((0, hy - .1, hz - 1.25), (1.5, .9, .3))                                # engine vents at the back
    for y in (-.3, 0, .3):
        dark.box((0, hy - .1 + y, hz - 1.41), (1.2, .1, .04))


def scout_leg(node, p, side):
    """One leg of the scout walker, its hip at the node's origin: reverse-jointed, a thigh down and back to a knee
    behind the hip, a shin forward to an ankle over the toes, a long flat foot. side: +1 right, -1 left."""
    steel, dark, pale = node.shape(p.steel), node.shape(p.black), node.shape(p.white)
    x = side * .95
    knee, ankle = (x, -2.0, -.9), (x, -SCOUT_HIP_Y + .7, .35)                          # the knee bends backward: a bird's leg
    steel.dome((x, 0, 0), (.32, .32, .32), sides=6, bands=2)
    _beam(pale, (x, 0, 0), knee, (.36, .42), (.3, .36))
    steel.dome(knee, (.26, .26, .26), sides=6, bands=2)
    _beam(steel, knee, ankle, (.28, .32), (.22, .26))
    steel.box((x, -SCOUT_HIP_Y + .2, .1), (.6, .35, 1.6), taper=(.8, .7))
    for dz in (.8, -.7):
        dark.box((x, -SCOUT_HIP_Y + .08, .1 + dz), (.5, .15, .4), taper=(.8, .5))


def bike(node, p):
    """A speeder bike, the scenery version (the enemies' mount is built for the pack): a long thin body, a seat,
    two long forks out in front with vanes, a scout astride it. Nose +z, origin on the hull's underside."""
    hull, steel, dark = node.shape(p.steel), node.shape(p.steel), node.shape(p.black)
    hull.hull([[(-w, y0, z), (w, y0, z), (w * .8, y1, z), (-w * .8, y1, z)]
               for z, w, y0, y1 in ((-1.25, .2, .1, .45), (-.7, .3, .0, .55), (.2, .34, .0, .5), (.9, .24, .06, .4), (1.5, .12, .14, .28))])
    hull.box((0, .1, -1.15), (.06, .5, .4), taper=(.4, 1), top_shift=(0, -.16))
    for sign in (-1, 1):
        steel.tube((sign * .12, .26, 1.4), (sign * .16, .22, 2.85), .03, sides=4)
        steel.box((sign * .16, .22, 2.75), (.04, .42, .5), taper=(.6, 1))
    node.shape(p.hot).box((0, .3, -1.28), (.26, .2, .04))
    # The rider: a scout bent over the bars.
    node.shape(p.green).box((0, .85, -.35), (.34, .55, .24), rot=euler(x=35))
    node.shape(p.green).dome((0, 1.18, -.08), (.13, .13, .15), sides=6, bands=2, sweep=180)
    dark.box((0, 1.13, .06), (.2, .04, .08))
    for sign in (-1, 1):
        node.shape(p.green).tube((sign * .17, .95, -.3), (sign * .16, .5, .4), .045, sides=4)
        node.shape(p.green).tube((sign * .12, .62, -.5), (sign * .26, .35, -.1), .06, sides=4)


def bunker(node, p):
    """The bunker: a mound of the hillside with the bunker's face set into it (face on +x): a slab front with a
    heavy blast door, a lintel and two lamps, vents on the mound, a dish on a mast. The door is a child the stage
    blows out. Origin at the foot of the front, in the middle of the door."""
    land, steel, dark, moss = node.shape(p.land), node.shape(p.steel), node.shape(p.black), node.shape(p.green)
    land.dome((-7.0, 0, 0), (9.0, 6.4, 10.0), sides=12, bands=4, sweep=90)
    moss.dome((-7.5, 2.5, 0), (8.0, 4.2, 8.6), sides=10, bands=3, sweep=90)
    land.dome((-7.0, 0, 0), (10.0, 8.6, 11.0), sides=12, bands=4, sweep=90)
    steel.box((-.8, 3.4, 0), (1.6, 6.8, 11.0), taper=(.9, .96))                     # the front slab
    steel.box((-.4, 7.2, 0), (2.2, .8, 12.0))                                       # its lintel
    node.shape(p.ember).box((.06, 6.4, 0), (.04, .3, 5.0))                          # a red light bar over the door
    dark.box((.02, 1.7, 0), (.1, 3.4, 3.6))                                         # the doorway
    for z in (-3.2, 3.2):
        node.shape(p.amber).box((.05, 3.9, z), (.06, .3, .5))
        steel.box((.1, 1.0, z), (.4, 2.0, 1.0))
    for z in (-2.5, 2.5):
        steel.tube((-5.0, 5.0, z), (-5.0, 7.2, z), .45, .4, sides=6)


def bunker_door(node, p):
    """The blast door, flush in the doorway (face on +x)."""
    node.shape(p.steel).box((.08, 1.7, 0), (.16, 3.4, 3.6))
    for y in (.9, 1.7, 2.5):
        node.shape(p.black).box((.17, y, 0), (.02, .1, 3.4))
    node.shape(p.ember).box((.18, 3.2, 0), (.02, .12, 1.2))


# ================================================================ views for tools/model_view.py
def view_dome_hut():
    return view('DomeHut', dome_hut)


def view_vaporator():
    return view('Vaporator', vaporator)


def view_street_block():
    return view('StreetBlock', street_block, 1)


def view_bay():
    return view('Bay', bay)


def view_ore_crawler():
    node = view('OreCrawler', ore_crawler)
    ramp = node.child('OreCrawlerRamp', at=CRAWLER_RAMP, rot=euler(z=140))
    crawler_ramp(ramp, Palette(True))
    return node


def view_scavengers():
    node = Node('Scavengers')
    for k in range(4):
        scavenger(node.child(f'Scav{k}', at=(k * .8 - 1.2, 0, 0)), Palette(True), k, wave=k == 3)
    return node


def view_homestead():
    return view('Homestead', homestead)


def view_skeleton():
    return view('Skeleton', skeleton)


def view_pack_beast():
    return view('PackBeast', pack_beast)


def view_escape_pod():
    return view('EscapePod', escape_pod)


def view_cantina():
    return view('Cantina', cantina)


def view_freighter():
    return view('Freighter', freighter)


def view_snow_mount():
    return view('SnowMount', snow_mount)


def view_ion_cannon():
    return view('IonCannon', ion_cannon)


def view_transport():
    return view('Transport', transport)


def view_ice_cliff():
    return view('IceCliff', ice_cliff)


def view_landspeeder():
    return view('Landspeeder', landspeeder)


def view_trench():
    return view('Trench', trench)


def view_generator():
    node = view('Generator', generator)
    generator_globe(node.child('GeneratorGlobe', at=(0, GENERATOR_TOP, 0)), Palette(True))
    return node


def view_walker():
    node = view('Walker', walker_body)
    for (side, fore), hip in WALKER_HIPS.items():
        walker_leg(node.child(f'WalkerLeg{side}{fore}', at=hip), Palette(True), side, fore)
    return node


def view_snow_speeder():
    return view('SnowSpeeder', snow_speeder)


def view_giant_tree():
    return view('GiantTree', giant_tree)


def view_folk():
    node = Node('Folk')
    for index, pose in enumerate(('stand', 'up', 'swing')):
        folk(node.child(f'Folk{index}', at=(index * .9 - .9, 0, 0)), Palette(True), pose)
    return node


def view_glider():
    return view('Glider', glider)


def view_scout_walker():
    node = Node('ScoutWalker')
    body = node.child('ScoutWalkerBody', at=(0, SCOUT_HIP_Y, 0))
    scout_walker(body, Palette(True))
    for side in (-1, 1):
        scout_leg(body.child(f'ScoutWalkerLeg{side}'), Palette(True), side)
    return node


def view_jointed_leg():
    node = Node('JointedLeg')
    walker_jointed_leg(node.child('Leg', at=(0, 9.2, 0)), Palette(True), 1, 1)
    return node


def view_droid_carry():
    return view('DroidCarry', carried_droid)


def view_bike():
    return view('Bike', bike)


def view_bunker():
    node = view('Bunker', bunker)
    bunker_door(node, Palette(True))
    return node


def view_hut_platform():
    node = view('HutPlatform', hut_platform)
    giant_tree(node, Palette(True))
    return node
