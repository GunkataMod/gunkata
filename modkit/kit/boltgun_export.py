#!/usr/bin/env python3
"""boltgun_export.py - build the kit's gun-case Boltgun and write it as boltgun_mk2.obj, in the mesh space of the game's default pistol.

  python boltgun_export.py [out.obj]         (default: boltgun_mk2.obj beside this file)

(boltgun.obj, from bolter_export.py, is the first Boltgun: the long rifle the legacy pistol-swap build still uses.)

A short, brutally square gothic sci-fi boltgun of our own modelling. What it is in outline: a deep, wide, slab-sided
casing; armour plates stepped down along the top towards the front; a fat round muzzle brake with a port in each
side, standing out of the casing's face over a lug; an ejection port cut into the top and the right flank; big
rivets and a clamp plate on the flanks; a box magazine in FRONT of the trigger, standing well below the casing;
and a raked pistol grip with a flared heel at the back. Modelled from extruded outlines, boxes and tubes
(pinned_models/modelkit.py). Nothing is taken from any game.

Written exactly as magnum_export.py writes its gun (same mesh space, groups and uv rule: read its docstring):
  body      frame zone: muzzle brake, rivets, port, clamp, grip, trigger (meant as the dark parts)
  magazine  frame zone, on the magazine bone, so it drops on a reload
  lumen     pattern zone: the casing, its plates, the lug and the guard (the parts that take the skin's base tint)
The muzzle is the default pistol's own (the gun list leaves the clone's muzzle points where they are).
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np                                    # noqa: E402
from pinned_models.modelkit import Shape              # noqa: E402
import magnum_export as _m                            # noqa: E402   (the shared OBJ writer)

GRIP = (0.0, -0.021, -0.059)          # where the hand is
BARREL_Y = 0.052
MUZZLE = (0.0, BARREL_Y, 0.106)       # the default pistol's muzzle
W = .0165                             # half width of the casing (the HUD beside the gun allows 22 mm with the rivets)


def boltgun():
    """-> {'body': Shape, 'magazine': Shape, 'lumen': Shape}"""
    body, mag, steel = Shape(), Shape(), Shape()
    # The casing, outline (z, y): sloped at the back, flat on top, stepping down twice towards the face.
    steel.profile(((-.098, .012), (-.098, .060), (-.088, .076), (.016, .076), (.016, .070), (.036, .070),
                   (.036, .064), (.060, .064), (.060, .012)), -W, W, bevel=.0030)
    # Armour plates lying on the steps and a rail on the back half of the top.
    for z0, z1, y in ((-.004, .016, .076), (.018, .036, .070), (.040, .060, .064)):
        steel.box((0, y + .0020, (z0 + z1) / 2), (2 * W + .006, .0040, z1 - z0 - .004))
    steel.profile(((-.086, .076), (-.084, .083), (-.036, .083), (-.032, .076)), -.0090, .0090, bevel=.0015)
    # The lug under the barrel and the lower frame the grip and the guard hang from.
    steel.profile(((.036, .012), (.036, -.004), (.076, -.004), (.082, .004), (.082, .034), (.060, .034), (.060, .012)),
                  -.0150, .0150, bevel=.0020)
    steel.profile(((-.096, .012), (-.096, .002), (-.004, .002), (-.004, .012)), -.0150, .0150, bevel=.0015)
    # Trigger guard: a heavy square stirrup, closed by the magazine well in front.
    steel.profile(((-.004, .002), (-.004, -.036), (-.046, -.036), (-.046, -.029), (-.011, -.029), (-.011, .002)),
                  -.0070, .0070, bevel=.0012)
    # Muzzle brake: fat, round, standing proud of the casing's face; a dark bore, and a port in each side.
    body.tube((0, BARREL_Y, .054), (0, BARREL_Y, .100), .0195, .0195, sides=10)
    body.tube((0, BARREL_Y, .100), (0, BARREL_Y, MUZZLE[2]), .0195, .0165, sides=10)
    steel.tube((0, BARREL_Y, .1055), (0, BARREL_Y, .1068), .0118, .0118, sides=10)                # the crown's lip
    for side in (-1, 1):
        steel.tube((side * .0150, BARREL_Y, .082), (side * .0205, BARREL_Y, .082), .0075, .0075, sides=8)
    # Ejection port: across the top and down the right flank.
    body.box((.004, .0768, -.014), (.0260, .0016, .0400))
    body.box((W + .0002, .064, -.014), (.0014, .0200, .0400))
    # Rivets, the clamp plate and the selector on both flanks.
    for side in (-1, 1):
        for z, y, r in ((-.078, .046, .0085), (-.044, .028, .0075), (-.068, .021, .0036), (-.058, .021, .0036),
                        (.004, .020, .0036), (-.090, .066, .0030), (.050, .056, .0030)):
            body.tube((side * (W - .001), y, z), (side * (W + .0022), y, z), r, r * .85, sides=8)
        body.box((side * (W + .0016), .030, .046), (.0040, .0420, .0160))                         # clamp plate
        steel.tube((side * (W + .003), .044, .046), (side * (W + .0048), .044, .046), .0034, .0030, sides=6)
        body.box((side * (W + .0002), .052, -.022), (.0012, .0030, .0700))                         # the casing's seam
        for i in range(5):                                                                          # ribbed catch over the magazine
            body.box((side * .0152, .0005 - i * .0052, .0000), (.0012, .0026, .0100))
    # Sights.
    body.box((0, .0855, -.078), (.0100, .0050, .0060)); body.box((0, .0675, .054), (.0040, .0070, .0080), taper=(1, .5))
    # The grip: raked, with a flared heel. Centred on the hand at GRIP.
    body.profile(((-.038, .004), (-.092, .004), (-.103, -.034), (-.120, -.078), (-.112, -.094), (-.070, -.088),
                  (-.064, -.058), (-.050, -.028)), -.0165, .0165, bevel=.0045)
    for side in (-1, 1):                                                                            # finger ribs
        for y in (-.022, -.038, -.054):
            steel.box((side * .0167, y, -.066 + (y + .022) * .38), (.0010, .0050, .0200), rot=None)
    # Trigger.
    body.profile(((-.022, .002), (-.014, .002), (-.017, -.012), (-.023, -.024), (-.028, -.021), (-.023, -.011)), -.0030, .0030)
    # The box magazine, in front of the trigger: deep, wide, with a stepped foot. On the magazine bone.
    mag.profile(((.000, .008), (.046, .008), (.046, -.058), (.000, -.058)), -.0140, .0140, bevel=.0015)
    mag.profile(((-.004, -.058), (.050, -.058), (.050, -.066), (.040, -.074), (.006, -.074), (-.004, -.066)), -.0160, .0160, bevel=.0020)
    return {'body': body, 'magazine': mag, 'lumen': steel}


def groups():
    return {name: np.array(shape.triangles, 'f8').reshape(-1, 3, 3) for name, shape in boltgun().items()}


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'boltgun_mk2.obj')
    g = groups()
    allp = np.concatenate([t.reshape(-1, 3) for t in g.values()])
    header = ('# gunkata Boltgun: our own model (kit/boltgun_export.py). RAW UNITY MESH SPACE (left-handed, +Z muzzle, +Y up), metres;\n'
              '# use pw_meshpatch.py replace ... --no-flip --bone-map magazine=0,default=2\n'
              '# muzzle %.4f %.4f %.4f, length %.4f m\n' % (MUZZLE + (allp[:, 2].max() - allp[:, 2].min(),)))
    nv, nf = _m.write(g, out, header)
    print('tris', {k: len(v) for k, v in g.items()}, '| unique positions', nv, 'faces', nf)
    print('bounds min', allp.min(0).round(4), 'max', allp.max(0).round(4), 'size', (allp.max(0) - allp.min(0)).round(4))
    print('wrote', out)
