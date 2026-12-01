"""The heart of the city: the core column, the glass dome over the chamber, the cracks that run across it, the sea
that comes in, and the giant that rises out of the core, each a model builder.

The giant faces +z and is built from the waist up (it rises out of the pit to the waist): a towering figure like a
statue come to life, its bronze skin split by glowing veins, a heavy brow, eyes that burn, a bare chest crossed by
a harness of cables to the core, arms that can be raised, lightning running between its hands. About 12 m tall at
full height. Nothing here is copied from any game asset; every shape is built in this file.
"""
from dataclasses import dataclass
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .rapture_models import disc, ring
from .rapture_palette import Palette

DOME_HALF, DOME_TOP = 26.0, 26.0     # the dome's ribs: half width at the floor and height over the lane
CORE_R = 3.6
ARMS_UP = 135                       # how far the arms swing up from hanging, degrees
RAISED_X, RAISED_Y = 8.0, 10.6       # where the fists are with the arms raised (either side of the middle)


def core(node, p, high=34.0):
    """The core column (centred on its origin, rising from a pit 8 m down): a glass cylinder full of blue-white
    light, caged in brass hoops and steel uprights, a stepped collar at its foot and its head, cables fanning out to
    the chamber's walls, warning lamps."""
    cyan, pale, brass, steel, black = (node.shape(m) for m in (p.cyan, p.pale, p.brass, p.steel, p.black))
    cyan.lathe((0, -8, 0), (0, high, 0), ((0, CORE_R * .8), (1, CORE_R * .8)), sides=12)
    pale.lathe((0, -8, 0), (0, high, 0), ((0, CORE_R * .35), (1, CORE_R * .35)), sides=8)
    for k in range(int((high + 8) / 5)):
        y = -8 + k * 5
        ring(brass, (0, y, 0), 'y', CORE_R, .3, .2, sides=14)
    for k in range(4):
        a = 2 * pi * k / 4 + pi / 4
        steel.box((cos(a) * CORE_R, (high - 8) / 2, sin(a) * CORE_R), (.3, high + 8, .3))
    for y, r in ((-1.0, 1.35), (high - 2.0, 1.35)):                                       # the collars
        for k in range(3):
            steel.lathe((0, y + k * .8, 0), (0, y + k * .8 + .8, 0), ((0, CORE_R * (r - k * .2)), (1, CORE_R * (r - k * .2 - .1))), sides=14)
        ring(node.shape(p.ember), (0, y + 2.45, 0), 'y', CORE_R * (r - .3), .15, .1, sides=14)
    for k in range(6):                                                                   # cables out to the walls
        a = radians(30 + 60 * k)
        black.tube((cos(a) * CORE_R * 1.2, high - 1.5, sin(a) * CORE_R * 1.2), (cos(a) * 18, high - 9, sin(a) * 18), .25, sides=5)
    brass.lathe((0, high + 1.0, 0), (0, high + 4.0, 0), ((0, 2.0), (.5, 1.2), (1, .2)), sides=10)


def arcs(node, p, count=5, high=20.0, seed=0):
    """Lightning playing round the core: zig-zag bolts of light from its cage outward, as one part to flicker."""
    for k in range(count):
        a = radians(k * 72 + seed * 31)
        y = 4 + (k * 7 + seed * 3) % int(high)
        x0, z0 = cos(a) * CORE_R, sin(a) * CORE_R
        pts = [(x0, y, z0)]
        for j in range(4):
            out = CORE_R + 1.4 * (j + 1)
            pts.append((cos(a + .12 * (-1) ** j) * out, y + (-1) ** j * .9 - j * .4, sin(a + .12 * (-1) ** j) * out))
        for q0, q1 in zip(pts, pts[1:]):
            node.shape(p.pale).tube(q0, q1, .08, sides=3)
            node.shape(p.cyan).tube(q0, q1, .2, sides=3)


