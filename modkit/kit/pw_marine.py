#!/usr/bin/env python3
"""pw_marine.py - ADDITIVE enemy sets "Marines" and "Programs" for Pistol Whip (Quest, 1.6.0.2). Local files only.

  python pw_marine.py preview [original.obb] [--model all|marine|sergeant|warlord|skull|shield|program] [--png-dir DIR]
                              [--no-colours]      (PNGs go to modkit/preview/)
  python pw_marine.py build   <original.obb> <out.obb> [--work DIR] [--no-boltgun] [--no-kit]
  python pw_marine.py verify  <original.obb> <out.obb> [--work DIR]

SINCE KIT 0.8 A BUILD DOES NOT RUN THE MODEL CODE OR THE TABLES IN THIS FILE. The two sets are asset packs
(modkit/packs/, written once from this code by modkit/tools/export_packs.py) and pw_packs.py applies them, as it
applies any pack. What a build still uses from here is the cloning machinery, which is pack-agnostic: resolve,
clone_tree / clone_model, remap_script and the pinned script layouts, recolour_script, the EnemyDB / RagdollDB
parsers, read_skeleton. What is kept for other callers: the geometry builders and MODELS (the export tool, the
desktop previews in tools/enemy_models.py), and add_marine_set / verify_marine_set, the kit's path before packs,
which `verify` runs on a default build as an independent check that the packs are what this code generates.

Imports pw_modkit.py (same folder) for its helpers and pw_meshpatch.py. Geometry comes from the kit's pinned
copy of the gunkata model code (pinned_models.imperium.marine(), modelkit shapes).

What add_marine_set(bf) puts into sharedassets1.assets (everything stock keeps its bytes and its index); the table
MODELS lists them. Every model is a clone of a stock live prefab and of its ragdoll prefab whose
SkinnedMeshRenderer gets a new mesh built on the stock mesh's bind poses with every vertex on ONE bone, so the
stock Avatar, AnimatorController, clips, hit capsules and scripts drive it as they are:
  set "Marines" (copy of "Normal"):
    slot 0 Normal      Enemy_Marine_1SH    <- Enemy_Henchmen_1SH     trooper, root scale 1.15
    slot 1 Tough       Enemy_Marine_2SH    <- Enemy_Henchmen_2SH     sergeant: crest, lit pauldron, power sword; 1.08
    slot 2 Heavy       Enemy_Marine_4SH    <- Enemy_Henchmen_4SH     warlord: bare head in a high collar, layered
                                                                     pauldrons, chest eye, cloak, power claw; 1.08
    slot 3 FlyingBomb  Enemy_ServoSkull    <- Enemy_FlyingSkull      servo-skull (2 bones: Head, Jaw)
    slot 5 Shield      Enemy_Marine_Shield <- Enemy_Henchmen_Shield  trooper + storm shield (static mesh swapped in
                                                                     the shield's MeshFilter, hitbox untouched); 1.08
    slots 4, 6, 7, 8, 9 (turrets, boss, mounted, trap): the stock prefabs of "Normal".
  set "Programs" (copy of "Robots"):
    slot 0 Normal      Enemy_Program_1SH   <- Enemy_2089_1Shot       neon-circuit humanoid; other slots stock.
  Static meshes: "EnemyBoltgun" (x0.72), "EnemyBoltgun_92" (the warlord's, x0.92) for the "Enemy Gun" MeshFilter
  (the game re-parents and aims that transform itself; its renderer is also the fire indicator), "EnemyStormShield".
  EnemyDatabase "EnemyDB": sets 8 and 9 appended. RagdollDatabase "RagdollDB": one profile per model appended
  (RagdollManager looks ragdolls up by live prefab GameObject).
level.pw: "enemySet": "Marines" / "enemySet": "Programs".
"""
import sys, os, struct, argparse, zipfile, time, copy, hashlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = HERE
sys.path.insert(0, HERE)
import pw_modkit as K                                            # noqa: E402  (read only, never edited)
sys.modules.setdefault('pw_marine', sys.modules[__name__])       # pw_models imports this module by name

U = struct.unpack_from
SA1, RES = K.SA1, K.RES

ENEMY_DB, ENEMY_SETS_AT = 38037, 1448        # MonoBehaviour "EnemyDB" (EnemyDatabase); offset of enemySets count (stock)
POOL_AT, POOL_STOCK = 388, 12                # EnemyDatabase.projectilePoolSizes: count, then 20-byte entries
#                                              (PPtr<Projectile> prefab, int size, int 1). pw_fx may append entries,
#                                              which moves enemySets: use sets_at(raw), never the constant, on a built file
RAGDOLL_DB = 38098                           # MonoBehaviour "RagdollDB" (RagdollDatabase), profiles count at body
STOCK_SETS = ['Normal', 'Robots', 'Outlaws', 'Targets', 'TheWayHome', 'Majesty', 'Skeletons', 'Fantasy']
NEW_SETS = [('Marines', 'Normal'), ('Programs', 'Robots')]      # (new set, stock set it is a copy of)
SRC_GUN_MESH = 883                           # EnemyGun (resources.assets)
SRC_SHIELD_MESH = 847                        # riot_shield_modern (sharedassets1), MeshFilter under Left_gun_jnt/Shield
GUN_NAME, SHIELD_NAME = 'EnemyBoltgun', 'EnemyStormShield'
ROOT_SCALE = 1.15                            # localScale of the root Transform of the trooper clones (live and ragdoll)
TALL_SCALE = 1.08                            # the same for the Marines on the taller 2SH / 4SH skeletons
SERGEANT_SCALE = 1.12                        # the two-shot sergeant: a little larger again than the one-shot trooper
MUZZLE0 = (0.0, 0.135, 0.60)                 # bolter muzzle in "Enemy Gun" space at gun scale 1
MAX_TRIS = 3000                              # skinned mesh + its gun, per model (stock: 1.4k..4.4k)

# One entry per re-skinned enemy. live / rag = pathIDs of the stock Enemy and Ragdoll MonoBehaviours that are cloned
# (everything else is looked up from them and asserted). slot = index in EnemySet.prefabs (the EnemyType enum:
# 0 Normal, 1 Tough, 2 ChuckNorris/Heavy, 3 FlyingBomb, 4 Minigun Turret, 5 Shield, 6 Boss, 7 Normal Turret,
# 8 Mounted, 9 Trap). src_mesh / rag_mesh = the mesh of the one SkinnedMeshRenderer that gets the new mesh.
MODELS = [
    dict(key='marine', main='Blue', set='Marines', slot=0, live=44119, rag=45548, src_mesh=651, rag_mesh=651, objects=(302, 212),
         mesh='enm_1SH_Marine_geo', live_name='Enemy_Marine_1SH', rag_name='Ragdoll_Enemy_Marine_1SH',
         gun=0.72, scale=ROOT_SCALE, png='marine_bind.png'),
    dict(key='sergeant', main='Blue', set='Marines', slot=1, live=43512, rag=44556, src_mesh=655, rag_mesh=655, objects=(302, 212),
         mesh='enm_2SH_MarineSergeant_geo', live_name='Enemy_Marine_2SH', rag_name='Ragdoll_Enemy_Marine_2SH',
         gun=0.72, scale=SERGEANT_SCALE, png='sergeant_bind.png'),
    dict(key='warlord', main='Blue', set='Marines', slot=2, live=43813, rag=43402, src_mesh=658, rag_mesh=658, objects=(302, 212),
         mesh='enm_4SH_MarineWarlord_geo', live_name='Enemy_Marine_4SH', rag_name='Ragdoll_Enemy_Marine_4SH',
         gun=0.92, scale=TALL_SCALE, png='heavy_bind.png'),
    dict(key='skull', rig='skull', order=['glow', 'Bone', 'GlowRed'], main=None, set='Marines', slot=3, live=44587, rag=41864, src_mesh=584, rag_mesh=584, objects=(60, 17),
         mesh='Enemy_ServoSkull', live_name='Enemy_ServoSkull', rag_name='Ragdoll_ServoSkull',
         gun=None, scale=1.0, png='servoskull.png'),
    dict(key='shield', main='Blue', set='Marines', slot=5, live=44529, rag=41070, src_mesh=658, rag_mesh=514, objects=(303, 658),
         mesh='enm_Shield_Marine_geo', live_name='Enemy_Marine_Shield', rag_name='Ragdoll_Enemy_Marine_Shield',
         gun=0.72, shield='storm', scale=TALL_SCALE, png='shield_bind.png'),
    dict(key='program', main='Black', set='Programs', slot=0, gun_swap=True, live=42185, rag=44267, src_mesh=653, rag_mesh=653, objects=(252, 162),
         mesh='enm_1SH_Program_geo', live_name='Enemy_Program_1SH', rag_name='Ragdoll_Enemy_Program_1SH',
         gun=None, scale=1.0, png='program_bind.png'),
    # ---- out6: the slots that were still stock. Optional keys:
    #   parts      geometry builder (default: key)          kind='static'  no skinned mesh, only static parts
    #   from_set   the stock set whose slot holds `live` when it is not the set this one is a copy of
    #   rag_share  key of the model whose ragdoll clone is registered for this one too (as stock does for mounted
    #              and trap enemies); no ragdoll is cloned then (objects[1] == 0)
    #   legacy     keep the two stock materials of the renderer (the trap enemies' glitch material is their cue)
    #   gun_src    (file, stock gun mesh, name of the gun transform) when it is not the Henchman's "Enemy Gun"
    #   mount      second SkinnedMeshRenderer of a mounted enemy (the horse): its stock mesh, builder and materials
    #   statics    name of a pw_models.TURRETS entry + {part: (live stock mesh, ragdoll stock mesh)}
    #   glow       material slot for the 'glow' submesh of static parts (default: the stock palette glow)
    #   gun_swap   every MeshFilter that holds a stock enemy gun (ARC_SRC) gets the Programs' own pistol mesh; the gun
    #              transforms, Muzzle and the gun glow material stay (gun = scale is the Marines' boltgun instead)
    dict(key='assault', parts='assault', main='Blue', set='Marines', slot=8, from_set='Robots', live=45659, rag=44267, src_mesh=653, rag_mesh=653,
         objects=(340, 162), mesh='enm_Assault_Marine_geo', live_name='Enemy_Marine_Assault', rag_name='Ragdoll_Enemy_Marine_Assault',
         gun=0.72, gun_src=(SA1, 480, 'Enemy Gun 2089'), scale=SERGEANT_SCALE, png='assault_bind.png',
         mount=dict(mesh=(RES, 519), build='hidden', name='Mount_Hidden', order=None)),
    dict(key='mtrap', parts='marine', legacy=True, main=None, set='Marines', slot=9, live=39194, rag=45548, rag_share='marine', src_mesh=651, rag_mesh=None,
         objects=(329, 0), mesh='enm_Trap_Marine_geo', live_name='Enemy_Glitch_Marine_1SH', rag_name=None, gun=0.72, scale=ROOT_SCALE, png='trap_marine_bind.png',
         statics=('cog_orb', {'orb': ((SA1, 525), None)})),
    dict(key='tarantula', kind='static', main='Blue', set='Marines', slot=7, live=41539, rag=45078, objects=(74, 61), mesh=None,
         live_name='Enemy_Marine_Tarantula', rag_name='Ragdoll_Enemy_Marine_Tarantula', gun=None, scale=1.0, png='tarantula.png',
         statics=('tarantula', {'base': ((SA1, 661), (SA1, 761)), 'body': ((SA1, 675), (SA1, 811)), 'barrel': ((SA1, 674), (SA1, 823)), 'gun': ((SA1, 778), (SA1, 778))})),
    dict(key='bastion', kind='static', main='Blue', set='Marines', slot=4, live=43031, rag=43798, objects=(80, 72), mesh=None,
         live_name='Enemy_Marine_Bastion', rag_name='Ragdoll_Enemy_Marine_Bastion', gun=None, scale=1.0, png='bastion.png',
         statics=('bastion', {'base': ((SA1, 671), (SA1, 482)), 'swivel': ((SA1, 673), (SA1, 638)), 'gun': ((SA1, 670), (SA1, 725)), 'drum': ((SA1, 672), (SA1, 775))})),
    dict(key='ptough', main='Black', set='Programs', slot=1, gun_swap=True, live=44027, rag=45371, src_mesh=647, rag_mesh=647, objects=(263, 162),
         mesh='enm_2SH_Program_geo', live_name='Enemy_Program_2SH', rag_name='Ragdoll_Enemy_Program_2SH', gun=None, scale=1.06, png='program_tough_bind.png'),
    dict(key='pheavy', main='Black', set='Programs', slot=2, gun_swap=True, live=44210, rag=39887, src_mesh=648, rag_mesh=648, objects=(263, 162),
         mesh='enm_4SH_Program_geo', live_name='Enemy_Program_4SH', rag_name='Ragdoll_Enemy_Program_4SH', gun=None, scale=1.12, png='program_heavy_bind.png'),
    dict(key='bit', rig='skull', order=['glow', 'Black', 'GlowOrange'], main=None, set='Programs', slot=3, live=44587, rag=41864, src_mesh=584, rag_mesh=584, objects=(60, 17),
         mesh='Enemy_ProgramBit', live_name='Enemy_ProgramBit', rag_name='Ragdoll_ProgramBit', gun=None, scale=1.0, png='program_bit.png'),
    dict(key='pshield', main='Black', set='Programs', slot=5, gun_swap=True, live=44916, rag=39242, src_mesh=648, rag_mesh=586, objects=(263, 172),
         mesh='enm_Shield_Program_geo', live_name='Enemy_Program_Shield', rag_name='Ragdoll_Enemy_Program_Shield', gun=None, shield='hardlight', shield_glow='GlowOrange', scale=1.0,
         png='program_shield_bind.png'),
    dict(key='cycle', parts='program', main='Black', set='Programs', slot=8, gun_swap=True, live=45659, rag=44267, rag_share='program', src_mesh=653, rag_mesh=None,
         objects=(340, 0), mesh='enm_Rider_Program_geo', live_name='Enemy_Program_Cycle', rag_name=None, gun=None, scale=1.0, png='program_cycle.png',
         mount=dict(mesh=(RES, 519), build='cycle', name='LightCycle_geo', order=['main', 'GlowOrange', 'glow'])),
    dict(key='ptrap', parts='program', legacy=True, main=None, set='Programs', slot=9, gun_swap=True, live=42951, rag=44267, rag_share='program', src_mesh=653, rag_mesh=None,
         objects=(271, 0), mesh='enm_Trap_Program_geo', live_name='Enemy_Glitch_Program_1SH', rag_name=None, gun=None, scale=1.0, png='trap_program_bind.png',
         statics=('cube_orb', {'orb': ((SA1, 525), None)})),
    dict(key='pylon', kind='static', main='Black', glow='GlowOrange', set='Programs', slot=7, live=41539, rag=45078, objects=(74, 61), mesh=None,
         live_name='Enemy_Program_Pylon', rag_name='Ragdoll_Enemy_Program_Pylon', gun=None, scale=1.0, png='pylon.png',
         statics=('pylon', {'base': ((SA1, 661), (SA1, 761)), 'body': ((SA1, 675), (SA1, 811)), 'barrel': ((SA1, 674), (SA1, 823)), 'gun': ((SA1, 778), (SA1, 778))})),
    dict(key='spire', kind='static', main='Black', glow='GlowOrange', set='Programs', slot=4, live=43031, rag=43798, objects=(80, 72), mesh=None,
         live_name='Enemy_Program_Spire', rag_name='Ragdoll_Enemy_Program_Spire', gun=None, scale=1.0, png='spire.png',
         statics=('spire', {'base': ((SA1, 671), (SA1, 482)), 'swivel': ((SA1, 673), (SA1, 638)), 'gun': ((SA1, 670), (SA1, 725)), 'drum': ((SA1, 672), (SA1, 775))})),
]
MODEL = {m['key']: m for m in MODELS}
is_static = lambda m: m.get('kind') == 'static'
is_skull = lambda m: m.get('rig') == 'skull'
own_rag = lambda m: not m.get('rag_share')                      # does the model clone a ragdoll of its own?
SLOTS_LEFT_STOCK = {'Marines': [6], 'Programs': [6]}            # Boss: see NOTES (not reachable from a remix chart)

# ---- coloured enemies (add_marine_set(colours=True)). Fixed-colour clones of the stock enemy materials: same
# shaders, so the spawn/death dissolve and the hit flash keep working; they are NOT LiveMaterial entries of
# SceneAppearanceManager, so the level palette never writes them (see NOTES). Per colour: the material and the
# dissolve material SkinnedDissolve swaps in. Lit colours = _HueMaster (edge light = (r, g, b) below).
SRC_BODY, SRC_GLOW = 65, 67                  # (DoNotEdit)LiveMat_Enemies / LiveMat_EnemyGlow (resources.assets)
SRC_BODY_DIS, SRC_GLOW_DIS = 12, 26          # LiveMat_EnemiesDissolve / LiveMat_EnemyGlowDissolve (sharedassets1)
SRC_SHIELDED = 23                            # LiveMat_Enemies_Shielded (sharedassets1), Killable.ShieldedMaterials[0]
ENEMY_SHADERS = {'body': ('globalgamemanagers.assets', 112), 'body_dis': ('globalgamemanagers.assets', 79),
                 'glow': ('globalgamemanagers.assets', 111), 'glow_dis': ('globalgamemanagers.assets', 87)}
EDGE_MIX = 0.5                               # _Edgelight_Tint of a lit colour = the colour mixed this far to white
ENEMY_PAINTS = [('Blue', (0.10, 0.22, 0.80), None), ('Gold', (0.85, 0.60, 0.15), None), ('Bone', (0.85, 0.80, 0.66), None),
                ('Red', (0.60, 0.05, 0.04), None), ('Black', (0.02, 0.02, 0.025), (1.0, 0.30, 0.04))]
