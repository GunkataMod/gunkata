#!/usr/bin/env python3
"""pw_gun.py - ADDITIVE gun-case entries (the kit's gun list, GUNS) for Pistol Whip (Quest, 1.6.0.2). Local files only.

  python pw_gun.py test [--work DIR]      build data.unity3d only (no OBB), reload it and verify. Desktop check.
  python pw_gun.py banktest               build the Global.bnk variant in memory and verify it. Writes nothing.

Imports pw_modkit.py (same folder) for its helpers and pw_meshpatch.py for the obj -> mesh code. Meant to be called
by the build as a step AFTER the packs and INSTEAD of K.apply_boltgun: with this step the stock Glock mesh (742)
and its 15 SkinnedMeshRenderers stay byte-identical. `--gun-entry` adds the first gun of GUNS (the Boltgun) alone,
`--gun-case` adds every gun of GUNS, one step and one block of pathIDs each, in the order of the list.

A gun of the list is data: a mesh (an OBJ in the default pistol's mesh space), a muzzle point, the names the case
shows, a sound (a Wwise state of PlayerWeaponSoundSet whose branch of the pistol switch the kit creates, and the
synthesiser that fills it) and an icon (the default pistol's, or none as most stock guns have). Everything below
is written for the Boltgun and holds for each gun of the list with its own names.

What add_gun_entry(bf, gun) puts into sharedassets1.assets (one contiguous block of new pathIDs):
  * Mesh "Boltgun_geo": the stock pistol mesh 742 run through pw_meshpatch.cmd_replace with boltgun.obj (same call
    as K.apply_boltgun, but on a copy), i.e. the geometry already seen in the headset, as its own object.
  * clone of "Display Glock (Inert)" (15 objects) -> "Display Boltgun (Inert)" and of "Player Gun (Glock 22)"
    (124 objects) -> "Player Gun (Boltgun)"; only the SkinnedMeshRenderer mesh/bounds and the root names differ.
  * an icon: a Texture2D "Gunkata_Icon_Boltgun" (256 x 256 RGBA32, pixels inline) rendered from the gun's OBJ in the
    stock icons' flat style (a white side-on silhouette, muzzle to the right, on a dark square), and a Sprite of it
    built like the stock pistol's icon sprite. The game shows a gun's sprite on the achievement-unlock board only.
  * a GunSkinUnlockData "Boltgun" (copy of "Glock 22": unlockableKey "gun_boltgun", isUnlockableGun 0, GunType
    Pistol, DefaultGunSkin, its own icon sprite), pointing at the two clones.
And the stock objects it grows (nothing else in them changes, nothing moves):
  * the LAST GunSkinDatabase of GunSkinManagerSettings ("Gun Skin Database (Fantasy Pack)"): gunUnlockData[] +1,
    the serialized runtime list `guns` +1 (GunDataItem, a copy of the Glock's: not unlockable, visible) and
    `unlockData` +1 (after the last gun, before the skins: the stock order). Last database + last gun position, so
    no stock gun changes its place in any master list.
  * GunParameters.defaultGunSounds +1 (Boltgun -> the Wwise state `sound_state`), only if sound_state is given.
"""
import sys, os, struct, argparse, copy, time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = HERE
sys.path.insert(0, HERE)
import pw_modkit as K                                            # noqa: E402  (read only, never edited)
import gun_sounds as S                                           # noqa: E402

U = struct.unpack_from
SA1 = K.SA1
P = K.P                              # the active build description (platforms/)
GUN_SETTINGS = P.obj('gun.settings')         # GunSkinManagerSettings "GunSkinManager Settings (Launch)"
GUN_DB = P.obj('gun.skin_database')          # "Gun Skin Database (Fantasy Pack)" = last of additionalSkinDatabases
GUN_PARAMS, DEFAULT_SOUNDS_AT = P.obj('gun.parameters'), P.layout('gun_parameters_default_sounds_at')   # GunParameters; offset of defaultGunSounds (count)
SRC_UNLOCK = P.obj('gun.unlock_glock22')     # GunSkinUnlockData "Glock 22" (key gun_glock22)
SRC_PLAYER_GO, SRC_PLAYER_SMR, N_PLAYER = P.obj('gun.player_prefab'), P.obj('gun.player_renderer'), P.layout('gun_player_objects')        # "Player Gun (Glock 22)"
SRC_DISPLAY_GO, SRC_DISPLAY_SMR, N_DISPLAY = P.obj('gun.display_prefab'), P.obj('gun.display_renderer'), P.layout('gun_display_objects')  # "Display Glock (Inert)"
SRC_MESH = K.BOLT_MESH               # the stock pistol mesh (4 bones)
STATE_REF_LIKE = P.obj('gun.state_ref_like')    # WwiseStateReference of SFX_01 (identifies the script class)
# OBJ group -> bone of the stock pistol mesh (0 glock_magazine, 1 glock_trigger, 2 glock_body, 3 glock_slide): a gun's
# `magazine` drops on a reload and its `slide` / `slide_dark` cycle on each shot, with the game's own animations.
BONE_MAP = 'magazine=0,slide=3,slide_dark=3,default=2'
N_STOCK_DEFAULT_SOUNDS = 30          # GunParameters.defaultGunSounds in the original

# ------------------------------------------------------------------ the kit's guns
# One entry per gun, in the order they are added (which is their order in the case: after the last stock gun).
# A gun's ids depend on its `slot` alone, never on which other guns are built with it, so a gun is the same objects
# and the same sound bank items in every build that has it. To add a gun, append an entry (README, "Adding a gun").
#   key / name / title   unlockableKey (the save is keyed by it), the object name, and the title the case shows
#   obj                  the mesh: an OBJ beside this file, in the default pistol's mesh space (groups body, magazine,
#                        lumen: bolter_export.py / magnum_export.py write them)
#   muzzle               the barrel end in that space, or None to leave the clone's muzzle points where the default
#                        pistol has them (shots, flash and the shot's AudioSource come from there)
#   icon                 'render' = its own sprite, drawn from its OBJ in the stock icons' style (render_icon);
#                        'pistol' = the default pistol's sprite; None = no sprite (as 45 of the 61 stock guns)
#   sound                state: the PlayerWeaponSoundSet state the gun defaults to; state_id: its Wwise id;
#                        root: the node id the pistol switch gives that state's branch (the branch does not exist in
#                        the stock bank: the kit creates it); synth: which synthesiser fills its 16 samples.
#                        reuse=True instead: the gun defaults to a state that has its sounds already (a stock one, or
#                        the Laser Sword's SFX_16 for its test variants): no bank change of its own
#   base                 the stock gun it is cloned from: 'pistol' (the default: "Glock 22", GunType Pistol) or
#                        'sword' (the stock "dragon sword", GunType Brawler: melee only, no shots, no ammunition). A
#                        sword-based gun's OBJ is in the stock sword's mesh space (blade along +Y) and its groups go
#                        to submeshes (SWORD_SUBMESHES) with the materials of sword_material_list
#   blade_colour         (sword) one of BLADE_COLOURS: the colour of its blade's core and see-through sleeve (default
#                        'blue'); each sword's materials are its own objects, so every sword may have its own colour
#                        melee={slot: synthesiser} instead of synth (a sword): the gun brings its own media for the
#                        switches a melee weapon reaches (MELEE_SLOTS: swing, hit, swap, impact), on a state no stock
#                        weapon uses (MELEE_STATES); own_state=True: that state has no WwiseStateReference in the game's
#                        data, so the gun's step makes one (the gun's id block, right after its GunSkinUnlockData)
#   deflect_at           (sword, experiment) where on the blade, along +Y of the mesh, the clone's DeflectPivot goes
#                        (the Transform Gun.presetDeflectorTrackingTarget names; the Deflector modifier's catch sphere is
#                        taken to be centred on it). Absent or None, the default: the stock sword's DeflectPivot as it is
#                        (0.28 m up Spin Pivot, about 0.30 m up the mesh)
#   deflect_scale        (sword, experiment) a uniform scale on that DeflectPivot (1, every stock gun's, when absent). If
#                        the game sizes its catch sphere in the pivot's space, the sphere grows with it: inferred, not read
#   deflection_active    (sword, experiment) set Gun.deflectionActive on the clone (0 on all 68 stock guns). Absent or
#                        False, the default. Kit 0.10.0 shipped the Laser Sword with it and a moved pivot, and with the
#                        Deflector modifier on it did not deflect in a headset (README, "The Laser Sword")
#   pivot_at             (sword; the Laser Sword's since 2026-12-02) move the prefab's "Pivot" (what Gun.pivot names, the parent of the muzzle
#                        points and the HUD) to mesh y `pivot_at` along the blade, its children moved back by as much, so
#                        nothing that is seen moves: only the point itself (is it where the game measures a strike from?)
#   muzzle_at            (sword; the Laser Sword's since 2026-12-02) BulletSpawn and TrueMuzzle (Gun.muzzle, Gun.trueMuzzle) at mesh y `muzzle_at`
#                        on the blade, instead of where the default pistol has them (0, 0.073, 0.165 of the root)
#   (a blade collider, tried on 2026-12-01, is gone: in the headset it stopped blade deflection and killed nothing)
#   action               (pistol) moving parts of the gun's own, each an OBJ group on a bone the kit adds to the mesh
#                        (bones 4, 5, ...) and to both prefabs, moved by the game's own stock pistol scripts on each
#                        shot (ACTIONS below): role 'hammer' = the stock hammer script (GunBehavior_SingleActionHammer,
#                        what turns the hammer of the Bronco 1911 and 14 other stock guns), which the gun's slide script
#                        is pointed at; role 'secondary' = a stock secondary animation (GunBehavior_SecondaryAnimation,
#                        what turns the Valiant m1868's cylinder), added to the slide script's list. pivot: the part's
#                        pivot in mesh space; axis / rest / target: its turn in degrees, rest and target as the stock
#                        scripts' restRotation and targetRotation (the model itself is at 0). shells=False: the slide
#                        throws no casing (the slide's shell particle system cleared, as on the stock Valiant m1868).
#                        parent='magazine': the part's bone hangs under the magazine bone (it drops out on a reload)
GUNS = [
    dict(slot=0, key='gun_boltgun', name='Boltgun', title='Boltgun', obj='boltgun_mk2.obj', mesh='Boltgun_geo',
         player='Player Gun (Boltgun)', display='Display Boltgun (Inert)', muzzle=None, icon='render',
         sound=dict(state='SFX_07', state_id=2872857546, root=469617510, synth='boltgun',
                    own={'reload': {'synth': 'boltgun reload'}})),
    dict(slot=1, key='gun_magnum', name='Magnum', title='Magnum', obj='magnum.obj', mesh='Magnum_geo',
         player='Player Gun (Magnum)', display='Display Magnum (Inert)', muzzle=(0.0, 0.052, 0.112), icon='render',
         sound=dict(state='SFX_08', state_id=2872857541, root=401190565, synth='magnum',
                    own={'reload': {'synth': 'magnum reload'}})),
    dict(slot=2, key='gun_blaster', name='Blaster', title='Blaster', obj='blaster.obj', mesh='Blaster_geo',
         player='Player Gun (Blaster)', display='Display Blaster (Inert)', muzzle=(0.0, 0.052, 0.173), icon='render',
         sound=dict(state='SFX_09', state_id=2872857540, root=558452882, synth='blaster',
                    own={'reload': {'synth': 'blaster reload'}})),
    dict(slot=3, key='gun_lasersword', name='Laser Sword', title='Laser Sword', obj='lasersword.obj', mesh='LaserSword_geo',
         player='Player Gun (Laser Sword)', display='Display Laser Sword (Inert)', muzzle=None, icon=None, base='sword', blade_colour='blue',
         deflect_at=0.58, deflect_scale=2.3,       # deflects along the whole blade (the headset, 2026-12-01: "perfectly")
         # the two headset-tested changes of 2026-12-02 together (README, "The final Laser Sword"): Gun.pivot at mid-blade
         # ("(pivot fwd)": killed with the blade) and the muzzle points at the tip ("(muzzle tip)": among the two that
         # deflected best). Independent fields (pivot_at moves "Pivot" and moves its children back; muzzle_at then places
         # the muzzle points, children of "Pivot", in its moved space), and the tip keeps them 0.42 m apart along the
         # blade, the muzzle ahead of the pivot as on every stock gun. The combination is NOT yet played; the fallback is
         # pivot_at alone (the "(pivot fwd)" test variant, headset-proven to kill with the blade)
         pivot_at=0.58, muzzle_at=1.0,
         # its own sound set on a state no stock weapon has (gun_sounds.py: LASERSWORD_*); its DeflectPivot in the middle
         # of the blade, scaled 2.3 (the stock flag 0)
         sound=dict(state='SFX_16', state_id=2856079964, own_state=True,
                    melee={'swing': 'lasersword swing', 'hit': 'lasersword hit', 'swap': 'lasersword swap', 'impact': 'lasersword impact'})),
    # the first guns whose shot root is the kit's own id (SHOT_ROOT_BASE + slot): the switch reserved only three
    dict(slot=4, key='gun_flintlock', name='Flintlock', title='Flintlock', obj='flintlock.obj', mesh='Flintlock_geo',
         player='Player Gun (Flintlock)', display='Display Flintlock (Inert)', muzzle=(0.0, 0.052, 0.2899), icon='render',
         sound=dict(state='SFX_10', state_id=2856079962, synth='flintlock',
                    own={'reload': {'synth': 'flintlock reload'}}),
         # the cock falls onto the pan and the frizzen is thrown open (rest, as every stock hammer's rest is the hammer
         # down); full cock and the frizzen closed is the other end (flintlock_export.py: COCK_*, FRIZZEN_*)
         action=dict(shells=False, parts=[
             dict(group='hammer', bone='gunkata_cock', role='hammer', pivot=(0.0, 0.0555, 0.02264), axis='x', rest=28.0, target=0.0),
             dict(group='frizzen', bone='gunkata_frizzen', role='secondary', pivot=(0.0, 0.0505, 0.08064), axis='x', rest=60.0, target=0.0)])),
    dict(slot=5, key='gun_revolver', name='Revolver', title='Revolver', obj='revolver.obj', mesh='Revolver_geo',
         player='Player Gun (Revolver)', display='Display Revolver (Inert)', muzzle=(0.0, 0.052, 0.1916), icon='render',
         sound=dict(state='SFX_11', state_id=2856079963, synth='revolver',
                    own={'reload': {'synth': 'revolver reload'}}),
         # the hammer down (rest) and at full cock; the cylinder a sixth of a turn on (revolver_export.py: HAMMER_*, CYL_*)
         action=dict(shells=False, parts=[
             dict(group='hammer', bone='gunkata_hammer', role='hammer', pivot=(0.0, 0.03338, -0.02821), axis='x', rest=0.0, target=-42.0),
             dict(group='cylinder', bone='gunkata_cylinder', role='secondary', pivot=(0.0, 0.0388, 0.02423), axis='z', rest=0.0, target=-60.0),
             # the six rounds turn with the cylinder and, hung under the magazine bone, drop out on a reload
             dict(group='rounds', bone='gunkata_rounds', role='secondary', pivot=(0.0, 0.0388, 0.02423), axis='z', rest=0.0, target=-60.0,
                  parent='magazine')])),
]
assert [g['slot'] for g in GUNS] == list(range(len(GUNS))) and len({g['key'] for g in GUNS}) == len(GUNS)
# A headset test aid, never in a default build (`build --saber-test-variants`): more Laser Swords after the kit's guns,
# for comparing the final Laser Sword with what was played before (README, "Deflecting: what was tried, and the test
# build"). Same model and sounds; own keys, names, objects and blade colour (never blue, the Laser Sword's). Slots past
# any real gun's. They are exactly the three swords of the headset test of 2026-12-02, each the Laser Sword of 2026-12-01
# (DeflectPivot mid-blade, scaled 2.3; Pivot and muzzle points the stock sword's) with one change:
#   pivot fwd      Gun.pivot's transform ("Pivot") at mid-blade, everything under it moved back (nothing seen moves):
#                  "red actually killed everyone with the tip ... with the majority of the lightsaber, they died"
#   muzzle mid     the muzzle points (Gun.muzzle, Gun.trueMuzzle) at mid-blade: "the best at deflecting, I think"
#   muzzle tip     the muzzle points at the tip: as muzzle mid
# The Laser Sword now carries pivot fwd and muzzle tip together; these three are the fallback and the comparison.
_LS = {k: v for k, v in GUNS[3].items() if k not in ('blade_colour', 'pivot_at', 'muzzle_at')}
_V = dict(sound=dict(state='SFX_16', state_id=2856079964, reuse=True), test_variant=True)
SABER_TEST_VARIANTS = [
    dict(_LS, slot=95, key='gun_lasersword_pivotfwd', name='Laser Sword (pivot fwd)', title='Laser Sword (pivot fwd)', mesh='LaserSword_pivotfwd_geo',
         player='Player Gun (Laser Sword pivotfwd)', display='Display Laser Sword pivotfwd (Inert)', blade_colour='red', pivot_at=0.58, **_V),
    dict(_LS, slot=96, key='gun_lasersword_muzzlemid', name='Laser Sword (muzzle mid)', title='Laser Sword (muzzle mid)', mesh='LaserSword_muzzlemid_geo',
         player='Player Gun (Laser Sword muzzlemid)', display='Display Laser Sword muzzlemid (Inert)', blade_colour='green', muzzle_at=0.58, **_V),
    dict(_LS, slot=97, key='gun_lasersword_muzzletip', name='Laser Sword (muzzle tip)', title='Laser Sword (muzzle tip)', mesh='LaserSword_muzzletip_geo',
         player='Player Gun (Laser Sword muzzletip)', display='Display Laser Sword muzzletip (Inert)', blade_colour='yellow', muzzle_at=1.0, **_V),
]
ALL_GUNS = GUNS + SABER_TEST_VARIANTS            # every gun a build may hold, in the order a build adds them
assert len({g['key'] for g in ALL_GUNS}) == len({g['name'] for g in ALL_GUNS}) == len(ALL_GUNS)
assert all(g['sound'].get('reuse') and g['slot'] >= 64 for g in SABER_TEST_VARIANTS)
MUZZLE_NODES = ('BulletSpawn', 'TrueMuzzle')     # the two children of the player prefab's Pivot that mark the barrel end
MESH_NODE = 'U3DMesh'                            # the GameObject that carries the SkinnedMeshRenderer
NEW_KEY, NEW_NAME, NEW_TITLE = GUNS[0]['key'], GUNS[0]['name'], GUNS[0]['title']       # the first gun, as before the list


def gun_named(name):
    hit = [g for g in ALL_GUNS if g['name'] == name]; assert len(hit) == 1, name
    return hit[0]


def guns_for(gun_entry=False, gun_case=False, saber_test_variants=False):
    """the guns a build option stands for: --gun-entry is the first alone, --gun-case all of them, and with
    saber_test_variants (a headset test aid) the SABER_TEST_VARIANTS after them."""
    assert not (gun_entry and gun_case), '--gun-entry (the Boltgun alone) and --gun-case (every kit gun) are two builds: name one'
    assert gun_case or not saber_test_variants, 'the Laser Sword test variants go with the gun case only'
    return list(ALL_GUNS) if saber_test_variants else list(GUNS) if gun_case else GUNS[:1] if gun_entry else []
# same-prefab PPtr offsets of every script object of "Player Gun (Glock 22)", found by scanning for
# (fileID 0, pathID inside the prefab) on 4-byte boundaries and pinned here; the build asserts the scan still
# gives exactly this, so a coincidental bit pattern cannot be rewritten unnoticed.
PLAYER_REFS = {P.obj(r['object']): list(r['pptr_offsets']) for r in P.layout('gun_player_refs')}

# ------------------------------------------------------------------ the stock guns a kit gun is cloned from
# 'pistol': the default pistol (above). 'sword': the stock Brawler "dragon sword" (the build description's
# layouts.gun_bases.sword has its ids and the evidence). Its mesh has no bones and three submeshes, and a MeshFilter
# and a SkinnedMeshRenderer use it in each prefab. A sword-based gun's OBJ groups go to four submeshes: the gun skin's
# GunMat (as the stock sword's), and three materials of the gun's own, made in its id block from stock templates:
# fixed-colour copies of the levels' unlit Glow material (RefMat_Glow: what the kit's Flat materials are made from)
# and of the see-through "OvershieldGunDisplay" (Unlit/TransparentColor). Unregistered, so no level palette moves them.
SWORD = P.layout('gun_bases')['sword']
SWORD_SUBMESHES = {'body': 0, 'lumen': 0, 'core': 1, 'glow': 2, 'button': 3}
# A sword's blade colour (GUNS 'blade_colour', one of BLADE_COLOURS): its core (and the clamp's lit dots) a pale,
# white-hot tint of the colour, its see-through sleeve the saturated colour, the button red on every sword. The colours
# of the films' blades: green, blue, red, yellow (the last for a training sword).
BLADE_COLOURS = {'green': ((0.86, 1.00, 0.87, 1.00), (0.12, 1.00, 0.22, 0.55)),
                 'blue': ((0.80, 0.93, 1.00, 1.00), (0.20, 0.52, 1.00, 0.55)),
                 'red': ((1.00, 0.86, 0.84, 1.00), (1.00, 0.07, 0.04, 0.55)),
                 'yellow': ((1.00, 0.98, 0.82, 1.00), (1.00, 0.82, 0.06, 0.55))}
BUTTON_RGBA = (1.00, 0.10, 0.06, 1.00)


def sword_material_list(gun):
    """-> [(name, kind, rgba)] of a sword's three materials, in submesh order (1 core and lit dots, 2 sleeve, 3 button)."""
    core, sleeve = BLADE_COLOURS[gun.get('blade_colour', 'blue')]
    return [('Gunkata_LaserSword_Core', 'glow', core), ('Gunkata_LaserSword_Sleeve', 'glass', sleeve), ('Gunkata_LaserSword_Button', 'glow', BUTTON_RGBA)]


