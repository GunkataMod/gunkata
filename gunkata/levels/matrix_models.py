"""Models of System Failure: the lobby, the roof and its skyline, the freeway and its traffic.

Each function fills a Node (`fill(node, p, ...)`, p a matrix_palette.Palette) and is placed by matrix_places or
staged by matrix_stage. Conventions (docs/worlds.md): metres; a thing with a front faces +z (a vehicle's nose, a
figure's face); a thing beside the lane has its face on +x and is placed on the left as it is, on the right with a
yaw of 180. The player sees the -z side of what is ahead.

Nothing here is copied from any film or game asset: every shape is a box, tube, lathe or dome written in this file,
after the look of a government building's lobby, an office roof at night, an elevated freeway and its traffic.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .matrix_palette import ROAD

LOBBY_HALF = 9.6                     # the lobby's walls
BALCONY_EDGE, BALCONY_Y = 5.6, 4.0   # the mezzanine: its edge over the floor, its floor (an enemy 4 m up stands on it)
ARCADE_X = 7.8                       # the square marble columns that hold the mezzanine
GALLERY_EDGE = 2.6                   # the gallery's edge over the column hall and the lifts: raised enemies at x +/-3
HALL_COLUMN_X = 4.2                  # the column hall's free-standing columns, beside the floor enemies at x +/-3
LIFT_WALL_X = 4.6                    # the elevator lobby's ground-floor wall of lifts
CEILING = 9.0
PARAPET = 8.6                        # the roof's parapet walls
DECK_HALF, DECK_FRONT, DECK_BACK = 1.15, 15.0, -3.0    # the flatbed trailer under the player, relative to the eye
LANE = 3.0                           # freeway lanes are a column wide
RAMP_IN, RAMP_OUT = 4.6, 9.8         # the raised lane on the right, level with the trailer deck
MEDIAN = -8.4                        # the barrier between the two directions; oncoming traffic beyond it


# ================================================================ shared bits
def square_column(shape, vein, x, z, low, high, half, cap=True):
    """A square marble column from `low` to `high`, `half` wide each way, with a plinth, a capital and veins on the
    faces the player sees."""
    shape.box((x, (low + high) / 2, z), (half * 2, high - low, half * 2))
    if cap:
        shape.box((x, low + .2, z), (half * 2 + .16, .4, half * 2 + .16))
        shape.box((x, high - .25, z), (half * 2 + .2, .5, half * 2 + .2), taper=(1.08, 1.08))
    for k, (u, v0, v1) in enumerate(((-.3, .2, .75), (.25, .45, .9), (-.05, .1, .5))):
        y0, y1 = low + (high - low) * v0, low + (high - low) * v1
        vein.box((0, 0, 0), (.035, y1 - y0, .012), rot=euler(z=8 - 9 * k), at=(x + u * half, (y0 + y1) / 2, z - half - .006))
        vein.box((0, 0, 0), (.012, y1 - y0, .035), rot=euler(x=6 * k - 5), at=(x - half - .006, (y0 + y1) / 2, z + u * half))
        vein.box((0, 0, 0), (.012, y1 - y0, .035), rot=euler(x=5 - 4 * k), at=(x + half + .006, (y0 + y1) / 2, z - u * half))


def window_grid(shape, x0, x1, y0, y1, face_x, cols, rows, size=(.9, 1.2), skip=()):
    """Lit windows on a face at x = face_x (facing +x if it is the right-hand face of a block), a grid of them."""
    for c in range(cols):
        for r in range(rows):
            if (c * 7 + r * 3) % 11 in skip:
                continue
            z = x0 + (x1 - x0) * (c + .5) / cols
            y = y0 + (y1 - y0) * (r + .5) / rows
            shape.box((face_x, y, z), (.04, size[1], size[0]))


# ================================================================ 1. the lobby
def lobby_floor(node, p):
    """Sixteen metres of lobby floor: polished dark marble in large squares with pale inlay lines, a runner of pale
    marble down the middle."""
    node.shape(p.marble).box((0, -.05, 0), (2 * LOBBY_HALF, .1, 16.0))
    for z in (-6, -2, 2, 6):
        node.shape(p.vein).box((0, .002, z), (2 * LOBBY_HALF, .006, .06))
    for x in (-8, -4, 4, 8):
        node.shape(p.vein).box((x, .002, 0), (.06, .006, 16.0))
    node.shape(p.vein).box((0, .001, 0), (3.2, .004, 16.0))
    node.shape(p.marble).box((0, .003, 0), (2.9, .004, 16.0))


def lobby_bay(node, p, windows=True, damage=0, edge=BALCONY_EDGE):
    """Eight metres of one side of the lobby, its face on +x (placed left as it is, right turned round): the wall of
    marble panels, the mezzanine floor at 4 m on a square marble column, its brass edge, the coffered ceiling with
    a light panel, a tall window of green-lit glass above the mezzanine. `edge`: how far from the lane's middle
    the mezzanine's edge is (BALCONY_EDGE in the entrance hall; GALLERY_EDGE where the gallery comes out over the
    column hall and the lifts, its edge carried on a marble beam)."""
    wall = node.shape(p.marble)
    vein = node.shape(p.vein)
    brass = node.shape(p.gold)
    x = -LOBBY_HALF
    wall.box((x - .2, CEILING / 2, 0), (.4, CEILING, 8.0))
    for z in (-2.0, 2.0):                                                   # panels: pale frames on the dark wall
        vein.box((x + .01, 2.0, z), (.02, 3.0, .06))
        vein.box((x + .01, 2.0, z + 1.85), (.02, 3.0, .05))
        vein.box((x + .01, 3.5, z + .9), (.02, .05, 1.9))
        vein.box((x + .01, .5, z + .9), (.02, .05, 1.9))
    vein.box((x + .05, .15, 0), (.1, .3, 8.0))                              # skirting
    # The mezzanine: a slab from the wall out to its edge, a brass lip, the soffit lit underneath.
    deep = LOBBY_HALF - edge
    wall.box((-(LOBBY_HALF + edge) / 2, BALCONY_Y - .15, 0), (deep, .3, 8.0))
    brass.box((-edge - .02, BALCONY_Y - .2, 0), (.06, .2, 8.0))
    node.shape(p.pale).box((-(LOBBY_HALF + edge) / 2, BALCONY_Y - .31, 0), (deep - 1.0, .02, .4))
    brass.box((-edge + .05, BALCONY_Y + .05, 0), (.05, .1, 8.0))           # a low brass kerb, nothing that hides a figure
    if edge < BALCONY_EDGE:
        # The gallery's edge beam (under the slab, so it hides nothing the slab does not), a lit strip under its lip,
        # and the soffit's light panels in a row along it.
        wall.box((-edge - .25, BALCONY_Y - .55, 0), (.5, .5, 8.0))
        node.shape(p.pale).box((-edge - .03, BALCONY_Y - .36, 0), (.02, .04, 8.0))
        for z in (-2.0, 2.0):
            node.shape(p.pale).box((-edge - 1.6, BALCONY_Y - .31, z), (1.2, .02, 2.4))
    # The column under it; shot at, the further down the hall the more: bullet holes and gouges on its faces toward
    # the lane, chunks gone from its corners, the broken marble at its foot.
    square_column(wall, vein, -ARCADE_X, 0, 0, BALCONY_Y - .3, .55)
    if damage:
        dark = node.shape(p.black)
        rng = [(.23 * k * 7919 % 1.0) for k in range(1, 40)]
        for k in range(6 * damage):
            y = .5 + 3.0 * rng[k % 39]
            u = -.4 + .8 * rng[(k * 3 + 1) % 39]
            dark.box((0, 0, 0), (.006, .07 + .04 * (k % 3), .07), at=(-ARCADE_X + .556, y, u))
            dark.box((0, 0, 0), (.07, .07 + .03 * (k % 2), .006), at=(-ARCADE_X + u * .9, y + .2, -.556))
        for k in range(damage):
            y = 1.0 + 1.1 * k
            dark.box((0, 0, 0), (.12, .35, .3), at=(-ARCADE_X + .5, y, .35 - .7 * (k % 2)))
            node.shape(p.vein).box((0, 0, 0), (.18, .1, .16), rot=euler(y=30 * k, x=20), at=(-ARCADE_X + .9 + .3 * k, .05, -.4 + .5 * k))
            node.shape(p.marble).box((0, 0, 0), (.25, .14, .2), rot=euler(y=50 * k, z=15), at=(-ARCADE_X + 1.3, .07, .5 - .4 * k))
    square_column(wall, vein, -ARCADE_X, 0, BALCONY_Y, CEILING, .55, cap=False)
    # Above the mezzanine: a tall window, its mullions, green light beyond.
    if windows:
        node.shape(p.glass).box((x + .02, 6.6, 0), (.04, 3.6, 5.6))
        for z in (-2.8, -1.4, 0, 1.4, 2.8):
            brass.box((x + .05, 6.6, z), (.05, 3.6, .06))
        node.shape(p.glow).box((x + .01, 6.6, 0), (.01, 3.4, 5.4))
    # The ceiling: coffers and a light panel in each.
    wall.box((-LOBBY_HALF / 2, CEILING + .2, 0), (LOBBY_HALF, .4, 8.0))
    for cx in (-2.4, -6.6):
        vein.box((cx, CEILING - .05, 0), (3.4, .1, 6.6))
        node.shape(p.pale).box((cx, CEILING - .11, 0), (2.2, .02, 4.4))


def lobby_column(node, p):
    """One of the lobby's square columns standing alone: plinth, shaft, capital, floor to ceiling."""
    square_column(node.shape(p.marble), node.shape(p.vein), 0, 0, 0, CEILING, .55)


