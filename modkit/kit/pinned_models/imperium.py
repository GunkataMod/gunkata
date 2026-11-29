# PINNED COPY of gunkata/imperium.py for reproducible patches: the mod kit's meshes, and so the sha256 of every
# patched game file, are generated from this file. Do not edit it for level work. Update it deliberately and
# re-record the hashes in modkit/known_builds.json (steps in __init__.py beside this file).
"""Low-polygon Imperial war machines and warriors for the Scrap Basilica siege.

Every model faces -z (toward the approaching player) with its feet or landing
gear on y=0. Proportions follow the published silhouettes: power-armoured
infantry about 2.3 m tall, a gunship 26.6 m long with a 26.65 m span, and a
scout walker roughly 15 m to the top of its carapace.
"""
from math import cos, pi, sin

from .modelkit import (BODY, FLAT_GOLD, GLOW, INVERT, PAINT_BLACK, PAINT_BLUE, PAINT_BONE, PAINT_GOLD,
                       PAINT_GUNMETAL, PAINT_RED, Node, Shape, euler)


# --------------------------------------------------------------------------
# Livery
# --------------------------------------------------------------------------
def palette(modkit=False, armour=PAINT_BLUE):
    """The material for each part of a model.

    A stock game has one prop material and two glows, so everything solid is BODY and trim is
    GLOW. The patched (mod kit) game adds paints: armour in the chapter or legion colour over a
    gunmetal frame, bone details, gold trim. Lenses, engines and fire stay glow in both.
    """
    if not modkit:
        return {'armour': BODY, 'frame': BODY, 'bone': BODY, 'gun': BODY, 'trim': GLOW, 'icon': GLOW, 'stripe': GLOW}
    return {'armour': armour, 'frame': PAINT_GUNMETAL, 'bone': PAINT_BONE, 'trim': PAINT_GOLD, 'icon': FLAT_GOLD,
            'gun': PAINT_BLACK if armour == PAINT_BLUE else PAINT_GUNMETAL, 'stripe': PAINT_BONE,
            'wax': PAINT_RED, 'black': PAINT_BLACK}


# --------------------------------------------------------------------------
# Iconography: raised emblems, drawn facing -z about the origin, one unit across
# --------------------------------------------------------------------------
def aquila(shape, at=(0, 0, 0), rot=None, scale=1.0, depth=.04):
    """The double-headed eagle: a body, two heads looking outward and three feathers a wing."""
    eagle = Shape()
    low, high = -depth / scale, 0
    eagle.profile(((-.055, .13), (.055, .13), (.07, -.10), (0, -.24), (-.07, -.10)), low, high, axis="z")
    for side in (-1, 1):
        eagle.profile(((side * .015, .12), (side * .10, .12), (side * .10, .19), (side * .17, .215),
                       (side * .10, .255), (side * .015, .255)), low, high, axis="z")              # head and beak
        for length, drop in ((.44, 0), (.37, .085), (.27, .17)):
            eagle.profile(((side * .06, .10 - drop), (side * (.06 + length), .20 - drop * .6),
                           (side * (.06 + length), .12 - drop * .6), (side * .06, .03 - drop)), low, high, axis="z")
        eagle.profile(((side * .02, -.10), (side * .13, -.27), (side * .05, -.27)), low, high, axis="z")   # talons
    shape.merge(eagle, rot, at, scale)


def skull(bone, dark, at=(0, 0, 0), rot=None, scale=1.0, depth=.05):
    """A death's head: cranium, cheekbones and jaw, with sockets and nose in a second material."""
    head, holes = Shape(), Shape()
    d = depth / scale
    head.profile(((-.30, .0), (-.38, .22), (-.30, .46), (-.12, .56), (.12, .56), (.30, .46), (.38, .22), (.30, .0)),
                 -d, 0, axis="z")
    head.box((0, -.14, -d / 2), (.42, .30, d), taper=(1.15, 1))
    for side in (-1, 1):
        holes.profile(((side * .05, .16), (side * .25, .12), (side * .29, .28), (side * .09, .32)), -d * 1.4, -d, axis="z")
        holes.box((side * .09, -.16, -d * 1.2), (.03, .20, d * .4))
    holes.profile(((0, .12), (.06, -.02), (-.06, -.02)), -d * 1.4, -d, axis="z")
    holes.box((0, -.16, -d * 1.2), (.03, .20, d * .4))
    bone.merge(head, rot, at, scale)
    dark.merge(holes, rot, at, scale)


def purity_seal(wax, parchment, at=(0, 0, 0), rot=None, scale=1.0):
    """A wax seal with two strips of parchment hanging from it."""
    disc, strips = Shape(), Shape()
    disc.tube((0, 0, 0), (0, 0, -.25), .5, .42, sides=7)
    for lean, length in ((-.28, 2.3), (.22, 1.9)):
        strips.profile(((-.22, 0), (.22, 0), (.22 + lean, -length), (lean, -length - .25), (-.22 + lean, -length)),
                       -.10, 0, axis="z")
    wax.merge(disc, rot, at, scale)
    parchment.merge(strips, rot, at, scale)


def hazard(x0, x1, y0, y1, z, depth=.03):
    """Diagonal warning stripes on a face that looks toward -z. Returns (yellow, black) shapes."""
    yellow, black = Shape(), Shape()
    tall = y1 - y0
    count = max(2, round((x1 - x0) / tall / 1.2))
    wide = (x1 - x0) / count
    black.box(((x0 + x1) / 2, (y0 + y1) / 2, z - depth / 2), (x1 - x0, tall, depth))
    for index in range(count):
        a = x0 + index * wide
        lean = min(tall, wide * .5)
        yellow.profile(((a, y0), (a + wide * .5, y0), (a + wide * .5 + lean, y1), (a + lean, y1)),
                       z - depth * 1.5, z - depth, axis="z")
    return yellow, black


