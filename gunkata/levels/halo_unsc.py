"""The human side of Ring Assault: a troop dropship, a scout car, a crashed lifeboat, a cruiser, soldiers, wreckage.

Every builder adds shapes to the node it is given and returns nothing, so the stage can hang a model on a node
it animates. Vehicles are modelled nose toward +z with +x on their right; units are metres and y is up.
Materials come only from a `Palette`. The `view_*` functions at the foot are for `tools/model_view.py`.
"""
from math import cos, pi, radians, sin

from ..modelkit import Node, Shape, euler
from .halo_palette import Palette

# Attachment points, in the coordinates of the model they belong to.
RAMP_HINGE = (0, .46, -2.55)        # dropship: rear edge of the troop bay floor
GUN_MOUNT = (0, 1.3, -1.55)        # scout car: top of the bed, where the gun pedestal pivots


def _oct(z, w, y0, y1, c, cx=0.0):
    """A chamfered rectangle (eight corners) across the lane at depth z: half-width w, from y0 to y1."""
    return [(cx - w + c, y0, z), (cx + w - c, y0, z), (cx + w, y0 + c, z), (cx + w, y1 - c, z),
            (cx + w - c, y1, z), (cx - w + c, y1, z), (cx - w, y1 - c, z), (cx - w, y0 + c, z)]


def _loft(shape, sections, cx=0.0, rot=None, at=(0, 0, 0)):
    """Skin (z, half-width, y0, y1, chamfer) sections into one bevelled hull."""
    shape.hull([_oct(z, w, y0, y1, c, cx) for z, w, y0, y1, c in sections], rot=rot, at=at)


def _turn(rot, v):
    return tuple(rot[i][0] * v[0] + rot[i][1] * v[1] + rot[i][2] * v[2] for i in range(3))


def _place(node, build, rot=None, at=(0, 0, 0)):
    """Build into a scratch node, then merge its shapes into `node` turned and moved."""
    scratch = Node('Scratch')
    build(scratch)
    for material, shape in scratch.shapes.items():
        node.shape(material).merge(shape, rot=rot, at=at)


def _can(shape, x, y, z0, z1, profile, sides=8, caps=True, squash=1.0):
    """A lathe along z about (x, y): `profile` is (fraction from z0 to z1, radius) pairs. Caps can be left off."""
    rings = [[(x + r * cos(t) * squash, y + r * sin(t), z0 + (z1 - z0) * f)
              for t in (i * 2 * pi / sides + pi / sides for i in range(sides))] for f, r in profile]
    shape.hull(rings, caps=caps)