def hall_column(node, p, ground=True, damage=0):
    """One of the column hall's square marble columns (the film's lobby shootout is fought among them), on the
    gallery's line at HALL_COLUMN_X: through the gallery from the floor to the coffered ceiling, a plinth at the
    floor and a band where the gallery's slab passes; `ground` False leaves out the part below the gallery (in the
    elevator lobby the wall of lifts stands there). With `damage`, the faces toward the lane are shot up."""
    marble, vein = node.shape(p.marble), node.shape(p.vein)
    if ground:
        square_column(marble, vein, 0, 0, 0, BALCONY_Y - .3, .55)
    square_column(marble, vein, 0, 0, BALCONY_Y, CEILING, .55, cap=False)
    node.shape(p.gold).box((0, BALCONY_Y + .3, 0), (1.16, .06, 1.16))
    if damage and ground:
        dark = node.shape(p.black)
        for k in range(4 * damage):
            y = .6 + (k * .37) % 2.6
            u = -.4 + (k * .29) % .8
            dark.box((.556, y, u), (.006, .07 + .03 * (k % 3), .07))
            dark.box((u, y + .15, -.556), (.07, .06 + .03 * (k % 2), .006))
        for k in range(damage):
            dark.box((.5, 1.1 + .9 * k, .3 - .6 * (k % 2)), (.12, .3, .26))
            node.shape(p.vein).box((0, 0, 0), (.2, .1, .16), rot=euler(y=40 * k, x=15), at=(.8 + .25 * k, .05, -.3 + .4 * k))


def gallery_end(node, p, near=BALCONY_EDGE, far=None):
    """Where the gallery comes out over the column hall: the slab's end face across the step from the entrance
    hall's mezzanine edge (`near`) to the gallery's (`far`), facing the approaching player (-z), with its brass lip."""
    far = GALLERY_EDGE if far is None else far
    marble = node.shape(p.marble)
    marble.box((-(near + far) / 2, BALCONY_Y - .4, 0), (near - far, .8, .3))
    node.shape(p.gold).box((-(near + far) / 2, BALCONY_Y - .2, -.16), (near - far, .2, .02))
    node.shape(p.pale).box((-(near + far) / 2, BALCONY_Y - .62, -.16), (near - far - .2, .04, .02))


def lift_wall(node, p, length=4.0, dial=True):
    """A length of the elevator lobby's ground-floor wall, face on +x at x = 0 (placed left as it is, right turned
    round), up to the gallery's soffit: dark marble panels, a pair of closed brass lift doors in a brass frame in
    the middle, a floor-indicator dial over them, the skirting."""
    marble, vein, brass = node.shape(p.marble), node.shape(p.vein), node.shape(p.gold)
    high = BALCONY_Y - .3
    marble.box((-.15, high / 2, 0), (.3, high, length))
    vein.box((.01, .12, 0), (.02, .24, length))
    for z in (-length / 2 + .35, length / 2 - .35):
        vein.box((.01, 1.8, z), (.02, 2.6, .04))
    brass.box((.03, 1.3, 0), (.04, 2.6, 1.6))                               # the doors
    node.shape(p.black).box((.055, 1.3, 0), (.01, 2.6, .02))                # their meeting line
    for side in (-1, 1):
        brass.box((.05, 1.35, side * .86), (.1, 2.7, .12))                  # the frame
    brass.box((.05, 2.75, 0), (.1, .12, 1.84))
    if dial:
        brass.lathe((.02, 3.25, 0), (.08, 3.25, 0), ((0, .26), (1, .26)), sides=10)
        node.shape(p.black).lathe((.081, 3.25, 0), (.09, 3.25, 0), ((0, .22), (1, .22)), sides=10)
        node.shape(p.amber).box((.095, 3.3, .08), (.01, .16, .03), rot=euler(x=35))
    node.shape(p.pale).box((.02, 3.6, 0), (.02, .04, length))               # a lit cove at the soffit


def lift_bay(node, p):
    """A lift's lobby opening in the elevator lobby's wall, face on +x at x = 0 (placed left as it is, right turned
    round): the wall either side of a 2.6 m opening, a brass portal round it, and the lift's car behind (to x -4.4,
    lit from its ceiling), whose own doors (matrix_stage.lift_doors) stand at x -2.9. Somebody inside it is hidden
    from the lane until he runs out."""
    marble, vein, brass = node.shape(p.marble), node.shape(p.vein), node.shape(p.gold)
    high = BALCONY_Y - .3
    for side in (-1, 1):
        marble.box((-.15, high / 2, side * 1.65), (.3, high, .7))            # the wall stubs either side of the opening
        brass.box((.04, 1.45, side * 1.3), (.1, 2.9, .12))
        marble.box((-1.6, high / 2, side * 1.4), (3.2, high, .2))            # the vestibule's side walls
        marble.box((-3.7, 1.4, side * 1.1), (1.5, 2.8, .1))                  # the car's sides
    marble.box((-.15, 2.95 + (high - 2.95) / 2, 0), (.3, high - 2.95, 2.6))  # over the opening
    brass.box((.04, 2.95, 0), (.1, .12, 2.72))
    node.shape(p.black).box((-1.6, .01, 0), (3.2, .02, 2.6))                  # the vestibule's dark floor
    marble.box((-1.6, high, 0), (3.2, .1, 3.0))                               # its ceiling
    node.shape(p.pale).box((-1.6, high - .06, 0), (1.6, .02, 1.2))
    marble.box((-4.45, 1.4, 0), (.1, 2.8, 2.3))                                # the car's back
    node.shape(p.gold).box((-3.7, 2.85, 0), (1.5, .1, 2.3))                    # the car's ceiling, lit
    node.shape(p.pale).box((-3.7, 2.79, 0), (1.0, .02, 1.6))
    node.shape(p.gold).box((-4.38, 1.0, 0), (.04, .06, 2.0))                   # the car's handrail
    brass.box((-2.9, 2.95, 0), (.12, .2, 1.9))                                 # the car doors' head
    brass.lathe((.02, 3.3, 0), (.08, 3.3, 0), ((0, .26), (1, .26)), sides=10)
    node.shape(p.amber).box((.095, 3.35, .08), (.01, .16, .03), rot=euler(x=-35))