ENEMY_GLOWS = [('GlowRed', (1.0, 0.08, 0.04)), ('GlowOrange', (1.0, 0.38, 0.05)), ('GlowWhite', (1.0, 0.92, 0.55))]
ENEMY_COLOURS = {n: c for n, c, _ in ENEMY_PAINTS}; ENEMY_COLOURS.update(dict(ENEMY_GLOWS))
MAT_NAME = lambda n: ('EnemyPaint_' + n) if n in dict((a, b) for a, b, _ in ENEMY_PAINTS) else 'EnemyGlow_' + n[4:]
# geometry keys -> submesh. Without colours: the stock two (skull: three) submeshes. With colours: one submesh per
# material; 'glow' is always the STOCK palette glow (chest device, blades, visor: what makes an enemy stand out).
LEGACY_SUB = {'armour': 0, 'trim': 0, 'bone': 0, 'red': 0, 'glow': 1, 'trimg': 1, 'redg': 1, 'lens': 1, 'circuit': 1,
              'rim': 1, 'sk_glow': 0, 'sk_lens': 0, 'sk_bone': 1, 'sk_spark': 2, 'flame': 1, 'circuit2': 1, 'circuit4': 1,
              'bit_eye': 0, 'bit_body': 1, 'bit_ring': 2}
COLOUR_SLOT = {'armour': 'main', 'glow': 'glow', 'trim': 'Gold', 'trimg': 'Gold', 'bone': 'Bone', 'red': 'Red',
               'redg': 'Red', 'lens': 'GlowRed', 'circuit': 'GlowOrange', 'rim': 'GlowRed', 'sk_glow': 'glow',
               'sk_spark': 'glow', 'sk_bone': 'Bone', 'sk_lens': 'GlowRed', 'flame': 'GlowOrange', 'circuit2': 'GlowRed',
               'circuit4': 'GlowWhite', 'bit_eye': 'glow', 'bit_body': 'Black', 'bit_ring': 'GlowOrange'}


def submesh_slots(m, parts, colours):
    """-> (material slot per submesh or None for the stock materials, {geometry key: submesh index}).
    Slot = 'glow' (stock LiveMat_EnemyGlow) or a name from ENEMY_PAINTS / ENEMY_GLOWS. Submesh 1 of a humanoid stays
    the stock glow, as in the stock prefabs (Killable.ShieldedMaterials is indexed the same way)."""
    keys = sorted({k for _, k, _ in parts})
    if not colours or m.get('legacy'): return None, {k: LEGACY_SUB[k] for k in keys}
    used = {COLOUR_SLOT[k] for k in keys}
    order = m.get('order') or ['main', 'glow'] + [c for c in ('Gold', 'Bone', 'Red', 'GlowRed', 'GlowOrange', 'GlowWhite') if c in used]
    assert used <= set(order), (m['key'], used, order)
    return [m['main'] if c == 'main' else c for c in order], {k: order.index(COLOUR_SLOT[k]) for k in keys}
GUN_SCALES = sorted({m['gun'] for m in MODELS if m['gun']})
GUN_SRC = (RES, SRC_GUN_MESH, 'Enemy Gun')                      # default m['gun_src']
ARC_SRC = [(RES, SRC_GUN_MESH), (SA1, 480)]                     # EnemyGun, EnemyGun_2089: the stock guns on the robot prefabs
ARC_NAME = 'EnemyArcPistol'
# shields: m['shield'] -> (stock mesh under <hand>_gun_jnt/Shield, new mesh name, builder of [submesh 0, submesh 1])
SHIELDS = {'storm': (SRC_SHIELD_MESH, 'riot_shield_modern', SHIELD_NAME, lambda: storm_shield_triangles()),
           'hardlight': (640, 'riot_shield_2089', 'EnemyHardLightShield', lambda: _models().hardlight_shield())}
SHIELD_KINDS = sorted({m['shield'] for m in MODELS if m.get('shield')})

# script classes on the prefabs, identified by the m_Script of one known object each. The same-prefab PPtr offsets of
# each are pinned in expected_pptrs (found by scanning, checked against the il2cpp field lists, see NOTES):
#   Enemy (1248 bytes): m_GameObject | 13 shield GameObjects | shield SMR | 13 TargetableObjects | Left/Right gun
#          holder, GunTransform | 11 ragdollBones | enableOnSpawn[0] | anim | muzzle | fireIndicatorRenderer |
#          dissolve | avatarSkinnedMeshRenderer | 11 bodyParts | 5 playerKillers
SCRIPT_REFS = {'Enemy': 44119, 'SkinnedDissolve': 38939, 'PassAnimateIKMessage': 42430, 'MeleeBodyPart': 42135,
               'TargetableObject': 38985, 'PlayerKiller': 38982, 'AkGameObj': 41669, 'Ragdoll': 45548, 'AkAmbient': 45183,
               # out6: the classes of the turrets, the mounted and the trap enemies
               'UnskinnedEnemy': 41539, 'TurretAim': 39726, 'UnskinnedDissolve': 41061, 'PooledParticleSystem': 39598,
               'EnemyMounted': 45659, 'TrapEnemy': 39194, 'TrapMeleeBodyPart': 39883, 'GlitchTargetPositioner': 44326,
               'LookAtPlayer': 40333}
# Same-prefab PPtr offsets of those classes, by serialized size. Derived by scanning every instance in the enemy and
# ragdoll prefabs of 1.6.0.2 (one offset list per class and size, except UnskinnedEnemy 820 which has a second
# variant on the shooting-range Targets that the kit never clones) and read against the il2cpp field order:
#   Killable prefix (as Enemy): m_GameObject | ShieldEffects[] | ShieldMaterialSwapTarget | PFXOnShieldDown |
#     targetables[]; then Enemy: gun holders, GunTransform | ragdollBones[] | enableOnSpawn[0] | anim | muzzle |
#     fireIndicatorRenderer | dissolve | avatarSkinnedMeshRenderer | bodyParts[] | playerKillers[];
#   UnskinnedEnemy adds centerBone | meshRenderers[] | AssignedCenterBodyPart (no anim / avatar renderer; the minigun
#     has no fireIndicatorRenderer); EnemyMounted adds Mountie[2] | Mount[1] | MountAnimator; TrapEnemy has 14
#     targetables and 12 body parts (the floating target) and adds glitchTrapManager;
#   TurretAim: muzzle | horizontalPivot | verticalPivot | (pitchMin, pitchMax) | enemy.
PINNED = {
    ('UnskinnedEnemy', 820): [0, 80, 92, 120, 132, 148, 160, 172, 328, 340, 352, 368, 408, 480, 592, 620, 632, 644, 660, 672, 684, 744, 760, 772, 784, 808],
    ('UnskinnedEnemy', 880): [0, 80, 92, 120, 132, 148, 160, 172, 184, 340, 352, 364, 376, 392, 432, 616, 644, 656, 668, 680, 696, 708, 720, 732, 792, 808, 820, 832, 844, 868],
    ('TurretAim', 88): [0, 32, 44, 56, 76],
    ('PooledParticleSystem', 44): [0, 32],
    ('EnemyMounted', 1344): ([0] + [80 + 12 * i for i in range(13)] + [264] + [292 + 12 * i for i in range(13)] + [616, 628, 640]
                             + [656 + 12 * i for i in range(11)] + [792, 816, 832, 904, 1016, 1028]
                             + [1044 + 12 * i for i in range(11)] + [1180 + 12 * i for i in range(5)] + [1292, 1304, 1320, 1332]),
    ('TrapEnemy', 1296): ([0] + [80 + 12 * i for i in range(13)] + [264] + [292 + 12 * i for i in range(14)] + [588, 600, 612]
                          + [628 + 12 * i for i in range(12)] + [776, 800, 816, 1000, 1012]
                          + [1028 + 12 * i for i in range(12)] + [1176 + 12 * i for i in range(5)] + [1284]),
    ('TrapEnemy', 1284): ([0] + [80 + 12 * i for i in range(13)] + [264] + [292 + 12 * i for i in range(14)] + [588, 600, 612]
                          + [628 + 12 * i for i in range(11)] + [764, 788, 804, 876, 988, 1000]
                          + [1016 + 12 * i for i in range(12)] + [1164 + 12 * i for i in range(5)] + [1272]),
    ('GlitchTargetPositioner', 120): [0, 36, 48, 60, 72, 84, 96, 108],
    ('LookAtPlayer', 44): [0],
}
KILLABLE_KINDS = ('Enemy', 'EnemyMounted', 'TrapEnemy')         # humanoids: Killable.ShieldedMaterials (count) at 236
ENEMY_PPTRS = {
    1248: ([0] + [80 + 12 * i for i in range(13)] + [264] + [292 + 12 * i for i in range(13)] + [576, 588, 600]
           + [616 + 12 * i for i in range(11)] + [752, 776, 792, 864, 976, 988]
           + [1004 + 12 * i for i in range(11)] + [1140 + 12 * i for i in range(5)]),
    # shield henchman: 12 ragdollBones and 12 bodyParts (the shield is one of each)
    1272: ([0] + [80 + 12 * i for i in range(13)] + [264] + [292 + 12 * i for i in range(13)] + [576, 588, 600]
           + [616 + 12 * i for i in range(12)] + [764, 788, 804, 876, 988, 1000]
           + [1016 + 12 * i for i in range(12)] + [1164 + 12 * i for i in range(5)]),
    # flying skull: one of everything
    684: [0, 80, 92, 132, 160, 340, 356, 380, 396, 468, 580, 592, 608, 624],
    # the robot shield enemy that sits (stock) inside Ragdoll_Enemy_Henchmen_Shield
    1308: ([0] + [80 + 12 * i for i in range(13)] + [264] + [292 + 12 * i for i in range(16)] + [588, 600, 612]
           + [628 + 12 * i for i in range(12)] + [776, 800, 816, 888, 1000, 1012]
           + [1028 + 12 * i for i in range(12)] + [1176 + 12 * i for i in range(7)]),
}
NATIVE = {'GameObject', 'Transform', 'MeshFilter', 'MeshRenderer', 'SkinnedMeshRenderer', 'Animator', 'CapsuleCollider',
          'BoxCollider', 'SphereCollider', 'Rigidbody', 'CharacterJoint', 'ParticleSystem', 'ParticleSystemRenderer',
          'MeshCollider'}


def meshpatch():
    return K.import_meshpatch(os.path.join(HOME, 'pw_meshpatch.py'))


# ------------------------------------------------------------------ Marine geometry on the Henchman skeleton
def _node_triangles(node, rot=np.eye(3), at=np.zeros(3), scale=1.0, out=None):
    """{node name: (world origin, {material: (n,3,3) array})} in the model's own space (faces -z)."""
    out = {} if out is None else out
    r = rot @ (np.array(node.rot, float) if node.rot is not None else np.eye(3))
    o = at + rot @ (np.array(node.at, float) * scale)
    s = scale * node.scale
    out[node.name] = (o, {m: o + (np.array(sh.triangles, float).reshape(-1, 3, 3) @ r.T) * s
                          for m, sh in node.shapes.items() if sh.triangles})
    for c in node.children: _node_triangles(c, r, o, s, out)
    return out


def _components(tris):
    """split an (n,3,3) triangle soup into connected solids (shared corner positions)."""
    key = {}; parent = []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    ids = []
    for t in tris:
        row = []
        for p in t:
            k = tuple(np.round(p, 5))
            if k not in key: key[k] = len(parent); parent.append(len(parent))
            row.append(key[k])
        a, b, c = (find(x) for x in row); parent[b] = a; parent[find(c)] = a
        ids.append(row[0])
    roots = [find(i) for i in ids]; out = {}
    for t, r in zip(tris, roots): out.setdefault(r, []).append(t)
    return [np.array(v) for v in out.values()]


def _kit():
    # The kit's own pinned copies (kit/pinned_models/), never the gunkata package: see pinned_models/__init__.py.
    if HERE not in sys.path: sys.path.insert(0, HERE)
    from pinned_models import imperium, modelkit
    return imperium, modelkit


def _models():
    import pw_models
    return pw_models


def _T(sh):
    return np.array(sh.triangles, float).reshape(-1, 3, 3)


def _t(p):
    return tuple(float(x) for x in p)


def _ring(y, rx, rz, n=8, cx=0.0, cz=0.0):
    """horizontal ellipse, first point at the front (+z) half step off the axis so the front is a flat facet"""
    return [(cx + rx * np.sin(a), y, cz + rz * np.cos(a)) for a in (np.arange(n) + .5) * 2 * np.pi / n]


def _arc_band(sh, c, rx, rz, a0, a1, n, y0, y1, thick):
    """a curved wall following an ellipse about the vertical through c. Angle 0 = +z (front), 90 = +x.
    y0 / y1 (bottom / top) may be functions of the angle in degrees."""
    rings = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n; s, co = np.sin(np.radians(a)), np.cos(np.radians(a))
        lo = y0(a) if callable(y0) else y0; hi = y1(a) if callable(y1) else y1
        rings.append([(c[0] + rx * s, lo, c[2] + rz * co), (c[0] + (rx + thick) * s, lo, c[2] + (rz + thick) * co),
                      (c[0] + (rx + thick) * s, hi, c[2] + (rz + thick) * co), (c[0] + rx * s, hi, c[2] + rz * co)])
    sh.hull(rings, caps=abs(a1 - a0) < 359.9)


def _spike(sh, base, tip, r, sides=4):
    sh.tube(_t(base), _t(tip), r, .004, sides=sides)


MARINE_VARIANTS = {   # torso x/z scale, leg scale, pauldron scale, arm radius factor, helmet scale
    'marine': dict(ts=.70, ls=.80, paul=.78, arm=1.0, helm=.88),
    'sergeant': dict(ts=.70, ls=.80, paul=.78, arm=1.0, helm=.88),
    'assault': dict(ts=.70, ls=.80, paul=.78, arm=1.0, helm=.88),
    'shield': dict(ts=.72, ls=.82, paul=.80, arm=1.0, helm=.88),
    'warlord': dict(ts=.84, ls=.90, paul=None, arm=1.22, helm=None),
}


