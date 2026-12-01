"""2. The sea city: a glass gallery on the floor of the sea between the city's domes.

The gallery is the lane and a strip either side, roofed by arched brass ribs every eight metres with the lines of
the glass between them. Outside: the sea floor, the city's domes lit from within, towers with lit bulbs on their
tops, kelp, coral, rocks, columns of bubbles and schools of fish. Droids come up through hatches in the gallery's
floor on lifts. In the hush a great fish drifts past the glass on the right; on the hit eight decibels up the sea
monster comes out of the dark and takes it. At the end a round dock hatch opens on the drop into the lava works.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .fates_palette import AWAY, FULL, SPEED, TINY

GALLERY = 8.6                       # half width of the gallery's floor
ARCH_X, ARCH_Y = 9.4, 9.6           # the ribs' inner line: half width at the floor and height over the lane
HATCH_R = 5.2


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
        world.side(reefs[index % 2], side, 10.2, z + 4.0)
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
        for k in range(5):
            b = root.child(f'{name}B{k}', at=(0, -1.0, 0))
            b.shape(p.pale).dome((0, 0, 0), (.16 + .05 * (k % 2), .16 + .05 * (k % 2), .16), sides=6, bands=2, sweep=180)
            rise = [('W', .01 + k * .55)] + [('T', (0, -1.0, 0), (.3 * sin(k), 10.5, .2 * cos(k)), 2.8)] * 7
            b.tween(name + 'Rises', rise)
        at = max(0.1, (z - 22.0) / SPEED)
        world.stage(root, name + 'Rises', at, side * (10.0 + (index % 3) * .8), z, wake=1.0, until=z / SPEED + 2)
        index += 1
        z += every


def lift(world, index, appears, x, z):
    """A droid comes up through a hatch in the floor: the hatch's ring, a lift that rises to the floor as it appears,
    a burst of bubbles behind it."""
    p = world.p
    world.put(world.model('FatesHatchRing', _hatch_ring), x, z)
    name = f'FatesLift{index}'
    root = Node(name)
    deck = root.child(name + 'Deck', at=(0, -1.5, 0))
    deck.shape(p.gold).lathe((0, -.2, 0), (0, 0, 0), ((0, .7), (1, .7)), sides=10)
    deck.shape(p.blue).lathe((0, -.26, 0), (0, -.2, 0), ((0, .72), (1, .72)), sides=10)
    deck.tween(name + 'Rises', [('T', (0, -1.5, 0), (0, -.03, 0), .45)])
    for k in range(4):
        b = root.child(f'{name}Bubble{k}', at=(0, -1.0, .9), scale=.001)
        b.shape(p.pale).dome((0, 0, 0), (.18, .18, .18), sides=6, bands=2, sweep=180)
        b.tween(name + 'Rises', [('W', .05 + k * .1), ('S', TINY, FULL, .05), ('T', ((k - 1.5) * .25, 0, .9), ((k - 1.5) * .4, 4.5, 1.2), 1.4),
                                 ('S', FULL, TINY, .1)])
    world.stage(root, name + 'Rises', appears - .45, x, z, wake=2.0, until=appears + 3)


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
    body = swim.child('FatesHuntFishBody', rot=euler(y=-8))
    great_fish(body, p)
    # In the prop's frame (placed where the player is at `enters`): ahead of the player at second s is 3 (s - enters).
    rel = lambda seconds, ahead: SPEED * (seconds - enters) + ahead
    # Ahead and to the right, inside the view: it comes up from behind and swims on ahead of the player.
    path = [(11.0, 3.0, rel(enters, -8.0)), (10.6, 4.6, rel(enters + 2.0, 10.0)), (10.6, 5.0, rel(bite - .2, 12.0))]
    swim.tween('FatesHuntGoes', [('T', AWAY, path[0], .01), ('T', path[0], path[1], 2.0), ('T', path[1], path[2], bite - .2 - enters - 2.0),
                                 ('T', path[2], (17.0, 2.5, rel(bite + .6, 15.0)), .8), ('T', (17.0, 2.5, rel(bite + .6, 15.0)), AWAY, .01)])
    body.tween('FatesHuntGoes', [('R', (0, -8, 0), (0, -2, 6), 1.8), ('R', (0, -2, 6), (0, -12, -4), 2.2), ('R', (0, -12, -4), (0, -6, 3), 1.9)] * 2)
    beast = root.child('FatesHuntMonster', at=AWAY)
    # Its head comes round toward the player: the open mouth faces the gallery as it closes on the fish.
    head = beast.child('FatesHuntMonsterHead', rot=euler(x=-8, y=-125), scale=1.5)
    jaw = monster(head, p)
    # It shadows the fish from below for two bars, deep and to the right, then comes up and takes it; with the fish
    # in its jaws it swims on beside the gallery, its long finned back passing, its eye on the player; a bar after
    # the bite something far larger rises out of the dark and closes on it.
    snap = bite + 4 * 60.0 / 147
    shadow0, shadow1 = (20.0, -6.0, rel(bite - 3.3, 16.0)), (21.0, -7.0, rel(bite - 1.2, 16.0))
    strike = (18.0, 5.6, rel(bite, 18.0))
    passing = (15.5, 4.0, rel(snap - .1, 17.0))
    beast.tween('FatesHuntGoes', [('W', bite - 3.3 - enters), ('T', AWAY, shadow0, .01), ('T', shadow0, shadow1, 2.1), ('T', shadow1, strike, 1.2),
                                  ('W', .4), ('T', strike, passing, snap - bite - .5), ('T', passing, AWAY, .01)])
    jaws = root.child('FatesHuntGiant', at=AWAY, scale=1.3)
    upper = giant(jaws, p)
    rise, shut = (18.0, -20.0, rel(snap - 1.0, 17.0)), (16.5, 5.0, rel(snap, 16.0))
    jaws.tween('FatesHuntGoes', [('W', snap - 1.0 - enters), ('T', AWAY, rise, .01), ('T', rise, shut, .95), ('W', .5),
                                 ('T', shut, (24.0, -26.0, rel(snap + 3.0, 22.0)), 2.5), ('T', (24.0, -26.0, rel(snap + 3.0, 22.0)), AWAY, .01)])
    upper.tween('FatesHuntGoes', [('W', snap - .3 - enters), ('R', (0, 0, -50), (0, 0, 0), .3)])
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
        leaf.tween(name + 'Opens', [('T', (0, 0, 0), (side * HATCH_R * 2.2, 0, 0), seconds)])
    world.stage(root, name + 'Opens', opens, 0, z, wake=8.0, until=z / SPEED + 2)


def view_sub(modkit=True):
    from .fates_palette import Palette
    root = Node('FatesSubView')
    sub_hull(root, Palette(modkit))
    return root
