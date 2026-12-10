"""The enemies of the level `halo`: the enemy set "Raiders", as an asset pack (docs/packs.md).

Six outlines on the game's robot skeletons, told apart by size and outline first (in the headset an enemy
is a tinted silhouette: one dominant paint per kind, and a glow element that contrasts with it):

    Runt      Normal, one hit    the lowest: the prefab is scaled to 0.75 (hit capsules and all), the body hangs to
                                 the knees so only stumpy flared shins show, a big ball of a head sits low and
                                 forward between two shoulder humps with a lit breathing mask, and a pyramid of a
                                 tank rides on the back, point up and back. Orange. The tank comes away.
    Champion  Tough, two hits    the tallest, lean: broad angular shoulder plates sloping down and back over a
                                 narrow waist, legs drawn bent the other way (knee ahead of the joint, shin swept
                                 back to a raised hock, a shank forward to a two-toed hoof), head carried forward on
                                 a curved neck under a helmet swept far back, four open mandibles with lit strips.
                                 Blue. Helmet and both shoulder plates come away.
    Bruiser   Heavy, four hits   an ape, with no shoulder armour and nothing pointing up: barrel chest and gut,
                                 shoulders sloping from a low hump into very long thick arms and huge fists, a small
                                 head low and forward with a jutting jaw, a ragged fur kilt over the thighs so the
                                 bowed legs look short, flat feet. Grey-brown, a dull red strap with four studs.
                                 The strap and the helmet plate come away.
    Quillback Shield             a thin bird: keeled chest carried forward, long neck, long beaked head with a fan
                                 of quills swept back, thin bent legs on three-toed feet, and a round energy
                                 shield a metre across with a firing notch. Teal, the shield a fixed cyan.
    Rider     Mounted            an Elite-built pilot in a one-seat hover bike (the mount, where the stock set has a
                                 horse): a fat rounded cowl that hides the legs, a short wing each side swept
                                 forward to a rounded pod, a lit belly. Violet.
    Orb       FlyingBomb         a floating metal shell, rounded and a little cube-like, with one big blue eye in a
                                 ring and three small fins.

Nothing shatters into cubes: every kind drops as the game's own ragdoll, and the pieces named above break off it.
(The Jackal's base, robot_shield, takes no death option; the format offers only cubes or detached pieces.)

They shoot plasma: the set is based on the game's Robots set, the only one whose bolt can be tinted. Such a set can
only make its bolt fatter or thinner, so the bolts are the fattest the format takes, green-white, and the muzzle
flash is a fat ball that runs white to green. A set has one projectile for all its enemies (docs/packs.md, "Shots"),
so the colour cannot differ by kind. Each kind carries its own gun (a hooked pistol for Grunt and Jackal, a
two-jawed rifle for Elite and Rider, a bladed launcher for the Brute); on the robot bases a gun is swapped in the
frame of the stock one and the stock muzzles are kept, so every gun's emitter sits on that muzzle.

    python3 -m gunkata pack build halo --preview local-scenes/halo-enemies.png

Every part is a modelkit Shape, rigid on one bone, placed at the joints of the game's skeleton (`enemy.joints`).
Metres, +y up; the enemy faces +z and its left is -x.
"""
from math import cos, pi, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Shape, euler

PACK_ID = 'ringassault.raiders'
SET = 'Raiders'
V = lambda *values: np.array(values, float)
t = lambda point: tuple(float(value) for value in point)
MUZZLE = (0, .07, .22)          # where the stock robot guns have their muzzle, in the gun's own frame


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


def ball(shape, centre, radii, sides=8, bands=4):
    shape.dome(t(centre), radii, sides=sides, bands=bands, sweep=180)


def arms(enemy, paint, upper, fore, hand=.10, hand_radius=.044, sides=8):
    """Both arms on a robot base: `upper` and `fore` are (radius at the top, radius at the bottom)."""
    J = enemy.joints
    for side in ('Left', 'Right'):
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        with part(enemy, side + 'Arm', paint) as shape:
            shape.tube(t(shoulder), t(elbow), upper[0], upper[1], sides=sides)
        with part(enemy, side + 'ForeArm', paint) as shape:
            shape.tube(t(elbow), t(wrist), fore[0], fore[1], sides=sides)
        along = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        with part(enemy, side + 'Hand', paint) as shape:
            shape.tube(t(wrist), t(wrist + along * hand), hand_radius, hand_radius * .75, sides=6)


def unit(vector):
    return vector / np.linalg.norm(vector)


