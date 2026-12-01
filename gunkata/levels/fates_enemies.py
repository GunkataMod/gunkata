"""The enemies of the level `fates`: the enemy set "Droids", as an asset pack (docs/packs.md).

A droid army, every kind told apart by outline first (in the headset an enemy is a tinted silhouette: one dominant
paint per kind, and glow parts that contrast with it). On the game's robot skeletons:

    battle droid      Normal, one hit    the thinnest thing in the level: limbs like rods, a narrow flat chest with
                                         a box of a backpack behind it, a thin neck thrust forward and a long
                                         snout of a head that hangs down at the end of it, long flat feet. Sand.
                                         One lit eye each side of the head. Head, pack and forearm come away.
    super droid       Tough, two hits    a barrel: a chest that swells to the shoulders and hides any neck, a
                                         small head sunk in the top of it, forearms as thick as the chest is
                                         narrow at the waist, a blaster in the right wrist, wide feet. Dark blue.
                                         Two lamps in the chest. Both forearms come away.
    destroyer         Heavy, four hits   not a man at all: three thin legs splayed into claws (one behind), a
                                         hunched shell curved over from the back of the hips to a head carried
                                         low in front, two arms that end in twin cannons. Copper. Four lights
                                         down the ridge of its back. Head and both cannons come away.
    shielded destroyer Shield            the destroyer behind its bubble shield: a blue dome a metre and a half
                                         across carried in front of it.
    probe             FlyingBomb         a small black ball with one red eye, two hooked vanes and three legs
                                         that hang under it.
    bike droid        Mounted            a battle droid standing on a one-seat flying platform: twin engine pods
                                         side by side under its feet, a post to a yoke with two cannons forward.

They fire red bolts: the set is based on the game's Robots set, whose bolt can be tinted (docs/packs.md, "Shots").

    python3 -m gunkata pack build fates --preview local-scenes/fates-enemies.png

Every part is a modelkit Shape, rigid on one bone, placed at the joints of the game's skeleton (`enemy.joints`).
Metres, +y up; the enemy faces +z and its left is -x. Our own geometry throughout; nothing is copied.
"""
from math import cos, pi, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Shape, euler

PACK_ID = 'duelfates.droids'
SET = 'Droids'
V = lambda *values: np.array(values, float)
t = lambda point: tuple(float(value) for value in point)


def part(enemy, bone, paint):
    """A Shape that is added to `bone` in `paint` when the `with` block ends."""
    class _Part:
        def __enter__(self):
            self.shape = Shape()
            return self.shape

        def __exit__(self, *error):
            if not error[0]:
                enemy.part(bone, paint, self.shape)
    return _Part()


def ball(shape, centre, radii, sides=8, bands=3):
    shape.dome(t(centre), radii, sides=sides, bands=bands, sweep=180)


# ---------------------------------------------------------------- guns (frame of the stock gun: grip top at the
# origin, muzzle toward +z). One submesh each: the game draws a gun in its own material.
def rifle():
    """The battle droid's rifle: a slim body, a long thin barrel with a sight, a folded stock."""
    gun = Shape()
    gun.box((0, .05, .02), (.04, .07, .26))
    gun.tube((0, .07, .14), (0, .07, .46), .016, sides=6)
    gun.box((0, .11, .06), (.012, .03, .1))
    gun.box((0, .0, -.18), (.03, .05, .16), taper=(1, .7))
    gun.box((0, -.04, .04), (.03, .1, .04))
    return gun


def wrist_cannon():
    """Twin barrels on a block: the super droid's wrist gun and the destroyer's arm cannons."""
    gun = Shape()
    gun.box((0, .06, .0), (.12, .11, .2))
    for x in (-.033, .033):
        gun.tube((x, .07, .08), (x, .07, .34), .022, sides=6)
        gun.tube((x, .07, .32), (x, .07, .36), .03, sides=6)
    return gun


