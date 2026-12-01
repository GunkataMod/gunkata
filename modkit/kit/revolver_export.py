#!/usr/bin/env python3
"""revolver_export.py - build the kit's Revolver and write it as revolver.obj, in the mesh space of the game's default pistol.

  python revolver_export.py [out.obj]         (default: revolver.obj beside this file)

A British top-break service revolver of the Second World War, of our own modelling: the Webley Mark VI pattern with
the six-inch barrel (286 mm overall, .455 calibre). Its outline and proportions are measured off side-on photographs
of the Mark VI from each side (0.179 mm a pixel: the cylinder is 39 mm across, the barrel 143 mm from the cylinder's
face), so nothing is stretched.

What it is, from the muzzle back:
  * the barrel: eight-sided, its flat top carrying a raised rib, the blade front sight on its ramp at the muzzle, the
    bore; under it the lug that runs back to the hinge, with the holster guides on its flanks ahead of the cylinder;
  * the top strap over the cylinder, ending at the stirrup barrel latch standing over the standing breech;
  * the fluted six-shot cylinder in the frame's window, its chamber mouths in its face;
  * the frame: the standing breech, the bar under the cylinder to the hinge and its joint pin, the hump behind the
    hammer down into the grip frame; the thumb lever of the latch on the left; screws;
  * the spurred hammer, the long curved trigger in the wide oval trigger guard;
  * the grip: the square-butted grip (the late, "target" shape of the Mark VI) with its chequered panels and their
    escutcheon screws, the metal butt and the lanyard ring on its swivel.
Modelled from extruded outlines, lathed rings and boxes (pinned_models/modelkit.py). Nothing is taken from any game or
film.

Written as magnum_export.py writes its gun (same mesh space, groups and uv rule: read its docstring):
  body      frame zone: everything metal
  lumen     pattern zone: the grip panels, so a two-tone skin sets them off from the steel
  rounds    frame zone: the six cartridges in the cylinder (their rims and bullets; only the bullets' noses show, in
            the chamber mouths), on a bone of their own the kit hangs under the magazine bone: on a reload the game
            drops the magazine bone and brings it back, so the six rounds fall out of the cylinder and fresh ones are
            there again (what a top-break's extractor does when the barrel is tipped down), and on each shot the bone
            turns with the cylinder, so the rounds stay in their chambers.
  hammer    frame zone, on a bone of its own the kit adds (pw_gun.py, ACTION): the hammer, modelled down, turning
            back HAMMER_COCK degrees about its pivot to full cock;
  cylinder  frame zone, on a second bone of its own: the cylinder (bands, flutes, chamber mouths, the axis pin's end),
            turning CYL_TURN degrees about its axis (and the rounds with it);
The trigger stays on the body: its tip sits on the bottom of the guard in this model, so a swing back would push it
through the guard.
The game's own stock pistol scripts move them: the hammer script that turns the hammer of every stock pistol that has
one and the slide's secondary animation that turns the stock Valiant m1868's cylinder a sixth of a turn on each shot.
Nothing rides on the slide bone itself (it slides straight back 43 mm).
The muzzle is the barrel's crown, on the stock barrel axis, which is the top chamber's axis. Mesh space is
left-handed with +X to the player's right. The hand (the grip pivot) is in the middle of the grip, 73 mm under the
bore, as on the stock pistol.
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from math import cos, pi, sin                  # noqa: E402
import numpy as np                             # noqa: E402
from pinned_models.modelkit import Shape       # noqa: E402
import magnum_export as _m                     # noqa: E402   (the shared OBJ writer)

GRIP = (0.0, -0.021, -0.059)          # where the hand is
BARREL_Y = 0.052                      # the stock barrel axis
AMMO = (0.0, 0.040, -0.100)           # the ammunition counter, behind the gun
# The photographs' pixels (the right side, muzzle to the right) to mesh space: S metres a pixel, HAND_PX the column
# the hand is at, AXIS_PX the bore's row.
S, HAND_PX, AXIS_PX = 0.000179, 360.0, 298.0
MUZZLE_Z = -0.059 + (1760.0 - HAND_PX) * S
MUZZLE = (0.0, BARREL_Y, round(MUZZLE_Z, 4))
W_FRAME = .0122                       # half width of the frame
W_GRIP = .0160                        # half width over the grip panels
CYL_R, CHAMBER_R = .0196, .0132       # the cylinder's radius, and the circle its chambers' axes lie on
CYL_Y = BARREL_Y - CHAMBER_R          # the cylinder's axis: the top chamber is in line with the bore
# The moving parts, each on a bone of its own the kit adds (pw_gun.py, ACTION): pivots in mesh space, angles in degrees.
HAMMER_PIVOT_PX = (532, 402)          # the hammer's pivot, in the low part of the hammer where it enters the frame
HAMMER_COCK = 42.0                    # the hammer turns back this far from down (as modelled) to full cock
CYL_TURN = 60.0                       # one chamber: the cylinder turns a sixth of a turn, clockwise seen from behind
#                                       (as a Colt's; a Webley's own sense is not settled by any source we found)


def px(x, y):
    """a point of the photographs (right side) -> (z, y) in mesh space"""
    return (-0.059 + (x - HAND_PX) * S, BARREL_Y - (y - AXIS_PX) * S)


def Z(x):
    return px(x, AXIS_PX)[0]


def inside(pt, poly):
    """point in polygon (z, y), by ray casting"""
    x, y = pt; hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1): hit = not hit
    return hit


def oval_arc(cz, cy, rz, ry, t, a0, a1, n=20):
    """part of an oval ring, angles a0..a1 (0 = forward, pi/2 = down), radii rz, ry outside and t thick -> polygon (z, y)"""
    ang = [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]
    return ([(cz + rz * cos(a), cy - ry * sin(a)) for a in ang]
            + [(cz + (rz - t) * cos(a), cy - (ry - t) * sin(a)) for a in reversed(ang)])


def holes(shape, z_face, centres, r, depth, sides=10):
    """round holes into a face at z_face looking +z (the chamber mouths): inner walls and a floor each."""
    for cx, cy in centres:
        ring = lambda z: [(cx + r * cos(2 * pi * i / sides), cy + r * sin(2 * pi * i / sides), z) for i in range(sides)]
        a, b = ring(z_face + .00005), ring(z_face - depth)
        for i in range(sides):
            j = (i + 1) % sides; mid = (cx, cy, z_face - depth / 2)
            quad = (a[i], a[j], b[j], b[i]); c = tuple(sum(p[k] for p in quad) / 4 for k in range(3))
            shape.polygon(quad, outward=tuple(mid[k] - c[k] for k in range(3)))
        shape.polygon(b, outward=(0, 0, 1))


def cylinder_pivot():
    """a point on the cylinder's axis (mesh space), halfway along it"""
    return (0.0, CYL_Y, (Z(694) + Z(956)) / 2)