# ---------------------------------------------------------------------------------------------- dropship
def dropship(node, p):
    """The troop dropship: 11 m long, 8 m across the engines, 3.6 m tall on its skids (skids at y = 0)."""
    hull, steel, black = node.shape(p.unsc), node.shape(p.steel), node.shape(p.black)
    glass, hot, white = node.shape(p.glow), node.shape(p.hot), node.shape(p.white)
    red, amber, ember = node.shape(p.red), node.shape(p.amber), node.shape(p.ember)

    # Fuselage: blunt nose, humped back, ending in the frame of the troop bay.
    _loft(hull, [(5.35, .62, 1.0, 1.85, .22), (4.75, 1.0, .72, 2.3, .3), (3.7, 1.28, .5, 2.72, .36),
                 (2.5, 1.42, .4, 3.0, .42), (.9, 1.46, .4, 3.12, .42), (-.6, 1.46, .4, 2.95, .42)])
    # Chin: a steel belly pan and the nose gun the player sees from below.
    steel.box((0, .42, 2.2), (1.9, .16, 4.6), taper=(.9, .96))
    steel.box((0, .72, 4.75), (.62, .42, .9), taper=(.8, .8))
    steel.tube((0, .66, 5.0), (0, .6, 5.95), .12, sides=6)
    steel.tube((0, .66, 5.0), (0, .62, 5.5), .2, .17, sides=6)
    # Canopy: a faceted glass bubble over the nose, held in a steel frame.
    glass.hull([_oct(3.35, 1.36, 1.95, 3.05, .4), _oct(4.45, 1.14, 1.62, 2.66, .34), _oct(5.24, .72, 1.4, 2.06, .22)])
    steel.plate([(-.08, 3.08, 3.3), (.08, 3.08, 3.3), (.08, 2.69, 4.5), (-.08, 2.69, 4.5)], .1)
    steel.plate([(-.08, 2.69, 4.44), (.08, 2.69, 4.44), (.08, 2.08, 5.28), (-.08, 2.08, 5.28)], .1)
    for side in (-1, 1):
        steel.box((side * 1.3, 2.2, 3.9), (.2, 1.2, .14), top_shift=(0, -.3))      # side post
    steel.box((0, 2.5, 3.3), (2.9, 1.3, .16), taper=(.74, 1))                      # rear hoop
    steel.box((0, 1.56, 4.6), (2.36, .16, 1.9), taper=(1, 1))                      # sill under the glass
    steel.box((0, 2.14, 4.45), (2.42, 1.2, .12), taper=(.74, 1))                   # front hoop
    # The hump behind the cockpit and its spine.
    hull.box((0, 3.2, 1.5), (1.5, .36, 3.0), taper=(.7, .8))
    steel.box((0, 3.4, 1.3), (.5, .14, 1.6), taper=(.8, .9))
    for z in (2.3, .2):
        steel.box((0, 1.75, z), (2.98, 2.5, .1))                       # frame bands round the hull
    for side in (-1, 1):
        white.box((side * 1.47, 1.9, 1.25), (.05, .5, 1.3))            # side marking
        black.box((side * 1.47, 1.3, 1.25), (.05, .42, .9))            # side door window
        amber.box((side * 1.2, .34, 3.3), (.22, .06, .22))             # landing lamps
    # Troop bay: an open-backed box between the booms, dark inside, seats down both walls.
    arch = [(-1.46, .4), (-1.46, 2.53), (-1.04, 2.95), (1.04, 2.95), (1.46, 2.53), (1.46, .4),
            (1.3, .4), (1.3, 2.45), (.98, 2.75), (-.98, 2.75), (-1.3, 2.45), (-1.3, .4)]
    hull.profile(arch, -2.6, -.55, axis='z')
    steel.box((0, .43, -1.55), (2.9, .16, 2.1))                        # bay floor
    steel.profile(arch, -2.68, -2.56, axis='z')                        # door frame
    black.box((0, 1.55, -.62), (2.6, 2.3, .08))                        # back wall
    for side in (-1, 1):
        black.box((side * 1.28, 1.5, -1.6), (.05, 1.9, 1.95))          # wall lining
        steel.box((side * 1.06, .78, -1.6), (.42, .12, 1.8))           # bench
        red.box((side * 1.2, 1.25, -1.6), (.12, .7, 1.7))              # seat backs
    black.box((0, 2.73, -1.6), (1.9, .05, 1.95))
    glass.box((0, 2.68, -1.6), (.3, .05, 1.6))                         # bay light
    ember.box((0, 2.84, -2.69), (.9, .1, .04))                         # the red jump light over the door
    # Shoulder wings and the two big engines.
    for side in (-1, 1):
        hull.plate([(side * 1.2, 2.9, 3.05), (side * 1.2, 2.9, .7), (side * 2.9, 2.72, .95), (side * 2.9, 2.72, 2.85)], .34)
        steel.plate([(side * 1.3, 2.62, 2.6), (side * 1.3, 2.62, 1.2), (side * 2.6, 2.5, 1.3), (side * 2.6, 2.5, 2.5)], .12)
        x, y = side * 3.2, 2.55
        _can(hull, x, y, 3.7, .1, ((0, .8), (.6, .8), (.82, .66), (1, .5)), caps=False)
        _can(steel, x, y, 3.86, 3.5, ((0, .64), (1, .84)), caps=False)                         # intake lip
        black.tube((x, y, 3.84), (x, y, 3.8), .56, sides=8)
        steel.tube((x, y, 3.98), (x, y, 3.8), .14, .26, sides=6)                               # spinner
        _can(steel, x, y, .3, -.25, ((0, .56), (1, .5)), caps=False)                           # exhaust ring
        hot.tube((x, y, -.2), (x, y, -.27), .44, sides=8)
        _can(white, x, y, 2.9, 2.6, ((0, .82), (1, .82)), caps=False)                          # nacelle band
        steel.box((x, y - .78, 1.9), (.7, .3, 1.7), taper=(.8, .9))                            # lift nozzle under it
        hot.box((x, y - .95, 1.9), (.44, .05, 1.2))
        hull.box((x + side * .72, y, 1.9), (.34, .5, 1.5), taper=(.6, .8))                     # cheek fairing
        ember.box((x + side * .9, y, 2.2), (.05, .12, .3))                                     # wing-tip lamp
        white.box((side * 2.0, 2.5, 1.9), (.4, .06, 1.3))                                      # stripe under the wing
    # Twin tail booms, the rear thruster pods, fins and the stabiliser that joins them.
    for side in (-1, 1):
        _loft(hull, [(-.2, .42, 2.4, 3.16, .14), (-2.6, .38, 2.5, 3.16, .12), (-5.3, .26, 2.72, 3.16, .08)],
              cx=side * 1.22)
        steel.box((side * 1.22, 2.5, -1.6), (.56, .2, 2.0))
        x, y = side * 2.1, 2.72
        _can(hull, x, y, -1.8, -3.7, ((0, .34), (.12, .5), (.7, .5), (1, .38)), sides=6, caps=False)
        black.tube((x, y, -1.76), (x, y, -1.82), .34, sides=6)
        _can(steel, x, y, -3.6, -3.95, ((0, .42), (1, .36)), sides=6, caps=False)
        hot.tube((x, y, -3.9), (x, y, -3.97), .3, sides=6)
        hull.box((side * 1.7, 2.8, -2.8), (.5, .24, 1.3))                                      # pod pylon
        # Fin: broad, swept, leaning out, with a steel rudder.
        hull.plate([(side * 1.22, 2.3, -3.3), (side * 1.22, 2.3, -5.4), (side * 1.7, 3.62, -5.6), (side * 1.62, 3.62, -4.5)],
                   .22)
        steel.plate([(side * 1.3, 2.6, -5.1), (side * 1.3, 2.6, -5.44), (side * 1.66, 3.5, -5.62), (side * 1.66, 3.5, -5.3)],
                    .26)
        ember.box((side * 1.7, 3.6, -5.5), (.12, .1, .2))
    hull.plate([(-2.5, 3.44, -4.5), (2.5, 3.44, -4.5), (2.2, 3.44, -5.62), (-2.2, 3.44, -5.62)], .18)
    steel.box((0, 3.44, -5.6), (3.9, .12, .2))                                                  # elevator
    for side in (-1, 1):
        # Lower hull sponsons: a step along each side with a hatch line, so the flank is not one slab.
        hull.box((side * 1.5, .86, .6), (.34, .8, 5.6), taper=(.5, .94))
        steel.box((side * 1.49, 1.75, -1.55), (.06, 1.5, .1))
    # Landing skids.
    for side in (-1, 1):
        for x, z, length in ((.82, 3.3, 1.5), (1.2, -1.5, 1.7)):
            steel.box((side * x, .3, z), (.14, .5, .5), taper=(1, .5), top_shift=(0, .1))
            steel.box((side * x, .07, z), (.3, .14, length), taper=(.8, .85))


def dropship_ramp(node, p):
    """The rear ramp alone: hinge along x through the origin, lying flat toward -z. 2.4 m wide, 2.6 m long."""
    hull, steel, amber = node.shape(p.unsc), node.shape(p.steel), node.shape(p.amber)
    hull.box((0, -.06, -1.3), (2.4, .12, 2.6))
    steel.box((0, -.02, -1.3), (2.0, .1, 2.3))                         # tread plate (the inner face)
    for z in (-.5, -1.1, -1.7, -2.3):
        steel.box((0, .04, z), (1.8, .04, .1))                         # grip bars
    for side in (-1, 1):
        steel.box((side * 1.14, -.02, -1.3), (.12, .2, 2.6))           # side rails
        steel.tube((side * 1.1, 0, .06), (side * .7, 0, .06), .09, sides=6)        # hinge knuckles
        amber.box((side * 1.0, .05, -2.5), (.2, .04, .12))             # ramp-edge lamps
    hull.box((0, -.06, -2.66), (2.0, .1, .16), taper=(1, 1))           # lip
    steel.box((0, -.14, -1.3), (.5, .06, 2.2))                         # outer stiffener (seen from below when shut)


