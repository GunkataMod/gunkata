"""The enemies of the level `pirates`: the enemy set "DrownedCrew", as an asset pack (docs/packs.md).

A cursed pirate crew, every kind told apart by outline first (in the headset an enemy is a tinted silhouette: one
dominant paint per kind, and glow parts that contrast with it). On the game's henchman skeletons, the rider on the
robot's mounted skeleton:

    deckhand        Normal, one hit    a skeleton: rods for bones, a cage of ribs in the open front of a torn shirt
                                       whose ragged tails flap at the hips, ragged breeches to the knee, a bare skull
                                       with a jaw, a knotted bandana whose two tails fly out behind. Bone. Lit eye
                                       sockets. A long flintlock pistol. The skull flies off.
    officer         Tough, two hits    a man in a long coat: a tricorn hat a hand's width wider than the shoulders
                                       with a plume swept back off it, a coat whose skirts flare out to the knee,
                                       wide turned-back cuffs, tall boots with folded tops, a cutlass in its
                                       scabbard on the left hip, a beard. Crimson. Two lit buttons. The hat flies.
    sea captain     Heavy, four hits   the captain of the ghost ship as in the second and third films: an octopus's
                                       head whose mantle sweeps back from under a wide crusted tricorn with its
                                       corners drawn into horns, no nose, a beard of long tentacles to the belt that
                                       curl at the ends, a high collar, a long barnacled coat to the shins, a great
                                       crab claw for a left arm, a tentacle forefinger, a crab's leg for a right leg,
                                       a pipe, a cutlass. Black-green coat, olive-tan beard. Pale lit eyes, the
                                       beard's ends faintly lit, an ember in the pipe, four lit barnacles on the
                                       shoulders. The claw and the hat come away.
    hatch bearer    Shield             a deckhand in a knit cap and a sash behind a ship's hatch grating carried as a
                                       shield: a square lattice of timbers in a frame, iron straps across it. Tar.
    sea-horse rider Mounted            a skeleton rider on a sea beast that gallops on the horse's bones: a long
                                       snouted head, a fin crest down its neck, webbed flippers for forelegs, a fish's
                                       body that runs back into a curled tail with a fluke. Abyss blue.
    powder bomb     FlyingBomb         a black iron ball with a band round it and a short neck, a curled fuse and a
                                       spark at its end.

Why these two of the choices: the mounted base gallops on a horse skeleton with five tail bones, so a sea beast
with a fish's tail moves as an animal (its flippers paddle, its tail swings) where a gun carriage would bob on
legs it has not got. A round bomb with a lit fuse is the one flying thing that reads at a glance at two metres
across; a bird of bones is all thin parts and is lost at that size.

They fire musket balls: round, short-trailed slugs and a flash of orange (the set is based on the game's Normal
set, whose henchmen these are). Our own geometry throughout; nothing is copied.

    python3 -m gunkata pack build pirates --preview local-scenes/pirates-enemies.png
"""
from math import cos, pi, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Shape, euler

PACK_ID = 'blacktide.drownedcrew'
SET = 'DrownedCrew'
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


def unit(vector):
    return vector / np.linalg.norm(vector)


# ---------------------------------------------------------------- guns (frame of the stock gun: grip top at the
# origin, muzzle toward +z). One submesh each: the game draws a gun in its own material.
MUZZLE = (0, .05, .4)


def flintlock(length=.36):
    """A long flintlock pistol: a round barrel with a flared mouth, a lock plate with its hammer, a curved butt with a
    ball pommel, a trigger guard."""
    gun = Shape()
    gun.tube((0, .05, -.02), (0, .05, length), .018, .02, sides=6)
    gun.tube((0, .05, length - .03), (0, .05, length + .02), .028, sides=6)                 # the mouth
    gun.box((0, .045, .06), (.04, .05, .2), taper=(.8, 1))                                  # the stock under the barrel
    gun.box((.02, .07, .0), (.015, .05, .08))                                               # the lock plate
    gun.box((0, 0, 0), (.012, .05, .02), rot=euler(x=-30), at=(.02, .11, -.02))                           # the hammer
    gun.tube((0, .04, -.03), (0, -.07, -.1), .025, .03, sides=6)                            # the butt, curving down and back
    gun.dome((0, -.08, -.11), (.038, .038, .038), sides=6, bands=2, sweep=180)              # its pommel
    gun.tube((0, .0, .02), (0, -.03, .06), .008, sides=3)                                   # the trigger guard
    return gun


def blunderbuss():
    """A short gun with a wide bell of a mouth: the brute's."""
    gun = Shape()
    gun.lathe((0, .06, -.02), (0, .06, .5), ((0, .03), (.6, .03), (.85, .05), (1, .09)), sides=8)
    gun.box((0, .04, .08), (.05, .06, .24))
    gun.tube((0, .03, -.03), (0, -.1, -.16), .03, .04, sides=6)
    gun.box((.025, .08, .0), (.015, .05, .08))
    return gun


def flash():
    """A puff of powder fire, about one unit across: a hot ball and a ragged collar of smoke lobes."""
    shape = Shape()
    shape.dome((0, 0, .1), (.32, .32, .45), sides=8, bands=3, sweep=180)
    for turn in range(0, 360, 60):
        x, y = .42 * cos(radians(turn)), .42 * sin(radians(turn))
        shape.tube((0, 0, 0), (x, y, .12), .16, .05, sides=4)
    return shape


# ---------------------------------------------------------------- shared limbs
def bone_limb(shape, a, b, radius, knobs=True):
    """A bone between two joints: a rod with a knob at each end."""
    shape.tube(t(a), t(b), radius, radius * .85, sides=5)
    if knobs:
        ball(shape, a, (radius * 1.5,) * 3, sides=5, bands=2)


def skull(shape, centre, size=1.0):
    """A skull: a dome of a cranium, the cheekbones and a jaw a little forward of it. `centre` is the middle of the
    cranium."""
    s = size
    ball(shape, centre + V(0, .02 * s, 0), (.1 * s, .105 * s, .115 * s), sides=8, bands=3)
    shape.box(t(centre + V(0, -.05 * s, .04 * s)), (.17 * s, .09 * s, .15 * s), taper=(.85, 1))          # the face
    shape.box(t(centre + V(0, -.12 * s, .06 * s)), (.12 * s, .05 * s, .1 * s), taper=(.9, 1))            # the jaw
    shape.box(t(centre + V(0, -.085 * s, .115 * s)), (.11 * s, .03 * s, .02 * s))                       # teeth


