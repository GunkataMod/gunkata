"""Action-film events for Hotel After Hours, one every ten to twenty seconds.

A motorbike jumps in through a lobby window; a mezzanine comes off the lobby wall; a
helicopter with a searchlight passes the windows and later comes through the atrium glass;
a luggage trolley is shoved down the carpet at the player; a van comes through the ballroom
wall; the corridor doors are kicked open and guest-room doors are flung open by whoever
steps out of them; a wall is blown in ahead of a heavy; the back bar collapses bottle by
bottle; an aquarium bursts beside a heavy; the alarm lamps flash down the service corridor;
a laundry cart is shoved across it; a car slides across the garage.

Each is cued from the chart on an accent or in a rest, acts within about twelve metres
of the player, and comes to rest outside the lane and outside the columns enemies use.
"""
from .hotel_dressing import DOOR_WIDE, NARROW, WALL, Palette, bar_shelves, car_body, laundry_cart, luggage_trolley, room_door

from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

SPEED = 3.0
TROLLEY_LEAD = 2.75       # seconds before the player reaches the trolley that it is shoved: at rest 1.5 s before
DOOR_LEAD = .35           # a room door starts to open this long before somebody appears in it
PASS_START, PASS_TRAVEL, PASS_SECONDS = -24.0, 84.0, 9.3      # as the light cycles: alongside for two seconds
CRASH_AHEAD = 13.0        # metres ahead of the player that the helicopter's nose stops, on the impact
CRASH_LEAD = .95          # the crash prop's cue, before the impact
CRASH_REST = 1.32         # seconds from that cue until the wreck is still
HATCH_OPENS = CRASH_REST - .3      # the side hatch is flung open while the wreck settles: open and still as it stops


def wreck_crew(crash):
    """Where the wreck's crew stand, from the second of the impact: {name: (x, z)}.

    The helicopter stops nose toward the lane with its left side to the player. One is on the floor
    under the open hatch, one has stepped round the nose, one jumps down off the cabin roof between
    them. The chart and the prop both take the spots from here.
    """
    z = crash * SPEED + CRASH_AHEAD
    return {'hatch': (-6.3, z - 1.9), 'nose': (-3.9, z - .5), 'roof': (-5.1, z - 1.8)}


def _placement(name, x, y, z, yaw=0):
    from math import cos, sin

    return {'name': name, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,{sin(yaw / 2):.5g},0,{cos(yaw / 2):.5g}',
            'scale': '1,1,1'}


def _tumble(root, name, signal, start, end, spin, wait, seconds, build):
    """A piece thrown from start to end in an arc, turning as it goes. `build(node)` adds its shapes."""
    throw = root.child(name, at=start)
    piece = throw.child(name + 'Spin')
    build(piece)
    mid = tuple((a + b) / 2 + (0, 1.1, 0)[i] for i, (a, b) in enumerate(zip(start, end)))
    half = tuple(v / 2 for v in spin)
    throw.tween(signal, [('W', wait), ('T', start, mid, seconds * .45), ('T', mid, end, seconds * .55)])
    piece.tween(signal, [('W', wait), ('R', (0, 0, 0), half, seconds * .45), ('R', half, spin, seconds * .55)])


def _flash(root, name, signal, at, size, wait=0.0):
    ball = root.child(name, at=at, scale=.01)
    ball.shape(INVERT).dome((0, 0, 0), (size, size * .8, size), sides=8, bands=4, sweep=180)
    ball.shape(GLOW).dome((0, 0, 0), (size * .55, size * .5, size * .55), sides=6, bands=3, sweep=180)
    tiny = (.01, .01, .01)
    ball.tween(signal, [('W', wait), ('S', tiny, (1, 1, 1), .12), ('S', (1, 1, 1), (1.4, 1.2, 1.4), .25),
                        ('S', (1.4, 1.2, 1.4), tiny, .4)] if wait else
               [('S', tiny, (1, 1, 1), .12), ('S', (1, 1, 1), (1.4, 1.2, 1.4), .25), ('S', (1.4, 1.2, 1.4), tiny, .4)])


# --------------------------------------------------------------------------
# Helicopter
# --------------------------------------------------------------------------
def _helicopter(node, p, name, signal, seconds, slowing=False):
    """A small black helicopter, nose toward -z, with a rotor that turns for `seconds`."""
    hull, trim = node.shape(p.black), node.shape(p.fred)
    hull.profile(((-2.4, .9), (-2.0, 1.5), (-1.2, 2.0), (.4, 2.1), (1.2, 1.7), (1.4, 1.2), (.8, .6), (-1.6, .5)),
                 -.8, .8, bevel=.2)
    node.shape(p.fblue).box((0, 1.5, -1.75), (1.3, .5, .7), taper=(.7, .5))            # canopy
    hull.box((0, 1.55, 3.0), (.3, .34, 3.4), taper=(.6, .6))
    hull.plate(((0, 1.6, 4.2), (0, 1.6, 4.75), (0, 2.6, 4.9), (0, 2.5, 4.5)), .08)
    trim.box((0, 1.74, 2.6), (.32, .05, 2.4))
    for side in (-1, 1):
        hull.tube((side * .75, .12, -1.5), (side * .75, .12, 1.1), .05, sides=5)
        for z in (-1.0, .6):
            hull.box((side * .7, .35, z), (.05, .5, .05))
        trim.box((side * .82, 1.3, -.4), (.03, .1, 1.6))
        node.shape(GLOW).box((side * .5, .75, -2.3), (.2, .12, .1))
    hull.tube((0, 2.05, -.2), (0, 2.4, -.2), .08, sides=5)
    rotor = node.child(name + 'Rotor', at=(0, 2.42, -.2))
    for turn in (0, 90):
        rotor.shape(p.gunmetal).box((0, 0, 0), (5.2, .04, .26), rot=euler(y=turn))
    steps, beat = [], .09
    count = int(seconds / beat)
    for index in range(count):
        pace = beat * (1 + 3 * (index / count) ** 3) if slowing else beat
        a = (index % 3) * 120
        steps.append(('R', (0, a, 0), (0, a + 120, 0), pace))
    rotor.tween(signal, steps)
    return rotor


def _heli_pass(name, signal, side, height, p):
    """The helicopter overtakes outside the windows, sweeping a searchlight across the floor inside."""
    x = side * 11.0
    away = (side * 60, height + 30, PASS_START)          # out of sight until the cue and again after the pass
    root = Node(name)
    run = root.child(name + 'Run', at=away, rot=euler(y=180))
    _helicopter(run, p, name, signal, PASS_SECONDS)
    # The lamp hangs under the nose; its beam reaches the floor between the windows and the lane.
    # The beam never reaches the lane: at its widest it ends two metres short of it.
    lamp = run.child(name + 'Lamp', at=(0, .5, -1.6), rot=euler(z=side * 56))
    lamp.shape(GLOW).lathe((0, 0, 0), (0, -9.2, 0), ((0, .1), (1, .45)), sides=6)
    swing = [('R', (0, 0, side * 56), (0, 0, side * 67), 2.2), ('R', (0, 0, side * 67), (0, 0, side * 58), 1.6),
             ('R', (0, 0, side * 58), (0, 0, side * 68), 1.8), ('R', (0, 0, side * 68), (0, 0, side * 56), 2.4)]
    lamp.tween(signal, swing)
    start, end = (x, height, PASS_START), (x, height, PASS_START + PASS_TRAVEL)
    run.tween(signal, [('T', away, start, .01), ('T', start, end, PASS_SECONDS), ('T', end, away, .01)])
    return prop(name, root)


