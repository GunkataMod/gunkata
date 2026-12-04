"""Architecture of the level `rapture` that enemies stand on and come out of: the lighthouse, the dive and the city's glass galleries, the bathysphere dock (z up to the welcome hall).

Raised enemies stand on built decks registered with World.deck (rapture_places.pads then puts no pad under them);
floor enemies step out of cover (rapture_stage.steps_out, climbs_over, drops_down) or run out of openings.

What is built (the source game's glass tunnels and the Welcome Center's concourse, after the flood: people fled
with what they could carry and dropped it):
- Bulkhead gates across the gallery: a riveted collar round the glass with two deco pylons framing the lane. Plain
  frames stand round the corridor's pillars; bridge gates carry a footbridge at 4 m across the whole gallery, with
  a riveted bulkhead screen rising behind whoever stands on it. The gallery's ducks stand inside the gates.
- Abandoned luggage: heaps of suitcases and steamer trunks, baggage carts, overturned benches, placards; a citizen
  rises from behind each and steps onto the spot where the enemy appears.
- The express station of the city (z 100-150): side doors in the glass the first heavies run out of, brass ticket
  booths, lamp pylons and benches, the station office with its mezzanine on the left.
- The city's kiosks (a newsstand, the goods machine) for the figures out at column 2.
Everything is placed from the chart's own spots, so a chart edit moves the cover with the enemy.
"""
from math import cos, pi, radians, sin, sqrt

from ..modelkit import Node, euler
from . import rapture_interiors as I, rapture_models as M, rapture_stage as S
from .rapture_palette import Palette, SPEED
from .rapture_places import TUBE, TUBE_TOP

HALF = TUBE + .4                    # the glass's inner line at the floor
LINTEL = 4.75                       # a plain frame's opening: clear of the pillars' crowns
POST = 2.95                         # a gate's pylons stand either side of the lane, 0.6 m square (2.65 to 3.25)
WIDE = 3.7                          # a bridge's pylons away from an obstacle (3.4 to 4.0)
DECK = 4.0                          # the footbridges' walking surface
FIRST = 100                         # entrance indices of this part: 100-299


def arch_y(x):
    """The glass's height over the floor at `x` across."""
    return TUBE_TOP * sqrt(max(0.0, 1 - (x / HALF) ** 2))


def arch_x(y):
    return HALF * sqrt(max(0.0, 1 - (y / TUBE_TOP) ** 2))


# ---------------------------------------------------------------- models
def _collar(node, p, deep=1.1, inset=.6):
    """The riveted collar of a bulkhead round the inside of the glass (in the x-y plane, facing -z)."""
    teal, brass, steel = node.shape(p.teal), node.shape(p.brass), node.shape(p.steel)
    steps = 16
    q = lambda a, g: ((HALF + g) * cos(a), (TUBE_TOP + g) * sin(a))
    for i in range(steps):
        a, b = pi * i / steps, pi * (i + 1) / steps
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = q(a, -inset), q(b, -inset), q(b, .1), q(a, .1)
        teal.plate([(x0, y0, 0), (x1, y1, 0), (x2, y2, 0), (x3, y3, 0)], deep)
        (u0, v0), (u1, v1), (u2, v2), (u3, v3) = q(a, -inset - .02), q(b, -inset - .02), q(b, -inset + .14), q(a, -inset + .14)
        brass.plate([(u0, v0, -deep / 2 - .03), (u1, v1, -deep / 2 - .03), (u2, v2, -deep / 2 - .03), (u3, v3, -deep / 2 - .03)], .05)
        m = (a + b) / 2
        for g in (-inset * .35, -inset * .8):
            x, y = q(m, g)
            steel.box((x, y, -deep / 2 - .04), (.13, .13, .07))


def _pylon(node, p, x, high, z=0.0, lamp=True):
    """One of a gate's deco pylons (0.6 m square): a brass plinth and capital, flutes, a stack of lit chevrons
    facing the player, a globe lamp on top."""
    teal, brass, glow, black, pale = (node.shape(m) for m in (p.teal, p.brass, p.amber, p.black, p.pale))
    teal.box((x, high / 2, z), (.6, high, .6))
    brass.box((x, .2, z), (.66, .4, .66))
    brass.box((x, high - .2, z), (.68, .4, .68))
    for dx in (-.16, .16):
        black.box((x + dx, high / 2 + .2, z - .305), (.04, high - 1.6, .01))
    for k in range(3):
        y = high * .55 + k * .25
        for sign in (-1, 1):
            glow.box((0, 0, 0), (.3, .05, .012), rot=euler(z=sign * 32), at=(x + sign * .11, y, z - .31))
    if lamp:
        brass.lathe((x, high, z), (x, high + .35, z), ((0, .18), (1, .08)), sides=6)
        pale.dome((x, high + .5, z), (.17, .2, .17), sides=6, bands=2, sweep=180)


