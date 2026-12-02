"""Inner walls and furniture that make Hotel After Hours read as a hotel at eye level.

The original rooms are 28 to 38 m wide, which is further than the game's fog lets the
player see. Everything here stands within nine metres of the lane: a lining of repeating
bays (their columns, doors and lights passing every six to eight metres are what give a
sense of speed) and furniture in the two strips the enemies do not use.

    lane            |x| < 1.6     nothing below 2.6 m, ever
    rope line       |x| = 2.15    under a metre high
    column 1        |x| 2.55-3.45 enemies run here
    inner strip     |x| 3.7-5.3   furniture; anything taller than a metre is tested against sightlines
    column 2        |x| 5.55-6.45 enemies run here
    wall strip      |x| 6.7-8.4   furniture, never in front of anybody
    lining          |x| 8.5       (4.7 in the corridors, where the chart keeps to column 1)

Mod-kit builds paint the furniture (red carpet, green palms, brass, a black piano). Stock
builds have two materials and use them for everything.
"""
from math import cos, floor, pi, sin

from . import modelkit as mk
from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

LANE, HEADROOM = 1.6, 2.6
WALL = 8.5            # the lining of the big rooms
NARROW = 4.7          # corridor walls
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}


class Palette:
    """Material names for a build. Stock builds fall back to the body and glow materials."""

    def __init__(self, modkit=False):
        self.modkit = modkit
        for name in ('BLUE', 'RED', 'GOLD', 'BONE', 'GUNMETAL', 'BLACK', 'GREEN', 'WHITE'):
            setattr(self, name.lower(), getattr(mk, 'PAINT_' + name) if modkit else BODY)
        for name in ('RED', 'GOLD', 'BLUE', 'BONE'):
            setattr(self, 'f' + name.lower(), getattr(mk, 'FLAT_' + name) if modkit else GLOW)
        self.body, self.glow, self.ember = BODY, GLOW, INVERT


# --------------------------------------------------------------------------
# Models. Each is built for the right-hand side: local +x points away from the lane.
# --------------------------------------------------------------------------
def _runner(p):
    root = Node('HotelRunner')
    root.shape(p.red).box((0, .008, 0), (3.5, .016, 8))
    for x in (-1.72, 1.72):
        root.shape(p.fgold).box((x, .02, 0), (.07, .012, 8))
    return root


def _rope_line(p):
    """Four metres of brass posts and velvet rope along the edge of the lane."""
    root = Node('HotelRopeLine')
    brass, rope = root.shape(p.gold), root.shape(p.red)
    for z in (-2, 0):
        brass.lathe((0, 0, z), (0, .05, z), ((0, .15), (1, .12)), sides=6)
        brass.tube((0, .05, z), (0, .92, z), .035, sides=5)
        brass.box((0, .95, z), (.1, .07, .1))
        rope.box((0, .78, z + 1), (.04, .04, 1.95))
    return root


def _wall(root, height, length, thick=.3):
    root.shape(BODY).box((thick / 2, height / 2, 0), (thick, height, length))


def _sconce(root, p, x, y, z):
    root.shape(p.gold).box((x - .06, y - .14, z), (.12, .05, .06))
    root.shape(GLOW).box((x - .15, y, z), (.14, .3, .2), taper=(1.5, 1.3))


def _picture(root, p, y, z, wide, high, colours):
    root.shape(p.gold).box((-.04, y, z), (.07, high + .16, wide + .16))
    first, second, third = colours
    root.shape(first).box((-.085, y, z), (.02, high, wide))
    root.shape(second).box((-.1, y - high * .18, z - wide * .2), (.02, high * .45, wide * .4))
    root.shape(third).box((-.1, y + high * .2, z + wide * .22), (.02, high * .3, wide * .3))
    root.shape(GLOW).box((-.2, y + high / 2 + .22, z), (.08, .05, wide * .5))


def _lobby_bay(p, windows=False, broken=False):
    """Eight metres of lobby arcade: a marble column, an arch beam, a beam across the lane.

    `broken` is the glazed bay a motorbike comes through: its middle lights are left out,
    and the stunt in gunkata/hotel_stunts.py supplies them as glass that breaks.
    """
    root = Node('HotelLobbyBreak' if broken else 'HotelLobbyWindows' if windows else 'HotelLobbyArcade')
    windows = windows or broken
    stone, trim = root.shape(p.bone), root.shape(p.gold)
    stone.box((-.75, 3.0, -4), (.6, 6.0, .6))
    for y in (.15, 5.85):
        trim.box((-.75, y, -4), (.8, .3, .8))
    root.shape(BODY).box((-.75, 6.15, 0), (.5, .5, 8))
    root.shape(BODY).box((-4.6, 6.65, -4), (7.8, .4, .5))          # across to the centre of the lane, above everyone
    _sconce(root, p, -1.05, 2.5, -3.6)
    if windows:
        # A low sill and tall glazing bars: the helicopter is seen through these.
        root.shape(BODY).box((.15, .5, 0), (.3, 1.0, 8))
        root.shape(BODY).box((.15, 5.6, 0), (.3, 1.6, 8))
        for z in (-2.4, 2.4) if broken else (-2.4, -.8, .8, 2.4):
            trim.box((.15, 2.9, z), (.08, 3.8, .08))
        for z in (-3.05, 3.05) if broken else (0,):
            trim.box((.15, 2.9, z), (.08, .08, 1.3 if broken else 7.4))
    else:
        _wall(root, 6.4, 8)
        trim.box((-.02, 1.1, 0), (.06, .08, 8))
        _picture(root, p, 2.7, .4, 2.4, 1.5, (p.blue, p.red, p.bone))
    return root


