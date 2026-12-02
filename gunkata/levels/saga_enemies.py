"""The enemies of the level `saga`: the enemy set "Imperials", as an asset pack (docs/packs.md).

One set serves all three places (the desert, the ice world, the forest moon), so every kind is a soldier of the
same empire, each modelled from photographs of the film costumes. In the headset an enemy is a tinted silhouette
with only its glow parts in true colour, so every face is sculpted (recesses, ridges, parts standing proud) rather
than painted, the dark lenses and slits are the pack's black glow colour, and the kinds differ first in outline.

    Trooper   Normal, one hit    slim white plates over a black body glove, every joint a dark gap: the domed
                                 helmet with its dark brow band, teardrop lenses set back under the brow, the
                                 downturned frown of the grille, the chin vent between two aerators, ear caps and a
                                 flared lower edge; shoulder bells, stepped chest plate, back pack, abdomen plate with
                                 its lit buttons, belt boxes and the detonator across the back, one knee plate; the
                                 short rifle with scope and side magazine. White. The helmet comes away.
    Pilot     Tough, two hits    the fighter pilot, all black where the trooper is white, and a head taller (the
                                 bigger base at full size): the deep helmet with its ridge from brow to nape, big
                                 angular smoked lenses and the breather at the chin, two ribbed hoses looping out to
                                 the chest box, the flak vest, flared gauntlets, tall boots, a pistol. No lit eyes: its
                                 light is the chest box's panel of white and blue squares, three switches in the
                                 level's glow and a red button. The helmet comes away. (Until 2.1.0 this tier was the
                                 scout; in the headset it read as another trooper, so the scout now only rides.)
    Guard     Heavy, four hits   the tallest and widest: a floor-length robe flaring at the hem, the cape over the
                                 shoulders and down the back, long sleeves; the helmet's smooth crown, the ridge over
                                 a narrow dark slit and the long face plate that narrows to a point on the chest; a
                                 pike. Crimson. The helmet and the cape's shoulders come away.
    Shield    Shield             the snow trooper of the ice world: the bowl of a helmet with its brim flaring round
                                 the sides and back, a short face plate with dark lenses, the cloth cowl, one
                                 pauldron, a big pack, the chest box with its lights, a skirt to the shins; behind a
                                 tall hexagonal blast shield with a lit vision slot.
    Rider     Mounted            a scout on a speeder bike (black jumpsuit, white breastplate and bells, the brimmed,
                                 long-snouted helmet, as the film's bike riders): a long slim body tapering to the nose, the rounded engine
                                 with its flaps, saddle, handlebars and pedals, two long rods out front to the
                                 upright steering vanes, a lit drive at the tail.
    Probe     FlyingBomb         a probe droid: a flattened head ringed with round lenses (one lit), aerials, a short
                                 neck, a ribbed drum of a body and five jointed arms hanging under it.

They shoot red bolts: the set is based on the game's Robots set, the only one whose bolt can be tinted.

    python3 -m gunkata pack build saga --preview local-scenes/saga-enemies.png

Every part is a modelkit Shape, rigid on one bone, placed at the joints of the game's skeleton (`enemy.joints`).
Metres, +y up; the enemy faces +z and its left is -x. Nothing here is copied from any film or game asset: the
shapes are built from boxes, tubes, domes and extruded outlines in this file.
"""
from math import cos, pi, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Shape, euler

PACK_ID = 'maintheme.imperials'
SET = 'Imperials'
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


def ball(shape, centre, radii, sides=8, bands=4):
    shape.dome(t(centre), radii, sides=sides, bands=bands, sweep=180)


def boots(enemy, paint, wide=.13, long=.3, high=1.0):
    J = enemy.joints
    for side in ('Left', 'Right'):
        x, y, z = (float(v) for v in J[side + 'Foot'])
        with part(enemy, side + 'Foot', paint) as shape:
            shape.box((x, (y + .04) * high / 2, z + .06), (wide, (y + .04) * high, long), taper=(.9, .7), top_shift=(0, -.04))


def unit(vector):
    vector = np.asarray(vector, float)
    return vector / np.linalg.norm(vector)


EYES = 'EyeWhite'   # the lit white of the lenses: a glow colour of the pack's own, so the eyes emit in the headset


def inset(outline, factor=.78):
    """An outline shrunk toward its middle: a lit lens inside its dark rim."""
    mx = sum(x for x, _ in outline) / len(outline)
    my = sum(y for _, y in outline) / len(outline)
    return [(mx + (x - mx) * factor, my + (y - my) * factor) for x, y in outline]


def eye(shape, centre, sign, outline, low, high, turn=22, tilt=0):
    """A flat piece cut to `outline` ((x, y) with +x outward, for the right side), `low`..`high` deep along its own
    z, turned to face out of the curve of the helmet on side `sign` (+1 right, -1 left)."""
    shape.profile([(sign * x, y) for x, y in outline], low, high, axis='z',
                  rot=euler(x=tilt, y=sign * turn), at=t(centre))


def bell(shape, shoulder, elbow, length=.15, radius=.085, lift=.03, inset=.03, sides=10):
    """A shoulder bell: a cup closed and rounded at the top, open at the bottom, hanging along the upper arm."""
    along = unit(elbow - shoulder)
    up = unit(np.cross(np.cross(along, V(0, 1, 0)), along)) * -1
    if up[1] < 0:
        up = -up
    top = shoulder - along * inset + up * lift
    shape.lathe(t(top), t(top + along * length), ((0, radius * .3), (.1, radius * .66), (.25, radius * .88), (.45, radius * .98), (1, radius)), sides=sides)


# ---------------------------------------------------------------- the trooper (Normal)
# Proportions from photographs of the costume: a helmet about 0.30 m wide and 0.33 m from crown to flare, set on the
# shoulders with almost no neck showing; hard white plates over a black body glove, every joint a dark gap.
def face_rings(H, rows, back=.02):
    """Rings for the front of a helmet: each row (y, half width, front z, cheek z) becomes an arc across the face
    from one cheek to the other, closed behind at `back`."""
    rings = []
    for y, half, front, cheek in rows:
        arc = [(-half, cheek - .03), (-half * .93, cheek), (-half * .7, front - .02), (-half * .35, front - .004), (0, front),
               (half * .35, front - .004), (half * .7, front - .02), (half * .93, cheek), (half, cheek - .03)]
        ring = [(x, y, z) for x, z in arc] + [(half * .9, y, back), (-half * .9, y, back)]
        rings.append([t(H + V(*p)) for p in ring])
    return rings


