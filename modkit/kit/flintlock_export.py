#!/usr/bin/env python3
"""flintlock_export.py - build the kit's Flintlock and write it as flintlock.obj, in the mesh space of the game's default pistol.

  python flintlock_export.py [out.obj]         (default: flintlock.obj beside this file)

An eighteenth-century sea-service flintlock pistol of our own modelling, the pistol of the age of sail. Its outline and
proportions are measured off side-on photographs of a British sea-service pistol shortened to the 9-inch barrel of
the 1801/16 regulation (406 mm overall, a .56 bore: 0.356 mm a pixel, the barrel 18.5 mm across at the muzzle), and
its lock off a French pistol of the same years; the scale is the photographs' own, so nothing is stretched. Where the
brief asks for the pirate-film pistol rather than the regulation one, it wins: the barrel is octagonal at the breech
behind a turned ring, and a brass band holds it to the fore-end near the muzzle.

What it is, from the muzzle back:
  * the barrel: round, slightly swelling to the breech ring, then eight flats to the breech, with its bore;
  * the walnut stock: a full fore-end under the barrel to the muzzle, its ramrod groove underneath, swelling round the
    lock, a slim wrist, then the long curve down into the bulbous butt; a brass band and a brass nose cap;
  * the ramrod: wood with a brass tip, in two brass pipes under the fore-end, held at its back end by the stock;
  * the lock on the right: the plate with its pointed tail, the swan-neck cock at full cock with the flint in its jaws
    and the jaw screw on top, the pan, the L-shaped frizzen standing over the pan, the frizzen spring under it,
    the lock screws;
  * on the left: the brass side plate under the two lock screws, and the long steel belt hook along the flank;
  * underneath: the brass trigger guard, its long front tang ending in a finial, its rear tang up the grip; a slim
    trigger; the brass butt cap with its ears up the grip.
Modelled from lofted sections, extruded outlines, lathed rings and boxes (pinned_models/modelkit.py). Nothing is taken
from any game or film.

Written as magnum_export.py writes its gun (same mesh space, groups and uv rule: read its docstring):
  body      frame zone: everything metal (the barrel, the lock, the brass furniture, the belt hook)
  lumen     pattern zone: the walnut stock and the ramrod's wooden shaft, so a two-tone skin sets the wood off
  magazine  frame zone, on the magazine bone: the ramrod (its shaft and brass tip). A muzzle-loader has no magazine; on
            a reload the game drops the magazine bone and brings it back, so the ramrod leaves its pipes and returns:
            the nearest thing to loading this gun can show.
  hammer    frame zone, on a bone of its own the kit adds (pw_gun.py, ACTION): the cock with its jaws, jaw screw and
            flint, turning about the cock's pivot (COCK_PIVOT, the X axis). The model is at full cock; fired, the cock
            has fallen COCK_FALL degrees forward, the flint over the opened pan.
  frizzen   frame zone, on a second bone of its own: the frizzen (pan cover and steel face) and its pivot screw,
            turning about FRIZZEN_PIVOT. The model is closed over the pan; fired, it is thrown FRIZZEN_OPEN degrees
            forward. The two angles are the pair at which the flint stays clear of the frizzen and the pan at every
            moment of the turn, with both moving together (test_guns.py checks it).
            The game's stock pistol scripts move the two on each shot: the hammer script that turns the hammer of the
            stock pistols that have one, and the slide's secondary animation that turns the stock Valiant m1868's
            cylinder (pw_gun.py, ACTION). The fired pose is their rest, as on every stock hammer: hammer down.
Nothing rides on the slide bone (it slides straight back 43 mm: a cock on it would slide off the lock plate).
The muzzle is the barrel's crown, on the stock barrel axis. Mesh space is left-handed with +X to the player's right,
so the lock side is +X. Where the game gives way: the hand (the grip pivot) sits in the front of the grip 73 mm under
the bore, as on the stock pistol, so the gun lies a little further forward in the hand than a real one; the butt is
42 mm across, not the photographs' 44, and the belt hook springs out only to 21.5 mm, to stay inside the 22 mm the
HUD beside the gun leaves.
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from math import atan2, cos, pi, sin           # noqa: E402
import numpy as np                             # noqa: E402
from pinned_models.modelkit import Shape       # noqa: E402
import magnum_export as _m                     # noqa: E402   (the shared OBJ writer)

GRIP = (0.0, -0.021, -0.059)          # where the hand is
BARREL_Y = 0.052                      # the stock barrel axis
AMMO = (0.0, 0.040, -0.100)           # the ammunition counter, behind the gun
# The photographs' pixels (the left side, muzzle to the left) to mesh space: S metres a pixel, HAND_PX the pixel the
# hand is at, AXIS_PX the bore's row.
S, HAND_PX, AXIS_PX = 0.000356, 1010.0, 469.0
MUZZLE_Z = -0.059 + (HAND_PX - 30.0) * S
MUZZLE = (0.0, BARREL_Y, round(MUZZLE_Z, 4))
BREECH_Z = -0.059 + (HAND_PX - 695.0) * S     # the barrel's back end
R_MUZZLE, R_BREECH = .0092, .0108             # the barrel's radius at the muzzle and before the breech ring
COCK_PIVOT = (0.0, BARREL_Y + .0035, BREECH_Z - .0305)   # the cock's pivot (the tumbler's axis), x on the gun's middle
COCK_FALL = 28.0                              # degrees the cock turns forward from full cock to fired, the flint over the pan
PAN_Z, PAN_Y = COCK_PIVOT[2] + .046, BARREL_Y + .0015       # the pan's middle
FRIZZEN_PIVOT = (0.0, PAN_Y - .0030, PAN_Z + .0120)         # the frizzen's pivot screw, in front of the pan
FRIZZEN_OPEN = 60.0                           # degrees the frizzen is thrown forward when fired, uncovering the pan


def px(x, y):
    """a point of the photographs (left side) -> (z, y) in mesh space"""
    return (-0.059 + (HAND_PX - x) * S, BARREL_Y - (y - AXIS_PX) * S)


def section(top, bottom, w, n=20, ex=2.6, x0=0.0):
    """a ring across the stock between two points of its outline (z, y), half width w: a rounded box (superellipse)."""
    (z1, y1), (z2, y2) = top, bottom
    cz, cy = (z1 + z2) / 2, (y1 + y2) / 2; uz, uy = (z1 - z2) / 2, (y1 - y2) / 2; out = []
    for k in range(n):
        t = 2 * pi * k / n
        c, s = cos(t), sin(t)
        a = np.sign(c) * abs(c) ** (2 / ex); b = np.sign(s) * abs(s) ** (2 / ex)
        out.append((x0 + w * b, cy + uy * a, cz + uz * a))
    return out


def ring_outline(cz, cy, r_out, r_in, a0, a1, n=12):
    """part of a flat ring (angles a0..a1, 0 = forward (+z), pi/2 = down) as one simple polygon (z, y)."""
    ang = [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]
    return [(cz + r_out * cos(a), cy - r_out * sin(a)) for a in ang] + [(cz + r_in * cos(a), cy - r_in * sin(a)) for a in reversed(ang)]


def strip(shape, path, width, thick, x_of, sides=4):
    """a flat bar along a path of (z, y) points, `width` in the (z, y) plane across the path, `thick` along x;
    x_of(i) gives the bar's middle x at point i."""
    rings = []
    for i, (z, y) in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        tz, ty = b[0] - a[0], b[1] - a[1]; ln = (tz * tz + ty * ty) ** .5; nz, ny = -ty / ln, tz / ln
        x = x_of(i); h = width / 2
        rings.append([(x - thick / 2, y + ny * h, z + nz * h), (x + thick / 2, y + ny * h, z + nz * h),
                      (x + thick / 2, y - ny * h, z - nz * h), (x - thick / 2, y - ny * h, z - nz * h)])
    shape.hull(rings)


