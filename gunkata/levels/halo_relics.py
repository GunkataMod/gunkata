"""The ring-builders' machines and the land of the ring: models for Ring Assault.

Every model is a function `name(node, p, ...)` that adds shapes to a `Node` and returns nothing. Metres, y up.
A thing with a front (the sentinel, the monitor) faces +z. A thing beside the lane has its face on +x: it
stands on the left as it is and on the right with a yaw of 180. Materials come from a `Palette` only.
The `view_*` functions at the foot build each model alone for `tools/model_view.py`.
"""
from math import cos, pi, radians, sin
from random import Random

from ..modelkit import Node, Shape, euler
from .halo_palette import Palette

SENTINEL_EMITTER = (0.0, -.55, .89)     # where the sentinel's beam leaves: the lens under its nose
SENTINEL_SPAN = 2.8
MONITOR_EYE = (0.0, 0.0, .76)           # the front of the monitor's eye
SPIRE_TALL = 10.5
BEAM_EMITTER_TIP = (0.0, 5.0, 0.0)      # foot of the emitter's beam
BEAM_EMITTER_TOP = 10.0                 # the beam ends here
HOLO_RING_BAND = (.9, 1.4)              # the hologram ring's band: radial width, depth along the lane
FLOAT_PAD_SIZE = (1.6, 1.1)
CLIFF_LENGTH = 8.0


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _cbox(shape, center, size, c=.05, taper=(1, 1), shift=(0, 0), ends=True, rot=None, at=(0, 0, 0)):
    """A box with its upright edges chamfered by `c`, and (with `ends`) its top and bottom edges too."""
    x, y, z = center
    a, b, d = size[0] / 2, size[1] / 2, size[2] / 2

    def ring(f, inset):
        sx, sz = 1 + (taper[0] - 1) * f, 1 + (taper[1] - 1) * f
        ox, oz = x + shift[0] * f, z + shift[1] * f
        a2, d2, yy = max(a * sx - inset, c * .6), max(d * sz - inset, c * .6), y - b + 2 * b * f
        k = min(c, a2 * .8, d2 * .8)
        return [(ox - a2 + k, yy, oz - d2), (ox + a2 - k, yy, oz - d2), (ox + a2, yy, oz - d2 + k),
                (ox + a2, yy, oz + d2 - k), (ox + a2 - k, yy, oz + d2), (ox - a2 + k, yy, oz + d2),
                (ox - a2, yy, oz + d2 - k), (ox - a2, yy, oz - d2 + k)]

    if ends:
        e = min(c, b * .8) / (2 * b)
        rings = [ring(0, c), ring(e, 0), ring(1 - e, 0), ring(1, c)]
    else:
        rings = [ring(0, 0), ring(1, 0)]
    shape.hull(rings, rot, at)


def _arc(shape, axis, r0, r1, a0, a1, d0, d1, caps=True):
    """One straight segment of a ring about `axis`: radii r0..r1, angles a0..a1 (degrees), depth d0..d1."""
    def point(r, a, d):
        u, v = r * cos(radians(a)), r * sin(radians(a))
        return {'z': (u, v, d), 'y': (u, d, v), 'x': (d, v, u)}[axis]
    shape.hull([[point(r0, a0, d), point(r1, a0, d), point(r1, a1, d), point(r0, a1, d)] for d in (d0, d1)], caps=caps)


def _flat_arc(shape, r0, r1, a0, a1, y):
    """A flat piece of a ring lying on a floor, seen from above only."""
    pts = [(r * cos(radians(a)), y, r * sin(radians(a))) for r, a in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))]
    shape.polygon(pts, (0, 1, 0))


def _merge(node, part, rot=None, at=(0, 0, 0), scale=1.0):
    """Add another node's shapes to `node`, turned and moved."""
    for material, shape in part.shapes.items():
        node.shape(material).merge(shape, rot, at, scale)


def _rock(shape, at, size, seed, sides=6, levels=(1.0, .96, .70, .30), lean=(0, 0), squat=1.0):
    """A faceted rock: rings of jittered points, wide low down and off-centre at the top."""
    rnd = Random(seed)
    sx, sy, sz = size[0] / 2, size[1], size[2] / 2
    turn = rnd.uniform(0, 360)
    rings = []
    for k, level in enumerate(levels):
        f = k / (len(levels) - 1)
        ring = []
        for i in range(sides):
            a = radians(turn + 360 * i / sides + rnd.uniform(-14, 14))
            r = level * rnd.uniform(.72, 1.08)
            y = sy * (f ** squat) + (rnd.uniform(-.10, .10) * sy if 0 < k else 0)
            ring.append((at[0] + lean[0] * f + sx * r * cos(a), at[1] + max(y, 0) if k else at[1] - .15,
                         at[2] + lean[1] * f + sz * r * sin(a)))
        rings.append(ring)
    shape.hull(rings)


# --------------------------------------------------------------------------
# 1. The sentinel
# --------------------------------------------------------------------------
def _sentinel_body(node, p, lit=True):
    steel, white, dark = node.shape(p.steel), node.shape(p.white), node.shape(p.black)
    light = node.shape(p.blue if lit else p.black)
    # The core: a faceted wedge, six-sided in section, narrowing to the nose.
    ring = lambda z, w, t, b: [(-w, (t + b) / 2 + .04, z), (-w * .55, t, z), (w * .55, t, z), (w, (t + b) / 2 + .04, z),
                               (w * .6, b, z), (-w * .6, b, z)]
    steel.hull([ring(1.00, .15, .18, -.02), ring(.60, .34, .34, -.16), ring(-.30, .40, .38, -.30),
                ring(-.86, .24, .20, -.12)])
    # The carapace: two white plates that slope down and out like a hood, and a ridge between them.
    for s in (-1, 1):
        white.plate(((s * .04, .50, 1.06), (s * .58, .40, .50), (s * .90, .30, -.40), (s * .56, .36, -.92),
                     (s * .04, .50, -.80)), .09)
        white.plate(((s * .60, .37, .44), (s * 1.00, .14, .30), (s * 1.04, .12, -.30), (s * .88, .27, -.38)), .08)
        light.plate(((s * .25, .512, .62), (s * .33, .497, .58), (s * .33, .497, -.52), (s * .25, .512, -.52)), .03)
        dark.plate(((s * .16, .345, .70), (s * .30, .25, .66), (s * .14, .13, .97), (s * .07, .20, .99)), .03)
    steel.profile(((1.10, .50), (.70, .60), (-.60, .62), (-.84, .50), (-.60, .44), (.70, .44)), -.09, .09, axis='x')
    # The emitter: a pod slung under the nose with a round lens that looks forward and a little down.
    steel.profile(((.60, -.12), (.16, -.20), (.08, -.52), (.30, -.76), (.62, -.78), (.82, -.60), (.86, -.28)),
                  -.25, .25, axis='x', bevel=.07)
    tilt = euler(x=100)
    white.lathe((0, -.02, 0), (0, .10, 0), ((0, .31), (.6, .31), (1, .26)), sides=8, rot=tilt, at=(0, -.52, .70))
    dark.tube((0, .08, 0), (0, .13, 0), .25, .23, sides=8, rot=tilt, at=(0, -.52, .70))
    light.dome((0, .12, 0), (.20, .07, .20), sides=8, bands=2, sweep=90, rot=tilt, at=(0, -.52, .70))
    # The spine: a fin swept back from the hull, and a tail boom under it.
    steel.profile(((-.30, .40), (-.90, .22), (-1.50, .50), (-1.66, .80), (-1.36, .76), (-.86, .58)), -.08, .08,
                  axis='x', bevel=.03)
    white.profile(((-.74, .47), (-1.28, .62), (-1.54, .75), (-1.38, .73), (-.90, .58)), -.11, .11, axis='x')
    light.profile(((-.98, .535), (-1.38, .655), (-1.36, .705), (-.96, .585)), -.125, .125, axis='x')
    steel.profile(((-.60, -.02), (-.70, -.22), (-1.36, -.46), (-1.50, -.36), (-1.00, -.06)), -.11, .11, axis='x')


