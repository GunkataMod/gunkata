"""The interiors of the level `rapture`: walls, furniture and fittings of the halls, the arcade, the theatre and the
founder's office, each a fill(node, p).

Things beside the lane have their face on +x and are placed on the left as they are, on the right with a yaw of 180
(docs/worlds.md). Nothing here is copied from any game asset; every shape is built in this file.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .rapture_models import disc, ring
from .rapture_palette import Palette


# ---------------------------------------------------------------- walls of the halls
def hall_bay(node, p, high=9.0, deep=8.0, door=False, holes=(), upper=(), gallery=False):
    """Eight metres of a hall's wall (face on +x): a teal wall with a cream dado, a fluted brass pilaster at each end
    rising to a stepped capital, a lit deco sconce between them (a fan of light), a frieze of chevrons under the
    cornice and a cornice that steps out. With `door`, a tall arched doorway in the middle, dark beyond.
    `holes` ((z0, z1) along the bay) are real doorways 3 m tall with a dark lobby behind, for somebody to come out
    of; `upper` (z of each) dark doors at the gallery level (4 m up); `gallery` moves the sconce up above a gallery
    that runs along the wall at 4 m."""
    if holes or upper or gallery:
        return _bay_with_doors(node, p, high, deep, holes, upper)
    teal, bone, brass, glow, black = (node.shape(m) for m in (p.teal, p.bone, p.brass, p.amber, p.black))
    teal.box((-.3, high / 2, 0), (.6, high, deep))
    bone.box((.05, .7, 0), (.12, 1.4, deep))                                     # the dado
    brass.box((.12, 1.45, 0), (.06, .08, deep))
    for z in (-deep / 2 + .4, deep / 2 - .4):                                    # pilasters
        brass.box((.2, high / 2, z), (.3, high, .7))
        for dz in (-.2, 0, .2):
            black.box((.36, high / 2, z + dz), (.02, high - 2.0, .05))
        brass.box((.3, high - .5, z), (.5, .6, 1.0), taper=(.8, .8))
        brass.box((.38, high - 1.0, z), (.6, .3, 1.1))
    brass.box((.25, high - .2, 0), (.6, .4, deep))                                # the cornice
    for k in range(int(deep / .8)):                                               # the chevron frieze
        z = -deep / 2 + .4 + k * .8
        for sign in (-1, 1):
            glow.box((0, 0, 0), (.02, .06, .45), rot=euler(x=sign * 35), at=(.06, high - .9, z + sign * .17))
    if door:
        black.box((.03, 2.0, 0), (.04, 4.0, 2.4))
        for k in range(9):                                                        # an arch over it
            a = pi * k / 8
            brass.box((.1, 4.0 + sin(a) * 1.25, cos(a) * 1.25), (.14, .22, .22))
        brass.box((.1, 2.0, -1.3), (.14, 4.0, .2))
        brass.box((.1, 2.0, 1.3), (.14, 4.0, .2))
    else:
        # The sconce: a half-round brass bowl throwing a fan of light up the wall.
        brass.dome((0, 0, 0), (.35, .4, .5), sides=8, bands=2, sweep=90, rot=euler(z=180), at=(.05, 3.0, 0))
        for k in range(5):
            a = radians(-50 + k * 25)
            glow.box((0, 0, 0), (.02, 1.2, .1), rot=euler(x=-(-50 + k * 25)), at=(.02, 3.0 + cos(a) * 1.1, sin(a) * 1.1))
        node.shape(p.pale).box((.08, 3.05, 0), (.06, .12, .6))


def _bay_with_doors(node, p, high, deep, holes, upper, door_high=3.0):
    """hall_bay with real doorways cut through the wall (a dark lobby behind each) and doors at the gallery level."""
    teal, bone, brass, glow, black = (node.shape(m) for m in (p.teal, p.bone, p.brass, p.amber, p.black))
    half = deep / 2
    cuts = sorted((max(-half, a), min(half, b)) for a, b in holes if b > -half and a < half)
    edges, z = [], -half
    for a, b in cuts:
        if a > z:
            edges.append((z, a))
        z = max(z, b)
    if z < half:
        edges.append((z, half))
    for a, b in edges:                                                           # the wall between the doorways
        teal.box((-.3, high / 2, (a + b) / 2), (.6, high, b - a))
        bone.box((.05, .7, (a + b) / 2), (.12, 1.4, b - a))
        brass.box((.12, 1.45, (a + b) / 2), (.06, .08, b - a))
    for a, b in cuts:                                                            # over each doorway, and the lobby
        teal.box((-.3, (door_high + high) / 2, (a + b) / 2), (.6, high - door_high, b - a))
        black.box((-1.9, door_high / 2, (a + b) / 2), (.1, door_high, b - a))
        black.box((-1.25, door_high + .05, (a + b) / 2), (1.3, .1, b - a))
        for end, sign in ((a, 1), (b, -1)):
            if -half < end < half:
                black.box((-1.25, door_high / 2, end - sign * .05), (1.3, door_high, .1))
                brass.box((.08, door_high / 2, end - sign * .08), (.16, door_high, .16))     # the jambs
        brass.box((.1, door_high + .12, (a + b) / 2), (.2, .24, b - a + .3))                 # the lintel
        for k in range(5):                                                                  # a lit fan over it
            ang = radians(30 + k * 30)
            glow.box((0, 0, 0), (.03, .7, .08), rot=euler(x=90 - (30 + k * 30)), at=(.08, door_high + .3 + sin(ang) * .4, (a + b) / 2 + cos(ang) * .4))
    blocked = lambda z, r: any(a - r < z < b + r for a, b in cuts)
    for z in (-half + .4, half - .4):                                            # pilasters, where no doorway is
        if blocked(z, .4):
            continue
        brass.box((.2, high / 2, z), (.3, high, .7))
        for dz in (-.2, 0, .2):
            black.box((.36, high / 2, z + dz), (.02, high - 2.0, .05))
        brass.box((.3, high - .5, z), (.5, .6, 1.0), taper=(.8, .8))
        brass.box((.38, high - 1.0, z), (.6, .3, 1.1))
    brass.box((.25, high - .2, 0), (.6, .4, deep))                                # the cornice
    brass.box((.06, 4.1, 0), (.12, .12, deep))                                    # the gallery's line on the wall
    for k in range(int(deep / .8)):                                               # the chevron frieze
        z = -half + .4 + k * .8
        for sign in (-1, 1):
            glow.box((0, 0, 0), (.02, .06, .45), rot=euler(x=sign * 35), at=(.06, high - .9, z + sign * .17))
    for z in upper:                                                               # doors onto the gallery
        black.box((.03, 5.35, z), (.04, 2.5, 1.4))
        brass.box((.08, 5.35, z - .78), (.12, 2.6, .16))
        brass.box((.08, 5.35, z + .78), (.12, 2.6, .16))
        brass.box((.08, 6.72, z), (.12, .2, 1.8))
        for k in range(3):
            glow.box((.1, 6.95 + k * .16, z), (.02, .06, 1.2 - k * .35))
    if not blocked(0, .8) and all(abs(z) > 1.2 for z in upper):                   # the sconce, up on the upper storey
        brass.dome((0, 0, 0), (.35, .4, .5), sides=8, bands=2, sweep=90, rot=euler(z=180), at=(.05, 6.0, 0))
        for k in range(5):
            ang = radians(-50 + k * 25)
            glow.box((0, 0, 0), (.02, 1.0, .1), rot=euler(x=-(-50 + k * 25)), at=(.02, 6.0 + cos(ang) * .9, sin(ang) * .9))
    if not blocked(0, .5):                                                        # and a small lamp under the gallery
        brass.box((.08, 2.3, 0), (.12, .5, .3))
        node.shape(p.pale).box((.16, 2.35, 0), (.04, .3, .2))


def ceiling(node, p, half=8.9, high=9.0, deep=8.0):
    """Eight metres of a hall's coffered ceiling over the lane, a lit strip down its middle."""
    node.shape(p.bone).box((0, high + .2, 0), (half * 2, .4, deep))
    for x in (-5.0, 0.0, 5.0):
        node.shape(p.brass).box((x, high - .1, 0), (.3, .3, deep))
    node.shape(p.brass).box((0, high - .1, deep / 2 - .15), (half * 2, .3, .3))
    node.shape(p.amber).box((0, high - .27, 0), (1.4, .04, deep - .6))