def bridge(node, p, span=2 * 2.6, deep=2.0):
    """A marble footbridge across the hall between the galleries, its top at BALCONY_Y: a slab with a brass edge
    strip and a lit soffit, no parapet in front of the feet (a figure on it is seen whole from below), thin brass
    posts and a glass rail at its far side."""
    marble = node.shape(p.marble)
    marble.box((0, BALCONY_Y - .2, 0), (span + .4, .4, deep))
    node.shape(p.gold).box((0, BALCONY_Y - .3, -deep / 2 - .01), (span + .4, .14, .02))
    node.shape(p.pale).box((0, BALCONY_Y - .42, 0), (span - .4, .02, deep - .8))
    for x in (-span / 2 + .2, -span / 4, 0, span / 4, span / 2 - .2):
        node.shape(p.gold).box((x, BALCONY_Y + .5, deep / 2 - .08), (.05, 1.0, .05))
    node.shape(p.gold).box((0, BALCONY_Y + 1.0, deep / 2 - .08), (span, .05, .06))
    node.shape(p.glass).box((0, BALCONY_Y + .5, deep / 2 - .08), (span, .9, .02))


def planter_box(node, p, wide=1.25, long=1.25):
    """A marble planter with a clipped shrub: the lobby's furniture, 1.25 m to the top of the leaves, `wide` across
    the lane and `long` along it (somebody can crouch behind it)."""
    marble, vein = node.shape(p.marble), node.shape(p.vein)
    marble.box((0, .45, 0), (wide, .9, long))
    vein.box((0, .91, 0), (wide + .06, .04, long + .06))
    vein.box((0, .1, 0), (wide + .04, .2, long + .04))
    g = node.shape(p.green)
    g.box((0, 1.08, 0), (wide - .2, .36, long - .2), taper=(.85, .85))
    g.dome((0, 1.22, 0), (wide * .38, .2, long * .38), sides=6, bands=1, sweep=90)


def stanchions(node, p, length=6.0, posts=4):
    """A line of chrome stanchions with a red velvet rope along x (the queue at the checkpoint): waist high, thin,
    hides nobody."""
    for k in range(posts):
        x = -length / 2 + length * k / (posts - 1)
        node.shape(p.steel).tube((x, 0, 0), (x, .95, 0), .03, sides=4)
        node.shape(p.steel).lathe((x, 0, 0), (x, .04, 0), ((0, .16), (1, .16)), sides=6)
        node.shape(p.steel).lathe((x, .95, 0), (x, 1.0, 0), ((0, .045), (1, .045)), sides=6)
    for k in range(posts - 1):
        a = -length / 2 + length * k / (posts - 1)
        b = a + length / (posts - 1)
        node.shape(p.red).tube((a, .9, 0), ((a + b) / 2, .78, 0), .025, sides=4)
        node.shape(p.red).tube(((a + b) / 2, .78, 0), (b, .9, 0), .025, sides=4)


def reception_desk(node, p, length=5.0):
    """The security desk, its long side along the lane (face on +x at x = 0, centred on z = 0; placed on the right
    turned round, so its face looks at the lane): a dark marble counter 1.15 m high with a brass top and a pale
    band, two monitors on it lit toward the guards behind it, a cabinet of screens and a chair behind. The guard on
    duty crouches behind it and steps out round its near end (matrix_stage.desk_guard)."""
    marble, brass = node.shape(p.marble), node.shape(p.gold)
    marble.box((-.4, .575, 0), (.8, 1.15, length))
    brass.box((-.4, 1.17, 0), (.94, .05, length + .1))
    node.shape(p.vein).box((.01, .575, 0), (.02, .9, length - .3))
    node.shape(p.vein).box((.012, .95, 0), (.02, .06, length - .3))
    for dz in (-.9, 1.1):
        node.shape(p.steel).box((0, 0, 0), (.08, .44, .56), rot=euler(y=-12), at=(-.75, 1.45, dz))
        node.shape(p.glow).box((0, 0, 0), (.01, .36, .48), rot=euler(y=-12), at=(-.705, 1.45, dz))
    marble.box((-2.3, .7, 0), (.6, 1.4, length - 1.0))                     # the cabinet of screens behind
    for dz in (-1.2, 0.0, 1.2):
        node.shape(p.cyan).box((-1.99, 1.05, dz), (.01, .5, .8))
    node.shape(p.black).box((-1.3, .5, -.2), (.5, 1.0, .5))


def entrance(node, p):
    """The street front behind the player at the start, and the entrance's inner face: a wall of glass in brass
    frames with a revolving door in the middle (the player has just come through it)."""
    brass, glass = node.shape(p.gold), node.shape(p.glass)
    for x in (-8.0, -4.8, 4.8, 8.0):
        brass.box((x, CEILING / 2, 0), (.12, CEILING, .2))
        glass.box((x + (1.6 if x < 0 else -1.6), CEILING / 2, 0), (3.1, CEILING, .04))
    brass.box((0, 3.2, 0), (9.8, .25, .3))
    glass.box((0, 6.1, 0), (9.6, 5.6, .04))
    drum = node.shape(p.glass)
    drum.lathe((0, 0, 0), (0, 2.9, 0), ((0, 1.6), (1, 1.6)), sides=12)
    brass.lathe((0, 2.9, 0), (0, 3.15, 0), ((0, 1.7), (1, 1.7)), sides=12)
    for turn in (45, 135):
        brass.box((0, 0, 0), (3.1, 2.8, .05), rot=euler(y=turn), at=(0, 1.45, 0))
    node.shape(p.marble).box((0, CEILING + .3, 0), (2 * LOBBY_HALF, .6, .6))


def metal_detector(node, p):
    """A walk-through metal detector across the lane: two grey side panels with a lit strip, a header with a red
    and a green lamp, a tray table beside it."""
    steel = node.shape(p.steel)
    inner, high = .55, 2.15
    for side in (-1, 1):
        steel.box((side * (inner + .1), high / 2, 0), (.2, high, .62))
        node.shape(p.black).box((side * (inner + .1), .05, 0), (.3, .1, .74))
        node.shape(p.glow).box((side * (inner + .001), 1.1, 0), (.01, 1.4, .08))
    steel.box((0, high + .12, 0), (2 * inner + .4, .24, .62))
    node.shape(p.black).box((0, high + .12, -.32), (.5, .1, .02))
    node.shape(p.ember).box((-.12, high + .12, -.335), (.08, .06, .02))
    node.shape(p.glow).box((.12, high + .12, -.335), (.08, .06, .02))
    table = node.shape(p.steel)
    table.box((-1.4, .85, .1), (.7, .05, .5))
    for dx in (-.3, .3):
        table.tube((-1.4 + dx, 0, .1), (-1.4 + dx, .85, .1), .025, sides=4)
    node.shape(p.gold).box((-1.4, .9, .1), (.4, .06, .3))                   # a tray of keys and coins