def dome_rib(node, p):
    """One rib of the great glass dome over the chamber (in the x-y plane): a broad brass arch with a lit inner edge,
    the glass's leading running four metres either way, a lamp at the crown."""
    brass, cyan, navy = node.shape(p.brass), node.shape(p.neon_teal), node.shape(p.navy)
    steps = 18
    pt = lambda a, g=0.0: ((DOME_HALF + g) * cos(a), (DOME_TOP + g) * sin(a))
    for i in range(steps):
        a, b = pi * i / steps, pi * (i + 1) / steps
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pt(a), pt(b), pt(b, .9), pt(a, .9)
        brass.plate([(x0, y0, 0), (x1, y1, 0), (x2, y2, 0), (x3, y3, 0)], .6)
        cyan.plate([(x0, y0 - .02, -.31), (x1, y1 - .02, -.31), (x1, y1 + .1, -.31), (x0, y0 + .1, -.31)], .02)
    for deg in range(20, 170, 15):
        x, y = pt(radians(deg), .3)
        navy.box((x, y, 4.0), (.12, .12, 7.6))
    node.shape(p.pale).dome((0, DOME_TOP - .2, 0), (.5, .5, .5), sides=6, bands=2, sweep=180)


def crack_web(node, p, seed=0, size=3.5):
    """A web of cracks spreading across a pane: lines of white running out from a star of impact."""
    for k in range(7):
        a = radians(k * 51 + seed * 17)
        x, y = 0.0, 0.0
        for j in range(3):
            l = size * (.35 + .1 * ((k + j + seed) % 3))
            nx, ny = x + cos(a + .3 * (-1) ** j) * l, y + sin(a + .3 * (-1) ** j) * l
            node.shape(p.pale).box((0, 0, 0), (((nx - x) ** 2 + (ny - y) ** 2) ** .5, .07, .03), rot=euler(z=__import__('math').degrees(__import__('math').atan2(ny - y, nx - x))), at=((x + nx) / 2, (y + ny) / 2, 0))
            x, y = nx, ny
    for r in (.8, 1.6):
        for k in range(10):
            a0, a1 = 2 * pi * k / 10, 2 * pi * (k + .8) / 10
            node.shape(p.pale).tube((cos(a0) * r, sin(a0) * r, 0), (cos(a1) * r, sin(a1) * r, 0), .03, sides=3)


def torrent(node, p, high=22.0, wide=2.2):
    """The sea pouring in through a break: a twisting column of water from `high` to the floor, foam at its foot."""
    for k in range(8):
        y0, y1 = high - k * high / 8, high - (k + 1) * high / 8
        w = wide * (.6 + .06 * k)
        node.shape(p.neon_teal).box((0, 0, 0), (w, high / 8 + .1, w * .6), rot=euler(y=k * 20), at=(sin(k) * .3, (y0 + y1) / 2, 0))
        node.shape(p.pale).box((0, 0, 0), (w * .3, high / 8 + .1, .05), rot=euler(y=k * 20), at=(sin(k) * .3, (y0 + y1) / 2, -w * .3))
    node.shape(p.pale).dome((0, 0, 0), (wide * 1.6, 1.2, wide * 1.6), sides=8, bands=2, sweep=90)


@dataclass
class Giant:
    root: Node
    rise: Node
    left: Node
    right: Node
    eyes: Node
    bolt: Node


