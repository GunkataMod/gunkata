"""The enemies of the level `fates`: the enemy set "Automatons", as an asset pack (docs/packs.md).

A droid army, every kind told apart by outline first (in the headset an enemy is a tinted silhouette: one dominant
paint per kind, and glow parts that contrast with it). On the game's robot skeletons:

    rodframe          Normal, one hit    the thinnest thing in the level: limbs like rods, a narrow flat chest with
                                         a box of a backpack behind it, a thin neck thrust forward and a long
                                         snout of a head that hangs down at the end of it, long flat feet. Sand.
                                         One lit eye each side of the head. Head, pack and forearm come away.
    bulwark           Tough, two hits    a barrel: a chest that swells to the shoulders and hides any neck, a
                                         small head sunk in the top of it, forearms as thick as the chest is
                                         narrow at the waist, a blaster in the right wrist, wide feet. Dark blue.
                                         Two lamps in the chest. Both forearms come away.
    crawler           Heavy, four hits   not a man at all: three thin legs splayed into claws (one behind), a
                                         hunched shell curved over from the back of the hips to a head carried
                                         low in front, two arms that end in twin cannons. Copper. Four lights
                                         down the ridge of its back. Head and both cannons come away.
    shielded crawler  Shield            the destroyer behind its bubble shield: a blue dome a metre and a half
                                         across carried in front of it.
    seeker            FlyingBomb         a small black ball with one red eye, two hooked vanes and three legs
                                         that hang under it.
    rider             Mounted            a battle droid standing on a one-seat flying platform: twin engine pods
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

PACK_ID = 'duelfates.automatons'
SET = 'Automatons'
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
            ball(shape, shoulder, (.055, .055, .055), sides=5, bands=2)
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
        enemy.detach('Head', impulse=(.4, 3.4, -1.6), spin=9, variance=.5, mass=.6, name='Automatons_Rodframe_Head_Detach')
        enemy.detach('Spine1', impulse=(-.6, 2.6, -2.4), spin=6, variance=.5, mass=1.0, name='Automatons_Rodframe_Pack_Detach')
        enemy.detach('RightForeArm', impulse=(2.0, 2.0, -.6), spin=8, variance=.5, mass=.5, name='Automatons_Rodframe_Arm_Detach')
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
    enemy.detach('LeftForeArm', impulse=(-2.4, 2.4, -.8), spin=7, variance=.5, mass=1.2, name='Automatons_Bulwark_ArmL_Detach')
    enemy.detach('RightForeArm', impulse=(2.4, 2.4, -.8), spin=7, variance=.5, mass=1.2, name='Automatons_Bulwark_ArmR_Detach')
    enemy.detach('Head', impulse=(0, 3.2, -1.2), spin=6, variance=.5, mass=.8, name='Automatons_Bulwark_Head_Detach')
    return enemy


# ---------------------------------------------------------------- the destroyer
# The droideka of the film, measured from stills and a side drawing at 1.75 m to the top of the arch (the enemy's
# scale makes it 1.9 m). Side view, facing +z: a ball of a hub at knee height; two thin legs splayed out to the sides
# and forward and one straight back, each ending in a pointed claw; a thin column up from the hub to a small hunched
# head with a red photoreceptor; the long segmented back arching from behind the hub up over the head and forward
# past it, ending in a sensor tip; two arms that hang from behind the head and end in fat twin-barrelled blasters
# held level, forward, at hip height.
def destroyer_arc():
    """The arched back as (z, y) points, from its rear end behind the hub up over the head to the tip in front.
    The rolled-up wheel the reactor stages is the same back curled into a circle (fates_reactor.wheel)."""
    return [(-.47, .86), (-.53, 1.08), (-.53, 1.31), (-.46, 1.5), (-.33, 1.64), (-.16, 1.73), (.04, 1.76), (.24, 1.74),
            (.42, 1.68), (.57, 1.6), (.68, 1.53)]


ARC_WIDTHS = (.1, .12, .14, .16, .19, .21, .21, .19, .15, .1, .07)     # half widths of the back plates along the arc
CLAW = .2                                                                 # length of a pointed foot


def _frame(arc, k):
    """Tangent and outward normal (z, y) of the arc at point k."""
    a, b = arc[max(0, k - 1)], arc[min(len(arc) - 1, k + 1)]
    tz, ty = b[0] - a[0], b[1] - a[1]
    n = (tz * tz + ty * ty) ** .5
    tz, ty = tz / n, ty / n
    return (tz, ty), (-ty, tz)                       # the arc runs clockwise seen from +x: outward is to the left


def back_plates(shape, arc, widths, crown=.04, depth=.05, gap=.1, lip=.02):
    """The segmented back: one curved plate between each pair of arc points, a raised lip on its leading edge and a
    gap before the next, so the back reads as ribs. Cross-section: a crowned top over a flat underside."""
    for k in range(len(arc) - 1):
        (z0, y0), (z1, y1) = arc[k], arc[k + 1]
        rings = []
        for f, extra in ((gap / 2, lip), (gap / 2 + .16, 0), (1 - gap / 2, 0)):
            z, y = z0 + (z1 - z0) * f, y0 + (y1 - y0) * f
            w = widths[k] + (widths[k + 1] - widths[k]) * f
            (_, _), (nz, ny) = _frame(arc, k if f < .5 else k + 1)
            ring = []
            for x, up in ((-w, 0), (-.6 * w, .65), (0, 1), (.6 * w, .65), (w, 0), (.55 * w, -1.2), (-.55 * w, -1.2)):
                lift = (crown + extra) * up if up >= 0 else depth * up
                ring.append((x, y + ny * lift, z + nz * lift))
            rings.append(ring)
        shape.hull(rings)


def _claw(shape, ankle, tip, width=.055, depth=.03):
    """A pointed foot: a flat blade from the ankle that narrows to a point on the ground."""
    ankle, tip = np.asarray(ankle, float), np.asarray(tip, float)
    along = tip - ankle
    across = np.cross(along, V(0, 1, 0))
    if np.linalg.norm(across) < 1e-6:
        across = V(1, 0, 0)
    across = across / np.linalg.norm(across)
    flat = np.cross(across, along)
    flat = flat / np.linalg.norm(flat)
    rings = []
    for f, w, d in ((0, .6, .8), (.3, 1, 1), (.75, .55, .7), (1, .06, .1)):
        c = ankle + along * f
        rings.append([t(c + across * width * w * sx + flat * depth * d * sz) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    shape.hull(rings)


def _leg(shape, socket, knee, ankle, tip, radius=.03):
    """A thin insect leg: a socket, a twin-rod thigh to a ball knee, a shin, a pointed claw."""
    socket, knee, ankle = (np.asarray(p, float) for p in (socket, knee, ankle))
    ball(shape, socket, (.06, .06, .06), sides=5, bands=2)
    shape.tube(t(socket), t(knee), radius, radius * .85, sides=5)
    shape.tube(t(socket + V(0, .05, 0)), t(knee + V(0, .04, 0)), radius * .5, sides=4)          # the piston over it
    ball(shape, knee, (.048, .048, .048), sides=5, bands=2)
    shape.tube(t(knee), t(ankle), radius * .9, radius * .8, sides=5)
    _claw(shape, ankle, tip)


def _blaster(shape, elbow, y, x, z0=.08, z1=.46, barrels=.74):
    """A droideka's arm from the elbow forward: a short forearm, a fat ribbed cylindrical casing, twin barrels one
    above the other. -> the two muzzle points."""
    shape.tube(t(elbow), (x, y, z0 + .04), .026, sides=5)
    ribs = [(0, .045), (.07, .066)]
    for a in (.2, .5):                                                                        # two raised bands
        ribs += [(a, .066), (a + .04, .075), (a + .16, .075), (a + .2, .066)]
    ribs += [(.94, .066), (1, .05)]
    shape.lathe((x, y, z0), (x, y, z1), ribs, sides=6)
    muzzles = []
    for dy in (.026, -.026):
        shape.tube((x, y + dy, z1 - .02), (x, y + dy, barrels), .016, sides=5)
        shape.tube((x, y + dy, barrels - .05), (x, y + dy, barrels), .022, sides=5)               # the muzzle ring
        muzzles.append((x, y + dy, barrels))
    shape.box((x, y - .07, z0 + .12), (.03, .05, .14))                                          # the power pack under it
    return muzzles


def stub_gun():
    """The destroyer's own blasters are part of its arms: the gun the game puts in its hand is swapped for a stub
    too small to see, so no second gun hangs in the air above them."""
    gun = Shape()
    gun.box((0, 0, 0), (.012, .012, .012))
    return gun


def destroyer(enemy, paint, lights=True, detach=True):
    """Heavy (and, behind its bubble, Shield): the droideka. Rigged on the robot skeleton so that what the game
    animates cannot fold it: the hub, the back leg and the shield bulb ride the hips; each front leg rides its thigh
    bone whole, rigid, so a step swings it from the hip and never bends it; the column, the arched back and the
    shoulders ride the chest (Spine2), so it turns to face the player as a man turns his chest; each arm with its
    blaster rides its collar bone (Left/RightShoulder) and comes away whole; the head rides the head bone.

    `lights`: the four muzzles glow (four hits). Without, the shield bulb glows instead."""
    J = enemy.joints
    hub = V(0, .56, -.03)
    arc = destroyer_arc()
    # -- the hub, the back leg, the rear end of the back
    with part(enemy, 'Hips', paint) as shape:
        ball(shape, hub, (.17, .19, .19), sides=8, bands=4)
        shape.tube(t(hub + V(0, -.02, -.02)), t(hub + V(0, -.02, .02)), .2, sides=8)            # a band round its waist
        _leg(shape, hub + V(0, -.01, -.17), V(0, .5, -.64), V(0, .2, -.73), V(0, 0, -.76))
        ball(shape, V(0, .74, -.36), (.075, .085, .085), sides=8, bands=3)                       # the shield generator bulb
        shape.tube(t(hub + V(0, .12, -.12)), (0, .74, -.33), .03, sides=5)
    # -- the front legs: splayed out to the sides and forward, each rigid on its thigh bone
    for side, sign in (('Left', -1), ('Right', 1)):
        with part(enemy, side + 'UpLeg', paint) as shape:
            _leg(shape, hub + V(sign * .15, -.01, .07), V(sign * .47, .45, .22), V(sign * .53, .2, .27), V(sign * .55, 0, .29))
    # -- the column from the hub to the neck: a spine of vertebrae, and a conduit up the back of it
    with part(enemy, 'Spine', paint) as shape:
        for k in range(4):
            y = .76 + k * .1
            shape.box((0, y, -.03), (.1 - k * .006, .065, .08), taper=(.85, .85))
        shape.tube((0, .72, -.03), (0, 1.12, -.05), .025, sides=5)
    with part(enemy, 'Spine2', paint) as shape:
        for k in range(3):
            y = 1.16 + k * .085
            shape.box((0, y, -.05), (.085, .055, .075), taper=(.85, .85))
        shape.tube((0, 1.1, -.05), (0, 1.38, -.05), .022, sides=5)
        shape.tube((0, .74, -.15), (0, 1.0, -.2), .022, sides=4)                                  # the conduit behind
        shape.tube((0, 1.0, -.2), (0, 1.3, -.16), .022, sides=4)
        # the shoulder yoke behind the head, with a ball at each end
        shape.box((0, 1.36, -.13), (.56, .06, .08), taper=(.8, 1))
        # the back itself: ribbed plates over a thin spine
        back_plates(shape, arc, ARC_WIDTHS)
        for (z0, y0), (z1, y1) in zip(arc, arc[1:]):
            (_, _), (nz, ny) = _frame(arc, arc.index((z0, y0)))
            shape.tube((0, y0 - ny * .06, z0 - nz * .06), (0, y1 - ny * .06, z1 - nz * .06), .024, sides=3)
        # the strut from the yoke up to the back, and the back's own rear end down to the bulb
        shape.tube((0, 1.38, -.15), (0, 1.62, -.25), .025, sides=5)
        shape.tube((0, .88, -.46), (0, .78, -.4), .03, sides=5)
        # the sensor tip at the front end of the back, with its cable hanging
        (z, y) = arc[-1]
        shape.tube((0, y, z), (0, y - .08, z + .14), .03, .022, sides=6)
        shape.tube((0, y - .08, z + .14), (0, y - .26, z + .2), .008, sides=3)
    # -- the head: small, hunched forward on its neck under the arch
    head = V(0, 1.44, .05)
    with part(enemy, 'Head', paint) as shape:
        shape.tube((0, 1.34, -.05), t(head + V(0, -.08, -.04)), .025, sides=5)                   # the neck
        rings = []
        for y, w, d, lean in ((-.13, .035, .035, -.03), (-.06, .06, .05, -.01), (.04, .07, .055, .02), (.11, .06, .05, .05), (.15, .035, .035, .07)):
            c = head + V(0, y, lean)
            rings.append([t(c + V(-w, 0, -d)), t(c + V(w, 0, -d)), t(c + V(w * 1.05, 0, d * .3)), t(c + V(w * .55, 0, d)),
                          t(c + V(-w * .55, 0, d)), t(c + V(-w * 1.05, 0, d * .3))])
        shape.hull(rings)
        shape.box(t(head + V(0, .085, .07)), (.13, .022, .05))                                    # the brow over the eye
        shape.box(t(head + V(0, -.02, .06)), (.09, .05, .025))                                    # the sensor plate under it
    with part(enemy, 'Head', 'EyeRed') as shape:                                                 # the photoreceptor
        ball(shape, head + V(0, .045, .09), (.045, .04, .032), sides=6, bands=2)
        for sx in (-1, 1):
            shape.box(t(head + V(sx * .045, -.02, .075)), (.022, .022, .02))
    # -- the arms: from the shoulders behind the head, hanging, then the blasters forward at hip height
    muzzles = []
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow = V(sign * .3, 1.36, -.13), V(sign * .34, .93, -.06)
        with part(enemy, side + 'Shoulder', paint) as shape:
            ball(shape, shoulder, (.055, .055, .055), sides=5, bands=2)
            shape.tube(t(shoulder), t(elbow), .026, .022, sides=5)
            shape.tube(t(shoulder + V(0, -.04, .05)), t(elbow + V(0, .06, .04)), .013, sides=4)    # the piston in front
            ball(shape, elbow, (.045, .045, .045), sides=5, bands=2)
            # a curved guard plate on the outside of the upper arm
            shape.plate([(sign * .38, 1.3, -.17), (sign * .4, 1.3, -.03), (sign * .41, 1.04, .0), (sign * .39, 1.04, -.14)], .025)
            muzzles += _blaster(shape, elbow, .87, sign * .34)
    for side, sign in (('Left', -1), ('Right', 1)):
        if lights:
            with part(enemy, side + 'Shoulder', packkit.GLOW) as shape:
                for x, y, z in muzzles:
                    if x * sign > 0:
                        shape.tube((x, y, z - .01), (x, y, z + .03), .03, sides=6)          # a lit muzzle ring
    if not lights:
        with part(enemy, 'Hips', packkit.GLOW) as shape:                                        # the shield generator lit
            ball(shape, V(0, .74, -.44), (.04, .045, .02), sides=6, bands=2)
    enemy.gun(stub_gun())
    if detach:
        enemy.detach('Head', impulse=(0, 3.0, 1.4), spin=8, variance=.5, mass=.6, name='Automatons_Crawler_Head_Detach')
        enemy.detach('LeftShoulder', impulse=(-2.4, 2.0, .4), spin=7, variance=.5, mass=1.0, name='Automatons_Crawler_GunL_Detach')
        enemy.detach('RightShoulder', impulse=(2.4, 2.0, .4), spin=7, variance=.5, mass=1.0, name='Automatons_Crawler_GunR_Detach')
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
    enemy.detach('Head', impulse=(0, 3.4, -1.2), spin=8, variance=.5, mass=.6, name='Automatons_Rider_Head_Detach')
    return enemy


def enemy_pack():
    pack = packkit.EnemyPack(PACK_ID, SET, version='1.4.0', author='Gunkata', license='MIT',
                             description='A machine army told apart by outline: a rod-thin sand rodframe with a snouted head '
                                         '(one hit), a dark blue barrel-chested bulwark with club forearms (two), a copper '
                                         'three-legged crawler with twin arm cannons (four), the crawler behind a blue bubble '
                                         'shield, a small black seeker with a red eye, and a rodframe on a one-seat flying '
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
    destroyer(group.enemy('Heavy', 'robot_4sh', scale=1.1), 'Copper')
    shielded = group.enemy('Shield', 'robot_shield', scale=1.05)
    destroyer(shielded, 'Copper', lights=False, detach=False)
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