def flintlock():
    """-> {'body': Shape, 'lumen': Shape, 'magazine': Shape, 'brass': Shape, 'wood_rod': Shape, 'hammer': Shape, 'frizzen': Shape}.
    'hammer' is the cock and 'frizzen' the frizzen (pan cover and face), each on a bone of its own. 'brass' goes into the
    body group (the frame zone) and is kept apart only for the pictures; so is 'wood_rod' (the ramrod's shaft, on the
    magazine bone)."""
    steel, wood, brass, rod, rod_tip, cock_, frizzen = Shape(), Shape(), Shape(), Shape(), Shape(), Shape(), Shape()
    # ---- the stock: sections across it, from the nose back round the curve into the butt (top / back point, bottom /
    # front point, half width). Under the barrel its top is the bore's row: the barrel lies half sunk in its channel.
    secs = [((45, 476), (45, 524), .0085), ((56, 476), (56, 529), .0090), ((150, 476), (150, 533), .0098),
            ((300, 476), (300, 540), .0104), ((450, 476), (450, 547), .0110), ((560, 474), (560, 554), .0118),
            ((620, 466), (620, 563), .0138), ((662, 452), (662, 572), .0152), ((700, 444), (700, 579), .0156),
            ((760, 445), (760, 589), .0156), ((815, 451), (818, 598), .0150), ((865, 466), (845, 604), .0143),
            ((915, 485), (875, 612), .0138), ((960, 510), (902, 628), .0142), ((1005, 540), (928, 650), .0152),
            ((1045, 570), (952, 674), .0164), ((1082, 602), (972, 702), .0178), ((1115, 632), (990, 730), .0192),
            ((1140, 652), (1005, 748), .0202)]
    cap = [((1160, 668), (1018, 762), .0208), ((1174, 690), (1035, 776), .0212), ((1176, 712), (1058, 786), .0208),
           ((1167, 735), (1084, 791), .0190), ((1151, 752), (1106, 790), .0150), ((1137, 763), (1121, 786), .0080)]
    rings = [section(px(*t), px(*b), w, ex=2.6 if i < 12 else 2.2) for i, (t, b, w) in enumerate(secs)]
    wood.hull(rings)
    brass.hull([section(px(*t), px(*b), w + .0004, ex=2.1) for t, b, w in secs[-1:] + cap])
    for side in (-1, 1):                                                    # the butt cap's ears up the grip
        brass.profile([px(1128, 645), px(1150, 660), px(1105, 712), px(1058, 704), px(1052, 692), px(1080, 690)],
                      side * .0176, side * .0194)
    # ---- the barrel: octagonal at the breech, a turned ring, then round to the muzzle; its bore
    oct_end = BREECH_Z + .046
    steel.lathe((0, BARREL_Y, BREECH_Z), (0, BARREL_Y, oct_end), ((0, .0122), (.04, .0124), (1, .0118)), sides=8)
    steel.lathe((0, BARREL_Y, oct_end), (0, BARREL_Y, oct_end + .012),
                ((0, .0124), (.2, .0128), (.8, .0128), (1, .0115)), sides=20)
    steel.lathe((0, BARREL_Y, oct_end + .012), (0, BARREL_Y, MUZZLE_Z - .0015),
                ((0, R_BREECH), (.5, (R_BREECH + R_MUZZLE) / 2 + .0002), (1, R_MUZZLE)), sides=20)
    steel.lathe((0, BARREL_Y, MUZZLE_Z - .0015), (0, BARREL_Y, MUZZLE_Z), ((0, R_MUZZLE + .0004), (1, R_MUZZLE)), sides=20)
    _m_bore(steel, MUZZLE_Z, .016, .0071)
    steel.box((0, BARREL_Y + R_MUZZLE + .0011, MUZZLE_Z - .012), (.0016, .0024, .0045))          # the blade front sight
    steel.box((0, BARREL_Y + .0123, BREECH_Z + .004), (.0090, .0020, .0080))                     # the breech tang's top
    steel.box((0, BARREL_Y + .0060, BREECH_Z - .022), (.0080, .0016, .0400), taper=(.7, 1))       # the tang along the wrist
    # ---- the brass band round barrel and fore-end, and the nose cap
    zb = MUZZLE_Z - .052
    brass.lathe((0, BARREL_Y - .0045, zb - .009), (0, BARREL_Y - .0045, zb + .009),
                ((0, .0146), (.12, .0152), (.88, .0152), (1, .0146)), sides=20, squash=.86)
    brass.hull([section(px(44, 476), px(44, 523), .0088), section(px(55, 476), px(55, 528), .0093)])
    # ---- the ramrod in its groove under the fore-end: on the magazine bone. Two brass pipes and the tail pipe hold it.
    ry = px(0, 541)[1]; rz0, rz1 = px(640, 0)[0], MUZZLE_Z - .0055
    rod.tube((0, ry, rz0), (0, ry, rz1 - .016), .0038, .0039, sides=10)
    rod_tip.lathe((0, ry, rz1 - .016), (0, ry, rz1), ((0, .0041), (.1, .0047), (.9, .0047), (1, .0040)), sides=12)
    for zz, ln in ((px(265, 0)[0], .024), (px(455, 0)[0], .020)):
        brass.lathe((0, ry, zz - ln / 2), (0, ry, zz + ln / 2), ((0, .0054), (.15, .0058), (.85, .0058), (1, .0054)), sides=12)
    brass.lathe((0, ry + .0005, px(660, 0)[0]), (0, ry + .0005, px(610, 0)[0]), ((0, .0050), (.3, .0064), (1, .0058)), sides=12)
    # ---- the trigger guard: the bow, the long front tang to its finial, the rear tang up the grip
    gz, gy = px(795, 622)
    bow = ring_outline(gz, gy, .0162, .0118, -0.55, pi + 0.35, n=18)
    brass.profile(bow, -.0034, .0034, bevel=.0008)
    front = [px(745, 583), px(700, 578), px(640, 566), px(580, 558), px(530, 556)]
    strip(brass, front, .0060, .0050, lambda i: 0.0)
    brass.lathe((0,) + tuple(reversed(px(512, 556))), (0,) + tuple(reversed(px(536, 556))), ((0, .0010), (.35, .0034), (.7, .0026), (1, .0030)), sides=8)
    rear = [px(842, 603), px(870, 609), px(905, 622), px(930, 640)]
    strip(brass, rear, .0060, .0046, lambda i: 0.0)
    brass.tube((0,) + tuple(reversed(px(930, 640))), (0,) + tuple(reversed(px(944, 652))), .0028, .0012, sides=8)
    # the trigger: a slim blade curving forward at its tip
    steel.profile([px(796, 583), px(806, 583), px(806, 612), px(805, 640), px(800, 655), px(794, 652), px(797, 630), px(796, 608)],
                  -.0014, .0014)
    # ---- the right side: the lock (cock at full cock, flint, frizzen standing over the pan, springs, screws)
    xs = .0150                                                           # the stock's flank under the lock plate
    pivot = (COCK_PIVOT[2], COCK_PIVOT[1])

    def L(dz, dy):                                                       # a point of the lock (mm from the cock's pivot)
        return (pivot[0] + dz / 1000, pivot[1] + dy / 1000)
    plate = [L(-41, -18), L(-30, -12), L(-17, -8), L(-8, -6), L(10, -7), L(30, -9), L(60, -10), L(88, -11), L(97, -14),
             L(97, -21), L(90, -25), L(60, -26), L(25, -26), L(-10, -24), L(-28, -22)]
    steel.profile(plate, xs - .0010, xs + .0022, bevel=.0006)
    # the cock: swan neck from the tumbler round the pivot up to the lower jaw, the upper jaw, the jaw screw, the flint
    cock = [L(-13, -2), L(-11, -9), L(-4, -13), L(5, -12), L(11, -7), L(14, 1), L(15, 7), L(18, 11), L(23, 14),
            L(33, 15), L(34, 21.5), L(12, 21.5), L(6, 19), L(0, 15), L(-4, 11), L(-8, 7.5), L(-12, 3)]
    cock_.profile(cock, xs + .0016, xs + .0050, bevel=.0006)
    cock_.lathe((xs + .0014, L(0, 0)[1], L(0, 0)[0]), (xs + .0058, L(0, 0)[1], L(0, 0)[0]),
                ((0, .0080), (.7, .0080), (.85, .0068), (1, .0045)), sides=16)
    cock_.profile([L(9, 25.5), L(33, 25.5), L(34, 29.5), L(27, 31), L(13, 30.5), L(5, 31.5), L(4, 28.5)], xs + .0016, xs + .0050, bevel=.0005)
    cock_.tube((xs + .0033, L(22, 17)[1], L(22, 17)[0]), (xs + .0033, L(22, 40)[1], L(22, 40)[0]), .0017, .0017, sides=8)
    cock_.lathe((xs + .0033, L(22, 39)[1], L(22, 39)[0]), (xs + .0033, L(22, 47)[1], L(22, 47)[0]),
                ((0, .0018), (.25, .0033), (.6, .0034), (1, .0014)), sides=10)
    cock_.profile([L(15, 21.5), L(38, 22), L(39, 25), L(15, 25.5)], xs + .0010, xs + .0056)        # the flint
    # the pan beside the touch hole, the frizzen (pan cover and face, leaning forward), its pivot and its spring
    pz, py = PAN_Z, PAN_Y
    steel.box((xs - .0005, py - .0018, pz), (.0090, .0050, .0170))
    face_x0, face_x1 = .0095, .0185
    frizzen.profile([(pz - .0080, py + .0010), (pz + .0085, py + .0010), (pz + .0085, py + .0034), (pz - .0080, py + .0034)],
                    face_x0, face_x1)
    face = [(pz - .0080, py + .0010), (pz - .0015, py + .0010), (pz + .0040, py + .0160), (pz + .0110, py + .0285),
            (pz + .0180, py + .0375), (pz + .0185, py + .0415), (pz + .0115, py + .0410), (pz + .0035, py + .0320),
            (pz - .0045, py + .0185)]
    frizzen.profile(face, face_x0, face_x1, bevel=.0004)
    frizzen.tube((xs + .0010, py - .0030, pz + .0120), (xs + .0040, py - .0030, pz + .0120), .0032, .0032, sides=10)
    spring = [L(50, -14), L(95, -13), L(97, -16), L(95, -19), L(52, -18)]
    steel.profile(spring, xs + .0020, xs + .0040, bevel=.0004)
    for dz, dy, r in ((-14, -14, .0028), (70, -21, .0030), (88, -16, .0024)):              # lock screws
        p = L(dz, dy); steel.lathe((xs + .0020, p[1], p[0]), (xs + .0034, p[1], p[0]), ((0, r), (.6, r), (1, r * .7)), sides=10)
    # ---- the left side: the brass side plate under the lock screws, the belt hook along the flank
    side = [px(690, 545), px(720, 538), px(760, 541), px(800, 548), px(835, 552), px(852, 548), px(858, 556),
            px(842, 566), px(800, 563), px(760, 560), px(720, 562), px(690, 558), px(672, 552)]
    brass.profile(side, -xs - .0016, -xs + .0008, bevel=.0004)
    for x_, y_ in ((738, 515), (700, 552)):                                 # the two lock screws' heads
        p = px(x_, y_); steel.lathe((-xs - .0010, p[1], p[0]), (-xs - .0030, p[1], p[0]), ((0, .0032), (.6, .0032), (1, .0022)), sides=10)
    hook = [px(x_, y_) for x_, y_ in ((728, 516), (690, 514), (620, 512), (540, 510), (460, 508), (400, 507), (365, 507), (352, 511))]
    out_x = lambda i: -(xs + .0012) - max(0.0, (i - 2) / 5.0) ** 1.6 * .0040
    strip(steel, hook, .0098, .0022, out_x)
    p = px(352, 511); steel.tube((out_x(7) - .0005, p[1], p[0]), (out_x(7) + .0005, p[1], p[0]), .0049, .0049, sides=12)
    return {'body': steel, 'lumen': wood, 'brass': brass, 'wood_rod': rod, 'magazine': rod_tip, 'hammer': cock_, 'frizzen': frizzen}


