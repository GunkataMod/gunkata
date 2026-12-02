"""The enemies of the level `rapture`: the enemy set "Revellers", as an asset pack (docs/packs.md).

The people of a sunken art-deco city, 1960, gone mad behind masquerade masks, and the machines that still guard it.
Told apart by size and outline first: in the headset an enemy is a tinted silhouette, so each kind has one dominant
paint over its whole body and glow parts that contrast with it.

    Thug      Normal, one hit    a hunched masked citizen in ragged evening wear: a torn dinner jacket whose hem hangs
                                 in tatters with two long tails behind, a bow tie, one sleeve rolled to the elbow, a
                                 lumpy bald head, and a white rabbit masquerade mask with two tall upright ears (the
                                 ears are the outline). Bruised plum. A revolver. The mask comes away.
    Gunman    Tough, two hits    upright and longer: a wide-brimmed fedora (the brim is the outline), a belted trench
                                 coat flaring to below the knees with its collar turned up, a drum-fed submachine gun.
                                 Dark olive; the hat band and eyes lit. The hat comes away.
    Guardian  Heavy, four hits   the diving-suit guardian, fitted to the stock hit capsules (HIT FIT, below; pack 1.1.0):
                                 a round riveted helmet sunk between round shoulders,
                                 a cluster of nine lit portholes on its face, a riveted barrel of a body, a backpack of
                                 air tanks and pipes, weighted boots, and a great drill in place of the right hand (its
                                 gun hand is the left: the stock four-hit robot carries its gun on the left only).
                                 Rust brass. The helmet and the drill come away.
    Shield    Shield             a citizen in a bird mask (a long beak, a swept crest) behind a round bulkhead hatch: a
                                 thick riveted rim, a lit porthole and a wheel handle. Navy; the hatch steel.
    Rider     Mounted            a cat-masked citizen riding a hacked security turret on a wheeled carriage: a squat
                                 drum on three legs, twin barrels out front, a camera eye and a big red warning lamp.
                                 The turret was chosen over a crawling figure because a machine on wheels is the one
                                 outline in the set that cannot be mistaken for a person, and the horse's gallop reads
                                 as a carriage bouncing over the deck.
    Bot       FlyingBomb         the little flying security bot: a rounded box with one camera lens, a two-bladed
                                 rotor on a mast above it (the outline), a gun slung under it and a red warning light.

They fire orange-gold bolts: the set is based on the game's Robots set, the only one whose bolt can be tinted.

    python3 -m gunkata pack build rapture --preview local-scenes/rapture-enemies.png

Every part is a modelkit Shape, rigid on one bone, placed at the joints of the game's skeleton (`enemy.joints`).
Metres, +y up; the enemy faces +z and its left is -x. The builders take an `enemy` and only call its part, gun,
shield, mount_part, detach, mass_scale and static_materials, and the joints, so that the level's scenery can call
them with a stand-in to make prop figures. Nothing here is copied from any game asset: the shapes are built from
boxes, tubes and domes in this file.
"""
from math import cos, pi, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Shape, euler

PACK_ID = 'sunkencity.revellers'
SET = 'Revellers'
V = lambda *values: np.array(values, float)
t = lambda point: tuple(float(value) for value in point)
FACE = euler(x=90)            # turns a dome about +y into one about +z (a cap that faces the player)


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


def disc(shape, centre, radius, depth, sides=10, axis=(0, 0, 1)):
    """A short cylinder about `axis` (a porthole, a wheel, a lens)."""
    a = np.asarray(axis, float) * depth / 2
    shape.tube(t(centre - a), t(centre + a), radius, sides=sides)


def ring(shape, centre, radius, thickness, segments=10, axis='z'):
    """A torus-like ring of tubes in the plane across `axis`."""
    points = []
    for k in range(segments):
        a = 2 * pi * k / segments
        offset = {'z': V(radius * cos(a), radius * sin(a), 0), 'x': V(0, radius * sin(a), radius * cos(a)),
                  'y': V(radius * cos(a), 0, radius * sin(a))}[axis]
        points.append(centre + offset)
    for a, b in zip(points, points[1:] + points[:1]):
        shape.tube(t(a), t(b), thickness, sides=4)


def octagon(centre, width, depth):
    """A ring of eight points across y: an octagon `width` by `depth` about `centre`, for hull()."""
    return [t(centre + V(width / 2 * cos(a), 0, depth / 2 * sin(a))) for a in (pi / 8 + k * pi / 4 for k in range(8))]


def along(a, b):
    return (b - a) / np.linalg.norm(b - a)


# ---------------------------------------------------------------- guns (frame of the stock gun: grip top at the
# origin, muzzle toward +z). On the robot bases a gun is swapped in the frame of the stock one and the stock muzzle
# is kept, so the barrel ends where the stock one does.
def revolver():
    """A heavy revolver: a long barrel with a sight, a fat cylinder, a hammer and a grip angled back."""
    gun = Shape()
    gun.tube((0, .075, -.02), (0, .075, .22), .018, sides=6)                         # the barrel
    gun.box((0, .062, .1), (.016, .02, .24))                                         # the rib under it
    gun.box((0, .1, .2), (.008, .02, .02))                                           # the front sight
    gun.tube((0, .06, -.07), (0, .06, .0), .036, sides=8)                            # the cylinder
    gun.box((0, .06, -.1), (.03, .06, .07))                                          # the frame
    gun.box((0, .1, -.13), (.012, .03, .03))                                         # the hammer
    gun.box((0, -.02, -.12), (.032, .13, .05), rot=euler(x=-18), at=(0, 0, 0))      # the grip
    gun.box((0, .015, -.06), (.01, .03, .05))                                        # the trigger guard
    return gun