def security_desk(node, p):
    """The security desk, its face on +x: a long marble counter with a brass top along the lane, two monitors on it
    lit toward the lane, a chair behind it; the guard on duty steps out from its end."""
    marble, brass, steel = node.shape(p.marble), node.shape(p.gold), node.shape(p.steel)
    marble.box((-.35, .55, 0), (.7, 1.1, 4.0))
    brass.box((-.35, 1.13, 0), (.86, .06, 4.1))
    node.shape(p.vein).box((.005, .55, 0), (.01, .9, 3.8))
    for dz in (-.9, .6):
        steel.box((0, 0, 0), (.08, .44, .56), rot=euler(y=-12), at=(-.5, 1.4, dz))
        node.shape(p.glow).box((0, 0, 0), (.01, .36, .48), rot=euler(y=-12), at=(-.455, 1.4, dz))
    node.shape(p.black).box((-1.2, .5, .2), (.5, 1.0, .5))


def xray(node, p):
    """The x-ray machine for bags beside the metal detector: a grey box with a tunnel and a belt out of each end
    (along z), a screen on a post."""
    steel = node.shape(p.steel)
    steel.box((0, .9, 0), (1.0, 1.1, 1.8))
    node.shape(p.black).box((0, .85, 0), (.8, .6, 1.84))
    for z in (-1.6, 1.6):
        steel.box((0, .55, z), (.8, .1, 1.4))
        node.shape(p.black).box((0, .61, z), (.7, .02, 1.3))
    steel.tube((.6, 0, -.6), (.6, 1.4, -.6), .03, sides=4)
    steel.box((.6, 1.55, -.6), (.06, .35, .45))
    node.shape(p.cyan).box((.635, 1.55, -.6), (.01, .28, .38))


def elevator_wall(node, p, doors=4):
    """The end of the lobby, across the route: a marble wall with a row of brass elevator doors, the middle pair of
    doors left out (matrix_stage.elevator_blast stands them there), indicators over each, the shaft's opening."""
    marble, vein, brass = node.shape(p.marble), node.shape(p.vein), node.shape(p.gold)
    for x0, x1 in ((-LOBBY_HALF, -1.2), (1.2, LOBBY_HALF)):
        marble.box(((x0 + x1) / 2, CEILING / 2, .3), (x1 - x0, CEILING, .6))
    marble.box((0, (CEILING + 2.8) / 2, .3), (2.4, CEILING - 2.8, .6))
    for x in (-6.0, -3.2, 3.2, 6.0):
        brass.box((x, 1.4, -.01), (1.5, 2.8, .04))
        node.shape(p.black).box((x, 1.4, -.035), (.02, 2.8, .01))
        vein.box((x, 3.1, -.02), (1.8, .25, .04))
        node.shape(p.amber).box((x, 3.1, -.045), (.5, .1, .01))
    for side in (-1, 1):                                                   # the frame of the middle doors
        brass.box((side * 1.3, 1.45, -.02), (.2, 2.9, .1))
    brass.box((0, 2.95, -.02), (2.8, .2, .1))
    node.shape(p.amber).box((0, 3.2, -.04), (.6, .12, .01))


def bench(node, p):
    """A low marble bench with a brass rail, beside the lane."""
    node.shape(p.marble).box((0, .22, 0), (.6, .44, 2.2))
    node.shape(p.gold).box((-.2, .5, 0), (.06, .06, 2.1))


def planter(node, p):
    """A brass planter with a bushy plant: tall enough to read, short enough not to hide anybody (1.2 m)."""
    node.shape(p.gold).lathe((0, 0, 0), (0, .5, 0), ((0, .3), (1, .38)), sides=8)
    g = node.shape(p.green)
    for k in range(6):
        a = radians(k * 60)
        g.box((0, 0, 0), (.08, .7, .28), rot=euler(x=25 * cos(a), z=-25 * sin(a)), at=(sin(a) * .18, .85, cos(a) * .18))
    g.dome((0, .6, 0), (.36, .55, .36), sides=6, bands=2, sweep=90)


def directory(node, p):
    """A brass-framed directory board on a stand, its face toward -z."""
    node.shape(p.gold).box((0, 1.4, 0), (1.2, 1.6, .1))
    node.shape(p.black).box((0, 1.45, -.055), (1.05, 1.4, .02))
    for k in range(8):
        node.shape(p.pale).box((-.1 + .2 * (k % 2), 2.0 - k * .14, -.07), (.5 if k % 2 else .7, .05, .01))
    node.shape(p.gold).box((0, .3, 0), (.12, .6, .12))
    node.shape(p.gold).box((0, .02, 0), (.6, .04, .4))


def debris_pile(node, p, variant=0):
    """Chunks of broken marble on the floor where a column has been shot apart (low: under 0.5 m)."""
    m, v = node.shape(p.marble), node.shape(p.vein)
    for k in range(6):
        a = radians(k * 61 + variant * 17)
        r = .3 + .25 * ((k + variant) % 3)
        (m if k % 2 else v).box((0, 0, 0), (.3 - .03 * k, .2, .25), rot=euler(y=k * 40, x=12 * k), at=(cos(a) * r, .1 + .04 * (k % 3), sin(a) * r))


# ================================================================ 2. the roof
def roof_tile(node, p):
    """Sixteen metres of the roof: tar-paper membrane in strips, gravel ballast, the parapets either side (a low wall
    with a coping), and the drop beyond."""
    node.shape(p.asphalt).box((0, -.06, 0), (2 * PARAPET, .12, 16.0))
    for x in (-6.2, -3.1, 3.1, 6.2):
        node.shape(p.concrete).box((x, .001, 0), (.05, .01, 16.0))                 # seams of the membrane
    for x, z, w, l in ((-4.6, -5, 1.2, 2.0), (5.0, 3, 1.0, 2.4), (-6.8, 4.5, 1.4, 1.6)):
        node.shape(p.concrete).box((x, .02, z), (w, .04, l))                         # gravel patches
    for side in (-1, 1):
        node.shape(p.concrete).box((side * (PARAPET + .2), .55, 0), (.4, 1.1, 16.0))
        node.shape(p.bone).box((side * (PARAPET + .2), 1.14, 0), (.56, .08, 16.0))
        node.shape(p.concrete).box((side * (PARAPET + .3), -20.0, 0), (.2, 40.0, 16.0))   # the building's face going down
        for z in (-6, -2, 2, 6):
            node.shape(p.pale).box((side * (PARAPET + .41), -3.0, z), (.02, 1.4, 1.0))  # lit windows on the floors below
            node.shape(p.pale).box((side * (PARAPET + .41), -7.0, z + 1), (.02, 1.4, 1.0))


def ac_unit(node, p):
    """A rooftop air-handling unit: a grey box on a curb, fan grilles on top, ducts into the roof (1.6 m)."""
    s = node.shape(p.steel)
    s.box((0, .9, 0), (2.0, 1.4, 3.0))
    node.shape(p.concrete).box((0, .1, 0), (2.3, .2, 3.3))
    for z in (-.7, .7):
        node.shape(p.black).lathe((0, 1.6, z), (0, 1.65, z), ((0, .55), (1, .55)), sides=10)
        s.box((0, 1.66, z), (1.1, .02, .06))
        s.box((0, 1.66, z), (.06, .02, 1.1))
    node.shape(p.black).box((-1.01, .9, 0), (.02, .8, 2.2))
    s.box((0, .5, -1.9), (.7, .6, .8))