def elite_head(enemy, paint, strips='ShieldCyan'):
    """The head of the Elite and the Rider, carried low and forward of the neck: a long helmet that sweeps back and up
    to a point well behind the skull, a tall fin along it, cheek guards, and four big mandibles splayed open round
    the mouth (an X from the front), each with a lit strip so the four prongs read at a distance."""
    head = enemy.joints['Head'] + V(0, .12, .2)
    with part(enemy, 'Head', paint) as shape:
        # Rings from the snout back to the point: (z, half width, bottom, top).
        rings = [(.20, .07, -.02, .08), (.10, .13, -.06, .17), (-.04, .16, -.05, .24), (-.24, .13, .05, .29), (-.48, .08, .17, .32), (-.78, .015, .29, .33)]
        shape.hull([[t(head + V(-w, y0, z)), t(head + V(w, y0, z)), t(head + V(w * .6, y1, z)), t(head + V(-w * .6, y1, z))]
                    for z, w, y0, y1 in rings])
        shape.plate([t(head + V(0, .16, .12)), t(head + V(0, .33, -.26)), t(head + V(0, .36, -.88)), t(head + V(0, .28, -.52))], .07)   # the fin
        for sign in (-1, 1):
            shape.box(t(head + V(sign * .17, .03, -.02)), (.04, .16, .22), taper=(1, .6))                               # cheek guard
            for start, mid, end, radius in ((V(sign * .08, -.02, .13), V(sign * .3, .0, .21), V(sign * .39, -.12, .35), .06),
                                            (V(sign * .06, -.08, .10), V(sign * .25, -.2, .16), V(sign * .29, -.40, .29), .05)):
                shape.tube(t(head + start), t(head + mid), radius, radius * .75, sides=5)
                shape.tube(t(head + mid), t(head + end), radius * .75, .01, sides=5)
    with part(enemy, 'Head', strips) as shape:                                              # a lit strip down each mandible
        for sign in (-1, 1):
            for start, mid, end in ((V(sign * .10, -.02, .2), V(sign * .3, .0, .275), V(sign * .375, -.1, .37)),
                                    (V(sign * .08, -.09, .16), V(sign * .25, -.2, .215), V(sign * .285, -.36, .31))):
                shape.tube(t(head + start), t(head + mid), .024, sides=4)
                shape.tube(t(head + mid), t(head + end), .024, .01, sides=4)
    with part(enemy, 'Head', packkit.GLOW) as shape:
        for sign in (-1, 1):
            shape.box(t(head + V(sign * .115, .10, .115)), (.06, .035, .05))                                             # eyes
    return head


def elite_neck(shape, enemy):
    """A curved neck from the collar forward to the head (on the chest's bone)."""
    J = enemy.joints
    low, joint = J['Neck'] - V(0, .08, .02), J['Head']
    shape.tube(t(low), t(joint + V(0, -.02, .1)), .075, .065, sides=6)
    shape.tube(t(joint + V(0, -.02, .1)), t(joint + V(0, .12, .18)), .065, .06, sides=6)


def elite_legs(enemy, paint, hidden=False):
    """Legs that read as bent the other way on a man's skeleton: a heavy thigh carried forward to a knee ahead of the
    joint, a shin swept back and down to a raised hock behind the ankle, a long shank forward again to the ground,
    and a two-toed hoof. Nothing is drawn down the straight line from knee to ankle."""
    J = enemy.joints
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee, ankle = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot'))
        front = knee + V(0, .08, .17)                  # where the knee is drawn
        hock = ankle + V(0, .25, -.21)
        toe = ankle + V(0, -.04, .08)
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.lathe(t(hip + V(0, .06, .0)), t(front), ((0, .13), (.35, .15), (1, .085)), sides=8)
            shape.box(t(hip * .5 + front * .5 + V(sign * .03, 0, .11)), (.2, .36, .08), taper=(.7, 1))                   # thigh plate
        with part(enemy, side + 'Leg', paint) as shape:
            ball(shape, front, (.1, .1, .1), sides=6, bands=3)                                                           # knee
            shape.lathe(t(front), t(hock), ((0, .085), (.4, .095), (1, .055)), sides=6)                                  # shin, swept back
            ball(shape, hock, (.065, .075, .075), sides=6, bands=3)                                                      # hock
            shape.tube(t(hock + V(0, -.02, -.02)), t(hock + V(0, .1, -.12)), .045, .012, sides=5)                        # a nub behind it
            shape.tube(t(hock), t(toe), .055, .06, sides=6)                                                              # shank, forward
        with part(enemy, side + 'Foot', paint) as shape:
            x, y, z = (float(v) for v in ankle)
            for dx in (-.055, .055):                                                                                     # two toes
                shape.box((x + dx, y / 2 + .02, z + .22), (.085, y + .06, .38), taper=(.7, .45), top_shift=(0, -.1))
            shape.box((x, y * .6, z + .06), (.16, y * 1.2, .16))


def raptor_legs(enemy, paint, thick=1.0):
    """Legs that read as bent the other way: a heavy thigh carried forward, a thin shin with a calf plate swept back
    to a hock spur, and a long two-toed foot."""
    J = enemy.joints
    for side in ('Left', 'Right'):
        hip, knee, ankle, toe = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot', 'ToeBase'))
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .05, .02)), t(knee + V(0, 0, .03)), .125 * thick, .085 * thick, sides=8)
            shape.box(t(hip * .55 + knee * .45 + V(0, 0, .1 * thick)), (.17 * thick, .34, .09), taper=(.75, 1))      # thigh plate, forward
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(knee), t(ankle), .07 * thick, .045 * thick, sides=8)
            shape.box(t(knee + V(0, .02, .07 * thick)), (.13 * thick, .15, .08), taper=(.7, .8))                     # knee
            shape.hull([[t(knee + V(-.06 * thick, -.04, -.04)), t(knee + V(.06 * thick, -.04, -.04)), t(knee + V(.05 * thick, -.1, -.2 * thick)), t(knee + V(-.05 * thick, -.1, -.2 * thick))],
                        [t(ankle + V(-.035, .2, -.03)), t(ankle + V(.035, .2, -.03)), t(ankle + V(.03, .26, -.24 * thick)), t(ankle + V(-.03, .26, -.24 * thick))]])   # calf, swept back
            shape.tube(t(ankle + V(0, .24, -.2 * thick)), t(ankle + V(0, .42, -.36 * thick)), .04, .008, sides=5)    # hock spur
        with part(enemy, side + 'Foot', paint) as shape:
            x, y, z = (float(v) for v in ankle)
            for dx in (-.045, .045):
                shape.box((x + dx * thick, y / 2 + .01, z + .2), (.075 * thick, y + .03, .46), taper=(.7, .5), top_shift=(0, -.08))
            shape.box((x, y * .7, z - .02), (.13 * thick, y * 1.3, .16))