def _sentinel_arm(node, p, s, lit=True):
    """One arm: a ball at the shoulder, a boom out to the elbow, then a heavy forearm that ends in two claws.

    The forearm hangs forward and down, canted so the claws point inward like pincers.
    """
    steel = node.shape(p.steel)
    steel.dome((s * .58, .02, .06), (.23, .23, .23), sides=6, bands=3)
    steel.tube((s * .58, .02, .06), (s * 1.04, -.10, .16), .15, .13, sides=6)
    fore = Node('f')
    iron, white, light = fore.shape(p.steel), fore.shape(p.white), fore.shape(p.blue if lit else p.black)
    # Drawn from the side as (z, y), the elbow at the origin.
    iron.profile(((-.52, .26), (.14, .30), (.84, -.10), (.92, -.40), (.42, -.52), (-.26, -.26), (-.58, .02)),
                 -.19, .19, axis='x', bevel=.07)
    low, high = sorted((s * .16, s * .25))
    white.profile(((-.42, .21), (.12, .23), (.72, -.11), (.36, -.30), (-.20, -.17), (-.46, .04)), low, high, axis='x',
                  bevel=.03)
    low, high = sorted((s * .24, s * .275))
    light.profile(((-.30, .10), (.10, .12), (.52, -.12), (.46, -.18), (.08, .04), (-.30, .03)), low, high, axis='x')
    # Two claws: a short upper tine and a longer lower one, each a tapering blade.
    for outline, half in ((((.74, -.06), (1.34, -.44), (1.26, -.52), (.80, -.36)), .13),
                          (((.36, -.44), (.86, -.38), (1.20, -.86), (1.08, -.92), (.50, -.62)), .12)):
        iron.profile(outline, -half, half, axis='x')
    light.box((0, -.44, .86), (.14, .08, .12))
    _merge(node, fore, euler(y=-s * 9, z=-s * 16), (s * 1.06, -.11, .16))


def sentinel(node, p):
    """The ring's hovering guard drone, 2.6 m across, facing +z. Origin at its centre."""
    _sentinel_body(node, p)
    for s in (-1, 1):
        _sentinel_arm(node, p, s)


def sentinel_wreck(node, p):
    """A shot-down sentinel on the ground: the hull nose-down and rolled, one arm torn off beside it."""
    hull, arm, loose = Node('h'), Node('a'), Node('l')
    _sentinel_body(hull, p, lit=False)
    _sentinel_arm(arm, p, 1, lit=False)
    _sentinel_arm(loose, p, -1, lit=False)
    lie = euler(x=16, y=28, z=-24)
    _merge(node, hull, lie, (0, .92, 0))
    _merge(node, arm, lie, (0, .92, 0))
    _merge(node, loose, euler(x=-4, y=-70, z=82), (-.75, 1.22, 1.55))
    # A scar of scorched ground and one ember still lit in the hull.
    node.shape(p.black).lathe((0, -.02, 0), (0, .03, 0), ((0, 1.5), (1, 1.1)), sides=7, at=(.1, 0, .2), squash=.8)
    node.shape(p.hot).box((0, -.20, .30), (.26, .10, .30), rot=lie, at=(0, .92, 0))