def _screen(node, p, sx, x0, x1, z, low=DECK, high=7.2):
    """A riveted bulkhead screen standing on a footbridge's back edge from |x| x0 to x1, cut to the glass, with
    portholes onto the sea and a deco cornice: the wall that rises behind whoever stands on the bridge."""
    teal, brass, steel = node.shape(p.teal), node.shape(p.brass), node.shape(p.steel)
    strips = 4
    for k in range(strips):
        a, b = x0 + (x1 - x0) * k / strips, x0 + (x1 - x0) * (k + 1) / strips
        ta, tb = min(high, arch_y(a) - .15), min(high, arch_y(b) - .15)
        teal.plate([(sx * a, low, z), (sx * b, low, z), (sx * b, tb, z), (sx * a, ta, z)], .3)
        brass.plate([(sx * a, ta - .18, z - .17), (sx * b, tb - .18, z - .17), (sx * b, tb, z - .17), (sx * a, ta, z - .17)], .04)
        for y in (low + .35, low + 1.4):
            if y < min(ta, tb) - .3:
                steel.box((sx * (a + b) / 2, y, z - .17), (.1, .1, .05))
    mid = (x0 + x1) / 2
    top = min(high, arch_y(mid + (x1 - x0) / 4) - .15)
    M.porthole(node, p, (sx * (mid - .7), low + 1.5, z - .15), 'z', .42, glass=p.neon_teal)
    if top - low > 2.6:
        M.porthole(node, p, (sx * (mid + .7), low + 1.5, z - .15), 'z', .42, glass=p.neon_teal)


def gate(node, p, bridge=False, deep=2.0, screens=(), sign=True, post=POST, collar=True, end=None):
    """A bulkhead gate across the glass gallery (in the x-y plane, facing -z): the riveted collar round the glass,
    two deco pylons framing the lane (2.65 to 3.25 m out), and either a brass lintel with a sunburst over the
    opening (4.4 m clear) or, with `bridge`, a footbridge at 4 m across the whole gallery on the pylons and two
    piers at the glass. The bridge's front lip is open and lit (nothing in front of a figure's feet), a thin rail
    runs along its back edge, and a riveted screen rises behind it on each side in `screens` (-1, 1).
    With `end` (a bridge only) the deck is a landing out from one side's glass, its open end at x `end` (negative:
    the left side), on that side's pylon and pier: it reaches over the lane only as far as its figure needs."""
    teal, brass, steel, glow, black = (node.shape(m) for m in (p.teal, p.brass, p.steel, p.amber, p.black))
    if collar:
        _collar(node, p)
    if not bridge:
        for sx in (-1, 1):
            _pylon(node, p, sx * post, LINTEL, lamp=not collar)
            if collar:
                brass.box((sx * (post + 1.6), LINTEL + .3, 0), (2.6, .5, .5))            # tie beams out to the collar
        brass.box((0, LINTEL + .3, 0), (post * 2 + .6, .6, .7))                          # the lintel
        glow.box((0, LINTEL + .02, -.36), (post * 2 - .8, .05, .02))
        black.box((0, LINTEL + .35, -.36), (post * 2 - .4, .08, .02))
        for k in range(7):                                                                # the sunburst over it
            a = radians(20 + k * 23.3)
            brass.box((0, 0, 0), (.08, 1.2, .1), rot=euler(z=90 - (20 + k * 23.3)), at=(cos(a) * .7, LINTEL + .6 + sin(a) * .7, 0))
        glow.dome((0, LINTEL + .6, 0), (.36, .36, .12), sides=8, bands=2, sweep=90)
        return node
    half = arch_x(DECK) - .08
    back = deep / 2
    x0, x1 = (-half, half) if end is None else (-half, end) if end < 0 else (end, half)
    c, w = (x0 + x1) / 2, x1 - x0
    steel.box((c, DECK - .15, 0), (w, .3, deep))                                          # the deck
    brass.box((c, DECK - .02, 0), (w, .04, deep - .1))                                    # its brass treads
    for z in (-back + .2, back - .2):
        teal.box((c, DECK - .5, z), (w - .2, .4, .25))                                   # girders under it
    glow.box((c, DECK - .33, -back - .01), (w - .3, .06, .03))                            # the lit lip
    brass.box((c, DECK - .2, -back - .02), (w, .08, .04))
    if end is not None:                                                                   # the open end: lit, a brass cap
        sx = 1 if end < 0 else -1
        glow.box((end + sx * .01, DECK - .33, 0), (.03, .06, deep - .3))
        brass.box((end + sx * .02, DECK - .2, 0), (.04, .08, deep))
    for sx in (-1, 1):
        if end is not None and sx * end > 0:
            continue
        _pylon(node, p, sx * post, DECK - .3, z=back - .45, lamp=False)                   # the pylons, under its back half
        x = sx * (half - .4)
        teal.box((x, (DECK - .3) / 2, 0), (.7, DECK - .3, deep * .7))                     # piers at the glass
        brass.box((x, .2, 0), (.8, .4, deep * .75))
        for k in range(3):                                                                # stepped brackets under the ends
            brass.box((x - sx * (.55 + k * .28), DECK - .65 - k * .3, 0), (.36, .4, deep * .6))
    n = max(1, int(w / 1.5))
    for k in range(n + 1):                                                                # the back rail: thin posts
        x = x0 + .2 + k * (w - .4) / n
        brass.tube((x, DECK, back - .08), (x, DECK + 1.0, back - .08), .03, sides=4)
    brass.tube((x0 + .2, DECK + 1.0, back - .08), (x1 - .2, DECK + 1.0, back - .08), .04, sides=4)
    for sx in screens:
        _screen(node, p, sx, min(post, POST) + .45, half - .1, back - .15)
    if sign and end is None:                                                                              # the station's sign, hung from the collar
        zs = min(back - .3, .3)
        black.box((0, 7.6, zs), (3.6, .9, .1))
        brass.box((0, 7.6, zs - .06), (3.8, 1.05, .04), taper=(1, 1))
        for k in range(5):
            node.shape(p.neon_teal).box((-1.4 + k * .7, 7.6, zs - .1), (.45, .55, .03))
        for sx in (-1, 1):
            brass.tube((sx * 1.6, 8.05, zs), (sx * 1.6, arch_y(1.6) - .1, zs), .03, sides=4)
    return node


