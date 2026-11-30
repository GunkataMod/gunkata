#!/usr/bin/env python3
"""magnum_export.py - build the kit's Magnum and write it as magnum.obj, in the mesh space of the game's default pistol.

  python magnum_export.py [out.obj]          (default: magnum.obj beside this file)

A big, front-heavy scoped sci-fi sidearm of our own design. What it is in outline: a long, tall, flat-sided slab
of an upper that runs well forward of the hand; under the barrel the frame carries on as a deep block almost to
the muzzle, so the nose is a tall face in two tiers; a large angular hand guard that leaves that block in front
of the trigger, drops and sweeps back into the foot of the grip, closing a loop round the whole hand; a low boxy
sight housing built onto the rear half of the upper, with a lens face at each end; a long, thick, steeply raked
grip on a flared base plate. Modelled here from extruded outlines and boxes (pinned_models/modelkit.py). Nothing
is taken from any game.

The OBJ is written as boltgun.obj is: raw Unity mesh space (left-handed, +Z muzzle, +Y up, a face is seen from the
side cross(b-a, c-a) points to), in metres, for pw_meshpatch.py replace --no-flip --bone-map magazine=0,default=2.

Colour. A gun has one material, and its colours are the player's gun skin, not the mesh's: a frame tint, a base
tint and a pattern texture. The mesh only says which of the two each face takes, through its uv: uv (0, 1) is the
skin texture's dark corner, the frame tint (nine tenths of the default pistol is there); any other uv lies in the
pattern and takes the base tint through it. So the two finishes of this gun are two groups, not two colours:
  body      frame zone: grip, sight housing, trigger, ports and ribs (meant as the dark parts)
  magazine  frame zone, on the magazine bone, so it drops on a reload: the base plate and the magazine in the grip
  lumen     pattern zone, planar uv: the upper, the frame block, the hand guard and the two lenses (the light parts)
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
MUZZLE = (0.0, BARREL_Y, 0.152)       # the Magnum's barrel end: 4.6 cm in front of the stock pistol's
UV_CENTRE = np.array([0.0, 0.030, 0.027])   # mesh-space point mapped to uv (.5, .5) of the skin's pattern
UV_PER_M = 3.2                        # so the whole length of the gun lies inside the pattern


def magnum():
    """-> {'body': Shape, 'magazine': Shape, 'lumen': Shape}"""
    body, mag, steel = Shape(), Shape(), Shape()
    # The upper: one long, tall, flat-sided slab. Outlines are (z, y); x is the extrusion.
    steel.profile(((-.096, .034), (-.096, .068), (-.091, .072), (.144, .072), (.150, .066), (.150, .034)),
                  -.0165, .0165, bevel=.0025)
    # The frame under it: shallow over the hand, then a deep block under the barrel almost to the muzzle, so the
    # nose is two tiers. The tang reaches back over the hand.
    steel.profile(((-.098, .034), (.143, .034), (.143, .010), (.133, -.001), (.014, -.001), (.004, .016),
                   (-.086, .016), (-.098, .027)), -.0176, .0176, bevel=.0025)
    # The hand guard: out of the block in front of the trigger, down, and swept back into the foot of the grip.
    steel.profile(((.051, .004), (.045, -.054), (.017, -.088), (-.044, -.093),
                   (-.050, -.073), (.008, -.077), (.031, -.047), (.036, .004)), -.0100, .0100)
    # Barrel: a dark crown in the upper tier of the nose.
    body.tube((0, BARREL_Y, .148), (0, BARREL_Y, MUZZLE[2]), .0100, .0092, sides=8)
    # Long, thick, steeply raked grip, centred on the hand at GRIP.
    body.profile(((-.015, .018), (-.079, .018), (-.110, -.078), (-.046, -.078)), -.0172, .0172, bevel=.0045)
    # Trigger blade.
    body.profile(((-.003, .018), (.006, .018), (.003, -.012), (-.003, -.012)), -.0030, .0030)
    # The sight: a low box built onto the rear half of the upper, narrower than it, sloped at the front.
    body.profile(((-.090, .0715), (-.090, .090), (-.083, .095), (.000, .095), (.019, .083), (.019, .0715)),
                 -.0120, .0120, bevel=.0025)
    steel.box((0, .0835, -.0905), (.0150, .0100, .0014))                     # lens face towards the player
    steel.box((0, .0775, .0192), (.0130, .0070, .0014))                      # lens face towards the target
    body.box((0, .0745, .138), (.0050, .0050, .0100), taper=(1, .5), top_shift=(0, -.002))      # front sight
    # Dark detail on the light parts: cocking ribs, the ejection port, a groove along the block.
    for side in (-1, 1):
        for z in (-.080, -.071, -.062):
            body.box((side * .0166, .050, z), (.0012, .024, .0045))
        body.box((side * .0166, .061, .060), (.0012, .012, .0420))
        body.box((side * .0177, .0170, .082), (.0012, .0035, .0980))
    # Magazine: the body inside the grip and the flared base plate under it. On the magazine bone.
    mag.profile(((-.027, .000), (-.073, .000), (-.097, -.078), (-.051, -.078)), -.0105, .0105)
    mag.profile(((-.043, -.078), (-.113, -.078), (-.119, -.093), (-.040, -.093)), -.0195, .0195, bevel=.0040)
    return {'body': body, 'magazine': mag, 'lumen': steel}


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
            if g == 'lumen':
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