def drum_gun():
    """A 1920s drum-fed submachine gun: a finned barrel, a fore grip, a big round drum, a pistol grip and a stock."""
    gun = Shape()
    gun.tube((0, .075, .02), (0, .075, .30), .016, sides=6)                          # the barrel
    for z in (.06, .1, .14, .18):
        gun.tube((0, .075, z), (0, .075, z + .022), .032, sides=8)                   # cooling fins
    gun.tube((0, .085, .28), (0, .085, .31), .026, sides=6)                          # the compensator
    gun.box((0, .07, -.06), (.05, .06, .18))                                         # the receiver
    gun.box((0, .11, -.1), (.012, .02, .03))                                         # the rear sight
    gun.tube((-.05, .0, .04), (.05, .0, .04), .1, sides=12)                          # the drum, under the receiver
    gun.box((0, -.04, .17), (.03, .09, .035), rot=euler(x=-10))                      # the fore grip
    gun.box((0, -.03, -.11), (.032, .11, .045), rot=euler(x=-15))                    # the pistol grip
    gun.box((0, .05, -.29), (.04, .07, .22), taper=(1, 1.3), top_shift=(0, 0))       # the wooden stock
    return gun


def rivet_gun():
    """The guardian's off-hand gun: a stubby rivet gun with a fat round nozzle and a hose behind."""
    gun = Shape()
    gun.box((0, .06, -.02), (.08, .1, .18))
    gun.tube((0, .07, .07), (0, .07, .22), .045, .035, sides=8)
    gun.tube((0, .07, .22), (0, .07, .26), .05, sides=8)
    gun.box((0, -.03, -.06), (.05, .12, .06), rot=euler(x=-12))
    gun.tube((0, .06, -.11), (0, -.02, -.25), .02, sides=5)
    return gun


# ---------------------------------------------------------------- the masked citizens
def citizen_body(enemy, paint, hunch=.07, hump=True, lean=None, face_back=0.0):
    """Ragged 1950s evening wear: trousers and shoes, a torn dinner jacket whose hem hangs in tatters with two long
    tails behind, a bow tie at the collar, the left sleeve whole, the right rolled to the elbow over a bare forearm.
    `hunch` pushes the shoulders, neck and head down (0 stands upright) and `lean` (default: the hunch) forward;
    `hump` adds a hump of shoulders behind the collar that grows with the hunch. `face_back` sets the head back
    from where the lean puts it, so that the mask's face sits on the stock head's hit capsule (HIT FIT, below).
    -> where the head goes"""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    lean = hunch if lean is None else lean
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee, ankle, toe = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot', 'ToeBase'))
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .04, 0)), t(knee), .095, .075, sides=7)                             # trousers
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(knee), t(ankle + V(0, .02, 0)), .075, .07, sides=7)
            shape.tube(t(ankle + V(0, .09, 0)), t(ankle + V(0, .03, 0)), .085, .08, sides=7)             # the ragged turn-up
        with part(enemy, side + 'Foot', paint) as shape:                                              # shoes
            shape.box((float(ankle[0]), .05, float(ankle[2] + toe[2]) / 2 + .03), (.11, .1, .3), taper=(.9, .75))
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        rolled = side == 'Right'
        with part(enemy, side + 'Arm', paint) as shape:
            shape.tube(t(shoulder + V(sign * -.02, .02, 0)), t(elbow), .075, .065, sides=7)              # the jacket sleeve
        with part(enemy, side + 'ForeArm', paint) as shape:
            if rolled:
                shape.tube(t(elbow - along(elbow, wrist) * .02), t(elbow + along(elbow, wrist) * .07), .075, sides=7)   # the rolled cuff
                shape.tube(t(elbow), t(wrist), .045, .038, sides=6)                                   # the bare forearm
            else:
                shape.tube(t(elbow), t(wrist), .062, .07, sides=7)                                    # the whole sleeve, flaring
        with part(enemy, side + 'Hand', paint) as shape:
            shape.tube(t(wrist), t(wrist + along(elbow, wrist) * .1), .042, .032, sides=6)
    with part(enemy, 'Spine2', paint) as shape:                                                    # the jacket's chest, narrow at the waist, the shoulders rolled forward
        shape.hull([octagon(chest + V(0, -.1, .0), .36, .22), octagon(chest + V(0, .06, lean * .4), .42, .25),
                    octagon(neck + V(0, -.04, lean * .9), .46, .24), octagon(neck + V(0, .05, lean * 1.2), .26, .18)])
        if hump:                                                                                     # the hump of the shoulders, above the collar behind
            shape.dome(t(neck + V(0, -.02 + hunch * .3, -.05)), (.2 + hunch * .3, .14 + hunch * .5, .14 + hunch * .3), sides=8, bands=3, sweep=100)
        top, low = neck + V(0, -.03, .135 + lean * .9), chest + V(0, -.06, .125 + lean * .3)
        for sign in (-1, 1):                                                                         # the lapels, open in a deep V
            shape.plate([t(top + V(sign * .04, 0, .01)), t(top + V(sign * .19, -.02, -.04)), t(low + V(sign * .13, 0, -.01)),
                         t(low + V(sign * .02, 0, .01))], .03)
        shape.box(t(top + V(0, .0, .035)), (.05, .045, .035))                                      # the bow tie's knot
        for sign in (-1, 1):
            shape.box(t(top + V(sign * .06, .0, .03)), (.07, .08, .03), taper=(1, 1))               # its wings
        shape.tube(t(neck + V(0, -.03, lean * .3)), t(head + V(0, .02 - hunch * .5, lean * 1.2 + .04 - face_back)), .06, .055, sides=6)  # the neck, thrust forward
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .02, .02)), t(chest + V(0, -.02, lean * .6)), .15, .16, sides=8, squash=1.2)
    with part(enemy, 'Hips', paint) as shape:
        shape.lathe(t(hips + V(0, -.26, -.01)), t(hips + V(0, .05, 0)), ((0, .23), (.6, .2), (1, .18)), sides=10, squash=.78)  # the jacket's skirt
        for k, (x, low, z) in enumerate(((-.17, .66, .11), (-.06, .74, .17), (.08, .68, .16), (.19, .71, .07),
                                         (.21, .73, -.08), (-.2, .7, -.07))):                       # tatters round the hem
            y0 = float(hips[1]) - .24
            shape.plate([t(V(x - .055, y0, z)), t(V(x + .055, y0, z)), t(V(x + .01 * (k % 2), low, z * 1.05))], .02)
        for sign in (-1, 1):                                                                       # the two long tails behind, ragged at the ends
            shape.plate([t(V(sign * .02, float(hips[1]) - .02, -.2)), t(V(sign * .19, float(hips[1]) - .02, -.17)),
                         t(V(sign * .2, .46, -.26)), t(V(sign * .13, .52, -.27)), t(V(sign * .07, .4, -.28))], .03)
    return head + V(0, .08 - hunch * .55, lean * 1.3 + .04 - face_back)


