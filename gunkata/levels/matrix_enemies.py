"""The enemies of the level `matrix`: the enemy set "Enforcers", as an asset pack (docs/packs.md).

The people of a simulated city who are turned against the player, and the machine that hunts there. Told apart by
size and outline first: in the headset an enemy is a tinted silhouette, so each kind has one dominant paint over its
whole body and a glow element that contrasts with it.

    Guard     Normal, one hit    a building's security guard: a peaked cap with a stiff brim, a short-sleeved
                                 shirt (bare forearms, so the arms are thin below the elbow), a tie, a duty belt with
                                 a holster and a radio on the shoulder; a revolver. Pale blue-grey. The cap comes off.
    Soldier   Tough, two hits    a soldier of the lobby shootout, on a man's proportions: the PASGT helmet with its
                                 skirt flared over the ears and nape, black fatigues bloused into tall boots, the web
                                 gear's suspenders from the shoulders to a pistol belt (lit: they draw the harness, and
                                 two lit magazine pouches on the belt count the two hits), a canteen, a bayonet; the
                                 long M16 with its carrying handle, tall front sight and slack sling. Dark navy. The
                                 helmet comes off. (It replaced a bulky armoured trooper that read as a robot.)
    Suit      Heavy, four hits   the tallest and slimmest: a dark two-piece suit (the jacket's skirt flares over the
                                 hips, lapels down to one button), a white shirt and a narrow dark tie (the shirt is
                                 the glow, so the V at the neck is what lights), short slicked hair, narrow rimless
                                 dark glasses and a coiled earpiece wire from the right ear down into the collar; a
                                 big automatic pistol. Charcoal. Upright: the shoulders square and level.
    Riot      Shield             a riot policeman in a helmet with a clear visor down, padded, behind a tall narrow
                                 rectangular shield with a lit band across it.
    Rider     Mounted            a motorcycle policeman: white helmet, dark jacket and breeches, on a big police
                                 motorcycle with a tall screen, a fairing, panniers and blue and red lights.
    Hunter    FlyingBomb         the squid-like machine: a long armoured head with a cluster of red eyes on its face,
                                 grasping claws under it, and a ring of long jointed tentacles trailing behind.

They fire bullets with a long trail: the set is based on the game's Normal set, whose round is a slug.

    python3 -m gunkata pack build matrix --preview local-scenes/matrix-enemies.png

Every part is a modelkit Shape, rigid on one bone, placed at the joints of the game's skeleton (`enemy.joints`).
Metres, +y up; the enemy faces +z and its left is -x. Nothing here is copied from any film or game asset: the
shapes are built from boxes, tubes and domes in this file.
"""
from math import cos, pi, radians, sin

import numpy as np

from .. import packkit
from ..modelkit import Shape, euler
from .matrix_palette import PACK_MATERIALS

PACK_ID = 'overdrive.enforcers'
SET = 'Enforcers'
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


def unit(v):
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------- bodies
def legs(enemy, paint, thigh=(.085, .07), shin=(.068, .055), boot=(.12, .29, .14), knee=None, sides=7):
    """Trouser legs as tubes and a shoe or boot on each foot. `knee`: a pad's radius over each knee."""
    J = enemy.joints
    for side in ('Left', 'Right'):
        hip, kn, ankle = J[side + 'UpLeg'], J[side + 'Leg'], J[side + 'Foot']
        with part(enemy, side + 'UpLeg', paint) as shape:
            shape.tube(t(hip + V(0, .05, 0)), t(kn), thigh[0], thigh[1], sides=sides)
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(kn), t(ankle + V(0, .02, 0)), shin[0], shin[1], sides=sides)
            if knee:
                shape.dome(t(kn + V(0, -.02, .05)), (knee, knee * 1.2, knee * .8), sides=7, bands=2, sweep=180)
        x, y, z = (float(v) for v in ankle)
        w, long, high = boot
        with part(enemy, side + 'Foot', paint) as shape:
            shape.box((x, (y + .05) * high / .14 / 2, z + .06), (w, (y + .05) * high / .14, long), taper=(.9, .75), top_shift=(0, -.04))


def arms(enemy, paint, upper=(.07, .06), fore=(.058, .048), cuff=None, bare=None, hand=.045, sides=7):
    """Sleeves as tubes; `cuff` a wider ring at the wrist; `bare` a material for forearms left bare (short sleeves:
    the sleeve stops above the elbow and the forearm is thin)."""
    J = enemy.joints
    for side in ('Left', 'Right'):
        shoulder, elbow, wrist = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        with part(enemy, side + 'Arm', paint) as shape:
            if bare:
                shape.tube(t(shoulder), t(shoulder + (elbow - shoulder) * .62), upper[0] * 1.15, upper[1] * 1.15, sides=sides)
            else:
                shape.tube(t(shoulder), t(elbow), upper[0], upper[1], sides=sides)
        if bare:
            with part(enemy, side + 'Arm', bare) as shape:
                shape.tube(t(shoulder + (elbow - shoulder) * .6), t(elbow), upper[1] * .8, fore[0] * .8, sides=6)
        with part(enemy, side + 'ForeArm', bare or paint) as shape:
            r0, r1 = (fore[0] * .72, fore[1] * .72) if bare else fore
            shape.tube(t(elbow), t(wrist), r0, r1, sides=sides)
            if cuff:
                along = unit(wrist - elbow)
                shape.tube(t(wrist - along * .1), t(wrist - along * .02), cuff, cuff, sides=sides)
        along = unit(wrist - elbow)
        with part(enemy, side + 'Hand', bare or paint) as shape:
            shape.tube(t(wrist), t(wrist + along * .1), hand, hand * .8, sides=6)


