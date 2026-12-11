"""Chase ending variants of the grid arcade and walker breakup."""
from ..grid_portal import (ARCADE_SIGN, ARCADE_Z, CABINET_MARQUEE, GLOW, ONE, SHATTER_DELAY, TINY,
                           _cabinet, _neon, _placement)
from ..modelkit import Node, euler, prop


def arcade(times, p, end, name='GridArcade', *, runner_material=None):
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
    hall.shape(runner_material or p.plate).box((0, .03, deep / 2), (1.6, .02, deep - 1.0))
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


def shatter(times, p, front, name='GridRecognizerShatter', *, block_scale=1.0):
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
        size = (.55 + .25 * (index % 3)) * block_scale
        block.shape(p.line if index % 2 else p.hot).box((0, 0, 0), (size, size, size))
        out = 1.0 + .5 * (index % 3)
        burst = (x + (x / (abs(x) + .5)) * out, y + .6, z - .8 - .3 * (index % 2))
        down = (burst[0] * 1.15, -1.5, burst[2] - 1.0)
        fall = .55 + .04 * (index % 4)
        block.tween(signal, [('S', TINY, ONE, .01), ('T', (x, y, z), burst, .22), ('T', burst, down, fall),
                             ('S', ONE, TINY, .12), ('T', down, (x, y, z), .01)])
    cue = times['strike'] + SHATTER_DELAY
    return [prop(name, root)], [(_placement(name, 0, 0, front), cue - 6)], [(cue, signal)]