# --------------------------------------------------------------------------
# 2. The monitor
# --------------------------------------------------------------------------
def monitor(node, p):
    """The ring's keeper: a floating rounded cube 1.1 m across with one great blue eye on its +z face."""
    steel, white, dark, eye = node.shape(p.steel), node.shape(p.white), node.shape(p.black), node.shape(p.blue)
    h, k = .55, .39

    def corner(axis, sign, u, v):
        point = [0, 0, 0]
        point[axis] = sign * h
        point[(axis + 1) % 3], point[(axis + 2) % 3] = u, v
        return tuple(point)

    # The shell: a cube with every edge and corner cut. The cuts are dark, the faces carry white plates.
    for axis in range(3):
        for sign in (-1, 1):
            steel.polygon([corner(axis, sign, u, v) for u, v in ((-k, -k), (k, -k), (k, k), (-k, k))],
                          corner(axis, sign, 0, 0))
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for sa in (-1, 1):
            for sb in (-1, 1):
                quad = []
                for (ha, hb), w in (((h, k), -k), ((h, k), k), ((k, h), k), ((k, h), -k)):
                    point = [0, 0, 0]
                    point[a], point[b], point[c] = sa * ha, sb * hb, w
                    quad.append(tuple(point))
                mid = [0, 0, 0]
                mid[a], mid[b] = sa, sb
                steel.polygon(quad, tuple(mid))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                dark.polygon(((sx * h, sy * k, sz * k), (sx * k, sy * h, sz * k), (sx * k, sy * k, sz * h)), (sx, sy, sz))
    r, cut = .37, .11
    octagon = ((-r + cut, -r), (r - cut, -r), (r, -r + cut), (r, r - cut), (r - cut, r), (-r + cut, r), (-r, r - cut),
               (-r, -r + cut))
    half_plate = lambda t: [(-r, t * .035), (r, t * .035), (r, t * (r - cut)), (r - cut, t * r), (-r + cut, t * r),
                            (-r, t * (r - cut))]
    # The front: a white plate, a deep dark socket and the eye, a blue lens with a pale core.
    white.profile(octagon, h - .02, h + .05, axis='z', bevel=.02)
    front = euler(x=90)
    steel.lathe((0, 0, 0), (0, .09, 0), ((0, .35), (.5, .35), (1, .31)), sides=10, rot=front, at=(0, 0, h + .03))
    dark.tube((0, .085, 0), (0, .10, 0), .30, sides=10, rot=front, at=(0, 0, h))
    eye.dome((0, 0, 0), (.26, .11, .26), sides=10, bands=2, sweep=90, rot=front, at=(0, 0, h + .095))
    node.shape(p.pale).dome((0, 0, 0), (.10, .04, .10), sides=6, bands=1, sweep=90, rot=front, at=(0, 0, h + .18))
    # The sides and the back: plates split by a seam of blue light. Each side has a round port, lit inside.
    for s in (-1, 1):
        low, high = sorted((s * (h - .02), s * (h + .04)))
        for half in (-1, 1):
            white.profile(half_plate(half), low, high, axis='x')
        eye.box((s * (h + .008), 0, 0), (.02, .07, .72))
        steel.tube((s * (h + .02), 0, 0), (s * (h + .085), 0, 0), .225, .20, sides=8)
        dark.tube((s * (h + .07), 0, 0), (s * (h + .095), 0, 0), .165, sides=8)
        eye.tube((s * (h + .09), 0, 0), (s * (h + .105), 0, 0), .095, sides=6)
    for half in (-1, 1):
        white.profile(half_plate(half), -h - .04, -h + .02, axis='z')
        dark.box((0, half * .21, -h - .045), (.44, .05, .02))
    eye.box((0, 0, -h - .008), (.72, .07, .02))
    # Top and bottom: a white cap, a round vent standing on it and a slot either side of the vent.
    for s in (-1, 1):
        low, high = sorted((s * (h - .02), s * (h + .04)))
        white.profile(octagon, low, high, axis='y')
        steel.lathe((0, s * (h + .03), 0), (0, s * (h + .14), 0), ((0, .21), (.6, .18), (1, .13)), sides=8)
        dark.tube((0, s * (h + .13), 0), (0, s * (h + .155), 0), .10, sides=6)
        for z in (-.28, .28):
            dark.box((0, s * (h + .045), z), (.40, .02, .05))
    eye.tube((0, -h - .15, 0), (0, -h - .175, 0), .065, sides=6)


# --------------------------------------------------------------------------
# 3. The spire and the beam emitter
# --------------------------------------------------------------------------
def _prong(shape, stations, s, grow=0.0):
    """One prong of a fork. `stations` are (y, outer z, inner z, half width in x); `s` is its side in z."""
    rings = []
    for y, z_out, z_in, hx in stations:
        z_out, z_in, hx = z_out + grow, z_in - grow, hx + grow
        z_mid = z_in + (z_out - z_in) * .62
        rings.append([(-hx, y, s * z_in), (hx, y, s * z_in), (hx, y, s * z_mid), (hx * .42, y, s * z_out),
                      (-hx * .42, y, s * z_out), (-hx, y, s * z_mid)])
    shape.hull(rings)


def spire(node, p, tall=10.5):
    """A builders' beam tower: two prongs leaning together over a strip of light, a floating capstone above."""
    steel, white, dark, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.black), node.shape(p.blue)
    k = tall / 10.5
    # The base: a broad plinth, a tapered second tier, and a buttress on each long side.
    _cbox(steel, (0, .5, 0), (3.6, 1.0, 5.0), c=.22)
    _cbox(steel, (0, 1.45, 0), (3.0, .9, 4.2), c=.2, taper=(.78, .84), ends=False)
    _cbox(white, (0, 1.06, 0), (3.3, .14, 4.7), c=.2, ends=False)
    for s in (-1, 1):
        low, high = -.62, .62
        white.profile(((s * 1.2, 0), (s * 2.25, 0), (s * 2.25, .55), (s * 1.42, 2.2), (s * 1.0, 2.2)), low, high,
                      axis='z', bevel=.1)
        blue.plate(((s * 2.18, .75, -.09), (s * 2.18, .75, .09), (s * 1.55, 2.0, .09), (s * 1.55, 2.0, -.09)), .07)
        # Recessed panels beside each buttress, each with a line of light.
        for z in (-1.5, 1.5):
            dark.box((s * 1.80, .50, z), (.05, .56, 1.25))
            blue.box((s * 1.83, .50, z), (.04, .07, 1.0))
        # The short ends, which the approaching player sees first.
        dark.box((0, .50, s * 2.50), (2.5, .56, .05))
        blue.box((0, .50, s * 2.53), (2.1, .07, .04))
        white.profile(((-.75, 1.05), (.75, 1.05), (.48, 1.86), (-.48, 1.86)), *sorted((s * 1.90, s * 2.18)), axis='z',
                      bevel=.04)
        blue.box((0, 1.44, s * 2.19), (.5, .09, .04))
    # The prongs: two blades, upright on the inside and raked on the outside, a clear gap between them.
    tip = tall - 1.7
    y_knee, y_top = 3.55 * k, tall - 2.6
    stations = ((1.7, 1.78, .64, .98), (3.0 * k, 2.04, .58, .92), (y_knee, 1.64, .56, .76), (y_top, .98, .36, .44),
                (tip, .72, .30, .30))
    for s in (-1, 1):
        _prong(steel, stations, s)
        # White armour over the knee and a collar near the tip.
        _prong(white, ((2.15 * k, 1.84, 1.02, .98), (2.95 * k, 2.04, 1.00, .92), (3.35 * k, 1.74, .96, .80)), s,
               grow=.05)
        _prong(white, ((tall - 3.7, 1.14, .60, .54), (tall - 3.0, 1.04, .56, .48)), s, grow=.05)
        # Channels of light up the outer edge and up both flanks, where the player sees them coming.
        y0, y1 = 3.8 * k, tall - 3.9
        f = lambda y: 1.64 + (.98 - 1.64) * (y - y_knee) / (y_top - y_knee)
        blue.plate(((-.11, y0, s * (f(y0) + .03)), (.11, y0, s * (f(y0) + .03)), (.08, y1, s * (f(y1) + .03)),
                    (-.08, y1, s * (f(y1) + .03))), .06)
        g = lambda y: (.76 + (.44 - .76) * (y - y_knee) / (y_top - y_knee)) + .02
        zi = lambda y: .56 + (.36 - .56) * (y - y_knee) / (y_top - y_knee)
        zc = lambda y: s * (zi(y) + (f(y) - zi(y)) * .31)
        for side in (-1, 1):
            blue.plate(((side * g(y0), y0, zc(y0) - .08), (side * g(y0), y0, zc(y0) + .08),
                        (side * g(y1), y1, zc(y1) + .05), (side * g(y1), y1, zc(y1) - .05)), .05)
    # The beam between them, from the base to the capstone.
    blue.profile(((-.20, 2.25), (.20, 2.25), (.13, tall - .9), (-.13, tall - .9)), -.08, .08, axis='x')
    node.shape(p.pale).profile(((-.07, 2.4), (.07, 2.4), (.05, tall - 1.0), (-.05, tall - 1.0)), -.11, .11, axis='x')
    blue.box((0, 2.12, 0), (.9, .05, .9))
    # The capstone: an angular block that floats clear of the tips, notched where the beam meets it.
    top = tall
    steel.profile(((-1.30, top - .60), (-1.00, top - 1.05), (-.34, top - 1.05), (-.20, top - .84), (.20, top - .84),
                   (.34, top - 1.05), (1.00, top - 1.05), (1.30, top - .60), (.86, top - .04), (-.86, top - .04)),
                  -.52, .52, axis='x', bevel=.12)
    white.profile(((-1.12, top - .50), (1.12, top - .50), (.80, top), (-.80, top)), -.44, .44, axis='x', bevel=.08)
    blue.box((0, top - .58, 0), (1.10, .07, 2.3))
    for s in (-1, 1):
        blue.box((0, top - 1.07, s * .67), (.5, .04, .5))


