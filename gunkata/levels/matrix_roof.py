"""The roof's plant of System Failure: the structures raised enemies stand on and come out of on the office roof
(100 to 165 s), placed round the chart's own enemies. Called from matrix.world_of before matrix_places.roof.

A real office roof carries its machinery on steel: air handlers and condensers on raised dunnage platforms, pipe
racks with catwalks over the access ways, louvred screens round the plant, stair bulkheads and elevator penthouses,
and a sign frame or two. Everything here is derived from the chart at build time (World.chart.raised for the raised
shooters, the rows for the ones on the roof), so it follows the chart if an enemy moves:

- a dunnage platform (deck 4 m up, condensers on its back half, a caged ladder) under every raised shooter who
  stands alone on one side of the lane; a cooling-tower deck when it is the last of them;
- a pipe-rack catwalk across the lane under a wall of shooters before the screens, a billboard frame under one
  after them (its board stops short of the helicopter on the right);
- the plant screens' corridor for the kung-fu block: a louvred screen on the left and a low air handler on the right,
  1.75 m from the lane's middle, catwalks at 4 m on top of them carrying the block's raised shooters, a door frame
  at each mouth; the guards come down it;
- the roof-edge gate: two elevator penthouses with the building's name sign between them, catwalks along their
  inner faces and a maintenance platform under the sign, the roof's edge and the leap beyond;
- a stair bulkhead whose door opens for the first runner who comes out beside it, a penthouse door for another;
- condensers, exhaust fans, switchgear and duct risers beside every runner and pop-in on the roof that has nothing
  else near it, off the spots and the five metres runners run.

Every walkable deck is appended to World.decks, so matrix_places.pads stands no pole under the shooters on it.
Rules this obeys (docs/layout.md, docs/charting.md): no rail or box in front of a shooter's feet (an open lit edge);
a deck beside the lane keeps its inner edge 2.4 m out, where it cannot hide a shooter further along; nothing below
2.2 m within 1.6 m of the lane's middle, nothing on the five metres a runner runs; on the right while the
helicopter keeps station beside the roof, nothing above 3 m beyond x 7 and nothing above 6 m beyond x 4.
"""
from ..modelkit import Node
from .matrix_palette import SPEED

DECK = 4.0                  # every deck's top: the raised shooters stand 4 m up
EDGE = .6                   # a shooter's feet stand this far back from a deck's front edge
INNER = 2.4                 # the inner edge of a deck beside the lane (a shooter in column +/-1 stands 0.6 m in from it)
SCREEN = 1.75               # the corridor's walls, from the lane's middle
OUTER = 7.8                 # the outer edge of the plant, inside the parapet (8.6)
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
COVER_IN = 4.0              # a cover prop's inner face: 0.8 m clear of a runner in column +/-1


# ---------------------------------------------------------------- the chart's enemies on the roof
class Foe:
    """One enemy of the chart: where it acts (x, y, z), where and when it appears."""

    def __init__(self, seconds, target):
        col, level = (int(v) for v in target['placement'].split(','))
        offset = [float(v) for v in target['enemyOffset'].split(',')]
        self.kind, self.sequence = target['enemyType'], target['enemySequence']
        self.x, self.y = col * 3.0 + offset[0], level * 4.0 + offset[1]
        self.z = seconds * SPEED + REACH[target['distance']] + offset[2]
        self.runs = self.sequence.startswith('__Default')            # a runner or a guard: five metres down the lane
        self.cue = seconds
        self.appears = seconds - 1.25 if self.runs else seconds
        self.spawn = (self.x, self.z + 5.0) if self.runs else (self.x, self.z)


def foes(chart, z0, z1):
    out = []
    for seconds, row in sorted(chart.rows.items()):
        for target in row['targets']:
            if target['enemyType'] in ('FlyingBomb', 'Mounted Enemy'):
                continue
            foe = Foe(seconds, target)
            if z0 <= foe.z <= z1 or z0 <= foe.spawn[1] <= z1:
                out.append(foe)
    return out


def clusters(spots, gap=6.0):
    """Raised spots (x, y, z) grouped along the route: a new group where the next is more than `gap` metres on."""
    groups = []
    for spot in sorted(spots, key=lambda s: s[2]):
        if groups and spot[2] - groups[-1][-1][2] <= gap:
            groups[-1].append(spot)
        else:
            groups.append([spot])
    return groups


# ---------------------------------------------------------------- parts
def _post(shape, x, z, y0, y1, w=.24):
    shape.box((x, (y0 + y1) / 2, z), (w, y1 - y0, w))


def _deck(node, p, x0, x1, z0, z1, y=DECK, thick=.25, lit=None):
    """A grating deck, top at y; `lit`: 'front' (its -z edge, for a bridge), 'left'/'right' (its inner edge beside
    the lane): a lit strip under the open edge the player looks at, no rail."""
    steel, dark = node.shape(p.steel), node.shape(p.black)
    steel.box(((x0 + x1) / 2, y - thick / 2, (z0 + z1) / 2), (x1 - x0, thick, z1 - z0))
    k = z0 + .75
    while k < z1 - .3:
        dark.box(((x0 + x1) / 2, y + .004, k), (x1 - x0 - .12, .006, .05))
        k += 1.5
    amber = node.shape(p.amber)
    if lit == 'front':
        amber.box(((x0 + x1) / 2, y - thick - .03, z0 + .04), (x1 - x0 - .2, .05, .06))
    elif lit in ('left', 'right'):
        x = x1 - .04 if lit == 'left' else x0 + .04         # the left deck's inner edge is its +x edge
        amber.box((x, y - thick - .03, (z0 + z1) / 2), (.06, .05, z1 - z0 - .2))


def _rail_x(node, p, x0, x1, z, y=DECK):
    """A handrail along x at z (behind the shooters, never in front of them)."""
    s = node.shape(p.steel)
    s.box(((x0 + x1) / 2, y + 1.05, z), (x1 - x0, .05, .05))
    s.box(((x0 + x1) / 2, y + .55, z), (x1 - x0, .04, .04))
    x = x0
    while x <= x1 + .01:
        _post(s, x, z, y, y + 1.05, .05)
        x += 1.6