def _entrance(p):
    """The hotel front and its revolving door, which the level starts by walking through."""
    root = Node('HotelEntrance')
    wall, light, brass = root.shape(BODY), root.shape(GLOW), root.shape(p.gold)
    for side in (-1, 1):
        wall.box((side * 5.45, 3.2, 0), (6.1, 6.4, .3))
        for x in (4.0, 6.6):
            light.box((side * x, 2.7, -.17), (1.3, 3.4, .04))
            brass.box((side * x, 2.7, -.2), (.06, 3.4, .04))
        for angle in (-20, 0, 20):                                    # the drum's curved glass
            at = (side * 2.1 * cos(angle * pi / 180), 0, 2.1 * sin(angle * pi / 180))
            brass.box((0, 1.5, 0), (.05, 3.0, .76), rot=euler(y=-side * angle), at=at)
            light.box((0, 2.9, 0), (.07, .08, .7), rot=euler(y=-side * angle), at=at)
        for z in (-.72, .72):                                         # door wings, parked
            brass.box((side * 1.8, 1.5, z), (.04, 2.8, .05))
        light.box((side * 1.8, 1.0, 0), (.03, .06, 1.4))
    wall.box((0, 4.8, 0), (4.8, 3.2, .3))
    brass.lathe((0, 3.0, 0), (0, 3.2, 0), ((0, 2.35), (1, 2.35)), sides=12)
    light.box((0, 3.75, -.2), (2.6, .4, .06))
    return root


def _reception(p):
    """A long desk with a bell and a lamp, and the key rack on the wall behind it."""
    root = Node('HotelReception')
    body, light = root.shape(BODY), root.shape(GLOW)
    body.box((0, .52, 0), (.7, 1.04, 6.4))
    root.shape(p.bone).box((0, 1.08, 0), (.9, .08, 6.6))
    light.box((-.37, .95, 0), (.03, .05, 6.2))
    brass = root.shape(p.gold)
    brass.box((-.2, 1.13, -1.2), (.16, .02, .16))
    brass.dome((-.2, 1.14, -1.2), (.07, .07, .07), sides=6, bands=2, sweep=90)       # the bell
    brass.tube((-.1, 1.12, 2.4), (-.1, 1.5, 2.4), .02, sides=4)
    light.box((-.1, 1.58, 2.4), (.2, .16, .2), taper=(.6, .6))
    body.box((.1, 1.3, .6), (.08, .34, .5))                                          # register
    root.shape(p.black).box((1.05, 2.0, 0), (.08, 1.3, 3.4))
    for row in range(3):
        root.shape(p.bone).box((1.0, 1.55 + row * .42, 0), (.1, .03, 3.3))
        for column in range(7):
            root.shape(p.fgold).box((.99, 1.72 + row * .42, -1.35 + column * .45), (.02, .14, .06))
    light.box((1.02, 3.05, 0), (.05, .22, 2.4))
    return root


def _seat(shape, x, z, length):
    shape.box((x, .24, z), (.8, .48, length))
    shape.box((x + .32, .62, z), (.18, .46, length))
    for end in (-1, 1):
        shape.box((x, .44, z + end * (length / 2 - .08)), (.8, .32, .16))


def _lounge(p):
    """A sofa, a low table, an armchair and a lamp, all under a metre and facing the lane."""
    root = Node('HotelLounge')
    _seat(root.shape(p.red), 0, 0, 1.9)
    _seat(root.shape(p.red), 0, 2.9, .85)
    root.shape(p.black).box((-.05, .38, 1.65), (.5, .06, .9))
    root.shape(p.gold).box((-.05, .18, 1.65), (.3, .36, .6))
    root.shape(p.gold).box((.1, .3, -1.45), (.4, .6, .4))
    root.shape(GLOW).box((.1, .8, -1.45), (.26, .3, .26), taper=(.6, .6))
    return root


def _palm(p):
    root = Node('HotelPalm')
    root.shape(p.gold).lathe((0, 0, 0), (0, .5, 0), ((0, .2), (1, .3)), sides=6)
    root.shape(BODY).tube((0, .5, 0), (0, 1.5, 0), .05, sides=5)
    leaf = root.shape(p.green)
    for index in range(7):
        angle = index * 2 * pi / 7
        dx, dz = cos(angle), sin(angle)
        px, pz = -dz, dx
        bend, tip = (dx * .42, 2.15, dz * .42), (dx * .8, 1.75, dz * .8)
        leaf.plate(((px * .1, 1.5, pz * .1), (-px * .1, 1.5, -pz * .1),
                    (bend[0] - px * .13, bend[1], bend[2] - pz * .13),
                    (bend[0] + px * .13, bend[1], bend[2] + pz * .13)), .02)
        leaf.plate(((bend[0] + px * .13, bend[1], bend[2] + pz * .13),
                    (bend[0] - px * .13, bend[1], bend[2] - pz * .13),
                    (tip[0] - px * .02, tip[1], tip[2] - pz * .02),
                    (tip[0] + px * .02, tip[1], tip[2] + pz * .02)), .02)
    return root


def luggage_trolley(root, p, wide=.62):
    """A brass birdcage trolley loaded with cases. Shared with the one that is shoved down the lane."""
    brass = root.shape(p.gold)
    root.shape(p.red).box((0, .22, 0), (wide, .1, 1.2))
    for z in (-.55, .55):
        for x in (-wide / 2 + .03, wide / 2 - .03):
            brass.box((x, .98, z), (.04, 1.5, .04))
        brass.box((0, 1.74, z), (wide - .02, .04, .04))
    brass.box((0, 1.74, 0), (.04, .04, 1.14))
    root.shape(p.blue).box((0, .48, -.2), (wide - .12, .42, .7))
    root.shape(p.bone).box((0, .82, -.15), (wide - .18, .26, .56))
    root.shape(p.green).box((0, .5, .38), (wide - .16, .46, .26))


def _luggage(p):
    """A loaded luggage trolley, and two more cases on the floor beside it."""
    root = Node('HotelLuggageCart')
    luggage_trolley(root, p)
    root.shape(p.red).box((.1, .3, 1.1), (.5, .6, .24))
    root.shape(p.blue).box((-.05, .2, 1.5), (.56, .4, .3))
    return root


def _table(p):
    """A round table with a cloth to the floor, a candle and four gilt chairs."""
    root = Node('HotelRoundTable')
    root.shape(p.white).lathe((0, 0, 0), (0, .74, 0), ((0, .62), (1, .55)), sides=8)
    root.shape(GLOW).box((0, .82, 0), (.07, .16, .07))
    chair = root.shape(p.gold)
    for index in range(4):
        angle = 45 + index * 90
        at = (.85 * cos(angle * pi / 180), 0, .85 * sin(angle * pi / 180))
        turn = euler(y=-angle)
        chair.box((0, .23, 0), (.3, .46, .3), rot=turn, at=at)
        chair.box((.16, .72, 0), (.05, .52, .34), rot=turn, at=at)
    return root