def _m_bore(shape, z_face, depth, r, sides=14):
    """the bore into the muzzle's face, as blaster_export.bore does (its own copy: the barrel axis is the same)."""
    ring = lambda z: [(r * cos(2 * pi * i / sides), BARREL_Y + r * sin(2 * pi * i / sides), z) for i in range(sides)]
    a, b = ring(z_face + .00005), ring(z_face - depth)
    for i in range(sides):
        j = (i + 1) % sides; mid = (0, BARREL_Y, z_face - depth / 2)
        quad = (a[i], a[j], b[j], b[i]); c = tuple(sum(p[k] for p in quad) / 4 for k in range(3))
        shape.polygon(quad, outward=tuple(mid[k] - c[k] for k in range(3)))
    shape.polygon(b, outward=(0, 0, 1))


def parts():
    """the model's parts by what they are (for the pictures): steel, brass, wood, ramrod (shaft), ramrod tip"""
    return flintlock()


def groups():
    p = flintlock()
    body = Shape(); body.triangles = p['body'].triangles + p['brass'].triangles
    mag = Shape(); mag.triangles = p['magazine'].triangles
    # the ramrod's shaft is wood, but it rides with the tip on the magazine bone: it is in the magazine group, and the
    # uv of its faces puts it in the pattern zone (see write below)
    return {'body': body, 'lumen': p['lumen'], 'magazine': mag, 'rod': p['wood_rod'], 'hammer': p['hammer'], 'frizzen': p['frizzen']}