def marine_parts(J, variant='marine'):
    """-> [(bone name, submesh, (n,3,3) triangles in the mesh's bind space)]. J = bind-space joint positions.
    Unity space: +y up, the enemy faces +z, its left is -x. Every part is rigid on one bone. Submesh 0 = armour,
    1 = glow. variant: 'marine' (trooper: all blue, helmeted), 'sergeant' (the two-shot tier, made to read at a
    glance: RED helmet under a tall bone-white transverse crest, a large RED left pauldron, a bone tabard with a red
    cross, a red back banner on a gold pole that stands above the head, power sword at the hip), 'shield' (trooper
    proportions on the taller skeleton), 'warlord' (bare head in a high collar, layered pauldrons on the clavicles,
    chest eye, cloak, power claw), 'assault' (trooper with a jump pack and exhaust flames instead of the backpack,
    for the rider of the mounted enemy)."""
    imperium, modelkit = _kit(); Shape = modelkit.Shape
    BODY, GLOW, INVERT = modelkit.BODY, modelkit.GLOW, modelkit.INVERT
    V = MARINE_VARIANTS[variant]
    nodes = _node_triangles(imperium.marine())
    F = np.array([-1.0, 1.0, -1.0])                               # half turn about y: the model faces -z
    parts = []
    lerp = lambda y, a, b: np.interp(y, a, b)

    def add(bone, sub, sh):
        parts.append((bone, sub, _T(sh)))

    # --- legs and pelvis (node MarineBody). Landmarks of the model -> joints of the skeleton.
    foot, knee, hip = J['LeftFoot'][1], J['LeftLeg'][1], J['LeftUpLeg'][1]
    ya, yb = [0, .13, .66, 1.08, 1.50], [0, foot, knee, hip, hip + .42 * (hip - knee) / .42]
    leg_x, ls = abs(J['LeftUpLeg'][0]) + .085, V['ls']
    for mat, tris in nodes['MarineBody'][1].items():
        for comp in _components(tris * F):
            c = comp.reshape(-1, 3).mean(0)
            if abs(c[0]) < .05:                                   # pelvis block, belt, buckle, tabard
                q = np.stack([comp[..., 0] * .74, (comp[..., 1] - 1.10) * .80 + J['Hips'][1] - .04, comp[..., 2] * .75], -1)
                parts.append(('Hips', 'trim' if mat == GLOW else 'bone' if c[1] < 1.0 else 'armour', q)); continue
            side = np.sign(c[0]); name = 'Left' if side < 0 else 'Right'
            q = np.stack([side * ((np.abs(comp[..., 0]) - .27) * ls + leg_x), lerp(comp[..., 1], ya, yb),
                          comp[..., 2] * ls], -1)
            bone = 'Foot' if c[1] < .20 else 'Leg' if c[1] < .78 else 'UpLeg'
            parts.append((name + bone, 'trim' if mat == GLOW else 'armour', q))

    # --- abdomen, plastron, eagle, gorget, backpack (node MarineTorso)
    o = nodes['MarineTorso'][0] * F
    base = J['Hips'][1] + .07; ts = V['ts']
    ys = .70 if variant == 'marine' else (J['Head'][1] - base) / .79      # gorget top meets the head joint
    tor = lambda x, y, z: np.array([x * ts, y * ys + base, z * ts])       # torso-local (front = +z) -> bind space
    for mat, tris in nodes['MarineTorso'][1].items():
        for comp in _components(tris * F):
            cm = comp.reshape(-1, 3).mean(0) - o
            if variant == 'warlord' and (cm[2] < -.28 or mat != BODY or cm[1] > .68): continue   # no pack, eagle, gorget
            if variant == 'assault' and cm[2] < -.28: continue                                  # the jump pack replaces the backpack
            q = np.stack([comp[..., 0] * ts, (comp[..., 1] - o[1]) * ys + base, comp[..., 2] * ts], -1)
            c = q.reshape(-1, 3).mean(0)
            bone = 'Spine' if c[1] < J['Spine1'][1] - .09 else 'Spine1' if c[1] < J['Spine1'][1] else 'Spine2'
            tag = ('glow' if c[2] > 0 else 'trim') if mat == GLOW else 'trim' if (mat == BODY and cm[1] > .68 and abs(cm[0]) < .05) else 'armour'
            parts.append((bone, tag, q))                              # the chest eagle is the stock glow

    H = J['Head']
    # --- helmet (node MarineHelm) on the head bone
    if V['helm']:
        o = nodes['MarineHelm'][0] * F
        for mat, tris in nodes['MarineHelm'][1].items():
            q = (tris * F - o) * V['helm'] + H + np.array([0, -.005, .0])
            if variant == 'sergeant': parts.append(('Head', 'glow' if mat == INVERT else 'red', q))   # red helmet, lit lenses
            else: parts.append(('Head', 'lens' if mat == INVERT else 'armour', q))

    # --- pauldrons, centred just outside the shoulder joint. Skinned to the clavicles (as the warlord's): they stay
    # put over the shoulder when the arm aims, and the left one is one bone's worth of geometry that pw_fx can break off
    if V['paul']:
        for node in ('MarinePauldronL', 'MarinePauldronR'):
            o = nodes[node][0] * F; side = np.sign(o[0]); name = 'Left' if side < 0 else 'Right'
            centre = J[name + 'Arm'] + np.array([side * .165, .03, .03])
            big = variant == 'sergeant' and name == 'Left'             # the sergeant's left pauldron: 1.3 x, red
            if big: centre = centre + np.array([side * .035, .03, 0])
            for mat, tris in nodes[node][1].items():
                key = 'trimg' if mat == GLOW else 'red' if big else 'armour'
                parts.append((name + 'Shoulder', key, (tris * F - o) * V['paul'] * (1.3 if big else 1.0) + centre))

    # --- arms: rebuilt along the bones (the model's arms are posed around its gun)
    k = V['arm']
    for name in ('Left', 'Right'):
        S, E, W = J[name + 'Arm'], J[name + 'ForeArm'], J[name + 'Hand']
        d = (W - E) / np.linalg.norm(W - E)
        claw = variant == 'warlord' and name == 'Left'
        up, elbow, fore, fist = (Shape() for _ in range(4))
        up.tube(_t(S), _t(E), .10 * k, .09 * k, sides=6)
        elbow.dome(_t(E), (.105 * k,) * 3, sides=6, bands=2, sweep=180)
        if claw:                                                  # oversized gauntlet, four talons
            fore.lathe(_t(E), _t(W), ((0, .11), (.3, .17), (.8, .18), (1, .15)), sides=6)
            fist.tube(_t(W - d * .02), _t(W + d * .17), .17, .15, sides=6)
            u = np.cross(d, [0, 0, 1.0]); u /= np.linalg.norm(u); w = np.cross(d, u)
            talons = Shape()
            for a in (-1.5, -.5, .5, 1.5):
                root = W + d * .13 + w * a * .075 - u * .05
                mid = root + d * .22 + w * a * .035 - u * .05; tip = mid + d * .20 + u * .08 + w * a * .01
                talons.tube(_t(root), _t(mid), .038, .03, sides=4); talons.tube(_t(mid), _t(tip), .03, .004, sides=4)
            thumb = W + d * .05 + u * .13
            talons.tube(_t(thumb), _t(thumb + d * .26 + u * .02), .03, .004, sides=4)
            add('LeftHand', 'glow', talons)
        else:
            fore.lathe(_t(E), _t(W), ((0, .085 * k), (.35, .108 * k), (1, .092 * k)), sides=6)
            fist.tube(_t(W - d * .01), _t(W + d * .15), .085 * k, .075 * k, sides=6)
        for bone, sh in ((name + 'Arm', up), (name + 'ForeArm', elbow), (name + 'ForeArm', fore), (name + 'Hand', fist)):
            add(bone, 'armour', sh)

    if variant == 'sergeant':
        # tall bone-white transverse crest across the red helmet, ear to ear: a fan 0.56 wide that stands 0.47 above
        # the head joint (the trooper's helmet ends at 0.25)
        crest = Shape()
        crest.profile(((-.28, .12), (-.26, .31), (-.16, .44), (0, .48), (.16, .44), (.26, .31), (.28, .12),
                       (.14, .20), (0, .235), (-.14, .20)), -.05, .01, axis='z', at=_t(H))
        add('Head', 'bone', crest)
        # power sword mag-locked to the left hip: lit blade pointing down and back along the thigh
        d = np.array([-.10, -1.0, -.22]); d /= np.linalg.norm(d); w = np.cross(d, [0, 0, 1.0]); w /= np.linalg.norm(w)
        x = -(leg_x + .20 * ls + .055); p0 = np.array([x, J['Hips'][1] + .06, .02]); p1 = p0 + d * .74
        blade, hilt = Shape(), Shape()
        blade.plate([_t(p0 + w * .04), _t(p1 + w * .032), _t(p1 + d * .09), _t(p1 - w * .032), _t(p0 - w * .04)], .022)
        hilt.plate([_t(p0 + w * .11 - d * .02), _t(p0 + w * .11 + d * .02), _t(p0 - w * .11 + d * .02), _t(p0 - w * .11 - d * .02)], .05)
        hilt.tube(_t(p0), _t(p0 - d * .17), .024, sides=6); hilt.tube(_t(p0 - d * .17), _t(p0 - d * .21), .036, sides=6)
        add('Hips', 'glow', blade); add('Hips', 'trim', hilt)
        # bone tabard with a red cross, hanging from the belt to the knees
        tab, cross = Shape(), Shape(); hy = J['Hips'][1]; zt = .15
        tab.hull([[(-.11, hy - .50, zt + .02), (.11, hy - .50, zt + .02), (.11, hy - .50, zt + .045), (-.11, hy - .50, zt + .045)],
                  [(-.14, hy + .02, zt), (.14, hy + .02, zt), (.14, hy + .02, zt + .03), (-.14, hy + .02, zt + .03)]])
        cross.box((0, hy - .24, zt + .042), (.05, .40, .016)); cross.box((0, hy - .15, zt + .040), (.18, .05, .016))
        add('Hips', 'bone', tab); add('Hips', 'red', cross)
        # back banner: gold pole from the backpack to 0.80 above the head joint, crossbar, red cloth with a bone
        # device on both faces. It stands clear above the crest, so the sergeant is half a metre taller in outline
        pole, cloth, dev = Shape(), Shape(), Shape(); zb = float(J['Spine2'][2]) - .30; sy = J['LeftArm'][1]; top = H[1] + .80
        pole.tube((0, sy - .05, zb), (0, top, zb), .02, sides=6); pole.tube((-.25, top - .06, zb), (.25, top - .06, zb), .018, sides=6)
        _spike(pole, np.array([0, top, zb]), np.array([0, top + .10, zb]), .035)
        cloth.box((0, top - .36, zb), (.46, .56, .022))
        cloth.plate([(-.23, top - .64, zb), (0, top - .78, zb), (.23, top - .64, zb)], .022)                  # swallow tail
        for z in (zb + .014, zb - .014):
            dev.box((0, top - .34, z), (.07, .34, .012)); dev.box((0, top - .26, z), (.26, .07, .012))
        add('Spine2', 'trim', pole); add('Spine2', 'red', cloth); add('Spine2', 'bone', dev)

    if variant == 'assault': _models().jump_pack(J, add)

    if variant == 'warlord':
        N = J['Neck']
        # bare head set low inside the collar: cranium, jaw, neck, lit eyes, laurel wreath
        head, eyes, laurel = Shape(), Shape(), Shape()
        head.dome(_t(H + [0, .095, .01]), (.082, .10, .098), sides=8, bands=4, sweep=180)
        head.hull([_ring(H[1] - .035, .045, .05, 6, 0, H[2] + .045), _ring(H[1] + .06, .076, .085, 6, 0, H[2] + .028)])
        head.box(_t(H + [0, .075, .108]), (.026, .05, .03))                       # nose
        head.box(_t(H + [0, .128, .088]), (.13, .022, .04))                       # brow
        head.tube(_t(N + [0, -.06, 0]), _t(H + [0, .02, 0]), .055, sides=6)
        for s in (-1, 1): eyes.box(_t(H + [s * .036, .103, .094]), (.034, .016, .016))
        _arc_band(laurel, _t(H + [0, 0, .01]), .086, .10, 50, 310, 8, H[1] + .135, H[1] + .165, .016)
        for a in (70, 110, 150, 210, 250, 290):
            s, co = np.sin(np.radians(a)), np.cos(np.radians(a)); b = H + [.10 * s, .16, .01 + .115 * co]
            _spike(laurel, b, b + [.03 * s, .06, .035 * co], .014)
        add('Head', 'bone', head); add('Head', 'lens', eyes); add('Head', 'trimg', laurel)
        # high armoured collar rising behind and around the head, open at the front, spiked rim
        collar = Shape(); cc = (0.0, 0.0, float(N[2]) - .01)
        top = lambda a: H[1] + .03 + .25 * (.5 - .5 * np.cos(np.radians(a))) ** 1.5
        _arc_band(collar, cc, .185, .185, 48, 312, 10, N[1] - .09, top, .05)
        _arc_band(collar, cc, .23, .23, 70, 290, 8, N[1] - .09, lambda a: top(a) - .13, .035)       # outer layer
        for a in (135, 180, 225):
            s, co = np.sin(np.radians(a)), np.cos(np.radians(a)); b = np.array([.21 * s, top(a) - .01, cc[2] + .21 * co])
            _spike(collar, b, b + [.04 * s, .09, .04 * co], .03)
        add('Spine2', 'armour', collar)
        # very large layered pauldrons on the clavicles (they stay put when the arm aims), trim and spikes
        for side, name in ((-1, 'Left'), (1, 'Right')):
            c0 = J[name + 'Arm'] + [side * .14, .07, .0]; shell, trim = Shape(), Shape()
            for i, (dx, dy, rx, ry) in enumerate(((0, 0, .27, .23), (.075, -.085, .31, .22), (.14, -.175, .33, .21))):
                c = c0 + [side * dx, dy, 0]
                shell.dome((0, 0, 0), (rx, ry, rx * .98), sides=8, bands=3, sweep=97, at=_t(c))
                trim.lathe(_t(c + [0, -.035, 0]), _t(c + [0, -.005, 0]), ((0, rx + .012), (1, rx + .012)), sides=8)
            for dx, dz in ((-.02, .0), (.10, .12), (.10, -.12)):
                b = c0 + [side * dx, .19 - abs(dx) * .5, dz]; _spike(shell, b, b + [side * (.05 + dx * .5), .12, dz * .5], .035)
            add(name + 'Shoulder', 'armour', shell); add(name + 'Shoulder', 'trimg', trim)
        # great eye on the barrel chest: lit almond, dark slit pupil, three lit rays above and below
        eye, pupil = Shape(), Shape(); zf = .295
        P2 = lambda pts, z0, z1, sh: sh.hull([[_t(tor(x, y, z)) for x, y in pts] for z in (z0, z1)])
        P2([(-.27, .47), (-.13, .55), (0, .58), (.13, .55), (.27, .47), (.13, .39), (0, .36), (-.13, .39)], zf - .03, zf + .035, eye)
        P2([(0, .575), (.05, .47), (0, .365), (-.05, .47)], zf, zf + .06, pupil)
        for x in (-.15, 0, .15):
            for y0, y1 in ((.60, .68 - abs(x) * .25), (.34, .27 + abs(x) * .25)):
                P2([(x - .028, y0), (x + .028, y0), (x * 1.15, y1)], zf - .04, zf + .012, eye)
        add('Spine2', 'glow', eye); add('Spine2', 'armour', pupil)
        # fur mantle across the shoulders and a cloak down the back
        mantle, cloak = Shape(), Shape(); sy = J['LeftArm'][1]
        mantle.lathe((-.50, sy + .10, -.17), (.50, sy + .10, -.17), ((0, .07), (.2, .13), (.5, .15), (.8, .13), (1, .07)), sides=6)
        cloak.hull([[(-.40, sy + .08, -.22), (.40, sy + .08, -.22), (.40, sy + .08, -.27), (-.40, sy + .08, -.27)],
                     [(-.47, J['Hips'][1], -.36), (.47, J['Hips'][1], -.36), (.47, J['Hips'][1], -.40), (-.47, J['Hips'][1], -.40)],
                     [(-.52, J['LeftLeg'][1] - .12, -.47), (.52, J['LeftLeg'][1] - .12, -.47), (.52, J['LeftLeg'][1] - .12, -.50), (-.52, J['LeftLeg'][1] - .12, -.50)]])
        add('Spine2', 'bone', mantle); add('Spine2', 'red', cloak)
        # tabard with a lit stripe hanging from the belt
        tab, stripe = Shape(), Shape(); hy = J['Hips'][1]
        tab.hull([[(-.12, hy - .52, .19), (.12, hy - .52, .19), (.12, hy - .52, .215), (-.12, hy - .52, .215)],
                  [(-.15, hy + .02, .17), (.15, hy + .02, .17), (.15, hy + .02, .20), (-.15, hy + .02, .20)]])
        stripe.box((0, hy - .25, .212), (.05, .42, .015))
        add('Hips', 'bone', tab); add('Hips', 'glow', stripe)
    return parts


def storm_shield_triangles():
    """-> [glow tris, armour tris] in the frame of the stock riot shield (Left_gun_jnt/Shield): submesh 0 is the glow
    material and submesh 1 the armour material, as on riot_shield_modern. The slab sits inside the stock ShieldHitbox
    BoxCollider (centre (-.117, -.084, .055), size (.489, 1.021, .126)), which is not touched. The crux is on both
    faces so it reads whichever way the joint turns the slab."""
    imperium, modelkit = _kit(); glow, steel = modelkit.Shape(), modelkit.Shape()
    cx, cy = -.117, -.084
    out = [(-.245, -.40), (-.15, -.51), (.15, -.51), (.245, -.40), (.245, .40), (.15, .51), (-.15, .51), (-.245, .40)]
    steel.profile([(cx + x, cy + y) for x, y in out], .040, .085, axis='z')
    inner = [(x * .86, y * .93) for x, y in out]
    steel.profile([(cx + x, cy + y) for x, y in inner], .085, .097, axis='z')              # raised field, front
    for z0, z1 in ((.097, .112), (.024, .040)):                                              # crux, both faces
        glow.box((cx, cy, (z0 + z1) / 2), (.07, .70, z1 - z0)); glow.box((cx, cy + .12, (z0 + z1) / 2), (.32, .07, z1 - z0))
    glow.tube((cx, cy + .12, .097), (cx, cy + .12, .117), .075, sides=8)                     # boss
    for sy in (-1, 1): glow.box((cx, cy + sy * .475, .091), (.24, .025, .012))               # lit bars top and bottom
    steel.tube((0, -.09, .0), (0, .09, .0), .016, sides=6)                                   # grip at the joint
    for sy in (-1, 1): steel.box((0, sy * .09, .02), (.03, .03, .05))
    return [_T(glow), _T(steel)]


def skull_parts(J=None):
    """servo-skull in the frame of the stock Enemy_skull mesh (Head bone at the origin, faces +z; the prefab scales
    it x2). Submeshes as stock: 0 glow, 1 bone/metal, 2 glow. Bones: Head (everything), Jaw (the mandible)."""
    imperium, modelkit = _kit(); Shape = modelkit.Shape
    bone, lens, socket, spark, jaw = Shape(), Shape(), Shape(), Shape(), Shape()
    bone.dome((0, .088, -.002), (.078, .098, .095), sides=8, bands=4, sweep=180)             # cranium
    bone.hull([_ring(-.012, .05, .04, 6, 0, .075), _ring(.06, .072, .05, 6, 0, .062)])       # cheeks / upper jaw
    bone.box((0, .098, .088), (.13, .018, .03))                                              # brow ridge
    bone.box((0, .035, .112), (.02, .035, .016), taper=(.4, 1))                              # nasal ridge
    for x in (-.03, -.01, .01, .03): bone.box((x, -.02, .098), (.015, .022, .012))           # upper teeth
    bone.tube((.034, .068, .07), (.034, .068, .128), .03, .026, sides=8)                     # augmetic eye housing
    lens.tube((.034, .068, .128), (.034, .068, .136), .019, sides=8)                         # lens
    socket.box((-.034, .068, .096), (.036, .026, .012))                                        # empty socket glows faintly
    bone.box((0, .075, -.098), (.085, .075, .05), taper=(.8, .8))                            # cogitator box at the back
    bone.tube((-.078, .07, -.01), (-.098, .07, -.01), .028, sides=6)                         # side vox / gland
    bone.tube((-.05, .16, -.03), (-.066, .30, -.055), .006, .004, sides=4)                   # antenna
    spark.dome((-.066, .305, -.055), (.011, .011, .011), sides=4, bands=2, sweep=180)
    for x, z, n in ((-.03, -.03, .15), (.0, -.06, .19), (.035, -.02, .12), (.01, .02, .09)):  # dangling cables
        a, b, c = (x, .0, z), (x * 1.3, -n * .55, z - .02), (x * 1.1, -n, z + .01)
        bone.tube(a, b, .006, sides=4); bone.tube(b, c, .006, .004, sides=4)
        spark.box((c[0], c[1] - .006, c[2]), (.014, .012, .014))
    jaw.hull([_ring(-.058, .04, .034, 6, 0, .078), _ring(-.03, .056, .045, 6, 0, .07)])      # mandible
    for x in (-.03, -.01, .01, .03): jaw.box((x, -.028, .104), (.015, .016, .012))           # lower teeth
    return [('Head', 'sk_bone', _T(bone)), ('Head', 'sk_lens', _T(lens)), ('Head', 'sk_glow', _T(socket)), ('Head', 'sk_spark', _T(spark)), ('Jaw', 'sk_bone', _T(jaw))]


