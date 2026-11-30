#!/usr/bin/env python3
"""magnum_export.py - build the kit's Magnum and write it as magnum.obj, in the mesh space of the game's default pistol.

  python magnum_export.py [out.obj]          (default: magnum.obj beside this file)

A big, blocky sci-fi service pistol of our own modelling. What it is in outline: a long flat receiver with a raised,
round-nosed hood over the barrel and a taller vented block at the back; a slotted lip under the muzzle; a thin
rail of a frame; a large square trigger guard made of thin bar, leaving the frame well forward and running back
to the foot of the grip; a big, slightly raked grip with a thumb shelf; and a long magazine standing well out of
the grip on a base plate. Modelled here from extruded outlines and boxes (pinned_models/modelkit.py). Nothing is
taken from any game.

The OBJ is written as boltgun.obj is: raw Unity mesh space (left-handed, +Z muzzle, +Y up, a face is seen from the
side cross(b-a, c-a) points to), in metres, for pw_meshpatch.py replace --no-flip --bone-map magazine=0,default=2.

Colour. A gun has one material, and its colours are the player's gun skin, not the mesh's: a frame tint, a base
tint and a pattern texture. The mesh only says which of the two each face takes, through its uv: uv (0, 1) is the
skin texture's dark corner, the frame tint (nine tenths of the default pistol is there); any other uv lies in the
pattern and takes the base tint through it. So the two finishes of this gun are two groups, not two colours:
  body      frame zone: grip, sight housing, trigger, ports and ribs (meant as the dark parts)
  magazine  frame zone, on the magazine bone, so it drops on a reload: the base plate and the magazine in the grip
  lumen     pattern zone, planar uv: the frame rail and the trigger guard (the light parts that stay still)
  slide     pattern zone, on the default pistol's SLIDE bone: the whole upper. It runs back and forward on each shot
            with the game's own slide animation, leaving the barrel standing in the frame
  slide_dark  frame zone, on the slide bone: the vents, seams, port and sights that ride on the upper
Under a plain one-colour skin the whole gun is one colour; which zone is the lighter one is the skin's choice.

Where things have to be, so that the gun sits in the hand and fires from the barrel (all in mesh space, read from
the default pistol's prefab): the hand is at GRIP, the stock barrel axis is at height BARREL_Y, and the game's
ammunition counter floats at AMMO, behind the upper. MUZZLE is this gun's own barrel end, on that axis; the gun
list in pw_gun.py moves the clone's muzzle points there.
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np                                    # noqa: E402
from pinned_models.modelkit import Shape              # noqa: E402

GRIP = (0.0, -0.021, -0.059)          # grip pivot of the default pistol: where the hand is
BARREL_Y = 0.052                      # its barrel axis
STOCK_MUZZLE = (0.0, 0.052, 0.106)    # its muzzle (TrueMuzzle / BulletSpawn)
AMMO = (0.0, 0.040, -0.100)           # the ammunition counter, facing back at the player
MUZZLE = (0.0, BARREL_Y, 0.112)       # the Magnum's barrel end: 6 mm in front of the stock pistol's
UV_CENTRE = np.array([0.0, 0.030, 0.027])   # mesh-space point mapped to uv (.5, .5) of the skin's pattern
UV_PER_M = 3.2                        # so the whole length of the gun lies inside the pattern


def magnum():
    """-> {'body': Shape, 'magazine': Shape, 'lumen': Shape}"""
    body, mag, steel, slide, slide_dark = Shape(), Shape(), Shape(), Shape(), Shape()
    W = .0165                                                                  # half width of the upper
    # The upper is the slide (the game moves it on each shot). Outlines are (z, y) and x is the extrusion: a long flat receiver; over the barrel a raised hood
    # with a rounded nose; at the back a taller block (the vented one); under the muzzle a lip with a slot above it.
    slide.profile(((-.098, .013), (-.098, .051), (-.092, .057), (-.046, .057), (-.041, .049), (.028, .049),
                   (.042, .066), (.098, .066), (.105, .061), (.107, .054), (.107, .036), (.099, .036), (.099, .030),
                   (.107, .030), (.107, .020), (.101, .013)), -W, W, bevel=.0025)
    # The frame: a thin rail under the receiver, from in front of the trigger guard to the back.
    steel.profile(((.054, .013), (.049, .002), (-.098, .002), (-.098, .013)), -.0150, .0150, bevel=.0015)
    # The trigger guard: a thin bar that leaves the frame well forward, drops almost straight and runs back to
    # the foot of the grip. A big square loop, open to the hand.
    steel.profile(((.043, .004), (.033, -.070), (-.040, -.070), (-.040, -.063), (.027, -.063), (.036, .004)),
                  -.0045, .0045, bevel=.0012)
    # Barrel crown in the hood's nose, and the slot under it.
    body.tube((0, BARREL_Y, .060), (0, BARREL_Y, MUZZLE[2]), .0085, .0078, sides=8)   # runs back inside the hood: it shows when the slide is back
    body.box((0, .033, .1050), (.0240, .0050, .0040))
    # The grip: a tapered slab, nearly upright, narrower than the receiver and stopping short of its back end, so
    # the vented block overhangs the hand. Its front edge is cut back under the
    # trigger guard for the second finger, its back swells into the palm, its foot is cut on a slant.
    body.profile(((-.030, .004), (-.030, -.004), (-.036, -.012), (-.039, -.058), (-.042, -.091), (-.062, -.089),
                  (-.082, -.085), (-.086, -.050), (-.087, -.018), (-.085, .004)), -.0150, .0150, bevel=.0050)
    for side in (-1, 1):                                   # a raised cheek on each side, the shape of the grip, set in from its edges
        body.profile(((-.044, -.012), (-.047, -.074), (-.076, -.071), (-.080, -.022), (-.077, -.006), (-.050, -.006)),
                     side * .0147, side * .0166, bevel=.0012)
    # Trigger: a curved blade close in front of the grip, its tip swept forward.
    body.profile(((-.016, .004), (-.007, .004), (-.003, -.010), (.005, -.024), (.001, -.027), (-.008, -.013)), -.0028, .0028)
    # Sights: a blade on the hood, a notch block on the rear.
    slide_dark.box((0, .0685, .090), (.0040, .0050, .0100), taper=(1, .5), top_shift=(0, -.002))
    for side in (-1, 1):
        slide_dark.box((side * .0080, .0595, -.090), (.0050, .0050, .0080))
    # Dark detail on the light metal.
    slide_dark.box((0, .0495, -.012), (.0200, .0012, .0300))                         # ejection port, on top
    for side in (-1, 1):
        for z in (-.089, -.081, -.073, -.065, -.057):                          # the vents of the rear block
            slide_dark.box((side * (W + .0001), .037, z), (.0012, .028, .0042))
        slide_dark.box((side * (W + .0001), .045, .074), (.0012, .0030, .0500))      # the hood's seam
        slide_dark.box((side * (W + .0001), .031, .010), (.0012, .0030, .0560))      # the receiver's groove
        slide_dark.box((side * (W + .0001), .020, -.010), (.0012, .0060, .0110))     # slide catch
        slide_dark.box((side * (W + .0001), .046, .036), (.0012, .0070, .0070))      # the hood's pin
    # Magazine: inside the grip and well out of its foot, on a base plate. On the magazine bone.
    mag.profile(((-.046, -.010), (-.076, -.010), (-.078, -.112), (-.049, -.112)), -.0095, .0095)
    mag.profile(((-.045, -.112), (-.082, -.112), (-.082, -.120), (-.045, -.120)), -.0115, .0115, bevel=.0020)
    return {'body': body, 'magazine': mag, 'lumen': steel, 'slide': slide, 'slide_dark': slide_dark}


def write(groups, path, header):
    """the OBJ, as bolter_export.py writes one: frame-zone groups at uv (0, 1), `lumen` projected flat into the
    skin's pattern along each face's dominant axis (UV_CENTRE, UV_PER_M), kept clear of the frame corner."""
    V, VN, VT = {}, {}, {}

    def idx(tab, key):
        key = tuple(np.round(key, 6) + 0.0)
        return tab.setdefault(key, len(tab) + 1)
    faces = []
    for g, tris in groups.items():
        for t in tris:
            n = np.cross(t[1] - t[0], t[2] - t[0]); ln = np.linalg.norm(n)
            if ln < 1e-12: continue
            n /= ln
            if g in ('lumen', 'slide'):
                u_ax, v_ax = [(2, 1), (2, 0), (0, 1)][int(np.argmax(np.abs(n)))]
                uv = np.clip(0.5 + (t[:, [u_ax, v_ax]] - UV_CENTRE[[u_ax, v_ax]]) * UV_PER_M, 0.08, 0.92)
            else:
                uv = np.tile([0.0, 1.0], (3, 1))
            faces.append((g, [(idx(V, p), idx(VT, q), idx(VN, n)) for p, q in zip(t, uv)]))
    with open(path, 'w') as f:
        f.write(header)
        for k in V: f.write('v %.6f %.6f %.6f\n' % k)
        for k in VT: f.write('vt %.6f %.6f\n' % k)
        for k in VN: f.write('vn %.6f %.6f %.6f\n' % k)
        cur = None
        for g, c in faces:
            if g != cur: f.write('g %s\n' % g); cur = g
            f.write('f ' + ' '.join('%d/%d/%d' % x for x in c) + '\n')
    return len(V), len(faces)


def groups():
    return {name: np.array(shape.triangles, 'f8').reshape(-1, 3, 3) for name, shape in magnum().items()}


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'magnum.obj')
    g = groups()
    allp = np.concatenate([t.reshape(-1, 3) for t in g.values()])
    header = ('# gunkata Magnum: our own model (kit/magnum_export.py). RAW UNITY MESH SPACE (left-handed, +Z muzzle, +Y up), metres;\n'
              '# use pw_meshpatch.py replace ... --no-flip --bone-map magazine=0,default=2\n'
              '# muzzle %.4f %.4f %.4f, length %.4f m\n' % (MUZZLE + (allp[:, 2].max() - allp[:, 2].min(),)))
    nv, nf = write(g, out, header)
    print('tris', {k: len(v) for k, v in g.items()}, '| unique positions', nv, 'faces', nf)
    print('bounds min', allp.min(0).round(4), 'max', allp.max(0).round(4), 'size', (allp.max(0) - allp.min(0)).round(4))
    print('wrote', out)