def scalp(enemy, paint, centre):
    """A bald head, lumpy and scarred: an egg with two growths."""
    with part(enemy, 'Head', paint) as shape:
        ball(shape, centre + V(0, .01, -.03), (.1, .12, .115), sides=9, bands=4)
        ball(shape, centre + V(.06, .08, -.05), (.05, .04, .05), sides=6, bands=3)
        ball(shape, centre + V(-.05, .06, -.09), (.045, .045, .04), sides=6, bands=3)
        shape.box(t(centre + V(0, -.1, .04)), (.12, .06, .1), taper=(.8, 1))                  # the jaw below the mask


def rabbit_mask(enemy, paint, centre):
    """A white rabbit masquerade mask over the face: a rounded face plate, a muzzle with buck teeth, round cheeks,
    and two tall upright ears, flat and leaning slightly apart. The eye holes are lit."""
    with part(enemy, 'Head', paint) as shape:
        shape.dome((0, 0, 0), (.115, .07, .135), sides=10, bands=3, sweep=90, rot=FACE, at=t(centre + V(0, .02, .07)))
        ball(shape, centre + V(0, -.04, .14), (.05, .035, .04), sides=7, bands=3)              # the muzzle
        for sign in (-1, 1):
            ball(shape, centre + V(sign * .05, -.035, .12), (.04, .035, .035), sides=6, bands=3)    # the cheeks
            shape.box(t(centre + V(sign * .011, -.08, .158)), (.018, .03, .01))                  # the buck teeth
            base = centre + V(sign * .05, .12, -.0)
            tip = base + V(sign * .07, .36, -.03)
            shape.lathe(t(base), t(tip), ((0, .035), (.25, .055), (.7, .05), (1, .012)), sides=8, squash=.45)   # an ear
    with part(enemy, 'Head', packkit.GLOW) as shape:
        for sign in (-1, 1):
            shape.box((0, 0, 0), (.042, .03, .016), rot=euler(z=sign * -15), at=t(centre + V(sign * .045, .03, .2)))   # the eye holes
    with part(enemy, 'Head', 'Ink') as shape:
        shape.box(t(centre + V(0, -.015, .185)), (.026, .018, .012))                            # the nose


def bird_mask(enemy, paint, centre):
    """A bird masquerade mask: a face plate with round goggle rims, a long beak jutting forward and down, a crest
    of three feathers swept back over the bald head. The goggles are lit."""
    with part(enemy, 'Head', paint) as shape:
        shape.dome((0, 0, 0), (.115, .06, .13), sides=10, bands=3, sweep=90, rot=FACE, at=t(centre + V(0, .02, .07)))
        shape.lathe(t(centre + V(0, -.0, .13)), t(centre + V(0, -.17, .44)), ((0, .07), (.3, .055), (.75, .03), (1, .004)), sides=6, squash=.75)   # the long beak, hooked down
        for sign in (-1, 1):
            disc(shape, centre + V(sign * .05, .03, .14), .045, .035, sides=8)                   # the goggle rims
        shape.hull([[t(centre + V(x, y, z)) for y, z in ((.11, .06), (.17, -.02), (.2, -.2), (.1, -.36), (.06, -.12))] for x in (-.025, .025)])   # the crest, swept back
        for sign in (-1, 1):
            shape.plate([t(centre + V(sign * .06, .1, -.02)), t(centre + V(sign * .1, .14, -.12)), t(centre + V(sign * .12, .06, -.3))], .02)   # side feathers
    with part(enemy, 'Head', packkit.GLOW) as shape:
        for sign in (-1, 1):
            disc(shape, centre + V(sign * .05, .03, .158), .028, .012, sides=8)                  # the goggles


def cat_mask(enemy, paint, centre):
    """A cat masquerade mask: a face plate, two short pointed ears, a small snout and whiskers. The eyes are lit."""
    with part(enemy, 'Head', paint) as shape:
        shape.dome((0, 0, 0), (.115, .065, .13), sides=10, bands=3, sweep=90, rot=FACE, at=t(centre + V(0, .02, .07)))
        ball(shape, centre + V(0, -.04, .14), (.04, .03, .035), sides=6, bands=3)
        for sign in (-1, 1):
            shape.hull([[t(centre + V(sign * a, .09, z)) for a, z in ((.03, .06), (.11, .06), (.11, -.02), (.03, -.02))],
                        [t(centre + V(sign * .1, .24, .03))] * 4], caps=True)                   # a pointed ear
            for k in (-1, 1):
                shape.tube(t(centre + V(sign * .05, -.04 + k * .012, .15)), t(centre + V(sign * .2, -.03 + k * .03, .13)), .005, sides=3)   # whiskers
    with part(enemy, 'Head', packkit.GLOW) as shape:
        for sign in (-1, 1):
            shape.box((0, 0, 0), (.05, .022, .016), rot=euler(z=sign * 20), at=t(centre + V(sign * .045, .03, .2)))


def thug_rags(enemy, paint):
    """More of the thug's rags: strips hanging off both sleeves and a torn flap off the back of the jacket."""
    J = enemy.joints
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow = J[side + 'Arm'], J[side + 'ForeArm']
        m = (shoulder + elbow) / 2
        with part(enemy, side + 'Arm', paint) as shape:
            shape.plate([t(m + V(-.04, -.03, .02)), t(m + V(.04, -.03, .02)), t(m + V(sign * .03, -.24, .03))], .02)   # a strip off the sleeve
    hips = J['Hips']
    with part(enemy, 'Hips', paint) as shape:
        shape.plate([t(V(-.12, float(hips[1]) - .05, -.21)), t(V(.12, float(hips[1]) - .05, -.21)), t(V(.02, .62, -.29))], .02)   # the flap between the tails