def hazard_lip(x0, x1, y0, y1, z):
    """Warning stripes as two mesh children, for the edge of a prop the player must dodge (mod kit only)."""
    yellow, black = hazard(x0, x1, y0, y1, z)
    return [yellow.component('Hazard stripes', FLAT_GOLD), black.component('Hazard ground', PAINT_BLACK)]


def banner(modkit=True):
    """A war banner on a pole, nine metres tall: red cloth, a gold Inquisitorial I and a skull."""
    pal = palette(modkit, PAINT_RED)
    root = Node("ImperialBanner")
    pole, cloth, gold = root.shape(pal['frame']), root.shape(pal['armour']), root.shape(pal['icon'])
    bone = root.shape(pal['bone'])
    pole.tube((0, 0, 0), (0, 9.0, 0), .11, .09, sides=6)
    pole.box((0, .2, 0), (.7, .4, .7), taper=(.6, .6))
    pole.tube((-1.25, 8.2, 0), (1.25, 8.2, 0), .07, sides=6)
    gold.dome((0, 9.1, 0), (.22, .22, .22), sides=6, bands=2, sweep=180)
    aquila(gold, at=(0, 9.55, -.02), scale=1.5, depth=.08)
    # The cloth hangs from the crossbar and ends in three tails.
    cloth.profile(((-1.1, 8.15), (1.1, 8.15), (1.1, 4.2), (.74, 3.7), (.37, 4.2), (0, 3.7), (-.37, 4.2),
                   (-.74, 3.7), (-1.1, 4.2)), -.22, -.16, axis="z")
    bone.box((0, 8.0, -.23), (2.2, .16, .03))
    bone.box((0, 4.38, -.23), (2.2, .10, .03))
    # The barred I, with the skull where its bars cross.
    gold.box((0, 6.2, -.235), (.34, 2.9, .03))
    for y, wide in ((7.6, 1.3), (4.8, 1.3), (6.75, .9), (6.2, .9), (5.65, .9)):
        gold.box((0, y, -.235), (wide, .16, .03))
    if modkit:
        skull(bone, root.shape(pal['black']), at=(0, 6.02, -.25), scale=.9, depth=.05)
    return root


# --------------------------------------------------------------------------
# Boltgun
# --------------------------------------------------------------------------
def boltgun(steel, lumen, at=(0, 0, 0), rot=None, scale=1.0):
    """A Godwyn-style bolter, muzzle toward -z, grip top at the origin."""
    gun, lamp = Shape(), Shape()
    # Brick receiver with a chamfered rear and a stepped fore-end, drawn in (z, y).
    gun.profile(((-.46, .045), (-.46, .215), (-.20, .215), (-.20, .245), (.30, .245), (.385, .17),
                 (.385, .03), (.10, .03), (.10, .0), (-.17, .0), (-.17, .045)), -.058, .058, bevel=.012)
    gun.profile(((-.50, .075), (-.50, .19), (-.46, .19), (-.46, .075)), -.045, .045)       # shroud lip
    gun.tube((0, .135, -.50), (0, .135, -.585), .042, .046, sides=8)                        # muzzle
    gun.tube((0, .062, -.46), (0, .062, -.53), .020, sides=6)                               # gas tube
    lamp.tube((0, .135, -.586), (0, .135, -.592), .026, sides=6)                            # bore
    # Sickle magazine sweeping forward.
    gun.profile(((-.13, .0), (-.02, .0), (-.055, -.13), (-.125, -.245), (-.225, -.23), (-.175, -.125)),
                -.04, .04)
    # Raked grip and squared trigger guard.
    gun.profile(((.13, .0), (.215, .0), (.265, -.20), (.185, -.21)), -.036, .036)
    gun.profile(((-.01, .0), (.13, .0), (.13, -.075), (.115, -.075), (.115, -.018), (-.01, -.018)),
                -.012, .012)
    # Carry rib, rear sight block and front post.
    gun.box((0, .262, .13), (.034, .034, .30))
    gun.box((0, .285, .27), (.05, .05, .05))
    gun.box((0, .235, -.40), (.02, .04, .03))
    # Side panels with the eagle plate, and the ejection port.
    for side in (-1, 1):
        gun.box((side * .060, .14, .09), (.012, .12, .30))
        lamp.box((side * .068, .145, .05), (.006, .05, .13))
        lamp.box((side * .068, .145, .05), (.006, .09, .035))
    steel.merge(gun, rot, at, scale)
    lumen.merge(lamp, rot, at, scale)


# --------------------------------------------------------------------------
# Space Marine
# --------------------------------------------------------------------------
def _limb(shape, start, end, r0, r1, sides=6):
    shape.tube(start, end, r0, r1, sides=sides)