def program_parts(J):
    """"Program": an original neon-circuit humanoid on the robot skeleton (36 bones). Slim plated suit (submesh 0)
    with thin lit traces (submesh 1): a visor line across a smooth helmet, asymmetric circuit traces on the chest,
    strips down the limbs, a belt line, and a disc with a lit rim on the back."""
    imperium, modelkit = _kit(); Shape = modelkit.Shape
    parts = []
    add = lambda bone, sub, sh: parts.append((bone, sub, _T(sh)))
    V = lambda *a: np.array(a, float)
    for side, name in ((-1, 'Left'), (1, 'Right')):
        hipj, knee, ank, toe = J[name + 'UpLeg'], J[name + 'Leg'], J[name + 'Foot'], J[name + 'ToeBase']
        s, g = Shape(), Shape()
        s.lathe(_t(hipj + V(0, .05, 0)), _t(knee), ((0, .092), (.5, .096), (1, .07)), sides=6)
        g.tube(_t(hipj + V(side * .098, -.06, 0)), _t(knee + V(side * .077, .05, 0)), .011, sides=4)
        add(name + 'UpLeg', 'armour', s); add(name + 'UpLeg', 'circuit', g)
        s, g = Shape(), Shape()
        s.lathe(_t(knee), _t(ank), ((0, .066), (.3, .084), (1, .05)), sides=6)
        s.dome(_t(knee + V(0, 0, .035)), (.056, .065, .05), sides=6, bands=2, sweep=180)
        g.tube(_t(knee + V(side * .084, -.09, 0)), _t(ank + V(side * .058, .05, 0)), .011, sides=4)
        add(name + 'Leg', 'armour', s); add(name + 'Leg', 'circuit', g)
        s = Shape(); x = ank[0]
        s.hull([[(x - .05, 0, ank[2] - .07), (x + .05, 0, ank[2] - .07), (x + .045, 0, toe[2] + .09), (x - .045, 0, toe[2] + .09)],
                [(x - .045, ank[1] + .02, ank[2] - .06), (x + .045, ank[1] + .02, ank[2] - .06), (x + .03, .035, toe[2] + .07), (x - .03, .035, toe[2] + .07)]])
        add(name + 'Foot', 'armour', s)
    hy, cz = J['Hips'][1], float(J['Spine1'][2])
    s, g = Shape(), Shape()
    s.hull([_ring(J['LeftUpLeg'][1] - .12, .06, .06, 8, 0, cz), _ring(J['LeftUpLeg'][1], .165, .10, 8, 0, cz), _ring(hy + .07, .135, .09, 8, 0, cz)])
    _arc_band(g, (0, 0, cz), .137, .092, 0, 360, 8, hy + .03, hy + .058, .008)
    add('Hips', 'armour', s); add('Hips', 'circuit', g)
    # torso: abdomen on Spine, chest on Spine2
    ys = [hy + .06, J['Spine1'][1] + .02, J['Spine2'][1] + .03, J['Neck'][1] - .05, J['Neck'][1] + .01]
    rx, rz = [.125, .115, .18, .185, .07], [.085, .08, .112, .115, .06]
    s = Shape(); s.hull([_ring(ys[0], rx[0], rz[0], 8, 0, cz), _ring(ys[1], rx[1], rz[1], 8, 0, cz)]); add('Spine', 'armour', s)
    s = Shape(); s.hull([_ring(ys[i], rx[i], rz[i], 8, 0, cz) for i in (1, 2, 3, 4)])
    s.tube(_t(J['Neck'] + V(0, -.02, 0)), _t(J['Head'] + V(0, .03, 0)), .042, sides=6); add('Spine2', 'armour', s)
    def front(x, y, lift=.006):                                   # point on the front of the chest
        a, b = np.interp(y, ys, rx), np.interp(y, ys, rz); return (x, y, cz + b * np.sqrt(max(1 - (x / a) ** 2, .05)) * np.cos(np.pi / 8) + lift)
    g = Shape(); y3, y2, y1 = ys[3] - .01, ys[2] - .01, ys[1] + .03
    traces = [[(0, y3), (0, y2 - .03)], [(0, y2 + .03), (-.075, y2 - .04), (-.075, y1)], [(0, y2 + .07), (.10, y2 + .07), (.10, y2 - .05)],
              [(.10, y2 - .05), (.045, y1 + .01)], [(-.13, y3 - .02), (-.13, y2 + .03), (-.075, y2 - .04)]]
    for line in traces:
        for p, q in zip(line, line[1:]): g.tube(front(*p), front(*q), .009, sides=4)
    for x, y in ((0, y2 - .03), (-.075, y1), (.045, y1 + .01), (-.13, y3 - .02), (.10, y2 + .07)):
        p = front(x, y); g.box(p, (.034, .034, .016))                                       # trace nodes
    add('Spine2', 'circuit', g)
    # disc on the back: plate, lit rim, lit hub
    s, g, hub = Shape(), Shape(), Shape(); dy = ys[2] + .03; zb = cz - np.interp(dy, ys, rz) + .01
    s.tube((0, dy, zb), (0, dy, zb - .035), .135, sides=12)
    g.tube((0, dy, zb - .008), (0, dy, zb - .027), .15, sides=12); hub.tube((0, dy, zb - .035), (0, dy, zb - .043), .04, sides=8)
    add('Spine2', 'armour', s); add('Spine2', 'rim', g); add('Spine2', 'glow', hub)
    # arms
    for side, name in ((-1, 'Left'), (1, 'Right')):
        S, E, W = J[name + 'Arm'], J[name + 'ForeArm'], J[name + 'Hand']
        d = (W - E) / np.linalg.norm(W - E); n = np.cross(d, V(0, 0, 1)); n /= np.linalg.norm(n); n = n if n[1] > 0 else -n
        s = Shape(); s.dome(_t(S + V(side * .01, .0, 0)), (.078, .07, .078), sides=6, bands=3, sweep=180)
        s.lathe(_t(S), _t(E), ((0, .066), (.5, .062), (1, .05)), sides=6); add(name + 'Arm', 'armour', s)
        s, g = Shape(), Shape(); s.lathe(_t(E), _t(W), ((0, .05), (.3, .066), (1, .044)), sides=6)
        g.tube(_t(E + d * .07 + n * .066), _t(W - d * .03 + n * .052), .011, sides=4)
        add(name + 'ForeArm', 'armour', s); add(name + 'ForeArm', 'circuit', g)
        s = Shape(); s.tube(_t(W), _t(W + d * .12), .042, .034, sides=4); add(name + 'Hand', 'armour', s)
    # helmet: smooth ovoid, chin guard, visor line
    H = J['Head']; s, g = Shape(), Shape()
    s.dome(_t(H + V(0, .11, .0)), (.088, .108, .104), sides=8, bands=4, sweep=180)
    s.hull([_ring(H[1], .04, .04, 6, 0, H[2] + .045), _ring(H[1] + .075, .072, .07, 6, 0, H[2] + .03)])
    s.box(_t(H + V(0, .16, -.085)), (.022, .11, .09), taper=(1, .5))                       # low dorsal fin
    _arc_band(g, _t(H + V(0, 0, .0)), .0885, .1045, -78, 78, 6, H[1] + .108, H[1] + .136, .008)
    add('Head', 'armour', s); add('Head', 'glow', g)
    return parts


def model_parts(key, J):
    if key == 'skull': return skull_parts(J)
    if key == 'program': return program_parts(J)
    if key == 'bit': return _models().bit_parts(J)
    if key in ('ptough', 'pheavy', 'pshield'): return _models().program_tier(J, {'ptough': 'tough', 'pheavy': 'heavy', 'pshield': 'pshield'}[key])
    if key in ('cycle', 'hidden'): return getattr(_models(), key + '_parts')(J)
    return marine_parts(J, key)


def boltgun_triangles(scale):
    """the repo's boltgun in "Enemy Gun" space: muzzle toward +z, grip top at the origin."""
    imperium, modelkit = _kit()
    steel, lamp = modelkit.Shape(), modelkit.Shape()
    imperium.boltgun(steel, lamp)
    tris = np.array(steel.triangles + lamp.triangles, float).reshape(-1, 3, 3)
    return tris * np.array([-1.0, 1.0, -1.0]) * scale


def _flat_arrays(groups):
    """groups = [(tag, (n,3,3) tris)] -> welded flat-shaded arrays P, N, UV, TAG (per vertex), I (per group)."""
    key = {}; P, N, UV, T, idx = [], [], [], [], []
    for tag, tris in groups:
        ii = []
        for t in tris:
            n = np.cross(t[1] - t[0], t[2] - t[0]); ln = np.linalg.norm(n)
            if ln < 1e-12: continue
            n /= ln; ax = int(np.argmax(np.abs(n))); u, v = [(2, 1), (0, 2), (0, 1)][ax]
            for p in t:
                k = (tag, tuple(np.round(p, 5)), tuple(np.round(n, 4)))
                if k not in key:
                    key[k] = len(P); P.append(p); N.append(n); T.append(tag)
                    UV.append(np.clip(np.array([p[u], p[v]]) * .45 + .5, .02, .98))
                ii.append(key[k])
        idx.append(np.array(ii, int).reshape(-1, 3))
    return np.array(P), np.array(N), np.array(UV), T, idx


# ------------------------------------------------------------------ what to clone: looked up from the two scripts
def _mesh_of(f, d):
    m = d['m_Mesh']; return (K.ext_names(f)[m['m_FileID'] - 1] if m['m_FileID'] else SA1, m['m_PathID'])


def _name(f, go):
    return f.objects[go].read_typetree()['m_Name']


def _tr(f, go):
    return f.objects[go].read_typetree()['m_Component'][0]['component']['m_PathID']


def _file(f, fid):
    """the serialized file a PPtr of `f` with this fileID points into."""
    return f if fid == 0 else f.parent.files[K.ext_names(f)[fid - 1]]


BODY_MATS = {(RES, SRC_BODY), (SA1, 16), (SA1, 21)}              # LiveMat_Enemies, _Enemies_Glitch, _Enemies_Glitch_Orb
GLOW_MATS = {(RES, SRC_GLOW), (RES, 68)}                         # LiveMat_EnemyGlow, LiveMat_EnemyGlow_Gun


def _mat_key(f, pp):
    """'armour' / 'glow': which geometry a stock material slot of a static part takes."""
    k = (K.ext_names(f)[pp['m_FileID'] - 1] if pp['m_FileID'] else SA1, pp['m_PathID'])
    assert k in BODY_MATS | GLOW_MATS, ('unexpected material on a static part', k); return 'armour' if k in BODY_MATS else 'glow'


def _filters(f, ids, mesh):
    """[(MeshFilter, its MeshRenderer)] of the prefab objects `ids` whose mesh is the stock mesh (file name, pathID)."""
    out = []
    for i in ids:
        if f.objects[i].type.name != 'MeshFilter': continue
        d = f.objects[i].read_typetree()
        if _mesh_of(f, d) != mesh: continue
        comps = [c['component']['m_PathID'] for c in f.objects[d['m_GameObject']['m_PathID']].read_typetree()['m_Component']]
        mr = [c for c in comps if f.objects[c].type.name == 'MeshRenderer']; assert len(mr) == 1; out.append((i, mr[0]))
    return out


def shield_src(m):
    """the stock shield mesh of model m: named by the model itself (a pack enemy, pw_packs) or looked up in SHIELDS."""
    return m['shield_src'] if 'shield_src' in m else SHIELDS[m['shield']][0]


def is_glow(mats, slot):
    """is the material slot a glow (unlit) one? A pack material says so itself; the built-in table is ENEMY_GLOWS."""
    return mats[slot]['glow'] if 'glow' in mats[slot] else slot in dict(ENEMY_GLOWS)


def resolve(f, m):
    """-> {'live': .., 'rag': ..} each dict(root, ids, mb, smr, dissolve, gun_filter, muzzle_tr, shield_filter,
    shield_renderer, mount, statics = {part: (MeshFilter, MeshRenderer)}), every id a stock pathID. Asserts there is
    exactly one of each thing the model replaces. No 'rag' entry for a model that shares another model's ragdoll."""
    out = {}; kinds = script_kinds(f)
    for which, mb, mesh, count in (('live', m['live'], m.get('src_mesh'), m['objects'][0]), ('rag', m['rag'], m.get('rag_mesh'), m['objects'][1])):
        if which == 'rag' and not own_rag(m): assert count == 0; continue
        root = K.mb_head(K.raw_of(f.objects[mb]))[0][1]; ids = K.collect_prefab(f, root); assert len(ids) == count, (m['key'], which, len(ids))
        r = dict(root=root, ids=ids, mb=mb, smr=None, dissolve=None, gun_filter=None, muzzle_tr=None, shield_filter=None, shield_renderer=None,
                 mount=None, statics={}, gun_swaps=[])
        scripts = [(i, K.raw_of(f.objects[i])) for i in ids if f.objects[i].type.name == 'MonoBehaviour']
        if is_static(m):
            dis = [i for i, raw in scripts if kinds.get(K.mb_head(raw)[2]) == 'UnskinnedDissolve']
            assert not [i for i in ids if f.objects[i].type.name == 'SkinnedMeshRenderer']
        else:
            smr = [i for i in ids if f.objects[i].type.name == 'SkinnedMeshRenderer' and _mesh_of(f, f.objects[i].read_typetree()) == (SA1, mesh)]
            assert len(smr) == 1, (m['key'], which, smr); r['smr'] = smr[0]
            dis = [i for i, raw in scripts if kinds.get(K.mb_head(raw)[2]) == 'SkinnedDissolve'       # the one that drives this renderer
                   and U('<iq', raw, 36 + 12 * U('<I', raw, 32)[0]) == (0, smr[0])]
        assert len(dis) == 1, (m['key'], which, dis); r['dissolve'] = dis[0]
        if m['gun']:
            gfile, gmesh, gname = m.get('gun_src', GUN_SRC); gun = _filters(f, ids, (gfile, gmesh))
            assert len(gun) == 1, (m['key'], which, gun); r['gun_filter'] = gun[0][0]
            go = f.objects[gun[0][0]].read_typetree()['m_GameObject']['m_PathID']
            for _ in range(4):                                    # up to the gun transform the game aims
                if _name(f, go) == gname: break
                go = f.objects[f.objects[_tr(f, go)].read_typetree()['m_Father']['m_PathID']].read_typetree()['m_GameObject']['m_PathID']
            assert _name(f, go) == gname
            kids = [f.objects[c['m_PathID']].read_typetree()['m_GameObject']['m_PathID'] for c in f.objects[_tr(f, go)].read_typetree()['m_Children']]
            mz = [k for k in kids if _name(f, k) == 'Muzzle']; assert len(mz) == 1 or (which == 'rag' and not mz), (m['key'], which, mz)
            if mz: r['muzzle_tr'] = _tr(f, mz[0])
        if m.get('gun_swap'):
            r['gun_swaps'] = sorted(flt for mesh_ in ARC_SRC for flt, _ in _filters(f, ids, mesh_)); assert r['gun_swaps'], (m['key'], which, 'no stock gun')
        if m.get('shield'):
            sh = _filters(f, ids, (SA1, shield_src(m))); assert len(sh) == 1, (m['key'], which, sh)
            r['shield_filter'], r['shield_renderer'] = sh[0]
        if m.get('mount'):
            mt = [i for i in ids if f.objects[i].type.name == 'SkinnedMeshRenderer' and _mesh_of(f, f.objects[i].read_typetree()) == m['mount']['mesh']]
            assert len(mt) == (1 if which == 'live' else 0), (m['key'], which, mt)
            if mt: r['mount'] = mt[0]
        if m.get('statics'):
            for part, meshes in m['statics'][1].items():
                mesh_ = meshes[0 if which == 'live' else 1]
                if mesh_ is None: continue
                got = _filters(f, ids, mesh_); assert len(got) == 1, (m['key'], which, part, got); r['statics'][part] = got[0]
        out[which] = r
    return out


def read_skeleton(f, smr_id):
    """bone names, parents, bind poses and bind-space joint positions of a SkinnedMeshRenderer and its mesh."""
    pm = meshpatch()
    s = f.objects[smr_id].read_typetree(); mf = _file(f, s['m_Mesh']['m_FileID'])
    d = mf.objects[s['m_Mesh']['m_PathID']].read_typetree(); bps = pm.bindposes(d)
    tids = [b['m_PathID'] for b in s['m_Bones']]; names, parents = [], []
    for t in tids:
        tr = f.objects[t].read_typetree()
        names.append(f.objects[tr['m_GameObject']['m_PathID']].read_typetree()['m_Name'])
        fa = tr['m_Father']['m_PathID']; parents.append(tids.index(fa) if fa in tids else -1)
    assert len(names) == len(set(names)) == len(bps), (len(names), len(bps))
    J = {n: np.linalg.inv(bp)[:3, 3] for n, bp in zip(names, bps)}
    root = tids.index(s['m_RootBone']['m_PathID'])
    return dict(names=names, parents=parents, bps=bps, J=J, root=root, mesh=d, mesh_id=s['m_Mesh']['m_PathID'], mesh_file=mf.name)