def _rail_z(node, p, x, z0, z1, y=DECK):
    s = node.shape(p.steel)
    s.box((x, y + 1.05, (z0 + z1) / 2), (.05, .05, z1 - z0))
    s.box((x, y + .55, (z0 + z1) / 2), (.04, .04, z1 - z0))
    z = z0
    while z <= z1 + .01:
        _post(s, x, z, y, y + 1.05, .05)
        z += 1.6


def _ladder(node, p, x, z, y1, along='x', cage=True):
    """A caged steel ladder from the roof to y1, its rungs across `along`, at (x, z)."""
    s = node.shape(p.steel)
    for side in (-.22, .22):
        dx, dz = (side, 0) if along == 'x' else (0, side)
        s.box((x + dx, y1 / 2, z + dz), (.05, y1, .05))
    y = .3
    while y < y1:
        s.box((x, y, z), (.46, .03, .03) if along == 'x' else (.03, .03, .46))
        y += .3
    if cage and along == 'x':                     # hoops round the climber, each a U fixed to the rails, and bars down it
        y = 2.2
        while y < y1 + .9:
            s.box((x, y, z - .37), (.56, .03, .03))
            for side in (-.25, .25):
                s.box((x + side, y, z - .19), (.03, .03, .4))
            y += .7
        for side in (-.25, 0.0, .25):
            s.box((x + side, (2.2 + y - .7) / 2, z - .37), (.025, y - .7 - 2.2, .025))


def _condenser(node, p, x, y, z, long=2.6, wide=1.5, high=1.3):
    """An air-cooled condenser: a grey box on a curb, two fan grilles on top."""
    s, dark = node.shape(p.steel), node.shape(p.black)
    s.box((x, y + .08, z), (wide + .2, .16, long + .2))
    s.box((x, y + .16 + high / 2, z), (wide, high, long))
    for k in (-1, 1):
        dark.lathe((x, y + .16 + high, z + k * long / 4), (x, y + .2 + high, z + k * long / 4), ((0, wide * .38), (1, wide * .38)), sides=8)
    for side in (-1, 1):
        dark.box((x + side * (wide / 2 + .005), y + .16 + high * .55, z), (.01, high * .6, long * .85))   # its coil faces


def _cooling_cell(node, p, x, y, z, side=1):
    """A packaged cooling tower: a box of pale panels, louvred intakes low, a fan stack on top."""
    b, s, dark = node.shape(p.bone), node.shape(p.steel), node.shape(p.black)
    b.box((x, y + 1.3, z), (2.4, 2.6, 2.6))
    for k in range(4):
        dark.box((x - side * 1.205, y + .3 + .22 * k, z), (.01, .08, 2.3))
    s.lathe((x, y + 2.6, z), (x, y + 3.5, z), ((0, 1.0), (.5, .95), (1, 1.05)), sides=10)
    dark.lathe((x, y + 3.5, z), (x, y + 3.52, z), ((0, .95), (1, .95)), sides=10)


# ---------------------------------------------------------------- the structures
def dunnage(node, p, side, x_in, z0, z1, legs_z, plant, spots):
    """A steel dunnage platform on one side of the lane, its deck 4 m up from |x| = x_in out to OUTER, from z0 to z1
    (local z): posts on two lines (the inner line a metre and more outside the runners' column), knee braces under
    the overhang, a caged ladder, a rail on its back and outer edges, plant on its outer half off every spot."""
    s = node.shape(p.steel)
    xo = side * OUTER
    xi = side * (x_in + 2.1)
    lo, hi = (xo, side * x_in) if side < 0 else (side * x_in, xo)
    _deck(node, p, lo, hi, z0, z1, lit='left' if side < 0 else 'right')
    for z in legs_z:
        for x in (xi, xo - side * .2):
            _post(s, x, z, 0, DECK - .25, .26)
        s.box(((xi + xo) / 2, DECK - .4, z), (abs(xo - xi), .3, .2))                   # the cross beam
        s.box((0, 0, 0), (.12, 1.9, .12), rot=_tilt(side), at=(xi - side * .7, DECK - 1.0, z))   # knee brace to the overhang
    s.box(((lo + hi) / 2, DECK - .4, z0 + .15), (hi - lo, .3, .2))                    # edge beams
    s.box(((lo + hi) / 2, DECK - .4, z1 - .15), (hi - lo, .3, .2))
    _rail_x(node, p, lo, hi, z1 - .05)
    _rail_z(node, p, xo - side * .05, z0 + .05, z1 - .05)
    _ladder(node, p, xo - side * .2, z0 - .3, DECK + 1.0)
    for kind, x, z in plant:
        if kind == 'condenser':
            _condenser(node, p, x, DECK, z)
        else:
            _cooling_cell(node, p, x, DECK, z, side)


def _tilt(side):
    from ..modelkit import euler
    return euler(z=side * 40)              # the top leans inward, toward the lane