def lead_pipe(enemy, paint):
    """A length of lead pipe with a joint at its end, gripped in the off hand and raised above the head."""
    wrist, elbow = enemy.joints['LeftHand'], enemy.joints['LeftForeArm']
    grip = wrist + along(elbow, wrist) * .06
    top = grip + V(.12, .78, .12)
    with part(enemy, 'LeftHand', paint) as shape:
        shape.tube(t(grip - (top - grip) * .12), t(top), .03, sides=6)                               # the pipe
        shape.tube(t(top - V(.07, 0, 0)), t(top + V(.07, 0, 0)), .045, sides=6)                    # the T joint at its end
        shape.tube(t(grip), t(grip + along(elbow, wrist) * .06), .045, .035, sides=6)               # the fist


def thug(group):
    """Normal, one hit: the masked thug. The outline is the deep hunch with the head thrust low and forward under a
    hump of shoulders, the ragged jacket and tails, the pipe raised in the off hand and the rabbit ears."""
    enemy = group.enemy('Normal', 'robot_1sh', scale=.97)
    centre = citizen_body(enemy, 'Plum', hunch=.2, lean=.03, face_back=.12)   # low, the face on the head capsule (HIT FIT)
    thug_rags(enemy, 'Plum')
    lead_pipe(enemy, 'Plum')
    scalp(enemy, 'Plum', centre)
    rabbit_mask(enemy, 'Mask', centre)
    enemy.gun(revolver())
    enemy.detach('Head', impulse=(0, 3.4, -1.4), spin=8, variance=.5, mass=.8, name='Revellers_Thug_Mask_Detach')
    return enemy


# ---------------------------------------------------------------- the gunman
def gunman_body(enemy, paint):
    """Upright, in a long belted trench coat: wide shoulders, a broad collar turned up round the neck, a skirt that
    flares to below the knees with a vent behind, wide sleeves with cuff straps, trouser legs and shoes below."""
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    middle = (chest + neck) / 2
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee, ankle, toe = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot', 'ToeBase'))
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .04, 0)), t(knee), .1, .08, sides=7)
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(knee), t(ankle + V(0, .02, 0)), .075, .065, sides=7)
        with part(enemy, side + 'Foot', paint) as shape:
            shape.box((float(ankle[0]), .05, float(ankle[2] + toe[2]) / 2 + .03), (.11, .1, .3), taper=(.9, .75))
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        with part(enemy, side + 'Arm', paint) as shape:
            shape.tube(t(shoulder), t(elbow), .085, .075, sides=8)
        with part(enemy, side + 'ForeArm', paint) as shape:
            shape.tube(t(elbow), t(wrist), .075, .085, sides=8)                                      # the wide sleeve
            shape.tube(t(wrist - along(elbow, wrist) * .1), t(wrist - along(elbow, wrist) * .06), .092, sides=8)   # the cuff strap
        with part(enemy, side + 'Hand', paint) as shape:
            shape.tube(t(wrist), t(wrist + along(elbow, wrist) * .1), .045, .035, sides=6)
    with part(enemy, 'Spine2', paint) as shape:
        shape.box(t(middle), (.5, float(neck[1] - chest[1]) + .18, .26), taper=(1.12, .9))           # the chest, square shoulders
        for sign in (-1, 1):
            shape.plate([t(neck + V(sign * .05, -.06, .12)), t(neck + V(sign * .2, -.04, .06)),
                         t(neck + V(sign * .19, .17, -.02)), t(neck + V(sign * .07, .14, .06))], .025)   # the collar, turned up
            shape.plate([t(middle + V(sign * .03, .1, .14)), t(middle + V(sign * .2, .08, .1)),
                         t(middle + V(sign * .08, -.16, .14))], .025)                                 # the wide lapels
        shape.plate([t(neck + V(-.19, .14, -.05)), t(neck + V(.19, .14, -.05)), t(neck + V(.2, -.06, -.12)), t(neck + V(-.2, -.06, -.12))], .025)   # the collar behind
        shape.tube(t(neck), t(neck + V(0, .08, .02)), .055, sides=6)
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .02, 0)), t(chest), .16, .18, sides=8, squash=1.25)
        shape.lathe(t(hips + V(0, .1, 0)), t(hips + V(0, .16, 0)), ((0, .2), (1, .2)), sides=10, squash=1.3)   # the belt
        shape.box(t(hips + V(0, .13, .16)), (.08, .07, .03))                                        # its buckle
    with part(enemy, 'Hips', paint) as shape:                                                     # the coat's skirt, to below the knees
        shape.lathe(t(V(0, .36, -.03)), t(hips + V(0, .05, 0)), ((0, .32), (.45, .26), (1, .19)), sides=12, squash=.78)
        shape.plate([t(V(-.04, .7, -.27)), t(V(.04, .7, -.27)), t(V(.05, .36, -.31)), t(V(-.05, .36, -.31))], .03)   # the vent behind
    return middle