# ---------------------------------------------------------------- guns (frame of the stock gun: grip top at the
# origin, muzzle toward +z at MUZZLE). One submesh each: the game draws a gun in its own glow material.
def plasma_pistol():
    """A hooked pistol: two jaws open round the emitter."""
    gun = Shape()
    gun.profile([(-.05, -.07), (-.06, .10), (.0, .17), (.14, .18), (.25, .13), (.21, .10), (.10, .115), (.05, .07),
                 (.10, .03), (.20, .045), (.24, .01), (.13, -.03), (.04, -.03), (.03, -.07)], -.032, .032, axis='x', bevel=.008)
    gun.tube((0, .07, .08), (0, .07, .15), .028, .04, sides=6)                           # the emitter between the jaws
    return gun


def plasma_rifle():
    """A two-jawed rifle: a long upper jaw that curves over the emitter, a shorter lower one, a body back to the elbow."""
    gun = Shape()
    gun.profile([(-.20, .02), (-.18, .13), (-.04, .20), (.14, .22), (.27, .16), (.24, .125), (.12, .15), (.04, .115),
                 (.04, .03), (.13, .0), (.22, .02), (.25, -.02), (.12, -.07), (-.02, -.07), (-.06, -.02)], -.03, .03, axis='x', bevel=.008)
    gun.tube((0, .07, .04), (0, .07, .16), .026, .042, sides=6)
    gun.box((0, .215, .05), (.016, .03, .2))                                             # the ridge along the upper jaw
    return gun


def brute_shot():
    """The Brute's gun: a short fat launcher with a drum, and a big curved blade hanging under the barrel."""
    gun = Shape()
    gun.tube((0, .075, -.08), (0, .075, .2), .075, .085, sides=8)                          # barrel
    gun.tube((0, .075, .2), (0, .075, .235), .06, sides=8)
    gun.box((0, .07, -.13), (.14, .16, .14))                                              # breech
    gun.tube((-.085, .04, .02), (.085, .04, .02), .07, sides=8)                           # drum
    gun.profile([(-.2, .02), (.2, .0), (.37, .1), (.35, -.05), (.22, -.17), (.02, -.23), (-.15, -.19), (-.25, -.07)],
                -.016, .016, axis='x')                                                    # the blade
    return gun


# ---------------------------------------------------------------- the five kinds
def grunt(group):
    """Normal, one hit. The skeleton is a man's and cannot be shortened, so: the whole prefab is scaled to 0.75 (the
    hit capsules shrink with it, so what looks hittable is), the body hangs down over the thighs so that only the
    shins show as legs, the shins flare into wide boots, the head is a big ball carried low and forward on the chest
    between two shoulder humps, and the tank is a fat cone on the back whose point goes up and back, behind the
    shoulders."""
    enemy = group.enemy('Normal', 'robot_1sh', scale=.75)
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    arms(enemy, 'Orange', (.105, .095), (.105, .085), hand=.17, hand_radius=.07)
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee, ankle, toe = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot', 'ToeBase'))
        with part(enemy, side + 'UpLeg', 'Orange') as shape:
            shape.tube(t(hip), t(knee), .17, .16, sides=8)
        with part(enemy, side + 'Leg', 'Orange') as shape:                                # a shin that flares into a boot
            shape.lathe(t(knee + V(0, .06, 0)), t(ankle + V(0, -.02, .02)), ((0, .16), (.3, .14), (1, .2)), sides=8)
            shape.box(t(knee + V(0, .0, .14)), (.22, .2, .08), taper=(.8, .9))
        with part(enemy, side + 'Foot', 'Orange') as shape:
            x, y, z = (float(v) for v in ankle)
            shape.box((x + sign * .02, y / 2 + .02, z + .12), (.3, y + .06, .5), taper=(.8, .6), top_shift=(0, -.08))
            for dx in (-.09, .09):
                shape.box((x + sign * .02 + dx, .04, z + .4), (.1, .08, .12), taper=(.6, .4))                         # two blunt toes
        shoulder = J[side + 'Arm']
        with part(enemy, side + 'Shoulder', 'Orange') as shape:                          # a hump over each shoulder, higher than the head
            ball(shape, shoulder + V(sign * .05, .05, -.02), (.2, .19, .21))
    knee_y = float(J['LeftLeg'][1])
    with part(enemy, 'Hips', 'Orange') as shape:                                         # the belly, down to the knees
        shape.lathe((0, knee_y + .06, .05), t(hips + V(0, .12, .05)), ((0, .24), (.45, .4), (1, .42)), sides=10, squash=1.12)
    with part(enemy, 'Spine', 'Orange') as shape:                                        # and the rest of the body, leaning forward
        shape.lathe(t(hips + V(0, .1, .05)), t(neck + V(0, .0, .12)), ((0, .42), (.45, .43), (.85, .34), (1, .22)), sides=10, squash=1.12)
    with part(enemy, 'Spine1', 'Orange') as shape:                                       # the tank, a pyramid: point up and back. On a bone of its own, so it comes away
        shape.lathe(t(hips + V(0, -.16, -.34)), t(neck + V(0, .4, -.8)), ((0, .34), (.1, .54), (1, .03)), sides=4)
    with part(enemy, 'Spine2', 'Orange') as shape:
        for sign in (-1, 1):                                                             # two hoses round to the mask
            shape.tube(t(chest + V(sign * .3, .1, -.3)), t(chest + V(sign * .3, .12, .16)), .045, sides=5)
    with part(enemy, 'Spine1', 'PlasmaGreen') as shape:
        shape.lathe(t(hips + V(0, -.2, -.31)), t(hips + V(0, -.15, -.34)), ((0, .34), (1, .34)), sides=4)             # the tank's lit base
        ball(shape, neck + V(0, .41, -.81), (.07, .07, .07), sides=6, bands=3)                                        # and its tip
    centre = head + V(0, -.17, .22)
    with part(enemy, 'Head', 'Orange') as shape:                                         # a big ball of a head, low on the chest
        ball(shape, centre, (.25, .23, .25), sides=10)
        for sign in (-1, 1):
            shape.box(t(centre + V(sign * .23, .02, -.02)), (.07, .16, .14), taper=(.5, .7))                          # ear plates
    with part(enemy, 'Head', packkit.GLOW) as shape:                                     # the breathing mask, and small eyes above it
        shape.lathe(t(centre + V(0, -.09, .19)), t(centre + V(0, -.13, .36)), ((0, .13), (1, .08)), sides=6)
        for sign in (-1, 1):
            shape.box(t(centre + V(sign * .1, .07, .225)), (.07, .04, .03))
    enemy.gun(plasma_pistol())
    enemy.detach('Spine1', impulse=(0, 3.4, -2.6), spin=8, variance=.5, mass=1.0, name='Raiders_Runt_Tank_Detach')
    return enemy


