#!/usr/bin/env python3
"""blaster_export.py - build the kit's Blaster and write it as blaster.obj, in the mesh space of the game's default pistol.

  python blaster_export.py [out.obj]         (default: blaster.obj beside this file)

A heavy blaster pistol of our own modelling, in the classic space-opera outline: an old broom-handle
self-loading pistol turned into a blaster. Its proportions are measured off side-on photographs (a replica of the
film prop from each side, and the bare pistol), scaled so the bore sits 73 mm over the hand as on the stock pistol;
that scale is the photographs' own (0.39 mm a pixel, the trigger guard 35 mm across), so nothing is stretched.

What it is in outline: the long barrel extension on top, stepping down onto the frame, closed at the back by the bolt
with its ribbed cocking wings and the ring hammer; the frame's lock curve above the grip; recessed panels on the
frame's flanks; the magazine housing in FRONT of the trigger guard, a tapered box with a radiator of fins across its
front and a floor plate; a small round trigger guard and a slim trigger; a slim, oval broom-handle grip, raked 13
degrees, flared at the foot, with twenty fine grooves a side and a lanyard ring; a stout barrel shroud out of the
upper's front, a finned ring, a knurled collar and the perforated flash hider with its bore; and the scope low over
the upper, offset to the RIGHT, with its long ocular bell behind, a knurled focus ring, a slim tube and a fatter
front, an elevation turret, held in two rings on a flat mount: a bar along the right of the frame with three knurled
discs and an upright with a window up to the rings. Modelled from extruded outlines, lathed rings, boxes and tubes
(pinned_models/modelkit.py). Nothing is taken from any game or film.

Written exactly as magnum_export.py writes its gun (same mesh space, groups and uv rule: read its docstring):
  body      frame zone: everything metal (meant as the dark gunmetal)
  magazine  frame zone, on the magazine bone, so it drops on a reload: the housing's floor plate
  lumen     pattern zone: the grip (meant as the wood), its grooves, the scope's lenses and the flash hider's holes,
            so a two-tone skin sets them off from the metal
Nothing rides on the slide bone: a blaster has no action that cycles, so the gun stays solid on each shot (as the
Boltgun does). The muzzle is the flash hider's front face, on the stock barrel axis; the gun list moves the clone's
muzzle points there. Mesh space is left-handed with +X to the right of a player looking along +Z, so the scope's
side, the right, is +X. Two places give way to the game: the scope's ocular bell is shortened so nothing reaches
back over the ammunition counter (the photographs' scope runs 47 mm further back), and the scope sits 6.5 mm right
of the bore, not further, so the gun stays inside the 22 mm the HUD beside it leaves.
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from math import cos, pi, sin                         # noqa: E402
import numpy as np                                    # noqa: E402
from pinned_models.modelkit import Shape, euler, _apply as _rotate   # noqa: E402
import magnum_export as _m                            # noqa: E402   (the shared OBJ writer)

GRIP = (0.0, -0.021, -0.059)          # where the hand is
BARREL_Y = 0.052                      # the stock barrel axis
AMMO = (0.0, 0.040, -0.100)           # the ammunition counter, behind the gun
MUZZLE = (0.0, BARREL_Y, 0.173)       # the flash hider's front face
W = .0105                             # half width of the frame
WU = .0100                            # half width of the barrel extension
SCOPE_X, SCOPE_Y = .0065, .0766       # the scope's axis: just over the upper, to the right
MOUNT_X = W + .0013                   # the mount's plate, on the frame's right flank
TILT = 13.7                           # the grip's rake, degrees


def ring_outline(cz, cy, r_out, r_in, n=10, slit=.0004):
    """a flat ring as one simple polygon (z, y): the outer circle, a hair-thin slit, the inner circle back."""
    outer = [(cz + r_out * cos(2 * pi * i / n - pi / 2 + slit), cy + r_out * sin(2 * pi * i / n - pi / 2 + slit)) for i in range(n)]
    inner = [(cz + r_in * cos(2 * pi * i / n - pi / 2 + slit), cy + r_in * sin(2 * pi * i / n - pi / 2 + slit)) for i in range(n)]
    outer.append((cz + r_out * cos(-pi / 2 + 2 * pi - slit), cy + r_out * sin(-pi / 2 + 2 * pi - slit)))
    inner.append((cz + r_in * cos(-pi / 2 + 2 * pi - slit), cy + r_in * sin(-pi / 2 + 2 * pi - slit)))
    return outer + inner[::-1]


def arc_outline(cz, cy, r_out, r_in, a0, a1, n=7):
    """the lower part of a ring (angles a0..a1, 0 = forward, pi/2 = down) as one simple polygon (z, y)."""
    angles = [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]
    return ([(cz + r_out * cos(a), cy - r_out * sin(a)) for a in angles]
            + [(cz + r_in * cos(a), cy - r_in * sin(a)) for a in reversed(angles)])


def rounded(z0, z1, y0, y1, r, n=3):
    """a rectangle (z, y) with rounded corners of radius r, n segments a corner."""
    out = []
    for cz, cy, a0 in ((z1 - r, y0 + r, -pi / 2), (z1 - r, y1 - r, 0), (z0 + r, y1 - r, pi / 2), (z0 + r, y0 + r, pi)):
        out += [(cz + r * cos(a0 + pi / 2 * i / n), cy + r * sin(a0 + pi / 2 * i / n)) for i in range(n + 1)]
    return out


def band(shape, start, end, r, sides=10, squash=1.0):
    """an open ring round a lathed part (no end caps: they would sit inside it), as Shape.lathe places its rings."""
    from pinned_models.modelkit import _cross, _sub, _unit
    axis = _unit(_sub(end, start)); helper = (0, 1, 0) if abs(axis[1]) < .9 else (1, 0, 0)
    u = _unit(_cross(helper, axis)); v = _cross(axis, u)
    rings = [[tuple(p[k] + r * (cos(t) * u[k] * squash + sin(t) * v[k]) for k in range(3))
              for t in (i * 2 * pi / sides + pi / sides for i in range(sides))] for p in (start, end)]
    shape.hull(rings, caps=False)


def bore(shape, z_face, depth, r, sides=16):
    """a bore into a face at z_face looking +z: the inner wall (seen from the axis) and a floor `depth` back."""
    ring = lambda z: [(r * cos(2 * pi * i / sides), BARREL_Y + r * sin(2 * pi * i / sides), z) for i in range(sides)]
    a, b = ring(z_face), ring(z_face - depth)
    for i in range(sides):
        j = (i + 1) % sides; mid = (0, BARREL_Y, z_face - depth / 2)
        quad = (a[i], a[j], b[j], b[i]); c = tuple(sum(p[k] for p in quad) / 4 for k in range(3))
        shape.polygon(quad, outward=tuple(mid[k] - c[k] for k in range(3)))
    shape.polygon(b, outward=(0, 0, 1))


def blaster():
    """-> {'body': Shape, 'magazine': Shape, 'lumen': Shape}"""
    body, floor, wood = Shape(), Shape(), Shape()
    # ---- the pistol (z forward, y up; the numbers are the photographs' at 0.39 mm a pixel)
    # The barrel extension: long and square, from the barrel shroud back to the bolt, a step at its front.
    body.profile(((.0590, .0405), (.0590, .0605), (.0565, .0629), (-.0555, .0629), (-.0580, .0605), (-.0580, .0405)),
                 -WU, WU, bevel=.0010)
    # The frame: the ledge under the extension, the hump behind the bolt the hammer stands on, the lock frame's
    # curve down the back into the grip's backstrap, the tang over the grip, the belly over the trigger guard and the
    # magazine housing's top.
    body.profile(((.0503, .0405), (-.0580, .0405), (-.0590, .0500), (-.0612, .0535), (-.0625, .0450), (-.0632, .0385),
                  (-.0662, .0322), (-.0666, .0250), (-.0652, .0130), (-.0620, .0050), (-.0412, .0040), (-.0370, .0083),
                  (-.0240, .0112), (-.0190, .0165), (.0130, .0190), (.0503, .0190)), -W, W, bevel=.0010)
    # The recessed panels of the left flank, drawn by their raised borders: the long one over the guard, the square one
    # with its inner square in front of the grip.
    for side in (-1,):                                   # (the right flank's are under the scope's mount)
        x = side * (W + .0003)
        for z0, z1, y0, y1 in ((-.0272, .0184, .0190, .0359), (-.0614, -.0298, .0070, .0337), (-.0558, -.0354, .0144, .0281)):
            for cz, cy, sz, sy in (((z0 + z1) / 2, y1, z1 - z0, .0011), ((z0 + z1) / 2, y0, z1 - z0, .0011),
                                   (z0, (y0 + y1) / 2, .0011, y1 - y0), (z1, (y0 + y1) / 2, .0011, y1 - y0)):
                body.box((x, cy, cz), (.0008, sy, sz))
    # The magazine housing in front of the guard: a box narrowing towards its foot.
    body.box((0, .0045, .0317), (2 * .0096, .0290, .0373), taper=(1.10, 1))
    # Its floor plate, on the magazine bone: it drops on a reload.
    floor.profile(rounded(.0115, .0515, -.0128, -.0098, .0011, n=2), -.0106, .0106)
    # The radiator across the housing's front: twelve fins, proud of its flanks and its face.
    for i in range(12):
        body.box((0, -.0062 + .0030 * i, .0435), (2 * .0127, .0014, .0210))
    # The round disc on the frame's left flank, behind the fins.
    body.tube((-.0105, .0244, .0300), (-.0122, .0244, .0300), .0080, .0076, sides=18)
    body.tube((-.0122, .0244, .0300), (-.0127, .0244, .0300), .0060, .0050, sides=12)
    # The trigger guard: a small round ring straight behind the housing; a slim curved trigger in it.
    guard = [(-.0046 + z, .0040 + y * .0140 / .0165) for z, y in
             ((z - -.0046, y - .0025) for z, y in arc_outline(-.0046, .0025, .0162, .0124, -1.25, pi + 1.25, n=15))]
    body.profile(guard, -.0033, .0033)
    body.profile(((-.0010, .0150), (.0018, .0150), (.0010, .0060), (-.0030, .0000), (-.0085, -.0030), (-.0090, -.0018),
                  (-.0042, .0016), (-.0012, .0070)), -.0016, .0016)
    # The ring hammer behind the bolt, on the hump; the safety lever sticking back under it.
    body.profile(ring_outline(-.0625, .0598, .0046, .0024, n=10), -.0024, .0024)
    body.box((0, .0530, -.0612), (.0046, .0060, .0040))
    body.box((0, .0302, -.0705), (.0036, .0040, .0130))
    # The bolt's back end in the extension, with its two ribbed cocking wings either side of the hammer.
    body.box((0, .0515, -.0592), (2 * .0058, .0190, .0030))
    for side in (-1, 1):
        body.box((side * .0072, .0520, -.0503), (.0034, .0180, .0080))
        for k in range(3):
            body.box((side * .0091, .0465 + .0050 * k, -.0503), (.0007, .0014, .0084))
    # The tangent rear sight on the extension, its leaf serrated.
    body.box((-.0015, .0645, -.0130), (.0080, .0034, .0260))
    for k in range(3):
        body.box((-.0015, .0666, -.0215 + .0085 * k), (.0082, .0010, .0018))
    # ---- the grip: slim, a rounded oblong in section, raked back 13.7 degrees, swelling to the foot; the frame's
    # backstrap holds its top. Sections across the rake from the top (f 0) to the butt (f 1).
    top, foot = (-.0508, .0100), (-.0655, -.0570)
    rot = euler(x=TILT)

    def grip_at(f):
        """-> (centre (x, y, z), half width, half depth) of the grip's section at f along it"""
        swell = min(1.0, f / .65) ** .8
        return ((0.0, top[1] + (foot[1] - top[1]) * f, top[0] + (foot[0] - top[0]) * f), .0104 + .0018 * swell,
                .0122 + .0034 * swell)

    def section(f, shrink=1.0, n=3):
        (cx, cy, cz), hw, hd = grip_at(f); hw *= shrink; hd *= shrink; rc = .0064 * shrink; pts = []
        for qx, qz, a0 in ((hw - rc, hd - rc, 0), (-(hw - rc), hd - rc, pi / 2), (-(hw - rc), -(hd - rc), pi), (hw - rc, -(hd - rc), 1.5 * pi)):
            pts += [(qx + rc * cos(a0 + pi / 2 * i / n), qz + rc * sin(a0 + pi / 2 * i / n)) for i in range(n + 1)]
        return [tuple(v + c for v, c in zip(_rotate(rot, (x, 0.0, z)), (cx, cy, cz))) for x, z in pts]
    wood.hull([section(0)] + [section(f) for f in (.25, .5, .7, .9)] + [section(.97, .96), section(1.0, .78)])
    for k in range(20):                                                    # the fine grooves, across both flanks
        f = .10 + .82 * k / 19; (cx, cy, cz), hw, hd = grip_at(f)
        for side in (-1, 1):
            half = hd - .0064 + .0018; x = side * (hw - .0001)
            a, b = _rotate(rot, (0, 0, -half)), _rotate(rot, (0, 0, half))
            wood.tube((x + a[0], cy + a[1], cz + a[2]), (x + b[0], cy + b[1], cz + b[2]), .00070, .00070, sides=3)
    # The lanyard ring under the butt, on its loop.
    body.box((0, 0, 0), (.0030, .0030, .0050), rot=rot, at=(0, -.0575, -.0690))
    body.profile(ring_outline(-.0697, -.0620, .0042, .0028, n=8), -.0007, .0007)
    # ---- the barrel and the flash hider
    body.tube((0, BARREL_Y, .0560), (0, BARREL_Y, .0884), .0105, .0105, sides=16)                        # shroud
    body.lathe((0, BARREL_Y, .0884), (0, BARREL_Y, .0981),                                              # finned ring
               ((0, .0110), (.03, .0121), (.28, .0121), (.30, .0107), (.42, .0107), (.44, .0121), (.68, .0121),
                (.70, .0107), (.82, .0107), (.84, .0121), (1, .0121)), sides=12)
    body.lathe((0, BARREL_Y, .0981), (0, BARREL_Y, .1285), ((0, .0134), (.04, .0142), (.96, .0142), (1, .0134)), sides=24)   # knurled collar
    body.lathe((0, BARREL_Y, .1285), (0, BARREL_Y, .1734), ((0, .0117), (.45, .0128), (.85, .0144), (1, .0150)), sides=16)   # hider
    bore(body, .1735, .0100, .0108)
    body.tube((0, BARREL_Y, .1733), (0, BARREL_Y, .1735), .0150, .0150, sides=16)    # its face, a hair proud (the muzzle)
    for row in range(6):                                                              # the holes: six rings of seven
        z = .1340 + .0068 * row; r = .0117 + (.0150 - .0117) * ((z - .1285) / .0449) ** 1.2
        for i in range(7):
            a = 2 * pi * (i + .5 * (row % 2)) / 7 + pi / 2
            wood.tube((r * .90 * cos(a), BARREL_Y + r * .90 * sin(a), z), (r * 1.02 * cos(a), BARREL_Y + r * 1.02 * sin(a), z),
                      .0017, .0017, sides=4)
    # ---- the scope: long ocular bell behind, knurled focus ring, slim tube, fatter front, elevation turret
    sa = lambda z, dy=0.0: (SCOPE_X, SCOPE_Y + dy, z)
    body.lathe(sa(-.0985), sa(-.0600), ((0, .0146), (.06, .0150), (.42, .0150), (.75, .0112), (1, .0100)), sides=16)
    body.lathe(sa(-.0600), sa(-.0405), ((0, .0124), (.06, .0132), (.94, .0132), (1, .0124)), sides=22)   # focus ring, knurled
    body.lathe(sa(-.0405), sa(.0960), ((0, .0080), (.50, .0078), (.501, .0098), (.97, .0098), (1, .0102)), sides=16)
    wood.tube(sa(.0960), sa(.0966), .0088, .0088, sides=16)                           # objective lens
    wood.tube(sa(-.0991), sa(-.0985), .0132, .0132, sides=16)                         # ocular lens
    body.tube(sa(.0395, .0090), sa(.0395, .0160), .0058, .0058, sides=12)             # elevation turret
    body.tube(sa(.0395, .0160), sa(.0395, .0196), .0066, .0062, sides=20)             # its knurled cap
    # Two rings round the tube on the mount's upright, each clamp with its screw on top.
    for z in (-.0215, .0165):
        body.tube(sa(z - .0048), sa(z + .0048), .0104, .0104, sides=16)
        body.box((SCOPE_X, SCOPE_Y + .0110, z), (.0064, .0030, .0080))
        body.tube((SCOPE_X, SCOPE_Y + .0125, z), (SCOPE_X, SCOPE_Y + .0140, z), .0026, .0026, sides=8)
    # ---- the mount, a flat plate on the frame's right flank: a bar with three knurled thumb discs, and an upright
    # with a window up to the rings.
    t = .0013
    body.profile(rounded(-.0650, .0472, .0192, .0364, .0080, n=3), MOUNT_X - t, MOUNT_X + t, bevel=.0005)
    for z0, z1 in ((-.0237, -.0179), (.0091, .0188)):                                 # the upright's posts
        body.profile(((z0, .0360), (z1, .0360), (z1, .0590), (z0, .0590)), MOUNT_X - t, MOUNT_X + t + .0006, bevel=.0005)
    body.profile(((-.0237, .0579), (.0188, .0579), (.0188, .0700), (-.0237, .0700)), MOUNT_X - t, MOUNT_X + t, bevel=.0005)
    for z, r in ((-.0451, .0090), (-.0046, .0078), (.0356, .0086)):
        body.lathe((MOUNT_X + t, .0285, z), (MOUNT_X + t + .0055, .0285, z),
                   ((0, r), (.62, r), (.70, r * .70), (.86, r * .64), (.90, r * .30), (1, r * .26)), sides=12)
    return {'body': body, 'magazine': floor, 'lumen': wood}


def groups():
    return {name: np.array(shape.triangles, 'f8').reshape(-1, 3, 3) for name, shape in blaster().items()}


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'blaster.obj')
    g = groups()
    allp = np.concatenate([t.reshape(-1, 3) for t in g.values()])
    header = ('# gunkata Blaster: our own model (kit/blaster_export.py). RAW UNITY MESH SPACE (left-handed, +Z muzzle, +Y up), metres;\n'
              '# use pw_meshpatch.py replace ... --no-flip --bone-map magazine=0,default=2\n'
              '# muzzle %.4f %.4f %.4f, length %.4f m\n' % (MUZZLE + (allp[:, 2].max() - allp[:, 2].min(),)))
    nv, nf = _m.write(g, out, header)
    print('tris', {k: len(v) for k, v in g.items()}, '| unique positions', nv, 'faces', nf)
    print('bounds min', allp.min(0).round(4), 'max', allp.max(0).round(4), 'size', (allp.max(0) - allp.min(0)).round(4))
    print('wrote', out)