def fedora(enemy, paint):
    """A wide-brimmed fedora worn low: the brim snapped down at the front, a pinched crown, a lit band; the face
    under it in shadow with two lit eyes."""
    head = enemy.joints['Head'] + V(0, .1, .01)
    with part(enemy, 'Head', paint) as shape:
        ball(shape, head + V(0, -.01, 0), (.095, .115, .105), sides=8, bands=4)                    # the head
        shape.box(t(head + V(0, -.08, .05)), (.1, .06, .08), taper=(.8, 1))                        # the jaw
        brim = [head + V(.27 * cos(a), .075 - .035 * max(0., sin(a)) + .02 * max(0., -sin(a)), .25 * sin(a)) for a in (2 * pi * (k + .5) / 14 for k in range(14))]
        shape.hull([[t(p - V(0, .01, 0)) for p in brim], [t(p + V(0, .01, 0)) for p in brim]])    # the brim, snapped down at the front
        shape.lathe(t(head + V(0, .07, 0)), t(head + V(0, .23, -.01)), ((0, .125), (.4, .125), (.8, .108), (1, .07)), sides=10, squash=.88)   # the crown
        for sign in (-1, 1):
            shape.box((0, 0, 0), (.03, .07, .05), rot=euler(z=sign * 25), at=t(head + V(sign * .07, .19, .07)))   # the pinch at the front
        shape.box(t(head + V(0, .23, .0)), (.03, .03, .16))                                        # the crease along the top
    with part(enemy, 'Head', packkit.GLOW) as shape:
        shape.lathe(t(head + V(0, .085, 0)), t(head + V(0, .12, 0)), ((0, .131), (1, .129)), sides=10, squash=.88)   # the band
        for sign in (-1, 1):
            shape.box(t(head + V(sign * .038, .0, .1)), (.035, .018, .012))                        # the eyes under the brim
    return head


def gunman(group):
    """Tough, two hits: the gunman. Taller and upright (the prefab at 1.05): the fedora's brim, the long coat flaring
    to below the knees, the drum-fed gun."""
    enemy = group.enemy('Tough', 'robot_2sh', scale=1.05)
    gunman_body(enemy, 'Olive')
    fedora(enemy, 'Olive')
    enemy.gun(drum_gun())
    enemy.detach('Head', impulse=(0, 3.6, -1.2), spin=9, variance=.5, mass=.9, name='Revellers_Gunman_Hat_Detach')
    return enemy


# ---------------------------------------------------------------- the diving-suit guardian
# HIT FIT. The game hits (and punches) an enemy on the stock prefab's capsules, not on its mesh, and a pack cannot
# move or grow them except all together through `scale`. In the first headset run the guardian came to arm's length
# and the player's punch went through it: its helmet was a ball 0.97 m across centred 0.24 m in front of the head
# and its chest twice the width of the capsules, so its face stood 50 to 70 cm (at its 1.3 scale) in front of what
# could be hit. Every part a player can reach from the front is now within a few centimetres of the robot_4sh
# capsules (bind space: the head capsule r 0.13 m on the Head bone; the chest two capsules r 0.167 m at x +-0.05,
# 0.43 m across and 0.33 deep; the hips the same at r 0.165; the upper legs r 0.12, the arms r 0.08 and 0.065).
# It stays the big diver by its shapes and by the prefab's own 1.3 scale (2.5 m tall): the round helmet and its
# portholes sunk between round shoulders, the collar flange, the drill, the tanks behind.
PORTHOLES = [(0, 0, .085)] + [(.17 * cos(radians(a)), .17 * sin(radians(a)), .045) for a in range(0, 360, 45)]
FIT = .55                      # the porthole cluster drawn at this fraction of its first size, to fit the fitted face


def diving_helmet(enemy, paint, lit='Porthole'):
    """A round riveted diving helmet standing up out of the collar between the shoulders, with no neck: as wide as a
    big man's shoulders are half, its face on the stock head capsule (HIT FIT); a bevelled face plate carrying a
    cluster of nine portholes (one big in the middle, eight round it), rivets round the face, a cage of bars over the
    top and round the face, a hatch on top and a valve on one side. -> its centre"""
    centre = enemy.joints['Head'] + V(0, .05, .0)
    R = V(.2, .19, .15)                                                                            # wide, tall, deep
    face = centre + V(0, -.01, .115)
    with part(enemy, 'Head', paint) as shape:
        ball(shape, centre, t(R), sides=12, bands=6)
        shape.lathe(t(face + V(0, 0, -.02)), t(face + V(0, 0, .045)), ((0, .13), (.6, .125), (1, .11)), sides=12)   # the face plate
        disc(shape, face + V(0, 0, .05), .115 * FIT, .02, sides=8)                                  # the big porthole's rim
        for k in range(8):
            a = 2 * pi * (k + .5) / 8
            shape.box(t(face + V(.125 * cos(a), .125 * sin(a), .035)), (.025, .025, .025))         # rivets round the face
        for x in (-.09, .09):                                                                       # the cage: two bars over the dome, front to back
            arc = [centre + V(x, .195 * sin(radians(a)), .16 * cos(radians(a))) for a in (-10, 30, 70, 110, 150)]
            for p, q in zip(arc, arc[1:]):
                shape.tube(t(p), t(q), .018, sides=4)
        arc = [centre + V(.205 * sin(radians(a)), .19 * cos(radians(a)), .05) for a in range(-110, 111, 44)]
        for p, q in zip(arc, arc[1:]):                                                              # and one across, side to side
            shape.tube(t(p), t(q), .018, sides=4)
        shape.lathe(t(centre + V(0, .17, 0)), t(centre + V(0, .23, 0)), ((0, .07), (1, .055)), sides=8)   # the top hatch
        shape.tube(t(centre + V(.17, -.03, .0)), t(centre + V(.25, -.03, .0)), .045, sides=6)       # the valve
    with part(enemy, 'Head', lit) as shape:
        for x, y, r in PORTHOLES:
            big = x == y == 0
            disc(shape, face + V(x * FIT, y * FIT, .06 if big else .05), r * FIT, .012 if big else .03, sides=8 if big else 6)   # the glass
    return centre