def flash():
    """A burst of blaster fire, about one unit across: a hot ball and four short spikes."""
    shape = Shape()
    shape.dome((0, 0, .05), (.3, .3, .42), sides=8, bands=3, sweep=180)
    for turn in (45, 135, 225, 315):
        x, y = .45 * cos(radians(turn)), .45 * sin(radians(turn))
        shape.tube((0, 0, 0), (x, y, .05), .1, .02, sides=4)
    return shape


# ---------------------------------------------------------------- the battle droid
def battle_droid(enemy, paint, detach=True):
    """Normal: rods for limbs, a narrow flat chest, a pack on the back, a thin neck thrust forward to a long
    snouted head that hangs down at its end, long flat feet."""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        with part(enemy, side + 'Arm', paint) as shape:
            ball(shape, shoulder, (.055, .055, .055), sides=6)
            shape.tube(t(shoulder), t(elbow), .03, .026, sides=5)
        with part(enemy, side + 'ForeArm', paint) as shape:
            ball(shape, elbow, (.04, .04, .04), sides=5)
            shape.tube(t(elbow), t(wrist), .026, .022, sides=5)
            shape.box(t(elbow * .3 + wrist * .7), (.05, .05, .07))                        # a cuff, so it comes away whole
        along = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        with part(enemy, side + 'Hand', paint) as shape:
            shape.box(t(wrist + along * .05), (.05, .07, .05))
        hip, knee, ankle, toe = J[side + 'UpLeg'], J[side + 'Leg'], J[side + 'Foot'], J[side + 'ToeBase']
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip), t(knee), .045, .032, sides=6)                                # the thigh: a flat rod
            shape.box(t(hip * .6 + knee * .4 + V(sign * .01, 0, .02)), (.06, .18, .07))
        with part(enemy, side + 'Leg', paint) as shape:
            ball(shape, knee, (.045, .045, .045), sides=6)
            shape.tube(t(knee), t(ankle), .03, .026, sides=5)
        with part(enemy, side + 'Foot', paint) as shape:
            x, y, z = (float(v) for v in ankle)
            shape.box((x, .03, z + .1), (.09, .06, .34), taper=(.8, .7))                    # long flat feet
            shape.box((x, y * .6, z), (.06, y, .06))
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips + V(0, -.04, 0)), (.24, .12, .14), taper=(.8, .9))
        for sign in (-1, 1):
            shape.box(t(J['LeftUpLeg' if sign < 0 else 'RightUpLeg'] + V(0, .02, 0)), (.09, .09, .1))   # hip cups
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .02, -.01)), t(chest + V(0, -.04, -.01)), .032, sides=6)    # the waist: one rod
    with part(enemy, 'Spine2', paint) as shape:
        top = float(neck[1]) + .02
        shape.box((0, (float(chest[1]) - .06 + top) / 2, float(chest[2]) + .01), (.3, top - float(chest[1]) + .06, .13), taper=(.62, 1))
        shape.box((0, top - .02, float(chest[2]) + .02), (.36, .05, .12))                   # the yoke across the shoulders
        shape.tube(t(neck + V(0, .0, .02)), t(head + V(0, .07, .12)), .022, sides=5)        # a thin neck thrust forward
    with part(enemy, 'Spine1', paint) as shape:                                            # the pack, on a bone of its own
        shape.box(t(chest + V(0, -.02, -.14)), (.22, .26, .14), taper=(.85, .9))
        shape.tube(t(chest + V(.07, .1, -.16)), t(chest + V(.08, .34, -.18)), .008, sides=3)   # an aerial
    snout = head + V(0, .08, .12)
    with part(enemy, 'Head', paint) as shape:
        # Rings from the back of the skull to the end of the snout: (z, half width, bottom, top), hanging down.
        rings = [(-.08, .065, -.03, .07), (.02, .085, -.05, .085), (.12, .065, -.09, .065), (.24, .045, -.13, .025), (.34, .03, -.17, -.03)]
        shape.hull([[t(snout + V(-w, y0, z)), t(snout + V(w, y0, z)), t(snout + V(w * .7, y1, z)), t(snout + V(-w * .7, y1, z))]
                    for z, w, y0, y1 in rings])
    with part(enemy, 'Head', packkit.GLOW) as shape:
        for sign in (-1, 1):
            ball(shape, snout + V(sign * .08, .02, .03), (.022, .026, .026), sides=5, bands=2)   # an eye each side
    enemy.gun(rifle())
    if detach:
        enemy.detach('Head', impulse=(.4, 3.4, -1.6), spin=9, variance=.5, mass=.6, name='Droids_B1_Head_Detach')
        enemy.detach('Spine1', impulse=(-.6, 2.6, -2.4), spin=6, variance=.5, mass=1.0, name='Droids_B1_Pack_Detach')
        enemy.detach('RightForeArm', impulse=(2.0, 2.0, -.6), spin=8, variance=.5, mass=.5, name='Droids_B1_Arm_Detach')
    return snout