def marine(aiming=True, modkit=False):
    """A power-armoured Astartes, 2.3 m tall, bolter levelled at the player.

    In a mod-kit build: blue plate, gold trim and eagle, bone tabard, purity seals.
    """
    pal = palette(modkit)
    root = Node("Marine")
    body = root.child("MarineBody")
    plate, lumen, ember = body.shape(pal['armour']), body.shape(pal['trim']), body.shape(INVERT)
    frame, bone = body.shape(pal['frame']), body.shape(pal['bone'])

    # Legs: blocky boots, flared greaves, domed knees and heavy thighs in an A-frame stance.
    for side in (-1, 1):
        foot_x = side * .30
        plate.box((foot_x, .08, -.04), (.27, .16, .46), taper=(.86, .80), top_shift=(0, .04))
        plate.box((foot_x, .07, -.25), (.25, .12, .10), taper=(.9, .6))
        plate.lathe((foot_x, .13, .02), (side * .27, .66, .0),
                    ((0, .205), (.18, .19), (.62, .155), (1, .165)), sides=6)
        plate.dome((0, 0, 0), (.15, .12, .15), sides=6, bands=2, sweep=95,
                   rot=euler(x=-78), at=(side * .27, .66, -.09))
        lumen.box((side * .27, .40, -.185), (.05, .26, .02))
        plate.lathe((side * .27, .66, .0), (side * .21, 1.08, .02),
                    ((0, .15), (.35, .185), (1, .195)), sides=6)

    # Pelvis, belt and tabard plate.
    plate.box((0, 1.10, .02), (.64, .20, .40), taper=(.92, .95))
    frame.box((0, 1.21, .02), (.68, .07, .44))
    lumen.box((0, 1.21, -.205), (.13, .085, .03))
    bone.profile(((-.13, 1.08), (.13, 1.08), (.09, .80), (-.09, .80)), -.215, -.185, axis="z")
    if modkit:
        skull(bone, body.shape(pal['black']), at=(0, 1.19, -.222), scale=.15, depth=.02)
        purity_seal(body.shape(pal['wax']), bone, at=(.30, .93, -.215), rot=euler(z=8), scale=.075)

    torso = body.child("MarineTorso", at=(0, 1.24, 0))
    chest, glow, hot = torso.shape(pal['armour']), torso.shape(pal['icon']), torso.shape(INVERT)
    gear, vent = torso.shape(pal['frame']), torso.shape(GLOW)
    # Ribbed abdomen, then the barrel plastron leaning slightly forward.
    for index in range(3):
        gear.box((0, .045 + index * .07, .02), (.50 - index * .012, .055, .34))
    chest.hull([
        [(-.36, .22, -.20), (.36, .22, -.20), (.36, .22, .22), (-.36, .22, .22)],
        [(-.45, .40, -.29), (.45, .40, -.29), (.45, .40, .25), (-.45, .40, .25)],
        [(-.44, .60, -.27), (.44, .60, -.27), (.44, .60, .25), (-.44, .60, .25)],
        [(-.30, .70, -.17), (.30, .70, -.17), (.30, .70, .20), (-.30, .70, .20)],
    ])
    # Winged eagle across the chest: a central body and three feathers per wing.
    glow.box((0, .47, -.295), (.10, .15, .03))
    glow.box((0, .565, -.292), (.06, .06, .03))
    for side in (-1, 1):
        for row, (length, drop) in enumerate(((.30, 0), (.26, .055), (.20, .11))):
            glow.profile(((side * .05, .535 - drop), (side * (.05 + length), .575 - drop * .7),
                          (side * (.05 + length), .535 - drop * .7), (side * .05, .49 - drop)),
                         -.305, -.283, axis="z")
    if modkit:
        for side in (-1, 1):                                                   # the eagle's second head
            glow.profile(((side * .035, .56), (side * .075, .56), (side * .075, .59), (side * .125, .605),
                          (side * .075, .63), (side * .035, .63)), -.31, -.283, axis="z")
        purity_seal(torso.shape(pal['wax']), torso.shape(pal['bone']), at=(-.27, .36, -.30), rot=euler(z=-10),
                    scale=.08)
    # Gorget ring.
    chest.lathe((0, .66, .02), (0, .78, .02), ((0, .20), (.6, .215), (1, .19)), sides=8)

    # Backpack with twin exhaust spheres rising above the shoulders.
    chest.box((0, .47, .37), (.56, .50, .26), taper=(.86, .8))
    gear.box((0, .47, .515), (.30, .30, .05))
    for row in range(3):
        hot.box((0, .38 + row * .09, .545), (.24, .035, .02))
    for side in (-1, 1):
        gear.tube((side * .18, .66, .38), (side * .33, .80, .40), .085, sides=6)
        chest.dome((side * .35, .83, .40), (.15, .15, .15), sides=6, bands=3, sweep=180)
        hot.tube((side * .35, .83, .53), (side * .35, .83, .56), .08, sides=6)
        vent.tube((side * .45, .91, .40), (side * .48, .935, .40), .055, sides=6)

    # Helmet: dome, brow, flat faceplate, snub respirator and slanted lenses.
    head = torso.child("MarineHelm", at=(0, .80, -.01))
    helm, eyes, grille = head.shape(pal['armour']), head.shape(INVERT), head.shape(pal['frame'])
    helm.dome((0, .13, .02), (.135, .15, .165), sides=8, bands=3, sweep=105)
    helm.hull([
        [(-.125, -.04, -.12), (.125, -.04, -.12), (.135, -.04, .16), (-.135, -.04, .16)],
        [(-.135, .10, -.14), (.135, .10, -.14), (.135, .10, .18), (-.135, .10, .18)],
    ])
    helm.box((0, .125, -.135), (.25, .035, .05))                              # brow ridge
    grille.box((0, -.005, -.165), (.11, .10, .07), taper=(.8, .8))             # respirator
    for slot in (-.03, 0, .03):
        eyes.box((slot, -.005, -.203), (.012, .07, .008))
    for side in (-1, 1):
        eyes.profile(((side * .028, .068), (side * .112, .098), (side * .112, .066), (side * .034, .046)),
                     -.148, -.136, axis="z")
        grille.tube((side * .10, -.02, -.08), (side * .16, -.045, .05), .032, sides=6)   # cheek hose
        grille.box((side * .14, .05, .03), (.03, .09, .12))                              # ear vent

    # Pauldrons: half-shell domes with a raised trim band, overhanging to the elbow.
    for side in (-1, 1):
        shoulder = torso.child("MarinePauldron" + ("L" if side < 0 else "R"), at=(side * .60, .50, .0),
                               rot=euler(z=-side * 14))
        shell, trim = shoulder.shape(pal['armour']), shoulder.shape(pal['trim'])
        shell.dome((0, 0, 0), (.285, .30, .30), sides=8, bands=3, sweep=96)
        trim.lathe((0, -.045, 0), (0, .0, 0), ((0, .302), (1, .302)), sides=8)
        shell.lathe((0, -.10, 0), (0, -.045, 0), ((0, .285), (1, .29)), sides=8)
        if modkit and side > 0:
            purity_seal(shoulder.shape(pal['wax']), shoulder.shape(pal['bone']), at=(0, .02, -.305), scale=.07)

    # Arms: the weapon arm sits on the grip, the off hand steadies the fore-end.
    gun_at = (.20, .23, -.42)
    gun_rot = euler(x=0, y=-6)
    arms = torso.child("MarineArms")
    limb, glove = arms.shape(pal['armour']), arms.shape(pal['frame'])
    right, left = 1, -1
    # Weapon arm.
    _limb(limb, (right * .56, .46, .0), (right * .50, .22, -.04), .125, .115)
    limb.dome((right * .50, .20, -.02), (.12, .12, .12), sides=6, bands=2, sweep=180)
    _limb(limb, (right * .50, .20, -.05), (right * .27, .19, -.24), .115, .125)
    glove.box((right * .23, .17, -.30), (.17, .17, .20))
    # Support arm reaches across under the barrel shroud.
    _limb(limb, (left * .56, .46, .0), (left * .46, .22, -.16), .125, .115)
    limb.dome((left * .46, .21, -.16), (.12, .12, .12), sides=6, bands=2, sweep=180)
    _limb(limb, (left * .46, .20, -.18), (.02, .22, -.56), .115, .12)
    glove.box((.09, .22, -.62), (.19, .15, .19))
    boltgun(arms.shape(pal['gun']), arms.shape(INVERT), at=gun_at, rot=gun_rot, scale=1.22)
    return root