# ---------------------------------------------------------------------------------------------- soldiers
# A pose: hip height, forward lean of the body (degrees), then for the right and the left side the knee and
# ankle (figure coordinates, x for the right side: the left is mirrored), the pitch of the foot, and the elbow
# and hand (body coordinates: origin at the hips, before the lean). `rifle` is its butt and muzzle, or None.
_POSES = {
    'stand': dict(hip=.95, lean=4, legs=(((.12, .5, .03), (.12, .09, 0), 0), ((.12, .5, .05), (.13, .09, .06), 0)),
                  arms=(((.33, .3, .0), (.1, .26, .24)), ((.3, .3, .2), (.1, .36, .42))),
                  rifle=((.16, .22, .12), (-.16, .42, .62))),
    'run': dict(hip=.92, lean=20, legs=(((.11, .6, .34), (.11, .12, .2), -8), ((.11, .5, -.06), (.11, .36, -.52), 62)),
                arms=(((.33, .3, -.06), (.1, .26, .2)), ((.3, .32, .16), (.1, .38, .4))),
                rifle=((.16, .22, .08), (-.18, .44, .6))),
    'kneel': dict(hip=.56, lean=6, legs=(((.13, .1, .1), (.13, .25, -.4), 70), ((.13, .52, .36), (.13, .09, .34), 0)),
                  arms=(((.3, .36, .1), (.14, .5, .3)), ((.2, .34, .34), (.1, .5, .56))),
                  rifle=((.14, .56, .02), (.08, .56, .86))),
    'gunner': dict(hip=.95, lean=8, legs=(((.15, .5, .06), (.17, .09, 0), 0), ((.15, .5, .06), (.17, .09, 0), 0)),
                   arms=(((.32, .34, .16), (.17, .38, .44)), ((.32, .34, .16), (.17, .38, .44))), rifle=None),
    'sit': dict(hip=.3, lean=-6, legs=(((.12, .36, .42), (.12, .07, .5), 0), ((.12, .36, .42), (.12, .07, .5), 0)),
                arms=(((.3, .3, .2), (.14, .36, .5)), ((.3, .3, .2), (.14, .36, .5))), rifle=None),
}


def _limb(shape, a, b, r0, r1):
    shape.tube(a, b, r0, r1, sides=4)


def _figure(node, p, pose, at=(0, 0, 0), yaw=0.0):
    """A soldier 1.85 m tall facing +z, feet at `at`. About 230 triangles."""
    spec = _POSES[pose]

    def build(n):
        cloth, plate, black, visor = n.shape(p.steel), n.shape(p.unsc), n.shape(p.black), n.shape(p.amber)
        hip = spec['hip']
        for side, (knee, ankle, pitch) in zip((1, -1), spec['legs']):
            knee, ankle = (side * knee[0], knee[1], knee[2]), (side * ankle[0], ankle[1], ankle[2])
            _limb(cloth, (side * .11, hip, 0), knee, .1, .085)
            _limb(plate, knee, ankle, .095, .07)                                   # shin guard
            black.box((0, -.03, .06), (.13, .11, .3), rot=euler(x=pitch), at=ankle)

        def body(b):
            cloth, plate, black, visor = b.shape(p.steel), b.shape(p.unsc), b.shape(p.black), b.shape(p.amber)
            cloth.box((0, .24, 0), (.36, .52, .24), taper=(1.16, 1))               # trunk, hips to shoulders
            plate.box((0, .4, .07), (.44, .3, .2), taper=(.9, .8))                 # chest armour
            plate.box((0, .36, -.2), (.34, .46, .18), taper=(.85, .8))             # pack
            plate.box((0, .78, 0), (.27, .25, .31), taper=(.78, .8))               # helmet
            visor.box((0, .75, .15), (.22, .09, .06))
            b.shape(p.bone).box((0, .66, .09), (.19, .1, .12))                     # face
            black.box((0, .02, 0), (.4, .1, .28))                                  # belt
            for side, (elbow, hand) in zip((1, -1), spec['arms']):
                elbow, hand = (side * elbow[0], elbow[1], elbow[2]), (side * hand[0], hand[1], hand[2])
                _limb(plate, (side * .26, .54, 0), elbow, .1, .07)                 # shoulder plate and upper arm
                _limb(cloth, elbow, hand, .07, .06)
            if spec['rifle']:
                butt, muzzle = spec['rifle']
                middle = tuple(butt[k] + (muzzle[k] - butt[k]) * .7 for k in range(3))
                black.tube(butt, middle, .09, sides=4, squash=.55)
                black.tube(middle, muzzle, .04, sides=4)

        _place(n, body, rot=euler(x=spec['lean']), at=(0, hip, 0))

    _place(node, build, rot=euler(y=yaw), at=at)


def marine(node, p, pose='run'):
    """A soldier 1.85 m tall, origin at the feet, facing +z. `pose` is 'run', 'kneel' or 'stand'."""
    if pose not in ('run', 'kneel', 'stand'):
        raise ValueError(f"marine: pose must be 'run', 'kneel' or 'stand', not {pose!r}.")
    _figure(node, p, pose)


