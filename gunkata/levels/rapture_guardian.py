"""The diving-suit guardian and the small girl it escorts: scenery, posed and animated by the stage (rapture_stage).

The guardian faces +z: a huge round riveted helmet sunk between hunched shoulders, a cluster of portholes on its face
(one large in the middle, six round it, one each side) lit amber while it is calm and red when it turns on the
player, a barrel-chested riveted suit, a backpack with two air tanks and hoses to the helmet, weighted boots, a
great drill on its right arm and a heavy glove on its left. About 2.9 m tall. The girl is about 1.15 m: a pinafore
dress, dark hair in two bunches, eyes that glow, and a long glowing needle she carries like a doll.

The parts that move are nodes of their own (`Guardian`): the head (it turns), the two sets of porthole lights (one
shrinks to nothing as the other grows), the drill arm (it swings up to thrust), the bit (it spins), the front leg.
"""
from dataclasses import dataclass
from math import cos, pi, radians, sin

from ..modelkit import Node, euler
from .rapture_models import disc, ring
from .rapture_palette import Palette

SHOULDER = (.78, 2.15, 0.0)          # the drill arm's pivot, in the guardian's own frame
REACH = 4.9                          # from the pivot to the far side of the lane when the arm is thrust level along +z
                                     # (the bit's cone runs on a metre past it)
ARM_Y = 1.75                         # the thrust drill's axis above the floor (the middle of a deep bar's beam)


@dataclass
class Guardian:
    root: Node
    body: Node
    head: Node
    calm: Node
    angry: Node
    arm: Node
    bit: Node
    front_leg: Node
    sparks: Node


def _helmet(head, p, lights):
    """The helmet, centred on the head node's origin."""
    copper, brass, steel = head.shape(p.copper), head.shape(p.brass), head.shape(p.steel)
    copper.dome((0, 0, 0), (.62, .62, .62), sides=14, bands=5, sweep=180)
    ring(brass, (0, -.05, 0), 'y', .64, .14, .08, sides=16)                           # a band round its middle
    ring(brass, (0, .0, 0), 'x', .64, .1, .06, sides=16, start=-90, sweep=180)        # and over the crown
    for k in range(12):
        a = 2 * pi * k / 12
        steel.box((cos(a) * .66, -.05, sin(a) * .66), (.05, .05, .05))
    brass.lathe((0, -.75, 0), (0, -.5, 0), ((0, .5), (1, .42)), sides=12)            # the collar flange
    for k in range(8):
        a = 2 * pi * k / 8
        steel.box((cos(a) * .48, -.6, sin(a) * .48), (.07, .07, .07))
    # Porthole rims on the face (+z): one large, six round it, one each side.
    spots = [((0, .02), .17)] + [((cos(radians(a)) * .33, .02 + sin(radians(a)) * .3), .085) for a in range(0, 360, 60)]
    for (x, y), r in spots:
        zf = (max(0.0, .62 ** 2 - x * x - y * y)) ** .5
        ring(brass, (x, y, zf - .02), 'z', r + .05, .1, .05, sides=10)
    for sx in (-1, 1):
        ring(brass, (sx * .6, .05, .1), 'x', .12, .1, .05, sides=10)
    for layer, paint in ((lights[0], p.amber), (lights[1], p.ember)):
        for (x, y), r in spots:
            zf = (max(0.0, .62 ** 2 - x * x - y * y)) ** .5
            disc(layer.shape(paint), (x, y, zf + .05), 'z', r, .03, sides=10)
        for sx in (-1, 1):
            disc(layer.shape(paint), (sx * .67, .05, .1), 'x', .09, .03, sides=8)
    steel.tube((-.35, .45, -.4), (-.6, .1, -.75), .05, sides=5)                         # a valve on the crown and the hose behind
    brass.lathe((0, .58, 0), (0, .7, 0), ((0, .1), (1, .06)), sides=6)