def elite(group):
    """Tough, two hits: the tallest, lean and predatory. Broad angular shoulder plates that slope down and back over
    a narrow waist, long legs bent the other way, the head carried forward and low on a curved neck under a helmet
    swept far back, four mandibles open."""
    enemy = group.enemy('Tough', 'robot_2sh', scale=1.12)
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    arms(enemy, 'Blue', (.08, .062), (.066, .048))
    elite_legs(enemy, 'Blue')
    with part(enemy, 'Hips', 'Blue') as shape:
        shape.box(t(hips + V(0, -.04, 0)), (.34, .2, .24), taper=(.8, .9))
        shape.box(t(hips + V(0, -.2, .12)), (.15, .24, .05), taper=(.5, 1))                                            # codpiece
    with part(enemy, 'Spine', 'Blue') as shape:
        shape.lathe(t(hips + V(0, .04, 0)), t(chest - V(0, .02, 0)), ((0, .12), (.4, .10), (1, .19)), sides=8, squash=1.25)   # a narrow waist
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', 'Blue') as shape:
        shape.box(t(middle - V(0, .03, -.02)), (.46, float(neck[1] - chest[1]) + .2, .32), taper=(1.3, .9))            # the V of the chest
        shape.box(t(middle + V(0, .02, .17)), (.32, .2, .08), taper=(1.1, .6))                                         # breastplate
        elite_neck(shape, enemy)
        shape.hull([[t(middle + V(-.12, -.14, -.16)), t(middle + V(.12, -.14, -.16)), t(middle + V(.06, -.18, -.26)), t(middle + V(-.06, -.18, -.26))],
                    [t(middle + V(-.1, .2, -.14)), t(middle + V(.1, .2, -.14)), t(middle + V(.04, .26, -.34)), t(middle + V(-.04, .26, -.34))]])   # a keel down the back
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        shape.box(t(middle + V(0, .05, .215)), (.2, .04, .02))
        shape.box(t(middle + V(0, -.03, .2)), (.13, .04, .02))                                                         # two chest bars: two hits
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        with part(enemy, side + 'Shoulder', 'Blue') as shape:                            # a broad flat plate, sloping down and back
            rings = [[(-.02, .09, .14), (-.02, .09, -.14), (-.02, -.08, -.2), (-.02, -.1, .15)],
                     [(.2, .03, .13), (.2, .05, -.2), (.2, -.16, -.3), (.2, -.18, .12)],
                     [(.33, -.1, .06), (.33, -.07, -.26), (.33, -.24, -.36), (.33, -.26, .04)]]
            shape.hull([[t(shoulder + V(sign * x, y, z)) for x, y, z in ring] for ring in rings])
        with part(enemy, side + 'ForeArm', 'Blue') as shape:                             # a forearm guard
            shape.box(t(elbow * .45 + wrist * .55 + V(sign * .02, .03, 0)), (.1, .12, .3), rot=None, taper=(.8, .8))
        with part(enemy, side + 'ForeArm', 'ShieldCyan') as shape:
            shape.tube(t(elbow * .25 + wrist * .75), t(elbow * .1 + wrist * .9), .06, sides=6)
    elite_head(enemy, 'Blue')
    enemy.gun(plasma_rifle())
    enemy.detach('Head', impulse=(0, 3.4, -1.4), spin=7, variance=.5, mass=1.5, name='Raiders_Champion_Helmet_Detach')
    enemy.detach('LeftShoulder', impulse=(-2.2, 2.4, -.8), spin=6, variance=.5, mass=1.2, name='Raiders_Champion_PlateL_Detach')
    enemy.detach('RightShoulder', impulse=(2.2, 2.4, -.8), spin=6, variance=.5, mass=1.2, name='Raiders_Champion_PlateR_Detach')
    return enemy


def tufts(shape, points, radius=.07):
    """Fur: short ragged cones, each (root, tip)."""
    for root, tip in points:
        shape.tube(t(root), t(tip), radius, .008, sides=4)