def eyes(shape, centre, size=1.0, spread=.042):
    for sign in (-1, 1):
        shape.box(t(centre + V(sign * spread * size, -.025 * size, .125 * size)), (.045 * size, .04 * size, .02 * size))


def ribs(shape, chest, top, count=4, width=.15, depth=.11):
    """A cage of ribs round the chest: hoops from the spine round to the breastbone, open in the middle."""
    for k in range(count):
        y = top - .04 - k * .07
        w, d = width - k * .008, depth - k * .006
        points = [(sin(a) * w, cos(a) * d) for a in (radians(v) for v in (-170, -130, -90, -50, -18))]
        for sign in (-1, 1):
            for (x0, z0), (x1, z1) in zip(points, points[1:]):
                shape.tube((sign * -x0, y, float(chest[2]) + z0), (sign * -x1, y - .015, float(chest[2]) + z1), .014, sides=3)
    shape.box((0, top - .14, float(chest[2]) + depth - .01), (.04, .26, .03))                         # the breastbone


# ---------------------------------------------------------------- the deckhand
def deckhand(enemy, paint, detach=True):
    """Normal: a skeleton in a torn shirt, ragged breeches and a bandana, with a flintlock."""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        along = unit(wrist - elbow)
        with part(enemy, side + 'Arm', paint) as shape:
            bone_limb(shape, shoulder, elbow, .026)
            # A torn sleeve to the elbow: a short flared cuff of rags.
            shape.lathe(t(shoulder), t(shoulder * .45 + elbow * .55), ((0, .07), (.7, .075), (1, .09)), sides=5)
            for k in range(3):
                a = radians(k * 120 + 30)
                rag = shoulder * .4 + elbow * .6 + V(0, -.02, 0)
                shape.tube(t(rag + V(cos(a) * .06, 0, sin(a) * .06)), t(rag + V(cos(a) * .07, -.11, sin(a) * .07)), .03, .005, sides=3)
        with part(enemy, side + 'ForeArm', paint) as shape:
            bone_limb(shape, elbow, wrist, .02)
            shape.tube(t(elbow + V(0, -.012, 0)), t(wrist + V(0, -.012, 0)), .013, sides=3)            # the second bone
        with part(enemy, side + 'Hand', paint) as shape:
            for k in (-1, 0, 1):
                shape.tube(t(wrist), t(wrist + along * .09 + V(0, -.02, k * .025)), .011, .006, sides=3)
        hip, knee, ankle, toe = J[side + 'UpLeg'], J[side + 'Leg'], J[side + 'Foot'], J[side + 'ToeBase']
        with part(enemy, side + 'UpLeg', paint) as shape:
            # Ragged breeches from the hip to above the knee, the hem cut in tongues.
            shape.lathe(t(hip + V(0, .06, 0)), t(knee + V(0, .1, 0)), ((0, .1), (.5, .095), (1, .1)), sides=6)
            for k in range(5):
                a = radians(k * 72 + 10)
                rag = knee + V(cos(a) * .085, .1, sin(a) * .085)
                shape.tube(t(rag), t(rag + V(cos(a) * .02, -.09 - .03 * (k % 2), sin(a) * .02)), .035, .005, sides=3)
        with part(enemy, side + 'Leg', paint) as shape:
            bone_limb(shape, knee, ankle, .026)
        with part(enemy, side + 'Foot', paint) as shape:
            x, y, z = (float(v) for v in ankle)
            shape.box((x, .03, z + .07), (.08, .05, .24), taper=(.7, .7))                             # bare bones of a foot
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips + V(0, -.03, 0)), (.26, .13, .16), taper=(.7, 1))                            # the pelvis
        shape.lathe(t(hips + V(0, -.04, 0)), t(hips + V(0, .03, 0)), ((0, .14), (1, .14)), sides=8, squash=.8)   # a rope belt
        for k, (x, drop) in enumerate(((-.12, .16), (-.05, .1), (.07, .18), (.13, .12))):               # the shirt's ragged tails
            shape.plate([(x - .04, float(hips[1]) + .02, .09), (x + .04, float(hips[1]) + .02, .09),
                         (x + .02, float(hips[1]) - drop, .11), (x - .02, float(hips[1]) - drop + .05, .11)], .012)
    with part(enemy, 'Spine', paint) as shape:
        for k in range(4):                                                                             # the spine: knuckled
            y = float(hips[1]) + .05 + k * .09
            shape.box((0, y, -.02), (.05, .05, .05))
        shape.tube(t(hips + V(0, .02, -.02)), t(chest + V(0, 0, -.02)), .018, sides=4)
    with part(enemy, 'Spine2', paint) as shape:
        top = float(neck[1]) - .03
        ribs(shape, chest, top)
        shape.box((0, top + .01, -.0), (.36, .04, .08))                                               # collar bones
        # The torn shirt: open down the front, its two halves hanging off the shoulders and back.
        for sign in (-1, 1):
            shape.plate([(sign * .13, top + .03, .08), (sign * .21, top + .02, .04), (sign * .2, top - .38, .02), (sign * .16, top - .3, .1)], .015)
            shape.plate([(sign * .2, top + .02, .05), (sign * .2, top + .02, -.1), (sign * .18, top - .36, -.09), (sign * .19, top - .34, .03)], .015)
        for sign in (-1, 1):                                                                     # the back torn away between the shoulder blades
            shape.plate([(sign * .06, top + .02, -.1), (sign * .2, top + .02, -.1), (sign * .17, top - .36, -.1), (sign * .1, top - .3, -.1)], .015)
        shape.tube(t(neck + V(0, -.04, 0)), t(head + V(0, .0, .01)), .02, sides=4)                    # the neck bones
    cranium = head + V(0, .1, .02)
    with part(enemy, 'Head', paint) as shape:
        skull(shape, cranium)
        # The bandana: a cap tied over the cranium, a knot at the back and two tails that fly out behind.
        shape.dome(t(cranium + V(0, .045, -.005)), (.12, .09, .13), sides=8, bands=2, sweep=90)
        knot = cranium + V(0, .02, -.12)
        ball(shape, knot, (.035, .035, .03), sides=5, bands=2)
        for sign in (-1, 1):
            shape.plate([t(knot + V(sign * .01, .01, 0)), t(knot + V(sign * .03, -.02, 0)), t(knot + V(sign * .12, -.12, -.16)),
                         t(knot + V(sign * .1, -.04, -.18))], .012)
    with part(enemy, 'Head', packkit.GLOW) as shape:
        eyes(shape, cranium)
    enemy.gun(flintlock(), muzzle=MUZZLE)
    if detach:
        enemy.detach('Head', impulse=(.3, 3.6, -1.6), spin=10, variance=.5, mass=.5, name='DrownedCrew_Skull_Detach')
    return cranium