def trooper_helmet(enemy, paint, lens='Lens', eyes=EYES, glove='Glove', detail=True):
    """The trooper's helmet, sculpted: a domed cap with a ridge round it at the brow, two big teardrop lenses set
    back under the brow and slanting down to the nose, a nose bridge, cheeks that stand proud of the lenses, the
    downturned frown of the mouth grille with its teeth, a dark vent down the chin between two round aerators that
    point forward and down, raised ear caps and the ribbed cheek tubes on the sides, and a lower edge that flares out
    wider than the neck behind. `detail=False` keeps the shell, face, brow, lenses, frown and aerators and leaves out
    the small parts (teeth, ear tabs, cheek tubes, the tears and the aerators' mouths), for troopers seen as scenery.
    -> the Head joint"""
    H = enemy.joints['Head']
    P = lambda x, y, z: t(H + V(x, y, z))
    with part(enemy, 'Head', paint) as shape:
        # The shell: one turned profile from the flared lower edge up over the dome.
        shape.lathe(P(0, -.08, -.045), P(0, .262, -.03),
                    ((0, .17), (.12, .155), (.4, .149), (.6, .146), (.72, .134), (.84, .11), (.93, .072), (1, .02)),
                    sides=12, squash=1.04)
        shape.lathe(P(0, .12, -.03), P(0, .148, -.03), ((0, .156), (1, .154)), sides=12, squash=1.08)        # the ridge at the brow
        # The face, in front of the shell: forehead, eyes, cheeks, mouth and chin.
        shape.hull(face_rings(H, ((.12, .135, .158, .12), (.1, .14, .132, .11), (.045, .142, .135, .112),
                                  (.0, .135, .17, .12), (-.06, .125, .186, .12), (-.12, .1, .19, .115), (-.135, .085, .178, .1))))
        shape.box(P(0, .132, .15), (.21, .026, .045), taper=(.9, .8))                                       # the brow over the lenses
        shape.hull([[P(x, y, z) for x, y in ((-.022, .118), (.022, .118), (.016, .03), (-.016, .03))] for z in (.12, .168)])   # nose bridge
        for s in (-1, 1):
            # A cheek: its top edge follows the lens, slanting down to the nose, and it stands forward of the lens.
            shape.hull([[P(s * x, y, z) for x, y in ((.128, .07), (.1, .074), (.07, .064), (.034, .036), (.034, .0), (.128, -.0))]
                        for z in (.1, .16)])
            # The aerators: round snouts low on the cheeks, pointing forward and down, open at the end.
            shape.lathe(P(s * .058, -.08, .14), P(s * .068, -.11, .222), ((0, .03), (.8, .033), (1, .029)), sides=9)
            shape.lathe(P(s * .15, .08, -.03), P(s * .174, .08, -.03), ((0, .044), (1, .035)), sides=8)       # ear cap
            if not detail:
                continue
            shape.box(P(s * .163, .122, -.03), (.022, .016, .026))                                          # the tab over it
            for k in range(4):                                                                              # the ribbed cheek tube
                f = .1 + k * .22
                shape.box((0, 0, 0), (.012, .034, .014), rot=euler(x=-40, y=s * 55), at=P(s * (.15 - .04 * f), .035 - .1 * f, .1 * f + .005))
        for s in (-1, 1) if detail else ():                                                                 # teeth over the frown
            for k in range(3):
                x = s * (.016 + k * .016)
                shape.box(P(x, .006 - k * .012, .182 + k * .0), (.007, .028, .012))
        if detail:
            shape.box(P(0, .012, .186), (.007, .028, .012))
    with part(enemy, 'Head', lens) as shape:
        shape.hull(arc_rings(H, ((.148, .142, .163, .07), (.126, .145, .163, .07)), back=.02))           # the dark band across the brow
        teardrop = ((.122, .118), (.126, .1), (.112, .08), (.084, .07), (.056, .058), (.034, .036), (.026, .05),
                    (.034, .088), (.056, .112), (.086, .12))
        for s in (-1, 1):
            # The lenses, set back under the brow and tipped to face a little down, as a recess in shadow.
            shape.profile([(s * x, y - .095) for x, y in teardrop], 0, .016, axis='z', rot=euler(x=18), at=P(0, .095, .128))
            if detail:
                shape.profile([(s * x, y) for x, y in ((.1, .055), (.116, .055), (.112, .02), (.1, .026))], 0, .012, axis='z',
                              at=P(0, 0, .156))                                                              # the tear under each eye
                shape.lathe(P(s * .064, -.104, .198), P(s * .068, -.11, .225), ((0, .02), (1, .02)), sides=6)   # the aerators' mouths
            shape.profile([(s * x, y) for x, y in ((.0, .028), (.03, .022), (.064, -.004), (.064, -.022), (.03, .004), (0, .01))],
                          0, .01, axis='z', at=P(0, 0, .176))                                               # the frown
        shape.hull([[P(x, y, z) for x, y in ((-.013, -.0), (.013, -.0), (.01, -.12), (-.01, -.12))] for z in (.17, .19)])   # the vent down the chin
    with part(enemy, 'Head', eyes) as shape:
        for s in (-1, 1):                                                                                   # the lenses lit white inside a dark rim
            shape.profile([(s * x, y - .095) for x, y in inset(teardrop)], .016, .022, axis='z', rot=euler(x=18), at=P(0, .095, .128))
    with part(enemy, 'Head', glove) as shape:
        shape.tube(P(0, -.1, -.02), P(0, .0, -.02), .085, .09, sides=8)                                     # the black neck seal
    return H


def trooper_body(enemy, paint, glove='Glove', lens='Lens', detail=True):
    """A trooper's hard plates over a black body glove. Chest plate with a step under the pectorals, back plate with
    its small rectangular pack, abdomen plate with the button box, a belt of square boxes with the detonator across
    the lower back, cod and butt plates, rounded bells over the shoulders, plates on the upper arms, gauntlets, thigh
    and shin plates with a dark gap at the knee, the small plate on the left knee, low white boots. `detail=False`
    leaves out the small parts and the lit ones (pack fittings, button box and buttons, belt boxes, detonator, knee
    plate), for troopers seen as scenery."""
    J = enemy.joints
    hips, spine, chest, neck = J['Hips'], J['Spine'], J['Spine2'], J['Neck']
    cx = lambda x, y, z: t(V(x, y, z))
    yc = float(chest[1])
    # The body glove: what shows between the plates.
    with part(enemy, 'Spine2', glove) as shape:
        shape.lathe(cx(0, yc - .12, -.01), cx(0, float(neck[1]) + .01, -.01), ((0, .13), (.6, .16), (1, .1)), sides=8, squash=.68)
    with part(enemy, 'Spine', glove) as shape:
        shape.lathe(cx(0, float(hips[1]) - .02, 0), cx(0, yc - .1, -.005), ((0, .125), (1, .13)), sides=8, squash=.72)
    with part(enemy, 'Spine2', paint) as shape:
        # The chest plate: two pectoral halves meeting in a shallow ridge, standing forward of a narrower lower plate.
        for s in (-1, 1):
            pec = ((.0, yc + .12, .125), (.1, yc + .13, .118), (.178, yc + .1, .08), (.168, yc + .0, .1), (.0, yc - .01, .15))
            shape.hull([[cx(s * x, y, z) for x, y, z in pec], [cx(s * x, y, 0) for x, y, _ in pec]])
            shape.hull([[cx(s * x, y, z) for x, y, z in ((.0, yc - .01, .15), (.155, yc + .0, .1), (.15, yc - .025, .085), (.0, yc - .035, .12))],
                        [cx(s * x, y, z - .03) for x, y, z in ((.0, yc - .01, .15), (.155, yc + .0, .1), (.15, yc - .025, .085), (.0, yc - .035, .12))]])   # the step under the pectorals
        shape.box(cx(0, yc - .06, .055), (.24, .1, .09), taper=(1.15, 1))                                   # the lower chest, a step back
        shape.box(cx(0, yc + .135, .02), (.2, .04, .14), taper=(.8, .9))                                   # the collar
        # The back plate and the rectangular pack on it.
        shape.hull([[cx(x, y, z) for x, y in ((-.16, yc + .12), (.16, yc + .12), (.15, yc - .08), (-.15, yc - .08))] for z in (-.04, -.135)])
        shape.box(cx(0, yc + .02, -.155), (.19, .12, .05), taper=(.92, .9))                               # the pack
        if detail:
            shape.lathe(cx(-.04, yc + .02, -.18), cx(-.04, yc + .02, -.193), ((0, .028), (1, .022)), sides=8)  # its round fitting
            for x in (.025, .05):
                shape.box(cx(x, yc + .02, -.186), (.012, .05, .016))                                      # and its two bars
    with part(enemy, 'Spine', paint) as shape:
        y = (float(hips[1]) + yc) / 2
        shape.box(cx(0, y - .02, .095), (.22, .23, .05), taper=(1.15, .85))                                 # the abdomen plate
        shape.box(cx(0, y + .02, -.105), (.24, .14, .05), taper=(1.1, .85))                                 # the kidney plate
        if detail:
            shape.box(cx(.045, y + .015, .125), (.05, .085, .02))                                          # its button box
    if detail:
        with part(enemy, 'Spine', packkit.GLOW) as shape:
            for k in range(4):
                shape.box(cx(.045, y + .045 - k * .02, .137), (.016, .012, .008))                           # its buttons
    y = float(hips[1])
    with part(enemy, 'Hips', paint) as shape:
        shape.lathe(cx(0, y - .06, 0), cx(0, y + .02, 0), ((0, .158), (1, .152)), sides=12, squash=.78)    # the belt
        for x in (-.105, -.063, -.021, .021, .063, .105) if detail else ():
            shape.box(cx(x, y - .02, .13), (.036, .062, .03))                                              # its boxes
        if detail:
            shape.tube(cx(.03, y - .03, -.15), cx(.16, y - .03, -.13), .034, sides=8)                      # the detonator across the back
        shape.hull([[cx(x, yy, z) for x, yy in ((-.075, y - .06), (.075, y - .06), (.05, y - .17), (-.05, y - .17))] for z in (.07, .115)])    # cod plate
        shape.hull([[cx(x, yy, z) for x, yy in ((-.12, y - .05), (.12, y - .05), (.1, y - .2), (-.1, y - .2))] for z in (-.08, -.135)])   # butt plate
    with part(enemy, 'Hips', packkit.GLOW if detail else paint) as shape:
        for s in (-1, 1) if detail else ():
            shape.tube(cx(.095 + s * .068, y - .03, -.141 - s * .009), cx(.095 + s * .072, y - .03, -.14 - s * .009), .022, sides=6)   # its caps
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        hip, knee, ankle = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot'))
        along = unit(elbow - shoulder)
        with part(enemy, side + 'Arm', glove) as shape:
            shape.tube(t(shoulder), t(elbow), .045, .04, sides=6)
        with part(enemy, side + 'Arm', paint) as shape:
            bell(shape, shoulder, elbow, length=.15, radius=.1, lift=.04, inset=.045)
            shape.lathe(t(shoulder + (elbow - shoulder) * .42), t(shoulder + (elbow - shoulder) * .88), ((0, .056), (.5, .058), (1, .05)), sides=8)
        with part(enemy, side + 'ForeArm', glove) as shape:
            shape.tube(t(elbow), t(wrist), .038, .032, sides=6)
        with part(enemy, side + 'ForeArm', paint) as shape:                                              # the gauntlet
            shape.lathe(t(elbow + (wrist - elbow) * .12), t(elbow + (wrist - elbow) * .96), ((0, .046), (.55, .05), (1, .044)), sides=8)
        hand = wrist + unit(wrist - elbow) * .1
        with part(enemy, side + 'Hand', glove) as shape:
            shape.tube(t(wrist), t(hand), .036, .03, sides=6)
            shape.box(t(hand + V(0, -.005, 0)), (.05, .05, .05))
        with part(enemy, side + 'UpLeg', glove) as shape:
            shape.tube(t(hip), t(knee), .06, .048, sides=6)
        with part(enemy, side + 'UpLeg', paint) as shape:                                                # the thigh plates
            shape.lathe(t(hip + (knee - hip) * .1), t(hip + (knee - hip) * .86), ((0, .082), (.5, .078), (1, .062)), sides=9, squash=1.05)
        with part(enemy, side + 'Leg', glove) as shape:
            shape.tube(t(knee), t(ankle), .045, .04, sides=6)
        with part(enemy, side + 'Leg', paint) as shape:                                                  # the shin plates, swelling at the calf
            shape.lathe(t(knee + (ankle - knee) * .13), t(ankle + V(0, .03, 0)), ((0, .056), (.3, .064), (1, .05)), sides=9, squash=1.05)
            if side == 'Left' and detail:
                shape.box(t(knee + V(0, -.005, .055)), (.085, .085, .03), taper=(.8, 1))                    # the plate on the left knee
        x, y0, z = (float(v) for v in ankle)
        with part(enemy, side + 'Foot', paint) as shape:                                                 # low boots
            shape.hull([[cx(x + dx, yy, z + dz) for dx, dz in ((-.055, -.06), (.055, -.06), (.055, .1), (.045, .155), (-.045, .155), (-.055, .1))]
                        for yy in (0.0, .06)])
            shape.tube(cx(x, .04, z - .01), cx(x, y0 + .05, z - .01), .058, .052, sides=8)