# ---------------------------------------------------------------- the super droid
def super_droid(enemy, paint):
    """Tough: a barrel of a chest that swells up to the shoulders and swallows the neck, a small head sunk in its
    top, forearms as thick as the waist, a blaster in the right wrist, wide feet."""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        along = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        with part(enemy, side + 'Arm', paint) as shape:
            ball(shape, shoulder + V(sign * .02, 0, 0), (.12, .11, .12), sides=7)
            shape.tube(t(shoulder), t(elbow), .065, .06, sides=6)
        with part(enemy, side + 'ForeArm', paint) as shape:                               # a forearm like a club
            shape.lathe(t(elbow - along * .04), t(wrist + along * .1), ((0, .08), (.35, .15), (.8, .15), (1, .11)), sides=8)
        with part(enemy, side + 'Hand', paint) as shape:
            shape.box(t(wrist + along * .16), (.12, .12, .12))
        hip, knee, ankle = J[side + 'UpLeg'], J[side + 'Leg'], J[side + 'Foot']
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .04, 0)), t(knee), .085, .065, sides=6)
        with part(enemy, side + 'Leg', paint) as shape:
            ball(shape, knee, (.08, .08, .09), sides=6)
            shape.lathe(t(knee), t(ankle + V(0, .02, 0)), ((0, .06), (.6, .08), (1, .11)), sides=7)
        with part(enemy, side + 'Foot', paint) as shape:
            x, y, z = (float(v) for v in ankle)
            shape.box((x + sign * .02, .05, z + .09), (.2, .1, .36), taper=(.85, .8))
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips + V(0, -.04, 0)), (.32, .16, .2), taper=(.8, .9))
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .0, 0)), t(chest + V(0, -.1, 0)), .1, .13, sides=7)        # a narrow waist
    with part(enemy, 'Spine2', paint) as shape:
        low, top = float(chest[1]) - .16, float(J['LeftArm'][1]) + .1
        # The barrel: narrow at the waist, swelling to the shoulders, a rounded top with no neck.
        shape.lathe((0, low, .02), (0, top, .02), ((0, .14), (.35, .27), (.8, .38), (1, .34)), sides=10, squash=.7)
        shape.dome((0, top, .02), (.34, .12, .24), sides=10, bands=2, sweep=90)
    with part(enemy, 'Head', paint) as shape:                                              # a small head sunk in the top
        shape.box(t(head + V(0, .06, .1)), (.16, .13, .16), taper=(.8, .8))
    with part(enemy, 'Head', packkit.GLOW) as shape:
        shape.box(t(head + V(0, .07, .185)), (.11, .025, .012))                              # the slit of its face
    with part(enemy, 'Spine2', packkit.GLOW) as shape:                                      # two chest lamps: two hits
        for x in (-.08, .08):
            shape.box((x, float(chest[1]) + .03, float(chest[2]) + .25), (.06, .06, .03))
    enemy.gun(wrist_cannon())
    enemy.detach('LeftForeArm', impulse=(-2.4, 2.4, -.8), spin=7, variance=.5, mass=1.2, name='Droids_B2_ArmL_Detach')
    enemy.detach('RightForeArm', impulse=(2.4, 2.4, -.8), spin=7, variance=.5, mass=1.2, name='Droids_B2_ArmR_Detach')
    enemy.detach('Head', impulse=(0, 3.2, -1.2), spin=6, variance=.5, mass=.8, name='Droids_B2_Head_Detach')
    return enemy


