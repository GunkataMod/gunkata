"""The invaders' machines for Ring Assault: a four-legged walker, a flyer, a troop carrier, a hover tank,
a plasma turret and landing-zone dressing.

Every builder ADDS shapes to the node it is given and returns nothing, so the stage can hang a model on a node it
animates. Vehicles face +z; metres; y up. Materials come only from a `Palette` (`halo_palette.py`): `p.cov` is the
hull (the act's main colour, purple where the invaders fly), `p.navy` the dark second plates, `p.steel` mechanisms,
`p.glow` plasma. The `view_*` functions at the foot are for `tools/model_view.py`.
"""
from math import copysign, cos, pi, radians, sin

from ..modelkit import Node, Shape, _cross, _dot, _sub, _unit, euler
from .halo_palette import Palette

# -- attachment points ------------------------------------------------------------------------------------------
WALKER_HIP_Y = 7.5                      # height of the hip joints above the ground the walker stands on
WALKER_FOOT_OUT = 5.4                   # foot centre, sideways from its hip
WALKER_FOOT_FORE = 3.0                  # foot centre, toward the leg's end of the body from its hip
WALKER_HIPS = {(side, fore): (side * 3.4, WALKER_HIP_Y, fore * 4.4) for side in (1, -1) for fore in (1, -1)}
WALKER_BELLY_Y = 6.5
WALKER_CANNON = (0.0, 7.1, 8.2)        # mouth of the main cannon under the head
WALKER_DECK_GUN = (0.0, 9.5, -5.7)     # foot of the anti-air turret on the rear deck

CARRIER_DOOR_HINGE = {side: (side * 3.3, 0.35, -2.0) for side in (1, -1)}
CARRIER_TURRET = (0.0, 0.75, -3.4)

MORTAR_MOUTH = (0.0, 3.55, -0.8)
TURRET_PIVOT = (0.0, 1.75, 0.0)


# -- helpers ----------------------------------------------------------------------------------------------------
def _loft(shape, stations, n=12, power=2.0, axis='z', phase=.5, rot=None, at=(0, 0, 0), caps=True):
    """Skin rounded cross-sections along an axis.

    A station is (w, ru, v_up, v_down, cv=0, cu=0): position along the axis, half width, the heights above and
    below the section's centre, and that centre. For axis 'z' u is x and v is y; for 'x' u is z and v is y; for
    'y' u is x and v is z. `power` 2 is an ellipse, higher is boxier.
    """
    rings = []
    e = 2.0 / power
    for station in stations:
        w, ru, up, down = station[:4]
        cv = station[4] if len(station) > 4 else 0.0
        cu = station[5] if len(station) > 5 else 0.0
        ring = []
        for i in range(n):
            t = 2 * pi * (i + phase) / n
            c, s = cos(t), sin(t)
            u = cu + ru * copysign(abs(c) ** e, c)
            v = cv + (up if s >= 0 else down) * copysign(abs(s) ** e, s)
            ring.append({'z': (u, v, w), 'x': (w, v, u), 'y': (u, w, v)}[axis])
        rings.append(ring)
    shape.hull(rings, rot=rot, at=at, caps=caps)


def _beam(shape, a, b, size_a, size_b=None, side=(0, 0, 1), chamfer=.24):
    """A chamfered (eight-sided) beam from a to b. Sizes are (width along `side`, depth across it)."""
    size_b = size_b or size_a
    axis = _unit(_sub(b, a))
    lean = _dot(side, axis)
    u = _unit(tuple(side[k] - axis[k] * lean for k in range(3)))
    v = _cross(axis, u)
    rings = []
    for point, (w, d) in ((a, size_a), (b, size_b)):
        hw, hd = w / 2, d / 2
        c = chamfer * min(w, d)
        flat = ((hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)) if not chamfer else ((hw, hd - c), (hw - c, hd), (-hw + c, hd), (-hw, hd - c), (-hw, -hd + c), (-hw + c, -hd), (hw - c, -hd),
                (hw, -hd + c))
        rings.append([tuple(point[k] + u[k] * x + v[k] * y for k in range(3)) for x, y in flat])
    shape.hull(rings)


def _emit(node, source, sx=1, sz=1, at=(0, 0, 0)):
    """Copy a scratch node's shapes into `node`, reflected in x and/or z."""
    flip = sx * sz < 0
    for material, shape in source.shapes.items():
        out = node.shape(material)
        for tri in shape.triangles:
            points = [(p[0] * sx + at[0], p[1] + at[1], p[2] * sz + at[2]) for p in tri]
            out.triangles.append(tuple(points[::-1] if flip else points))


def _both(node, build):
    """Run `build(scratch)` once and add it on both sides of x = 0."""
    scratch = Node('scratch')
    build(scratch)
    _emit(node, scratch, 1)
    _emit(node, scratch, -1)


def _wing(shape, sections):
    """Skin airfoil sections. A section is (x, y, z_centre, chord, thickness, nx, ny): (nx, ny) is its 'up'."""
    rings = []
    for x, y, zc, chord, thick, nx, ny in sections:
        h = thick / 2
        rings.append([(x, y, zc + chord * .5),
                      (x + nx * h, y + ny * h, zc + chord * .22), (x + nx * h, y + ny * h, zc - chord * .28),
                      (x, y, zc - chord * .5),
                      (x - nx * h, y - ny * h, zc - chord * .28), (x - nx * h, y - ny * h, zc + chord * .22)])
    shape.hull(rings)