def _case(shape, at, size, yaw=0.0, tip=0.0):
    x, y, z = at
    shape.box((0, 0, 0), size, rot=euler(y=yaw, z=tip), at=(x, y + size[1] / 2, z))


def luggage(node, p, variant=0):
    """A heap of what people dropped as they fled (1.0-1.4 m high, about 1.6 x 1.4 m): suitcases and steamer trunks
    in leather and wood with brass corners and straps; some heaps with a placard on a stick leaning in them."""
    red, wood, green, bone, brass, black = (node.shape(m) for m in (p.red, p.wood, p.green, p.bone, p.brass, p.black))
    heaps = (
        ((wood, (0, 0, 0), (1.1, .75, .7), 8), (red, (.05, .75, .05), (.85, .25, .55), -14), (green, (-.15, 1.0, 0), (.6, .2, .45), 30),
         (bone, (.55, 0, .55), (.6, .45, .4), 40)),
        ((red, (0, 0, 0), (.9, .6, .6), -20), (wood, (-.1, .6, 0), (1.0, .55, .65), 6), (bone, (.6, 0, -.3), (.7, .25, .5), 70),
         (green, (.1, 1.15, .05), (.5, .2, .4), -40)),
        ((wood, (0, 0, 0), (.8, .9, .75), 0), (green, (.55, 0, .35), (.7, .5, .45), 25), (red, (.05, .9, 0), (.7, .35, .5), 18),
         (bone, (-.55, 0, -.2), (.55, .3, .4), -35)),
    )
    for material, at, size, yaw in heaps[variant % len(heaps)]:
        _case(material, at, size, yaw)
        x, y, z = at
        for dx in (-size[0] * .3, size[0] * .3):                                             # straps
            black.box((0, 0, 0), (.06, size[1] + .02, size[2] + .02), rot=euler(y=yaw),
                      at=(x + dx * cos(radians(yaw)), y + size[1] / 2, z - dx * sin(radians(yaw))))
        brass.box((0, 0, 0), (size[0] + .02, .04, .1), rot=euler(y=yaw), at=(x, y + size[1] * .7, z))   # the lock band
    if variant % 2 == 0:                                                                     # a placard on a stick, leaning in
        stick = node.child(node.name + 'Placard', at=(-.55, 0, .35), rot=euler(z=-14, x=8))
        stick.shape(p.wood).box((0, .9, 0), (.05, 1.8, .05))
        stick.shape(p.bone).box((0, 1.55, -.03), (.75, .5, .03))
        for k in range(3):
            stick.shape(p.red if k else p.black).box((0, 1.7 - k * .14, -.05), (.6 - k * .12, .06, .01))
    return node


def cart(node, p):
    """A brass baggage cart of the station (1.0 x 1.8 m) with trunks roped on it and a cases fallen beside it."""
    brass, black, wood, red, green = (node.shape(m) for m in (p.brass, p.black, p.wood, p.red, p.green))
    brass.box((0, .32, 0), (1.0, .08, 1.8))
    for x in (-.4, .4):
        for z in (-.7, .7):
            M.ring(black, (x, .16, z), 'x', .16, .08, .16, sides=8)
    for x in (-.46, .46):
        brass.tube((x, .36, .85), (x, 1.25, .85), .03, sides=4)
    brass.tube((-.46, 1.25, .85), (.46, 1.25, .85), .03, sides=4)
    _case(wood, (0, .36, -.3), (.9, .55, 1.0), 0)
    _case(red, (0, .91, -.35), (.75, .4, .7), 6)
    black.box((0, .65, -.3), (.92, .04, .06))
    _case(green, (-.75, 0, -.2), (.4, .3, .6), 50, tip=8)


def bench(node, p, fallen=False):
    """A station bench (along z, 1.8 m): wooden slats on cast brass ends; `fallen`, tipped onto its back."""
    wood, brass = node.shape(p.wood), node.shape(p.brass)
    root = node.child(node.name + 'Body', at=(.5, .3, 0) if fallen else (0, 0, 0), rot=euler(z=-90) if fallen else None)
    w, b = root.shape(p.wood), root.shape(p.brass)
    for k in range(3):
        w.box((-.1 + k * .14, .48, 0), (.11, .05, 1.8))
    for k in range(2):
        w.box((-.3, .65 + k * .2, 0), (.05, .12, 1.8))
    for z in (-.8, .8):
        b.box((-.05, .24, z), (.55, .48, .06))
        b.box((-.32, .7, z), (.06, .5, .06))
    return node