def rack(node, p, x0, x1, z0, z1):
    """A pipe rack crossing the roof on two steel bents beyond the lane, a grating catwalk on top (4 m), its front
    edge open and lit; three pipes slung under the catwalk across the lane (3.1 to 3.5 m up) that drop to the roof
    beyond the bents; a rail on its far side, a caged ladder up the left bent."""
    s, dark = node.shape(p.steel), node.shape(p.black)
    _deck(node, p, x0, x1, z0, z1, lit='front')
    for x in (x0 + .25, x1 - .25):
        for z in (z0 + .25, z1 - .25):
            _post(s, x, z, 0, DECK - .25, .3)
        s.box((x, DECK - .45, (z0 + z1) / 2), (.3, .35, z1 - z0))
        s.box((x, 1.6, (z0 + z1) / 2), (.16, .16, z1 - z0 - .5))                      # the bent's tie
    for z in (z0 + .15, z1 - .15):
        s.box(((x0 + x1) / 2, DECK - .35, z), (x1 - x0, .2, .2))                       # the catwalk's stringers
    for x in (-5.0, -2.5, 0.0, 2.5, 5.0):
        s.box((x, DECK - .35, (z0 + z1) / 2), (.16, .2, z1 - z0))                       # and its joists
        dark.tube((x, DECK - .45, z0 + .4), (x, 2.95, z0 + .4), .02, sides=3)           # pipe hangers
        dark.tube((x, DECK - .45, z1 - .6), (x, 2.95, z1 - .6), .02, sides=3)
    for k, (z, r, paint) in enumerate(((z0 + .45, .2, p.steel), (z0 + 1.0, .14, p.bone), (z1 - .6, .24, p.steel), (z0 + 1.45, .1, p.green))):
        y = 2.95 + r
        shape = node.shape(paint)
        shape.tube((x0 - .4, y, z), (x1 + .4, y, z), r, sides=8)
        for x in (x0 - .4, x1 + .4):                                                   # down to the roof beyond the bents
            shape.tube((x, y, z), (x, 0, z), r, sides=8)
        for x in (-4.0, 0.0, 4.0):
            dark.tube((x - .1, y, z), (x + .1, y, z), r + .03, sides=8)                 # flanges
    _rail_x(node, p, x0, x1, z1 - .05)
    _ladder(node, p, x0 + .25, z0 - .3, DECK + 1.0)
    for x in (x0 + 2.0, 0.0, x1 - 2.0):
        node.shape(p.amber).box((x, DECK - .5, z0 + .12), (.3, .1, .14))              # lamps under the catwalk's front stringer


def corridor(node, p, z0, z1, fans):
    """The plant screens' corridor along the lane, local z 0 to `z1 - z0`: on the left a louvred screen 3 m high with
    a tall air handler behind it, on the right a long low air handler (2 m: the helicopter beside the roof stays in
    view over it); catwalks at 4 m along both, their inner edges open and lit, rails on their outer edges; a door
    frame at each mouth (posts at the screens, a lintel from 2.7 m up, a crossover on top); exhaust fans on the right
    catwalk behind its shooters (`fans`: local z)."""
    length = z1 - z0
    mid = length / 2
    s, dark, conc = node.shape(p.steel), node.shape(p.black), node.shape(p.concrete)
    amber = node.shape(p.amber)
    # The left: the screen, the air handler behind it, the catwalk between them on brackets from the handler.
    s.box((-SCREEN - .1, 1.5, mid), (.2, 3.0, length))
    y = .25
    while y < 2.9:
        dark.box((-SCREEN + .005, y, mid), (.01, .07, length - .3))                   # the louvre blades' shadows
        y += .22
    z = 0.0
    while z <= length:
        s.box((-SCREEN + .03, 1.5, z), (.08, 3.0, .14))                               # the screen's posts
        z += 3.0
    s.box((-SCREEN - .1, 3.03, mid), (.3, .06, length))                                # its cap
    k = 0
    z = 0.6
    while z < length - .6:
        long = min(7.4, length - .6 - z)
        high = 5.8 + .5 * (k % 2)
        conc.box((-6.1, high / 2, z + long / 2), (3.0, high, long))                     # an air handler, its face at -4.6
        for y in (1.4, 2.8, 4.2):
            dark.box((-4.595, y, z + long / 2), (.01, .05, long - .3))                  # its panel seams
        dark.box((-4.59, high - .9, z + long / 2), (.01, .9, long - 1.2))               # its intake louvre
        s.box((-6.1, high + .25, z + long / 2), (2.2, .5, long * .6))                   # fan housing on top
        k += 1
        z += long + .2
    _deck(node, p, -4.6, -INNER, 0, length, lit='left')
    z = 1.0
    while z < length:
        s.box((0, 0, 0), (.1, 1.4, .1), rot=_tilt(-1), at=(-3.9, DECK - .85, z))      # brackets from the handler's face
        z += 3.0
    # The right: the low air handler and its catwalk on posts.
    conc.box((3.18, 1.0, mid), (2.86, 2.0, length))
    for y in (.65, 1.3):
        dark.box((SCREEN - .005, y, mid), (.01, .05, length - .3))
    z = 1.5
    while z < length - 1:
        dark.box((SCREEN - .006, 1.0, z), (.01, 1.6, .9))                             # access doors along it
        dark.box((3.18, 2.005, z), (2.4, .01, .9))
        z += 4.0
    _deck(node, p, INNER, 4.6, 0, length, lit='right')
    z = .4
    while z < length:
        _post(s, 4.45, z, 2.0, DECK - .25, .16)
        z += 4.0
    _rail_z(node, p, 4.55, 0, length)
    for z in fans:
        _fan(node, p, 4.0, DECK, z)
    # The mouths: a door frame at each, the crossover on top of it.
    for z in (0.0, length):
        for side in (-1, 1):
            s.box((side * (SCREEN + .15), 1.35, z), (.3, 2.7, .3))
        s.box((0, 3.35, z), (2 * SCREEN + .6, 1.3, .3))                               # the lintel, from 2.7 m up
        _deck(node, p, -INNER, INNER, z - .55, z + .55)
        amber.box((0, 2.66, z - .16), (2 * SCREEN - .2, .06, .02))                     # lit under its edge
        dark.box((-1.0, 3.25, z - .155), (1.1, .4, .01))                               # a plate: PLANT / NO ACCESS
        node.shape(p.pale).box((-1.0, 3.25, z - .16), (.9, .08, .01))


def _fan(node, p, x, y, z):
    """A roof exhaust fan on its curb (1.3 m)."""
    s, dark = node.shape(p.steel), node.shape(p.black)
    s.box((x, y + .25, z), (1.0, .5, 1.0))
    s.lathe((x, y + .5, z), (x, y + 1.3, z), ((0, .42), (.6, .55), (1, .3)), sides=8)
    dark.lathe((x, y + .7, z), (x, y + .76, z), ((0, .56), (1, .56)), sides=8)


