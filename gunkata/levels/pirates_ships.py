"""The black ship: a three-masted ship with a black hull and black sails in tatters, and what it does.

The outline, from the reference (the ship of the cursed crew in the films): a long low black hull with a high
stern castle and a lower forecastle, one row of gun ports down each side lit from within, a stern gallery of lit
windows with three great lanterns over it, a long bowsprit with a figurehead under it (a woman holding out a bird),
three masts square-rigged (the main tallest, the mizzen shortest with a fore-and-aft sail behind it), each yard
hung with a black sail torn into strips and holes, jibs from the foremast to the bowsprit, shrouds down to the
hull, and the black flag at the main.

Modelled bow toward +z, port side toward -x, the waterline at y = 0, the hull 43 m long, the main truck 32 m over
the water. Everything here is our own geometry.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .pirates_palette import AWAY, FULL, SPEED, TINY

LENGTH = 43.0
# (z, half beam at its widest, height of the rail): the sheer line rises to the stern castle and the forecastle.
STATIONS = ((-21.6, 4.3, 9.6), (-21.0, 5.2, 9.5), (-18.0, 5.7, 9.1), (-14.0, 5.5, 8.6), (-10.5, 5.8, 8.2), (-9.5, 5.9, 5.6), (-2.0, 6.0, 5.2),
            (6.0, 6.0, 5.3), (11.0, 5.6, 5.6), (12.5, 5.3, 6.8), (16.5, 4.2, 7.0), (19.5, 2.6, 7.3), (21.8, .5, 7.6))
KEEL = -2.2
MASTS = ((-12.5, 22.0, ()), (0.0, 32.0, (15.0, 12.0, 8.5)), (11.5, 28.0, (13.5, 10.5, 7.5)))   # (z, height over the water, yards): the mizzen carries a lateen
PORTS = [(-8.0 + 2.1 * k) for k in range(10)]          # the gun ports along each side, z
PORT_Y = 3.4


def _ring(z, half, rail):
    """A cross-section of the hull: round in the bilge, widest a little above the water, the topsides falling in."""
    points = [(0.0, KEEL), (half * .55, KEEL + .5), (half * .9, .6), (half, 2.4), (half * .95, rail * .7), (half * .86, rail)]
    right = [(x, y, z) for x, y in points]
    left = [(-x, y, z) for x, y in reversed(points[1:])]
    return right + left


def hull(node, p):
    black, iron, flame, wood, bone, gold = (node.shape(m) for m in (p.black, p.iron, p.flame, p.wood, p.bone, p.gold))
    black.hull([_ring(z, half, rail) for z, half, rail in STATIONS])
    # The decks, a little below each rail: the quarterdeck, the waist, the forecastle.
    for z0, z1, y, half in ((-20.0, -10.0, 7.8, 4.4), (-10.0, 11.5, 4.3, 5.0), (11.5, 18.5, 5.8, 3.8)):
        wood.box((0, y, (z0 + z1) / 2), (half * 2, .2, z1 - z0))
    # The wale and the row of gun ports, lit from within, on both sides.
    for sign in (-1, 1):
        iron.box((sign * 6.02, PORT_Y - .55, 1.0), (.06, .18, 22.0))
        iron.box((sign * 6.0, PORT_Y + .55, 1.0), (.06, .14, 22.0))
        for z in PORTS:
            flame.box((sign * 6.03, PORT_Y, z), (.04, .55, .62))
            black.box((sign * 6.08, PORT_Y + .42, z - .05), (.05, .1, .75))             # the lid, raised
            iron.tube((sign * 5.9, PORT_Y, z), (sign * 6.7, PORT_Y, z), .13, .11, sides=5)   # a gun's muzzle out of it
        for z in (-17.0, -14.5):                                                         # lit windows of the great cabin's sides
            flame.box((sign * 4.95, 7.0, z), (.04, .7, .9))
    # The stern: the great rounded stern castle of the reference, a gallery of tall arched windows running round its
    # back and its quarters, a bronze band of carving over them, a balcony, and three great lanterns on posts.
    stern = STATIONS[0][0]
    for k in range(7):                                                                  # arched windows across the back
        x = -3.0 + k * 1.0
        flame.box((x, 6.6, stern - .02), (.6, 1.1, .04))
        black.box((x + .5, 6.7, stern - .05), (.14, 1.4, .06))                         # the mullions between them
        flame.box((x, 4.9, stern + .25), (.5, .5, .04))
    for sign in (-1, 1):                                                                # and round the quarters
        for k, z in enumerate((-20.4, -19.2, -18.0, -16.6)):
            flame.box((sign * 5.62, 6.6, z), (.04, 1.1, .7))
            black.box((sign * 5.66, 6.7, z + .5), (.06, 1.4, .14))
        gold.box((sign * 5.55, 7.6, -18.6), (.08, .35, 6.0))
    iron.box((0, 5.8, stern - .55), (7.0, .12, 1.1))                                    # the stern walk
    for k in range(11):
        iron.box((-3.4 + k * .68, 6.2, stern - 1.05), (.06, .8, .06))
    gold.box((0, 7.6, stern - .05), (7.4, .45, .12))                                    # the band of carving
    gold.box((0, 8.9, stern - .05), (5.6, .7, .12), taper=(.7, 1))
    for x, y in ((-3.0, 11.4), (0.0, 12.0), (3.0, 11.4)):                               # three great lanterns on posts
        iron.tube((x, 9.4, stern + .6), (x, y - .9, stern + .2), .09, sides=5)
        iron.lathe((x, y - 1.0, stern + .2), (x, y - .8, stern + .2), ((0, .5), (1, .55)), sides=6)
        flame.lathe((x, y - .8, stern + .2), (x, y + .6, stern + .2), ((0, .42), (.5, .55), (1, .4)), sides=6)
        for k in range(6):
            u = radians(k * 60)
            iron.tube((x + cos(u) * .55, y - .8, stern + .2 + sin(u) * .55), (x + cos(u) * .45, y + .6, stern + .2 + sin(u) * .45), .04, sides=3)
        black.lathe((x, y + .6, stern + .2), (x, y + 1.2, stern + .2), ((0, .55), (.6, .3), (1, .05)), sides=6)
    # The bowsprit and the figurehead under it.
    bow = (0, 7.0, STATIONS[-1][0] - .4)
    wood.tube(bow, (0, 11.2, 33.0), .35, .18, sides=6)
    figure = (0, 4.6, 21.6)
    bone.tube((0, 3.2, 21.2), (0, 6.0, 22.4), .32, .22, sides=6)                       # her body, leaning out from the stem
    bone.dome((0, 6.25, 22.55), (.24, .3, .26), sides=6, bands=2, sweep=180)          # her head
    for sign in (-1, 1):
        bone.tube((0, 5.6, 22.2), (sign * .7, 6.3, 23.2), .09, .07, sides=4)          # arms held out and up
    bone.dome((0, 6.6, 23.5), (.25, .14, .3), sides=5, bands=2, sweep=180)            # the bird in her hands, wings spread
    bone.plate([(-.8, 6.75, 23.4), (0, 6.6, 23.6), (.8, 6.75, 23.4), (0, 6.65, 23.2)], .04)
    # Lanterns at the waist and a lit capstan on deck, so the hull reads at night.
    for z in (-6.0, 4.0):
        for sign in (-1, 1):
            flame.box((sign * 5.0, 6.0, z), (.25, .35, .25))


def _sail(shape, x0, x1, top, height, z, belly, seed, holes=True):
    """A square sail hanging from a yard, torn: vertical strips whose lower ends are ragged, two torn open in holes.
    It bellies forward (+z) in the middle."""
    strips = 8
    tears = (.0, .18, .05, .32, .1, .4, .02, .22, .15, .3)
    gaps = {(seed + 2) % strips, (seed + 5) % strips} if holes else set()
    for k in range(strips):
        a, b = x0 + (x1 - x0) * k / strips, x0 + (x1 - x0) * (k + 1) / strips
        short = tears[(k + seed) % len(tears)] * height
        mid = top - height * .5
        bend = belly * sin(pi * (k + .5) / strips)
        if k in gaps:                                                                    # a hole torn through the middle
            shape.plate([(a, top, z), (b, top, z), (b, mid + .4, z + bend), (a, mid + .4, z + bend)], .05)
            shape.plate([(a, mid - 1.1, z + bend), (b, mid - 1.1, z + bend), (b, top - height + short, z + belly * .3), (a, top - height + short * .6, z + belly * .3)], .05)
        else:
            shape.plate([(a, top, z), (b, top, z), (b, mid, z + bend), (a, mid, z + bend)], .05)
            shape.plate([(a, mid, z + bend), (b, mid, z + bend), (b, top - height + short, z + belly * .3), (a, top - height + short * .7, z + belly * .3)], .05)


def rig(node, p, sail=None, holes=True, brace=35.0):
    """Masts, tops, yards, sails, the jibs, the spanker, shrouds and the flag. `sail` is the sails' material."""
    wood, black, iron, bone = node.shape(p.wood), node.shape(p.black), node.shape(p.iron), node.shape(p.bone)
    canvas = node.shape(sail or p.black)
    for index, (z, high, yards) in enumerate(MASTS):
        foot = 4.2 if -10 < z < 11 else 7.8
        black.tube((0, foot, z), (0, high, z), .5, .18, sides=6)
        for k, top in enumerate((.42, .7)):
            y = foot + (high - foot) * top
            wood.box((0, y, z), (2.6 - k * .8, .16, 2.0 - k * .6))                     # the tops
        # The yards are braced round 35 degrees, as on a ship sailing with the wind on her quarter: from the side
        # the sails show their faces, not their edges.
        braced = node.child(f'{node.name}Yards{index}', at=(0, 0, z), rot=euler(y=brace))
        yard_iron, yard_canvas = braced.shape(p.iron), braced.shape(sail or p.black)
        for k, span in enumerate(yards):
            y = high - 2.0 - k * 6.4
            yard_iron.tube((-span / 2, y, .3), (span / 2, y, .3), .14, .08, sides=5)
            _sail(yard_canvas, -span / 2 + .2, span / 2 - .2, y - .1, 5.6, .5, 1.2, index * 3 + k, holes)
        # Shrouds: from the hull's sides at the mast down to the lower top, four each side.
        top_y = foot + (high - foot) * .42
        for sign in (-1, 1):
            for dz in (-1.2, -.4, .4, 1.2):
                black.tube((sign * 5.4, foot + 1.0, z + dz - 1.0), (sign * 1.2, top_y, z), .04, sides=3)
            for k in range(1, 7):                                                        # the ratlines' rungs
                f = k / 7
                black.tube((sign * (5.4 - 4.2 * f), foot + 1.0 + (top_y - foot - 1.0) * f, z - 2.2 * (1 - f)), (sign * (5.4 - 4.2 * f), foot + 1.0 + (top_y - foot - 1.0) * f, z + .2 * (1 - f)), .025, sides=3)
    # The mizzen's lateen: one long yard slung slanting across the mast, low forward, high aft, and under it a
    # triangle of torn black sail.
    z, high, _ = MASTS[0]
    fore, aft = (0, 10.5, z + 6.5), (0, 23.0, z - 9.0)
    black.tube(fore, aft, .16, .08, sides=5)
    for k in range(6):
        f0, f1 = k / 6, (k + 1) / 6
        a = tuple(fore[i] + (aft[i] - fore[i]) * f0 for i in range(3))
        b = tuple(fore[i] + (aft[i] - fore[i]) * f1 for i in range(3))
        foot = 10.2 + (.0, 1.5, .4, 2.2, .7, 3.0)[k]
        canvas.plate([a, b, (0, max(foot, b[1] - 9.0), b[2] + .3), (0, max(foot, a[1] - 9.0), a[2] + .3)], .05)
    # Jibs: from the foremast down to the bowsprit, three triangles, ragged.
    fz, fhigh, _ = MASTS[2]
    for k, (up, out) in enumerate(((fhigh - 3, 27.5), (fhigh - 9, 31.0), (fhigh - 15, 24.5))):
        tip = (0, 7.0 + (out - 21.4) * .4, out)
        canvas.plate([(0, up, fz + 1.0), tip, (0, tip[1] - 1.2 - k * .6, tip[2] - 4.0 - k)], .05)
        iron.tube((0, up, fz + .8), tip, .03, sides=3)
    # Stays fore and aft between the mast heads.
    mizzen, main, fore = (m[:2] for m in MASTS)
    iron.tube((0, mizzen[1], mizzen[0]), (0, main[1] - 8, main[0]), .04, sides=3)
    iron.tube((0, main[1], main[0]), (0, fore[1] - 6, fore[0]), .04, sides=3)
    # The black flag at the main truck: a skull and crossed bones.
    z, high, _ = MASTS[1]
    black.plate([(0, high + .6, z), (0, high + .6, z - 3.2), (0, high - 1.4, z - 3.6), (0, high - 1.4, z)], .05)
    bone.dome((.06, high - .25, z - 1.6), (.02, .4, .4), sides=6, bands=2, sweep=180)
    for turn in (-35, 35):
        bone.box((0, 0, 0), (.04, .12, 1.4), rot=euler(x=turn), at=(.06, high - .85, z - 1.6))