def chandelier(node, p):
    """A deco chandelier hanging from the ceiling: a stepped crown of lit tiers on a chain."""
    brass, glow, pale = node.shape(p.brass), node.shape(p.amber), node.shape(p.pale)
    brass.tube((0, 0, 0), (0, -2.0, 0), .04, sides=4)
    for k, (r, y) in enumerate(((1.1, -2.2), (.8, -2.7), (.45, -3.1))):
        brass.lathe((0, y - .12, 0), (0, y, 0), ((0, r * .9), (1, r)), sides=10)
        glow.lathe((0, y - .45, 0), (0, y - .12, 0), ((0, r * .6), (1, r * .88)), sides=10)
    pale.dome((0, -3.4, 0), (.18, .25, .18), sides=6, bands=2, sweep=180)


def big_banner(node, p, wide=7.0, long=5.0):
    """The welcome banner hung across the hall high over the lane (facing -z): deep red, a gold sunburst, the
    words of welcome as three rules of gold, gold tassels at its points."""
    red, gold = node.shape(p.red), node.shape(p.brass)
    gold.tube((-wide / 2 - .4, 0, 0), (wide / 2 + .4, 0, 0), .09, sides=6)
    pts = [(-wide / 2, -.1, 0), (wide / 2, -.1, 0), (wide / 2, -long, 0), (wide / 4, -long - .7, 0), (0, -long, 0), (-wide / 4, -long - .7, 0), (-wide / 2, -long, 0)]
    red.plate(pts, .06)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        gold.tube((a[0], a[1], -.05), (b[0], b[1], -.05), .06, sides=4)
    for k in range(11):
        ang = radians(180 + k * 18)
        gold.box((0, 0, 0), (.06, 1.1, .02), rot=euler(z=k * 18 - 90), at=(cos(ang) * .8, -1.0 + sin(ang) * .8 + .8, -.06))
    gold.dome((0, -.95, -.05), (.5, .5, .05), sides=10, bands=2, sweep=90)
    for k, w in enumerate((.75, .55)):
        gold.box((0, -2.5 - k * .8, -.06), (wide * w, .35, .02))
    for x in (-wide / 2, -wide / 4, wide / 4, wide / 2):
        gold.lathe((x, -long - (.7 if abs(x) < wide / 2 - .1 else 0) - .6, 0), (x, -long - (.7 if abs(x) < wide / 2 - .1 else 0), 0),
                   ((0, .16), (1, .03)), sides=6)


def welcome_sign(node, p, wide=9.0):
    """A neon sign of welcome on a deco frame over an archway (facing -z): a stepped board with a scalloped top,
    seven neon 'letters' as lit bars of different heights in two rows, a neon border and a star at each end.
    -> the node holding the lit tubes (the stage flickers it)."""
    board, brass = node.shape(p.black), node.shape(p.brass)
    board.box((0, 0, .1), (wide, 2.4, .2))
    board.box((0, 1.5, .1), (wide * .6, .8, .2))
    brass.box((0, -1.25, 0), (wide + .2, .12, .3))
    brass.box((0, 1.95, 0), (wide * .62, .12, .3))
    lit = node.child(node.name + 'Lit')
    neon = lit.shape(p.neon_pink)
    teal = lit.shape(p.neon_teal)
    for k in range(7):
        x = -wide * .38 + k * wide * .127
        h = (.9, 1.1, .8, 1.1, .9, 1.0, .85)[k]
        neon.box((x, -.2, -.02), (.12, h, .04))
        neon.box((x + .18, -.2 + h / 2 - .06, -.02), (.36, .1, .04))
        neon.box((x + .18, -.2 - h / 2 + .06, -.02), (.36, .1, .04))
    for k in range(4):
        teal.box((-wide * .2 + k * wide * .13, 1.5, -.02), (.5, .14, .04))
    for a, b in (((-wide / 2 + .1, -1.1), (wide / 2 - .1, -1.1)), ((-wide / 2 + .1, 1.1), (wide / 2 - .1, 1.1))):
        teal.tube((a[0], a[1], -.03), (b[0], b[1], -.03), .05, sides=4)
    for sx in (-1, 1):
        for k in range(4):
            teal.box((0, 0, 0), (.08, .8, .04), rot=euler(z=45 * k), at=(sx * (wide / 2 + .5), 0, -.02))
    return lit