SWORD_MATERIALS = sword_material_list({})          # the blue blade: the Laser Sword's (the owner's final choice, 2026-12-02)


def base_of(gun):
    return gun.get('base', 'pistol')


def sound_set_guns(guns):
    """the pistols that bring a sound set of their own into the bank (a gun with sound reuse=True plays one that is
    there already; a melee weapon's own set is melee_sound_guns')."""
    return [g for g in guns if not g['sound'].get('reuse') and not g['sound'].get('melee')]


def melee_sound_guns(guns):
    """the melee weapons that bring a sound set of their own into the bank."""
    return [g for g in guns if not g['sound'].get('reuse') and g['sound'].get('melee')]


def source(gun):
    """the stock gun a kit gun is cloned from: its entry, prefabs, renderers, mesh, pins and what else the step edits."""
    if base_of(gun) == 'pistol':
        return dict(base='pistol', unlock=SRC_UNLOCK, key='gun_glock22', gun_type=0, player=SRC_PLAYER_GO, display=SRC_DISPLAY_GO,
                    player_smr=SRC_PLAYER_SMR, display_smr=SRC_DISPLAY_SMR, n_player=N_PLAYER, n_display=N_DISPLAY,
                    mesh=SRC_MESH, refs=PLAYER_REFS, filters=(), visible=1)
    assert base_of(gun) == 'sword', gun['base']
    w = SWORD
    return dict(base='sword', unlock=w['unlock'], key=w['key'], gun_type=w['gun_type'], player=w['player_prefab'], display=w['display_prefab'],
                player_smr=w['player_renderer'], display_smr=w['display_renderer'], n_player=w['player_objects'],
                n_display=w['display_objects'], mesh=w['mesh'], refs={r['path_id']: list(r['pptr_offsets']) for r in w['player_refs']},
                filters=(w['player_mesh_filter'], w['display_mesh_filter']), visible=1)


def _rotate(q, v):
    """vector v rotated by the unit quaternion q = {x, y, z, w} (Unity's Transform.m_LocalRotation)."""
    import numpy as np
    u = np.array([q['x'], q['y'], q['z']], 'f8'); v = np.array(v, 'f8')
    t = 2 * np.cross(u, v); return v + q['w'] * t + np.cross(u, t)


def deflect_local(f, gun):
    """-> the clone's DeflectPivot position: the point deflect_at along the blade (mesh +Y), through the mesh node's
    transform, in the space of its parent (Spin Pivot), which is the DeflectPivot's parent too. Without deflect_at:
    the stock sword's DeflectPivot position, as it is."""
    node = f.objects[SWORD['player_mesh_node']].read_typetree(); piv = f.objects[SWORD['deflect_pivot']].read_typetree()
    assert node['m_Father'] == piv['m_Father'] and all(abs(node['m_LocalScale'][c] - 1) < 1e-6 for c in 'xyz')
    if gun.get('deflect_at') is None: return dict(piv['m_LocalPosition'])
    p = _rotate(node['m_LocalRotation'], (0.0, gun['deflect_at'], 0.0)) + [node['m_LocalPosition'][c] for c in 'xyz']
    return {c: float(p[i]) for i, c in enumerate('xyz')}


def deflect_scale(gun):
    """-> the clone's DeflectPivot m_LocalScale: deflect_scale on every axis, or the stock 1."""
    k = float(gun.get('deflect_scale') or 1.0); assert 0.5 <= k <= 4.0, k
    return {c: k for c in 'xyz'}


def mesh_point(f, y):
    """the point y along the blade (mesh +Y) in the space of the mesh node's parent (Spin Pivot), and that node's
    rotation: where a blade-long part goes and how it turns."""
    node = f.objects[SWORD['player_mesh_node']].read_typetree(); assert all(abs(node['m_LocalScale'][c] - 1) < 1e-6 for c in 'xyz')
    p = _rotate(node['m_LocalRotation'], (0.0, y, 0.0)) + [node['m_LocalPosition'][c] for c in 'xyz']
    return {c: float(p[i]) for i, c in enumerate('xyz')}, dict(node['m_LocalRotation']), node['m_Father']['m_PathID']


def sword_moves(f, gun):
    """-> {SOURCE Transform pathID of the stock sword's player prefab: new m_LocalPosition} for a sword's pivot_at and
    muzzle_at. The prefab's root holds "Pivot" (Gun.pivot: the muzzle points and the HUD under it) and "Recoil Pivot"
    (the Spin Pivot, the mesh node and the DeflectPivot under it), both at the root, unrotated, unscaled (asserted), so
    a point of the mesh is at Spin Pivot's position + the mesh node's transform of it, in root space and in Pivot space
    before any move."""
    if gun.get('pivot_at') is None and gun.get('muzzle_at') is None: return {}
    T = lambda pid: f.objects[pid].read_typetree()
    name = lambda tf: T(T(tf)['m_GameObject']['m_PathID'])['m_Name']
    root = T(SWORD['player_prefab'])['m_Component'][0]['component']['m_PathID']
    kids = {name(c['m_PathID']): c['m_PathID'] for c in T(root)['m_Children']}
    piv, rec = kids['Pivot'], kids['Recoil Pivot']
    for tf in (piv, rec):
        d = T(tf); assert all(abs(d['m_LocalPosition'][c]) < 1e-9 for c in 'xyz') and abs(d['m_LocalRotation']['w']) > 1 - 1e-6 and all(abs(d['m_LocalScale'][c] - 1) < 1e-6 for c in 'xyz'), ('not at the root', name(tf))
    spin = T(SWORD['player_mesh_node'])['m_Father']['m_PathID']; assert T(spin)['m_Father']['m_PathID'] == rec and abs(T(spin)['m_LocalRotation']['w']) > 1 - 1e-6
    sp = T(spin)['m_LocalPosition']
    def at(y):
        p, _, _ = mesh_point(f, y); return {c: float(p[c] + sp[c]) for c in 'xyz'}
    pkids = {name(c['m_PathID']): c['m_PathID'] for c in T(piv)['m_Children']}
    assert all(n in pkids for n in MUZZLE_NODES)
    out = {}; shift = at(gun['pivot_at']) if gun.get('pivot_at') is not None else {c: 0.0 for c in 'xyz'}
    if gun.get('pivot_at') is not None:
        out[piv] = dict(shift)
        for n, tf in pkids.items():
            d = T(tf)['m_LocalPosition']; out[tf] = {c: float(d[c] - shift[c]) for c in 'xyz'}
    if gun.get('muzzle_at') is not None:
        m = at(gun['muzzle_at'])
        for n in MUZZLE_NODES: out[pkids[n]] = {c: float(m[c] - shift[c]) for c in 'xyz'}
    return out


def display_scale(f, mesh, gun):
    """-> the clone's display mesh node scale: the stock sword's, times the stock mesh's length over the gun's, so the
    case shows the gun as long as it shows the stock sword."""
    pm = meshpatch(); node = f.objects[SWORD['display_mesh_node']].read_typetree()
    a = pm.decode(f.objects[SWORD['mesh']].read_typetree())['pos'].astype('f8'); b = pm.decode(mesh)['pos'].astype('f8')
    k = (a[:, 1].max() - a[:, 1].min()) / (b[:, 1].max() - b[:, 1].min())
    return {c: float(node['m_LocalScale'][c] * k) for c in 'xyz'}


def sword_materials(bf, gun):
    """-> [(template Material object, typetree)] of a sword's materials (sword_material_list), in order. Glow ones copy RefMat_Glow from
    resources.assets (its references re-pointed for sharedassets1, as K.add_flat_materials does), glass ones the
    see-through "OvershieldGunDisplay" of sharedassets1; only the name and the colour change."""
    sa1, res = bf.files[SA1], bf.files[K.RES]; sa1_ext, res_ext = K.ext_names(sa1), K.ext_names(res); out = []
    for name, kind, rgba in sword_material_list(gun):
        if kind == 'glow':
            src = res.objects[K.REF_GLOW]; d = copy.deepcopy(src.read_typetree()); keys = ('_Color', '_BaseColor')

            def fix(pp):
                if pp['m_PathID'] == 0: return
                assert pp['m_FileID'] != 0, 'Glow material references an object inside resources.assets'
                pp['m_FileID'] = sa1_ext.index(res_ext[pp['m_FileID'] - 1]) + 1
            K.walk_pptrs(d, fix)
        else:
            assert kind == 'glass'
            src = sa1.objects[SWORD['glass_material']]; d = copy.deepcopy(src.read_typetree()); keys = ('_Color',)
            assert d['m_Name'] == 'OvershieldGunDisplay'
        assert src.type.name == 'Material' and K.write_tree(src, src.read_typetree()) == K.raw_of(src), 'Material typetree round trip'
        d['m_Name'] = name; cols = d['m_SavedProperties']['m_Colors']; hit = 0
        for i, (k, v) in enumerate(cols):
            if k in keys: cols[i] = (k, dict(zip('rgba', rgba))); hit += 1
        assert hit == len(keys), (name, hit)
        out.append((src, d))
    return out


def material_like(bf):
    """the Material object of sharedassets1 whose type entry the new materials are written with."""
    return bf.files[SA1].objects[SWORD['glass_material']]


def meshpatch():
    return K.import_meshpatch(os.path.join(HOME, 'pw_meshpatch.py'))


# ------------------------------------------------------------------ moving parts (GUNS 'action')
# The stock pistols move their parts with four scripts, all data on the prefab (the build description's
# layouts.gun_actions has the ids and the evidence): GunBehavior_SemiautoSlide on the slide (the default pistol's slide
# bone: back 43 mm on a shot and forward again), which also holds a GunBehavior_SingleActionHammer (offset 80) and a
# list of GunBehavior_SecondaryAnimation (offset 124); 15 stock guns have such a hammer (the 1911: restRotation the
# hammer down as modelled, targetRotation 66 degrees back), the stock Valiant m1868 turns its cylinder 60 degrees with
# a secondary animation of its slide. The default pistol's slide holds neither. A kit gun with an `action` gets, for
# each part, a bone (a GameObject and a Transform under the bones' parent, in both prefabs, the mesh a bind pose more),
# and in the player prefab the part's script, copied from the stock template and pointed at that bone; its slide script
# points at them. Only scripts and fields the stock guns already use, with values of the same kind.
ACTIONS = P.layout('gun_actions')
SLIDE_SCRIPT = P.obj('gun.player_script.19')          # the default pistol's GunBehavior_SemiautoSlide (on glock_slide)
SLIDE_SHELLS_AT, SLIDE_HAMMER_AT, SLIDE_LIST_AT = 56, 80, 124      # shellParticleSystem, singleActionHammer, secondaryAnimations
FIRST_ACTION_BONE = 4                                 # the default pistol's mesh has bones 0..3


def action_parts(gun):
    return list((gun.get('action') or {}).get('parts', ()))


def bone_map(gun):
    """the OBJ group -> bone map of a gun: the default pistol's, and its own parts on the bones the kit adds."""
    return BONE_MAP + ''.join(',%s=%d' % (part['group'], FIRST_ACTION_BONE + i) for i, part in enumerate(action_parts(gun)))


def quat(axis, deg):
    """{x, y, z, w} of a turn of `deg` degrees about the local axis 'x', 'y' or 'z' (Unity's Quaternion.AngleAxis)."""
    import math
    h = math.radians(deg) / 2; q = {c: 0.0 for c in 'xyz'}; q[axis] = math.sin(h); q['w'] = math.cos(h)
    return q


def _qbytes(q): return struct.pack('<4f', q['x'], q['y'], q['z'], q['w'])
def _vbytes(v): return struct.pack('<3f', *v)


def extend_bones(tree, gun):
    """add a gun's own part bones to a copy of the default pistol's mesh (before its OBJ goes in): a bind pose each (the
    bone unrotated and unscaled at the part's pivot, in mesh space, which is the space of the bones' parent), its name
    hash (CRC-32 of the bone's name, as the stock hashes are), and a bounds entry (fix_bounds fills it)."""
    import zlib
    assert len(tree['m_BindPose']) == FIRST_ACTION_BONE == len(tree['m_BoneNameHashes']) == len(tree['m_BonesAABB'])
    for part in action_parts(gun):
        m = {'e%d%d' % (r, c): float(r == c) for r in range(4) for c in range(4)}
        for r, v in enumerate(part['pivot']): m['e%d3' % r] = -float(v)
        tree['m_BindPose'].append(m); tree['m_BoneNameHashes'].append(zlib.crc32(part['bone'].encode()))
        tree['m_BonesAABB'].append(copy.deepcopy(tree['m_BonesAABB'][0]))
    return tree


def _remapped_tree(f, pid, idmap):
    d = copy.deepcopy(f.objects[pid].read_typetree())

    def fix(pp):
        if pp['m_FileID'] == 0 and pp['m_PathID'] in idmap: pp['m_PathID'] = idmap[pp['m_PathID']]
    K.walk_pptrs(d, fix); return d


def action_plan(f, gun, src_smr, idmap, first_id, player):
    """the objects a gun's parts add to one cloned prefab, and the edits of its clone.
    f: the file holding the SOURCE prefab (the default pistol's, unchanged); idmap: source pathID -> clone pathID;
    first_id: the first new pathID. -> (new, tree_edits, edits): new = [(pathID, template object, bytes)] in pathID
    order (per part: GameObject, Transform and, in the player prefab, the script); tree_edits = {SOURCE pathID:
    function(typetree dict)} for the clone of the bones' parent (its children) and of the SkinnedMeshRenderer (its
    bones), applied while cloning; edits = {CLONE pathID: function(bytes) -> bytes}: the slide script (player prefab)."""
    parts = action_parts(gun)
    if not parts: return [], {}, {}
    smr = f.objects[src_smr].read_typetree(); bones = [b['m_PathID'] for b in smr['m_Bones']]
    assert len(bones) == FIRST_ACTION_BONE and all(b in idmap for b in bones)
    body_tf = bones[2]; body = f.objects[body_tf].read_typetree(); parent = body['m_Father']['m_PathID']; body_go = body['m_GameObject']['m_PathID']
    assert all(f.objects[b].read_typetree()['m_Father']['m_PathID'] == parent for b in bones)
    assert len(f.objects[body_go].read_typetree()['m_Component']) == 1, 'the body bone carries more than its Transform'
    mag_tf = bones[0]; mag = f.objects[mag_tf].read_typetree(); ms = mag['m_LocalScale']['x']
    assert mag['m_Father']['m_PathID'] == parent and abs(mag['m_LocalRotation']['w']) > 1 - 1e-6 and all(abs(mag['m_LocalScale'][c] - ms) < 1e-6 for c in 'xyz')
    new, tfs, hammer, secondary = [], [], None, []; nid = first_id; kids = {}
    for part in parts:
        under = mag_tf if part.get('parent') == 'magazine' else parent
        assert part.get('parent') in (None, 'magazine'), part.get('parent')
        if under == parent: local, scale = tuple(part['pivot']), 1.0
        else:                      # under the magazine bone (unrotated, scaled ms): the same place and size in mesh space
            local, scale = tuple((v - mag['m_LocalPosition'][c]) / ms for v, c in zip(part['pivot'], 'xyz')), 1.0 / ms
        go_id, tf_id = nid, nid + 1; mb_id = nid + 2 if player else None; nid += 3 if player else 2
        g = _remapped_tree(f, body_go, idmap); g['m_Name'] = part['bone']
        g['m_Component'] = [{'component': {'m_FileID': 0, 'm_PathID': tf_id}}] + ([{'component': {'m_FileID': 0, 'm_PathID': mb_id}}] if player else [])
        t = _remapped_tree(f, body_tf, idmap)
        t.update(m_GameObject={'m_FileID': 0, 'm_PathID': go_id}, m_Father={'m_FileID': 0, 'm_PathID': idmap[under]}, m_Children=[],
                 m_LocalPosition={c: float(v) for c, v in zip('xyz', local)}, m_LocalRotation=quat(part['axis'], part['rest']),
                 m_LocalScale={'x': scale, 'y': scale, 'z': scale})
        new += [(go_id, f.objects[body_go], K.write_tree(f.objects[body_go], g)), (tf_id, f.objects[body_tf], K.write_tree(f.objects[body_tf], t))]
        tfs.append(tf_id); kids.setdefault(under, []).append(tf_id)
        if player:
            rest, target = _qbytes(quat(part['axis'], part['rest'])), _qbytes(quat(part['axis'], part['target']))
            if part['role'] == 'hammer':
                assert hammer is None, 'one hammer a gun'
                tmpl = f.objects[ACTIONS['hammer_script']]; b = bytearray(K.raw_of(tmpl)); assert len(b) == ACTIONS['hammer_script_size']
                b[0:12] = struct.pack('<iq', 0, go_id); b[32:44] = struct.pack('<iq', 0, tf_id); b[44:60] = rest; b[60:76] = target
                b[76:84] = struct.pack('<fI', 0.0, 0); hammer = mb_id
            else:
                assert part['role'] == 'secondary', part['role']
                tmpl = f.objects[ACTIONS['secondary_script']]; b = bytearray(K.raw_of(tmpl)); assert len(b) == ACTIONS['secondary_script_size']
                b[0:12] = struct.pack('<iq', 0, go_id); b[32:44] = struct.pack('<iq', 0, tf_id)
                b[44:56] = _vbytes(local); b[56:72] = rest; b[72:84] = _vbytes(local); b[84:100] = target      # local: its parent's space
                secondary.append(mb_id)
            new.append((mb_id, tmpl, bytes(b)))
    tree_edits, edits = {}, {}

    def children(d, add):
        d['m_Children'] = d['m_Children'] + [{'m_FileID': 0, 'm_PathID': x} for x in add]

    def smr_bones(d):
        d['m_Bones'] = d['m_Bones'] + [{'m_FileID': 0, 'm_PathID': x} for x in tfs]
    for under, add in kids.items(): tree_edits[under] = lambda d, add=add: children(d, add)
    tree_edits[src_smr] = smr_bones
    if player:
        def slide(raw):
            b = bytearray(raw); assert len(b) == 128 and U('<iq', b, SLIDE_HAMMER_AT) == (0, 0) and U('<I', b, SLIDE_LIST_AT)[0] == 0, 'slide script layout'
            if hammer: b[SLIDE_HAMMER_AT:SLIDE_HAMMER_AT + 12] = struct.pack('<iq', 0, hammer)
            if not gun['action'].get('shells', True): b[SLIDE_SHELLS_AT:SLIDE_SHELLS_AT + 12] = struct.pack('<iq', 0, 0)
            struct.pack_into('<I', b, SLIDE_LIST_AT, len(secondary))
            return bytes(b) + b''.join(struct.pack('<iq', 0, m) for m in secondary)
        assert SLIDE_SCRIPT in idmap; edits[idmap[SLIDE_SCRIPT]] = slide
    return new, tree_edits, edits


# ------------------------------------------------------------------ hand-parsed gun objects (no type trees)
def parse_unlock(raw):
    """GunSkinUnlockData : PWUnlockData : CHUnlockData : ScriptableObject ->
    PPtr associatedCheevo | int unlockableType | string unlockableKey | bool isUnlockableGun | bool visibleBeforeUnlock |
    PPtr lockedDisplayPrefab | PPtr unlockedDisplayPrefab | bool addRotation | Vector3 rotation | bool addOffset |
    Vector3 offset | GunData {PPtr gunPrefab, int GunType} | PPtr skin | PPtr unlockableSprite | string customizationTitle"""
    go, en, script, name, p = K.mb_head(raw); d = dict(head=raw[:28], name=name); assert go == (0, 0)
    d['cheevo'] = U('<iq', raw, p); d['type'] = U('<i', raw, p + 12)[0]; d['key'], p = K.rstring(raw, p + 16)
    d['unlockable'], d['visible'] = U('<II', raw, p); p += 8
    d['locked'] = U('<iq', raw, p); d['unlocked'] = U('<iq', raw, p + 12); p += 24
    d['xform'] = raw[p:p + 32]; p += 32
    d['prefab'] = U('<iq', raw, p); d['gun_type'] = U('<i', raw, p + 12)[0]; p += 16
    d['skin'] = U('<iq', raw, p); d['sprite'] = U('<iq', raw, p + 12); p += 24
    d['title'], p = K.rstring(raw, p); assert p == len(raw), 'GunSkinUnlockData layout'
    assert d['type'] == 1 and d['unlockable'] in (0, 1) and d['visible'] in (0, 1) and 0 <= d['gun_type'] < 8
    return d


def build_unlock(d):
    pp = lambda x: struct.pack('<iq', *x)
    return (d['head'] + K.wstring(d['name']) + pp(d['cheevo']) + struct.pack('<i', d['type']) + K.wstring(d['key'])
            + struct.pack('<II', d['unlockable'], d['visible']) + pp(d['locked']) + pp(d['unlocked']) + d['xform']
            + pp(d['prefab']) + struct.pack('<i', d['gun_type']) + pp(d['skin']) + pp(d['sprite']) + K.wstring(d['title']))