def _arc_wall(shape, radius, half_angle, low, heights, thickness, centre=(0, 0, 0), facing=1):
    """A curved wall of flat panels about a vertical axis, bulging toward `facing` * z. `heights` are the top
    edge at each of the panel joints (one more than there are panels)."""
    count = len(heights) - 1
    joints = []
    for i in range(count + 1):
        a = radians(-half_angle + 2 * half_angle * i / count)
        joints.append((centre[0] + radius * sin(a), centre[2] + facing * radius * cos(a)))
    for i in range(count):
        (x0, z0), (x1, z1) = joints[i], joints[i + 1]
        shape.plate([(x0, centre[1] + low, z0), (x1, centre[1] + low, z1),
                     (x1, centre[1] + heights[i + 1], z1), (x0, centre[1] + heights[i], z0)], thickness)


# -- 1. the walker ----------------------------------------------------------------------------------------------
def walker_body(node, p):
    """The walker's carapace. Origin on the ground under its centre; belly at y = 6.5; head toward +z."""
    cov, navy, steel, black, glow = (node.shape(m) for m in (p.cov, p.navy, p.steel, p.black, p.glow))
    blue = node.shape(p.blue)

    # The tub: the dark lower hull the legs are socketed into. Its flat belly is what the player walks under.
    _loft(steel, [(-7.6, 1.8, .5, .6, 7.6), (-6.4, 3.2, .8, 1.0, 7.5), (-2.0, 4.1, .9, 1.0, 7.5), (2.0, 4.1, .9, 1.0, 7.5),
                  (5.6, 2.9, .8, .9, 7.5), (6.6, 1.8, .6, .6, 7.5)], n=10, power=3.2)

    # Overlapping carapace plates, rear to front. The middle plate is the hump and rides over its neighbours.
    base = 7.9
    plates = (
        [(-8.0, 2.2, .7, .3, base), (-7.2, 3.4, 1.25, .4, base), (-5.6, 4.25, 1.6, .45, base), (-3.6, 4.6, 1.8, .45, base)],
        [(-4.3, 4.75, 3.0, .5, base), (-1.9, 5.0, 3.25, .55, base), (.9, 4.9, 3.0, .5, base)],
        [(.3, 4.7, 2.5, .5, base), (2.4, 4.4, 2.2, .5, base), (4.4, 3.8, 1.75, .45, base)],
        [(3.9, 3.6, 1.5, .45, base), (5.3, 3.1, 1.2, .4, base), (6.4, 2.6, .95, .4, base)],
    )
    for stations in plates:
        _loft(cov, stations, n=12, power=3.0)
    # Glowing seams in the steps between plates.
    for z0, z1, rx, up in ((-4.44, -4.26, 4.62, 1.92), (.86, 1.04, 4.78, 2.68), (4.36, 4.54, 3.62, 1.58), (6.36, 6.52, 2.5, .82)):
        _loft(glow, [(z0, rx, up, .3, base), (z1, rx, up, .3, base)], n=12, power=3.0)
    # Dark rim round the hump's lower edge, and a dorsal ridge of dark plates down the spine.
    _loft(navy, [(-4.2, 4.84, .5, .62, base), (-1.9, 5.08, .5, .66, base), (.8, 4.98, .5, .62, base)], n=12, power=3.0, caps=False)
    _loft(navy, [(-4.0, .9, .2, .2, 10.75), (-1.9, 1.25, .22, .2, 10.92), (.6, .9, .2, .2, 10.72)], n=6)
    _loft(navy, [(.7, .8, .22, .2, 10.25), (2.4, 1.0, .25, .2, 9.98), (4.1, .7, .2, .2, 9.55)], n=6)

    # The head: lowered, with a brow plate and the main cannon slung under it.
    _loft(cov, [(5.9, 2.6, .85, .5, 7.9), (7.2, 2.4, .7, .45, 7.85), (8.0, 1.9, .5, .4, 7.8), (8.4, 1.1, .28, .25, 7.75)],
          n=12, power=3.0)
    _loft(navy, [(6.5, 1.6, .3, .2, 8.62), (7.5, 1.45, .25, .2, 8.42), (8.25, .9, .2, .15, 8.02)], n=6)
    for x in (-1.25, 1.25):
        blue.box((0, 0, 0), (.75, .18, .2), rot=euler(y=copysign(30, x)), at=(x, 7.95, 8.1))
    cx, cy, cz = WALKER_CANNON
    steel.lathe((0, cy, 5.6), (0, cy, cz), [(0, .6), (.2, .86), (.85, .86), (1, .74)], sides=8)
    black.lathe((0, cy, cz - .05), (0, cy, cz + .04), [(0, .68), (1, .68)], sides=8)
    glow.lathe((0, cy, cz), (0, cy, cz + .12), [(0, .52), (1, .34)], sides=8)

    def side_parts(s):
        scov, snavy, ssteel, sglow = (s.shape(m) for m in (p.cov, p.navy, p.steel, p.glow))
        # Jaw plate beside the cannon.
        snavy.profile([(5.7, 7.7), (7.9, 7.7), (8.9, 6.9), (7.9, 6.3), (6.0, 6.4)], 1.0, 1.55, axis='x')
        # Flank vents on the tub, between the hips.
        for z in (-2.25, -.75, .75, 2.25):
            sglow.box((3.98, 6.98, z), (.3, .34, .9))
        # Skirt armour hanging from the carapace over the flank.
        snavy.plate([(4.86, 8.2, -3.4), (4.95, 8.2, 3.4), (4.5, 7.3, 2.9), (4.45, 7.3, -2.9)], .22)
        # Socket collars round the hips.
        for fore in (1, -1):
            _loft(scov, [(2.6, 1.75, 1.6, 1.3, 7.5, fore * 4.4), (3.5, 1.6, 1.45, 1.25, 7.5, fore * 4.4)], n=8, axis='x')
        # Belly: a rib and a long light strip.
        sglow.box((2.3, 6.47, 0), (.16, .1, 9.0))
        snavy.box((3.0, 6.48, 0), (.5, .16, 10.4))

    _both(node, side_parts)

    # The underside: dark ribs and a lit core.
    for z in (-4.6, -2.4, 2.4, 4.6):
        navy.box((0, 6.46, z), (6.0, .18, .5))
    black.lathe((0, 6.56, 0), (0, 6.36, 0), [(0, 2.0), (1, 1.8)], sides=8)
    steel.lathe((0, 6.5, 0), (0, 6.24, 0), [(0, 1.5), (1, 1.2)], sides=8)
    glow.lathe((0, 6.3, 0), (0, 6.21, 0), [(0, 1.0), (1, .8)], sides=8)

    glow.box((0, 8.25, -7.86), (2.6, .3, .5), taper=(.8, 1))
    # Rear deck: the anti-air turret.
    gx, gy, gz = WALKER_DECK_GUN
    steel.lathe((0, gy - .3, gz), (0, gy + .3, gz), [(0, 1.2), (.6, 1.1), (1, .8)], sides=8)
    navy.dome((0, gy + .3, gz), (.85, .8, .85), sides=8, bands=2, sweep=90)
    for x in (-.45, .45):
        steel.tube((x, gy + .5, gz - .2), (x, gy + 1.45, gz - 1.7), .2, .15, sides=6)
        glow.tube((x, gy + 1.42, gz - 1.65), (x, gy + 1.57, gz - 1.9), .17, .1, sides=6)