def vent_stack(node, p):
    """A tall vent pipe with a cowl, and a short one beside it."""
    s = node.shape(p.steel)
    s.tube((0, 0, 0), (0, 2.6, 0), .18, sides=8)
    s.lathe((0, 2.6, 0), (0, 3.0, 0), ((0, .3), (1, .05)), sides=8)
    s.tube((.5, 0, .3), (.5, 1.1, .3), .12, sides=6)
    s.box((.5, 1.15, .3), (.35, .06, .35))


def water_tower(node, p):
    """A wooden water tank on a steel stand, conical roof: the outline of every old city roof (deck at 4 m)."""
    s, b = node.shape(p.steel), node.shape(p.bone)
    for x in (-1.2, 1.2):
        for z in (-1.2, 1.2):
            s.tube((x, 0, z), (x * .9, 4.0, z * .9), .08, sides=5)
    s.box((0, 0, 0), (3.3, .08, .08), rot=euler(y=45), at=(0, 2.0, 0))
    s.box((0, 0, 0), (3.3, .08, .08), rot=euler(y=-45), at=(0, 2.0, 0))
    node.shape(p.concrete).box((0, 3.95, 0), (3.0, .1, 3.0))
    b.lathe((0, 4.0, 0), (0, 7.4, 0), ((0, 1.55), (1, 1.45)), sides=12)
    for y in (4.6, 5.6, 6.6):
        s.lathe((0, y, 0), (0, y + .06, 0), ((0, 1.58), (1, 1.58)), sides=12)
    b.lathe((0, 7.4, 0), (0, 8.5, 0), ((0, 1.6), (1, .05)), sides=12)
    s.tube((1.5, 4.0, 0), (1.5, .0, 0), .05, sides=4)                       # the ladder
    s.tube((1.8, 4.0, 0), (1.8, .0, 0), .05, sides=4)


def stair_house(node, p):
    """The stair house the player comes out of: a brick box with a steel door, a lamp over it, face toward +z."""
    node.shape(p.concrete).box((0, 1.6, 0), (3.4, 3.2, 3.0))
    node.shape(p.bone).box((0, 3.25, 0), (3.6, .1, 3.2))
    node.shape(p.black).box((0, 1.1, 1.51), (1.2, 2.2, .02))
    node.shape(p.amber).box((0, 2.5, 1.55), (.3, .12, .1))


def antenna(node, p):
    """A lattice mast with dishes and a red beacon at its top (10 m)."""
    s = node.shape(p.steel)
    for k in range(3):
        a = radians(k * 120)
        s.tube((sin(a) * .4, 0, cos(a) * .4), (sin(a) * .08, 10.0, cos(a) * .08), .04, sides=4)
    for y in (2.5, 5.0, 7.5):
        s.lathe((0, y, 0), (0, y + .05, 0), ((0, .42 - y * .032), (1, .42 - y * .032)), sides=6)
    s.dome((0, 0, 0), (.5, .2, .5), sides=8, bands=2, sweep=90, rot=euler(x=-90), at=(.4, 6.0, .1))
    node.shape(p.ember).dome((0, 10.0, 0), (.15, .15, .15), sides=6, bands=2, sweep=180)


def skylight(node, p):
    """A pyramid skylight of lit glass, low (1 m)."""
    node.shape(p.concrete).box((0, .2, 0), (2.4, .4, 2.4))
    node.shape(p.pale).box((0, .7, 0), (2.2, .6, 2.2), taper=(.2, .2))


def billboard(node, p, variant=0):
    """A rooftop billboard on the next building, its face on +x: a steel lattice frame on legs, a big lit panel with
    a dark band of lettering, a catwalk and lamps along its foot (12 m wide, 5 m tall, its foot 6 m up)."""
    s = node.shape(p.steel)
    for z in (-5.0, 0.0, 5.0):
        s.box((-.6, 3.0, z), (.2, 6.0, .2))
        s.box((-1.4, 3.0, z), (.2, 6.0, .2))
        s.box((0, 0, 0), (.06, 6.0, .06), rot=euler(z=10), at=(-1.0, 3.0, z))
    s.box((-.4, 6.0, 0), (.9, .1, 12.4))
    node.shape(p.pale if variant % 2 == 0 else p.cyan).box((-.2, 8.6, 0), (.08, 5.0, 12.0))
    node.shape(p.black).box((-.15, 8.2, -1.0), (.02, 1.0, 8.0))
    node.shape(p.black).box((-.15, 9.9, 2.0), (.02, .7, 6.0))
    node.shape(p.ember if variant % 3 == 0 else p.black).box((-.14, 8.2, -4.2), (.02, 1.6, 1.6))
    for z in (-4.0, 0.0, 4.0):
        s.tube((-.2, 6.05, z), (.4, 6.4, z), .04, sides=4)
        node.shape(p.amber).box((.4, 6.4, z), (.2, .1, .3))
    node.shape(p.concrete).box((-6.0, 2.9, 0), (10.0, 5.8, 16.0))         # the roof it stands on, lower than ours


def tower(node, p, wide=14.0, deep=14.0, high=40.0, variant=0):
    """An office tower of the skyline, its face on +x: a block rising from the street forty metres below the roof,
    windows lit floor by floor on its face to the lane and on the face toward the approaching player (some dark),
    a crown with a red light on top."""
    body = node.shape(p.glass if variant % 2 else p.concrete)
    body.box((-wide / 2, (high - 40) / 2, 0), (wide, high + 40, deep))
    lit, dim = node.shape(p.pale), node.shape(p.amber)
    floors = int(high / 3.4)
    columns = max(3, int(deep / 2.4))
    for f in range(-3, floors):
        for c in range(columns):
            pick = (f * 7 + c * 3 + variant * 5) % 9
            if pick in (0, 4):
                continue
            shape = dim if pick == 7 else lit
            shape.box((.02, f * 3.4 + 1.7, -deep / 2 + (c + .5) * deep / columns), (.03, 1.5, deep / columns * .7))
        for c in range(max(3, int(wide / 2.4))):
            if (f * 5 + c * 2 + variant) % 7 in (0, 3):
                continue
            n = max(3, int(wide / 2.4))
            lit.box((-wide + (c + .5) * wide / n, f * 3.4 + 1.7, -deep / 2 - .02), (wide / n * .7, 1.5, .03))
    node.shape(p.steel).box((-wide / 2, high + .8, 0), (wide * .6, 1.6, deep * .6))
    node.shape(p.ember).box((-wide / 2, high + 1.8, 0), (.3, .3, .3))


def helipad(node, p):
    """Helipad markings painted on the roof across the lane: a ring, a square and the letter H, in white."""
    w = node.shape(p.white)
    for k in range(24):
        a0, a1 = radians(k * 15), radians(k * 15 + 15)
        w.plate([(4.2 * cos(a0), .006, 4.2 * sin(a0)), (4.2 * cos(a1), .006, 4.2 * sin(a1)),
                 (3.9 * cos(a1), .006, 3.9 * sin(a1)), (3.9 * cos(a0), .006, 3.9 * sin(a0))], .01)
    for x in (-1.1, 1.1):
        w.box((x, .006, 0), (.35, .01, 3.0))
    w.box((0, .006, 0), (2.2, .01, .35))
    node.shape(p.amber).box((0, .006, -4.6), (3.0, .01, .2))


