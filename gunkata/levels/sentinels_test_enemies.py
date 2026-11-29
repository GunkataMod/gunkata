"""The enemies of "Gunkata Test - Sentinels": the worked example of a level that brings its own.

Three tiers on the stock henchman skeletons, made to be told apart at a glance by outline and by colour:

    Sentinel   Normal, one hit     slim, teal, amber visor, one chest light. Shatters into cubes.
    Warden     Tough, two hits     broader, crimson with bone plates, a tall crest, angled pauldrons, two chest
                                   bars. Its helmet flies off.
    Bulwark    Heavy, four hits    massive, gunmetal with gold plates, shoulder blocks, two back pylons that stand
                                   above the head, four chest lights. Head and both shoulder blocks break off.

The number of chest lights is the number of hits. Every part is a modelkit Shape, rigid on one bone, placed at the
joints of the game's skeleton (`enemy.joints`, read from the player's own game by `setup`).

    python3 -m gunkata pack build sentinels_test       # writes gunkata/levels/sentinels_test/packs/example.sentinel-squad/
    python3 -m gunkata pack preview sentinels_test local-scenes/sentinels.png
"""
import numpy as np

from .. import packkit
from ..modelkit import Shape

PACK_ID = 'example.sentinel-squad'
SET = 'Sentinels'
V = lambda *values: np.array(values, float)
t = lambda point: tuple(float(value) for value in point)


def frame(enemy, paint, bulk=1.0, hands=True):
    """The body every tier shares: legs, hips, waist, chest, arms. `bulk` widens it."""
    J = enemy.joints
    for side, sign in (('Left', -1), ('Right', 1)):
        hip, knee, ankle, toe = (J[side + name] for name in ('UpLeg', 'Leg', 'Foot', 'ToeBase'))
        shape = Shape()
        shape.tube(t(hip + V(0, .04, 0)), t(knee), .09 * bulk, .07 * bulk, sides=6)
        enemy.part(side + 'UpLeg', paint, shape)
        shape = Shape()
        shape.tube(t(knee), t(ankle), .07 * bulk, .052 * bulk, sides=6)
        shape.box(t(knee + V(0, 0, .06 * bulk)), (.11 * bulk, .13, .06))                       # knee plate
        enemy.part(side + 'Leg', paint, shape)
        shape = Shape()
        shape.box((float(ankle[0]), float(ankle[1]) / 2 + .01, float(ankle[2] + toe[2]) / 2 + .03),
                  (.12 * bulk, float(ankle[1]) + .02, .29), taper=(.85, .8))
        enemy.part(side + 'Foot', paint, shape)
        shoulder, elbow, wrist = (J[side + name] for name in ('Arm', 'ForeArm', 'Hand'))
        shape = Shape()
        shape.tube(t(shoulder), t(elbow), .062 * bulk, .052 * bulk, sides=6)
        enemy.part(side + 'Arm', paint, shape)
        shape = Shape()
        shape.tube(t(elbow), t(wrist), .052 * bulk, .044 * bulk, sides=6)
        enemy.part(side + 'ForeArm', paint, shape)
        if hands:
            along = (wrist - elbow) / np.linalg.norm(wrist - elbow)
            shape = Shape()
            shape.tube(t(wrist), t(wrist + along * .11), .045, .036, sides=4)
            enemy.part(side + 'Hand', paint, shape)
    hips, chest, neck = J['Hips'], J['Spine2'], J['Neck']
    shape = Shape()
    shape.box(t(hips + V(0, -.03, 0)), (.33 * bulk, .20, .22 * bulk), taper=(.9, .9))
    enemy.part('Hips', paint, shape)
    shape = Shape()
    shape.tube(t(hips + V(0, .06, 0)), t(chest - V(0, .05, 0)), .12 * bulk, .14 * bulk, sides=6, squash=1.25)
    enemy.part('Spine', paint, shape)
    shape = Shape()
    middle = (chest + neck) / 2
    shape.box(t(middle - V(0, .03, 0)), (.44 * bulk, float(neck[1] - chest[1]) + .14, .25 * bulk), taper=(1.12, 1.0))
    shape.tube(t(neck - V(0, .03, 0)), t(J['Head'] + V(0, .02, 0)), .05, sides=6)              # neck
    enemy.part('Spine2', paint, shape)
    return middle