def _guest(shape, z, tall, arms, dress=False):
    """A party guest as a flat shadow on frosted glass: `arms` are degrees from hanging, per arm."""
    x = -.09
    shape.box((x, tall - .13, z), (.02, .26, .2))
    shape.box((x, tall - .62, z), (.02, .62, .44), taper=(1, 1.2))
    shape.box((x, (tall - .92) / 2, z), (.02, tall - .92, .5 if dress else .34), taper=(1, .6 if dress else 1))
    for side in (-1, 1):
        shape.box((0, -.3, 0), (.02, .6, .1), rot=euler(x=side * arms[side > 0]), at=(x, tall - .36, z + side * .25))


def _salon_party(p):
    """Eight metres of ballroom wall with a long frosted window onto the next room, where a party is going on."""
    root = Node('HotelSalonParty')
    root.shape(p.bone).box((-.12, 3.5, -4), (.26, 7.0, .6))
    root.shape(p.gold).box((-.05, 6.9, 0), (.2, .2, 8))
    _sconce(root, p, -.25, 2.4, -4)
    _wall(root, 7.0, 8)
    root.shape(GLOW).box((-.04, 2.25, .2), (.04, 3.1, 6.2))
    trim = root.shape(p.gold)
    for y in (.66, 3.84):
        trim.box((-.06, y, .2), (.08, .08, 6.36))
    for z in (-2.94, -.85, 1.25, 3.34):
        trim.box((-.06, 2.25, z), (.08, 3.1, .08))
    crowd = root.shape(p.black)
    for z, tall, arms, dress in ((-2.2, 1.72, (20, 150), False), (-1.4, 1.6, (40, 30), True), (0, 1.8, (150, 150), False),
                                 (1.5, 1.63, (160, 20), True), (2.5, 1.76, (10, 95), False)):
        _guest(crowd, z, tall, arms, dress)
    root.shape(BODY).box((-.07, .35, .2), (.06, .7, 6.2))          # the panel under the glass hides their legs
    return root


def _salon_bay(p, windows=False):
    """Eight metres of ballroom wall: a pilaster, drapes either side of a tall mirror, a cornice."""
    root = Node('HotelSalonWindows' if windows else 'HotelSalonBay')
    root.shape(p.bone).box((-.12, 3.5, -4), (.26, 7.0, .6))
    root.shape(p.gold).box((-.05, 6.9, 0), (.2, .2, 8))
    _sconce(root, p, -.25, 2.4, -4)
    drape = root.shape(p.red)
    for z in (-1.5, 1.5):
        drape.box((-.12, 3.1, z), (.2, 5.4, .7), taper=(1, .55))
    drape.box((-.14, 5.75, 0), (.24, .5, 3.6))
    if windows:
        root.shape(BODY).box((.15, .45, 0), (.3, .9, 8))
        root.shape(BODY).box((.15, 6.4, 0), (.3, 1.2, 8))
        for z in (-3.0, 3.0):
            root.shape(BODY).box((.15, 3.35, z), (.3, 4.9, 2.0))
        for z in (-.5, .5):
            root.shape(p.gold).box((.15, 3.35, z), (.07, 4.9, .07))
    else:
        _wall(root, 7.0, 8)
        frame = root.shape(GLOW)
        for z in (-.9, .9):
            frame.box((-.03, 3.0, z), (.04, 4.0, .06))
        frame.box((-.03, 5.0, 0), (.04, .06, 1.86))
    return root


def _stage(p):
    """A low stage against the wall with footlights and a pleated curtain."""
    root = Node('HotelStage')
    root.shape(BODY).box((0, .3, 0), (1.7, .6, 9))
    for index in range(6):
        root.shape(GLOW).box((-.78, .64, -3.75 + index * 1.5), (.14, .1, .3))
    for index in range(9):
        root.shape(p.red).box((.72 - .08 * (index % 2), 2.9, -4 + index), (.14, 4.6, .98))
    root.shape(p.gold).box((.6, 5.3, 0), (.4, .35, 9.2))
    root.shape(p.gold).tube((-.3, .6, 2.6), (-.3, 1.9, 2.6), .02, sides=4)             # microphone
    root.shape(p.black).box((-.3, 1.95, 2.6), (.07, .12, .07))
    return root


def _piano(p):
    root = Node('HotelGrandPiano')
    case = root.shape(p.black)
    outline = ((-.75, -.7), (.75, -.7), (.75, .3), (.55, .9), (.2, 1.35), (-.3, 1.5), (-.75, 1.2))
    case.profile(outline, .66, .96, axis='y')
    for x, z in ((-.6, -.5), (.6, -.5), (-.2, 1.2)):
        case.box((x, .33, z), (.1, .66, .1))
    root.shape(p.white).box((0, .9, -.78), (1.3, .04, .16))
    case.plate(((-.75, .98, -.6), (-.75, .98, 1.2), (.5, 1.8, 1.2), (.6, 1.8, -.6)), .04)       # the raised lid
    case.tube((.45, .96, .2), (.45, 1.76, .2), .015, sides=4)
    root.shape(p.red).box((0, .24, -1.3), (.6, .48, .34))
    return root


DOOR_WIDE, DOOR_HIGH = .95, 2.1