# ---------------------------------------------------------------- the destroyer
def destroyer_arc():
    """The destroyer's shell as (z, y) points from the back of its hips up and over to the tucked front: one curved
    spine bent forward, no head. Shared with the rolled-up wheel the reactor stages (fates_reactor.wheel)."""
    return [(-.5, .5), (-.53, .86), (-.43, 1.22), (-.22, 1.52), (.05, 1.66), (.3, 1.56), (.47, 1.27), (.52, .92), (.46, .68)]


def _arc_rings(arc, widths, depth, centre=(0.0, 1.0)):
    """Cross-sections of the shell, square to the arc, each a quad of `widths[i]` half width and `depth` thickness."""
    rings = []
    for (z, y), w in zip(arc, widths):
        oz, oy = z - centre[0], y - centre[1]
        n = (oz * oz + oy * oy) ** .5
        oz, oy = oz / n, oy / n                                   # outward from the arc's middle
        at = lambda k: (y + oy * depth * k, z + oz * depth * k)
        (y0, z0), (y1, z1), (y2, z2) = at(-1.0), at(-.2), at(.5)
        rings.append([(-w * .75, y0, z0), (w * .75, y0, z0), (w, y1, z1), (w * .55, y2, z2), (-w * .55, y2, z2), (-w, y1, z1)])
    return rings


