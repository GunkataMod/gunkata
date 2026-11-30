"""pack_bases.py - the allow-list an asset pack chooses from. Pure data: the only import is the build description.

A pack never names an object of the game. It names one of the symbols below and the kit looks the objects up
here, then asserts each of them in the player's file before it clones anything. What is here about the game is
identification only: bone names, the order of material slots, object counts. The object ids themselves belong to
one build of the game and come from its description (platforms/quest_1_6_0_2.py, section "pack_bases"); this
file says which stock object each base is, by symbol. See docs/packs.md.

  SLOTS        EnemySet.prefabs index (the game's EnemyType) by the name a pack uses
  STOCK_SETS   the stock enemy sets, and BASED_ON the ones a pack set may be a copy of
  BASES        stock enemy prefabs a pack enemy may be a re-skin of
  SHOTS        per BASED_ON set: its stock projectile / cheap projectile / muzzle flash and their meshes
"""
import platforms

_BUILD = platforms.active()
SLOTS = ['Normal', 'Tough', 'Heavy', 'FlyingBomb', 'MinigunTurret', 'Shield', 'Boss', 'Turret', 'Mounted', 'Trap']
STOCK_SETS = ['Normal', 'Robots', 'Outlaws', 'Targets', 'TheWayHome', 'Majesty', 'Skeletons', 'Fantasy']
BASED_ON = ['Normal', 'Robots']

SA1, RES = _BUILD.file('sa1'), _BUILD.file('res')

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



def _ids(base):
    """The ids of one base in the active build, in the shapes the kit reads: live / rag (pathIDs of the stock Enemy
    and Ragdoll scripts), src_mesh / rag_mesh (pathIDs in sharedassets1), shield_src (pathID, mesh name),
    gun_src (file, pathID, name of the gun transform), mount mesh (file, pathID), statics {part: (live, ragdoll)}."""
    d = _BUILD.base(base); out = {'live': _BUILD.obj(d['live']), 'rag': _BUILD.obj(d['rag'])}
    for key in ('src_mesh', 'rag_mesh'):
        if key in d: out[key] = _BUILD.obj(d[key]) if d[key] else None
    if 'shield_src' in d: out['shield_src'] = (_BUILD.obj(d['shield_src']), _BUILD.name(d['shield_src']))
    if 'gun_src' in d: out['gun_src'] = _BUILD.ref(d['gun_src'][0]) + (d['gun_src'][1],)
    if 'mount_mesh' in d: out['mount_mesh'] = _BUILD.ref(d['mount_mesh'])
    if 'statics' in d: out['statics'] = {part: tuple(_BUILD.ref(x) if x else None for x in pair) for part, pair in d['statics'].items()}
    return out


def _base(name, mount=None, **structure):
    """One BASES entry: the build's ids for `name` and what holds for the prefab whatever its ids are."""
    ids = _ids(name); mesh = ids.pop('mount_mesh', None)
    if mount is not None: structure['mount'] = dict(mount, mesh=mesh)
    return dict(structure, **ids)