def _corridor_bay(p, picture=0, doorway=False):
    """Six metres of guest corridor: a numbered door or a painting, a sconce, a ceiling light.

    `doorway` leaves the door out of its frame and shows the lit room behind: the leaf is a
    separate animated prop (gunkata/hotel_stunts.py) that is flung open as somebody steps out.
    """
    root = Node('HotelCorridorDoorway' if doorway else f'HotelCorridorPicture{picture}' if picture
                else 'HotelCorridorDoor')
    root.shape(BODY).box((-2.35, 4.38, 0), (4.7, .16, 6))
    root.shape(GLOW).box((-4.2, 4.28, 0), (1.0, .04, .6))
    _sconce(root, p, 0, 2.15, 2.3)
    if doorway:
        half = DOOR_WIDE / 2
        for end in (-1, 1):
            z, length = end * (3 + half) / 2, 3 - half
            root.shape(BODY).box((.15, 2.15, z), (.3, 4.3, length))
            root.shape(p.bone).box((-.03, .1, z), (.06, .2, length))
            root.shape(p.gold).box((-.02, 1.0, z), (.04, .06, length - .12))
            root.shape(BODY).box((1.0, 1.25, end * 1.3), (1.4, 2.5, .1))             # the room's side walls
        root.shape(BODY).box((.15, (DOOR_HIGH + 4.3) / 2, 0), (.3, 4.3 - DOOR_HIGH, DOOR_WIDE))
        root.shape(BODY).box((1.0, 2.5, 0), (1.4, .1, 2.7))
        root.shape(GLOW).box((1.7, 1.2, 0), (.05, 2.4, 2.6))                         # and the light in it
    else:
        _wall(root, 4.3, 6)
        root.shape(p.bone).box((-.03, .1, 0), (.06, .2, 6))
        root.shape(p.gold).box((-.02, 1.0, 0), (.04, .06, 6))
    if picture:
        colours = ((p.blue, p.red, p.bone), (p.green, p.gold, p.white))[picture - 1]
        _picture(root, p, 2.2, 0, 2.0, 1.3, colours)
        root.shape(p.gold).box((-.25, .8, 0), (.4, .05, 1.4))
        for z in (-.6, .6):
            root.shape(p.gold).box((-.25, .4, z), (.3, .8, .05))
        root.shape(p.bone).lathe((-.25, .83, 0), (-.25, 1.25, 0), ((0, .08), (.5, .16), (1, .07)), sides=6)
    else:
        frame = root.shape(p.bone)
        for z in (-.53, .53):
            frame.box((-.05, 1.1, z), (.1, 2.2, .1))
        frame.box((-.05, 2.2, 0), (.1, .12, 1.16))
        if not doorway:
            room_door(root, p)
    return root


def room_door(root, p, side=1, z=0.0):
    """The leaf of a guest-room door with its number plate and handle, closed, centred on `z`.

    Shared with the doors that open. `side` is the wall it hangs in: its face is toward the lane.
    """
    root.shape(p.blue).box((-side * .03, DOOR_HIGH / 2, z), (.06, DOOR_HIGH, DOOR_WIDE))
    root.shape(p.fgold).box((-side * .07, 1.62, z), (.02, .12, .2))
    root.shape(p.gold).box((-side * .09, 1.0, z + .36), (.06, .04, .12))


def bar_shelves(root, p, length, x=0.0):
    """Three brass shelves of bottles, centred on the node. Shared with the collapsing section."""
    count = max(2, round(length / .55))
    flats = (p.fgold, p.fred, p.fblue, GLOW, p.fbone)
    for row, y in enumerate((1.35, 1.85, 2.35)):
        root.shape(p.gold).box((x - .08, y, 0), (.3, .04, length - .1))
        for index in range(count):
            z = -length / 2 + (index + .5) * length / count
            root.shape(flats[(index + row * 2) % 5]).box((x - .1, y + .17, z), (.09, .3, .09), taper=(.4, .4))


def _back_bar(p):
    root = Node('HotelBackBar')
    root.shape(BODY).box((.1, 1.7, 0), (.1, 2.4, 4))
    root.shape(BODY).box((-.1, .5, 0), (.5, 1.0, 4))
    bar_shelves(root, p, 4)
    root.shape(GLOW).box((-.1, 2.78, 0), (.05, .05, 3.9))
    return root


def _bar_counter(p):
    """Four metres of bar with a brass foot rail and three stools."""
    root = Node('HotelBarCounter')
    root.shape(BODY).box((0, .52, 0), (.6, 1.04, 4))
    root.shape(p.black).box((0, 1.08, 0), (.75, .07, 4))
    root.shape(p.gold).box((-.42, .25, 0), (.05, .05, 4))
    root.shape(GLOW).box((-.32, .98, 0), (.03, .04, 3.8))
    for z in (-1.3, 0, 1.3):
        root.shape(p.red).lathe((-.62, .72, z), (-.62, .8, z), ((0, .18), (1, .18)), sides=6)
        root.shape(p.gold).box((-.62, .36, z), (.05, .72, .05))
        root.shape(p.gold).lathe((-.62, 0, z), (-.62, .04, z), ((0, .2), (1, .2)), sides=6)
    for z in (.6, .75):
        root.shape(p.gold).box((.05, 1.24, z), (.05, .26, .05))                 # beer taps
    return root


def _gallery_bay(p):
    """Eight metres of gallery wall: two canvases under picture lights and a bench."""
    root = Node('HotelGalleryBay')
    _wall(root, 6.0, 8)
    root.shape(p.bone).box((-.03, .12, 0), (.06, .24, 8))
    _picture(root, p, 2.5, -1.9, 2.6, 1.9, (p.red, p.black, p.gold))
    _picture(root, p, 2.3, 2.2, 1.5, 2.2, (p.blue, p.white, p.green))
    root.shape(p.black).box((-1.1, .42, 0), (.45, .1, 2.2))
    for z in (-.9, .9):
        root.shape(p.black).box((-1.1, .2, z), (.4, .4, .08))
    return root


def _plinth(p, kind):
    root = Node(f'HotelPlinth{kind}')
    root.shape(p.bone).box((0, .5, 0), (.5, 1.0, .5))
    root.shape(GLOW).box((0, 1.01, 0), (.54, .03, .54))
    if kind == 1:
        root.shape(p.gold).dome((0, 1.36, 0), (.3, .3, .3), sides=6, bands=3, sweep=180)
    elif kind == 2:
        for index in range(3):
            root.shape(p.black).box((0, 1.16 + index * .24, 0), (.36 - index * .07, .24, .36 - index * .07),
                                    rot=euler(y=index * 30))
    else:
        root.shape(p.blue).lathe((0, 1.03, 0), (0, 1.7, 0), ((0, .1), (.4, .24), (.8, .09), (1, .14)), sides=6)
    return root