# --------------------------------------------------------------------------
# Thunderhawk gunship
# --------------------------------------------------------------------------
def _section(shape, stations, chamfer=.55):
    """Skin slab-sided fuselage stations (z, half width, belly, roof) with bevelled shoulders."""
    rings = []
    for z, w, low, high in stations:
        c = min(chamfer, w * .45)
        rings.append([(-w, low + c, z), (-w + c, low, z), (w - c, low, z), (w, low + c, z),
                      (w, high - c, z), (w - c, high, z), (-w + c, high, z), (-w, high - c, z)])
    shape.hull(rings)


def thunderhawk(modkit=False):
    """A Thunderhawk in five rigid sections so it can fly in whole and break apart.

    Nose toward -z. 26.6 m long, 26.6 m span, 9.8 m to the fin tips on its gear. In a mod-kit
    build it wears the Marines' blue, with gunmetal engines and guns and a gold eagle on the chin.
    """
    pal = palette(modkit)
    root = Node("Thunderhawk")
    craft = root.child("HawkCraft")

    # ---- nose: chisel prow, boarding ramp, armoured cockpit, cheek sponsons
    nose = craft.child("HawkNose", at=(0, 4.2, -9.2))
    hull, lamp, hot = nose.shape(pal['armour']), nose.shape(GLOW), nose.shape(INVERT)
    gear, trim = nose.shape(pal['frame']), nose.shape(pal['trim'])
    oz, oy = 9.2, -4.2

    def n(z, w, low, high):
        return (z + oz, w, low + oy, high + oy)

    _section(hull, [n(-13.3, 1.5, 3.5, 4.8), n(-12.3, 2.3, 2.7, 5.5), n(-10.2, 2.8, 1.9, 6.2),
                    n(-7.6, 2.9, 1.6, 6.5), n(-5.0, 2.9, 1.6, 6.6)])
    # Cockpit: a faceted armoured canopy standing proud of the prow.
    hull.hull([[(-1.5, 6.1 + oy, -12.3 + oz), (1.5, 6.1 + oy, -12.3 + oz), (1.7, 6.1 + oy, -8.4 + oz), (-1.7, 6.1 + oy, -8.4 + oz)],
               [(-1.05, 7.25 + oy, -11.1 + oz), (1.05, 7.25 + oy, -11.1 + oz), (1.25, 7.25 + oy, -8.9 + oz), (-1.25, 7.25 + oy, -8.9 + oz)]])
    for x in (-.62, 0, .62):
        lamp.plate([(x - .25, 6.42 + oy, -12.06 + oz), (x + .25, 6.42 + oy, -12.06 + oz),
                    (x + .21, 7.05 + oy, -11.38 + oz), (x - .21, 7.05 + oy, -11.38 + oz)], .08)
    for side in (-1, 1):
        lamp.plate([(side * 1.50, 6.45 + oy, -11.3 + oz), (side * 1.60, 6.45 + oy, -9.3 + oz),
                    (side * 1.26, 7.05 + oy, -9.5 + oz), (side * 1.18, 7.05 + oy, -10.9 + oz)], .08)
        # Twin heavy bolter cheek sponsons.
        hull.box((side * 2.75, 3.5 + oy, -10.6 + oz), (1.0, 1.1, 2.2), taper=(.8, .85))
        for dy in (-.22, .22):
            gear.tube((side * 2.95, 3.5 + oy + dy, -11.6 + oz), (side * 2.95, 3.5 + oy + dy, -12.9 + oz), .14, sides=6)
            hot.tube((side * 2.95, 3.5 + oy + dy, -12.9 + oz), (side * 2.95, 3.5 + oy + dy, -12.96 + oz), .09, sides=6)
        # Side access door.
        trim.box((side * 2.93, 3.9 + oy, -7.2 + oz), (.06, 2.2, .12))
        trim.box((side * 2.93, 3.9 + oy, -5.6 + oz), (.06, 2.2, .12))
        if modkit:
            aquila(nose.shape(pal['icon']), at=(side * 2.97, 4.9 + oy, -8.9 + oz), rot=euler(y=side * 90),
                   scale=2.0, depth=.08)
    # Assault ramp outline on the sloping chin, and the nose gear.
    for x in (-1.2, 1.2):
        trim.plate([(x - .07, 3.42 + oy, -13.22 + oz), (x + .07, 3.42 + oy, -13.22 + oz),
                    (x + .07, 2.05 + oy, -10.45 + oz), (x - .07, 2.05 + oy, -10.45 + oz)], .06)
    gear.tube((0, 2.0 + oy, -8.6 + oz), (0, .35 + oy, -9.2 + oz), .30, sides=6)
    gear.box((0, .18 + oy, -9.3 + oz), (1.5, .36, 2.1), taper=(.75, .8))
    if modkit:
        # The eagle lies on the sloping chin between the ramp lines, where a player below sees it.
        aquila(nose.shape(pal['icon']), at=(0, 2.27 + oy, -11.26 + oz), rot=euler(x=-69.1), scale=3.0, depth=.08)

    # ---- mid fuselage with the spine-mounted battle cannon and canard attack wings
    mid = craft.child("HawkMid", at=(0, 4.2, -.5))
    hull, lamp, hot = mid.shape(pal['armour']), mid.shape(GLOW), mid.shape(INVERT)
    gear = mid.shape(pal['frame'])
    oz = .5

    def m(z, w, low, high):
        return (z + oz, w, low + oy, high + oy)

    _section(hull, [m(-5.0, 2.9, 1.6, 6.6), m(4.0, 3.0, 1.6, 6.9)])
    hull.box((0, 7.35 + oy, -2.0 + oz), (2.1, 1.5, 7.2), taper=(.72, .92))             # turret housing
    gear.lathe((0, 7.6 + oy, -5.4 + oz), (0, 7.6 + oy, -14.4 + oz),
               ((0, .62), (.12, .62), (.14, .44), (.86, .40), (.88, .60), (1, .60)), sides=8)
    hot.tube((0, 7.6 + oy, -14.4 + oz), (0, 7.6 + oy, -14.5 + oz), .40, sides=8)
    gear.box((0, 7.0 + oy, -7.2 + oz), (.9, .5, 3.6))                                   # barrel cradle
    for side in (-1, 1):
        # Attack wings: short canards mounted high, each ending in a lascannon.
        hull.plate([(side * 2.8, 6.2 + oy, -4.4 + oz), (side * 2.8, 6.2 + oy, -1.0 + oz),
                    (side * 6.6, 5.9 + oy, -1.6 + oz), (side * 6.6, 5.9 + oy, -3.6 + oz)], .42)
        gear.tube((side * 6.6, 5.9 + oy, -1.2 + oz), (side * 6.6, 5.9 + oy, -4.2 + oz), .34, sides=6)
        gear.tube((side * 6.6, 5.9 + oy, -4.2 + oz), (side * 6.6, 5.9 + oy, -6.3 + oz), .16, sides=6)
        hot.tube((side * 6.6, 5.9 + oy, -6.3 + oz), (side * 6.6, 5.9 + oy, -6.38 + oz), .11, sides=6)
        # Troop bay ribs and vision slits along the slab sides.
        for z in (-3.6, -1.2, 1.2, 3.2):
            gear.box((side * 3.0, 4.0 + oy, z + oz), (.22, 4.4, .5))
        lamp.box((side * 2.98, 5.0 + oy, -.1 + oz), (.06, .28, 6.6))
    lamp.box((0, 8.12 + oy, -1.0 + oz), (.5, .06, 3.2))

    # ---- tail: dorsal engine, twin fins and the rear landing gear
    tail = craft.child("HawkTail", at=(0, 4.6, 8.6))
    hull, lamp, hot = tail.shape(pal['armour']), tail.shape(GLOW), tail.shape(INVERT)
    gear, trim = tail.shape(pal['frame']), tail.shape(pal['trim'])
    oz, ty = -8.6, -4.6

    def t(z, w, low, high):
        return (z + oz, w, low + ty, high + ty)

    _section(hull, [t(4.0, 3.0, 1.6, 6.9), t(9.0, 2.9, 1.9, 7.0), t(12.2, 2.4, 2.9, 6.6), t(13.3, 1.9, 3.4, 6.1)])
    gear.lathe((0, 8.0 + ty, 2.6 + oz), (0, 8.0 + ty, 12.9 + oz),
               ((0, 1.25), (.06, 1.55), (.80, 1.55), (.92, 1.30), (1, 1.36)), sides=10)
    lamp.tube((0, 8.0 + ty, 2.52 + oz), (0, 8.0 + ty, 2.6 + oz), 1.02, sides=10)
    hot.tube((0, 8.0 + ty, 12.9 + oz), (0, 8.0 + ty, 13.0 + oz), 1.12, sides=10)
    for side in (-1, 1):
        # Swept vertical fins with a small outboard stabiliser each.
        hull.plate([(side * 2.35, 6.4 + ty, 7.4 + oz), (side * 2.35, 6.4 + ty, 13.2 + oz),
                    (side * 2.85, 9.8 + ty, 13.7 + oz), (side * 2.85, 9.8 + ty, 11.2 + oz)], .42)
        hull.plate([(side * 2.7, 9.1 + ty, 11.4 + oz), (side * 2.7, 9.1 + ty, 13.5 + oz),
                    (side * 4.9, 9.3 + ty, 13.6 + oz), (side * 4.9, 9.3 + ty, 12.4 + oz)], .30)
        trim.box((side * 2.88, 8.5 + ty, 12.6 + oz), (.07, 1.5, .5))
        gear.tube((side * 2.3, 2.1 + ty, 7.6 + oz), (side * 2.7, .35 + ty, 8.0 + oz), .30, sides=6)
        gear.box((side * 2.75, .18 + ty, 8.0 + oz), (1.3, .36, 2.2), taper=(.75, .8))
    hot.box((0, 4.6 + ty, 13.34 + oz), (2.6, .5, .08))

    # ---- wings: thick slabs with a root engine and cranked-down tips
    for side, label in ((-1, "L"), (1, "R")):
        wing = craft.child("HawkWing" + label, at=(side * 7.2, 5.0, 5.2))
        hull, lamp, hot = wing.shape(pal['armour']), wing.shape(GLOW), wing.shape(INVERT)
        gear, stripe = wing.shape(pal['frame']), wing.shape(pal['stripe'])
        wx, wy, wz = -side * 7.2, -5.0, -5.2

        def w(x, y, z):
            return (side * x + wx, y + wy, z + wz)

        hull.plate([w(3.0, 5.3, -.6), w(3.0, 5.3, 9.6), w(10.6, 5.0, 9.0), w(10.6, 5.0, 3.4)], .85)
        hull.plate([w(10.5, 5.0, 3.4), w(10.5, 5.0, 9.0), w(13.3, 2.7, 8.6), w(13.3, 2.7, 5.2)], .70)
        hull.box(w(13.3, 2.6, 6.9), (.6, .9, 4.2))
        lamp.box(w(13.3, 2.6, 4.75), (.3, .35, .12))
        # Wing-root engine nacelle.
        gear.lathe(w(4.7, 4.4, .6), w(4.7, 4.4, 11.2),
                   ((0, 1.02), (.06, 1.30), (.80, 1.30), (.92, 1.08), (1, 1.14)), sides=8)
        lamp.tube(w(4.7, 4.4, .52), w(4.7, 4.4, .6), .84, sides=8)
        hot.tube(w(4.7, 4.4, 11.2), w(4.7, 4.4, 11.3), .94, sides=8)
        # Chapter stripe and underwing hellstrike missiles.
        stripe.plate([w(6.6, 5.62, 2.4), w(6.6, 5.60, 8.6), w(7.6, 5.56, 8.5), w(7.6, 5.58, 2.9)], .06)
        if modkit:
            # The same stripe under the wing, which is the side the player sees.
            stripe.plate([w(6.6, 4.42, 2.4), w(6.6, 4.40, 8.6), w(7.6, 4.36, 8.5), w(7.6, 4.38, 2.9)], .06)
        for x in (7.0, 8.4, 9.8):
            gear.tube(w(x, 4.25, 3.6), w(x, 4.25, 7.4), .24, sides=6)
            hot.tube(w(x, 4.25, 3.6), w(x, 4.25, 3.1), .24, .03, sides=6)
    # Each section gets an inner node, so one tween can throw it and another tumble it.
    for section in craft.children:
        spin = Node(section.name + "Spin")
        spin.shapes, section.shapes = section.shapes, {}
        section.children.append(spin)
    return root