# ---------------------------------------------------------------------------------------------- scout car
def _wheel(node, p, x, z, side, radius=.68, width=.6):
    """A big knobbly tyre on a steel rim; `side` is +1 for the right of the car (the hub faces out)."""
    tyre, steel, hull = node.shape(p.black), node.shape(p.steel), node.shape(p.unsc)
    y, half = radius + .065, width / 2
    tyre.lathe((x - half, y, z), (x + half, y, z), ((0, radius * .8), (.16, radius), (.84, radius), (1, radius * .8)),
               sides=10)
    for i in range(10):
        # Tread blocks in two staggered rows, standing proud of the tyre.
        shift = (half * .5) if i % 2 else (-half * .5)
        block = [(shift - half * .52, radius - .03, -.1), (shift + half * .52, radius - .03, -.1),
                 (shift + half * .52, radius - .03, .1), (shift - half * .52, radius - .03, .1)]
        top = [(q[0] * .9 + shift * .1, radius + .065, q[2] * .7) for q in block]
        turn = euler(x=i * 36)
        tyre.hull([block, top], rot=turn, at=(x, y, z), caps=False)
        tyre.polygon([tuple(c + d for c, d in zip((x, y, z), _turn(turn, q))) for q in top],
                     _turn(turn, (0, 1, 0)))
    out = x + side * half
    steel.tube((out - side * .06, y, z), (out + side * .03, y, z), radius * .56, radius * .5, sides=8)
    hull.tube((out, y, z), (out + side * .09, y, z), radius * .26, radius * .18, sides=6)


def scout_car(node, p):
    """The 4x4 scout car: 5.4 m long, 2.9 m wide, wheels at the corners, open cab, flat bed. Origin on the ground."""
    steel = node.shape(p.steel)
    wy = .745                                                                      # wheel centre: the treads touch y = 0
    for side in (-1, 1):
        for z in (1.72, -1.72):
            _wheel(node, p, side * 1.16, z, side)
            steel.box((side * .78, wy - .02, z), (.5, .16, .5))                    # suspension arm
        steel.tube((side * .86, wy, 1.72), (side * .86, 1.3, 1.5), .06, sides=4)   # front strut
    for z in (1.72, -1.72):
        steel.box((0, wy, z), (1.8, .16, .16))                                     # axles
        steel.box((0, wy - .02, z), (.4, .36, .44))
    _place(node, lambda n: _scout_body(n, p), at=(0, .08, 0))


def _scout_body(node, p):
    """Everything of the car but its wheels, 0.08 m low: `scout_car` lifts it onto the axles."""
    hull, steel, black = node.shape(p.unsc), node.shape(p.steel), node.shape(p.black)
    glass, pale, ember = node.shape(p.amber), node.shape(p.pale), node.shape(p.ember)
    # Bed block, cab floor and the wedge of the hood.
    _loft(hull, [(-2.56, .74, .66, 1.1, .1), (-2.3, .8, .5, 1.2, .12), (-.86, .8, .46, 1.2, .12)])
    hull.box((0, .62, 0), (1.56, .32, 1.8))
    _loft(hull, [(.7, .86, .46, 1.38, .18), (1.9, .8, .52, 1.2, .18), (2.46, .56, .62, .96, .12)])
    hull.box((0, 1.33, 1.3), (.74, .14, 1.0), taper=(.8, .86), top_shift=(0, -.04))    # hood bulge
    black.box((0, 1.37, 1.72), (.5, .08, .12))                                     # its intake slot
    black.box((0, .84, 2.47), (.8, .2, .08))                                       # grille
    for side in (-1, 1):
        hull.box((side * .8, .82, 0), (.14, .34, 1.7), taper=(.7, 1))              # door sill
        steel.tube((side * .96, .56, .84), (side * .96, .56, -.9), .08, sides=6)   # side step rail
        # Angular fenders arching over the tyres, front and back.
        for sign in (1, -1):
            arch = [(sign * .86, 1.0), (sign * 1.0, 1.48), (sign * 1.5, 1.6), (sign * 2.18, 1.54), (sign * 2.58, 1.18),
                    (sign * 2.58, 1.04), (sign * 2.14, 1.42), (sign * 1.5, 1.48), (sign * 1.08, 1.38), (sign * .98, 1.0)]
            lo, hi = sorted((side * .7, side * 1.24))
            hull.profile(arch, lo, hi, axis='x')
        pale.box((side * .98, 1.24, 2.52), (.34, .16, .1))                         # headlamp on the fender nose
        steel.box((side * .98, 1.24, 2.47), (.48, .28, .1))
        ember.box((side * .98, 1.1, -2.6), (.34, .12, .08))                      # tail lamp
        # Seats.
        black.box((side * .4, .86, -.3), (.5, .16, .52))
        black.box((side * .4, 1.24, -.62), (.5, .74, .14), top_shift=(0, -.1))
    # Front bumper, winch and the two tow hooks.
    steel.box((0, .66, 2.58), (2.0, .22, .2), taper=(.94, .7))
    steel.tube((-.26, .8, 2.62), (.26, .8, 2.62), .12, sides=6)                    # winch drum
    steel.box((0, .8, 2.56), (.7, .3, .14))
    for side in (-1, 1):
        steel.box((side * .52, .7, 2.72), (.12, .16, .26), top_shift=(0, .08))     # hook shank
        steel.box((side * .52, .86, 2.82), (.12, .2, .1))                          # hook tip, turned up
    steel.box((0, .7, -2.62), (1.9, .2, .16))                                      # rear bumper
    steel.box((0, .56, -2.72), (.2, .14, .2))                                      # tow hitch
    black.box((0, 1.2, -1.55), (1.3, .05, 1.5))                                    # bed mat
    for side in (-1, 1):
        hull.box((side * .74, 1.27, -1.6), (.12, .16, 1.5))                        # bed rails
    hull.box((0, .96, -2.57), (1.2, .4, .1))                                       # tailgate panel
    black.box((0, .98, -2.6), (.8, .2, .08))
    steel.box((.5, 1.36, -2.3), (.3, .36, .2))                                     # fuel can
    # Dash, steering wheel and the driver.
    steel.box((0, 1.24, .62), (1.6, .26, .2))
    steel.tube((-.4, 1.28, .5), (-.4, 1.36, .3), .15, sides=6)
    _figure(node, p, 'sit', at=(-.4, .78, -.34))
    # Windscreen: low, wide and raked hard back, yellow glass in a steel frame.
    b, t = (.86, 1.36, .74), (.76, 1.96, .3)
    glass.plate([(-b[0], b[1], b[2]), (b[0], b[1], b[2]), (t[0], t[1], t[2]), (-t[0], t[1], t[2])], .04)
    for side in (-1, 1):
        steel.plate([(side * (b[0] - .1), b[1], b[2]), (side * (b[0] + .04), b[1], b[2]),
                     (side * (t[0] + .04), t[1], t[2]), (side * (t[0] - .1), t[1], t[2])], .1)
    steel.plate([(-t[0], t[1] - .1, t[2] + .073), (t[0], t[1] - .1, t[2] + .073), (t[0], t[1] + .03, t[2] - .022),
                 (-t[0], t[1] + .03, t[2] - .022)], .1)
    steel.plate([(-.05, b[1], b[2]), (.05, b[1], b[2]), (.05, t[1], t[2]), (-.05, t[1], t[2])], .1)
    # Roll bar behind the seats, braced back to the bed.
    for side in (-1, 1):
        steel.tube((side * .8, 1.1, -.8), (side * .72, 2.0, -.98), .075, sides=4)
        steel.tube((side * .72, 2.0, -.98), (side * .74, 1.3, -2.2), .06, sides=4)
    steel.tube((-.76, 2.0, -.98), (.76, 2.0, -.98), .075, sides=4)
    steel.box((0, 1.7, -.92), (1.5, .3, .08))                                      # head plate between the posts