# ---------------------------------------------------------------- the officer
def tricorn(shape, centre, width=.8):
    """A tricorn: a low round crown and a brim turned up into three walls, a point at the front and two behind,
    seen from above a triangle; `centre` is the middle of the crown's base."""
    shape.lathe(t(centre), t(centre + V(0, .12, 0)), ((0, .12), (.7, .115), (1, .09)), sides=8)
    front = centre + V(0, -.02, width * .5)
    left, right = centre + V(-width / 2, .02, -width * .24), centre + V(width / 2, .02, -width * .24)
    for a, b in ((front, left), (left, right), (right, front)):
        mid = (a + b) / 2
        mid_top = mid + (centre - mid) * .3 + V(0, .2, 0)
        a_top, b_top = a + (centre - a) * .15 + V(0, .07, 0), b + (centre - b) * .15 + V(0, .07, 0)
        shape.plate([t(a), t(mid), t(mid_top), t(a_top)], .025)
        shape.plate([t(mid), t(b), t(b_top), t(mid_top)], .025)
    for k in (front, left, right):
        ball(shape, k + V(0, .07, 0), (.03, .07, .03), sides=4, bands=2)                              # the cocked points


def officer(enemy, paint):
    """Tough: a tricorn with a plume, a long coat whose skirts flare to the knee, wide cuffs, tall boots, a cutlass
    on the left hip, a beard."""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        along = unit(wrist - elbow)
        with part(enemy, side + 'Arm', paint) as shape:
            ball(shape, shoulder, (.085, .08, .085), sides=6, bands=2)
            shape.tube(t(shoulder), t(elbow), .065, .058, sides=6)
        with part(enemy, side + 'ForeArm', paint) as shape:
            shape.tube(t(elbow), t(wrist), .055, .05, sides=6)
            shape.lathe(t(elbow * .4 + wrist * .6), t(wrist - along * .01), ((0, .075), (1, .11)), sides=6)   # the wide turned-back cuff
        with part(enemy, side + 'Hand', paint) as shape:
            shape.box(t(wrist + along * .05), (.06, .08, .07))
        hip, knee, ankle = J[side + 'UpLeg'], J[side + 'Leg'], J[side + 'Foot']
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .04, 0)), t(knee), .085, .07, sides=6)
        with part(enemy, side + 'Leg', paint) as shape:                                              # a tall boot with a folded top
            shape.lathe(t(knee + V(0, .1, 0)), t(knee + V(0, -.04, 0)), ((0, .1), (1, .085)), sides=7)
            shape.lathe(t(knee + V(0, -.04, 0)), t(ankle), ((0, .072), (1, .062)), sides=7)
        with part(enemy, side + 'Foot', paint) as shape:
            x, y, z = (float(v) for v in ankle)
            shape.box((x, .05, z + .08), (.11, .1, .3), taper=(.85, .8))
            shape.box((x, .015, z - .06), (.08, .03, .06))                                             # the heel
    with part(enemy, 'Hips', paint) as shape:
        # The coat's skirts: from the waist flaring out to the knees, split at the front.
        waist, hem = float(hips[1]) + .02, float(J['LeftLeg'][1]) - .02
        sides = 10
        for k in range(sides):
            a0, a1 = 2 * pi * k / sides + pi / sides, 2 * pi * (k + 1) / sides + pi / sides
            if k in (2,):                                                                               # the split, in front
                continue
            top = [(sin(a) * .19, waist, cos(a) * .15) for a in (a0, a1)]
            low = [(sin(a) * .42, hem - .08 - (.06 if k % 2 else 0), cos(a) * .36) for a in (a1, a0)]   # flaring wide to below the knee
            shape.plate(top + low, .015)
        shape.lathe((0, waist - .1, 0), (0, waist + .04, 0), ((0, .2), (1, .19)), sides=8, squash=.8)
    with part(enemy, 'Spine', paint) as shape:
        shape.lathe(t(hips + V(0, .02, 0)), t(chest), ((0, .19), (1, .21)), sides=8, squash=.78)
        shape.lathe(t(hips + V(0, .04, 0)), t(hips + V(0, .16, 0)), ((0, .23), (1, .23)), sides=8, squash=.8)   # the sash, knotted at the hip
        shape.tube(t(hips + V(.2, .08, .08)), t(hips + V(.28, -.32, .12)), .06, .035, sides=4)
        shape.tube(t(hips + V(.22, .08, .06)), t(hips + V(.32, -.24, .02)), .05, .03, sides=4)
        # The cutlass in its scabbard on the left hip, hanging down and back; its basket hilt forward.
        top = hips + V(-.22, .06, .1)
        shape.tube(t(top), t(top + V(-.04, -.62, -.28)), .025, .015, sides=4)
        shape.dome(t(top + V(0, .05, .06)), (.07, .06, .06), sides=6, bands=2, sweep=180)
        shape.tube(t(top + V(0, .04, .06)), t(top + V(0, .17, .14)), .018, sides=4)                    # the grip
    with part(enemy, 'Spine2', paint) as shape:
        top = float(J['LeftArm'][1]) + .05
        shape.lathe(t(chest + V(0, -.08, 0)), (0, top, float(chest[2])), ((0, .22), (.7, .25), (1, .2)), sides=8, squash=.75)
        for sign in (-1, 1):                                                                           # lapels, turned back
            shape.plate([(sign * .03, top - .02, .17), (sign * .16, top - .02, .14), (sign * .1, top - .32, .19), (sign * .03, top - .36, .2)], .02)
        shape.box((0, top + .02, -.02), (.18, .08, .14))                                               # the collar
    with part(enemy, 'Spine2', packkit.GLOW) as shape:                                                # two lit buttons: two hits
        for y in (-.02, -.13):
            ball(shape, chest + V(.07, y + .1, .2), (.03, .03, .025), sides=5, bands=2)
    face = head + V(0, .1, .03)
    with part(enemy, 'Head', paint) as shape:
        shape.box(t(face), (.17, .22, .19), taper=(.9, .9))
        shape.box(t(face + V(0, -.13, .05)), (.15, .14, .12), taper=(.5, 1))                           # the beard, to a point
        shape.box(t(face + V(0, .0, -.1)), (.19, .24, .08))                                            # long hair behind
        shape.tube(t(face + V(0, -.06, -.12)), t(face + V(0, -.26, -.15)), .05, .02, sides=4)          # and its tail
    with part(enemy, 'Head', packkit.GLOW) as shape:
        eyes(shape, face + V(0, .05, -.01), spread=.045)
    brim = face + V(0, .1, -.01)
    with part(enemy, 'Neck', paint) as shape:                                                         # the hat, on a bone of its own
        tricorn(shape, brim)
        plume = brim + V(-.22, .12, -.05)                                                              # a plume off its side, swept back
        for k in range(4):
            shape.plate([t(plume + V(-.02 * k, .02 * k, -.07 * k)), t(plume + V(-.03 - .02 * k, .07 + .03 * k, -.1 - .07 * k)),
                         t(plume + V(-.05 - .02 * k, .03 + .02 * k, -.14 - .07 * k))], .01)
    enemy.gun(flintlock(.3), muzzle=(0, .05, .34))
    enemy.detach('Neck', impulse=(.6, 3.8, -1.2), spin=9, variance=.5, mass=.4, name='DrownedCrew_Hat_Detach')
    return enemy