def e11():
    """The trooper's rifle, in the frame of the stock gun (grip top at the origin, muzzle toward +z): a short barrel
    with a ribbed shroud and a front sight, the scope on top to the left, the magazine sticking out of the left side,
    the stock folded over the top, a pistol grip."""
    gun = Shape()
    gun.tube((0, .07, -.12), (0, .07, .2), .022, sides=8)                                           # the barrel
    for z in (-.06, -.01, .04, .09, .14):
        gun.box((0, .07, z), (.056, .056, .022))                                                    # the shroud's ribs
    gun.box((0, .1, .2), (.008, .03, .015))                                                         # front sight
    gun.box((0, .04, -.1), (.04, .06, .12))                                                         # the receiver
    gun.box((0, -.02, -.12), (.032, .08, .04), taper=(1, 1), top_shift=(0, .01))                     # the grip
    gun.tube((-.02, .125, -.12), (-.02, .125, .03), .017, sides=6)                                    # the scope
    gun.tube((-.02, .125, .03), (-.02, .125, .05), .022, sides=6)
    gun.box((-.07, .06, -.07), (.1, .028, .03))                                                      # the magazine, out to the left
    gun.box((0, .115, -.2), (.03, .01, .16))                                                         # the folded stock
    gun.box((0, .1, -.06), (.03, .03, .01))
    return gun


# ---------------------------------------------------------------- guns (frame of the stock gun: grip top at the
# origin, muzzle toward +z). On the robot bases a gun is swapped in the frame of the stock one and the stock muzzle
# is kept, so the barrel ends where the stock one does.
def hold_out():
    """A small pistol."""
    gun = Shape()
    gun.tube((0, .07, -.06), (0, .07, .2), .028, .024, sides=7)
    gun.box((0, .03, -.04), (.045, .1, .12))
    gun.tube((0, .11, -.03), (0, .11, .08), .012, sides=5)
    return gun


def pike():
    """The guard's pike: a long shaft with a blade at its head, held level at the player; it fires from the blade."""
    gun = Shape()
    gun.tube((0, .07, -.75), (0, .07, .3), .024, sides=6)                           # the shaft, back past the elbow
    gun.box((0, .07, .36), (.012, .09, .2), taper=(1, .2))                          # the blade
    gun.tube((0, .07, .22), (0, .07, .27), .05, sides=6)                            # its collar
    gun.tube((0, .07, -.8), (0, .07, -.75), .036, sides=6)                          # butt
    return gun


# ---------------------------------------------------------------- the scout (Tough) and the guard (Heavy)
def scout_helmet(enemy, paint, lens='Lens'):
    """The scout's helmet, sculpted: a low round cap with a wide flat brim that juts out over the eyes like the bill
    of a cap, a broad pair of dark lenses tucked in under it, a long narrow snout running down the middle of the face
    to below the chin with a dark slot down its front, cheek plates that sweep back to square ear boxes, and a skirt
    flaring out behind. -> the Head joint"""
    H = enemy.joints['Head']
    P = lambda x, y, z: t(H + V(x, y, z))
    with part(enemy, 'Head', paint) as shape:
        shape.lathe(P(0, -.06, -.045), P(0, .222, -.03),
                    ((0, .158), (.15, .146), (.35, .14), (.55, .138), (.7, .126), (.82, .104), (.92, .07), (1, .02)), sides=14, squash=1.05)
        # The brim: a wide flat shelf, rounded in front, tipped up a little at its lip.
        brim = ((-.135, .02), (-.152, .08), (-.148, .15), (-.11, .208), (-.05, .235), (.05, .235), (.11, .208), (.148, .15), (.152, .08), (.135, .02))
        shape.profile(brim, -.014, .014, axis='y', rot=euler(x=-7), at=P(0, .128, .0))
        # The face under the brim: forehead and cheeks closing round the lenses, angled back at the sides.
        shape.hull(face_rings(H, ((.115, .125, .135, .1), (.1, .128, .115, .1), (.04, .13, .118, .1), (.0, .12, .14, .095),
                                  (-.07, .118, .135, .09), (-.105, .108, .12, .07))))
        # The snout: long, narrow and proud of the face, widening to its foot below the chin.
        shape.hull([[P(x, y, z) for x, y, z in ((-.022, .085, .13), (.022, .085, .13), (.022, .085, .17), (-.022, .085, .17))],
                    [P(x, y, z) for x, y, z in ((-.038, -.11, .1), (.038, -.11, .1), (.038, -.11, .205), (-.038, -.11, .205))]])
        shape.box(P(0, -.118, .155), (.085, .022, .1))                                                        # its foot
        for s in (-1, 1):
            shape.box(P(s * .135, .02, -.01), (.05, .075, .085), taper=(.8, .9))                              # the square ear boxes
            shape.box(P(s * .155, .02, .0), (.02, .045, .045))
    with part(enemy, 'Head', lens) as shape:
        for s in (-1, 1):
            # The lenses: broad, slanting down to the snout, deep under the brim.
            lens_outline = ((.022, .095), (.115, .105), (.122, .08), (.1, .045), (.06, .04), (.022, .055))
            shape.profile([(s * x, y) for x, y in lens_outline], 0, .018, axis='z', rot=euler(x=12), at=P(0, 0, .105))
            with part(enemy, 'Head', EYES) as lit:                                                          # lit white inside a dark rim
                lit.profile([(s * x, y) for x, y in inset(lens_outline)], .018, .024, axis='z', rot=euler(x=12), at=P(0, 0, .105))
        shape.hull([[P(x, .06, z) for x, z in ((-.009, .16), (.009, .16), (.009, .176), (-.009, .176))],
                    [P(x, -.1, z) for x, z in ((-.013, .195), (.013, .195), (.013, .208), (-.013, .208))]])           # the slot down the snout
    with part(enemy, 'Head', 'Glove') as shape:
        shape.tube(P(0, -.1, -.02), P(0, .0, -.02), .08, .085, sides=8)
    return H