# ---------------------------------------------------------------- guns (grip top at the origin, muzzle toward +z)
def revolver():
    gun = Shape()
    gun.tube((0, .06, -.04), (0, .06, .2), .018, sides=6)
    gun.lathe((0, .055, -.05), (0, .055, .03), ((0, .036), (1, .036)), sides=6)        # the cylinder
    gun.box((0, 0, 0), (.035, .12, .05), rot=euler(x=-15), at=(0, .0, -.06))                           # the grip
    return gun, (0, .06, .21)


def smg():
    gun = Shape()
    gun.box((0, .06, .02), (.06, .09, .34))
    gun.tube((0, .07, .18), (0, .07, .34), .022, sides=6)
    gun.box((0, 0, 0), (.03, .12, .06), rot=euler(x=10), at=(0, -.04, .06))                             # the magazine
    gun.box((0, 0, 0), (.035, .1, .05), rot=euler(x=-15), at=(0, .0, -.06))
    gun.box((0, .08, -.22), (.03, .05, .2))                                              # the stock
    gun.box((0, .12, .02), (.02, .03, .14))
    return gun, (0, .07, .35)


def big_pistol():
    gun = Shape()
    gun.box((0, .065, .06), (.042, .06, .3))                                            # the long slide
    gun.box((0, .035, .02), (.04, .03, .22))
    gun.box((0, 0, 0), (.038, .14, .06), rot=euler(x=-14), at=(0, -.01, -.06))                         # the grip
    gun.box((0, .1, .19), (.012, .015, .02))
    return gun, (0, .065, .22)


# ---------------------------------------------------------------- 1. the guard
def guard(group):
    """Normal: the security guard (the stock one-hit prefab, 1.9 m). Peaked cap, short sleeves, tie, duty belt."""
    enemy = group.enemy('Normal', 'henchman_1sh', scale=.95)
    J = enemy.joints
    paint = 'Shirt'
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    legs(enemy, paint, thigh=(.072, .06), shin=(.058, .048), boot=(.1, .27, .12))
    arms(enemy, paint, upper=(.06, .052), fore=(.05, .042), bare='Shirt')
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips + V(0, -.02, 0)), (.33, .2, .21), taper=(.95, 1))
        shape.box(t(hips + V(0, .07, 0)), (.36, .07, .23))                                        # the duty belt
        shape.box(t(hips + V(.2, -.04, .0)), (.06, .18, .1))                                        # the holster
        shape.box(t(hips + V(-.17, .06, .08)), (.07, .06, .05))                                     # cuff case
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .04, 0)), t(chest - V(0, .02, 0)), .13, .15, sides=8, squash=1.4)
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', paint) as shape:
        shape.box(t(middle), (.37, float(neck[1] - chest[1]) + .16, .2), taper=(1.0, .9))
        for sign in (-1, 1):
            shape.box(t(middle + V(sign * .09, .04, .105)), (.09, .1, .02))                            # breast pockets
            shape.box(t(J[('Left' if sign < 0 else 'Right') + 'Arm'] + V(-sign * .05, .05, 0)), (.14, .03, .1))   # epaulettes
        shape.box(t(middle + V(.12, .16, .1)), (.06, .1, .04))                                      # the radio on the shoulder
        shape.tube(t(neck + V(0, -.02, 0)), t(neck + V(0, .06, 0)), .07, .065, sides=8)
        shape.box(t(middle + V(0, -.02, .123)), (.04, .26, .01), taper=(1.4, .7))                  # the tie
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        shape.box(t(middle + V(-.1, .05, .135)), (.055, .065, .015))                                # the badge
    with part(enemy, 'Head', 'Skin') as shape:
        ball(shape, head + V(0, .1, .02), (.095, .12, .11), sides=9, bands=4)
        shape.box(t(head + V(0, .03, .1)), (.09, .06, .05))                                         # jaw
    cap = head + V(0, .2, .01)
    with part(enemy, 'Head', paint) as shape:
        shape.lathe(t(cap + V(0, -.03, 0)), t(cap + V(0, .05, 0)), ((0, .105), (.5, .12), (1, .145)), sides=12, squash=1.15)   # the crown, wider at the top
        shape.box(t(cap + V(0, .055, .0)), (.27, .02, .3))                                          # its flat top
        shape.box((0, 0, 0), (.2, .018, .13), rot=euler(x=12), at=t(cap + V(0, -.045, .15)))                      # the stiff brim
    with part(enemy, 'Head', packkit.GLOW) as shape:
        shape.box(t(cap + V(0, .015, .148)), (.05, .05, .012))                                      # the cap badge
    enemy.gun(*revolver())
    enemy.detach('Head', impulse=(0, 3.0, -1.6), spin=7, variance=.5, mass=1.0, name='Enforcers_Guard_Cap_Detach')
    return enemy