def emitter_beam(node, p, top=BEAM_EMITTER_TOP):
    """The emitter's beam alone: a thin column of pale light from its tip to `top`."""
    node.shape(p.pale).tube(BEAM_EMITTER_TIP, (0, top, 0), .13, .10, sides=6)
    node.shape(p.blue).tube((0, BEAM_EMITTER_TIP[1] - .05, 0), (0, BEAM_EMITTER_TIP[1] + .9, 0), .24, .14, sides=6)


def beam_emitter(node, p, beam=True):
    """A five-metre obelisk that throws a beam of pale light five metres more. `beam=False` leaves the beam out
    (add it to a node of its own with `emitter_beam` to move it)."""
    steel, white, dark, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.black), node.shape(p.blue)
    _cbox(steel, (0, .32, 0), (2.6, .64, 2.6), c=.34, taper=(.84, .84))
    _cbox(white, (0, .70, 0), (2.0, .16, 2.0), c=.28, ends=False)
    # The shaft: two tapering blocks, square in plan with cut corners, and a white band where they meet.
    _cbox(steel, (0, 1.60, 0), (1.70, 1.76, 1.70), c=.20, taper=(.66, .66), ends=False)
    _cbox(white, (0, 2.56, 0), (1.26, .26, 1.26), c=.16, ends=False)
    _cbox(steel, (0, 3.36, 0), (1.04, 1.44, 1.04), c=.14, taper=(.72, .72), ends=False)
    _cbox(dark, (0, 4.10, 0), (.60, .30, .60), c=.10, ends=False)
    for i in range(4):
        turn = euler(y=90 * i)
        # On each face: a sunk panel low down, a line of light up the shaft, a tine at the tip.
        dark.box((0, 1.42, -.80), (.74, 1.0, .05), rot=turn, taper=(.7, 1), top_shift=(0, .165))
        blue.box((0, 1.42, -.83), (.14, .84, .05), rot=turn, top_shift=(0, .14))
        blue.box((0, 3.36, -.475), (.10, 1.1, .05), rot=turn, top_shift=(0, .11))
        blue.box((0, .32, -1.25), (1.2, .08, .05), rot=turn, top_shift=(0, .0))
        steel.profile(((-.56, 3.95), (-.30, 3.95), (-.15, 4.95), (-.26, 5.15), (-.60, 4.45)), -.21, .21, axis='x',
                      rot=turn, bevel=.05)
        white.profile(((-.62, 4.02), (-.52, 4.02), (-.56, 4.42), (-.64, 4.40)), -.15, .15, axis='x', rot=turn)
    if beam:
        emitter_beam(node, p)


# --------------------------------------------------------------------------
# 4. The arch
# --------------------------------------------------------------------------
def relic_arch(node, p, half=8.0, tall=9.5):
    """An arch across the path. Nothing stands inside |x| < half below y = tall - 2.5."""
    steel, white, dark, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.black), node.shape(p.blue)
    under = tall - 2.5
    for s in (-1, 1):
        # A leg: upright on the inside, raked on the outside, on a wider foot.
        low, high = -1.3, 1.3
        steel.profile(((s * (half + .08), 0), (s * (half + 4.3), 0), (s * (half + 4.3), .9), (s * (half + 3.8), 1.6),
                       (s * (half + 2.9), under + .2), (s * (half + .08), under + .2)), low, high, axis='z', bevel=.22)
        white.profile(((s * (half + .02), 0), (s * (half + 4.5), 0), (s * (half + 4.5), .7), (s * (half + 4.0), 1.2),
                       (s * (half + .02), 1.2)), -1.5, 1.5, axis='z', bevel=.15)
        for z in (-1.33, 1.33):
            lo, hi = sorted((z, z * 1.03))
            # A sunk panel up the face with a line of light in it, and bars of light across.
            dark.profile(((s * (half + .5), 1.75), (s * (half + 3.2), 1.75), (s * (half + 2.45), under - .9),
                          (s * (half + .5), under - .9)), lo, hi, axis='z')
            lo, hi = sorted((z * 1.02, z * 1.05))
            blue.profile(((s * (half + 1.2), 2.0), (s * (half + 1.56), 2.0), (s * (half + 1.46), under - 1.15),
                          (s * (half + 1.2), under - 1.15)), lo, hi, axis='z')
            for y in (2.6, 3.3, 4.0):
                blue.box((s * (half + 2.2), y, z * 1.035), (.7, .10, .04))
            white.profile(((s * (half + .25), under - .65), (s * (half + 2.80), under - .65),
                           (s * (half + 2.68), under - .1), (s * (half + .25), under - .1)), lo, hi, axis='z')
        # The face the player passes: the inside of the leg.
        dark.box((s * (half + .065), under * .5 + .4, 0), (.05, under - 2.4, 1.5))
        blue.box((s * (half + .045), under * .5 + .4, 0), (.05, under - 2.9, .14))
    # The lintel: thick, with a chevron underside and a raised crown over the keystone.
    wide = half + 3.9
    outline = [(-wide, under), (-half, under), (-2.4, under + .65), (2.4, under + .65), (half, under), (wide, under),
               (wide + .35, under + .9), (half + 1.0, tall - .75), (2.6, tall - .75), (1.7, tall), (-1.7, tall),
               (-2.6, tall - .75), (-half - 1.0, tall - .75), (-wide - .35, under + .9)]
    steel.profile(outline, -1.55, 1.55, axis='z', bevel=.25)
    white.profile(((-half - .6, tall - .80), (-2.8, tall - .80), (-2.8, tall - .62), (-half - .6, tall - .62)), -1.2,
                  1.2, axis='z')
    white.profile(((half + .6, tall - .80), (2.8, tall - .80), (2.8, tall - .62), (half + .6, tall - .62)), -1.2, 1.2,
                  axis='z')
    for z in (-1.56, 1.56):
        lo, hi = sorted((z, z * 1.04))
        white.profile(((-1.75, tall - .16), (1.75, tall - .16), (2.5, tall - .8), (1.5, under + .82),
                       (-1.5, under + .82), (-2.5, tall - .8)), lo, hi, axis='z')
        lo, hi = sorted((z * 1.03, z * 1.08))
        blue.profile(((-1.15, tall - .40), (1.15, tall - .40), (.62, under + 1.05), (-.62, under + 1.05)), lo, hi,
                     axis='z')
        for s in (-1, 1):
            blue.box((s * (half + 2.9) / 2 + s * 1.7, under + .95, z * 1.03), (half - .8, .10, .05))
            dark.profile(((s * 3.1, under + 1.25), (s * (half + .2), under + 1.25), (s * (half + .2), tall - 1.0),
                          (s * 3.3, tall - 1.0)), *sorted((z, z * 1.02)), axis='z')
    blue.box((0, under + .66, 0), (4.2, .05, 1.6))