def arc_rings(H, rows, back=-.02):
    """Rings for a plate curved across the front: each row (y, half width, front z, edge z) becomes an arc from one
    edge to the other, closed behind at `back`."""
    rings = []
    for y, half, front, edge in rows:
        arc = [(-half, edge), (-half * .75, front - (front - edge) * .45), (-half * .4, front - (front - edge) * .12), (0, front),
               (half * .4, front - (front - edge) * .12), (half * .75, front - (front - edge) * .45), (half, edge)]
        rings.append([t(H + V(x, y, z)) for x, z in arc] + [t(H + V(half * .8, y, back)), t(H + V(-half * .8, y, back))])
    return rings


def guard_helmet(enemy, paint, lens='Lens'):
    """The guard's helmet, sculpted: a smooth rounded crown, a ridge across the brow, one narrow dark slit for the
    eyes, a long face plate under it that stands forward of the crown and narrows to a point on the chest, and the
    flared cowl at its foot that covers the shoulders. -> the Head joint"""
    H = enemy.joints['Head']
    P = lambda x, y, z: t(H + V(x, y, z))
    with part(enemy, 'Head', paint) as shape:
        shape.lathe(P(0, .0, -.03), P(0, .36, -.02), ((0, .148), (.25, .154), (.5, .15), (.7, .135), (.83, .11), (.93, .075), (1, .025)),
                    sides=14, squash=1.12)                                                                     # the crown
        shape.lathe(P(0, -.1, -.03), P(0, .04, -.03), ((0, .27), (.35, .21), (.7, .165), (1, .148)), sides=14, squash=.78)   # the cowl
        shape.hull(arc_rings(H, ((.262, .142, .18, .08), (.228, .15, .188, .085)), back=.0))                 # the ridge across the brow
        # The face plate: from just under the slit down to a point on the chest, standing forward of the crown.
        shape.hull(arc_rings(H, ((.18, .145, .19, .115), (.1, .125, .2, .13), (.0, .095, .2, .14), (-.1, .065, .19, .15),
                                 (-.2, .03, .18, .16), (-.27, .006, .17, .155)), back=.06))
    with part(enemy, 'Head', lens) as shape:
        shape.hull(arc_rings(H, ((.226, .14, .168, .1), (.18, .14, .168, .1)), back=.06))                  # the slit, set back
    with part(enemy, 'Head', packkit.GLOW) as shape:
        shape.box(P(0, .203, .174), (.2, .022, .008))                                                          # a lit line along the slit
    return H


def guard(group):
    """Heavy, four hits: the guard. The tallest and widest: a robe that falls straight to the floor and flares at
    the hem, a cape over the shoulders and down the back, long sleeves, the helmet with its face plate, and a pike."""
    enemy = group.enemy('Heavy', 'robot_4sh', scale=1.14)
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    P = 'Crimson'
    with part(enemy, 'Hips', P) as shape:                                                                    # the robe, to the floor
        shape.lathe((0, .03, .02), t(hips + V(0, .06, 0)), ((0, .4), (.12, .37), (.45, .3), (.8, .23), (1, .2)), sides=14, squash=.8)
        for x in (-.14, -.05, .05, .14):                                                                     # folds down its front
            shape.box((0, 0, 0), (.035, .9, .03), rot=euler(z=x * 40), at=(x * 1.25, .5, .24 + .03 - abs(x) * .3))
    with part(enemy, 'Spine', P) as shape:
        shape.lathe(t(hips + V(0, .04, 0)), t(chest + V(0, .02, 0)), ((0, .2), (1, .22)), sides=12, squash=.8)
    with part(enemy, 'Spine2', P) as shape:
        shape.lathe(t(chest - V(0, .04, 0)), t(neck + V(0, .0, 0)), ((0, .22), (.7, .24), (1, .18)), sides=12, squash=.8)
        for sign in (-1, 1):                                                                                 # the cape behind, to the floor
            shape.plate([t(V(sign * .04, float(neck[1]) - .05, -.2)), t(V(sign * .3, float(neck[1]) - .1, -.17)),
                         t(V(sign * .42, .05, -.34)), t(V(sign * .03, .05, -.4))], .03)
    with part(enemy, 'Spine1', P) as shape:                                                                  # the cape over both shoulders
        shape.dome(t(neck + V(0, -.07, -.03)), (.36, .13, .22), sides=14, bands=3, sweep=90)
        shape.lathe(t(neck + V(0, -.26, -.03)), t(neck + V(0, -.07, -.03)), ((0, .38), (1, .36)), sides=14, squash=.62)
    for side in ('Left', 'Right'):
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        with part(enemy, side + 'Arm', P) as shape:
            shape.tube(t(shoulder), t(elbow), .075, .08, sides=8)
        with part(enemy, side + 'ForeArm', P) as shape:
            shape.lathe(t(elbow), t(wrist), ((0, .08), (.7, .095), (1, .11)), sides=8)                       # the sleeve, wider at the cuff
        along = unit(wrist - elbow)
        with part(enemy, side + 'Hand', 'Glove') as shape:
            shape.tube(t(wrist), t(wrist + along * .1), .045, .036, sides=6)
            shape.box(t(wrist + along * .11), (.055, .055, .055))
        hip, knee, ankle = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot'))
        with part(enemy, side + 'Leg', P) as shape:                                                           # the legs, inside the robe
            shape.tube(t(knee), t(ankle), .08, .07, sides=6)
        with part(enemy, side + 'UpLeg', P) as shape:
            shape.tube(t(hip), t(knee), .09, .08, sides=6)
    boots(enemy, 'Glove', wide=.12, long=.28)
    guard_helmet(enemy, P)
    enemy.gun(pike())
    enemy.detach('Head', impulse=(0, 3.0, -1.2), spin=6, variance=.5, mass=1.6, name='Imperials_Guard_Helmet_Detach')
    enemy.detach('Spine1', impulse=(.6, 2.4, -1.4), spin=4, variance=.5, mass=1.4, name='Imperials_Guard_Mantle_Detach')
    enemy.mass_scale(1.8)
    return enemy


def trooper(group, detail='full'):
    """Normal, one hit: the trooper, slim white plates over a black body glove on an ordinary frame. Read by the
    sculpted helmet (dark brow band, teardrop lenses, frown, aerators), the shoulder bells and the dark joint gaps.

    `detail='crowd'`: the same trooper for the background battle (saga_crowd), which paints only `White` and `Lens`
    (black): the helmet keeps its shape, the small parts and the lit ones go, the body glove is drawn in `Lens` and
    the eyes in `White` inside their black rims."""
    enemy = group.enemy('Normal', 'robot_1sh', scale=1.0)
    if detail == 'crowd':
        trooper_body(enemy, 'White', glove='Lens', detail=False)
        trooper_helmet(enemy, 'White', eyes='White', glove='Lens', detail=False)
        return enemy
    trooper_body(enemy, 'White')
    trooper_helmet(enemy, 'White')
    enemy.gun(e11())
    enemy.detach('Head', impulse=(0, 3.4, -1.6), spin=7, variance=.5, mass=1.0, name='Imperials_Trooper_Helmet_Detach')
    return enemy