def brute(group):
    """Heavy, four hits: an ape. No armour on the shoulders and nothing pointing up. A barrel chest and a gut,
    shoulders that slope from a low hump straight out into the arms, very long thick bare arms with huge fists, a
    small head set low and forward with a heavy jutting jaw, a ragged fur skirt that hides the thighs so the bowed
    legs look short, big flat feet. A strap across the chest and a belt are all it wears."""
    enemy = group.enemy('Heavy', 'robot_4sh', scale=1.08)
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    P = 'Fur'
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        upper, fore = unit(elbow - shoulder), unit(wrist - elbow)
        lift = V(sign * .53, .85, 0)                   # across the arm: outward when the arm hangs
        top, bend, cuff = shoulder + V(sign * .06, -.03, 0), elbow + lift * .04, wrist + lift * .04
        with part(enemy, side + 'Arm', P) as shape:
            ball(shape, top, (.17, .13, .19), sides=8)                                                                  # the shoulder, round and low
            shape.lathe(t(top), t(bend), ((0, .15), (.45, .17), (1, .145)), sides=8)
            tufts(shape, [(top + upper * .05 + V(0, 0, -.14), top + upper * .14 + V(0, -.04, -.26))], .09)
        with part(enemy, side + 'ForeArm', P) as shape:
            ball(shape, bend, (.16, .16, .16), sides=6, bands=3)                                                       # elbow
            shape.lathe(t(bend), t(cuff), ((0, .15), (.4, .185), (1, .15)), sides=8)                                   # a forearm thicker than the arm
            tufts(shape, [(bend + fore * (.04 + i * .13) + lift * .12 + V(0, 0, -.05), bend + fore * (.0 + i * .13) + lift * (.2 - i * .03) + V(0, 0, -.1))
                          for i in range(2)], .1)
        with part(enemy, side + 'Hand', P) as shape:                                     # a fist as big as the head
            shape.lathe(t(cuff), t(cuff + fore * .33), ((0, .14), (.45, .175), (.8, .16), (1, .1)), sides=8)
        hip, knee, ankle = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot'))
        out = V(sign, 0, 0)
        bow = knee + out * .13                         # the knee is drawn outside the joint: bowed legs
        with part(enemy, side + 'UpLeg', P) as shape:
            shape.lathe(t(hip + out * .05 + V(0, .05, 0)), t(bow), ((0, .19), (.4, .2), (1, .155)), sides=8)
        with part(enemy, side + 'Leg', P) as shape:
            ball(shape, bow, (.16, .15, .17), sides=6, bands=3)
            shape.lathe(t(bow), t(ankle + out * .05), ((0, .15), (.3, .17), (1, .115)), sides=8)
            tufts(shape, [(bow * .7 + ankle * .3 + V(sign * .08, 0, -.12), bow * .5 + ankle * .5 + V(sign * .1, 0, -.24))], .1)
        with part(enemy, side + 'Foot', P) as shape:
            x, y, z = (float(v) for v in ankle)
            shape.box((x + sign * .06, y / 2 + .02, z + .13), (.3, y + .06, .58), taper=(.8, .6), top_shift=(0, -.1))
            for dx in (-.09, 0, .09):
                shape.box((x + sign * .06 + dx, .04, z + .45), (.085, .08, .1), taper=(.6, .4))                        # blunt toes
    low = float(hips[1]) - .5
    with part(enemy, 'Hips', P) as shape:
        shape.lathe((0, low, .03), t(hips + V(0, .02, .05)), ((0, .33), (1, .36)), sides=10, squash=.82)
        shape.lathe(t(hips + V(0, -.04, .05)), t(hips + V(0, .07, .05)), ((0, .39), (1, .39)), sides=10, squash=.84)   # the belt
        skirt = []
        for index in range(10):                                                           # a ragged hem of fur over the thighs
            angle = index * 2 * pi / 10 + .31
            drop = (.22, .12, .25, .15, .21, .11, .24, .14, .22, .16)[index]
            root = V(.26 * sin(angle), low + .05, .03 + .21 * cos(angle))
            skirt.append((root, root + V(.07 * sin(angle), -drop, .05 * cos(angle))))
        tufts(shape, skirt, .12)
    with part(enemy, 'Spine', P) as shape:                                               # the gut
        shape.lathe(t(hips + V(0, -.02, .07)), t(chest + V(0, -.04, .07)), ((0, .34), (.4, .42), (1, .39)), sides=10, squash=1.0)
    with part(enemy, 'Spine2', P) as shape:
        shape.lathe(t(chest + V(0, -.12, .07)), t(neck + V(0, .0, .02)), ((0, .39), (.45, .43), (1, .36)), sides=10, squash=.78)   # barrel chest, forward
        ball(shape, neck + V(0, -.06, -.1), (.45, .2, .3), sides=10)
        ball(shape, neck + V(0, -.06, -.1), (.27, .3, .28), sides=8)                                                   # and the neck that rises out of it                                                   # the slope of the shoulders: one low hump
        tufts(shape, [(neck + V(x, .0, -.3), neck + V(x * 1.15, -.2 - .04 * (index % 2), -.47)) for index, x in enumerate((-.3, -.1, .1, .3))], .1)   # fur down the back
    # The strap across the chest, on a bone of its own so that it can come away: shoulder to hip, with four studs.
    line = [V(-.3, 1.85, .1), V(-.2, 1.74, .33), V(.0, 1.57, .43), V(.2, 1.44, .47), V(.38, 1.3, .36)]
    with part(enemy, 'Spine1', 'StrapRed') as shape:
        for a, b in zip(line, line[1:]):
            shape.tube(t(a), t(b), .055, sides=4)
        shape.tube(t(line[0]), t(V(-.3, 1.84, -.2)), .055, sides=4)
    with part(enemy, 'Spine1', packkit.GLOW) as shape:                                   # four studs: four hits
        for a, b in zip(line, line[1:]):
            shape.box(t((a + b) / 2 + V(0, 0, .065)), (.08, .08, .05))
    centre = head + V(0, .05, .2)                                                         # a small head, low and forward
    with part(enemy, 'Head', P) as shape:
        shape.box(t(centre + V(0, .03, -.02)), (.25, .2, .27), taper=(.72, .8))                                        # skull
        shape.box(t(centre + V(0, .05, .12)), (.26, .06, .08))                                                         # brow
        shape.box(t(centre + V(0, -.12, .07)), (.31, .15, .32), taper=(.85, .85))                                      # the jaw: wider than the skull, and ahead of it
        shape.tube(t(centre + V(0, -.2, .1)), t(centre + V(0, -.34, .16)), .08, .01, sides=4)                          # beard
        for sign in (-1, 1):
            shape.tube(t(centre + V(sign * .1, -.06, .2)), t(centre + V(sign * .11, .03, .22)), .028, .006, sides=4)   # two teeth of the underbite
    with part(enemy, 'Head', 'StrapRed') as shape:
        for sign in (-1, 1):
            shape.box(t(centre + V(sign * .065, .0, .125)), (.06, .03, .02))                                           # eyes under the brow
    with part(enemy, 'Neck', P) as shape:                                                # a helmet plate swept back, one short crest; it comes away
        shape.hull([[t(centre + V(-w, y0, z)), t(centre + V(w, y0, z)), t(centre + V(w * .7, y1, z)), t(centre + V(-w * .7, y1, z))]
                    for z, w, y0, y1 in ((.13, .1, .1, .15), (.0, .12, .12, .2), (-.2, .09, .1, .2))])
        shape.plate([t(centre + V(0, .17, .1)), t(centre + V(0, .27, -.02)), t(centre + V(0, .25, -.2)), t(centre + V(0, .17, -.22))], .06)
    enemy.gun(brute_shot())
    enemy.detach('Spine1', impulse=(.8, 2.2, 2.0), spin=5, variance=.5, mass=1.0, name='Raiders_Bruiser_Strap_Detach')
    enemy.detach('Neck', impulse=(0, 3.0, -1.2), spin=7, variance=.5, mass=1.0, name='Raiders_Bruiser_Helmet_Detach')
    enemy.mass_scale(1.8)
    return enemy


