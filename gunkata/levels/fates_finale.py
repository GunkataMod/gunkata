"""The ending of the level `fates`: the helmet.

Out of the dark over the causeway ahead the black helmet comes down: a domed crown that sweeps down into a flared
neck guard, a brow over two angular lenses that light red, and the lower mask in two halves swung open at its
sides like jaws. It settles with the hem of its neck guard on the causeway, its lenses high over the player, and waits; the player runs on toward it; as
the song comes back for its last bar the two halves of the mask swing in, and on the last kick they shut, six metres
in front of the player's eye, the whole face filling the view. On that second a black lining closes round the eye and the level's colours go to black
(the family's last act, fates.py).

The helmet faces -z (toward the approaching player); it is placed, not riding: it stands still on the route and the
player comes to it, so nothing passes through it.
"""
from math import cos, radians, sin

from ..modelkit import Node, euler
from .fates_palette import AWAY, FULL, SPEED, TINY

EYE = 1.65
R = 4.2                              # the crown's radius
HOLD = 5.0                           # metres from the eye to the face when it seals: the whole face in view
EYELINE = -.24                       # the lenses' middle, below the crown's centre (times R)


def _ring_point(a, radius, y):
    """A point at angle `a` (degrees; 0 is straight ahead of the helmet, toward -z) round the vertical axis."""
    return (sin(radians(a)) * radius, y, -cos(radians(a)) * radius)


def crown(node, p):
    """The crown, the neck guard and the upper face (front at -z, the dome's centre at the origin): a dome with a ridge
    down its middle, a guard that flares out and down round the sides and the back, a heavy brow, two big angular
    lenses with a red rim, the bridge of the nose between them."""
    black, steel, laser = node.shape(p.black), node.shape(p.steel), node.shape(p.laser)
    black.dome((0, 0, 0), (R, R * .9, R * 1.05), sides=16, bands=5, sweep=90)
    steel.box((0, R * .55, -R * .62), (.22, R * .5, R * .7), rot=euler(x=-35))                      # the ridge
    for a in range(50, 311, 20):                                                                       # the neck guard
        b = min(a + 20, 310)
        top0, top1 = _ring_point(a, R, 0), _ring_point(b, R, 0)
        low0, low1 = _ring_point(a, R * 1.5, -R * 1.15), _ring_point(b, R * 1.5, -R * 1.15)
        black.plate([top0, top1, low1, low0], .18)
        steel.plate([_ring_point(a, R * 1.52, -R * 1.13), _ring_point(b, R * 1.52, -R * 1.13),
                     _ring_point(b, R * 1.52, -R * 1.2), _ring_point(a, R * 1.52, -R * 1.2)], .06)   # its hem
        laser.plate([_ring_point(a, R * 1.535, -R * 1.2), _ring_point(b, R * 1.535, -R * 1.2),
                     _ring_point(b, R * 1.535, -R * 1.23), _ring_point(a, R * 1.535, -R * 1.23)], .04)   # lit by the lava below
    # The upper face: a plate from the brow down to under the eyes, square across the front.
    face = -R * 1.0
    black.box((0, -R * .26, face + R * .1), (R * 1.5, R * .46, R * .3), taper=(1, .92))
    black.box((0, -R * .02, face - .1), (R * 1.75, R * .14, R * .35), taper=(.92, 1))                 # the brow
    for side in (-1, 1):
        lens = [(side * R * .1, -R * .1), (side * R * .66, -R * .08), (side * R * .6, -R * .4), (side * R * .17, -R * .33)]
        laser.plate([(x, y, -R * 1.06 - .03) for x, y in
                     [(side * R * .07, -R * .07), (side * R * .7, -R * .05), (side * R * .63, -R * .44), (side * R * .14, -R * .36)]], .04)
        steel.plate([(x, y, -R * 1.06 - .1) for x, y in lens], .06)                                       # the lens
    steel.box((0, -R * .24, -R * 1.06 - .1), (R * .16, R * .36, .2), taper=(.7, 1))                       # the bridge of the nose


def mask_half(node, p, side):
    """One half of the lower mask, built in place (closed) relative to its hinge at the side of the face: a cheek that
    slopes in to the triangular grille of the mouth, a ridge of cheekbone, half the grille, the jaw line."""
    black, steel, laser = node.shape(p.black), node.shape(p.steel), node.shape(p.laser)
    hx, hz = side * R * .78, -R * .7                                                     # the hinge
    face = -R * 1.0
    cheek = [(side * R * .02, -R * .5, face - .04), (side * R * .75, -R * .48, face + R * .25), (side * R * .62, -R * .98, face + R * .3),
             (side * R * .02, -R * 1.12, face - .04)]
    black.plate([(x - hx, y, z - hz) for x, y, z in cheek], .2)
    steel.plate([(x - hx, y, z - hz) for x, y, z in ((side * R * .15, -R * .48, face - .16), (side * R * .62, -R * .78, face + R * .2),
                                                       (side * R * .58, -R * .84, face + R * .22), (side * R * .12, -R * .55, face - .16))], .08)
    for k in range(4):                                                                     # half the grille: slats in a triangle
        x = side * (R * .03 + k * R * .055)
        top, bottom = -R * .56, -R * 1.02 + k * R * .11
        steel.box((x - hx, (top + bottom) / 2, face - .2 - hz), (R * .03, top - bottom, .1))
    laser.box((side * R * .14 - hx, -R * .53, face - .22 - hz), (R * .26, .05, .04))