# --------------------------------------------------------------------------
# 5. The terminal, the hologram of the ring and its dais
# --------------------------------------------------------------------------
def _glyph(shape, at, r, axis):
    """A builders' glyph: a broken circle round a bar and two dots."""
    part = Shape()
    for i in range(10):
        if i in (2, 7):
            continue
        _arc(part, axis, r * .82, r, 36 * i - 16, 36 * i + 16, -.015, .015)
    for a0 in (60, 240):
        _arc(part, axis, r * .42, r * .56, a0, a0 + 60, -.015, .015)
        _arc(part, axis, r * .42, r * .56, a0 + 60, a0 + 120, -.015, .015)
    _arc(part, axis, 0, r * .16, 0, 120, -.015, .015)
    _arc(part, axis, 0, r * .16, 120, 240, -.015, .015)
    _arc(part, axis, 0, r * .16, 240, 360, -.015, .015)
    shape.merge(part, at=at)


def terminal(node, p):
    """A control console, its slanted panel toward +x, with a glyph of gold light turning above it."""
    steel, white, dark, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.black), node.shape(p.blue)
    amber = node.shape(p.amber)
    _cbox(steel, (0, .11, 0), (1.3, .22, 1.5), c=.18, taper=(.86, .9))
    # The stem leans toward the user; the head is a wedge with the panel on its slope.
    steel.profile(((-.42, .2), (.30, .2), (.34, .78), (.02, .98), (-.34, .70)), -.34, .34, axis='z', bevel=.06)
    white.profile(((-.50, .30), (-.20, .30), (-.26, .82), (-.50, .92)), -.26, .26, axis='z', bevel=.04)
    steel.profile(((-.40, .86), (.42, .70), (.66, .84), (.60, .98), (-.10, 1.34), (-.42, 1.28)), -.62, .62, axis='z',
                  bevel=.07)
    for s in (-1, 1):
        white.profile(((-.30, .92), (.40, .78), (.60, .90), (-.08, 1.28), (-.34, 1.22)), *sorted((s * .60, s * .68)),
                      axis='z', bevel=.02)
        blue.box((.06, .30, s * .345), (.5, .05, .03))
    slope = euler(z=-27.2)
    dark.box((0, 0, 0), (.80, .04, 1.04), rot=slope, at=(.262, 1.166, 0))
    blue.box((0, .03, 0), (.66, .03, .90), rot=slope, at=(.262, 1.166, 0))
    node.shape(p.pale).box((.12, .055, 0), (.16, .02, .60), rot=slope, at=(.262, 1.166, 0))
    for z in (-.3, 0, .3):
        amber.box((-.14, .055, z), (.14, .02, .18), rot=slope, at=(.262, 1.166, 0))
    # The hologram: the same glyph in two planes, so it reads from the lane and from the side.
    _glyph(amber, (.05, 2.05, 0), .36, 'z')
    _glyph(amber, (.05, 2.05, 0), .36, 'x')
    amber.tube((.05, 1.42, 0), (.05, 1.56, 0), .05, .16, sides=6)