def hatch_ring(node, p, y=9.0):
    """A round hatch in a hall's ceiling: a brass ring and lit bolts round a dark opening."""
    ring(node.shape(p.brass), (0, y - .05, 0), 'y', 1.2, .2, .25, sides=12)
    node.shape(p.black).lathe((0, y, 0), (0, y + .05, 0), ((0, 1.0), (1, 1.0)), sides=12)
    for k in range(8):
        a = 2 * pi * k / 8
        node.shape(p.amber).box((cos(a) * 1.3, y - .18, sin(a) * 1.3), (.1, .05, .1))


# ---------------------------------------------------------------- the arcade
def shopfront(node, p, sign='pink', variant=0, deep=8.0, high=9.0):
    """A shop of the arcade (face on +x): a deco front of teal and brass with a big window lit warm, a glass door,
    a stepped pediment over it holding a neon sign, posters in the window, an awning of brass slats."""
    teal, brass, glow, black, bone = (node.shape(m) for m in (p.teal, p.brass, p.amber, p.black, p.bone))
    neon = node.shape({'pink': p.neon_pink, 'teal': p.neon_teal, 'green': p.neon_green}[sign])
    teal.box((-.3, high / 2, 0), (.6, high, deep))
    black.box((.02, 1.8, -1.1), (.04, 2.6, 4.2))                                   # the window
    glow.box((.0, 1.8, -1.1), (.02, 2.4, 4.0))
    for z in (-2.5, -1.1, .3):
        brass.box((.06, 1.8, z), (.08, 2.7, .08))
    for k in range(3):                                                             # goods in the window: a stepped display
        black.box((.07, .7 + k * .55, -1.6 + k * .4), (.05, .35, 1.2))
    black.box((.02, 1.4, 2.5), (.04, 2.8, 1.4))                                     # the door, dark glass
    brass.box((.05, 1.4, 1.75), (.1, 2.9, .12))
    brass.box((.05, 1.4, 3.25), (.1, 2.9, .12))
    brass.box((.05, 2.88, 2.5), (.1, .12, 1.6))
    brass.box((.1, 3.5, 0), (.2, .12, 7.4))                                         # the awning's rail on the wall
    for k in range(6):                                                             # the awning's slats
        brass.box((0, 0, 0), (1.2, .06, 1.0), rot=euler(z=-12), at=(.6, 3.4 - k * .03, -3.6 + k * 1.2))
    # The pediment: a stepped board with the neon sign.
    black.box((.15, 5.0, 0), (.25, 1.6, 6.4))
    brass.box((.15, 5.95, 0), (.3, .3, 4.0))
    brass.box((.15, 6.3, 0), (.3, .4, 2.2))
    for k in range(6):
        h = (.8, 1.0, .7, 1.0, .9, .8)[(k + variant) % 6]
        neon.box((.3, 5.0, -2.5 + k * 1.0), (.04, h, .12))
        neon.box((.3, 5.0 + h / 2 - .06, -2.2 + k * 1.0), (.04, .1, .55))
    neon.box((.3, 4.18, 0), (.04, .08, 6.0))
    neon.box((.3, 5.82, 0), (.04, .08, 6.0))
    bone.box((.04, 2.3, -.4), (.02, .9, .6))                                        # posters in the window
    node.shape(p.red).box((.045, 2.3, -.4), (.02, .4, .4))


def vending_clown(node, p):
    """The city's goods vending machine (face on +x): a tall cabinet in red and cream with a lit window of goods,
    a coin panel and a tray, and on top a big grinning clown's head under a domed hat, its cheeks painted, its eyes
    lit; bulbs round the window."""
    red, bone, brass, black, glow, pale = (node.shape(m) for m in (p.red, p.bone, p.brass, p.black, p.amber, p.pale))
    red.box((0, 1.25, 0), (1.0, 2.5, 1.6))
    bone.box((.51, 1.45, -.15), (.02, 1.6, 1.0))
    black.box((.53, 1.5, -.15), (.02, 1.3, .8))
    for row in range(4):                                                           # goods on four shelves
        for k in range(3):
            node.shape((p.teal, p.brass, p.ember)[k]).box((.54, 1.0 + row * .32, -.42 + k * .27), (.03, .18, .14))
    for k in range(10):                                                            # bulbs round the window
        a = 2 * pi * k / 10
        pale.box((.55, 1.5 + sin(a) * .85, -.15 + cos(a) * .58), (.04, .07, .07))
    brass.box((.52, 1.35, .55), (.06, .7, .3))                                      # coin panel
    glow.box((.56, 1.55, .55), (.02, .1, .18))
    black.box((.52, .35, -.1), (.06, .3, .9))                                       # the tray
    brass.box((.0, 2.52, 0), (1.1, .08, 1.7))
    # The clown's head on top, turned to the lane: a big round face, nose, a huge grin, hat, ruff.
    head = node.child(node.name + 'Clown', at=(.1, 3.15, 0), rot=euler(y=90))
    head.shape(p.bone).dome((0, 0, 0), (.62, .62, .5), sides=10, bands=4, sweep=180)
    head.shape(p.red).dome((0, .02, .5), (.14, .14, .14), sides=8, bands=2, sweep=180)          # the nose
    head.shape(p.red).box((0, -.28, .44), (.62, .14, .1), taper=(1.3, 1))                       # the grin
    head.shape(p.white).box((0, -.25, .47), (.5, .06, .06))                                      # teeth
    for sx in (-1, 1):
        head.shape(p.amber).dome((sx * .22, .18, .44), (.09, .11, .06), sides=6, bands=2, sweep=180)   # lit eyes
        head.shape(p.black).box((0, 0, 0), (.2, .05, .06), rot=euler(z=sx * -15), at=(sx * .22, .35, .42))         # brows
        head.shape(p.red).dome((sx * .36, -.08, .36), (.12, .1, .06), sides=6, bands=2, sweep=180)    # cheeks
        head.shape(p.teal).dome((sx * .6, .1, 0), (.18, .2, .18), sides=6, bands=2, sweep=180)       # tufts of hair
    head.shape(p.red).lathe((0, .45, 0), (0, .95, 0), ((0, .4), (.6, .3), (1, .05)), sides=8)       # the hat
    head.shape(p.pale).dome((0, .97, 0), (.08, .08, .08), sides=5, bands=2, sweep=180)
    head.shape(p.white).lathe((0, -.72, 0), (0, -.52, 0), ((0, .45), (1, .62)), sides=10)          # the ruff
    return head