def destroyer(enemy, paint, lights=True, detach=True, heavy=False):
    """Heavy: a crouching arch. No head: one curved spine bent forward over three splayed legs (two in front, one
    behind), the front of the arch tucked down, two arms thrust FORWARD each ending in a twin-barrelled cannon. Low and
    wide: about 1.7 m to the top of the arch, 1.3 m across the cannons. Four lights along the crest: four hits."""
    J = enemy.joints
    hips, chest = J['Hips'], J['Spine2']
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee, ankle = J[side + 'UpLeg'], J[side + 'Leg'], J[side + 'Foot']
        bend = V(sign * .58, .72, .2)                                # knees thrown out wide and forward
        claw = V(sign * .78, .0, .36)
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip), t(bend), .065, .05, sides=6)
        with part(enemy, side + 'Leg', paint) as shape:
            ball(shape, bend, (.07, .07, .07), sides=6)
            shape.tube(t(bend), t(claw + V(0, .07, 0)), .05, .035, sides=6)
        with part(enemy, side + 'Foot', paint) as shape:
            for turn in (-40, 0, 40):
                a = radians(turn)
                shape.tube(t(claw + V(0, .07, 0)), t(claw + V(sin(a) * .22, 0, cos(a) * .22)), .035, .012, sides=4)
        # The arms lie along their bones, so that when the game aims them they thrust forward: a short upper arm out
        # of the arch, and a forearm that is one long twin-barrelled cannon.
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        along = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        with part(enemy, side + 'Arm', paint) as shape:
            ball(shape, shoulder, (.09, .09, .09), sides=6)
            shape.tube(t(shoulder), t(elbow), .06, .055, sides=6)
        with part(enemy, side + 'ForeArm', paint) as shape:
            ball(shape, elbow, (.07, .07, .07), sides=6)
            shape.tube(t(elbow), t(wrist), .07, .08, sides=6)
            shape.tube(t(wrist - along * .05), t(wrist + along * .12), .1, .1, sides=6)         # the breech
            across = np.cross(along, V(0, 0, 1))
            across = across / np.linalg.norm(across) * .045
            for k in (-1, 1):
                shape.tube(t(wrist + across * k + along * .1), t(wrist + across * k + along * .48), .03, sides=6)
                shape.tube(t(wrist + across * k + along * .44), t(wrist + across * k + along * .5), .042, sides=6)
    with part(enemy, 'Hips', paint) as shape:                         # the third leg, behind, and the hip block
        root = V(0, .95, -.42)
        knee3 = V(0, .7, -.78)
        foot3 = V(0, 0, -.92)
        shape.tube(t(root), t(knee3), .065, .05, sides=6)
        ball(shape, knee3, (.07, .07, .07), sides=6)
        shape.tube(t(knee3), t(foot3 + V(0, .07, 0)), .05, .035, sides=6)
        for turn in (140, 180, 220):
            a = radians(turn)
            shape.tube(t(foot3 + V(0, .07, 0)), t(foot3 + V(sin(a) * .22, 0, cos(a) * .22)), .035, .012, sides=4)
        shape.box((0, 1.0, -.2), (.42, .26, .36), taper=(.8, .9))
    arc = destroyer_arc()
    widths = [.22, .28, .32, .34, .34, .33, .3, .25, .18]
    rings = _arc_rings(arc, widths, .15)
    with part(enemy, 'Spine', paint) as shape:
        shape.hull(rings[0:5])
    with part(enemy, 'Spine2', paint) as shape:
        shape.hull(rings[4:8])
        for k in (2, 5):                                              # plates either side of the arch
            z, y = arc[k]
            for sign in (-1, 1):
                shape.box((sign * (widths[k] + .02), y - .06, z), (.05, .22, .22))
    with part(enemy, 'Head', paint) as shape:                         # the tucked front of the arch: it comes away
        shape.hull(rings[7:9])
    with part(enemy, 'Head', packkit.GLOW) as shape:
        z, y = arc[8]
        shape.box((0, y + .02, z + .06), (.2, .035, .02))             # the eye slit under the front of the arch
    if heavy:
        # The four-hit kind is armoured: a saw-toothed crest standing up along the arch and a broad plate over each
        # shoulder, so it is wider at the top and ridged where the shield kind is smooth.
        with part(enemy, 'Spine2', paint) as shape:
            for k in range(1, 6):
                (z0, y0), (z1, y1) = arc[k], arc[k + 1]
                base = []
                for z, y in ((z0, y0), (z1, y1)):
                    oz, oy = z, y - 1.0
                    n = (oz * oz + oy * oy) ** .5
                    base.append((z + oz / n * .06, y + oy / n * .06, oz / n, oy / n))
                (za, ya, nza, nya), (zb, yb, nzb, nyb) = base
                tip = .26
                shape.plate([(0, ya, za), (0, yb, zb), (0, ya + nya * tip, za + nza * tip)], .05)
            for sign in (-1, 1):
                shoulder = J['LeftArm' if sign < 0 else 'RightArm']
                shape.box(t(shoulder + V(sign * .06, .14, 0)), (.44, .14, .46), taper=(.65, .8))
                shape.box(t(shoulder + V(sign * .25, -.02, 0)), (.1, .34, .42), taper=(.8, 1))
    if lights:
        with part(enemy, 'Spine2', packkit.GLOW) as shape:          # four lights along the crest
            for k in (2, 3, 4, 5):
                (z, y), corner = arc[k + 1], rings[k + 1][3]
                oz, oy = z, y - 1.0
                n = (oz * oz + oy * oy) ** .5
                lift = .03
                at = (0, corner[1] + oy / n * lift, corner[2] + oz / n * lift)
                if heavy:                                             # either side of the crest, as pairs of eyes
                    for sign in (-1, 1):
                        shape.box((sign * .06, at[1], at[2]), (.05, .07, .07))
                else:
                    shape.box(at, (.08, .07, .07))
    enemy.gun(wrist_cannon())
    if detach:
        enemy.detach('Head', impulse=(0, 3.0, 1.4), spin=8, variance=.5, mass=.9, name='Droids_Destroyer_Head_Detach')
        enemy.detach('LeftForeArm', impulse=(-2.4, 2.0, .4), spin=7, variance=.5, mass=1.0, name='Droids_Destroyer_GunL_Detach')
        enemy.detach('RightForeArm', impulse=(2.4, 2.0, .4), spin=7, variance=.5, mass=1.0, name='Droids_Destroyer_GunR_Detach')
        enemy.mass_scale(1.6)
    return enemy