def skinned_mesh(f, m, smr_id=None, colours=False, mount=False):
    """-> (typetree dict of the new skinned Mesh of model m, info), built on the layout and bind poses of the stock
    mesh of the live prefab's SkinnedMeshRenderer. Every vertex has one bone with weight 1.
    mount=True: the mesh for the model's second renderer (m['mount'], the horse of a mounted enemy) instead."""
    pm = meshpatch()
    if mount:
        sk = read_skeleton(f, smr_id or resolve(f, m)['live']['mount']); assert (sk['mesh_file'], sk['mesh_id']) == m['mount']['mesh']
    else:
        sk = read_skeleton(f, smr_id or resolve(f, m)['live']['smr']); assert (sk['mesh_file'], sk['mesh_id']) == (SA1, m['src_mesh'])
    d = copy.deepcopy(sk['mesh']); old = pm.decode(d); nsub = len(d['m_SubMeshes'])
    assert set(old) - {'bw'} == {'pos', 'normal', 'tangent', 'uv0', 'bi', 'idx'}, set(old)
    assert d['m_IndexFormat'] == 0 and d['m_MeshCompression'] == 0 and not d['m_VariableBoneCountWeights']['m_Data']
    assert not d['m_Shapes']['channels'] and d['m_StreamData']['size'] == 0
    # winding convention of the stock mesh: cross(b-a, c-a) must agree with the stored normals
    t = old['idx'].reshape(-1, 3); P0 = old['pos'].astype('f8')
    agree = (np.cross(P0[t[:, 1]] - P0[t[:, 0]], P0[t[:, 2]] - P0[t[:, 0]]) * old['normal'][t].mean(1)).sum(1)
    assert (agree > 0).mean() > .88, 'stock winding is not cross(b-a,c-a) = outward'
    bone_of = {n: i for i, n in enumerate(sk['names'])}
    if mount:
        parts = model_parts(m['mount']['build'], sk['J']); order = m['mount']['order'] if colours else None
        slots, sub_of_key = submesh_slots(dict(m, order=order, legacy=order is None), parts, colours)
    else:
        parts = model_parts(m.get('parts', m['key']), sk['J']); slots, sub_of_key = submesh_slots(m, parts, colours)
    if slots is None: assert nsub == len(set(sub_of_key.values())), (m['key'], 'stock submeshes', nsub, sub_of_key)
    if slots:                                                     # one submesh per material slot
        nsub = len(slots); d['m_SubMeshes'] = [copy.deepcopy(d['m_SubMeshes'][0]) for _ in range(nsub)]
    groups = []
    for sub in range(nsub):
        for bone, key, tris in parts:
            if sub_of_key[key] == sub: groups.append(((sub, bone_of[bone]), tris))
    assert len(groups) == len(parts)
    P, N, UV, T, idx = _flat_arrays(groups)
    sub_of = np.array([t[0] for t in T]); bone = np.array([t[1] for t in T])
    assert (np.diff(sub_of) >= 0).all() and len(P) < 65536
    I = [np.concatenate([ix for (g, _), ix in zip(groups, idx) if g[0] == sub]) for sub in range(nsub)]
    ntri = sum(len(x) for x in I); assert all(len(x) for x in I), 'empty submesh'
    allI = np.concatenate(I)
    arrs = dict(pos=P.astype('f4'), normal=N.astype('f4'), tangent=pm.tangents(P, N, UV, allI).astype('f4'), uv0=UV.astype('f4'))
    bi = np.zeros((len(P), old['bi'].shape[1]), old['bi'].dtype); bi[:, 0] = bone; arrs['bi'] = bi
    if 'bw' in old:
        bw = np.zeros((len(P), old['bw'].shape[1]), 'f4'); bw[:, 0] = 1; arrs['bw'] = bw
    pm.encode(d, arrs)
    ib = allI.reshape(-1).astype('<u2'); d['m_IndexBuffer'] = ib.tobytes()
    first = 0
    for sub, sm in enumerate(d['m_SubMeshes']):
        used = np.unique(I[sub])
        sm.update(firstByte=first * 2, indexCount=int(I[sub].size), topology=0, baseVertex=0,
                  firstVertex=int(used.min()), vertexCount=int(used.max() - used.min() + 1), localAABB=pm.aabb(P[used]))
        first += I[sub].size
    d['m_LocalAABB'] = pm.aabb(P); d['m_Name'] = m['mount']['name'] if mount else m['mesh']
    assert len(d['m_BonesAABB']) == len(sk['bps'])
    for b, bp in enumerate(sk['bps']):
        sel = bone == b
        if sel.any():
            Q = P[sel] @ bp[:3, :3].T + bp[:3, 3]; d['m_BonesAABB'][b] = {'m_Min': pm.v3(Q.min(0)), 'm_Max': pm.v3(Q.max(0))}
        else:
            d['m_BonesAABB'][b] = {'m_Min': pm.v3([np.inf] * 3), 'm_Max': pm.v3([-np.inf] * 3)}
    rb = sk['bps'][sk['root']]
    info = dict(P=P, N=N, I=I, bone=bone, sub=sub_of, sk=sk, verts=len(P), tris=ntri, slots=slots,
                smr_aabb=pm.aabb(P @ rb[:3, :3].T + rb[:3, 3]),
                bones_used=sorted({sk['names'][b] for b in set(bone.tolist())}))
    return d, info


def static_mesh(src, name, groups):
    """-> (typetree dict, info) of a static Mesh with the layout of the stock mesh object `src` (pos, normal,
    tangent, uv0) and one submesh per entry of groups (as many as the stock mesh has)."""
    pm = meshpatch(); d = copy.deepcopy(src.read_typetree()); old = pm.decode(d)
    assert set(old) == {'pos', 'normal', 'tangent', 'uv0', 'idx'} and len(d['m_SubMeshes']) == len(groups) and d['m_IndexFormat'] == 0
    assert not d['m_BindPose'] and d['m_StreamData']['size'] == 0
    P, N, UV, T, idx = _flat_arrays(list(enumerate(groups))); allI = np.concatenate(idx)
    pm.encode(d, dict(pos=P.astype('f4'), normal=N.astype('f4'), tangent=pm.tangents(P, N, UV, allI).astype('f4'),
                      uv0=UV.astype('f4')))
    d['m_IndexBuffer'] = allI.reshape(-1).astype('<u2').tobytes(); first = 0
    for sm, I in zip(d['m_SubMeshes'], idx):
        used = np.unique(I)
        sm.update(firstByte=first * 2, indexCount=int(I.size), topology=0, baseVertex=0, firstVertex=int(used.min()),
                  vertexCount=int(used.max() - used.min() + 1), localAABB=pm.aabb(P[used])); first += I.size
    d['m_LocalAABB'] = pm.aabb(P); d['m_Name'] = name
    return d, dict(P=P, I=allI, idx=idx, verts=len(P), tris=len(allI))


def gun_mesh(res, scale):
    name = GUN_NAME if scale == GUN_SCALES[0] else '%s_%d' % (GUN_NAME, round(scale * 100))
    src = res.objects[SRC_GUN_MESH]; assert src.read_typetree()['m_Name'] == 'EnemyGun'
    return static_mesh(src, name, [boltgun_triangles(scale)])


def arc_mesh(res):
    src = res.objects[SRC_GUN_MESH]; assert src.read_typetree()['m_Name'] == 'EnemyGun'
    return static_mesh(src, ARC_NAME, [_models().arc_pistol()])


def shield_mesh(f, kind='storm'):
    mesh, stock_name, name, build = SHIELDS[kind]
    src = f.objects[mesh]; assert src.read_typetree()['m_Name'] == stock_name
    return static_mesh(src, name, build())


def part_name(m, part):
    return '%s_%s' % (m['live_name'], part)


def part_mesh(f, m, part, renderer=None):
    """-> (typetree dict, info) of the new static mesh of one part of m['statics']: the builder's geometry in the
    submesh order of the stock renderer (body material -> 'armour', glow material -> 'glow'), in the layout of the
    stock mesh of the live prefab. The same mesh serves the ragdoll (same part frames; asserted in add / verify)."""
    builder, table = m['statics']; fn, pid = table[part][0]; src = _file(f, 0 if fn == SA1 else K.file_id(f, fn)).objects[pid]
    renderer = renderer or resolve(f, m)['live']['statics'][part][1]
    keys = [_mat_key(f, pp) for pp in f.objects[renderer].read_typetree()['m_Materials']]
    geo = _models().TURRETS[builder]()[part]; assert sorted(keys) == sorted(geo), (m['key'], part, keys, sorted(geo))
    return static_mesh(src, part_name(m, part), [geo[k] for k in keys])


# ------------------------------------------------------------------ prefab cloning (generalised from pw_modkit)
def script_kinds(f):
    kinds = {K.mb_head(K.raw_of(f.objects[ref]))[2]: kind for kind, ref in SCRIPT_REFS.items()}
    assert len(kinds) == len(SCRIPT_REFS); return kinds


def expected_pptrs(raw, kind):
    """offsets of the same-prefab PPtrs of one script object, from its (pinned, asserted) layout."""
    body = K.mb_head(raw)[4]; assert body == 32, (kind, body)        # these components have an empty m_Name
    if kind == 'Enemy':
        assert len(raw) in ENEMY_PPTRS, len(raw); return ENEMY_PPTRS[len(raw)]
    if kind == 'SkinnedDissolve':      # Material[] | SMR | (MeshRenderer, MeshFilter, Material[])[]
        n = U('<I', raw, 32)[0]; assert n < 8; p = 36 + 12 * n; out = [0, p]
        k = U('<I', raw, p + 12)[0]; assert k < 8; p += 16
        for _ in range(k):
            out += [p, p + 12]; c = U('<I', raw, p + 24)[0]; assert c < 8; p += 28 + 12 * c
        assert p == len(raw), 'SkinnedDissolve layout'; return out
    if kind == 'PassAnimateIKMessage':
        assert len(raw) == 44; return [0, 32]
    if (kind, len(raw)) in PINNED: return PINNED[(kind, len(raw))]
    if kind == 'UnskinnedDissolve':    # (MeshRenderer, MeshFilter, Material[])[]
        n = U('<I', raw, 32)[0]; assert n < 16; p = 36; out = [0]
        for _ in range(n):
            out += [p, p + 12]; c = U('<I', raw, p + 24)[0]; assert c < 8; p += 28 + 12 * c
        assert p == len(raw), 'UnskinnedDissolve layout'; return out
    if kind in ('MeleeBodyPart', 'TrapMeleeBodyPart'):        # int, Collider[]
        n = U('<I', raw, 36)[0]; assert len(raw) == 40 + 12 * n; return [0] + [40 + 12 * i for i in range(n)]
    if kind == 'TargetableObject':
        assert len(raw) == 56; return [0, 32]
    if kind == 'PlayerKiller':         # int source, bool autoRegister, Collider[1]
        assert len(raw) == 56 and U('<I', raw, 40)[0] == 1; return [0, 44]
    if kind in ('AkGameObj', 'AkAmbient'):
        assert len(raw) == {'AkGameObj': 80, 'AkAmbient': 156}[kind]; return [0]
    if kind == 'Ragdoll':              # Transform[] bones, Rigidbody[] bodies, two empty lists
        n = U('<I', raw, 32)[0]; assert n < 32; q = 36 + 12 * n; k = U('<I', raw, q)[0]; assert len(raw) == q + 4 + 12 * k + 8
        return [0] + [36 + 12 * i for i in range(n)] + [q + 4 + 12 * i for i in range(k)]
    raise AssertionError(kind)


def remap_script(raw, kind, idmap):
    """rewrite every (fileID 0, pathID inside the prefab) pair; the set of offsets must equal the pinned layout."""
    b = bytearray(raw); found = []
    for p in range(0, len(b) - 11, 4):
        fid, pid = U('<iq', b, p)
        if fid == 0 and pid in idmap: found.append(p)
    assert found == sorted(expected_pptrs(raw, kind)), ('unexpected reference layout', kind, len(raw), found)
    for p in found: struct.pack_into('<q', b, p + 4, idmap[U('<q', b, p + 4)[0]])
    return bytes(b)


def clone_tree(f, root_go, next_id, kinds, edit, edit_script=None):
    """clone the hierarchy under GameObject `root_go` inside `f`; edit(old id, type name, typetree, idmap) may change
    the copy of a native object. Returns ({old: new}, next free pathID)."""
    ids = K.collect_prefab(f, root_go); idmap = {old: next_id + i for i, old in enumerate(ids)}
    for old in ids:
        src = f.objects[old]; tn = src.type.name; raw = K.raw_of(src)
        if tn == 'MonoBehaviour':
            script = K.mb_head(raw)[2]; assert script in kinds, ('unknown script on prefab object', old, script)
            data = remap_script(raw, kinds[script], idmap)
            if edit_script: data = edit_script(old, kinds[script], data, idmap)
        else:
            assert tn in NATIVE, (old, tn)
            d = src.read_typetree()
            assert K.write_tree(src, d) == raw, ('typetree round trip is not byte exact', old, tn)

            def fix(pp):
                if pp['m_FileID'] == 0 and pp['m_PathID'] in idmap: pp['m_PathID'] = idmap[pp['m_PathID']]
            K.walk_pptrs(d, fix)
            if tn == 'Transform': assert (d['m_Father']['m_PathID'] == 0) == (old == ids[1]), 'prefab root / parent'
            edit(old, tn, d, idmap)
            data = K.write_tree(src, d)
        K.add_object(f, src, data, idmap[old])
    return idmap, next_id + len(ids)


def pool_sizes(raw):
    """EnemyDatabase.projectilePoolSizes -> [(fileID, pathID, size, flag)]."""
    n = U('<I', raw, POOL_AT)[0]; assert POOL_STOCK <= n < 64, n
    return [U('<iqii', raw, POOL_AT + 4 + 20 * i) for i in range(n)]


def sets_at(raw):
    """offset of the enemySets count: the stock offset moved by the pool entries that were appended."""
    return ENEMY_SETS_AT + 20 * (len(pool_sizes(raw)) - POOL_STOCK)


def parse_enemy_db(raw):
    """EnemySet[] at the end of EnemyDB: string name, 28 bytes AK.Wwise.State soundState, EnemyBase[] prefabs,
    Projectile[] projectiles, PPtr cheapProjectile, PPtr muzzleFlash, HitEffect[] hitEffects."""
    assert K.mb_head(raw)[3] == 'EnemyDB'
    at = sets_at(raw); n = U('<I', raw, at)[0]; assert 8 <= n < 64, n
    p = at + 4; sets = []
    for _ in range(n):
        s = p; name, p = K.rstring(raw, p); p += 28
        k = U('<I', raw, p)[0]; assert k == 10, k
        prefab_at = p + 4; prefabs = [U('<iq', raw, prefab_at + 12 * i) for i in range(k)]; p += 4 + 12 * k
        k2 = U('<I', raw, p)[0]; assert k2 < 16; p += 4 + 12 * k2 + 24
        k3 = U('<I', raw, p)[0]; assert k3 < 16; p += 4 + 12 * k3
        assert all(fid == 0 for fid, _ in prefabs)
        sets.append(dict(name=name, start=s, end=p, prefabs=prefabs, prefab_at=prefab_at, tail_at=s + len(K.wstring(name))))
    assert p == len(raw), 'enemySets is not the last field'
    return sets


def parse_ragdoll_db(raw):
    """RagdollProfile[] = PPtr<GameObject> livePrefab, PPtr<Ragdoll> ragdollPrefab, two empty string lists."""
    name, body = K.mb_head(raw)[3:5]; assert name == 'RagdollDB'
    n = U('<I', raw, body)[0]; assert len(raw) == body + 4 + 32 * n, 'RagdollDatabase layout'
    out = []
    for i in range(n):
        lf, lp, rf, rp, a, b = U('<iqiqII', raw, body + 4 + 32 * i); assert lf == rf == a == b == 0
        out.append((lp, rp))
    return out, body


def bones_by_name(f, smr_id, names):
    """the bone Transforms of a stock SkinnedMeshRenderer in the order `names` (the bind-pose order of the new mesh)."""
    s = f.objects[smr_id].read_typetree(); have = {}
    for b in s['m_Bones']:
        have[_name(f, f.objects[b['m_PathID']].read_typetree()['m_GameObject']['m_PathID'])] = b['m_PathID']
    assert len(have) == len(s['m_Bones']) == len(names) and set(have) == set(names), 'ragdoll skeleton differs from the live one'
    return [have[n] for n in names]


def muzzle_of(scale):
    return tuple(v * scale for v in MUZZLE0)


def add_enemy_materials(bf, next_id):
    """fixed-colour clones of the four stock enemy materials, written to sharedassets1.
    -> ({slot name: {'mat': pathID, 'dis': pathID of its dissolve material}}, next free pathID)"""
    f, res = bf.files[SA1], bf.files[RES]; sa1_ext = K.ext_names(f); like = f.objects[SRC_BODY_DIS]; out = {}

    def clone(sf, pid, name, cols):
        nonlocal next_id
        so = sf.objects[pid]; d = so.read_typetree(); s_ext = K.ext_names(sf)
        assert so.type.name == 'Material' and K.write_tree(so, d) == K.raw_of(so), 'Material typetree round trip is not byte exact'

        def fix(pp):                                              # PPtrs of the source file -> PPtrs valid in sharedassets1
            if pp['m_PathID'] == 0: return
            name_ = sf.name if pp['m_FileID'] == 0 else s_ext[pp['m_FileID'] - 1]
            pp['m_FileID'] = 0 if name_ == SA1 else sa1_ext.index(name_) + 1
        K.walk_pptrs(d, fix); d['m_Name'] = name; cl = d['m_SavedProperties']['m_Colors']; hit = 0
        for i, (k, v) in enumerate(cl):
            if k in cols: c = cols[k]; cl[i] = (k, {'r': c[0], 'g': c[1], 'b': c[2], 'a': v['a']}); hit += 1
        assert hit == len(cols), (name, hit)
        K.add_object(f, like, K.write_tree(like, d), next_id); next_id += 1; return next_id - 1
    for n, rgb, edge in ENEMY_PAINTS:
        cols = {'_HueMaster': rgb, '_Edgelight_Tint': edge or tuple(c + (1.0 - c) * EDGE_MIX for c in rgb)}
        out[n] = {'mat': clone(res, SRC_BODY, MAT_NAME(n), cols), 'dis': clone(f, SRC_BODY_DIS, MAT_NAME(n) + '_Dissolve', cols)}
    for n, rgb in ENEMY_GLOWS:
        out[n] = {'mat': clone(res, SRC_GLOW, MAT_NAME(n), {'_Color': rgb}), 'dis': clone(f, SRC_GLOW_DIS, MAT_NAME(n) + '_Dissolve', {'_Color': rgb})}
    return out, next_id


def material_pptrs(f, slots, mats):
    """m_Materials of a recoloured renderer: one PPtr per submesh slot ('glow' = the stock LiveMat_EnemyGlow)."""
    return [{'m_FileID': K.file_id(f, RES), 'm_PathID': SRC_GLOW} if s == 'glow' else {'m_FileID': 0, 'm_PathID': mats[s]['mat']} for s in slots]


def static_slot(f, m, pp, shield=False):
    """the material slot (ENEMY_PAINTS / ENEMY_GLOWS name) that replaces the stock material `pp` on a static part or
    shield of model m, or None to keep it: the lit body material -> m['main'], the palette glow -> m['glow'] (parts) /
    m['shield_glow'] (shield) when the model names one. The gun glow and the glitch materials always stay."""
    k = (K.ext_names(f)[pp['m_FileID'] - 1] if pp['m_FileID'] else SA1, pp['m_PathID'])
    if k == (RES, SRC_BODY): return m.get('main')
    if k == (RES, SRC_GLOW): return m.get('shield_glow' if shield else 'glow')
    return None