def walker_leg(node, p, side, fore):
    """One leg of the walker with its hip at the node's origin. side: +1 right, -1 left; fore: +1 front, -1 rear."""
    s = Node('scratch')
    cov, navy, steel, glow = (s.shape(m) for m in (p.cov, p.navy, p.steel, p.glow))
    knee = (4.1, 2.2, .45)
    foot = (WALKER_FOOT_OUT, -WALKER_HIP_Y, WALKER_FOOT_FORE)

    # Shoulder: a ball housing that hides the joint as the leg swings.
    navy.dome((0, 0, 0), (1.4, 1.25, 1.4), sides=8, bands=3)

    # Upper leg: out and up to the knee.
    kx, ky, kz = knee
    _beam(cov, (.5, .2, .15), (kx - .2, ky - .1, kz - .08), (2.1, 1.8), (1.9, 1.7))
    _beam(navy, (1.3, 1.1, .5), (kx - .9, ky + .4, kz - .3), (1.5, 1.3), (1.4, 1.2), chamfer=0)
    for z in (-1.0, 1.0):
        _beam(glow, (1.2, .62, .45 + z * 1.02), (kx - 1.1, ky - .62, kz - .4 + z * .95), (.1, .22), chamfer=0)

    # Knee housing: a big faceted block with a shield plate on its outside face.
    _loft(cov, [(kx - 1.0, 1.15, 1.3, 1.2, ky, kz), (kx - .2, 1.5, 1.75, 1.6, ky, kz), (kx + .65, 1.45, 1.7, 1.6, ky, kz),
                (kx + 1.2, 1.0, 1.1, 1.1, ky, kz)], n=8, axis='x')
    _loft(glow, [(kx - .32, 1.56, 1.81, 1.66, ky, kz), (kx - .16, 1.56, 1.81, 1.66, ky, kz)], n=8, axis='x')
    _loft(navy, [(kx + .55, 1.4, 2.1, 1.55, ky + .1, kz), (kx + 1.45, .95, 1.35, 1.0, ky + .1, kz)], n=8, axis='x')

    # Lower leg: thick, leaning out a little, down to the ankle.
    top, ankle = (kx + .3, ky - .9, kz + .05), (foot[0] - .1, foot[1] + 1.25, foot[2] - .05)
    _beam(cov, top, ankle, (2.5, 1.9), (1.9, 1.5))
    lean = _unit(_sub(ankle, top))
    for start, length, size_a, size_b in ((1.0, 3.9, (1.9, .9), (1.7, .9)), (5.3, 3.3, (1.6, .8), (1.4, .8))):
        a = tuple(top[k] + lean[k] * start + (.68 if k == 0 else 0) for k in range(3))
        b = tuple(top[k] + lean[k] * (start + length) + (.6 if k == 0 else 0) for k in range(3))
        _beam(navy, a, b, size_a, size_b, chamfer=.2)
    a = tuple(top[k] + lean[k] * 1.3 + (1.1 if k == 0 else 0) for k in range(3))
    b = tuple(top[k] + lean[k] * 8.3 + (.98 if k == 0 else 0) for k in range(3))
    _beam(glow, a, b, (.18, .2), chamfer=0)

    # Ankle and the clawed foot: a sole pad, three splayed claws and a heel block.
    fx, fy, fz = foot
    steel.lathe((fx - .08, fy + .8, fz - .03), (fx - .12, fy + 2.0, fz - .06), [(0, 1.25), (1, .95)], sides=6)
    cov.box((fx, fy + .75, fz), (2.4, 1.0, 2.4), taper=(.6, .6))
    steel.lathe((fx, fy, fz), (fx, fy + .34, fz), [(0, 1.4), (1, 1.25)], sides=6)
    navy.box((fx - 1.25, fy + .4, fz - .2), (1.3, .8, 1.1), taper=(.6, .7), top_shift=(.25, 0))
    for angle, reach, width in ((10, 2.6, 1.2), (92, 2.6, 1.15), (-65, 2.4, 1.15)):
        dx, dz = cos(radians(angle)), sin(radians(angle))

        def section(r, w, h):
            base = (fx + dx * r, fz + dz * r)
            px, pz = -dz * w / 2, dx * w / 2
            return [(base[0] - px, fy, base[1] - pz), (base[0] + px, fy, base[1] + pz),
                    (base[0] + px * .55, fy + h, base[1] + pz * .55), (base[0] - px * .55, fy + h, base[1] - pz * .55)]

        navy.hull([section(.5, width, 1.15), section(reach * .55, width, 1.0), section(reach * .8, width * .62, .6)])
        steel.hull([section(reach * .78, width * .6, .55), section(reach, .16, .14)])

    _emit(node, s, side, fore)