# ---------------------------------------------------------------- 2. the soldier
def m16():
    """The soldiers' rifle in the lobby: an M16A1, about a metre long. Carrying handle on top, the tall triangular
    front sight, a round handguard, a thin barrel with a flash hider, a curved magazine, a fixed stock, and the sling
    hanging slack beneath it, as it swings in the film."""
    gun = Shape()
    gun.box((0, .055, .06), (.05, .07, .3))                                                # the receiver
    gun.box((0, .115, .03), (.024, .05, .18), taper=(1, .8))                               # the carrying handle
    gun.box((0, .145, -.05), (.03, .03, .03))                                              # its rear sight
    gun.tube((0, .06, .2), (0, .06, .47), .034, .03, sides=6)                              # the handguard
    gun.tube((0, .06, .47), (0, .06, .7), .011, sides=5)                                   # the barrel
    gun.tube((0, .06, .7), (0, .06, .76), .016, sides=5)                                   # the flash hider
    gun.box((0, .1, .5), (.014, .09, .022), taper=(1, .6), top_shift=(0, -.006))           # the front sight, tall
    gun.box((0, 0, 0), (.032, .17, .065), rot=euler(x=16), at=(0, -.05, .14))              # the curved magazine
    gun.box((0, 0, 0), (.035, .11, .045), rot=euler(x=-20), at=(0, .0, -.05))             # the pistol grip
    gun.box((0, .045, -.27), (.04, .07, .3), taper=(1, 1.3), top_shift=(0, .0))           # the stock
    gun.box((0, .035, -.43), (.045, .12, .025))                                            # its butt plate
    sling = [(0, .02, .45), (0, -.1, .3), (0, -.16, .05), (0, -.12, -.2), (0, -.02, -.4)]
    for a, b in zip(sling, sling[1:]):
        gun.tube(a, b, .008, sides=3)                                                     # the slack sling
    return gun, (0, .06, .77)


def pasgt(shape, head, hx=.142, hz=.158):
    """The soldiers' helmet, a PASGT under a cloth cover: a deep dome, well inside the shoulders, whose skirt flares
    out over the ears and the nape and rises to a short brim at the brow."""
    top = head + V(0, .155, -.005)
    shape.dome(t(top), (hx, .135, hz), sides=12, bands=4, sweep=90)                        # the crown
    rings = []
    for k, drop in enumerate((0.0, .055, .1)):                                             # the skirt, 0 at the crown's rim
        flare = 1 + .1 * k
        ring = []
        for i in range(12):
            a = 2 * pi * i / 12
            front = max(0.0, cos(a))                                                         # 1 straight ahead (+z)
            back = max(0.0, -cos(a))                                                         # 1 straight behind
            rise = front ** 2 * drop * .75                                                   # cut up to a brim at the brow
            lip = 1 + .04 * k * front                                                        # the brim's lip, out over the brow
            ring.append(t(top + V(hx * flare * sin(a), -drop * (1 + .3 * back) + rise, hz * flare * lip * cos(a))))
        rings.append(ring)
    shape.hull(rings, caps=False)
    shape.hull([rings[-1], [t(V(*p) + V(0, .012, 0)) for p in rings[-1]]], caps=True)      # the rolled rim