def booth(node, p):
    """A brass-and-glass ticket booth of the express (2.2 m square, 3.2 m to its finial): teal panels, lit windows
    with a brass grille, a counter on the lane side, a stepped brass roof with a dome."""
    teal, brass, glass, pale, black, glow = (node.shape(m) for m in (p.teal, p.brass, p.navy, p.pale, p.black, p.amber))
    teal.box((0, .5, 0), (2.2, 1.0, 2.2))
    glass.box((0, 1.65, 0), (2.0, 1.3, 2.0))
    for sx in (-1, 1):
        for sz in (-1, 1):
            brass.box((sx * 1.02, 1.3, sz * 1.02), (.14, 2.6, .14))
    for y in (1.0, 2.3):
        brass.box((0, y, 0), (2.24, .08, 2.24))
    for face in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        for k in range(3):
            y = 1.3 + k * .3
            if face[0] == 0:
                pale.box((0, y, face[1] * 1.005), (1.7, .04, .01))
            else:
                pale.box((face[0] * 1.005, y, 0), (.01, .04, 1.7))
    brass.box((0, 1.05, -1.2), (1.4, .08, .3))                                          # the counter
    black.box((0, 1.4, -1.03), (.6, .5, .02))                                            # the ticket window
    brass.box((0, 2.45, 0), (2.4, .3, 2.4), taper=(.85, .85))
    brass.box((0, 2.7, 0), (1.8, .25, 1.8), taper=(.8, .8))
    teal.dome((0, 2.82, 0), (.7, .45, .7), sides=8, bands=2, sweep=90)
    brass.tube((0, 3.2, 0), (0, 3.55, 0), .04, sides=4)
    glow.dome((0, 3.6, 0), (.09, .09, .09), sides=6, bands=2, sweep=180)
    black.box((0, 2.48, -1.22), (1.5, .22, .02))
    for k in range(4):
        node.shape(p.neon_teal).box((-.54 + k * .36, 2.48, -1.24), (.24, .12, .01))


def lamp_pylon(node, p, high=3.6):
    """A station lamp standard: a teal deco column with brass bands and lit chevrons, a globe on top."""
    _pylon(node, p, 0.0, high)


def side_door(node, p, high=2.6, wide=1.3):
    """A doorway in the glass's foot (face on +x): a deep riveted portal with stepped brass jambs and a lit fan
    over it; its door is a leaf swung in against the jamb. Runners come out of it."""
    teal, brass, black, glow = (node.shape(m) for m in (p.teal, p.brass, p.black, p.amber))
    half = wide / 2
    for sz in (-1, 1):
        teal.box((-.2, (high + .6) / 2, sz * (half + .45)), (1.6, high + .6, .9))
        for k in range(2):
            brass.box((.62 + k * .08, high / 2, sz * (half + .05 + k * .14)), (.12, high + k * .2, .1))
    teal.box((-.2, high + .45, 0), (1.6, .9, wide + 1.8))
    brass.box((.62, high + .12, 0), (.14, .14, wide + .3))
    black.box((-.85, high / 2, 0), (.1, high, wide))
    for k in range(5):
        a = radians(20 + k * 35)
        glow.box((0, 0, 0), (.04, .5, .05), rot=euler(x=90 - (20 + k * 35)), at=(.65, high + .3 + sin(a) * .35, cos(a) * .35))
    brass.box((-.3, high / 2, half - .05), (.9, high - .1, .06), rot=None)               # the door leaf, swung in