def parse_gun_db(raw):
    """GunSkinDatabase: string collectionName, string collectionNameI2LTerm, PPtr[] gunUnlockData, PPtr[] gunSkinData,
    PPtr[] gunSoundData, then the serialized runtime lists (PopulateFromGunDatabase reads THESE, nothing rebuilds them
    in a player build): guns (GunDataItem), patterns, patternColorsPrimary, patternColorsAlternate, frameColors,
    gunSounds, unlockData (PPtr[]). Item = string unlockableKey, string cheevoApiKey, payload, 4 bools
    (isUnlockable, unlocked, hasSelected, visibleBeforeUnlock; 4 bytes each)."""
    _, _, _, name, p = K.mb_head(raw); d = dict(name=name)
    d['collection'], p = K.rstring(raw, p); d['term'], p = K.rstring(raw, p)

    def pptrs(p):
        n = U('<I', raw, p)[0]; assert n < 256, (p, n)
        return [U('<iq', raw, p + 4 + 12 * i) for i in range(n)], p + 4 + 12 * n
    d['unlock_at'] = p; d['unlock'], p = pptrs(p); d['unlock_end'] = p
    d['skins'], p = pptrs(p); d['sounds'], p = pptrs(p)

    def items(p, payload):
        n = U('<I', raw, p)[0]; assert n < 256, (p, n); p += 4; out = []
        for _ in range(n):
            s = p; key, p = K.rstring(raw, p); cheevo, p = K.rstring(raw, p)
            for kind in payload:
                if kind == 's': _, p = K.rstring(raw, p)
                else: p += kind
            flags = U('<IIII', raw, p); assert all(x in (0, 1) for x in flags), (p, flags); p += 16
            out.append((key, cheevo, flags, s, p))
        return out, p
    d['guns_at'] = p; d['guns'], p = items(p, []); d['guns_end'] = p
    d['patterns'], p = items(p, [12])
    d['colors1'], p = items(p, ['s', 32]); d['colors2'], p = items(p, ['s', 32]); d['frames'], p = items(p, ['s', 32])
    d['gun_sounds'], p = items(p, [28])
    d['all_at'] = p; d['all'], p = pptrs(p); assert p == len(raw), ('GunSkinDatabase layout', p, len(raw))
    return d


def grow_gun_db(raw, unlock_id, key):
    """-> the database with one more gun: PPtr appended to gunUnlockData, GunDataItem appended to guns, PPtr inserted
    into unlockData right AFTER THE LAST GUN. In all 13 stock databases unlockData = the guns in `guns` order, then
    the skins, then the sounds (what RefreshRuntimeData writes), so the new gun goes where the editor would put it:
    unlockData[i] stays the gun of guns[i] for every i < len(guns). (GunCase.PopulateFromGunDatabase walks the three
    lists independently, so this is for any other reader of unlockData, not for the case itself.)"""
    d = parse_gun_db(raw); assert key not in [g[0] for g in d['guns']]
    n = len(d['guns']); assert len(d['unlock']) == n and d['all'][:n] == d['unlock'] and d['all'][n:] == d['skins'] + d['sounds'], \
        'unlockData is not guns + skins + sounds'
    item = K.wstring(key) + K.wstring('') + struct.pack('<IIII', 0, 0, 0, 1)      # as every stock always-available gun
    pp = struct.pack('<iq', 0, unlock_id); b = bytearray(raw)
    at = d['all_at'] + 4 + 12 * n
    b[at:at] = pp; struct.pack_into('<I', b, d['all_at'], len(d['all']) + 1)       # back to front: offsets stay valid
    b[d['guns_end']:d['guns_end']] = item; struct.pack_into('<I', b, d['guns_at'], len(d['guns']) + 1)
    b[d['unlock_end']:d['unlock_end']] = pp; struct.pack_into('<I', b, d['unlock_at'], len(d['unlock']) + 1)
    return bytes(b)


def parse_settings(raw):
    """GunSkinManagerSettings: PPtr defaultDatabase, PPtr[] additionalSkinDatabases, two GameEvent PPtrs."""
    p = K.mb_head(raw)[4]; default = U('<iq', raw, p); n = U('<I', raw, p + 12)[0]
    extra = [U('<iq', raw, p + 16 + 12 * i) for i in range(n)]; assert p + 16 + 12 * n + 24 == len(raw)
    assert default[0] == 0 and all(f == 0 for f, _ in extra)
    return [default[1]] + [x for _, x in extra]


def parse_default_sounds(raw):
    """GunParameters.defaultGunSounds: GunDefaultSounds[] = PPtr<GunSkinUnlockData> gun, AK.Wwise.State sound (16 legacy
    bytes + PPtr<WwiseStateReference>). GetGunDefaultSoundState matches by object or by unlockableKey."""
    assert K.mb_head(raw)[3] == 'GunParameters'
    n = U('<I', raw, DEFAULT_SOUNDS_AT)[0]; assert N_STOCK_DEFAULT_SOUNDS <= n <= N_STOCK_DEFAULT_SOUNDS + len(ALL_GUNS), n; out = []
    for i in range(n):
        p = DEFAULT_SOUNDS_AT + 4 + 40 * i; g = U('<iq', raw, p); s = U('<iq', raw, p + 28)
        assert raw[p + 12:p + 28] == b'\0' * 16 and g[0] == s[0] == 0 and g[1] and s[1], (i, g, s)
        out.append((g[1], s[1]))
    return out, DEFAULT_SOUNDS_AT + 4 + 40 * n


def grow_default_sounds(raw, unlock_id, state_id):
    lst, end = parse_default_sounds(raw); b = bytearray(raw)
    b[end:end] = struct.pack('<iq', 0, unlock_id) + b'\0' * 16 + struct.pack('<iq', 0, state_id)
    struct.pack_into('<I', b, DEFAULT_SOUNDS_AT, len(lst) + 1); return bytes(b)


def state_ref(f, state):
    """pathID of the WwiseStateReference whose object name is `state` (e.g. 'SFX_07') in group PlayerWeaponSoundSet."""
    hits = state_refs(f, state); assert len(hits) == 1, (state, hits); return hits[0]


# PlayerWeaponSoundSet states the game's data has no WwiseStateReference for (it has SFX_01 .. SFX_15), which a kit
# melee weapon may take: the switches name SFX_16 .. SFX_24 and leave them empty. The gun that takes one makes the
# object (sound own_state=True), any other gun (a test variant) may then default to it as well.
MELEE_STATES = ('SFX_16',)


def state_ref_tree(f, state):
    """-> (template object, bytes) of a WwiseStateReference for `state`, made from the stock one of SFX_15 (the last
    the data has): the same script, group and layout, its own name, object name, id (the FNV-1 hash of the state's
    name, which is what the game passes to Wwise) and guid. The guid, which is also the object's name as on the stock
    ones, is derived from the state's name: the same bytes every time."""
    import uuid, hashlib
    like = f.objects[state_ref(f, 'SFX_15')]; raw = K.raw_of(like); go, en, script, name, p = K.mb_head(raw)
    oname, q = K.rstring(raw, p); sid = U('<I', raw, q)[0]; guid, r = K.rstring(raw, q + 4)
    assert (oname, sid, guid, len(raw) - r) == ('SFX_15', fnv1('SFX_15'), name, 12) and go == (0, 0), 'WwiseStateReference layout'
    assert raw[:28] + K.wstring(name) + K.wstring(oname) + struct.pack('<I', sid) + K.wstring(guid) + raw[r:] == raw
    g = str(uuid.UUID(bytes=hashlib.sha256(('gunkata WwiseStateReference ' + state).encode()).digest()[:16], version=4)).upper()
    return like, raw[:28] + K.wstring(g) + K.wstring(state) + struct.pack('<I', fnv1(state)) + K.wstring(g) + raw[r:]


def state_refs(f, state):
    """every WwiseStateReference of group PlayerWeaponSoundSet whose object name is `state`."""
    script = K.mb_head(K.raw_of(f.objects[STATE_REF_LIKE]))[2]; hits = []
    group = U('<iq', K.raw_of(f.objects[STATE_REF_LIKE]), len(K.raw_of(f.objects[STATE_REF_LIKE])) - 12)
    for pid, o in f.objects.items():
        if o.type.name != 'MonoBehaviour': continue
        raw = K.raw_of(o); h = K.mb_head(raw)
        if h[2] == script and len(raw) > h[4] + 8 and K.rstring(raw, h[4])[0] == state and U('<iq', raw, len(raw) - 12) == group:
            hits.append(pid)
    return hits


# ------------------------------------------------------------------ mesh (pw_meshpatch.cmd_replace on a copy)
class _Proxy:
    """stands in for the Mesh object so cmd_replace edits a copy of the typetree instead of object 742."""
    class type: name = 'Mesh'

    def __init__(self, tree): self.tree, self.saved = tree, None
    def read_typetree(self): return self.tree
    def save_typetree(self, d): self.saved = d


class _Bundle:
    def __init__(self, proxy):
        self.files = {SA1: type('F', (), {'objects': {SRC_MESH: proxy}, 'externals': []})()}


def boltgun_mesh(f, obj, name=None, gun=None):
    """-> typetree dict of a gun's Mesh from its OBJ: exactly what K.apply_boltgun writes into 742 for boltgun.obj,
    but returned, not saved. `name` is the mesh's own name (default: the first gun's). A gun with moving parts
    (`action`) gets their bones first (extend_bones) and its groups go to them (bone_map)."""
    pm = meshpatch(); proxy = _Proxy(extend_bones(copy.deepcopy(f.objects[SRC_MESH].read_typetree()), gun or {}))
    keep = pm.load, pm.save
    pm.load = lambda p: (None, _Bundle(proxy)); pm.save = lambda b, out: None
    try:
        pm.cmd_replace(argparse.Namespace(bundle=None, pid=SRC_MESH, file=SA1, obj=obj, out=None, bone=0,
                                          bone_map=bone_map(gun or {}), no_flip=True, uv_default='0,1'))
    finally:
        pm.load, pm.save = keep
    d = proxy.saved; assert d is not None and len(d['m_BindPose']) == FIRST_ACTION_BONE + len(action_parts(gun or {}))
    d['m_Name'] = name or GUNS[0]['mesh']
    return d


def sword_mesh(f, obj, name):
    """-> typetree dict of a sword-based gun's Mesh: a copy of the stock sword's mesh (no bones, its channel layout)
    holding the OBJ, its groups in the submeshes of SWORD_SUBMESHES (vertices and triangles ordered by submesh, so each
    is one contiguous range), bounds as pw_meshpatch.fix_bounds computes them."""
    import numpy as np
    pm = meshpatch(); d = copy.deepcopy(f.objects[SWORD['mesh']].read_typetree())
    assert len(d['m_BindPose']) == 0 and len(d['m_SubMeshes']) == 3 and d['m_IndexFormat'] == 0
    assert set(pm.decode(d)) == {'pos', 'normal', 'tangent', 'uv0', 'idx'}, 'the stock sword mesh has other channels'
    P, N, UV, I, G = pm.read_obj(obj, flip=False)
    UV = np.where(np.isnan(UV), np.array([0.0, 1.0]), UV)
    sv = np.array([SWORD_SUBMESHES[g] for g in G]); ts = sv[I[:, 0]]; assert (sv[I] == ts[:, None]).all()
    order = np.argsort(sv, kind='stable'); where = np.empty_like(order); where[order] = np.arange(len(order))
    P, N, UV, I = P[order], N[order], UV[order], where[I]
    tri = np.argsort(ts, kind='stable'); I, ts = I[tri], ts[tri]
    assert len(P) < 65536
    arrs = dict(pos=P.astype('f4'), normal=N.astype('f4'), tangent=pm.tangents(P, N, UV, I).astype('f4'), uv0=UV)
    idx = I.reshape(-1).astype('<u2'); pm.encode(d, arrs); d['m_IndexBuffer'] = idx.tobytes()
    Q = arrs['pos'].astype('f8'); tmpl = d['m_SubMeshes'][0]; subs = []
    for k in range(1 + max(SWORD_SUBMESHES.values())):
        t = np.nonzero(ts == k)[0]; assert len(t) and t[-1] - t[0] + 1 == len(t), ('submesh', k)
        first, n = int(t[0]) * 3, len(t) * 3; used = idx[first:first + n].astype(int)
        subs.append(dict(copy.deepcopy(tmpl), firstByte=2 * first, indexCount=n, topology=0, baseVertex=0,
                         firstVertex=int(used.min()), vertexCount=int(used.max() - used.min() + 1), localAABB=pm.aabb(Q[used])))
    d['m_SubMeshes'] = subs; d['m_LocalAABB'] = pm.aabb(Q); d['m_Name'] = name
    return d


def gun_mesh(f, obj, gun):
    """the Mesh of any gun of the list, by its base."""
    return sword_mesh(f, obj, gun['mesh']) if base_of(gun) == 'sword' else boltgun_mesh(f, obj, gun['mesh'], gun)


def gun_obj(gun, obj=None):
    """the OBJ of a gun: beside this file. `obj` (the build passes the legacy boltgun.obj) is used only by a gun whose own file has that name."""
    return obj if (obj and gun['slot'] == 0 and gun['obj'] == os.path.basename(obj)) else os.path.join(HOME, gun['obj'])


def muzzle_plan(f, root_go):
    """-> ({Transform pathID: name} of the muzzle nodes of the player prefab, offset of the mesh node from the
    Pivot they hang on). Every Transform between the root and the mesh node is asserted unrotated and unscaled, so
    a point p of the mesh is at p + offset in the Pivot's space, which is the space the muzzle nodes are placed in."""
    def tf_of(gop): return f.objects[gop].read_typetree()['m_Component'][0]['component']['m_PathID']
    def name_of(tp): return f.objects[f.objects[tp].read_typetree()['m_GameObject']['m_PathID']].read_typetree()['m_Name']
    root = tf_of(root_go); found = {}; mesh_at = []

    def rec(tp, at, depth, plain):
        d = f.objects[tp].read_typetree(); nm = name_of(tp)
        lp, lr, ls = d['m_LocalPosition'], d['m_LocalRotation'], d['m_LocalScale']
        here = tuple(a + lp[c] for a, c in zip(at, 'xyz')) if depth else (0.0, 0.0, 0.0)
        ok = plain and abs(lr['w']) > 1 - 1e-6 and all(abs(ls[c] - 1) < 1e-6 for c in 'xyz')
        if nm in MUZZLE_NODES:
            assert depth == 2 and ok, ('muzzle node is not a plain child of the Pivot', nm); found[tp] = nm
        if nm == MESH_NODE: assert ok, 'the mesh node is rotated or scaled'; mesh_at.append(here)
        for ch in d['m_Children']: rec(ch['m_PathID'], here, depth + 1, ok)
    rec(root, (0.0, 0.0, 0.0), 0, True)
    assert sorted(found.values()) == sorted(MUZZLE_NODES) and len(mesh_at) == 1, (found, mesh_at)
    pivot = {f.objects[tp].read_typetree()['m_Father']['m_PathID'] for tp in found}; assert len(pivot) == 1
    pd = f.objects[pivot.pop()].read_typetree(); assert all(abs(pd['m_LocalPosition'][c]) < 1e-9 for c in 'xyz'), 'the Pivot is not at the root'
    return found, mesh_at[0]


def muzzle_local(gun, offset):
    return {c: float(gun['muzzle'][i] + offset[i]) for i, c in enumerate('xyz')}


def smr_aabb(pm, mesh, smr):
    """m_AABB of a SkinnedMeshRenderer for `mesh`, in root-bone space (the formula of pw_meshpatch.fix_bounds)."""
    P = pm.decode(mesh)['pos'].astype('f8'); bps = pm.bindposes(mesh)
    root = [i for i, b in enumerate(smr['m_Bones']) if b == smr['m_RootBone']]; assert len(root) == 1
    bp = bps[root[0]]; return pm.aabb((bp[:3, :3] @ P.T).T + bp[:3, 3])


# ------------------------------------------------------------------ the gun's icon (its own sprite)
# The stock pistols' icons (PW_Icons_BackGround_*: 16 of the 61 guns have one) are a white side-on silhouette, muzzle to
# the right, on an opaque dark square. The kit draws its guns the same way from their OBJ: nothing of the game's
# pixels is used, only the two grey levels and the layout. The texture holds its pixels inline (no .resS stream).
ICON_SIZE, ICON_SS = 256, 4                      # pixels, supersampling per axis
ICON_BG, ICON_FG = 29, 251                       # the grey levels of the stock icons' square and silhouette
ICON_SPAN, ICON_TALL = 0.74, 0.52                # the gun's length and height at most, as parts of the square
ICON_PPU = 62.5                                  # pixels per unit: the sprite is 4.096 units wide, as the stock icons


def icon_name(gun): return 'Gunkata_Icon_' + gun['name']


def render_icon(obj):
    """-> (ICON_SIZE, ICON_SIZE, 4) uint8 RGBA, top row first: the gun of `obj` side on (+Z to the right, +Y up), its
    silhouette white on the dark square, antialiased by ICON_SS x ICON_SS supersampling. numpy only, deterministic."""
    import numpy as np
    P, N, UV, I, groups = meshpatch().read_obj(obj, flip=False)
    xy = np.stack([P[:, 2], P[:, 1]], 1); lo, hi = xy.min(0), xy.max(0); ext = hi - lo
    n = ICON_SIZE * ICON_SS; scale = min(ICON_SPAN * ICON_SIZE / ext[0], ICON_TALL * ICON_SIZE / ext[1]) * ICON_SS
    c = (lo + hi) / 2; px = (xy[:, 0] - c[0]) * scale + n / 2; py = n / 2 - (xy[:, 1] - c[1]) * scale
    mask = np.zeros((n, n), bool)
    for a, b, d in I:
        xs, ys = px[[a, b, d]], py[[a, b, d]]
        x0, x1 = int(np.floor(xs.min())), int(np.ceil(xs.max())); y0, y1 = int(np.floor(ys.min())), int(np.ceil(ys.max()))
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        w = [(xs[j] - xs[i]) * (Y - ys[i]) - (ys[j] - ys[i]) * (X - xs[i]) for i, j in ((1, 2), (2, 0), (0, 1))]
        mask[y0:y1 + 1, x0:x1 + 1] |= ((w[0] >= 0) & (w[1] >= 0) & (w[2] >= 0)) | ((w[0] <= 0) & (w[1] <= 0) & (w[2] <= 0))
    cover = mask.reshape(ICON_SIZE, ICON_SS, ICON_SIZE, ICON_SS).mean(axis=(1, 3))
    v = np.round(ICON_BG + (ICON_FG - ICON_BG) * cover).astype(np.uint8)
    return np.dstack([v, v, v, np.full_like(v, 255)])


def icon_trees(f, gun, obj, tex_id):
    """-> (Texture2D typetree, Sprite typetree) of a gun's icon, built on the default pistol's icon sprite and its
    texture as templates (their layout, not their pixels). `tex_id` is the pathID the texture gets."""
    import numpy as np, hashlib
    src = parse_unlock(K.raw_of(f.objects[SRC_UNLOCK]))['sprite']; assert src[0] == 0 and src[1]
    sp = f.objects[src[1]]; sd = copy.deepcopy(sp.read_typetree()); tpp = sd['m_RD']['texture']; assert tpp['m_FileID'] == 0
    tx = f.objects[tpp['m_PathID']]; td = copy.deepcopy(tx.read_typetree())
    assert K.write_tree(sp, sp.read_typetree()) == K.raw_of(sp) and K.write_tree(tx, tx.read_typetree()) == K.raw_of(tx), 'icon typetree round trip'
    img = render_icon(obj)[::-1]                             # Unity stores the bottom row first
    td.update(m_Name=icon_name(gun), m_Width=ICON_SIZE, m_Height=ICON_SIZE, m_CompleteImageSize=img.size, m_TextureFormat=4,
              m_MipCount=1, m_IsReadable=False, m_StreamData={'offset': 0, 'size': 0, 'path': ''})   # 4 = RGBA32
    td['m_TextureSettings'] = dict(td['m_TextureSettings'], m_FilterMode=1, m_WrapU=1, m_WrapV=1)
    td['image data'] = img.tobytes()
    h = 4.096 / 2; rd = sd['m_RD']; vd = rd['m_VertexData']
    assert vd['m_VertexCount'] == 4 and len(bytes(vd['m_DataSize'])) == 80 and not sd['m_IsPolygon'] and sd['m_SpriteAtlas']['m_PathID'] == 0
    corners = [(-h, h), (h, -h), (h, h), (-h, -h)]          # the stock order (index buffer 3,0,1 / 0,2,1... kept as it is)
    vd['m_DataSize'] = b''.join(struct.pack('<fff', x, y, 0.0) for x, y in corners) + b'\0' * 32     # uv stream: zeros, as stock
    rd['texture'] = {'m_FileID': 0, 'm_PathID': tex_id}
    rd['textureRect'] = {'x': 0.0, 'y': 0.0, 'width': float(ICON_SIZE), 'height': float(ICON_SIZE)}
    rd['textureRectOffset'] = {'x': 0.0, 'y': 0.0}
    rd['uvTransform'] = {'x': ICON_PPU, 'y': ICON_SIZE / 2, 'z': ICON_PPU, 'w': ICON_SIZE / 2}
    key = hashlib.sha256(('gunkata icon ' + gun['key']).encode()).digest()
    sd.update(m_Name=icon_name(gun), m_Rect={'x': 0.0, 'y': 0.0, 'width': float(ICON_SIZE), 'height': float(ICON_SIZE)},
              m_PixelsToUnits=ICON_PPU,
              m_RenderDataKey=({'data[%d]' % i: struct.unpack_from('<I', key, 4 * i)[0] for i in range(4)}, struct.unpack_from('<q', key, 16)[0]),
              m_PhysicsShape=[[{'x': x, 'y': y} for x, y in ((-h, h), (-h, -h), (h, -h), (h, h))]])
    return (tx, td), (sp, sd)


def add_icon(f, gun, obj, next_id):
    """add the gun's icon texture and sprite at next_id, next_id + 1. -> sprite pathID"""
    (tx, td), (sp, sd) = icon_trees(f, gun, obj, next_id)
    K.add_object(f, tx, K.write_tree(tx, td), next_id); K.add_object(f, sp, K.write_tree(sp, sd), next_id + 1)
    return next_id + 1