def pivot(pt_px):
    """a pivot of the photographs (pixels) -> (x, y, z) in mesh space, x on the gun's middle"""
    z, y = px(*pt_px)
    return (0.0, y, z)


def revolver():
    """-> {'body': Shape, 'lumen': Shape, 'rounds': Shape, 'hammer': Shape, 'cylinder': Shape}"""
    steel, grip, rounds, hammer_, cyl = Shape(), Shape(), Shape(), Shape(), Shape()
    # ---- the frame: standing breech, the bar under the cylinder to the hinge, the hump behind the hammer, the grip
    # frame's top (the panels cover the rest). The window the cylinder turns in is left open.
    frame = [px(*p) for p in ((345, 495), (380, 482), (420, 467), (470, 451), (520, 431), (560, 410), (598, 378),
                              (618, 345), (624, 242), (690, 240), (692, 488), (930, 493), (985, 478), (1022, 488),
                              (1030, 515), (1012, 548), (975, 566), (900, 570), (820, 580), (700, 598), (600, 605),
                              (535, 615), (515, 560), (505, 505))]
    steel.profile(frame, -W_FRAME, W_FRAME, bevel=.0012)
    # ---- the barrel: eight flats, a rib along the top, the lug under it back to the hinge, the top strap
    zc = Z(958); zm = MUZZLE_Z
    steel.lathe((0, BARREL_Y, zc), (0, BARREL_Y, zm), ((0, .0112), (.08, .0106), (1, .0099)), sides=8)
    steel.box((0, BARREL_Y + .0101, (Z(980) + zm) / 2), (.0052, .0024, zm - Z(980) - .0015))
    steel.profile([px(*p) for p in ((958, 300), (1135, 352), (1118, 372), (1075, 405), (1040, 445), (1022, 488),
                                    (985, 478), (958, 470))], -.0086, .0086, bevel=.0010)
    for side in (-1, 1):                                           # the holster guides on the lug's flanks
        steel.profile([px(*p) for p in ((1048, 330), (1108, 345), (1098, 378), (1060, 402))], side * .0080, side * .0104, bevel=.0004)
    steel.profile([px(*p) for p in ((610, 228), (958, 226), (990, 236), (990, 262), (690, 262), (610, 252))],
                  -.0088, .0088, bevel=.0012)
    # the front sight: a blade on a ramp
    steel.profile([px(*p) for p in ((1600, 236), (1690, 236), (1700, 226), (1700, 206), (1678, 206), (1650, 222))], -.0012, .0012)
    steel.profile([px(*p) for p in ((1560, 238), (1720, 238), (1720, 232), (1640, 228))], -.0026, .0026)
    # the crown and bore
    steel.lathe((0, BARREL_Y, zm - .0012), (0, BARREL_Y, zm), ((0, .0101), (1, .0097)), sides=8)
    holes(steel, zm, [(0.0, BARREL_Y)], .0058, .014, sides=14)
    # ---- the cylinder: a plain band at the back, six long flutes between the chambers, a plain band at the front
    n = 48; flute = []
    for i in range(n):
        a = 2 * pi * i / n
        d = abs(((a - pi / 2) % (pi / 3)) - pi / 6)          # distance to the nearest flute's middle (between two chambers)
        r = CYL_R - .0024 * max(0.0, cos(min(1.0, d / .24) * pi / 2)) ** 1.5
        flute.append((r * cos(a), CYL_Y + r * sin(a)))
    z0, z1, z2, z3 = Z(694), Z(722), Z(930), Z(956)
    cyl.lathe((0, CYL_Y, z0), (0, CYL_Y, z1), ((0, CYL_R - .0012), (.12, CYL_R), (1, CYL_R)), sides=24)
    cyl.profile(flute, z1, z2, axis='z')
    cyl.lathe((0, CYL_Y, z2), (0, CYL_Y, z3), ((0, CYL_R), (.7, CYL_R), (1, CYL_R - .0010)), sides=24)
    chambers = [(CHAMBER_R * cos(pi / 2 + k * pi / 3), CYL_Y + CHAMBER_R * sin(pi / 2 + k * pi / 3)) for k in range(6)]
    holes(cyl, z3, chambers, .0062, .009, sides=12)
    cyl.tube((0, CYL_Y, z3), (0, CYL_Y, z3 + .0015), .0042, .0040, sides=12)            # the axis pin's end
    # the six cartridges (magazine bone): rim at the back, the case, the bullet's round nose in the chamber mouth
    for cx, cy in chambers:
        rounds.tube((cx, cy, z0 + .0003), (cx, cy, z0 + .0015), .0062, .0062, sides=8)
        rounds.tube((cx, cy, z0 + .0015), (cx, cy, z3 - .009), .0060, .0058, sides=8)
        rounds.lathe((cx, cy, z3 - .009), (cx, cy, z3 - .0020), ((0, .0058), (.5, .0054), (1, .0024)), sides=8)
    # ---- the stirrup latch over the standing breech, its screw; the latch's thumb lever down the left of the frame
    steel.profile([px(*p) for p in ((622, 250), (626, 232), (640, 224), (660, 224), (672, 234), (674, 250))], -.0094, .0094, bevel=.0010)
    for side in (-1, 1):
        steel.profile([px(*p) for p in ((622, 245), (674, 245), (672, 340), (650, 350), (625, 340))], side * W_FRAME, side * (W_FRAME + .0012))
        p = px(645, 325); steel.tube((side * W_FRAME, p[1], p[0]), (side * (W_FRAME + .0021), p[1], p[0]), .0022, .0020, sides=10)
    steel.profile([px(*p) for p in ((640, 330), (655, 336), (600, 430), (560, 470), (540, 476), (536, 462), (575, 432))],
                  -W_FRAME - .0022, -W_FRAME, bevel=.0004)
    # screws in the frame's flanks: the hinge's joint pin, the cylinder cam, the lock work
    for x_, y_, r in ((1000, 505, .0040), (560, 488, .0022), (680, 540, .0022), (880, 460, .0026)):
        p = px(x_, y_)
        for side in (-1, 1):
            steel.lathe((side * W_FRAME, p[1], p[0]), (side * (W_FRAME + .0014), p[1], p[0]), ((0, r), (.6, r), (1, r * .75)), sides=12)
    steel.profile([px(*p) for p in ((850, 470), (905, 448), (915, 462), (868, 486))], -W_FRAME - .0014, -W_FRAME)   # cam lever
    # ---- the hammer: a post behind the latch and its spur sweeping back, chequered on top
    hammer = [px(*p) for p in ((448, 318), (472, 314), (512, 324), (546, 328), (564, 314), (574, 280), (580, 252),
                               (590, 247), (599, 262), (601, 300), (598, 342), (584, 372), (560, 390), (540, 420),
                               (510, 420), (520, 380), (540, 350), (510, 340), (470, 334))]
    hammer_.profile(hammer, -.0034, .0034, bevel=.0006)
    for k in range(5):
        p = px(470 + 20 * k, 316 + 2.2 * k); hammer_.box((0, p[1] + .0004, p[0]), (.0070, .0008, .0012))
    # ---- the trigger, the wide oval guard
    steel.profile([px(*p) for p in ((652, 598), (676, 598), (694, 640), (706, 690), (706, 736), (698, 760), (690, 758),
                                    (688, 724), (680, 680), (664, 640))], -.0026, .0026, bevel=.0005)
    steel.profile(oval_arc(*px(735, 662), 150 * S, 124 * S, 28 * S, -1.0, pi + 1.0, n=30), -.0042, .0042, bevel=.0008)
    # ---- the grip: square butt, chequered panels with escutcheons; the metal backstrap, butt and lanyard ring
    g = [px(*p) for p in ((350, 489), (466, 507), (520, 560), (520, 632), (475, 704), (448, 811), (421, 954), (413, 1030),
                          (189, 1030), (180, 1007), (189, 882), (225, 704), (279, 579))]
    grip.profile(g, -W_GRIP, W_GRIP, bevel=.0035)
    steel.profile([px(*p) for p in ((186, 1026), (416, 1026), (414, 1040), (190, 1040))], -.0140, .0140, bevel=.0012)
    steel.profile([px(*p) for p in ((352, 486), (282, 574), (226, 700), (190, 880), (181, 1006), (192, 1006), (200, 880),
                                    (236, 702), (292, 578), (362, 492))], -.0105, .0105)
    rp = px(300, 1040); steel.box((0, rp[1] - .0020, rp[0]), (.0040, .0045, .0050))
    ring_c = px(300, 1110)
    rr = [(ring_c[0] + .0095 * cos(2 * pi * i / 14), ring_c[1] + .0095 * sin(2 * pi * i / 14), .0012) for i in range(14)]
    for i in range(14):
        a, b = rr[i], rr[(i + 1) % 14]
        steel.tube((0, a[1], a[0]), (0, b[1], b[0]), .0016, .0016, sides=6)
    # chequering: raised lines both ways across an inset panel on each side, the escutcheon screw in its middle
    panel = [px(*p) for p in ((365, 535), (478, 545), (500, 600), (460, 700), (430, 820), (405, 980), (215, 980),
                              (210, 880), (240, 720), (290, 600))]
    pitch = .0042
    zs = np.array([p[0] for p in panel]); ys = np.array([p[1] for p in panel])
    for side in (-1, 1):
        x = side * (W_GRIP + .0002)
        for sgn in (-1, 1):
            k0 = int(((zs - sgn * ys).min()) / pitch) - 1; k1 = int(((zs - sgn * ys).max()) / pitch) + 2
            for k in range(k0, k1):
                c = k * pitch; seg = []                                      # the line z - sgn*y = c, clipped to the panel
                for t in np.linspace(ys.min() - .01, ys.max() + .01, 160):
                    pt = (c + sgn * t, t)
                    if inside(pt, panel):
                        seg.append(pt)
                    elif seg:
                        break
                if len(seg) >= 3:
                    a, b = seg[0], seg[-1]
                    grip.tube((x, a[1], a[0]), (x, b[1], b[0]), .00055, .00055, sides=3)
        e = px(395, 750)
        grip.tube((side * W_GRIP, e[1], e[0]), (side * (W_GRIP + .0010), e[1], e[0]), .0042, .0042, sides=4)   # the diamond
        steel.lathe((side * (W_GRIP + .0008), e[1], e[0]), (side * (W_GRIP + .0016), e[1], e[0]), ((0, .0021), (1, .0015)), sides=10)
    return {'body': steel, 'lumen': grip, 'rounds': rounds, 'hammer': hammer_, 'cylinder': cyl}