def wall_turret(node, p):
    """A security turret on a bracket on the wall (face on +x): a ribbed drum body on a swivel, twin barrels, a
    big warning lamp and a camera eye. -> the swivel node (the stage turns it, ticking)."""
    steel, black, brass = node.shape(p.steel), node.shape(p.black), node.shape(p.brass)
    steel.box((-.1, 3.4, 0), (.2, 1.2, .8))
    steel.box((.5, 3.4, 0), (1.0, .2, .3))
    swivel = node.child(node.name + 'Swivel', at=(1.0, 3.1, 0))
    swivel.shape(p.steel).lathe((0, -.1, 0), (0, .25, 0), ((0, .3), (1, .25)), sides=8)
    body = swivel.child(node.name + 'Body', at=(0, .6, 0))
    body.shape(p.steel).lathe((-.35, 0, 0), (.45, 0, 0), ((0, .3), (.2, .4), (.8, .4), (1, .25)), sides=10)
    for x in (-.2, .05, .3):
        body.shape(p.black).lathe((x - .03, 0, 0), (x + .03, 0, 0), ((0, .42), (1, .42)), sides=10)
    for dz in (-.12, .12):
        body.shape(p.black).tube((.4, -.05, dz), (1.2, -.05, dz), .06, sides=6)
        body.shape(p.steel).tube((1.15, -.05, dz), (1.25, -.05, dz), .08, sides=6)
    body.shape(p.ember).dome((0, .38, 0), (.16, .2, .16), sides=8, bands=2, sweep=180)         # the warning lamp
    body.shape(p.amber).dome((.43, .15, 0), (.08, .08, .08), sides=6, bands=2, sweep=180)       # the camera eye
    return swivel


def poster(node, p, kind=0):
    """A framed theatre poster on a wall (face on +x): a deco frame, a figure, a title band, stars."""
    brass, bone = node.shape(p.brass), node.shape(p.bone)
    accent = node.shape((p.red, p.teal, p.navy)[kind % 3])
    brass.box((.02, 2.2, 0), (.06, 2.5, 1.7))
    bone.box((.06, 2.2, 0), (.03, 2.3, 1.5))
    accent.box((.08, 2.5, 0), (.02, 1.5, 1.3))
    node.shape(p.black).box((.09, 2.55, 0), (.02, .9, .35))                          # a figure in silhouette
    node.shape(p.black).dome((.09, 3.1, 0), (.02, .18, .16), sides=6, bands=2, sweep=180)
    accent.box((.08, 1.5, 0), (.02, .3, 1.3))
    for k in range(3):
        node.shape(p.gold).box((.1, 1.15, -.4 + k * .4), (.02, .12, .12))


def leak(node, p, high=9.0):
    """Water pouring from a crack in the ceiling to a puddle on the floor beside the lane: a twisting sheet, a splash."""
    pale, cyan = node.shape(p.pale), node.shape(p.neon_teal)
    for k in range(6):
        y0, y1 = high - k * high / 6, high - (k + 1) * high / 6
        cyan.box((0, 0, 0), (.12, high / 6 + .05, .05), rot=euler(y=k * 25), at=(sin(k) * .05, (y0 + y1) / 2, 0))
    node.shape(p.black).box((0, 0, 0), (.9, .04, .4), rot=euler(y=30), at=(0, high + .02, 0))
    pale.lathe((0, .01, 0), (0, .03, 0), ((0, .9), (1, .7)), sides=10)
    for k in range(5):
        a = 2 * pi * k / 5
        pale.tube((0, .05, 0), (cos(a) * .4, .35, sin(a) * .4), .03, .01, sides=3)


# ---------------------------------------------------------------- the theatre
def proscenium(node, p, wide=10.0, high=8.0):
    """The theatre's stage (face on +x, the stage itself running back along -x): a raised wooden stage with a lit
    footlight row, a deco proscenium arch in gold with a stepped crown, red velvet curtains gathered to the sides,
    a backdrop of a painted night sea."""
    wood, gold, red, brass = node.shape(p.wood), node.shape(p.brass), node.shape(p.red), node.shape(p.brass)
    wood.box((-3.0, .6, 0), (6.0, 1.2, wide))
    for k in range(10):
        node.shape(p.amber).box((.02, 1.05, -wide / 2 + .5 + k * (wide - 1) / 9), (.04, .1, .25))
    for sz in (-1, 1):
        gold.box((.2, high / 2, sz * (wide / 2 + .5)), (.6, high, 1.0))
        for k in range(4):
            gold.box((.5, 1.5 + k * 1.6, sz * (wide / 2 + .5)), (.1, .2, 1.1))
        red.hull([[(-.2, 1.2, sz * wide / 2), (-.2, 1.2, sz * (wide / 2 - 1.6)), (-.6, 1.2, sz * (wide / 2 - 1.6)), (-.6, 1.2, sz * wide / 2)],
                  [(-.2, high - .2, sz * wide / 2), (-.2, high - .2, sz * (wide / 2 - 2.6)), (-.6, high - .2, sz * (wide / 2 - 2.6)), (-.6, high - .2, sz * wide / 2)]])
        gold.box((-.15, 3.0, sz * (wide / 2 - 1.5)), (.1, .2, .4))                    # the tie-backs
    gold.box((.2, high + .4, 0), (.6, .8, wide + 2.0))
    gold.box((.2, high + 1.2, 0), (.5, .8, wide * .6))
    gold.box((.2, high + 1.9, 0), (.4, .6, wide * .3))
    red.box((-.3, high - .5, 0), (.2, 1.0, wide))                                      # the pelmet
    for k in range(7):
        gold.box((-.18, high - 1.0, -wide / 2 + .7 + k * (wide - 1.4) / 6), (.06, .2, .5))
    node.shape(p.navy).box((-5.8, high / 2 + .6, 0), (.1, high - 1.2, wide))         # the backdrop: a night sea
    node.shape(p.pale).dome((-5.7, high - 1.6, wide * .2), (.05, .6, .6), sides=8, bands=2, sweep=180)
    for k in range(3):
        node.shape(p.teal).box((-5.72, 2.0 + k * .6, 0), (.04, .25, wide - k * 2))