def glass_tower(node, p, wide=10.0, high=46.0, long=26.0):
    """The glass tower beside the roof that the helicopter goes into, its face on +x: a curtain wall of dark green
    glass in a grid of steel mullions (a bay every 1.5 m, a floor every 3 m), every floor lit behind the glass, the
    edge of each floor slab showing, a crown on top. It reaches far below the roof."""
    node.shape(p.glass).box((-wide / 2, high / 2 - 30, long / 2 - 8), (wide, high + 60, long))
    grid = node.shape(p.steel)
    lit = node.shape(p.pale)
    for y in range(-30, int(high), 3):
        grid.box((.03, y, long / 2 - 8), (.06, .14, long))
        if y % 6 == 0:
            lit.box((-.5, y + 1.4, long / 2 - 8), (.02, 1.6, long - 1.0))
    for k in range(int(long / 1.5) + 1):
        grid.box((.03, (high - 30) / 2, -8 + k * 1.5), (.06, high + 30, .07))
    node.shape(p.steel).box((-wide / 2, high + 1.5, long / 2 - 8), (wide - 1, 3.0, long - 1))
    node.shape(p.ember).box((-.3, high + 3.1, long / 2 - 8), (.3, .3, .3))


# ================================================================ 3. the freeway
def road_tile(node, p):
    """Sixteen metres of elevated freeway at ROAD: our four lanes, the median barrier and the oncoming lanes on the
    left; the raised lane on the right at the trailer deck's height, its retaining wall and barrier; dashes and edge
    lines; the deck's edges and the drop to the city below beyond the barriers."""
    a, line = node.shape(p.asphalt), node.shape(p.white)
    a.box((-4.0, ROAD - .1, 0), (17.2, .2, 16.0))                          # x -12.6 .. 4.6
    a.box((-15.0, ROAD - .1, 0), (8.0, .2, 16.0))                          # the oncoming lanes
    for x in (-7.5, -4.5, -1.5, 1.5):                                       # lane dashes: 3 m dash, 5 m gap
        for z in (-6.0, 2.0):
            line.box((x, ROAD + .005, z), (.12, .01, 3.0))
    line.box((4.3, ROAD + .005, 0), (.12, .01, 16.0))
    for x in (-13.0, -16.0):
        for z in (-2.0, 6.0):
            line.box((x, ROAD + .005, z), (.12, .01, 3.0))
    c = node.shape(p.concrete)
    c.box((MEDIAN, ROAD + .45, 0), (.6, .9, 16.0), taper=(.4, 1))         # the median barrier (a jersey wall)
    c.box((MEDIAN, ROAD + .95, 0), (.12, .2, 16.0))
    # The raised lane: a slab at 0 on a retaining wall, its own barrier on the far side.
    c.box(((RAMP_IN + RAMP_OUT) / 2, -.1, 0), (RAMP_OUT - RAMP_IN, .2, 16.0))
    c.box((RAMP_IN - .1, (ROAD - .2) / 2, 0), (.2, -ROAD + .2, 16.0))
    node.shape(p.asphalt).box(((RAMP_IN + RAMP_OUT) / 2, .005, 0), (RAMP_OUT - RAMP_IN - .3, .01, 16.0))
    line.box((RAMP_IN + .25, .012, 0), (.1, .01, 16.0))
    c.box((RAMP_OUT + .2, .45, 0), (.4, .9, 16.0), taper=(.5, 1))
    c.box((-19.4, ROAD + .45, 0), (.4, .9, 16.0), taper=(.5, 1))
    # Under the deck: the edges and a beam, dark.
    c.box((RAMP_OUT + .5, -1.4, 0), (.4, 2.6, 16.0))
    c.box((-19.8, ROAD - 1.2, 0), (.4, 2.2, 16.0))


def lamp_post(node, p):
    """A freeway light on the median: a tall post with a double arm and two heads (12 m)."""
    s = node.shape(p.steel)
    s.tube((0, ROAD, 0), (0, 10.5, 0), .12, .08, sides=6)
    for side in (-1, 1):
        s.tube((0, 10.4, 0), (side * 2.4, 11.0, 0), .06, sides=4)
        s.box((side * 2.6, 10.95, 0), (.7, .14, .3))
        node.shape(p.amber).box((side * 2.6, 10.86, 0), (.6, .03, .24))


def sedan(node, p, paint=None, variant=0):
    """A four-door sedan, nose toward +z, its wheels on y = 0 of the model: long hood and trunk, a glass house set
    back, wheel arches, lights. 4.8 m long, 1.45 m to the roof (placed at ROAD its roof is the trailer deck's
    height)."""
    body = node.shape(paint or [p.steel, p.black, p.bone, p.blue][variant % 4])
    body.hull([[(-.9, .3, z), (.9, .3, z), (.9, y, z), (-.9, y, z)] for z, y in ((-2.4, .85), (-2.3, .95), (2.2, .9), (2.4, .7))])
    glass = node.shape(p.glass)
    glass.hull([[(-.82, .93, z), (.82, .93, z), (w, y, z), (-w, y, z)] for z, y, w in ((-1.45, .95, .78), (-1.0, 1.45, .7), (.5, 1.45, .7), (1.05, .95, .78))])
    roof = node.shape(paint or [p.steel, p.black, p.bone, p.blue][variant % 4])
    roof.box((0, 1.435, -.25), (1.36, .03, 1.4))                           # the flat of the roof: y = 1.45 at the top
    tyre = node.shape(p.black)
    for x in (-.82, .82):
        for z in (-1.5, 1.45):
            tyre.lathe((x - .12, .33, z), (x + .12, .33, z), ((0, .33), (1, .33)), sides=8)
    node.shape(p.pale).box((0, .7, 2.41), (1.5, .14, .02))
    node.shape(p.ember).box((0, .78, -2.41), (1.5, .12, .02))
    node.shape(p.black).box((0, .45, 2.42), (1.7, .2, .04))


def wrecked_sedan(node, p, variant=0):
    """A sedan an agent has landed on: the roof caved flat (still at deck height), glass gone, steam."""
    body = node.shape([p.bone, p.steel, p.black][variant % 3])
    body.hull([[(-.9, .3, z), (.9, .3, z), (.9, y, z), (-.9, y, z)] for z, y in ((-2.4, .85), (-2.3, .95), (2.2, .9), (2.4, .7))])
    body.box((0, 1.2, -.3), (1.5, .5, 2.4), taper=(.9, .85))
    body.box((0, 1.435, -.3), (1.3, .03, 1.6))
    node.shape(p.black).box((0, 0, 0), (1.4, .4, .02), rot=euler(x=-35), at=(0, 1.0, .95))
    tyre = node.shape(p.black)
    for x in (-.82, .82):
        for z in (-1.5, 1.45):
            tyre.lathe((x - .12, .33, z), (x + .12, .33, z), ((0, .33), (1, .33)), sides=8)
    node.shape(p.ember).box((0, .78, -2.41), (1.5, .12, .02))