def billboard(node, p, parts, z0, z1, board, posts):
    """A rooftop billboard frame straddling the roof: legs beyond the lane, catwalks along the foot of the board at
    4 m (`parts`: their x extents; where a shooter further along looks past the frame the catwalk is broken and its
    ends hang from the board), their front edges open and lit; the board above from 5.4 to 10.4 m (`board`: its x
    extent) on a lattice of posts behind (`posts`: their x) with raking struts down to the roof; lamps on arms from
    the catwalks' back rails shining up at it."""
    s, dark = node.shape(p.steel), node.shape(p.black)
    zb = z1 + .35
    left, right = parts[0][0], parts[-1][1]
    for x0, x1 in parts:
        _deck(node, p, x0, x1, z0, z1, thick=.2, lit='front')
        _rail_x(node, p, x0, x1, z1 - .05)
        for x, outer in ((x0, x0 == left), (x1, x1 == right)):
            inward = .2 if x == x0 else -.2
            if outer:
                for z in (z0 + .2, z1 - .2):
                    _post(s, x + inward, z, 0, DECK - .2, .26)
                s.box((x + inward, 1.8, (z0 + z1) / 2), (.14, .14, z1 - z0))
            else:
                for z in (z0 + .1, z1 - .1):
                    s.box((x + inward / 2, (DECK + 5.4) / 2, z), (.05, 5.4 - DECK, .05))     # hangers from the board
        for x in [x0 + (k + .5) * (x1 - x0) / max(1, round((x1 - x0) / 3.0)) for k in range(max(1, round((x1 - x0) / 3.0)))]:
            s.tube((x, DECK + 1.05, z1 - .05), (x, DECK + 1.5, zb - .9), .04, sides=4)           # lamp arms
            node.shape(p.amber).box((x, DECK + 1.55, zb - .95), (.35, .14, .25))
    _ladder(node, p, left + .2, z0 - .3, DECK + 1.0)
    b0, b1 = board
    for x in posts:                                                                       # the lattice behind the board
        s.box((x, 7.2, zb + .3), (.18, 6.4, .18))
        s.box((x, 7.2, zb + .9), (.12, 6.4, .12))
        s.box((0, 0, 0), (.06, 2.2, .06), rot=_rot_x(28), at=(x, 6.0, zb + .6))
        s.box((0, 0, 0), (.08, 4.6, .08), rot=_rot_x(-34), at=(x, 2.0, zb + 1.9))       # raking strut down to the roof
        s.box((x, DECK + .02, zb + .6), (.3, .14, 1.0))                                   # its foot on the frame
    node.shape(p.pale).box(((b0 + b1) / 2, 7.9, zb), (b1 - b0, 5.0, .2))                 # the board, lit
    w = b1 - b0
    dark.box((b0 + w * .34, 8.7, zb - .11), (w * .58, 1.1, .01))                         # an advert: a line of type,
    dark.box((b0 + w * .28, 7.4, zb - .11), (w * .46, .55, .01))                         # a smaller one,
    node.shape(p.ember).box((b0 + w * .82, 8.0, zb - .11), (w * .2, 3.0, .01))           # a red block with a phone in it
    dark.box((b0 + w * .82, 8.0, zb - .12), (w * .06, 1.6, .01))
    s.box(((b0 + b1) / 2, 10.45, zb), (w + .2, .12, .3))
    s.box(((b0 + b1) / 2, 5.35, zb + .1), (w, .12, .3))                                   # the board's bottom chord


def _ray_span(lx, lz, z_from, z_to, y_min, y_max=99.0):
    """The x extent of the lines from the player's eyes (upright or leaning 0.4 m) to the head of a shooter 4 m up at
    (lx, lz), seen as he appears 12 m ahead and half a second later, where they pass between z_from and z_to at
    heights from y_min to y_max; None if they do not."""
    xs = []
    for start in (lz - 12.0, lz - 10.5):
        for k in range(41):
            f = k / 40
            z = start + (lz - start) * f
            for top in (5.04, 5.64):
                y = 1.65 + (top - 1.65) * f
                if z_from <= z <= z_to and y_min <= y <= y_max:
                    xs.extend(e + (lx - e) * f for e in (-.45, 0, .45))
    return (min(xs) - .15, max(xs) + .15) if xs else None


def _rot_x(angle):
    from ..modelkit import euler
    return euler(x=angle)


def gate(node, p, z0, z1, decks, sign, doors):
    """The roof-edge gate, local z 0 at the roof's... (z0, z1: local): two elevator penthouses 6 m high either side of
    the lane (inner faces at 4.9 m), the building's name on a sign between them (`sign`: (z, y0, y1)), catwalks along
    their inner faces at 4 m and a maintenance platform hung under the sign (`decks`: (x0, x1, z0, z1)), doors in
    their inner faces (`doors`: (side, z)), a caged ladder up each front."""
    s, dark, conc, bone = node.shape(p.steel), node.shape(p.black), node.shape(p.concrete), node.shape(p.bone)
    long = z1 - z0
    for side in (-1, 1):
        conc.box((side * 6.6, 3.0, (z0 + z1) / 2), (3.4, 6.0, long))
        bone.box((side * 6.6, 6.05, (z0 + z1) / 2), (3.6, .12, long + .2))
        for y in (1.6, 3.2, 4.8):
            dark.box((side * 4.895, y, (z0 + z1) / 2), (.01, .05, long - .4))
        dark.box((side * 6.6, 4.9, z0 - .005), (2.4, .9, .01))                         # the machine room's louvre
        _ladder(node, p, side * 5.3, z0 - .3, DECK + 1.0)
        s.box((side * 6.6, 7.0, z0 + 2.0), (.3, 2.0, .3))                              # a vent stack and a mast on each roof
        s.tube((side * 7.4, 6.1, z1 - 2.0), (side * 7.4, 10.5, z1 - 2.0), .05, sides=4)
        node.shape(p.ember).box((side * 7.4, 10.55, z1 - 2.0), (.12, .12, .12))
    for side, z in doors:
        dark.box((side * 4.89, 1.1, z), (.02, 2.2, 1.1))                               # a steel door, dark: the stair behind it
        node.shape(p.amber).box((side * 4.85, 2.45, z), (.08, .1, .3))
    for x0, x1, d0, d1, kind in decks:
        _deck(node, p, x0, x1, d0, d1, lit={'left': 'left', 'right': 'right'}.get(kind, 'front'))
        if kind in ('left', 'right'):
            side = -1 if kind == 'left' else 1
            z = d0 + .6
            while z < d1:
                s.box((0, 0, 0), (.1, 1.6, .1), rot=_tilt(side), at=(side * 4.3, DECK - .85, z))   # brackets from the wall
                z += 2.5
        elif kind == 'centre':
            for x in (x0 + .1, x1 - .1):
                for z in (d0 + .1, d1 - .1):
                    s.box((x, (DECK + sign[1]) / 2, z), (.05, sign[1] - DECK, .05))      # hangers from the sign's truss
    zs, y0, y1 = sign
    s.box((0, y0 - .15, zs), (9.8, .3, .5))                                            # the truss between the penthouses
    s.box((0, y0 - .15, zs + .6), (9.8, .3, .3))
    for side in (-1, 1):
        s.box((side * 4.75, (y0 + y1) / 2, zs + .3), (.3, y1 - y0 + .6, .3))           # the sign's posts
    dark.box((0, (y0 + y1) / 2, zs), (9.2, y1 - y0, .25))                              # the sign: a dark board,
    lit = node.shape(p.pale)
    for k in range(8):                                                                 # its name in lit letters
        w = .78 if k % 3 else .9
        lit.box((-3.85 + k * 1.1, (y0 + y1) / 2 + .2, zs - .14), (w, (y1 - y0) * .5, .03))
        dark.box((-3.85 + k * 1.1 + (.12 if k % 2 else -.1), (y0 + y1) / 2 + .2, zs - .16), (.18, (y1 - y0) * .2, .01))
    node.shape(p.amber).box((0, y0 + .25, zs - .14), (8.6, .07, .03))
    node.shape(p.green).box((0, y0 + .5, zs - .14), (8.6, .2, .03))


