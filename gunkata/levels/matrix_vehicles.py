"""The vehicles that move in System Failure: the helicopter, the sport motorcycle and its two riders, the white
SUV's twins, the trucks that meet head-on. Static traffic is in matrix_models.

A vehicle is modelled nose toward +z, wheels (or skids) on y = 0 of the model. Parts that move on their own (a
rotor, a gun) are child nodes named after the root, so that a stage function can tween them.
"""
from math import cos, radians, sin

from ..modelkit import Node, euler
from . import matrix_crowd as K

ROTOR_Y = 3.9                      # the main rotor's hub above the skids
DOOR_GUN = (1.05, 1.75, .6)         # the side gun's pivot, in the right-hand door


def helicopter(node, p, rotor=True):
    """A twin-engine utility helicopter: a long rounded cabin with a glazed nose and chin windows, a big open side
    door, the engine housing and its exhausts on top, a slim tail boom to a fin with the tail rotor on its left and a
    small stabiliser, two skids on struts. Dark grey. The main rotor (two long blades) is a child node
    `<name>Rotor`; the door gun (a six-barrel gun on a post, its gunner behind it) is `<name>Gun`. 17 m with the
    rotor; the rotor is drawn at 11 m across so that it clears what is near it."""
    hull, dark = node.shape(p.steel), node.shape(p.black)
    glass = node.shape(p.glass)
    # The fuselage: a long box with flat sides and a rounded belly, the nose rounding down to a blunt point.
    rings = []
    for z, w, y0, y1 in ((-2.7, .82, .85, 2.55), (-2.0, .95, .72, 2.7), (1.1, .97, .68, 2.7), (2.1, .92, .74, 2.6),
                         (2.9, .75, .86, 2.3), (3.5, .45, 1.1, 1.85)):
        rings.append([(-w * .85, y0, z), (w * .85, y0, z), (w, y0 + .25, z), (w, y1 - .15, z), (w * .9, y1, z), (-w * .9, y1, z),
                      (-w, y1 - .15, z), (-w, y0 + .25, z)])
    hull.hull(rings)
    glass.hull([[(-w, y0, z), (w, y0, z), (w * .92, y1, z), (-w * .92, y1, z)] for z, w, y0, y1 in ((2.05, .95, 1.5, 2.58), (2.85, .78, 1.4, 2.3), (3.4, .46, 1.45, 1.85))])
    glass.box((0, 0, 0), (1.0, .35, .4), taper=(.8, 1), at=(0, 1.02, 3.05))                          # the chin windows
    for side in (-1, 1):
        for z in (-1.7, -.8):
            glass.box((side * .985, 2.0, z), (.02, .6, .7))                                       # cabin windows
        glass.box((side * .97, 1.85, 1.65), (.02, .75, .7))                                           # the cockpit door's window
    dark.box((.99, 1.65, .1), (.04, 1.6, 1.9))                                                       # the open side door: dark inside
    hull.box((0, 3.0, -.8), (1.25, .65, 2.8), taper=(.85, .85))                                     # the engine housing on top
    hull.box((0, 2.85, .9), (.9, .35, 1.0), taper=(.8, .8))
    dark.tube((0, 3.2, -.2), (0, 3.9, -.2), .09, sides=6)                                            # the rotor mast
    for x in (-.35, .35):
        dark.tube((x, 3.05, -2.1), (x * 1.5, 3.1, -2.6), .17, .19, sides=6)                         # twin exhausts
    hull.hull([[(-w, y0, z), (w, y0, z), (w, y1, z), (-w, y1, z)] for z, w, y0, y1 in ((-2.6, .55, 1.55, 2.6), (-5.2, .3, 2.0, 2.55), (-7.9, .17, 2.25, 2.52))])   # the tail boom
    hull.hull([[(-.09, y0, z), (.09, y0, z), (.09, y1, z), (-.09, y1, z)] for z, y0, y1 in ((-7.6, 2.25, 2.6), (-8.4, 2.35, 3.9), (-8.9, 2.8, 4.0))])   # the fin, swept up
    hull.box((0, 2.35, -5.6), (2.0, .07, .5))                                                        # the stabiliser
    dark.lathe((-.15, 3.7, -8.6), (-.2, 3.7, -8.6), ((0, .95), (1, .95)), sides=10)                 # the tail rotor, on the left at the top
    for x in (-1.2, 1.2):
        dark.tube((x, .05, -2.0), (x, .05, 2.6), .06, sides=5)                                      # long skids
        dark.tube((x, .05, 2.6), (x, .35, 3.1), .06, sides=5)
        for z in (-1.4, 1.5):
            dark.tube((x, .05, z), (x * .72, .8, z), .06, sides=4)
    node.shape(p.ember).box((0, 4.05, -8.85), (.1, .1, .1))                                          # lights
    node.shape(p.pale).box((0, .9, 3.35), (.3, .12, .1))
    hub = node.child(node.name + 'Rotor', at=(0, ROTOR_Y, -.2))
    hub.shape(p.black).tube((0, -.4, 0), (0, .1, 0), .14, sides=6)
    if rotor:
        for turn in (0,):
            hub.shape(p.black).box((0, 0, 0), (8.0, .05, .3), rot=euler(y=turn), at=(0, .05, 0))
    gun = node.child(node.name + 'Gun', at=DOOR_GUN)
    dark.box((DOOR_GUN[0] - .15, .8, DOOR_GUN[2]), (.08, 1.1, .08))                        # its post
    gun.shape(p.black).box((0, 0, -.1), (.22, .22, .5))
    for k in range(6):
        a = radians(k * 60)
        gun.shape(p.black).tube((.035 * cos(a), .035 * sin(a), .1), (.035 * cos(a), .035 * sin(a), .85), .015, sides=3)
    K.figure(node.child(node.name + 'Gunner', at=(.45, .7, .3), rot=euler(y=90)), p, 'trooper', 'both')
    return gun