def scout_body(enemy, paint, glove='Glove', lean=0.0):
    """The scout's light armour over a black jumpsuit: a rounded breastplate, big round shoulder bells, a back plate
    with the boxed pack low on it, a belt with pouches hanging on both hips, forearm guards with a control box on the
    left, big knee plates, tall black boots and the hold-out pistol's holster on the right boot. -> the chest joint"""
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    cx = lambda x, y, z: t(V(x, y, z + lean * max(0.0, (y - float(hips[1])) / .5)))
    yc, yh = float(chest[1]), float(hips[1])
    with part(enemy, 'Spine2', glove) as shape:                                                            # the jumpsuit
        shape.lathe(cx(0, yc - .14, -.01), cx(0, float(neck[1]) + .01, -.01), ((0, .14), (.6, .17), (1, .1)), sides=8, squash=.68)
    with part(enemy, 'Spine', glove) as shape:
        shape.lathe(cx(0, yh - .03, 0), cx(0, yc - .12, -.005), ((0, .14), (1, .14)), sides=8, squash=.72)
    with part(enemy, 'Spine2', paint) as shape:
        # The breastplate: one rounded plate, broad at the top, its lower edge curving to a blunt point.
        rows = ((yc + .14, .12, .07), (yc + .11, .17, .12), (yc + .03, .17, .14), (yc - .06, .13, .135), (yc - .12, .05, .12))
        shape.hull([[cx(s * w * f, y, z * (1 - .25 * f * f)) for f in (1, .5, 0, -.5, -1) for s in (1,)] + [cx(-w, y, .0), cx(w, y, .0)]
                    for y, w, z in rows])
        shape.hull([[cx(x, y, z) for x, y in ((-.16, yc + .13), (.16, yc + .13), (.15, yc - .08), (-.15, yc - .08))] for z in (-.03, -.12)])   # back plate
        shape.box(cx(0, yc - .12, -.18), (.3, .3, .14), taper=(.95, .92))                                    # the pack, low on the back
        shape.lathe(cx(-.07, yc - .1, -.25), cx(-.07, yc - .1, -.265), ((0, .045), (1, .038)), sides=8)     # its round speaker
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        shape.box(cx(.06, yc - .14, -.252), (.06, .06, .012))                                               # its square light
    with part(enemy, 'Hips', paint) as shape:
        shape.lathe(cx(0, yh - .06, 0), cx(0, yh + .0, 0), ((0, .165), (1, .16)), sides=12, squash=.75)       # the belt
        for s in (-1, 1):
            shape.box(cx(s * .17, yh - .14, .03), (.07, .14, .13), taper=(.9, .9))                              # the pouches on the hips
            shape.box(cx(s * .07, yh - .03, .125), (.06, .05, .03))
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        hip, knee, ankle = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot'))
        with part(enemy, side + 'Arm', glove) as shape:
            shape.tube(t(shoulder), t(elbow), .052, .045, sides=7)
        with part(enemy, side + 'Arm', paint) as shape:
            bell(shape, shoulder, elbow, length=.15, radius=.1, lift=.045, inset=.04)
        with part(enemy, side + 'ForeArm', glove) as shape:
            shape.tube(t(elbow), t(wrist), .045, .038, sides=7)
        with part(enemy, side + 'ForeArm', paint) as shape:                                              # forearm guards
            shape.lathe(t(elbow + (wrist - elbow) * .3), t(elbow + (wrist - elbow) * .92), ((0, .05), (1, .047)), sides=8, squash=.9)
        if side == 'Left':
            mid = elbow + (wrist - elbow) * .6
            with part(enemy, 'LeftForeArm', paint) as shape:
                shape.box(t(mid + V(0, .03, .04)), (.08, .03, .06))                                         # the control box
            with part(enemy, 'LeftForeArm', packkit.GLOW) as shape:
                shape.box(t(mid + V(0, .047, .045)), (.05, .006, .035))
        hand = wrist + unit(wrist - elbow) * .1
        with part(enemy, side + 'Hand', glove) as shape:
            shape.tube(t(wrist), t(hand), .038, .032, sides=6)
            shape.box(t(hand), (.055, .055, .055))
        with part(enemy, side + 'UpLeg', glove) as shape:                                                # loose trousers
            shape.lathe(t(hip), t(knee), ((0, .09), (.45, .095), (1, .068)), sides=8)
        with part(enemy, side + 'Leg', glove) as shape:
            shape.tube(t(knee), t(ankle + V(0, .2, 0)), .06, .055, sides=7)
        with part(enemy, side + 'Leg', paint) as shape:                                                  # the big knee plates
            shape.hull([[t(knee + V(x, y, z)) for x, y in ((-.07, .09), (.07, .09), (.065, -.1), (-.065, -.1))] for z in (.04, .1)])
            shape.box(t(knee + V(0, .0, .11)), (.09, .05, .02))
        with part(enemy, side + 'Leg', glove) as shape:                                                  # tall black boots
            shape.lathe(t(ankle + V(0, -.02, -.01)), t(ankle + V(0, .3, .0)), ((0, .068), (.8, .066), (1, .072)), sides=8)
            if side == 'Right':
                shape.box(t(ankle + V(sign * .075, .2, .02)), (.035, .16, .07))                             # the pistol's holster
        x, y0, z = (float(v) for v in ankle)
        with part(enemy, side + 'Foot', glove) as shape:
            shape.hull([[t(V(x + dx, yy, z + dz)) for dx, dz in ((-.058, -.07), (.058, -.07), (.058, .1), (.045, .16), (-.045, .16), (-.058, .1))]
                        for yy in (0.0, .07)])
    return chest


# ---------------------------------------------------------------- the pilot (Tough)
# From photographs of the Episode IV costume (the exhibited original and fans' copies of it): an all-black flight suit
# under a black flak vest, the black helmet deeper than a trooper's with a raised ridge from brow to nape and the
# Imperial crest on its sides, a face mask with big angular lenses and a breather at the chin, two thick ribbed hoses
# that loop out from the breather to the corners of the chest box, the box's panel of white and blue squares, three
# rocker switches and a red button, a belt with a broad silver buckle, gauntlets with stiff flared cuffs to mid
# forearm, loose trousers with thigh pockets bloused into tall riding boots.
PANEL_BLUE, PANEL_RED, SMOKE = 'PanelBlue', 'PanelRed', 'Smoke'


def bezier(points, count):
    """`count` + 1 points along a cubic Bezier through the four `points`."""
    p0, p1, p2, p3 = (np.asarray(p, float) for p in points)
    return [p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + p3 * u ** 3
            for u in (k / count for k in range(count + 1))]


def hose(shape, points, radius, count=7, ribs=True):
    """A ribbed hose along a cubic Bezier: a tube per span and a thicker ring at every joint."""
    path = bezier(points, count)
    for a, b in zip(path, path[1:]):
        shape.tube(t(a), t(b), radius, sides=6)
        if ribs:
            along = unit(b - a) * .012
            mid = (a + b) / 2
            shape.tube(t(mid - along), t(mid + along), radius * 1.3, sides=6)


def pilot_helmet(enemy, paint, lens=SMOKE):
    """The pilot's helmet, sculpted: a deep black dome reaching well behind the head, a raised ridge over it from the
    brow to the nape, round bosses over the ears, the face mask under the brow with two big angular lenses slanting
    down to the nose, and the breather standing out at the chin where the hoses start. -> the Head joint"""
    H = enemy.joints['Head']
    P = lambda x, y, z: t(H + V(x, y, z))
    with part(enemy, 'Head', paint) as shape:
        shape.lathe(P(0, -.07, -.065), P(0, .285, -.055),
                    ((0, .168), (.15, .176), (.4, .175), (.6, .167), (.75, .15), (.87, .117), (.95, .075), (1, .02)),
                    sides=12, squash=1.22)                                                                      # the dome
        # The ridge: a fin standing on the crown from the brow to the nape.
        crown = [(z, .285 - .315 * ((z + .055) / .215) ** 2) for z in (.15, .1, .04, -.03, -.1, -.17, -.23)]
        fin = [(z, y + .032) for z, y in crown] + [(z, y - .02) for z, y in reversed(crown)]
        shape.profile(fin, -.016, .016, axis='x', at=P(0, 0, 0))
        # The face mask, forward of the dome: brow, lens surround, cheeks and chin.
        shape.hull(face_rings(H, ((.13, .15, .16, .11), (.07, .155, .165, .115), (.0, .148, .182, .12), (-.06, .128, .196, .12),
                                  (-.11, .1, .2, .11), (-.14, .075, .19, .09))))
        shape.box(P(0, .128, .158), (.25, .03, .05), taper=(.92, .8))                                           # the brow
        shape.hull([[P(x, -.135, z) for x, z in ((-.06, .12), (.06, .12), (.045, .245), (-.045, .245))],
                    [P(x, -.07, z) for x, z in ((-.045, .13), (.045, .13), (.03, .225), (-.03, .225))]])            # the breather
        for s in (-1, 1):
            shape.lathe(P(s * .17, .07, -.07), P(s * .2, .07, -.07), ((0, .06), (1, .045)), sides=8)            # ear boss
    with part(enemy, 'Head', lens) as shape:
        for s in (-1, 1):
            # The lenses: big, angular, wider at the temple and slanting down to the nose.
            outline = ((.022, .112), (.128, .118), (.138, .084), (.112, .03), (.06, .02), (.024, .06))
            shape.profile([(s * x, y) for x, y in outline], 0, .016, axis='z', rot=euler(x=14), at=P(0, 0, .15))
        for k in range(4):
            shape.box(P(-.024 + k * .016, -.1, .238), (.008, .045, .01))                                        # the breather's grille
    return H