def _service_bay(p, doorway=False):
    """Six metres of service corridor: bare wall, three pipes, a riser with a valve, a caged lamp."""
    root = Node('HotelServiceDoorway' if doorway else 'HotelServiceWall')
    if doorway:
        for z in (-2.2, 2.2):
            root.shape(BODY).box((.15, 2.2, z), (.3, 4.4, 1.6))
        root.shape(BODY).box((.15, 3.6, 0), (.3, 1.6, 2.8))
        for z in (-1.4, 1.4):                                          # swing doors, already flung open
            root.shape(p.gunmetal).box((.75, 1.3, z), (1.2, 2.6, .06))
    else:
        _wall(root, 4.4, 6)
        root.shape(p.gunmetal).tube((-.12, 0, -2), (-.12, 3.3, -2), .06, sides=5)
        root.shape(p.red).lathe((-.2, 1.2, -2), (-.26, 1.2, -2), ((0, .16), (1, .16)), sides=6)
    root.shape(p.fgold).box((-.02, .14, 0), (.04, .12, 6))
    for y, radius, material in ((3.3, .09, p.gunmetal), (3.58, .06, p.red), (3.8, .07, p.blue)):
        root.shape(material).tube((-.16, y, -3), (-.16, y, 3), radius, sides=5)
    root.shape(p.gunmetal).box((-.1, 3.5, 2.4), (.2, .8, .06))
    root.shape(GLOW).box((-.12, 2.5, 1.2), (.14, .22, .3))
    root.shape(p.gunmetal).box((-.12, 2.66, 1.2), (.2, .05, .36))
    return root


def _service_duct(p):
    root = Node('HotelServiceDuct')
    root.shape(p.gunmetal).box((0, 4.15, 0), (9.4, .45, .9))
    root.shape(p.fgold).box((0, 3.91, -.46), (9.4, .06, .03))
    return root


def laundry_cart(root, p):
    """A canvas laundry bin on a steel frame, heaped with linen. Shared with the cart that is shoved across."""
    root.shape(p.gunmetal).box((0, .16, 0), (.62, .08, 1.0))
    root.shape(p.white).box((0, .56, 0), (.6, .7, .98), taper=(1.08, 1.05))
    root.shape(p.white).box((.03, .95, -.1), (.5, .14, .6), taper=(.7, .7))
    root.shape(p.gunmetal).box((0, .98, -.56), (.6, .04, .04))
    for x in (-.25, .25):
        for z in (-.4, .4):
            root.shape(p.black).box((x, .06, z), (.06, .12, .12))


def _laundry(p):
    root = Node('HotelLaundryCart')
    laundry_cart(root, p)
    return root


def _trolley(p):
    """A room-service trolley: a cloth, a cloche, a bottle."""
    root = Node('HotelServiceTrolley')
    steel = root.shape(p.gunmetal)
    steel.box((0, .2, 0), (.5, .04, .9))
    for x in (-.22, .22):
        for z in (-.4, .4):
            steel.box((x, .4, z), (.03, .8, .03))
    root.shape(p.white).box((0, .78, 0), (.56, .12, .96))
    root.shape(p.gold).dome((0, .84, -.15), (.18, .16, .18), sides=6, bands=2, sweep=90)
    root.shape(p.fgold).box((0, .97, .28), (.07, .26, .07), taper=(.4, .4))
    return root


def car_body(root, p, paint, lamps=True):
    """A plain saloon, nose toward -z. Shared with the car that slides across the garage."""
    root.shape(paint).profile(((-2.1, .3), (-2.1, .7), (-1.5, .86), (-.7, .9), (-.2, 1.36), (1.1, 1.36),
                               (1.6, .95), (2.1, .9), (2.1, .3)), -.85, .85, bevel=.12)
    glass = root.shape(p.black)
    for side in (-1, 1):
        glass.box((side * .86, 1.12, .45), (.03, .34, 1.5))
        for z in (-1.35, 1.35):
            glass.tube((side * .62, .32, z), (side * .9, .32, z), .32, sides=6)
        if lamps:
            root.shape(GLOW).box((side * .55, .68, -2.11), (.34, .13, .04))
            root.shape(INVERT).box((side * .55, .78, 2.11), (.4, .1, .04))


def _parked_car(p, index):
    root = Node(f'HotelParkedCar{index}')
    car_body(root, p, (p.blue, p.red, p.white)[index - 1])
    return root


def _garage_pillar(p):
    """A concrete pillar with a painted band and a level number, a beam along and one across."""
    root = Node('HotelGaragePillar')
    root.shape(p.bone).box((0, 3.25, 0), (.6, 6.5, .6))
    root.shape(p.fgold).box((0, 1.25, 0), (.63, .5, .63))
    root.shape(p.red).box((0, .14, 0), (.7, .28, .7))
    digit = root.shape(p.fbone)                                          # a "2" on the face toward the lane
    for y, z in ((2.5, 0), (2.2, 0), (1.9, 0)):
        digit.box((-.31, y, z), (.02, .06, .28))
    digit.box((-.31, 2.35, .11), (.02, .3, .06))
    digit.box((-.31, 2.05, -.11), (.02, .3, .06))
    return root


def _garage_beams(p):
    root = Node('HotelGarageBeams')
    root.shape(BODY).box((0, 6.7, 4), (.5, .6, 8))
    root.shape(BODY).box((-2.45, 6.7, 0), (4.9, .4, .5))
    root.shape(GLOW).box((-.4, 6.36, 4), (.15, .06, 5))
    for z in (1.4, 4.0, 6.6):                                            # bay lines on the floor
        root.shape(p.fbone).box((2.9, .012, z), (4.2, .02, .1))
    return root


def _cross_wall(p):
    """Closes the gap where a wide room narrows to a corridor."""
    root = Node('HotelCrossWall')
    root.shape(BODY).box((0, 2.2, 0), (3.8, 4.4, .3))
    root.shape(p.gold).box((0, 1.0, -.16), (3.8, .06, .03))
    _sconce(root, p, 0, 2.3, 0)
    return root