def giant(name, p):
    """The giant out of the core, from the waist up, facing +z. -> Giant (rise: the whole figure; left, right: the
    arms at the shoulders, hanging at rest; eyes; bolt: the lightning between its hands, at rest thin)."""
    root = Node(name)
    rise = root.child(name + 'Rise')
    skin, vein, pale, black, brass = rise.shape(p.brass), rise.shape(p.cyan), rise.shape(p.pale), rise.shape(p.black), rise.shape(p.copper)
    # The torso: a broad chest, a narrow waist, slabs of muscle in planes like a statue's.
    skin.hull([[(-1.6, 0, -1.0), (1.6, 0, -1.0), (1.6, 0, 1.0), (-1.6, 0, 1.0)],
               [(-1.9, 2.5, -1.2), (1.9, 2.5, -1.2), (1.9, 2.5, 1.2), (-1.9, 2.5, 1.2)],
               [(-2.8, 5.0, -1.4), (2.8, 5.0, -1.4), (2.8, 5.0, 1.5), (-2.8, 5.0, 1.5)],
               [(-2.6, 6.2, -1.2), (2.6, 6.2, -1.2), (2.6, 6.2, 1.2), (-2.6, 6.2, 1.2)],
               [(-1.2, 6.9, -.8), (1.2, 6.9, -.8), (1.2, 6.9, .8), (-1.2, 6.9, .8)]])
    for sx in (-1, 1):
        skin.box((sx * 1.15, 4.9, 1.45), (2.0, 1.5, .3), taper=(1, .9))                      # the chest's planes
        for k in range(3):
            skin.box((sx * .55, 1.0 + k * .9, 1.15), (.9, .7, .25))                        # the stomach's blocks
        # Glowing veins crawling up the skin.
        vein.box((0, 0, 0), (.08, 2.6, .05), rot=euler(z=sx * 18), at=(sx * 1.6, 3.2, 1.33))
        vein.box((0, 0, 0), (.08, 1.4, .05), rot=euler(z=-sx * 30), at=(sx * 2.1, 4.6, 1.5))
        vein.box((0, 0, 0), (.07, 1.2, .05), rot=euler(z=sx * 40), at=(sx * .6, 5.3, 1.62))
        black.tube((sx * 2.0, 5.0, -1.3), (sx * 3.5, -1.0, -4.0), .3, sides=5)               # cables to the core behind
    ring(black, (0, .2, 0), 'y', 1.75, .4, .2, sides=12)                                     # the harness's belt
    black.box((0, 0, 0), (.3, 4.0, .1), rot=euler(z=28), at=(0, 3.6, 1.42))                                # straps across the chest
    black.box((0, 0, 0), (.3, 4.0, .1), rot=euler(z=-28), at=(0, 3.6, 1.42))
    rise.shape(p.cyan).dome((0, 3.6, 1.48), (.4, .4, .12), sides=8, bands=2, sweep=90)       # a lit plate where they cross
    # The head: a heavy jaw, a ridge of brow, the eyes burning, the hair swept back like the founder's bust.
    skin.lathe((0, 6.8, .1), (0, 7.5, .2), ((0, 1.0), (1, .9)), sides=10)
    skin.lathe((0, 7.3, .3), (0, 9.7, .2), ((0, .85), (.25, 1.15), (.6, 1.15), (.9, .9), (1, .4)), sides=12, squash=.9)
    skin.box((0, 7.65, 1.15), (1.5, .8, .6), taper=(.8, 1))                                  # the jaw
    skin.box((0, 9.0, 1.25), (1.9, .3, .4))                                                  # the brow
    skin.box((0, 8.4, 1.4), (.35, .8, .4), taper=(.6, 1))                                    # the nose
    eyes = rise.child(name + 'Eyes')
    for sx in (-1, 1):
        eyes.shape(p.cyan).box((sx * .48, 8.68, 1.38), (.5, .2, .1))
        eyes.shape(p.pale).box((sx * .48, 8.68, 1.44), (.22, .1, .05))
        skin.box((sx * 1.15, 8.3, .2), (.2, .8, .5))                                           # ears
    skin.dome((0, 9.3, -.2), (1.25, .8, 1.4), sides=10, bands=3, sweep=90)
    # Arms at the shoulders: they hang a little out at rest; the stage raises them.
    arms = []
    for sx in (-1, 1):
        arm = rise.child(f'{name}Arm{"L" if sx < 0 else "R"}', at=(sx * 2.9, 5.6, 0), rot=euler(z=sx * 12))
        arm.shape(p.brass).dome((0, 0, 0), (1.3, 1.1, 1.3), sides=8, bands=3, sweep=180)
        arm.shape(p.brass).tube((0, 0, 0), (sx * .3, -3.4, .3), .95, .8, sides=8)
        arm.shape(p.brass).tube((sx * .3, -3.4, .3), (sx * .2, -6.4, 1.2), .8, .65, sides=8)
        arm.shape(p.brass).box((sx * .2, -7.0, 1.4), (1.2, 1.3, 1.1))                           # the fist
        arm.shape(p.cyan).box((0, 0, 0), (.08, 2.6, .05), rot=euler(z=sx * 10), at=(sx * .9, -2.0, .4))       # veins down the arm
        arm.shape(p.pale).dome((sx * .2, -7.0, 1.4), (.9, .9, .9), sides=6, bands=2, sweep=180)  # light in the fist
        arms.append(arm)
    bolt = rise.child(name + 'Bolt', at=(0, RAISED_Y, 1.0), scale=(1, .001, .001))       # between the raised fists
    xs = tuple(-RAISED_X + k * RAISED_X / 4 for k in range(9))
    for k, (x0, x1) in enumerate(zip(xs, xs[1:])):
        y0, y1 = (.6 if k % 2 else -.6), (-.6 if k % 2 else .6)
        bolt.shape(p.pale).tube((x0, y0, 0), (x1, y1, 0), .12, sides=3)
        bolt.shape(p.cyan).tube((x0, y0, 0), (x1, y1, 0), .32, sides=3)
    return Giant(root, rise, arms[0], arms[1], eyes, bolt)