def soldier(group):
    """Tough: a soldier of the lobby shootout, on a man's proportions (prefab 1.0). Black fatigues with the trousers
    bloused into tall boots, the web gear of a soldier over the jacket (suspenders from the shoulders to a pistol
    belt with magazine pouches, a canteen, a bayonet), the PASGT helmet with its flared skirt, and the long M16."""
    enemy = group.enemy('Tough', 'henchman_2sh', scale=1.0)
    J = enemy.joints
    paint = 'Tactical'
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    legs(enemy, paint, thigh=(.095, .078), shin=(.072, .06), boot=(.11, .29, .22))
    for side in ('Left', 'Right'):                                                         # trousers bloused over the boots
        kn, ankle = J[side + 'Leg'], J[side + 'Foot']
        with part(enemy, side + 'Leg', paint) as shape:
            shape.tube(t(ankle + V(0, .14, 0)), t(ankle + V(0, .2, 0)), .066, .07, sides=7)
    arms(enemy, paint, upper=(.078, .068), fore=(.066, .055), hand=.044)
    for side in ('Left', 'Right'):
        wrist, elbow = J[side + 'Hand'], J[side + 'ForeArm']
        along = unit(wrist - elbow)
        with part(enemy, side + 'Hand', 'Skin') as shape:
            shape.tube(t(wrist + along * .1), t(wrist + along * .15), .038, .03, sides=6)    # bare hands
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips + V(0, -.03, 0)), (.35, .2, .23), taper=(.95, 1))                 # trousers and the jacket's skirt
        shape.box(t(hips + V(0, .065, 0)), (.36, .05, .24))                                # the pistol belt
        for sign in (-1, 1):
            shape.box(t(hips + V(sign * .19, .0, -.07)), (.06, .12, .1))                   # buttpacks and canteen at the back
        shape.box((0, 0, 0), (.03, .26, .04), rot=euler(z=-8), at=t(hips + V(-.2, -.1, .02)))   # the bayonet's scabbard
        shape.box(t(hips + V(.205, -.06, .03)), (.05, .17, .09))                           # the holster
    with part(enemy, 'Hips', packkit.GLOW) as shape:
        for sign in (-1, 1):
            shape.box(t(hips + V(sign * .1, .045, .135)), (.08, .1, .05))                  # two magazine pouches on the belt: two hits
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .05, 0)), t(chest - V(0, .02, 0)), .15, .17, sides=8, squash=1.4)    # the jacket, loose
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', paint) as shape:
        # Chest and shoulders on a man's width, the shoulders sloping down from the neck: rounded rings, no corners.
        ring = lambda y, w, d, z=0.0: [t(V(w / 2 * sin(2 * pi * i / 10), y, z + d / 2 * cos(2 * pi * i / 10))) for i in range(10)]
        c, n = float(chest[1]), float(neck[1])
        shape.hull([ring(c - .1, .36, .21), ring(c + .06, .44, .23), ring(n - .07, .48, .21, -.01), ring(n - .02, .34, .17, -.01), ring(n + .01, .15, .12, -.01)])
        for side in ('Left', 'Right'):
            ball(shape, J[side + 'Arm'], (.08, .075, .08), sides=8, bands=3)   # the deltoids under the sleeve
        for sign in (-1, 1):
            shape.box(t(middle + V(sign * .045, .03, .113)), (.065, .1, .02))              # the jacket's breast pockets, inside the straps
            shape.box((0, 0, 0), (.08, .05, .02), rot=euler(z=sign * 25), at=t(neck + V(sign * .06, -.04, .07)))   # its collar points
        shape.tube(t(neck + V(0, -.03, 0)), t(neck + V(0, .05, 0)), .068, .064, sides=8)
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        # The web gear's suspenders, standing proud of the jacket: from the belt up the chest, over each shoulder and
        # down the back, crossing between the shoulder blades. Lit, they draw the soldier's harness at any distance.
        c, n = float(chest[1]), float(neck[1])
        for sign in (-1, 1):
            path = [V(sign * .1, c - .26, .14), V(sign * .1, c - .1, .142), V(sign * .105, c + .08, .132), V(sign * .11, n - .03, .1),
                    V(sign * .115, n + .005, .0), V(sign * .11, n - .03, -.1), V(sign * .09, c + .08, -.13), V(sign * .02, c - .1, -.136),
                    V(-sign * .06, c - .26, -.136)]
            for a, b in zip(path, path[1:]):
                shape.tube(t(a), t(b), .019, sides=4, squash=.5)                           # up the chest, over the shoulder, crossing down the back
    with part(enemy, 'Head', 'Skin') as shape:
        ball(shape, head + V(0, .1, .02), (.09, .115, .105), sides=9, bands=4)              # the face under the helmet
        shape.box(t(head + V(0, .03, .07)), (.1, .06, .07))                                 # jaw
        shape.box((0, 0, 0), (.028, .045, .02), rot=euler(x=-15), at=t(head + V(0, .09, .123)))   # the nose
    with part(enemy, 'Head', 'Lens') as shape:
        for sign in (-1, 1):
            shape.box(t(head + V(sign * .035, .125, .115)), (.03, .014, .01))               # the eyes, in the brim's shadow
    with part(enemy, 'Head', paint) as shape:
        pasgt(shape, head)
        for sign in (-1, 1):
            shape.tube(t(head + V(sign * .13, .1, .0)), t(head + V(sign * .05, .0, .09)), .007, sides=3)   # the chin strap
    enemy.gun(*m16())
    enemy.detach('Head', impulse=(0, 3.2, -1.4), spin=6, variance=.5, mass=1.4, name='Enforcers_Soldier_Helmet_Detach')
    return enemy


trooper = soldier           # the name matrix_crowd builds its running squad with