def scout_gun(node, p):
    """The tri-barrel chain gun on its pedestal, with its shield and gunner. Pivot at the origin, barrels to +z."""
    hull, steel, black, hot = node.shape(p.unsc), node.shape(p.steel), node.shape(p.black), node.shape(p.hot)
    steel.tube((0, 0, 0), (0, .08, 0), .34, sides=8)                               # turntable
    steel.tube((0, .05, 0), (0, 1.2, .05), .15, .1, sides=6)                       # pedestal
    steel.box((0, 1.28, .08), (.4, .22, .3))                                       # yoke
    for side in (-1, 1):
        steel.box((side * .2, 1.42, .1), (.08, .4, .26))
    black.box((0, 1.45, .3), (.3, .3, .8))                                         # receiver
    steel.tube((0, 1.45, .7), (0, 1.45, .95), .17, sides=8)                        # barrel bearing
    for k in range(3):
        a = radians(90 + 120 * k)
        steel.tube((.085 * cos(a), 1.45 + .085 * sin(a), .9), (.085 * cos(a), 1.45 + .085 * sin(a), 1.95), .05, sides=5)
    steel.tube((0, 1.45, 1.5), (0, 1.45, 1.62), .16, sides=8)                      # barrel clamp
    steel.tube((0, 1.45, 1.86), (0, 1.45, 1.92), .15, sides=8)
    hot.tube((0, 1.45, 1.955), (0, 1.45, 1.96), .06, sides=5)
    hull.box((-.34, 1.36, .28), (.3, .34, .46))                                    # ammunition box
    black.box((-.2, 1.5, .3), (.14, .08, .3))
    for side in (-1, 1):
        # Splinter shield: two wings angled back, with a notch for the barrels between them.
        hull.plate([(side * .17, 1.14, .62), (side * .56, 1.1, .46), (side * .56, 1.62, .46), (side * .44, 1.78, .51),
                    (side * .17, 1.78, .62)], .07)
        steel.plate([(side * .2, 1.56, .665), (side * .5, 1.54, .545), (side * .5, 1.64, .545), (side * .2, 1.66, .665)], .05)
        steel.tube((side * .17, 1.4, -.02), (side * .17, 1.36, -.16), .035, sides=4)   # grips
    _figure(node, p, 'gunner', at=(0, 0, -.62))


# ---------------------------------------------------------------------------------------------- lifeboat
def _lifeboat_pod(node, p):
    """The pod alone about its own axis: nose +z, 7 m long, the blown hatch on its right (+x)."""
    hull, olive, black = node.shape(p.steel), node.shape(p.unsc), node.shape(p.black)
    white, glow, ember, pale = node.shape(p.white), node.shape(p.glow), node.shape(p.ember), node.shape(p.pale)
    _loft(hull, [(-3.3, 1.0, -1.0, 1.0, .4), (-2.7, 1.3, -1.3, 1.3, .48), (2.2, 1.3, -1.3, 1.3, .48),
                 (3.1, 1.05, -1.05, 1.05, .42), (3.5, .62, -.62, .62, .26)])
    # Panel bands that break the slab into segments, and scorching toward the nose.
    olive.hull([_oct(-2.3, 1.34, -1.34, 1.34, .5), _oct(-1.3, 1.34, -1.34, 1.34, .5)])
    white.hull([_oct(-1.22, 1.33, -1.33, 1.33, .5), _oct(-.98, 1.33, -1.33, 1.33, .5)])
    olive.hull([_oct(1.15, 1.34, -1.34, 1.34, .5), _oct(1.9, 1.34, -1.34, 1.34, .5)])
    black.hull([_oct(1.95, 1.33, -1.33, 1.33, .5), _oct(2.6, 1.22, -1.22, 1.22, .47), _oct(3.2, 1.0, -1.0, 1.0, .4)])
    black.box((0, 1.3, .3), (1.2, .1, 1.5), taper=(.6, .7))                        # burn along the roof
    pale.box((0, .6, 3.4), (.9, .26, .3))                                          # cockpit slit, mostly buried
    # The hatchway on the right: a steel frame round a lit cabin, seat frames dark against the light.
    hull.box((1.32, 0, .05), (.14, 2.0, 1.9))
    glow.box((1.36, 0, .05), (.1, 1.64, 1.5))
    for z in (-.35, .45):
        black.box((1.4, -.3, z), (.08, 1.0, .34))
        black.box((1.4, .34, z), (.08, .26, .26))
    black.box((1.4, .74, .05), (.08, .1, 1.5))
    # Left side keeps its hatch: an outline and a window strip.
    olive.box((-1.32, 0, .05), (.1, 1.7, 1.6))
    pale.box((-1.37, .35, .05), (.04, .2, 1.0))
    # Four thruster fins in an X round the tail, each ending in a nozzle; a dead main engine between them.
    for sx in (-1, 1):
        for sy in (-1, 1):
            def out(r, z):
                return (sx * r * .7071, sy * r * .7071, z)
            hull.plate([out(1.2, -1.3), out(2.25, -2.5), out(2.35, -3.7), out(1.2, -3.2)], .22)
            olive.plate([out(1.75, -2.35), out(2.3, -2.75), out(2.38, -3.3), out(1.75, -3.1)], .3)
            c = out(2.3, 0)
            hull.tube((c[0], c[1], -2.55), (c[0], c[1], -3.85), .3, .24, sides=6)
            black.tube((c[0], c[1], -3.82), (c[0], c[1], -3.9), .2, sides=6)
    _can(hull, 0, 0, -3.25, -3.9, ((0, .6), (1, .86)), sides=8)
    black.tube((0, 0, -3.88), (0, 0, -3.93), .7, sides=8)
    ember.tube((0, 0, -3.9), (0, 0, -3.96), .3, sides=6)