# --------------------------------------------------------------------------
# Warhound scout titan
# --------------------------------------------------------------------------
HIP = (2.9, 7.5, .5)
KNEE = (3.1, 5.0, -2.3)
ANKLE = (3.1, 1.7, 1.0)


def _titan_leg(parent, side, label, pal):
    """Reverse-jointed leg: hip -> forward knee -> rear ankle -> splayed foot."""
    hip = (side * HIP[0], HIP[1], HIP[2])
    leg = parent.child("TitanLeg" + label, at=hip)
    plate, lumen, frame = leg.shape(pal['armour']), leg.shape(pal['trim']), leg.shape(pal['frame'])
    knee = (side * KNEE[0] - hip[0], KNEE[1] - hip[1], KNEE[2] - hip[2])
    frame.tube((-side * .9, 0, 0), (side * 1.1, 0, 0), 1.05, sides=8)               # hip drum
    lumen.tube((side * 1.1, 0, 0), (side * 1.2, 0, 0), .55, sides=8)
    frame.tube((0, 0, 0), knee, .72, .62, sides=6)                                   # thigh strut
    # Thigh armour: a curved plate riding on the front of the strut.
    plate.hull([[(-.95, -.2, -.75), (.95, -.2, -.75), (.95, .5, -.2), (-.95, .5, -.2)],
                [(-.85, knee[1] + .1, knee[2] - .75), (.85, knee[1] + .1, knee[2] - .75),
                 (.85, knee[1] + .7, knee[2] - .1), (-.85, knee[1] + .7, knee[2] - .1)]])
    leg.shape(pal['bone']).tube((knee[0] - side * 0 - .95, knee[1], knee[2]), (knee[0] + .95, knee[1], knee[2]),
                                .82, sides=8)

    shin = leg.child("TitanShin" + label, at=knee)
    plate, lumen, frame = shin.shape(pal['armour']), shin.shape(pal['trim']), shin.shape(pal['frame'])
    ankle = (0, ANKLE[1] - KNEE[1], ANKLE[2] - KNEE[2])
    frame.tube((0, 0, 0), ankle, .58, .5, sides=6)
    # The great greave: knee cowl sweeping down to a flared shin guard, drawn in (z, y).
    plate.profile(((-1.05, .95), (-.35, 1.25), (.35, .75), (.2, -.2), (ankle[2] - .25, ankle[1] + .6),
                   (ankle[2] - 1.05, ankle[1] - .45), (ankle[2] - 1.75, ankle[1] - .15),
                   (-1.0, -1.1), (-1.35, .2)), -1.12, 1.12, bevel=.22)
    lumen.profile(((-1.42, .2), (-1.07, -1.1), (ankle[2] - 1.82, ankle[1] - .15),
                   (ankle[2] - 1.78, ankle[1] - .02), (-1.13, -.98), (-1.50, .22)), -.16, .16)
    lumen.box((0, .98, -.72), (1.7, .12, .5), rot=euler(x=-24))
    frame.tube((-.75, ankle[1], ankle[2]), (.75, ankle[1], ankle[2]), .62, sides=8)

    foot = shin.child("TitanFoot" + label, at=ankle)
    plate, lumen = foot.shape(pal['frame']), foot.shape(pal['trim'])
    ground = -ANKLE[1]
    plate.box((0, ground + .55, -.35), (1.9, 1.1, 2.2), taper=(.7, .6))               # ankle block
    for angle, length, x in ((-24, 2.5, -.75), (0, 2.9, 0), (24, 2.5, .75)):
        rot = euler(y=angle)
        plate.hull([[(-.48, 0, -.4), (.48, 0, -.4), (.48, .78, -.4), (-.48, .78, -.4)],
                    [(-.42, 0, -length * .7), (.42, 0, -length * .7), (.42, .6, -length * .7), (-.42, .6, -length * .7)],
                    [(-.30, 0, -length), (.30, 0, -length), (.30, .22, -length), (-.30, .22, -length)]],
                   rot=rot, at=(x, ground, -.6))
    plate.hull([[(-.5, 0, .5), (.5, 0, .5), (.5, .8, .5), (-.5, .8, .5)],
                [(-.35, 0, 2.1), (.35, 0, 2.1), (.35, .28, 2.1), (-.35, .28, 2.1)]], at=(0, ground, 0))
    lumen.box((0, ground + 1.12, -.5), (1.2, .08, 1.0))
    return leg