# ---------------------------------------------------------------- 3. the agent
def suit(enemy, paint, shirt=packkit.GLOW, lapel=True):
    """The dark two-piece suit: trousers, a jacket whose skirt flares over the hips, sleeves to the wrist with a
    shirt cuff, square level shoulders, lapels down to a button over a white shirt front and a narrow dark tie."""
    J = enemy.joints
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    legs(enemy, paint, thigh=(.078, .064), shin=(.062, .052), boot=(.1, .29, .11))
    arms(enemy, paint, upper=(.068, .06), fore=(.058, .05), hand=.042)
    for side in ('Left', 'Right'):
        wrist, elbow = J[side + 'Hand'], J[side + 'ForeArm']
        along = unit(wrist - elbow)
        with part(enemy, side + 'ForeArm', shirt) as shape:
            shape.tube(t(wrist - along * .02), t(wrist + along * .01), .046, .046, sides=6)         # the shirt cuff
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips + V(0, -.06, 0)), (.37, .3, .24), taper=(.96, 1))                                 # the jacket's hem, straight
        shape.box(t(hips + V(0, -.1, -.122)), (.012, .2, .01))                                             # its vent at the back
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .06, 0)), t(chest - V(0, .02, 0)), .145, .165, sides=10, squash=1.45)
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', paint) as shape:
        shape.box(t(middle + V(0, -.02, 0)), (.5, float(neck[1] - chest[1]) + .18, .25), taper=(1.18, .92))
        for sign in (-1, 1):                                                                         # square, level, padded shoulders
            shape.box(t(J[('Left' if sign < 0 else 'Right') + 'Arm'] + V(-sign * .03, .065, 0)), (.2, .07, .2))
        if lapel:
            for sign in (-1, 1):                                                                     # wide notched lapels down to the button
                shape.box((0, 0, 0), (.1, .3, .022), rot=euler(z=sign * 18), at=t(middle + V(sign * .085, -.02, .127)))
                shape.box((0, 0, 0), (.06, .05, .022), rot=euler(z=-sign * 30), at=t(middle + V(sign * .12, .12, .127)))
    with part(enemy, 'Spine2', shirt) as shape:
        shape.box(t(middle + V(0, .02, .121)), (.12, .22, .01), taper=(1.5, .2))                   # the shirt's V, narrowing down
        shape.tube(t(neck + V(0, -.02, 0)), t(neck + V(0, .05, 0)), .06, .058, sides=8)             # the collar
    with part(enemy, 'Spine2', 'Tie') as shape:
        shape.box(t(middle + V(0, .0, .129)), (.03, .24, .008), taper=(1.3, .6))
        shape.box(t(neck + V(0, -.015, .06)), (.04, .035, .02))                                    # the knot
    with part(enemy, 'Spine2', 'Clip') as shape:
        shape.box(t(middle + V(0, -.04, .135)), (.05, .012, .008))                                  # the tie clip
    with part(enemy, 'Spine2', paint) as shape:
        shape.box(t(middle + V(0, -.16, .126)), (.02, .02, .01))                                    # the button


def agent_head(enemy, skin='Skin'):
    """Short slicked hair, a square jaw, narrow rimless dark glasses, the earpiece and its coiled wire."""
    J = enemy.joints
    head = J['Head']
    with part(enemy, 'Head', skin) as shape:
        ball(shape, head + V(0, .1, .015), (.093, .118, .108), sides=10, bands=4)
        shape.box(t(head + V(0, .02, .065)), (.115, .07, .08), taper=(.85, 1))                      # the square jaw
        shape.box((0, 0, 0), (.03, .05, .02), rot=euler(x=-15), at=t(head + V(0, .1, .118)))                      # the nose
    with part(enemy, 'Head', 'Hair') as shape:
        ball(shape, head + V(0, .145, -.005), (.1, .085, .112), sides=10, bands=3)                  # slicked back, close to the skull
        shape.box(t(head + V(0, .2, .06)), (.15, .03, .07))
    with part(enemy, 'Head', 'Lens') as shape:
        for sign in (-1, 1):
            shape.box(t(head + V(sign * .042, .128, .113)), (.07, .028, .012))                     # narrow dark lenses
        shape.box(t(head + V(0, .13, .114)), (.025, .008, .01))
        for sign in (-1, 1):
            shape.box(t(head + V(sign * .095, .13, .06)), (.006, .006, .1))                         # the arms of the glasses
    with part(enemy, 'Head', packkit.GLOW) as shape:
        shape.box(t(head + V(.098, .1, .015)), (.016, .028, .022))                                  # the earpiece
        points = [head + V(.1, .08 - k * .025, -.01 - .005 * k) + V(.012 * sin(k * 2.1), 0, .012 * cos(k * 2.1)) for k in range(7)]
        for a, b in zip(points, points[1:]):
            shape.tube(t(a), t(b), .005, sides=3)                                                    # the coiled wire into the collar