def black_ship(node, p, holes=True):
    """The whole ship, bow toward +z."""
    hull(node, p)
    rig(node, p, holes=holes)
    return node


def view_black_ship(modkit=True):
    from .pirates_palette import Palette
    root = Node('PiratesBlackShipView')
    black_ship(root, Palette(modkit))
    return root


# ---------------------------------------------------------------- what it does
def gun_mouths(side):
    """(x, y, z) of each gun's mouth on one side of the ship, in its own frame."""
    return [(side * 6.8, PORT_Y, z) for z in PORTS]


def flash(node, p, size=1.0, low=False):
    """A cannon's flash and smoke: a white-hot ball with flame thrown out ahead, a ring of smoke round it. `low`:
    fewer sides, for a flash copied once per volley."""
    a, b, c = (5, 4, 5) if low else (7, 6, 7)
    node.shape(p.flame).dome((0, 0, 0), (.7 * size, .7 * size, .7 * size), sides=a, bands=2 if low else 3, sweep=180)
    node.shape(p.fire).lathe((0, 0, 0), (size * 2.4, 0, 0), ((0, .55 * size), (.5, .7 * size), (1, .05)), sides=b)
    node.shape(p.bone).lathe((size * .5, 0, 0), (size * 1.2, 0, 0), ((0, 1.0 * size), (.5, 1.2 * size), (1, .7 * size)), sides=c)