def pilot_body(enemy, paint, glove='Glove', buckle='Steel'):
    """The pilot's black kit: flight suit, flak vest, chest box with its lit panel, the two hoses up to the helmet,
    a belt with the silver buckle, flared gauntlets, thigh pockets and tall boots."""
    J = enemy.joints
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    cx = lambda x, y, z: t(V(x, y, z))
    yc, yh = float(chest[1]), float(hips[1])
    yb = yc - .06                                                                       # the middle of the chest box
    with part(enemy, 'Spine2', paint) as shape:
        shape.lathe(cx(0, yc - .15, -.01), cx(0, float(neck[1]) + .0, -.015), ((0, .16), (.6, .19), (1, .12)), sides=10, squash=.7)   # the suit
        # The flak vest: a hard shell over chest and back, broad at the shoulders.
        vest = ((-.2, .0), (-.17, .11), (-.08, .15), (.08, .15), (.17, .11), (.2, .0), (.17, -.13), (.08, -.16), (-.08, -.16), (-.17, -.13))
        shape.hull([[cx(x, y, z) for x, z in vest] for y in (yc - .13, yc + .12)])
        shape.box(cx(0, yc + .14, -.01), (.24, .05, .22), taper=(.75, .8))                                      # its collar
        # The chest box, standing proud of the vest.
        shape.box(cx(0, yb, .2), (.3, .17, .1), taper=(1, .95))
        shape.box(cx(0, yb - .1, .17), (.2, .05, .06))                                                             # its lower lip
        # The hoses: from the breather out round past the box and into its top corners.
        for s in (-1, 1):
            hose(shape, (head + V(s * .05, -.115, .215), head + V(s * .24, -.13, .29), V(s * .34, yb - .14, .29), V(s * .15, yb + .05, .25)), .026)
    # The panel: on the left a frame of four squares, the top two white and the lower two blue; on the right three
    # rocker switches under a small red and a white button.
    with part(enemy, 'Spine2', EYES) as shape:
        for x in (-.1, -.048):
            shape.box(cx(x, yb + .03, .254), (.046, .046, .01))
        shape.box(cx(.06, yb + .062, .254), (.022, .022, .01))
    with part(enemy, 'Spine2', PANEL_BLUE) as shape:
        for x in (-.1, -.048):
            shape.box(cx(x, yb - .022, .254), (.046, .046, .01))
    with part(enemy, 'Spine2', PANEL_RED) as shape:
        shape.box(cx(.1, yb + .062, .254), (.022, .022, .01))
    # The hit counter: two big red lamps under the chest box, well apart, clear of the hoses, each in a black rim: the one thing on the
    # figure that says "twice" at a glance, in a colour no other kind carries lit (the trooper's eyes are white, the
    # level's glow gold, white or yellow). Added in 2.3.0 after the headset: the pilot was shot once and left.
    with part(enemy, 'Spine2', glove) as shape:                                          # the rims (8 materials at most)
        for s in (-1, 1):
            shape.box(cx(s * .085, yc - .225, .15), (.13, .12, .06))
    with part(enemy, 'Spine2', PANEL_RED) as shape:
        for s in (-1, 1):
            shape.box(cx(s * .085, yc - .225, .182), (.095, .085, .02))
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        for x in (.04, .078, .116):
            shape.box(cx(x, yb + .0, .254), (.03, .07, .01))
    with part(enemy, 'Spine', paint) as shape:
        shape.lathe(cx(0, yh - .03, 0), cx(0, yc - .12, -.005), ((0, .15), (1, .155)), sides=8, squash=.74)
    with part(enemy, 'Hips', paint) as shape:
        shape.lathe(cx(0, yh - .07, 0), cx(0, yh + .0, 0), ((0, .168), (1, .163)), sides=10, squash=.76)           # the belt
    with part(enemy, 'Hips', buckle) as shape:
        shape.box(cx(0, yh - .035, .135), (.11, .065, .02))                                                       # the buckle
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        hip, knee, ankle = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot'))
        with part(enemy, side + 'Arm', paint) as shape:                                                          # loose sleeves
            shape.lathe(t(shoulder), t(elbow), ((0, .075), (.5, .068), (1, .058)), sides=7)
        with part(enemy, side + 'ForeArm', paint) as shape:
            shape.tube(t(elbow), t(elbow + (wrist - elbow) * .45), .055, .05, sides=7)
        with part(enemy, side + 'ForeArm', glove) as shape:                                                     # the gauntlet's flared cuff
            shape.lathe(t(elbow + (wrist - elbow) * .3), t(wrist), ((0, .085), (.35, .07), (.6, .048), (1, .042)), sides=8)
        hand = wrist + unit(wrist - elbow) * .1
        with part(enemy, side + 'Hand', glove) as shape:
            shape.tube(t(wrist), t(hand), .04, .034, sides=6)
            shape.box(t(hand), (.058, .058, .058))
        with part(enemy, side + 'UpLeg', paint) as shape:                                                       # baggy trousers
            shape.lathe(t(hip), t(knee), ((0, .1), (.45, .1), (1, .072)), sides=8)
            shape.box(t(hip + (knee - hip) * .55 + V(sign * .085, 0, .02)), (.04, .14, .12))                      # the thigh pocket
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(knee), t(ankle + V(0, .32, 0)), .07, .066, sides=7)
        with part(enemy, side + 'Leg', glove) as shape:                                                        # tall riding boots
            shape.lathe(t(ankle + V(0, -.02, -.01)), t(ankle + V(0, .36, .0)), ((0, .068), (.6, .07), (.9, .078), (1, .082)), sides=8)
        x, y0, z = (float(v) for v in ankle)
        with part(enemy, side + 'Foot', glove) as shape:
            shape.hull([[t(V(x + dx, yy, z + dz)) for dx, dz in ((-.058, -.07), (.058, -.07), (.058, .1), (.045, .16), (-.045, .16), (-.058, .1))]
                        for yy in (0.0, .07)])


PILOT_SCALE = 1.14     # 2.33 m: 14% over its first size, 22% over the trooper, still under the guard (2.40 m)


def pilot(group):
    """Tough, two hits: the pilot. All black where the trooper is white; the deep ridged dome of a helmet; the two
    hoses looping out from the chin to the chest box; no lit eyes, the light is on the chest: the panel's white and
    blue squares, and above it two big red lamps that count the hits. On the taller base at PILOT_SCALE, so it
    stands a head and more over the trooper."""
    enemy = group.enemy('Tough', 'robot_2sh', scale=PILOT_SCALE)
    pilot_body(enemy, 'Night')
    pilot_helmet(enemy, 'Night')
    enemy.gun(hold_out())
    enemy.detach('Head', impulse=(0, 3.2, -1.4), spin=7, variance=.5, mass=1.2, name='Imperials_Pilot_Helmet_Detach')
    return enemy


def blast_shield():
    """-> (body, glove) of the trooper's blast shield, in the frame of the stock one (centred on its own origin, facing
    along z): a tall hexagon, pointed top and bottom, a raised rim, a slot to see through near the top, a grip."""
    body = Shape()
    outline = [(0, .72), (.38, .44), (.38, -.44), (0, -.72), (-.38, -.44), (-.38, .44)]
    body.profile(outline, -.025, .025, axis='z')
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        body.tube((ax, ay, .03), (bx, by, .03), .03, sides=4)
    body.box((0, -.15, .034), (.06, .8, .02))
    body.box((0, 0, -.06), (.14, .22, .07))
    slot = Shape()
    slot.box((0, .3, .034), (.4, .07, .02))
    slot.box((0, -.52, .034), (.12, .04, .02))
    return body, slot


def snow_helmet(enemy, paint, lens='Lens'):
    """The snow trooper's helmet, sculpted: a round bowl with a broad brim flaring out all round it like a sou'wester,
    a short face plate set back under the brim's front with two dark lenses angled down to the middle and a small
    ribbed vent, and the cloth cowl that hangs from the face plate over the throat and onto the chest.
    -> the Head joint"""
    H = enemy.joints['Head']
    P = lambda x, y, z: t(H + V(x, y, z))
    with part(enemy, 'Head', paint) as shape:
        shape.lathe(P(0, .05, -.03), P(0, .258, -.025), ((0, .154), (.3, .151), (.55, .138), (.76, .108), (.91, .066), (1, .02)),
                    sides=14, squash=1.05)                                                                    # the bowl
        # The brim: flaring out round the sides and back, cut away in front where the face plate is.
        ring = lambda y, r, a: H + V(sin(radians(a)) * r, y, -.04 + cos(radians(a)) * r)
        for a0 in range(40, 320, 20):
            a1 = a0 + 20
            shape.plate([t(ring(.075, .148, a0)), t(ring(.075, .148, a1)), t(ring(-.035, .222, a1)), t(ring(-.035, .222, a0))], .016)
        # The face plate under the brim: brow, lens surround, a short nose and the vent.
        shape.hull(face_rings(H, ((.065, .12, .15, .11), (.02, .118, .14, .108), (-.03, .1, .158, .1), (-.07, .075, .155, .085))))
        shape.hull([[P(x, y, z) for x, y in ((-.018, .045), (.018, .045), (.014, -.03), (-.014, -.03))] for z in (.12, .175)])   # the nose
        for s in (-1, 1):
            shape.box((0, 0, 0), (.06, .022, .03), rot=euler(z=s * 22), at=P(s * .055, -.012, .16))           # the cheek ridges under the lenses
        # The cowl: cloth from the face plate down over the throat to the chest.
        shape.hull([[P(x, -.06, z) for x, z in ((-.11, .02), (-.1, .12), (-.05, .15), (.05, .15), (.1, .12), (.11, .02))],
                    [P(x, -.22, z) for x, z in ((-.13, -.0), (-.12, .12), (-.06, .165), (.06, .165), (.12, .12), (.13, -.0))]])
        shape.lathe(P(0, -.24, -.03), P(0, -.02, -.03), ((0, .15), (1, .12)), sides=10, squash=.9)
    with part(enemy, 'Head', lens) as shape:
        for s in (-1, 1):
            lens_outline = ((.02, .052), (.1, .058), (.106, .036), (.075, .018), (.04, .012), (.022, .03))
            shape.profile([(s * x, y) for x, y in lens_outline], 0, .016, axis='z', rot=euler(x=10), at=P(0, 0, .128))   # the lenses
            with part(enemy, 'Head', EYES) as lit:                                                          # lit white inside a dark rim
                lit.profile([(s * x, y) for x, y in inset(lens_outline)], .016, .022, axis='z', rot=euler(x=10), at=P(0, 0, .128))
        for k in range(4):
            shape.box(P(-.024 + k * .016, -.045, .158), (.008, .03, .01))                                     # the vent's slots
    return H


