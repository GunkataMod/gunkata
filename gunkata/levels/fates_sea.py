"""2. The sea city: a glass gallery on the floor of the sea between the city's domes.

The gallery is the lane and a strip either side, roofed by arched brass ribs every eight metres with the lines of
the glass between them. Outside: the sea floor, the city's domes lit from within, towers with lit bulbs on their
tops, kelp, coral, rocks, columns of bubbles and schools of fish. Inside the glass, where the city's droids stand,
Otoh Gunga's own buildings line the walls: shell-pale fronts with round doorways and windows, terraces with round
portals behind the droids on them (terraces()). Droids come up through hatches in the gallery's floor on lifts, in
bubble pods that open round them. In the hush a great fish drifts past the glass on the right; on the hit eight decibels up the sea
monster comes out of the dark and takes it. At the end a round dock hatch opens on the drop into the lava works.
"""
from math import atan2, cos, degrees, pi, radians, sin

from ..modelkit import Node, euler
from .fates_palette import AWAY, FULL, SPEED, TINY, behind, passed

GALLERY = 8.6                       # half width of the gallery's floor
ARCH_X, ARCH_Y = 9.4, 9.6           # the ribs' inner line: half width at the floor and height over the lane
HATCH_R = 5.2
HUNT_CLEAR = 10.5                   # |x| inside which no part of the hunt ever comes: the ribs' outer face and a margin


def arch_point(a, grow=0.0):
    """A point of the ribs' inner line at angle `a` (0 at the right foot, pi at the left)."""
    return ((ARCH_X + grow) * cos(a), (ARCH_Y + grow) * sin(a))


def _rib(node, p):
    """One arched brass rib over the gallery (in the x-y plane, half a metre deep), with the glass's lit lines running
    four metres either way from it, and a lamp at each foot."""
    gold, blue, pale, navy = node.shape(p.gold), node.shape(p.blue), node.shape(p.pale), node.shape(p.navy)
    steps = 14
    for index in range(steps):
        a, b = pi * index / steps, pi * (index + 1) / steps
        (x0, y0), (x1, y1) = arch_point(a), arch_point(b)
        (x2, y2), (x3, y3) = arch_point(b, .55), arch_point(a, .55)
        gold.plate([(x0, y0, 0), (x1, y1, 0), (x2, y2, 0), (x3, y3, 0)], .5)
    for a in (radians(18), radians(42), radians(66), radians(90), radians(114), radians(138), radians(162)):
        x, y = arch_point(a, .1)
        blue.box((x, y, 4.0), (.06, .06, 7.5))                                      # the glass's leading, lit
    for side in (-1, 1):
        navy.box((side * (ARCH_X + .2), .5, 0), (1.0, 1.0, 1.0))
        pale.dome((side * (ARCH_X - .2), 1.15, 0), (.18, .18, .18), sides=6, bands=2, sweep=180)
    pale.box((0, ARCH_Y + .1, 0), (.8, .06, .3))


def _gallery_floor(node, p):
    """Eight metres of the gallery's floor: pale tiles, lit seams, a dark runner down the middle, brass edges."""
    white, blue, navy, gold, steel = node.shape(p.white), node.shape(p.blue), node.shape(p.navy), node.shape(p.gold), node.shape(p.steel)
    steel.box((0, -.15, 0), (GALLERY * 2, .3, 8.0))                                # grey stone
    node.shape(p.black).box((0, .004, 0), (3.2, .01, 7.8))
    for x in (-4.8, -2.4, 2.4, 4.8):
        white.box((x, .006, 0), (.06, .012, 7.8))                                   # pale joints between the slabs
    for z in (-3.95, -2.0, 0.0, 2.0):
        white.box((0, .008, z), (GALLERY * 2 - .6, .012, .05))
    for x in (-1.7, 1.7):
        blue.box((x, .01, 0), (.08, .014, 7.8))                                     # lines of light down the lane
    for x, z in ((-3.6, -1.0), (3.6, 3.0), (-6.4, 2.0), (6.4, -2.0)):
        blue.lathe((x, .002, z), (x, .016, z), ((0, .45), (1, .45)), sides=8)         # lit roundels in the floor
    for side in (-1, 1):
        gold.box((side * (GALLERY - .2), .1, 0), (.4, .2, 8.0))


def _dome(node, p, radius=7.0):
    """One of the city's domes (centred on its own origin): dark glass lit from within, brass meridians and rings,
    a ring of light round its foot and a lit lantern on its crown."""
    navy, gold, glow, pale, blue = node.shape(p.navy), node.shape(p.gold), node.shape(p.glow), node.shape(p.pale), node.shape(p.blue)
    navy.dome((0, 0, 0), (radius, radius * .9, radius), sides=14, bands=5, sweep=90)
    node.shape(p.gold).dome((0, 0, 0), (radius * .985, radius * .885, radius * .985), sides=14, bands=5, sweep=90, cut=.55)   # warm light within
    for turn in range(8):                                                          # meridians
        a = radians(turn * 45 + 10)
        for k in range(6):
            e0, e1 = radians(k * 15), radians((k + 1) * 15)
            q = lambda e: (cos(a) * cos(e) * radius * 1.01, sin(e) * radius * .9 * 1.01, sin(a) * cos(e) * radius * 1.01)
            gold.tube(q(e0), q(e1), .12, sides=4)
    for e in (radians(20), radians(45)):
        r, y = cos(e) * radius * 1.01, sin(e) * radius * .9 * 1.01
        gold.lathe((0, y - .1, 0), (0, y + .1, 0), ((0, r), (1, r)), sides=14)
    blue.lathe((0, 0, 0), (0, .5, 0), ((0, radius + .3), (1, radius + .1)), sides=14)
    gold.lathe((0, radius * .88, 0), (0, radius * .9 + 1.6, 0), ((0, .7), (.6, .5), (1, .1)), sides=8)
    pale.dome((0, radius * .9 + 1.8, 0), (.35, .35, .35), sides=6, bands=2, sweep=180)


def _tower(node, p, high=11.0):
    """A tower of the city: a slender stalk and a lit bulb with a ring of windows, a smaller bulb below."""
    gold, navy, glow, pale = node.shape(p.gold), node.shape(p.navy), node.shape(p.glow), node.shape(p.pale)
    gold.lathe((0, 0, 0), (0, high, 0), ((0, 1.2), (.1, .6), (.9, .45), (1, .7)), sides=8)
    navy.dome((0, high + 1.2, 0), (2.0, 1.6, 2.0), sides=10, bands=4, sweep=180)
    glow.lathe((0, high + 1.0, 0), (0, high + 1.4, 0), ((0, 2.02), (1, 2.02)), sides=10)
    navy.dome((0, high * .55, 0), (1.2, .9, 1.2), sides=8, bands=3, sweep=180)
    glow.lathe((0, high * .55 - .1, 0), (0, high * .55 + .15, 0), ((0, 1.22), (1, 1.22)), sides=8)
    pale.tube((0, high + 2.6, 0), (0, high + 4.0, 0), .05, sides=4)
    pale.dome((0, high + 4.0, 0), (.15, .15, .15), sides=6, bands=2, sweep=180)


def _kelp(node, p, high=8.0):
    """A clump of kelp: three ribbons that sway as they climb."""
    green = node.shape(p.green)
    for k, (dx, dz, h) in enumerate(((0, 0, high), (.6, .4, high * .75), (-.5, .5, high * .6))):
        y, x, z = 0.0, dx, dz
        while y < h:
            nx, nz = dx + .5 * sin(y * .7 + k), dz + .3 * cos(y * .5 + k)
            green.tube((x, y, z), (nx, y + 1.0, nz), .2, .17, sides=4, squash=.25)
            x, z, y = nx, nz, y + 1.0


def _reef(node, p, variant=0):
    """Rocks and coral at the foot of the glass (face on +x): low enough not to hide anybody."""
    rock, red, gold, green, pale = node.shape(p.rock), node.shape(p.red), node.shape(p.gold), node.shape(p.green), node.shape(p.pale)
    rock.box((-.6, .4, 0), (2.2, .8, 3.2), taper=(.6, .7), rot=euler(y=20 + variant * 30))
    rock.box((-.4, .3, 2.4), (1.4, .6, 1.6), taper=(.5, .6), rot=euler(y=-25))
    for k, (x, z, h) in enumerate(((-.2, -.6, 1.4), (-.5, .8, 1.1), (-.3, 1.8, .9))):
        coral = red if (k + variant) % 2 else gold
        coral.tube((x, .3, z), (x + .2, .5 + h, z + .1), .12, .04, sides=5)
        coral.tube((x + .1, .3 + h * .6, z), (x + .45, .5 + h, z - .2), .07, .02, sides=4)
    green.dome((-.8, .7, -.8), (.5, .4, .5), sides=6, bands=2, sweep=180)
    pale.dome((-.3, .7, -.2), (.12, .12, .12), sides=5, bands=2, sweep=180)


def _link_tube(node, p, length=6.0):
    """A glass tube running out from the gallery's foot to a dome (face on +x: it runs toward -x), ringed in brass."""
    navy, gold, blue = node.shape(p.navy), node.shape(p.gold), node.shape(p.blue)
    navy.tube((0, 1.3, 0), (-length, 1.3, 0), 1.1, sides=8)
    for k in range(4):
        x = -k * length / 3
        gold.tube((x - .12, 1.3, 0), (x + .12, 1.3, 0), 1.18, sides=8)
    blue.box((-length / 2, 2.42, 0), (length, .05, .16))


