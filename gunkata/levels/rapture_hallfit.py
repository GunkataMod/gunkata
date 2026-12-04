"""Architecture of the level `rapture` that enemies stand on and come out of: the welcome hall, the arcade and its glass tunnel, the theatre, the guardian's promenade and the flood tunnel, the founder's office.

Raised enemies stand on built decks registered with World.deck (rapture_places.pads then puts no pad under them);
floor enemies step out of cover (doorways, counters, machines, luggage) or run out of real doorways in the walls.

The source (the sunken city's Welcome Center and Kashmir restaurant, its shopping promenades, Fort Frolic's theatre,
the founder's office) is built of two-storey halls: an upper gallery along the walls on deco brackets and chevroned
columns, bow balconies, bridges between the galleries, theatre boxes, grand stairs. Here:

- the welcome hall: a gallery along both walls at 4 m, a stepped balcony out from it wherever somebody stands up
  there (doors onto the gallery behind each), a bridge across the far end under the neon of welcome, the ticket
  counter and the reception desk, luggage, doorways in the walls; in its middle the restaurant's lounge, booths behind
  low screens either side of an aisle, the aisle the guards of bars 45-48 run down;
- the arcade: potted palms at the shop doors the citizens step out of, a vending machine to hide behind;
- the theatre: deep velvet boxes, two landing bridges from the grand stairs across the foyer;
- the promenade: a gallery along the left with balconies, a balcony hung over the guardian's doorway on the right,
  doorways for every runner, crates; the flood tunnel's gatehouse with a gallery on its face (the guards of bars
  80-84 come at the player through its arch), a platform and a catwalk in the glass tunnel;
- the office: an entrance arch, an observation balcony in front of the sea window reached by a stair, a gallery
  across the end over the door, cabinets to step out from behind.

Sight lines (docs/charting.md, "Platforms hide people"): from the player's eye (1.65 m) the rays to a figure 4 m up
cross the deck's height (3.7-4.0 m) between 51 % and 69 % of the way, so no deck reaches into that stretch in front
of anybody standing up: the galleries keep to the walls (their edge at 7.3 m) and each balcony reaches out only round
its own figure.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler, yaw_to
from . import rapture_crowd as C, rapture_interiors as I, rapture_models as M
from .rapture_palette import AWAY
from .rapture_places import HALL
from .rapture_world import OFFICE_HALF, _arch_wall

FACE = HALL + .3                    # the halls' wall face (hall bays stand 0.3 m outside HALL)
EDGE = FACE - 1.6                   # the galleries' lane edge
Y = 4.0                             # the top of every deck
THICK = .3


# ---------------------------------------------------------------- small helpers
def _b(shape, x0, x1, y0, y1, z0, z1, **more):
    shape.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), **more)


def _chevrons(shape, x, y, z, half, face=-1, axis='z', count=3, gap=.22):
    """A stack of lit chevrons on a face (axis 'z': the face looks along -z; 'x': along +-x)."""
    for k in range(count):
        for sign in (-1, 1):
            if axis == 'z':
                shape.box((0, 0, 0), (half * 1.05, .05, .012), rot=euler(z=sign * 32), at=(x + sign * half * .42, y + k * gap, z))
            else:
                shape.box((0, 0, 0), (.012, .05, half * 1.05), rot=euler(x=-sign * 32), at=(x, y + k * gap, z + sign * half * .42))


def _decks(node, p, rects, y=Y, thick=THICK, top=None):
    """Walkable slabs (x0, x1, z0, z1): cream plaster on a teal coffer, a brass fascia round every edge, a lit strip
    under the edge nearest the lane and under the front. Nothing stands on the edge: it is open (a rail hides the feet
    from below)."""
    slab, brass, teal, glow = node.shape(top or p.bone), node.shape(p.brass), node.shape(p.teal), node.shape(p.amber)
    for x0, x1, z0, z1 in rects:
        _b(slab, x0, x1, y - thick, y, z0, z1)
        _b(teal, x0 + .12, x1 - .12, y - thick - .06, y - thick, z0 + .12, z1 - .12)
        _b(brass, x0 - .03, x0, y - .24, y + .02, z0, z1)
        _b(brass, x1, x1 + .03, y - .24, y + .02, z0, z1)
        _b(brass, x0 - .03, x1 + .03, y - .24, y + .02, z0 - .03, z0)
        _b(brass, x0 - .03, x1 + .03, y - .24, y + .02, z1, z1 + .03)
        inner = x0 if abs(x0) < abs(x1) else x1
        _b(glow, inner - .04, inner + .04, y - thick - .1, y - thick - .06, z0 + .15, z1 - .15)
        _b(glow, x0 + .15, x1 - .15, y - thick - .1, y - thick - .06, z0 + .1, z0 + .18)


def _corbels(node, p, x, side, z0, z1, every=2.0, skip=()):
    """Stepped brass brackets under a gallery, against the wall at `x` (side -1: the left wall)."""
    brass = node.shape(p.brass)
    z = z0 + every / 2
    while z < z1:
        if all(abs(z - s) > .8 for s in skip):
            for k in range(3):
                w = .9 - k * .25
                _b(brass, *sorted((x, x - side * w)), Y - THICK - .3 - k * .35, Y - THICK - k * .35, z - .12, z + .12)
        z += every


def column(node, p, high=Y - THICK, wide=.5):
    """A chevroned deco column under a balcony: teal shaft, fluted, brass base and a capital stepping out under the
    deck, three lit chevrons on the faces the player sees."""
    teal, brass, glow, black = node.shape(p.teal), node.shape(p.brass), node.shape(p.amber), node.shape(p.black)
    h = wide / 2
    _b(brass, -h - .1, h + .1, 0, .35, -h - .1, h + .1)
    teal.box((0, high / 2, 0), (wide, high, wide))
    for d in (-h * .5, 0, h * .5):
        black.box((d, high / 2, -h - .005), (.03, high - 1.2, .01))
        for sx in (-1, 1):
            black.box((sx * (h + .005), high / 2, d), (.01, high - 1.2, .03))
    _b(brass, -h - .08, h + .08, high - .55, high - .3, -h - .08, h + .08)
    _b(brass, -h - .2, h + .2, high - .3, high, -h - .2, h + .2)
    _chevrons(glow, 0, high * .55, -h - .012, h)
    for sx in (-1, 1):
        _chevrons(glow, sx * (h + .012), high * .55, 0, h, axis='x')


def pier(node, p, wide=.9, deep=.9, high=Y - THICK):
    """A heavier pier under a bridge: teal with brass bands, a lit stripe up its face, a stepped capital."""
    teal, brass, glow = node.shape(p.teal), node.shape(p.brass), node.shape(p.amber)
    _b(teal, -wide / 2, wide / 2, 0, high, -deep / 2, deep / 2)
    for y in (.25, high - .45):
        _b(brass, -wide / 2 - .03, wide / 2 + .03, y - .2, y + .2, -deep / 2 - .03, deep / 2 + .03)
    _b(glow, -.06, .06, .6, high - .8, -deep / 2 - .02, -deep / 2)
    _b(brass, -wide / 2 - .15, wide / 2 + .15, high - .2, high, -deep / 2 - .15, deep / 2 + .15)


def _put_column(world, x, z, name='RaptureHFColumn'):
    world.put(world.model(name, column), x, z)


def build_decks(world, rects, top='bone', longest=8.0):
    """Each walkable slab as models of its own, at most `longest` metres along the lane and placed at their own
    middle (a model is drawn only within a few slices of where it is placed), corbels under any that meet a hall
    wall; every slab registered with World.deck."""
    for x0, x1, z0, z1 in rects:
        world.deck(x0, x1, z0, z1)
        pieces = max(1, int(-(-(z1 - z0) // longest)))
        step = (z1 - z0) / pieces
        for k in range(pieces):
            a, b = z0 + k * step, z0 + (k + 1) * step
            mid = (a + b) / 2
            wall = -1 if x0 <= -FACE + .01 else 1 if x1 >= FACE - .01 else 0
            w, d = round(x1 - x0, 2), round(b - a, 2)
            name = f'RaptureHFDeck{top}{x0:.2f}_{w}_{d}_{wall}'

            def fill(node, p, x0=x0, x1=x1, d=d, wall=wall):
                _decks(node, p, [(x0, x1, -d / 2, d / 2)], top=getattr(p, top))
                if wall and d > 2.5:
                    _corbels(node, p, wall * FACE, wall, -d / 2, d / 2)
            world.put(world.model(name, fill), 0, mid)


def urn(node, p):
    """A brass urn with a palm on a square plinth, standing on a balcony behind its figure."""
    node.shape(p.teal).box((0, .25, 0), (1.0, .5, 1.0))
    node.shape(p.brass).box((0, .52, 0), (1.06, .06, 1.06))
    palm(node.child(node.name + 'Palm', at=(0, .55, 0), scale=.8), p)


def _urn(world, x, z, y=Y):
    world.put(world.model('RaptureHFUrn', urn), x, z, y=y)


# ---------------------------------------------------------------- entrances (as rapture_stage.steps_out, at any height)
def enters(world, index, appears, x, z, legs, y=0.0, kind='thug', speed=3.2, least=.6):
    """A citizen walks from cover along `legs` ((x, z) points in the world, the last its spot) and becomes the
    enemy there on its second. It rests far under the floor and goes back there, so a replay starts clean."""
    name = f'RaptureHFEnter{index}'
    points = [(lx - x, 0.0, lz - z) for lx, lz in legs]
    if points[-1] != (0.0, 0.0, 0.0):
        points.append((0.0, 0.0, 0.0))
    lengths = [max(.05, ((b[0] - a[0]) ** 2 + (b[2] - a[2]) ** 2) ** .5) for a, b in zip(points, points[1:])]
    seconds = max(least, sum(lengths) / speed)
    times = [seconds * length / sum(lengths) for length in lengths]
    root = Node(name)
    walk = root.child(name + 'Walk', at=AWAY)
    dx, dz = -points[-2][0], -points[-2][2]
    body = walk.child(name + 'Body', rot=euler(y=yaw_to(dx, dz) if abs(dx) + abs(dz) > .01 else 180))
    C.splicer(body, world.p, kind)
    steps = [('T', AWAY, points[0], .01)] + [('T', a, b, s) for a, b, s in zip(points, points[1:], times)]
    steps += [('T', (0.0, 0.0, 0.0), AWAY, .01)]
    walk.tween(name + 'Goes', steps)
    world.stage(root, name + 'Goes', appears - seconds - .02, x, z, wake=3.0, until=appears + 2, y=y)


# ---------------------------------------------------------------- furniture and fittings
def ticket_counter(node, p, long=4.0):
    """The ticket counter (lane face at x 0, body toward -x): a teal and brass deco counter 1.2 m high, a brass grille
    of ticket windows over it, a lit board above."""
    teal, brass, glow, black, wood = (node.shape(m) for m in (p.teal, p.brass, p.amber, p.black, p.wood))
    h = long / 2
    _b(teal, -1.0, 0, 0, 1.15, -h, h)
    _b(brass, -1.05, .05, 1.15, 1.25, -h - .05, h + .05)
    _b(brass, -.02, .01, .1, .3, -h, h)
    for k in range(5):
        z = -h + .4 + k * (long - .8) / 4
        _b(glow, .0, .012, .45, .95, z - .05, z + .05)
    for k in range(4):                                                        # the windows' grille
        z = -h + .5 + k * (long - 1.0) / 3
        _b(brass, -.6, -.55, 1.25, 2.4, z - .04, z + .04)
        for j in range(5):
            _b(brass, -.59, -.57, 1.35 + j * .2, 1.37 + j * .2, z, z + (long - 1.0) / 3 if k < 3 else z)
    _b(black, -.65, -.5, 2.4, 2.9, -h + .3, h - .3)
    for k in range(6):
        _b(glow, -.5, -.48, 2.55, 2.75, -h + .6 + k * (long - 1.2) / 5 - .15, -h + .6 + k * (long - 1.2) / 5 + .15)
    _b(wood, -.3, -.1, 1.25, 1.27, -.5, .5)


def reception(node, p):
    """The reception desk (lane face at x 0): a curved deco desk in wood with brass bands, a bell, a ledger, a lamp."""
    wood, brass, glow, bone = node.shape(p.wood), node.shape(p.brass), node.shape(p.amber), node.shape(p.bone)
    for k in range(7):                                                         # the curve, in seven facets
        a0, a1 = radians(-60 + k * 120 / 7), radians(-60 + (k + 1) * 120 / 7)
        za, zb = 2.2 * sin(a0), 2.2 * sin(a1)
        xa, xb = -.9 + .9 * cos(a0), -.9 + .9 * cos(a1)
        wood.box((0, 0, 0), (.7, 1.1, abs(zb - za) + .05), rot=euler(y=-((a0 + a1) / 2) * 180 / pi * .6),
                 at=((xa + xb) / 2 - .35, .55, (za + zb) / 2))
        brass.box((0, 0, 0), (.78, .08, abs(zb - za) + .06), rot=euler(y=-((a0 + a1) / 2) * 180 / pi * .6),
                  at=((xa + xb) / 2 - .35, 1.12, (za + zb) / 2))
    brass.dome((-.3, 1.16, .6), (.1, .08, .1), sides=6, bands=2, sweep=180)
    _b(bone, -.6, -.3, 1.16, 1.19, -.6, -.1)
    brass.tube((-.5, 1.16, -1.2), (-.5, 1.6, -1.2), .03, sides=4)
    node.shape(p.green).box((-.5, 1.65, -1.2), (.25, .12, .45), taper=(.6, .9))
    _b(glow, -.6, -.4, 1.58, 1.6, -1.4, -1.0)


def luggage(node, p):
    """A heap of luggage left in the hall: two steamer trunks, suitcases on them, a hat box, a brass trolley."""
    wood, brass, red, bone, black = (node.shape(m) for m in (p.wood, p.brass, p.red, p.bone, p.black))
    _b(wood, -.6, .6, 0, .7, -.9, .1)
    _b(red, -.5, .5, 0, .6, .15, .9)
    for z in (-.7, -.1):
        _b(brass, -.62, .62, .1, .16, z - .03, z + .03)
    _b(bone, -.45, .35, .7, 1.0, -.8, -.05)
    _b(black, -.4, .5, .6, .85, .2, .85)
    brass.box((0, 1.05, -.42), (.3, .06, .1))
    node.shape(p.teal).lathe((.1, .85, .5), (.1, 1.3, .5), ((0, .22), (1, .22)), sides=8)
    brass.tube((.6, 0, -.95), (.6, 1.4, -.95), .03, sides=4)
    brass.tube((-.6, 0, -.95), (-.6, 1.4, -.95), .03, sides=4)
    brass.tube((-.6, 1.4, -.95), (.6, 1.4, -.95), .03, sides=4)


def crates(node, p):
    """Crates of the fisheries stacked by a doorway: three wooden crates, stencilled, a coil of rope."""
    wood, black, brass = node.shape(p.wood), node.shape(p.black), node.shape(p.brass)
    for x0, x1, y0, y1, z0, z1 in ((-.6, .6, 0, .8, -.6, .2), (-.55, .45, 0, .7, .25, .9), (-.45, .45, .8, 1.45, -.5, .15)):
        _b(wood, x0, x1, y0, y1, z0, z1)
        _b(black, x1, x1 + .01, (y0 + y1) / 2 - .1, (y0 + y1) / 2 + .1, z0 + .15, z1 - .15)
    M.ring(brass, (.2, .74, .55), 'y', .25, .1, .1, sides=8, hollow=True)


def palm(node, p):
    """A potted palm by a shop door: a brass urn, a trunk, fronds."""
    node.shape(p.brass).lathe((0, 0, 0), (0, 1.0, 0), ((0, .22), (.3, .34), (.8, .36), (1, .3)), sides=8)
    node.shape(p.wood).tube((0, 1.0, 0), (.05, 1.8, 0), .06, .04, sides=5)
    for k in range(6):
        a = 2 * pi * k / 6
        node.shape(p.green).tube((.05, 1.8, 0), (.05 + cos(a) * .7, 1.45, sin(a) * .7), .1, .02, sides=3, squash=.3)


def screen(node, p, long=4.0):
    """A low deco screen of the restaurant's lounge along the aisle (lane face at x 0): teal panels with brass
    chevrons, a brass cap rail, 1.25 m high, a lamp standard at its end with a frosted shade."""
    teal, brass, glow, pale = node.shape(p.teal), node.shape(p.brass), node.shape(p.amber), node.shape(p.pale)
    h = long / 2
    _b(teal, -.3, 0, 0, 1.2, -h, h)
    _b(brass, -.34, .04, 1.2, 1.27, -h, h)
    _b(brass, -.02, .01, 0, .15, -h, h)
    for k in range(int(long)):
        z = -h + .5 + k
        for sign in (-1, 1):
            glow.box((0, 0, 0), (.012, .05, .36), rot=euler(x=-sign * 32), at=(.006, .7, z + sign * .14))
    brass.tube((-.15, 1.27, h - .15), (-.15, 2.1, h - .15), .03, sides=4)
    pale.dome((-.15, 2.1, h - .15), (.16, .22, .16), sides=6, bands=2, sweep=180)


def booth(node, p):
    """A restaurant booth behind the screen (centred, along x): two red banquettes facing over a table with a white
    cloth, a brass lamp on it."""
    red, brass, white, wood = node.shape(p.red), node.shape(p.brass), node.shape(p.white), node.shape(p.wood)
    for sz in (-1, 1):
        _b(red, -1.4, 1.4, 0, .45, *sorted((sz * 1.0, sz * 1.5)))
        _b(red, -1.4, 1.4, .45, 1.3, sz * 1.5 - .12, sz * 1.5 + .12)
        _b(brass, -1.42, 1.42, 1.3, 1.36, sz * 1.5 - .14, sz * 1.5 + .14)
    _b(white, -1.1, 1.1, .72, .78, -.55, .55)
    brass.tube((0, 0, 0), (0, .72, 0), .06, sides=5)
    brass.tube((.3, .78, 0), (.3, 1.1, 0), .02, sides=3)
    node.shape(p.amber).dome((.3, 1.1, 0), (.1, .12, .1), sides=6, bands=2, sweep=180)


def bust_on_plinth(node, p):
    """The founder's bust on a small marble plinth behind the reception desk."""
    node.shape(p.black).box((0, .55, 0), (.9, 1.1, .9), taper=(.9, .9))
    node.shape(p.brass).box((0, 1.12, 0), (1.0, .06, 1.0))
    M.founder_bust(node.child(node.name + 'Bust', at=(0, 1.15, 0), scale=.2), p)