def holo_ring(node, p, radius=5.2, segments=24):
    """A hologram of the ring world standing across the lane: the player passes through it.

    A band in the x-y plane about the origin. Nothing of it comes nearer the centre than `radius`.
    """
    amber, pale = node.shape(p.amber), node.shape(p.pale)
    width, depth = HOLO_RING_BAND
    step = 360 / segments
    gap = step * .09
    inner = radius / cos(radians(step / 2 - gap))        # so each straight piece only touches the radius
    outer = inner + width
    line = .09
    for i in range(segments):
        a0, a1 = i * step + gap, (i + 1) * step - gap
        if i % 2 == 0:
            # A solid piece of the band: a patch of the ring's land, with bright rims on its inner face.
            _arc(amber, 'z', inner + .01, outer, a0, a1, -depth / 2 + .12, depth / 2 - .12)
            for z in (-1, 1):
                lo, hi = sorted((z * (depth / 2 - line), z * depth / 2))
                _arc(pale, 'z', inner, inner + line, a0, a1, lo, hi, caps=False)
        else:
            # An open piece: only its four edges, drawn in light.
            for z in (-1, 1):
                lo, hi = sorted((z * (depth / 2 - line), z * depth / 2))
                _arc(pale, 'z', inner, inner + line, a0, a1, lo, hi, caps=False)
                _arc(amber, 'z', outer - line, outer, a0, a1, lo, hi, caps=False)
    # Marker glyphs in orbit outside the band, each with a tick that points at the ring.
    for a, r in ((38, 1.25), (112, 1.0), (205, 1.3), (318, 1.05)):
        at = ((outer + r) * cos(radians(a)), (outer + r) * sin(radians(a)), 0)
        amber.hull([[(at[0] + dx * w, at[1] + dy, dz * w) for dx, dz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    for dy, w in ((-.36, .02), (0, .26), (.36, .02))])
        _arc(pale, 'z', outer + .12, outer + r - .44, a - .6, a + .6, -.04, .04, caps=False)
        _arc(pale, 'z', outer + r + .50, outer + r + .58, a - 5, a + 5, -.22, .22, caps=False)


def holo_dais(node, p, radius=6.5):
    """The floor under the hologram: a round platform, top at y = 0, with rings of light and eight pedestals."""
    steel, white, dark, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.black), node.shape(p.blue)
    amber = node.shape(p.amber)
    sides = 20
    steel.lathe((0, -.4, 0), (0, 0, 0), ((0, radius - .30), (.45, radius), (.85, radius), (1, radius - .12)),
                sides=sides)
    step = 360 / sides
    half = step / 2
    k = radius / 6.5
    for i in range(sides):
        a0, a1 = i * step + half, (i + 1) * step + half
        _flat_arc(amber, 1.05 * k, 1.25 * k, a0, a1, .012)
        _flat_arc(blue, 2.55 * k, 2.72 * k, a0, a1, .012)
        _flat_arc(amber, 4.15 * k, 4.30 * k, a0, a1, .012)
        _flat_arc(blue, radius - .62, radius - .40, a0, a1, .012)
        if i % 5 != 0:
            _flat_arc(white, 2.95 * k, 3.95 * k, a0 + (1.2 if i % 5 == 1 else 0), a1 - (1.2 if i % 5 == 4 else 0), .008)
            _flat_arc(dark, 4.5 * k, radius - .8, a0 + 3, a1 - 3, .008)
        else:
            _flat_arc(blue, 2.72 * k, 4.15 * k, a0 + 7, a1 - 7, .010)
    for i in range(6):
        _flat_arc(amber, 0, .5 * k, i * 60, i * 60 + 60, .012)
        _flat_arc(dark, 1.4 * k, 2.4 * k, i * 60 + 4, i * 60 + 56, .008)
    # Eight pedestals at the rim, clear of the lane (all outside |x| = 4.5).
    r = radius - .5
    for side in (-1, 1):
        for a in (-37, -12.5, 12.5, 37):
            x, z = side * r * cos(radians(a)), r * sin(radians(a))
            _cbox(steel, (x, .42, z), (.56, .84, .56), c=.12, taper=(.72, .72), ends=False)
            white.box((x, .80, z), (.48, .10, .48))
            blue.box((x, .875, z), (.26, .05, .26))


# --------------------------------------------------------------------------
# 6. The floating pad
# --------------------------------------------------------------------------
def float_pad(node, p):
    """A hovering platform 1.6 x 1.1 m. The deck's top is y = 0; everything else hangs below it."""
    steel, white, dark, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.black), node.shape(p.blue)
    wide, deep = FLOAT_PAD_SIZE
    _cbox(white, (0, -.035, 0), (wide - .14, .07, deep - .14), c=.14, ends=False)
    _cbox(steel, (0, -.10, 0), (wide, .12, deep), c=.18, ends=False)
    # A line of light under the lip, all the way round.
    _cbox(blue, (0, -.18, 0), (wide - .10, .05, deep - .10), c=.16, ends=False)
    # The keel: an angular wedge narrowing to a lit sole.
    ring = lambda y, a, b, c: [(-a + c, y, -b), (a - c, y, -b), (a, y, -b + c), (a, y, b - c), (a - c, y, b),
                               (-a + c, y, b), (-a, y, b - c), (-a, y, -b + c)]
    steel.hull([ring(-.19, .66, .42, .14), ring(-.34, .56, .34, .12), ring(-.58, .26, .15, .05)])
    blue.hull([ring(-.56, .30, .18, .06), ring(-.64, .22, .12, .04)])
    for s in (-1, 1):
        # Fins fore and aft and a white shoe at each end, so it has a shape from the side as well.
        white.profile(((s * .40, -.20), (s * .78, -.20), (s * .70, -.34), (s * .46, -.50)), -.20, .20, axis='z',
                      bevel=.03)
        dark.profile(((-.50, -.22), (.50, -.22), (.26, -.44), (-.26, -.44)), *sorted((s * .36, s * .44)), axis='z')
        blue.box((0, -.30, s * .445), (.46, .04, .02))


# --------------------------------------------------------------------------
# 7. The land
# --------------------------------------------------------------------------
def _wall(node, rows, seed, top, cols=7, flute=.55, jitter=.26, limit=None, top_range=(9.0, 10.5)):
    """A length of cliff, z -4..4, its face toward +x and its back at x = -4.

    `rows` are (y, x, material of the strip from this row up to the next), from the foot up. The columns are
    pushed in and out so the face is fluted, and every point is nudged so no two facets are parallel.
    """
    rnd = Random(seed)
    zs = [-4 + 8 * i / (cols - 1) + (rnd.uniform(-.38, .38) if 0 < i < cols - 1 else 0) for i in range(cols)]
    flutes = [rnd.uniform(-flute, flute) for _ in zs]
    flutes[0] = flutes[-1] = 0
    grid = []
    reach = [rows[0][1]] * cols
    for r, (y, x, _) in enumerate(rows):
        line = []
        step = x - rows[r - 1][1] if r else 0
        for c, z in enumerate(zs):
            # A ledge is deeper in some places than others, and pinches out here and there.
            reach[c] += step * (rnd.uniform(.25, 1.5) if abs(step) > .5 and 0 < c < cols - 1 else 1)
            xx = max(reach[c] + flutes[c] * (.5 + .5 * r / len(rows)) + rnd.uniform(-jitter, jitter), -3.5)
            yy = y + (rnd.uniform(-.07, .07) if 0 < r < len(rows) - 1 else 0)
            if r == len(rows) - 1:
                yy = min(max(y + rnd.uniform(-.55, .55), top_range[0]), top_range[1])
            xx = min(xx, .8)
            if limit:
                xx = min(xx, limit(yy, z))
            line.append((xx, yy, z))
        grid.append(line)
    for r in range(len(rows) - 1):
        shape = node.shape(rows[r][2])
        for c in range(cols - 1):
            a, b, c2, d = grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]
            if (r + c) % 2:
                shape.triangles.extend(((a, d, c2), (a, c2, b)))
            else:
                shape.triangles.extend(((a, d, b), (d, c2, b)))
        rock = node.shape(rows[r][2])
        a, d = grid[r][0], grid[r + 1][0]
        rock.triangles.extend(((a, (-4, a[1], -4), (-4, d[1], -4)), (a, (-4, d[1], -4), d)))
        a, d = grid[r][-1], grid[r + 1][-1]
        rock.triangles.extend(((a, (-4, d[1], 4), (-4, a[1], 4)), (a, d, (-4, d[1], 4))))
    cap = node.shape(top)
    for c in range(cols - 1):
        a, b = grid[-1][c], grid[-1][c + 1]
        cap.triangles.extend(((a, (-4, a[1] - .2, a[2]), (-4, b[1] - .2, b[2])), (a, (-4, b[1] - .2, b[2]), b)))
    return grid