def energy_shield():
    """-> (body, glow) of the Jackal's shield, in the frame of the stock one (centred on its own origin, facing along
    z): a disc a metre across with a notch cut in one edge to shoot through, a bright rim and an inner ring, thrown
    by a gauntlet at its middle. The stock hit box of the shield is left alone."""
    outline = []
    for index in range(20):
        angle = index * 2 * pi / 20
        radius = .5 if not 5.2 < angle < 5.95 else .3
        outline.append((radius * cos(angle), radius * sin(angle)))
    pane = Shape()
    pane.profile(outline, -.01, .01, axis='z')
    for a, b in zip(outline, outline[1:] + outline[:1]):
        pane.tube((a[0], a[1], 0), (b[0], b[1], 0), .022, sides=4)
    for index in range(12):
        a, b = index * 2 * pi / 12, (index + 1) * 2 * pi / 12
        pane.tube((.27 * cos(a), .27 * sin(a), .012), (.27 * cos(b), .27 * sin(b), .012), .01, sides=4)
    frame = Shape()
    frame.box((0, 0, -.035), (.17, .24, .07), taper=(.8, .8))
    frame.tube((0, -.1, -.06), (0, .1, -.06), .02, sides=6)
    return frame, pane


def jackal(group):
    """Shield: a thin bird of a thing. A narrow chest carried forward, a long neck, a long narrow head with a beak
    and a fan of quills swept back from the skull, thin legs bent the other way on three-toed feet, and on its
    forearm a round energy shield a metre across. In the game the stock shield enemy carries its shield in front of
    its body as it runs at the player; the disc is then the outline."""
    enemy = group.enemy('Shield', 'robot_shield', scale=.95)
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    arms(enemy, 'Teal', (.05, .04), (.042, .034), hand=.12, hand_radius=.035, sides=6)
    raptor_legs(enemy, 'Teal', .68)
    for side, sign in (('Left', -1), ('Right', 1)):                                      # a third toe, out to the side: a bird's foot
        x, y, z = (float(v) for v in J[side + 'Foot'])
        with part(enemy, side + 'Foot', 'Teal') as shape:
            shape.tube((x + sign * .04, .04, z + .05), (x + sign * .2, .03, z + .28), .035, .01, sides=4)
        with part(enemy, side + 'ForeArm', 'Teal') as shape:
            elbow, wrist = J[side + 'ForeArm'], J[side + 'Hand']
            shape.box(t(elbow * .4 + wrist * .6), (.075, .075, .2))                                                   # bracer
    with part(enemy, 'Hips', 'Teal') as shape:
        shape.box(t(hips + V(0, -.02, -.02)), (.26, .17, .22), taper=(.8, .9))
        shape.tube(t(hips + V(0, .0, -.1)), t(hips + V(0, -.2, -.42)), .06, .01, sides=5)                             # a stub of a tail
    with part(enemy, 'Spine', 'Teal') as shape:
        shape.tube(t(hips + V(0, .04, 0)), t(chest + V(0, -.02, .06)), .08, .1, sides=8, squash=1.2)
    with part(enemy, 'Spine2', 'Teal') as shape:
        shape.lathe(t(chest + V(0, -.08, .05)), t(neck + V(0, .02, .12)), ((0, .11), (.5, .17), (1, .07)), sides=8, squash=1.3)   # a keeled chest, forward
        shape.tube(t(neck + V(0, -.02, .1)), t(J['Head'] + V(0, .1, .22)), .045, .04, sides=6)                         # a long neck, forward
        for sign in (-1, 1):
            shape.box(t(J[('Left' if sign < 0 else 'Right') + 'Arm'] + V(sign * .0, .03, 0)), (.14, .1, .16), taper=(.6, .7))
    head = J['Head'] + V(0, .12, .26)
    with part(enemy, 'Head', 'Teal') as shape:
        shape.hull([[t(head + V(-w, y0, z)), t(head + V(w, y0, z)), t(head + V(w * .5, y1, z)), t(head + V(-w * .5, y1, z))]
                    for z, w, y0, y1 in ((-.16, .05, -.02, .1), (-.04, .085, -.07, .13), (.1, .07, -.07, .09), (.3, .035, -.06, .03), (.46, .01, -.05, -.03))])   # skull and beak
        shape.tube(t(head + V(0, -.07, .02)), t(head + V(0, -.1, .34)), .04, .008, sides=5)                           # lower jaw
        for lean, lift, back, length in ((-48, .0, .0, .3), (-24, .02, -.04, .38), (0, .03, -.06, .42), (24, .02, -.04, .38), (48, .0, .0, .3)):
            side_x = sin(radians(lean))
            root = head + V(side_x * .05, .09, -.1)
            shape.tube(t(root), t(root + V(side_x * length * .7, lift + cos(radians(lean)) * length * .5, back - length * .85)), .03, .004, sides=5)   # quills, fanned
    with part(enemy, 'Head', packkit.GLOW) as shape:
        for sign in (-1, 1):
            ball(shape, head + V(sign * .075, .05, .03), (.03, .045, .05), sides=6, bands=3)                          # big eyes on the sides of the head
    enemy.shield(*energy_shield())
    enemy.static_materials(body='Teal', shield_glow='ShieldCyan')
    enemy.gun(plasma_pistol())
    return enemy