# ---------------------------------------------------------------- Davy Jones
def barnacle(shape, at, size=.05):
    shape.lathe(t(at), t(at + V(0, size * 1.2, 0)), ((0, size), (.8, size * .7), (1, size * .35)), sides=5)


def curve(shape, points, r0, r1, sides=4):
    """A tapering tube along a polyline: one tube a span, the radius falling from r0 to r1."""
    count = len(points) - 1
    for k, (a, b) in enumerate(zip(points, points[1:])):
        shape.tube(t(a), t(b), r0 + (r1 - r0) * k / count, r0 + (r1 - r0) * (k + 1) / count, sides=sides)


def tentacle(root, length, spread, forward, curl, turns=1.0):
    """The points of one tentacle of the beard: down from `root`, out by `spread` (x), bowed forward by `forward`
    (z) so it lies on the chest, then a hook at the end that curls `curl` (+1 to the right, -1 to the left; 0 hangs
    straight) up and round through about `turns` of a half turn."""
    points = []
    for s in (0, .25, .5, .75, 1.0):
        points.append(root + V(spread * s * s, -length * s, forward * sin(pi * min(1.0, s * 1.4) / 2)))
    if curl:
        tip, r = points[-1], .035 + .01 * length
        for k in range(1, 3):
            a = pi * turns * k / 2
            points.append(tip + V(curl * r * (1 - cos(a)), -r * sin(a), .02 * sin(a)))
    return points