# -- 2. the flyer -----------------------------------------------------------------------------------------------
def flyer(node, p):
    """The one-seat flyer: a fat cowl, two drooping stub wings with engine pods. Origin at the fuselage centre."""
    cov, navy, steel, glow = (node.shape(m) for m in (p.cov, p.navy, p.steel, p.glow))
    fuselage = [(3.2, .3, .28, .25, -.12), (2.95, .74, .62, .52, -.1), (2.3, 1.0, .9, .72, -.05), (1.1, 1.12, 1.05, .82, 0),
                (-.1, 1.0, .98, .78, .02), (-1.2, .68, .7, .52, .1), (-2.2, .4, .42, .3, .2), (-3.0, .18, .2, .14, .3)]
    _loft(cov, fuselage, n=10, power=2.0)
    # The canopy shell over the pilot, and the glowing seam where it opens.
    _loft(navy, [(2.75, .55, .42, .05, .2), (2.2, .82, .72, .05, .22), (1.1, .93, .85, .05, .25), (0, .85, .8, .05, .27),
                 (-.7, .6, .66, .05, .3)], n=10)
    _loft(glow, [(3.0, .74, .05, .05, -.1), (2.3, 1.0, .05, .05, -.05), (1.1, 1.12, .05, .05, 0), (-.1, 1.0, .05, .05, .02),
                 (-1.2, .69, .05, .05, .1), (-2.2, .42, .04, .04, .2)], n=4, phase=0)
    # Belly plate with two light lines, for the view from the ground.
    _loft(navy, [(2.2, .6, .1, .12, -.72), (1.0, .75, .1, .12, -.8), (-.3, .7, .1, .12, -.76), (-1.4, .45, .1, .1, -.52)], n=6)
    for x in (-.5, .5):
        glow.box((x, -.86, .3), (.1, .1, 1.9))
    # Chin housing and the twin cannons.
    _loft(steel, [(2.75, .45, .2, .16, -.62), (2.0, .7, .25, .26, -.68), (1.0, .6, .25, .2, -.7), (.5, .3, .15, .1, -.7)], n=8)
    for x in (-.42, .42):
        steel.tube((x, -.8, 1.4), (x, -.84, 3.05), .12, .1, sides=6)
        glow.tube((x, -.84, 3.02), (x, -.845, 3.2), .13, .07, sides=6)
    # Tail.
    navy.profile([(-1.7, .55), (-2.6, .62), (-3.35, 1.1), (-3.3, .35), (-2.9, .25)], -.07, .07, axis='x')
    glow.lathe((0, .3, -2.98), (0, .3, -3.08), [(0, .17), (1, .1)], sides=6)

    def wing(s):
        scov, snavy, sglow = (s.shape(m) for m in (p.cov, p.navy, p.glow))
        _wing(scov, [(.45, .62, -.45, 2.3, .62, 0, 1), (1.72, .92, -.35, 2.0, .56, .42, .91), (2.3, -.4, -.15, 1.6, .46, .96, .28)])
        _wing(snavy, [(.85, 1.0, -.45, 1.5, .2, .1, 1), (1.62, 1.16, -.4, 1.3, .2, .42, .91)])
        _wing(snavy, [(2.05, .72, -.3, 1.3, .2, .93, .37), (2.5, -.2, -.2, 1.0, .2, .96, .28)])
        # Engine pod with a glowing rear and a trail fin.
        scov.lathe((2.36, -.72, -1.35), (2.36, -.72, 1.15), [(0, .34), (.1, .52), (.5, .6), (.85, .46), (1, .18)], sides=8)
        sglow.lathe((2.36, -.72, -1.47), (2.36, -.72, -1.33), [(0, .24), (1, .42)], sides=8)
        sglow.plate([(2.36, -.62, -1.4), (2.36, -.5, -2.25), (2.36, -1.1, -2.55), (2.36, -.95, -1.4)], .07)
        snavy.plate([(2.4, -1.05, .7), (2.4, -1.05, -.9), (2.5, -1.62, -1.25), (2.5, -1.5, -.5)], .1)

    _both(node, wing)