def _heli_crash(signal, span, p):
    """It comes through the atrium glass on the left, nose first, and stops short of the lane."""
    name = 'HotelHeliCrash'
    root = Node(name)
    lo, hi = span
    frame = root.shape(BODY)
    frame.box((-WALL - .15, 5.3, (lo + hi) / 2), (.3, 1.6, hi - lo))
    frame.box((-WALL - .15, .25, (lo + hi) / 2), (.3, .5, hi - lo))
    count = max(2, round((hi - lo) / 2.4))
    width = (hi - lo) / count
    for index in range(count + 1):
        root.shape(p.gold).box((-WALL - .15, 2.5, lo + index * width), (.12, 4.0, .12))
    for index in range(count):
        z = lo + (index + .5) * width
        if abs(z) < 3.2:
            land = (-7.4 + 1.1 * (index % 3), .08, z * 1.5 + (1.5 if index % 2 else -1.0))
            _tumble(root, f'{name}Pane{index}', signal, (-WALL - .1, 2.5, z), land,
                    (80 + 30 * index, 40 * index, 60), .62, .78,      # flat on the floor before the first of the crew appears
                    lambda piece: piece.shape(p.fblue).box((0, 0, 0), (.05, 3.9, width - .16)))
        else:
            root.shape(p.fblue).box((-WALL - .1, 2.5, z), (.05, 3.9, width - .16))
    fall = root.child(name + 'Fall', at=(-26, 5.2, -7))
    bank = fall.child(name + 'Bank', rot=euler(18, -70, 24))
    _helicopter(bank, p, name, signal, 4.2, slowing=True)
    # The hatch in the side that faces the player (the helicopter's left), and the lit cabin behind it.
    # It is flung open, back along the hull, once the wreck is still: the crew come out of it.
    bank.shape(GLOW).box((-.81, 1.25, -.1), (.03, 1.1, 1.4))
    hatch = bank.child(name + 'Hatch', at=(-.85, .65, .65))
    hatch.shape(p.black).box((0, .6, -.75), (.06, 1.2, 1.5))
    hatch.shape(p.fred).box((-.04, .6, -.75), (.02, .1, 1.3))
    hatch.tween(signal, [('W', HATCH_OPENS), ('R', (0, 0, 0), (0, 172, 0), .2), ('R', (0, 172, 0), (0, 160, 0), .2)])
    rest = (-7.05, 1.0, .5)
    fall.tween(signal, [('T', (-26, 5.2, -7), (-8.2, 1.9, 0), .8), ('T', (-8.2, 1.9, 0), (-6.9, .95, .4), .22),
                        ('T', (-6.9, .95, .4), rest, .3)])
    bank.tween(signal, [('R', (18, -70, 24), (6, -88, 10), .8), ('R', (6, -88, 10), (-9, -96, -16), .22),
                        ('R', (-9, -96, -16), (-6, -94, -13), .3)])
    _flash(root, name + 'Flash', signal, (-8.4, 2.2, 0), 3.0, .7)
    return prop(name, root)


# --------------------------------------------------------------------------
# Vehicles
# --------------------------------------------------------------------------
def _van(signal, span, p):
    """A black van, nose first through the ballroom wall on the left; the wall goes with it."""
    name = 'HotelVan'
    root = Node(name)
    lo, hi = span
    root.shape(BODY).box((-WALL - .15, 5.2, (lo + hi) / 2), (.3, 3.6, hi - lo))
    count = max(2, round((hi - lo) / 1.6))
    width = (hi - lo) / count
    for index in range(count):
        z = lo + (index + .5) * width

        def panel(piece, z=z):
            piece.shape(BODY).box((0, 0, 0), (.24, 3.4, width - .04))
            piece.shape(p.red).box((.13, .2, 0), (.03, 2.4, width * .5))
        if abs(z) < 2.0:
            land = (-7.4 + 1.3 * (index % 3), .15, -2.2 - 1.3 * (index % 2) + z * .4)
            _tumble(root, f'{name}Wall{index}', signal, (-WALL - .12, 1.7, z), land,
                    (75 - 20 * index, 30 + 25 * index, 85), .28, .85, panel)
        else:
            panel(root.child(f'{name}Wall{index}', at=(-WALL - .12, 1.7, z)))
    slide = root.child(name + 'Slide', at=(-24, 0, 0))
    body, lamp = slide.shape(p.black), slide.shape(GLOW)
    body.profile(((-2.4, .35), (-2.4, 2.2), (1.2, 2.2), (1.75, 1.5), (2.4, 1.3), (2.4, .35)), -1.0, 1.0,
                 axis='z', bevel=.1)
    for x in (-1.5, 1.5):
        for side in (-1, 1):
            body.tube((x, .36, side * .8), (x, .36, side * 1.04), .36, sides=6)
    for side in (-1, 1):
        lamp.box((2.41, .95, side * .7), (.05, .18, .36))
        slide.shape(p.fred).box((0, 1.25, side * 1.01), (4.4, .1, .02))
    slide.shape(p.fblue).box((1.5, 1.82, 0), (.5, .5, 1.7), taper=(.2, 1), top_shift=(-.2, 0))
    slide.tween(signal, [('T', (-24, 0, 0), (-8.7, 0, 0), .5), ('T', (-8.7, 0, 0), (-9.25, 0, 0), .2)])
    _flash(root, name + 'Flash', signal, (-8.3, 1.6, 0), 1.6, .3)
    return prop(name, root)


def _car(signal, p):
    """A car that comes out of the dark on the left, slides across the lane and spins to rest on the right."""
    name = 'HotelGarageCar'
    root = Node(name)
    slide = root.child(name + 'Slide', at=(-24, 0, 0))
    spin = slide.child(name + 'Spin', rot=euler(y=-90))
    car_body(spin, p, p.black)
    for side in (-1, 1):
        spin.shape(p.fred).box((side * .87, .78, 0), (.02, .08, 3.6))
    slide.tween(signal, [('T', (-24, 0, 0), (.4, 0, .9), .9), ('T', (.4, 0, .9), (5.3, 0, 2.7), .7),
                         ('T', (5.3, 0, 2.7), (5.9, 0, 3.0), .35)])
    spin.tween(signal, [('R', (0, -90, 0), (0, -100, 0), .9), ('R', (0, -100, 0), (0, -165, 0), .7),
                        ('R', (0, -165, 0), (0, -200, 0), .35)])
    return prop(name, root)