def agent(group):
    """Heavy: the agent. The tallest (the prefab at 1.15) and slim: a dark suit, glasses, earpiece."""
    enemy = group.enemy('Heavy', 'henchman_4sh', scale=1.18)
    suit(enemy, 'Suit')
    agent_head(enemy)
    enemy.gun(*big_pistol())
    enemy.detach('Head', impulse=(0, 2.4, -1.2), spin=4, variance=.4, mass=1.4, name='Enforcers_Suit_Glasses_Detach')
    enemy.mass_scale(1.6)
    return enemy


# ---------------------------------------------------------------- 4. the riot policeman
def riot_shield():
    """-> (body, glow) of the riot shield, in the frame of the stock one (centred on its own origin, facing along z):
    a tall narrow rectangle with rounded-off top corners, a rim, a lit band across it and a lit word-panel, a grip."""
    body, glow = Shape(), Shape()
    w, h = .32, .78
    outline = [(-w, -h), (w, -h), (w, h - .08), (w - .08, h), (-w + .08, h), (-w, h - .08)]
    body.profile(outline, -.02, .02, axis='z')
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        body.tube((ax, ay, .026), (bx, by, .026), .022, sides=4)
    body.box((0, 0, -.05), (.12, .2, .06))
    glow.box((0, .32, .03), (2 * w - .1, .1, .012))
    glow.box((0, -.5, .03), (2 * w - .14, .05, .012))
    return body, glow


def riot(group):
    """Shield: the riot policeman behind his shield (prefab 1.05): helmet with the visor down, padded."""
    enemy = group.enemy('Shield', 'henchman_shield', scale=1.05)
    J = enemy.joints
    paint = 'Riot'
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    legs(enemy, paint, thigh=(.1, .085), shin=(.08, .066), boot=(.13, .3, .18), knee=.07)
    arms(enemy, paint, upper=(.085, .074), fore=(.07, .06), cuff=.075)
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips), (.36, .22, .24))
    with part(enemy, 'Spine', paint) as shape:
        shape.box(t((hips + chest) / 2), (.36, float(chest[1] - hips[1]) + .05, .25))
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', paint) as shape:
        shape.box(t(middle), (.48, float(neck[1] - chest[1]) + .2, .3))
        for sign in (-1, 1):
            shape.dome(t(J[('Left' if sign < 0 else 'Right') + 'Arm'] + V(sign * .03, .02, 0)), (.13, .12, .13), sides=8, bands=2, sweep=90)
        shape.tube(t(neck + V(0, -.02, 0)), t(neck + V(0, .06, 0)), .11, .1, sides=8)
    helmet = head + V(0, .12, .0)
    with part(enemy, 'Head', paint) as shape:
        ball(shape, helmet + V(0, .03, -.01), (.155, .15, .17), sides=12, bands=4)
        shape.box(t(helmet + V(0, -.1, -.08)), (.24, .12, .14))                                      # the neck guard
    with part(enemy, 'Head', packkit.GLOW) as shape:
        shape.box((0, 0, 0), (.25, .18, .02), rot=euler(x=-8), at=t(helmet + V(0, -.04, .16)))                   # the visor, down
    enemy.shield(*riot_shield())
    enemy.static_materials(body=paint, shield_glow='Visor')
    enemy.gun(*smg())
    return enemy


# ---------------------------------------------------------------- 5. the motorcycle policeman
def motorcycle(enemy, paint):
    """The mount, where the stock set has a horse: a big police motorcycle, rigid on the horse's steadiest bone. In the
    space of the stock mount the rider sits high (middle at about y 1.72, feet at 0.73), so the machine is built tall:
    a tall fairing and screen in front of the rider, a fuel tank under the chest, a deep seat, panniers either side of
    the back wheel, both wheels on the ground."""
    bone = 'Spine2'
    hull = Shape()
    for z in (-1.05, 1.15):
        hull.lathe((-.1, .5, z), (.1, .5, z), ((0, .5), (1, .5)), sides=12)                       # the wheels
    hull.tube((0, .5, 1.15), (0, 1.25, .75), .05, sides=5)                                          # forks
    hull.hull([[(-w, y0, z), (w, y0, z), (w * .8, y1, z), (-w * .8, y1, z)]
               for z, w, y0, y1 in ((-.9, .2, .75, 1.35), (-.2, .3, .6, 1.42), (.5, .34, .65, 1.45), (1.0, .22, .8, 1.35))])   # engine, tank, seat
    hull.box((0, 1.15, 1.05), (.86, .7, .3), taper=(.75, .8))                                       # the fairing
    hull.box((0, .62, -1.0), (.24, .1, .7))                                                          # the rear guard
    for sign in (-1, 1):
        hull.box((sign * .42, .95, -.85), (.26, .42, .62))                                          # panniers
        hull.tube((sign * .2, .45, .4), (sign * .26, .38, -1.2), .05, sides=5)                       # exhausts
        hull.box((sign * .5, 1.2, .95), (.12, .2, .05))                                              # mirrors and crash bars
    enemy.mount_part(bone, paint, hull)
    screen = Shape()
    screen.box((0, 0, 0), (.7, .55, .02), taper=(.8, 1), rot=euler(x=-20), at=(0, 1.72, 1.13))
    enemy.mount_part(bone, 'Visor', screen)
    lit = Shape()
    lit.box((0, 1.12, 1.21), (.3, .14, .02))                                                         # the headlamp
    for sign, light in ((-1, 'Siren'), (1, 'Alarm')):
        lit.box((sign * .34, 1.5, 1.08), (.1, .1, .1))
        lit.box((sign * .42, 1.3, -1.15), (.1, .12, .06))
    enemy.mount_part(bone, packkit.GLOW, lit)
    blue = Shape()
    blue.box((-.34, 1.5, 1.14), (.12, .12, .02))
    blue.box((-.42, 1.3, -1.19), (.12, .14, .02))
    enemy.mount_part(bone, 'Siren', blue)
    red = Shape()
    red.box((.34, 1.5, 1.14), (.12, .12, .02))
    red.box((.42, 1.3, -1.19), (.12, .14, .02))
    enemy.mount_part(bone, 'Alarm', red)