# -- 3. the carrier ---------------------------------------------------------------------------------------------
def carrier(node, p):
    """The troop carrier: two bays joined at the rear, a tuning fork from below. Origin under the centre."""
    cov, navy, steel, black, glow = (node.shape(m) for m in (p.cov, p.navy, p.steel, p.black, p.glow))

    def prong(s):
        scov, snavy, sblack, sglow = (s.shape(m) for m in (p.cov, p.navy, p.black, p.glow))
        y0 = .05
        # The open section: a C of floor, inner wall and roof.
        outline = [(3.3, .12), (3.3, .3), (1.85, .3), (1.85, 2.6), (3.3, 2.6), (3.3, 2.78), (3.05, 2.9), (1.85, 2.9), (1.6, 2.65),
                   (1.6, .25), (1.85, 0), (3.18, 0)]
        scov.profile([(x, y + y0) for x, y in outline], -2.0, 5.0, axis='z')
        sblack.box((1.9, 1.5, 1.5), (.08, 2.32, 7.0))
        sblack.box((2.6, .37, 1.5), (1.38, .06, 7.0))
        sblack.box((2.6, 2.63, 1.5), (1.38, .06, 7.0))
        sglow.box((1.96, 2.25, 1.5), (.05, .14, 6.5))
        # Rounded nose and the closed rear that runs under the bridge.
        _loft(scov, [(4.98, .85, 1.45, 1.45, 1.5, 2.45), (5.6, .78, 1.3, 1.3, 1.5, 2.45), (6.0, .45, .8, .8, 1.5, 2.45)], n=8, power=4)
        _loft(scov, [(-1.98, .85, 1.45, 1.45, 1.5, 2.45), (-4.6, .85, 1.45, 1.45, 1.5, 2.45), (-5.4, .7, 1.2, 1.2, 1.55, 2.45),
                     (-5.9, .35, .6, .6, 1.6, 2.45)], n=8, power=4)
        snavy.box((2.45, 2.93, 1.5), (1.0, .14, 6.6), taper=(.7, .97))
        snavy.box((2.45, 1.6, 5.75), (1.1, 1.3, .3), taper=(.7, .7))
        # Lift strips along the underside.
        sglow.box((2.45, .04, 1.2), (.5, .08, 8.2))
        sglow.box((2.45, .04, -4.3), (.4, .08, 1.2))

    _both(node, prong)

    # The bridge joining the bays, with the cockpit bulge.
    _loft(cov, [(-1.9, 3.2, .9, .75, 2.15), (-3.0, 3.4, 1.2, .9, 2.2), (-4.6, 3.3, 1.45, 1.0, 2.25), (-6.0, 2.5, 1.2, .8, 2.3),
                (-6.7, 1.2, .6, .4, 2.35)], n=12, power=2.6)
    navy.dome((0, 3.1, -3.7), (1.3, .85, 1.7), sides=8, bands=3, sweep=90)
    _loft(glow, [(-2.3, .9, .12, .1, 3.3), (-2.05, .75, .1, .1, 3.12)], n=6)
    _loft(navy, [(-5.2, 2.2, .3, .2, 3.3), (-6.3, 1.6, .25, .2, 2.95)], n=8)
    glow.box((0, 2.3, -6.72), (1.3, .3, .1))
    # Ball turret under the bridge.
    tx, ty, tz = CARRIER_TURRET
    steel.lathe((0, 1.5, tz), (0, ty + .3, tz), [(0, .5), (1, .4)], sides=8)
    steel.dome((0, ty, tz), (.62, .62, .62), sides=8, bands=3)
    steel.tube((0, ty - .1, tz + .3), (0, ty - .3, tz + 1.5), .17, .14, sides=6)
    glow.tube((0, ty - .295, tz + 1.47), (0, ty - .33, tz + 1.68), .17, .1, sides=6)
    glow.box((0, 1.22, -4.6), (2.2, .08, .5))


def carrier_door(node, p, side):
    """One bay door: hinge along z through the origin at its bottom edge, the panel standing (y 0..2.4, z 0..7)."""
    s = Node('scratch')
    cov, navy, glow = (s.shape(m) for m in (p.cov, p.navy, p.glow))
    cov.profile([(-.16, 0), (0, .05), (0, 2.3), (-.06, 2.4), (-.16, 2.4)], 0, 7.0, axis='z')
    for z in (.2, 2.45, 4.7):
        navy.box((.02, 1.2, z + 1.05), (.1, 1.7, 1.9), taper=(1, .86))
    glow.box((.02, 2.2, 3.5), (.08, .1, 6.4))
    glow.box((.02, .2, 3.5), (.08, .08, 6.4))
    _emit(node, s, side, 1)