# ---------------------------------------------------------------- theatre boxes
def theatre_box(node, p, deep=3.6, long=2.6, consoles=True, columns=False):
    """A deep box of the theatre (face on +x, the box reaching out `deep` from the wall): a gilt floor edge, red
    velvet parapets at its two sides only (its front is open, nothing before the feet), gilt posts at the front
    corners holding a draped valance high over it, consoles under it (none over the grand stair), a curtained
    doorway at the back; with `columns`, a box reaching far out over the foyer stands on two velvet columns under
    its front corners, and its parapets stop a metre short of its front, in front of nobody's legs."""
    red, gold, glow, black = node.shape(p.red), node.shape(p.brass), node.shape(p.amber), node.shape(p.black)
    h = long / 2
    side = deep - 1.05 if deep > 4.0 else deep
    _b(gold, 0, deep, Y - THICK, Y, -h, h)
    _b(red, .1, deep - .1, Y - THICK - .06, Y - THICK, -h + .1, h - .1)
    _b(glow, deep - .04, deep + .04, Y - THICK - .1, Y - THICK - .06, -h + .15, h - .15)
    for sz in (-1, 1):
        _b(red, 0, side, Y, Y + .9, sz * h - .08 if sz > 0 else -h, sz * h if sz > 0 else -h + .08)
        _b(gold, 0, side, Y + .9, Y + .98, (h - .1) if sz > 0 else -h, h if sz > 0 else (-h + .1))
        gold.tube((deep - .06, Y, sz * (h - .05)), (deep - .06, Y + 3.2, sz * (h - .05)), .05, sides=5)
        glow.dome((deep - .06, Y + 1.4, sz * (h - .05)), (.1, .14, .1), sides=6, bands=2, sweep=180)
        for k in range(3 if consoles else 0):                                   # a console under each side
            _b(gold, 0, 1.4 - k * .4, Y - THICK - .35 - k * .45, Y - THICK - k * .45, sz * (h - .3) - .1, sz * (h - .3) + .1)
        if columns:
            column(node.child(f'{node.name}Column{sz + 1}', at=(deep - .35, 0, sz * (h - .35))), p, high=Y - THICK, wide=.45)
    _b(red, 0, deep + .1, Y + 3.2, Y + 3.7, -h, h)                              # the valance
    for k in range(5):
        gold.box((deep + .06, Y + 3.15, -h + .3 + k * (long - .6) / 4), (.04, .2, .3))
    _b(black, .01, .05, Y, Y + 2.4, -.6, .6)                                    # the doorway behind, curtained
    for sz in (-1, 1):
        _b(red, .03, .12, Y, Y + 2.6, sz * .55 - .2, sz * .55 + .2)