def as_arrays(g):
    return {name: np.array(shape.triangles, 'f8').reshape(-1, 3, 3) for name, shape in g.items()}


def write(g, path, header):
    """magnum_export.write, with the ramrod's shaft in the magazine group at pattern-zone uv: the shared writer gives
    pattern uv to its 'slide' group, so the shaft is written as that and its group renamed (no slide in this gun)."""
    arrs = as_arrays(g)
    nv, nf = _m.write({'body': arrs['body'], 'lumen': arrs['lumen'], 'magazine': arrs['magazine'], 'slide': arrs['rod'],
                       'hammer': arrs['hammer'], 'frizzen': arrs['frizzen']}, path, header)
    with open(path) as f: text = f.read()
    assert text.count('\ng slide\n') == 1
    with open(path, 'w') as f: f.write(text.replace('\ng slide\n', '\ng magazine\n'))
    return nv, nf


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'flintlock.obj')
    g = groups(); arrs = as_arrays(g)
    allp = np.concatenate([t.reshape(-1, 3) for t in arrs.values()])
    header = ('# gunkata Flintlock: our own model (kit/flintlock_export.py). RAW UNITY MESH SPACE (left-handed, +Z muzzle, +Y up), metres;\n'
              '# use pw_meshpatch.py replace ... --no-flip --bone-map magazine=0,hammer=4,frizzen=5,default=2 (bones 4, 5: the kit adds them)\n'
              '# muzzle %.4f %.4f %.4f, length %.4f m\n' % (MUZZLE + (allp[:, 2].max() - allp[:, 2].min(),)))
    nv, nf = write(g, out, header)
    print('tris', {k: len(v) for k, v in arrs.items()}, '| unique positions', nv, 'faces', nf)
    print('bounds min', allp.min(0).round(4), 'max', allp.max(0).round(4), 'size', (allp.max(0) - allp.min(0)).round(4))
    print('wrote', out)