def pit_rim(node, p, radius=7.5):
    """The rim of the pit the giant rises from: a ring of steel plates and warning lamps, light welling up inside."""
    ring(node.shape(p.steel), (0, .2, 0), 'y', radius, .4, .5, sides=16, hollow=True)
    ring(node.shape(p.cyan), (0, .05, 0), 'y', radius - .5, .1, .2, sides=16, hollow=True)
    for k in range(8):
        a = 2 * pi * k / 8
        node.shape(p.ember).dome((cos(a) * radius, .45, sin(a) * radius), (.15, .15, .15), sides=6, bands=2, sweep=180)


def view_core(modkit=True):
    root = Node('RaptureViewCore')
    core(root, Palette(modkit), high=20.0)
    arcs(root, Palette(modkit))
    return root


def view_giant(modkit=True):
    g = giant('RaptureViewGiantBoss', Palette(modkit))
    return g.root


def view_dome(modkit=True):
    root = Node('RaptureViewDome')
    dome_rib(root, Palette(modkit))
    crack_web(root.child('Crack', at=(-6, 18, -.5)), Palette(modkit))
    torrent(root.child('Torrent', at=(8, 0, 0)), Palette(modkit))
    return root


END_HALF, END_TOP = 15.0, 21.0       # the chamber's end window: half width and the crown of its round head


def end_window(node, p):
    """The great window that closes the core chamber (facing -z, toward the player): a round-headed arch of glass in
    a deco frame of brass, mullions in a fan and a grid, dark water beyond with the lit city in it. The wall round it
    is teal; the glass itself is the sea's dark paint, so the cracks show on it."""
    teal, brass, sea = node.shape(p.teal), node.shape(p.brass), node.shape(p.sea)
    spring = END_TOP - END_HALF                                   # where the round head springs from the sides
    sea.box((0, spring / 2, .5), (END_HALF * 2, spring, .1))
    steps = 14
    for k in range(steps):
        a, b = pi * k / steps, pi * (k + 1) / steps
        sea.plate([(0, spring, .5), (END_HALF * cos(a), spring + END_HALF * sin(a), .5), (END_HALF * cos(b), spring + END_HALF * sin(b), .5)], .1)
        out = lambda q: (30.0 * cos(q), spring + 30.0 * sin(q), .3)
        teal.plate([(END_HALF * cos(a), spring + END_HALF * sin(a), .3), (END_HALF * cos(b), spring + END_HALF * sin(b), .3), out(b), out(a)], .5)
        brass.tube((END_HALF * cos(a), spring + END_HALF * sin(a), .2), (END_HALF * cos(b), spring + END_HALF * sin(b), .2), .35, sides=6)
    for sx in (-1, 1):
        teal.box((sx * (END_HALF + 7.5), spring / 2, .3), (15.0, spring, .5))
        brass.box((sx * END_HALF, spring / 2, .2), (.7, spring, .7))
    for k in range(1, 6):                                         # the grid of mullions
        x = -END_HALF + k * END_HALF / 3
        brass.box((x, spring / 2, .3), (.25, spring, .25))
    for y in (2.0, spring * .55, spring):
        brass.box((0, y, .3), (END_HALF * 2, .25, .25))
    for k in range(1, 8):                                         # the fan in the round head
        a = pi * k / 8
        brass.tube((0, spring, .3), (END_HALF * cos(a), spring + END_HALF * sin(a), .3), .14, sides=4)
    node.shape(p.amber).dome((0, spring, .2), (1.4, 1.4, .3), sides=10, bands=2, sweep=90)
    # Beyond the glass: towers of the city, their windows lit, and a ring of lamps on the sea floor.
    for k, (x, w, h) in enumerate(((-11, 4, 15), (-5, 3, 22), (3, 5, 18), (9, 3.5, 26), (13, 4, 12))):
        node.shape(p.navy).box((x, h / 2 - 6, 10 + k * 2), (w, h, w))
        for j in range(int(h / 2.5)):
            node.shape(p.amber).box((x, j * 2.5 - 4.0, 10 + k * 2 - w / 2 - .02), (w * .55, .9, .04))