def sea_captain(enemy, paint, beard='Squid', lit=True):
    """Heavy: Davy Jones, captain of the ghost ship, as in the second and third films. Everything that tells him
    is sculpted: the octopus head whose mantle sweeps back from under the hat, the beard of long tentacles of
    different lengths that hangs to the belt and curls at the ends, no nose, the wide tricorn crusted over with its
    corners drawn out into horns, the high collar, the long barnacled captain's coat with wide cuffs flaring to the
    shins, the great crab claw of his left arm, the tentacle forefinger of his right hand, the crab's leg for a
    right leg, the pipe in his beard and the cutlass at his hip. Pale drowned eyes under the brim, an ember in the
    pipe, four lit barnacles over the shoulders: four hits."""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    # -- the arms: coat sleeves to wide turned-back cuffs; barnacle crusts on the shoulders.
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        with part(enemy, side + 'Arm', paint) as shape:
            ball(shape, shoulder + V(sign * .03, .02, 0), (.12, .11, .12), sides=6, bands=2)
            shape.tube(t(shoulder), t(elbow), .085, .075, sides=6)
            barnacle(shape, shoulder + V(sign * .05, .1, -.03), .05)
            barnacle(shape, shoulder + V(sign * .11, .06, .05), .04)
    # The coat's right forearm and its wide cuff; the hand and its tentacle forefinger, curled out.
    elbow, wrist = J['RightForeArm'], J['RightHand']
    along = unit(wrist - elbow)
    with part(enemy, 'RightForeArm', paint) as shape:
        shape.tube(t(elbow), t(wrist), .07, .06, sides=6)
        shape.lathe(t(elbow * .45 + wrist * .55), t(wrist - along * .005), ((0, .085), (1, .14)), sides=7)
    with part(enemy, 'RightHand', paint) as shape:
        shape.box(t(wrist + along * .05), (.07, .09, .08))
        finger = wrist + along * .09 + V(0, -.01, .04)
        curve(shape, [finger, finger + V(.05, -.05, .08), finger + V(.07, -.13, .1), finger + V(.03, -.18, .07),
                      finger + V(-.01, -.16, .04)], .02, .007, sides=4)
    # The left arm is the crab's: a ridged carapace from the coat's cuff, a swollen palm, two hooked jaws a
    # hand's span apart, the whole claw longer than the forearm and as broad as the head.
    elbow, wrist = J['LeftForeArm'], J['LeftHand']
    along = unit(wrist - elbow)
    down = unit(np.cross(along, V(0, 0, 1)))
    if down[1] > 0:
        down = -down
    with part(enemy, 'LeftForeArm', paint) as shape:
        shape.lathe(t(elbow), t(elbow * .55 + wrist * .45), ((0, .085), (1, .14)), sides=7)          # the coat's cuff
        shape.lathe(t(elbow * .55 + wrist * .45), t(wrist), ((0, .09), (.5, .1), (1, .085)), sides=6)
        for k in (.6, .8):                                                                             # spines on the carapace
            root = elbow * (1 - k) + wrist * k
            shape.tube(t(root - down * .07), t(root - down * .16 + along * .04), .03, .004, sides=3)
    with part(enemy, 'LeftHand', paint) as shape:
        palm_end = wrist + along * .34
        shape.lathe(t(wrist), t(palm_end), ((0, .1), (.35, .19), (.75, .2), (1, .16)), sides=8, squash=.7)
        for k in (.3, .6):                                                                             # knobs on the palm's back
            shape.tube(t(wrist + along * k * .34 - down * .17), t(wrist + along * (k * .34 + .04) - down * .26), .035, .005, sides=3)

        def jaw(root, tip, bow, width, teeth_side):
            mid = root * .5 + tip * .5 + bow
            rings = []
            for centre, half, thick in ((root, width, .075), (mid, width * .75, .055), (tip, .015, .012)):
                rings.append([t(centre + V(0, 0, -half) - down * thick), t(centre + V(0, 0, half) - down * thick),
                              t(centre + V(0, 0, half) + down * thick), t(centre + V(0, 0, -half) + down * thick)])
            shape.hull(rings)
            for k in (.3, .55):                                                                         # teeth on the inner edge
                at = root * (1 - k) + tip * k + bow * (1 - abs(1 - 2 * k)) * .8
                shape.tube(t(at), t(at + teeth_side * .07), .022, .003, sides=3)
        jaw(palm_end + down * .08, palm_end + along * .4 + down * .2, down * .1, .09, -down)            # the fixed jaw, below
        jaw(palm_end - down * .08, palm_end + along * .42 - down * .1, -down * .12, .08, down)          # the hinged one, hooked over
    # -- the legs: a sea boot on the left; on the right, below the knee, the jointed leg of a crab.
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee = J[side + 'UpLeg'], J[side + 'Leg']
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .04, 0)), t(knee), .1, .085, sides=6)
    knee, ankle = J['LeftLeg'], J['LeftFoot']
    with part(enemy, 'LeftLeg', paint) as shape:
        shape.lathe(t(knee + V(0, .08, 0)), t(knee + V(0, -.05, 0)), ((0, .11), (1, .095)), sides=7)
        shape.lathe(t(knee + V(0, -.05, 0)), t(ankle), ((0, .08), (1, .068)), sides=7)
    with part(enemy, 'LeftFoot', paint) as shape:
        x, y, z = (float(v) for v in ankle)
        shape.box((x, .05, z + .08), (.12, .1, .3), taper=(.85, .8))
    knee, ankle = J['RightLeg'], J['RightFoot']
    with part(enemy, 'RightLeg', paint) as shape:
        joint = knee * .45 + ankle * .55 + V(.03, 0, .06)                                              # the crab leg's own knee, forward
        ball(shape, knee, (.08, .08, .08), sides=6, bands=2)
        shape.lathe(t(knee), t(joint), ((0, .07), (.5, .085), (1, .05)), sides=6)
        ball(shape, joint, (.055, .055, .055), sides=5, bands=2)
        shape.lathe(t(joint), t(ankle), ((0, .05), (.4, .06), (1, .03)), sides=6)
        for k in (.3, .7):                                                                             # spines down its back
            at = knee * (1 - k) + joint * k
            shape.tube(t(at + V(0, 0, -.06)), t(at + V(0, .04, -.14)), .022, .003, sides=3)
    with part(enemy, 'RightFoot', paint) as shape:                                                    # the point it stands on
        shape.tube(t(ankle), (float(ankle[0]), .0, float(ankle[2]) + .1), .03, .006, sides=5)
    # -- the coat: long skirts from the waist to the shins, split in front, the hem ragged; a broad belt.
    with part(enemy, 'Hips', paint) as shape:
        waist, hem = float(hips[1]) + .02, .3
        sides = 12
        for k in range(sides):
            a0, a1 = 2 * pi * k / sides + pi / sides, 2 * pi * (k + 1) / sides + pi / sides
            if k in (2, 3):                                                                             # the split, in front
                continue
            top = [(sin(a) * .21, waist, cos(a) * .17) for a in (a0, a1)]
            low = [(sin(a) * .44, hem - (.07 if k % 2 else 0), cos(a) * .36) for a in (a1, a0)]
            shape.plate(top + low, .015)
        shape.lathe((0, waist - .1, 0), (0, waist + .06, 0), ((0, .23), (1, .22)), sides=9, squash=.8)       # the belt
        shape.box((0, waist - .02, .19), (.12, .1, .03))                                                      # its buckle
        for k in range(5):                                                                             # tatters off the hem behind
            a = pi + (k - 2) * .45
            root = V(sin(a) * .42, hem + .02, cos(a) * .34)
            shape.tube(t(root), t(root + V(sin(a) * .03, -.12 - .05 * (k % 2), cos(a) * .03)), .05, .008, sides=3)
        # The cutlass in its scabbard on the left hip, hanging back under the coat's edge; its basket hilt forward.
        top = hips + V(-.26, .02, .1)
        shape.tube(t(top), t(top + V(-.06, -.66, -.3)), .025, .014, sides=4)
        shape.dome(t(top + V(0, .05, .06)), (.07, .06, .06), sides=6, bands=2, sweep=180)
        shape.tube(t(top + V(0, .04, .06)), t(top + V(0, .16, .13)), .018, sides=4)
    with part(enemy, 'Spine', paint) as shape:
        shape.lathe(t(hips + V(0, .02, 0)), t(chest), ((0, .21), (1, .24)), sides=9, squash=.78)
    with part(enemy, 'Spine2', paint) as shape:
        top = float(J['LeftArm'][1]) + .05
        shape.lathe(t(chest + V(0, -.08, 0)), (0, top, float(chest[2])), ((0, .25), (.7, .28), (1, .22)), sides=9, squash=.75)
        for sign in (-1, 1):                                                                           # wide lapels
            shape.plate([(sign * .04, top - .02, .19), (sign * .19, top - .02, .15), (sign * .13, top - .34, .21), (sign * .04, top - .4, .22)], .02)
        # The high collar: stood up round the back of the neck to the ears and flaring out.
        for k in range(5):
            a0, a1 = pi * (.6 + .16 * k), pi * (.6 + .16 * (k + 1))
            low = [(sin(a) * .17, top - .03, cos(a) * .13 - .02) for a in (a0, a1)]
            high = [(sin(a) * .23, top + .27, cos(a) * .19 - .04) for a in (a1, a0)]
            shape.plate(low + high, .02)
        for at in ((-.15, -.06, .17), (.16, -.14, .16), (-.2, -.22, -.12), (.12, -.05, -.18)):          # barnacles on the coat
            barnacle(shape, chest + V(*at), .04)
    with part(enemy, 'Spine2', packkit.GLOW if lit else paint) as shape:                              # four lit barnacles: four hits
        for at in ((-.3, .2, .06), (-.24, .25, -.07), (.3, .2, .06), (.24, .25, -.07)):
            ball(shape, chest + V(*at), (.035, .035, .035), sides=5, bands=2)
    # -- the head: an octopus's. A brow and cheeks over no nose, the mantle swelling back from under the hat and
    # hanging behind; the beard of tentacles; the pipe; the siphon on the left cheek.
    face = head + V(0, .12, .06)
    tips = []
    with part(enemy, 'Head', beard) as shape:
        for k in range(13):                                                                            # the beard, to the belt
            u = (k - 6) / 6
            root = face + V(u * .1, -.06 - .035 * abs(u), .1 - .06 * u * u)
            length = .66 - .3 * abs(u) + (.06, -.05, .03, -.08, .05, 0)[k % 6]
            curl = (0, 1, -1, 1, 0, -1, 1, -1, 0, 1, -1, 0, 1)[k]
            points = tentacle(root, length, u * .2, .13 + .04 * (1 - abs(u)), curl, turns=1.2 if k % 2 else .9)
            curve(shape, points, .042 - .01 * abs(u), .007, sides=3)
            tips.append(points[4])
        for sign in (-1, 1):                                                                           # two longer feelers at the jaw's corners
            root = face + V(sign * .12, -.06, .0)
            curve(shape, tentacle(root, .46, sign * .26, .06, sign, turns=1.4), .024, .005, sides=3)
    with part(enemy, 'Head', paint) as shape:
        shape.dome(t(face + V(0, .0, -.02)), (.11, .12, .11), sides=8, bands=3)                       # the skull under the skin
        shape.box(t(face + V(0, .045, .075)), (.2, .045, .07), taper=(.9, .7))                         # the brow ridge, heavy
        shape.box(t(face + V(0, -.04, .07)), (.17, .1, .07), taper=(1, .9))                           # cheeks and upper lip: no nose
        shape.lathe(t(face + V(0, .05, -.04)), t(face + V(0, -.16, -.34)),                            # the mantle, swept back and down
                    ((0, .12), (.3, .17), (.65, .15), (1, .06)), sides=8)
        shape.tube(t(face + V(-.1, -.02, .03)), t(face + V(-.17, -.0, .08)), .025, .018, sides=5)      # the siphon
        # The pipe, gripped in the beard: a stem out to his right and up, the bowl turned up at its end.
        stem = face + V(.04, -.08, .13)
        shape.tube(t(stem), t(stem + V(.13, -.03, .09)), .012, .012, sides=4)
        shape.lathe(t(stem + V(.13, -.07, .09)), t(stem + V(.13, .02, .09)), ((0, .025), (1, .032)), sides=6)
    with part(enemy, 'Head', 'Lens') as shape:                                                         # dark sockets round the eyes
        for sx in (-1, 1):
            shape.box(t(face + V(sx * .045, .01, .105)), (.05, .038, .02))
    with part(enemy, 'Head', 'Drowned') as shape:                                                      # the pale drowned eyes
        for sx in (-1, 1):
            shape.box(t(face + V(sx * .045, .01, .113)), (.032, .024, .02))
        for tip in tips[::2]:                                                                          # and the beard's ends, faintly alight
            ball(shape, tip + V(0, 0, .01), (.018, .018, .018), sides=4, bands=2)
    with part(enemy, 'Head', 'Spark') as shape:                                                        # the pipe's ember
        shape.box(t(stem + V(.13, .03, .09)), (.045, .02, .045))
    # -- the hat, on a bone of its own: a low crown and a wide brim turned up into three walls, crusted with
    # barnacles, its corners drawn out into horns that sweep up and out (the front one forward).
    crown = face + V(0, .1, -.02)
    with part(enemy, 'Neck', paint) as shape:
        shape.lathe(t(crown), t(crown + V(0, .13, -.01)), ((0, .14), (.7, .13), (1, .1)), sides=8)
        width = .74
        front = crown + V(0, -.02, width * .42)
        left, right = crown + V(-width / 2, .02, -width * .2), crown + V(width / 2, .02, -width * .2)
        for a, b in ((front, left), (left, right), (right, front)):
            mid = (a + b) / 2
            mid_top = mid + (crown - mid) * .35 + V(0, .17, 0)
            a_top, b_top = a + (crown - a) * .12 + V(0, .09, 0), b + (crown - b) * .12 + V(0, .09, 0)
            shape.plate([t(a), t(mid), t(mid_top), t(a_top)], .03)
            shape.plate([t(mid), t(b), t(b_top), t(mid_top)], .03)
        for corner, out in ((front, V(0, .02, .1)), (left, V(-.1, .02, -.05)), (right, V(.1, .02, -.05))):    # the corners, drawn out and hooked up
            curve(shape, [corner + V(0, .06, 0), corner + out * .7 + V(0, .07, 0), corner + out + V(0, .16, 0)], .05, .008, sides=4)
        for at, size in (((-.12, .1, .14), .035), ((.16, .08, .02), .04), ((-.05, .14, -.1), .03), ((.08, .12, .2), .03)):
            barnacle(shape, crown + V(*at), size)
    enemy.gun(blunderbuss(), muzzle=(0, .06, .52))
    enemy.detach('LeftHand', impulse=(-2.6, 2.4, -.6), spin=7, variance=.5, mass=1.4, name='DrownedCrew_Claw_Detach')
    enemy.detach('Neck', impulse=(.4, 3.8, -1.4), spin=8, variance=.5, mass=.6, name='DrownedCrew_CaptainHat_Detach')
    enemy.mass_scale(1.6)
    return enemy