def recolour_script(f, m, src, old, kind, raw, new_of, slots, mats):
    """the scripts that hold per-submesh material arrays (raw = the clone's bytes after the reference remap; new_of =
    {stock id: clone id}; f still holds the stock prefab). Everything else is returned unchanged.
      SkinnedDissolve.bodySpawnMaterials: the dissolve material of each submesh, grown to the new submesh count
        (Renderer.materials is set to this array for the spawn / death dissolve, so a shorter array would hide the
        extra submeshes meanwhile); its RendererInfo of the shield: the dissolve twins of the shield's materials;
      Killable.ShieldedMaterials (on Enemy / EnemyMounted): SetShieldMaterials stores and restores min(len,
        submeshes) materials, so a shorter array would drop the extra submeshes once an armoured enemy loses its shield;
      UnskinnedDissolve (turrets): the dissolve twin of every material that static_slot replaces on a part."""
    P = struct.pack; resf = K.file_id(f, RES)
    if mats and kind == 'UnskinnedDissolve' and old == src['dissolve']:
        part_of = {new_of[rend]: rend for _, rend in src['statics'].values()}; b = bytearray(raw); n = U('<I', b, 32)[0]; p = 36
        for _ in range(n):
            mr = U('<iq', b, p); c = U('<I', b, p + 24)[0]
            if mr[0] == 0 and mr[1] in part_of:
                stock = f.objects[part_of[mr[1]]].read_typetree()['m_Materials']; assert len(stock) == c
                for j, pp in enumerate(stock):
                    slot = static_slot(f, m, pp); have = U('<iq', b, p + 28 + 12 * j)
                    if slot:
                        assert have == (0, SRC_GLOW_DIS if is_glow(mats, slot) else SRC_BODY_DIS), (m['key'], have)
                        struct.pack_into('<iq', b, p + 28 + 12 * j, 0, mats[slot]['dis'])
            p += 28 + 12 * c
        assert p == len(b); return bytes(b)
    if not slots: return raw
    if old == src['dissolve']:
        n = U('<I', raw, 32)[0]; p = 36 + 12 * n
        assert {U('<iq', raw, 36 + 12 * j) for j in range(n)} <= {(0, SRC_BODY_DIS), (0, SRC_GLOW_DIS)}
        new = [(0, SRC_GLOW_DIS) if s == 'glow' else (0, mats[s]['dis']) for s in slots]
        rest = bytearray(raw[p:]); k = U('<I', rest, 12)[0]; q = 16; hit = 0     # SMR, then RendererInfo[]
        for _ in range(k):
            mf = U('<iq', rest, q + 12); c = U('<I', rest, q + 24)[0]
            if src['shield_filter'] and mf == (0, new_of[src['shield_filter']]):  # the shield's materials
                stock = f.objects[src['shield_renderer']].read_typetree()['m_Materials']; assert len(stock) == c
                for j, pp in enumerate(stock):
                    slot = static_slot(f, m, pp, shield=True)
                    if slot:
                        assert U('<iq', rest, q + 28 + 12 * j) == (0, SRC_GLOW_DIS if is_glow(mats, slot) else SRC_BODY_DIS)
                        struct.pack_into('<iq', rest, q + 28 + 12 * j, 0, mats[slot]['dis']); hit += 1
            q += 28 + 12 * c
        assert q == len(rest) and hit == (len([1 for x in ('main', 'shield_glow') if m.get(x)]) if src['shield_filter'] else 0)
        return raw[:32] + P('<I', len(new)) + b''.join(P('<iq', *x) for x in new) + bytes(rest)
    if old == src['mb'] and kind in KILLABLE_KINDS and len(slots) != 2 and not is_skull(m):
        at = 236; assert U('<I', raw, at)[0] == 2
        assert U('<iq', raw, at + 4) == (0, SRC_SHIELDED) and U('<iq', raw, at + 16) == (resf, SRC_GLOW), 'ShieldedMaterials'
        extra = b''.join(P('<iq', resf, SRC_GLOW) if s == 'glow' or is_glow(mats, s) else P('<iq', 0, SRC_SHIELDED) for s in slots[2:])
        return raw[:at] + P('<I', len(slots)) + raw[at + 4:at + 28] + extra + raw[at + 28:]
    return raw


def clone_model(f, m, which, src, next_id, kinds, mesh_id, info, gun_ids, shield_ids, mats=None, mount=None, part_ids=None):
    """clone the live or ragdoll prefab of model m with its replacements. mount = (mesh id, info) of the second
    renderer, part_ids = {part: mesh id} of the static parts. -> ({old: new}, next free pathID)"""
    hit = set(); want = {'name'}
    if not is_static(m): want.add('smr')
    if m['gun']: want.add('gun')
    if src['muzzle_tr']: want.add('muzzle')
    if m.get('shield'): want.add('shield')
    if m['scale'] != 1.0: want.add('scale')
    if src['mount']: want.add('mount')
    want |= {'part:' + k for k in src['statics']} | {('arc', g) for g in src['gun_swaps']}
    slots = info['slots'] if info else None
    if mats and m.get('shield') and (m.get('main') or m.get('shield_glow')): want.add('shieldmat')
    root_tr = src['ids'][1]; bones = bones_by_name(f, src['smr'], info['sk']['names']) if info else None
    part_of_filter = {flt: k for k, (flt, _) in src['statics'].items()}; part_of_rend = {rnd: k for k, (_, rnd) in src['statics'].items()}

    def repaint(d, shield=False):                                 # static renderer: stock material -> fixed-colour clone
        for j, pp in enumerate(d['m_Materials']):
            slot = static_slot(f, m, pp, shield)
            if slot: d['m_Materials'][j] = {'m_FileID': 0, 'm_PathID': mats[slot]['mat']}

    def edit(old, tn, d, idmap):
        if old == src['root']: d['m_Name'] = m[which + '_name']; hit.add('name')
        if old == root_tr and m['scale'] != 1.0:
            assert d['m_LocalScale'] == {'x': 1.0, 'y': 1.0, 'z': 1.0} and d['m_Father']['m_PathID'] == 0
            d['m_LocalScale'] = {k: float(m['scale']) for k in 'xyz'}; hit.add('scale')
        if info and old == src['smr']:
            assert d['m_Mesh']['m_FileID'] == 0 and len(d['m_Bones']) == len(bones)
            d['m_Mesh']['m_PathID'] = mesh_id; d['m_AABB'] = info['smr_aabb']
            d['m_Bones'] = [{'m_FileID': 0, 'm_PathID': idmap[b]} for b in bones]; hit.add('smr')
            if slots: d['m_Materials'] = material_pptrs(f, slots, mats)
        if src['mount'] and old == src['mount']:                  # the horse: new mesh on the same bones (stock bind-pose order)
            d['m_Mesh'] = {'m_FileID': 0, 'm_PathID': mount[0]}; d['m_AABB'] = mount[1]['smr_aabb']; hit.add('mount')
            if mount[1]['slots']: d['m_Materials'] = material_pptrs(f, mount[1]['slots'], mats)
        if m['gun'] and old == src['gun_filter']:
            d['m_Mesh'] = {'m_FileID': 0, 'm_PathID': gun_ids[m['gun']]}; hit.add('gun')
        if src['muzzle_tr'] and old == src['muzzle_tr']:
            d['m_LocalPosition'] = dict(zip('xyz', m['muzzle'] if 'muzzle' in m else muzzle_of(m['gun']))); hit.add('muzzle')
        if m.get('shield') and old == src['shield_filter']:
            d['m_Mesh'] = {'m_FileID': 0, 'm_PathID': shield_ids[m['shield']]}; hit.add('shield')
        if mats and m.get('shield') and old == src['shield_renderer']:
            before = copy.deepcopy(d['m_Materials']); repaint(d, shield=True)
            if d['m_Materials'] != before: hit.add('shieldmat')
        if old in part_of_filter:
            d['m_Mesh'] = {'m_FileID': 0, 'm_PathID': part_ids[part_of_filter[old]]}; hit.add('part:' + part_of_filter[old])
        if old in src['gun_swaps']:
            d['m_Mesh'] = {'m_FileID': 0, 'm_PathID': gun_ids['arc']}; hit.add(('arc', old))
        if mats and old in part_of_rend: repaint(d)
    idmap, nxt = clone_tree(f, src['root'], next_id, kinds, edit,
                            lambda old, kind, raw, idmap: recolour_script(f, m, src, old, kind, raw, idmap, slots, mats))
    assert hit == want and nxt - next_id == len(src['ids']), (m['key'], which, hit ^ want, nxt - next_id)
    return idmap, nxt


def model_meshes(m):
    """how many Mesh objects add_marine_set writes for model m (guns and shields are shared and not counted)."""
    return (0 if is_static(m) else 1) + (1 if m.get('mount') else 0) + (len(m['statics'][1]) if m.get('statics') else 0)


def source_slot(sets, m):
    """the stock EnemySet entry whose slot m['slot'] holds the prefab that model m is a clone of."""
    return sets[STOCK_SETS.index(m.get('from_set') or dict(NEW_SETS)[m['set']])]


def add_marine_set(bf, colours=True):
    """add the enemy sets "Marines" and "Programs" to the opened bundle (the object pw_meshpatch.load returns second).
    Everything new is one contiguous block of pathIDs in sharedassets1.assets."""
    f, res = bf.files[SA1], bf.files[RES]
    edb = f.objects[ENEMY_DB]; raw = K.raw_of(edb); sets = parse_enemy_db(raw)
    assert [s['name'] for s in sets] == STOCK_SETS, 'enemy sets differ (input is not an original OBB?)'
    rdb = f.objects[RAGDOLL_DB]; rraw = K.raw_of(rdb); profiles, rbody = parse_ragdoll_db(rraw); assert len(profiles) == 46
    ragdoll_of = dict(profiles)
    like = f.objects[MODELS[0]['src_mesh']]
    assert K.write_tree(like, like.read_typetree()) == K.raw_of(like), 'Mesh typetree round trip is not byte exact'
    next_id = max(f.objects) + 1; first = next_id                 # after whatever earlier steps appended
    kinds = script_kinds(f)

    def put(d):                                                   # a new Mesh object
        nonlocal next_id
        K.add_object(f, like, K.write_tree(like, d), next_id); next_id += 1; return next_id - 1
    gun_ids = {}; ginfo = {}
    for sc in GUN_SCALES:
        gd, ginfo[sc] = gun_mesh(res, sc); gun_ids[sc] = put(gd)
    if any(m.get('gun_swap') for m in MODELS):
        ad, ainfo = arc_mesh(res); gun_ids['arc'] = put(ad)
    shield_ids = {}; sinfo = {}
    for kind in SHIELD_KINDS:
        sd, sinfo[kind] = shield_mesh(f, kind); shield_ids[kind] = put(sd)
    mats = None
    if colours: mats, next_id = add_enemy_materials(bf, next_id)
    done = {}
    for m in MODELS:
        src = resolve(f, m); stock = source_slot(sets, m)
        assert stock['prefabs'][m['slot']] == (0, m['live']), (m['key'], 'slot does not hold the expected stock prefab')
        assert ragdoll_of.get(src['live']['root']) == m['rag'], (m['key'], 'RagdollDB does not pair these prefabs')
        mesh_id = info = mount = None; part_ids = {}; tris = 0; note = []
        if not is_static(m):
            md, info = skinned_mesh(f, m, src['live']['smr'], colours); mesh_id = put(md); tris = info['tris']
            assert info['tris'] + (ginfo[m['gun']]['tris'] if m['gun'] else 0) <= MAX_TRIS, (m['key'], info['tris'])
            note.append('mesh %d "%s" %d verts %d tris (%s)%s' % (mesh_id, m['mesh'], info['verts'], info['tris'], '+'.join(str(len(x)) for x in info['I']),
                                                                 ', materials %s' % info['slots'] if info['slots'] else ''))
        if m.get('mount'):
            xd, xinfo = skinned_mesh(f, m, src['live']['mount'], colours, mount=True); mount = (put(xd), xinfo)
            assert xinfo['tris'] <= MAX_TRIS, (m['key'], 'mount', xinfo['tris'])
            note.append('mount mesh %d "%s" %d tris on %s%s' % (mount[0], m['mount']['name'], xinfo['tris'], xinfo['bones_used'], ', materials %s' % xinfo['slots'] if xinfo['slots'] else ''))
        for part, (flt, rend) in src['live']['statics'].items():
            pd, pinfo = part_mesh(f, m, part, rend); part_ids[part] = put(pd); tris += pinfo['tris']
            if 'rag' in src and part in src['rag']['statics']:       # the ragdoll's part: same frame and material order, so the same mesh
                rr = src['rag']['statics'][part][1]
                assert [_mat_key(f, pp) for pp in f.objects[rr].read_typetree()['m_Materials']] == [_mat_key(f, pp) for pp in f.objects[rend].read_typetree()['m_Materials']]
                for a_, b_ in ((flt, src['rag']['statics'][part][0]),):
                    ta, tb = (f.objects[f.objects[x].read_typetree()['m_GameObject']['m_PathID']].read_typetree()['m_Name'] for x in (a_, b_)); assert ta == tb, (ta, tb)
        if part_ids:
            assert tris <= MAX_TRIS, (m['key'], tris); note.append('static parts %s, %d tris in all' % (part_ids, tris))
        lmap, next_id = clone_model(f, m, 'live', src['live'], next_id, kinds, mesh_id, info, gun_ids, shield_ids, mats, mount, part_ids)
        if own_rag(m):
            rmap, next_id = clone_model(f, m, 'rag', src['rag'], next_id, kinds, mesh_id, info, gun_ids, shield_ids, mats, None, part_ids)
            ragdoll = rmap[m['rag']]; note.append('ragdoll %s pathID %d' % (m['rag_name'], ragdoll))
        else:
            owner = MODEL[m['rag_share']]; assert owner['set'] == m['set'] and owner['rag'] == m['rag'] and owner['scale'] == m['scale'], (m['key'], 'cannot share that ragdoll')
            ragdoll = done[owner['key']]['ragdoll']; note.append('ragdoll shared with %s (pathID %d)' % (owner['key'], ragdoll))
        done[m['key']] = dict(mesh=mesh_id, enemy=lmap[m['live']], live_go=lmap[src['live']['root']], ragdoll=ragdoll, info=info, mount=mount, parts=part_ids)
        print('  %-9s set "%s" slot %d: prefab %s (clone of %s) script pathID %d%s; %s'
              % (m['key'], m['set'], m['slot'], m['live_name'], _name(f, src['live']['root']), lmap[m['live']],
                 ', root scale %.2f' % m['scale'] if m['scale'] != 1 else '', '; '.join(note)))
    b = bytearray(raw)
    for new, source in NEW_SETS:
        s = sets[STOCK_SETS.index(source)]; tail = bytearray(raw[s['tail_at']:s['end']]); mine = [m for m in MODELS if m['set'] == new]
        assert sorted([m['slot'] for m in mine] + SLOTS_LEFT_STOCK[new]) == list(range(10)), (new, 'every slot is either re-made or listed as left stock')
        for m in mine: struct.pack_into('<iq', tail, s['prefab_at'] - s['tail_at'] + 12 * m['slot'], 0, done[m['key']]['enemy'])
        b += K.wstring(new) + tail
    assert sets_at(raw) == ENEMY_SETS_AT
    struct.pack_into('<I', b, ENEMY_SETS_AT, len(sets) + len(NEW_SETS)); edb.set_raw_data(bytes(b))
    rb = bytearray(rraw)
    for m in MODELS: rb += struct.pack('<iqiqII', 0, done[m['key']]['live_go'], 0, done[m['key']]['ragdoll'], 0, 0)
    struct.pack_into('<I', rb, rbody, len(profiles) + len(MODELS)); rdb.set_raw_data(bytes(rb))
    f.mark_changed()
    if mats: print('  enemy materials (fixed colour, not palette driven): %s' % {MAT_NAME(k): (v['mat'], v['dis']) for k, v in mats.items()})
    print('enemy sets %s (index %d..): gun meshes %s (%d tris each), shield meshes %s, %d models, %d new objects '
          '(pathID %d..%d) in %s' % ([n for n, _ in NEW_SETS], len(sets), gun_ids, ginfo[GUN_SCALES[0]]['tris'], {k: (v, sinfo[k]['tris']) for k, v in shield_ids.items()},
                                    len(MODELS), next_id - first, first, next_id - 1, SA1))
    return done