def staircase(node, p, high=4.0, wide=3.0):
    """A grand staircase rising along the wall (face on +x): marble steps climbing toward +z to a landing, a brass
    balustrade with lit newel lamps, a red runner down the middle."""
    steps = 14
    for k in range(steps):
        y = (k + 1) * high / steps
        node.shape(p.white).box((0, y / 2, -6.0 + k * .5), (wide, y, .5))
        node.shape(p.red).box((0, y + .005, -6.0 + k * .5), (1.2, .02, .5))
    node.shape(p.white).box((0, high / 2, 1.5), (wide, high, 2.0))
    for k in range(steps + 4):
        z = -6.0 + k * .5
        y = min(high, (k + 1) * high / steps)
        node.shape(p.brass).tube((wide / 2 - .1, y, z), (wide / 2 - .1, y + .9, z), .03, sides=4)
    node.shape(p.brass).tube((wide / 2 - .1, high / steps + .9, -6.0), (wide / 2 - .1, high + .9, -6.0 + steps * .5), .06, sides=5)
    node.shape(p.brass).tube((wide / 2 - .1, high + .9, -6.0 + steps * .5), (wide / 2 - .1, high + .9, 2.5), .06, sides=5)
    for z, y in ((-6.2, 0), (2.5, high)):
        node.shape(p.brass).box((wide / 2 - .1, y + .6, z), (.3, 1.2, .3))
        node.shape(p.amber).dome((wide / 2 - .1, y + 1.4, z), (.22, .3, .22), sides=6, bands=2, sweep=180)


def plinth(node, p):
    """A round marble plinth for a plaster figure, its edge picked out in brass."""
    node.shape(p.white).lathe((0, 0, 0), (0, .9, 0), ((0, .6), (.15, .5), (.85, .45), (1, .55)), sides=10)
    node.shape(p.brass).lathe((0, .88, 0), (0, .94, 0), ((0, .58), (1, .58)), sides=10)


def spotlight(node, p, length=9.0):
    """A spotlight high on the theatre's wall throwing a cone of light down onto the stage (along -x and down)."""
    node.shape(p.steel).lathe((0, 0, 0), (-.6, -.3, 0), ((0, .25), (1, .35)), sides=8)
    node.shape(p.pale).lathe((-.6, -.3, 0), (-.62, -.31, 0), ((0, .3), (1, .3)), sides=8)


# ---------------------------------------------------------------- the office
def panelling(node, p, high=5.0, deep=8.0):
    """Eight metres of the office's wall (face on +x): dark wood panels in tall frames, a brass picture rail, a
    green-shaded lamp at each panel."""
    wood, brass = node.shape(p.wood), node.shape(p.brass)
    wood.box((-.3, high / 2, 0), (.6, high, deep))
    for k in range(4):
        z = -deep / 2 + 1.0 + k * 2.0
        wood.box((.05, high / 2 - .3, z), (.1, high - 1.6, 1.6))
        brass.box((.12, high / 2 - .3, z - .8), (.04, high - 1.6, .04))
    brass.box((.1, high - .6, 0), (.1, .1, deep))
    for z in (-2.0, 2.0):
        node.shape(p.green).dome((.4, 2.4, z), (.3, .2, .3), sides=8, bands=2, sweep=90)
        node.shape(p.amber).box((.4, 2.38, z), (.4, .03, .4))
        brass.tube((.0, 2.0, z), (.4, 2.4, z), .03, sides=4)


def desk(node, p):
    """The founder's desk (face on +x, the chair behind it on -x): a heavy wooden desk with a stepped front, a
    green blotter, a banker's lamp, a telephone, a ticker of papers; a high-backed leather chair."""
    wood, brass, green = node.shape(p.wood), node.shape(p.brass), node.shape(p.green)
    wood.box((0, .4, 0), (1.3, .8, 3.0))
    wood.box((.05, .45, 0), (1.25, .7, 2.6), taper=(1, .95))
    wood.box((0, .84, 0), (1.5, .08, 3.2))
    green.box((0, .89, 0), (.8, .02, 1.2))
    brass.tube((-.3, .9, 1.1), (-.3, 1.3, 1.1), .03, sides=4)
    green.box((-.3, 1.38, 1.1), (.25, .12, .5), taper=(.6, .9))
    node.shape(p.amber).box((-.3, 1.31, 1.1), (.2, .02, .45))
    node.shape(p.black).box((-.2, .95, -1.0), (.3, .12, .25))
    node.shape(p.black).box((-.2, 1.05, -1.0), (.08, .06, .35))
    node.shape(p.bone).box((0, 0, 0), (.35, .02, .45), rot=euler(y=15), at=(.2, .9, -.4))
    node.shape(p.green).box((-1.3, 1.2, 0), (.6, 2.4, 1.1))                       # the chair's high back
    node.shape(p.green).box((-1.0, .6, 0), (.8, .25, 1.0))
    brass.tube((-1.0, .48, 0), (-1.0, 0, 0), .05, sides=5)