brute = sea_captain         # the name pirates_crowd knows the heavy's figure by


# ---------------------------------------------------------------- the hatch bearer
def sailor(enemy, paint):
    """A deckhand in a knit cap, a striped shirt and a sash, bare forearms, short breeches, a beard."""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        with part(enemy, side + 'Arm', paint) as shape:
            ball(shape, shoulder, (.08, .075, .08), sides=6, bands=2)
            shape.tube(t(shoulder), t(elbow), .065, .055, sides=6)
        with part(enemy, side + 'ForeArm', paint) as shape:
            shape.tube(t(elbow), t(wrist), .048, .04, sides=6)
        with part(enemy, side + 'Hand', paint) as shape:
            shape.box(t(wrist + unit(wrist - elbow) * .05), (.06, .08, .07))
        hip, knee, ankle = J[side + 'UpLeg'], J[side + 'Leg'], J[side + 'Foot']
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .04, 0)), t(knee + V(0, -.04, 0)), .1, .08, sides=6)
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(knee), t(ankle), .05, .045, sides=6)
        with part(enemy, side + 'Foot', paint) as shape:
            x, y, z = (float(v) for v in ankle)
            shape.box((x, .04, z + .08), (.1, .08, .28), taper=(.85, .8))
    with part(enemy, 'Hips', paint) as shape:
        shape.lathe(t(hips + V(0, -.12, 0)), t(hips + V(0, .08, 0)), ((0, .21), (1, .19)), sides=8, squash=.8)
        shape.tube(t(hips + V(.15, .05, .1)), t(hips + V(.2, -.25, .12)), .05, .03, sides=4)           # the sash's knot and end
    with part(enemy, 'Spine', paint) as shape:
        shape.lathe(t(hips), t(chest), ((0, .19), (1, .22)), sides=8, squash=.8)
    with part(enemy, 'Spine2', paint) as shape:
        top = float(J['LeftArm'][1]) + .04
        shape.lathe(t(chest + V(0, -.08, 0)), (0, top, 0), ((0, .23), (.7, .25), (1, .19)), sides=8, squash=.78)
    face = head + V(0, .1, .03)
    with part(enemy, 'Head', paint) as shape:
        shape.box(t(face), (.17, .21, .19), taper=(.9, .9))
        shape.box(t(face + V(0, -.12, .05)), (.17, .1, .12), taper=(.8, 1))                            # a full beard
        shape.lathe(t(face + V(0, .06, -.01)), t(face + V(0, .26, -.06)), ((0, .11), (.6, .09), (1, .03)), sides=7)   # the knit cap, flopping back
    with part(enemy, 'Head', packkit.GLOW) as shape:
        eyes(shape, face + V(0, .05, -.01), spread=.045)