def _shot(set_name, which, shapes):
    d = _BUILD.shot(set_name)[which]
    return dict(mb=_BUILD.obj(d['mb']), mesh=_BUILD.ref(d['mesh']), shapes=shapes)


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
# What only the kit reads: `set` (the stock set whose slot holds the prefab), objects (object count of the live and
# of the ragdoll prefab), and what _ids() adds from the build description: live / rag (the stock Enemy and Ragdoll
# scripts), src_mesh / rag_mesh and the stock meshes behind gun, shield, mount and parts.
BASES = {
    'henchman_1sh': _base('henchman_1sh', slot='Normal', set='Normal', objects=(302, 212),
                         bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=['detach', 'cubes']),
    'henchman_2sh': _base('henchman_2sh', slot='Tough', set='Normal', objects=(302, 212),
                         bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=['detach', 'cubes']),
    'henchman_4sh': _base('henchman_4sh', slot='Heavy', set='Normal', objects=(302, 212),
                         bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=['detach', 'cubes']),
    'flying_skull': _base('flying_skull', slot='FlyingBomb', set='Normal', objects=(60, 17),
                         bones=SKULL, submeshes=3, guns=[], ragdoll='own', death=['detach'], rig='skull'),
    'henchman_shield': _base('henchman_shield', slot='Shield', set='Normal', objects=(303, 658),
                            bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='own', death=[],
                            shield=['glow', 'body']),
    'henchman_trap': _base('henchman_trap', slot='Trap', set='Normal', objects=(329, 0),
                          bones=HENCHMAN, submeshes=2, guns=['main'], ragdoll='share', death=[],
                          parts={'orb': ['body', 'glow']}),
    'turret': _base('turret', slot='Turret', set='Normal', objects=(74, 61), bones=None, guns=[], ragdoll='own', death=[],
                   parts={'base': ['body'], 'body': ['body', 'glow'], 'barrel': ['body', 'glow'], 'gun': ['glow']}),
    'turret_minigun': _base('turret_minigun', slot='MinigunTurret', set='Normal', objects=(80, 72), bones=None, guns=[], ragdoll='own', death=[],
                           parts={'base': ['glow', 'body'], 'swivel': ['body'], 'gun': ['body', 'glow'], 'drum': ['glow', 'body']}),
    'robot_1sh': _base('robot_1sh', slot='Normal', set='Robots', objects=(252, 162),
                      bones=ROBOT, submeshes=2, guns=['swap'], ragdoll='own', death=['detach', 'cubes']),
    'robot_2sh': _base('robot_2sh', slot='Tough', set='Robots', objects=(263, 162),
                      bones=ROBOT_2SH, submeshes=2, guns=['swap'], ragdoll='own', death=['detach', 'cubes']),
    'robot_4sh': _base('robot_4sh', slot='Heavy', set='Robots', objects=(263, 162),
                      bones=ROBOT_4SH, submeshes=2, guns=['swap'], ragdoll='own', death=['detach', 'cubes']),
    'robot_shield': _base('robot_shield', slot='Shield', set='Robots', objects=(263, 172),
                         bones=ROBOT_4SH, submeshes=2, guns=['swap'], ragdoll='own', death=[],
                         shield=['body', 'glow']),
    'robot_mounted': _base('robot_mounted', slot='Mounted', set='Robots', objects=(340, 162),
                          bones=ROBOT, submeshes=2, guns=['main', 'swap'], ragdoll='either', death=['detach'],
                          mount=dict(bones=HORSE, submeshes=2)),
    'robot_trap': _base('robot_trap', slot='Trap', set='Robots', objects=(271, 0),
                       bones=ROBOT, submeshes=2, guns=['swap'], ragdoll='share', death=[],
                       parts={'orb': ['body', 'glow']}),
    # the turrets sit in the same slots of "Robots"
}

# Shots a set may re-shape, by the stock set it is a copy of. Each projectile: the stock Projectile script, its
# art mesh, the number of submeshes of that mesh and the shapes that may be applied to it.
SHOTS = {
    'Normal': dict(projectile=_shot('Normal', 'projectile', ['slug', 'radial']), cheap=_shot('Normal', 'cheap', ['streak', 'radial']),
                   flash=_BUILD.obj(_BUILD.shot('Normal')['flash']), tint=False),
    'Robots': dict(projectile=_shot('Robots', 'projectile', ['radial']), cheap=_shot('Robots', 'cheap', ['radial']),
                   flash=_BUILD.obj(_BUILD.shot('Robots')['flash']), tint=True),
}
# colours of the stock laser material a set based on "Robots" may give its bolts: pack key -> material property
TINTS = {'base': '_Base_Tint', 'tint': '_Tint', 'frame': '_Frame_Tint', 'fresnel': '_Fresnel_Tint', 'emission': '_EmissionColor'}