def golf_bag(node, p):
    """A leather golf bag leaning on a stand with its clubs, a putter laid against it, balls on the carpet."""
    node.shape(p.wood).tube((0, 0, 0), (.15, 1.0, 0), .16, .15, sides=8)
    node.shape(p.brass).tube((.15, 1.0, 0), (.17, 1.05, 0), .17, sides=8)
    node.shape(p.red).tube((.02, .3, 0), (.05, .5, 0), .17, sides=8)
    for k in range(6):
        a = 2 * pi * k / 6
        x, z = .15 + cos(a) * .08, sin(a) * .08
        node.shape(p.steel).tube((x, 1.0, z), (x + .05, 1.5, z), .015, sides=3)
        node.shape(p.steel if k % 2 else p.wood).box((x + .08, 1.52, z), (.14, .06, .08))
    node.shape(p.steel).tube((.6, .02, .3), (.4, .9, .2), .015, sides=3)              # the putter
    node.shape(p.steel).box((.62, .03, .32), (.12, .05, .04))
    for k in range(3):
        node.shape(p.white).dome((.9 + k * .2, .02, -.2 + k * .15), (.04, .04, .04), sides=5, bands=2, sweep=180)


def photo_wall(node, p, high=3.2, wide=4.0):
    """A wall of pinned photographs and notes (face on +x): a cork board in a wooden frame, a dozen photographs and
    papers at angles, red string from pin to pin, a lamp over it."""
    node.shape(p.wood).box((0, high / 2 + .6, 0), (.12, high, wide))
    node.shape(p.bone).box((.07, high / 2 + .6, 0), (.03, high - .2, wide - .2))
    spots = []
    for k in range(14):
        y = 1.0 + (k * 37 % 11) / 11 * (high - .9)
        z = -wide / 2 + .4 + (k * 53 % 17) / 17 * (wide - .8)
        spots.append((y, z))
        node.shape(p.white if k % 3 else p.black).box((0, 0, 0), (.02, .35, .28), rot=euler(x=(k * 13) % 30 - 15), at=(.09, y, z))
        node.shape(p.ember).box((.11, y + .14, z), (.03, .04, .04))
    for (y0, z0), (y1, z1) in zip(spots, spots[3:] + spots[:3]):
        if abs(z1 - z0) < 2.2:
            node.shape(p.ember).tube((.12, y0 + .14, z0), (.12, y1 + .14, z1), .008, sides=3)
    node.shape(p.brass).tube((.0, high + .9, 0), (.4, high + .9, 0), .03, sides=4)
    node.shape(p.green).dome((.4, high + .85, 0), (.25, .15, .6), sides=8, bands=2, sweep=90)
    # Words scrawled huge across it in red paint, as strokes: three runs of jagged letters.
    for row, (y, n) in enumerate(((high + .1, 7), (high * .62, 5), (high * .3, 6))):
        for k in range(n):
            z = -wide / 2 + .5 + k * (wide - 1.0) / max(1, n - 1)
            for j in range(2):
                node.shape(p.ember).box((0, 0, 0), (.02, .5, .07), rot=euler(x=(25 if (k + j) % 2 else -25) + row * 5),
                                        at=(.1, y + (j - .5) * .15, z + j * .12))


def sea_window(node, p, high=7.0, wide=7.0):
    """A great round-headed window onto the sea (face on +x): brass mullions in a deco fan, the dark water beyond
    with a lit tower and fish."""
    brass, sea = node.shape(p.brass), node.shape(p.sea)
    sea.box((-.2, high / 2, 0), (.05, high, wide))
    for k in range(5):
        z = -wide / 2 + k * wide / 4
        brass.box((0, high / 2, z), (.15, high, .15))
    for y in (1.0, high * .55):
        brass.box((0, y, 0), (.15, .15, wide))
    for k in range(7):
        a = radians(15 + k * 25)
        brass.box((0, 0, 0), (.12, .12, 1.0), rot=euler(x=90 - (15 + k * 25)), at=(0, high + sin(a) * 1.6 - 1.6, cos(a) * 1.6))
    node.shape(p.amber).box((-.25, high * .5, wide * .2), (.04, high * .7, .6))
    node.shape(p.neon_teal).box((-.24, high * .4, -wide * .25), (.04, .1, .8))


# ---------------------------------------------------------------- views
def _view(fill, name, **more):
    root = Node(name)
    fill(root, Palette(True), **more)
    return root


def view_bay(modkit=True):
    root = _view(hall_bay, 'RaptureViewBay')
    hall_bay(root.child('Door', at=(0, 0, 8.0)), Palette(True), door=True)
    return root


def view_vending(modkit=True):
    return _view(vending_clown, 'RaptureViewVending')


def view_turret(modkit=True):
    return _view(wall_turret, 'RaptureViewTurret')


def view_shop(modkit=True):
    return _view(shopfront, 'RaptureViewShop')


def view_stage(modkit=True):
    return _view(proscenium, 'RaptureViewStage')


def view_office(modkit=True):
    root = _view(desk, 'RaptureViewDesk')
    golf_bag(root.child('Golf', at=(0, 0, 2.6)), Palette(True))
    photo_wall(root.child('Photos', at=(-2.0, 0, -4.0)), Palette(True))
    return root


def view_theatre(modkit=True):
    root = _view(theatre_bay, 'RaptureViewTheatre', box=True)
    cabinet(root.child('Cab', at=(0, 0, 6.0)), Palette(True))
    armchair(root.child('Chair', at=(1.5, 0, 8.0)), Palette(True))
    return root


def view_sign(modkit=True):
    root = Node('RaptureViewSign')
    p = Palette(True)
    welcome_sign(root, p)
    big_banner(root.child('Banner', at=(0, -2.0, 1.0)), p)
    return root