def hatch_grating():
    """-> (body, glow) of the shield, in the stock shield's frame (centred, facing +z): a ship's hatch grating a
    metre wide and a little taller, a lattice of timbers in a heavy frame, two iron straps across, a ring to lift it
    by. The glow is a lit rim along its top and bottom edges, so the square reads in the dark."""
    body = Shape()
    w, h = .5, .56
    for x in (-w, w):
        body.box((x, 0, 0), (.08, h * 2 + .08, .08))
    for y in (-h, h):
        body.box((0, y, 0), (w * 2, .08, .08))
    for k in range(-3, 4):                                                                            # the lattice
        body.box((k * .13, 0, .01), (.035, h * 2, .05))
        body.box((0, k * .15, -.01), (w * 2, .035, .05))
    for y in (-.3, .3):                                                                               # iron straps
        body.box((0, y, .05), (w * 2 + .04, .06, .02))
    body.lathe((0, 0, .04), (0, 0, .07), ((0, .07), (1, .07)), sides=6)
    glow = Shape()
    for y in (-h - .05, h + .05):
        glow.box((0, y, .045), (w * 2 - .1, .035, .02))
    return body, glow


# ---------------------------------------------------------------- the sea-horse rider
def sea_beast(enemy, paint):
    """The mount: a sea beast on the horse's bones. A long snouted head with a finned crest, a neck with a fin
    down it, a deep body, webbed flippers on the forelegs, the hind legs hidden in a fish's body that runs back
    and down into a curled tail ending in a fluke."""
    M = enemy.mount_joints
    for bone, a, b, r0, r1 in (('Spine', M['Pelvis'], M['Spine1'], .3, .34), ('Spine1', M['Spine1'], M['Spine2'], .34, .32),
                               ('Spine2', M['Spine2'], M['Neck'], .32, .24)):
        shape = Shape()
        shape.tube(t(a), t(b), r0, r1, sides=8, squash=1.2)
        enemy.mount_part(bone, paint, shape)
    neck = Shape()
    for a, b, r0, r1 in ((M['Neck'], M['Neck1'], .22, .18), (M['Neck1'], M['Neck2'], .18, .15)):
        neck.tube(t(a), t(b), r0, r1, sides=7, squash=1.2)
    crest = [M['Neck'] + V(0, .25, -.05), M['Neck1'] + V(0, .25, -.06), M['Neck2'] + V(0, .24, -.06), M['Head'] + V(0, .2, -.1)]
    for a, b in zip(crest, crest[1:]):                                                                # a fin crest down the neck
        neck.plate([t(a - V(0, .18, 0)), t(b - V(0, .16, 0)), t(b + V(0, .24, -.1)), t(a + V(0, .3, -.12))], .03)
    enemy.mount_part('Neck1', paint, neck)
    head = Shape()
    h = M['Head']
    head.hull([[t(h + V(-w, y0, z)), t(h + V(w, y0, z)), t(h + V(w * .8, y1, z)), t(h + V(-w * .8, y1, z))]
               for z, w, y0, y1 in ((-.12, .12, -.1, .14), (.08, .13, -.14, .12), (.28, .08, -.2, .02), (.5, .05, -.28, -.1))])
    for sign in (-1, 1):                                                                              # gill fins behind the jaw
        head.plate([t(h + V(sign * .12, .05, -.1)), t(h + V(sign * .3, .12, -.25)), t(h + V(sign * .26, -.12, -.22)), t(h + V(sign * .12, -.1, -.08))], .02)
    head.tube(t(h + V(0, -.12, .45)), t(h + V(0, -.26, .78)), .07, .05, sides=6)              # the long tube of a snout, a sea horse's
    head.tube(t(h + V(0, -.26, .78)), t(h + V(0, -.27, .84)), .07, sides=6)
    for k, (dz, high) in enumerate(((-.08, .38), (-.22, .34), (-.36, .28))):                 # a crown of spines swept back
        head.plate([t(h + V(0, .1, dz + .1)), t(h + V(0, high, dz - .08)), t(h + V(0, .08, dz - .06))], .03)
    enemy.mount_part('Head', paint, head)
    lit = Shape()
    for sign in (-1, 1):
        lit.box(t(h + V(sign * .12, .04, .1)), (.04, .07, .08))
    enemy.mount_part('Head', packkit.GLOW, lit)
    for side in ('L', 'R'):
        sign = -1 if side == 'L' else 1
        upper, fore, hand = M[f'{side} UpperArm'], M[f'{side} Forearm'], M[f'{side} Hand']
        leg = Shape()
        leg.tube(t(M[f'{side} Clavicle']), t(upper), .14, .11, sides=6)
        leg.tube(t(upper), t(fore), .11, .08, sides=6)
        enemy.mount_part(f'{side} UpperArm', paint, leg)
        flipper = Shape()                                                                             # a webbed flipper, flat and broad
        flipper.tube(t(fore), t(hand), .07, .05, sides=5)
        flipper.plate([t(fore + V(0, 0, -.04)), t(hand + V(sign * .18, -.05, -.15)), t(hand + V(sign * .1, -.2, .1)),
                       t(hand + V(-sign * .05, -.1, .2)), t(fore + V(0, 0, .06))], .025)
        enemy.mount_part(f'{side} Forearm', paint, flipper)
        fin = Shape()                                                                                 # the hind legs: a fin each side
        thigh = M[f'{side} Thigh']
        fin.plate([t(thigh + V(sign * .25, 0, .1)), t(thigh + V(sign * .5, -.25, -.25)), t(thigh + V(sign * .28, -.4, -.05))], .02)
        enemy.mount_part(f'{side} Thigh', paint, fin)
    rump = Shape()
    rump.tube(t(M['Pelvis'] + V(0, 0, .1)), t(M['Tail01']), .32, .26, sides=8, squash=1.2)
    enemy.mount_part('Pelvis', paint, rump)
    tail = ['Tail01', 'Tail02', 'Tail03', 'Tail04', 'Tail05']
    radii = (.26, .2, .15, .11, .08)
    for k, bone in enumerate(tail[:-1]):
        shape = Shape()
        a, b = M[bone], M[tail[k + 1]]
        shape.tube(t(a), t(b), radii[k], radii[k + 1], sides=6, squash=1.2)
        enemy.mount_part(bone, paint, shape)
    fluke = Shape()                                                                                   # curled under and forward, the fluke
    end = M['Tail05']
    fluke.tube(t(end), t(end + V(0, -.25, .12)), .08, .05, sides=5)
    fluke.plate([t(end + V(0, -.25, .12)), t(end + V(-.5, -.5, .4)), t(end + V(0, -.36, .2)), t(end + V(.5, -.5, .4))], .04)
    enemy.mount_part('Tail05', paint, fluke)