def stair_house(node, p):
    """A stair bulkhead (3.4 m along the lane, 3.0 m across, 3.2 m high), its door on the +x face toward the lane;
    the door's leaf is staged on its own (door_leaf)."""
    node.shape(p.concrete).box((-1.5, 1.6, 0), (3.0, 3.2, 3.4))
    node.shape(p.bone).box((-1.5, 3.25, 0), (3.2, .1, 3.6))
    node.shape(p.black).box((.0, 1.1, 0), (.04, 2.2, 1.1))                             # the doorway: dark inside
    node.shape(p.steel).box((.02, 2.27, 0), (.06, .1, 1.3))
    node.shape(p.amber).box((.08, 2.55, 0), (.1, .12, .3))
    node.shape(p.steel).box((-.6, 3.6, -1.0), (.5, .7, .5))                            # a vent on its roof


def door(world, name, appears, x, z, side, inset=0.0):
    """The leaf of a door in a wall facing the lane at (x, z), side -1 left / 1 right: it swings in 0.45 s before
    the runner beside it appears, and shuts behind him (it ends the run shut)."""
    p = world.p
    root = Node(name)
    signal = name + 'Opens'
    hinge = root.child(name + 'Leaf', at=(0, 0, -.55))
    hinge.shape(p.steel).box((.03, 1.08, .55), (.05, 2.16, 1.08))
    hinge.shape(p.black).box((.06, 1.0, .95), (.02, .06, .14))
    opens = appears - .45
    hinge.tween(signal, [('R', (0, 0, 0), (0, -100, 0), .35), ('W', 1.6), ('R', (0, -100, 0), (0, 0, 0), .6)])
    world.stage(root, signal, opens, x, z, wake=3.0, yaw=0 if side < 0 else 180, until=opens + 3.2)


# ---------------------------------------------------------------- cover beside the roof's runners and pop-ins
def _cover_condenser(node, p):
    _condenser(node, p, 0, 0, 0, long=2.4, wide=1.4, high=1.25)


def _cover_fan(node, p):
    node.shape(p.concrete).box((0, .2, 0), (1.6, .4, 1.6))
    _fan(node, p, 0, .4, 0)


def _cover_switchgear(node, p):
    s, dark = node.shape(p.steel), node.shape(p.black)
    s.box((0, .9, 0), (1.0, 1.8, 2.4))
    for z in (-.8, 0, .8):
        dark.box((-.505, 1.0, z), (.01, 1.5, .7))
    node.shape(p.amber).box((-.51, 1.6, -.8), (.01, .06, .1))
    s.box((0, 1.88, 0), (1.2, .08, 2.6))


def _cover_riser(node, p):
    s, dark = node.shape(p.steel), node.shape(p.black)
    s.box((0, .9, 0), (1.1, 1.8, 1.3))
    for y in (.5, 1.2):
        dark.box((0, y, 0), (1.12, .04, 1.32))
    s.box((0, 1.95, 0), (1.3, .3, 1.5), taper=(.7, .7))


COVERS = (('MatrixRoofCondenser', _cover_condenser, .85, 1.3, 1.45),       # (name, fill, half x, half z, height)
          ('MatrixRoofFan', _cover_fan, .8, .8, 1.7),
          ('MatrixRoofSwitchgear', _cover_switchgear, .6, 1.3, 1.92),
          ('MatrixRoofRiser', _cover_riser, .65, .75, 2.1))


# ---------------------------------------------------------------- placing it
class Plan:
    """What has been built on the roof: ground footprints (x0, x1, z0, z1, top) of bodies a runner could come out of."""

    def __init__(self, world):
        self.world = world
        self.bodies = []
        self.solid = []                 # (x0, x1, z0, z1) on the ground that a cover prop must keep out of
        self.spots = list(world.spots)  # the chart's own: where enemies stand and the five metres runners run

    def leg(self, x, z, half=.3):
        self.solid.append((x - half, x + half, z - half, z + half))

    def body(self, x0, x1, z0, z1, top, reserve=True, solid=True):
        self.bodies.append((min(x0, x1), max(x0, x1), z0, z1, top))
        if solid:
            self.solid.append((min(x0, x1), max(x0, x1), z0, z1))
        if reserve:                                        # keep matrix_places.roof's loose dressing off it
            world = self.world
            z = z0
            while z <= z1 + .01:
                x = min(x0, x1)
                while x <= max(x0, x1) + .01:
                    world.spots.append((x, z))
                    x += 1.5
                z += 1.5
            world.dressed.append(((x0 + x1) / 2, (z0 + z1) / 2))

    def near(self, x, z, reach=2.0):
        """Whether a body at least 1 m tall stands within `reach` of (x, z) at ground level."""
        for x0, x1, z0, z1, top in self.bodies:
            if top < 1.1:
                continue
            dx = max(x0 - x, 0, x - x1)
            dz = max(z0 - z, 0, z - z1)
            if (dx * dx + dz * dz) ** .5 <= reach:
                return True
        return False