def bubble_shield():
    """-> (body, glow) of the destroyer's shield in the frame of the stock one (centred, facing +z): the shield slot
    takes a held shape, so the bubble is a tall dome in front of the droid that covers its whole crouching body, a
    bright rim round it and three hoops across it. 1.1 m across: two guards a metre apart must not cover each other."""
    hw, hh = .55, .8
    rim = Shape()
    for index in range(20):
        a, b = index * 2 * pi / 20, (index + 1) * 2 * pi / 20
        rim.tube((hw * cos(a), hh * sin(a), 0), (hw * cos(b), hh * sin(b), 0), .03, sides=4)
    rim.box((0, 0, -.06), (.16, .2, .1))
    # Not a solid disc: a cage of light, a bright rim, three arching hoops and a ring of facets, open between, so
    # the crouching destroyer shows through it.
    cage = Shape()
    # Latitude rings on a half ellipsoid bowing 0.45 m forward: from the front they nest like the contour lines of
    # a bubble, from the side they stack into a dome.
    latitudes = [(.87, .22), (.6, .36), (.3, .43)]
    for index in range(20):
        a, b = index * 2 * pi / 20, (index + 1) * 2 * pi / 20
        cage.tube((hw * cos(a), hh * sin(a), 0), (hw * cos(b), hh * sin(b), 0), .035, sides=4)
        for k, (r, z) in enumerate(latitudes):
            if k == 2 and index % 2:
                continue
            step = 2 if k == 2 else 1
            b2 = (index + step) * 2 * pi / 20
            cage.tube((hw * r * cos(a), hh * r * sin(a), z), (hw * r * cos(b2), hh * r * sin(b2), z), .018, sides=3)
    for turn in (0, 60, 120):
        for index in range(8):
            a, b = index * pi / 8, (index + 1) * pi / 8
            q = lambda s: (cos(radians(turn)) * cos(s) * hw, sin(radians(turn)) * cos(s) * hh, sin(s) * .45)
            cage.tube(q(a), q(b), .02, sides=3)
    return rim, cage


def probe(group):
    """FlyingBomb: a small black ball with one red eye, two hooked vanes and three legs that hang under it. The stock
    skull is about 0.2 m across and drawn at twice that; the ball is that size."""
    enemy = group.enemy('FlyingBomb', 'flying_skull')
    body = Shape()
    body.dome((0, .06, .0), (.1, .1, .1), sides=8, bands=4, sweep=180)
    for sign in (-1, 1):                                                                   # two vanes, hooked down
        body.plate([(sign * .08, .1, -.03), (sign * .2, .14, -.06), (sign * .24, .04, -.02), (sign * .1, .03, .0)], .012)
    for turn in (0, 120, 240):                                                             # three hanging legs
        a = radians(turn)
        root = (sin(a) * .05, -.02, cos(a) * .05)
        body.tube(root, (sin(a) * .1, -.2, cos(a) * .1), .012, .006, sides=4)
    enemy.part('Head', 'Black', body)
    eye = Shape()
    eye.tube((0, .06, .085), (0, .06, .11), .04, sides=8)
    enemy.part('Head', 'EyeRed', eye)
    return enemy


def bike(enemy, paint):
    """The mount: a one-seat flying platform. Twin engine pods side by side under the rider's feet, a footplate, a
    post up to a yoke at chest height with two cannons forward. Rigid on the mount's steadiest bone."""
    bone = 'Spine2'
    hull = Shape()
    for sign in (-1, 1):
        hull.lathe((sign * .3, .55, -.35), (sign * .3, .55, 1.25), ((0, .1), (.15, .24), (.7, .24), (1, .16)), sides=8)   # engine pods
        hull.box((sign * .3, .55, -.36), (.32, .32, .04))
    hull.box((0, .72, .45), (.72, .06, .7))                                               # the footplate
    hull.tube((0, .74, .85), (0, 1.62, 1.0), .05, .04, sides=6)                           # the post
    hull.box((0, 1.64, 1.0), (.62, .07, .1))                                              # the yoke
    hull.box((0, .4, .45), (.2, .3, .5), taper=(.7, .8))                                  # a keel between the pods
    enemy.mount_part(bone, paint, hull)
    lit = Shape()
    for sign in (-1, 1):
        lit.tube((sign * .3, .55, -.38), (sign * .3, .55, -.41), .17, sides=8)          # the drives
        lit.tube((sign * .28, 1.62, 1.04), (sign * .28, 1.6, 1.42), .025, sides=5)       # two cannons forward of the yoke
    enemy.mount_part(bone, packkit.GLOW, lit)