def _glow_weed(node, p, high=7.0):
    """Long glowing weed: three thin stalks that wave up out of the sea floor, lit along their length."""
    blue, pale = node.shape(p.blue), node.shape(p.pale)
    for k, (dx, dz) in enumerate(((0, 0), (.5, .3), (-.4, .4))):
        y, x, z = 0.0, dx, dz
        while y < high - k:
            nx, nz = dx + .45 * sin(y * .8 + k * 2), dz + .25 * cos(y * .6 + k)
            blue.tube((x, y, z), (nx, y + 1.0, nz), .06, .05, sides=3)
            x, z, y = nx, nz, y + 1.0
        pale.dome((x, y, z), (.14, .2, .14), sides=5, bands=2, sweep=180)


def sub_hull(node, p):
    """The city's little submersible, nose +z, about eight metres long: a broad flat hull shaped like a ray, its
    wings swept back to points; three bubble canopies (one at the nose, one out on each wing root); a cluster of
    long trailing fins at the stern that fan out like a squid's arms; a lamp under the nose."""
    gold, navy, pale, blue = node.shape(p.gold), node.shape(p.navy), node.shape(p.pale), node.shape(p.blue)
    gold.hull([[(-w, -t * .6, z), (w, -t * .6, z), (w * 1.05, 0, z), (w * .6, t, z), (-w * .6, t, z), (-w * 1.05, 0, z)]
               for z, w, t in ((-2.6, .5, .3), (-1.6, 1.3, .55), (.4, 1.5, .65), (2.2, 1.0, .5), (3.4, .35, .2))])
    for sx in (-1, 1):
        # The wing: a thick swept blade from the shoulder back to a point well behind the stern.
        gold.hull([[(sx * 1.2, -.15, 1.6), (sx * 1.2, .25, 1.6), (sx * 1.2, .25, -1.4), (sx * 1.2, -.15, -1.4)],
                   [(sx * 2.6, -.1, .2), (sx * 2.6, .12, .2), (sx * 2.6, .12, -2.0), (sx * 2.6, -.1, -2.0)],
                   [(sx * 3.5, -.03, -2.4), (sx * 3.5, .05, -2.4), (sx * 3.5, .05, -3.6), (sx * 3.5, -.03, -3.6)]][::sx])
        navy.dome((sx * 1.55, .2, .7), (.62, .62, .8), sides=8, bands=3, sweep=180)       # the side canopies
        gold.lathe((sx * 1.55, .2, -.1), (sx * 1.55, .2, .1), ((0, .68), (1, .68)), sides=8)
        pale.box((sx * 1.55, .2, 1.3), (.2, .2, .1))
        for k in range(3):
            blue.box((sx * (1.9 + k * .45), .16 - k * .04, -.6 - k * .7), (.3, .04, .12))   # lights along the wing
    navy.dome((0, .35, 2.2), (.8, .75, 1.1), sides=8, bands=3, sweep=180)                # the nose canopy
    gold.lathe((0, .35, 1.1), (0, .35, 1.3), ((0, .88), (1, .88)), sides=8)
    pale.dome((0, -.25, 3.3), (.3, .25, .2), sides=6, bands=2, sweep=180)                # the lamp
    for k in range(6):                                                              # the trailing fins
        ang = radians(k * 60 + 30)
        root_ = (.35 * cos(ang), .35 * sin(ang) * .6, -2.6)
        mid = (1.0 * cos(ang), 1.0 * sin(ang) * .7, -4.6)
        tip = (1.5 * cos(ang), 1.5 * sin(ang) * .8 - .2, -6.8)
        gold.tube(root_, mid, .14, .09, sides=4)
        gold.tube(mid, tip, .09, .02, sides=4)
    gold.lathe((0, 0, -2.9), (0, 0, -2.4), ((0, .3), (1, .55)), sides=8)