def chest_lights(enemy, middle, count, bulk=1.0):
    """`count` lights on the chest in the level's glow colour: one for each hit the enemy takes."""
    front = float(middle[2]) + .125 * bulk + .012
    shape = Shape()
    if count == 1:
        shape.box((0, float(middle[1]), front), (.11, .11, .024))
    elif count == 2:
        for y in (-.045, .045):
            shape.box((0, float(middle[1]) + y, front), (.24, .05, .024))
    else:
        for x in (-.075, .075):
            for y in (-.06, .06):
                shape.box((x, float(middle[1]) + y, front), (.10, .08, .024))
    enemy.part('Spine2', packkit.GLOW, shape)


def sentinel(group):
    """Normal: one hit."""
    enemy = group.enemy('Normal', 'henchman_1sh')
    J = enemy.joints
    middle = frame(enemy, 'Teal')
    chest_lights(enemy, middle, 1)
    head = J['Head']
    shape = Shape()
    shape.box(t(head + V(0, .11, .01)), (.19, .23, .21), taper=(.9, .9))                       # helmet
    enemy.part('Head', 'Teal', shape)
    shape = Shape()
    shape.box(t(head + V(0, .12, .118)), (.165, .045, .022))                                   # visor
    enemy.part('Head', 'Amber', shape)
    for side in ('Left', 'Right'):
        elbow, wrist = J[side + 'ForeArm'], J[side + 'Hand']
        shape = Shape()
        shape.tube(t(elbow * .3 + wrist * .7), t(wrist), .058, sides=6)                        # cuff
        enemy.part(side + 'ForeArm', 'Amber', shape)
    enemy.cubes(count=26, edge=(.08, .15))
    return enemy


def warden(group):
    """Tough: two hits. A tall crest and angled pauldrons change the outline; crimson and bone change the colour."""
    enemy = group.enemy('Tough', 'henchman_2sh', scale=1.04)
    J = enemy.joints
    middle = frame(enemy, 'Crimson', bulk=1.14)
    chest_lights(enemy, middle, 2, bulk=1.14)
    head = J['Head']
    shape = Shape()
    shape.box(t(head + V(0, .11, .01)), (.21, .24, .23), taper=(.85, .9))                      # helmet
    enemy.part('Head', 'Crimson', shape)
    shape = Shape()
    shape.box(t(head + V(0, .32, -.01)), (.05, .20, .30), taper=(1.0, .6))                     # crest, front to back
    shape.box(t(head + V(0, .03, .125)), (.15, .09, .03))                                      # faceplate
    enemy.part('Head', 'Bone', shape)
    shape = Shape()
    shape.box(t(head + V(0, .13, .128)), (.18, .04, .022))                                     # visor
    shape.box(t(head + V(0, .432, -.01)), (.034, .024, .16))                                   # lit ridge of the crest
    enemy.part('Head', packkit.GLOW, shape)
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder = J[side + 'Arm']
        shape = Shape()                                                                        # pauldron: a wedge that points out and up
        shape.box(t(shoulder + V(sign * .04, .07, 0)), (.24, .13, .27), taper=(.55, .8), top_shift=(sign * .09, 0))
        enemy.part(side + 'Shoulder', 'Bone', shape)
    hips = J['Hips']
    shape = Shape()
    shape.box(t(hips + V(0, -.23, .13)), (.20, .34, .025), taper=(.7, 1.0))                    # tabard
    enemy.part('Hips', 'Bone', shape)
    enemy.detach('Head', impulse=(0, 3.4, -1.4), spin=7, variance=.5, mass=1.5, name='Warden_Helmet_Detach')
    return enemy