# -- 4. the hover tank ------------------------------------------------------------------------------------------
def hover_tank(node, p):
    """The mortar tank: a broad low hull with two swept lobes and a humped back. It floats: lowest point y = 0.5."""
    cov, navy, steel, black, glow = (node.shape(m) for m in (p.cov, p.navy, p.steel, p.black, p.glow))
    _loft(cov, [(3.75, 1.3, .22, .22, 1.0), (3.3, 2.3, .45, .4, 1.05), (2.2, 3.0, .75, .55, 1.15), (.2, 2.9, 1.1, .65, 1.25),
                (-1.8, 2.5, 1.5, .7, 1.3), (-3.3, 1.9, 1.3, .65, 1.35), (-4.2, 1.0, .7, .4, 1.4)], n=12, power=2.3)
    # The humped back and the mortar.
    navy.dome((0, 2.05, -1.7), (1.75, 1.35, 2.1), sides=10, bands=3, sweep=90)
    mx, my, mz = MORTAR_MOUTH
    steel.lathe((0, 2.4, -2.5), (mx, my, mz), [(0, .8), (.25, .62), (.8, .62), (1, .76)], sides=10)
    black.lathe((0, my - .08, mz - .09), (0, my + .02, mz + .02), [(0, .66), (1, .66)], sides=10)
    glow.lathe((0, my - .02, mz - .02), (0, my + .07, mz + .08), [(0, .52), (1, .36)], sides=10)
    cov.box((0, 2.75, -2.75), (1.9, .9, 1.1), taper=(.6, .5), top_shift=(0, .3))
    # Front apron plate and the hatch.
    _loft(navy, [(3.5, 1.4, .18, .1, 1.32), (2.4, 2.0, .3, .1, 1.74), (.9, 1.7, .3, .1, 2.2)], n=8)
    glow.box((0, 1.12, 3.72), (1.6, .14, .12))

    def lobe(s):
        scov, snavy, ssteel, sglow = (s.shape(m) for m in (p.cov, p.navy, p.steel, p.glow))
        # The swept side lobe, toed out and forward.
        _loft(scov, [(4.7, .4, .2, .2, .95, 2.35), (3.9, .95, .42, .38, 1.0, 2.5), (1.8, 1.15, .6, .45, 1.05, 2.55),
                     (-.2, 1.0, .55, .45, 1.1, 2.45), (-1.6, .5, .3, .3, 1.15, 2.2)], n=10, power=2.2)
        _loft(snavy, [(4.0, .65, .14, .1, 1.34, 2.5), (1.9, .85, .16, .1, 1.58, 2.55), (.1, .7, .14, .1, 1.58, 2.45)], n=8)
        sglow.box((2.5, .58, 1.6), (1.1, .16, 3.0))
        # Rear booster fin.
        snavy.plate([(1.6, 1.6, -1.8), (2.75, 2.75, -4.3), (2.55, 1.45, -4.55), (1.55, .95, -3.2)], .34)
        sglow.plate([(1.75, 1.2, -3.5), (2.62, 2.45, -4.48), (2.5, 1.55, -4.6)], .12)
        # Front plasma cannon.
        ssteel.tube((1.0, 1.4, 2.6), (1.02, 1.3, 3.9), .13, .1, sides=6)
        sglow.tube((1.02, 1.3, 3.86), (1.022, 1.296, 4.02), .13, .07, sides=6)
        sglow.box((1.55, 1.42, -3.95), (.5, .3, .12))

    _both(node, lobe)
    # Lift vents under the hull.
    glow.lathe((0, .62, .6), (0, .5, .6), [(0, 1.5), (1, 1.2)], sides=10)
    glow.box((0, .62, -2.7), (1.6, .14, 1.2))


# -- 5. the plasma turret ---------------------------------------------------------------------------------------
def turret_base(node, p):
    """Three legs and a pedestal. The gun's pivot is `TURRET_PIVOT`."""
    cov, navy, steel, glow = (node.shape(m) for m in (p.cov, p.navy, p.steel, p.glow))
    for angle in (90, 210, 330):
        dx, dz = cos(radians(angle)), sin(radians(angle))
        _beam(cov, (dx * 1.5, .16, dz * 1.5), (dx * .2, 1.05, dz * .2), (.42, .34), (.6, .5), side=(-dz, 0, dx))
        navy.lathe((dx * 1.55, 0, dz * 1.55), (dx * 1.55, .2, dz * 1.55), [(0, .42), (.6, .42), (1, .26)], sides=8)
        glow.box((dx * .95, .62, dz * .95), (.14, .1, .14))
    cov.lathe((0, .75, 0), (0, 1.62, 0), [(0, .55), (.3, .44), (.75, .3), (1, .46)], sides=8)
    navy.lathe((0, .55, 0), (0, .85, 0), [(0, .4), (.4, .62), (1, .5)], sides=8)
    glow.lathe((0, 1.6, 0), (0, 1.7, 0), [(0, .34), (1, .28)], sides=8)
    steel.lathe((0, 1.66, 0), (0, 1.78, 0), [(0, .2), (1, .2)], sides=6)