def ring(z, half, bottom, top, points=8, pinch=1.0):
    """A rounded cross-section of a hull at z: an ellipse, flatter underneath."""
    middle, height = (bottom + top) / 2, (top - bottom) / 2
    out = []
    for index in range(points):
        angle = index * 2 * pi / points + pi / points
        y = sin(angle)
        out.append((half * cos(angle) * (pinch if y > 0 else 1), middle + height * y, z))
    return out


def hover_bike(enemy, paint):
    """The mount, where the stock set has a horse: rigid on the horse's steadiest bone, so it floats and pitches a little.

    In the space of the stock mount: ground at y 0, forward +z; the rider's middle rides at about (0, 1.72, .66)
    and its feet at (+-.31, .73, .55), as on a horse. So the hull is a tall bulb: the rider's legs are inside it and
    only the chest, arms and head show over the cowl. From the front: a fat rounded cowl with a lit slot, a short
    wing each side swept forward and a little down to a rounded pod, and a lit belly.
    """
    bone = 'Spine2'
    hull = Shape()
    stations = [(-1.05, .14, .98, 1.16), (-.6, .36, .76, 1.3), (-.1, .52, .62, 1.36), (.5, .6, .56, 1.44),
                (1.1, .62, .56, 1.6), (1.6, .54, .62, 1.54), (1.95, .36, .76, 1.36), (2.12, .14, .92, 1.16)]   # (z, half width, bottom, top)
    hull.hull([ring(z, w, y0, y1, pinch=.8) for z, w, y0, y1 in stations])
    hull.box((0, 1.34, -.62), (.3, .22, .5), taper=(.7, .8))                                          # the seat's back
    for sign in (-1, 1):
        # A short thick wing, forward and a little down, and a pod on its end.
        hull.hull([[(sign * .45, .78, .2), (sign * .45, 1.06, .2), (sign * .45, 1.1, 1.2), (sign * .45, .76, 1.2)],
                   [(sign * 1.05, .66, .85), (sign * 1.05, .86, .85), (sign * 1.05, .9, 1.65), (sign * 1.05, .64, 1.65)]])
        hull.lathe((sign * 1.12, .76, .55), (sign * 1.12, .76, 2.3), ((0, .06), (.2, .22), (.6, .25), (.88, .18), (1, .05)), sides=8)
    enemy.mount_part(bone, paint, hull)
    lit = Shape()
    lit.box((0, .56, .55), (.6, .05, 1.9))                                                            # the belly
    for sign in (-1, 1):
        lit.box((sign * 1.12, .5, 1.4), (.26, .04, 1.1))                                              # under each pod
        lit.tube((sign * 1.12, .76, 2.29), (sign * 1.12, .76, 2.33), .07, sides=6)                    # and its nose
    lit.box((0, 1.12, 1.98), (.5, .1, .1))                                                            # the slot in the cowl's face
    lit.box((0, 1.07, -1.06), (.2, .1, .04))                                                          # the drive, at the tail
    enemy.mount_part(bone, packkit.GLOW, lit)
    guns = Shape()
    for sign in (-1, 1):
        guns.tube((sign * .2, .74, 1.9), (sign * .2, .7, 2.4), .06, .04, sides=6)                     # twin cannon under the nose
    enemy.mount_part(bone, 'PlasmaBlue', guns)


def rider(group):
    """Mounted: an Elite-built pilot on a hover bike."""
    enemy = group.enemy('Mounted', 'robot_mounted', scale=1.06)
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    arms(enemy, 'Violet', (.08, .065), (.066, .05))
    raptor_legs(enemy, 'Violet', 1.0)
    with part(enemy, 'Hips', 'Violet') as shape:
        shape.box(t(hips + V(0, -.03, 0)), (.34, .2, .23), taper=(.85, .9))
    with part(enemy, 'Spine', 'Violet') as shape:
        shape.lathe(t(hips + V(0, .04, 0)), t(chest - V(0, .02, 0)), ((0, .13), (.4, .11), (1, .19)), sides=8, squash=1.25)
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', 'Violet') as shape:
        shape.box(t(middle - V(0, .03, -.02)), (.46, float(neck[1] - chest[1]) + .2, .3), taper=(1.34, .9))
        elite_neck(shape, enemy)
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        shape.box(t(middle + V(0, .0, .175)), (.2, .1, .02))
    for side, sign in (('Left', -1), ('Right', 1)):
        with part(enemy, side + 'Shoulder', 'Violet') as shape:
            shape.dome(t(J[side + 'Arm'] + V(sign * .05, .0, 0)), (.19, .15, .19), sides=8, bands=3, sweep=100)
    elite_head(enemy, 'Violet')
    hover_bike(enemy, 'Violet')
    enemy.gun(plasma_rifle())
    enemy.detach('Head', impulse=(0, 3.2, -1.4), spin=7, variance=.5, mass=1.5, name='Raiders_Rider_Helmet_Detach')
    return enemy