def guardian_body(enemy, paint, lit='Porthole'):
    """The diving suit: a riveted barrel of a body, a collar flange the helmet sinks into, round shoulders, two squat
    air tanks on the back, thick short legs in heavy weighted boots, a heavy glove on the left, and on the right
    forearm a motor housing and a conical drill with spiral flutes. Fitted to the stock capsules (HIT FIT): the
    width is in the shoulders, the boots and the drill, not in the chest. -> the chest's middle"""
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee, ankle, toe = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot', 'ToeBase'))
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(sign * .01, .04, 0)), t(knee), .14, .12, sides=8)
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(knee), t(ankle + V(0, .1, 0)), .12, .12, sides=8)
            shape.lathe(t(knee + V(0, -.06, 0)), t(knee + V(0, .06, 0)), ((0, .13), (.5, .15), (1, .13)), sides=8)   # the knee ring
        with part(enemy, side + 'Foot', paint) as shape:                                          # the weighted boot
            z = float(ankle[2] + toe[2]) / 2 + .05
            shape.box((float(ankle[0]) + sign * .02, .13, z), (.26, .24, .46), taper=(.9, .8))
            shape.box((float(ankle[0]) + sign * .02, .035, z), (.3, .07, .52))                     # the lead sole
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        with part(enemy, side + 'Arm', paint) as shape:
            shape.tube(t(shoulder), t(elbow), .1, .09, sides=8)
        with part(enemy, side + 'Shoulder', paint) as shape:                                       # the round shoulder
            ball(shape, shoulder + V(sign * .05, -.02, -.01), (.16, .15, .15), sides=10, bands=5)
            shape.lathe(t(shoulder + V(sign * .12, -.12, -.01)), t(shoulder + V(sign * .16, -.06, -.01)), ((0, .13), (1, .15)), sides=10)   # its rim
    # the left arm: a thick forearm and a heavy glove
    elbow, wrist = J['LeftForeArm'], J['LeftHand']
    with part(enemy, 'LeftForeArm', paint) as shape:
        shape.tube(t(elbow), t(wrist), .085, .1, sides=8)
    with part(enemy, 'LeftForeArm', packkit.GLOW) as shape:
        shape.lathe(t(wrist - along(elbow, wrist) * .08), t(wrist - along(elbow, wrist) * .03), ((0, .107), (1, .107)), sides=8)   # the wrist light
    with part(enemy, 'LeftHand', paint) as shape:
        shape.box(t(wrist + along(elbow, wrist) * .07), (.12, .12, .14))
    # the right arm: a motor housing and the drill
    elbow, wrist = J['RightForeArm'], J['RightHand']
    d = along(elbow, wrist)
    u = np.cross(d, V(0, 0, 1)); u /= np.linalg.norm(u)
    w = np.cross(d, u)
    base, length = .18, .7
    with part(enemy, 'RightForeArm', paint) as shape:
        shape.tube(t(elbow), t(wrist - d * .04), .1, .13, sides=10)                                # the motor housing
        shape.lathe(t(wrist - d * .08), t(wrist), ((0, .15), (1, .17)), sides=10)                  # its flange
    with part(enemy, 'RightHand', paint) as shape:                                                 # the drill: a cone with spiral ridges
        prof = [(0, base * .7), (.03, base)]
        for k in range(6):
            f = .05 + .9 * (k + .5) / 6
            prof += [(f - .05, base * (1 - f) + .01), (f, base * (1 - f) + .035 * (1 - f) + .01)]
        prof.append((1, .006))
        shape.lathe(t(wrist), t(wrist + d * length), prof, sides=10)
        for k in range(4):                                                                        # the spiral flutes
            a0 = 2 * pi * k / 4
            points = []
            for s in range(4):
                f = .06 + .27 * s
                a = a0 + 1.3 * s
                points.append(wrist + d * (length * f) + (u * cos(a) + w * sin(a)) * (base * (1 - f) + .015))
            for s in range(3):
                shape.tube(t(points[s]), t(points[s + 1]), .02 * (1 - .27 * s) + .006, .02 * (1 - .27 * (s + 1)) + .006, sides=4)
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', paint) as shape:                                                    # the chest: a riveted barrel on the capsules
        shape.hull([octagon(chest + V(0, -.12, .01), .5, .38), octagon(chest + V(0, .03, .01), .54, .4),
                    octagon(neck + V(0, -.09, .01), .5, .38), octagon(neck + V(0, -.05, .0), .38, .3)])
        shape.lathe(t(neck + V(0, -.13, .0)), t(neck + V(0, -.06, .0)), ((0, .26), (1, .24)), sides=12, squash=.8)         # the collar flange, under the helmet
        for k in range(6):
            a = pi * (k + .5) / 6
            shape.box(t(neck + V(.24 * cos(a), -.07, .19 * sin(a))), (.03, .03, .03))            # its rivets, round the front
        for y in (-.1, .02):                                                                       # rivet rows across the chest
            for x in (-.15, -.05, .05, .15):
                shape.box(t(chest + V(x, y, .19)), (.025, .025, .02))
        shape.box(t(middle + V(0, -.02, -.25)), (.46, .5, .16), taper=(.95, .9))                  # the backpack
        for sign in (-1, 1):
            shape.tube(t(middle + V(sign * .14, -.3, -.36)), t(middle + V(sign * .14, .18, -.36)), .11, sides=8)   # the squat air tanks
            shape.dome(t(middle + V(sign * .14, .18, -.36)), (.11, .06, .11), sides=8, bands=2, sweep=90)
            shape.tube(t(middle + V(sign * .14, .24, -.38)), t(middle + V(sign * .12, .2, -.12)), .025, sides=5)   # pipes over to the helmet
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        shape.box(t(middle + V(0, .1, -.335)), (.12, .08, .02))                                    # the lamp on the pack
    with part(enemy, 'Spine', paint) as shape:                                                     # the belly barrel
        shape.hull([octagon(hips + V(0, -.02, .01), .48, .36), octagon((hips + chest) / 2 + V(0, 0, .01), .52, .38),
                    octagon(chest + V(0, -.1, .01), .5, .38)])
    with part(enemy, 'Hips', paint) as shape:
        shape.lathe(t(hips + V(0, -.16, 0)), t(hips + V(0, .0, 0)), ((0, .25), (1, .27)), sides=12, squash=.72)   # the weight belt
        for x in (-.16, -.055, .055, .16):
            shape.box(t(hips + V(x, -.08, .18)), (.08, .12, .04))                                    # its lead weights
    return middle