def _cart(signal, p):
    """A laundry cart shoved out of a doorway on the left; it crosses the corridor and hits the far wall."""
    name = 'HotelCartCrash'
    root = Node(name)
    roll = root.child(name + 'Roll', at=(-6.6, 0, 0))
    tip = roll.child(name + 'Tip', rot=euler(y=90))
    laundry_cart(tip, p)
    roll.tween(signal, [('T', (-6.6, 0, 0), (3.7, 0, .5), .75), ('T', (3.7, 0, .5), (3.5, .12, .8), .15),
                        ('T', (3.5, .12, .8), (3.55, 0, .9), .15)])
    tip.tween(signal, [('W', .75), ('R', (0, 90, 0), (0, 62, 26), .15), ('R', (0, 62, 26), (0, 55, 8), .15)])
    for index, (land, spin) in enumerate((((2.5, .06, 1.9), (40, 120, 0)), ((3.9, .06, 2.6), (0, 200, 60)),
                                           ((2.9, .06, -.9), (90, 60, 30)))):
        _tumble(root, f'{name}Linen{index}', signal, (3.5, 1.0, .5), land, spin, .75, .7,
                lambda piece: piece.shape(p.white).box((0, 0, 0), (.5, .08, .7)))
    return prop(name, root)


# --------------------------------------------------------------------------
# Architecture
# --------------------------------------------------------------------------
def _doors(signal, rope_signal, p):
    """A wall across the ballroom with double doors that are kicked open toward the player.

    Three ropes drop down its face first, to the three who appear on the balcony perches.
    """
    name = 'HotelCorridorDoors'
    root = Node(name)
    wall, brass = root.shape(BODY), root.shape(p.gold)
    for side in (-1, 1):
        wall.box((side * 5.2, 3.5, .1), (6.6, 7.0, .2))
        brass.box((side * 1.85, 1.6, 0), (.14, 3.2, .26))
    wall.box((0, 5.15, .1), (3.8, 3.7, .2))
    brass.box((0, 3.25, 0), (3.84, .14, .26))
    root.shape(GLOW).box((0, 3.55, -.03), (1.3, .2, .04))
    for index, side in enumerate((-1, 1)):
        leaf = root.child(f'{name}Leaf{index}', at=(side * 1.76, 0, 0))
        leaf.shape(p.blue).box((-side * .87, 1.56, 0), (1.72, 3.1, .08))
        leaf.shape(GLOW).box((-side * 1.0, 2.0, -.05), (.4, .6, .02))
        leaf.shape(p.fgold).box((-side * 1.5, 1.15, -.05), (.16, .5, .02))
        # Hinged at the jamb. Thrown past square, then settling against the wall of the lane's edge.
        leaf.tween(signal, [('R', (0, 0, 0), (0, -side * 104, 0), .2), ('R', (0, -side * 104, 0), (0, -side * 90, 0), .3)])
    for index, x in enumerate((-3.0, 0.0, 3.0)):
        rope = root.child(f'{name}Rope{index}', at=(x, 15.4, -.75))
        rope.shape(BODY).box((0, -2.8, 0), (.05, 5.6, .05))
        rope.tween(rope_signal, [('W', .05 * index), ('T', (x, 15.4, -.75), (x, 9.7, -.75), .32)])
    return prop(name, root)


def _breach(signal, p):
    """The wall across the corridor is blown in toward the player and a heavy comes through the hole."""
    name = 'HotelBreachWall'
    root = Node(name)
    wall = root.shape(BODY)
    for side in (-1, 1):
        wall.box((side * 3.4, 2.15, 0), (2.8, 4.3, .3))
    wall.box((0, 3.75, 0), (4.0, 1.1, .3))
    root.shape(p.fgold).box((0, 3.24, -.16), (4.0, .08, .03))
    lands = ((-3.6, -2.0), (-2.9, -4.6), (2.9, -3.2), (3.7, -5.2), (-2.85, -6.0), (-3.7, -3.4), (3.5, -1.6), (2.85, -5.6))
    for index in range(8):
        column, level = index % 4, index // 4
        start = (-1.5 + column, .8 + level * 1.6, 0)
        x, z = lands[index]

        def chunk(piece, index=index):
            piece.shape(BODY).box((0, 0, 0), (.98, 1.58, .28))
            piece.shape(p.blue if index % 2 else p.bone).box((0, 0, -.15), (.7, 1.1, .02))
        _tumble(root, f'{name}Chunk{index}', signal, start, (x, .16, z),
                (80 + 25 * index, 35 * index, 50 - 20 * index), .02 * index, .75 + .04 * index, chunk)
    _flash(root, name + 'Flash', signal, (0, -.25, .6), 2.6)      # centred under the floor: nothing is left in the lane
    return prop(name, root)