def helmet(world, seal, start, z_face):
    """Stage the helmet: it comes down from `start` and settles; its mask halves swing in and shut on `seal`, when the
    player's eye reaches its face at `z_face`. A black lining closes round the eye on `seal`."""
    p = world.p
    root = Node('FatesHelmet')
    centre_y = R * 1.23 + .05                                                             # its hem on the ground: it towers over the eye
    z_centre = R * 1.12 + HOLD                                                             # the face is HOLD metres past the eye at the seal
    rest = (0, centre_y + 15.0, z_centre)
    home = (0, centre_y, z_centre)
    body = root.child('FatesHelmetBody', at=AWAY)
    crown(body, p)
    settle = 3.6
    # Replay-safe (docs/worlds.md, "Set pieces must survive a replay"): every part is put back at rest a second after the
    # seal, inside the black lining with the picture black, where nobody sees it.
    hidden = seal + 1.0 - start
    comes = [('T', AWAY, rest, .01), ('T', rest, (0, centre_y + 1.2, z_centre), settle), ('T', (0, centre_y + 1.2, z_centre), home, 1.0)]
    body.tween('FatesHelmetComes', comes, restore=hidden - sum(step[-1] for step in comes))
    for side in (-1, 1):
        hinge = body.child(f'FatesHelmetMask{"L" if side < 0 else "R"}', at=(side * R * .78, 0, -R * .7), rot=euler(y=-side * 75))
        mask_half(hinge, p, side)
        swing = seal - start - .01
        shuts = [('W', swing - 2.6), ('R', (0, -side * 75, 0), (0, -side * 30, 0), 2.2), ('R', (0, -side * 30, 0), (0, 0, 0), .4)]
        hinge.tween('FatesHelmetComes', shuts, restore=hidden - sum(step[-1] for step in shuts))
    # The lenses flare as the mask shuts.
    flare = body.child('FatesHelmetFlare', at=(0, -R * .22, -R * 1.14), scale=.001)
    for side in (-1, 1):
        flare.shape(p.laser).box((side * R * .38, 0, 0), (R * .4, R * .18, .04))
    flares = [('W', seal - start - 1.6), ('S', TINY, FULL, .4), ('S', FULL, (1, 1.6, 1), 1.2)]
    flare.tween('FatesHelmetComes', flares, restore=hidden - sum(step[-1] for step in flares))
    world.stage(root, 'FatesHelmetComes', start, 0, z_face, wake=2.0, until=seal + 4)
    # The lining: a black tunnel round the lane from just behind the eye to eight metres on, faced both ways.
    dark = Node('FatesHelmetDark')
    lining = dark.child('FatesHelmetDarkLining', at=(0, 0, 0), scale=TINY)
    shade = lining.shape(p.black)
    w, lo, hi, z0, z1 = 2.6, -.4, 4.4, -1.2, 9.0
    for corners in (((-w, lo, z0), (w, lo, z0), (w, lo, z1), (-w, lo, z1)), ((-w, hi, z0), (w, hi, z0), (w, hi, z1), (-w, hi, z1)),
                    ((-w, lo, z0), (-w, hi, z0), (-w, hi, z1), (-w, lo, z1)), ((w, lo, z0), (w, hi, z0), (w, hi, z1), (w, lo, z1)),
                    ((-w, lo, z0), (w, lo, z0), (w, hi, z0), (-w, hi, z0)), ((-w, lo, z1), (w, lo, z1), (w, hi, z1), (-w, hi, z1))):
        shade.plate(corners, .06)
    lining.tween('FatesHelmetDarkCloses', [('S', TINY, FULL, .1)])
    world.stage(dark, 'FatesHelmetDarkCloses', seal, 0, z_face, wake=4.0, until=seal + 4)


def view_helmet(modkit=True):
    from .fates_palette import Palette
    p = Palette(modkit)
    root = Node('FatesHelmetView')
    body = root.child('B', at=(0, R, 0))
    crown(body, p)
    for side in (-1, 1):
        hinge = body.child(f'M{side}', at=(side * R * .78, 0, -R * .7))
        mask_half(hinge, p, side)
    return root