def guardian(name, p, lunge=False):
    """The guardian, built as nodes. With `lunge` it is posed in its charge: front leg stepped out to +z, crouched,
    the drill arm thrust level. -> Guardian"""
    root = Node(name)
    body = root.child(name + 'Body')
    copper, brass, steel, black = body.shape(p.copper), body.shape(p.brass), body.shape(p.steel), body.shape(p.black)
    # The suit: a barrel chest leaning forward, a belly, the weight belt.
    copper.lathe((0, 1.05, -.05), (0, 2.25, .1), ((0, .48), (.35, .62), (.7, .68), (1, .55)), sides=12, squash=.85)
    ring(brass, (0, 1.12, -.05), 'y', .52, .14, .1, sides=12)
    for k in range(8):
        steel.box(((k - 3.5) * .11, 1.12, .48), (.08, .1, .08))                             # the belt's weights
    for y in (1.5, 1.9):
        ring(brass, (0, y, .03), 'y', .66, .06, .05, sides=12)
    for sx in (-1, 1):
        copper.dome((sx * .66, 2.12, .05), (.38, .36, .38), sides=10, bands=3, sweep=180)      # huge round shoulders
        ring(brass, (sx * .66, 2.05, .05), 'y', .39, .08, .05, sides=10)
    # The backpack: a plate, two air tanks, hoses over the shoulders to the helmet.
    steel.box((0, 1.75, -.58), (.8, .9, .25))
    for sx in (-1, 1):
        copper.tube((sx * .22, 1.3, -.78), (sx * .22, 2.35, -.78), .18, sides=8)
        brass.dome((sx * .22, 2.35, -.78), (.18, .14, .18), sides=8, bands=2, sweep=90)
        steel.tube((sx * .22, 2.4, -.78), (sx * .3, 2.7, -.35), .05, sides=5)
    body.shape(p.amber).box((0, 1.9, -.72), (.2, .1, .02))                                  # a lamp on the pack
    # Legs: thick, ringed at the knee, weighted boots.
    def leg(node, x, z_foot, crouch):
        hip, knee, foot = (x, 1.05, 0.0), (x, .55 - crouch * .1, z_foot * .6 + crouch * .2), (x, .12, z_foot)
        node.shape(p.copper).tube(hip, knee, .26, .22, sides=8)
        node.shape(p.copper).tube(knee, foot, .24, .2, sides=8)
        ring(node.shape(p.brass), knee, 'y', .26, .12, .06, sides=8)
        node.shape(p.steel).box((x, .12, foot[2] + .1), (.42, .24, .7))
        node.shape(p.black).box((x, .03, foot[2] + .1), (.44, .06, .72))
    front = root.child(name + 'FrontLeg')
    if lunge:
        # The front leg stepped out and planted straight: its shin is a column 0.7 m across at z = 1.3.
        front.shape(p.copper).tube((-.25, 1.0, .1), (0, .9, 1.3), .27, .25, sides=8)
        front.shape(p.copper).box((0, .55, 1.3), (.7, 1.1, .7))
        ring(front.shape(p.brass), (0, .9, 1.3), 'y', .37, .12, .05, sides=8)
        front.shape(p.steel).box((0, .12, 1.4), (.7, .24, .7))
        leg(body, .3, -.7, 1.0)
    else:
        leg(front, -.3, .1, 0)
        leg(body, .3, -.05, 0)
    # The left arm and glove.
    body.shape(p.copper).tube((-.8, 2.05, .05), (-.95, 1.5, .25), .2, .18, sides=8)
    body.shape(p.copper).tube((-.95, 1.5, .25), (-.9, 1.05, .45), .18, .17, sides=8)
    body.shape(p.steel).box((-.9, .9, .5), (.3, .35, .3))
    # The head, sunk forward between the shoulders.
    head = root.child(name + 'Head', at=(0, 2.45, .28))
    calm = head.child(name + 'Calm')
    angry = head.child(name + 'Angry', scale=.001)
    _helmet(head, p, (calm, angry))
    # The drill arm: pivot at the right shoulder. At rest it hangs forward and down; thrust, it is level along +z.
    arm = root.child(name + 'Arm', at=SHOULDER, rot=None if lunge else euler(x=24))
    steel = arm.shape(p.steel)
    arm.shape(p.copper).tube((0, 0, 0), (0, 0, 1.0), .22, .2, sides=8)                         # upper arm
    ring(arm.shape(p.brass), (0, 0, .95), 'z', .24, .12, .05, sides=8)
    # The motor housing and the drill: one cylinder of the deep bar's half height (0.375 m) from the elbow to the
    # far side of the lane, so that when the arm is thrust level at ARM_Y its underside is exactly the bar's
    # underside all the way across; the cone of the bit is beyond the lane.
    arm.shape(p.copper).lathe((0, 0, .95), (0, 0, 1.9), ((0, .3), (.3, .375), (1, .375)), sides=10)
    for k in range(3):
        ring(arm.shape(p.brass), (0, 0, 1.15 + k * .3), 'z', .385, .07, .04, sides=10)
    for k in range(6):
        a = 2 * pi * k / 6
        steel.box((cos(a) * .36, sin(a) * .36, 1.8), (.06, .06, .2))
    arm.shape(p.amber).box((0, .38, 1.5), (.12, .03, .25))                                  # a lamp on the housing
    bit = arm.child(name + 'Bit', at=(0, 0, 1.9))
    long = REACH - 1.9
    bit.shape(p.steel).lathe((0, 0, 0), (0, 0, long), ((0, .375), (1, .36)), sides=10)
    bit.shape(p.steel).lathe((0, 0, long), (0, 0, long + 1.0), ((0, .36), (.6, .2), (1, .02)), sides=10)
    for k in range(int(long / .16)):                                                         # the spiral flute
        f = k * .16
        a = radians(k * 40)
        bit.shape(p.brass).box((0, 0, 0), (.1, .05, .2), rot=euler(z=k * 40), at=(cos(a) * .37, sin(a) * .37, f + .08))
    # The lip to duck under: a line of sparks thrown along the drill's underside, 0.375 m under its axis (the bar's
    # underside when the arm is thrust level at ARM_Y), lit only while it bites.
    sparks = arm.child(name + 'Sparks', scale=.001)
    sparks.shape(p.gold).box((0, -.37, 3.2), (.06, .04, 3.4))
    sparks.shape(p.pale).box((0, -.37, REACH + .3), (.5, .3, .5))
    return Guardian(root, body, head, calm, angry, arm, bit, front, sparks)


