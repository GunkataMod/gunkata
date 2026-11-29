"""pack_bases.py - the allow-list an asset pack chooses from (Pistol Whip Quest 1.6.0.2). Pure data, no imports.

A pack never names an object of the game. It names one of the symbols below and the kit looks the objects up
here, then asserts each of them in the player's file before it clones anything. What is here about the game is
identification only: object ids, bone names, the order of material slots. See docs/packs.md.

  SLOTS        EnemySet.prefabs index (the game's EnemyType) by the name a pack uses
  STOCK_SETS   the stock enemy sets, and BASED_ON the ones a pack set may be a copy of
  BASES        stock enemy prefabs a pack enemy may be a re-skin of
  SHOTS        per BASED_ON set: its stock projectile / cheap projectile / muzzle flash and their meshes
"""
SLOTS = ['Normal', 'Tough', 'Heavy', 'FlyingBomb', 'MinigunTurret', 'Shield', 'Boss', 'Turret', 'Mounted', 'Trap']
STOCK_SETS = ['Normal', 'Robots', 'Outlaws', 'Targets', 'TheWayHome', 'Majesty', 'Skeletons', 'Fantasy']
BASED_ON = ['Normal', 'Robots']

SA1, RES = 'sharedassets1.assets', 'resources.assets'

_FINGERS = ['Hand%s%d' % (f, i) for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky') for i in (1, 2, 3)]
_ARM = ['Shoulder', 'Arm', 'ForeArm', 'Hand']
_LEG = ['UpLeg', 'Leg', 'Foot', 'ToeBase']
_SPINE = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head']
HENCHMAN = sorted(_SPINE + [s + n for s in ('Left', 'Right') for n in _ARM + _FINGERS + _LEG])                      # 52
_ROBOT = _SPINE + [s + n for s in ('Left', 'Right') for n in _ARM + _FINGERS[:6] + _LEG]                            # 34
ROBOT = sorted(_ROBOT + ['Left_Gun_jnt', 'Right_Gun_jnt'])                                                          # 36
ROBOT_2SH = sorted(_ROBOT + ['Right_Gun_jnt'])                                                                      # 35
ROBOT_4SH = sorted(_ROBOT + ['Left_Gun_jnt'])                                                                       # 35
SKULL = ['Head', 'Jaw']
HORSE = sorted(['Pelvis', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Neck1', 'Neck2', 'Head', 'Ear L', 'Ear R', 'Jaw',
                'Reins_Bn_Head_R', 'Reins_Bn_Head_L', 'Reins_Bn_Neck_R', 'Reins_Bn_Neck_L', 'Reins_Bn_Hand_L', 'Reins_Bn_Hand_R',
                'Tail01', 'Tail02', 'Tail03', 'Tail04', 'Tail05']
               + [s + n for s in ('L ', 'R ') for n in ('Clavicle', 'UpperArm', 'Forearm', 'Hand', 'Finger0', 'Thigh', 'Calf',
                                                        'HorseLink', 'Foot', 'Toe0')])                               # 42

_TURRET = {'base': ((SA1, 661), (SA1, 761)), 'body': ((SA1, 675), (SA1, 811)), 'barrel': ((SA1, 674), (SA1, 823)), 'gun': ((SA1, 778), (SA1, 778))}
_MINIGUN = {'base': ((SA1, 671), (SA1, 482)), 'swivel': ((SA1, 673), (SA1, 638)), 'gun': ((SA1, 670), (SA1, 725)), 'drum': ((SA1, 672), (SA1, 775))}
_ORB = {'orb': ((SA1, 525), None)}
_GUN_2089 = (SA1, 480, 'Enemy Gun 2089')

# Per base. What a pack may read (docs/packs.md prints this table):
#   slot       the one slot an enemy on this base may fill
#   bones      bone names its skinned mesh may use (None: no skinned mesh, the enemy is made of static parts)
#   submeshes  submeshes of the stock skinned mesh: what "stock:keep" materials must match
#   guns       gun modes: 'main' (the one gun the enemy aims, with a new muzzle position), 'swap' (every stock
#              gun mesh on the prefab, muzzle unchanged)
#   shield     material roles of the shield mesh's submeshes, in order
#   parts      {part: material roles of its submeshes, in order}
#   mount      bone names of the second skinned mesh (the mount) and its stock submesh count
#   ragdoll    'own' (a ragdoll of its own is cloned), 'share' (it must name the enemy whose ragdoll it uses),
#              'either'
#   death      death options that may be asked for: 'detach', 'cubes'
# What only the kit reads: `set` (the stock set whose slot holds the prefab), live / rag (the stock Enemy and
# Ragdoll scripts), src_mesh / rag_mesh, objects (object count of the live and of the ragdoll prefab), and the
# stock meshes behind gun, shield, mount and parts.
BASES = {
    'henchman_1sh': dict(slot='Normal', set='Normal', live=44119, rag=45548, src_mesh=651, rag_mesh=651, objects=(302, 212),
                         bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=['detach', 'cubes']),
    'henchman_2sh': dict(slot='Tough', set='Normal', live=43512, rag=44556, src_mesh=655, rag_mesh=655, objects=(302, 212),
                         bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=['detach', 'cubes']),
    'henchman_4sh': dict(slot='Heavy', set='Normal', live=43813, rag=43402, src_mesh=658, rag_mesh=658, objects=(302, 212),
                         bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=['detach', 'cubes']),
    'flying_skull': dict(slot='FlyingBomb', set='Normal', live=44587, rag=41864, src_mesh=584, rag_mesh=584, objects=(60, 17),
                         bones=SKULL, submeshes=3, guns=[], ragdoll='own', death=['detach'], rig='skull'),
    'henchman_shield': dict(slot='Shield', set='Normal', live=44529, rag=41070, src_mesh=658, rag_mesh=514, objects=(303, 658),
                            bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=[],
                            shield=['glow', 'body'], shield_src=(847, 'riot_shield_modern')),
    'henchman_trap': dict(slot='Trap', set='Normal', live=39194, rag=45548, src_mesh=651, rag_mesh=None, objects=(329, 0),
                          bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='share', death=[],
                          parts={'orb': ['body', 'glow']}, statics=_ORB),
    'turret': dict(slot='Turret', set='Normal', live=41539, rag=45078, objects=(74, 61), bones=None, guns=[], ragdoll='own', death=[],
                   parts={'base': ['body'], 'body': ['body', 'glow'], 'barrel': ['body', 'glow'], 'gun': ['glow']}, statics=_TURRET),
    'turret_minigun': dict(slot='MinigunTurret', set='Normal', live=43031, rag=43798, objects=(80, 72), bones=None, guns=[], ragdoll='own', death=[],
                           parts={'base': ['glow', 'body'], 'swivel': ['body'], 'gun': ['body', 'glow'], 'drum': ['glow', 'body']}, statics=_MINIGUN),
    'robot_1sh': dict(slot='Normal', set='Robots', live=42185, rag=44267, src_mesh=653, rag_mesh=653, objects=(252, 162),
                      bones=ROBOT, submeshes=2, guns=['swap'], ragdoll='own', death=['detach', 'cubes']),
    'robot_2sh': dict(slot='Tough', set='Robots', live=44027, rag=45371, src_mesh=647, rag_mesh=647, objects=(263, 162),
                      bones=ROBOT_2SH, submeshes=2, guns=['swap'], ragdoll='own', death=['detach', 'cubes']),
    'robot_4sh': dict(slot='Heavy', set='Robots', live=44210, rag=39887, src_mesh=648, rag_mesh=648, objects=(263, 162),
                      bones=ROBOT_4SH, submeshes=2, guns=['swap'], ragdoll='own', death=['detach', 'cubes']),
    'robot_shield': dict(slot='Shield', set='Robots', live=44916, rag=39242, src_mesh=648, rag_mesh=586, objects=(263, 172),
                         bones=ROBOT_4SH, submeshes=2, guns=['swap'], ragdoll='own', death=[],
                         shield=['body', 'glow'], shield_src=(640, 'riot_shield_2089')),
    'robot_mounted': dict(slot='Mounted', set='Robots', live=45659, rag=44267, src_mesh=653, rag_mesh=653, objects=(340, 162),
                          bones=ROBOT, submeshes=2, guns=['main', 'swap'], gun_src=_GUN_2089, ragdoll='either', death=['detach'],
                          mount=dict(bones=HORSE, submeshes=2, mesh=(RES, 519))),
    'robot_trap': dict(slot='Trap', set='Robots', live=42951, rag=44267, src_mesh=653, rag_mesh=None, objects=(271, 0),
                       bones=ROBOT, submeshes=2, guns=['swap'], ragdoll='share', death=[],
                       parts={'orb': ['body', 'glow']}, statics=_ORB),
    # the turrets sit in the same slots of "Robots"
}

# Shots a set may re-shape, by the stock set it is a copy of. Each projectile: the stock Projectile script, its
# art mesh, the number of submeshes of that mesh and the shapes that may be applied to it.
SHOTS = {
    'Normal': dict(projectile=dict(mb=40670, mesh=(RES, 4568), shapes=['slug', 'radial']),
                   cheap=dict(mb=40666, mesh=(RES, 839), shapes=['streak', 'radial']),
                   flash=32528, tint=False),
    'Robots': dict(projectile=dict(mb=39956, mesh=(SA1, 827), shapes=['radial']),
                   cheap=dict(mb=40671, mesh=(SA1, 559), shapes=['radial']),
                   flash=32662, tint=True),
}
# colours of the stock laser material a set based on "Robots" may give its bolts: pack key -> material property
TINTS = {'base': '_Base_Tint', 'tint': '_Tint', 'frame': '_Frame_Tint', 'fresnel': '_Fresnel_Tint', 'emission': '_EmissionColor'}