def suv(node, p, paint=None):
    """A big boxy luxury SUV, nose toward +z: tall square body, upright glass, a big grille (5.2 m)."""
    body = node.shape(paint or p.white)
    body.box((0, .95, 0), (2.0, 1.3, 5.2), taper=(1, .98))
    body.box((0, 1.75, -.4), (1.9, .4, 3.4))
    node.shape(p.glass).box((0, 1.62, -.3), (1.94, .5, 3.0))
    node.shape(p.glass).box((0, 0, 0), (1.7, .45, .05), rot=euler(x=-25), at=(0, 1.6, 1.32))
    node.shape(p.gold).box((0, .95, 2.61), (1.1, .5, .02))
    node.shape(p.pale).box((0, 1.1, 2.62), (1.8, .12, .02))
    node.shape(p.ember).box((0, 1.1, -2.62), (1.8, .14, .02))
    tyre = node.shape(p.black)
    for x in (-.88, .88):
        for z in (-1.7, 1.7):
            tyre.lathe((x - .14, .4, z), (x + .14, .4, z), ((0, .4), (1, .4)), sides=8)


def semi(node, p, paint=None, trailer=True):
    """An articulated truck, nose toward +z: a long-nosed tractor with tall chrome stacks, a sleeper cab, and a box
    trailer behind (21 m in all). Wheels on y = 0."""
    cab = node.shape(paint or p.red)
    cab.box((0, 1.5, 6.0), (2.4, 1.3, 2.6), taper=(.85, .9), top_shift=(0, -.2))     # the long hood
    cab.box((0, 2.0, 3.9), (2.5, 2.6, 1.8))                                          # the cab
    cab.box((0, 2.4, 2.6), (2.5, 3.4, 1.0))                                          # the sleeper
    node.shape(p.glass).box((0, 0, 0), (2.3, .8, .04), rot=euler(x=-12), at=(0, 2.7, 4.81))
    node.shape(p.steel).box((0, 1.25, 7.32), (1.5, 1.2, .06))                       # the grille
    node.shape(p.pale).box((0, .95, 7.34), (2.2, .16, .02))
    steel = node.shape(p.steel)
    for side in (-1, 1):
        steel.tube((side * 1.32, 1.0, 3.2), (side * 1.32, 4.6, 3.2), .1, sides=6)    # the stacks
        node.shape(p.amber).box((side * 1.0, 3.75, 4.0), (.1, .08, .08))
    tyre = node.shape(p.black)
    for z in (6.2, 2.2, 1.0):
        for x in (-1.1, 1.1):
            tyre.lathe((x - .16, .5, z), (x + .16, .5, z), ((0, .5), (1, .5)), sides=8)
    if trailer:
        box = node.shape(p.white)
        box.box((0, 2.5, -6.0), (2.6, 3.4, 14.0))
        node.shape(p.steel).box((0, .7, -6.0), (2.0, .3, 14.0))
        rib = node.shape(p.steel)
        for k in range(15):                                                    # the side ribs and the rails top and bottom
            for side in (-1, 1):
                rib.box((side * 1.31, 2.5, -12.8 + k * .97), (.03, 3.3, .07))
        for side in (-1, 1):
            rib.box((side * 1.31, .83, -6.0), (.04, .1, 14.0))
            rib.box((side * 1.31, 4.17, -6.0), (.04, .08, 14.0))
            node.shape(p.blue).box((side * 1.315, 2.6, -4.5), (.02, 1.2, 4.0))                 # a logo panel of the haulier
            node.shape(p.white).box((side * 1.32, 2.6, -4.5), (.02, .5, 3.0))
            node.shape(p.blue).box((side * 1.325, 2.6, -5.3), (.02, .3, .6))
            for k in range(5):
                node.shape(p.amber).box((side * 1.32, .95, -12.5 + k * 3.2), (.03, .08, .12))   # marker lights
            node.shape(p.black).box((side * 1.0, .55, -10.6), (.5, .6, .03))                  # mudflaps
            node.shape(p.black).box((side * 1.0, .55, -13.2), (.5, .6, .03))
        doors = node.shape(p.steel)
        doors.box((0, 2.5, -13.02), (.04, 3.3, .03))                            # the rear doors: seam, hinges, lock bars
        for x in (-.6, .6):
            doors.box((x, 2.5, -13.03), (.05, 3.2, .04))
        for y in (1.2, 2.5, 3.8):
            doors.box((-1.2, y, -13.03), (.12, .2, .04))
            doors.box((1.2, y, -13.03), (.12, .2, .04))
        for z in (-11.4, -12.6):
            for x in (-1.1, 1.1):
                tyre.lathe((x - .16, .5, z), (x + .16, .5, z), ((0, .5), (1, .5)), sides=8)
        node.shape(p.ember).box((0, 1.0, -13.02), (2.4, .1, .02))


def flatbed(node, p):
    """The player's ride: a long flatbed trailer whose deck is at y = 0 of the model (its top 2 cm under), its edge
    rails, stake pockets and chain binders; wheels, mud flaps and the road far below at ROAD. The player stands two
    metres from its back; it reaches fifteen metres ahead, where the tractor is in the fog."""
    deck, steel = node.shape(p.concrete), node.shape(p.steel)
    length = DECK_FRONT - DECK_BACK
    middle = (DECK_FRONT + DECK_BACK) / 2
    deck.box((0, -.07, middle), (2 * DECK_HALF, .1, length))
    for x in (-.6, 0, .6):
        node.shape(p.asphalt).box((x, -.019, middle), (.04, .002, length))           # plank seams
    for side in (-1, 1):
        steel.box((side * (DECK_HALF - .04), -.25, middle), (.08, .4, length))       # the side rail
        for z in range(int(DECK_BACK) + 1, int(DECK_FRONT), 2):
            steel.box((side * (DECK_HALF - .02), -.12, z), (.06, .12, .12))          # stake pockets
    steel.box((0, -.6, middle), (1.0, .5, length))                                   # the frame
    tyre = node.shape(p.black)
    for z in (DECK_BACK + 1.0, DECK_BACK + 2.3):
        for x in (-.85, .85):
            tyre.lathe((x - .2, ROAD + .5, z), (x + .2, ROAD + .5, z), ((0, .5), (1, .5)), sides=8)
    steel.box((0, -.5, DECK_BACK + .02), (2 * DECK_HALF, .4, .04))
    node.shape(p.ember).box((0, -.45, DECK_BACK - .01), (2.0, .08, .02))
    for side in (-1, 1):
        node.shape(p.black).box((side * .85, ROAD + .7, DECK_BACK + .1), (.5, .7, .02))   # mud flaps


def gantry(node, p, sign=True):
    """A sign gantry over the freeway: a box truss at 5.2 m from the median to beyond the raised lane, on two legs,
    and green signs hung from it (the ones over our lane are what the game's bars and pillars stand inside: see
    matrix_places' shells)."""
    s = node.shape(p.steel)
    for x in (MEDIAN, RAMP_OUT + .6):
        foot = ROAD if x < 0 else 0.0
        s.box((x, (foot + 5.6) / 2, 0), (.4, 5.6 - foot, .4))
    for y in (5.0, 5.6):
        s.box(((MEDIAN + RAMP_OUT + .6) / 2, y, 0), (RAMP_OUT + .6 - MEDIAN, .1, .1))
    for k in range(10):
        x = MEDIAN + k * (RAMP_OUT + .6 - MEDIAN) / 10
        s.box((0, 0, 0), (.06, .7, .06), rot=euler(z=40 if k % 2 else -40), at=(x + .9, 5.3, 0))
    if sign:
        for x0, w in ((-6.4, 3.4), (6.6, 3.2)):
            node.shape(p.green).box((x0, 4.1, -.09), (w, 1.8, .08))
            node.shape(p.white).box((x0, 4.1, -.14), (w - .2, 1.6, .01))
            node.shape(p.green).box((x0, 4.1, -.15), (w - .3, 1.5, .01))
            for k in range(3):
                node.shape(p.white).box((x0 - .3 + .15 * k, 4.5 - .35 * k, -.16), (w * (.6 - .1 * k), .14, .01))