def titan(modkit=False):
    """A Mars-pattern Warhound, about 15 m tall, hunched forward on reverse-jointed legs.

    In a mod-kit build: red and bone armour over a gunmetal frame, gold trim, an eagle on the tilt plate.
    """
    pal = palette(modkit, PAINT_RED)
    root = Node("Warhound")
    walker = root.child("TitanWalker")
    hips = walker.child("TitanHips", at=(0, 7.5, .5))
    plate, lumen, bone = hips.shape(pal['frame']), hips.shape(pal['trim']), hips.shape(pal['bone'])
    plate.box((0, .1, 0), (4.0, 1.9, 2.8), taper=(.85, .85))
    plate.box((0, -.9, -.2), (1.9, 1.0, 2.2), taper=(1.2, 1.1))
    plate.lathe((0, .9, 0), (0, 1.9, -.1), ((0, 1.55), (.3, 1.7), (.7, 1.7), (1, 1.45)), sides=10)   # waist ring
    # Heraldic tilt plate hanging between the legs.
    bone.profile(((-1.0, -.6), (1.0, -.6), (.8, -3.0), (0, -3.6), (-.8, -3.0)), -1.62, -1.44, axis="z")
    if modkit:
        hips.shape(pal['armour']).profile(((-.75, -.85), (.75, -.85), (.6, -2.8), (0, -3.25), (-.6, -2.8)),
                                          -1.68, -1.62, axis="z")
        aquila(hips.shape(pal['icon']), at=(0, -1.55, -1.68), scale=1.3, depth=.07)
        skull(bone, hips.shape(pal['black']), at=(0, -2.75, -1.68), scale=.55, depth=.06)
    else:
        lumen.profile(((-.55, -1.1), (.55, -1.1), (.45, -2.6), (0, -3.0), (-.45, -2.6)), -1.70, -1.62, axis="z")
    _titan_leg(walker, -1, "L", pal)
    _titan_leg(walker, 1, "R", pal)

    torso = hips.child("TitanTorso", at=(0, 2.0, -.1), rot=euler(x=-9))
    plate, lumen, ember = torso.shape(pal['armour']), torso.shape(pal['trim']), torso.shape(INVERT)
    frame, bone = torso.shape(pal['frame']), torso.shape(pal['bone'])
    # Reactor body beneath the shell.
    frame.hull([[(-2.3, 0, -3.0), (2.3, 0, -3.0), (2.3, 0, 3.4), (-2.3, 0, 3.4)],
                [(-3.0, 2.2, -3.8), (3.0, 2.2, -3.8), (3.0, 2.2, 3.9), (-3.0, 2.2, 3.9)]])
    # Turtle-shell carapace: a broad shallow dome with a peaked front lip and banded rim.
    shell_y = 2.2
    rim, crown = [], []
    outline = ((-5.4, 1.2), (-4.8, -3.2), (-2.6, -5.3), (0, -5.9), (2.6, -5.3), (4.8, -3.2),
               (5.4, 1.2), (4.4, 4.4), (0, 5.2), (-4.4, 4.4))
    lower = [(x, shell_y, z) for x, z in outline]
    band = [(x * 1.0, shell_y + .75, z * 1.0) for x, z in outline]
    upper = [(x * .78, shell_y + 2.3, z * .76 + .3) for x, z in outline]
    top = [(x * .42, shell_y + 3.25, z * .40 + .6) for x, z in outline]
    plate.hull([lower, band, upper, top])
    lumen.hull([[(x * 1.012, shell_y + .28, z * 1.012) for x, z in outline],
                [(x * 1.012, shell_y + .52, z * 1.012) for x, z in outline]], caps=False)
    for ridge in (-2.3, 0, 2.3):                                                       # carapace ribs
        bone.profile(((-4.4, shell_y + 1.6), (-2.6, shell_y + 2.85), (.6, shell_y + 3.42),
                       (3.4, shell_y + 2.5), (3.4, shell_y + 2.2), (.6, shell_y + 3.1),
                       (-2.6, shell_y + 2.55), (-4.4, shell_y + 1.3)), ridge - .2, ridge + .2)
    for side in (-1, 1):
        # Void shield generators and exhaust stacks on the rear of the shell.
        frame.box((side * 2.6, shell_y + 2.9, 2.6), (1.5, 1.3, 1.9), taper=(.8, .8))
        for row in range(3):
            ember.box((side * 2.6, shell_y + 2.6 + row * .32, 3.56), (1.1, .14, .1))
        frame.tube((side * 1.0, shell_y + 2.6, 3.6), (side * 1.0, shell_y + 4.6, 4.3), .42, .5, sides=6)
        ember.tube((side * 1.0, shell_y + 4.6, 4.3), (side * 1.0, shell_y + 4.68, 4.33), .36, sides=6)

    # Low-slung hound head under the front lip of the shell.
    head = torso.child("TitanHead", at=(0, .75, -5.7), rot=euler(x=12), scale=1.15)
    cranium, eyes = head.shape(pal['bone']), head.shape(INVERT)
    brow, jaw = head.shape(pal['armour']), head.shape(pal['frame'])
    cranium.hull([[(-1.25, -.75, .8), (1.25, -.75, .8), (1.25, .85, .8), (-1.25, .85, .8)],
                [(-1.15, -.75, -.9), (1.15, -.75, -.9), (1.2, .8, -.9), (-1.2, .8, -.9)],
                [(-.80, -.62, -2.6), (.80, -.62, -2.6), (.85, .30, -2.6), (-.85, .30, -2.6)],
                [(-.48, -.50, -3.5), (.48, -.50, -3.5), (.50, -.05, -3.5), (-.50, -.05, -3.5)]])
    brow.hull([[(-1.35, .62, .2), (1.35, .62, .2), (1.35, 1.0, .2), (-1.35, 1.0, .2)],             # brow plate
                [(-1.0, .42, -1.9), (1.0, .42, -1.9), (1.0, .68, -1.9), (-1.0, .68, -1.9)]])
    jaw.box((0, -.95, -1.3), (1.5, .4, 2.6), taper=(1.1, 1.05))                                # jaw
    for side in (-1, 1):
        eyes.plate([(side * 1.24, .40, -.75), (side * 1.19, .52, -1.85), (side * 1.02, .22, -2.0),
                    (side * 1.22, .12, -.85)], .1)
        jaw.tube((side * .55, -1.1, -1.6), (side * .55, -1.1, -3.2), .16, sides=6)               # chin guns
    for index in range(3):                                                                   # neck collar
        jaw.lathe((0, .0, 1.0 + index * .45), (0, .0, 1.35 + index * .45), ((0, 1.15), (1, 1.15)), sides=8)

    # Shoulder housings and the two arm weapons slung level with the ground.
    for side, label in ((-1, "L"), (1, "R")):
        arm = torso.child("TitanArm" + label, at=(side * 5.3, 1.7, .3), rot=euler(x=9))
        gun, lumen_a, hot = arm.shape(pal['gun']), arm.shape(GLOW), arm.shape(INVERT)
        cowl = arm.shape(pal['armour'])
        gun.tube((-side * 1.8, 0, 0), (side * .2, 0, 0), 1.25, sides=8)                           # pivot
        cowl.hull([[(-1.5, .5, -2.2), (1.5, .5, -2.2), (1.5, .5, 2.6), (-1.5, .5, 2.6)],          # armoured cowl
                   [(-1.2, 1.5, -1.7), (1.2, 1.5, -1.7), (1.2, 1.5, 2.2), (-1.2, 1.5, 2.2)]])
        arm.shape(pal['trim']).box((0, .62, -2.22), (2.6, .2, .08))
        if modkit:
            # Warning stripes across the sloping front of the cowl.
            for part, material in zip(hazard(-1.2, 1.2, -.24, .24, 0), (FLAT_GOLD, PAINT_BLACK)):
                arm.shape(material).merge(part, euler(x=26.6), (0, 1.0, -1.96))
        gun.box((0, -1.2, .6), (1.6, 1.8, 2.4))                                                   # mount yoke
        if side < 0:
            # Plasma blastgun: ribbed accelerator with glowing coils and a flared muzzle.
            gun.box((0, -2.2, 2.3), (2.3, 2.3, 2.6), taper=(.85, .9))
            profile, coils = [], []
            for index in range(6):
                z0 = index / 6.5
                profile += [(z0, .78), (z0 + .05, 1.02), (z0 + .09, 1.02), (z0 + .11, .78)]
                coils.append(z0 + .125)
            profile += [(.93, .78), (.95, 1.15), (1.0, 1.3)]
            gun.lathe((0, -2.2, 1.0), (0, -2.2, -6.6), profile, sides=8)
            for z0 in coils[:-1]:
                lumen_a.tube((0, -2.2, 1.0 - z0 * 7.6), (0, -2.2, 1.0 - (z0 + .03) * 7.6), .86, sides=8)
            hot.tube((0, -2.2, -6.6), (0, -2.2, -6.7), 1.0, sides=8)
            for dx in (-.8, .8):
                gun.tube((dx, -1.0, 3.4), (dx, -1.0, .4), .42, sides=6)                           # fuel flasks
        else:
            # Vulcan mega-bolter: twin rotary clusters fed from a drum magazine.
            gun.box((0, -2.2, 2.0), (2.9, 2.3, 3.4), taper=(.9, .9))
            gun.tube((0, -3.5, 2.9), (0, -3.5, .9), 1.05, sides=8)                                # ammo drum
            for dx in (-.74, .74):
                gun.lathe((dx, -2.2, .4), (dx, -2.2, -5.9),
                          ((0, .62), (.08, .7), (.1, .5), (.55, .5), (.57, .68), (.62, .68), (.64, .5),
                           (.92, .5), (.94, .7), (1, .7)), sides=8)
                for k in range(6):
                    bx, by = dx + .36 * cos(k * pi / 3), -2.2 + .36 * sin(k * pi / 3)
                    hot.tube((bx, by, -5.9), (bx, by, -5.98), .13, sides=5)
    return root


# --------------------------------------------------------------------------
# Catalogue helpers used by the viewer
# --------------------------------------------------------------------------
def bolter():
    root = Node("Boltgun")
    boltgun(root.shape(BODY), root.shape(INVERT))
    return root