def girl(node, p):
    """The small girl, facing +z, about 1.15 m: a pinafore dress over a smock, dark hair in two bunches, bare legs and
    black shoes, eyes that glow, a long needle with a glowing barrel held in her right hand."""
    dress, smock, hair, skin = node.shape(p.bone), node.shape(p.teal), node.shape(p.black), node.shape(p.white)
    skin.tube((-.07, 0, 0), (-.07, .4, 0), .035, sides=5)
    skin.tube((.07, 0, 0), (.07, .4, 0), .035, sides=5)
    hair.box((-.07, .03, .03), (.07, .06, .14))
    hair.box((.07, .03, .03), (.07, .06, .14))
    smock.lathe((0, .38, 0), (0, .8, 0), ((0, .3), (.5, .2), (1, .14)), sides=10)            # the skirt
    dress.lathe((0, .4, .02), (0, .78, .02), ((0, .27), (.5, .19), (1, .13)), sides=10, squash=.4)   # the pinafore over it
    smock.box((0, .87, 0), (.24, .2, .16))
    skin.dome((0, .98, 0), (.12, .14, .12), sides=8, bands=3, sweep=180)
    hair.dome((0, 1.02, -.02), (.13, .13, .13), sides=8, bands=3, sweep=90)
    for sx in (-1, 1):
        hair.dome((sx * .15, 1.02, -.04), (.06, .09, .06), sides=6, bands=2, sweep=180)   # the bunches
        node.shape(p.amber).box((sx * .045, .99, .115), (.035, .02, .01))                    # glowing eyes
        skin.tube((sx * .13, .93, 0), (sx * .16, .7, .1), .03, sides=4)
    # The needle: a long barrel lit inside, a plunger, the point.
    node.shape(p.steel).tube((.16, .7, .1), (.16, .55, .75), .03, sides=5)
    node.shape(p.neon_pink).tube((.16, .68, .2), (.16, .6, .5), .045, sides=6)
    node.shape(p.steel).tube((.16, .72, .02), (.16, .73, -.05), .05, sides=5)
    return node


def view_guardian(modkit=True):
    g = guardian('RaptureViewGuardian', Palette(modkit))
    return g.root


def view_guardian_lunge(modkit=True):
    g = guardian('RaptureViewGuardianLunge', Palette(modkit), lunge=True)
    return g.root


def view_girl(modkit=True):
    root = Node('RaptureViewGirl')
    girl(root, Palette(modkit))
    return root