def plant(world, where, clear=()):
    """Build the roof's plant round the chart's enemies; append every walkable deck to world.decks."""
    chart, p = world.chart, world.p
    if not hasattr(world, 'decks'):
        world.decks = []
    roof0, roof1 = where['roof']
    plan = Plan(world)
    everyone = foes(chart, roof0, roof1 + 6.0)
    ground = [f for f in everyone if f.y < .5]
    guards = [f for f in ground if f.kind == 'Shield' and f.spawn[1] < roof1 - 8.0]
    raised = sorted({(round(x, 2), round(y, 2), round(z, 2)) for x, y, z in chart.raised
                     if roof0 < z < roof1 and abs(y - DECK) < .05}, key=lambda s: s[2])
    under_heli = lambda z: any(a - 10 <= z <= b for a, b in clear)

    # The plant screens' corridor, round the guards of the kung-fu block.
    # One block only: a chart with several strike passages on the roof would stretch one corridor across all of
    # them, longer than a model stays drawn (it would vanish with the player still inside). The corridor goes round
    # the block with the most guards; guards more than 15 m apart are different blocks.
    if guards:
        blocks, run = [], []
        for f in sorted(guards, key=lambda f: f.spawn[1]):
            if run and f.spawn[1] - run[-1].spawn[1] > 15.0:
                blocks.append(run); run = []
            run.append(f)
        blocks.append(run)
        guards = max(blocks, key=len)
    lane = None
    if guards:
        first = min(f.spawn[1] for f in guards)
        last = max(f.spawn[1] for f in guards)
        z0 = first - 10.0
        before = [f.z for f in ground if f.kind != 'Shield' and abs(f.x) > 1.0 and f.z < first]
        if before:
            z0 = max(z0, max(before) + 1.0)
        inside = [s for s in raised if z0 < s[2] < last + 6.0 and abs(abs(s[0]) - 3.0) < .6]
        z1 = max([last + 2.5] + [s[2] + 2.0 for s in inside])
        beyond = [f.spawn[1] for f in ground if f.kind != 'Shield' and abs(f.x) < 1.0 and z1 - 1.0 <= f.spawn[1] <= z1 + 4.0]
        if beyond:
            z1 = max(last + 1.0, min(beyond) - 1.2)
        lane = (z0, z1)
        fans = [s[2] + 1.4 - z0 for s in inside if s[0] > 0]
        name = world.model('MatrixRoofScreens', corridor, z0, z1, fans)
        world.put(name, 0, z0)
        world.decks.append((-4.6, -INNER, z0, z1, DECK))
        world.decks.append((INNER, 4.6, z0, z1, DECK))
        plan.body(-SCREEN - .2, -OUTER, z0 - .2, z1 + .2, 6.0)
        plan.body(SCREEN, 4.6, z0 - .2, z1 + .2, 2.0)
        raised = [s for s in raised if s not in inside]

    # The rest of the raised shooters, in groups along the route.
    everything = list(raised)
    groups = clusters(raised)
    last_group = groups[-1] if groups else None
    for index, group in enumerate(groups):
        xs = [s[0] for s in group]
        zs = [s[2] for s in group]
        both = min(xs) < -1.2 and max(xs) > 1.2 or any(abs(x) < 1.2 for x in xs)
        if group is last_group and max(zs) > roof1 - 16.0:
            _gate(world, plan, group, ground, roof1)
        elif both:
            front, back = min(zs) - EDGE, max(zs) + 1.6
            if lane and front < lane[0]:
                x0, x1 = -OUTER + .2, OUTER - .2
                name = world.model(f'MatrixRoofRack{index}', rack, x0, x1, 0.0, back - front)
                world.put(name, 0, front)
            else:
                x0, x1 = -OUTER + .2, OUTER - .2
                board = (x0 - .4, x1 - .4)
                if under_heli(front):                        # the helicopter's rotor sweeps x 4.2 to 14 at 8 m
                    x1 = min(x1, max(xs) + 1.2)
                    board = (x0 - .4, min(3.8, x1 - .4))
                # Shooters further along who are seen past the frame: break the catwalk where the lines to them
                # cross its height, keep the lattice out of where they cross the space behind the board.
                later = [s for s in everything if back < s[2] < back + 13.0 and abs(s[0]) > 1.2]
                gaps = [g for g in (_ray_span(s[0], s[2], front, back, DECK - .35, DECK + .05) for s in later) if g]
                clear_behind = [g for g in (_ray_span(s[0], s[2], back, back + 3.5, 0.0, 5.4) for s in later) if g]
                parts = [(x0, x1)]
                for a, b in gaps:
                    parts = [piece for lo, hi in parts for piece in ((lo, min(hi, a)), (max(lo, b), hi)) if piece[1] - piece[0] > .3]
                parts = [(lo, hi) for lo, hi in parts if any(lo + .35 <= x <= hi - .35 for x in xs)]
                posts = [x for x in [board[0] + .3 + k * (board[1] - board[0] - .6) / 5 for k in range(6)]
                         if all(not a - .3 <= x <= b + .3 for a, b in clear_behind)]
                name = world.model(f'MatrixRoofBillboard{index}', billboard, [(lo, hi) for lo, hi in parts], 0.0, back - front, board, posts)
                world.put(name, 0, front)
                for lo, hi in parts:
                    world.decks.append((lo, hi, front, back, DECK))
                plan.body(x0, x0 + .5, front, back, DECK, reserve=False)
                plan.body(x1 - .5, x1, front, back, DECK, reserve=False)
                for x in (x0 + 1.0, x1 - 1.0):
                    for z in (front, back + 1.0):
                        world.spots.append((x, z))
                continue
            world.decks.append((x0, x1, front, back, DECK))
            for x in (x0 + .25, x1 - .25):
                plan.body(x - .3, x + .3, front - .3, back + .3, DECK, reserve=False)
                for z in (front, back + 1.0):
                    world.spots.append((x, z))
        else:
            side = -1 if xs[0] < 0 else 1
            x_in = max(INNER, min(abs(x) for x in xs) - 2.0)
            front = min(zs) - EDGE
            back = max(max(zs) + 2.0, front + 4.2)
            final = all(s[2] > (lane[1] if lane else 0) for s in group)
            pts = [(f.x, f.z) for f in ground] + [f.spawn for f in ground if f.runs]
            legs = _legs(front, back, side * (x_in + 2.1), pts)
            plant_on = []
            if final and abs(min(xs, key=abs)) > 4.5:      # a cooling-tower deck: two cells behind the shooter
                for k, z in enumerate((max(zs) + 1.7, max(zs) + 4.4)):
                    if z + 1.3 < back + 2.8:
                        plant_on.append(('cell', side * 6.3, z - front))
                back = max(back, plant_on[-1][2] + front + 1.5) if plant_on else back
                legs = _legs(front, back, side * (x_in + 2.1), pts)
            else:
                z = 1.6
                while z < back - front - 1.2:
                    plant_on.append(('condenser', side * 5.15, z))     # a metre behind the shooters' feet
                    z += 3.2
            name = world.model(f'MatrixRoofDunnage{index}', dunnage, side, x_in, 0.0, back - front,
                               [z - front for z in legs], plant_on, [])
            world.put(name, 0, front)
            lo, hi = (-OUTER, -x_in) if side < 0 else (x_in, OUTER)
            world.decks.append((lo, hi, front, back, DECK))
            plan.body(side * (x_in + 2.0), side * OUTER, front, back, .5, solid=False)
            for z in legs:
                plan.leg(side * (x_in + 2.1), z)
                plan.leg(side * (OUTER - .2), z)
            plan.leg(side * (OUTER - .2), front - .3, .5)

    # The stair bulkhead: its door opens for the first runner on the roof who comes out beside it.
    first = [f for f in ground if f.runs and f.kind != 'Shield' and abs(abs(f.x) - 3.0) < .6
             and roof0 + 12.0 < f.spawn[1] < roof0 + 40.0 and not plan.near(*f.spawn, reach=1.4)]
    if first:
        f = min(first, key=lambda f: f.appears)
        side = -1 if f.x < 0 else 1
        face = side * (abs(f.x) + .7)
        world.put(world.model('MatrixRoofStairHouse', stair_house), face, f.spawn[1], yaw=0 if side < 0 else 180)
        door(world, 'MatrixRoofStairDoor', f.appears, face, f.spawn[1], side)
        plan.body(face, face + side * 3.0, f.spawn[1] - 1.7, f.spawn[1] + 1.7, 3.2)
    else:
        world.put(world.model('MatrixRoofStairHouse', stair_house), -3.9, roof0 + 2.0)

    # A runner who comes straight down the middle of the lane appears beside a low skylight at the lane's edge.
    for f in ground:
        x, z = f.spawn
        if not (f.runs and f.kind != 'Shield' and abs(x) < .6 and roof0 + 8 < z < roof1 - 4):
            continue
        if (lane and lane[0] - 2 < z < lane[1] + 2) or plan.near(x, z, 1.8):
            continue
        for side in (1, -1):
            cx = side * 2.05
            if all(abs(px - cx) > .75 or abs(pz - z) > 1.2 for px, pz in plan.spots if (px, pz) != (x, z)) and \
                    _clear_of(plan, cx, z, .45, .9, f):
                world.put(world.model('MatrixRoofSkylight', skylight), cx, z)
                plan.body(cx - .45, cx + .45, z - .9, z + .9, 1.15)
                break

    # Cover beside every runner and pop-in on the roof that has nothing near it where it appears.
    covers = [world.model(name, fill) for name, fill, *_ in COVERS]
    k = 0
    for f in sorted(ground, key=lambda f: f.spawn[1]):
        x, z = f.spawn
        if f.kind == 'Shield' or abs(abs(x) - 3.0) > .6 or not roof0 + 4 < z < roof1 - .5:
            continue
        if lane and lane[0] - 1.0 < z < lane[1] + 1.0:
            continue
        if plan.near(x, z, 1.2):
            continue
        side = -1 if x < 0 else 1
        for turn in range(len(COVERS)):
            name, fill, hx, hz, high = COVERS[(k + turn) % len(COVERS)]
            if under_heli(z) and side > 0 and high > 2.0:
                continue
            cx, cz = side * (COVER_IN + hx), z + .4
            if _clear_of(plan, cx, cz, hx + .35, hz + .35, f):
                world.put(covers[(k + turn) % len(COVERS)], cx, cz, yaw=0 if side < 0 else 180)
                plan.body(cx - hx, cx + hx, cz - hz, cz + hz, high)
                k += 1
                break