def snow_body(enemy, paint, glow=packkit.GLOW):
    """The snow trooper's kit: chest and back plates, a chest box with its row of lights, one pauldron on the left
    shoulder, a big pack on the back, a belt, a cloth skirt that hangs to the shins from the hips round the sides and
    back and is open in front, knee plates, gauntlets, white gloves and wrapped boots."""
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    cx = lambda x, y, z: t(V(x, y, z))
    yc, yh = float(chest[1]), float(hips[1])
    with part(enemy, 'Spine2', paint) as shape:
        shape.lathe(cx(0, yc - .14, -.01), cx(0, float(neck[1]) + .0, -.01), ((0, .15), (.6, .18), (1, .12)), sides=10, squash=.72)
        for s in (-1, 1):
            pec = ((.0, yc + .1, .14), (.1, yc + .11, .13), (.17, yc + .07, .09), (.16, yc - .03, .11), (.0, yc - .04, .15))
            shape.hull([[cx(s * x, y, z) for x, y, z in pec], [cx(s * x, y, 0) for x, y, _ in pec]])
        shape.box(cx(0, yc + .0, -.25), (.34, .4, .16), taper=(.95, .92))                                    # the pack
        shape.box(cx(0, yc + .21, -.25), (.3, .03, .13))                                                     # its lid
        for s in (-1, 1):
            shape.box(cx(s * .17, yc - .06, -.25), (.03, .22, .12))                                           # its side frames
    with part(enemy, 'Spine', paint) as shape:
        shape.lathe(cx(0, yh - .02, 0), cx(0, yc - .12, -.005), ((0, .14), (1, .15)), sides=10, squash=.75)
        shape.box(cx(0, (yh + yc) / 2 + .0, .14), (.26, .16, .08), taper=(1, .9))                            # the chest box
    with part(enemy, 'Spine', glow) as shape:
        for k in range(3):
            shape.box(cx(.075, (yh + yc) / 2 + .04 - k * .03, .182), (.03, .018, .008))                      # its lights
    with part(enemy, 'Hips', paint) as shape:
        shape.lathe(cx(0, yh - .06, 0), cx(0, yh + .01, 0), ((0, .17), (1, .165)), sides=12, squash=.78)      # the belt
        # The skirt: panels from the belt to the shins, round the sides and back, open in front.
        for a0, a1 in ((40, 95), (95, 150), (150, 210), (210, 265), (265, 320)):
            ring = lambda y, r, a: (sin(radians(a)) * r, y, cos(radians(a)) * r * .8)
            top = [ring(yh - .05, .175, a0), ring(yh - .05, .175, a1)]
            low = [ring(.36, .29, a1), ring(.36, .29, a0)]
            shape.plate([cx(*p) for p in top + low], .025)
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        hip, knee, ankle = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot'))
        with part(enemy, side + 'Arm', paint) as shape:
            shape.tube(t(shoulder), t(elbow), .06, .052, sides=7)
            if side == 'Left':                                                                           # the one pauldron
                bell(shape, shoulder, elbow, length=.16, radius=.115, lift=.06, inset=.06)
        with part(enemy, side + 'ForeArm', paint) as shape:
            shape.tube(t(elbow), t(wrist), .05, .044, sides=7)
            shape.lathe(t(elbow + (wrist - elbow) * .35), t(elbow + (wrist - elbow) * .95), ((0, .058), (1, .054)), sides=8)
        hand = wrist + unit(wrist - elbow) * .1
        with part(enemy, side + 'Hand', paint) as shape:
            shape.tube(t(wrist), t(hand), .04, .034, sides=6)
            shape.box(t(hand), (.058, .058, .058))
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.lathe(t(hip), t(knee), ((0, .085), (.5, .088), (1, .066)), sides=8)
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(knee), t(ankle), .062, .058, sides=7)
            shape.hull([[t(knee + V(x, y, z)) for x, y in ((-.06, .08), (.06, .08), (.055, -.09), (-.055, -.09))] for z in (.04, .1)])   # knee plate
            shape.lathe(t(ankle + V(0, -.02, -.01)), t(ankle + V(0, .2, 0)), ((0, .07), (.5, .074), (1, .068)), sides=8)   # wrapped boot
        x, y0, z = (float(v) for v in ankle)
        with part(enemy, side + 'Foot', paint) as shape:
            shape.hull([[t(V(x + dx, yy, z + dz)) for dx, dz in ((-.06, -.07), (.06, -.07), (.06, .1), (.045, .16), (-.045, .16), (-.06, .1))]
                        for yy in (0.0, .07)])


def shield_trooper(group):
    """Shield: the snow trooper, of the ice world, a little taller than the trooper (the prefab at 1.05): the brimmed
    bowl of a helmet over a cloth cowl, the big pack, one pauldron, the skirt; behind the hexagon blast shield."""
    enemy = group.enemy('Shield', 'robot_shield', scale=1.05)
    snow_body(enemy, 'Snow')
    snow_helmet(enemy, 'Snow')
    enemy.shield(*blast_shield())
    enemy.static_materials(body='Night', shield_glow='Visor')
    enemy.gun(e11())
    return enemy


def speeder(enemy, paint):
    """The mount, where the stock set has a horse: a speeder bike, rigid on the horse's steadiest bone.

    In the space of the stock mount: ground at y 0, forward +z; the rider sits at about (0, 1.72, .66) with feet at
    (+-.31, .73, .55). As the film's bike: a long slim body that tapers to a nose, the rounded engine housing at the
    back with a pair of flaps either side, a saddle and a steering column with handlebars, foot pedals, and two long
    thin rods reaching far out in front, each ending in a flat upright steering vane. A lit drive at the tail."""
    bone = 'Spine2'
    hull = Shape()
    hull.hull([[(-w, y0, z), (w, y0, z), (w * 1.05, (y0 + y1) / 2, z), (w * .75, y1, z), (-w * .75, y1, z), (-w * 1.05, (y0 + y1) / 2, z)]
               for z, w, y0, y1 in ((-.55, .2, .88, 1.32), (-.1, .19, .9, 1.34), (.45, .17, .93, 1.36), (1.0, .15, .97, 1.3),
                                    (1.45, .1, 1.02, 1.22), (1.75, .04, 1.08, 1.16))])                         # the body, to its nose
    hull.lathe((0, 1.1, -1.45), (0, 1.1, -.45), ((0, .14), (.12, .27), (.45, .31), (.8, .29), (1, .2)), sides=10, squash=1.25)   # the engine
    for sign in (-1, 1):
        hull.box((sign * .3, 1.1, -1.32), (.03, .46, .34))                                                     # the flaps at the back
        hull.box((sign * .22, .98, -.95), (.06, .14, .5))                                                       # exhaust vents
        hull.tube((sign * .09, 1.12, 1.2), (sign * .2, 1.06, 2.85), .022, sides=5)                              # a steering rod
        hull.box((sign * .21, 1.06, 2.82), (.03, .52, .42), taper=(1, .7))                                     # its vane
        hull.box((sign * .29, .74, .58), (.1, .04, .2))                                                         # a foot pedal
        hull.box((sign * .2, .82, .5), (.12, .06, .06))                                                         # its arm
    hull.box((0, 1.42, .55), (.2, .1, .45), taper=(.85, .9))                                                    # the saddle
    hull.tube((0, 1.3, 1.0), (0, 1.62, .9), .03, sides=6)                                                       # the steering column
    hull.tube((-.24, 1.62, .9), (.24, 1.62, .9), .025, sides=6)                                                 # the handlebars
    hull.box((0, .82, .2), (.14, .12, .6))                                                                      # the repulsor under the body
    enemy.mount_part(bone, paint, hull)
    lit = Shape()
    lit.lathe((0, 1.1, -1.475), (0, 1.1, -1.455), ((0, .1), (1, .1)), sides=10, squash=1.25)                  # the drive
    for sign in (-1, 1):
        lit.box((sign * .2, 1.12, .3), (.012, .04, .9))                                                        # stripes along the body
    enemy.mount_part(bone, packkit.GLOW, lit)