def rider(group):
    enemy = group.enemy('Mounted', 'robot_mounted', scale=1.18)
    deckhand(enemy, 'Bone', detach=False)
    sea_beast(enemy, 'Abyss')
    enemy.detach('Head', impulse=(0, 3.4, -1.2), spin=8, variance=.5, mass=.5, name='DrownedCrew_RiderSkull_Detach')
    return enemy


# ---------------------------------------------------------------- the powder bomb
def bomb(group):
    """FlyingBomb: a black iron ball (the stock skull is about 0.2 m across and drawn at twice that; the ball is that
    size), a band round its middle, a short neck on top, a fuse that curls up out of it and a spark at its end."""
    enemy = group.enemy('FlyingBomb', 'flying_skull')
    body = Shape()
    body.dome((0, .04, 0), (.11, .11, .11), sides=10, bands=4, sweep=180)
    body.lathe((0, .03, 0), (0, .05, 0), ((0, .113), (1, .113)), sides=10)
    body.lathe((0, .14, 0), (0, .175, 0), ((0, .035), (1, .03)), sides=6)
    fuse = [(0, .175, 0), (.02, .22, -.01), (.05, .25, .01), (.065, .26, .04)]
    for a, b in zip(fuse, fuse[1:]):
        body.tube(a, b, .009, sides=4)
    enemy.part('Head', 'Iron', body)
    spark = Shape()
    spark.dome((.068, .265, .05), (.03, .03, .03), sides=6, bands=2, sweep=180)
    for turn in (0, 72, 144, 216, 288):
        a = radians(turn)
        spark.tube((.068, .265, .05), (.068 + .07 * cos(a), .265 + .07 * sin(a), .07), .012, .002, sides=3)
    enemy.part('Head', 'Spark', spark)
    return enemy


def enemy_pack():
    pack = packkit.EnemyPack(PACK_ID, SET, version='1.2.0', author='Gunkata', license='MIT',
                             description='A drowned pirate crew told apart by outline: a bandanaed skeleton deckhand in a torn shirt '
                                         '(one hit), a crimson officer in a tricorn and long coat with a cutlass (two), the tentacle-bearded sea '
                                         'captain in a horned hat with a crab claw (four), a '
                                         'sailor behind a hatch grating, a skeleton riding a sea beast, and a lit powder bomb. '
                                         'They fire musket balls.')
    group = pack.enemy_set(SET, based_on='Normal')
    # One paint over the whole body of each kind, far apart in hue; the glows are what contrasts.
    group.body('Bone', (.78, .7, .5), edge=(.95, .9, .75))
    group.body('Crimson', (.5, .03, .04), edge=(.9, .45, .4))
    group.body('Kelp', (.03, .15, .12), edge=(.4, .85, .7))       # Davy Jones's coat: black-green, dark as the level's own
                                                                    # enemies (its looks are built to show black ones)
    group.body('Squid', (.7, .62, .38), edge=(.95, .9, .7))      # and his tentacles: a drowned olive-tan
    group.body('Tar', (.24, .13, .05), edge=(.7, .55, .35))
    group.body('Abyss', (.15, .2, .66), edge=(.6, .7, 1.0))        # brighter than the night's fog, so the beast stands off it
    group.body('Iron', (.05, .05, .06), edge=(.55, .55, .6))
    group.glow('Spark', (1.0, .55, .1))
    group.glow('Drowned', (.72, 1.0, .9))                     # Davy Jones's pale eyes
    group.glow('Lens', (0, 0, 0))                             # the dark round them: drawn unlit, black
    deckhand(group.enemy('Normal', 'henchman_1sh', scale=1.0), 'Bone')
    officer(group.enemy('Tough', 'henchman_2sh', scale=1.08), 'Crimson')
    sea_captain(group.enemy('Heavy', 'henchman_4sh', scale=1.15), 'Kelp')
    bearer = group.enemy('Shield', 'henchman_shield', scale=1.0)
    sailor(bearer, 'Tar')
    bearer.shield(*hatch_grating())
    bearer.static_materials(body='Tar', shield_glow='Spark')
    rider(group)
    bomb(group)
    # The beach's own paints, for the scenery (pirates_palette): the stock bone paint read as white sand in the
    # headset. A golden tan, darker and more saturated than it looks on a monitor (docs/worlds.md, "Colours that read
    # in the headset"), and yellower than the desert ochre of the Star Wars level.
    pack.prop_material('paint', 'BeachSand', (.74, .57, .24))       # dry sand: golden tan
    pack.prop_material('paint', 'WetSand', (.40, .28, .12))         # the wet sand by the surf, and the ripples' shadows
    group.shots(projectile={'kind': 'slug', 'nose_radius': .09, 'nose_length': .12, 'tip_z': .06,
                            'trail_length': .5, 'trail_radius': .6, 'trail_z': -.08},
                cheap={'kind': 'streak', 'radius': .9, 'length': .6, 'tip_z': .06},
                flash=flash(), gradient=[[1, 1, .85], [1, .6, .15], [.55, .25, .08]])
    return pack