def cliff(node, p, variant=0):
    """Eight metres of canyon wall: pale rock in beds, dark strata between them, ledges. Face on +x."""
    b, s = p.bone, p.steel
    if variant == 0:
        rows = ((0, .70, b), (1.7, .45, s), (2.1, .42, b), (2.3, -.55, b), (4.7, -.80, s), (5.2, -.84, b),
                (5.4, -1.65, b), (7.5, -1.9, s), (7.9, -1.95, b), (9.8, -2.5, b))
        _wall(node, rows, 11, b)
        _rock(node.shape(b), (.1, 0, -2.6), (1.5, 1.2, 1.8), 5)
        _rock(node.shape(s), (-.1, 2.15, 2.4), (.9, .6, 1.2), 9)
    elif variant == 1:
        rows = ((0, .62, b), (1.0, .72, s), (1.4, .70, b), (3.6, .25, b), (3.8, -.85, b), (5.9, -1.05, s),
                (6.4, -.82, b), (8.2, -1.2, b), (8.4, -2.25, b), (10.0, -2.7, b))
        _wall(node, rows, 23, b, flute=.65)
        _rock(node.shape(b), (-.3, 3.7, -1.4), (1.1, .8, 1.5), 3)
        _rock(node.shape(s), (.2, 0, 3.0), (1.1, .8, 1.3), 17)
    else:
        front = lambda y: .8 if y < 1.0 else .8 - (y - 1.0) * .16 if y < 6.0 else 6.0 - y
        limit = lambda y, z: front(y) - .35 if abs(z) < 1.5 and y < 7.2 else 9
        rows = ((0, .45, b), (2.4, .0, s), (2.9, -.08, b), (3.1, -1.0, b), (6.0, -1.4, s), (6.5, -1.45, b),
                (7.6, -1.7, b), (7.8, -2.6, b), (9.5, -3.0, b))
        _wall(node, rows, 31, b, limit=limit)
        # The builders' buttress, set into the rock, with a line of light down its front.
        steel, white, blue = node.shape(p.steel), node.shape(p.white), node.shape(p.blue)
        steel.profile(((-2.2, 0), (.8, 0), (.8, 1.0), (.0, 6.0), (-1.0, 7.3), (-2.2, 7.3)), -1.0, 1.0, axis='z',
                      bevel=.16)
        white.profile(((-.2, 0), (.88, 0), (.88, .8), (.60, 1.3), (-.2, 1.3)), -1.15, 1.15, axis='z')
        white.profile(((-.9, 5.6), (.16, 5.6), (-.74, 7.42), (-1.6, 7.42)), -.80, .80, axis='z')
        blue.plate(((.80, 1.45, -.12), (.80, 1.45, .12), (.14, 5.5, .10), (.14, 5.5, -.10)), .10)
        blue.box((.89, .62, 0), (.04, .09, 1.7))


def ice_crag(node, p, variant=0):
    """Eight metres of snowbound canyon wall: dark rock, snow on every ledge and along the top. Face on +x."""
    k, w = p.steel, p.white
    if variant == 0:
        rows = ((0, .78, w), (.7, .25, k), (3.0, -.05, k), (3.15, -.12, w), (3.5, -1.15, k), (6.0, -1.35, w),
                (6.35, -2.2, k), (8.5, -2.45, w), (9.6, -3.1, w))
        _wall(node, rows, 51, w, flute=.6)
        _rock(node.shape(w), (-.55, 3.3, 1.8), (1.2, .5, 2.6), 4, levels=(1, .9, .55, .2))
        _rock(node.shape(k), (.2, 0, -2.8), (1.2, 1.0, 1.4), 8)
    else:
        rows = ((0, .75, w), (.5, .40, k), (2.2, .50, k), (4.4, .05, w), (4.75, -1.1, k), (7.2, -1.0, k),
                (7.4, -1.1, w), (7.75, -2.0, k), (9.2, -2.2, w), (10.1, -2.9, w))
        _wall(node, rows, 67, w, flute=.55)
        _rock(node.shape(w), (-.5, 4.6, -1.6), (1.3, .5, 2.8), 6, levels=(1, .9, .55, .2))
        _rock(node.shape(w), (.3, 0, 2.6), (1.4, .7, 2.0), 12, levels=(1, .85, .5, .2))


def boulder(node, p, variant=0):
    """A faceted rock on the ground: 0 about 1.2 m, 1 a 2 m slab with a companion, 2 a 3 m crag."""
    bone, steel = node.shape(p.bone), node.shape(p.steel)
    if variant == 0:
        _rock(bone, (0, 0, 0), (1.3, .95, 1.1), 2, lean=(.12, -.08))
        _rock(steel, (.55, 0, .35), (.6, .4, .5), 3, sides=5, levels=(1, .8, .3))
    elif variant == 1:
        _rock(bone, (0, 0, 0), (2.2, 1.3, 1.7), 7, sides=7, lean=(-.3, .2), levels=(1, 1.0, .78, .40))
        _rock(steel, (0, 0, 0), (2.5, .5, 2.0), 8, sides=7, levels=(1, .95, .7))
        _rock(bone, (1.15, 0, -.6), (.9, .6, .8), 9, sides=5, levels=(1, .8, .3))
    else:
        _rock(bone, (0, 0, 0), (2.6, 3.0, 2.2), 13, sides=7, lean=(.5, .3), levels=(1, .92, .80, .58, .22),
              squat=.9)
        _rock(steel, (.1, 0, 0), (2.9, .9, 2.5), 14, sides=7, levels=(1, .92, .7))
        _rock(bone, (-1.3, 0, .7), (1.3, 1.2, 1.1), 15, sides=6, lean=(-.15, .1))