def view_helicopter(modkit=True):
    from .matrix_palette import Palette
    root = Node('MatrixHeliView')
    helicopter(root, Palette(True))
    return root


def sport_bike(node, p, riders=True):
    """A black sport motorcycle and two riders: a sharp nose fairing with twin headlamps, a short screen, a fuel
    tank, a tail that sweeps up to a point, underseat exhausts, a single-sided swingarm. The rider in front is a
    woman in black, bent low over the tank; the passenger behind her is a small man in a grey suit clutching a
    bag. 2.1 m long."""
    body, dark = node.shape(p.black), node.shape(p.steel)
    for z in (-.72, .72):
        dark.lathe((-.07, .31, z), (.07, .31, z), ((0, .31), (1, .31)), sides=10)
    body.hull([[(-w, y0, z), (w, y0, z), (w * .7, y1, z), (-w * .7, y1, z)]
               for z, w, y0, y1 in ((.95, .05, .62, .72), (.7, .2, .45, .95), (.2, .18, .35, .98), (-.3, .14, .5, .88), (-.85, .05, .82, .9))])
    node.shape(p.glass).box((0, 0, 0), (.3, .22, .03), rot=euler(x=-35), at=(0, 1.0, .62))
    node.shape(p.pale).box((0, .78, .97), (.22, .08, .02))
    node.shape(p.ember).box((0, .88, -.88), (.12, .05, .02))
    dark.tube((0, .3, .72), (0, .9, .5), .03, sides=4)
    dark.tube((.12, .55, -.3), (.12, .75, -.85), .05, sides=5)
    if riders:
        skin, suit, black = node.shape(p.bone), node.shape(p.steel), node.shape(p.black)
        # The rider: bent low, arms forward to the bars, black helmetless head with dark hair.
        black.tube((0, .95, -.15), (0, 1.25, .25), .13, .1, sides=6)                     # torso, leaning over the tank
        black.dome((0, 1.36, .36), (.1, .11, .12), sides=7, bands=3, sweep=180)          # her head
        node.shape(p.black).box((0, 1.4, .44), (.12, .04, .03))                         # her glasses
        for x in (-.18, .18):
            black.tube((x * .8, 1.2, .2), (x, .95, .55), .04, sides=4)                    # arms to the bars
            black.tube((x * .6, .9, -.2), (x * 1.1, .7, .15), .06, sides=4)               # thighs
            black.tube((x * 1.1, .7, .15), (x * 1.1, .45, -.1), .05, sides=4)             # shins
        # The passenger: upright, grey suit, a bag under his arm.
        suit.tube((0, .95, -.55), (0, 1.4, -.5), .13, .12, sides=6)
        skin.dome((0, 1.55, -.48), (.09, .11, .1), sides=7, bands=3, sweep=180)
        node.shape(p.white).dome((0, 1.6, -.5), (.095, .06, .1), sides=7, bands=2, sweep=90)   # his white hair
        suit.box((-.2, 1.1, -.45), (.08, .3, .35))
        for x in (-.16, .16):
            suit.tube((x, 1.35, -.5), (x * .6, 1.15, -.2), .04, sides=4)                  # arms round her
            suit.tube((x * .7, .9, -.6), (x * 1.2, .65, -.35), .06, sides=4)


def twin(node, p, side=1):
    """One of the pale twins: an agent's build in a white suit, white skin, dark glasses, long white dreadlocks to the
    shoulders (from matrix_crowd's figures, painted white)."""
    K.figure(node, p, 'agent', 'stand', twin=True)
    coat = node.shape(p.white)
    coat.hull([[(-w, y, -d), (w, y, -d), (w, y, d), (-w, y, d)] for y, w, d in ((1.72, .27, .15), (1.2, .25, .16), (.45, .32, .2))])   # the long pale coat
    for side in (-1, 1):
        coat.box((side * .12, 1.55, .17), (.12, .35, .02), rot=euler(z=side * 15))                    # its broad lapels
    hair = node.shape(p.white)
    for k in range(9):
        a = radians(-120 + k * 30)
        top = (sin(a) * .1, 2.12, cos(a) * .1 - .02)
        hair.tube(top, (sin(a) * .17, 1.62 - .05 * (k % 3), cos(a) * .15 - .05), .028, .02, sides=3)   # dreadlocks to the shoulders
    return node


def view_vehicles(modkit=True):
    from .matrix_palette import Palette
    from . import matrix_models as M
    p = Palette(True)
    root = Node('MatrixVehicleView')
    sport_bike(root.child('VBike', at=(-6, 0, 0)), p)
    M.suv(root.child('VSuv', at=(-3, 0, 0)), p)
    M.sedan(root.child('VSedan', at=(0, 0, 0)), p, None, 0)
    M.semi(root.child('VSemi', at=(4, 0, 0)), p)
    twin(root.child('VTwin', at=(-8, 0, 0)), p)
    return root