BUILDERS = {
    'HotelRunner': _runner, 'HotelRopeLine': _rope_line, 'HotelLobbyArcade': _lobby_bay,
    'HotelLobbyWindows': lambda p: _lobby_bay(p, True), 'HotelLobbyBreak': lambda p: _lobby_bay(p, broken=True),
    'HotelCorridorDoorway': lambda p: _corridor_bay(p, doorway=True), 'HotelEntrance': _entrance,
    'HotelReception': _reception, 'HotelLounge': _lounge, 'HotelPalm': _palm, 'HotelLuggageCart': _luggage,
    'HotelRoundTable': _table, 'HotelSalonBay': _salon_bay, 'HotelSalonParty': _salon_party, 'HotelSalonWindows': lambda p: _salon_bay(p, True),
    'HotelStage': _stage, 'HotelGrandPiano': _piano, 'HotelCorridorDoor': _corridor_bay,
    'HotelCorridorPicture1': lambda p: _corridor_bay(p, 1), 'HotelCorridorPicture2': lambda p: _corridor_bay(p, 2),
    'HotelBackBar': _back_bar, 'HotelBarCounter': _bar_counter, 'HotelGalleryBay': _gallery_bay,
    'HotelPlinth1': lambda p: _plinth(p, 1), 'HotelPlinth2': lambda p: _plinth(p, 2),
    'HotelPlinth3': lambda p: _plinth(p, 3), 'HotelServiceWall': _service_bay,
    'HotelServiceDoorway': lambda p: _service_bay(p, True), 'HotelServiceDuct': _service_duct,
    'HotelLaundryCart': _laundry, 'HotelServiceTrolley': _trolley, 'HotelGaragePillar': _garage_pillar,
    'HotelGarageBeams': _garage_beams, 'HotelCrossWall': _cross_wall,
    'HotelParkedCar1': lambda p: _parked_car(p, 1), 'HotelParkedCar2': lambda p: _parked_car(p, 2),
    'HotelParkedCar3': lambda p: _parked_car(p, 3),
}


# --------------------------------------------------------------------------
# Placement
# --------------------------------------------------------------------------
def _segment_hits_box(a, b, lo, hi):
    enter, leave = 0.0, 1.0
    for k in range(3):
        d = b[k] - a[k]
        if abs(d) < 1e-9:
            if not lo[k] <= a[k] <= hi[k]:
                return False
            continue
        t0, t1 = (lo[k] - a[k]) / d, (hi[k] - a[k]) / d
        if t0 > t1:
            t0, t1 = t1, t0
        enter, leave = max(enter, t0), min(leave, t1)
        if enter > leave:
            return False
    return True


class Dresser:
    """Places props and refuses any that would stand in the lane, in an enemy's path or in front of one."""

    def __init__(self, beat_data, palette, keep_out=()):
        self.palette = palette
        self.nodes, self.boxes, self.members = {}, {}, []
        self.keep_out = list(keep_out)          # (x0, x1, z0, z1) left alone for set pieces and existing props
        self.builders = dict(BUILDERS)          # register() adds a level's own models (gunkata/hotel_galleries.py)
        self.rejected = 0
        self.sights, self.paths = [], []
        for row in beat_data:
            at = float(row['time'])
            for target in row['targets']:
                if target['enemyType'] in ('Shield', 'FlyingBomb', 'Mounted Enemy'):
                    continue
                col, level = (int(v) for v in target['placement'].split(','))
                offset = [float(v) for v in target['enemyOffset'].split(',')]
                x, y = col * 3 + offset[0], level * 4 + offset[1]
                z = at * 3 + REACH[target['distance']] + offset[2]
                # A pop-in is not there before its row's time, so nothing can hide it then.
                first = 0.0 if target['enemySequence'].startswith(('BeatSpawn', '__Robot')) else -1.25
                self.sights.append((at, x, y, z, first))
                if y < .5:
                    self.paths.append((x - .5, x + .5, z - .8, z + 10))
            for obstacle in (*row['obstacles'], *row.get('dynamicObstacles', ())):
                if obstacle['type'] != 'Sidestep':
                    self.keep_out.append((-2.4, 2.4, at * 3 - .4, at * 3 + 1.4))

    def register(self, key, builder):
        """Add a model `builder(palette) -> Node` under `key`, for put() and fits()."""
        self.builders[key] = builder

    def _model(self, key):
        if key not in self.nodes:
            node = self.builders[key](self.palette)
            assert node.name == key, (node.name, key)
            triangles = [tri for _, tri in node.world_triangles()]
            self.nodes[key] = node
            self.boxes[key] = [(tuple(min(p[k] for p in tri) for k in range(3)),
                                tuple(max(p[k] for p in tri) for k in range(3))) for tri in triangles]
        return self.boxes[key]

    @staticmethod
    def _world(box, x, y, z, yaw, stretch):
        lo, hi = box
        corners = [(cx, cz * stretch) for cx in (lo[0], hi[0]) for cz in (lo[2], hi[2])]
        c, s = cos(yaw), sin(yaw)
        turned = [(cx * c + cz * s, -cx * s + cz * c) for cx, cz in corners]
        xs, zs = [p[0] + x for p in turned], [p[1] + z for p in turned]
        return (min(xs), lo[1] + y, min(zs)), (max(xs), hi[1] + y, max(zs))

    def _bounds(self, key, x, y, z, yaw, stretch):
        boxes = [self._world(box, x, y, z, yaw, stretch) for box in self._model(key)]
        for lo, hi in boxes:
            if lo[0] < LANE and hi[0] > -LANE and lo[1] < HEADROOM and hi[1] > .05:
                raise ValueError(f'{key} at x {x:g}, z {z:g} stands in the lane.')
        lo = tuple(min(b[0][k] for b in boxes) for k in range(3))
        hi = tuple(max(b[1][k] for b in boxes) for k in range(3))
        return lo, hi, boxes

    def fits(self, key, x, z, *, yaw=0.0, y=0.0, stretch=1.0, keep=True, fine=False):
        """Whether put() would accept the prop, without placing it."""
        lo, hi, boxes = self._bounds(key, x, y, z, yaw, stretch)
        return self._clear(lo, hi, keep=keep, boxes=boxes if fine else None)

    def put(self, key, x, z, *, yaw=0.0, y=0.0, stretch=1.0, fixed=False, keep=True, fine=False):
        """Place a prop. `fixed` is for the lining, which is only checked against the lane.

        `keep=False` lets a prop overlap the keep-out boxes (a gate's head over a duck bar) while it is still
        refused in an enemy's path or line of sight. `fine` tests the paths and sight lines against each of its
        parts instead of its whole bounding box (a frame whose columns stand beside a path and whose arch is over it).
        """
        lo, hi, boxes = self._bounds(key, x, y, z, yaw, stretch)
        if not fixed and not self._clear(lo, hi, keep=keep, boxes=boxes if fine else None):
            self.rejected += 1
            return False
        half = yaw / 2
        self.members.append({'name': key, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,{sin(half):.5g},0,{cos(half):.5g}',
                             'scale': f'1,1,{stretch:.4g}'})
        return True

    def _clear(self, lo, hi, keep=True, boxes=None):
        for x0, x1, z0, z1 in (self.keep_out if keep else ()):
            if lo[0] < x1 and hi[0] > x0 and lo[2] < z1 and hi[2] > z0:
                return False
        parts = boxes or [(lo, hi)]
        for plo, phi in parts:
            if phi[1] > .1 and plo[1] < 2.0:
                for x0, x1, z0, z1 in self.paths:
                    if plo[0] < x1 and phi[0] > x0 and plo[2] < z1 and phi[2] > z0:
                        return False
        if hi[1] <= 1.0:
            return True          # the eye is at 1.65 m and looks down on it at nobody's chest
        inner = 0.0 if lo[0] < 0 < hi[0] else min(abs(lo[0]), abs(hi[0]))     # a prop over the lane can hide anyone
        for at, x, y, z, first in self.sights:
            if not lo[2] - 1 < z < hi[2] + 40 or abs(x) < inner - .5:
                continue
            for moment in (-1.25, -.8, -.4, 0, .5, 1.0):
                eye_z = (at + moment) * 3
                if moment < first or eye_z > hi[2]:
                    continue
                for lean in (-.4, 0, .4):
                    for height in (1.04, 1.64):
                        end = (x, y + height, z)
                        if _segment_hits_box((lean, 1.65, eye_z), end, lo, hi) and \
                                any(_segment_hits_box((lean, 1.65, eye_z), end, plo, phi) for plo, phi in parts):
                            return False
        return True

    def row(self, key, side, x, start, end, module, **options):
        """Fill start..end with a repeating bay, stretched a little so a whole number fits."""
        if isinstance(key, str):
            key = (key,)
        count = max(1, round((end - start) / module))
        length = (end - start) / count
        for index in range(count):
            z = start + (index + .5) * length
            self.put(key[index % len(key)], side * x, z, yaw=0 if side > 0 else pi, stretch=length / module,
                     **options)

    def result(self):
        """Models and culling groups: each prop is drawn from two cells before its own to one after."""
        groups = {}
        for member in self.members:
            cell = floor(float(member['point'].split(',')[2]) / 16)
            groups.setdefault((max(-1, cell - 2), cell + 1), []).append(member)
        models = [prop(key, node) for key, node in self.nodes.items()]
        return models, [{'range': f'{lo},{hi}', 'members': members} for (lo, hi), members in sorted(groups.items())]