# ------------------------------------------------------------------ desktop preview (bind pose + skeleton)
def _raster(tris, cols, yaw, size, span, centre, lines=()):
    """z-buffered flat shading, back faces culled with the game's winding. Camera in front of the enemy at yaw 0."""
    from PIL import Image, ImageDraw
    a = np.radians(yaw); R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    V = (tris - centre) @ R.T; sc = size / span
    sx = size / 2 - V[..., 0] * sc; sy = size / 2 - V[..., 1] * sc; dep = V[..., 2]     # viewer looks along -z
    nrm = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)[:, None]
    light = np.array([.45, .6, .66]); light /= np.linalg.norm(light)
    img = np.zeros((size, size, 3), np.uint8); img[:] = BG; zb = np.full((size, size), -np.inf)
    for i in range(len(V)):
        if nrm[i, 2] <= 0: continue
        xs, ys, zs = sx[i], sy[i], dep[i]
        x0, x1 = int(max(0, np.floor(xs.min()))), int(min(size - 1, np.ceil(xs.max())))
        y0, y1 = int(max(0, np.floor(ys.min()))), int(min(size - 1, np.ceil(ys.max())))
        if x1 < x0 or y1 < y0: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-9: continue
        w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        w2 = 1 - w0 - w1; z = w0 * zs[0] + w1 * zs[1] + w2 * zs[2]
        reg = zb[y0:y1 + 1, x0:x1 + 1]; m = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4) & (z > reg)
        if not m.any(): continue
        reg[m] = z[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = np.clip(np.array(cols[i], float) * (.35 + .8 * max(0.0, float(nrm[i] @ light))), 0, 255)
    im = Image.fromarray(img); dr = ImageDraw.Draw(im)
    for p, q, c in lines:
        a2, b2 = (np.array(p) - centre) @ R.T, (np.array(q) - centre) @ R.T
        dr.line([(size / 2 - a2[0] * sc, size / 2 - a2[1] * sc), (size / 2 - b2[0] * sc, size / 2 - b2[1] * sc)], fill=c, width=2)
        dr.ellipse([size / 2 - b2[0] * sc - 2, size / 2 - b2[1] * sc - 2, size / 2 - b2[0] * sc + 2, size / 2 - b2[1] * sc + 2], fill=(255, 255, 255))
    return im


def _pose(sk, rot):
    """per-bone 4x4 deltas for rotations (degrees about bind-space x, y, z) applied at joints, children follow."""
    n = len(sk['names']); D = [np.eye(4) for _ in range(n)]
    order = sorted(range(n), key=lambda i: len(_chain(sk, i)))
    for i in order:
        par = sk['parents'][i]; base = D[par] if par >= 0 else np.eye(4)
        if sk['names'][i] in rot:
            ax, ay, az = np.radians(rot[sk['names'][i]])
            Rx = np.array([[1, 0, 0], [0, np.cos(ax), -np.sin(ax)], [0, np.sin(ax), np.cos(ax)]])
            Ry = np.array([[np.cos(ay), 0, np.sin(ay)], [0, 1, 0], [-np.sin(ay), 0, np.cos(ay)]])
            Rz = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
            M = np.eye(4); M[:3, :3] = Ry @ Rx @ Rz; j = sk['J'][sk['names'][i]]; M[:3, 3] = j - M[:3, :3] @ j
            D[i] = base @ M
        else:
            D[i] = base
    return D


def _chain(sk, i):
    out = []
    while i >= 0: out.append(i); i = sk['parents'][i]
    return out


PALETTE = {'program': ((38, 52, 66), (60, 235, 255)), 'skull': ((214, 204, 176), (255, 80, 60))}
STOCK_GLOW_RGB = (110, 245, 235)             # stand-in for the stock palette glow in the coloured previews
BG = (58, 60, 68)


def _world(f, go):
    """prefab-space matrix of GameObject `go` from the serialized local transforms."""
    M = np.eye(4)
    while go:
        t = f.objects[_tr(f, go)].read_typetree()
        q = t['m_LocalRotation']; x, y, z, w = q['x'], q['y'], q['z'], q['w']; s = t['m_LocalScale']; p = t['m_LocalPosition']
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        L = np.eye(4); L[:3, :3] = R * np.array([s['x'], s['y'], s['z']]); L[:3, 3] = [p['x'], p['y'], p['z']]
        M = L @ M; fa = t['m_Father']['m_PathID']; go = f.objects[fa].read_typetree()['m_GameObject']['m_PathID'] if fa else 0
    return M


# ------------------------------------------------------------------ commands
def cmd_preview(a):
    """the sheets are drawn by pw_preview6.py (same folder): one per model, tier sheets, set overviews."""
    import subprocess
    cmd = [sys.executable, '-I', os.path.join(HERE, 'pw_preview6.py'), '--dir', a.png_dir, '--work', a.work, '--obb', a.obb]
    if a.model != 'all': cmd += ['--only', a.model, '--no-tiers']
    subprocess.check_call(cmd)


def cmd_build(a):
    out = os.path.realpath(a.out)
    assert out != os.path.realpath(a.obb) and '/PistolWhipBolterMod/patched/' not in out and '/PistolWhipBolterMod/original/' not in out
    pm = meshpatch(); os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    data = os.path.join(a.work, 'orig', 'data.unity3d')
    if not os.path.exists(data) or K.sha256(data) != K.DATA_SHA256: K.extract_data(a.obb, data)
    assert K.sha256(data) == K.DATA_SHA256, 'data.unity3d is not the 1.6.0.2 original'
    env, bf = pm.load(data)
    if not a.no_kit:                                              # pw_modkit's own steps, unchanged
        if not a.no_boltgun: K.apply_boltgun(pm, bf, data, os.path.join(HOME, 'boltgun.obj'))
        K.add_hidden_obstacle_set(bf); K.add_flat_materials(bf)
    add_marine_set(bf)
    new_data = os.path.join(a.work, 'new', 'data.unity3d'); os.makedirs(os.path.dirname(new_data), exist_ok=True)
    pm.save(bf, new_data)
    pm.cmd_obb(argparse.Namespace(obb=a.obb, data=new_data, out=a.out))
    print('built', a.out, 'sha256', K.sha256(a.out))


def cmd_verify(a):
    import UnityPy
    pm = meshpatch(); t0 = time.time()
    with zipfile.ZipFile(a.obb) as zo, zipfile.ZipFile(a.out) as zn:
        io, inn = zo.infolist(), zn.infolist()
        assert [i.filename for i in io] == [i.filename for i in inn], 'entry list differs'
        diff = [x.filename for x, y in zip(io, inn) if (x.CRC, x.file_size, x.compress_type) != (y.CRC, y.file_size, y.compress_type)]
        assert diff == [K.DATA_NAME], diff
        assert zn.testzip() is None
    print('zip: %d entries, same names/order, CRC test OK, only %s differs' % (len(io), K.DATA_NAME))
    od = os.path.join(a.work, 'orig', 'data.unity3d')
    if not os.path.exists(od) or K.sha256(od) != K.DATA_SHA256: K.extract_data(a.obb, od)
    nd = K.extract_data(a.out, os.path.join(a.work, 'verify', 'data.unity3d'))
    A = list(UnityPy.load(od).files.values())[0]; B = list(UnityPy.load(nd).files.values())[0]
    assert list(A.files) == list(B.files)
    changed, added = [], {}
    for fn, fa in A.files.items():
        fb = B.files[fn]
        if not hasattr(fa, 'objects'):
            assert bytes(fa.bytes) == bytes(fb.bytes), fn + ' differs'; continue
        assert K.ext_names(fa) == K.ext_names(fb) and len(fa.types) == len(fb.types), fn
        assert not set(fa.objects) - set(fb.objects), 'objects lost in ' + fn
        for pid, o in fa.objects.items():
            n = fb.objects[pid]; assert (o.type_id, o.class_id) == (n.type_id, n.class_id)
            if o.get_raw_data() != n.get_raw_data(): changed.append((fn, pid, o.type.name))
        added[fn] = sorted(set(fb.objects) - set(fa.objects))
    # stock objects: only the lists that grew may differ (plus what pw_modkit's own steps touch)
    kit_ok = {(SA1, K.LEVEL_ASSET_DB), (SA1, K.BOLT_MESH), (K.LV1, K.SCENE_APPEARANCE)}
    mine = {(SA1, ENEMY_DB), (SA1, RAGDOLL_DB)}
    other = [c for c in changed if (c[0], c[1]) not in mine]
    for fn, pid, tn in other: assert (fn, pid) in kit_ok or tn == 'SkinnedMeshRenderer', ('unexpected change', fn, pid, tn)
    assert mine <= {(c[0], c[1]) for c in changed} and not any(v for k, v in added.items() if k != SA1)
    print('stock objects changed: EnemyDB, RagdollDB%s; objects added to %s: %d (pathID %d..%d); nothing lost'
          % (''.join(', %s#%d %s' % c for c in other if c[2] != 'SkinnedMeshRenderer')
             + (', %d SkinnedMeshRenderer bounds (boltgun step)' % sum(c[2] == 'SkinnedMeshRenderer' for c in other) if other else ''),
             SA1, len(added[SA1]), added[SA1][0], added[SA1][-1]))
    verify_marine_set(A, B, set(added[SA1]), pm)
    print('VERIFY OK  (%.0fs)  sha256 %s' % (time.time() - t0, K.sha256(a.out)))


def verify_marine_set(A, B, new_ids, pm=None, fx=None):
    """the checks of this module, shared with pw_modkit.py verify. A / B = the original and the produced bundle
    (UnityPy BundleFile), new_ids = every pathID that B's sharedassets1 has and A's does not (other steps may have
    added objects too). Nothing here assumes a fixed pathID for a new object: everything is reached from the new
    entries of EnemyDB and RagdollDB. Returns the set of pathIDs that belong to this step (clones + meshes).
    Every object of every clone is compared with its stock source; a script must equal the source with its pinned
    same-prefab references remapped (and the material arrays this module rewrites), a native object may differ only
    in the fields the model replaces; every new mesh is regenerated from the original and compared byte for byte.
    fx = pw_fx.Allowance when the build also ran the fx step, else None. It is the ONLY way a clone may differ from
    what this module wrote, and only in: projectiles[0] / cheapProjectile / muzzleFlash of the NEW sets, appended
    projectilePoolSizes entries, and on a ragdoll clone that carries Detachables: the Detachable list of its Ragdoll
    script, piece Transforms appended to bone m_Children, piece bones appended to the SkinnedMeshRenderer with its own
    mesh, and Rigidbody masses. The fx objects themselves are checked by pw_fx.verify_fx."""
    pm = pm or meshpatch()
    oa, f = A.files[SA1], B.files[SA1]; head = lambda pid: K.mb_head(f.objects[pid].get_raw_data())
    # --- the sets resolve by name; stock sets byte-identical and in place
    oraw, nraw = oa.objects[ENEMY_DB].get_raw_data(), f.objects[ENEMY_DB].get_raw_data()
    osets, nsets = parse_enemy_db(oraw), parse_enemy_db(nraw)
    at = sets_at(nraw); grow = at - ENEMY_SETS_AT; pool_end = POOL_AT + 4 + 20 * POOL_STOCK
    assert sets_at(oraw) == ENEMY_SETS_AT and (grow == 0 or fx is not None), 'projectilePoolSizes grew without the fx step'
    # stock part of EnemyDB: identical apart from the two counts of the lists that grow (pool sizes, enemySets)
    assert nraw[:POOL_AT] == oraw[:POOL_AT] and nraw[POOL_AT + 4:pool_end] == oraw[POOL_AT + 4:pool_end], 'stock pool sizes changed'
    assert nraw[pool_end + grow:at] == oraw[pool_end:ENEMY_SETS_AT] and nraw[at + 4:len(oraw) + grow] == oraw[ENEMY_SETS_AT + 4:]
    names = [s['name'] for s in nsets]; assert names == STOCK_SETS + [n for n, _ in NEW_SETS]
    enemy_of = {}
    for new, source in NEW_SETS:
        ms, ns = nsets[names.index(new)], nsets[names.index(source)]; slots = {m['slot']: m for m in MODELS if m['set'] == new}
        assert nraw[ms['tail_at']:ms['prefab_at']] == nraw[ns['tail_at']:ns['prefab_at']], 'sound state differs from the source set'
        assert nraw[ms['prefab_at'] + 120:ms['end']] == nraw[ns['prefab_at'] + 120:ns['end']] or (fx and fx.same_tail(nraw, ms, ns, new_ids)), \
            'projectiles / effects differ from the source set'
        for i, (a_, b_) in enumerate(zip(ms['prefabs'], ns['prefabs'])):
            if i in slots:                                        # a clone of the prefab its model names (asserted object by object below)
                assert a_[0] == 0 and a_[1] in new_ids and source_slot(nsets, slots[i])['prefabs'][i] == (0, slots[i]['live']); enemy_of[slots[i]['key']] = a_[1]
            else:
                assert i in SLOTS_LEFT_STOCK[new] and a_ == b_ and a_[1] in oa.objects
        print('enemySets: "%s" resolves at index %d = copy of "%s" with slots %s re-made (%s); left on the stock prefab: slot %s'
              % (new, names.index(new), source, sorted(slots), ', '.join('%d %s' % (i, slots[i]['key']) for i in sorted(slots)), SLOTS_LEFT_STOCK[new]))
    oprof, _ = parse_ragdoll_db(oa.objects[RAGDOLL_DB].get_raw_data()); nprof, _ = parse_ragdoll_db(f.objects[RAGDOLL_DB].get_raw_data())
    assert nprof[:len(oprof)] == oprof and len(nprof) == len(oprof) + len(MODELS) and len(enemy_of) == len(MODELS)
    kinds = script_kinds(f); mesh_ids = set(); clone_ids = set(); regen = {}; rag_of_model = {}
    # --- which mode was this built in? Coloured = the step added Material objects (fixed-colour enemy materials)
    by_name = {}
    for i in sorted(new_ids):
        if f.objects[i].type.name == 'Material':
            nm_ = f.objects[i].read_typetree()['m_Name']
            if nm_.startswith(('EnemyPaint_', 'EnemyGlow_')): assert nm_ not in by_name; by_name[nm_] = i
    colours = bool(by_name); mats = None; mat_ids = set(by_name.values())
    if colours:
        mats = {n: {'mat': by_name[MAT_NAME(n)], 'dis': by_name[MAT_NAME(n) + '_Dissolve']} for n in ENEMY_COLOURS}
        assert len(by_name) == 2 * len(ENEMY_COLOURS)
        resB = B.files[RES]; flat = lambda d: dict([(k, v) for k, v in d['m_SavedProperties']['m_Floats']] + [(k, tuple(v[c] for c in 'rgba')) for k, v in d['m_SavedProperties']['m_Colors']])
        for n, rgb in ENEMY_COLOURS.items():
            lit = n in dict((a_, b_) for a_, b_, _ in ENEMY_PAINTS); edge = dict((a_, c_) for a_, b_, c_ in ENEMY_PAINTS).get(n)
            for which_, (sf_, spid) in (('mat', (resB, SRC_BODY if lit else SRC_GLOW)), ('dis', (oa, SRC_BODY_DIS if lit else SRC_GLOW_DIS))):
                d = f.objects[mats[n][which_]].read_typetree(); s0 = sf_.objects[spid].read_typetree(); sh = d['m_Shader']
                want_sh = ENEMY_SHADERS[('body' if lit else 'glow') + ('_dis' if which_ == 'dis' else '')]
                assert (K.ext_names(f)[sh['m_FileID'] - 1], sh['m_PathID']) == want_sh == (K.ext_names(sf_)[s0['m_Shader']['m_FileID'] - 1], s0['m_Shader']['m_PathID'])
                assert all(d[k] == s0[k] for k in ('m_ValidKeywords', 'm_InvalidKeywords', 'm_LightmapFlags', 'm_EnableInstancingVariants', 'm_CustomRenderQueue', 'stringTagMap', 'disabledShaderPasses'))
                tex = d['m_SavedProperties']['m_TexEnvs']; assert [k for k, _ in tex] == [k for k, _ in s0['m_SavedProperties']['m_TexEnvs']]
                for (k, v), (_, v0) in zip(tex, s0['m_SavedProperties']['m_TexEnvs']):
                    tp = v['m_Texture']; assert tp['m_PathID'] == v0['m_Texture']['m_PathID']
                    if tp['m_PathID']: assert (B.files[K.ext_names(f)[tp['m_FileID'] - 1]] if tp['m_FileID'] else f).objects[tp['m_PathID']].type.name == 'Texture2D'
                a_, b_ = flat(d), flat(s0); dif = sorted(k for k in a_ if a_[k] != b_[k]); assert set(a_) == set(b_)
                assert set(dif) <= ({'_HueMaster', '_Edgelight_Tint'} if lit else {'_Color'}), (n, dif)
                key = '_HueMaster' if lit else '_Color'
                assert all(abs(x - y) < 1e-6 for x, y in zip(a_[key][:3], rgb)) and a_[key][3] == b_[key][3]
                if lit: assert all(abs(x - y) < 1e-6 for x, y in zip(a_['_Edgelight_Tint'][:3], edge or tuple(c + (1.0 - c) * EDGE_MIX for c in rgb)))
            print('  material "%s" %d + "%s_Dissolve" %d: %s %s, shader/keywords/queue/every other value = stock %s; not a LiveMaterial entry'
                  % (MAT_NAME(n), mats[n]['mat'], MAT_NAME(n), mats[n]['dis'], '_HueMaster' if lit else '_Color', rgb, 'LiveMat_Enemies(Dissolve)' if lit else 'LiveMat_EnemyGlow(Dissolve)'))
    print('enemy colours: %s' % ('ON (%d fixed-colour materials)' % len(mat_ids) if colours else 'off (stock palette materials only)'))
    stock_gun = B.files[RES].objects[SRC_GUN_MESH].read_typetree(); total = 0

    def repainted(stock_mats, m, shield=False):                   # what clone_model.repaint makes of a static renderer's materials
        out = copy.deepcopy(stock_mats)
        for j, pp in enumerate(stock_mats):
            slot = static_slot(oa, m, pp, shield) if colours else None
            if slot: out[j] = {'m_FileID': 0, 'm_PathID': mats[slot]['mat']}
        return out
    for m, (live_go, rag_mb) in zip(MODELS, nprof[len(oprof):]):
        enemy = enemy_of[m['key']]; assert head(enemy)[0] == (0, live_go), 'RagdollDB profile is not for this enemy'
        src = resolve(oa, m); model_mesh = mount_mesh = None; part_ids = {}
        if own_rag(m): assert rag_mb in new_ids and rag_mb not in rag_of_model.values(); rag_of_model[m['key']] = rag_mb
        else: assert rag_mb == rag_of_model[m['rag_share']], (m['key'], 'does not share the ragdoll it should')
        exp_d = exp = slots = xexp = None
        if not is_static(m): exp_d, exp = skinned_mesh(oa, m, src['live']['smr'], colours); slots = exp['slots']
        if m.get('mount'): xexp = skinned_mesh(oa, m, src['live']['mount'], colours, mount=True)
        pexp = {part: part_mesh(oa, m, part, rend) for part, (_, rend) in src['live']['statics'].items()}
        for which, root in ((('live', live_go), ('rag', head(rag_mb)[0][1])) if own_rag(m) else (('live', live_go),)):
            s = src[which]; oids = s['ids']; ids = K.collect_prefab(f, root); oset = set(oids)
            # objects the fx step hung on this ragdoll (Detachable pieces: GameObject, Transform, Rigidbody, BoxCollider)
            extra = fx.pieces(f, rag_mb, new_ids) if (fx and which == 'rag') else set()
            assert extra <= set(ids); ids = [i for i in ids if i not in extra]; inside = set(ids); reach = inside | extra
            assert len(ids) == len(oids) and inside <= new_ids and not inside & oset
            assert not inside & clone_ids, 'two clones share objects'; clone_ids |= inside
            assert f.objects[root].read_typetree()['m_Name'] == m[which + '_name']
            nref = 0; back = dict(zip(ids, oids)); fwd = dict(zip(oids, ids))
            assert fwd[s['mb']] == (enemy if which == 'live' else rag_mb)
            part_flt = {flt: k for k, (flt, _) in s['statics'].items()}; part_rnd = {rnd: k for k, (_, rnd) in s['statics'].items()}
            for i in ids:
                o = f.objects[i]; tn = o.type.name; so = oa.objects[back[i]]; assert so.type.name == tn
                if tn == 'MonoBehaviour':
                    raw = o.get_raw_data(); sraw = so.get_raw_data()
                    (gf, gp), en, script, _, _ = K.mb_head(raw); assert gf == 0 and gp in inside and script == K.mb_head(sraw)[2]
                    # the clone must be exactly: the source with its same-prefab references remapped (pinned layout),
                    # then the per-submesh / per-part material arrays rewritten if the build is coloured
                    ref = recolour_script(oa, m, s, back[i], kinds[script], remap_script(sraw, kinds[script], fwd), fwd, slots, mats)
                    cmp_ = fx.without_detachables(raw) if (extra and i == rag_mb) else raw
                    assert ref == cmp_, ('script differs from its source outside the remapped references', m['key'], which, kinds[script])
                    assert (len(cmp_) == len(sraw)) or (colours and back[i] in (s['dissolve'], s['mb']))
                    nref += len(expected_pptrs(sraw, kinds[script]))
                    for p in range(0, len(raw) - 11, 4):
                        fid, pid = U('<iq', raw, p); assert not (fid == 0 and pid in oset), 'clone script points at the source prefab'
                else:
                    d = o.read_typetree(); assert K.write_tree(o, d) == o.get_raw_data()

                    def chk(pp):
                        nonlocal nref
                        if pp['m_PathID'] == 0: return
                        if pp['m_FileID'] == 0:
                            assert pp['m_PathID'] in f.objects, 'dangling PPtr'; assert pp['m_PathID'] not in oset, 'clone points at the source prefab'
                            assert pp['m_PathID'] in reach or pp['m_PathID'] not in new_ids or f.objects[pp['m_PathID']].type.name == 'Mesh' or pp['m_PathID'] in mat_ids
                        else:
                            ext = B.files[K.ext_names(f)[pp['m_FileID'] - 1]]; assert pp['m_PathID'] in ext.objects, 'dangling external PPtr'
                        nref += 1
                    K.walk_pptrs(d, chk)
                    if tn != 'GameObject': assert d['m_GameObject']['m_PathID'] in inside
                    else:
                        for c in d['m_Component']:
                            co = f.objects[c['component']['m_PathID']]; cr = co.get_raw_data()
                            gp = U('<iq', cr, 0)[1] if co.type.name == 'MonoBehaviour' else co.read_typetree()['m_GameObject']['m_PathID']
                            assert gp == i, 'component does not point back at its GameObject'
                    if tn == 'Transform':
                        assert all(c['m_PathID'] in reach for c in d['m_Children']) and (d['m_Father']['m_PathID'] in inside or i == ids[1])
                    # a native object may differ from its source only where the model says so
                    sd = so.read_typetree()

                    def unmap(pp):
                        if pp['m_FileID'] == 0 and pp['m_PathID'] in back: pp['m_PathID'] = back[pp['m_PathID']]
                    dd = copy.deepcopy(d); K.walk_pptrs(dd, unmap)
                    diff = sorted(k for k in sd if sd[k] != dd[k]); bi = back[i]
                    allow = []
                    if bi == s['root']: allow = ['m_Name']
                    if bi == oids[1] and m['scale'] != 1.0: allow = ['m_LocalScale']
                    if s['smr'] and bi == s['smr']: allow = ['m_AABB', 'm_Bones', 'm_Mesh'] + (['m_Materials'] if slots else [])
                    if s['mount'] and bi == s['mount']: allow = ['m_AABB', 'm_Mesh'] + (['m_Materials'] if xexp[1]['slots'] else [])
                    if colours and s['shield_renderer'] and bi == s['shield_renderer']: allow = ['m_Materials']
                    if colours and bi in part_rnd: allow = ['m_Materials']
                    if bi in (s['gun_filter'], s['shield_filter']) or bi in part_flt or bi in s['gun_swaps']: allow = ['m_Mesh']
                    if s['muzzle_tr'] and bi == s['muzzle_tr']: allow = ['m_LocalPosition']
                    if extra: allow = allow + fx.allow(m, tn, sd, dd, extra)
                    assert set(diff) <= set(allow), ('clone differs from its source', m['key'], which, tn, bi, diff)
            # the things the model replaces
            if not is_static(m):
                smr = f.objects[fwd[s['smr']]].read_typetree(); osmr = oa.objects[s['smr']].read_typetree()
                mesh_id = smr['m_Mesh']['m_PathID']; assert smr['m_Mesh']['m_FileID'] == 0 and mesh_id in new_ids
                sk = read_skeleton(oa, src['live']['smr']); nsk = len(sk['names'])
                if extra:                                         # the fx ragdoll mesh: the kit's bones first, then one bone per piece
                    assert model_mesh is not None and mesh_id != model_mesh and f.objects[mesh_id].type.name == 'Mesh'
                    assert len(smr['m_Bones']) > nsk and all(b['m_PathID'] in extra for b in smr['m_Bones'][nsk:])
                else:
                    assert model_mesh in (None, mesh_id) and len(smr['m_Bones']) == nsk; model_mesh = mesh_id
                assert [_name(f, f.objects[b['m_PathID']].read_typetree()['m_GameObject']['m_PathID']) for b in smr['m_Bones'][:nsk]] == sk['names']
                assert all(b['m_PathID'] in reach for b in smr['m_Bones']) and back[smr['m_RootBone']['m_PathID']] == osmr['m_RootBone']['m_PathID']
                if slots:
                    assert smr['m_Materials'] == material_pptrs(f, slots, mats) and len(smr['m_Materials']) == len(exp_d['m_SubMeshes'])
                    # SkinnedDissolve: one dissolve material per submesh; Killable.ShieldedMaterials: one per submesh
                    draw = f.objects[fwd[s['dissolve']]].get_raw_data(); assert U('<I', draw, 32)[0] == len(slots)
                    assert [U('<iq', draw, 36 + 12 * j) for j in range(len(slots))] == [(0, SRC_GLOW_DIS) if c == 'glow' else (0, mats[c]['dis']) for c in slots]
                    if which == 'live' and not is_skull(m):
                        eraw = f.objects[enemy].get_raw_data(); assert U('<I', eraw, 236)[0] == len(slots) == len(smr['m_Materials'])
                        assert all(U('<iq', eraw, 240 + 12 * j) in ((0, SRC_SHIELDED), (K.file_id(f, RES), SRC_GLOW)) for j in range(len(slots)))
                else:
                    assert smr['m_Materials'] == osmr['m_Materials'] and len(smr['m_Materials']) == len(exp_d['m_SubMeshes'])
            if s['mount']:                                        # the mount keeps its bones (stock bind-pose order) and gets the new mesh
                xs = f.objects[fwd[s['mount']]].read_typetree(); mount_mesh = xs['m_Mesh']['m_PathID']
                assert xs['m_Mesh']['m_FileID'] == 0 and mount_mesh in new_ids
                assert all(abs(xs['m_AABB'][a_][k] - xexp[1]['smr_aabb'][a_][k]) < 1e-5 for a_ in ('m_Center', 'm_Extent') for k in 'xyz')
                assert xs['m_Materials'] == (material_pptrs(f, xexp[1]['slots'], mats) if xexp[1]['slots'] else oa.objects[s['mount']].read_typetree()['m_Materials'])
                assert len(xs['m_Materials']) == len(xexp[0]['m_SubMeshes'])
            for part, (flt, rnd) in s['statics'].items():
                pid_ = f.objects[fwd[flt]].read_typetree()['m_Mesh']; assert pid_['m_FileID'] == 0 and pid_['m_PathID'] in new_ids
                assert part_ids.setdefault(part, pid_['m_PathID']) == pid_['m_PathID'], 'live and ragdoll use different part meshes'
                ostock = oa.objects[rnd].read_typetree()['m_Materials']
                assert f.objects[fwd[rnd]].read_typetree()['m_Materials'] == repainted(ostock, m) and len(ostock) == len(pexp[part][0]['m_SubMeshes'])
                assert [_mat_key(oa, pp) for pp in ostock] == [_mat_key(oa, pp) for pp in oa.objects[src['live']['statics'][part][1]].read_typetree()['m_Materials']]
            rt = f.objects[ids[1]].read_typetree(); assert all(abs(rt['m_LocalScale'][k] - m['scale']) < 1e-6 for k in 'xyz')
            if m['gun']:
                gid = f.objects[fwd[s['gun_filter']]].read_typetree()['m_Mesh']; assert gid['m_FileID'] == 0 and gid['m_PathID'] in new_ids
                mesh_ids.add(gid['m_PathID']); regen.setdefault(gid['m_PathID'], ('gun', m['gun']))
                assert regen[gid['m_PathID']] == ('gun', m['gun'])
                if s['muzzle_tr']:
                    mz = f.objects[fwd[s['muzzle_tr']]].read_typetree()['m_LocalPosition']
                    assert all(abs(mz[k] - v) < 1e-6 for k, v in zip('xyz', muzzle_of(m['gun'])))
            for g_ in s['gun_swaps']:
                gid = f.objects[fwd[g_]].read_typetree()['m_Mesh']; assert gid['m_FileID'] == 0 and gid['m_PathID'] in new_ids
                mesh_ids.add(gid['m_PathID']); regen.setdefault(gid['m_PathID'], ('arc', None)); assert regen[gid['m_PathID']] == ('arc', None)
            if m.get('shield'):
                sid = f.objects[fwd[s['shield_filter']]].read_typetree()['m_Mesh']; assert sid['m_FileID'] == 0 and sid['m_PathID'] in new_ids
                mesh_ids.add(sid['m_PathID']); regen.setdefault(sid['m_PathID'], ('shield', m['shield'])); assert regen[sid['m_PathID']] == ('shield', m['shield'])
                assert f.objects[fwd[s['shield_renderer']]].read_typetree()['m_Materials'] == repainted(oa.objects[s['shield_renderer']].read_typetree()['m_Materials'], m, shield=True)
            ans = [(f.objects[i].read_typetree(), oa.objects[back[i]].read_typetree()) for i in ids if f.objects[i].type.name == 'Animator']
            assert all(x['m_Avatar'] == y['m_Avatar'] and x['m_Controller'] == y['m_Controller'] for x, y in ans)
            print('  %-9s %-30s %3d objects, %4d references resolve inside the clone or to stock objects; Animator/Avatar/'
                  'scripts as %s; root scale %.2f%s' % (m['key'], m[which + '_name'], len(ids), nref, _name(oa, s['root']), m['scale'],
                                                        '; + %d fx piece objects (Detachables), see fx below' % len(extra) if extra else ''))
        if not own_rag(m): print('  %-9s ragdoll: the clone of model "%s" (RagdollDB pairs it with this prefab too, as stock does for this slot)' % (m['key'], m['rag_share']))
        # --- the meshes: regenerate from the original and compare bytes
        if not is_static(m):
            mesh_ids.add(model_mesh); regen[model_mesh] = ('model', m['key'])
            md = f.objects[model_mesh].read_typetree(); mm = pm.decode(md); od_ = oa.objects[m['src_mesh']].read_typetree(); sk = read_skeleton(oa, src['live']['smr'])
            smr = f.objects[dict(zip(src['live']['ids'], K.collect_prefab(f, live_go)))[src['live']['smr']]].read_typetree()
            assert md['m_Name'] == m['mesh'] and md['m_BindPose'] == od_['m_BindPose'] and len(md['m_BindPose']) == len(sk['names']) == len(md['m_BonesAABB'])
            assert md['m_VertexData']['m_Channels'] == od_['m_VertexData']['m_Channels'] and len(md['m_SubMeshes']) == len(smr['m_Materials'])
            assert slots or len(md['m_SubMeshes']) == len(od_['m_SubMeshes'])
            nv = md['m_VertexData']['m_VertexCount']; T = mm['idx'].reshape(-1, 3)
            assert nv == exp['verts'] and len(T) == exp['tris'] and K.write_tree(f.objects[model_mesh], exp_d) == f.objects[model_mesh].get_raw_data()
            assert mm['bi'].max() < len(sk['names']) and T.max() < nv and (mm['bi'][:, 1:] == 0).all()
            if 'bw' in mm: assert (mm['bw'][:, 0] == 1).all() and np.allclose(mm['bw'].sum(1), 1)
            assert sum(s_['indexCount'] for s_ in md['m_SubMeshes']) == T.size and all(s_['indexCount'] for s_ in md['m_SubMeshes'])
            P = mm['pos'].astype('f8'); g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            assert ((g * mm['normal'][T[:, 0]]).sum(1) > 0).all() and np.isfinite(P).all()
            used = sorted({sk['names'][b] for b in set(mm['bi'][:, 0].tolist())}); total += len(T)
            print('            mesh %d "%s": %d vertices, %d triangles (submeshes %s = materials %s; stock %s has %s), %d bind poses = %d bones, 1 bone per '
                  'vertex, winding as stock; %d bones carry geometry' % (model_mesh, m['mesh'], nv, len(T), [s_['indexCount'] // 3 for s_ in md['m_SubMeshes']], slots or 'stock',
                                                                        od_['m_Name'], [s_['indexCount'] // 3 for s_ in od_['m_SubMeshes']], len(sk['names']), len(sk['names']), len(used)))
            assert len(T) + (len(boltgun_triangles(1.0)) if m['gun'] else 0) <= MAX_TRIS
        if m.get('mount'):
            o = f.objects[mount_mesh]; xd = o.read_typetree(); stock_m = B.files[m['mount']['mesh'][0]].objects[m['mount']['mesh'][1]].read_typetree()
            assert o.type.name == 'Mesh' and K.write_tree(o, xexp[0]) == o.get_raw_data() and xd['m_BindPose'] == stock_m['m_BindPose'] and xd['m_Name'] == m['mount']['name']
            assert xd['m_VertexData']['m_Channels'] == stock_m['m_VertexData']['m_Channels'] and mount_mesh not in mesh_ids; mesh_ids.add(mount_mesh)
            print('            mount mesh %d "%s": %d triangles %s on the %d bones of stock "%s" (all geometry on %s), materials %s'
                  % (mount_mesh, xd['m_Name'], xexp[1]['tris'], [s_['indexCount'] // 3 for s_ in xd['m_SubMeshes']], len(xd['m_BindPose']), stock_m['m_Name'],
                     xexp[1]['bones_used'], xexp[1]['slots'] or 'stock'))
        tot_p = 0
        for part, pid_ in sorted(part_ids.items()):
            o = f.objects[pid_]; pd, pinfo = pexp[part]; fn_, sp_ = m['statics'][1][part][0]; stock_p = (B.files[fn_]).objects[sp_].read_typetree()
            assert o.type.name == 'Mesh' and K.write_tree(o, pd) == o.get_raw_data() and pd['m_VertexData']['m_Channels'] == stock_p['m_VertexData']['m_Channels']
            assert pid_ not in mesh_ids and len(pd['m_SubMeshes']) == len(stock_p['m_SubMeshes']); mesh_ids.add(pid_); tot_p += pinfo['tris']
        if part_ids:
            assert set(part_ids) == set(m['statics'][1]) and tot_p <= MAX_TRIS
            print('            static parts %s: %d triangles in all, each in the layout and submesh order of the stock part it replaces (%s)'
                  % (', '.join('%s=%d' % kv for kv in sorted(part_ids.items())), tot_p, ', '.join('%s#%d' % v[0] for v in m['statics'][1].values())))
    # --- the shared static meshes
    for pid, (what, arg) in sorted(regen.items()):
        if what == 'model': continue
        o = f.objects[pid]; d = o.read_typetree(); g = pm.decode(d)
        exp_d, exp = gun_mesh(B.files[RES], arg) if what == 'gun' else arc_mesh(B.files[RES]) if what == 'arc' else shield_mesh(oa, arg)
        ref = stock_gun if what in ('gun', 'arc') else oa.objects[SHIELDS[arg][0]].read_typetree()
        assert K.write_tree(o, exp_d) == o.get_raw_data() and d['m_VertexData']['m_Channels'] == ref['m_VertexData']['m_Channels']
        assert g['idx'].max() < len(g['pos']) and len(d['m_SubMeshes']) == len(ref['m_SubMeshes'])
        print('  mesh %d "%s": %d vertices, %d triangles %s, static (%s)' % (pid, d['m_Name'], len(g['pos']), len(g['idx']) // 3,
                                                                           [s_['indexCount'] // 3 for s_ in d['m_SubMeshes']], '%s %s' % (what, arg)))
    assert len(mesh_ids) == sum(model_meshes(m) for m in MODELS) + len(GUN_SCALES) + len(SHIELD_KINDS) + any(m.get('gun_swap') for m in MODELS) and not mesh_ids & clone_ids and mesh_ids <= new_ids
    assert all(f.objects[i].type.name == 'Mesh' for i in mesh_ids)
    assert len(clone_ids) == sum(sum(m['objects']) for m in MODELS)
    assert not mat_ids & (clone_ids | mesh_ids)
    print('  %d models, %d cloned objects, %d new meshes, %d new materials, %d skinned triangles in all' % (len(MODELS), len(clone_ids), len(mesh_ids), len(mat_ids), total))
    return clone_ids | mesh_ids | mat_ids


if __name__ == '__main__':
    scratch = ''
    work = os.path.join(scratch, 'marine', 'work') if os.path.isdir(scratch) else os.path.join(HERE, 'work_marine')
    orig = os.path.join(HOME, 'original', 'main.2105.com.cloudheadgames.pistolwhip.obb')
    outp = os.path.join(HERE, 'out_marine', 'main.2105.com.cloudheadgames.pistolwhip.obb')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('preview'); p.add_argument('obb', nargs='?', default=orig); p.add_argument('--png-dir', default=os.path.join(HERE, 'preview')); p.add_argument('--no-colours', action='store_true')
    p.add_argument('--model', default='all', choices=['all'] + [m['key'] for m in MODELS]); p.add_argument('--work', default=work)
    p = sp.add_parser('build'); p.add_argument('obb', nargs='?', default=orig); p.add_argument('out', nargs='?', default=outp)
    p.add_argument('--work', default=work); p.add_argument('--no-boltgun', action='store_true'); p.add_argument('--no-kit', action='store_true')
    p = sp.add_parser('verify'); p.add_argument('obb', nargs='?', default=orig); p.add_argument('out', nargs='?', default=outp)
    p.add_argument('--work', default=work)
    a = ap.parse_args(); globals()['cmd_' + a.cmd](a)