# ------------------------------------------------------------------ prefab cloning (any native type, pinned scripts)
def collect(f, root_go):
    """like K.collect_prefab, but UI children hang on RectTransforms."""
    out = []

    def rec(gop):
        g = f.objects[gop]; assert g.type.name == 'GameObject', (gop, g.type.name)
        d = g.read_typetree(); out.append(gop)
        comps = [c['component'] for c in d['m_Component']]; assert all(c['m_FileID'] == 0 for c in comps)
        out.extend(c['m_PathID'] for c in comps)
        t = f.objects[comps[0]['m_PathID']]; assert t.type.name in ('Transform', 'RectTransform')
        for ch in t.read_typetree()['m_Children']:
            assert ch['m_FileID'] == 0
            rec(f.objects[ch['m_PathID']].read_typetree()['m_GameObject']['m_PathID'])
    rec(root_go); assert len(out) == len(set(out)); return out


def scan_refs(raw, inside):
    return [p for p in range(0, len(raw) - 11, 4) if U('<i', raw, p)[0] == 0 and U('<q', raw, p + 4)[0] in inside]


def clone_tree(f, root_go, next_id, pinned, edit):
    ids = collect(f, root_go); idmap = {old: next_id + i for i, old in enumerate(ids)}
    for old in ids:
        src = f.objects[old]; tn = src.type.name; raw = K.raw_of(src)
        if tn == 'MonoBehaviour':
            found = scan_refs(raw, idmap); assert found == pinned.get(old), ('script reference layout', old, found)
            b = bytearray(raw)
            for p in found: struct.pack_into('<q', b, p + 4, idmap[U('<q', b, p + 4)[0]])
            data = bytes(b)
        else:
            d = src.read_typetree()
            assert K.write_tree(src, d) == raw, ('typetree round trip is not byte exact', old, tn)

            def fix(pp):
                if pp['m_FileID'] == 0 and pp['m_PathID'] in idmap: pp['m_PathID'] = idmap[pp['m_PathID']]
            K.walk_pptrs(d, fix)
            if tn in ('Transform', 'RectTransform'): assert (d['m_Father']['m_PathID'] == 0) == (old == ids[1])
            edit(old, tn, d)
            data = K.write_tree(src, d)
        K.add_object(f, src, data, idmap[old])
    return idmap, next_id + len(ids)


# ------------------------------------------------------------------ the step
def add_gun_entry(bf, obj=None, sound_state=None, gun=None, sound=None):
    """append one gun of GUNS (default: the first, the Boltgun) to the gun case. obj = its OBJ (default: beside
    this file). sound: True = it defaults to its own sound state (gun['sound']['state']), False = it stays on the
    game's default set (SFX_01). `sound_state` is the older way to say the same for the first gun: a state name or
    None. A gun is cloned from its base (source()): the default pistol, or the stock sword."""
    gun = gun or GUNS[0]
    if sound is None: sound = bool(sound_state)
    assert sound_state in (None, gun['sound']['state']), sound_state
    pm = meshpatch(); f = bf.files[SA1]; obj = gun_obj(gun, obj); sw = source(gun); sword = sw['base'] == 'sword'
    dbs = parse_settings(K.raw_of(f.objects[GUN_SETTINGS])); assert dbs[-1] == GUN_DB and len(dbs) == 13, dbs
    keys = {}
    for db in dbs:
        for _, pid in parse_gun_db(K.raw_of(f.objects[db]))['unlock']:
            keys[parse_unlock(K.raw_of(f.objects[pid]))['key']] = pid
    assert gun['key'] not in keys, 'gun entry already present (input is not an original OBB?)'
    order = [g['key'] for g in ALL_GUNS]
    assert [k for k in keys if k in order] == [k for k in order[:order.index(gun['key'])] if k in keys], 'kit guns out of order'
    src = parse_unlock(K.raw_of(f.objects[sw['unlock']]))
    assert build_unlock(src) == K.raw_of(f.objects[sw['unlock']]), 'GunSkinUnlockData rebuild is not byte exact'
    assert (src['key'], src['unlockable'], src['visible'], src['gun_type']) == (sw['key'], 0, 1, sw['gun_type'])
    assert src['prefab'] == (0, sw['player']) and src['locked'] == src['unlocked'] == (0, sw['display'])
    mesh = gun_mesh(f, obj, gun); like = f.objects[sw['mesh']]
    assert K.write_tree(like, like.read_typetree()) == K.raw_of(like), 'Mesh typetree round trip is not byte exact'
    muzzle_ids, offset = muzzle_plan(f, sw['player']) if gun['muzzle'] else ({}, None)
    next_id = max(f.objects) + 1; first = next_id
    mesh_id = next_id; next_id += 1
    K.add_object(f, like, K.write_tree(like, mesh), mesh_id)
    mats = []
    if sword:                                     # the gun's own materials, right after its mesh
        gun_script = K.raw_of(f.objects[SWORD['gun_script']]); at = SWORD['gun_deflection_active_at']
        assert gun_script[at:at + 4] == b'\0\0\0\0' and U('<iq', gun_script, SWORD['gun_preset_target_at']) == (0, SWORD['deflect_pivot']), \
            'Gun.deflectionActive / presetDeflectorTrackingTarget are not where the description says'
        for src_mat, d in sword_materials(bf, gun):
            K.add_object(f, material_like(bf), K.write_tree(src_mat, d), next_id); mats.append(next_id); next_id += 1
        pivot_at, scale = deflect_local(f, gun), display_scale(f, mesh, gun)
    moves = sword_moves(f, gun) if sword else {}
    roots = {}; script_ids = {}
    for root, smr_id, name, count, pinned, moved in ((sw['display'], sw['display_smr'], gun['display'], sw['n_display'], {}, {}),
                                                     (sw['player'], sw['player_smr'], gun['player'], sw['n_player'], sw['refs'], muzzle_ids)):
        hit = set()

        def edit(old, tn, d, root=root, smr_id=smr_id, name=name, hit=hit, moved=moved):
            if old == root: d['m_Name'] = name; hit.add('name')
            if tn == 'SkinnedMeshRenderer':
                assert old == smr_id and d['m_Mesh'] == {'m_FileID': 0, 'm_PathID': sw['mesh']} and len(d['m_Bones']) == (0 if sword else 4)
                d['m_Mesh']['m_PathID'] = mesh_id; hit.add('smr')
                if sword:
                    assert len(d['m_Materials']) == 3
                    d['m_AABB'] = pm.aabb(pm.decode(mesh)['pos'].astype('f8'))
                    d['m_Materials'] = d['m_Materials'][:1] + [{'m_FileID': 0, 'm_PathID': m} for m in mats]
                else:
                    d['m_AABB'] = smr_aabb(pm, mesh, d)
            if tn == 'MeshFilter' and old in sw['filters']:
                assert d['m_Mesh'] == {'m_FileID': 0, 'm_PathID': sw['mesh']}; d['m_Mesh']['m_PathID'] = mesh_id; hit.add('filter')
            if old in moved:
                assert tn == 'Transform'; d['m_LocalPosition'] = muzzle_local(gun, offset); hit.add(moved[old])
            if sword and old == SWORD['deflect_pivot']:
                d['m_LocalPosition'] = dict(pivot_at); d['m_LocalScale'] = deflect_scale(gun); hit.add('deflect pivot')
            if sword and old == SWORD['display_mesh_node']:
                d['m_LocalScale'] = dict(scale); hit.add('display scale')
            if old in moves and root == sw['player']:
                assert tn == 'Transform'; d['m_LocalPosition'] = dict(moves[old]); hit.add('moved %d' % old)
        pre = {old: next_id + i for i, old in enumerate(collect(f, root))}          # the ids clone_tree gives
        added, tree_edits, edits = action_plan(f, gun, smr_id, pre, next_id + len(pre), root == sw['player'])   # moving parts, after the clone

        def edit2(old, tn, d, edit=edit, tree_edits=tree_edits):
            edit(old, tn, d)
            if old in tree_edits: tree_edits[old](d)
        idmap, nxt = clone_tree(f, root, next_id, pinned, edit2)
        assert idmap == pre
        want = {'name', 'smr'} | set(moved.values()) | ({'filter', 'deflect pivot' if root == sw['player'] else 'display scale'} if sword else set())
        if root == sw['player']: want |= {'moved %d' % k for k in moves}
        assert hit == want and nxt - next_id == count, (name, hit, nxt - next_id)
        for pid, like_o, data in added: K.add_object(f, like_o, data, pid)
        for pid, fn in edits.items(): o = f.objects[pid]; o.data = fn(K.raw_of(o))
        if added: assert [a[0] for a in added] == list(range(nxt, nxt + len(added)))
        roots[root] = idmap[root]; script_ids.update(idmap); next_id = nxt + len(added)
    if sword and gun.get('deflection_active'):     # Gun.deflectionActive on the clone only
        o = f.objects[script_ids[SWORD['gun_script']]]; b = bytearray(K.raw_of(o)); b[SWORD['gun_deflection_active_at']] = 1; o.data = bytes(b)
    new = dict(src, name=gun['name'], key=gun['key'], title=gun['title'], prefab=(0, roots[sw['player']]),
               locked=(0, roots[sw['display']]), unlocked=(0, roots[sw['display']]))
    if gun['icon'] is None: new['sprite'] = (0, 0)
    elif gun['icon'] == 'render': new['sprite'] = (0, add_icon(f, gun, obj, next_id)); next_id += 2
    else: assert gun['icon'] == 'pistol' and not sword
    unlock_id = next_id; next_id += 1
    K.add_object(f, f.objects[sw['unlock']], build_unlock(new), unlock_id)
    if gun['sound'].get('own_state'):             # its sound state's WwiseStateReference, right after the unlock data
        assert gun['sound']['state'] in MELEE_STATES and not state_refs(f, gun['sound']['state']), gun['sound']['state']
        like, data = state_ref_tree(f, gun['sound']['state']); K.add_object(f, like, data, next_id); next_id += 1
    db = f.objects[GUN_DB]; db.set_raw_data(grow_gun_db(K.raw_of(db), unlock_id, gun['key']))
    state_id = None
    if sound:
        state_id = state_ref(f, gun['sound']['state']); gp = f.objects[GUN_PARAMS]
        gp.set_raw_data(grow_default_sounds(K.raw_of(gp), unlock_id, state_id))
    f.mark_changed()
    print('gun entry "%s" (key %s, from the stock %s): mesh %d "%s" %d verts, display prefab %d, player prefab %d, GunSkinUnlockData %d, '
          '%d new objects (pathID %d..%d) in %s; appended to database %d%s'
          % (gun['name'], gun['key'], sw['base'], mesh_id, gun['mesh'], mesh['m_VertexData']['m_VertexCount'], roots[sw['display']],
             roots[sw['player']], unlock_id, next_id - first, first, next_id - 1, SA1, GUN_DB,
             '; default sound %s (state reference %d)' % (gun['sound']['state'], state_id) if sound else '; default sound left on SFX_01'))
    for part in action_parts(gun):
        print('  moving part "%s" (group %s) on bone %s at %s: %s, %+.1f -> %+.1f degrees about %s'
              % (part['bone'], part['group'], part['bone'], part['pivot'], 'the stock hammer script' if part['role'] == 'hammer' else 'a stock secondary animation',
                 part['rest'], part['target'], part['axis']))
    if action_parts(gun) and not gun['action'].get('shells', True): print('  the slide throws no casing (shell particle system cleared)')
    if gun['muzzle']: print('  muzzle points %s moved to %s of the mesh (Pivot space %s)' % (', '.join(MUZZLE_NODES), gun['muzzle'], tuple(round(v, 4) for v in muzzle_local(gun, offset).values())))
    if sword:
        print('  materials %s (%s); DeflectPivot at %s (%s), scale %.2f; Gun.deflectionActive %d; case display scale %.4f'
              % (', '.join(map(str, mats)), ', '.join(m[0] for m in sword_material_list(gun)) + ', blade ' + gun.get('blade_colour', 'blue'), tuple(round(v, 4) for v in pivot_at.values()),
                 'the stock sword\'s' if gun.get('deflect_at') is None else 'moved: blade y %.3f' % gun['deflect_at'],
                 deflect_scale(gun)['x'], 1 if gun.get('deflection_active') else 0, scale['x']))
        if moves: print('  %s: %d transforms of the player prefab moved (%s)' % (gun['name'], len(moves), ', '.join(
            '%s mesh y %.2f' % (k, gun[k]) for k in ('pivot_at', 'muzzle_at') if gun.get(k) is not None)))
        if gun['sound'].get('own_state'): print('  WwiseStateReference %d: state %s of PlayerWeaponSoundSet (made from SFX_15\'s)' % (unlock_id + 1, gun['sound']['state']))
    return dict(mesh=mesh_id, unlock=unlock_id, player=roots[sw['player']], display=roots[sw['display']], materials=mats)


# ------------------------------------------------------------------ a more forgiving Deflector (opt-in, global)
# The Deflector modifier's catch sphere has one size for every weapon: GameplayDatabase.deflectionModSettings.
# deflectorSettings (the build description's layouts.deflector_settings, Quest only). The option `forgiving_deflector`
# raises its two radii and lowers the swing speed a deflect takes, for every weapon while the modifier is on; nothing
# else changes. Off by default: it changes how the stock modifier plays with the stock guns too.
DEFLECTOR = (P.doc.get('layouts') or {}).get('deflector_settings')


def deflector_available():
    return bool(DEFLECTOR)


def forgiving_deflector_bytes(raw):
    """GameplayDatabase bytes with the forgiving settings: the eight floats at DEFLECTOR['at'], three of them changed."""
    at = DEFLECTOR['at']; stock = struct.pack('<8f', *DEFLECTOR['stock'])
    assert K.mb_head(raw)[3] == 'GameplayDatabase' and raw[at:at + 32] == stock and raw.count(stock) == 1, 'deflector settings are not where the description says'
    v = list(DEFLECTOR['stock']); fg = DEFLECTOR['forgiving']; v[1], v[2], v[3] = fg['inner'], fg['outer'], fg['min_swing']
    assert v[1] > DEFLECTOR['stock'][1] and v[2] > DEFLECTOR['stock'][2] and v[3] < DEFLECTOR['stock'][3]
    return raw[:at] + struct.pack('<8f', *v) + raw[at + 32:]


def apply_forgiving_deflector(bf):
    assert deflector_available(), 'forgiving_deflector is not described for %s' % P.id
    f = bf.files[SA1]; o = f.objects[DEFLECTOR['object']]; o.set_raw_data(forgiving_deflector_bytes(K.raw_of(o))); f.mark_changed()
    fg = DEFLECTOR['forgiving']; st = DEFLECTOR['stock']
    print('forgiving Deflector: GameplayDatabase %d, catch radii %.2f / %.2f m -> %.2f / %.2f m, deflect swing speed %.2f -> %.2f (every weapon)'
          % (DEFLECTOR['object'], st[1], st[2], fg['inner'], fg['outer'], st[3], fg['min_swing']))


def verify_deflector(A, B):
    """-> True when B carries the forgiving Deflector (its GameplayDatabase is the original's with exactly that
    change), False when the GameplayDatabase is the original's; anything else stops."""
    if not deflector_available(): return False
    a, b = A.files[SA1].objects[DEFLECTOR['object']].get_raw_data(), B.files[SA1].objects[DEFLECTOR['object']].get_raw_data()
    if a == b: return False
    assert b == forgiving_deflector_bytes(a), 'GameplayDatabase differs beyond the forgiving Deflector'
    print('forgiving Deflector: GameplayDatabase %d differs from the original in the three settings of the option only' % DEFLECTOR['object'])
    return True


# ------------------------------------------------------------------ verify (shared with pw_modkit.py verify)
def guns_in(B):
    """the kit guns a produced bundle holds, in the order of ALL_GUNS (GUNS, then any test variants). They are the
    last guns of the database."""
    f = B.files[SA1]; keys = [g[0] for g in parse_gun_db(f.objects[GUN_DB].get_raw_data())['guns']]
    mine = [g for g in ALL_GUNS if g['key'] in keys]
    assert keys[len(keys) - len(mine):] == [g['key'] for g in mine], ('kit guns are not the last guns of the database, in list order', keys)
    return mine


def has_gun_entry(B):
    return bool(guns_in(B))


def verify_gun_entry(A, B, new_ids, obj=None):
    """A / B = original and produced bundle, new_ids = pathIDs B's sharedassets1 has and A's does not.
    -> (set of pathIDs the gun steps added, set of (file, pathID) stock objects they changed). Checks every kit gun
    the bundle holds (guns_in)."""
    pm = meshpatch(); oa, f = A.files[SA1], B.files[SA1]; guns = guns_in(B); assert guns and not guns_in(A)
    raw = lambda ff, pid: ff.objects[pid].get_raw_data()
    assert raw(oa, GUN_SETTINGS) == raw(f, GUN_SETTINGS) and parse_settings(raw(f, GUN_SETTINGS))[-1] == GUN_DB
    od, nd = parse_gun_db(raw(oa, GUN_DB)), parse_gun_db(raw(f, GUN_DB))
    n = len(od['guns']); k = len(guns); assert nd['unlock'][:n] == od['unlock'] and nd['all'][n:n + k] == nd['unlock'][n:]
    assert nd['all'][:n] + nd['all'][n + k:] == od['all'] and nd['all'] == nd['unlock'] + nd['skins'] + nd['sounds'], 'unlockData order'
    assert (nd['skins'], nd['sounds']) == (od['skins'], od['sounds'])
    unlock_ids = [u[1] for u in nd['unlock'][n:]]; assert len(unlock_ids) == k == len(set(unlock_ids)) and set(unlock_ids) <= new_ids
    exp = raw(oa, GUN_DB)
    for uid, gun in zip(unlock_ids, guns): exp = grow_gun_db(exp, uid, gun['key'])
    assert raw(f, GUN_DB) == exp, 'database differs beyond the appended guns'
    assert [g[:3] for g in nd['guns'][:n]] == [g[:3] for g in od['guns']]
    assert [g[:3] for g in nd['guns'][n:]] == [(gun['key'], '', (0, 0, 0, 1)) for gun in guns]
    # every key of every database is still unique, the stock ones are untouched
    keys = []
    for db in parse_settings(raw(f, GUN_SETTINGS)):
        if db != GUN_DB: assert raw(oa, db) == raw(f, db)
        for _, pid in parse_gun_db(raw(f, db))['unlock']: keys.append(parse_unlock(raw(f, pid))['key'])
    assert len(keys) == len(set(keys)) and keys[-k:] == [g['key'] for g in guns] and keys[0] == 'gun_glock22', 'duplicate or misplaced key'
    assert raw(oa, SRC_UNLOCK) == raw(f, SRC_UNLOCK) and raw(oa, SRC_MESH) == raw(f, SRC_MESH), 'the stock pistol was changed'
    if any(base_of(g) == 'sword' for g in guns):
        assert all(raw(oa, x) == raw(f, x) for x in (SWORD['unlock'], SWORD['mesh'], SWORD['gun_script'], SWORD['glass_material'])), 'the stock sword was changed'
    print('gun case: database %d "%s" has %d guns, the last %d are the kit\'s (%s); %d keys in %d databases, all unique'
          % (GUN_DB, nd['name'], len(nd['guns']), k, ', '.join(g['name'] for g in guns), len(keys), 13))
    mine = set(); changed = {(SA1, GUN_DB)}
    for unlock_id, gun in zip(unlock_ids, guns):
        ids = _verify_one_gun(A, B, new_ids, gun, unlock_id, gun_obj(gun, obj), pm)
        assert not ids & mine, 'two guns share objects'; mine |= ids
    # sound defaults: all of the guns, or none of them
    o_gp, n_gp = raw(oa, GUN_PARAMS), raw(f, GUN_PARAMS)
    if o_gp != n_gp:
        lst, _ = parse_default_sounds(o_gp); assert len(lst) == N_STOCK_DEFAULT_SOUNDS; exp = o_gp; said = []
        for unlock_id, gun in zip(unlock_ids, guns):
            state_id = state_ref(f, gun['sound']['state'])
            assert state_id in oa.objects or (gun['sound']['state'] in MELEE_STATES and state_id in mine), 'a sound state reference of no one\'s'
            exp = grow_default_sounds(exp, unlock_id, state_id); said.append('%s -> %s (state reference %d)' % (gun['name'], gun['sound']['state'], state_id))
        assert n_gp == exp, 'GunParameters differs beyond the appended default sounds'
        changed.add((SA1, GUN_PARAMS))
        print('  GunParameters.defaultGunSounds: %d entries, the last %d = %s, all of PlayerWeaponSoundSet' % (len(lst) + k, k, '; '.join(said)))
    else:
        print('  GunParameters unchanged: the kit\'s guns play the default set (SFX_01) until another is chosen in the case')
    return mine, changed


