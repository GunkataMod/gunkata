#!/usr/bin/env python3
"""lasersword_export.py - build the kit's Laser Sword and write it as lasersword.obj, in the mesh space of the game's
stock sword ("melee_sword": blade along +Y, the hand round the grip below the origin).

  python lasersword_export.py [out.obj]         (default: lasersword.obj beside this file)

A low-polygon model of our own of the classic hero's laser sword of the first space-opera film, whose hilt was a
press camera's three-cell flash handle. Modelled from reference pictures at true size, nothing taken from any game
or film: hilt 0.275 m, blade 0.88 m.

From the pommel up:
  * the bottom cap, a little wider than the tube, with the D-ring hanging off a tab on its back edge;
  * the grip: the chromed tube (38 mm across) with seven black T-track strips running lengthwise round its lower
    third, where the hand is;
  * the clamp: a band round the tube with the clamp box standing out of its front, a short bar of lit dots set in
    the box's face, and the clamp lever along its right side;
  * the neck, with the red button standing out of its front just above the clamp;
  * the emitter shroud: a wider cup whose rim is cut on a slant, high at the back and low at the front;
  * the blade: a round core tube with a rounded tip inside a slightly wider outer sleeve, so it reads as a glowing
    beam.

Groups, and what the gun list (kit/pw_gun.py, SUBMESHES) does with them:
  body     frame zone of the gun skin (uv 0, 1): the chromed tube, caps, clamp band and lever, emitter, D-ring
  lumen    pattern zone of the gun skin: the T-tracks and the clamp box (meant as the black parts)
  core     the blade's core, and the clamp's lit dots: a fixed, unlit, near-white blue
  glow     the blade's outer sleeve: a fixed, see-through blue
  button   the red button: a fixed, unlit red
Mesh space is left-handed (+X right, +Y along the blade, +Z the front of the hand), as the stock sword's mesh.
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from math import cos, pi, sin                         # noqa: E402
import numpy as np                                    # noqa: E402
from pinned_models.modelkit import Shape              # noqa: E402
import magnum_export as _m                            # noqa: E402   (the shared OBJ writer)

R = .0190                     # the tube's radius (a 38 mm tube)
BOTTOM, TOP = -.1250, .1500   # the hilt's ends: 0.275 m
GRIP_FROM, GRIP_TO = -.1110, -.0200      # the T-tracks: the lower third, where the hand is
CLAMP_FROM, CLAMP_TO = -.0020, .0500     # the clamp band
EMITTER_FROM = .1040                     # the shroud's foot
BLADE_FROM, BLADE_TIP = .1380, TOP + .8800
SIDES = 16                                # round parts
HAND = (0.0, -.0650, 0.0)                 # the middle of the grip
DEFLECT_AT = .5950                        # the middle of the blade, along +Y: where the gun list puts the DeflectPivot


def ring(y, r, sides=SIDES, top=None):
    """points of a circle round the Y axis at height y; top(angle) gives a height per point instead (a slanted rim)."""
    return [(r * cos(t), (top(t) if top else y), r * sin(t)) for t in (i * 2 * pi / sides + pi / sides for i in range(sides))]


def quad_strip(shape, a, b, inward=False):
    """faces between two rings of equal count, facing away from the Y axis (or toward it)."""
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        mid = [(a[i][k] + a[j][k] + b[i][k] + b[j][k]) / 4 for k in range(3)]
        out = (mid[0], 0.0, mid[2]) if not inward else (-mid[0], 0.0, -mid[2])
        shape.polygon((a[i], a[j], b[j]), out); shape.polygon((a[i], b[j], b[i]), out)


def laser_sword():
    """-> {'body', 'lumen', 'core', 'glow', 'button': Shape}"""
    body, lumen, core, glow, button = Shape(), Shape(), Shape(), Shape(), Shape()
    up = lambda y: (0.0, y, 0.0)
    # bottom cap and the tube
    body.lathe(up(BOTTOM), up(BOTTOM + .0110), ((0, .0170), (.25, .0205), (1, .0205)), sides=SIDES)
    body.tube(up(BOTTOM + .0110), up(EMITTER_FROM), R, R, sides=SIDES)
    body.tube(up(GRIP_TO + .0015), up(GRIP_TO + .0075), R + .0009, R + .0009, sides=SIDES)        # the ring above the grip
    # the D-ring: a tab on the cap's back edge and a D of round wire hanging below it, in the Y-Z plane
    body.box((0, BOTTOM - .0020, -.0150), (.0060, .0060, .0060))
    cy, cz, rd = BOTTOM - .0050, -.0150, .0105                                 # the D: a bar on top, a half circle below
    d_pts = [(0.0, cy - rd * sin(a), cz + rd * cos(a)) for a in np.linspace(0, pi, 9)]
    for p, q in zip(d_pts + d_pts[:0], d_pts[1:] + d_pts[:1]):
        body.tube(p, q, .0018, .0018, sides=6)
    # the seven T-tracks: a stem out of the tube and a wider cap on it, running along the grip
    for k in range(7):
        t = 2 * pi * k / 7 + pi / 7
        c, s = cos(t), sin(t)
        rot = [[c, 0, -s], [0, 1, 0], [s, 0, c]]                                 # local +X -> radial direction
        lumen.box((R + .0013, 0, 0), (.0026, GRIP_TO - GRIP_FROM, .0030), rot=rot, at=up((GRIP_FROM + GRIP_TO) / 2))
        lumen.box((R + .0034, 0, 0), (.0016, GRIP_TO - GRIP_FROM, .0074), rot=rot, at=up((GRIP_FROM + GRIP_TO) / 2))
    # the clamp: a band, the box out of its front (-Z), the lit dots in the box's face, the lever on its right (+X)
    body.tube(up(CLAMP_FROM), up(CLAMP_TO), R + .0024, R + .0024, sides=SIDES)
    lumen.box((0, (CLAMP_FROM + CLAMP_TO) / 2, -(R + .0075)), (.0170, CLAMP_TO - CLAMP_FROM - .0040, .0130))
    for k in range(6):
        core.box((0, .0110 + .0054 * k, -(R + .0143)), (.0042, .0034, .0012))
    body.box((R + .0040, (CLAMP_FROM + CLAMP_TO) / 2 + .0030, 0), (.0030, CLAMP_TO - CLAMP_FROM + .0060, .0090))
    body.box((R + .0060, CLAMP_TO + .0035, 0), (.0040, .0050, .0070))          # the lever's lip
    # the red button on the neck's front, with a collar round it
    body.tube((0, .0700, -(R - .0010)), (0, .0700, -(R + .0030)), .0058, .0058, sides=10)
    button.tube((0, .0700, -(R + .0030)), (0, .0700, -(R + .0068)), .0042, .0036, sides=10)
    # the emitter shroud: a wider cup, its rim cut on a slant (high at the back, +Z, low at the front, -Z)
    rim_h = lambda t: .1370 + .0130 * sin(t)
    outer_foot, outer_rim = ring(EMITTER_FROM, R + .0026), ring(0, R + .0026, top=rim_h)
    inner_rim, inner_deep = ring(0, R - .0010, top=rim_h), ring(.1200, R - .0010)
    quad_strip(body, outer_foot, outer_rim)
    quad_strip(body, inner_deep, inner_rim, inward=True)
    for i in range(SIDES):                                                     # the rim's top face
        j = (i + 1) % SIDES
        body.polygon((outer_rim[i], outer_rim[j], inner_rim[j], inner_rim[i]), (0, 1, 0))
    body.polygon(inner_deep[::-1], (0, 1, 0))                                  # the cup's floor
    body.tube(up(EMITTER_FROM - .0040), up(EMITTER_FROM), R + .0010, R + .0026, sides=SIDES)   # the step up to it
    # the blade: the core with a rounded tip, inside a slightly wider sleeve with its own rounded tip
    core.tube(up(BLADE_FROM - .0120), up(BLADE_TIP - .0105), .0105, .0105, sides=SIDES)
    core.dome(up(BLADE_TIP - .0105), (.0105, .0105, .0105), sides=SIDES, bands=3, sweep=90)
    glow.tube(up(BLADE_FROM), up(BLADE_TIP - .0170 + .0060), .0170, .0170, sides=SIDES)
    glow.dome(up(BLADE_TIP - .0170 + .0060), (.0170, .0170, .0170), sides=SIDES, bands=3, sweep=90)
    return {'body': body, 'lumen': lumen, 'core': core, 'glow': glow, 'button': button}


def groups():
    return {name: np.array(shape.triangles, 'f8').reshape(-1, 3, 3) for name, shape in laser_sword().items()}


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'lasersword.obj')
    g = groups()
    allp = np.concatenate([t.reshape(-1, 3) for t in g.values()])
    header = ('# gunkata Laser Sword: our own model (kit/lasersword_export.py). RAW UNITY MESH SPACE of the stock sword\n'
              '# (left-handed, +Y along the blade), metres; groups body/lumen (gun skin), core, glow, button (own materials)\n'
              '# hilt %.4f..%.4f, blade to %.4f, deflect point y %.4f\n' % (BOTTOM, TOP, BLADE_TIP, DEFLECT_AT))
    nv, nf = _m.write(g, out, header)
    print('tris', {k: len(v) for k, v in g.items()}, '| unique positions', nv, 'faces', nf)
    print('bounds min', allp.min(0).round(4), 'max', allp.max(0).round(4), 'size', (allp.max(0) - allp.min(0)).round(4))
    print('wrote', out)