def rider(group):
    """Mounted: a scout on a speeder bike, bent forward over it."""
    enemy = group.enemy('Mounted', 'robot_mounted', scale=1.1)
    scout_body(enemy, 'White', lean=.1)
    scout_helmet(enemy, 'White')
    speeder(enemy, 'Steel')
    enemy.gun(hold_out())
    enemy.detach('Head', impulse=(0, 3.2, -1.4), spin=7, variance=.5, mass=1.0, name='Imperials_Rider_Helmet_Detach')
    return enemy


def probe(group):
    """FlyingBomb: a probe droid. The stock skull is 0.16 m wide and 0.25 tall and is drawn at twice that. As the
    film's droid: a flattened round head ringed with big round lenses standing out of it, a thin aerial on top, a
    short neck, a wider squat drum of a body with ribbed sides and a flange round its top, and five thin jointed arms
    hanging under it. One lens is lit."""
    enemy = group.enemy('FlyingBomb', 'flying_skull')
    cx, cy, cz = 0, .07, .02
    shell = Shape()
    shell.dome((cx, cy + .075, cz), (.085, .05, .085), sides=12, bands=4, sweep=180)                               # the head
    shell.tube((cx, cy + .03, cz), (cx, cy + .045, cz), .045, sides=8)                                             # the neck
    shell.lathe((cx, cy - .07, cz), (cx, cy + .03, cz), ((0, .07), (.2, .1), (.75, .105), (.8, .115), (1, .1)), sides=12)   # the body
    for k in range(10):                                                                                           # its ribs
        a = radians(k * 36 + 18)
        shell.box((0, 0, 0), (.02, .06, .012), rot=euler(y=k * 36 + 18), at=(cx + .104 * sin(a), cy - .025, cz + .104 * cos(a)))
    shell.tube((cx + .03, cy + .12, cz - .02), (cx + .045, cy + .25, cz - .035), .005, .003, sides=4)              # the aerial
    shell.tube((cx - .04, cy + .11, cz - .03), (cx - .05, cy + .17, cz - .04), .004, .003, sides=4)
    eyes = Shape()
    for angle, radius in ((-40, .026), (40, .026), (-100, .02), (100, .02), (160, .018), (-160, .018), (0, .014)):
        a = radians(angle)
        out = np.array((sin(a), 0, cos(a)))
        root = np.array((cx, cy + .075, cz)) + out * .07
        shell.tube(t(root), t(root + out * .03), radius + .006, sides=8)                                            # a lens's housing
        if angle:
            eyes.tube(t(root + out * .03), t(root + out * .036), radius, sides=8)                                   # and the lens
    for k in range(5):                                                                                            # the arms, hanging
        a = radians(k * 72 + 36)
        root = np.array((cx + .055 * sin(a), cy - .07, cz + .055 * cos(a)))
        elbow = root + np.array((.035 * sin(a), -.11, .035 * cos(a)))
        hand = elbow + np.array((-.01 * sin(a), -.13, -.01 * cos(a) + .02))
        shell.tube(t(root), t(elbow), .008, sides=4)
        shell.box(t(elbow), (.018, .018, .018))
        shell.tube(t(elbow), t(hand), .006, .004, sides=4)
        shell.box(t(hand + np.array((0, -.008, 0))), (.016, .016, .01))
    enemy.part('Head', 'Night', shell)
    enemy.part('Head', 'Lens', eyes)
    light = Shape()
    light.tube((cx, cy + .075, cz + .1), (cx, cy + .075, cz + .108), .02, sides=8)                               # the lit lens, in front
    enemy.part('Head', packkit.GLOW, light)
    return enemy


def flash():
    """The muzzle flash, about one unit across: a hot ball with a star of four spikes."""
    shape = Shape()
    shape.dome((0, 0, .05), (.26, .26, .34), sides=8, bands=3, sweep=180)
    for turn in (0, 90, 180, 270):
        x, y = .55 * cos(turn * pi / 180), .55 * sin(turn * pi / 180)
        shape.tube((0, 0, .0), (x, y, .05), .09, .02, sides=4)
    return shape


def enemy_pack():
    pack = packkit.EnemyPack(PACK_ID, SET, version='2.3.0', author='Gunkata', license='MIT',
                             description='An empire\'s soldiers, sculpted from the films\' costumes and told apart by outline: a white '
                                         'armoured trooper with the domed, frowning helmet and shoulder bells (one hit), a taller fighter '
                                         'pilot in black with breather hoses and a lit chest box (two), a tall crimson guard in a '
                                         'floor-length robe and cape with a pointed face plate and a pike (four), a snow trooper with a '
                                         'brimmed helmet, cowl and skirt behind a blast shield, a scout on a speeder bike and a floating '
                                         'probe droid. They fire red bolts.')
    group = pack.enemy_set(SET, based_on='Robots')
    pack.prop_material('paint', 'RobeBrown', (.22, .13, .06))        # the desert scavengers' robes (scenery)
    pack.prop_material('paint', 'RustBrown', (.36, .17, .07))        # the ore-crawler's rusted hull (scenery)
    # The desert's colours (scenery), saturated so that the place reads yellow-orange in the headset, not white.
    pack.prop_material('paint', 'DesertSand', (.80, .55, .26))       # open sand and dunes: deep ochre
    pack.prop_material('paint', 'PackedSand', (.64, .42, .20))       # the hard-packed track down the lane
    pack.prop_material('paint', 'Sandstone', (.80, .62, .42))        # domes, walls and rocks: warm tan plaster
    pack.prop_material('flat', 'SunPale', (1.0, .86, .52))           # the smaller of the two suns
    pack.prop_material('flat', 'SkyBlue', (.48, .66, .88))           # the high sky over the desert
    pack.prop_material('flat', 'SkyHaze', (.70, .78, .84))           # its lower band, toward the warm haze
    # The battle station's end (scenery): light added to the sky behind it, so the fireball and its ring glow over
    # whatever they cross and do not grey out in the fog.
    pack.prop_material('additive', 'BlastGlow', (1.0, .62, .30))     # the fireball round the white core
    pack.prop_material('additive', 'RingFire', (1.0, .74, .40))      # the flat ring of fire that sweeps past
    pack.prop_material('additive', 'CoreWhite', (1.0, .97, .90))     # the white-hot core and the pin-prick before it
    # One paint over the whole body of each kind, far apart in hue; the glows are what contrasts.
    group.body('White', (.86, .87, .84), edge=(1.0, 1.0, 1.0))
    group.body('Crimson', (.62, .03, .03))
    group.body('Snow', (.62, .66, .72), edge=(.9, .94, 1.0))
    group.body('Night', (.03, .03, .035), edge=(.7, .72, .8))
    group.body('Steel', (.42, .44, .47))
    group.body('Glove', (.02, .02, .025), edge=(.3, .3, .35))
    group.glow('Lens', (.0, .0, .0))
    group.glow(EYES, (1.0, 1.0, 1.0))
    group.glow('Visor', (.2, 1.0, .35))
    group.glow(SMOKE, (.16, .18, .22))
    group.glow(PANEL_BLUE, (.1, .45, 1.0))
    group.glow(PANEL_RED, (1.0, .08, .05))
    trooper(group)
    pilot(group)
    guard(group)
    shield_trooper(group)
    rider(group)
    probe(group)
    # Red bolts: a Robots-based set can tint its bolt and make it fatter or thinner. A little fatter than stock, so
    # that a red bolt reads against the desert's orange and the forest's green.
    group.shots(projectile={'kind': 'radial', 'scale': 1.4}, cheap={'kind': 'radial', 'scale': 1.4},
                flash=flash(), gradient=[[1, 1, 1], [1, .45, .3], [1, .05, .02]],
                tint={'base': [1.0, .12, .06], 'tint': [1.0, .18, .1], 'frame': [.85, .04, .02],
                      'fresnel': [1.0, .7, .6], 'emission': [1.0, .15, .08]})
    return pack