def turret_gun(node, p):
    """The gun head, pivot at the origin, firing toward +z: seat pod, shield, twin cannon, gunner."""
    cov, navy, steel, black, glow = (node.shape(m) for m in (p.cov, p.navy, p.steel, p.black, p.glow))
    _loft(cov, [(-1.0, .3, .25, .2, -.02), (-.55, .62, .45, .4, -.05), (.2, .68, .4, .46, -.08), (.75, .42, .3, .3, -.05)], n=10)
    glow.lathe((0, -.48, -.1), (0, -.6, -.1), [(0, .36), (1, .24)], sides=8)
    # Seat back and the gunner.
    navy.box((0, 0, 0), (.74, 1.0, .18), rot=euler(x=-10), at=(0, .6, -.8), taper=(.8, 1))
    black.box((0, .6, -.5), (.56, .66, .36), taper=(1.15, 1))
    black.dome((0, 1.12, -.46), (.2, .22, .22), sides=6, bands=3)
    for x in (-.32, .32):
        black.tube((x, .8, -.42), (x * 1.25, .5, .2), .1, .08, sides=5)
    # The curved shield in front, with a lit rim.
    heights = (.95, 1.25, 1.42, 1.42, 1.25, .95)
    _arc_wall(navy, 1.05, 62, -.2, heights, .08, centre=(0, 0, -.15))
    _arc_wall(glow, 1.07, 62, 0, [h - 1.0 for h in heights], .04, centre=(0, 1.02, -.15))
    # Twin cannon outboard of the shield.
    steel.tube((-1.05, .1, .1), (1.05, .1, .1), .11, sides=6)
    for x in (-1.05, 1.05):
        cov.lathe((x, .1, -.5), (x, .1, .9), [(0, .14), (.2, .3), (.7, .3), (1, .2)], sides=8)
        steel.tube((x, .1, .85), (x, .1, 1.95), .13, .11, sides=6)
        glow.tube((x, .1, 1.92), (x, .1, 2.1), .15, .08, sides=6)


# -- 6. landing-zone dressing -----------------------------------------------------------------------------------
def supply_case(node, p, variant=0):
    """The six-sided supply case: 0 lies on its side, 1 stands upright."""
    cov, navy, glow = (node.shape(m) for m in (p.cov, p.navy, p.glow))
    if variant == 0:
        r, h = .58, .5
        _loft(cov, [(-1.1, r * .74, h * .74, h * .74, h), (-1.0, r, h, h, h), (1.0, r, h, h, h), (1.1, r * .74, h * .74, h * .74, h)],
              n=6, axis='x', phase=0)
        for x in (-1.1, 1.1):
            _loft(glow, [(x - .03, r * .56, h * .56, h * .56, h), (x + .03, r * .56, h * .56, h * .56, h)], n=6, axis='x', phase=0)
        _loft(glow, [(-.04, r * 1.03, h * 1.03, h * 1.03, h), (.04, r * 1.03, h * 1.03, h * 1.03, h)], n=6, axis='x', phase=0)
        for x in (-.7, .7):
            _loft(navy, [(x - .14, r * 1.05, h * 1.05, h * 1.05, h), (x + .14, r * 1.05, h * 1.05, h * 1.05, h)], n=6, axis='x', phase=0)
    else:
        r = .55
        _loft(cov, [(0, r * .8, r * .8, r * .8), (.12, r, r, r), (1.74, r, r, r), (1.9, r * .7, r * .7, r * .7)], n=6, axis='y')
        _loft(glow, [(1.88, r * .5, r * .5, r * .5), (1.94, r * .5, r * .5, r * .5)], n=6, axis='y')
        _loft(glow, [(1.2, r * 1.03, r * 1.03, r * 1.03), (1.27, r * 1.03, r * 1.03, r * 1.03)], n=6, axis='y')
        for y in (.35, 1.5):
            _loft(navy, [(y - .1, r * 1.05, r * 1.05, r * 1.05), (y + .1, r * 1.05, r * 1.05, r * 1.05)], n=6, axis='y')


def energy_shield(node, p):
    """A deployable shield: a tripod emitter and a curved wall of light bulging toward the player (-z)."""
    cov, steel, glow = (node.shape(m) for m in (p.cov, p.steel, p.glow))
    for angle in (90, 210, 330):
        dx, dz = cos(radians(angle)), sin(radians(angle))
        _beam(steel, (dx * .5, .04, dz * .5 + .55), (0, .36, .55), (.12, .1), side=(-dz, 0, dx))
    cov.lathe((0, .26, .55), (0, .52, .55), [(0, .2), (.5, .26), (1, .12)], sides=8)
    glow.lathe((0, .5, .55), (0, .58, .55), [(0, .1), (1, .06)], sides=6)
    for x in (-1.08, 1.08):
        steel.box((x, .09, .3), (.16, .18, .5))
    _arc_wall(glow, 1.75, 39, .1, (1.35, 1.72, 1.9, 1.95, 1.9, 1.72, 1.35), .04, centre=(0, 0, 1.6), facing=-1)


def comm_spire(node, p):
    """A curved beacon spire about seven metres tall with a glowing tip."""
    cov, navy, glow = (node.shape(m) for m in (p.cov, p.navy, p.glow))
    cov.lathe((0, 0, 0), (0, .5, 0), [(0, 1.1), (.5, 1.0), (1, .6)], sides=8)
    navy.lathe((0, .45, 0), (0, .8, 0), [(0, .7), (1, .5)], sides=8)
    # The main horn curls forward (-z, toward the approaching player) as it rises.
    horn = [(.6, .5, .55, .55, .0), (2.0, .42, .5, .5, .25), (3.6, .34, .42, .42, .25), (5.0, .26, .32, .32, -.2),
            (6.1, .17, .2, .2, -.95), (6.7, .08, .1, .1, -1.6)]
    _loft(cov, horn, n=8, axis='y')
    _loft(glow, [(6.62, .16, .18, .18, -1.55), (6.95, .22, .24, .24, -1.95), (7.1, .05, .06, .06, -2.2)], n=6, axis='y')
    _loft(glow, [(1.2, .05, .05, .05, -.42), (3.6, .05, .05, .05, -.2), (5.0, .05, .05, .05, -.55)], n=4, axis='y')
    # A shorter second prong behind it and a fin.
    _loft(navy, [(.6, .3, .3, .3, .55), (2.4, .24, .26, .26, .95), (3.9, .14, .16, .16, .8), (4.6, .05, .06, .06, .45)], n=6, axis='y')
    glow.box((0, 4.62, .42), (.14, .14, .14))
    for y in (2.2, 3.5):
        _loft(navy, [(y, .5, .6, .6, .22), (y + .2, .46, .56, .56, .22)], n=8, axis='y')