def office(node, p, out=6.8, length=9.0):
    """The express station's office against the glass (face on +x at `out` metres from the lane): booking windows
    and a door below, a mezzanine balcony at 4 m reaching 2.2 m toward the lane on stepped brass brackets (its lip
    lit, nothing on its edge but two short end rails), the upper storey rising behind it to the glass with a
    station clock and a neon sign."""
    teal, brass, black, pale, glow, bone, wood = (node.shape(m) for m in (p.teal, p.brass, p.black, p.pale, p.amber, p.bone, p.wood))
    top = lambda xl: arch_y(out - xl) - .15
    back = -(HALF - out) + .2                                     # back against the glass
    # The walls, cut to the glass.
    teal.plate([(0, 0, -length / 2), (0, 0, length / 2), (0, top(0), length / 2), (0, top(0), -length / 2)], .4)
    teal.box((back / 2, -.01, 0), (abs(back), .02, length))
    for z in (-length / 2 + .2, length / 2 - .2):
        teal.plate([(0, 0, z), (back, 0, z), (back, top(back), z), (0, top(0), z)], .4)
    # Ground floor: booking windows either side of a dark door.
    for z in (-2.6, 2.6):
        black.box((.21, 1.6, z), (.02, 1.2, 1.8))
        for k in range(3):
            pale.box((.22, 1.2 + k * .35, z), (.01, .04, 1.6))
        brass.box((.3, 1.0, z), (.4, .08, 2.0))
        brass.box((.22, 2.25, z), (.04, .1, 2.0))
    black.box((.21, 1.25, 0), (.02, 2.5, 1.4))
    brass.box((.22, 2.55, 0), (.05, .12, 1.6))
    for z in (-.76, .76):
        brass.box((.22, 1.25, z), (.05, 2.5, .1))
    # The mezzanine balcony.
    deck, reach = DECK, 2.2
    node.shape(p.steel).box((reach / 2, deck - .15, 0), (reach, .3, length - .4))
    brass.box((reach / 2, deck - .02, 0), (reach - .05, .04, length - .5))
    glow.box((reach + .01, deck - .32, 0), (.03, .06, length - .6))
    brass.box((reach + .01, deck - .2, 0), (.05, .08, length - .4))
    for z in (-length / 2 + .7, -1.4, 1.4, length / 2 - .7):                          # stepped brackets against the wall
        for k in range(3):
            brass.box((.35 + k * .3, deck - .55 - k * .35, z), (.7 - k * .0, .3, .22), taper=(1, 1))
    for z in (-length / 2 + .3, length / 2 - .3):                                      # short rails at its ends only
        brass.tube((.2, deck, z), (reach - .1, deck, z), .03, sides=4)
        brass.tube((.2, deck + 1.0, z), (reach - .1, deck + 1.0, z), .03, sides=4)
        brass.tube((reach - .1, deck, z), (reach - .1, deck + 1.0, z), .03, sides=4)
    # Upper storey: a door onto the balcony, the station clock, a neon sign under the glass.
    black.box((.21, deck + 1.0, -2.4), (.02, 2.0, 1.2))
    brass.box((.22, deck + 2.05, -2.4), (.05, .1, 1.4))
    M.disc(bone, (.24, deck + 1.2, 1.6), 'x', .55, .04, sides=14)
    M.ring(brass, (.25, deck + 1.2, 1.6), 'x', .62, .1, .1, sides=14)
    black.box((0, 0, 0), (.02, .05, .4), rot=euler(x=30), at=(.27, deck + 1.28, 1.65))
    black.box((0, 0, 0), (.02, .3, .05), at=(.27, deck + 1.32, 1.6))
    if top(0) > deck + 2.4:
        for k in range(4):
            node.shape(p.neon_teal).box((.24, deck + 2.15, -.2 + k * .45 - 2.2), (.02, .22, .32))


def newsstand(node, p):
    """A newsstand kiosk (face on +x, 1.6 x 2.4 m, 2.7 m high): a striped awning over a counter of papers and
    magazines in racks, a dark doorway at its back corner."""
    wood, red, bone, brass, black, glow = (node.shape(m) for m in (p.wood, p.red, p.bone, p.brass, p.black, p.amber))
    wood.box((-.2, 1.0, 0), (1.2, 2.0, 2.4))
    wood.box((-.2, 2.45, 0), (1.3, .5, 2.5))
    for k in range(6):                                                                   # the awning
        (red if k % 2 else bone).box((0, 0, 0), (.9, .04, .42), rot=euler(z=-18), at=(.65, 2.35, -1.05 + k * .42))
    brass.box((.45, 1.0, 0), (.3, .08, 2.3))
    for row in range(3):                                                                 # racks of magazines
        for k in range(6):
            node.shape((p.red, p.bone, p.teal, p.brass)[(row + k) % 4]).box((.42, 1.25 + row * .28, -.95 + k * .38), (.04, .22, .28))
    black.box((.41, .5, 0), (.02, .8, 2.2))
    glow.box((.6, 2.18, 0), (.03, .05, 2.2))
    bone.box((.42, 2.45, 0), (.02, .3, 1.8))
    for k in range(5):
        black.box((.43, 2.45, -.7 + k * .35), (.01, .16, .2))