def bays(start, end, module=8.0):
    """The (z0, z1) of each bay when start..end is filled with bays of about `module` metres."""
    count = max(1, round((end - start) / module))
    length = (end - start) / count
    return [(start + index * length, start + (index + 1) * length) for index in range(count)]


def opening(start, end, a, b, module=8.0):
    """The stretch of lining that leaving a..b open removes: whole bays."""
    hit = [bay for bay in bays(start, end, module) if bay[0] < b and bay[1] > a]
    return (hit[0][0], hit[-1][1])


def dress(beat_data, modkit, plan):
    """Furnish the hotel. `plan` holds the z positions the chart and the set pieces fix:

    drop, corridor (start, end), bar_end, gallery_end, service (start, end), finish; `open` is a
    list of (side, z0, z1) stretches of lining left out for a set piece; `windows` the same for
    stretches that are glazed; `broken` (side, z) the lobby window something comes through;
    `room_doors` (side, z) the guest-room doors that open; `keep_out` boxes (x0, x1, z0, z1)
    nothing may stand in.
    """
    p = Palette(modkit)
    d = Dresser(beat_data, p, plan.get('keep_out', ()))
    drop, (hall, hall_end), bar_end, gallery_end = plan['drop'], plan['corridor'], plan['bar_end'], plan['gallery_end']
    (service, service_end), finish = plan['service'], plan['finish']

    def lining(side, start, end, key, glazed, module=8.0, x=WALL):
        """A run of bays, glazed where the plan says so and missing where a set piece comes through."""
        for index, (z0, z1) in enumerate(bays(start, end, module)):
            z, length = (z0 + z1) / 2, z1 - z0
            if any(s == side and a < z1 and b > z0 for s, a, b in plan.get('open', ())):
                continue
            name = glazed if any(s == side and a <= z <= b for s, a, b in plan.get('windows', ())) else key
            if any(s == side and z0 <= at < z1 for s, at in plan.get('broken', ())):
                name = 'HotelLobbyBreak'
            if isinstance(name, tuple):
                name = name[index % len(name)]
            d.put(name, side * x, z, yaw=0 if side > 0 else pi, stretch=length / module, fixed=True)

    def scatter(key, side, x, places, **options):
        for z in places:
            d.put(key, side * x, z, yaw=0 if side > 0 else pi, **options)

    def steps(start, end, pace, shift=0.0):
        z = start + shift
        while z < end:
            yield z
            z += pace

    # The lobby: through the revolving door onto a red carpet between rope lines and marble columns.
    d.put('HotelEntrance', 0, 3.0, fixed=True)
    for z in steps(9, drop - 6, 8):
        d.put('HotelRunner', 0, z, fixed=True)
    for side in (-1, 1):
        lining(side, 3.2, drop - .8, 'HotelLobbyArcade', 'HotelLobbyWindows')
        scatter('HotelRopeLine', side, 2.15, steps(8, drop - 8, 4))
        scatter('HotelPalm', side, 7.35, steps(11.5, drop - 4, 16, 4 if side > 0 else 12))
    d.put('HotelReception', -7.2, 16.5, yaw=pi)
    scatter('HotelLuggageCart', 1, 4.5, (13, 30, 70))
    scatter('HotelLuggageCart', -1, 4.5, (38, 96))
    scatter('HotelLounge', 1, 4.5, (21, 44, 62, 80, 104))
    scatter('HotelLounge', -1, 4.5, (30, 50, 66, 84, 108))
    scatter('HotelLounge', 1, 7.3, (36, 54, 92))
    scatter('HotelLuggageCart', -1, 7.3, (28, 60, 78))

    # The ballroom: tables either side of the dance floor, a stage and a piano against the right wall.
    for side in (-1, 1):
        # Every third bay is frosted glass with the party in the next room behind it.
        lining(side, drop + .8, hall - .2, ('HotelSalonBay', 'HotelSalonParty', 'HotelSalonBay'), 'HotelSalonWindows')
        scatter('HotelRoundTable', side, 4.5, steps(drop + 4, hall - 5, 5.0, 0 if side > 0 else 2.5))
        scatter('HotelRoundTable', side, 7.3, steps(drop + 6, hall - 5, 5.0, 2.5 if side > 0 else 0))
    if d.put('HotelStage', 7.6, drop + 62):
        d.put('HotelGrandPiano', 7.65, drop + 60, y=.6)

    # Guest corridor, then a picture gallery of a passage: doors and paintings pass every three metres.
    middle = plan['middle']
    for side in (1, -1):
        for z0, z1 in bays(hall + .25, middle, 6.0):
            z = (z0 + z1) / 2
            opens = any(s == side and abs(z - at) < .5 for s, at in plan.get('room_doors', ()))
            d.put('HotelCorridorDoorway' if opens else 'HotelCorridorDoor', side * NARROW, z,
                  yaw=0 if side > 0 else pi, stretch=(z1 - z0) / 6, fixed=True)
    d.row(('HotelCorridorPicture1', 'HotelCorridorPicture2'), 1, NARROW, middle, hall_end, 6.0, fixed=True)
    for index, (z0, z1) in enumerate(bays(middle, hall_end, 6.0)):
        if not any(s == -1 and a < z1 and b > z0 for s, a, b in plan.get('corridor_open', ())):
            d.put(f'HotelCorridorPicture{2 - index % 2}', -NARROW, (z0 + z1) / 2, yaw=pi, stretch=(z1 - z0) / 6,
                  fixed=True)
    for z in steps(hall + 4.3, hall_end - 4, 8):
        d.put('HotelRunner', 0, z, fixed=True)
    scatter('HotelServiceTrolley', 1, 4.25, (hall + 10, hall + 31))
    scatter('HotelServiceTrolley', -1, 4.25, (hall + 19, hall + 40))

    # The bar: counter, stools and bottles down the left, sofas and a piano on the right under the windows.
    bar = hall_end + 1
    lining(-1, bar, bar_end, 'HotelSalonBay', 'HotelSalonWindows')
    lining(1, bar, bar_end, ('HotelSalonParty', 'HotelSalonBay'), 'HotelSalonWindows')
    for z in steps(bar + 4, bar_end - 3, 4):
        if d.put('HotelBarCounter', -7.3, z, yaw=pi):
            d.put('HotelBackBar', -8.3, z, yaw=pi)
    scatter('HotelLounge', 1, 7.3, steps(bar + 5, bar_end - 4, 9))
    scatter('HotelLounge', 1, 4.5, steps(bar + 9.5, bar_end - 4, 9))
    scatter('HotelPalm', 1, 7.4, steps(bar + 1, bar_end - 2, 18))
    d.put('HotelGrandPiano', 4.55, bar + 17) or d.put('HotelGrandPiano', 7.4, bar + 17)
    scatter('HotelRoundTable', -1, 4.5, steps(bar + 7, bar_end - 4, 7))

    # The gallery: canvases under picture lights, sculpture on plinths, the route roped off.
    for side in (-1, 1):
        lining(side, bar_end, gallery_end, 'HotelGalleryBay', 'HotelSalonWindows')
        scatter('HotelRopeLine', side, 2.15, steps(bar_end + 4, gallery_end - 6, 4))
        for index, z in enumerate(steps(bar_end + 5, gallery_end - 4, 6.0, 0 if side > 0 else 3)):
            key = f'HotelPlinth{index % 3 + 1}'
            d.put(key, side * 4.5, z) or d.put(key, side * 7.2, z)

    # The service corridors: bare walls, pipes and ducts, laundry and trolleys left against the walls.
    for side in (-1, 1):
        count = max(1, round((service_end - service) / 6))
        length = (service_end - service) / count
        for index in range(count):
            z0 = service + index * length
            z = z0 + length / 2
            if any(s == side and a < z0 + length and b > z0 for s, a, b in plan.get('open', ())):
                continue
            doorway = any(s == side and abs(z - at) < length / 2 for s, at in plan.get('doorways', ()))
            d.put('HotelServiceDoorway' if doorway else 'HotelServiceWall', side * NARROW, z,
                  yaw=0 if side > 0 else pi, stretch=length / 6, fixed=True)
        scatter('HotelLaundryCart', side, 4.2, steps(service + 5, service_end - 3, 17, 0 if side > 0 else 8))
        scatter('HotelServiceTrolley', side, 4.25, steps(service + 11, service_end - 3, 17, 0 if side > 0 else 8))
    for z in steps(service + 3, service_end - 2, 6):
        if not any(a < z < b for a, b in plan.get('no_ducts', ())):
            d.put('HotelServiceDuct', 0, z, fixed=True)

    for side in (-1, 1):
        for z in (hall_end, service):
            d.put('HotelCrossWall', side * 6.6, z, fixed=True)

    # The garage: pillars with a level number, bay lines, parked cars.
    for side in (-1, 1):
        for index, z in enumerate(steps(service_end + 5, finish + 24, 8)):
            if d.put('HotelGaragePillar', side * 4.9, z, yaw=0 if side > 0 else pi):
                d.put('HotelGarageBeams', side * 4.9, z, yaw=0 if side > 0 else pi, fixed=True)
            d.put(f'HotelParkedCar{(index + (side > 0)) % 3 + 1}', side * 7.9, z + 2.7, yaw=side * pi / 2)
            d.put(f'HotelParkedCar{(index + 1 + (side > 0)) % 3 + 1}', side * 7.9, z + 5.3, yaw=side * pi / 2)

    if plan.get('galleries'):
        # The upper floors the raised enemies stand on, the doorways they come out of, the frames round the
        # guard runs and the obstacles (gunkata/hotel_galleries.py, from the chart via its claim()).
        from .hotel_galleries import build

        build(d, plan)
    return d