# ---------------------------------------------------------------- the welcome hall
def _wall_bays(world, side, z0, z1, holes=(), upper=(), keep=(), tag='W'):
    """The hall's walls between z0 and z1 in eight-metre bays (as rapture_world.halls places them), each cut round
    the doorways (`holes`: z of each, 2 m wide) and carrying doors onto the gallery (`upper`: z of each)."""
    z = z0 + 4.0
    while z < z1:
        if any(a <= z <= b for a, b in keep):
            z += 8.0
            continue
        cuts = tuple(sorted((round(h - z - 1.0, 2), round(h - z + 1.0, 2)) for h in holes if abs(h - z) < 5.0))
        ups = tuple(sorted(round(u - z, 2) for u in upper if abs(u - z) < 3.3))
        name = world.model(f'RaptureHFBay{tag}{abs(hash((cuts, ups))) % 10 ** 8}', I.hall_bay, holes=cuts, upper=ups, gallery=True)
        world.side(name, side, FACE, z)
        z += 8.0


def welcome(world, where, chart):
    p = world.p
    a, b = where['welcome']                    # 213.4 .. 288.1
    zr = a
    bay_end = a + 72.0                          # the bays rapture_world.halls left to us end here (285.4)
    raised = sorted(chart.raised, key=lambda s: s[2])
    left = [(x, z) for x, y, z in raised if x < 0 and a < z < bay_end]
    right = [(x, z) for x, y, z in raised if x > 0 and a < z < b]
    # Walls: doorways where somebody comes out of one, and a few more; doors onto the gallery behind each figure up
    # there (none behind the line-up on the bridge, which has none behind it).
    up_left = [224.9, 227.3] + [z for x, z in left if z > 240 and abs(x) < 6.5 and z < 279]
    up_right = [z for x, z in right if z < 282]
    _wall_bays(world, -1, a, bay_end, holes=(221.4, 249.4, 284.6), upper=up_left, tag='WL')
    _wall_bays(world, 1, a, bay_end, holes=(236.8, 253.4, 269.4), upper=up_right, tag='WR')
    # The gallery round the hall, its balconies and the bridge across the far end (relative to zr).
    L = lambda x0, x1, z0, z1: (x0, x1, z0 - zr, z1 - zr)
    rects = [
        L(-FACE, -EDGE, a + .2, 284.0),                         # the left gallery
        L(EDGE, FACE, a + .2, 279.2), L(EDGE, FACE - .32, 281.5, 292.0),   # the right one (past the bridge it meets the arcade's shops)
        L(-EDGE, -3.15, 224.6, 226.2), L(-EDGE, -5.5, 226.2, 228.0),       # the first balcony: two side by side
        L(-EDGE, -2.65, 262.4, 264.6),                          # balconies over the lounge
        L(-EDGE, -5.0, 272.0, 274.4),
        L(2.65, EDGE, 272.4, 274.2),
        L(-EDGE, -1.0, 280.0, 284.0), L(-1.0, 1.5, 279.2, 282.8), L(1.5, FACE, 279.2, 281.5),   # the bridge, its front stepped
        L(5.25, EDGE, 288.0, 289.6), L(2.55, EDGE, 289.6, 292.0),          # the balcony where the arcade begins
    ]
    build_decks(world, [(x0, x1, z0 + zr, z1 + zr) for x0, x1, z0, z1 in rects])
    for x, z in ((-3.45, 224.85), (-5.8, 227.75), (-3.0, 262.6), (-6.6, 264.3), (-5.3, 272.25), (-5.3, 274.15),
                 (2.95, 272.6), (6.6, 274.0), (5.55, 288.25), (2.85, 289.85), (2.85, 291.75)):
        _put_column(world, x, z)
    world.put(world.model('RaptureHFPier', pier), -5.8, 283.4)
    for x, z in ((-4.4, 264.1), (4.4, 273.7), (-6.6, 227.6), (6.8, 288.8), (4.3, 291.2)):
        _urn(world, x, z)
    world.put(world.model('RaptureHFPier', pier), 5.6, 280.35)
    # The ticket counter (right) and the reception desk with the founder's bust (left), luggage left in the hall.
    world.side(world.model('RaptureHFTickets', ticket_counter), 1, 6.3, 233.0)
    world.side(world.model('RaptureHFReception', reception), -1, 4.6, 232.0)
    world.put(world.model('RaptureHFBust', bust_on_plinth), -7.2, 231.6, yaw=90)
    world.put(world.model('RaptureHFLuggage', luggage), -7.4, 243.7, yaw=10)
    world.put(world.model('RaptureHFLuggage', luggage), 7.3, 259.0, yaw=200)
    # The restaurant's lounge: screens either side of the aisle, booths behind them.
    for side in (-1, 1):
        z = 252.6
        while z < 278.0:
            world.side(world.model('RaptureHFScreen', screen), side, 2.3, z + 2.0)
            z += 4.25
        for k, z in enumerate((254.6, 258.4, 266.4, 276.0) if side < 0 else (254.6, 258.4, 262.4, 266.4, 270.2)):
            world.put(world.model('RaptureHFBooth', booth), side * 4.9, z)
    # Posters and health stations on the walls of the ground storey (under the gallery).
    for k, (side, z) in enumerate(((1, 228.0), (-1, 237.0), (1, 245.0), (-1, 261.0), (1, 277.0))):
        world.side(world.model(f'RapturePoster{k % 3}', I.poster, kind=k), side, FACE - .02, z)
    for k, (side, z) in enumerate(((-1, 251.6), (1, 222.4))):
        world.side(world.model(f'RapturePropaganda{k % 3}', I.propaganda, kind=k + 1), side, FACE - .02, z, y=4.2)                # on the upper storey
    # Who comes from where.
    appear = lambda x, z: next((t for t, xx, yy, zz in _pops(chart) if abs(xx - x) < .1 and abs(zz - z) < .2), None)
    figures = [((5.46, 233.2), [(7.9, 230.6), (5.9, 230.6)]), ((5.46, 236.0), [(8.8, 236.4)]),
               ((-6.0, 242.1), [(-7.9, 245.3), (-6.1, 245.3)]), ((-6.0, 285.8), [(-8.8, 284.6)])]
    for k, ((x, z), legs) in enumerate(figures):
        if appear(x, z) is not None:                            # (a chart without that figure: its route is not built)
            enters(world, 300 + k, appear(x, z), x, z, legs + [(x, z)], kind=('thug', 'gunman')[k % 2])
    for k, (x, z) in enumerate(left + right):
        if z > 284 or abs(z - 282) < 3 and abs(x) < 3.5 and z > 279:
            continue                                            # the line-up on the bridge, and the arcade's two
        wall = -FACE + .4 if x < 0 else FACE - .4
        door = min(up_left + up_right, key=lambda u: abs(u - z) + (0 if (u in (up_left if x < 0 else up_right)) else 99))
        enters(world, 310 + k, appear(x, z), x, z, [(wall, door), (x, z)], y=Y, kind=('gunman', 'thug')[k % 2])