def rider(group):
    """Mounted: a motorcycle policeman (prefab 1.0): white helmet, dark jacket, on the motorcycle."""
    enemy = group.enemy('Mounted', 'robot_mounted', scale=1.0)
    J = enemy.joints
    paint = 'Tactical'
    hips, chest, neck, head = J['Hips'], J['Spine2'], J['Neck'], J['Head']
    legs(enemy, paint, thigh=(.085, .072), shin=(.07, .06), boot=(.12, .3, .3))
    arms(enemy, paint, upper=(.072, .062), fore=(.06, .05), cuff=.07)
    with part(enemy, 'Hips', paint) as shape:
        shape.box(t(hips), (.34, .2, .23))
    with part(enemy, 'Spine', paint) as shape:
        shape.tube(t(hips + V(0, .04, 0)), t(chest), .14, .16, sides=8, squash=1.4)
    middle = (chest + neck) / 2
    with part(enemy, 'Spine2', paint) as shape:
        shape.box(t(middle), (.44, float(neck[1] - chest[1]) + .16, .25), taper=(1.05, .92))
    with part(enemy, 'Spine2', packkit.GLOW) as shape:
        shape.box(t(middle + V(-.1, .04, .13)), (.06, .07, .012))
    helmet = head + V(0, .12, .0)
    with part(enemy, 'Head', 'White') as shape:
        ball(shape, helmet + V(0, .02, -.01), (.15, .15, .17), sides=12, bands=4)
        shape.box(t(helmet + V(0, .1, .02)), (.04, .05, .3))                                         # the crest stripe
    with part(enemy, 'Head', 'Lens') as shape:
        shape.box(t(helmet + V(0, -.02, .16)), (.22, .08, .02))
    motorcycle(enemy, 'White')
    enemy.detach('Head', impulse=(0, 3.0, -1.6), spin=6, variance=.5, mass=1.2, name='Enforcers_Rider_Helmet_Detach')
    return enemy


# ---------------------------------------------------------------- 6. the sentinel
def _scaled(shape, factor, about):
    """`shape` grown by `factor` about the point `about`."""
    out = Shape()
    out.triangles = [tuple(tuple(a + (c - a) * factor for c, a in zip(point, about)) for point in tri) for tri in shape.triangles]
    return out