def lifeboat(node, p):
    """A crashed lifeboat pod, nose buried. Origin on the ground at its centre.

    Modelled for the left of the lane: the tail and its fins stand toward the approaching player, the open,
    lit hatch faces -z and +x. On the right of the lane, place it with a yaw of 180.
    """
    _place(node, lambda n: _lifeboat_pod(n, p), rot=euler(x=20, y=42, z=-7), at=(0, 1.3, 0))
    rock, olive, steel, black = node.shape(p.rock), node.shape(p.unsc), node.shape(p.steel), node.shape(p.black)
    hot = node.shape(p.hot)
    # Thrown earth: a horseshoe of slabs round the buried nose, and the lips of the furrow behind it.
    nose = (2.25, 0, 2.5)
    for k, (bearing, reach, size, lift) in enumerate(((42, 1.5, 1.7, 1.0), (95, 1.7, 1.5, .8), (-10, 1.7, 1.5, .85),
                                                       (140, 2.0, 1.2, .55), (-55, 2.0, 1.2, .6))):
        a = radians(bearing)
        at = (nose[0] + sin(a) * reach, 0, nose[2] + cos(a) * reach)
        rock.box((0, lift / 2 - .1, 0), (size, lift, size * .7), taper=(.35, .4), top_shift=(.1, .25),
                 rot=euler(y=bearing + 12 * (k % 2)), at=at)
    for side, length in ((-1, 3.4), (1, 3.0)):
        # The furrow's lips run back along the pod's path on either side of it.
        rock.box((side * 1.75, .16, -.4), (.9, .5, length), taper=(.3, .9), top_shift=(side * .2, 0), rot=euler(y=42))
    # The blown hatch, flat on the ground where it landed, and a smouldering scrap.
    olive.box((0, .1, 0), (1.5, .14, 1.8), taper=(.94, .94), rot=euler(x=5, y=-20, z=4), at=(2.9, .04, -2.1))
    steel.box((0, .19, 0), (1.1, .06, 1.4), rot=euler(x=5, y=-20, z=4), at=(2.9, .04, -2.1))
    black.box((0, .12, 0), (.7, .2, .5), taper=(.5, .6), rot=euler(y=30), at=(.9, 0, -3.1))
    hot.box((0, .2, 0), (.3, .1, .2), rot=euler(y=30), at=(.9, 0, -3.1))


# ---------------------------------------------------------------------------------------------- cruiser
def cruiser(node, p):
    """A human cruiser for the sky: 46 m long, 10 m wide, 9 m tall, bow toward +z, origin at its centre."""
    hull, dark, olive = node.shape(p.steel), node.shape(p.black), node.shape(p.unsc)
    white, glow, hot = node.shape(p.white), node.shape(p.glow), node.shape(p.hot)
    # One long slab-sided hull in five blocks of different girth, stern to bow: the steps are its outline.
    _loft(hull, [(-20.8, 3.4, -3.3, 3.2, 1.3), (-19.6, 4.2, -4.0, 3.7, 1.5), (-9.4, 4.2, -4.0, 3.7, 1.5),
                 (-8.6, 3.5, -3.2, 3.0, 1.2), (-5.2, 3.5, -3.2, 3.0, 1.2), (-4.4, 3.8, -3.3, 3.0, 1.3),
                 (7.6, 3.8, -3.3, 3.0, 1.3), (8.4, 3.2, -2.9, 2.5, 1.1), (12.6, 3.2, -2.9, 2.5, 1.1),
                 (13.4, 3.6, -3.7, 2.7, 1.2), (20.6, 3.6, -3.7, 2.7, 1.2), (23.0, 2.3, -2.4, 1.5, .8)])
    for z in (-7.6, -6.2, 9.6, 11.2):
        w, low, high = (3.66, -3.36, 3.16) if z < 0 else (3.36, -3.06, 2.66)
        _loft(dark, [(z - .35, w, low, high, 1.2), (z + .35, w, low, high, 1.2)])   # ribs round the two necks
    # Prow: a slab brow, a gun mouth in the blunt face, and a heavy jaw under it.
    hull.box((0, 3.0, 17.0), (4.6, .9, 6.4), taper=(.75, .9))
    hull.box((0, -4.0, 17.2), (3.6, 1.0, 6.0), taper=(1.4, 1.1))
    dark.box((0, -.5, 22.9), (2.6, 1.6, .5))
    hot.box((0, -.5, 23.16), (1.0, .6, .1))
    # Stepped ridges along the spine, the bridge and its masts.
    hull.box((0, 3.4, 1.6), (4.4, 1.0, 10.0), taper=(.7, .92))
    hull.box((0, 4.15, .4), (2.4, .7, 5.0), taper=(.7, .85))
    glow.box((0, 4.2, 2.66), (1.5, .24, .16))                                      # bridge windows
    hull.box((0, 4.05, -14.4), (4.8, .9, 8.4), taper=(.7, .9))
    hull.tube((0, 4.4, -.8), (0, 5.4, -1.3), .22, .1, sides=4)
    hull.tube((1.0, 4.4, -16.0), (1.2, 5.4, -16.6), .24, .1, sides=4)
    # Belly, which is what is seen from below: the hangar keel with its lit slot, and the slung engine pod.
    hull.box((0, -3.75, 1.6), (3.8, 1.1, 9.6), taper=(1.5, 1.1))
    dark.box((0, -4.3, 1.6), (1.8, .1, 7.4))
    glow.box((0, -4.36, 1.6), (.6, .06, 6.2))
    hull.box((0, -4.3, -14.4), (4.4, .8, 8.0), taper=(1.4, 1.1))
    white.box((0, -4.72, -14.4), (3.0, .06, 1.0))
    for side in (-1, 1):
        # Long strakes that tie the blocks together, sponsons with lit decks, engine cowls, stripes.
        hull.box((side * 3.55, -.2, 2.0), (1.0, 1.6, 22.5), taper=(.5, .97))
        hull.box((side * 4.2, -.4, 1.6), (1.5, 2.8, 8.6), taper=(.5, .86))
        glow.box((side * 4.8, -.4, 1.6), (.1, .18, 6.4))
        glow.box((side * 3.86, 1.5, 1.6), (.1, .16, 9.0))
        glow.box((side * 3.66, .9, 17.0), (.1, .16, 5.2))
        glow.box((side * 3.4, -2.86, 17.0), (.12, .16, 4.4))                        # under the prow's chamfer
        glow.box((side * 4.26, 1.3, -14.4), (.1, .18, 7.6))
        glow.box((side * 3.9, -3.2, -14.4), (.12, .18, 6.0))                        # under the engine block
        olive.box((side * 4.24, -.1, -14.4), (.12, .9, 9.2))
        hull.box((side * 4.5, -.2, -16.6), (1.0, 3.4, 6.0), taper=(.5, .8))
        white.box((side * 3.66, -.6, 17.0), (.1, .7, 4.6))
    # Engines: three big bells, lit.
    for x, y, r in ((0, 1.3, 1.7), (-2.3, -1.6, 1.6), (2.3, -1.6, 1.6)):
        _can(hull, x, y, -20.4, -23.0, ((0, r * .7), (1, r)), sides=8, caps=False)
        hot.tube((x, y, -22.5), (x, y, -22.7), r * .86, sides=8)