# ---------------------------------------------------------------- more of the theatre and the office
def theatre_bay(node, p, high=9.0, deep=8.0, box=False):
    """Eight metres of the theatre's wall (face on +x): red velvet panels in gilt frames, gold pilasters, a frieze
    of gilt fans; with `box`, a theatre box jutting out at the upper level with a red-draped front, a gilt rail and
    lamps, and a pair of masks (one laughing, one weeping) on a gilt plaque under it."""
    red, gold, black, glow = node.shape(p.red), node.shape(p.brass), node.shape(p.black), node.shape(p.amber)
    red.box((-.3, high / 2, 0), (.6, high, deep))
    for z in (-deep / 2 + .4, deep / 2 - .4):
        gold.box((.2, high / 2, z), (.35, high, .6))
        gold.box((.3, high - .6, z), (.55, .5, .9), taper=(.8, .8))
    for zc in (-2.0, 2.0):
        for y0, y1 in ((.4, 3.4), (4.6, 7.6)):
            for a, b in (((y0, zc - 1.2), (y0, zc + 1.2)), ((y1, zc - 1.2), (y1, zc + 1.2)), ((y0, zc - 1.2), (y1, zc - 1.2)), ((y0, zc + 1.2), (y1, zc + 1.2))):
                gold.tube((.04, a[0], a[1]), (.04, b[0], b[1]), .05, sides=4)
    gold.box((.2, high - .2, 0), (.5, .4, deep))
    for k in range(6):                                                                 # gilt fans under the cornice
        z = -deep / 2 + .8 + k * (deep - 1.6) / 5
        gold.dome((0, 0, 0), (.05, .5, .45), sides=6, bands=2, sweep=90, rot=euler(z=180), at=(.06, high - .5, z))
    if box:
        gold.box((.9, 4.1, 0), (1.8, .25, 3.6))                                          # the box's floor
        red.box((1.75, 4.6, 0), (.12, .9, 3.6))                                          # its draped front
        gold.tube((1.8, 5.1, -1.8), (1.8, 5.1, 1.8), .05, sides=5)
        for z in (-1.8, 1.8):
            gold.box((1.0, 5.6, z), (1.8, 3.2, .12))
            glow.dome((1.75, 5.25, z), (.12, .16, .12), sides=6, bands=2, sweep=180)
        red.box((.9, 7.0, 0), (1.9, .5, 3.8))                                             # the valance over it
        gold.box((.12, 3.0, 0), (.08, .9, 1.6))                                           # the plaque with the masks
        for k, dz in enumerate((-.4, .4)):
            node.shape(p.white).dome((0, 0, 0), (.06, .3, .26), sides=8, bands=2, sweep=90, rot=euler(z=-90), at=(.18, 3.0, dz))
            black.box((.25, 3.08, dz - .09), (.02, .05, .08))
            black.box((.25, 3.08, dz + .09), (.02, .05, .08))
            black.box((0, 0, 0), (.02, .05, .18), rot=euler(x=25 if k else -25), at=(.25, 2.86 + (.06 if k else -.06), dz))


def cabinet(node, p):
    """A tall deco drinks cabinet (face on +x): dark wood, a sunburst of brass on its doors, decanters on top."""
    wood, brass = node.shape(p.wood), node.shape(p.brass)
    wood.box((0, 1.0, 0), (.6, 2.0, 1.4))
    for k in range(7):
        a = radians(15 + k * 25)
        brass.box((0, 0, 0), (.02, .45, .04), rot=euler(x=90 - (15 + k * 25)), at=(.31, 1.1 + sin(a) * .35, cos(a) * .35))
    brass.box((.31, 1.1, 0), (.02, .1, .1))
    for k, z in enumerate((-.4, 0, .4)):
        node.shape(p.amber).lathe((0, 2.0, z), (0, 2.35 + .05 * k, z), ((0, .08), (.6, .08), (.75, .03), (1, .03)), sides=6)


def armchair(node, p):
    """A wing-backed leather armchair, facing +x."""
    green, wood = node.shape(p.green), node.shape(p.wood)
    green.box((0, .35, 0), (.8, .3, .9))
    green.box((-.38, .8, 0), (.2, 1.0, .9))
    for z in (-.42, .42):
        green.box((0, .6, z), (.8, .3, .14))
        green.box((-.3, 1.1, z), (.3, .5, .1))
    for x, z in ((.32, .38), (.32, -.38), (-.32, .38), (-.32, -.38)):
        wood.box((x, .1, z), (.08, .2, .08))


def rug(node, p):
    """A deco rug on the office floor: a border, a stepped medallion."""
    node.shape(p.red).box((0, .01, 0), (4.0, .012, 6.0))
    node.shape(p.brass).box((0, .016, 0), (3.6, .01, 5.6))
    node.shape(p.red).box((0, .02, 0), (3.3, .01, 5.3))
    for k, s in enumerate((2.2, 1.5, .8)):
        node.shape(p.teal if k % 2 == 0 else p.brass).box((0, .024 + k * .003, 0), (s, .01, s * 1.4))


# ---------------------------------------------------------------- the city's fittings: what says it is this city
def health_station(node, p):
    """A health station on a wall (face on +x): a tall white cabinet with a lit red cross in a roundel, a chrome
    funnel and a glass jar of red tonic, a deco crown with bulbs."""
    white, red, steel, brass = node.shape(p.white), node.shape(p.ember), node.shape(p.steel), node.shape(p.brass)
    white.box((.25, 1.4, 0), (.5, 2.8, 1.4))
    brass.box((.27, 2.9, 0), (.55, .2, 1.5), taper=(.8, .9))
    node.shape(p.pale).dome((.52, 2.1, 0), (.03, .42, .42), sides=10, bands=2, sweep=180)
    red.box((.56, 2.1, 0), (.03, .52, .14))
    red.box((.56, 2.1, 0), (.03, .14, .52))
    steel.lathe((.6, 1.25, -.35), (.6, 1.45, -.35), ((0, .06), (1, .16)), sides=8)
    node.shape(p.red).lathe((.55, .9, .3), (.55, 1.35, .3), ((0, .12), (.8, .12), (1, .06)), sides=8)
    for k in range(5):
        node.shape(p.amber).box((.55, 3.05, -.5 + k * .25), (.05, .08, .08))