def _side_blast(signal, length, p):
    """One bay of the corridor's left wall with a hole blown through it beside the Tough who arrives there."""
    name = 'HotelSideBlast'
    root = Node(name)
    wall, x = root.shape(BODY), -NARROW - .15
    for end in (-1, 1):
        wall.box((x, 2.15, end * (length / 4 + .65)), (.3, 4.3, length / 2 - 1.3))
    wall.box((x, 3.5, 0), (.3, 1.6, 2.6))
    wall.box((-NARROW / 2, 4.38, 0), (NARROW, .16, length))
    root.shape(GLOW).box((-.5, 4.28, 0), (1.0, .04, .6))
    root.shape(p.gold).box((-NARROW + .02, 1.0, length / 4 + .65), (.04, .06, length / 2 - 1.3))
    root.shape(p.gold).box((-NARROW + .02, 1.0, -length / 4 - .65), (.04, .06, length / 2 - 1.3))
    root.shape(GLOW).box((-NARROW - 1.6, 1.4, 0), (.05, 2.4, 2.2))                   # the lit room behind
    lands = ((-3.95, -2.4), (-4.05, 1.9), (-3.9, -1.2), (-4.0, 2.9))
    for index in range(4):
        start = (x, .7 + 1.3 * (index // 2), -.62 + 1.24 * (index % 2))

        def chunk(piece, index=index):
            piece.shape(BODY).box((0, 0, 0), (.28, 1.28, 1.22))
            piece.shape(p.gold if index < 2 else p.blue).box((.15, 0, 0), (.02, .9, .9))
        _tumble(root, f'{name}Chunk{index}', signal, start, (lands[index][0], .16, lands[index][1]),
                (20 + 30 * index, 60 - 30 * index, 85), .03 * index, .7, chunk)
    _flash(root, name + 'Flash', signal, (-NARROW - .3, 1.5, 0), 1.5)
    return prop(name, root)


def _shelf(signal, p):
    """Eight metres of back bar whose shelves let go one after another, running ahead of the player."""
    name = 'HotelBarCollapse'
    root = Node(name)
    root.shape(BODY).box((.1, 1.7, 0), (.1, 2.4, 8))
    root.shape(BODY).box((-.1, .5, 0), (.5, 1.0, 8))
    root.shape(GLOW).box((-.1, 2.78, 0), (.05, .05, 7.9))
    for index in range(4):
        z = 3 - 2 * index                      # placed turned round on the left wall, so this runs away from the player
        drop = root.child(f'{name}Drop{index}', at=(0, 0, z))
        tip = drop.child(f'{name}Tip{index}')
        bar_shelves(tip, p, 2.0)
        wait = .05 + .2 * index
        drop.tween(signal, [('W', wait), ('T', (0, 0, z), (-.12, -.35, z), .16), ('T', (-.12, -.35, z), (-.3, -1.75, z), .34)])
        lean = 34 if index % 2 else -34
        tip.tween(signal, [('W', wait), ('R', (0, 0, 0), (lean * .5, 0, 14), .16), ('R', (lean * .5, 0, 14), (lean, 0, 38), .34)])
    return prop(name, root)


# --------------------------------------------------------------------------
# Lobby: a motorbike through the window, a mezzanine off the wall, a trolley down the carpet
# --------------------------------------------------------------------------
BIKE_HIT = .38            # seconds from the cue to the glass
BIKE_SWAP = .64           # seconds from the glass to the stop, where the rider gets off
BIKE_SIDE = 1
BIKE_STOP = (4.5, 1.2)    # where it stops: metres from the lane and past the middle of its window bay


def motorbike(node, p):
    """A motorbike, nose toward -z, wheels on the ground."""
    dark, paint = node.shape(p.gunmetal), node.shape(p.red)
    for z in (-.72, .72):
        node.shape(p.black).tube((-.07, .33, z), (.07, .33, z), .33, sides=8)
    dark.box((0, .6, 0), (.22, .3, .95))                                    # engine and frame
    paint.box((0, .86, -.18), (.3, .22, .56), taper=(.8, .8))               # tank
    dark.box((0, .84, .42), (.26, .1, .5))                                  # seat
    dark.tube((0, .4, -.72), (0, 1.05, -.5), .04, sides=5)                  # forks
    dark.box((0, 1.08, -.5), (.66, .05, .05))                               # bars
    node.shape(GLOW).box((0, .95, -.62), (.16, .14, .06))
    node.shape(INVERT).box((0, .8, .7), (.12, .06, .04))


def bike_rider(node, p):
    """Somebody riding the motorbike above: black from helmet to boots, as the hotel's gunmen are.

    Seated on the saddle and leaning over the tank, hands on the bars, a boot on each peg.
    """
    suit = node.shape(p.black)
    suit.box((0, 0, 0), (.44, .66, .26), rot=euler(x=30), at=(0, 1.3, .2))          # back
    suit.box((0, .96, .42), (.4, .2, .34))                                          # hips on the saddle
    suit.dome((0, 1.74, -.1), (.16, .18, .18), sides=6, bands=3, sweep=180)         # helmet
    suit.box((0, 1.58, -.04), (.14, .12, .14))                                      # neck
    node.shape(GLOW).box((0, 1.74, -.27), (.2, .07, .03))                           # visor
    for side in (-1, 1):
        suit.tube((side * .25, 1.52, .02), (side * .33, 1.3, -.26), .07, sides=5)   # upper arm
        suit.tube((side * .33, 1.3, -.26), (side * .3, 1.1, -.5), .06, sides=5)     # forearm to the bar
        suit.tube((side * .17, .96, .4), (side * .27, .8, -.04), .1, sides=5)       # thigh
        suit.tube((side * .27, .8, -.04), (side * .27, .34, .16), .08, sides=5)     # shin
        suit.box((side * .27, .29, .08), (.12, .1, .3))                             # boot


def bike_stop(at, drop_beat, stop):
    """The middle of the window bay the bike takes and where it stops (x, z), from the second it stops.

    The bay is the one about eleven metres ahead as the bike meets the glass. The chart stands
    its rider there (gunkata.scenes): an enemy who appears on the second the prop rider goes.
    """
    from .hotel_dressing import bays

    lobby = bays(3.2, at(drop_beat) * SPEED - .8)
    bay = min(lobby, key=lambda bay: abs((bay[0] + bay[1]) / 2 - (stop - BIKE_SWAP) * SPEED - 11))
    middle = (bay[0] + bay[1]) / 2
    return middle, BIKE_SIDE * BIKE_STOP[0], middle + BIKE_STOP[1]


def _bike(signal, stop_signal, side, p):
    """A motorbike and its rider jump in through the middle lights of a lobby window and skid to a stop.

    The rider gets off there: the prop rider goes in one step on the second the chart's enemy
    appears on the same spot (see bike_stop), and the bike slides on and goes over without him.
    The bay itself (gunkata.hotel_dressing 'HotelLobbyBreak') is built without those lights.
    This prop is their glass and glazing bars, which go with the bike.

    Two events, each a script of about a second on its own node: `signal` flies it in through the glass to its stop;
    `stop_signal`, on the second it stops, takes the rider off (a constant switch) and slides the bike on and over onto
    its side (a node under the flight for the slide, one under the turn for the fall). It rests out of sight.
    """
    from .hotel_setpieces import turn_between

    name = 'HotelBikeJump'
    root = Node(name)
    hit = BIKE_HIT
    for index in range(6):
        z, y = (-1.6, 0, 1.6)[index % 3], (1.95, 3.85)[index // 3]
        land = (side * (7.4 - .65 * index), .04, z * 1.2 + 1.2 + .5 * index)
        _tumble(root, f'{name}Pane{index}', signal, (side * (WALL + .15), y, z), land,
                (88, 50 * (index - 2), 20 + 30 * index), hit, .6 + .06 * index,
                lambda piece: piece.shape(p.fblue).box((0, 0, 0), (.04, 1.8, 1.5)))
    for index, z in enumerate((-.8, .8)):
        _tumble(root, f'{name}Bar{index}', signal, (side * (WALL + .15), 2.9, z),
                (side * (5.2 + index), .05, z + 3.4), (80, 60 - 100 * index, 30), hit, .8,
                lambda piece: piece.shape(p.gold).box((0, 0, 0), (.08, 3.8, .08)))
    away = (side * 60, 20, -8)                            # out of sight until the cue
    start, glass = (side * 17.0, 1.6, -1.4), (side * (WALL + .2), 2.4, -.1)
    crest, land = (side * 6.9, 2.2, .3), (side * 5.5, 0, .7)
    stop, rest = (side * BIKE_STOP[0], 0, BIKE_STOP[1]), (side * 5.0, 0, 3.4)
    fly = root.child(name + 'Fly', at=away)
    slide = fly.child(name + 'Slide')
    turn = slide.child(name + 'Turn', rot=euler(14, side * 90, 0))
    tip = turn.child(name + 'Tip')
    motorbike(tip, p)
    skid = BIKE_SWAP - .34
    fly.tween(signal, [('T', away, start, .01), ('T', start, glass, hit), ('T', glass, crest, .12),
                       ('T', crest, land, .22), ('T', land, stop, skid)])
    slide.tween(stop_signal, [('T', (0, 0, 0), tuple(b - a for a, b in zip(stop, rest)), .5)])
    # Nose up through the glass, down onto the front wheel, upright through the skid; then it slides
    # on without its rider and goes over onto its side, away from the lane.
    upright = (0, side * 66, -side * 6)
    turn.tween(signal, [('R', (14, side * 90, 0), (14, side * 90, 0), .01),
                        ('R', (14, side * 90, 0), (8, side * 90, 0), hit),
                        ('R', (8, side * 90, 0), (-10, side * 84, 0), .34),
                        ('R', (-10, side * 84, 0), upright, skid)])
    over = turn_between(upright, (0, side * 40, -side * 44))
    tip.tween(stop_signal, [('R', (0, 0, 0), over, .22),
                            ('R', over, turn_between(upright, (0, side * 24, -side * 70)), .28)])
    rider = tip.child(name + 'Rider')
    bike_rider(rider, p)
    gone = (.001, .001, .001)
    rider.tween(stop_signal, [('S', gone, gone, .01)])
    return prop(name, root), hit


def _mezzanine(signal, side, p):
    """A gallery along the lobby wall. Its near half lets go, then its far half, and both hang from the wall."""
    name = 'HotelMezzanine'
    root = Node(name)
    edge = side * (WALL - .05)
    for index, z in enumerate((-1.85, 1.85)):
        # One bay of the lobby's gallery (gunkata/hotel_galleries.py): the same 4 m deck height and lane edge.
        hinge = root.child(f'{name}Deck{index}', at=(edge, 4.0, z))
        deck, brass = hinge.shape(BODY), hinge.shape(p.gold)
        deck.box((-side * 1.475, -.2, 0), (2.95, .4, 3.6))
        brass.box((-side * 2.95, -.2, 0), (.06, .4, 3.6))
        hinge.shape(GLOW).box((-side * 2.85, -.43, 0), (.05, .04, 3.4))
        brass.box((-side * 2.9, 1.0, 0), (.06, .06, 3.6))
        for post in (-1.6, -.53, .53, 1.6):
            brass.box((-side * 2.9, .5, post), (.05, 1.0, .05))
        hinge.shape(p.red).box((-side * 1.45, .02, 0), (1.7, .03, 3.4))          # carpet
        wait = .28 * index
        sag, down, hang = (0, 0, side * 22), (0, 0, side * 84), (0, 0, side * 76)
        hinge.tween(signal, ([('W', wait)] if wait else []) +
                    [('R', (0, 0, 0), sag, .22), ('W', .12), ('R', sag, down, .34), ('R', down, hang, .25)])
        # The post under it buckles and falls along the wall.
        zp = z + (index * 2 - 1) * 1.6
        _tumble(root, f'{name}Post{index}', signal, (side * 6.0, 1.8, zp), (side * 7.3, .08, zp + 1.5),
                (86, 12, 0), wait + .1, .7,
                lambda piece: piece.shape(p.gold).box((0, 0, 0), (.12, 3.6, .12)))
        # A brass urn comes off the balustrade.
        def urn(piece):
            piece.shape(p.gold).lathe((0, -.3, 0), (0, .3, 0), ((0, .1), (.35, .24), (.8, .12), (1, .2)), sides=6)
        _tumble(root, f'{name}Urn{index}', signal, (side * 5.75, 5.35, z), (side * (6.9 + .5 * index), .3, z - 1.2),
                (140, 60, 90), wait + .22, .75, urn)
    _flash(root, name + 'Dust', signal, (side * 7.4, .4, 0), 1.5, .62)
    return prop(name, root)


def _trolley(signal, side, p):
    """A loaded luggage trolley shoved down the carpet at the player. It stops on its half of the lane.

    The chart's pillar comes up inside it (Chart.rising): it stands still a second and a half before
    the player reaches it. A mod-kit build's pillar is invisible, so the trolley is exactly as wide as
    the collider. A stock build's is a boulder four metres tall, and the trolley carries a wardrobe
    trunk on end to hide it.
    """
    name = 'HotelTrolleyShove'
    root = Node(name)
    park, slow, stop = (side * 2.0, 0, 9.0), (side * .55, 0, 1.5), (side * .375, 0, 0)
    roll = root.child(name + 'Roll', at=park)
    rock = roll.child(name + 'Rock')
    if p.modkit:
        # The collider is invisible: the load must cover its whole face below head height (check_world `bare`).
        # A steamer trunk stood on end behind a kick plate, as wide as the collider, with a hatbox on top.
        luggage_trolley(rock, p, wide=.75)
        rock.shape(p.gold).box((0, .14, -.58), (.76, .26, .05))
        trunk = rock.shape(p.blue)
        trunk.box((0, 1.24, -.3), (.76, 1.98, .55))
        for y in (.6, 1.24, 1.88):
            rock.shape(p.gold).box((0, y, -.585), (.77, .05, .02))
    else:
        luggage_trolley(rock, p, wide=.9)
        rock.shape(BODY).box((0, 2.2, 0), (.9, 3.9, .9))
        for x in (-.46, .46):
            rock.shape(GLOW).box((x, 2.2, -.46), (.03, 3.9, .03))
    roll.tween(signal, [('T', park, slow, .85), ('T', slow, stop, .4)])
    rock.tween(signal, [('W', 1.25), ('R', (0, 0, 0), (-6, 0, 0), .1), ('R', (-6, 0, 0), (3, 0, 0), .16),
                        ('R', (3, 0, 0), (0, 0, 0), .16)])
    # A hatbox comes off the top and lands outside the lane.
    _tumble(root, name + 'Hatbox', signal, (side * .375, 1.9, 0), (side * 2.0, .16, -1.3), (120, 40, 200), 1.25, .6,
            lambda piece: piece.shape(p.bone).lathe((0, -.14, 0), (0, .14, 0), ((0, .24), (1, .24)), sides=8))
    return prop(name, root)


# --------------------------------------------------------------------------
# Guest-room doors, an aquarium, the fire alarm
# --------------------------------------------------------------------------
def _room_door(name, signal, side, p):
    """One numbered door of the guest corridor, flung open into the corridor.

    It hangs on the far jamb, so the open leaf is behind whoever steps out, not in front of them.
    """
    root = Node(name)
    leaf = root.child(name + 'Leaf', at=(0, 0, DOOR_WIDE / 2))
    room_door(leaf, p, side, -DOOR_WIDE / 2)
    leaf.tween(signal, [('R', (0, 0, 0), (0, side * 104, 0), .18), ('R', (0, side * 104, 0), (0, side * 90, 0), .25)])
    return prop(name, root)


def _tank(signal, side, p):
    """Five metres of aquarium against the gallery wall. The front goes, the water comes out across the floor."""
    name = 'HotelAquarium'
    root = Node(name)
    x, front = side * 7.65, side * 7.0
    root.shape(p.black).box((x, .35, 0), (1.3, .7, 5.0))
    frame = root.shape(p.gunmetal)
    frame.box((x, 2.65, 0), (1.34, .12, 5.04))
    frame.box((side * 8.28, 1.65, 0), (.05, 1.9, 5.0))
    for z in (-2.48, 2.48):
        frame.box((front, 1.65, z), (.07, 1.9, .07))
    root.shape(GLOW).box((x, 2.57, 0), (1.0, .04, 4.6))
    tiny = (.01, .01, .01)
    water = root.child(name + 'Water', at=(x, .7, 0))
    water.shape(p.fblue).box((0, .92, 0), (1.2, 1.84, 4.9))
    water.tween(signal, [('W', .1), ('S', (1, 1, 1), (1, .1, 1), .9)])
    # The wave: out across the floor toward the lane, then flat. What is left is a film of water.
    wave = root.child(name + 'Wave', at=(front, 0, 0), scale=.01)
    wave.shape(p.fblue).box((-side * 1.5, .45, 0), (3.0, .9, 4.6), taper=(.45, .9), top_shift=(side * .8, 0))
    wave.tween(signal, [('W', .08), ('S', tiny, (1, 1, 1), .3), ('S', (1, 1, 1), (1.1, .04, 1.05), .7)])
    for index, z in enumerate((-1.63, 0, 1.63)):
        land = (side * (4.9 - .45 * index), .05, z * 1.3 - 1.0)
        _tumble(root, f'{name}Pane{index}', signal, (front - side * .03, 1.62, z), land,
                (86, 25 * (index - 1), 30 * index), .03 * index, .6 + .06 * index,
                lambda piece: piece.shape(p.fblue).box((0, 0, 0), (.04, 1.84, 1.6)))
    for index, (z, reach) in enumerate(((-1.8, 4.3), (-.6, 5.1), (.5, 4.0), (1.7, 4.8))):
        _tumble(root, f'{name}Fish{index}', signal, (front, 1.3 + .2 * (index % 2), z),
                (side * reach, .06, z * 1.2 - .6), (90, 70 * index, 180), .12 + .05 * index, .7,
                lambda piece: piece.shape(p.fgold).box((0, 0, 0), (.06, .16, .34), taper=(1, .3)))
    return prop(name, root)


ALARM_SEEN = (-2.0, 30.0)     # metres ahead of the player that a lamp's flashes are built for: behind it, or in the fog


def _alarm(signal, cue, z0, lamps, unit, flashes, p):
    """The fire alarm: red lamps flash in turn along the service corridor.

    `lamps` are (x, z, beats after the cue). Each lamp flashes every second beat, `flashes` times.
    (There were sprinklers too. The water did not read as water in the headset, so it is gone.)

    Every flash is its own node and its own event (`signal` plus the beat it comes on): on, held 0.3 s, off, in one
    0.4 s script with no wait, so a restart part-way leaves nothing flashing on the old clock (docs/worlds.md, "Set
    pieces must survive a restart"). A lamp's flashes are built only while the player is within ALARM_SEEN of it.
    Returns the model and [(seconds, event)].
    """
    name = 'HotelFireAlarm'
    root = Node(name)
    tiny, full = (.01, .01, .01), (1, 1, 1)
    events = {}
    for index, (x, z, beats) in enumerate(lamps):
        way = 1 if x > 0 else -1
        root.shape(p.gunmetal).box((x + way * .05, 2.9, z), (.1, .3, .3))
        for flash in range(flashes):
            beat = beats + 2 * flash
            at = cue + beat * unit
            if not ALARM_SEEN[0] < z0 + z - at * SPEED < ALARM_SEEN[1]:
                continue
            lamp = root.child(f'{name}Lamp{index}Flash{flash}', at=(x, 2.9, z), scale=.01)
            lamp.shape(p.fred).dome((0, 0, 0), (.15, .17, .17), sides=6, bands=3, sweep=180)
            lamp.shape(p.fred).box((way * .04, 0, 0), (.02, .9, .9), rot=euler(x=45))        # its glare on the wall
            event = f'{signal}Beat{beat}'
            lamp.tween(event, [('S', tiny, full, .05), ('S', full, full, .3), ('S', full, tiny, .05)])
            events[event] = round(at, 4)
    return prop(name, root), sorted((at, event) for event, at in events.items())


def stunt_pieces(stunts, modkit=False):
    """Models, (placement, wake time) pairs and events for the events named in `stunts`.

    heli_pass: [(seconds alongside, side, height)]; van: (seconds, z, wall span); doors: (seconds
    open, z, seconds the ropes drop); breach, shelf, cart, car: (seconds, z); heli_crash:
    (seconds of the hit, z, glass span); bike (the second it stops), mezzanine, tank, trolley: (seconds, z, side);
    room_doors: [(seconds somebody appears, side, z)]; alarm: (seconds, z, lamps,
    seconds per beat, flashes). Spans are z offsets from the piece.
    """
    p = Palette(modkit)
    models, active, events = [], [], []

    def add(model, signal, cue, x, z, yaw=0, wake=3.0):
        models.append(model)
        active.append((_placement(model['key'], x, 0, z, yaw), cue - wake))
        events.append((cue, signal))

    for index, (at, side, height) in enumerate(stunts.get('heli_pass', ()), 1):
        name, signal = f'HotelHeliPass{index}', f'GunkataHotelHeliPass{index}'
        cue = at + PASS_START / (PASS_TRAVEL / PASS_SECONDS)
        add(_heli_pass(name, signal, side, height, p), signal, cue, 0, at * SPEED, wake=1.0)
    if 'van' in stunts:
        at, z, span = stunts['van']
        add(_van('GunkataHotelVan', span, p), 'GunkataHotelVan', at - .5, 0, z, wake=6.0)
    if 'doors' in stunts:
        at, z, ropes = stunts['doors']
        add(_doors('GunkataHotelDoors', 'GunkataHotelRappel', p), 'GunkataHotelDoors', at - .2, 0, z, wake=8.0)
        events.append((ropes - .3, 'GunkataHotelRappel'))
    if 'breach' in stunts:
        at, z = stunts['breach']
        add(_breach('GunkataHotelBreach', p), 'GunkataHotelBreach', at - .1, 0, z, wake=8.0)
    if 'side_blast' in stunts:
        at, z, length = stunts['side_blast']
        add(_side_blast('GunkataHotelSideBlast', length, p), 'GunkataHotelSideBlast', at - .1, 0, z, wake=8.0)
    if 'shelf' in stunts:
        from math import pi

        at, z = stunts['shelf']
        add(_shelf('GunkataHotelShelf', p), 'GunkataHotelShelf', at, -8.3, z, yaw=pi, wake=8.0)
    if 'heli_crash' in stunts:
        at, z, span = stunts['heli_crash']
        add(_heli_crash('GunkataHotelHeliCrash', span, p), 'GunkataHotelHeliCrash', at - CRASH_LEAD, 0, z, wake=8.0)
    if 'cart' in stunts:
        at, z = stunts['cart']
        add(_cart('GunkataHotelCart', p), 'GunkataHotelCart', at - .75, 0, z, wake=4.0)
    if 'car' in stunts:
        at, z = stunts['car']
        add(_car('GunkataHotelCar', p), 'GunkataHotelCar', at, 0, z, wake=4.0)
    if 'bike' in stunts:
        at, z, side = stunts['bike']        # `at` is the second it stops
        model, hit = _bike('GunkataHotelBike', 'GunkataHotelBikeStops', side, p)
        add(model, 'GunkataHotelBike', at - BIKE_SWAP - hit - .01, 0, z, wake=4.0)
        events.append((at, 'GunkataHotelBikeStops'))
    if 'mezzanine' in stunts:
        at, z, side = stunts['mezzanine']
        add(_mezzanine('GunkataHotelMezzanine', side, p), 'GunkataHotelMezzanine', at - .22, 0, z, wake=8.0)
    if 'trolley' in stunts:
        at, z, side = stunts['trolley']
        add(_trolley('GunkataHotelTrolley', side, p), 'GunkataHotelTrolley', at - TROLLEY_LEAD, 0, z, wake=6.0)
    if 'tank' in stunts:
        at, z, side = stunts['tank']
        add(_tank('GunkataHotelTank', side, p), 'GunkataHotelTank', at - .1, 0, z, wake=8.0)
    if 'alarm' in stunts:
        at, z, lamps, unit, flashes = stunts['alarm']
        model, flashes = _alarm('GunkataHotelAlarm', at, z, lamps, unit, flashes, p)
        models.append(model)
        active.append((_placement(model['key'], 0, 0, z), at - 6.0))
        events.extend(flashes)
    for index, (at, side, z) in enumerate(stunts.get('room_doors', ()), 1):
        name, signal = f'HotelRoomDoor{index}', f'GunkataHotelRoomDoor{index}'
        models.append(_room_door(name, signal, side, p))
        active.append((_placement(name, side * NARROW, 0, z), at - DOOR_LEAD - 3))
        events.append((at - DOOR_LEAD, signal))
    if 'heli_boss' in stunts:
        from .hotel_boss import heli_strafe, shot_events, strafe_glass

        boss = stunts['heli_boss']
        cue = boss['keys'][0][0] - .01
        add(heli_strafe('GunkataHotelHeliStrafe', cue, boss['origin'], boss['keys'], boss['bursts'], p),
            'GunkataHotelHeliStrafe', cue, 0, boss['origin'] * SPEED, wake=2.0)
        events.extend((round(at, 4), event) for event, (at, _, _) in shot_events('GunkataHotelHeliStrafe', boss['bursts']))
        for index, (shots, (lo, hi)) in enumerate(zip(boss['bursts'], boss['glass']), 1):
            name, signal = f'HotelStrafeGlass{index}', f'GunkataHotelStrafeGlass{index}'
            middle, start = (lo + hi) / 2, shots[0][0] - .05
            hits = [(z - middle, at - start) for at, _, z in shots]
            add(strafe_glass(name, signal, (lo - middle, hi - middle), hits, p), signal, start, 0, middle, wake=8.0)
    from .hotel_life import life_pieces

    life_pieces(stunts, p, add, models, active, events, _placement)
    return models, active, events


def guest_doors(at, drop_beat):
    """The z of every door in the guest corridor, from the chart's own times: `at` is Chart.time."""
    from .hotel_dressing import bays

    hall, middle, _ = _corridor(at, drop_beat)
    return [(z0 + z1) / 2 for z0, z1 in bays(hall + .25, middle, 6.0)]


def _corridor(at, drop_beat):
    hall = at(drop_beat + 64) * SPEED - .55          # the door wall: behind the balcony perches, in front of the first pillar
    hall_end = at(drop_beat + 128) * SPEED - 1.0
    return hall, hall + (hall_end - hall) / 2, hall_end


def hotel_plan(chart, drop_beat, blast_beat, duration):
    """Where the rooms change and where each event happens, from the chart's own times.

    Returns the plan for gunkata.hotel_dressing.dress and the stunts for stunt_pieces.
    """
    from .hotel_dressing import bays, opening

    at, cues = chart.time, chart.stunts

    def m(beat):
        return drop_beat + beat

    drop = at(m(0)) * SPEED
    hall, middle, hall_end = _corridor(at, drop_beat)
    bar_end = at(m(192)) * SPEED
    crash_z = cues['heli_crash'] * SPEED + CRASH_AHEAD     # its nose stops beside the two who arrive on the impact
    gallery_end = crash_z + 8.5
    blast_z = at(m(blast_beat)) * SPEED + .5
    service_end = blast_z + 3.2
    limo_z = at(m(0)) * SPEED + 14
    van_z = cues['van'] * SPEED + 10.0              # ten metres out on the chorus downbeat: any farther is in the fog
    shelf_z = cues['shelf'] * SPEED + 9.0             # ahead, where it is in view
    cart_z = cues['cart'] * SPEED + 8.0
    car_z = cues['car'] * SPEED + 9.5
    van_wall = opening(drop + .8, hall - .2, van_z - 1.8, van_z + 1.8)
    # The bay of the picture passage nearest the Tough who arrives as its wall goes.
    blast_bay = min(bays(middle, hall_end, 6.0), key=lambda bay: abs((bay[0] + bay[1]) / 2 - cues['side_blast'][1] * SPEED - 12))
    glass = opening(bar_end, gallery_end, crash_z - 6, crash_z + 6)
    boss = _boss(at, m, bar_end, gallery_end, glass[0])
    # The club room: the bay of the ballroom's right wall the player is level with as the verse ends.
    dance_bay = opening(drop + .8, hall - .2, at(m(29)) * SPEED - 1, at(m(29)) * SPEED + 1)
    dance_z = (dance_bay[0] + dance_bay[1]) / 2
    # Lobby: the bike takes the window bay about eleven metres ahead, the mezzanine the wall bay after it.
    lobby = bays(3.2, drop - .8)
    bike_z = bike_stop(at, drop_beat, cues['bike'])[0]
    mezz_bay = min(lobby, key=lambda bay: abs((bay[0] + bay[1]) / 2 - cues['mezzanine'] * SPEED - 11.5))
    mezz_z = (mezz_bay[0] + mezz_bay[1]) / 2
    trolley_z = cues['trolley'] * SPEED + .5        # where the chart's pillar comes up
    # The aquarium stands across the join of two gallery bays, clear of their benches.
    tank_z = min((bay[0] for bay in bays(bar_end, gallery_end)), key=lambda z: abs(z - cues['tank'] * SPEED - 9.5))
    # The alarm: a lamp every other bay of the service corridor, flashing in turn. None where the cart
    # crosses or a steel door opens.
    alarm, alarm_end = cues['alarm']
    flashes = 23
    door_zs = [z for _, _, z in getattr(chart, 'service_doors', ())]
    unit = (alarm_end - alarm) / (2 * flashes)
    lamps = [((1 if index % 2 else -1) * (NARROW - .1), z - gallery_end, index % 2)
             for index, z in enumerate(_frange(gallery_end + 3.0, blast_z - 9, 9.0))
             if abs(z - cart_z) > 1.6 and all(abs(z - door) > 1.2 for door in door_zs)]
    stunts = {
        'bike': (cues['bike'], bike_z, BIKE_SIDE),
        'mezzanine': (cues['mezzanine'], mezz_z, 1),
        'trolley': (cues['trolley'], trolley_z, -1),
        'tank': (cues['tank'], tank_z, 1),
        'alarm': (alarm, gallery_end, lamps, unit, flashes),
        'room_doors': list(getattr(chart, 'doors', ())),
        'heli_pass': [(when, side, 3.3) for when, side in cues['heli_pass']],
        'heli_boss': boss,
        'dance': (dance_z / SPEED, dance_z, chart.unit),
        'traffic': list(cues.get('traffic', ())),
        'service_doors': list(getattr(chart, 'service_doors', ())),
        'van': (cues['van'], van_z, (van_wall[0] - van_z, van_wall[1] - van_z)),
        'doors': (cues['doors'], hall, cues['ropes']),
        'breach': (cues['breach'], middle),
        'shelf': (cues['shelf'], shelf_z),
        'side_blast': (cues['side_blast'][0], (blast_bay[0] + blast_bay[1]) / 2, blast_bay[1] - blast_bay[0]),
        'heli_crash': (cues['heli_crash'], crash_z, (glass[0] - crash_z, glass[1] - crash_z)),
        'cart': (cues['cart'], cart_z),
        'car': (cues['car'], car_z),
    }
    first_pass, second_pass = (when * SPEED for when, _ in cues['heli_pass'])
    boss_from = boss['keys'][0][0] * SPEED
    keep_out = [(-26, 9.6, limo_z - 6, limo_z + 8), (-26, -4.0, van_z - 5, van_z + 3),
                (-9, 9, hall - 2.2, hall + .6), (-5, 5, middle - 10, middle + .8),
                (-5, -3.4, blast_bay[0] - .5, blast_bay[1] + .5),
                (-8.7, -7.95, shelf_z - 4.1, shelf_z + 4.1), (-26, -3.6, crash_z - 9, crash_z + 10),
                (-7, 5, cart_z - 2, cart_z + 3.5), (-16, 9, car_z - 2.5, car_z + 6),
                (-5, 9, blast_z - 4, blast_z + 2),
                # Props the original scene already has out here.
                (8.4, 11, 692, 770), (8.4, 11, 670, 675), (-9.8, -8.8, 667, 669), (-9.8, -8.8, 690, 691.5),
                (-8.3, -7.2, 702.8, 704.4)]
    for _, side, z in chart.lifts:
        keep_out.append((side * 6.8 - 1.9, side * 6.8 + 1.9, z - 2.0, z + 2.0))
    keep_out += [(3.6, 9, bike_z - 4.2, bike_z + 6.0),                    # the bike's landing and slide
                 (5.9, 9, mezz_z - 4.4, mezz_z + 4.4),                    # under the mezzanine
                 (-2.7, -1.5, trolley_z - 1.5, trolley_z + 10.5),         # the trolley's run down the rope line
                 (3.5, 8.6, tank_z - 3.2, tank_z + 3.2)]                  # the aquarium and where its water goes
    for _, side, z in stunts['room_doors'] + stunts['service_doors']:
        keep_out.append((min(side * 3.6, side * 4.7), max(side * 3.6, side * 4.7), z - 1.2, z + 1.2))
    for lo, hi in boss['glass']:
        keep_out.append((-26, -6.6, lo - .5, hi + .5))                    # where the shot-out sashes land
    keep_out.append((6.6, 26, dance_bay[0], dance_bay[1]))                # the club room's doorway
    plan = {
        'drop': drop, 'corridor': (hall, hall_end), 'middle': middle, 'bar_end': bar_end, 'mezzanine_z': mezz_z,
        'gallery_end': gallery_end, 'service': (gallery_end, service_end), 'finish': duration * SPEED,
        'open': [(-1, limo_z - 4.5, limo_z + 4.0), (-1, van_wall[0] + .1, van_wall[1] - .1),
                 (-1, glass[0] + .1, glass[1] - .1), (1, blast_z - 3.5, blast_z + .5),
                 (1, dance_bay[0] + .1, dance_bay[1] - .1),
                 *((-1, lo + .1, hi - .1) for lo, hi in boss['glass'])],
        'windows': [(-1, first_pass - 34, first_pass + 36), (1, hall_end, second_pass + 60),
                    (-1, boss_from - 34, glass[0])],
        'corridor_open': [(-1, blast_bay[0] + .1, blast_bay[1] - .1)],
        'broken': [(1, bike_z)], 'room_doors': [(side, z) for _, side, z in stunts['room_doors']],
        'doorways': [(-1, cart_z)], 'no_ducts': [(blast_z - 7, blast_z + 3)], 'keep_out': keep_out,
    }
    return plan, stunts


def _boss(at, m, bar_end, gallery_end, crash_glass):
    """The helicopter's flight and its two bursts, from the chart's own beats (see gunkata.hotel_boss)."""
    from .hotel_boss import AHEAD, HEIGHT, SIDE_X, burst
    from .hotel_dressing import opening

    unit = at(m(265)) - at(m(264))

    def t(beat):
        return at(m(beat))

    # In from behind as the kick drops out, level by the kata; over the roof for the two who come down
    # its ropes; back for the heavy; away to come round for the crash.
    keys = [(t(254) - 1.5, SIDE_X, HEIGHT, -24.0), (t(256), SIDE_X, HEIGHT, AHEAD), (t(266.5), SIDE_X, HEIGHT, AHEAD),
            (t(269), -7.0, 13.0, AHEAD + 1), (t(271), -2.0, 15.0, AHEAD + 2), (t(277), -2.0, 15.0, AHEAD + 2),
            (t(278.5), -8.0, 12.0, 8.0), (t(280.5), SIDE_X, HEIGHT, 7.0), (t(283), SIDE_X, HEIGHT, 7.0),
            (t(285.5), -34.0, 10.0, -14.0)]
    first = burst(t(264), unit)
    # The second burst stops short of the glass the helicopter itself comes through.
    second = [shot for shot in burst(t(281), unit, ahead=7.0, far=8.5, near=-3.0) if shot[2] < crash_glass - .3]
    glass = []
    for shots in (first, second):
        zs = [z for _, _, z in shots]
        lo, hi = opening(bar_end, gallery_end, min(zs), max(zs))
        glass.append((lo, min(hi, crash_glass)))
    return {'origin': t(256), 'keys': keys, 'bursts': [first, second], 'glass': glass}


def _frange(start, end, step):
    while start < end:
        yield start
        start += step