def monitor(group):
    """FlyingBomb: a floating monitor. A rounded, slightly cube-ish metal shell, one big blue eye in a ring on its
    face, three small fins. The stock skull is 0.16 m wide, 0.25 tall and 0.22 deep and is drawn at twice that; the
    shell is 0.21 a side about the same middle, so what looks hittable is."""
    enemy = group.enemy('FlyingBomb', 'flying_skull')
    cx, cy, cz = 0, .07, .02

    def octagon(z, half, cut):
        a, b = half, half - cut
        return [(cx + x, cy + y, cz + z) for x, y in ((b, -a), (a, -b), (a, b), (b, a), (-b, a), (-a, b), (-a, -b), (-b, -a))]
    shell = Shape()
    shell.hull([octagon(-.105, .05, .02), octagon(-.08, .092, .034), octagon(.0, .105, .036), octagon(.07, .1, .036), octagon(.098, .078, .03)])
    for index in range(8):                                                                # the ring round the eye, proud of the face
        a, b = index * pi / 4, (index + 1) * pi / 4
        shell.tube((cx + .064 * cos(a), cy + .064 * sin(a), cz + .1), (cx + .064 * cos(b), cy + .064 * sin(b), cz + .1), .014, sides=4)
    for turn in (0, 120, 240):                                                            # three fins: one on top, two below
        shell.box((0, .118, -.02), (.022, .04, .11), rot=euler(z=turn), at=(cx, cy, cz), taper=(1, .5))
    enemy.part('Head', 'Steel', shell)
    eye = Shape()
    eye.tube((cx, cy, cz + .09), (cx, cy, cz + .104), .05, sides=8)
    eye.tube((cx, cy, cz - .1), (cx, cy, cz - .112), .03, sides=6)                        # a small light at the back
    enemy.part('Head', 'PlasmaBlue', eye)
    return enemy


def flash():
    """A burst of plasma, about one unit across: a fat ball with four stubby lobes."""
    shape = Shape()
    shape.dome((0, 0, .08), (.36, .36, .4), sides=8, bands=4, sweep=180)
    for turn in (45, 135, 225, 315):
        x, y = .5 * cos(turn * pi / 180), .5 * sin(turn * pi / 180)
        shape.tube((0, 0, .0), (x, y, .1), .16, .03, sides=5)
    return shape


def enemy_pack():
    from . import halo_entrances as E
    # The glass variant (packs_e: the panes' RingPane and RingEdge) is 1.3.0, so a game file holding the glass-less
    # 1.2.0 of the same id is never taken to have it already.
    pack = packkit.EnemyPack(PACK_ID, SET, version='1.3.0' if E.ON else '1.2.0', author='Gunkata', license='MIT',
                             description='Alien raiders told apart by outline: a short orange runt with a pyramid tank on its back '
                                         '(one hit), a tall blue champion with a swept helmet, four open mandibles and legs bent the other '
                                         'way (two), a grey-brown ape of a bruiser with long arms (four), a thin teal quillback behind a '
                                         'round energy shield, a violet rider on a hover bike, and a floating one-eyed orb. They '
                                         'fire fat green-white plasma bolts.')
    group = pack.enemy_set(SET, based_on='Robots')
    # One paint over the whole body of each kind, far apart in hue; the glows are what contrasts.
    group.body('Orange', (.85, .33, .03))
    group.body('Blue', (.05, .16, .75))
    group.body('Fur', (.27, .21, .17), edge=(.62, .56, .5))
    group.body('Teal', (.03, .45, .38))
    group.body('Violet', (.38, .08, .62))
    group.body('Steel', (.5, .53, .58))
    group.glow('PlasmaGreen', (.25, 1.0, .2))
    group.glow('PlasmaBlue', (.2, .65, 1.0))
    group.glow('ShieldCyan', (.25, .95, 1.0))
    group.glow('StrapRed', (.5, .07, .03))
    if E.ON:          # GUNKATA_HALO_ENTRANCES (gen2): the hard-light panes of the bridge's bars (halo_places.PANE, EDGE)
        pack.prop_material('glass', 'RingPane', (.55, .85, 1.0), opacity=.3)
        pack.prop_material('additive', 'RingEdge', (.2, .38, .5))      # gen4: dimmer edges
    grunt(group)
    elite(group)
    brute(group)
    jackal(group)
    rider(group)
    monitor(group)
    # A Robots-based set can only make its bolt fatter or thinner (radial, 2 is the most) and tint it: so the fattest
    # bolt, and every colour of its material as bright as the format takes. Green-white: no act of the level lights
    # anything green, and its glows are cyan, blue, cream and pink, so a blue bolt is the one that gets lost.
    group.shots(projectile={'kind': 'radial', 'scale': 2.0}, cheap={'kind': 'radial', 'scale': 2.0},
                flash=flash(), gradient=[[1, 1, 1], [.6, 1.0, .5], [.1, 1.0, .15]],
                tint={'base': [.5, 1.0, .35], 'tint': [.55, 1.0, .4], 'frame': [.1, .8, .12],
                      'fresnel': [.95, 1.0, .9], 'emission': [.55, 1.0, .4]})
    return pack