def garden_kiosk(node, p, girl=None):
    """The kiosk where the city's gene tonics are sold (face on +x): an arched deco booth with a curved glass
    counter lit green, rows of glowing bottles, a scalloped canopy, and on its top corners two little statues of a
    small girl in a pinafore with her hands together."""
    teal, brass, green, pale = node.shape(p.teal), node.shape(p.brass), node.shape(p.neon_green), node.shape(p.pale)
    teal.box((-.4, 1.6, 0), (.8, 3.2, 3.2))
    brass.box((0, .5, 0), (.4, 1.0, 3.0))
    green.box((.21, .9, 0), (.02, .5, 2.6))
    for k in range(9):                                                           # arched top
        a = pi * k / 8
        brass.box((-.05, 3.2 + sin(a) * 1.4, cos(a) * 1.5), (.2, .3, .3))
    for row in range(3):
        for k in range(6):
            (green if (k + row) % 2 else pale).lathe((.05, 1.3 + row * .45, -1.2 + k * .48), (.05, 1.6 + row * .45, -1.2 + k * .48),
                                                    ((0, .08), (.7, .08), (1, .03)), sides=5)
    for k in range(6):                                                           # the scalloped canopy
        node.shape(p.red).dome((.35, 2.85, -1.25 + k * .5), (.35, .2, .26), sides=6, bands=2, sweep=90, rot=euler(z=180))
    if girl:
        for z in (-1.4, 1.4):
            statue = node.child(node.name + f'Girl{int(z > 0)}', at=(-.1, 3.2, z), rot=euler(y=90), scale=.9)
            girl(statue, p)
    node.shape(p.neon_green).box((.1, 4.9, 0), (.05, .3, 1.8))


def security_camera(node, p):
    """A security camera on a wall bracket (face on +x): a boxy deco housing with a round lens and a lamp, on a
    swivel. -> the swivel node (the stage sweeps it)."""
    node.shape(p.steel).box((.1, 4.2, 0), (.2, .5, .3))
    node.shape(p.steel).tube((.2, 4.2, 0), (.55, 4.2, 0), .05, sides=5)
    swivel = node.child(node.name + 'Swivel', at=(.6, 4.2, 0))
    swivel.shape(p.steel).box((.25, 0, 0), (.6, .3, .32))
    swivel.shape(p.brass).box((.0, 0, 0), (.1, .34, .36))
    swivel.shape(p.black).lathe((.55, 0, 0), (.62, 0, 0), ((0, .1), (1, .1)), sides=8)
    swivel.shape(p.amber).dome((.64, 0, 0), (.02, .07, .07), sides=6, bands=2, sweep=180)
    swivel.shape(p.ember).dome((.2, .17, 0), (.06, .06, .06), sides=5, bands=2, sweep=180)
    return swivel


def propaganda(node, p, kind=0):
    """A big propaganda poster on a wall (face on +x): a deco frame, a heroic profile in silhouette against a
    sunburst, bold bands where the slogan is, a gold seal."""
    brass, bone = node.shape(p.brass), node.shape(p.bone)
    ground = node.shape((p.red, p.teal, p.navy)[kind % 3])
    brass.box((.02, 2.6, 0), (.06, 3.4, 2.4))
    bone.box((.05, 2.6, 0), (.03, 3.2, 2.2))
    ground.box((.07, 2.9, 0), (.02, 2.2, 2.0))
    for k in range(9):
        a = radians(10 + k * 20)
        node.shape(p.gold).box((0, 0, 0), (.02, 1.1, .05), rot=euler(x=-(10 + k * 20) + 90), at=(.085, 2.4 + sin(a) * .6, cos(a) * .6))
    black = node.shape(p.black)
    black.box((.09, 2.9, .1), (.02, .9, .55))                                   # the head in profile, chin lifted
    black.box((.09, 3.15, .42), (.02, .25, .15))                                 # the nose
    black.box((.09, 2.35, 0), (.02, .5, 1.0))                                    # shoulders
    for k, w in enumerate((1.8, 1.2)):
        node.shape(p.red if kind % 3 else p.navy).box((.085, 1.5 - k * .35, 0), (.02, .22, w))
    node.shape(p.gold).dome((.09, 3.75, -.75), (.02, .18, .18), sides=8, bands=2, sweep=180)


def vita_chamber(node, p):
    """A revival chamber standing against the office wall (face on +x): a tall round booth of glass in a brass
    frame, lit teal inside, a stepped base, a lit crest over the door."""
    brass, teal, pale = node.shape(p.brass), node.shape(p.neon_teal), node.shape(p.pale)
    brass.lathe((0, 0, 0), (0, .3, 0), ((0, 1.0), (1, .9)), sides=12)
    teal.lathe((0, .3, 0), (0, 2.8, 0), ((0, .75), (1, .75)), sides=12)
    for y in (.3, 1.55, 2.8):
        M_ring(brass, (0, y, 0), 'y', .8, .1, .06)
    for k in range(6):
        a = 2 * pi * k / 6
        brass.box((cos(a) * .78, 1.55, sin(a) * .78), (.08, 2.5, .08))
    brass.lathe((0, 2.8, 0), (0, 3.4, 0), ((0, .9), (.5, .6), (1, .2)), sides=12)
    pale.dome((.75, 3.0, 0), (.05, .3, .3), sides=8, bands=2, sweep=180)
    node.shape(p.white).box((.3, 1.5, 0), (.05, 1.6, .4))                        # a figure of light inside


def putting_strip(node, p):
    """The founder's putting green on the office floor: a strip of green felt with a cup and a flag, balls, a putter."""
    node.shape(p.green).box((0, .015, 0), (1.2, .03, 5.0))
    node.shape(p.brass).box((0, .02, 0), (1.3, .02, 5.1))
    node.shape(p.black).lathe((0, .031, 2.0), (0, .034, 2.0), ((0, .08), (1, .08)), sides=8)
    node.shape(p.steel).tube((0, 0, 2.0), (0, 1.2, 2.0), .015, sides=3)
    node.shape(p.red).plate([(0, 1.2, 2.0), (0, 1.0, 2.0), (0, 1.1, 2.45)], .01)
    for k, z in enumerate((-1.6, -.9, .4)):
        node.shape(p.white).dome((.2 * (k - 1), .05, z), (.045, .045, .045), sides=5, bands=2, sweep=180)
    node.shape(p.steel).tube((.4, .03, -1.9), (.6, .9, -2.3), .015, sides=3)
    node.shape(p.steel).box((.4, .03, -1.85), (.12, .05, .04))


def M_ring(shape, centre, axis, radius, width, thick):
    ring(shape, centre, axis, radius, width, thick, sides=12)