def hover_bike(node, p):
    """A parked one-seat hover bike: a bulbous cowl, two forward wings, a low seat. Lowest point about y = 0.3."""
    cov, navy, steel, black, glow = (node.shape(m) for m in (p.cov, p.navy, p.steel, p.black, p.glow))
    # The cowl in front of the rider, and the slim body back to the seat.
    _loft(cov, [(1.8, .25, .2, .2, .95), (1.45, .58, .42, .4, 1.0), (.7, .7, .5, .5, 1.0), (-.1, .5, .38, .45, .9),
                (-.9, .36, .22, .3, .7), (-1.75, .3, .16, .2, .62)], n=10)
    _loft(navy, [(1.5, .4, .14, .1, 1.36), (.7, .5, .16, .1, 1.44), (0, .34, .12, .1, 1.25)], n=8)
    black.box((0, .86, -1.0), (.5, .12, .9))
    navy.box((0, 0, 0), (.6, .62, .2), rot=euler(x=-18), at=(0, 1.08, -1.5))
    steel.tube((-.42, 1.22, .05), (.42, 1.22, .05), .05, sides=5)
    glow.lathe((0, .62, -1.74), (0, .62, -1.84), [(0, .2), (1, .12)], sides=6)

    def wing(s):
        scov, snavy, ssteel, sglow = (s.shape(m) for m in (p.cov, p.navy, p.steel, p.glow))
        _wing(scov, [(.45, 1.0, .75, 1.5, .3, .2, .98), (1.0, .82, 1.0, 1.5, .28, .55, .83), (1.45, .42, 1.3, 1.2, .2, .85, .5)])
        _wing(snavy, [(.6, 1.02, .8, 1.0, .16, .3, .95), (1.0, .9, 1.0, 1.0, .16, .55, .83)])
        sglow.plate([(1.2, .52, .5), (1.5, .3, .8), (1.5, .3, 1.8), (1.2, .52, 1.7)], .06)
        ssteel.tube((.75, .62, 1.2), (.75, .6, 2.0), .07, .06, sides=5)
        sglow.tube((.75, .6, 1.98), (.75, .6, 2.08), .08, .04, sides=5)

    _both(node, wing)
    # The glowing underside.
    glow.box((0, .47, .6), (.7, .1, 1.6))
    glow.box((0, .36, -1.0), (.36, .08, 1.0))


# -- views for tools/model_view.py ------------------------------------------------------------------------------
def _view(name, build, *args):
    root = Node(name)
    build(root, Palette(True), *args)
    return root


def view_walker_body():
    return _view('WalkerBody', walker_body)


def view_walker_leg():
    return _view('WalkerLeg', walker_leg, 1, 1)


def view_walker():
    p = Palette(True)
    root = Node('Walker')
    walker_body(root.child('WalkerHull'), p)
    for (side, fore), at in WALKER_HIPS.items():
        walker_leg(root.child(f'WalkerLeg{"R" if side > 0 else "L"}{"F" if fore > 0 else "B"}', at=at), p, side, fore)
    return root


def view_flyer():
    return _view('Flyer', flyer)


def view_carrier():
    p = Palette(True)
    root = Node('Carrier')
    carrier(root, p)
    for side, at in CARRIER_DOOR_HINGE.items():
        carrier_door(root.child(f'CarrierDoor{"R" if side > 0 else "L"}', at=at), p, side)
    return root


def view_carrier_open():
    p = Palette(True)
    root = Node('CarrierOpen')
    carrier(root, p)
    for side, at in CARRIER_DOOR_HINGE.items():
        carrier_door(root.child(f'CarrierDoor{"R" if side > 0 else "L"}', at=at, rot=euler(z=-side * 105)), p, side)
    return root


def view_carrier_door():
    return _view('CarrierDoor', carrier_door, 1)


def view_hover_tank():
    return _view('HoverTank', hover_tank)


def view_turret():
    p = Palette(True)
    root = Node('Turret')
    turret_base(root, p)
    turret_gun(root.child('TurretGun', at=TURRET_PIVOT), p)
    return root


def view_turret_base():
    return _view('TurretBase', turret_base)


def view_turret_gun():
    return _view('TurretGun', turret_gun)


def view_supply_case():
    return _view('SupplyCase', supply_case, 0)


def view_supply_case_tall():
    return _view('SupplyCaseTall', supply_case, 1)


def view_energy_shield():
    return _view('EnergyShield', energy_shield)


def view_comm_spire():
    return _view('CommSpire', comm_spire)


def view_hover_bike():
    return _view('HoverBike', hover_bike)