def guardian(group):
    """Heavy, four hits: the diving-suit guardian, the prefab at 1.3 (about 2.5 m tall). Told by its shapes, not its
    bulk (HIT FIT): the round helmet with its lit porthole cluster sunk between round shoulders, the squat tanks, the
    boots and the drill."""
    enemy = group.enemy('Heavy', 'robot_4sh', scale=1.3)
    guardian_body(enemy, 'Brass')
    diving_helmet(enemy, 'Brass')
    enemy.gun(rivet_gun())
    enemy.detach('Head', impulse=(0, 3.0, -1.0), spin=4, variance=.4, mass=3.0, name='Revellers_Guardian_Helmet_Detach')
    enemy.detach('RightHand', impulse=(2.2, 1.6, .4), spin=5, variance=.4, mass=2.5, name='Revellers_Guardian_Drill_Detach')
    enemy.mass_scale(2.4)
    return enemy


# ---------------------------------------------------------------- the shield guard
def hatch():
    """-> (body, glass) of a round bulkhead hatch, in the frame of the stock shield (centred on its own origin, facing
    along z): a thick plate, a raised rim with rivets, two hinge blocks, a porthole above and a wheel handle below."""
    body = Shape()
    R = .5
    body.tube((0, 0, -.03), (0, 0, .03), R, sides=16)                                             # the plate
    ring(body, V(0, 0, .04), R - .03, .035, segments=12)                                          # the rim
    for k in range(8):
        a = 2 * pi * (k + .5) / 8
        body.box((R * .8 * cos(a), R * .8 * sin(a), .045), (.03, .03, .03))                         # its rivets
    for y in (-.24, .24):
        body.box((-R + .01, y, .02), (.08, .1, .08))                                                # the hinges
    disc(body, V(0, .22, .055), .13, .05, sides=10)                                               # the porthole's rim
    ring(body, V(0, -.12, .13), .17, .032, segments=8)                                            # the wheel
    for k in range(4):
        a = pi / 4 + pi / 2 * k
        body.tube((0, -.12, .13), (.17 * cos(a), -.12 + .17 * sin(a), .13), .014, sides=4)          # its spokes
    body.tube((0, -.12, .04), (0, -.12, .15), .035, sides=6)                                       # its hub
    glass = Shape()
    disc(glass, V(0, .22, .085), .095, .012, sides=10)
    return body, glass


def shield_guard(group):
    """Shield: a bird-masked citizen in navy, upright and slim (unlike the hunched thug), behind a round bulkhead
    hatch with a lit porthole."""
    enemy = group.enemy('Shield', 'robot_shield', scale=1.0)
    centre = citizen_body(enemy, 'Navy', hunch=0, hump=False, face_back=.06)                                   # upright and slim
    scalp(enemy, 'Navy', centre)
    bird_mask(enemy, 'Mask', centre)
    enemy.shield(*hatch())
    enemy.static_materials(body='Steel')
    enemy.gun(revolver())
    return enemy


# ---------------------------------------------------------------- the rider and its turret
def turret_carriage(enemy, paint, lamp='Alarm'):
    """The mount, where the stock set has a horse: a hacked security turret on a wheeled carriage, rigid on the
    horse's steadiest bone.

    In the space of the stock mount: ground at y 0, forward +z; the rider sits at about (0, 1.72, .66) with feet at
    (+-.31, .73, .55). A low deck on four spoked wheels, a seat and footboards for the rider, and out in front of
    the rider the turret: a squat drum on three splayed legs, a domed cap, twin barrels, a camera eye on its face
    and a big round warning lamp on top."""
    bone = 'Spine2'
    hull = Shape()
    hull.box((0, .55, -.1), (.8, .2, 2.2), taper=(.95, .95))                                       # the deck
    hull.box((0, 1.5, .45), (.36, .14, .6))                                                         # the seat
    hull.box((0, 1.05, .35), (.24, .8, .3))                                                         # its post
    for sign in (-1, 1):
        hull.box((sign * .36, .7, .55), (.18, .08, .5))                                             # the footboards
        for z in (-.85, .75):
            disc(hull, V(sign * .52, .38, z), .36, .14, sides=12, axis=(1, 0, 0))                    # the wheels
            disc(hull, V(sign * .6, .38, z), .1, .08, sides=6, axis=(1, 0, 0))                       # their hubs
        hull.box((sign * .45, .7, -.85), (.06, .22, .9))                                             # the mudguards
    centre = V(0, 1.0, 1.35)
    for a in (90, 210, 330):                                                                         # three legs
        r = radians(a)
        hull.tube(t(centre + V(0, -.15, 0)), t(V(.42 * cos(r), .62, 1.25 + .42 * sin(r))), .05, sides=5)
    hull.lathe(t(centre + V(0, -.22, 0)), t(centre + V(0, .22, 0)), ((0, .24), (.3, .38), (.8, .38), (1, .3)), sides=12)   # the drum
    hull.dome(t(centre + V(0, .22, 0)), (.3, .16, .3), sides=12, bands=3, sweep=90)                # its cap
    for sign in (-1, 1):
        hull.tube(t(centre + V(sign * .12, -.02, .3)), t(centre + V(sign * .12, -.02, 1.15)), .05, sides=6)   # the twin barrels
        hull.tube(t(centre + V(sign * .12, -.02, 1.0)), t(centre + V(sign * .12, -.02, 1.2)), .07, sides=6)  # their muzzles
    hull.box(t(centre + V(0, -.04, .4)), (.38, .18, .22))                                          # the gun's breech
    disc(hull, centre + V(0, .17, .36), .09, .1, sides=8)                                          # the camera's barrel
    hull.tube(t(centre + V(0, .26, 0)), t(centre + V(0, .4, 0)), .04, sides=6)                    # the lamp's post
    enemy.mount_part(bone, paint, hull)
    eye = Shape()
    disc(eye, centre + V(0, .17, .415), .065, .012, sides=8)                                       # the camera eye
    enemy.mount_part(bone, packkit.GLOW, eye)
    light = Shape()
    ball(light, centre + V(0, .54, -.02), (.15, .13, .15), sides=10, bands=4)                         # the warning lamp
    enemy.mount_part(bone, lamp, light)