def submersible(world, name, at, side, seconds=8.0, y=6.5):
    """A submersible of the city cruising past outside the glass, overtaking the player: a lit hull, a dome on top,
    fins, a lamp throwing light ahead."""
    p = world.p
    root = Node(name)
    run = root.child(name + 'Run', at=AWAY)
    sub_hull(run, p)
    a = (side * 13.0, y, -6.0)
    b = (side * 12.0, y + .5, SPEED * seconds + 22.0)
    run.tween(name + 'Cruises', [('T', AWAY, a, .01), ('T', a, b, seconds), ('T', b, AWAY, .01)])
    world.stage(root, name + 'Cruises', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


def shoal(world, name, at, scatter, side, y=4.5, count=9):
    """A shoal holding station outside the glass ahead of the player that scatters outward on each drum of `scatter`
    and closes up again: the fish dart on the hits."""
    p = world.p
    root = Node(name)
    swim = root.child(name + 'Swim', at=AWAY)
    for k in range(count):
        home = (((k % 3) - 1) * 1.1, ((k // 3) - 1) * .7, (k % 2) * .6)
        fish = swim.child(f'{name}F{k}', at=home, rot=euler(y=90 * side))
        fish.shape(p.gold if k % 2 else p.white).lathe((0, 0, -.35), (0, 0, .35), ((0, .02), (.4, .16), (1, .03)), sides=5, squash=.5)
        fish.shape(p.gold).plate([(0, 0, -.33), (0, .16, -.55), (0, -.16, -.55)], .02)
        out = (home[0] * 3.0, home[1] * 3.0 + .5, home[2] * 3.0)
        steps, clock = [], 0.0
        for hit in scatter:
            steps += [('W', max(.01, hit - at - clock)), ('T', home, out, .12), ('T', out, home, .5)]
            clock = hit - at + .62
        fish.tween(name + 'Holds', steps)
    seconds = scatter[-1] - at + 1.0
    a = (side * 11.5, y, 12.0)
    b = (side * 11.5, y, 12.0 + SPEED * seconds)
    swim.tween(name + 'Holds', [('T', AWAY, a, .01), ('T', a, b, seconds), ('T', b, AWAY, .01)])
    world.stage(root, name + 'Holds', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


def _hatch_ring(node, p):
    """A lift hatch in the gallery's floor: a brass ring with lit bolts."""
    gold, blue = node.shape(p.gold), node.shape(p.blue)
    gold.lathe((0, -.02, 0), (0, .03, 0), ((0, .75), (1, .75)), sides=10)
    for turn in range(6):
        a = radians(turn * 60)
        blue.box((cos(a) * .8, .035, sin(a) * .8), (.08, .02, .08))


def gallery(world, where, keep_clear=()):
    """The gallery from the blast door to the dock hatch, and the city outside it. `keep_clear`: (z from, z to, side)
    stretches where a set piece passes outside the glass, which the city leaves open."""
    p = world.p
    start, end = where['sea']
    rib, floor_key = world.model('FatesRib', _rib), world.model('FatesGalleryFloor', _gallery_floor)
    z = start + 2.0
    while z < end - 2:
        world.put(floor_key, 0, z + 4.0)
        world.put(rib, 0, z)
        z += 8.0
    domes = [world.model(f'FatesDome{r}', _dome, r) for r in (6.0, 8.0)]
    towers = [world.model(f'FatesTower{h}', _tower, h) for h in (9.0, 13.0)]
    kelp = [world.model(f'FatesKelp{h}', _kelp, h) for h in (6.0, 9.0)]
    reefs = [world.model(f'FatesReef{v}', _reef, v) for v in range(2)]
    small, tube = world.model('FatesDomeSmall', _dome, 3.2), world.model('FatesLinkTube', _link_tube)
    weed = world.model('FatesGlowWeed', _glow_weed)
    index = 0
    z = start + 6.0
    while z < end - 6:
        side = -1 if index % 2 == 0 else 1
        big = index % 3 == 0
        open_ = lambda s, zz: any(a <= zz <= b and s == c for a, b, c in keep_clear)
        if not open_(side, z + 2.0):
            world.put(domes[1 if big else 0], side * (17.5 if big else 15.0), z + 2.0)    # a dome every eight metres, side to side
            world.put(kelp[index % 2], side * 10.8, z - 1.5, yaw=40 * index)
            world.put(small, side * 12.4, z + 6.5, scale=.8 + .2 * (index % 3))            # a small bubble dome near the glass
            world.side(tube, side, 9.9, z + 2.0)                                            # and the tube that links it to the gallery
            world.put(weed, side * 10.2, z + 5.0, yaw=60 * index)
        if not open_(-side, z + 5.0):
            world.put(towers[index % 2], -side * (13.5 + (index % 3)), z + 5.0)
            world.put(kelp[(index + 1) % 2], -side * 11.2, z + 2.5, yaw=70 * index)
        # The reefs too stay out of a stretch kept clear: the hunt's jaws pass over the foot of the glass there.
        if not open_(side, z + 4.0):
            world.side(reefs[index % 2], side, 10.2, z + 4.0)
        if not open_(-side, z):
            world.side(reefs[(index + 1) % 2], -side, 10.4, z)
        index += 1
        z += 8.0
    bubbles(world, start, end)


# ---------------------------------------------------------------- what moves
def bubbles(world, start, end, every=16.0):
    """Columns of bubbles rising outside the glass, one every sixteen metres, side to side, all the way."""
    p = world.p
    z, index = start + 9.0, 0
    while z < end - 4:
        side = -1 if index % 2 else 1
        name = f'FatesBubbles{index}'
        root = Node(name)
        at = max(0.1, (z - 22.0) / SPEED)
        for k in range(5):
            b = root.child(f'{name}B{k}', at=(0, -1.0, 0))
            b.shape(p.pale).dome((0, 0, 0), (.16 + .05 * (k % 2), .16 + .05 * (k % 2), .16), sides=6, bands=2, sweep=180)
            # As many rises as end while the column is awake (it was seven, running on after it was culled), then back
            # to rest: replay-safe (docs/worlds.md, "Set pieces must survive a replay").
            loops = max(1, min(7, int((z / SPEED + 1.5 - at - .01 - k * .55) / 2.8)))
            rise = [('W', .01 + k * .55)] + [('T', (0, -1.0, 0), (.3 * sin(k), 10.5, .2 * cos(k)), 2.8)] * loops
            b.tween(name + 'Rises', rise, restore=.01)
        world.stage(root, name + 'Rises', at, side * (10.0 + (index % 3) * .8), z, wake=1.0, until=z / SPEED + 2)
        index += 1
        z += every


POD_R, POD_H = .85, 2.25            # the lift's bubble pod: radius and height
POD_DOWN = (0, -2.6, 0)             # where the pod rests: under the floor


def _pod_half(node, p, side):
    """One half of a lift's bubble pod (the half on `side`), hinged on the floor at its outer foot: a half of a tall
    rounded shell of brass-trimmed white with a lit seam where the halves meet. The node sits on the hinge."""
    white, gold, pale = node.shape(p.white), node.shape(p.gold), node.shape(p.pale)
    rings = []
    for k in range(6):
        e = radians(k * 90 / 5)
        r, y = POD_R * cos(e) if k < 5 else .05, POD_H * sin(e) if k else .02
        ring = [(-side * POD_R + side * r * sin(radians(a)) * 1.0, y, r * cos(radians(a))) for a in range(0, 181, 30)]
        rings.append(ring)
    white.hull(rings)
    gold.lathe((0, 0, 0), (0, .16, 0), ((0, .12), (1, .12)), sides=6, at=(0, 0, 0))                    # the hinge's boss
    for y in (.5, 1.3):                                                                                # brass hoops
        e = y / POD_H
        r = POD_R * (1 - e * e) ** .5 + .03
        for a, b in zip(range(0, 180, 30), range(30, 181, 30)):
            q = lambda deg: (-side * POD_R + side * r * sin(radians(deg)), y, r * cos(radians(deg)))
            gold.tube(q(a), q(b), .035, sides=3)
    pale.box((-side * POD_R, POD_H * .5, 0), (.03, POD_H * .9, .08))                                 # the lit seam


def lift(world, index, appears, x, z):
    """A droid comes up through a hatch in the floor: the hatch's ring; a bubble pod of the city rises out of the
    floor round the lift and opens like a shell as the droid appears in it, then sinks away; a burst of bubbles
    behind it."""
    p = world.p
    world.put(world.model('FatesHatchRing', _hatch_ring), x, z)
    name = f'FatesLift{index}'
    root = Node(name)
    deck = root.child(name + 'Deck', at=(0, -1.5, 0))
    deck.shape(p.gold).lathe((0, -.2, 0), (0, 0, 0), ((0, .7), (1, .7)), sides=10)
    deck.shape(p.blue).lathe((0, -.26, 0), (0, -.2, 0), ((0, .72), (1, .72)), sides=10)
    rise = [('T', (0, -1.5, 0), (0, -.03, 0), .45)]
    deck.tween(name + 'Rises', rise, restore=behind(rise, appears - .45, z))          # back down once passed
    # The pod: up with the lift and already opening as the droid appears (its halves lean out sixty degrees, so the
    # droid is in plain view from the moment it is there, framed between them), then gone under the floor.
    pod = root.child(name + 'Pod', at=POD_DOWN)
    climb = [('T', POD_DOWN, (0, 0, 0), .25), ('W', .5), ('T', (0, 0, 0), POD_DOWN, .45)]
    pod.tween(name + 'Rises', climb, restore=behind(climb, appears - .45, z))
    for side in (-1, 1):
        half = pod.child(f'{name}Pod{"L" if side < 0 else "R"}', at=(side * POD_R, 0, 0))
        _pod_half(half, p, side)
        swing = [('W', .25), ('R', (0, 0, 0), (0, 0, -side * 60), .18), ('W', .8), ('R', (0, 0, -side * 60), (0, 0, 0), .01)]
        half.tween(name + 'Rises', swing)
    for k in range(4):
        b = root.child(f'{name}Bubble{k}', at=(0, -1.0, .9), scale=.001)
        b.shape(p.pale).dome((0, 0, 0), (.18, .18, .18), sides=6, bands=2, sweep=180)
        b.tween(name + 'Rises', [('W', .05 + k * .1), ('S', TINY, FULL, .05), ('T', ((k - 1.5) * .25, 0, .9), ((k - 1.5) * .4, 4.5, 1.2), 1.4),
                                 ('S', FULL, TINY, .1)], restore=.5)
    world.stage(root, name + 'Rises', appears - .45, x, z, wake=2.0, until=max(appears + 3, passed(z) + 1.5))


def school(world, name, at, y, side, ahead=10.0, seconds=6.0, count=7):
    """A school of small fish crossing over the gallery from one side to the other, ahead of the player."""
    p = world.p
    root = Node(name)
    swim = root.child(name + 'Swim', at=AWAY)
    for k in range(count):
        fish = swim.child(f'{name}F{k}', at=((k % 3) * .9, (k % 2) * .7 + (k // 3) * .4, (k * 1.3) % 3.0), rot=euler(y=90 * side))
        fish.shape(p.gold if k % 2 else p.white).lathe((0, 0, -.35), (0, 0, .35), ((0, .02), (.4, .16), (1, .03)), sides=5, squash=.5)
        fish.shape(p.gold).plate([(0, 0, -.33), (0, .16, -.55), (0, -.16, -.55)], .02)
    a = (-side * 18.0, y, SPEED * seconds * .5 + ahead)
    b = (side * 18.0, y + 1.0, SPEED * seconds * .5 + ahead + 4.0)
    swim.tween(name + 'Swims', [('T', AWAY, a, .01), ('T', a, b, seconds), ('T', b, AWAY, .01)])
    world.stage(root, name + 'Swims', at, 0, at * SPEED, wake=1.0, until=at + seconds + 1)


def great_fish(node, p):
    """The great fish: fourteen metres long, nose toward +z. A deep body, a crescent tail, long pectoral fins, a row of
    lit spots along each flank and a pale eye."""
    gold, white, pale, navy = node.shape(p.gold), node.shape(p.white), node.shape(p.pale), node.shape(p.navy)
    gold.lathe((0, 0, -6.5), (0, 0, 7.0), ((0, .3), (.15, 1.6), (.45, 2.3), (.75, 1.9), (.92, 1.1), (1, .2)), sides=10, squash=.6)
    white.lathe((0, -.5, -5.0), (0, -.5, 6.0), ((0, .3), (.4, 1.6), (.8, 1.2), (1, .3)), sides=8, squash=.3)
    gold.plate([(0, 0, -6.2), (0, 3.6, -9.0), (0, 2.2, -7.6), (0, 0, -7.2), (0, -2.2, -7.6), (0, -3.6, -9.0)], .2)   # the tail
    gold.plate([(0, 1.3, 1.0), (0, 3.2, -1.5), (0, 1.3, -2.5)], .15)                                                  # the dorsal fin
    for side in (-1, 1):
        gold.plate([(side * 1.2, -.4, 2.5), (side * 4.2, -1.6, .4), (side * 3.6, -1.4, -.4), (side * 1.2, -.5, .8)], .12)
        for k in range(7):
            pale.box((side * 1.45, .3 - (k % 2) * .4, -4.0 + k * 1.3), (.05, .22, .22))
        navy.dome((side * .9, .5, 5.6), (.3, .3, .3), sides=8, bands=3, sweep=180)
        pale.dome((side * 1.02, .52, 5.7), (.14, .14, .14), sides=6, bands=2, sweep=180)
        for k in range(3):                                                          # three jointed legs tucked under each side
            z = 2.6 - k * 1.7
            gold.tube((side * .9, -1.0, z), (side * 2.0, -1.9, z - .3), .16, .12, sides=4)
            gold.tube((side * 2.0, -1.9, z - .3), (side * 1.7, -3.0, z - 1.1), .12, .03, sides=4)
        gold.tube((side * .5, 1.0, 5.2), (side * .9, 1.7, 5.6), .08, .05, sides=4)       # eye stalks
        pale.dome((side * .9, 1.75, 5.62), (.16, .16, .16), sides=6, bands=2, sweep=180)
    for k in range(5):                                                              # armour plates down the back
        z = 3.6 - k * 1.9
        gold.plate([(-1.0, 1.15 - abs(k - 1.5) * .08, z), (1.0, 1.15 - abs(k - 1.5) * .08, z), (.7, 1.5 - abs(k - 1.5) * .1, z - 1.5), (-.7, 1.5 - abs(k - 1.5) * .1, z - 1.5)], .12)
    # The wide underslung jaw, a little open, with a row of teeth, and the long tongue it catches with, coiled.
    white.hull([[(-1.1, -1.0, 4.6), (1.1, -1.0, 4.6), (1.2, -.5, 4.6), (-1.2, -.5, 4.6)], [(-.8, -.9, 7.0), (.8, -.9, 7.0), (.9, -.55, 7.0), (-.9, -.55, 7.0)]])
    navy.box((0, -.42, 6.0), (1.7, .12, 2.0))
    for k in range(7):
        pale.tube(((k - 3) * .26, -.55, 6.95), ((k - 3) * .26, -.15, 6.9), .09, .01, sides=4)
    node.shape(p.red).tube((0, -.4, 6.6), (0, -.5, 7.6), .14, .1, sides=5)


def monster(node, p):
    """The sea monster's head and neck, coming out of the dark: a huge blunt head, a lower jaw that hangs open on its
    own node, rows of teeth, small burning eyes, a lure on a stalk, a thick neck trailing back. Nose toward +z.
    -> the jaw node."""
    black, red, pale, navy, laser, steel = (node.shape(m) for m in (p.black, p.red, p.pale, p.navy, p.laser, p.steel))
    black.lathe((0, 0, -16.0), (0, .5, 0), ((0, 2.5), (.5, 3.6), (1, 4.2)), sides=10, squash=.75)         # the neck
    black.lathe((0, .5, 0), (0, 1.2, 7.0), ((0, 4.2), (.6, 4.0), (.9, 3.0), (1, 1.6)), sides=10, squash=.6)  # the upper head
    black.box((0, -.3, 4.0), (6.4, .6, 6.0), taper=(.8, .9))                                                 # the roof of the mouth
    red.box((0, -.5, 3.6), (5.6, .2, 5.4))
    for k in range(9):                                                                                         # upper teeth
        x = (k - 4) * .66
        z = 6.4 - abs(k - 4) * .35
        pale.tube((x, -.6, z), (x * .96, -2.6 + abs(k - 4) * .15, z + .1), .3, .02, sides=4)
    for side in (-1, 1):
        laser.dome((side * 2.6, 1.8, 4.8), (.4, .3, .4), sides=6, bands=2, sweep=180)                         # the eyes
        steel.tube((side * 3.2, .4, 1.0), (side * 6.0, 2.4, -2.5), .5, .1, sides=5)                           # spines along the head
        steel.tube((side * 3.4, -.4, -2.0), (side * 6.4, 1.0, -5.5), .5, .1, sides=5)
    black.lathe((0, .3, -16.0), (0, 0, -24.0), ((0, 3.6), (.6, 2.4), (1, .8)), sides=8, squash=.75)          # the body behind the neck
    for k in range(6):                                                                                         # a long finned back
        z = -2.0 - k * 3.2
        steel.plate([(0, 2.6 - k * .15, z), (0, 4.8 - k * .3, z - 1.2), (0, 2.4 - k * .15, z - 2.6)], .2)
    black.plate([(0, 0, -23.5), (0, 4.5, -28.0), (0, 1.0, -26.0), (0, -4.5, -28.0)], .3)                     # the tail
    for side in (-1, 1):                                                                                       # lines of light along it
        node.shape(p.blue).tube((side * 3.0, 1.0, 6.0), (side * 3.9, .8, -12.0), .1, sides=3)
    node.shape(p.pale).box((0, -.2, 6.6), (5.0, .15, .3))                                                      # the lit lip of the mouth
    steel.tube((0, 2.6, 3.0), (0, 6.0, 6.0), .12, .08, sides=5)                                                 # the lure
    steel.tube((0, 6.0, 6.0), (0, 5.0, 8.6), .08, .05, sides=5)
    pale.dome((0, 4.7, 8.7), (.45, .45, .45), sides=8, bands=3, sweep=180)
    jaw = node.child(node.name + 'Jaw', at=(0, -.8, -1.0))
    jaw.shape(p.black).box((0, -.9, 4.6), (6.0, 1.4, 9.0), taper=(.7, .7))
    jaw.shape(p.red).box((0, -.15, 4.6), (5.0, .1, 8.2))
    for k in range(8):
        x = (k - 3.5) * .7
        z = 8.4 - abs(k - 3.5) * .35
        jaw.shape(p.pale).tube((x, -.2, z), (x * .96, 1.8, z - .1), .3, .02, sides=4)
    return jaw


def view_monster(modkit=True):
    from .fates_palette import Palette
    root = Node('FatesMonsterView')
    monster(root, Palette(modkit))
    return root


def view_fish(modkit=True):
    from .fates_palette import Palette
    root = Node('FatesFishView')
    great_fish(root, Palette(modkit))
    return root


def giant(node, p):
    """Something far larger: just its head, as its jaws close (upper jaw on its own child node). Facing -x (toward the
    gallery), sixteen metres across: a blunt, broad muzzle like a great cat's, the lower jaw a shallow scoop, the
    upper a heavy skull with a ridged brow over each lit eye, nostril slits, gums, a rank of dagger teeth all round
    and four long fangs at the corners. -> the upper jaw node."""
    def jaw(shape, sign, deep):
        # Sections across the muzzle from the hinge (x = 5) to the blunt nose (x = -9); sign +1 builds upward.
        rings = []
        for x, w, h in ((5.0, 8.0, deep), (-2.0, 7.6, deep * .95), (-6.5, 6.4, deep * .8), (-8.6, 4.6, deep * .55), (-9.3, 2.6, deep * .3)):
            ring = [(x, 0, -w), (x, 0, w), (x, sign * h * .55, w * .96), (x, sign * h, w * .6), (x, sign * h, -w * .6), (x, sign * h * .55, -w * .96)]
            rings.append(ring if sign > 0 else ring[::-1])
        shape.hull(rings)

    def teeth(shape, sign, long):
        edge = [(5.0 - k * 1.45, 7.6 - max(0, k - 5) * .55) for k in range(9)]         # along each side toward the nose
        for side in (-1, 1):
            for k, (x, w) in enumerate(edge):
                size = long * (1.9 if k in (6,) else 1.0 if k % 2 else .7)
                shape.tube((x, 0, side * (w - .35)), (x - .15, sign * size, side * (w - .5)), .42 if k == 6 else .32, .02, sides=4)
        for k in range(7):                                                          # across the nose
            z = (k - 3) * 1.25
            shape.tube((-8.9 + abs(k - 3) * .12, 0, z), (-9.0 + abs(k - 3) * .12, sign * long * (.8 if k % 2 else 1.1), z), .34, .02, sides=4)

    black, red, pale = node.shape(p.black), node.shape(p.red), node.shape(p.pale)
    jaw(black, -1, 2.6)
    red.hull([[(4.5, .02, -7.0), (4.5, .02, 7.0), (4.5, .14, 7.0), (4.5, .14, -7.0)], [(-8.0, .02, -3.6), (-8.0, .02, 3.6), (-8.0, .14, 3.6), (-8.0, .14, -3.6)]])   # the tongue and gums
    red.lathe((-1.0, .1, 0), (-7.0, .5, 0), ((0, 2.6), (.6, 2.2), (1, .8)), sides=7, squash=.3)
    teeth(pale, 1, 2.2)
    node.shape(p.blue).box((-9.2, -.25, 0), (.2, .2, 5.0))                           # its lit lip
    upper = node.child(node.name + 'Upper', rot=euler(z=-50))
    jaw(upper.shape(p.black), 1, 3.6)
    upper.shape(p.red).hull([[(4.5, -.14, -7.0), (4.5, -.14, 7.0), (4.5, -.02, 7.0), (4.5, -.02, -7.0)], [(-8.0, -.14, -3.6), (-8.0, -.14, 3.6), (-8.0, -.02, 3.6), (-8.0, -.02, -3.6)]])
    teeth(upper.shape(p.pale), -1, 2.5)
    upper.shape(p.blue).box((-9.2, .3, 0), (.2, .2, 5.0))
    for side in (-1, 1):
        upper.shape(p.black).hull([[(-1.0, 3.3, side * 3.2), (-1.0, 4.5, side * 4.2), (-1.0, 3.3, side * 6.4)],
                                   [(-5.5, 2.6, side * 3.4), (-5.5, 3.5, side * 4.4), (-5.5, 2.6, side * 5.8)]][::side])      # the brow ridge
        upper.shape(p.laser).dome((-4.6, 2.75, side * 5.3), (1.0, .55, .8), sides=6, bands=2, sweep=180)                        # the eye under it
        upper.shape(p.black).box((-4.9, 2.9, side * 5.5), (.5, .9, .25))                                                  # a slit pupil
        upper.shape(p.red).box((-8.4, 1.75, side * 1.2), (.7, .12, .5))                                                   # a nostril
    return upper


def view_giant(modkit=True):
    from .fates_palette import Palette
    root = Node('FatesGiantView')
    giant(root, Palette(modkit))
    return root


def hunt(world, enters, bite):
    """The hush and the hit: the great fish comes up from behind on the right, outside the glass, and drifts on
    ahead of the player; on `bite` the monster lunges up out of the dark beyond it, opens its jaws and closes them
    on it, and sinks back with it. -> nothing; staged on `world`."""
    p = world.p
    root = Node('FatesHunt')
    swim = root.child('FatesHuntFish', at=AWAY)
    body = swim.child('FatesHuntFishBody', rot=euler(y=-8), scale=.8)       # eleven metres long: it swims outside the glass
    great_fish(body, p)
    # In the prop's frame (placed where the player is at `enters`): ahead of the player at second s is 3 (s - enters).
    rel = lambda seconds, ahead: SPEED * (seconds - enters) + ahead
    # Ahead and to the right, inside the view: it comes up from behind and swims on ahead of the player.
    # Every part of the hunt stays outside x = HUNT_CLEAR at its widest pose (the glass's ribs end at 9.95 m): the
    # fish's near fin reaches about 3.5 m in from its path as it rolls, so the path runs 3.7 m further out than that.
    path = [(14.6, 3.6, rel(enters, -8.0)), (14.2, 4.6, rel(enters + 2.0, 12.0)), (14.2, 5.0, rel(bite - .2, 14.0))]
    swim.tween('FatesHuntGoes', [('T', AWAY, path[0], .01), ('T', path[0], path[1], 2.0), ('T', path[1], path[2], bite - .2 - enters - 2.0),
                                 ('T', path[2], (20.0, 3.4, rel(bite + .6, 21.0)), .8), ('T', (20.0, 3.4, rel(bite + .6, 21.0)), AWAY, .01)])
    body.tween('FatesHuntGoes', [('R', (0, -8, 0), (0, -2, 6), 1.8), ('R', (0, -2, 6), (0, -12, -4), 2.2), ('R', (0, -12, -4), (0, -6, 3), 1.9)],
               restore=.5)                     # one roll lasts the swim (it is taken at bite + .6); then back at rest
    beast = root.child('FatesHuntMonster', at=AWAY)
    # Its head comes round toward the player: the open mouth faces the gallery as it closes on the fish.
    head = beast.child('FatesHuntMonsterHead', rot=euler(x=-8, y=-140), scale=1.2)
    jaw = monster(head, p)
    # It shadows the fish from below for two bars, deep and to the right, then comes up and takes it; with the fish
    # in its jaws it swims on beside the gallery, its long finned back passing, its eye on the player; a bar after
    # the bite something far larger rises out of the dark and closes on it.
    snap = bite + 4 * 60.0 / 147
    # Its head (scaled 1.2, turned toward the gallery and the player) reaches up to 8.4 m in from its point, the
    # spines and the open jaw: the head runs far enough out that all of it stays beyond HUNT_CLEAR.
    shadow0, shadow1 = (23.0, -6.0, rel(bite - 3.3, 16.0)), (24.0, -7.0, rel(bite - 1.2, 16.0))
    strike = (21.5, 5.6, rel(bite, 24.0))               # 42 degrees to the right of the way ahead: in view
    passing = (21.0, 4.0, rel(snap - .1, 23.0))
    beast.tween('FatesHuntGoes', [('W', bite - 3.3 - enters), ('T', AWAY, shadow0, .01), ('T', shadow0, shadow1, 2.1), ('T', shadow1, strike, 1.2),
                                  ('W', .4), ('T', strike, passing, snap - bite - .5), ('T', passing, AWAY, .01)])
    jaws = root.child('FatesHuntGiant', at=AWAY, scale=1.3)
    upper = giant(jaws, p)
    # The giant's head is twenty metres across at this scale and its nose 12.1 m in from its point: it shuts 7 m
    # further out than it did, so its near jaw stays beyond HUNT_CLEAR, and its mouth closes on the monster's head.
    rise, shut = (25.0, -20.0, rel(snap - 1.0, 23.0)), (23.5, 5.0, rel(snap, 22.0))
    sink = (30.5, -26.0, rel(snap + 3.0, 28.0))
    jaws.tween('FatesHuntGoes', [('W', snap - 1.0 - enters), ('T', AWAY, rise, .01), ('T', rise, shut, .95), ('W', .5),
                                 ('T', shut, sink, 2.5), ('T', sink, AWAY, .01)])
    upper.tween('FatesHuntGoes', [('W', snap - .3 - enters), ('R', (0, 0, -50), (0, 0, 0), .3)], restore=3.6)   # once it has sunk away
    jaw.tween('FatesHuntGoes', [('W', bite - .9 - enters), ('R', (0, 0, 0), (40, 0, 0), .55), ('R', (40, 0, 0), (0, 0, 0), .12)])
    world.stage(root, 'FatesHuntGoes', enters, 0, enters * SPEED, wake=1.0, until=snap + 5)


# ---------------------------------------------------------------- the dock hatch
def dock_hatch(world, name, z, opens, seconds=1.2):
    """A bulkhead across the end of the gallery with a round hatch; its two leaves roll apart sideways at `opens`."""
    p = world.p
    root = Node(name)
    gold, navy, blue, pale = root.shape(p.gold), root.shape(p.navy), root.shape(p.blue), root.shape(p.pale)
    centre = 4.2
    steps = 20
    for index in range(steps):                                                   # the bulkhead round the hatch's ring
        a, b = 2 * pi * index / steps, 2 * pi * (index + 1) / steps
        inner = lambda q: (HATCH_R * cos(q), centre + HATCH_R * sin(q), 0)
        outer = lambda q: (16.0 * cos(q), centre + 16.0 * sin(q), 0)
        navy.plate([inner(a), inner(b), outer(b), outer(a)], 1.0)
        gold.plate([inner(a), inner(b), (HATCH_R * 1.12 * cos(b), centre + HATCH_R * 1.12 * sin(b), -.52),
                    (HATCH_R * 1.12 * cos(a), centre + HATCH_R * 1.12 * sin(a), -.52)], .06)
    for index in range(20):                                                       # a ring of light round the opening
        a, b = 2 * pi * index / 20, 2 * pi * (index + 1) / 20
        blue.tube((HATCH_R * 1.2 * cos(a), centre + HATCH_R * 1.2 * sin(a), -.6), (HATCH_R * 1.2 * cos(b), centre + HATCH_R * 1.2 * sin(b), -.6), .08, sides=4)
    for side in (-1, 1):
        leaf = root.child(f'{name}Leaf{"L" if side < 0 else "R"}')
        pts = [(side * .02, centre - HATCH_R * 1.05, 0)]
        for k in range(9):
            q = -pi / 2 + side * pi * k / 8
            pts.append((HATCH_R * 1.05 * cos(q) * (1 if side > 0 else 1), centre + HATCH_R * 1.05 * sin(q), 0))
        pts.append((side * .02, centre + HATCH_R * 1.05, 0))
        leaf.shape(p.gold).plate(pts, .5)
        leaf.shape(p.blue).box((side * 2.2, centre, -.28), (.1, 6.5, .04))
        leaf.shape(p.pale).box((side * .12, centre, -.29), (.06, 9.0, .04))
        slide = [('T', (0, 0, 0), (side * HATCH_R * 2.2, 0, 0), seconds)]
        leaf.tween(name + 'Opens', slide, restore=behind(slide, opens, z))               # shut again once passed
    world.stage(root, name + 'Opens', opens, 0, z, wake=8.0, until=max(z / SPEED + 2, passed(z) + 1.5))


def view_sub(modkit=True):
    from .fates_palette import Palette
    root = Node('FatesSubView')
    sub_hull(root, Palette(modkit))
    return root


# ---------------------------------------------------------------- Otoh Gunga's terraces (round 3)
# Inside the gallery's glass, the city's own buildings line the walls where its droids stand: soft, rounded, shell-like
# fronts two storeys high, as in Otoh Gunga's bubbles. The ground storey is a fluted wall of pale shell with round
# windows and round doorways the runners come out of; over it a terrace whose lane edge is a thin brass-trimmed lip
# (the droid's feet at the edge) on a fluted clam-shell belly, and behind the terrace the upper wall curving up with
# the glass, a dark round portal in it behind each droid who stands there. Where a droid stands further out over
# the lane a rounded balcony reaches out from the terrace to his feet, with a round bubble-door behind him.
# Models are built for the left of the lane (x < 0) and placed on the right with a yaw of 180.
DECK_Y = 4.0                        # the terraces' top: raised droids stand at y 4
LIP = 5.6                           # |x| of a terrace's lane edge (a droid at |x| 6 has its feet 0.4 m behind it)
FACE = 7.0                          # |x| of the walls' lane faces, behind the terrace and on the ground storey
BACK = 8.4                          # |x| of their backs: inside the glass, whose inner line is at 8.55 at y 4
LIP_T = .22                         # the lip's thickness
SEG = 8.0                           # a terrace runs from one rib to the next
DOOR = .95                          # half width of a ground-storey doorway (a runner's way out)
MODULE = .5                         # the ground storey is built of these lengths of wall, so doorways fall anywhere


def glass_x(y, margin=.12):
    """|x| of the glass's inner line at height y, less `margin`: nothing of the city's buildings passes it."""
    return ARCH_X * max(0.0, 1 - (y / ARCH_Y) ** 2) ** .5 - margin


def _wall_top():
    """The height at which the upper wall's face (|x| FACE) meets the glass."""
    lo, hi = DECK_Y, ARCH_Y
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if glass_x(mid) > FACE else (lo, mid)
    return lo


def _terrace(node, p, length=SEG):
    """`length` metres of terrace (left of the lane, centred on z 0): the deck with its thin lip, a fluted clam-shell
    belly under it, the upper wall curving up with the glass, a lit rim along its top."""
    white, gold, blue, pale = node.shape(p.white), node.shape(p.gold), node.shape(p.blue), node.shape(p.pale)
    h = length / 2
    top = _wall_top()
    white.box((-(LIP + BACK) / 2, DECK_Y - LIP_T / 2, 0), (BACK - LIP, LIP_T, length))                 # the deck
    belly = [(-LIP, DECK_Y - LIP_T), (-6.3, DECK_Y - .5), (-7.0, DECK_Y - .7), (-7.8, DECK_Y - .86), (-BACK, DECK_Y - .9),
             (-BACK, DECK_Y - LIP_T), ]
    white.hull([[(x, y, z) for x, y in belly] for z in (-h, h)])
    for k in range(int(length)):                                                                    # its flutes
        z = -h + .5 + k
        gold.tube((-BACK + .15, DECK_Y - .86, z), (-LIP - .12, DECK_Y - LIP_T - .05, z), .07, .05, sides=4)
    wall = [(-FACE, DECK_Y - .01), (-BACK, DECK_Y - .01)] + [(-glass_x(y), y) for y in (4.5, 5.0, 5.5, 6.0)] + [(-FACE, top)]
    white.hull([[(x, y, z) for x, y in wall] for z in (-h, h)])                                       # the upper wall
    gold.box((-LIP + .025, DECK_Y - LIP_T / 2, 0), (.05, LIP_T + .01, length))                        # brass on the lip
    blue.box((-LIP - .06, DECK_Y - LIP_T - .03, 0), (.08, .05, length))                              # lit under it
    gold.box((-FACE + .03, DECK_Y + .12, 0), (.06, .24, length))                                      # a brass skirting
    pale.box((-FACE + .03, top - .1, 0), (.08, .1, length))                                          # the lit rim on top


def _ground_wall(node, p, length=MODULE):
    """`length` metres of the ground storey's wall (left of the lane, centred on z 0): pale shell on a brass
    skirting."""
    white, gold = node.shape(p.bone), node.shape(p.gold)
    white.box((-(FACE + BACK) / 2, (DECK_Y - .6) / 2, 0), (BACK - FACE, DECK_Y - .6, length))
    gold.box((-FACE + .03, .15, 0), (.06, .3, length))


def _window(node, p):
    """A round lit window in the ground storey's face (left of the lane), ringed in brass."""
    gold, pale = node.shape(p.gold), node.shape(p.pale)
    gold.lathe((-FACE + .03, 2.3, 0), (-FACE - .02, 2.3, 0), ((0, .26), (1, .26)), sides=8)
    pale.lathe((-FACE + .05, 2.3, 0), (-FACE + .03, 2.3, 0), ((0, .18), (1, .18)), sides=8)


def _doorway(node, p):
    """A round-headed doorway through the ground storey (left of the lane, centred on z 0), DOOR either side of the
    middle: its jambs, the arched head and the wall over it, a lit rim round the opening. A runner comes out of it."""
    white, gold, pale = node.shape(p.bone), node.shape(p.gold), node.shape(p.pale)
    x0, deep, spring, outer, high = -(FACE + BACK) / 2, BACK - FACE, 2.0, DOOR + .35, DECK_Y - .6
    for s in (-1, 1):
        white.box((x0, high / 2, s * (DOOR + .175)), (deep, high, .35))                                # the jambs
    corner = degrees(atan2(high - spring, outer))                       # the angle of the wall's corner over the head
    angles = sorted({0, 22.5, round(corner, 3), 67.5, 90, 112.5, round(180 - corner, 3), 157.5, 180})
    def edge(a):
        # Where the ray from the head's centre at angle a meets the rectangle of the wall over the doorway.
        c, s_ = cos(radians(a)), sin(radians(a))
        t = min(outer / abs(c) if abs(c) > 1e-6 else 1e9, (high - spring) / s_ if s_ > 1e-6 else 1e9)
        return c * t, spring + s_ * t
    for a, b in zip(angles, angles[1:]):
        za, ya = DOOR * cos(radians(a)), spring + DOOR * sin(radians(a))
        zb, yb = DOOR * cos(radians(b)), spring + DOOR * sin(radians(b))
        (zc, yc), (zd, yd) = edge(b), edge(a)
        pts = [(za, ya), (zb, yb), (zc, yc)]
        if abs(zc - zd) > 1e-3 and abs(yc - yd) > 1e-3:                       # a corner of the rectangle between
            pts.append((outer if a < 90 else -outer, high))
        pts.append((zd, yd))
        white.hull([[(x, y, z) for z, y in pts] for x in (x0 - deep / 2, x0 + deep / 2)])
        pale.tube((-FACE + .05, ya, za), (-FACE + .05, yb, zb), .05, sides=3)                            # the lit rim
        gold.tube((-FACE + .03, spring + (DOOR + .14) * sin(radians(a)), (DOOR + .14) * cos(radians(a))),
                  (-FACE + .03, spring + (DOOR + .14) * sin(radians(b)), (DOOR + .14) * cos(radians(b))), .05, sides=3)
    for s in (-1, 1):
        pale.box((-FACE + .05, spring / 2, s * DOOR), (.06, spring, .06))


def _portal(node, p, y=DECK_Y + 1.05, wide=.75, tall=1.0, lit=True):
    """A round portal on a wall's lane face (left of the lane, centred on z 0, its middle at height y): a dark
    membrane, a lit rim and a brass ring round it. The doorway the droid in front of it came out of."""
    navy, gold, pale = node.shape(p.navy), node.shape(p.gold), node.shape(p.pale)
    x = -FACE + .02
    gold.lathe((x + .01, y, 0), (x - .01, y, 0), ((0, tall + .22), (1, tall + .22)), sides=10, squash=(wide + .22) / (tall + .22))
    navy.lathe((x + .03, y, 0), (x + .01, y, 0), ((0, tall), (1, tall)), sides=10, squash=wide / tall)
    steps = 10
    for k in range(steps):
        a, b = 2 * pi * k / steps, 2 * pi * (k + 1) / steps
        q = lambda t, grow: (x + .045, y + (tall + grow) * cos(t), (wide + grow) * sin(t))
        (pale if lit else gold).tube(q(a, .04), q(b, .04), .045, sides=3)


def _pilaster(node, p):
    """A swelling shell pilaster on the ground storey's face (left of the lane): like the whorl of a shell, half
    sunk in the wall, a brass collar at its foot and a lit bead under the terrace."""
    white, gold, pale = node.shape(p.white), node.shape(p.gold), node.shape(p.pale)
    x = -FACE - .05
    white.lathe((x, .25, 0), (x, DECK_Y - .75, 0), ((0, .42), (.45, .36), (.8, .44), (1, .3)), sides=6)
    gold.lathe((x, 0, 0), (x, .25, 0), ((0, .4), (1, .4)), sides=6)
    pale.box((x + .42, DECK_Y - 1.1, 0), (.06, .14, .14))


def _planter(node, p):
    """A brass bowl of coral and glowing weed standing on the gallery's floor: something for a droid beside it to
    have stood behind."""
    gold, red, green, pale, blue = node.shape(p.gold), node.shape(p.red), node.shape(p.green), node.shape(p.pale), node.shape(p.blue)
    gold.lathe((0, 0, 0), (0, 1.0, 0), ((0, .35), (.25, .5), (.75, .62), (1, .66)), sides=10)
    blue.lathe((0, .96, 0), (0, 1.02, 0), ((0, .68), (1, .68)), sides=10)
    for k, (dx, dz, h) in enumerate(((-.2, .1, 1.0), (.25, -.15, .8), (.05, .3, 1.25), (-.1, -.3, .7))):
        (red if k % 2 else pale).tube((dx, .9, dz), (dx * 1.6, .9 + h, dz * 1.6), .1, .03, sides=4)
    green.dome((0, .95, 0), (.5, .3, .5), sides=8, bands=2, sweep=90)


def _end_tower(node, p):
    """The rounded tower that closes a row of terraces (left of the lane): a swelling shell column with a lit ring
    at the terrace's height and a bulb on top, all inside the glass."""
    white, gold, pale = node.shape(p.white), node.shape(p.gold), node.shape(p.pale)
    x = -(FACE + .35)
    white.lathe((x, .3, 0), (x, 5.6, 0), ((0, .95), (.35, .75), (.66, .8), (.74, .92), (.84, .72), (.95, .4), (1, .08)), sides=8)
    gold.lathe((x, DECK_Y - .3, 0), (x, DECK_Y - .1, 0), ((0, .99), (1, .99)), sides=8)
    pale.lathe((x, DECK_Y - .55, 0), (x, DECK_Y - .45, 0), ((0, .93), (1, .93)), sides=8)
    pale.box((x, 5.66, 0), (.16, .16, .16))
    gold.lathe((x, .0, 0), (x, .3, 0), ((0, 1.02), (1, 1.0)), sides=8)


def _balcony(node, p, reach):
    """A rounded balcony reaching `reach` metres out over the lane from a terrace's lip (left of the lane, centred
    on z 0): a half disc of deck with a thin lip, a clam-shell belly fluted with brass, lit under its edge."""
    white, gold, blue = node.shape(p.white), node.shape(p.gold), node.shape(p.blue)
    arc = [radians(a) for a in range(-90, 91, 15)]
    ring = lambda r, y: [(-(LIP + .05) + r * cos(a), y, r * sin(a)) for a in arc]
    white.hull([ring(reach * .55, DECK_Y - .75), ring(reach, DECK_Y - LIP_T), ring(reach, DECK_Y)])
    for a in arc[1:-1]:
        gold.tube((-(LIP + .05) + reach * .5 * cos(a), DECK_Y - .7, reach * .5 * sin(a)),
                  (-(LIP + .05) + (reach - .1) * cos(a), DECK_Y - LIP_T - .03, (reach - .1) * sin(a)), .06, .04, sides=4)
    for a, b in zip(arc, arc[1:]):
        q = lambda t: (-(LIP + .05) + (reach - .05) * cos(t), DECK_Y - LIP_T - .04, (reach - .05) * sin(t))
        blue.tube(q(a), q(b), .04, sides=3)


GATE_R, GATE_DEEP = .95, .7         # the balcony's bubble-door: radius and depth (along the lane)


def _gate(node, p):
    """A round bubble-door standing on a balcony behind its droid (its face toward -z, centred on x 0, z 0 at its
    face): a short drum with a dark membrane, a brass collar and a lit rim, on a brass foot."""
    navy, gold, pale, white = node.shape(p.navy), node.shape(p.gold), node.shape(p.pale), node.shape(p.white)
    y = DECK_Y + GATE_R + .12
    white.lathe((0, y, .02), (0, y, GATE_DEEP), ((0, GATE_R + .1), (.6, GATE_R + .16), (1, GATE_R * .7)), sides=12)
    navy.lathe((0, y, -.01), (0, y, .05), ((0, GATE_R - .08), (1, GATE_R - .08)), sides=12)
    steps = 12
    for k in range(steps):
        a, b = 2 * pi * k / steps, 2 * pi * (k + 1) / steps
        q = lambda t, r, z: (r * cos(t), y + r * sin(t), z)
        pale.tube(q(a, GATE_R - .04, -.04), q(b, GATE_R - .04, -.04), .045, sides=4)
        gold.tube(q(a, GATE_R + .1, -.02), q(b, GATE_R + .1, -.02), .08, sides=4)
    gold.box((0, DECK_Y + .07, GATE_DEEP / 2), (1.0, .14, GATE_DEEP + .1))


def view_bay(modkit=True):
    """A bay of terrace for tools/model_view.py: the terrace, its ground storey with a doorway, a portal on each
    storey, a balcony with its bubble-door, and the tower that closes the row."""
    from .fates_palette import Palette
    p = Palette(modkit)
    root = Node('FatesBayView')
    for name, fill, args, at in (('T', _terrace, (), (0, 0, 0)), ('D', _doorway, (), (0, 0, -1.0)), ('P', _portal, (), (0, 0, 2.0)),
                                  ('Q', _portal, (1.25, .62, 1.2), (0, 0, 2.0)), ('B', _balcony, (3.05,), (0, 0, -2.0)),
                                  ('G', _gate, (), (-3.0, 0, -1.5)), ('E', _end_tower, (), (0, 0, 4.0))):
        fill(root.child(name, at=at), p, *args)
    for k in range(16):
        z = -4 + .25 + k * .5
        if abs(z + 1.0) >= DOOR + MODULE / 2:
            _ground_wall(root.child(f'W{k}', at=(0, 0, z)), p)
    for z in (1.0, 3.0):
        _pilaster(root.child(f'L{z}', at=(0, 0, z)), p)
    _window(root.child('Win', at=(0, 0, 2.0)), p)
    return root


def _tongue(node, p, reach, zsign=1):
    """A narrow shell walkway reaching `reach` metres out over the lane from a terrace's lip (left of the lane): the
    droid stands at its tip, its feet 0.4 m behind the front edge; 1.1 m along the lane, from 0.45 m before the droid
    to 0.65 m past him (`zsign` -1 builds it for the right of the lane, placed with a yaw of 180), on a fluted belly."""
    white, gold, blue = node.shape(p.white), node.shape(p.gold), node.shape(p.blue)
    z0, z1 = -.45 * zsign, .65 * zsign
    lo, hi = min(z0, z1), max(z0, z1)
    tip, root = -(LIP + .05 - reach), -(LIP + .05)
    plan = lambda y, inset: [(tip - inset, y, lo + .2), (tip - inset, y, hi - .2), (tip - inset - .2, y, hi - inset), (root, y, hi - inset),
                             (root, y, lo + inset), (tip - inset - .2, y, lo + inset)]
    white.hull([plan(DECK_Y - .6, .3), plan(DECK_Y - LIP_T, 0), plan(DECK_Y, 0)])
    for x in (tip - .5, (tip + root) / 2, root + .4):
        gold.tube((x, DECK_Y - .55, lo + .3), (x, DECK_Y - .55, hi - .3), .05, sides=4)
    blue.box((tip + .03, DECK_Y - LIP_T - .03, (lo + hi) / 2), (.06, .05, hi - lo - .4))


def _hanging_pod(node, p, out, zsign=1):
    """A shell platform hung from the top of the terrace wall on a curved brass stalk, for a droid standing `out`
    metres from the middle of the lane (left of the lane): a thin scalloped deck (nothing under it to cross the eye's
    line to the droids on the terrace beyond), the stalk rising behind the droid and arching back to the wall."""
    white, gold, pale = node.shape(p.white), node.shape(p.gold), node.shape(p.pale)
    zb = .6 * zsign
    lo, hi = min(-.4 * zsign, zb), max(-.4 * zsign, zb)
    x0, x1 = -(out - .4), -(out + .38)
    t = .08
    white.hull([[(x0, y, lo + .15), (x0, y, hi - .15), (x0 - .15, y, hi), (x1 + .15, y, hi), (x1, y, hi - .15), (x1, y, lo + .15),
                 (x1 + .15, y, lo), (x0 - .15, y, lo)] for y in (DECK_Y - t, DECK_Y)])
    pale.box((x0 + .01, DECK_Y - t / 2, (lo + hi) / 2), (.02, t * .8, hi - lo - .3))                  # its lit edge
    top = _wall_top()
    stalk = [(-out, DECK_Y, zb), (-out, DECK_Y + 1.6, zb), (-out - .2, DECK_Y + 2.4, zb), (-out - .9, top + .45, zb),
             (-(out + FACE) / 2 - .4, top + .5, zb), (-FACE + .3, top + .15, zb), (-FACE - .1, top - .2, zb)]
    for a, b in zip(stalk, stalk[1:]):
        gold.tube(a, b, .07, sides=5)
    pale.dome((-out - .9, top + .45, zb), (.12, .12, .12), sides=6, bands=2, sweep=180)


POD_DOOR = (.68, 1.0, .55)          # the hung platform's round door: half width, half height, depth along the lane


def _pod_door(node, p):
    """The round door of a hung platform, standing behind its droid (face toward -z, centred on x 0, its foot at
    y 0): an oval drum of pale shell with a dark membrane and a lit rim, held on the platform's stalk. It is
    nudged toward the lane, where it stands above the eye's lines to the droids on the terrace beyond."""
    navy, pale, white, gold = node.shape(p.navy), node.shape(p.pale), node.shape(p.white), node.shape(p.gold)
    w, h, d = POD_DOOR
    y = h + .1
    white.lathe((0, y, 0), (0, y, d), ((0, h), (.5, h * 1.04), (1, h * .8)), sides=10, squash=w / h)
    navy.lathe((0, y, -.03), (0, y, .02), ((0, h - .1), (1, h - .1)), sides=10, squash=(w - .1) / (h - .1))
    steps = 10
    for k in range(steps):
        a, b = 2 * pi * k / steps, 2 * pi * (k + 1) / steps
        q = lambda t: ((w - .06) * sin(t), y + (h - .06) * cos(t), -.05)
        pale.tube(q(a), q(b), .04, sides=3)
    gold.lathe((0, y - h - .1, d / 2), (0, y - h + .05, d / 2), ((0, .25), (1, .2)), sides=6)


def _targets(chart):
    """(x, y, z, standing, reach) for every enemy of the chart that a deck, gate or wall could hide: where it is shot
    from; `standing` when it appears in place (a pop-in) rather than running in; `reach` how far ahead of the player
    it is at its row's time."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if target['enemyType'] in ('FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            yield (col * 3 + offset[0], level * 4.0 + offset[1], seconds * SPEED + reach[target['distance']] + offset[2],
                   target['enemySequence'].startswith('BeatSpawn'), reach[target['distance']])


def _hides(boxes, targets, skip=None):
    """How many of `targets` the boxes ((lo, hi) corners) stand between the eyes and, as tools/check_sightlines.py
    looks: from both eyes to the torso and the head, at the row's time and half a second later."""
    count = 0
    for x, y, z, _, reach in targets:
        if skip is not None and abs(x - skip[0]) < .3 and abs(z - skip[2]) < .3 and abs(y - skip[1]) < .3:
            continue
        hit = False
        for back in (reach, reach - 1.5):
            for ex in (-.032, .032):
                eye = (ex, 1.65, z - back)
                for h in (1.04, 1.64):
                    end = (x, y + h, z)
                    for lo, hi in boxes:
                        t0, t1 = 0.0, 1.0
                        for k in range(3):
                            d = end[k] - eye[k]
                            if abs(d) < 1e-9:
                                if not lo[k] <= eye[k] <= hi[k]:
                                    t0 = 2.0
                                continue
                            a, b = (lo[k] - eye[k]) / d, (hi[k] - eye[k]) / d
                            t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
                        if t0 < t1 and t0 < .98:
                            hit = True
        count += hit
    return count


def terraces(world, where, keep_clear=()):
    """The city's terraces and portals along the gallery: they carry the sea city's raised droids (world.footing for
    each) and frame where its droids appear. Called from fates.world_of after gallery() and before fates_places.pads().

    Each side is cut into the eight-metre bays between the ribs. A bay is built where a droid stands raised on that
    side (on the terrace at |x| 6, or on a balcony reaching to his feet nearer the lane) or stands on the floor
    against the wall, and one bay either side of it for a row that reads as a building, except in a stretch of
    `keep_clear` ((z from, z to, side): a set piece passes outside the glass there), where only the droids' own bays
    are built. Where a runner starts inside the ground storey a doorway stands open round his run.
    -> the (x, y, z) of the raised spots it carries."""
    p = world.p
    start, end = where['sea']
    stop = end - .8                                    # the dock hatch's bulkhead
    ribs, z = [], start + 2.0
    while z < end - 2:
        ribs.append(z)
        z += SEG
    bay = lambda zz: max(0, min(len(ribs) - 1, int((zz - ribs[0]) // SEG)))
    span = lambda k: (ribs[k], min(ribs[k] + SEG, stop))
    targets = list(_targets(world.chart))
    carried = []
    terrace_models = {}

    def terrace_model(length):
        key = round(length, 1)
        if key not in terrace_models:
            terrace_models[key] = world.model(f'FatesTerrace{key:g}', _terrace, key)
        return terrace_models[key]

    walls = {n: world.model(f'FatesShellWall{n}', _ground_wall, n * MODULE) for n in (1, 4)}
    window = world.model('FatesShellWindow', _window)
    doorway, portal = world.model('FatesShellDoorway', _doorway), world.model('FatesTerracePortal', _portal)
    low_portal = world.model('FatesShellDoor', _portal, 1.25, .62, 1.2, True)
    tower, gate = world.model('FatesTerraceTower', _end_tower), world.model('FatesBubbleDoor', _gate)
    pilaster, planter = world.model('FatesShellPilaster', _pilaster), world.model('FatesCoralBowl', _planter)
    pod_door = world.model('FatesPodDoor', _pod_door)
    for side in (-1, 1):
        yaw = 0.0 if side < 0 else 180.0
        clear = lambda k: any(a < span(k)[1] and span(k)[0] < b and s == side for a, b, s in keep_clear)
        raised = [(x, y, z) for x, y, z in world.chart.raised
                  if x * side > 1.5 and abs(y - DECK_Y) < .3 and ribs[0] - 1 < z < stop and x * side < 6.7]
        standing = [(x, z) for x, y, z, still, _ in targets
                    if still and abs(y) < .5 and 4.4 < x * side < 6.9 and ribs[0] < z < stop]
        need = {bay(z) for _, _, z in raised} | {bay(z) for _, z in standing}
        built = set(need)
        for k in need:
            for n in (k - 1, k + 1):
                if 0 <= n < len(ribs) and span(n)[1] - span(n)[0] > 1.0 and not clear(n):
                    built.add(n)
        # Runners who start inside the ground storey: a doorway round each run.
        doors = []
        for x, z in sorted(world.spots, key=lambda s: s[1]):
            if 6.6 <= x * side <= 12.5 and any(span(k)[0] - 1.0 < z < span(k)[1] + 1.0 for k in built):
                if not doors or z - doors[-1] > .3:
                    doors.append(z)
        framed = [z for _, z in standing if all(abs(z - d) > DOOR + .7 for d in doors)]
        for k in sorted(built):
            z0, z1 = span(k)
            world.put(terrace_model(z1 - z0), 0, (z0 + z1) / 2, yaw=yaw)
            # The ground storey: lengths of two metres where nobody runs out, half metres round the doorways.
            zz = z0
            while zz < z1 - .01:
                clear_ = lambda a, b: all(b <= d - DOOR or a >= d + DOOR for d in doors)
                if zz + 4 * MODULE <= z1 + .01 and clear_(zz, zz + 4 * MODULE):
                    world.put(walls[4], 0, zz + 2 * MODULE, yaw=yaw)
                    zz += 4 * MODULE
                    continue
                if clear_(zz, zz + MODULE):
                    world.put(walls[1], 0, zz + MODULE / 2, yaw=yaw)
                zz += MODULE
        for d in doors:
            world.put(doorway, 0, d, yaw=yaw)
        # A tower closes each row of bays at both ends, unless a runner comes out there.
        for k in sorted(built):
            for edge, other in ((span(k)[0], k - 1), (span(k)[1], k + 1)):
                if other not in built and all(abs(edge - d) > DOOR + 1.2 for d in doors) and edge < stop - .5:
                    world.put(tower, 0, edge, yaw=yaw)
        # The droids: on the terrace with a portal behind. One standing further out over the lane takes the first
        # of these that hides nobody from the eye (checked as tools/check_sightlines.py looks): a rounded balcony
        # reaching from the terrace with a bubble-door behind him, the balcony alone, a narrow walkway, or a thin
        # platform hung from the wall top (the decks nearer the lane cross the eye's lines to the droids on the
        # terrace beyond them).
        for x, y, z in raised:
            if x * side >= LIP + .2:
                world.put(portal, 0, z, yaw=yaw)
                world.footing(x, y, z, 'FatesTerrace')
                carried.append((x, y, z))
                continue
            out = abs(x)
            reach = round(LIP + .05 - (out - .4), 2)
            box = lambda a, b, ylo, yhi, zlo, zhi: ((min(side * a, side * b), ylo, z + zlo), (max(side * a, side * b), yhi, z + zhi))
            disc = []
            for k in range(4):                                   # the half disc, as four bands across it
                a_, b_ = out - .4 + reach * k / 4, out - .4 + reach * (k + 1) / 4
                half = (max(0.0, reach ** 2 - (LIP + .05 - b_) ** 2)) ** .5
                disc.append(box(a_, b_, DECK_Y - .75 * (1 - (LIP + .05 - b_) / reach) - .05, DECK_Y, -half, half))
            gate_box = box(out - GATE_R - .15, out + GATE_R + .15, DECK_Y, DECK_Y + 2 * GATE_R + .3, .45, .55 + GATE_DEEP)
            zs = 1 if side < 0 else -1
            tongue_box = [box(out - .4, LIP + .05, DECK_Y - .6, DECK_Y, -.45, .65)]
            pod_box = [box(out - .4, out + .38, DECK_Y - .08, DECK_Y, -.4, .6)]
            options = (('balcony+gate', disc + [gate_box]), ('balcony', disc), ('tongue', tongue_box), ('pod', pod_box))
            scores = [(_hides(boxes, targets, skip=(x, y, z)), k) for k, (_, boxes) in enumerate(options)]
            pick = options[min(scores)[1]][0]
            if pick.startswith('balcony'):
                world.put(world.model(f'FatesBalcony{reach:g}', _balcony, reach), 0, z, yaw=yaw)
                if pick == 'balcony+gate':
                    world.put(gate, x, z + .5)
            elif pick == 'tongue':
                world.put(world.model(f'FatesTongue{reach:g}{"L" if side < 0 else "R"}', _tongue, reach, zs), 0, z, yaw=yaw)
            else:
                world.put(world.model(f'FatesHangingPod{out:g}{"L" if side < 0 else "R"}', _hanging_pod, out, zs), 0, z, yaw=yaw)
                # Its round door behind the droid, toward the lane and above the eye's lines past it, unless it
                # would hide somebody all the same.
                dx = x - side * .3
                w_, h_, d_ = POD_DOOR
                door_box = [((dx - w_ - .05, DECK_Y, z + .4), (dx + w_ + .05, DECK_Y + 2 * h_ + .2, z + .45 + d_))]
                if not _hides(door_box, targets, skip=(x, y, z)):
                    world.put(pod_door, dx, z + .45, y=DECK_Y)
            world.footing(x, y, z, 'Fates' + pick.split('+')[0].capitalize())
            carried.append((x, y, z))
        for z in framed:
            world.put(low_portal, 0, z, yaw=yaw)
        # Shell pilasters every two metres along the ground storey, clear of its doorways, its portals and of
        # anybody standing against it.
        close = [z for x, z in standing] + doors
        for k in sorted(built):
            zz = span(k)[0] + 1.0
            while zz < span(k)[1] - .5:
                if all(abs(zz - c) > 1.4 for c in close):
                    world.put(pilaster, 0, zz, yaw=yaw)
                if zz + 1.0 < span(k)[1] - .3 and all(abs(zz + 1.0 - c) > 1.3 for c in close):
                    world.put(window, 0, zz + 1.0, yaw=yaw)
                zz += 2.0
        # A droid standing on the floor a little way out from the wall, with nothing near him: a bowl of coral
        # beside him, toward the wall, unless it would hide anybody or stand where a runner runs.
        for x, y, z, still, _ in targets:
            # (The build may still nudge a droid by up to a metre from where the chart writes it: the bowl stands
            # two metres out from the written spot, which keeps it clear of him and within two metres of him.)
            lifted = any(abs(x - lx) < .5 and abs(z - lz) < 1.5 for _, lx, lz in getattr(world.chart, 'lifts', ()))
            if still and abs(y) < .5 and 2.9 <= x * side < 4.6 and ribs[0] < z < stop and not lifted:
                px, pz = x + side * 2.0, z + .7
                lo, hi = (min(px - .7, px + .7), 0.0, pz - .7), (max(px - .7, px + .7), 1.3, pz + .7)
                runs = [sz for sx, sz in world.spots if 4.0 <= sx * side <= 12.5 and abs(sz - pz) < 1.3]
                if not runs and not _hides([(lo, hi)], targets, skip=(x, y, z)):
                    world.put(planter, px, pz)
    return carried