def skylight(node, p):
    """A low ridge skylight on its curb (1.15 m, under the lines to the runners beyond it), lit from below."""
    node.shape(p.concrete).box((0, .25, 0), (.9, .5, 1.8))
    node.shape(p.pale).box((0, .82, 0), (.8, .66, 1.7), taper=(.25, 1))
    node.shape(p.steel).box((0, 1.13, 0), (.12, .05, 1.8))


def _clear_of(plan, cx, cz, hx, hz, me):
    """Whether no enemy's spot or runner's path (from the chart) lies inside the box, and none of the plant's legs."""
    for x, z in plan.spots:
        if abs(x - me.spawn[0]) < .01 and abs(z - me.spawn[1]) < .01:
            continue
        if abs(x - cx) < hx and abs(z - cz) < hz:
            return False
    for x0, x1, z0, z1 in plan.solid:
        if x0 < cx + hx and cx - hx < x1 and z0 < cz + hz and cz - hz < z1:
            return False
    return True


def _legs(front, back, x_in, pts):
    """z of the leg lines of a platform from `front` to `back`: its two ends and every six metres between, each
    moved off any enemy's spot or runner's path within 0.8 m of the inner leg line."""
    count = max(2, int((back - front) / 6.0) + 1)
    out = []
    for k in range(count):
        z = front + .3 + k * (back - front - .6) / (count - 1)
        for nudge in (0, .6, -.6, 1.2, -1.2):
            if all(abs(x - x_in) > .8 or abs(zz - (z + nudge)) > .8 for x, zz in pts):
                z += nudge
                break
        out.append(z)
    return out