# ---------------------------------------------------------------------------------------------- wreckage
def wreck(node, p, variant=0):
    """Hull wreckage for a crash site, origin on the ground: 0 a torn plate, 1 a broken engine, 2 bent ribs."""
    if variant not in (0, 1, 2):
        raise ValueError(f'wreck: variant must be 0, 1 or 2, not {variant!r}.')
    rock = node.shape(p.rock)

    def plate(n):
        olive, steel, black, white = n.shape(p.unsc), n.shape(p.steel), n.shape(p.black), n.shape(p.white)
        outline = [(-1.5, -.6), (1.3, -.6), (1.5, 1.0), (1.0, 1.5), (1.2, 2.3), (.5, 2.0), (.3, 3.2), (-.3, 2.6),
                   (-.7, 3.6), (-1.2, 2.4), (-1.0, 1.7), (-1.6, 1.2)]
        olive.profile(outline, -.1, .0, axis='z')                                  # outer skin, toward -z
        steel.profile(outline, 0, .1, axis='z')                                    # inner face
        black.profile([(.56, 1.94), (.32, 3.3), (-.3, 2.7), (-.72, 3.72), (-.86, 3.0), (-.3, 2.2), (.2, 2.5)],
                      -.14, .14, axis='z')                                 # the burnt, torn edge
        white.box((-.1, 1.2, -.12), (2.2, .34, .06))                               # marking stripe
        black.box((.6, .5, -.12), (.6, .5, .06))                                   # access panel
        for x in (-1.0, .1, 1.0):
            steel.box((x, .8, .2), (.16, 2.6 if x < .5 else 1.8, .26))             # frames on the inside
        steel.box((0, .4, .2), (2.8, .16, .22))

    def engine(n):
        olive, steel, black = n.shape(p.unsc), n.shape(p.steel), n.shape(p.black)
        white, ember = n.shape(p.white), n.shape(p.ember)
        _can(olive, 0, 0, 1.6, -1.2, ((0, .62), (.1, .86), (.7, .86), (1, .7)), caps=False)
        _can(steel, 0, 0, 1.72, 1.4, ((0, .7), (1, .9)), caps=False)
        black.tube((0, 0, 1.7), (0, 0, 1.64), .6, sides=8)
        steel.tube((0, 0, 1.86), (0, 0, 1.66), .14, .28, sides=6)
        _can(white, 0, 0, .9, .6, ((0, .88), (1, .88)), caps=False)
        black.tube((0, 0, -1.16), (0, 0, -1.24), .68, sides=8)                     # the torn-off end
        ember.tube((0, 0, -1.22), (0, 0, -1.3), .34, sides=6)
        for a in (20, 110, 200, 290):                                              # petals of torn skin
            c, d = cos(radians(a)), sin(radians(a))
            steel.plate([(.66 * c + .3 * d, .66 * d - .3 * c, -1.1), (.66 * c - .3 * d, .66 * d + .3 * c, -1.1),
                         (.95 * c - .16 * d, .95 * d + .16 * c, -1.6), (.9 * c + .2 * d, .9 * d - .2 * c, -1.45)], .1)
        olive.plate([(-.7, .1, 1.1), (-.7, .1, -.6), (-2.3, .5, -.2), (-1.9, .4, .9)], .3)     # the wing stub
        steel.plate([(-1.9, .4, .9), (-2.3, .5, -.2), (-2.6, .8, .2)], .12)

    def ribs(n):
        olive, steel, black = n.shape(p.unsc), n.shape(p.steel), n.shape(p.black)
        steel.box((0, .16, 0), (4.6, .3, .5), taper=(.96, .7))                     # the keel they stand on
        for k, (x, height, lean) in enumerate(((-1.9, 2.6, -8), (-.7, 3.1, 6), (.5, 2.3, 16), (1.8, 1.5, 34))):
            arc = [(-1.5, 0), (-1.5, height * .55), (-1.0, height * .86), (-.2, height), (.1, height * .86),
                   (-.76, height * .72), (-1.14, height * .5), (-1.14, 0)]
            def rib(r, arc=arc):
                r.shape(p.steel).profile(arc, -.14, .14, axis='x')
                r.shape(p.black).box((0, height * .93, -.05), (.34, .2, .4))       # the burnt, snapped end
            _place(n, rib, rot=euler(y=lean, z=(-6, 4, -3, 9)[k]), at=(x, 0, .9))
        # A sheet of skin still hanging on the first two ribs.
        olive.profile([(-2.1, .3), (-.5, .3), (-.3, 1.2), (-.6, 1.1), (-.4, 2.0), (-1.0, 1.5), (-1.3, 2.3), (-1.6, 1.6),
                       (-2.2, 1.9)], -.68, -.58, axis='z')
        n.shape(p.white).box((-1.3, .8, -.69), (1.3, .2, .04))

    if variant == 0:
        _place(node, plate, rot=euler(x=-22, y=14, z=11))
        rock.box((.1, .12, .1), (3.4, .5, 1.4), taper=(.6, .5))
        _place(node, lambda n: n.shape(p.steel).profile([(-.5, 0), (.5, 0), (.6, .7), (.1, 1.3), (-.4, .6)], -.06, .06, axis='z'),
               rot=euler(x=35, y=-40, z=-20), at=(1.9, .1, -1.0))
    elif variant == 1:
        _place(node, engine, rot=euler(x=-14, y=62, z=10), at=(0, .66, 0))
        rock.box((.9, .1, .5), (2.2, .5, 1.6), taper=(.5, .5))
    else:
        ribs(node)
        rock.box((0, .08, .3), (5.0, .3, 1.8), taper=(.8, .6))