def sentinel(group):
    """FlyingBomb: the squid-like hunting machine, at the largest scale a prefab allows (1.5; the skull is drawn at
    twice its size besides). A long teardrop head, nose forward (+z) and swelling to a broad dome studded with red
    eyes in clusters, plates and a ridge along its back, two pairs of grasping claws under the face, and a mass of
    fourteen long jointed tentacles from a ring at the back, spread wide and trailing."""
    enemy = group.enemy('FlyingBomb', 'flying_skull', scale=1.5)
    cx, cy, cz = 0, .05, .02
    body = Shape()
    body.lathe((cx, cy, cz - .2), (cx, cy, cz + .17), ((0, .04), (.25, .085), (.6, .11), (.85, .1), (1, .06)), sides=12, squash=.82)
    body.box((cx, cy + .085, cz - .02), (.04, .04, .26))                                              # the ridge along its back
    for sign in (-1, 1):
        body.box((cx + sign * .07, cy + .04, cz - .05), (.05, .05, .18), rot=euler(z=sign * 30))      # plates
        for k, (y, length) in enumerate(((-.07, .15), (-.035, .12))):
            root = (cx + sign * .045, cy + y, cz + .12)
            elbow = (cx + sign * .09, cy + y - .05, cz + .12 + length * .55)
            tip = (cx + sign * .03, cy + y - .09, cz + .12 + length)
            body.tube(root, elbow, .012, sides=4)
            body.tube(elbow, tip, .011, .003, sides=4)                                                # the claws
    enemy.part('Head', 'Machine', body)                       # the head at the size of the hit area (the prefab's own)
    body = Shape()
    for k in range(14):
        a = radians(k * 360 / 14 + 10)
        r = .055 if k % 2 else .075
        root = (cx + .055 * cos(a), cy + .05 * sin(a), cz - .17)
        knee = (cx + r * 1.6 * cos(a), cy + r * 1.3 * sin(a) - .02, cz - .42)
        mid = (cx + r * 2.2 * cos(a), cy + r * 1.5 * sin(a) - .06, cz - .7)
        tip = (cx + r * 2.6 * cos(a) + .03 * sin(a * 3), cy + r * 1.7 * sin(a) - .11, cz - 1.0 - .08 * (k % 3))
        body.tube(root, knee, .016, .013, sides=4)
        body.tube(knee, mid, .013, .009, sides=4)
        body.tube(mid, tip, .009, .002, sides=3)                                                      # the tentacles, jointed
    enemy.part('Head', 'Machine', _scaled(body, 1.8, (cx, cy, cz - .17)))    # the tentacles long: they trail behind
    grow = lambda shape: shape
    eyes = Shape()
    for x, y in ((-.05, .04), (-.015, .055), (.02, .05), (.055, .035), (-.075, .005), (-.035, .015), (.0, .02), (.035, .012),
                 (.075, .0), (-.05, -.03), (-.01, -.025), (.03, -.03), (.06, -.035)):
        eyes.dome((0, 0, 0), (.017, .017, .012), sides=6, bands=2, sweep=90, rot=euler(x=90), at=(cx + x, cy + y, cz + .16 - abs(x) * .35 - abs(y) * .3))
    enemy.part('Head', 'Eye', grow(eyes))
    light = Shape()
    light.box((cx, cy - .06, cz - .17), (.04, .04, .02))
    enemy.part('Head', packkit.GLOW, grow(light))
    return enemy


def flash():
    """The muzzle flash, about one unit across: a hot ball with a star of four spikes."""
    shape = Shape()
    shape.dome((0, 0, .05), (.24, .24, .34), sides=8, bands=3, sweep=180)
    for turn in (0, 90, 180, 270):
        x, y = .55 * cos(turn * pi / 180), .55 * sin(turn * pi / 180)
        shape.tube((0, 0, .0), (x, y, .05), .08, .02, sides=4)
    return shape


def enemy_pack():
    pack = packkit.EnemyPack(PACK_ID, SET, version='1.2.0', author='Gunkata', license='MIT',
                             description='The people of a simulated city turned against the player, told apart by outline: a '
                                         'security guard in a peaked cap (one hit), a soldier in a flared helmet and web gear '
                                         'with a long rifle (two), a tall enforcer in a dark suit and dark glasses (four), a riot policeman '
                                         'behind a tall shield, a motorcycle policeman and a squid-like hunting machine. '
                                         'They fire bullets.')
    group = pack.enemy_set(SET, based_on='Normal')
    for name, kind, colour in PACK_MATERIALS:                   # scenery paints for the level (matrix_palette)
        pack.prop_material(kind, name, colour)
    # One paint over the whole body of each kind, far apart in hue and value; the glows are what contrasts.
    group.body('Shirt', (.42, .55, .72), edge=(.8, .9, 1.0))         # the guard: pale blue-grey
    group.body('Tactical', (.05, .07, .15), edge=(.45, .55, .75))    # the trooper and the rider: dark navy
    group.body('Suit', (.02, .035, .025), edge=(.55, .75, .6))       # the agent: black with a green cast
    group.body('Riot', (.12, .14, .1), edge=(.55, .6, .5))           # the riot policeman: drab olive-grey
    group.body('White', (.85, .86, .88), edge=(1.0, 1.0, 1.0))
    group.body('Machine', (.1, .1, .11), edge=(.55, .5, .5))
    group.body('Skin', (.55, .4, .32))
    group.body('Hair', (.08, .06, .05), edge=(.4, .35, .3))
    group.glow('Lens', (.0, .0, .0))
    group.glow('Tie', (.02, .03, .03))
    group.glow('Clip', (.8, .8, .75))
    group.glow('Visor', (.55, .85, 1.0))
    group.glow('Siren', (.15, .35, 1.0))
    group.glow('Alarm', (1.0, .08, .05))
    group.glow('Eye', (1.0, .06, .03))
    guard(group)
    soldier(group)
    agent(group)
    riot(group)
    rider(group)
    sentinel(group)
    # Bullets with a long thin trail.
    group.shots(projectile={'kind': 'slug', 'nose_radius': .045, 'nose_length': .16, 'tip_z': .05,
                            'trail_length': 2.2, 'trail_radius': .55, 'trail_z': -.1},
                cheap={'kind': 'streak', 'radius': .6, 'length': 1.8, 'tip_z': .05},
                flash=flash(), gradient=[[1, 1, .9], [1, .8, .35], [1, .4, .05]])
    return pack
