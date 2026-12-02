"""The end of Grid Pursuit's escape: the portal at the end of the bridge, the light that takes the
player, and the arcade the light lets out into, as the film's escape ends back in the arcade.

The last bars, beat by beat (`finale_times`, from the chart):

    strike  the last guards, both hands, on the downbeat of the last loud bar: the carrier's core goes
            (grid_arrivals.core_blast) and a quarter of a second later the Recognizer that landed astride
            the lane breaks into blocks (`shatter`; its hull is scaled out in grid_places.recognizer)
    streams the grid lines round the portal's column stream upward, one ring each half beat
    flare   the column flares wide and settles
    white   a beat before the end the column swells and a column of white rises round the eye from the
            middle of the view (`lining`)
    hit     the music's final hit: the white drains to the floor and the player is standing in a dark
            arcade (`arcade`), walking down its aisle towards the cabinet glowing on the back wall,
            until the level ends

The portal is a column of white-blue light on a stepped dais at the end of the bridge. It stands still,
so it grows as the player rides at it, and it is inside the draw depth (47 m) from about 93 s.

The arcade is the film's: a dark hall, cabinets either side of the aisle (some under dust sheets), the
film's own cabinet on the back wall with its screen lit, and the arcade's neon sign (`ARCADE_SIGN`) over it,
modelled from stills at the owner's request.

Restarts (docs/worlds.md, "Set pieces must survive a restart"): every part rests in the state it shows if
its event never comes (the portal standing, everything else collapsed to nothing); each visible change is its
own event at its own song time on its own node, with no wait inside a script, and no script runs much over a
second. Nothing is put back after a wait: the white that closes round the eye and the one that drains it away
are two nodes, the arcade appears on its event and stands until the level ends.
"""
from math import cos, pi, sin

from . import modelkit as mk
from .modelkit import GLOW, Node, euler, prop

SPEED = 3.0
TINY = (.003, .003, .003)
ONE = (1, 1, 1)
PORTAL_Z = 327.0          # the column's axis: just past the Recognizer's back, 24 m ahead on the last strike
COLUMN_RADIUS = 2.2
COLUMN_TOP = 90.0         # out of the top of the view from anywhere on the bridge
DAIS = ((6.0, 0.0, .6), (4.6, .6, 1.2), (3.3, 1.2, 1.8))      # (radius, bottom, top) of each tier
STREAM_RADIUS = 3.1
LINING_AHEAD = 1.2        # the white column rises this far in front of the eye and widens round it
LINING_RADIUS = 2.6       # inside the arcade's cabinets, which appear round it while it is closed
LINING_TOP = 3.4          # under the Recognizer's platform (3.65 m), which the player rides under in the white
SHATTER_DELAY = .25       # the Recognizer breaks this long after the strike, as the core's blast reaches it
ARCADE_Z = 307.0          # the arcade's front wall, behind the eye when it appears
ARCADE_SIGN = "FLYNN'S"      # the film's arcade: the owner asked for it by name
CABINET_MARQUEE = 'TRON'