def rider(group):
    """Mounted: a cat-masked citizen riding a hacked security turret on a wheeled carriage."""
    enemy = group.enemy('Mounted', 'robot_mounted', scale=1.05)
    centre = citizen_body(enemy, 'Plum', hunch=.05, face_back=.145)
    scalp(enemy, 'Plum', centre)
    cat_mask(enemy, 'Mask', centre)
    turret_carriage(enemy, 'Steel')
    enemy.gun(revolver())
    enemy.detach('Head', impulse=(0, 3.2, -1.4), spin=7, variance=.5, mass=.8, name='Revellers_Rider_Mask_Detach')
    return enemy


# ---------------------------------------------------------------- the flying security bot
def security_bot(group):
    """FlyingBomb: the flying security bot. The stock skull is 0.16 m wide and 0.25 tall and is drawn at twice that:
    a rounded box body, one big camera lens on its face, a mast with a two-bladed rotor above it, a gun slung under
    it, and a red warning light."""
    enemy = group.enemy('FlyingBomb', 'flying_skull')
    c = V(0, .05, .02)
    shell = Shape()
    shell.box(t(c), (.18, .13, .17), taper=(.85, .85))                                             # the body
    shell.box(t(c + V(0, -.085, 0)), (.14, .04, .13), taper=(1.2, 1.2))                           # its belly
    disc(shell, c + V(0, .0, .1), .05, .05, sides=10)                                              # the lens's barrel
    shell.lathe(t(c + V(0, 0, .09)), t(c + V(0, 0, .125)), ((0, .07), (1, .062)), sides=10)         # the hood round it
    shell.tube(t(c + V(0, .065, 0)), t(c + V(0, .16, 0)), .015, sides=5)                          # the rotor's mast
    disc(shell, c + V(0, .165, 0), .03, .03, sides=6, axis=(0, 1, 0))                             # its hub
    for sign in (-1, 1):
        shell.box((0, 0, 0), (.28, .01, .05), rot=euler(y=20, z=sign * 4), at=t(c + V(sign * .15, .17, 0)))   # the blades
        shell.box(t(c + V(sign * .1, -.02, -.02)), (.03, .05, .1))                                 # side pods
    shell.tube(t(c + V(0, -.1, .0)), t(c + V(0, -.14, .03)), .015, sides=4)                       # the gun's pivot
    shell.box(t(c + V(0, -.15, .04)), (.05, .04, .08))                                             # the gun
    shell.tube(t(c + V(0, -.15, .07)), t(c + V(0, -.15, .19)), .012, sides=5)                     # its barrel
    enemy.part('Head', 'Steel', shell)
    lens = Shape()
    disc(lens, c + V(0, .0, .13), .038, .012, sides=10)
    enemy.part('Head', packkit.GLOW, lens)
    light = Shape()
    light.box(t(c + V(0, .07, -.06)), (.035, .035, .035))
    enemy.part('Head', 'Alarm', light)
    return enemy


def flash():
    """The muzzle flash, about one unit across: a hot ball with a star of six spikes."""
    shape = Shape()
    shape.dome((0, 0, .05), (.26, .26, .34), sides=8, bands=3, sweep=180)
    for turn in range(0, 360, 60):
        x, y = .55 * cos(turn * pi / 180), .55 * sin(turn * pi / 180)
        shape.tube((0, 0, .0), (x, y, .05), .09, .02, sides=4)
    return shape


def enemy_pack():
    pack = packkit.EnemyPack(PACK_ID, SET, version='1.2.0', author='Gunkata', license='MIT',
                             description='The masked citizens of a sunken art-deco city and the machines that guard it: a '
                                         'hunched thug in a rabbit mask and ragged evening wear (one hit), a gunman in a fedora '
                                         'and trench coat with a drum-fed gun (two), a diving-suit guardian with a porthole '
                                         'helmet and a great drill (four), a bird-masked citizen behind a bulkhead hatch, a rider '
                                         'on a security turret on wheels and a flying security bot. They fire orange-gold bolts.')
    group = pack.enemy_set(SET, based_on='Robots')
    # Scenery paints the level's world uses (shown as the colours they are, on props).
    pack.prop_material('paint', 'DecoTeal', (.02, .24, .26))
    pack.prop_material('paint', 'DecoWood', (.16, .07, .03))
    pack.prop_material('paint', 'DecoCopper', (.50, .22, .08))
    pack.prop_material('paint', 'DeepSea', (.01, .07, .10))
    pack.prop_material('flat', 'NeonTeal', (.15, 1.0, .85))
    pack.prop_material('flat', 'NeonPink', (1.0, .18, .55))
    pack.prop_material('flat', 'NeonGreen', (.35, 1.0, .25))
    pack.prop_material('flat', 'Amber', (1.0, .62, .18))
    # One paint over the whole body of each kind, far apart in hue; the glows are what contrasts.
    group.body('Plum', (.26, .08, .28), edge=(.75, .55, .8))
    group.body('Olive', (.20, .24, .06))
    group.body('Brass', (.48, .22, .05))
    group.body('Navy', (.04, .08, .26), edge=(.5, .6, .9))
    group.body('Steel', (.36, .40, .40))
    group.body('Mask', (.86, .84, .78), edge=(1.0, 1.0, 1.0))
    group.glow('Porthole', (1.0, .66, .16))
    group.glow('Alarm', (1.0, .08, .04))
    group.glow('Ink', (.0, .0, .0))
    thug(group)
    gunman(group)
    guardian(group)
    shield_guard(group)
    rider(group)
    security_bot(group)
    # Orange-gold bolts, a little fatter than stock, warm against the city's teal water light.
    group.shots(projectile={'kind': 'radial', 'scale': 1.3}, cheap={'kind': 'radial', 'scale': 1.3},
                flash=flash(), gradient=[[1, 1, .9], [1, .7, .25], [1, .3, .02]],
                tint={'base': [1.0, .55, .08], 'tint': [1.0, .62, .15], 'frame': [.9, .38, .02],
                      'fresnel': [1.0, .85, .55], 'emission': [1.0, .5, .06]})
    return pack