# ---------------------------------------------------------------------------------------------- dressing
def supply_pod(node, p):
    """A supply container 1.6 m long (along x), lid and handles, olive with a yellow stripe. Origin on the ground."""
    olive, steel, gold, black = node.shape(p.unsc), node.shape(p.steel), node.shape(p.gold), node.shape(p.black)
    pale = node.shape(p.pale)
    body = [(-.36, .08), (.36, .08), (.42, .16), (.42, .5), (-.42, .5), (-.42, .16)]
    lid = [(-.44, .5), (.44, .5), (.44, .62), (.32, .76), (-.32, .76), (-.44, .62)]
    olive.profile(body, -.8, .8, axis='x', bevel=.05)
    olive.profile(lid, -.82, .82, axis='x', bevel=.05)
    steel.box((0, .5, 0), (1.56, .05, .92))                                        # the seam under the lid
    gold.profile([(z * 1.03, .31 + (y - .31) * 1.04) for z, y in body], -.16, .16, axis='x')
    gold.profile([(z * 1.03, .63 + (y - .63) * 1.06) for z, y in lid], -.16, .16, axis='x')
    for x in (-.52, .52):
        steel.box((x, .46, -.44), (.16, .2, .07))                                  # latches on the face the player sees
        steel.box((x, .46, .44), (.16, .2, .07))
        black.box((x, .78, 0), (.3, .05, .2))                                      # lid grip pads
        steel.box((x, .04, 0), (.14, .08, .78))                                    # skids
    for side in (-1, 1):
        steel.box((side * .86, .44, 0), (.06, .06, .5))                            # end handles
        for z in (-.22, .22):
            steel.box((side * .83, .44, z), (.1, .06, .06))
    pale.box((.3, .3, -.43), (.14, .06, .03))                                      # status lamp


def barrier(node, p):
    """A low portable barricade 2.4 m wide (along x), 1.0 m high, its face to -z. Origin on the ground."""
    olive, steel, gold, black = node.shape(p.unsc), node.shape(p.steel), node.shape(p.gold), node.shape(p.black)
    # A plate leaning back from the player with a folded lip, on two A-frame legs.
    olive.profile([(-.34, 0), (-.22, 0), (-.04, .86), (.1, 1.0), (.02, 1.0), (-.14, .9)], -1.2, 1.2, axis='x', bevel=.06)
    steel.profile([(-.3, 0), (-.12, .06), (.36, .04), (.4, 0)], -1.12, 1.12, axis='x')         # base skid
    for x in (-.86, .86):
        steel.profile([(-.1, .7), (.0, .7), (.4, .04), (.28, .04)], x - .07, x + .07, axis='x')    # back strut
        steel.plate([(x - .09, .06, -.35), (x + .09, .06, -.35), (x + .09, .84, -.185), (x - .09, .84, -.185)], .06)
    for x in (-.4, 0, .4):
        black.plate([(x - .13, .46, -.275), (x + .13, .46, -.275), (x + .13, .7, -.225), (x - .13, .7, -.225)], .05)
    gold.plate([(-1.1, .76, -.21), (1.1, .76, -.21), (1.1, .86, -.19), (-1.1, .86, -.19)], .05)   # warning stripe
    steel.box((0, 1.0, .06), (2.3, .06, .14))                                      # top rail


# ---------------------------------------------------------------------------------------------- views
def view_dropship():
    root, p = Node('ViewDropship'), Palette(True)
    dropship(root, p)
    ramp = root.child('ViewDropshipRamp', at=RAMP_HINGE, rot=euler(x=-24))
    dropship_ramp(ramp, p)
    return root


def view_dropship_ramp():
    root = Node('ViewDropshipRamp')
    dropship_ramp(root, Palette(True))
    return root


def view_scout_car():
    root, p = Node('ViewScoutCar'), Palette(True)
    scout_car(root, p)
    scout_gun(root.child('ViewScoutGun', at=GUN_MOUNT), p)
    return root


def view_scout_gun():
    root = Node('ViewScoutGun')
    scout_gun(root, Palette(True))
    return root


def _view_marine(pose):
    root = Node('ViewMarine' + pose.title())
    marine(root, Palette(True), pose)
    return root


def view_marine():
    return _view_marine('run')


def view_marine_kneel():
    return _view_marine('kneel')


def view_marine_stand():
    return _view_marine('stand')


def view_lifeboat():
    root = Node('ViewLifeboat')
    lifeboat(root, Palette(True))
    return root


def view_cruiser():
    root = Node('ViewCruiser')
    cruiser(root, Palette(True))
    return root


def _view_wreck(variant):
    root = Node(f'ViewWreck{variant}')
    wreck(root, Palette(True), variant)
    return root


def view_wreck():
    return _view_wreck(0)


def view_wreck_1():
    return _view_wreck(1)


def view_wreck_2():
    return _view_wreck(2)


def view_supply_pod():
    root = Node('ViewSupplyPod')
    supply_pod(root, Palette(True))
    return root


def view_barrier():
    root = Node('ViewBarrier')
    barrier(root, Palette(True))
    return root