# ---------------------------------------------------------------- the final giant, whole
BOSS_FEET = 4.6                      # it hovers with its soles this high: over every shell (4.0 m) and obstacle of the lane
BOSS_AHEAD = 32.0


@dataclass
class Boss:
    root: Node
    body: Node
    veins: tuple
    eyes: Node
    bolts: tuple


def boss(name, p):
    """The giant that comes out of the core, whole, facing -z (toward the player): a towering figure like the city's
    bronze statues come alive, heroic and muscular in flat planes, about 11 m from sole to crown, its arms flung up
    and out in a V with lightning in its fists, four great syringes plugged into its chest in a harness, its bronze
    split by veins of light in two colours that flare in turn, its feet trailing lightning. Soles at y 0 of the
    model. -> Boss"""
    root = Node(name)
    body = root.child(name + 'Body', rot=euler(y=180))           # built facing +z, turned to the player
    b, dark = body.shape(p.brass), body.shape(p.black)
    # Legs: thick, planted apart, feet together under it; squared calves and thighs.
    for sx in (-1, 1):
        b.box((sx * 1.4, .25, .3), (.9, .5, 1.6), taper=(.9, .8))                     # feet
        b.tube((sx * 1.4, .5, 0), (sx * 1.25, 2.6, -.1), .5, .7, sides=8)               # calves
        b.tube((sx * 1.25, 2.6, -.1), (sx * 1.0, 4.6, 0), .72, .95, sides=8)            # thighs
        b.box((sx * 1.1, 3.6, .55), (.7, 1.2, .3), taper=(.8, 1))                       # the planes of the thigh
    b.hull([[(-1.9, 4.4, -1.0), (1.9, 4.4, -1.0), (1.9, 4.4, 1.0), (-1.9, 4.4, 1.0)],     # hips to a narrow waist
            [(-1.6, 5.4, -.9), (1.6, 5.4, -.9), (1.6, 5.4, .95), (-1.6, 5.4, .95)]])
    b.hull([[(-1.6, 5.3, -.9), (1.6, 5.3, -.9), (1.6, 5.3, .95), (-1.6, 5.3, .95)],       # the torso, a V to broad shoulders
            [(-2.6, 7.6, -1.2), (2.6, 7.6, -1.2), (2.6, 7.6, 1.35), (-2.6, 7.6, 1.35)],
            [(-2.4, 8.6, -1.0), (2.4, 8.6, -1.0), (2.4, 8.6, 1.0), (-2.4, 8.6, 1.0)],
            [(-1.0, 9.1, -.6), (1.0, 9.1, -.6), (1.0, 9.1, .6), (-1.0, 9.1, .6)]])
    for sx in (-1, 1):
        b.box((sx * 1.05, 7.3, 1.38), (1.9, 1.3, .25), taper=(1, .9))                   # the chest's planes
        for k in range(3):
            b.box((sx * .5, 5.7 + k * .5, 1.0), (.8, .42, .2))                          # the stomach's blocks
    # The head, lifted, hair swept back like the founder's bust; a heavy brow; eyes of light.
    b.lathe((0, 8.9, .1), (0, 9.5, .15), ((0, .75), (1, .7)), sides=10)
    b.lathe((0, 9.4, .2), (0, 11.2, .1), ((0, .65), (.3, .85), (.65, .85), (.9, .65), (1, .3)), sides=12, squash=.9)
    b.box((0, 9.65, .8), (1.1, .55, .45), taper=(.75, 1))                                # the jaw
    b.box((0, 10.55, .9), (1.35, .22, .3))                                               # the brow
    b.box((0, 10.1, 1.02), (.26, .6, .3), taper=(.6, 1))                                 # the nose
    b.dome((0, 10.85, -.15), (.95, .6, 1.05), sides=10, bands=3, sweep=90)
    eyes = body.child(name + 'Eyes')
    for sx in (-1, 1):
        eyes.shape(p.cyan).box((sx * .36, 10.3, 1.0), (.36, .14, .08))
        eyes.shape(p.pale).box((sx * .36, 10.3, 1.05), (.16, .07, .04))
    # The harness: a ring of brass round the chest and four great syringes plugged into it, barrels glowing.
    M_ring = __import__('gunkata.levels.rapture_models', fromlist=['ring']).ring
    M_ring(dark, (0, 7.0, .1), 'y', 2.0, .35, .2, sides=12)
    dark.box((0, 6.9, 1.32), (.5, 3.2, .12))
    for k, (x, y, lean) in enumerate(((-1.25, 7.9, -30), (1.25, 7.9, 30), (-1.0, 6.3, -50), (1.0, 6.3, 50))):
        a = radians(lean)
        tip = (x * .7, y, 1.25)
        tail = (x + sin(a) * 2.2, y + 1.6 - (k // 2) * 1.4, 2.6)
        body.shape(p.steel).tube(tip, ((tip[0] + tail[0]) / 2, (tip[1] + tail[1]) / 2, (tip[2] + tail[2]) / 2), .06, .3, sides=6)
        body.shape(p.neon_pink if k % 2 else p.cyan).tube(((tip[0] * 2 + tail[0]) / 3, (tip[1] * 2 + tail[1]) / 3, (tip[2] * 2 + tail[2]) / 3),
                                                          tail, .32, .32, sides=8)
        body.shape(p.steel).tube(tail, (tail[0] + sin(a) * .4, tail[1] + .3, tail[2] + .3), .4, .12, sides=8)   # the plunger's end
    # Veins of light in two colours, on their own nodes so they flare in turn.
    veins = []
    for k, paint in enumerate((p.cyan, p.gold)):
        vein = body.child(f'{name}Veins{k}', scale=1.0 if k == 0 else .001)
        for sx in (-1, 1):
            for (x0, y0, x1, y1) in ((.6, 4.6, 1.5, 6.4), (1.5, 6.4, 2.2, 8.2), (.4, 7.6, .9, 8.9), (1.2, 2.0, 1.0, 4.2)):
                z = 1.42 if y0 > 5 else .75
                vein.shape(paint).tube((sx * x0, y0, z), (sx * x1, y1, z), .07, sides=3)
        veins.append(vein)
    # Arms flung up and out in a V: shoulders, upper arm, forearm, fist full of light.
    for sx in (-1, 1):
        b.dome((sx * 2.6, 8.1, 0), (1.05, .95, 1.05), sides=8, bands=3, sweep=180)
        elbow = (sx * 4.6, 10.6, .4)
        fist = (sx * 6.4, 13.3, .9)
        b.tube((sx * 2.8, 8.2, 0), elbow, .75, .62, sides=8)
        b.tube(elbow, fist, .62, .5, sides=8)
        b.box(fist, (.9, 1.0, .9))
        body.shape(p.pale).dome(fist, (.75, .75, .75), sides=6, bands=2, sweep=180)
    # Lightning: under its feet (always), and between its fists and out to the chamber's machines (flickered).
    bolts = []
    for sx in (-1, 1):                                                  # sparks crackling at its soles
        for k in range(3):
            body.shape(p.pale).box((0, 0, 0), (.05, .35, .05), rot=euler(z=40 * (k - 1)), at=(sx * 1.4 + (k - 1) * .3, -.12, .3))
    for k, (start, end) in enumerate((((-6.4, 13.3, .9), (6.4, 13.3, .9)), ((-6.4, 13.3, .9), (-13.0, 4.0, -6.0)), ((6.4, 13.3, .9), (13.0, 4.0, -6.0)))):
        bolt = body.child(f'{name}Bolt{k}', scale=.001)
        pts = [start]
        for j in range(1, 6):
            f = j / 6
            pts.append(tuple(a + (b_ - a) * f + (.7 if (j + k) % 2 else -.7) * (1 if i == 1 else .3) for i, (a, b_) in enumerate(zip(start, end))))
        pts.append(end)
        for q0, q1 in zip(pts, pts[1:]):
            bolt.shape(p.pale).tube(q0, q1, .1, sides=3)
            bolt.shape(p.cyan).tube(q0, q1, .28, sides=3)
        bolts.append(bolt)
    return Boss(root, body, tuple(veins), eyes, tuple(bolts))


def tesla_machine(node, p):
    """One of the machines round the core chamber (face on +x): a riveted iron tower with a stack of copper coils, a
    lit ring at its crown, and a brass cage; the giant's lightning reaches for it."""
    steel, copper, brass, cyan = node.shape(p.steel), node.shape(p.copper), node.shape(p.brass), node.shape(p.cyan)
    steel.box((0, 1.0, 0), (2.2, 2.0, 2.2), taper=(.85, .85))
    steel.tube((0, 2.0, 0), (0, 6.5, 0), .5, .35, sides=8)
    for k in range(6):
        copper.lathe((0, 2.4 + k * .65, 0), (0, 2.85 + k * .65, 0), ((0, .85 - k * .06), (1, .85 - k * .06)), sides=10)
    cyan.lathe((0, 6.5, 0), (0, 6.8, 0), ((0, 1.2), (1, 1.2)), sides=12)
    copper.dome((0, 6.8, 0), (1.0, .7, 1.0), sides=10, bands=3, sweep=90)
    node.shape(p.pale).dome((0, 7.5, 0), (.3, .3, .3), sides=6, bands=2, sweep=180)
    for k in range(4):
        a = pi / 4 + k * pi / 2
        brass.tube((cos(a) * 1.0, 2.0, sin(a) * 1.0), (cos(a) * .9, 6.4, sin(a) * .9), .06, sides=4)


def deco_pylon(node, p, high=11.0):
    """A deco pylon rising from the pit beside the catwalk (face on +x): a stepped shaft of iron with brass fins, lit
    bands, a lamp at its crown, conduit down its face."""
    steel, brass, cyan = node.shape(p.steel), node.shape(p.brass), node.shape(p.cyan)
    steel.box((0, high / 2 - 10, 0), (1.4, high + 20, 1.4))
    for y in (2.0, 5.0, 8.0):
        cyan.box((.71, y, 0), (.03, .15, 1.2))
    for sz in (-1, 1):
        brass.box((0, high - 1.5, sz * .9), (.4, 3.0, .4), taper=(1, .3))
    brass.box((0, high + .3, 0), (1.0, .6, 1.0), taper=(.6, .6))
    node.shape(p.amber).dome((0, high + .6, 0), (.3, .4, .3), sides=6, bands=2, sweep=180)
    steel.tube((.8, -10, .4), (.8, high - 2, .4), .15, sides=5)


def view_boss(modkit=True):
    return boss('RaptureViewBoss', Palette(modkit)).root