def _gate(world, plan, group, ground, roof1):
    """The roof-edge gate round the last group of raised shooters: penthouses either side, catwalks along their
    inner faces, a platform under the name sign for a shooter in the middle; the platform joins a catwalk only
    where no later shooter on that side looks across it."""
    zs = [s[2] for s in group]
    front = min(zs) - EDGE - .2
    end = roof1 - .2
    decks = []
    middle = [s for s in group if abs(s[0]) < 1.2]
    sides = {side: [s for s in group if s[0] * side > 1.2] for side in (-1, 1)}
    sign_z = None
    centre = None
    if middle:
        centre = (-1.2, 1.2, min(s[2] for s in middle) - EDGE, max(s[2] for s in middle) + 1.0, 'centre')
        sign_z = centre[3] + .15
    for side, spots in sides.items():
        if not spots:
            continue
        d0 = min(s[2] for s in spots) - EDGE
        decks.append((-4.9, -INNER, d0, end - .2, 'left') if side < 0 else (INNER, 4.9, d0, end - .2, 'right'))
        # A shooter further along on this side, seen from 12 m short of him as he appears, looks across the deck's
        # height from 0.6 to 0.7 of the way there: the join to the middle platform keeps out of that stretch.
        if centre and all(s[2] - 12.0 * .6 > centre[3] for s in spots if s[2] > centre[3]):
            decks.append((-INNER, -1.2, centre[2], centre[3], 'join') if side < 0 else (1.2, INNER, centre[2], centre[3], 'join'))
    if centre:
        decks.append(centre)
    if sign_z is None:
        sign_z = front + 2.0
    doors = []
    for f in ground:
        if f.runs and abs(abs(f.x) - 3.0) < .6 and front + 1.0 < f.spawn[1] < end - .7:
            doors.append((-1 if f.x < 0 else 1, f.spawn[1], f.appears))
    local = [(x0, x1, d0 - front, d1 - front, kind) for x0, x1, d0, d1, kind in decks]
    name = world.model('MatrixRoofGate', gate, 0.0, end - front, local, (sign_z - front, 5.6, 9.2),
                       [(side, z - front) for side, z, _ in doors])
    world.put(name, 0, front)
    for x0, x1, d0, d1, _ in decks:
        world.decks.append((x0, x1, d0, d1, DECK))
    for side in (-1, 1):
        plan.body(side * 4.9, side * 8.3, front, end, 6.0)
    for k, (side, z, appears) in enumerate(doors):
        door(world, f'MatrixRoofGateDoor{k}', appears, side * 4.9, z, side)
    # A ground shooter who stands past the roof's edge (on the lip over the leap) gets a steel ledge to stand on.
    for f in ground:
        if f.z > roof1 - .3 and abs(f.x) > 1.2:
            name = world.model(f'MatrixRoofLedge{round(f.x)}', ledge, f.x, f.z + 1.2 - (roof1 - .4))
            world.put(name, 0, roof1 - .4)


def ledge(node, p, x, long):
    """A steel maintenance ledge cantilevered off the roof's edge (local z 0) `long` metres, its grating level with
    the roof."""
    z0, z1 = 0.0, long
    s = node.shape(p.steel)
    s.box((x, -.12, (z0 + z1) / 2), (2.4, .24, z1 - z0))
    for dx in (-1.0, 1.0):
        s.box((0, 0, 0), (.12, 1.6, .12), rot=_rot_x(-40), at=(x + dx, -.8, z0 + .4))
    node.shape(p.amber).box((x, -.27, z1 - .05), (2.0, .05, .06))


# ---------------------------------------------------------------- for tools/model_view.py
def view_rack(modkit=True):
    from .matrix_palette import Palette
    root = Node('ViewRoofRack')
    rack(root, Palette(True), -7.6, 7.6, 0.0, 2.8)
    return root


def view_corridor(modkit=True):
    from .matrix_palette import Palette
    root = Node('ViewRoofScreens')
    corridor(root, Palette(True), 0.0, 16.0, [6.0])
    return root


def view_dunnage(modkit=True):
    from .matrix_palette import Palette
    root = Node('ViewRoofDunnage')
    dunnage(root, Palette(True), -1, INNER, 0.0, 7.0, [.3, 6.7], [('condenser', -6.1, 1.6), ('condenser', -6.1, 4.8)], [])
    return root


def view_billboard(modkit=True):
    from .matrix_palette import Palette
    root = Node('ViewRoofBillboard')
    billboard(root, Palette(True), [(-7.6, -2.3), (-.9, 4.2)], 0.0, 2.2, (-8.0, 3.8), [-7.7, -5.4, -3.2, 0.1, 3.5])
    return root


def view_gate(modkit=True):
    from .matrix_palette import Palette
    root = Node('ViewRoofGate')
    gate(root, Palette(True), 0.0, 13.0, [(-4.9, -INNER, 1.3, 12.8, 'left'), (INNER, 4.9, 0.0, 12.8, 'right'),
                                          (-1.2, 1.2, .7, 2.3, 'centre'), (1.2, INNER, .7, 2.3, 'join')],
         (2.45, 5.6, 9.2), [(1, 8.0)])
    return root


def view_covers(modkit=True):
    from .matrix_palette import Palette
    p = Palette(True)
    root = Node('ViewRoofCovers')
    for k, (name, fill, *_r) in enumerate(COVERS):
        fill(root.child(f'ViewRoofCover{k}', at=(k * 2.5 - 3.75, 0, 0)), p)
    stair_house(root.child('ViewRoofStair', at=(-8.0, 0, 0)), p)
    return root