def _placement(name, x, y, z):
    return {'name': name, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,0,0,1', 'scale': '1,1,1'}


def finale_times(at):
    """The ending's moments (seconds) from the chart's `at(beat)`: the last strike is on beat 202."""
    return {'strike': at(202), 'streams': tuple(at(b) for b in (203, 203.5, 204, 204.5)),
            'flare': at(204), 'white': at(205), 'hit': at(206)}


def recognizer_back(times):
    """When the Recognizer's hull is whole again: inside the white, once it has closed round the eye."""
    return times['white'] + .35


def _ring(shape, radius, y, height, width, count=16, depth=.12):
    """A ring of `count` bars round the y axis."""
    for index in range(count):
        angle = index * 2 * pi / count
        shape.box((radius * cos(angle), y, radius * sin(angle)), (width, height, depth), rot=euler(y=-angle * 180 / pi + 90))


def _white(p):
    return GLOW


def portal(times, p, name='GridPortal'):
    """The portal: dais, column, rings of light; the column flares on `flare` and swells on `hit`; a ring of
    grid lines streams up the column on each of `streams`."""
    root = Node(name)
    dark, line = root.shape(p.ally), root.shape(GLOW)
    for radius, low, high in DAIS:
        dark.lathe((0, low, 0), (0, high, 0), ((0, radius), (1, radius * .97)), sides=12)
        _ring(line, radius * .985, high - .06, .08, 2 * pi * radius / 12 * 1.02, count=12, depth=.08)
    # The bridge's last span runs into the dais: lit kerbs either side of the lane.
    for side in (-1, 1):
        dark.box((side * 4.3, .15, -7.0), (.5, .3, 6.0))         # outside the white column the player rides in
        line.box((side * 4.05, .31, -7.0), (.08, .04, 6.0))
    # The column. Two nodes, two motions: the swell on the final hit outside, the flare inside it.
    swell = root.child(name + 'Swell')
    flare = swell.child(name + 'Flare')
    light = flare.shape(_white(p))
    light.lathe((0, DAIS[-1][2], 0), (0, COLUMN_TOP, 0), ((0, COLUMN_RADIUS * 1.25), (.02, COLUMN_RADIUS), (1, COLUMN_RADIUS)),
                sides=12)
    # Rings of light round its foot, the brightest part of the picture through the fog.
    for y, radius in ((2.3, 3.0), (4.2, 2.7), (7.5, 2.5)):
        _ring(flare.shape(GLOW), radius, y, .14, 2 * pi * radius / 16 * .7)
    hit = times['white']
    flare.tween('Gunkata' + name + 'Flare', [('S', ONE, (1.7, 1, 1.7), .12), ('S', (1.7, 1, 1.7), ONE, .55)])
    # Wide as the white rises, and back as it closes round the eye: one motion, no wait.
    swell.tween('Gunkata' + name + 'Swell', [('S', ONE, (3.4, 1, 3.4), .3), ('S', (3.4, 1, 3.4), ONE, .1)])
    events = [(times['flare'], 'Gunkata' + name + 'Flare'), (hit, 'Gunkata' + name + 'Swell')]
    # The grid lines streaming up: a ring of bars on each cue, collapsed to nothing at rest.
    for index, seconds in enumerate(times['streams'], 1):
        stream, signal = root.child(f'{name}Stream{index}', at=(0, DAIS[-1][2], 0), scale=TINY[0]), f'Gunkata{name}Stream{index}'
        _ring(stream.shape(GLOW), STREAM_RADIUS + .15 * (index % 2), 1.5, 3.0, .14, count=10, depth=.14)
        base, rise = (0, DAIS[-1][2], 0), (0, DAIS[-1][2] + 26.0, 0)
        stream.tween(signal, [('S', TINY, ONE, .04), ('T', base, rise, .85), ('S', ONE, TINY, .04),
                              ('T', rise, base, .01)])
        events.append((seconds, signal))
    return [prop(name, root)], [(_placement(name, 0, 0, PORTAL_Z), hit - 13)], events


def lining(times, p, name='GridPortalWhite'):
    """A beat before the end a column of white rises from the middle of the view, widens round the eye and
    rides with the player; on the final hit it drains to the floor, and the arcade is round the player."""
    white, hit = times['white'], times['hit']
    root = Node(name)
    ride = root.child(name + 'Ride')
    drain_node = ride.child(name + 'Drain')                 # on the hit: drains to the floor (its own event)
    close = drain_node.child(name + 'Close', scale=TINY[0])  # a beat before: rises and closes round the eye
    shape = close.shape(_white(p))
    sides = 16
    corners = [(LINING_RADIUS * cos(i * 2 * pi / sides), LINING_RADIUS * sin(i * 2 * pi / sides)) for i in range(sides)]
    for (xa, za), (xb, zb) in zip(corners, corners[1:] + corners[:1]):
        shape.plate(((xa, 0, za), (xb, 0, zb), (xb, LINING_TOP, zb), (xa, LINING_TOP, za)), .05)     # both faces
    for y in (.02, LINING_TOP):
        for (xa, za), (xb, zb) in zip(corners, corners[1:] + corners[:1]):
            shape.plate(((0, y, 0), (xa, y, za), (xb, y, zb)), .04)
    drain = .3
    held = hit + drain - white
    travel = (0, 0, SPEED * held)
    ride.tween('Gunkata' + name + 'Ride', [('T', (0, 0, 0), travel, held), ('T', travel, (0, 0, 0), .01)])
    close.tween('Gunkata' + name + 'Close', [('S', TINY, (.03, .5, .03), .01), ('S', (.03, .5, .03), ONE, .3)])
    drain_node.tween('Gunkata' + name + 'Drain', [('S', ONE, (1, .003, 1), drain), ('S', (1, .003, 1), TINY, .01)])
    events = [(white, 'Gunkata' + name + 'Ride'), (white, 'Gunkata' + name + 'Close'), (hit, 'Gunkata' + name + 'Drain')]
    z = white * SPEED + LINING_AHEAD
    return [prop(name, root)], [(_placement(name, 0, 0, z), white - 3)], events


# A stroke font for the sign: segments on a unit cell (x right, y up).
_GLYPHS = {
    'A': (((0, 0), (0, 1)), ((1, 0), (1, 1)), ((0, 1), (1, 1)), ((0, .5), (1, .5))),
    'R': (((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, .5)), ((0, .5), (1, .5)), ((.35, .5), (1, 0))),
    'C': (((0, 0), (0, 1)), ((0, 1), (1, 1)), ((0, 0), (1, 0))),
    'D': (((0, 0), (0, 1)), ((0, 1), (.65, 1)), ((.65, 1), (1, .7)), ((1, .7), (1, .3)), ((1, .3), (.65, 0)),
          ((.65, 0), (0, 0))),
    'E': (((0, 0), (0, 1)), ((0, 1), (1, 1)), ((0, .5), (.75, .5)), ((0, 0), (1, 0))),
    'F': (((0, 0), (0, 1)), ((0, 1), (1, 1)), ((0, .5), (.75, .5))),
    'L': (((0, 0), (0, 1)), ((0, 0), (1, 0))),
    'Y': (((0, 1), (.5, .5)), ((1, 1), (.5, .5)), ((.5, .5), (.5, 0))),
    'N': (((0, 0), (0, 1)), ((1, 0), (1, 1)), ((0, 1), (1, 0))),
    'S': (((0, 1), (1, 1)), ((0, 1), (0, .5)), ((0, .5), (1, .5)), ((1, .5), (1, 0)), ((0, 0), (1, 0))),
    'T': (((0, 1), (1, 1)), ((.5, 0), (.5, 1))),
    'O': (((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, 0)), ((1, 0), (0, 0))),
    "'": (((.55, 1), (.35, .7)),),
}


def _neon(shape, text, centre, height, z, stroke=.07):
    """`text` in neon tubes on the plane z (facing -z), centred on (x, y) `centre`."""
    from math import atan2, degrees, hypot

    width, gap = height * .62, height * .32
    total = len(text) * width + (len(text) - 1) * gap
    x0 = centre[0] - total / 2          # the player looks along +z, so +x is to the right
    for index, letter in enumerate(text):
        left = x0 + index * (width + gap)
        for (ua, va), (ub, vb) in _GLYPHS.get(letter, ()):
            a = (left + ua * width, centre[1] - height / 2 + va * height)
            b = (left + ub * width, centre[1] - height / 2 + vb * height)
            length = hypot(b[0] - a[0], b[1] - a[1])
            shape.box((0, 0, 0), (length + stroke, stroke, stroke), rot=euler(z=degrees(atan2(b[1] - a[1], b[0] - a[0]))),
                      at=((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z))


def _cabinet(node, p, x, z, facing, sheet=False, screen=None):
    """An upright arcade cabinet against a side wall, its front towards the aisle (`facing` -1 or +1 in x)."""
    body, trim = node.shape(p.hull), node.shape(p.plate)
    f = facing
    body.box((x, .95, z), (.78, 1.9, .74))                                # cabinet
    if sheet:
        # Under a dust sheet: a pale drape over the whole cabinet, wider at its hem.
        node.shape(mk.PAINT_BONE if p.modkit else mk.BODY).box((x, .97, z), (.9, 1.98, .86), taper=(.82, .86))
        return
    trim.box((x + f * .3, 1.05, z), (.3, .12, .7))                        # control panel ledge
    node.shape(screen or GLOW).box((0, 0, 0), (.04, .46, .56), rot=euler(z=f * 12), at=(x + f * .4, 1.42, z))   # screen
    node.shape(p.hot).box((x + f * .38, 1.8, z), (.05, .16, .66))         # lit marquee
    trim.box((x + f * .2, 1.92, z), (.5, .06, .76))
    for side in (-1, 1):
        node.shape(p.line).box((x + f * .1, 1.0, z + side * .375), (.5, .03, .01))      # side stripes


def arcade(times, p, end, name='GridArcade'):
    """The arcade the white lets out into: a hall 7.2 m wide and 14 m deep whose front wall is behind the
    eye, the player walking down its aisle at the level's speed towards the tall cabinet on the back wall.
    It is collapsed to nothing until the white has closed round the eye, appears inside it, and goes back to
    the level ends (nothing collapses it after a wait). Its tall cabinet's screen flares as the white drains on
    the final hit."""
    white, hit = times['white'], times['hit']
    root = Node(name)
    hall = root.child(name + 'Hall', scale=TINY[0])
    walls = hall.shape(p.hull)
    w, top, deep = 3.6, 3.4, 14.0
    # Floor, ceiling, side walls, back and front: plates have both faces.
    walls.plate(((-w, .01, 0), (w, .01, 0), (w, .01, deep), (-w, .01, deep)), .02)
    walls.plate(((-w, top, 0), (w, top, 0), (w, top, deep), (-w, top, deep)), .04)
    for side in (-1, 1):
        walls.plate(((side * w, 0, 0), (side * w, top, 0), (side * w, top, deep), (side * w, 0, deep)), .04)
    walls.plate(((-w, 0, deep), (w, 0, deep), (w, top, deep), (-w, top, deep)), .04)
    walls.plate(((-w, 0, 0), (w, 0, 0), (w, top, 0), (-w, top, 0)), .04)
    # A carpet runner down the aisle and dim strip lights in the ceiling.
    hall.shape(p.plate).box((0, .03, deep / 2), (1.6, .02, deep - 1.0))
    for side in (-1, 1):
        hall.shape(GLOW).box((side * .82, .045, deep / 2), (.04, .02, deep - 1.0))      # the runner's lit edges
        walls.box((side * (w - .03), .08, deep / 2), (.04, .06, deep))
        hall.shape(GLOW).box((side * (w - .06), .12, deep / 2), (.02, .02, deep - .2))   # skirting light
    for z in (3.0, 7.0, 11.0):
        hall.shape(GLOW).box((0, top - .04, z), (.12, .03, 1.6))
    # Cabinets either side, screens towards the aisle; a few under dust sheets.
    sheets = {(1, 1), (-1, 3), (1, 4)}
    for side in (-1, 1):
        for index, z in enumerate((4.2, 5.9, 7.6, 9.3, 11.0)):
            screen = (GLOW, p.line, p.hot)[(index + (side > 0)) % 3]
            _cabinet(hall, p, side * (w - .45), z, -side, sheet=(side, index) in sheets, screen=screen)
    # The cabinet on the back wall, facing the player: the film's own machine, from stills. A black body
    # with a deep hood leaning out over the screen, the lit marquee under the hood's lip, a recessed screen in
    # a blue bezel, a sloped control panel with the glowing blue flight stick and the spinner, lit circuit
    # lines down the front and the side panels' swept edges, a coin door below.
    x, z = 0.0, deep - .45
    walls.box((x, 1.0, z), (.94, 2.0, .8))                                # body
    for side in (-1, 1):                                                  # side panels, proud of the body, swept forward at the top
        walls.box((x + side * .5, 1.05, z - .06), (.06, 2.1, .92))
        walls.box((0, 0, 0), (.06, .5, .5), rot=euler(x=-28), at=(x + side * .5, 2.02, z - .52))
        hall.shape(GLOW).box((x + side * .535, 1.05, z - .5), (.012, 1.9, .03))          # the panel's lit edge
        hall.shape(GLOW).box((0, 0, 0), (.012, .5, .03), rot=euler(x=-28), at=(x + side * .535, 2.05, z - .76))
    walls.box((0, 0, 0), (.94, .12, .62), rot=euler(x=-12), at=(x, 2.2, z - .5))            # hood, leaning out
    marquee = hall.shape(GLOW)
    marquee.box((x, 2.02, z - .74), (.9, .26, .03))                                         # marquee: blue lit panel
    _neon(hall.shape(p.hull), CABINET_MARQUEE, (x, 2.02), .15, z - .765, stroke=.03)          # its four letters
    walls.box((x, 1.56, z - .36), (.9, .66, .06))                                           # screen recess
    hall.shape(GLOW).box((x, 1.56, z - .4), (.78, .6, .02))                                # bezel
    glow = hall.child(name + 'Screen', at=(x, 1.56, z - .42))
    glow.shape(GLOW).box((0, 0, 0), (.66, .5, .03))                                          # screen
    glow.tween('Gunkata' + name + 'Screen', [('S', ONE, (1.25, 1.25, 1), .12), ('S', (1.25, 1.25, 1), ONE, .5)])
    walls.box((0, 0, 0), (.94, .08, .44), rot=euler(x=14), at=(x, 1.1, z - .58))            # sloped control panel
    hall.shape(GLOW).box((x - .2, 1.24, z - .62), (.05, .2, .05))                          # the blue flight stick
    hall.shape(GLOW).box((x - .2, 1.36, z - .62), (.07, .06, .07))                           # its lit grip
    hall.shape(GLOW).box((x + .22, 1.17, z - .6), (.1, .04, .1))                             # the spinner
    for side in (-1, 1):                                                                     # circuit lines down the front
        hall.shape(GLOW).box((x + side * .3, .62, z - .41), (.02, .7, .02))
        hall.shape(GLOW).box((x + side * .18, .96, z - .41), (.26, .02, .02))
        hall.shape(GLOW).box((x + side * .06, .78, z - .41), (.02, .38, .02))
    hall.shape(p.plate).box((x, .5, z - .41), (.26, .34, .03))                               # coin door
    for side in (-1, 1):
        hall.shape(p.hot).box((x + side * .06, .56, z - .43), (.04, .07, .02))               # coin slots, lit red
    # The neon sign over it: the arcade's name in block capitals, white tubes over a red glow, in a lit frame.
    sign_z = deep - .06
    _neon(hall.shape(p.hot), ARCADE_SIGN, (0, 2.92), .5, sign_z + .02, stroke=.13)           # the red glow behind
    _neon(hall.shape(GLOW), ARCADE_SIGN, (0, 2.92), .5, sign_z - .02, stroke=.06)            # the white tubes
    for y in (2.58, 3.26):
        hall.shape(p.line).box((0, y, sign_z), (3.5, .04, .04))                              # the sign's frame
    for side in (-1, 1):
        hall.shape(p.line).box((side * 1.75, 2.92, sign_z), (.04, .72, .04))
    appear = white + .33                                                   # the white is closed round the eye
    hall.tween('Gunkata' + name + 'Hall', [('S', ONE, ONE, .01)])          # a switch: on, and on for good
    events = [(appear, 'Gunkata' + name + 'Hall'), (hit + .3, 'Gunkata' + name + 'Screen')]
    return [prop(name, root)], [(_placement(name, 0, 0, ARCADE_Z), white - 3)], events


def shatter(times, p, front, name='GridRecognizerShatter'):
    """The Recognizer breaking into blocks of its own red and gold light: they burst outward from where its
    pylons and body were, tumble and fall through the floor, and are gone within a second. Collapsed to
    nothing at rest. `front` is the z of the Recognizer's platform edge (its placement)."""
    signal = 'Gunkata' + name
    root = Node(name)
    spots = []
    for side in (-1, 1):
        for y in (1.0, 2.6, 4.2, 5.8):
            for z in (.8, 2.8):
                spots.append((side * (6.4 + .9 * ((y + z) % 2)), y, z))
        for x in (2.0, 4.6, 7.2):
            for y, z in ((7.2, 1.5), (9.0, 3.5), (10.6, 6.5)):
                spots.append((side * x, y, z))
    spots += [(0, 6.9, 4.5), (0, 9.6, 6.5), (-1.2, 3.8, 1.0), (1.2, 3.8, 1.0)]
    for index, (x, y, z) in enumerate(spots):
        block = root.child(f'{name}Block{index}', at=(x, y, z), scale=TINY[0], rot=euler(x=17 * index % 50, y=31 * index % 70))
        size = .55 + .25 * (index % 3)
        block.shape(p.line if index % 2 else p.hot).box((0, 0, 0), (size, size, size))
        out = 1.0 + .5 * (index % 3)
        burst = (x + (x / (abs(x) + .5)) * out, y + .6, z - .8 - .3 * (index % 2))
        down = (burst[0] * 1.15, -1.5, burst[2] - 1.0)
        fall = .55 + .04 * (index % 4)
        block.tween(signal, [('S', TINY, ONE, .01), ('T', (x, y, z), burst, .22), ('T', burst, down, fall),
                             ('S', ONE, TINY, .12), ('T', down, (x, y, z), .01)])
    cue = times['strike'] + SHATTER_DELAY
    return [prop(name, root)], [(_placement(name, 0, 0, front), cue - 6)], [(cue, signal)]