def bulwark(group):
    """Heavy: four hits. Twice the shoulder width of a Sentinel, and two pylons that stand above its head."""
    enemy = group.enemy('Heavy', 'henchman_4sh', scale=1.1)
    J = enemy.joints
    middle = frame(enemy, 'Gunmetal', bulk=1.34)
    chest_lights(enemy, middle, 4, bulk=1.34)
    head, neck = J['Head'], J['Neck']
    shape = Shape()
    shape.box(t(head + V(0, .07, .0)), (.20, .19, .22), taper=(.8, .85))                       # a small, sunken head
    enemy.part('Head', 'Gunmetal', shape)
    shape = Shape()
    shape.box(t(head + V(0, .09, .113)), (.15, .035, .02))                                     # visor
    enemy.part('Head', 'Red', shape)
    shape = Shape()
    for x in (-1, 1):                                                                          # collar plates
        shape.box(t(neck + V(x * .15, .07, -.02)), (.07, .22, .26), taper=(.8, .8))
    shape.box(t(middle + V(0, -.19, .172)), (.50, .06, .03))                                   # belly band
    for x in (-1, 1):                                                                          # back pylons
        shape.box(t(neck + V(x * .21, .20, -.20)), (.11, .58, .11), taper=(.6, .6))
    enemy.part('Spine2', 'Gold', shape)
    shape = Shape()
    for x in (-1, 1):
        shape.box(t(neck + V(x * .21, .52, -.20)), (.075, .09, .075))                          # pylon tips
    enemy.part('Spine2', packkit.GLOW, shape)
    for side, sign in (('Left', -1), ('Right', 1)):
        shoulder, elbow, wrist, knee = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand'], J[side + 'Leg']
        shape = Shape()
        shape.box(t(shoulder + V(sign * .07, .06, 0)), (.34, .28, .36), taper=(.8, .85))      # shoulder block
        enemy.part(side + 'Shoulder', 'Gold', shape)
        shape = Shape()
        shape.tube(t(elbow * .55 + wrist * .45), t(wrist), .085, .075, sides=6)               # gauntlet
        enemy.part(side + 'ForeArm', 'Gold', shape)
        shape = Shape()
        shape.box(t(knee + V(0, .02, .105)), (.17, .19, .05), taper=(.8, 1.0))                # knee shield
        enemy.part(side + 'Leg', 'Gold', shape)
    enemy.detach('Head', impulse=(0, 2.6, -1.0), spin=5, variance=.4, mass=2.5, name='Bulwark_Head_Detach')
    enemy.detach('LeftShoulder', impulse=(-2.4, 2.2, -.6), spin=6, variance=.5, mass=3, name='Bulwark_PauldronL_Detach')
    enemy.detach('RightShoulder', impulse=(2.4, 2.2, -.6), spin=6, variance=.5, mass=3, name='Bulwark_PauldronR_Detach')
    enemy.mass_scale(1.8)
    return enemy


def flash():
    """A three-armed spark, about one unit across."""
    shape = Shape()
    for end in ((.5, 0, 0), (0, .5, 0), (0, 0, .55)):
        start = tuple(-value * (.35 if end[2] else 1) for value in end)
        shape.tube(start, end, .07, .012, sides=4)
    return shape


def enemy_pack():
    pack = packkit.EnemyPack(PACK_ID, 'Sentinel Squad', version='1.0.0', author='Gunkata', license='MIT',
                             description='Box-built sentinels in three tiers you can tell apart at a glance: a teal Sentinel (one '
                                         'hit, shatters into cubes), a crimson crested Warden (two hits, loses its helmet) and a '
                                         'gunmetal-and-gold Bulwark with back pylons (four hits, breaks apart).')
    group = pack.enemy_set(SET, based_on='Normal')
    group.body('Teal', (.04, .42, .45))
    group.body('Crimson', (.55, .03, .05))
    group.body('Bone', (.85, .80, .66))
    group.body('Gunmetal', (.06, .07, .09), edge=(.45, .50, .60))
    group.body('Gold', (.85, .55, .08))
    group.glow('Amber', (1.0, .62, .08))
    group.glow('Red', (1.0, .08, .04))
    sentinel(group)
    warden(group)
    bulwark(group)
    group.shots(projectile={'kind': 'slug', 'nose_radius': .06, 'nose_length': .20, 'tip_z': .08,
                            'trail_length': 1.6, 'trail_radius': .6, 'trail_z': -.10},
                cheap={'kind': 'streak', 'radius': .9, 'length': 1.8, 'tip_z': .08},
                flash=flash(), gradient=[[1, 1, 1], [1.0, .62, .08], [.9, .2, 0]])
    return pack