def overpass(node, p, wide=10.0):
    """A road bridge across the freeway: a deck from x -24 to 24 on two piers, its top at y = 4.0 (enemies stand on
    it), its underside dark with the concrete beams showing, railings, lamps under it."""
    c = node.shape(p.concrete)
    c.box((0, 3.5, 0), (48.0, 1.0, wide))
    for x in (-21.0, -12.0, 12.0, 21.0):
        c.box((x, (ROAD + 3.0) / 2, 0), (1.4, 3.0 - ROAD, wide * .8))
    for z in (-wide / 2 + .5, wide / 2 - .5):
        c.box((0, 2.85, z), (48.0, .3, .5))
        node.shape(p.steel).box((0, 4.55, z), (48.0, .06, .06))
        for x in range(-22, 23, 2):
            node.shape(p.steel).box((x, 4.28, z), (.05, .55, .05))
    node.shape(p.concrete).box((0, 3.5, -wide / 2 - .02), (48.0, 1.0, .04))
    node.shape(p.green).box((-5.0, 3.5, -wide / 2 - .05), (3.0, .8, .04))
    node.shape(p.pale).box((0, 2.98, 0), (6.0, .04, .3))


def city_block(node, p, high=12.0, variant=0):
    """A low city block below the freeway, its face on +x: a box with rows of lit windows and a lit sign on top."""
    node.shape(p.concrete if variant % 2 else p.bone).box((-6.0, high / 2 - 12.0, 0), (12.0, high, 14.0))
    lit = node.shape(p.pale)
    for f in range(1, int(high / 3.2)):
        lit.box((.02, f * 3.2 - 12.0, 0), (.03, .8, 10.0 - 2 * (f % 2)))
    node.shape(p.ember if variant % 3 == 0 else p.cyan).box((-1.5, high - 11.5, 0), (.2, 1.0, 6.0))


def code_block(node, p, high=14.0, deep=14.0, variant=0):
    """A building of the dissolving world, its face on +x: no wall, only its outline in columns of green glyphs, the
    head of each column white, gaps where columns have fallen away (built static; the code rain moves round it)."""
    import random
    rng = random.Random(variant * 31 + 7)
    lit, head = node.shape(p.code), node.shape(p.pale)
    columns = int(deep / .9)
    for c in range(columns):
        z = -deep / 2 + (c + .5) * deep / columns
        top = high * (.55 + .45 * rng.random())
        y = top
        first = True
        while y > -10.0:
            if rng.random() < .82:
                shape = head if first else lit
                w = .28 if rng.random() < .6 else .18
                shape.box((0, y, z), (.03, .3, w))
                if rng.random() < .4:
                    shape.box((0, y + .1, z + .08), (.03, .06, .16))
            first = False
            y -= .5
    for c in range(int(deep / 2.0)):                                                # the roof line, a row of glyphs
        node.shape(p.code).box((-1.0 * (c % 3), high + .2, -deep / 2 + c * 2.0), (.3, .3, .03))


def code_road(node, p):
    """Sixteen metres of the road dissolving: black, its lane lines and edges drawn in green glyphs."""
    node.shape(p.black).box((0, ROAD - .1, 0), (34.0, .2, 16.0))
    g = node.shape(p.code)
    for x in (-7.5, -4.5, -1.5, 1.5, 4.3, -13.0):
        for k in range(16):
            if (k * 5 + int(x)) % 7 in (0, 3):
                continue
            g.box((x, ROAD + .01, -7.5 + k), (.18, .01, .35))
    for x in (M_EDGE for M_EDGE in (MEDIAN, RAMP_OUT + .2)):
        for k in range(8):
            g.box((x, ROAD + .5 + .3 * (k % 3), -7 + 2 * k), (.06, .25, .3))
    node.shape(p.code).box(((RAMP_IN + RAMP_OUT) / 2, -.1, 0), (RAMP_OUT - RAMP_IN, .02, 16.0))


def phone_booth(node, p):
    """A public phone booth, door toward -z (the player walks into it): a narrow box of glass in a steel frame, a
    lit sign panel round its top, the telephone on the back wall, its handset on the hook."""
    s = node.shape(p.steel)
    w, d, h = 1.0, 1.0, 2.35
    for x in (-w / 2, w / 2):
        for z in (-d / 2, d / 2):
            s.box((x, h / 2, z), (.08, h, .08))
    s.box((0, h, 0), (w + .1, .12, d + .1))
    s.box((0, .04, 0), (w + .1, .08, d + .1))
    node.shape(p.pale).box((0, h - .2, 0), (w + .04, .22, d + .04))
    node.shape(p.black).box((0, h - .2, 0), (w + .06, .14, d - .3))
    node.shape(p.black).box((0, h - .2, 0), (w - .3, .14, d + .06))
    glass = node.shape(p.glass)
    for x in (-w / 2, w / 2):
        glass.box((x, 1.2, 0), (.02, 1.8, d - .1))
    glass.box((0, 1.2, d / 2), (w - .1, 1.8, .02))
    s.box((0, 1.25, d / 2 - .06), (.36, .56, .1))                           # the telephone
    node.shape(p.black).box((.12, 1.32, d / 2 - .14), (.08, .3, .06))       # its handset
    node.shape(p.pale).box((-.05, 1.12, d / 2 - .115), (.18, .2, .01))     # its keypad


# ================================================================ for tools/model_view.py
def _view(name, parts):
    from .matrix_palette import Palette
    p = Palette(True)
    root = Node(name)
    for index, (fill, at, args) in enumerate(parts):
        fill(root.child(f'{name}{index}', at=at), p, *args)
    return root


def view_bay(modkit=True):
    """A shot-up bay of the lobby beside a clean one."""
    return _view('ViewBay', [(lobby_bay, (0, 0, 0), (True, 3)), (lobby_bay, (0, 0, 8.0), (True, 0))])


def view_lobby_props(modkit=True):
    return _view('ViewLobby', [(metal_detector, (0, 0, 0), ()), (xray, (-2.4, 0, -2.0), ()), (security_desk, (3.0, 0, 0), ()),
                               (bench, (-4.0, 0, 0), ()), (planter, (5.0, 0, 0), ()), (directory, (6.5, 0, 0), ())])


def view_elevators(modkit=True):
    return _view('ViewElevators', [(elevator_wall, (0, 0, 0), ())])


def view_roof_props(modkit=True):
    return _view('ViewRoof', [(ac_unit, (-6, 0, 0), ()), (vent_stack, (-3, 0, 0), ()), (water_tower, (0, 0, 0), ()),
                              (antenna, (3, 0, 0), ()), (skylight, (5.5, 0, 0), ()), (stair_house, (9, 0, 0), ())])


def view_road(modkit=True):
    return _view('ViewRoad', [(road_tile, (0, 0, 0), ()), (gantry, (0, 0, 2.0), (True,)), (lamp_post, (MEDIAN, 0, -4.0), ()),
                              (flatbed, (0, 0, -10.0), ()), (sedan, (3.0, ROAD, -2.0), (None, 1)), (wrecked_sedan, (-3.0, ROAD, 3.0), (1,)),
                              (phone_booth, (0, 0, 6.0), ())])


def view_billboard(modkit=True):
    return _view('ViewBillboard', [(billboard, (0, 0, 0), (0,))])