def sea_rock(node, p):
    """A dark stack standing in the sea, the water line at y = 0, with white water round its foot."""
    steel, dark, white = node.shape(p.steel), node.shape(p.black), node.shape(p.white)
    _rock(dark, (0, -.4, 0), (3.6, 1.9, 3.0), 21, sides=7, levels=(1, .95, .8))
    _rock(steel, (.1, .3, 0), (2.8, 5.0, 2.3), 22, sides=7, lean=(.5, -.3), levels=(1, .95, .78, .66, .50, .18),
          squat=.9)
    _rock(steel, (-1.5, -.3, .9), (1.4, 2.6, 1.2), 23, sides=6, lean=(-.2, .1), levels=(1, .9, .6, .2))
    rnd = Random(5)
    foam = [(2.15 * rnd.uniform(.85, 1.15) * cos(radians(a)), .06, 1.85 * rnd.uniform(.85, 1.15) * sin(radians(a)))
            for a in range(0, 360, 40)]
    for i in range(len(foam)):
        a, b2 = foam[i], foam[(i + 1) % len(foam)]
        white.polygon((a, b2, (b2[0] * .72, .06, b2[2] * .72), (a[0] * .72, .06, a[2] * .72)), (0, 1, 0))


def pine(node, p, tall=8.0):
    """A tall, narrow conifer: a bare lower trunk and layered skirts of branches that droop at their tips."""
    green, trunk = node.shape(p.green), node.shape(p.black)
    rnd = Random(int(tall * 10))
    trunk.tube((0, -.1, 0), (0, tall * .62, 0), .17, .08, sides=5)
    tiers = 6
    base, crown = tall * .24, tall
    for t in range(tiers):
        f = t / (tiers - 1)
        y0 = base + (crown - base) * (f ** 1.1) * .82
        height = (crown - base) * (.30 - .10 * f)
        r = tall * (.165 - .115 * f) * rnd.uniform(.9, 1.1)
        ox, oz = rnd.uniform(-.08, .08), rnd.uniform(-.08, .08)
        turn, sides = rnd.uniform(0, 60), 6
        skirt = []
        for i in range(sides):
            a = radians(turn + 360 * i / sides)
            rr = r * (1.0 if i % 2 else .74) * rnd.uniform(.9, 1.1)
            skirt.append((ox + rr * cos(a), y0 - (r * .30 if i % 2 else 0), oz + rr * sin(a)))
        apex = (ox * .5, min(y0 + height, tall) if t < tiers - 1 else tall, oz * .5)
        under = (ox, y0 + r * .16, oz)
        for i in range(sides):
            a, b2 = skirt[i], skirt[(i + 1) % sides]
            green.triangles.extend(((a, apex, b2), (a, b2, under)))


def shrub(node, p):
    """A tuft of coarse grass with a low bush in it, under 0.8 m."""
    green = node.shape(p.green)
    rnd = Random(3)
    _rock(green, (0, 0, 0), (.9, .42, .8), 6, sides=6, levels=(1, .85, .4))
    for i in range(7):
        a = radians(i * 51 + rnd.uniform(-10, 10))
        r, h = rnd.uniform(.18, .46), rnd.uniform(.50, .76)
        x, z = r * cos(a), r * sin(a)
        tip = (x * 1.9, h, z * 1.9)
        w = .09
        base = [(x - w * sin(a), 0, z + w * cos(a)), (x + w * cos(a), 0, z + w * sin(a)),
                (x + w * sin(a), 0, z - w * cos(a)), (x - w * cos(a) * .6, 0, z - w * sin(a) * .6)]
        for j in range(4):
            green.polygon((base[j], base[(j + 1) % 4], tip), (base[j][0] + base[(j + 1) % 4][0] - 2 * x, .2,
                                                               base[j][2] + base[(j + 1) % 4][2] - 2 * z))


def snow_drift(node, p, variant=0):
    """A low bank of snow lying along the lane: 0 is 3.4 m long, 1 is 5 m with a second hump. Under 1.2 m."""
    white = node.shape(p.white)
    rnd = Random(40 + variant)
    spans = ((-1.7, 0, .0), (-1.1, .55, .9), (-.2, .90, 1.25), (.7, .70, 1.05), (1.7, 0, .0)) if variant == 0 else \
        ((-2.5, 0, .0), (-1.8, .60, 1.0), (-.9, 1.05, 1.45), (.0, .62, 1.1), (.9, .88, 1.3), (1.8, .5, .9), (2.5, 0, 0))
    rings = []
    for z, h, w in spans:
        w, h = max(w, .12), max(h, .03)
        lean = rnd.uniform(-.15, .15)
        rings.append([(-w + lean, -.05, z), (-w * .66 + lean, h * .62, z + rnd.uniform(-.1, .1)),
                      (lean * 2 + rnd.uniform(-.1, .1), h, z), (w * .7 + lean, h * .55, z + rnd.uniform(-.1, .1)),
                      (w + lean, -.05, z)])
    white.hull(rings)


# --------------------------------------------------------------------------
# Views for tools/model_view.py
# --------------------------------------------------------------------------
def _view(name, build, *args, **kwargs):
    node = Node(name)
    build(node, Palette(True), *args, **kwargs)
    return node


def view_sentinel(): return _view('ViewSentinel', sentinel)
def view_sentinel_wreck(): return _view('ViewSentinelWreck', sentinel_wreck)
def view_monitor(): return _view('ViewMonitor', monitor)
def view_spire(): return _view('ViewSpire', spire)
def view_beam_emitter(): return _view('ViewBeamEmitter', beam_emitter)
def view_relic_arch(): return _view('ViewRelicArch', relic_arch)
def view_terminal(): return _view('ViewTerminal', terminal)
def view_holo_ring(): return _view('ViewHoloRing', holo_ring)
def view_holo_dais(): return _view('ViewHoloDais', holo_dais)
def view_float_pad(): return _view('ViewFloatPad', float_pad)
def view_cliff(): return _view('ViewCliff0', cliff, 0)
def view_cliff_1(): return _view('ViewCliff1', cliff, 1)
def view_cliff_2(): return _view('ViewCliff2', cliff, 2)
def view_boulder(): return _view('ViewBoulder0', boulder, 0)
def view_boulder_1(): return _view('ViewBoulder1', boulder, 1)
def view_boulder_2(): return _view('ViewBoulder2', boulder, 2)
def view_sea_rock(): return _view('ViewSeaRock', sea_rock)
def view_pine(): return _view('ViewPine', pine)
def view_shrub(): return _view('ViewShrub', shrub)
def view_snow_drift(): return _view('ViewSnowDrift0', snow_drift, 0)
def view_snow_drift_1(): return _view('ViewSnowDrift1', snow_drift, 1)
def view_ice_crag(): return _view('ViewIceCrag0', ice_crag, 0)
def view_ice_crag_1(): return _view('ViewIceCrag1', ice_crag, 1)