# ---------------------------------------------------------------- placing
def _floor_pops(chart, z0, z1):
    """(appears, x, z, kind) of every floor pop-in (a BeatSpawn sequence) standing between z0 and z1."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    out = []
    for seconds, row in sorted(chart.rows.items()):
        for target in row['targets']:
            if target['enemyType'] not in ('Normal', 'Tough', 'ChuckNorris'):
                continue
            if not target['enemySequence'].startswith('BeatSpawn'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            if level or abs(offset[1]) > .5:
                continue
            x, z = col * 3 + offset[0], seconds * SPEED + reach[target['distance']] + offset[2]
            if z0 <= z < z1:
                out.append((seconds, x, z, target['enemyType']))
    return out


def _emerge(world, index, appears, x, z, cx, cz, half=(.6, .6), crouch=True, kind='thug'):
    """A citizen behind the cover at (cx, cz) (`half`: its half size in x and z) comes round its lane-side edge
    onto (x, z), arriving as the enemy appears there. Behind low cover it starts crouched and rises."""
    s = 1 if cx > x else -1 if cx < x else (1 if x >= 0 else -1)
    if crouch:
        behind = (cx - x, -.95, cz - z + half[1] + .35)
    else:
        behind = (cx - x - s * (half[0] - .45), 0.0, cz - z + half[1] + .5)
    round_ = (cx - x - s * (half[0] + .4), 0.0, cz - z + half[1] + .3)
    path = [(behind, .35), (round_, .35), ((0.0, 0.0, 0.0), 0.0)]
    S._entrance(world, f'RaptureStepOut{index}', appears, x, z, path, kind)


def _views(chart):
    """[(t, x, y, z)]: where every enemy stands and the moments the player must see it there (when it appears, half
    a second later and when it is due), for keeping cover out of the line of sight."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    out = []
    for seconds, row in sorted(chart.rows.items()):
        for target, act in zip(row['targets'], row.get('acts', ())):
            if target['enemyType'] in ('FlyingBomb', 'Mounted Enemy'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            off = [float(v) for v in target['enemyOffset'].split(',')]
            x, y, z = col * 3 + off[0], level * 4 + off[1], seconds * SPEED + reach[target['distance']] + off[2]
            for t in sorted({seconds, seconds + .5, act[0]}):
                out.append((t, x, y, z))
    return out


def _in_view(views, cx, cz, half, top, lean=.4, bottom=0.0):
    """Whether a thing at (cx, cz) (`half`: half size in x and z, `top` high) stands between the player's eye (upright
    or leaning) and any enemy at a moment it must be seen."""
    for t, x, y, z in views:
        eye = t * SPEED
        if not eye + .5 < cz - half[1] and cz + half[1] < z - .3:
            continue
        for ex in (0.0, -lean, lean):
            for zz in (cz - half[1], cz, cz + half[1]):
                f = (zz - eye) / (z - eye)
                if not 0 < f < 1:
                    continue
                for h in (.3, 1.0, 1.7):
                    hy = 1.65 + (y + h - 1.65) * f
                    hx = ex + (x - ex) * f
                    if bottom < hy < top and abs(hx - cx) < half[0] + .35 * f + .05:
                        return True
    return False


def fit(world, where, chart, what):
    """Build this part of the route round the chart's enemies. Called by rapture.world_of before the shells and
    pads, after the places themselves."""
    p = world.p
    index = [FIRST]
    views = _views(chart)

    def entrance(appears, x, z, cx, cz, half, crouch=True, kind='thug'):
        _emerge(world, index[0], appears, x, z, cx, cz, half, crouch, kind)
        index[0] += 1

    def frame_clear(z, post=POST):
        return not any(_in_view(views, sx * post, z, (.35, .35), LINTEL + .9) for sx in (-1, 1)) and \
            not _in_view(views, 0.0, z, (post + .3, .4), LINTEL + .9, bottom=LINTEL - .05) and \
            all(abs(z - b) > 1.2 or abs(abs(a) - post) > 1.0 for a, b in world.spots)

    runs = [(rx, rz) for _, rx, rz in _runners(chart) if abs(rx) > .5] if getattr(chart, 'gallery_runs_clear', False) else []

    def dress(name, x, z, half, top, yaw=0.0, radius=.7):
        """A thing beside the lane unless somebody stands there or it would hide somebody (or, for a chart that asks,
        stand across the run of somebody running in from the side: they run 5 m in across the lane at their z)."""
        if abs(x) > arch_x(min(top, TUBE_TOP - .5)) - half[0] or _in_view(views, x, z, half, top):
            return False
        for rx, rz in runs:
            out = rx + (5.6 if rx > 0 else -5.6)
            if abs(rz - z) < half[1] + .7 and min(rx, out) - half[0] - .4 < x < max(rx, out) + half[0] + .4:
                return False
        return world.dress(name, x, z, yaw=yaw, radius=radius)

    # The bulkhead gates of the dive and the city: (z, bridge, screens, deck depth, pylons). The corridor's pillars
    # at 53.6 and 62.1 stand in plain frames, its duck in a bridge gate; the bridge at 74.5 carries the figure over
    # the corridor's end; at 96.1 the bulkhead from the dive into the city, its duck inside and a figure on it; at
    # 146.4 the station's footbridge over its duck (a figure over the lane); at 158.1 a frame round the next duck; at
    # 193.3 the last bridge of the city (a pair on it). Round an obstacle the pylons stand 2.65 m out (a gate);
    # elsewhere 3.4 m, under the figures' feet and out of the line to whoever stands beyond.
    # A chart may name its own gates (chart.gallery_gates: the same tuples, a sixth item True for one built only if
    # it hides nobody) and ask for plain frames round its dive's pillars wherever they hide nobody
    # (chart.gallery_frames): rapture_chart_r4 does both.
    gates = []
    spec = getattr(chart, 'gallery_gates', None) or R3_GATES
    # A seventh item `end` makes a bridge a landing out from one side's glass to x `end` (gate's `end`).
    for z, bridge, screens, deep, post, *more in spec:
        optional, end = (list(more) + [False, None][len(more):])[:2]
        if not where['dive'][0] < z < where['city'][1]:
            continue
        if optional and not frame_clear(z, post):
            continue
        tag = '' if end is None else f'End{int(round(end * 10))}'
        name = world.model(f'RaptureGate{"Bridge" if bridge else "Frame"}{"".join("L" if s < 0 else "R" for s in screens)}{int(deep * 10)}{int(post * 10)}{tag}',
                           gate, bridge=bridge, deep=deep or 2.0, screens=screens, post=post, end=end)
        world.put(name, 0, z)
        gates.append(z)
        if bridge:
            half = arch_x(DECK) - .1
            x0, x1 = (-half, half) if end is None else (-half, end) if end < 0 else (end, half)
            world.deck(x0, x1, z - deep / 2, z + deep / 2, DECK)

    city0 = where['city'][0]
    pillars = [float(row['time']) * SPEED + .5 for row in chart.beat_data() for o in row['obstacles']]
    if getattr(chart, 'gallery_frames', False):
        for z in pillars:
            if where['dive'][0] + 8 < z < city0 - 4 and all(abs(z - g) > 6.0 for g in gates) and frame_clear(z):
                world.put(world.model(f'RaptureGateFrame0{int(POST * 10)}', gate, bridge=False, deep=2.0, screens=(), post=POST), 0, z)
                gates.append(z)
    # The station's concourse: portals (two lamp pylons and a lintel, no collar) round the lane where the guards run
    # down it and round the pillars of its corridor, wherever they hide nobody; at least 6 m apart.
    # (and in the lighthouse hall, a deco portal round its first pillar, clear of the bathysphere the player boards)
    wanted = [z for z in pillars if z < where['lighthouse'][1] - 2 and abs(z - where['board']) > 4.0]
    wanted += [z for z in pillars if city0 + 30 < z < city0 + 60] + [city0 + dz for dz in (9.0, 12.5, 19.5, 23.0, 26.5, 30.0)]
    for z in wanted:
        if all(abs(z - g) > 6.0 for g in gates) and frame_clear(z):
            world.put(world.model('RaptureStationPortal', gate, collar=False), 0, z)
            gates.append(z)

    # The station of the express at the city's start: doors in the glass the first heavies run out of, booths,
    # lamp pylons with benches between them, the station office with its mezzanine on the left.
    for t, x, z in _runners(chart):
        if city0 <= z < city0 + 12 and abs(x) > 2:
            world.side(world.model('RaptureSideDoor', side_door), 1 if x > 0 else -1, HALL_DOOR, z + .1)
    world.side(world.model('RaptureStationOffice', office, out=6.8), -1, 6.8, city0 + 27.8)
    world.deck(-6.8, -6.8 + 2.2, city0 + 27.8 - 4.3, city0 + 27.8 + 4.3, DECK)
    pylon = world.model('RaptureStationPylon', lamp_pylon)
    seat = world.model('RaptureStationBench', bench)
    for k, dz in enumerate((10.0, 18.0, 26.0, 34.0, 50.0, 58.0)):
        for side in (-1, 1):
            if side < 0 and 20.0 < dz < 36.0:
                continue
            dress(pylon, side * 4.9, city0 + dz, (.35, .35), 4.4, radius=1.0)
            if k % 2 == 0:
                dress(seat, side * 5.6, city0 + dz + 4.0, (.5, .9), 1.0, yaw=0 if side < 0 else 180, radius=1.2)

    # The dock: the two in front of its bulkhead come out of its side hatches.
    from .rapture_world import HATCH_X
    wall = where['dock'] - 1.6 - .5
    pops = _floor_pops(chart, where['dive'][0], where['dock'] - 1.0)
    for appears, x, z, kind in pops:
        if wall - 4.0 < z < wall:
            hx = HATCH_X if x > 0 else -HATCH_X
            path = [((hx - x, 0.0, wall + .9 - z), .45), ((hx - x, 0.0, wall - .3 - z), .45), ((0.0, 0.0, 0.0), 0.0)]
            S._entrance(world, f'RaptureStepOut{index[0]}', appears, x, z, path, 'thug')
            index[0] += 1

    # Cover beside every floor figure from the dive to the dock: luggage, carts, fallen benches, the station's
    # booths, the city's kiosks; each figure comes out from behind its cover.
    covers = {'luggage': [world.model(f'RaptureLuggage{k}', luggage, variant=k) for k in range(3)],
              'cart': world.model('RaptureCart', cart), 'fallen': world.model('RaptureBenchFallen', bench, fallen=True),
              'booth': world.model('RaptureBooth', booth), 'news': world.model('RaptureNewsstand', newsstand),
              'vending': world.model('RaptureVendingCity', I.vending_clown)}
    tops = {'luggage': 1.4, 'cart': 1.35, 'fallen': 1.05, 'booth': 3.7, 'news': 2.75, 'vending': 3.9}
    used = []
    for k, (appears, x, z, kind) in enumerate(pops):
        s = 1 if x > 0 else -1
        if wall - 4.0 < z < wall:                              # beside the hatches: a cart left at the dock
            for cx, cz in ((x + s * 1.4, z - .4), (x + s * 1.5, z + .6), (x - s * 1.2, z + .5)):
                if dress(covers['cart'], cx, cz, (.5, .9), 1.35, yaw=10 * s):
                    break
            continue
        low = [('luggage', x + s * 1.2, z + 1.1, (.7, .6)), ('fallen' if k % 3 == 1 else 'cart', x + s * 1.3, z + 1.2, (.6, .9)),
               ('luggage', x + s * 1.5, z + .3, (.7, .6)), ('luggage', x + s * .5, z + 1.5, (.7, .6)),
               ('cart', x + s * 1.6, z - .2, (.5, .9)), ('luggage', x + s * 1.3, z + 2.2, (.7, .6))]
        if abs(x) < 1.6:                                       # in the lane: a cart beside it, toward the nearer side
            options = [('cart', x + s * 1.4, z + .9, (.5, .9)), ('luggage', x - s * 1.3, z + 1.0, (.7, .6)),
                       ('luggage', x + s * 1.6, z + .2, (.7, .6)), ('luggage', x - s * 1.6, z + .2, (.7, .6)),
                       ('fallen', x + s * 1.5, z + 1.6, (.6, .9))]
        elif city0 + 8 <= z < city0 + 40 and abs(x) > 3.3:     # the station's booths
            options = [('booth', x + s * 1.4, z + 1.9, (1.1, 1.1))] + low
        elif abs(x) > 4.8:                                     # out at column 2: a kiosk at the glass
            options = [('news' if k % 2 else 'vending', x + s * 1.2, z + 1.5, (.55, 1.2))] + low
        else:
            options = low
        placed = None
        for cover, cx, cz, half in options:
            near = [(a, b, h, c) for a, b, h, c in used if abs(cx - a) < 1.4 and abs(cz - b) < 1.4]
            if near:                                           # a cover already there serves this figure too
                placed = near[0]
                break
            if any(abs(cz - g) < 1.4 + half[1] for g in gates):
                continue
            name = covers[cover][k % 3] if cover == 'luggage' else covers[cover]
            turn = (0 if s < 0 else 180) if cover in ('news', 'vending', 'booth') else (37 * k) % 50 - 25
            if dress(name, cx, cz, half, tops[cover], yaw=turn):
                placed = (cx, cz, half, cover)
                used.append(placed)
                break
        if placed:
            cx, cz, half, cover = placed
            entrance(appears, x, z, cx, cz, half, crouch=cover not in ('booth', 'news', 'vending'),
                     kind='gunman' if kind == 'Tough' else 'thug')
    world.gallery_gates = gates


HALL_DOOR = TUBE - .3
# The gates of the r3 chart (rapture_chart_r3): (z, bridge, screens, deck depth, pylons). The corridor's pillars at
# 53.6 and 62.1 stand in plain frames, its duck in a bridge gate; the bridge at 74.5 carries the figure over the
# corridor's end; at 96.1 the bulkhead from the dive into the city, its duck inside and a figure on it; at 146.4 the
# station's footbridge (a figure over the lane); at 158.1 a frame; at 193.3 the last bridge of the city (a pair on it).
R3_GATES = ((53.6, False, (), 0, POST), (56.1, True, (), 2.0, POST), (62.1, False, (), 0, POST),
            (74.5, True, (-1,), 2.0, WIDE), (96.1, True, (1,), 2.0, POST),
            (146.4, True, (), 3.0, POST), (158.1, False, (), 0, POST), (193.3, True, (-1, 1), 2.0, WIDE))


def _runners(chart):
    """(appears, x, z) where every runner (not a pop-in, guard or flyer) stands when it is due."""
    reach = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
    for seconds, row in sorted(chart.rows.items()):
        for target in row['targets']:
            if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy') or target['enemySequence'].startswith('BeatSpawn'):
                continue
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            yield seconds, col * 3 + offset[0], seconds * SPEED + reach[target['distance']] + offset[2]


# ---------------------------------------------------------------- views (tools/model_view.py)
def _view(fill, name, **more):
    root = Node(name)
    fill(root, Palette(True), **more)
    return root


def view_gate_bridge(modkit=True):
    return _view(gate, 'RaptureViewGateBridge', bridge=True, screens=(-1, 1))


def view_gate_frame(modkit=True):
    return _view(gate, 'RaptureViewGateFrame')


def view_luggage(modkit=True):
    root = Node('RaptureViewLuggage')
    p = Palette(True)
    for k in range(3):
        luggage(root.child(f'RaptureViewLuggage{k}', at=(k * 2.2 - 2.2, 0, 0)), p, variant=k)
    cart(root.child('RaptureViewCart', at=(0, 0, 2.5)), p)
    bench(root.child('RaptureViewBench', at=(2.5, 0, 2.5)), p, fallen=True)
    return root


def view_station(modkit=True):
    root = Node('RaptureViewStation')
    p = Palette(True)
    booth(root.child('RaptureViewBooth', at=(3.0, 0, 0)), p)
    lamp_pylon(root.child('RaptureViewPylon', at=(1.0, 0, -2.0)), p)
    bench(root.child('RaptureViewBenchUp', at=(1.0, 0, 1.5)), p)
    newsstand(root.child('RaptureViewNews', at=(-2.0, 0, 3.0)), p)
    side_door(root.child('RaptureViewDoor', at=(-3.0, 0, -3.0)), p)
    return root


def view_office(modkit=True):
    return _view(office, 'RaptureViewStationOffice')