def parts():
    """the model's parts for the pictures: steel, the grip panels, the cartridges, and the two moving parts (steel)"""
    p = revolver()
    return {'steel': p['body'], 'grip': p['lumen'], 'cart': p['rounds'], 'hammer': p['hammer'], 'cylinder': p['cylinder']}


def groups():
    return {name: np.array(shape.triangles, 'f8').reshape(-1, 3, 3) for name, shape in revolver().items()}


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'revolver.obj')
    g = groups()
    allp = np.concatenate([t.reshape(-1, 3) for t in g.values()])
    header = ('# gunkata Revolver: our own model (kit/revolver_export.py). RAW UNITY MESH SPACE (left-handed, +Z muzzle, +Y up), metres;\n'
              '# use pw_meshpatch.py replace ... --no-flip --bone-map hammer=4,cylinder=5,rounds=6,default=2 (bones 4 to 6: the kit adds them)\n'
              '# muzzle %.4f %.4f %.4f, length %.4f m\n' % (MUZZLE + (allp[:, 2].max() - allp[:, 2].min(),)))
    nv, nf = _m.write(g, out, header)
    print('tris', {k: len(v) for k, v in g.items()}, '| unique positions', nv, 'faces', nf)
    print('bounds min', allp.min(0).round(4), 'max', allp.max(0).round(4), 'size', (allp.max(0) - allp.min(0)).round(4))
    print('wrote', out)