def bike_droid(group):
    enemy = group.enemy('Mounted', 'robot_mounted', scale=1.0)
    battle_droid(enemy, 'Sand', detach=False)
    bike(enemy, 'Rust')
    enemy.detach('Head', impulse=(0, 3.4, -1.2), spin=8, variance=.5, mass=.6, name='Droids_Bike_Head_Detach')
    return enemy


def enemy_pack():
    pack = packkit.EnemyPack(PACK_ID, SET, version='1.2.0', author='Gunkata', license='MIT',
                             description='A droid army told apart by outline: a rod-thin sand battle droid with a snouted head '
                                         '(one hit), a dark blue barrel-chested super droid with club forearms (two), a copper '
                                         'three-legged destroyer with twin arm cannons (four), the destroyer behind a blue bubble '
                                         'shield, a small black probe with a red eye, and a battle droid on a one-seat flying '
                                         'platform. They fire red bolts.')
    group = pack.enemy_set(SET, based_on='Robots')
    # The laser walls' panes (scenery). See-through (fates_palette.GATES = 'glass'): a sheet of red glass, half its
    # colour over what is behind it, and the light its heart adds. Solid (GATES = 'solid'): a deep red field and its
    # brighter heart, unlit. A pack holds both, so the one game file plays either build.
    pack.prop_material('flat', 'LaserVeil', (.46, .02, .03))
    pack.prop_material('flat', 'LaserHeart', (.66, .04, .04))
    pack.prop_material('glass', 'LaserWall', (1.0, .1, .05), opacity=.5)
    pack.prop_material('additive', 'LaserGlow', (.7, .05, .02))
    # One paint over the whole body of each kind, far apart in hue; the glows are what contrasts.
    group.body('Sand', (.72, .56, .26))
    group.body('Navy', (.05, .09, .36), edge=(.45, .55, .8))
    group.body('Copper', (.52, .14, .03))
    group.body('Black', (.04, .04, .05), edge=(.5, .5, .55))
    group.body('Rust', (.3, .07, .04))
    group.glow('EyeRed', (1.0, .1, .05))
    group.glow('Bubble', (.2, .45, 1.0))
    battle_droid(group.enemy('Normal', 'robot_1sh', scale=1.0), 'Sand')
    super_droid(group.enemy('Tough', 'robot_2sh', scale=1.1), 'Navy')
    destroyer(group.enemy('Heavy', 'robot_4sh', scale=1.1), 'Copper', heavy=True)
    shielded = group.enemy('Shield', 'robot_shield', scale=1.05)
    destroyer(shielded, 'Copper', lights=False, detach=False)
    with part(shielded, 'Spine2', packkit.GLOW) as shape:
        shape.box((0, 1.72, -.05), (.07, .07, .07))
    shielded.shield(*bubble_shield())
    shielded.static_materials(body='Copper', shield_glow='Bubble')
    probe(group)
    bike_droid(group)
    # Red bolts: the fattest the format takes, every colour of the laser material red, a flash from white to red.
    group.shots(projectile={'kind': 'radial', 'scale': 1.6}, cheap={'kind': 'radial', 'scale': 1.6},
                flash=flash(), gradient=[[1, 1, 1], [1, .55, .3], [1, .06, .02]],
                tint={'base': [1.0, .12, .06], 'tint': [1.0, .18, .1], 'frame': [.8, .04, .02],
                      'fresnel': [1.0, .6, .5], 'emission': [1.0, .15, .08]})
    return pack