def _pops(chart):
    """(appears, x, y, z) of every enemy standing where it appears (pop-ins and drops), from the chart's rows."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    out = []
    for seconds, row in chart.rows.items():
        for target in row['targets']:
            if not target['enemySequence'].startswith(('BeatSpawn', '__RobotLand')):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            o = [float(v) for v in target['enemyOffset'].split(',')]
            out.append((seconds, col * 3 + o[0], level * 4 + o[1], seconds * 3.0 + reach[target['distance']] + o[2]))
    return out


# ---------------------------------------------------------------- the arcade
def arcade(world, where, chart):
    palm_ = world.model('RaptureHFPalm', palm)
    for k, (appears, x, z) in enumerate(chart.doors):
        side = 1 if x > 0 else -1
        for dz in (-1.15, 1.15):
            world.put(palm_, side * 7.4, z + dz)
        enters(world, 330 + k, appears, x, z, [(side * 8.8, z), (x, z)], kind=('thug', 'gunman', 'bird')[k % 3])
    # The citizen at (-3, 308.7) hides behind a clown machine.
    world.put(world.model('RaptureVending', I.vending_clown), -4.3, 310.0)
    pops = [(t, x, z) for t, x, y, z in _pops(chart) if abs(x + 3.0) < .2 and 305 < z < 312 and y < 1]
    for k, (t, x, z) in enumerate(pops):
        enters(world, 340 + k, t, x, z, [(-4.75, 311.6), (-3.0, 311.6), (x, z)], kind='gunman')


# ---------------------------------------------------------------- the theatre
def theatre(world, where, chart):
    a, b = where['theatre']
    # Two landing bridges across the foyer from the grand stairs' landings (rapture_world.theatre places the stairs).
    rects = [(-5.4, 6.4, 364.2, 366.6), (-4.6, 5.4, 395.0, 397.4)]
    build_decks(world, rects, top='wood')
    for x, z in ((6.1, 364.5), (6.1, 366.3), (-4.35, 395.3), (-4.35, 397.1)):
        _put_column(world, x, z, 'RaptureHFColumnVelvet')
    for x, z in ((5.3, 365.6), (4.8, 396.5)):
        _urn(world, x, z)
    # A box out from the wall behind every other figure up in the theatre, reaching to just past its feet (its edge
    # 0.45 m nearer the lane than the figure, no nearer than 5.5 m from the middle); one reaching far out over the
    # foyer stands on two velvet columns; one over a grand stair has no consoles down into the steps.
    stairs = [(-1, a + 22.9), (1, a + 56.7)]                 # rapture_world.theatre's grand stairs: side, z (foot at -6)
    pops = [(t, x, z) for t, x, y, z in _pops(chart) if y > 3 and a < z < b]
    k = 0
    for x, y, z in sorted(chart.raised, key=lambda s: s[2]):
        if not a < z < b or world.on_deck(x, y, z):
            continue
        side = 1 if x > 0 else -1
        edge = min(5.5, round(abs(x) - .45, 1))
        deep, zb = round(FACE - edge, 2), round(z, 1)
        over_stair = any(s == side and zs - 6.5 < zb + 1.3 and zb - 1.3 < zs + 2.5 for s, zs in stairs)
        up = {(round(rx, 2), round(rz, 2)) for rx, _, rz in chart.raised}
        columns = deep > 4.0 and all(abs(side * (edge + .35) - sx) > 1.0 or abs(zb + dz - sz) > 1.0 for sx, sz in world.spots
                                     if (round(sx, 2), round(sz, 2)) not in up for dz in (-.95, .95))
        name = f'RaptureHFBox{deep:.2f}{"" if not over_stair else "S"}{"C" if columns else ""}'
        world.side(world.model(name, theatre_box, deep=deep, consoles=not over_stair, columns=columns), side, FACE, zb)
        world.deck(*sorted((side * FACE, side * edge)), zb - 1.3, zb + 1.3)
        # Who comes out onto it: through the box's curtained doorway.
        for t, px, pz in pops:
            if abs(px - x) < .1 and abs(pz - z) < .2:
                enters(world, 350 + k, t, x, z, [(side * 8.5, zb), (x, z)], y=Y, kind=('gunman', 'bird', 'thug')[k % 3])
                k += 1
    # Who comes from the landings.
    for t, x, z in pops:
        for zs, start in ((365, (-6.8, 365.4)), (396, (6.8, 396.0))):
            if round(z) == zs and world.on_deck(x, Y, z):
                enters(world, 350 + k, t, x, z, [start, (x, z)], y=Y, kind=('gunman', 'bird', 'thug')[k % 3])
                k += 1


# ---------------------------------------------------------------- the promenade, the flood tunnel
def promenade(world, where, chart, what):
    p = world.p
    z_bar = what['guardian'][0]
    a, end = where['guardian'][0], where['flood'][0]
    zr = 430.0
    _wall_bays(world, -1, a - 1.5, end - 4.2, holes=(413.5, 418.5, 422.3, 435.0, 440.3, 446.4), upper=(438.7, 443.5, 449.2), tag='PL')
    _wall_bays(world, 1, a - 1.5, end - 4.2, holes=(416.3, 420.0), keep=((z_bar - 8, z_bar + 3),), tag='PR')
    # The balcony over the guardian's doorway runs on along the wall past its far pylon to whoever stands up there
    # beyond it (a second slab, clear of the wall so no corbels hang into the doorway; one more rod holds its end).
    on = [(x, z) for x, y, z in chart.raised if x > 3.0 and 443.9 < z < 448.0]
    rects = [(-FACE, -EDGE, 430.0, 452.0), (-EDGE, -3.45, 437.6, 439.8), (-EDGE, -4.05, 441.7, 445.2), (-EDGE, -2.65, 448.2, 450.2),
             (3.25, FACE, 441.9, 443.9)]
    rods = (442.05, 443.75)
    if on:
        far = max(z for _, z in on)
        rects.append((3.25, FACE - .02, 443.9, round(far + .75, 2)))
        rods += (round(far + .6, 2),)
    build_decks(world, rects)
    for x, z in ((-3.7, 437.75), (-3.7, 439.65), (-4.3, 441.85), (-4.3, 445.05), (-2.9, 448.35), (-2.9, 450.05)):
        _put_column(world, x, z)
    # Over the guardian's doorway on the right: the wall above it and the balcony hung from it on rods.
    world.put(world.model(f'RaptureHFGuardianPortal{len(rods)}', _portal, z0=-4.0, z1=4.0, mid=z_bar - 2.0, rods=rods), 0, z_bar - 2.0)
    for x, z in ((-5.3, 439.2), (-4.4, 449.6), (5.0, 443.3), (4.5, 460.6), (-1.3, 459.9)):
        _urn(world, x, z)
    world.put(world.model('RaptureHFCrates', crates), -7.6, 441.6, yaw=90)
    world.put(world.model('RaptureHFCrates', crates), -7.6, 423.8, yaw=100)
    world.put(world.model('RaptureHFCrates', crates), -7.6, 447.7, yaw=80)
    world.put(world.model('RaptureVending', I.vending_clown), 4.9, 434.9, yaw=180)
    world.side(world.model('RaptureKiosk', I.garden_kiosk), 1, FACE - .45, 426.0)
    for k, (side, z) in enumerate(((1, 411.0), (-1, 427.0), (1, 452.0), (-1, 457.0))):
        world.side(world.model(f'RapturePropaganda{k % 3}', I.propaganda, kind=k), side, FACE - .02, z)
    # The flood tunnel's gatehouse: piers, a gallery on its face, a wall rising behind the gallery with two doors.
    world.put(world.model('RaptureHFGatehouse', gatehouse), 0, 458.1)
    world.deck(-5.0, 5.0, 458.1, 461.4)
    # In the glass tunnel: a platform on the right and a catwalk across.
    # (the catwalk's near edge comes forward to take whoever stands at its front: 0.45 m before the nearest of them)
    front = min([472.6] + [round(z - .45, 2) for x, y, z in chart.raised if y > 3 and abs(x) < 7.4 and 471.6 < z < 473.0])
    rects = [(5.05, 8.1, 468.4, 470.8), (-7.8, 7.8, front, 475.3)]
    build_decks(world, rects, top='steel')
    world.put(world.model('RaptureHFFloodStays', lambda node, p_: [                    # hung from the ribs, propped from the glass
        node.shape(p_.brass).tube((x, Y, z), (x * .85, 8.0, z), .04, sides=4) for x, z in ((-7.5, 4.4), (-7.5, 6.7), (7.5, 4.4), (7.5, 6.7))] + [
        node.shape(p_.brass).tube((5.4, Y - THICK, z), (8.0, 1.2, z), .05, sides=4) for z in (.3, 2.1)]), 0, 468.4)
    # Who comes from where.
    pops = _pops(chart)
    find = lambda x, z, y=0.0: next((t for t, xx, yy, zz in pops if abs(xx - x) < .15 and abs(zz - z) < .3 and abs(yy - y) < .5), None)
    floor = [((-6.0, 422.3), [(-8.8, 422.3)]), ((-6.0, 440.3), [(-8.8, 440.3)]), ((-6.0, 446.4), [(-8.8, 446.4)]),
             ((3.0, 433.6), [(5.8, 436.4), (3.6, 436.4)])]
    for k, ((x, z), legs) in enumerate(floor):
        t = find(x, z)
        if t is not None:
            enters(world, 400 + k, t, x, z, legs + [(x, z)], kind=('thug', 'gunman')[k % 2])
    high = [((-3.9, 438.7), [(-8.5, 438.7)]), ((-4.5, 443.5), [(-8.5, 443.5)]), ((-3.0, 449.2), [(-8.5, 449.2)]),
            ((3.6, 442.9), [(8.5, 442.9)]), ((0.0, 458.6), [(0.0, 461.2)]), ((3.6, 460.8), [(3.6, 461.2)])]
    high += [((x, z), [(8.5, 442.9), (5.6, 443.6)]) for x, z in on]          # out of the balcony's door, along it
    for k, ((x, z), legs) in enumerate(high):
        t = find(x, z, Y)
        if t is not None:
            enters(world, 410 + k, t, x, z, legs + [(x, z)], y=Y, kind=('gunman', 'thug', 'bird')[k % 3])


def _portal(node, p, z0=-4.0, z1=4.0, mid=441.4, rods=(442.05, 443.75)):
    """Over the dark doorway the guardian comes out of (right wall, open below 3.7 m): the wall above it, pylons at
    its ends, and a balcony hung from the wall on brass rods (nothing stands in its doorway or on its lunge)."""
    teal, brass, glow, black = node.shape(p.teal), node.shape(p.brass), node.shape(p.amber), node.shape(p.black)
    _b(teal, FACE, FACE + .6, Y - .3, 9.0, z0, z1)
    _b(black, FACE + 1.5, FACE + 1.6, 0, Y - .3, z0, z1)
    for z in (z0, z1):
        _b(teal, FACE - .2, FACE + .6, 0, 9.0, z - .45, z + .45)
        _b(brass, FACE - .26, FACE - .2, 0, 9.0, z - .3, z + .3)
        _chevrons(glow, FACE - .27, 2.0, z, .3, axis='x', count=4)
    _b(brass, FACE - .1, FACE, Y - .45, Y - .25, z0, z1)
    _b(black, FACE - .02, FACE, Y + .05, Y + 2.6, 442.9 - mid - .7, 442.9 - mid + .7)
    for z in rods:
        brass.tube((3.35, Y, z - mid), (FACE - .1, 8.2, z - mid), .04, sides=4)
    for k in range(5):
        a = radians(20 + k * 35)
        glow.box((0, 0, 0), (.03, .9, .08), rot=euler(x=90 - (20 + k * 35)), at=(FACE - .05, Y + 3.2 + sin(a) * .9, 442.9 - mid + cos(a) * .9))


def gatehouse(node, p):
    """The flood tunnel's gatehouse across the promenade (front at z 0, facing -z): two massive teal piers with
    brass bands and lit chevrons, a gallery on its face at 4 m (its front open), the wall rising behind the gallery
    with two dark doors onto it and a lit sunburst, and through the arch the passage into the glass tunnel."""
    teal, brass, glow, black, steel = (node.shape(m) for m in (p.teal, p.brass, p.amber, p.black, p.steel))
    deep = 6.9                                                   # to the tunnel's first rib
    for sx in (-1, 1):
        _b(teal, *sorted((sx * 5.0, sx * 6.6)), 0, 9.0, 0, deep)
        _b(teal, *sorted((sx * 6.6, sx * FACE)), 0, 9.0, 0, deep)
        for y in (.3, 3.0, 8.6):
            _b(brass, *sorted((sx * 4.97, sx * 6.63)), y - .15, y + .15, -.03, deep)
        _chevrons(glow, sx * 5.8, 4.6, -.015, .55, count=5)
        _b(glow, *sorted((sx * 5.03, sx * 5.08)), .5, 2.6, .3, deep - .3)
        for k in range(6):                                       # rivets round the arch
            _b(steel, sx * 4.98 - .05, sx * 4.98 + .05, .4 + k * .55, .5 + k * .55, -.02, 0)
    _decks(node, p, [(-5.0, 5.0, 0.0, 3.3)])
    _b(teal, -5.0, 5.0, Y - THICK, 9.0, 3.3, 4.1)                 # the wall behind the gallery
    _b(teal, -5.0, 5.0, 7.0, 9.0, 4.1, deep)                     # the passage's roof
    _b(brass, -5.0, 5.0, Y - .45, Y - .3, 3.25, 3.3)
    for x in (0.0, 3.6):                                         # doors onto the gallery
        _b(black, x - .65, x + .65, Y, Y + 2.5, 3.26, 3.3)
        _b(brass, x - .8, x - .65, Y, Y + 2.6, 3.22, 3.3)
        _b(brass, x + .65, x + .8, Y, Y + 2.6, 3.22, 3.3)
        _b(brass, x - .8, x + .8, Y + 2.6, Y + 2.8, 3.22, 3.3)
    for k in range(9):                                           # the sunburst over the doors
        a = radians(10 + k * 20)
        glow.box((0, 0, 0), (.06, 1.6, .03), rot=euler(z=90 - (10 + k * 20)), at=(-2.2 + cos(a) * 1.1, 7.3 + sin(a) * 1.1, 3.27))
    _b(black, -3.6, 3.6, 7.2, 8.4, 3.24, 3.28)
    for k in range(7):
        _b(node.shape(p.neon_teal), -3.0 + k * 1.0 - .25, -3.0 + k * 1.0 + .25, 7.45, 8.15, 3.22, 3.24)


# ---------------------------------------------------------------- the office
def office(world, where, chart):
    a, b = where['office']
    world.put(world.model('RaptureHFOfficeEntry', _arch_wall, half_open=3.6, top=5.4, out=OFFICE_HALF + .6, high=7.2), 0, a + .3)
    # The observation balcony in front of the sea window, the stair up to it, the gallery over the door at the end.
    rects = [(3.15, 6.5, 486.8, 489.4), (-OFFICE_HALF, OFFICE_HALF, 503.3, 505.3)]
    build_decks(world, rects, top='wood')
    world.deck(5.15, 6.65, 489.4, 491.4)
    for x, z in ((3.45, 487.05), (3.45, 489.15)):
        _put_column(world, x, z, 'RaptureHFColumnOffice')
    for x, z in ((4.8, 488.5), (-4.4, 504.6)):
        _urn(world, x, z)
    world.side(world.model('RaptureHFOfficeStair', I.staircase, high=Y, wide=1.5), 1, 5.9, 491.9)
    world.put(world.model('RaptureCabinet', I.cabinet), -4.0, 478.4)
    world.put(world.model('RaptureCabinet', I.cabinet), -4.4, 497.4)
    pops = _pops(chart)
    find = lambda x, z, y=0.0: next((t for t, xx, yy, zz in pops if abs(xx - x) < .15 and abs(zz - z) < .3 and abs(yy - y) < .5), None)
    for k, ((x, z, y), legs) in enumerate((((-3.0, 479.5, 0.0), [(-4.75, 478.0), (-4.65, 479.95)]),
                                           ((-3.5, 498.6, 0.0), [(-5.0, 497.0), (-4.9, 499.0)]),
                                           ((3.0, 503.5, 0.0), [(5.1, 504.4)]),
                                           ((3.5, 488.0, Y), [(5.9, 490.4)]),
                                           ((-3.0, 504.3, Y), [(-6.4, 504.6)]))):
        t = find(x, z, y)
        if t is not None:
            enters(world, 450 + k, t, x, z, legs + [(x, z)], y=y, kind=('thug', 'gunman', 'bird')[k % 3])


# ---------------------------------------------------------------- the part
def fit(world, where, chart, what):
    """Build this part of the route round the chart's enemies. Called by rapture.world_of before the shells and
    pads, after the places themselves."""
    welcome(world, where, chart)
    arcade(world, where, chart)
    theatre(world, where, chart)
    promenade(world, where, chart, what)
    office(world, where, chart)


# ---------------------------------------------------------------- views (tools/model_view.py)
def _view(fill, name, **more):
    from .rapture_palette import Palette
    root = Node(name)
    fill(root, Palette(True), **more)
    return root


def view_column(modkit=True):
    return _view(column, 'RaptureHFViewColumn')


def view_gatehouse(modkit=True):
    return _view(gatehouse, 'RaptureHFViewGate')


def view_box(modkit=True):
    return _view(theatre_box, 'RaptureHFViewBox')


def view_lounge(modkit=True):
    from .rapture_palette import Palette
    root = Node('RaptureHFViewLounge')
    p = Palette(True)
    screen(root, p)
    booth(root.child('Booth', at=(-2.4, 0, 0)), p)
    ticket_counter(root.child('Tickets', at=(0, 0, 5.0)), p)
    reception(root.child('Desk', at=(0, 0, -5.0)), p)
    luggage(root.child('Bags', at=(1.5, 0, 2.5)), p)
    return root