def broadside(parent, p, name, side, volleys, gap=.07, size=1.0, world=None, start=0.0):
    """Fire the guns of one side on each of `volleys` (seconds after the signal `name`): a rolling broadside, one
    gun after another from bow to stern, each a flash that blooms and goes, then smoke that hangs a moment.

    With `world` (and `start`, the song second the signal fires), each gun's flash in each volley is a node of its
    own fired by its own event at its own second, a short script with no wait (docs/worlds.md, "Set pieces must
    survive a restart"): a flat list of sibling nodes under the ship, nothing nested."""
    if world is not None:
        mouths = gun_mouths(side)[::-1]
        for volley, at in enumerate(volleys):
            for index, (x, y, z) in enumerate(mouths):
                if index % 2:                       # every other gun of the ten: half the nodes and events
                    continue
                f = parent.child(f'{name}V{volley}Gun{index}', at=(x, y, z), rot=euler(y=0 if side > 0 else 180), scale=.001)
                flash(f, p, size, low=True)
                signal = f'{name}V{volley}Gun{index}Fires'
                f.tween(signal, [('S', TINY, FULL, .06), ('S', FULL, (1.4, 1.4, 1.4), .35), ('S', (1.4, 1.4, 1.4), TINY, .25)])
                world.events.append((round(start + at + index * gap, 4), signal))
        return
    for index, (x, y, z) in enumerate(gun_mouths(side)[::-1]):
        f = parent.child(f'{name}Gun{index}', at=(x, y, z), rot=euler(y=0 if side > 0 else 180), scale=.001)
        flash(f, p, size)
        steps, clock = [], 0.0
        for at in volleys:
            go = at + index * gap
            steps += [('W', max(.01, go - clock)), ('S', TINY, FULL, .06), ('S', FULL, (1.4, 1.4, 1.4), .35), ('S', (1.4, 1.4, 1.4), TINY, .25)]
            clock = go + .66
        f.tween(name, steps)


def ball_arc(world, name, at, start, end, seconds=1.1, rise=6.0):
    """A cannonball from `start` to `end` (world x, y, z), leaving at `at`: up, then down onto its mark, glowing hot,
    with a short trail of sparks."""
    p = world.p
    root = Node(name)
    ball = root.child(name + 'Ball', at=AWAY)
    ball.shape(p.flame).dome((0, 0, 0), (.32, .32, .32), sides=6, bands=3, sweep=180)
    ball.shape(p.fire).tube((0, 0, 0), (0, 0, -1.4), .22, .02, sides=4)
    mid = tuple((a + b) / 2 for a, b in zip(start, end))
    mid = (mid[0], max(start[1], end[1]) + rise, mid[2])
    rel = lambda q: (q[0], q[1], q[2] - start[2])
    s, m, e = rel(start), rel(mid), rel(end)
    ball.tween(name + 'Flies', [('T', AWAY, s, .01), ('T', s, m, seconds * .5), ('T', m, e, seconds * .5), ('T', e, AWAY, .01)])
    world.stage(root, name + 'Flies', at, 0, start[2], wake=2.0, until=at + seconds + 1)