def _verify_one_gun(A, B, new_ids, gun, unlock_id, obj, pm):
    """one gun's GunSkinUnlockData, its two cloned prefabs, its mesh (and, sword-based, its materials). -> the pathIDs
    that are this gun's."""
    oa, f = A.files[SA1], B.files[SA1]; raw = lambda ff, pid: ff.objects[pid].get_raw_data()
    sw = source(gun); sword = sw['base'] == 'sword'
    u = parse_unlock(raw(f, unlock_id)); s = parse_unlock(raw(oa, sw['unlock']))
    exp = dict(s, name=gun['name'], key=gun['key'], title=gun['title'], prefab=u['prefab'], locked=u['locked'], unlocked=u['unlocked'])
    if gun['icon'] is None: exp['sprite'] = (0, 0)
    elif gun['icon'] == 'render': exp['sprite'] = u['sprite']
    assert build_unlock(exp) == raw(f, unlock_id) and u['locked'] == u['unlocked'] and u['unlockable'] == 0 and u['visible'] == 1
    assert u['cheevo'] == (0, 0), 'the entry must not be tied to an achievement'
    assert u['gun_type'] == sw['gun_type'] == s['gun_type']
    assert f.objects[u['skin'][1]].get_raw_data() == oa.objects[s['skin'][1]].get_raw_data()
    mine = {unlock_id}; mesh_ids = set()
    if gun['sound'].get('own_state'):                        # its own WwiseStateReference, right after the unlock data
        st = gun['sound']['state']; sid = unlock_id + 1; like, data = state_ref_tree(oa, st)
        assert st in MELEE_STATES and not state_refs(oa, st) and sid in new_ids and state_ref(f, st) == sid
        assert f.objects[sid].type.name == 'MonoBehaviour' and raw(f, sid) == data, 'WwiseStateReference differs from a fresh one'
        mine.add(sid); print('  %s: WwiseStateReference %d for state %s (id %d), SFX_15\'s with its own name, id and guid'
                             % (gun['name'], sid, st, fnv1(st)))
    if gun['icon'] == 'render':                              # its own texture and sprite, right before the unlock data
        sid = u['sprite'][1]; tid = sid - 1; assert u['sprite'][0] == 0 and {tid, sid} <= new_ids and sid == unlock_id - 1
        (tx, td), (sp, sd) = icon_trees(oa, gun, obj, tid)
        assert raw(f, tid) == K.write_tree(tx, td) and raw(f, sid) == K.write_tree(sp, sd), 'icon differs from a fresh render of the OBJ'
        assert f.objects[tid].type.name == 'Texture2D' and f.objects[sid].type.name == 'Sprite'
        t = f.objects[tid].read_typetree(); want = render_icon(obj)          # RGBA32 rows, bottom row first
        assert (t['m_TextureFormat'], t['m_Width'], t['m_Height'], t['m_StreamData']['path']) == (4, ICON_SIZE, ICON_SIZE, '')
        assert bytes(t['image data']) == want[::-1].tobytes(), 'the texture does not hold the rendered icon'
        sp_ = f.objects[sid].read_typetree(); assert sp_['m_RD']['texture'] == {'m_FileID': 0, 'm_PathID': tid} and sp_['m_Name'] == t['m_Name']
        mine |= {tid, sid}; icon = 'its own icon (Texture2D %d "%s", %dx%d RGBA32 inline, holds the render; Sprite %d)' % (tid, t['m_Name'], ICON_SIZE, ICON_SIZE, sid)
    else:
        assert u['sprite'] == ((0, 0) if gun['icon'] is None else s['sprite']) and (u['sprite'][1] == 0 or u['sprite'][1] in oa.objects)
        icon = 'no icon' if gun['icon'] is None else 'the default pistol\'s icon'
    print('  %s: GunSkinUnlockData %d, key %s, title "%s", type %d, not unlockable, visible, %s'
          % (gun['name'], unlock_id, u['key'], u['title'], u['gun_type'], icon))
    mats = []
    if sword:                                                # its materials: fresh copies of the templates, in its block
        want_mats = sword_materials(A, gun)
        between = (0 if gun['icon'] is None else 2) + sw['n_player'] + sw['n_display']
        mats = list(range(unlock_id - between - len(want_mats), unlock_id - between))
        assert len(mats) == len(want_mats) and set(mats) <= new_ids
        for m, (src_mat, d) in zip(mats, want_mats):
            assert f.objects[m].type.name == 'Material' and raw(f, m) == K.write_tree(src_mat, d), ('material differs from a fresh copy', m)
        mine |= set(mats)
        pivot_at = deflect_local(oa, gun)
        print('  materials %s: %s' % (', '.join(map(str, mats)), ', '.join('%s (%s %s)' % (n, k, c) for n, k, c in sword_material_list(gun))))
    moves = sword_moves(oa, gun) if sword else {}
    muzzle_src, offset = muzzle_plan(oa, sw['player']) if gun['muzzle'] else ({}, None)
    gun_flag = 0
    n_parts = len(action_parts(gun))
    for root, src_root, name, count, pinned, moved, src_smr in ((u['unlocked'][1], sw['display'], gun['display'], sw['n_display'], {}, {}, sw['display_smr']),
                                                                (u['prefab'][1], sw['player'], gun['player'], sw['n_player'], sw['refs'], muzzle_src, sw['player_smr'])):
        every = collect(f, root); oids = collect(oa, src_root)
        ids = [i for i in every if root <= i < root + count]; extra = sorted(set(every) - set(ids))
        inside = set(every); oset = set(oids); back = dict(zip(ids, oids))
        assert len(ids) == len(oids) == count and ids == [root + k for k in range(count)] and inside <= new_ids and not inside & mine; mine |= inside
        # the gun's moving parts: exactly the objects a fresh plan makes, right after the clone, and the clone's edits
        idmap = {o: i for i, o in zip(ids, oids)}
        plan, _, edits = action_plan(oa, gun, src_smr, idmap, root + count, src_root == sw['player'])
        assert extra == [a[0] for a in plan] == list(range(root + count, root + count + len(plan))), ('moving parts', name, extra)
        for pid, like_o, data in plan:
            assert raw(f, pid) == data and f.objects[pid].type.name == like_o.type.name, ('moving part object', pid)
        if plan: mine |= {a[0] for a in plan}
        expect_edit = {}                                # the slide script; the bones' parent and the renderer are checked below
        for pid, fn in edits.items():
            b = bytearray(raw(oa, back[pid]))
            for p_ in scan_refs(bytes(b), idmap): struct.pack_into('<q', b, p_ + 4, idmap[U('<q', b, p_ + 4)[0]])
            expect_edit[pid] = fn(bytes(b))
        part_kids = {}                                  # clone Transform -> the part bones hung under it
        for pid, like_o, data in plan:
            if f.objects[pid].type.name == 'Transform':
                part_kids.setdefault(f.objects[pid].read_typetree()['m_Father']['m_PathID'], []).append(pid)
        nparts_said = []
        assert f.objects[root].read_typetree()['m_Name'] == name; nref = 0; kinds = {}; nmoved = []; said = []
        for i in ids:
            o = f.objects[i]; tn = o.type.name; so = oa.objects[back[i]]; assert so.type.name == tn and o.type_id == so.type_id
            kinds[tn] = kinds.get(tn, 0) + 1
            if tn == 'MonoBehaviour' and i in expect_edit:
                assert o.get_raw_data() == expect_edit[i], 'slide script differs from the stock one pointed at the moving parts'
                nparts_said.append('slide script points at them'); nref += len(pinned.get(back[i], []))
            elif tn == 'MonoBehaviour':
                r, sr = o.get_raw_data(), so.get_raw_data(); ref = bytearray(sr)
                for p in pinned.get(back[i], []):
                    pid = U('<q', r, p + 4)[0]; assert pid in inside and back[pid] == U('<q', sr, p + 4)[0]
                    struct.pack_into('<q', ref, p + 4, pid); nref += 1
                if sword and back[i] == SWORD['gun_script'] and gun.get('deflection_active'):
                    at = SWORD['gun_deflection_active_at']; assert sr[at] == 0 and r[at] == 1; ref[at] = 1; gun_flag = 1
                assert bytes(ref) == r, 'script differs from its source outside the remapped references'
                assert not scan_refs(r, oset), 'clone script points at the source prefab'
                assert K.mb_head(r)[0] == (0, [g for g in ids if f.objects[g].type.name == 'GameObject' and
                                               any(c['component']['m_PathID'] == i for c in f.objects[g].read_typetree()['m_Component'])][0])
            else:
                d = o.read_typetree(); assert K.write_tree(o, d) == o.get_raw_data()

                def chk(pp):
                    nonlocal nref
                    if pp['m_PathID'] == 0: return
                    if pp['m_FileID'] == 0:
                        assert pp['m_PathID'] in f.objects and pp['m_PathID'] not in oset, 'dangling PPtr / points at the source prefab'
                        assert pp['m_PathID'] in inside or pp['m_PathID'] not in new_ids or f.objects[pp['m_PathID']].type.name in ('Mesh', 'Material')
                    else:
                        ext = B.files.get(K.ext_names(f)[pp['m_FileID'] - 1])      # None: a file outside this bundle
                        assert ext is None or pp['m_PathID'] in ext.objects, 'dangling external PPtr'
                    nref += 1
                K.walk_pptrs(d, chk)
                if tn == 'GameObject':
                    for c in d['m_Component']:
                        co = f.objects[c['component']['m_PathID']]; cr = co.get_raw_data()
                        gp = U('<iq', cr, 0)[1] if co.type.name == 'MonoBehaviour' else co.read_typetree()['m_GameObject']['m_PathID']
                        assert gp == i, 'component does not point back at its GameObject'
                else:
                    assert d['m_GameObject']['m_PathID'] in inside
                if tn in ('Transform', 'RectTransform'):
                    assert all(c['m_PathID'] in inside for c in d['m_Children']) and (d['m_Father']['m_PathID'] in inside or i == ids[1])
                    want_kids = [idmap.get(c['m_PathID']) for c in so.read_typetree()['m_Children']]
                    want_kids += part_kids.get(i, [])
                    assert [c['m_PathID'] for c in d['m_Children']] == want_kids, ('Transform children', i)
                    sd = so.read_typetree(); want = dict(sd['m_LocalPosition']); wscale = sd['m_LocalScale']
                    if back[i] in moved: want = muzzle_local(gun, offset); nmoved.append(moved[back[i]])
                    if src_root == sw['player'] and back[i] in moves: want = moves[back[i]]
                    if sword and back[i] == SWORD['deflect_pivot']:
                        want = pivot_at; wscale = deflect_scale(gun)
                        said.append('DeflectPivot at %s%s, scale %.2f' % (tuple(round(v, 4) for v in want.values()),
                                                                         ' (the stock sword\'s)' if gun.get('deflect_at') is None else ' (moved: blade y %.3f)' % gun['deflect_at'], wscale['x']))
                    if sword and back[i] == SWORD['display_mesh_node']:
                        wscale = display_scale(oa, f.objects[min(mats) - 1].read_typetree(), gun)
                        assert all(abs(d['m_LocalScale'][c] - wscale[c]) < 1e-6 for c in 'xyz'), ('display scale', i)
                        said.append('mesh node scaled to %.4f' % wscale['x']); wscale = d['m_LocalScale']
                    assert all(abs(d['m_LocalPosition'][c] - want[c]) < 1e-6 for c in 'xyz'), ('Transform position', i)
                    assert d['m_LocalRotation'] == sd['m_LocalRotation'] and all(abs(d['m_LocalScale'][c] - wscale[c]) < 1e-6 for c in 'xyz'), ('Transform', i)
                if tn == 'MeshFilter':
                    sd = so.read_typetree()
                    if sd['m_Mesh'] == {'m_FileID': 0, 'm_PathID': sw['mesh']}:
                        assert sword and back[i] in sw['filters']; mesh_ids.add(d['m_Mesh']['m_PathID'])
                    else:
                        assert d['m_Mesh'] == sd['m_Mesh']
                if tn == 'SkinnedMeshRenderer':
                    sd = so.read_typetree(); mesh_ids.add(d['m_Mesh']['m_PathID'])
                    assert sd['m_Mesh']['m_PathID'] == sw['mesh']
                    part_tfs = [a[0] for a in plan if f.objects[a[0]].type.name == 'Transform']
                    assert [back.get(b['m_PathID']) for b in d['m_Bones']] == [b['m_PathID'] for b in sd['m_Bones']] + [None] * len(part_tfs)
                    assert [b['m_PathID'] for b in d['m_Bones'][len(sd['m_Bones']):]] == part_tfs, 'the moving parts are the bones after the stock four'
                    md = f.objects[d['m_Mesh']['m_PathID']].read_typetree()
                    if sword:
                        assert d['m_Materials'] == sd['m_Materials'][:1] + [{'m_FileID': 0, 'm_PathID': m} for m in mats], 'materials'
                        want = pm.aabb(pm.decode(md)['pos'].astype('f8'))
                    else:
                        assert d['m_Materials'] == sd['m_Materials']; want = smr_aabb(pm, md, d)
                    assert all(abs(d['m_AABB'][k][c] - want[k][c]) < 1e-6 for k in ('m_Center', 'm_Extent') for c in 'xyz'), 'SMR bounds'
                    for k in sd:
                        if k not in ('m_Mesh', 'm_AABB', 'm_Bones', 'm_RootBone', 'm_GameObject', 'm_Materials'): assert d[k] == sd[k], k
        assert sorted(nmoved) == sorted(moved.values()), ('muzzle points', nmoved)
        if sword: assert len(said) == 1, said
        if sword and src_root == sw['player'] and moves:
            said.append('%d transforms moved for %s' % (len(moves), ', '.join('%s %.2f' % (k, gun[k]) for k in ('pivot_at', 'muzzle_at') if gun.get(k) is not None)))
        if n_parts:
            assert len(nparts_said) == (1 if src_root == sw['player'] else 0)
            said.append('%d moving part%s (%s) on bones of their own%s' % (n_parts, 's' if n_parts > 1 else '', ', '.join(p_['bone'] for p_ in action_parts(gun)),
                                                                      ', each with its stock script, the slide script pointing at them' if nparts_said else ''))
        print('  %-26s %3d objects (%d script), %d references resolve inside the clone, to the new mesh or to stock objects%s%s'
              % (name, len(ids), kinds.get('MonoBehaviour', 0), nref,
                 '; %s at the gun\'s muzzle %s' % (' and '.join(sorted(nmoved)), gun['muzzle']) if nmoved else '', ''.join('; ' + x for x in said)))
    assert gun_flag == (1 if sword and gun.get('deflection_active') else 0)
    if sword: print('  Gun.deflectionActive %d on the clone (0 on the stock sword)' % gun_flag)
    assert len(mesh_ids) == 1; mesh_id = mesh_ids.pop(); assert mesh_id in new_ids and mesh_id not in mine; mine.add(mesh_id)
    md = f.objects[mesh_id].read_typetree(); m = pm.decode(md); om = oa.objects[sw['mesh']].read_typetree()
    assert K.write_tree(f.objects[mesh_id], gun_mesh(oa, obj, gun)) == raw(f, mesh_id), 'gun mesh differs from a fresh conversion of its OBJ'
    assert md['m_BindPose'][:len(om['m_BindPose'])] == om['m_BindPose'] and md['m_VertexData']['m_Channels'] == om['m_VertexData']['m_Channels']
    assert len(md['m_BindPose']) == len(om['m_BindPose']) + n_parts
    assert m['idx'].max() < len(m['pos']) and md['m_Name'] == gun['mesh']
    if sword:
        assert len(md['m_SubMeshes']) == 1 + max(SWORD_SUBMESHES.values()) and mesh_id == min(mats) - 1
        print('  mesh %d "%s": %d vertices, %d triangles in %d submeshes, no bones, as stock mesh %d (which is byte-identical to the original)'
              % (mesh_id, gun['mesh'], len(m['pos']), len(m['idx']) // 3, len(md['m_SubMeshes']), sw['mesh']))
    else:
        assert m['bi'].max() < 4 + n_parts
        print('  mesh %d "%s": %d vertices, %d triangles, 4 bind poses as stock mesh %d (which is byte-identical to the original)%s'
              % (mesh_id, gun['mesh'], len(m['pos']), len(m['idx']) // 3, sw['mesh'],
                 ' and %d more for its moving parts' % n_parts if n_parts else ''))
    return mine


# ------------------------------------------------------------------ Wwise bank: an own pistol sound set per gun
# PlayerWeaponSoundSet (SWITCH_GROUP) is the key of 36 switch containers in Global.bnk. A gun of type Pistol reaches
# six of them, which sound_set_switches proves from the bank before anything changes (the platform description,
# wwise.sound_set_note, has the evidence): the shot switch (K.PISTOL_SWITCH, target of both shot events) and, under
# five switches on PlayerWeaponType that pick a child per gun type, the child of the type Pistol: reload, melee hit
# (the weapon's layer over the base impact), melee swing, weapon swap, deflection hand impact (PISTOL_SOUND_SWITCHES).
# The other 30 belong to other gun types; in four of them SFX_07 and SFX_08 are the stock sounds of two melee weapons
# (Coffee Break, It's a Banana). They are never touched.
#
# The shot switch has six children: the branches of SFX_01..SFX_06, every one the default set of some stock gun. Its
# state list also names SFX_07 .. SFX_24: SFX_07 maps to node 469617510, which does not exist in the bank, the others
# map to nothing. Its per-child parameter list has entries for three nodes that do not exist: 469617510, 401190565
# and 558452882. For each gun, add_pistol_sound_sets
#   * creates the gun's own branch of every switch it brings media for (SLOTS: the shot always, the reload when the
#     gun's sound names one in `own`): a copy of the HIRC items of that switch's SFX_01 branch under new ids, its
#     Sounds playing the gun's own PCM media. The root joins the switch's child list and the gun's state points at it;
#   * points the gun's state of every other pistol switch at the node(s) SFX_01 has there: no copy, no new media, so
#     the gun reloads, swings, hits and swaps exactly as the default pistol. (Kit 0.9.0 left those states as the stock
#     bank has them for SFX_07 / SFX_08 under Pistol: the synth gun's reload and melee layers, a drum gun's crash and
#     kick on a melee hit, a silent reload and swap.)
# SFX_01..SFX_06 and every stock item outside those switches stay as they are.
SFX07_STATE, SFX07_ROOT, SFX07_NAME = GUNS[0]['sound']['state_id'], GUNS[0]['sound']['root'], GUNS[0]['sound']['state']
NEW_NODE_BASE = P.wwise('new_node_base')           # unused HIRC ids (checked against every 4-byte pattern of the HIRC chunk)
N_BRANCH = P.wwise('branch_nodes')                 # items of the shot's SFX_01 branch
N_MEDIA = 16                                       # samples of one pistol sound set: 1 trigger, 5 kick, 5 boom, 5 tail
SWITCH_GROUP = 2605511097                          # the id of PlayerWeaponSoundSet, as the switch container holds it
assert P.wwise('sound_set_group') == SWITCH_GROUP
N_SOUND_SET_SWITCHES = P.wwise('sound_set_switches')
WEAPON_TYPE_GROUP, WEAPON_TYPE_PISTOL = P.wwise('weapon_type_group'), P.wwise('weapon_type_pistol')
PISTOL_SOUND_SWITCHES = P.wwise('pistol_sound_switches')     # [{what, event, event_id, type_switch, switch}]
OTHER_SHOT_SWITCHES = P.wwise('other_gun_shot_switches')     # [{event, event_id, switches}]: other guns' shots
EVENT, ACTION, ACTION_PLAY = 4, 3, 0x0403
# The switches a gun may bring its own media for: the switch, the root of its SFX_01 branch and that branch's stock
# samples by layer (the gun's samples take their channel count and rate). The README ("The guns", "A gun's own
# sounds") describes the layers and what a synthesiser returns for each.
SLOTS = {'shot': dict(switch=K.PISTOL_SWITCH, root=K.SFX01_ROOT, layers=K.BOLTER_LAYERS),
         'reload': dict(switch=[s['switch'] for s in PISTOL_SOUND_SWITCHES if s['what'] == 'reload'][0],
                        root=P.wwise('reload_root'), layers=[(layer, list(ids)) for layer, ids in P.wwise('reload_layers')])}
SLOT_ORDER = ('shot', 'reload')
SLOT_STRIDE, GUN_STRIDE = 4096, 64                 # ids of a slot after the shot: base + 4096 * its place + 64 * gun slot + n
# The shot switch's per-child parameter list reserved three node ids and no more (469617510, 401190565, 558452882:
# the Boltgun's, the Magnum's and the Blaster's roots). A later gun's shot root is an id of the kit's own, after the
# slots' ranges: SHOT_ROOT_BASE + its slot, and the switch gains a parameter entry for it like SFX_01's node's (as an
# own reload's root does). Its state's entry in the switch is empty in the stock bank (SFX_08 .. SFX_24 are).
SHOT_ROOT_BASE = NEW_NODE_BASE + SLOT_STRIDE * len(SLOT_ORDER)
# PlayerWeaponSoundSet states a kit pistol may default to: the shot switch and the five other pistol switches name
# SFX_01 .. SFX_24, but the game's data has a WwiseStateReference (what GunParameters.defaultGunSounds points at) for
# SFX_01 .. SFX_15 only. SFX_01 .. SFX_06 are the stock pistols' sounds and SFX_15 the stock sword's (the Laser Sword
# plays it), so a kit pistol takes one of SFX_07 .. SFX_14: the default sounds of eight stock MELEE weapons, which
# never reach a pistol switch. That is eight kit pistols with sounds of their own.
PISTOL_STATES = tuple('SFX_%02d' % i for i in range(7, 15))


def shot_root(gun):
    """the node id of a gun's shot branch: the id the switch reserves for it (gun['sound']['root']), or the kit's own."""
    return gun['sound'].get('root') or SHOT_ROOT_BASE + gun['slot']


def node_base(gun, slot='shot'):
    """first new HIRC id of a gun's branch of `slot`. The shot keeps the ids of kit 0.9.0 (its root is the id the
    switch reserves, the branch items count up from here); any other slot's root is this id and its items follow."""
    if slot == 'shot': return NEW_NODE_BASE + gun['slot'] * (N_BRANCH - 1)
    return NEW_NODE_BASE + SLOT_STRIDE * SLOT_ORDER.index(slot) + GUN_STRIDE * gun['slot']


def media_base(gun, slot='shot'):
    if slot == 'shot': return K.NEW_MEDIA_BASE + gun['slot'] * N_MEDIA
    return K.NEW_MEDIA_BASE + SLOT_STRIDE * SLOT_ORDER.index(slot) + GUN_STRIDE * gun['slot']


def own_slots(gun):
    """-> [(slot, root node id, synthesiser name)] of the switches the gun brings its own media for, in SLOT_ORDER:
    the shot (gun['sound']: root, synth), then each slot of gun['sound']['own'] ({slot: {'synth': name, 'root': id
    (optional: node_base(gun, slot) when not given)}})."""
    snd = gun['sound']; own = snd.get('own') or {}
    assert set(own) <= set(SLOT_ORDER[1:]), ('a gun may bring its own media for %s' % ', '.join(SLOT_ORDER), sorted(own))
    out = [('shot', shot_root(gun), snd['synth'])]
    for slot in SLOT_ORDER[1:]:
        if slot in own: out.append((slot, own[slot].get('root') or node_base(gun, slot), own[slot]['synth']))
    return out


def fnv1(name):
    """Wwise short id of a name: 32-bit FNV-1 of the lower-cased name (events, state groups and states are named so)."""
    h = 2166136261
    for ch in name.lower().encode():
        h = (h * 16777619) & 0xFFFFFFFF; h ^= ch
    return h


# ---- the guns' sounds: gun_sounds.py. 'bolter' is the first Boltgun shot, which the legacy pistol-swap build still
# puts on SFX_01 (K.bolter_media); the gun-case guns use the second generation. (synthesiser, lengths, peaks): the
# two tables are checked against the samples where a synthesiser has them.
SYNTHS = {'bolter': (K.synth_bolter, K.BOLTER_DUR, K.BOLTER_PEAK),
          'boltgun': (S.synth_boltgun, S.BOLTER_DUR, S.BOLTER_PEAK),
          'magnum': (S.synth_magnum, S.MAGNUM_DUR, None),
          'boltgun reload': (S.synth_boltgun_reload, None, None),
          'magnum reload': (S.synth_magnum_reload, None, None),
          'blaster': (S.synth_blaster, S.BLASTER_DUR, None),
          'blaster reload': (S.synth_blaster_reload, None, None),
          'flintlock': (S.synth_flintlock, S.RECORDED_DUR, None),
          'flintlock reload': (S.synth_flintlock_reload, None, None),
          'revolver': (S.synth_revolver, S.RECORDED_DUR, None),
          'revolver reload': (S.synth_revolver_reload, None, None),
          'lasersword swing': (S.synth_lasersword_swing, None, None),
          'lasersword hit': (S.synth_lasersword_hit, None, None),
          'lasersword swap': (S.synth_lasersword_swap, None, None),
          'lasersword impact': (S.synth_lasersword_impact, None, None)}


def gun_media(bank, gun, slot='shot'):
    """-> [(stock media id, new media id, layer, variant, wem bytes)] of one gun's own samples for `slot`, in the order
    of SLOTS[slot]['layers']: one PCM sample for each sample of the stock SFX_01 branch, with its channel count and
    sample rate. For the first gun's shot this is K.bolter_media: the samples the legacy build puts on SFX_01.
    A synthesiser is called as synth(layer, variant, channels, sample_rate) and returns int16 (n, channels)."""
    synth = SYNTHS[{s: name for s, _, name in own_slots(gun)}[slot]][0]
    if slot == 'shot' and synth is K.synth_bolter and gun['slot'] == 0: return K.bolter_media(bank)
    bk = K.bnk_parse(bank); idx = {i: (o, n) for i, o, n in bk['didx']}; do = bk['data'][0]; out = []
    layers = SLOTS[slot]['layers']
    for layer, ids in layers:
        for v, sid in enumerate(ids):
            o, n = idx[sid]; tag, chn, sr, _ = K.bnk_wem_info(bank[do + o:do + o + n])
            assert tag == 0xFFFF and sr == 48000, 'stock sample is not 48 kHz Wwise Vorbis'
            out.append((sid, media_base(gun, slot) + len(out), layer, v, K.pcm_wem(synth(layer, v, chn, sr), sr)))
    assert len(out) == sum(len(ids) for _, ids in layers) and (slot != 'shot' or len(out) == N_MEDIA) and len(out) < GUN_STRIDE
    return out


def shot_mix(media, variant=0, sr=48000):
    """one shot as the game schedules its layers (K.BOLTER_DELAY, K.BOLTER_GAIN_DB), mono, float, full scale = 1.0.
    The game's bus levels and limiter are not modelled: this is for measuring and for listening on a desk."""
    import numpy as np
    layers = {}
    for sid, nid, layer, v, w in media:
        tag, chn, _, ck = K.bnk_wem_info(w); o, n = ck[b'data']
        layers[(layer, v)] = np.frombuffer(w[o:o + n], '<i2').reshape(-1, chn).astype(float).mean(axis=1) / 32768.0
    end = max(K.BOLTER_DELAY[l] + len(x) / sr for (l, v), x in layers.items()); mix = np.zeros(int(end * sr) + 1)
    for layer in K.BOLTER_DELAY:
        x = layers[(layer, 0 if layer == 'trigger' else variant)]; q = int(K.BOLTER_DELAY[layer] * sr)
        mix[q:q + len(x)] += x * 10 ** (K.BOLTER_GAIN_DB[layer] / 20)
    return mix


def write_shot_wavs(bank, gun, folder):
    """plain .wav files of one gun's shot, to listen to on a desk: NAME_shot.wav (five single shots, one per take,
    then a burst of eight) and NAME_LAYER_N.wav for every sample. Our own synthesis; nothing of the game's."""
    import wave, numpy as np
    os.makedirs(folder, exist_ok=True); media = gun_media(bank, gun); name = gun['name'].lower(); sr = 48000
    for sid, nid, layer, v, w in media:
        tag, chn, _, ck = K.bnk_wem_info(w); o, n = ck[b'data']
        with wave.open(os.path.join(folder, '%s_%s_%d.wav' % (name, layer, v)), 'wb') as wf:
            wf.setnchannels(chn); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(w[o:o + n])
    shots = [(v, 0.6 * v) for v in range(5)] + [((3 * i + 1) % 5, 3.4 + 0.16 * i) for i in range(8)]
    out = np.zeros(int((shots[-1][1] + 0.6) * sr))
    for v, at in shots:
        x = shot_mix(media, v); q = int(at * sr); out[q:q + len(x)] += x
    scale = min(1.0, 0.98 / np.abs(out).max())               # the layers sum above full scale; the game's bus brings them down
    with wave.open(os.path.join(folder, name + '_shot.wav'), 'wb') as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(np.round(out * scale * 32767).astype('<i2').tobytes())
    return os.path.join(folder, name + '_shot.wav')


STATE = 1                                          # HIRC CAkState: a custom state's property set, owned by one node


def _branch(bank, bk, root):
    """-> (the HIRC keys of the branch under `root`, in file order, ending with the root; place of the last in the
    order). The branch is its nodes and the custom State items they name (the reload's SFX_01 branch has three:
    volume offsets for GameState and WeaponMixState; the shot's has none). It has to be one contiguous block of the
    HIRC that ends in its root, as Wwise writes it."""
    nodes = [k for k in bk['order'] if k[0] in (K.SOUND, K.RANSEQ, K.SWITCH, K.MIXER, K.BLEND) and K.bnk_under(bank, bk, k[1], root)]
    named = b''.join(bank[bk['items'][k][1]:sum(bk['items'][k][1:])] for k in nodes)
    keep = set(nodes) | {k for k in bk['order'] if k[0] == STATE and struct.pack('<I', k[1]) in named}
    sub = [k for k in bk['order'] if k in keep]
    pos = {k: n for n, k in enumerate(bk['order'])}; at = [pos[k] for k in sub]
    assert at == list(range(at[0], at[0] + len(sub))) and sub[-1][1] == root, 'branch is not one block ending in its root'
    return sub, at[-1]


def _switch_parts(bank, bk, sid=None, group=SWITCH_GROUP):
    """a switch container on a state group (default: the pistol shot switch on PlayerWeaponSoundSet), cut where it
    grows -> dict(at = offset of numChildren inside the bank, kids, default = its default state, states = [(state id,
    [nodes])] in file order, params = node ids of the per-child parameter list, tail_at = offset of that list's count
    inside the bank)."""
    sid = K.PISTOL_SWITCH if sid is None else sid
    _, p, sz = bk['items'][(K.SWITCH, sid)]; body = bank[p:p + sz]
    mark = struct.pack('<BI', 1, group); q = body.find(mark); assert q > 0 and body.count(mark) == 1, ('switch layout', sid, group)
    r = q + 5 + 4 + 1; n = U('<I', body, r)[0]; kids = [U('<I', body, r + 4 + 4 * i)[0] for i in range(n)]
    s = r + 4 + 4 * n; g = U('<I', body, s)[0]; s += 4; states = []
    for _ in range(g):
        sid_, c = U('<II', body, s); states.append((sid_, [U('<I', body, s + 8 + 4 * i)[0] for i in range(c)])); s += 8 + 4 * c
    m = U('<I', body, s)[0]; assert s + 4 + 14 * m == sz, ('switch container layout', sid)
    assert len({x for x, _ in states}) == len(states)
    return dict(at=p + r, kids=kids, default=U('<I', body, q + 5)[0], states=states,
                params=[U('<I', body, s + 4 + 14 * i)[0] for i in range(m)], tail_at=p + s)


def _switch_children(bank, bk):
    """-> (offset of numChildren inside the bank, child ids, {state: [nodes]}) of the pistol switch container."""
    sw = _switch_parts(bank, bk)
    return sw['at'], sw['kids'], dict(sw['states'])


def _pack_states(states):
    return struct.pack('<I', len(states)) + b''.join(struct.pack('<II', sid, len(nodes)) + b''.join(struct.pack('<I', x) for x in nodes)
                                                    for sid, nodes in states)


def _switch_item(b, bk, sid, parts, add_kids, states, add_params):
    """-> the whole HIRC item (type, size, id, body) of switch `sid` with `add_kids` in its child list (kept sorted),
    `states` as its state list and one parameter entry more for each (new node, node whose entry it copies) of
    `add_params`. Everything before the child list stays byte for byte."""
    _, sp, ssz = bk['items'][(K.SWITCH, sid)]; nk = sorted(parts['kids'] + list(add_kids)); assert len(set(nk)) == len(nk)
    was = _pack_states(parts['states']); assert b[parts['tail_at'] - len(was):parts['tail_at']] == was
    m = len(parts['params']); tail = b[parts['tail_at'] + 4:sp + ssz]; assert len(tail) == 14 * m
    entry = {parts['params'][k]: tail[14 * k:14 * k + 14] for k in range(m)}
    extra = b''.join(struct.pack('<I', new) + entry[like][4:] for new, like in add_params)
    body = (b[sp - 4:parts['at']] + struct.pack('<I', len(nk)) + b''.join(struct.pack('<I', x) for x in nk) + _pack_states(states)
            + struct.pack('<I', m + len(add_params)) + tail + extra)
    return b[sp - 9:sp - 8] + struct.pack('<I', len(body)) + body


def _event_plays(bank, bk, event_id):
    """-> the targets of the Play actions of an event (CAkEvent v140: u8 count, action ids; CAkAction: u16 type, u32
    target)."""
    _, p, sz = bk['items'][(EVENT, event_id)]; n = bank[p]; assert sz == 1 + 4 * n, ('event layout', event_id)
    out = []
    for k in range(n):
        _, ap, _ = bk['items'][(ACTION, U('<I', bank, p + 1 + 4 * k)[0])]; at, target = U('<HI', bank, ap)
        if at == ACTION_PLAY: out.append(target)
    return out


def sound_set_switches(bank, bk):
    """Proves from the bank which switches on PlayerWeaponSoundSet a gun of type Pistol reaches, and that the others
    belong to other gun types. -> dict(shot = the shot switch, pistol = PISTOL_SOUND_SWITCHES (the five under the
    PlayerWeaponType switches), other = the remaining switch ids, by_type = those a PlayerWeaponType switch picks for
    another type, shots = those other guns' shot events play).
      * exactly N_SOUND_SET_SWITCHES switch containers carry the group;
      * each pinned pistol switch is what its PlayerWeaponType switch picks for Pistol, and nothing else is; that
        switch is played by the pinned event, whose id is the FNV-1 hash of its name;
      * both pistol shot events play the shot switch and nothing else;
      * every other switch of the group is picked by a PlayerWeaponType switch for another type, or played by one
        of OTHER_SHOT_SWITCHES' events (ids checked against their names): no two of these sets meet."""
    def on(group):
        mark = struct.pack('<BI', 1, group)
        return [i for t, i in bk['order'] if t == K.SWITCH and mark in bank[bk['items'][(t, i)][1]:sum(bk['items'][(t, i)][1:])]]
    group = on(SWITCH_GROUP); assert len(group) == N_SOUND_SET_SWITCHES == len(set(group)), ('switches on PlayerWeaponSoundSet', len(group))
    for i in group: _switch_parts(bank, bk, i)                              # each one parses
    types = {i: _switch_parts(bank, bk, i, WEAPON_TYPE_GROUP) for i in on(WEAPON_TYPE_GROUP)}
    for_pistol, by_type = set(), set()
    for parts in types.values():
        for state, nodes in parts['states']:
            (for_pistol if state == WEAPON_TYPE_PISTOL else by_type).update(x for x in nodes if x in group)
    pinned = [e['switch'] for e in PISTOL_SOUND_SWITCHES]
    assert for_pistol == set(pinned) and len(pinned) == len(set(pinned)), ('pistol switches', sorted(for_pistol), pinned)
    for e in PISTOL_SOUND_SWITCHES:
        assert fnv1(e['event']) == e['event_id'] and e['type_switch'] in _event_plays(bank, bk, e['event_id']), e
        assert dict(types[e['type_switch']]['states'])[WEAPON_TYPE_PISTOL] == [e['switch']], e
    assert not for_pistol & by_type, 'a switch a pistol reaches is also picked for another gun type'
    for ev in K.PISTOL_EVENTS: assert _event_plays(bank, bk, ev) == [K.PISTOL_SWITCH], 'pistol shot event'
    shots = set()
    for e in OTHER_SHOT_SWITCHES:
        assert fnv1(e['event']) == e['event_id'] and set(e['switches']) <= set(_event_plays(bank, bk, e['event_id'])), e
        shots |= set(e['switches'])
    sets = [{K.PISTOL_SWITCH}, for_pistol, by_type, shots]
    assert sum(len(x) for x in sets) == len(group) and set().union(*sets) == set(group), 'the switches of PlayerWeaponSoundSet are not accounted for'
    return dict(shot=K.PISTOL_SWITCH, pistol=list(PISTOL_SOUND_SWITCHES), other=sorted(by_type | shots), by_type=sorted(by_type),
                shots=sorted(shots), group=group)


def _plan(bank, bk, guns, cls):
    """-> what the guns change in the bank: dict(switch id -> dict(parts, states (new), add_kids, add_params)),
    [(gun, slot, root, branch keys)] of every own branch, in gun order."""
    plan, branches = {}, []

    def sw(sid):
        if sid not in plan:
            parts = _switch_parts(bank, bk, sid); plan[sid] = dict(parts=parts, states=dict(parts['states']), add_kids=[], add_params=[])
        return plan[sid]
    for gun in guns:
        state = gun['sound']['state_id']; mine = own_slots(gun)
        assert gun['sound']['state'] in PISTOL_STATES and state == fnv1(gun['sound']['state']), \
            ('a kit pistol defaults to one of %s' % ', '.join(PISTOL_STATES), gun['name'], gun['sound']['state'])
        for slot, root, _ in mine:
            spec = SLOTS[slot]; s = sw(spec['switch']); st = s['states']; parts = s['parts']
            assert state in st and st[K.SFX01_STATE] == [spec['root']] and spec['root'] in parts['kids'], (gun['name'], slot)
            assert root not in parts['kids'] and K.bnk_node(bk, root) is None, (gun['name'], slot, root)
            if slot == 'shot' and root in parts['params']:     # an id the switch reserves (its state may name it already)
                assert st[state] in ([root], []), (gun['name'], root)
            else:                               # the kit's own id: a parameter entry like SFX_01's node's
                assert root not in parts['params'] and (slot != 'shot' or st[state] == []), (gun['name'], slot, root, st[state])
                s['add_params'].append((root, spec['root']))
            st[state] = [root]; s['add_kids'].append(root)
            branches.append((gun, slot, root, _branch(bank, bk, spec['root'])[0]))
        brought = {SLOTS[slot]['switch'] for slot, _, _ in mine}
        for e in cls['pistol']:                 # everything else: what the default pistol (SFX_01) plays there
            if e['switch'] in brought: continue
            s = sw(e['switch']); assert state in s['states'], (gun['name'], e['switch'])
            s['states'][state] = list(s['states'][K.SFX01_STATE])
    for s in plan.values(): s['new_states'] = [(x, s['states'][x]) for x, _ in s['parts']['states']]
    return plan, branches


def bkhd_padding(n_media):
    """zero bytes BKHD takes so that DATA stays 16-byte aligned after `n_media` new DIDX entries (12 bytes each)."""
    return -(12 * n_media) % 16


def add_pistol_sound_sets(bank, guns):
    """bank = the stock Global.bnk; guns = the guns of GUNS to give a sound set, in list order (the pistols among them:
    sound_set_guns; a melee weapon's set is add_melee_sound_sets').
    -> new bank bytes: each gun's own media appended to DIDX/DATA (as K.patch_bank does), each of its own branches
    created right after the SFX_01 branch it copies, its state of every other switch a pistol reaches pointed at what
    SFX_01 plays there. SFX_01..SFX_06 stay stock."""
    import hashlib
    assert hashlib.sha256(bank).hexdigest() == K.BANK_SHA256, 'Global.bnk is not the original of this build'
    guns = sound_set_guns(guns)
    assert guns and [g['slot'] for g in guns] == sorted({g['slot'] for g in guns})
    bk = K.bnk_parse(bank); c = bk['c']; b = bank
    cls = sound_set_switches(b, bk); plan, branches = _plan(b, bk, guns, cls)
    hirc0 = b[c[b'HIRC'][0]:c[b'HIRC'][0] + c[b'HIRC'][1]]
    taken = {i for i, _, _ in bk['didx']} | {i for _, i in bk['order']}
    after = {}; all_media = []; n_items = 0
    for gun, slot, root, sub in branches:
        spec = SLOTS[slot]; media = gun_media(bank, gun, slot)
        if slot == 'shot':                     # a reserved root is named by its parameter entry (and maybe its state), no more
            parts = plan[spec['switch']]['parts']; assert len(sub) == N_BRANCH
            assert hirc0.count(struct.pack('<I', root)) == (root in parts['params']) + len(dict(parts['states'])[gun['sound']['state_id']]), \
                'node %d is referenced from somewhere unexpected' % root
        else:
            assert hirc0.find(struct.pack('<I', root)) < 0 and len(sub) < GUN_STRIDE, 'node %d is referenced from somewhere' % root
        idmap = {spec['root']: root}
        for t, i in sub[:-1]: idmap[i] = node_base(gun, slot) + len(idmap) - (1 if slot == 'shot' else 0)
        assert all(hirc0.find(struct.pack('<I', v)) < 0 for v in idmap.values() if v != root), 'new node id already in HIRC'
        new_of = {sid: (nid, w) for sid, nid, _, _, w in media}; assert len(new_of) == len(media)
        fresh = {nid for nid, _ in new_of.values()} | set(idmap.values())
        assert not fresh & taken and max(nid for nid, _ in new_of.values()) < 1 << 30, 'new media or node id in use'; taken |= fresh
        pat = {struct.pack('<I', o): struct.pack('<I', n) for o, n in idmap.items()}; used = set(); clones = b''
        for t, i in sub:
            _, p, sz = bk['items'][(t, i)]; body = bytearray(b[p:p + sz]); q = 0
            while q + 4 <= len(body):                              # ids at any byte offset (the layouts are packed)
                w = bytes(body[q:q + 4])
                if w in pat: body[q:q + 4] = pat[w]; q += 4
                else: q += 1
            if t == K.SOUND:
                codec, stream, srcid, msz, bits, _ = K.bnk_sound(b, bk, i)
                assert codec == K.CODEC_VORBIS and stream == 0 and srcid in new_of
                nid, w = new_of[srcid]; struct.pack_into('<IBII', body, 0, K.CODEC_PCM, 0, nid, len(w)); used.add(srcid)
            clones += struct.pack('<BII', t, sz + 4, idmap[i]) + bytes(body)
        assert used == set(new_of); all_media += media
        after.setdefault(sub[-1], []).append(clones); n_items += len(sub)
        print('bank: %s of the %s (%s) created as node %d: %d PCM media (ids %d..%d), %d HIRC items cloned from the '
              'SFX_01 branch (new ids %d..%d)' % ('pistol sound set' if slot == 'shot' else 'own %s' % slot, gun['name'], gun['sound']['state'],
                                                  root, len(media), media_base(gun, slot), media_base(gun, slot) + len(media) - 1, len(sub),
                                                  min(v for v in idmap.values() if v != root), max(v for v in idmap.values() if v != root)))
    # the switches: grown by the own branches, and the kit guns' states of the others pointed at SFX_01's nodes
    replaced = {}
    for sid, s in plan.items():
        if s['new_states'] == s['parts']['states'] and not s['add_kids'] and not s['add_params']: continue
        replaced[(K.SWITCH, sid)] = _switch_item(b, bk, sid, s['parts'], s['add_kids'], s['new_states'], s['add_params'])
    ho, hn = c[b'HIRC']; parts = [struct.pack('<I', U('<I', b, ho)[0] + n_items)]
    for k in bk['order']:
        _, p, sz = bk['items'][k]; parts.append(replaced.get(k, b[p - 9:p + sz])); parts.extend(after.get(k, []))
    hirc = b''.join(parts)
    # media: appended exactly as K.patch_bank does, in the order of their ids
    all_media.sort(key=lambda m: m[1])
    align = U('<I', b, c[b'BKHD'][0] + 12)[0] & 0xFFFF; assert align == 16
    # DATA has to stay 16-byte aligned in the file. With a multiple of 4 new media (every build so far) DIDX grows by
    # a multiple of 16 and nothing else moves. Otherwise BKHD takes zero padding at its end, as Wwise pads its own
    # headers (the stock Init.bnk's BKHD carries 8 more zero bytes than Global.bnk's). Unproven in the game.
    bpad = bkhd_padding(len(all_media))
    bo, bn = c[b'BKHD']; do, dn = c[b'DATA']; xo, xn = c[b'DIDX']; new_idx = b''; blob = b''; end = dn
    for sid, nid, layer, v, w in all_media:
        pad = -end % align; blob += b'\0' * pad + w; new_idx += struct.pack('<III', nid, end + pad, len(w)); end += pad + len(w)
    assert ho + hn == len(b) and do + dn + 8 == ho and bo == 8 and bo + bn + 8 == xo, 'chunks are expected as BKHD, DIDX, DATA, HIRC'
    res = (b'BKHD' + struct.pack('<I', bn + bpad) + b[bo:bo + bn] + b'\0' * bpad
           + b'DIDX' + struct.pack('<I', xn + len(new_idx)) + b[xo:xo + xn] + new_idx + b'DATA' + struct.pack('<I', end)
           + b[do:do + dn] + blob + b'HIRC' + struct.pack('<I', len(hirc)) + hirc)
    assert (bpad == 0) == (res[:xo - 4] == b[:xo - 4]) and K.bnk_parse(res)['c'][b'DATA'][0] % 16 == 0
    names = {e['switch']: e['what'] for e in cls['pistol']}
    for sid, s in plan.items():
        if sid in {SLOTS[sl]['switch'] for sl in SLOT_ORDER} and s['add_kids']: continue
        said = ['%s %s -> %s' % (g['sound']['state'], dict(s['parts']['states'])[g['sound']['state_id']], s['states'][g['sound']['state_id']]) for g in guns]
        print('bank: %s switch %d: %s (as SFX_01)%s' % (names.get(sid, '?'), sid, ', '.join(said), '' if (K.SWITCH, sid) in replaced else '; unchanged'))
    print('bank: switch %d has %d children; %d of %d switches on PlayerWeaponSoundSet changed, the %d of other gun types untouched; bank %d -> %d bytes'
          % (K.PISTOL_SWITCH, len(plan[K.PISTOL_SWITCH]['parts']['kids']) + len(plan[K.PISTOL_SWITCH]['add_kids']), len(replaced),
             len(cls['group']), len(cls['other']), len(bank), len(res)))
    return res


def add_pistol_sound_set(bank, media=None):
    """the first gun's set alone (--gun-entry)."""
    return add_pistol_sound_sets(bank, GUNS[:1])


def verify_pistol_sound_sets(old, new, guns):
    """the bank made by add_pistol_sound_sets against the stock one. Proves:
      * BKHD, the stock media and the stock DATA bytes are unchanged; the new media are each gun's own, in id order;
      * every HIRC item of the stock bank is byte-identical except the switches the guns grow or point (each a
        switch on PlayerWeaponSoundSet a pistol reaches), and the HIRC is the stock order with each own branch right
        after the SFX_01 branch it copies;
      * every switch on PlayerWeaponSoundSet a pistol reaches (sound_set_switches) has, for each kit gun's state, the
        gun's own branch where the gun brings one (the shot, always) and else exactly the nodes SFX_01 has there;
        every other state, child and parameter entry is stock; the 30 switches of other gun types are untouched;
      * each own branch equals the SFX_01 branch it copies up to its ids, and its Sounds play that gun's PCM media."""
    import hashlib, numpy as np
    assert hashlib.sha256(old).hexdigest() == K.BANK_SHA256
    guns = sound_set_guns(guns)
    A, B = K.bnk_parse(old), K.bnk_parse(new); ca, cb = A['c'], B['c']
    seg = lambda x, cc, t: x[cc[t][0]:cc[t][0] + cc[t][1]]
    cls = sound_set_switches(old, A); plan, branches = _plan(old, A, guns, cls)
    media_of = {(g['name'], slot): gun_media(old, g, slot) for g, slot, _, _ in branches}
    media = sorted((m for ms in media_of.values() for m in ms), key=lambda m: m[1])
    assert seg(new, cb, b'BKHD') == seg(old, ca, b'BKHD') + b'\0' * bkhd_padding(len(media)), 'BKHD differs beyond its padding'
    na = len(A['didx']); assert B['didx'][:na] == A['didx'] and len(B['didx']) == na + len(media)
    assert new[cb[b'DATA'][0]:cb[b'DATA'][0] + ca[b'DATA'][1]] == seg(old, ca, b'DATA') and cb[b'DATA'][0] % 16 == 0
    ids = [i for i, _, _ in B['didx']]; assert ids == sorted(ids) and len(set(ids)) == len(ids)
    idx = {i: (o, n) for i, o, n in B['didx']}; do, dn = cb[b'DATA']; spans = sorted((o, o + n) for _, o, n in B['didx'])
    assert all(x[1] <= y[0] for x, y in zip(spans, spans[1:])) and spans[-1][1] == dn and all(o % 16 == 0 for o, _ in spans)
    for (sid, nid, layer, v, w), (i, o, n) in zip(media, B['didx'][na:]):
        assert i == nid and new[do + o:do + o + n] == w, 'new media differs'
    # every sample: the format of the stock sample it stands in for, no DC, a silent end; a shot is over within gun_sounds.MAX_SHOT
    oidx = {i: (o, n) for i, o, n in A['didx']}; da = ca[b'DATA'][0]
    for gun, slot, _, _ in branches:
        own = {s: name for s, _, name in own_slots(gun)}; _, dur, peak = SYNTHS[own[slot]]; worst = 0.0; peaks = {}
        for sid, nid, layer, v, w in media_of[(gun['name'], slot)]:
            tag, chn, sr, ck = K.bnk_wem_info(w); so, sn = oidx[sid]; _, chn0, sr0, _ = K.bnk_wem_info(old[da + so:da + so + sn])
            fo, fn = ck[b'fmt ']; po, pn = ck[b'data']
            assert (tag, chn, sr, fn) == (0xFFFE, chn0, sr0, 24) and U('<IHHH', w, fo + 8) == (sr * chn * 2, chn * 2, 16, 6)
            assert pn % (chn * 2) == 0 and po % 16 == 0 and po + pn == len(w)
            x = np.frombuffer(w[po:po + pn], '<i2').astype(float) / 32768.0
            assert abs(x.mean()) < 1e-3 and not x[-chn:].any() and np.abs(x[-48 * chn:]).max() < 0.01, 'DC or a click at the end'
            peaks[layer] = max(peaks.get(layer, 0.0), float(np.abs(x).max()))
            if slot == 'shot':
                assert K.BOLTER_DELAY[layer] + pn / (chn * 2) / sr <= S.MAX_SHOT and (peak is None or abs(np.abs(x).max() - peak[layer]) < 1e-3)
                worst = max(worst, K.BOLTER_DELAY[layer] + pn / (chn * 2) / sr)
        n = len(media_of[(gun['name'], slot)])
        print('  %s: %d PCM16 48 kHz %s samples (media %d..%d) in the formats of the stock samples they stand in for; no DC, '
              'silent ends, peaks %s%s' % (gun['name'], n, slot, media_base(gun, slot), media_base(gun, slot) + n - 1,
                                           ' '.join('%s %.2f' % kv for kv in peaks.items()), ', shot over %.2f s after the trigger' % worst if slot == 'shot' else ''))
    # HIRC: the stock order with each own branch after the SFX_01 branch it copies, and only the planned switches changed
    nsubs = [_branch(new, B, root)[0] for _, _, root, _ in branches]
    after = {}
    for (gun, slot, root, sub), ns in zip(branches, nsubs):
        assert len(ns) == len(sub) and K.bnk_parent(new, B, root) == SLOTS[slot]['switch'], (gun['name'], slot)
        after.setdefault(sub[-1], []).extend(ns)
    want_order = []
    for k in A['order']: want_order.append(k); want_order.extend(after.get(k, []))
    assert B['order'] == want_order, 'HIRC order'
    all_ids = [i for _, i in B['order']]; assert len(set(all_ids)) == len(all_ids), 'HIRC id used twice'
    item = lambda x, P_, k: x[P_['items'][k][1] - 9:P_['items'][k][1] + P_['items'][k][2]]
    planned = {(K.SWITCH, sid) for sid, s in plan.items() if s['new_states'] != s['parts']['states'] or s['add_kids'] or s['add_params']}
    changed = {k for k in A['order'] if item(old, A, k) != item(new, B, k)}
    assert changed == planned, ('stock HIRC items changed beyond the planned switches', sorted(changed ^ planned))
    # every switch on PlayerWeaponSoundSet: the ones a pistol reaches give each kit gun its own branch or SFX_01's nodes
    reach = [cls['shot']] + [e['switch'] for e in cls['pistol']]; said = []
    for sid in cls['group']:
        sa, sb = _switch_parts(old, A, sid), _switch_parts(new, B, sid)
        if sid not in reach:
            assert item(old, A, (K.SWITCH, sid)) == item(new, B, (K.SWITCH, sid)); continue
        st_a, st_b = dict(sa['states']), dict(sb['states'])
        assert [x for x, _ in sb['states']] == [x for x, _ in sa['states']] and sb['default'] == sa['default']
        roots = []
        for g in guns:
            own = {SLOTS[slot]['switch']: root for slot, root, _ in own_slots(g)}
            want = [own[sid]] if sid in own else st_a[K.SFX01_STATE]
            assert st_b[g['sound']['state_id']] == want, ('state of a kit gun', sid, g['name'], st_b[g['sound']['state_id']], want)
            roots += [own[sid]] if sid in own else []
        assert {x: v for x, v in st_b.items() if x not in {g['sound']['state_id'] for g in guns}} == \
               {x: v for x, v in st_a.items() if x not in {g['sound']['state_id'] for g in guns}}, ('a state of a stock gun changed', sid)
        assert sb['kids'] == sorted(sa['kids'] + roots) and all(K.bnk_node(B, k) is not None for k in sb['kids']), ('children', sid)
        extra = [r for r in roots if r not in sa['params']]
        assert sb['params'] == sa['params'] + extra, ('parameter list', sid)
        pa, pb = A['items'][(K.SWITCH, sid)][1], B['items'][(K.SWITCH, sid)][1]
        assert old[pa - 9:pa - 8] == new[pb - 9:pb - 8] and old[pa:sa['at']] == new[pb:sb['at']], 'switch container changed before its child list'
        ea, eb = pa + A['items'][(K.SWITCH, sid)][2], pb + B['items'][(K.SWITCH, sid)][2]
        ta, tb = old[sa['tail_at'] + 4:ea], new[sb['tail_at'] + 4:eb]; assert tb[:len(ta)] == ta, ('parameter entries', sid)
        ent = {sa['params'][k]: ta[14 * k + 4:14 * k + 14] for k in range(len(sa['params']))}
        for k, r in enumerate(extra): assert tb[len(ta) + 14 * k:len(ta) + 14 * k + 14] == struct.pack('<I', r) + ent[st_a[K.SFX01_STATE][0]], sid
    # the own branches: equal to the SFX_01 branch up to ids, playing the gun's own media
    played = {}
    for (gun, slot, root, sub), nsub in zip(branches, nsubs):
        spec = SLOTS[slot]
        idmap = {o[1]: n[1] for o, n in zip(sub, nsub)}; assert all(o[0] == n[0] for o, n in zip(sub, nsub)) and idmap[spec['root']] == root
        base = node_base(gun, slot) + (0 if slot == 'shot' else 1)
        assert sorted(v for v in idmap.values() if v != root) == list(range(base, base + len(sub) - 1)), (gun['name'], slot)
        back = {struct.pack('<I', n): struct.pack('<I', o) for o, n in idmap.items()}
        new_of = {sid: nid for sid, nid, _, _, _ in media_of[(gun['name'], slot)]}
        for (t, oi), (_, ni) in zip(sub, nsub):
            x = bytearray(item(new, B, (t, ni))[9:]); y = bytearray(item(old, A, (t, oi))[9:]); q = 0
            while q + 4 <= len(x):
                w = bytes(x[q:q + 4])
                if w in back: x[q:q + 4] = back[w]; q += 4
                else: q += 1
            if t == K.SOUND:
                c0, s0, src0, m0, b0, _ = K.bnk_sound(old, A, oi); c1, s1, src1, m1, b1, _ = K.bnk_sound(new, B, ni)
                assert (c0, c1, s0, s1, b0) == (K.CODEC_VORBIS, K.CODEC_PCM, 0, 0, b1) and src1 == new_of[src0] and idx[src1][1] == m1
                assert U('<H', new, do + idx[src1][0] + 20)[0] == 0xFFFE
                x[:13] = y[:13]; played[(t, ni)] = src1
            assert x == y, ('cloned HIRC item differs from its source beyond ids', t, oi)
            if t != STATE: assert K.bnk_parent(new, B, ni) == (spec['switch'] if oi == spec['root'] else idmap[K.bnk_parent(old, A, oi)])
    fresh = {nid for _, nid, _, _, _ in media}
    for k in B['order']:                                     # only the cloned Sounds may play the new media, each its own gun's
        if k[0] == K.SOUND:
            src = K.bnk_sound(new, B, k[1])[2]; assert (src in fresh) == (k in played) and (k not in played or played[k] == src)
    shot = [(g, r) for g, s, r, _ in branches if s == 'shot']
    print('bank: stock media, stock DATA bytes and %d stock HIRC items identical; switch %d gained %s; '
          '%d cloned items per set equal the SFX_01 branch up to ids, their 32 Sounds play that set\'s %d PCM media; SFX_01 untouched'
          % (len(A['order']) - len(changed), K.PISTOL_SWITCH, ', '.join('child %d (state %s, %s)' % (r, g['sound']['state'], g['name']) for g, r in shot),
             N_BRANCH, N_MEDIA))
    own_other = [(g, s) for g, s, _, _ in branches if s != 'shot']
    if own_other: print('bank: own branches besides the shot: %s, each equal to the SFX_01 branch it copies up to ids' % ', '.join('%s %s' % (g['name'], s) for g, s in own_other))
    print('bank: all %d switches on PlayerWeaponSoundSet checked: the %d a pistol reaches give %s their own branch or exactly the nodes '
          'SFX_01 has there (%s), every stock state as it was; the %d of other gun types byte-identical'
          % (len(cls['group']), len(reach), ' and '.join('%s (%s)' % (g['sound']['state'], g['name']) for g in guns),
             ', '.join(e['what'] for e in cls['pistol']), len(cls['other'])))


def verify_pistol_sound_set(old, new, media=None):
    """the first gun's set alone (--gun-entry)."""
    verify_pistol_sound_sets(old, new, GUNS[:1])


# ------------------------------------------------------------------ Wwise bank: an own melee sound set (a sword)
# A melee weapon (GunType Brawler) reaches four switches on PlayerWeaponSoundSet: what four PlayerWeaponType switches
# pick for their state Melee (the platform description's wwise.melee_sound_switches, with the evidence): the swing,
# the hit (a layer over the game's own punch impact, which another event plays), the swap (when the weapon comes out)
# and the Deflector modifier's hand impact. They are among the 30 switches of other gun types, which the pistol sets
# never touch. Each names SFX_01 .. SFX_24; SFX_01 .. SFX_15 are the stock melee weapons' sets and SFX_16 .. SFX_24 are
# there and empty. A kit melee weapon on one of MELEE_STATES gets, in each of the four, its own branch: a copy of a
# template branch (the stock sword's, SFX_15, for the swing, hit and swap; SFX_01's for the hand impact, which the
# stock sword has none of) under new ids, its Sounds playing the gun's own PCM media, its root a child of the switch
# with a parameter entry like the template root's (as a pistol's own reload root is), and the gun's state pointing at
# it. Everything else of the bank stays as it is; this runs after the pistol sets (add_sound_sets).
MELEE_SLOTS = {e['slot']: e for e in P.wwise('melee_sound_switches')}
MELEE_ORDER = ('swing', 'hit', 'swap', 'impact')
assert tuple(MELEE_SLOTS) == MELEE_ORDER
WEAPON_TYPE_MELEE = P.wwise('weapon_type_melee')
MELEE_NODE_BASE = NEW_NODE_BASE + SLOT_STRIDE * (len(SLOT_ORDER) + 1)       # past the pistol slots and the kit's own shot roots
MELEE_MEDIA_BASE = K.NEW_MEDIA_BASE + SLOT_STRIDE * len(SLOT_ORDER)         # past the pistol slots' media


def melee_node_base(gun, slot):
    """the root id of a gun's own branch of melee `slot`; the branch's other items follow it."""
    return MELEE_NODE_BASE + SLOT_STRIDE * MELEE_ORDER.index(slot) + GUN_STRIDE * gun['slot']


def melee_media_base(gun, slot):
    return MELEE_MEDIA_BASE + SLOT_STRIDE * MELEE_ORDER.index(slot) + GUN_STRIDE * gun['slot']


def _layers_of(bank, bk, root):
    """-> [[media ids]] of a branch's Sounds, grouped by the container that plays them, in branch order."""
    by = {}
    for t, i in _branch(bank, bk, root)[0]:
        if t == K.SOUND: by.setdefault(K.bnk_parent(bank, bk, i), []).append(K.bnk_sound(bank, bk, i)[2])
    return list(by.values())


PROP_VOLUME, PROP_PITCH, PROP_MAKEUP = 0, 2, 6            # Volume (dB), Pitch (cents), MakeUpGain (dB) of a property bundle


def node_props(bank, bk, t, iid):
    """-> ({property id: value}, {property id: (min, max)}) of a Sound, RanSeq or Blend item: its NodeBaseParams
    (bank v140: fx override and count (no fx in these), metadata override and count, attachment override, bus id,
    parent id, bit vector, then the property bundle and the randomised one). A Sound's start after its 14-byte source."""
    _, p, sz = bk['items'][(t, iid)]; b = bank[p:p + sz]; q = 14 if t == K.SOUND else 0
    assert b[q + 1] == 0 and b[q + 3] == 0, ('node with effects or metadata', iid)
    q += 4; q += 1; q += 4
    assert U('<I', b, q)[0] == (K.bnk_parent(bank, bk, iid) or 0), ('node layout', iid)
    q += 5; n = b[q]; ids = list(b[q + 1:q + 1 + n]); vals = [U('<f', b, q + 1 + n + 4 * i)[0] for i in range(n)]; q += 1 + n + 4 * n
    m = b[q]; rids = list(b[q + 1:q + 1 + m]); rng = [U('<ff', b, q + 1 + m + 8 * i) for i in range(m)]
    return dict(zip(ids, vals)), dict(zip(rids, rng))


def melee_layer_pitch(bank, bk, slot):
    """-> {layer: (cents, (random min, random max), dB)}: the pitch the game plays a melee template's layer at, the sum
    of the Pitch of its Sound and every container up to the switch, the random range on the way, and the sum of their
    Volume and MakeUpGain."""
    e = MELEE_SLOTS[slot]; sounds = {K.bnk_sound(bank, bk, i)[2]: i for t, i in _branch(bank, bk, e['template_root'])[0] if t == K.SOUND}
    out = {}
    for layer, ids in e['layers']:
        got = set()
        for sid in ids:
            node, t, cents, lo, hi, db = sounds[sid], K.SOUND, 0.0, 0.0, 0.0, 0.0
            while node != e['switch']:
                pr, rg = node_props(bank, bk, t, node); cents += pr.get(PROP_PITCH, 0.0); db += pr.get(PROP_VOLUME, 0.0) + pr.get(PROP_MAKEUP, 0.0)
                a, b_ = rg.get(PROP_PITCH, (0.0, 0.0)); lo += a; hi += b_
                node = K.bnk_parent(bank, bk, node); t = [k for k in (K.RANSEQ, K.BLEND, K.SWITCH) if (k, node) in bk['items']][0]
            got.add((round(cents, 3), (round(lo, 3), round(hi, 3)), round(db, 3)))
        assert len(got) == 1, ('the samples of a layer play at different pitches', slot, layer, got)
        out[layer] = got.pop()
    return out


def melee_switches(bank, bk):
    """Proves from the bank what MELEE_SLOTS pins: each switch is what its PlayerWeaponType switch picks for Melee and
    nothing else picks it, that type switch is played by the pinned event (its id the hash of its name), the switch is
    on PlayerWeaponSoundSet and belongs to another gun type than Pistol, the template state names the template root,
    and the template branch's samples are the pinned layers, in order. -> {slot: the switch's parts}"""
    cls = sound_set_switches(bank, bk); out = {}
    assert WEAPON_TYPE_MELEE == fnv1('Melee')
    for slot in MELEE_ORDER:
        e = MELEE_SLOTS[slot]
        assert fnv1(e['event']) == e['event_id'] and e['type_switch'] in _event_plays(bank, bk, e['event_id']), e['what']
        ts = _switch_parts(bank, bk, e['type_switch'], WEAPON_TYPE_GROUP)
        assert dict(ts['states'])[WEAPON_TYPE_MELEE] == [e['switch']] and sum(e['switch'] in n for _, n in ts['states']) == 1, e['what']
        assert e['switch'] in cls['by_type'], ('a melee switch is not one of another gun type\'s', e['what'])
        parts = _switch_parts(bank, bk, e['switch']); st = dict(parts['states'])
        assert st[fnv1(e['template_state'])] == [e['template_root']] and e['template_root'] in parts['kids'] and e['template_root'] in parts['params']
        got = _layers_of(bank, bk, e['template_root'])          # the swap's two samples are both children of its blend
        assert sum(got, []) == sum((ids for _, ids in e['layers']), []) and all(any(set(ids) <= set(g) for g in got) for _, ids in e['layers']), ('template layers', e['what'])
        assert all(st[fnv1(x)] == [] for x in MELEE_STATES), ('a state of MELEE_STATES is in use', e['what'])
        out[slot] = parts
    return out


def _melee_plan(bank, bk, guns):
    """-> what the melee guns change: dict(switch id -> dict(parts, states, add_kids, add_params, new_states)),
    [(gun, slot, root, template branch keys)] in gun order, then MELEE_ORDER."""
    sw = melee_switches(bank, bk); plan, branches = {}, []
    for gun in guns:
        st = gun['sound']['state']; state = gun['sound']['state_id']; synths = gun['sound']['melee']
        assert st in MELEE_STATES and state == fnv1(st) and set(synths) == set(MELEE_ORDER), (gun['name'], st, sorted(synths))
        for slot in MELEE_ORDER:
            e = MELEE_SLOTS[slot]; parts = sw[slot]
            s = plan.setdefault(e['switch'], dict(parts=parts, states=dict(parts['states']), add_kids=[], add_params=[]))
            root = melee_node_base(gun, slot)
            assert s['states'][state] == [] and root not in parts['kids'] and root not in parts['params'] and K.bnk_node(bk, root) is None, (gun['name'], slot)
            s['states'][state] = [root]; s['add_kids'].append(root); s['add_params'].append((root, e['template_root']))
            branches.append((gun, slot, root, _branch(bank, bk, e['template_root'])[0]))
    for s in plan.values(): s['new_states'] = [(x, s['states'][x]) for x, _ in s['parts']['states']]
    return plan, branches


def melee_media(bank, gun, slot):
    """-> [(template media id, new media id, layer, variant, wem bytes)]: one PCM sample of the gun's own for each
    sample of the template branch, with its channel count and sample rate, from the gun's synthesiser for the slot."""
    synth = SYNTHS[gun['sound']['melee'][slot]][0]
    bk = K.bnk_parse(bank); idx = {i: (o, n) for i, o, n in bk['didx']}; do = bk['data'][0]; out = []
    for layer, ids in MELEE_SLOTS[slot]['layers']:
        for v, sid in enumerate(ids):
            o, n = idx[sid]; tag, chn, sr, _ = K.bnk_wem_info(bank[do + o:do + o + n]); assert tag == 0xFFFF, 'template sample is not Wwise Vorbis'
            out.append((sid, melee_media_base(gun, slot) + len(out), layer, v, K.pcm_wem(synth(layer, v, chn, sr), sr)))
    assert len(out) < GUN_STRIDE
    return out


def add_melee_sound_sets(bank, guns):
    """bank = a Global.bnk (the stock one or the one add_pistol_sound_sets made); guns = the melee guns to give a set.
    -> new bank bytes: each gun's media appended to DIDX/DATA, its four branches created right after the templates
    they copy, the four switches grown by them."""
    guns = melee_sound_guns(guns); assert guns and [g['slot'] for g in guns] == sorted({g['slot'] for g in guns})
    bk = K.bnk_parse(bank); c = bk['c']; b = bank
    plan, branches = _melee_plan(b, bk, guns)
    hirc0 = b[c[b'HIRC'][0]:c[b'HIRC'][0] + c[b'HIRC'][1]]
    taken = {i for i, _, _ in bk['didx']} | {i for _, i in bk['order']}
    after = {}; all_media = []; n_items = 0
    for gun, slot, root, sub in branches:
        e = MELEE_SLOTS[slot]; media = melee_media(bank, gun, slot)
        assert hirc0.find(struct.pack('<I', root)) < 0 and len(sub) < GUN_STRIDE, 'node %d is referenced from somewhere' % root
        idmap = {e['template_root']: root}
        for t, i in sub[:-1]: idmap[i] = melee_node_base(gun, slot) + len(idmap)
        assert all(hirc0.find(struct.pack('<I', v)) < 0 for v in idmap.values()), 'new node id already in HIRC'
        new_of = {sid: (nid, w) for sid, nid, _, _, w in media}; assert len(new_of) == len(media)
        fresh = {nid for nid, _ in new_of.values()} | set(idmap.values())
        assert not fresh & taken and max(nid for nid, _ in new_of.values()) < 1 << 30, 'new media or node id in use'; taken |= fresh
        pat = {struct.pack('<I', o): struct.pack('<I', n) for o, n in idmap.items()}; used = set(); clones = b''
        for t, i in sub:
            _, p, sz = bk['items'][(t, i)]; body = bytearray(b[p:p + sz]); q = 0
            while q + 4 <= len(body):                              # ids at any byte offset (the layouts are packed)
                w = bytes(body[q:q + 4])
                if w in pat: body[q:q + 4] = pat[w]; q += 4
                else: q += 1
            if t == K.SOUND:
                codec, stream, srcid, msz, bits, _ = K.bnk_sound(b, bk, i)
                assert codec == K.CODEC_VORBIS and stream == 0 and srcid in new_of
                nid, w = new_of[srcid]; struct.pack_into('<IBII', body, 0, K.CODEC_PCM, 0, nid, len(w)); used.add(srcid)
            clones += struct.pack('<BII', t, sz + 4, idmap[i]) + bytes(body)
        assert used == set(new_of); all_media += media
        after.setdefault(sub[-1], []).append(clones); n_items += len(sub)
        print('bank: own melee %s of the %s (%s) created as node %d: %d PCM media (ids %d..%d), %d HIRC items cloned from the %s branch %d'
              % (slot, gun['name'], gun['sound']['state'], root, len(media), melee_media_base(gun, slot), melee_media_base(gun, slot) + len(media) - 1,
                 len(sub), e['template_state'], e['template_root']))
    replaced = {(K.SWITCH, sid): _switch_item(b, bk, sid, s['parts'], s['add_kids'], s['new_states'], s['add_params']) for sid, s in plan.items()}
    ho, hn = c[b'HIRC']; parts = [struct.pack('<I', U('<I', b, ho)[0] + n_items)]
    for k in bk['order']:
        _, p, sz = bk['items'][k]; parts.append(replaced.get(k, b[p - 9:p + sz])); parts.extend(after.get(k, []))
    hirc = b''.join(parts)
    all_media.sort(key=lambda m: m[1])
    align = U('<I', b, c[b'BKHD'][0] + 12)[0] & 0xFFFF; assert align == 16
    bpad = bkhd_padding(len(all_media))
    bo, bn = c[b'BKHD']; do, dn = c[b'DATA']; xo, xn = c[b'DIDX']; new_idx = b''; blob = b''; end = dn
    for sid, nid, layer, v, w in all_media:
        pad = -end % align; blob += b'\0' * pad + w; new_idx += struct.pack('<III', nid, end + pad, len(w)); end += pad + len(w)
    assert ho + hn == len(b) and do + dn + 8 == ho and bo == 8 and bo + bn + 8 == xo and do % 16 == 0, 'chunks are expected as BKHD, DIDX, DATA, HIRC'
    res = (b'BKHD' + struct.pack('<I', bn + bpad) + b[bo:bo + bn] + b'\0' * bpad
           + b'DIDX' + struct.pack('<I', xn + len(new_idx)) + b[xo:xo + xn] + new_idx + b'DATA' + struct.pack('<I', end)
           + b[do:do + dn] + blob + b'HIRC' + struct.pack('<I', len(hirc)) + hirc)
    assert K.bnk_parse(res)['c'][b'DATA'][0] % 16 == 0
    for slot in MELEE_ORDER:
        e = MELEE_SLOTS[slot]; print('bank: %s switch %d: %s; one parameter entry more each, like the template root\'s'
                                     % (e['what'], e['switch'], ', '.join('%s [] -> [%d] (%s)' % (g['sound']['state'], melee_node_base(g, slot), g['name']) for g in guns)))
    print('bank: %d melee switches grown, every other item as it was; %d more media; bank %d -> %d bytes' % (len(replaced), len(all_media), len(bank), len(res)))
    return res


def verify_melee_sound_sets(old, new, guns):
    """the bank add_melee_sound_sets made against the one it was made from. Proves:
      * BKHD (but for zero padding), every earlier sample and the earlier DATA bytes are unchanged; the new media are
        each gun's own, in id order, in the formats of the template samples they stand in for, with no DC and silent ends;
      * every earlier HIRC item is byte-identical except the four melee switches, and the HIRC is the earlier order
        with each own branch right after the template branch it copies;
      * in each of the four switches only the guns' states changed (from empty to their own branch), the children
        grew by those branches and the parameter list by one entry each, a copy of the template root's;
      * each own branch equals its template up to ids, and its Sounds, and no other, play that gun's media."""
    import numpy as np
    guns = melee_sound_guns(guns)
    A, B = K.bnk_parse(old), K.bnk_parse(new); ca, cb = A['c'], B['c']
    seg = lambda x, cc, t: x[cc[t][0]:cc[t][0] + cc[t][1]]
    plan, branches = _melee_plan(old, A, guns)
    media_of = {(g['name'], slot): melee_media(old, g, slot) for g, slot, _, _ in branches}
    media = sorted((m for ms in media_of.values() for m in ms), key=lambda m: m[1])
    assert seg(new, cb, b'BKHD') == seg(old, ca, b'BKHD') + b'\0' * bkhd_padding(len(media)), 'BKHD differs beyond its padding'
    na = len(A['didx']); assert B['didx'][:na] == A['didx'] and len(B['didx']) == na + len(media)
    assert new[cb[b'DATA'][0]:cb[b'DATA'][0] + ca[b'DATA'][1]] == seg(old, ca, b'DATA') and cb[b'DATA'][0] % 16 == 0
    ids = [i for i, _, _ in B['didx']]; assert ids == sorted(ids) and len(set(ids)) == len(ids)
    idx = {i: (o, n) for i, o, n in B['didx']}; do, dn = cb[b'DATA']; spans = sorted((o, o + n) for _, o, n in B['didx'])
    assert all(x[1] <= y[0] for x, y in zip(spans, spans[1:])) and spans[-1][1] == dn and all(o % 16 == 0 for o, _ in spans)
    for (sid, nid, layer, v, w), (i, o, n) in zip(media, B['didx'][na:]):
        assert i == nid and new[do + o:do + o + n] == w, 'new media differs'
    oidx = {i: (o, n) for i, o, n in A['didx']}; da = ca[b'DATA'][0]
    for gun, slot, _, _ in branches:
        peaks, longest = {}, 0.0
        for sid, nid, layer, v, w in media_of[(gun['name'], slot)]:
            tag, chn, sr, ck = K.bnk_wem_info(w); so, sn = oidx[sid]; _, chn0, sr0, _ = K.bnk_wem_info(old[da + so:da + so + sn])
            fo, fn = ck[b'fmt ']; po, pn = ck[b'data']
            assert (tag, chn, sr, fn) == (0xFFFE, chn0, sr0, 24) and U('<IHHH', w, fo + 8) == (sr * chn * 2, chn * 2, 16, 6)
            assert pn % (chn * 2) == 0 and po % 16 == 0 and po + pn == len(w) and pn // (chn * 2) <= 3 * sr, 'a melee sample is over 3 s'
            x = np.frombuffer(w[po:po + pn], '<i2').astype(float) / 32768.0
            assert abs(x.mean()) < 1e-3 and not x[-chn:].any() and np.abs(x[-48 * chn:]).max() < 0.01, 'DC or a click at the end'
            peaks[layer] = max(peaks.get(layer, 0.0), float(np.abs(x).max())); longest = max(longest, pn / (chn * 2) / sr)
        print('  %s: %d PCM16 melee %s samples (media %d..%d) in the formats of the template samples; no DC, silent ends, peaks %s, at most %.2f s'
              % (gun['name'], len(media_of[(gun['name'], slot)]), slot, melee_media_base(gun, slot), melee_media_base(gun, slot) + len(media_of[(gun['name'], slot)]) - 1,
                 ' '.join('%s %.2f' % kv for kv in peaks.items()), longest))
    nsubs = [_branch(new, B, root)[0] for _, _, root, _ in branches]; after = {}
    for (gun, slot, root, sub), ns in zip(branches, nsubs):
        assert len(ns) == len(sub) and K.bnk_parent(new, B, root) == MELEE_SLOTS[slot]['switch'], (gun['name'], slot)
        after.setdefault(sub[-1], []).extend(ns)
    want_order = []
    for k in A['order']: want_order.append(k); want_order.extend(after.get(k, []))
    assert B['order'] == want_order, 'HIRC order'
    all_ids = [i for _, i in B['order']]; assert len(set(all_ids)) == len(all_ids), 'HIRC id used twice'
    item = lambda x, P_, k: x[P_['items'][k][1] - 9:P_['items'][k][1] + P_['items'][k][2]]
    changed = {k for k in A['order'] if item(old, A, k) != item(new, B, k)}
    assert changed == {(K.SWITCH, sid) for sid in plan}, ('earlier HIRC items changed beyond the melee switches', sorted(changed))
    mine = {g['sound']['state_id'] for g in guns}
    for sid, s in plan.items():
        sa, sb = s['parts'], _switch_parts(new, B, sid); st_a, st_b = dict(sa['states']), dict(sb['states'])
        roots = [r for r in s['add_kids']]
        assert [x for x, _ in sb['states']] == [x for x, _ in sa['states']] and sb['default'] == sa['default']
        assert {x: v for x, v in st_b.items() if x not in mine} == {x: v for x, v in st_a.items() if x not in mine}, ('a stock state changed', sid)
        for g in guns:
            slot = [sl for sl in MELEE_ORDER if MELEE_SLOTS[sl]['switch'] == sid][0]
            assert st_a[g['sound']['state_id']] == [] and st_b[g['sound']['state_id']] == [melee_node_base(g, slot)]
        assert sb['kids'] == sorted(sa['kids'] + roots) and sb['params'] == sa['params'] + roots, ('children or parameters', sid)
        pa, pb = A['items'][(K.SWITCH, sid)][1], B['items'][(K.SWITCH, sid)][1]
        assert old[pa - 9:pa - 8] == new[pb - 9:pb - 8] and old[pa:sa['at']] == new[pb:sb['at']], 'switch container changed before its child list'
        ea, eb = pa + A['items'][(K.SWITCH, sid)][2], pb + B['items'][(K.SWITCH, sid)][2]
        ta, tb = old[sa['tail_at'] + 4:ea], new[sb['tail_at'] + 4:eb]; assert tb[:len(ta)] == ta and len(tb) == len(ta) + 14 * len(roots)
        ent = {sa['params'][k]: ta[14 * k + 4:14 * k + 14] for k in range(len(sa['params']))}
        for k, (r, like) in enumerate(s['add_params']): assert tb[len(ta) + 14 * k:len(ta) + 14 * k + 14] == struct.pack('<I', r) + ent[like], sid
    played = {}
    for (gun, slot, root, sub), nsub in zip(branches, nsubs):
        e = MELEE_SLOTS[slot]; idmap = {o[1]: n[1] for o, n in zip(sub, nsub)}
        assert all(o[0] == n[0] for o, n in zip(sub, nsub)) and idmap[e['template_root']] == root
        base = melee_node_base(gun, slot)
        assert sorted(idmap.values()) == list(range(base, base + len(sub))), (gun['name'], slot)
        back = {struct.pack('<I', n): struct.pack('<I', o) for o, n in idmap.items()}
        new_of = {sid: nid for sid, nid, _, _, _ in media_of[(gun['name'], slot)]}
        for (t, oi), (_, ni) in zip(sub, nsub):
            x = bytearray(item(new, B, (t, ni))[9:]); y = bytearray(item(old, A, (t, oi))[9:]); q = 0
            while q + 4 <= len(x):
                w = bytes(x[q:q + 4])
                if w in back: x[q:q + 4] = back[w]; q += 4
                else: q += 1
            if t == K.SOUND:
                c0, s0, src0, m0, b0, _ = K.bnk_sound(old, A, oi); c1, s1, src1, m1, b1, _ = K.bnk_sound(new, B, ni)
                assert (c0, c1, s0, s1, b0) == (K.CODEC_VORBIS, K.CODEC_PCM, 0, 0, b1) and src1 == new_of[src0] and idx[src1][1] == m1
                x[:13] = y[:13]; played[(t, ni)] = src1
            assert x == y, ('cloned HIRC item differs from its template beyond ids', t, oi)
            if t != STATE: assert K.bnk_parent(new, B, ni) == (e['switch'] if oi == e['template_root'] else idmap[K.bnk_parent(old, A, oi)])
    fresh = {nid for _, nid, _, _, _ in media}
    for k in B['order']:
        if k[0] == K.SOUND:
            src = K.bnk_sound(new, B, k[1])[2]; assert (src in fresh) == (k in played) and (k not in played or played[k] == src)
    print('bank: %d earlier HIRC items identical; the 4 melee switches gained %s; each own branch equals its template up to ids and its %d Sounds play '
          'that set\'s %d PCM media; every stock state as it was' % (len(A['order']) - len(changed), ', '.join('%s (%s)' % (g['sound']['state'], g['name']) for g in guns),
                                                                    len(played), len(media)))


def add_sound_sets(bank, guns):
    """bank = the stock Global.bnk; guns = the guns of a build. The pistols' sets (add_pistol_sound_sets), then the
    melee weapons' (add_melee_sound_sets). A build whose guns bring no set leaves the bank stock."""
    pistols, melee = sound_set_guns(guns), melee_sound_guns(guns)
    b = add_pistol_sound_sets(bank, guns) if pistols else bank
    return add_melee_sound_sets(b, guns) if melee else b


def verify_sound_sets(old, new, guns):
    """the bank add_sound_sets made, against the stock one: the pistols' sets on the stock bank, then the melee sets on
    the bank the pistol step makes from it (made again here; its bytes are the same every time)."""
    import hashlib
    assert hashlib.sha256(old).hexdigest() == K.BANK_SHA256
    pistols, melee = sound_set_guns(guns), melee_sound_guns(guns)
    if not melee:
        if pistols: verify_pistol_sound_sets(old, new, guns)
        else: assert new == old, 'no gun brings a sound set, yet the bank changed'
        return
    mid = add_pistol_sound_sets(old, guns) if pistols else old
    if pistols: verify_pistol_sound_sets(old, mid, guns)
    verify_melee_sound_sets(mid, new, guns)


def cmd_banktest(a):
    import zipfile
    with zipfile.ZipFile(a.obb) as z: bank = z.read(K.BANK_NAME)
    for guns in (GUNS[:1], GUNS):
        new = add_sound_sets(bank, guns); verify_sound_sets(bank, new, guns)
    print('BANK TEST OK (nothing written)')


# ------------------------------------------------------------------ desktop test (data.unity3d only, no OBB)
def cmd_test(a):
    import UnityPy
    pm = meshpatch(); t0 = time.time()
    od = os.path.join(a.work, 'orig', 'data.unity3d')
    if not os.path.exists(od): K.extract_data(a.obb, od)
    assert K.sha256(od) == K.DATA_SHA256, 'data.unity3d is not the 1.6.0.2 original'
    env, bf = pm.load(od); sa1 = bf.files[SA1]; before = set(sa1.objects)
    if a.with_kit:
        K.add_hidden_obstacle_set(bf); K.add_flat_materials(bf); K.add_paint_materials(bf)
    mid = set(sa1.objects); top = max(mid)
    for gun in (GUNS if a.all_guns else GUNS[:1]): add_gun_entry(bf, gun=gun, sound=bool(a.sound_state))
    new = sorted(set(sa1.objects) - mid); assert new[0] == top + 1 and new == list(range(new[0], new[-1] + 1))
    nd = os.path.join(a.work, 'new', 'data.unity3d'); os.makedirs(os.path.dirname(nd), exist_ok=True)
    pm.save(bf, nd)
    A = list(UnityPy.load(od).files.values())[0]; B = list(UnityPy.load(nd).files.values())[0]
    changed = set(); added = {}
    for fn, fa in A.files.items():
        fb = B.files[fn]
        if not hasattr(fa, 'objects'):
            assert bytes(fa.bytes) == bytes(fb.bytes), fn + ' differs'; continue
        assert not set(fa.objects) - set(fb.objects)
        for pid, o in fa.objects.items():
            if o.get_raw_data() != fb.objects[pid].get_raw_data(): changed.add((fn, pid))
        added[fn] = set(fb.objects) - set(fa.objects)
    assert not any(v for k, v in added.items() if k != SA1)
    mine, ch = verify_gun_entry(A, B, added[SA1])
    assert mine == set(new) and has_gun_entry(B) and not has_gun_entry(A)
    kit = {(SA1, K.LEVEL_ASSET_DB), (K.LV1, K.SCENE_APPEARANCE)} if a.with_kit else set()
    assert changed == ch | kit, ('stock objects changed', sorted(changed ^ (ch | kit)))
    print('stock objects changed: %s; %d objects added by the gun step (%d..%d)' % (sorted(changed), len(mine), min(mine), max(mine)))
    print('TEST OK  (%.0fs)  %s' % (time.time() - t0, nd))


if __name__ == '__main__':
    scratch = ''
    work = os.path.join(scratch, 'part3', 'work') if os.path.isdir(scratch) else os.path.join(HERE, 'work_gun')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('test'); p.add_argument('obb', nargs='?', default=os.path.join(HOME, 'original', 'main.2105.com.cloudheadgames.pistolwhip.obb'))
    p.add_argument('--work', default=work); p.add_argument('--sound-state', default='SFX_07')
    p.add_argument('--with-kit', action='store_true', help='run the obstacle/material steps first, as the combined build does')
    p.add_argument('--all-guns', action='store_true', help='every gun of GUNS (--gun-case), not the first alone')
    p = sp.add_parser('banktest'); p.add_argument('obb', nargs='?', default=os.path.join(HOME, 'original', 'main.2105.com.cloudheadgames.pistolwhip.obb'))
    a = ap.parse_args(); globals()['cmd_' + a.cmd](a)
