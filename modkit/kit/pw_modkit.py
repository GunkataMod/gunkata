#!/usr/bin/env python3
"""pw_modkit.py - ADDITIVE data mod for Pistol Whip (Quest, 1.6.0.2). Local files only, never touches a device.

Run it through modkit/gunkata_modkit.py (build / verify), which reads the asset packs and calls cmd_build and
cmd_verify here. apply_steps() is the one order everything is added in: base steps, packs, optional gun entry.

What `build` puts into data.unity3d (everything else in the OBB is copied byte for byte):
  1. the boltgun mesh swap, done by pw_meshpatch.cmd_replace itself (mesh 742 in sharedassets1.assets);
  2. obstacle set "Hidden": a 16th entry appended to LevelAssetDB.obstacleSets. Its prefabs are clones of the
     nine "Rocks" prefabs (new pathIDs, same PlayerKiller / DynamicObstacleRise / colliders) with every
     MeshRenderer disabled. level.pw: "obstacleSet": "Hidden";
  3. four flat unlit prop materials (clones of RefMat_Glow / LiveMat_Glow, shader Cloudhead/Universal/HighEnd/Glow)
     appended to SceneAppearanceManager.materials with no animated properties, so they keep their colour.
     Level files name them like any other material: "(DoNotEdit)LiveMat_Flat_Red", ..._Gold, ..._Blue, ..._Bone.
  4. eight SHADED prop paints: clones of RefMat/LiveMat_Props_NoDistortion (shader Cloudhead/Universal/HighEnd/PW_Props,
     keyword CH_ENABLE_EDGES, i.e. a variant a stock material already uses) with a fixed _HueMaster, appended to
     SceneAppearanceManager.materials with no animated properties, so the level palette never reaches them.
     Names: "(DoNotEdit)LiveMat_Paint_Blue", _Red, _Gold, _Bone, _Gunmetal, _Black, _Green, _White.
  5. the asset packs (pw_packs.apply, driven by pack data alone; docs/packs.md): enemy sets as clones of stock enemy
     and ragdoll prefabs with new meshes and fixed-colour materials, appended to EnemyDB and RagdollDB; per set
     projectiles, muzzle flash and deaths; prop materials. The kit's own two packs (modkit/packs/) give the sets
     "Marines" and "Programs". level.pw: "enemySet": "Marines". Their objects get the pathIDs after the ones above.
And into assets/Audio/GeneratedSoundBanks/Android/English(US)/Global.bnk (Wwise 2021.1, bank version 140):
  6. a synthesised layered "bolter" shot (synth_bolter, version 2: crack + blast, swept body thump + rocket kick,
     mechanical clack, short early-reflection tail) for the pistol sound set SFX_01 ("Gun Sound (Default)"):
     16 new PCM media appended to DIDX/DATA and the 32 Sound objects under the SFX_01 branch of
     Play_Pistol_Shoot_P_Left/_Right repointed to them (codec id Vorbis -> PCM). No stock media is overwritten, so
     every other sound set and every other weapon type that shares those samples is untouched.
Nothing that a stock level references is edited: the 15 stock obstacle sets, their prefabs and the 36 stock
LiveMaterial entries keep their bytes and their indices.

Needs UnityPy 1.25 + numpy (the venv used for pw_meshpatch). Layouts below are pinned to build 1.6.0.2: the input
data.unity3d is checked by sha256 and every hand-parsed structure is asserted before it is written.
"""
import sys, os, struct, argparse, hashlib, importlib.util, shutil, zipfile, time

if os.path.dirname(os.path.abspath(__file__)) not in sys.path: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import platforms                                                  # noqa: E402  (the build descriptions, same folder)

U = struct.unpack_from
# Everything that holds for one build of the game comes from its description (platforms/, one module per build): how the data
# is packaged, the names of the serialized files, object ids, hand-parsed offsets, hashes. Nothing below this block
# names an object of the game by number. The comments say what each symbol is in the Quest build 1.6.0.2.
P = platforms.active()
CONTAINER = P.container('type')                         # 'obb-zip': one OBB file. 'loose-files': a game folder (the PC builds)
DATA_NAME = P.container('data', 'entry', default=None)  # assets/bin/Data/data.unity3d inside the OBB
DATA_SHA256 = P.container('data', 'sha256', default=None)       # of the original
SA1, LV1, RES, GGM = P.file('sa1'), P.file('lv1'), P.file('res'), P.file('scripts')

LEVEL_ASSET_DB = P.obj('level_asset_db')                # MonoBehaviour "LevelAssetDB" (LevelAssetDatabase) in sharedassets1.assets
SOURCE_SET, NEW_SET = 'Rocks', 'Hidden'
# reference objects that identify the three script classes found on the Rocks prefabs
REF_PLAYERKILLER, REF_RISE, REF_HEIGHT = (P.obj('script_ref.PlayerKiller.obstacle'), P.obj('script_ref.DynamicObstacleRise'),
                                          P.obj('script_ref.PlayerHeightComponent'))
SCENE_APPEARANCE = P.obj('scene_appearance')            # MonoBehaviour SceneAppearanceManager in level1
LIVEMAT_ARRAY_AT = P.layout('scene_appearance_materials_at')    # offset of SceneAppearanceManager.materials (count) in that object
REF_GLOW, LIVE_GLOW = P.obj('material.RefMat_Glow'), P.obj('material.LiveMat_Glow')      # in resources.assets
GLOW_SHADER = P.ref('shader.Glow')                      # Cloudhead/Universal/HighEnd/Glow
BOLT_MESH = P.obj('mesh.player_gun')                    # the default pistol's mesh, sharedassets1.assets
FLAT_COLOURS = [('Red', (0.85, 0.06, 0.05)), ('Gold', (1.0, 0.72, 0.12)), ('Blue', (0.10, 0.35, 1.0)),
                ('Bone', (0.89, 0.85, 0.74))]
# shaded paints: _HueMaster of a PW_Props clone. Values are what the material inspector would show (sRGB).
LIVE_PROPS_ND = P.obj('material.LiveMat_Props_NoDistortion')   # in resources.assets (its RefMat is looked up)
PROPS_SHADER = P.ref('shader.PW_Props')                 # Cloudhead/Universal/HighEnd/PW_Props
PAINT_KEYWORDS = ['CH_ENABLE_EDGES']
PAINT_COLOURS = [('Blue', (0.07, 0.16, 0.62)), ('Red', (0.50, 0.03, 0.03)), ('Gold', (0.85, 0.60, 0.15)),
                 ('Bone', (0.85, 0.80, 0.66)), ('Gunmetal', (0.26, 0.28, 0.31)), ('Black', (0.03, 0.03, 0.035)),
                 ('Green', (0.06, 0.26, 0.10)), ('White', (0.95, 0.95, 0.95))]
PAINT_EDGE_MIX = 0.35             # _EdgeLightHue and _LineColor = paint mixed this far towards white
# see-through prop materials, only from packs (kinds 'glass' and 'additive', feature prop-materials/2). Real clones on
# every build whose description lists their sources (Quest 1.6.0.2 and, since 2026-12-02, Steam 1.6.0.3: the same two
# materials byte for byte, their shaders compiled for Direct3D 11). A description without them, or a build with the
# option opaque_see_through (--opaque-see-through), makes each an OPAQUE stand-in of the same name
# (add_standin_materials: a Flat clone, unlit, in the material's colour) and the level still loads.
#   Glass    clone of OvershieldGunDisplay (sharedassets1): shader Unlit/TransparentColor, one pass, no LightMode tag
#            (URP draws it as SRPDefaultUnlit), Blend SrcAlpha OneMinusSrcAlpha, ZWrite On, ZTest LEqual, Cull Back;
#            vertex inputs position and uv0 only; colour = _MainTex (null here: the default white) x _Color; variants
#            for FOG_EXP, which the gameplay scene's fog mode (level1 RenderSettings: Exponential) selects.
#   Additive clone of WFX_M_StretchPalet (sharedassets1): shader WFX/Additive Alpha8, Blend One One, ZWrite Off,
#            Cull Off (both faces); vertex inputs position, COLOR and uv0; its first subshader has no fog variants.
# The sources (ids, names, sizes) are the build description's layouts.see_through_materials.
TRANSLUCENT = {'Glass': dict(queue=3003, colour='_Color'), 'Additive': dict(queue=3004, colour='_TintColor')}
# _TintColor of the additive clone = this x the pack's colour (alpha 1): the stock WFX shader returns 2 x vertex colour
# x _TintColor x texture alpha, so the pack's colour is then about the light added. Inferred, not read from the program.
ADDITIVE_TINT = 0.5
N_NEW_MATERIAL_OBJECTS = 2 * (len(FLAT_COLOURS) + len(PAINT_COLOURS))

# ---- Wwise bank
# .../GeneratedSoundBanks/<Android or Windows>/English(US)/Global.bnk: an entry of the OBB, or a path under the game folder
BANK_NAME = P.container('sound_bank', 'entry', default=None) or P.container('sound_bank', 'path')
BANK_SHA256 = P.container('sound_bank', 'sha256')       # of the original
BANK_VERSION = P.wwise('bank_version')                  # 140: Wwise 2021.1
PISTOL_EVENTS = tuple(P.wwise('pistol_events'))         # Play_Pistol_Shoot_P_Left / _Right
PISTOL_SWITCH = P.wwise('pistol_switch')                # switch container on state group PlayerWeaponSoundSet (target of both events)
SFX01_STATE = P.wwise('sfx01_state')                    # state SFX_01
SFX01_ROOT = P.wwise('sfx01_root')                      # child of PISTOL_SWITCH played for SFX_01 (switch on GameState: menu / gameplay)
CODEC_VORBIS, CODEC_PCM = 0x00040001, 0x00010001
NEW_MEDIA_BASE = P.wwise('new_media_base')              # 16 unused media ids above every stock id, below 2^30
# stock media of the SFX_01 pistol shot -> layer it plays in (random containers of 5, plus one trigger sample)
BOLTER_LAYERS = [(layer, list(ids)) for layer, ids in P.wwise('bolter_layers')]


# ------------------------------------------------------------------ generic helpers
def import_meshpatch(path):
    spec = importlib.util.spec_from_file_location('pw_meshpatch', path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def import_marine():
    """pw_marine.py (same folder) owns the Marine code. It imports this module as `pw_modkit`; when this file runs as
    a script that name is pointed at the running module so there is one copy of the helpers, not two."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path: sys.path.insert(0, here)
    sys.modules.setdefault('pw_modkit', sys.modules[__name__])
    import pw_marine
    return pw_marine


def import_fx():
    """pw_fx.py (same folder) owns the per-set projectile / flash / death code; same arrangement as import_marine."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path: sys.path.insert(0, here)
    sys.modules.setdefault('pw_modkit', sys.modules[__name__])
    import pw_fx
    return pw_fx


def import_packs():
    """pw_packs.py (same folder) applies asset packs: the one path that adds enemy sets; same arrangement as import_marine."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path: sys.path.insert(0, here)
    sys.modules.setdefault('pw_modkit', sys.modules[__name__])
    import pw_packs
    return pw_packs


def import_menus():
    """pw_menus.py (same folder): the menus_on_top feature (the death and pause menus drawn in front of scenery)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path: sys.path.insert(0, here)
    import pw_menus
    return pw_menus


def import_gun():
    """pw_gun.py (same folder) owns the gun-case entries (--gun-entry, --gun-case); same arrangement as import_marine."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path: sys.path.insert(0, here)
    sys.modules.setdefault('pw_modkit', sys.modules[__name__])
    import pw_gun
    return pw_gun


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for c in iter(lambda: f.read(1 << 24), b''): h.update(c)
    return h.hexdigest()


def extract_data(obb, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with zipfile.ZipFile(obb) as z, z.open(DATA_NAME) as src, open(out, 'wb') as dst:
        shutil.copyfileobj(src, dst, 1 << 24)
    return out


def raw_of(o):
    return bytes(o.data) if o.data is not None else o.get_raw_data()


def ext_names(f):
    return [e.path.split('/')[-1] for e in f.externals]


def file_id(f, name):
    """fileID that `f` uses for the serialized file `name`."""
    return ext_names(f).index(name) + 1


def write_tree(o, tree):
    """serialise a typetree dict with the node layout of `o` WITHOUT touching `o`."""
    from UnityPy.helpers import TypeTreeHelper
    from UnityPy.streams import EndianBinaryWriter
    w = EndianBinaryWriter(endian=o.reader.endian)
    TypeTreeHelper.write_typetree(tree, o._get_typetree_node(), w, o.assets_file)
    return bytes(w.bytes)


def add_object(f, like, data, pid):
    """append a new object to serialized file `f` with the same type entry as `like`."""
    from UnityPy.files.ObjectReader import ObjectReader
    assert pid not in f.objects
    o = ObjectReader(f, like.reader, pid, like.type_id, like.serialized_type, like.class_id, like.type, 0, len(data),
                     like.is_destroyed, like.is_stripped)
    o.data = bytes(data); f.objects[pid] = o; f.mark_changed(); return o


def walk_pptrs(x, fn):
    """call fn(pptr_dict) for every {m_FileID, m_PathID} in a typetree dict."""
    if isinstance(x, dict):
        if set(x.keys()) == {'m_FileID', 'm_PathID'}: fn(x)
        else:
            for v in x.values(): walk_pptrs(v, fn)
    elif isinstance(x, list):
        for v in x: walk_pptrs(v, fn)
    elif isinstance(x, tuple):
        for v in x: walk_pptrs(v, fn)


def mb_head(raw):
    """MonoBehaviour header: m_GameObject, m_Enabled, m_Script, m_Name -> (go, enabled, script, name, body offset)."""
    gof, gop, en, sf, sp = U('<iqiiq', raw, 0); n = U('<I', raw, 28)[0]
    return (gof, gop), en, (sf, sp), raw[32:32 + n].decode('utf8', 'replace'), 32 + (n + 3) // 4 * 4


def curve_end(raw, p):
    """AnimationCurve: count, 28-byte keyframes, preInfinity, postInfinity, rotationOrder."""
    n = U('<I', raw, p)[0]; assert n < 64, (p, n)
    p += 4 + 28 * n; pre, post, rot = U('<iii', raw, p); assert rot == 4 and 0 <= pre < 8 and 0 <= post < 8, (p, pre, post, rot)
    return p + 12


def rstring(raw, p):
    n = U('<I', raw, p)[0]; assert n < 256, (p, n)
    return raw[p + 4:p + 4 + n].decode('utf8'), p + 4 + (n + 3) // 4 * 4


def wstring(s):
    b = s.encode('utf8'); return struct.pack('<I', len(b)) + b + b'\0' * (-len(b) % 4)


# ------------------------------------------------------------------ LevelAssetDatabase (hand parsed, no typetree)
def parse_level_asset_db(raw):
    """-> dict(sets=[(name, [12 x (fileID, pathID)], start, end)], count_at, end)   layout:
       header | u32 | PPtr baseMesh | Material[] worldMats | Material[] propsMaterials | ObstacleSet[] obstacleSets | ..
       ObstacleSet = string name + 6 slots x 2 PPtr<GameObject> (sidestep, limboTall, limboShort, wall, tunnelTall,
       tunnelShort; each slot = with-bar prefab, no-bar prefab)."""
    _, _, _, name, p = mb_head(raw); assert name == 'LevelAssetDB', name
    p += 4 + 12
    for _ in range(2):
        n = U('<I', raw, p)[0]; assert n < 16; p += 4 + 12 * n
    count_at = p; n = U('<I', raw, p)[0]; assert n < 64; p += 4; sets = []
    for _ in range(n):
        s = p; nm, p = rstring(raw, p)
        pp = [U('<iq', raw, p + 12 * i) for i in range(12)]; p += 144
        assert all(f == 0 or 0 < f < 8 for f, _ in pp)
        sets.append((nm, pp, s, p))
    return dict(sets=sets, count_at=count_at, end=p)


# ------------------------------------------------------------------ prefab cloning
def collect_prefab(f, root_go):
    """all objects of the hierarchy under GameObject `root_go` (GameObjects, Transforms, components), in order."""
    out = []

    def rec(gop):
        g = f.objects[gop]; assert g.type.name == 'GameObject', (gop, g.type.name)
        d = g.read_typetree(); out.append(gop)
        comps = [c['component'] for c in d['m_Component']]
        assert all(c['m_FileID'] == 0 for c in comps)
        out.extend(c['m_PathID'] for c in comps)
        t = f.objects[comps[0]['m_PathID']]; assert t.type.name == 'Transform'
        for ch in t.read_typetree()['m_Children']:
            assert ch['m_FileID'] == 0
            rec(f.objects[ch['m_PathID']].read_typetree()['m_GameObject']['m_PathID'])
    rec(root_go)
    assert len(out) == len(set(out))
    return out


def remap_mb(raw, kind, idmap):
    """rewrite the same-file PPtrs of one of the three known script classes. Returns new bytes."""
    b = bytearray(raw)

    def fix(p):
        fid, pid = U('<iq', b, p)
        if fid == 0 and pid:
            assert pid in idmap, ('reference leaves the prefab', kind, p, pid)
            struct.pack_into('<q', b, p + 4, idmap[pid])
    (_, _, _, _, body) = mb_head(raw)
    fix(0)                                                   # m_GameObject
    if kind == 'PlayerKiller':                               # int source, bool autoRegister, Collider[] colliders
        n = U('<I', b, body + 8)[0]; assert body + 12 + 12 * n == len(b), 'PlayerKiller layout'
        for i in range(n): fix(body + 12 + 12 * i)
    elif kind == 'DynamicObstacleRise':
        # AK.Wwise.Event riseEvent (id, guid[], PPtr WwiseObjectReference), float soundDelay, Vector3 Initial,
        # Vector3 End, float RiseTime, AnimationCurve RiseCurve, Transform[] RiseTargets
        assert U('<I', b, body + 4)[0] == 0, 'riseEvent guid bytes not expected'
        p = curve_end(b, body + 8 + 12 + 4 + 12 + 12 + 4)
        n = U('<I', b, p)[0]; assert p + 4 + 12 * n == len(b) and n >= 1, 'DynamicObstacleRise layout'
        for i in range(n): fix(p + 4 + 12 * i)
    elif kind == 'PlayerHeightComponent':                    # two floats
        assert len(b) == body + 8, 'PlayerHeightComponent layout'
    else:
        raise AssertionError(kind)
    # safety net: no 12-byte (fileID 0, old pathID) pattern may survive anywhere in the object
    for p in range(0, len(b) - 11, 4):
        fid, pid = U('<iq', b, p)
        assert not (fid == 0 and pid in idmap), ('unmapped reference left in', kind, p, pid)
    return bytes(b)


def clone_prefab(f, root_go, next_id, script_kinds, suffix):
    """clone the prefab under `root_go` inside `f`. Returns (new root pathID, next free pathID, {old: new})."""
    ids = collect_prefab(f, root_go)
    idmap = {old: next_id + i for i, old in enumerate(ids)}
    inside = set(ids)
    for old in ids:
        src = f.objects[old]; kind = src.type.name; raw = raw_of(src)
        if kind == 'MonoBehaviour':
            _, _, script, _, _ = mb_head(raw)
            assert script in script_kinds, ('unknown script on prefab object', old, script)
            data = remap_mb(raw, script_kinds[script], idmap)
        else:
            assert kind in ('GameObject', 'Transform', 'MeshFilter', 'MeshRenderer', 'BoxCollider', 'Rigidbody'), (old, kind)
            d = src.read_typetree()
            assert write_tree(src, d) == raw, ('typetree round trip is not byte exact', old, kind)

            def fix(pp):
                if pp['m_FileID'] == 0 and pp['m_PathID'] in inside: pp['m_PathID'] = idmap[pp['m_PathID']]
            walk_pptrs(d, fix)
            if kind == 'Transform':
                fa = d['m_Father']['m_PathID']
                if old == ids[1]:                             # root transform: a prefab root has no parent
                    assert fa == 0, 'prefab root has a parent'
                else:
                    assert fa in idmap.values(), 'child transform parent outside the prefab'
            if kind == 'GameObject' and old == root_go: d['m_Name'] = d['m_Name'] + suffix
            if kind == 'MeshRenderer': d['m_Enabled'] = False  # the whole point: nothing is drawn
            data = write_tree(src, d)
        add_object(f, src, data, idmap[old])
    return idmap[root_go], next_id + len(ids), idmap


def add_hidden_obstacle_set(bf):
    f = bf.files[SA1]; db = f.objects[LEVEL_ASSET_DB]; raw = raw_of(db)
    info = parse_level_asset_db(raw)
    names = [s[0] for s in info['sets']]
    assert NEW_SET not in names, 'set already present (input is not an original OBB?)'
    assert len(names) == 15 and names[3] == SOURCE_SET, names
    src_name, src_slots, _, _ = info['sets'][names.index(SOURCE_SET)]
    script_kinds = {}
    for ref, kind in ((REF_PLAYERKILLER, 'PlayerKiller'), (REF_RISE, 'DynamicObstacleRise'), (REF_HEIGHT, 'PlayerHeightComponent')):
        script_kinds[mb_head(raw_of(f.objects[ref]))[2]] = kind
    assert len(script_kinds) == 3
    next_id = max(f.objects) + 1; first = next_id; roots = {}
    for fid, pid in src_slots:
        if pid and pid not in roots:
            assert fid == 0
            roots[pid], next_id, _ = clone_prefab(f, pid, next_id, script_kinds, '_Hidden')
    entry = wstring(NEW_SET) + b''.join(struct.pack('<iq', 0, roots.get(pid, 0)) for _, pid in src_slots)
    b = bytearray(raw)
    b[info['end']:info['end']] = entry
    struct.pack_into('<I', b, info['count_at'], len(names) + 1)
    db.set_raw_data(bytes(b))
    print('obstacle set "%s": %d prefabs cloned from "%s", %d new objects (pathID %d..%d) in %s, set index %d'
          % (NEW_SET, len(roots), SOURCE_SET, next_id - first, first, next_id - 1, SA1, len(names)))
    return roots


# ------------------------------------------------------------------ LiveMaterial list (SceneAppearanceManager)
def parse_live_materials(raw, p=LIVEMAT_ARRAY_AT):
    """LiveMaterial[] = count, then per entry: PPtr mat, PPtr liveMat, LiveMaterialProperty[] properties.
       LiveMaterialProperty = bool EcsTracked, string name, int id, int entryType, Color base, Color current,
       float baseValue, float currentValue, MaterialPropertyAffector[] (36 bytes + 16 + 3 AnimationCurves each)."""
    n = U('<I', raw, p)[0]; assert 30 <= n < 200, n
    p += 4; out = []
    for _ in range(n):
        mf, mp, lf, lp, pc = U('<iqiqI', raw, p); p += 28
        assert 0 <= mf < 8 and 0 <= lf < 8 and pc < 32, (p, mf, lf, pc)
        props = []
        for _ in range(pc):
            ecs = U('<I', raw, p)[0]; assert ecs in (0, 1), (p, ecs)
            name, p = rstring(raw, p + 4)
            p += 8 + 32 + 8; ac = U('<I', raw, p)[0]; assert ac < 32; p += 4
            for _ in range(ac):
                p += 20 + 16 + 16
                p = curve_end(raw, curve_end(raw, curve_end(raw, p)))
            props.append((name, ac))
        out.append(((mf, mp), (lf, lp), props))
    return out, p


def add_flat_materials(bf, colours=None, have=36, kind='Flat'):
    """colours = [(name, rgb)] (the kit's own four by default); have = the LiveMaterial count expected before, None
    when a pack adds more after the kit's own. kind = the middle word of the names: 'Flat', or 'Glass' / 'Additive'
    for the opaque stand-ins of see-through materials (add_standin_materials)."""
    colours = FLAT_COLOURS if colours is None else colours
    sa1, res, lv1 = bf.files[SA1], bf.files[RES], bf.files[LV1]
    sam = lv1.objects[SCENE_APPEARANCE]; raw = raw_of(sam)
    live, end = parse_live_materials(raw)
    assert (len(live) == have if have else len(live) >= 36 + N_NEW_MATERIAL_OBJECTS // 2) and len(raw) - end == 132, (len(live), len(raw) - end)
    res_in_lv1, sa1_in_lv1 = file_id(lv1, RES), file_id(lv1, SA1)
    assert ((res_in_lv1, REF_GLOW), (res_in_lv1, LIVE_GLOW)) in [(m, l) for m, l, _ in live], 'Glow entry not found'
    res_ext, sa1_ext = ext_names(res), ext_names(sa1)
    next_id = max(sa1.objects) + 1; added = []; entries = b''
    for cname, rgb in colours:
        pair = []
        for src_id, mname in ((REF_GLOW, 'RefMat_%s_%s' % (kind, cname)), (LIVE_GLOW, '(DoNotEdit)LiveMat_%s_%s' % (kind, cname))):
            src = res.objects[src_id]; d = src.read_typetree()
            assert write_tree(src, d) == raw_of(src), 'Material typetree round trip is not byte exact'

            def fix(pp):                                      # resources.assets fileIDs -> sharedassets1 fileIDs
                if pp['m_PathID'] == 0: return
                assert pp['m_FileID'] != 0, 'Glow material references an object inside resources.assets'
                pp['m_FileID'] = sa1_ext.index(res_ext[pp['m_FileID'] - 1]) + 1
            walk_pptrs(d, fix)
            d['m_Name'] = mname
            cols = d['m_SavedProperties']['m_Colors']; hit = 0
            for i, (k, v) in enumerate(cols):
                if k in ('_Color', '_BaseColor'):
                    cols[i] = (k, {'r': rgb[0], 'g': rgb[1], 'b': rgb[2], 'a': 1.0}); hit += 1
            assert hit == 2, 'expected _Color and _BaseColor on the Glow material'
            add_object(sa1, src, write_tree(src, d), next_id); pair.append(next_id); next_id += 1
        entries += struct.pack('<iqiqI', sa1_in_lv1, pair[0], sa1_in_lv1, pair[1], 0)   # no animated properties
        added.append(('(DoNotEdit)LiveMat_%s_%s' % (kind, cname), pair[0], pair[1]))
    b = bytearray(raw); b[end:end] = entries
    struct.pack_into('<I', b, LIVEMAT_ARRAY_AT, len(live) + len(added))
    sam.set_raw_data(bytes(b))
    for n, a, c in added: print('material %-34s ref pathID %d, live pathID %d in %s' % (n, a, c, SA1))
    return added


def add_paint_materials(bf, colours=None, have='kit'):
    """shaded fixed-colour paints: clones of the RefMat/LiveMat pair of (DoNotEdit)LiveMat_Props_NoDistortion.
    Why this holds its colour: PW_Props takes its colour from the per-material property _HueMaster (UnityPerMaterial
    cbuffer); the only writer is LiveMaterialProperty.SetProperty (Material.SetColor on the LiveMaterial's own liveMat,
    one call per serialized LiveMaterialProperty). An entry with zero properties is never written. The shader's only
    scene-wide inputs are unity_FogColor, _MainLight*, _Time and _NoiseTex, so the paints still fog like everything else."""
    colours = PAINT_COLOURS if colours is None else colours; have = 36 + len(FLAT_COLOURS) if have == 'kit' else have
    sa1, res, lv1 = bf.files[SA1], bf.files[RES], bf.files[LV1]
    sam = lv1.objects[SCENE_APPEARANCE]; raw = raw_of(sam)
    live, end = parse_live_materials(raw)
    assert (len(live) == have if have else len(live) >= 36 + N_NEW_MATERIAL_OBJECTS // 2) and len(raw) - end == 132, (len(live), len(raw) - end)
    lv_ext = ext_names(lv1); sa1_in_lv1 = file_id(lv1, SA1); sa1_ext = ext_names(sa1)
    src = [(m, l) for m, l, _ in live[:36] if l == (file_id(lv1, RES), LIVE_PROPS_ND)]
    assert len(src) == 2 and src[0] == src[1], 'LiveMat_Props_NoDistortion entries not found'
    next_id = max(sa1.objects) + 1; added = []; entries = b''
    mix = lambda rgb: tuple(c + (1.0 - c) * PAINT_EDGE_MIX for c in rgb)
    for cname, rgb in colours:
        pair = []
        for (fid, pid), mname in zip(src[0], ('RefMat_Paint_' + cname, '(DoNotEdit)LiveMat_Paint_' + cname)):
            sf = bf.files[lv_ext[fid - 1]]; so = sf.objects[pid]; d = so.read_typetree(); s_ext = ext_names(sf)
            assert so.type.name == 'Material' and write_tree(so, d) == raw_of(so), 'Material typetree round trip is not byte exact'
            assert sorted(d['m_ValidKeywords']) == PAINT_KEYWORDS, d['m_ValidKeywords']
            sh = d['m_Shader']; assert (s_ext[sh['m_FileID'] - 1], sh['m_PathID']) == PROPS_SHADER

            def fix(pp):                                      # PPtrs of the source file -> PPtrs valid in sharedassets1
                if pp['m_PathID'] == 0: return
                name = sf.name if pp['m_FileID'] == 0 else s_ext[pp['m_FileID'] - 1]
                pp['m_FileID'] = 0 if name == SA1 else sa1_ext.index(name) + 1
            walk_pptrs(d, fix)
            d['m_Name'] = mname
            cols = d['m_SavedProperties']['m_Colors']; hit = 0
            for i, (k, v) in enumerate(cols):
                c = rgb if k == '_HueMaster' else mix(rgb) if k in ('_EdgeLightHue', '_LineColor') else None
                if c: cols[i] = (k, {'r': c[0], 'g': c[1], 'b': c[2], 'a': 1.0}); hit += 1
            assert hit == 3, 'expected _HueMaster, _EdgeLightHue and _LineColor on the Props material'
            add_object(sa1, so, write_tree(so, d), next_id); pair.append(next_id); next_id += 1
        entries += struct.pack('<iqiqI', sa1_in_lv1, pair[0], sa1_in_lv1, pair[1], 0)   # no animated properties
        added.append(('(DoNotEdit)LiveMat_Paint_' + cname, pair[0], pair[1]))
    b = bytearray(raw); b[end:end] = entries
    struct.pack_into('<I', b, LIVEMAT_ARRAY_AT, len(live) + len(added))
    sam.set_raw_data(bytes(b))
    for n, a, c in added: print('material %-34s ref pathID %d, live pathID %d in %s' % (n, a, c, SA1))
    return added


def translucent_sources(build=None):
    """{kind: description entry} of the stock sources of the see-through kinds, or {} where the build description has
    none (Quest 1.6.0.2 and Steam 1.6.0.3 both have them)."""
    found = ((build or P).doc.get('layouts') or {}).get('see_through_materials') or {}
    return {kind: found[kind] for kind in TRANSLUCENT if kind in found}


# the option opaque_see_through (--opaque-see-through, default off): stand-ins even where the description has the
# sources, so a build can go back to them without a code change if the see-through look is wrong in a headset. Set for
# the length of one cmd_build or cmd_verify from its argument (see_through_option), and False otherwise.
OPAQUE_SEE_THROUGH = False


class see_through_option:
    """with see_through_option(a): OPAQUE_SEE_THROUGH = a.opaque_see_through for the block, then False again."""
    def __init__(self, a): self.on = bool(getattr(a, 'opaque_see_through', False))

    def __enter__(self):
        global OPAQUE_SEE_THROUGH
        OPAQUE_SEE_THROUGH = self.on

    def __exit__(self, *exc):
        global OPAQUE_SEE_THROUGH
        OPAQUE_SEE_THROUGH = False


def translucent_supported(build=None, opaque=None):
    """True when this build makes the see-through kinds as real clones: its description has their sources and the
    option opaque_see_through is off (`opaque`; None = the option of the run in progress)."""
    if OPAQUE_SEE_THROUGH if opaque is None else opaque:
        return False
    return set(translucent_sources(build)) == set(TRANSLUCENT)


def translucent_colours(kind, rgb, opacity):
    """the colour written into a see-through clone: (property name, rgba)"""
    if kind == 'Glass':
        return TRANSLUCENT[kind]['colour'], (rgb[0], rgb[1], rgb[2], opacity)
    return TRANSLUCENT[kind]['colour'], tuple(c * ADDITIVE_TINT for c in rgb) + (1.0,)


# ---- opaque stand-ins: on a build whose description has no see-through sources, or with --opaque-see-through
def standin_colour(rgb):
    """the colour of the opaque stand-in of a see-through material: its own colour, as a Flat material (unlit) draws
    it. Glass: its tint at full opacity. Additive: the light it adds (_TintColor x 2 of the clone is the pack's colour).
    A colour brighter than 1 in a channel is scaled down as a whole, never clipped per channel, so a bright glow keeps
    its hue and does not turn white. A pack's colours are 0..1 (packs.colour), so today this is the colour itself."""
    peak = max(float(c) for c in rgb)
    return tuple(float(c) / peak for c in rgb) if peak > 1.0 else tuple(float(c) for c in rgb)


def standins(packs, build=None, opaque=None):
    """the see-through prop materials of `packs` that this build makes as opaque stand-ins (their level names, in the
    order they are written); [] where the build description has the see-through sources and the option
    opaque_see_through is off (`opaque`, as translucent_supported)."""
    if translucent_supported(build, opaque): return []
    import packs as PK                                        # same folder; numpy and the standard library only
    return [x['material'] for p in PK.apply_order(packs) for k in PK.PROP_KIND_ORDER if k in TRANSLUCENT
            for x in p.prop_materials if x['kind'] == k]


def add_standin_materials(bf, kind, entries):
    """opaque stand-ins of see-through materials: entries = [(name, rgb, opacity or None)] of one kind. Each is a
    RefMat/LiveMat pair of Flat clones (RefMat_Glow / LiveMat_Glow, unlit, add_flat_materials) under the see-through
    material's own names, RefMat_<Kind>_<name> and (DoNotEdit)LiveMat_<Kind>_<name>, in standin_colour, so every
    reference a level makes to it resolves. Nothing is see-through: a pane is a solid sheet of its colour."""
    return add_flat_materials(bf, [(name, standin_colour(rgb)) for name, rgb, _ in entries], None, kind=kind)


def add_translucent_materials(bf, kind, entries):
    """see-through prop materials of packs: kind 'Glass' or 'Additive', entries = [(name, rgb, opacity or None)].
    Each is a RefMat/LiveMat pair, two clones of one stock material of sharedassets1 (TRANSLUCENT) with its texture
    removed (the shader's default, white, is sampled whatever UVs a mesh has: level props have none), its colour fixed,
    a fixed render queue, and an entry appended to SceneAppearanceManager.materials with no animated properties, as
    the Flat and Paint clones are, so the palette never writes it. On a build whose description has no see-through
    sources, or with the option opaque_see_through, each is an opaque stand-in instead (add_standin_materials)."""
    if not translucent_supported():
        return add_standin_materials(bf, kind, entries)
    spec, src = TRANSLUCENT[kind], translucent_sources()[kind]
    sa1, lv1 = bf.files[SA1], bf.files[LV1]
    sam = lv1.objects[SCENE_APPEARANCE]; raw = raw_of(sam)
    live, end = parse_live_materials(raw)
    assert len(live) >= 36 + N_NEW_MATERIAL_OBJECTS // 2 and len(raw) - end == 132, (len(live), len(raw) - end)
    sa1_in_lv1 = file_id(lv1, SA1)
    so = sa1.objects[src['material']]; d0 = so.read_typetree()
    assert so.type.name == 'Material' and so.byte_size == src['material_size'] and d0['m_Name'] == src['material_name'], \
        ('the %s source is not the described material' % kind, d0.get('m_Name'))
    assert write_tree(so, d0) == raw_of(so), 'Material typetree round trip is not byte exact'
    sh = d0['m_Shader']; assert sh == {'m_FileID': 0, 'm_PathID': src['shader']}, 'unexpected shader'
    shader = sa1.objects[src['shader']]
    assert shader.type.name == 'Shader' and shader.read_typetree()['m_ParsedForm']['m_Name'] == src['shader_name'], 'unexpected shader'
    assert [k for k, _ in d0['m_SavedProperties']['m_TexEnvs']] == ['_MainTex'], 'unexpected textures'
    next_id = max(sa1.objects) + 1; added = []; entries_raw = b''
    for cname, rgb, opacity in entries:
        pair = []
        for mname in ('RefMat_%s_%s' % (kind, cname), '(DoNotEdit)LiveMat_%s_%s' % (kind, cname)):
            d = so.read_typetree()
            d['m_Name'] = mname
            d['m_CustomRenderQueue'] = spec['queue']
            for k, v in d['m_SavedProperties']['m_TexEnvs']:
                v['m_Texture'] = {'m_FileID': 0, 'm_PathID': 0}
            key, rgba = translucent_colours(kind, rgb, opacity)
            cols = d['m_SavedProperties']['m_Colors']; hit = 0
            for i, (k, v) in enumerate(cols):
                if k == key:
                    cols[i] = (k, dict(zip('rgba', (float(x) for x in rgba)))); hit += 1
            assert hit == 1, 'expected %s on the %s source material' % (key, kind)
            add_object(sa1, so, write_tree(so, d), next_id); pair.append(next_id); next_id += 1
        entries_raw += struct.pack('<iqiqI', sa1_in_lv1, pair[0], sa1_in_lv1, pair[1], 0)   # no animated properties
        added.append(('(DoNotEdit)LiveMat_%s_%s' % (kind, cname), pair[0], pair[1]))
    b = bytearray(raw); b[end:end] = entries_raw
    struct.pack_into('<I', b, LIVEMAT_ARRAY_AT, len(live) + len(added))
    sam.set_raw_data(bytes(b))
    for n, a, c in added: print('material %-34s ref pathID %d, live pathID %d in %s' % (n, a, c, SA1))
    return added


def verify_translucent(f, pid, kind, cname, rgb, opacity, ref):
    """a see-through clone in the reloaded sharedassets1 `f` against its stock source (from the original file):
    equal field for field apart from the name, the render queue, the texture (none) and the one colour."""
    spec = TRANSLUCENT[kind]
    d = f.objects[pid].read_typetree(); s0 = ref
    assert d['m_Name'] in ('RefMat_%s_%s' % (kind, cname), '(DoNotEdit)LiveMat_%s_%s' % (kind, cname)), d['m_Name']
    assert d['m_Shader'] == {'m_FileID': 0, 'm_PathID': translucent_sources()[kind]['shader']} == s0['m_Shader']
    assert d['m_CustomRenderQueue'] == spec['queue']
    assert all(d[k] == s0[k] for k in ('m_ValidKeywords', 'm_InvalidKeywords', 'm_LightmapFlags', 'm_EnableInstancingVariants',
                                       'stringTagMap', 'disabledShaderPasses'))
    assert [(k, v['m_Texture']) for k, v in d['m_SavedProperties']['m_TexEnvs']] == [('_MainTex', {'m_FileID': 0, 'm_PathID': 0})]
    assert d['m_SavedProperties']['m_Floats'] == s0['m_SavedProperties']['m_Floats']
    key, rgba = translucent_colours(kind, rgb, opacity)
    got, want = dict(d['m_SavedProperties']['m_Colors']), dict(s0['m_SavedProperties']['m_Colors'])
    assert set(got) == set(want) and all(got[k] == want[k] for k in got if k != key)
    assert all(abs(got[key][c] - x) < 1e-6 for c, x in zip('rgba', rgba)), (got[key], rgba)
    return d['m_Name']


def verify_standin(f, pid, kind, cname, rgb, ref):
    """an opaque stand-in in the reloaded sharedassets1 `f` against the kit's own Flat clone of the same source
    (`ref`, the typetree of RefMat_Flat_Red or LiveMat_Flat_Red): equal field for field apart from the name and the
    two colours, which are standin_colour(rgb) at full alpha."""
    d = f.objects[pid].read_typetree()
    assert d['m_Name'] in ('RefMat_%s_%s' % (kind, cname), '(DoNotEdit)LiveMat_%s_%s' % (kind, cname)), d['m_Name']
    sh = d['m_Shader']; assert (ext_names(f)[sh['m_FileID'] - 1], sh['m_PathID']) == GLOW_SHADER and sh == ref['m_Shader']
    rest = lambda t: {k: v for k, v in t.items() if k not in ('m_Name', 'm_SavedProperties')}
    assert rest(d) == rest(ref), 'stand-in differs from the Flat clone beyond its name and colour'
    sp, sr = d['m_SavedProperties'], ref['m_SavedProperties']
    assert all(sp[k] == sr[k] for k in sr if k != 'm_Colors') and set(sp) == set(sr)
    got, want = dict(sp['m_Colors']), dict(sr['m_Colors'])
    assert set(got) == set(want) and all(got[k] == want[k] for k in got if k not in ('_Color', '_BaseColor'))
    rgba = standin_colour(rgb) + (1.0,)
    assert all(abs(got[k][c] - x) < 1e-6 for k in ('_Color', '_BaseColor') for c, x in zip('rgba', rgba)), (got['_Color'], rgba)
    return d['m_Name']


# ------------------------------------------------------------------ Wwise bank: bolter shot for pistol set SFX_01
def bnk_chunks(b):
    """[(tag, payload offset, payload size)] of a Wwise sound bank."""
    out = []; p = 0
    while p < len(b):
        n = U('<I', b, p + 4)[0]; out.append((bytes(b[p:p + 4]), p + 8, n)); p += 8 + n
    assert p == len(b), 'bank chunk walk does not end at EOF'
    return out


def bnk_parse(b):
    """-> dict(chunks, didx=[(id, offset, size)], data=(off, size), items={id: (type, body offset, size)}, order).
    HIRC item = u8 type, u32 size, then `size` bytes starting with the u32 id; body offset = first byte after the id."""
    ch = bnk_chunks(b); c = {t: (o, n) for t, o, n in ch}
    assert [t for t, _, _ in ch] == [b'BKHD', b'DIDX', b'DATA', b'HIRC'], [t for t, _, _ in ch]
    assert U('<I', b, c[b'BKHD'][0])[0] == BANK_VERSION, 'bank version is not %d (Wwise 2021.1)' % BANK_VERSION
    o, n = c[b'DIDX']; didx = [U('<III', b, o + 12 * i) for i in range(n // 12)]
    ho, hn = c[b'HIRC']; q = ho + 4; items = {}; order = []
    for _ in range(U('<I', b, ho)[0]):
        t = b[q]; sz = U('<I', b, q + 1)[0]; iid = U('<I', b, q + 5)[0]
        assert (t, iid) not in items
        items[(t, iid)] = (t, q + 9, sz - 4); order.append((t, iid)); q += 5 + sz
    assert q == ho + hn
    return dict(chunks=ch, c=c, didx=didx, data=c[b'DATA'], items=items, order=order)


SOUND, RANSEQ, SWITCH, MIXER, BLEND = 2, 5, 6, 7, 9


def bnk_node(bk, iid):
    for t in (SOUND, RANSEQ, SWITCH, MIXER, BLEND):
        if (t, iid) in bk['items']: return bk['items'][(t, iid)]
    return None


def bnk_sound(b, bk, iid):
    """CAkSound: u32 codec plug-in, u8 streamType, u32 sourceID, u32 inMemoryMediaSize, u8 sourceBits, NodeBaseParams."""
    _, p, _ = bk['items'][(SOUND, iid)]
    return U('<IBIIB', b, p) + (p,)


def bnk_parent(b, bk, iid):
    """DirectParentID from NodeBaseParams: overrideFX u8, numFx u8 (, bypass u8 + 7 bytes per fx), overrideMetadata u8,
    numMetadata u8, overrideAttachment u8, overrideBus u32, parent u32."""
    t, p, sz = bnk_node(bk, iid)
    if t == SOUND: p += 14
    nfx = b[p + 1]; p += 2 + ((1 + 7 * nfx) if nfx else 0)
    assert b[p + 1] == 0, 'metadata fx on node %d' % iid
    return U('<I', b, p + 7)[0]


def bnk_under(b, bk, iid, root):
    for _ in range(12):
        if iid == root: return True
        if bnk_node(bk, iid) is None: return False
        iid = bnk_parent(b, bk, iid)
    return False


def bnk_wem_info(w):
    """fmt of an embedded .wem -> (formatTag, channels, sampleRate, {chunk: (offset, size)})."""
    assert w[:4] == b'RIFF' and w[8:12] == b'WAVE' and U('<I', w, 4)[0] == len(w) - 8, 'not a RIFF/WAVE wem'
    q = 12; ck = {}
    while q < len(w):
        n = U('<I', w, q + 4)[0]; ck[bytes(w[q:q + 4])] = (q + 8, n); q += 8 + n + (n & 1)
    assert q in (len(w), len(w) + 1)                         # Wwise does not pad an odd final chunk
    tag, chn, sr = U('<HHI', w, ck[b'fmt '][0])
    return tag, chn, sr, ck


def pcm_wem(samples, sr=48000):
    """Wwise PCM .wem as the 2021.1 engine itself writes it when it decodes a bank (libAkSoundEngine 0x2633bc):
    'fmt ' = 24-byte WaveFormatExtensible (tag 0xFFFE, 16 bit, cbSize 6, wSamplesPerBlock 0, AkChannelConfig),
    'JUNK' padding so the samples start 16-byte aligned, 'data' = interleaved int16 LE. samples: int16 array (n, ch)."""
    n, chn = samples.shape; assert samples.dtype.str == '<i2' and chn in (1, 2)
    cfg = {1: 0x4101, 2: 0x3102}[chn]                      # numChannels | type standard << 8 | speaker mask << 12
    fmt = struct.pack('<HHIIHHHHI', 0xFFFE, chn, sr, sr * chn * 2, chn * 2, 16, 6, 0, cfg)
    pcm = samples.tobytes()
    body = b'WAVE' + b'fmt ' + struct.pack('<I', len(fmt)) + fmt + b'JUNK' + struct.pack('<I', 4) + b'\0' * 4 + b'data' + struct.pack('<I', len(pcm))
    assert (8 + len(body)) % 16 == 0
    return b'RIFF' + struct.pack('<I', len(body) + len(pcm)) + body + pcm


# the game's own timeline for the pistol shot, read from the HIRC of Global.bnk (random containers of SFX_01): the
# trigger sample starts at once at -5 dB (menu) / -7 dB (gameplay) with a random -3..0 dB; kick and boom have an
# initial delay of 20 ms, the tail of 100 ms, all three at 0 dB. No pitch randomisation anywhere in the branch, so
# every difference between two shots has to be in the samples themselves.
BOLTER_DELAY = {'trigger': 0.0, 'kick': 0.020, 'boom': 0.020, 'tail': 0.100}
BOLTER_GAIN_DB = {'trigger': -8.5, 'kick': 0.0, 'boom': 0.0, 'tail': 0.0}
BOLTER_DUR = {'trigger': 0.11, 'kick': 0.27, 'boom': 0.30, 'tail': 0.25}       # shot ends 0.35 s after the trigger
BOLTER_PEAK = {'trigger': 0.70, 'kick': 0.71, 'boom': 0.92, 'tail': 0.30}
BOLTER_SYNTH_VERSION = 2


def synth_bolter(layer, variant, channels, sr=48000):
    """one layer of the bolter shot as int16 (n, channels). numpy only, seeded, no samples from anywhere.
    A bolter fires a rocket-propelled .75 round, so the shot is a heavy-calibre report followed at once by the
    round's motor. The stock SFX_01 shot is trigger + (kick, boom) 20 ms later + tail 100 ms later; the parts go
    where the game's mix expects that kind of sound:
      trigger (mono)  : metallic sear clack, and the bolt carrier coming back ~60 ms later;
      boom (mono)     : clipped broadband crack (< 1 ms attack), 1-4 kHz muzzle blast decaying over ~120 ms,
                        low-mid body;
      kick (stereo)   : 180 -> 60 Hz body thump (sweep over ~80 ms, soft saturation), then the rocket kick ~15 ms
                        later: a second, lower thump and a swept-band whoosh, decorrelated left/right;
      tail (stereo)   : early reflections of the report (sparse taps over ~110 ms) and a short diffuse wash, ~0.2 s,
                        kept at about -12 dB so rapid fire stays clean.
    Every variant is its own take: own noise, pitch (+-6 %), layer balance (+-2 dB), decay times, rocket-kick
    delay (12..19 ms) and reflection pattern."""
    import numpy as np
    li = ['trigger', 'kick', 'boom', 'tail'].index(layer)
    rng = np.random.default_rng([0xB017E5, li, variant])
    n = int(sr * BOLTER_DUR[layer]); t = np.arange(n) / sr
    jit = lambda lo, hi: float(rng.uniform(lo, hi))
    db = lambda spread: 10.0 ** (jit(-spread, spread) / 20.0)
    k = jit(0.94, 1.06)                                      # pitch of this take

    def noise(shape, r=rng):                                 # noise coloured in the frequency domain (no DC bin)
        X = np.fft.rfft(r.standard_normal(n)); f = np.fft.rfftfreq(n, 1.0 / sr)
        H = shape(np.maximum(f, 1.0)); H[0] = 0.0
        y = np.fft.irfft(X * H, n); return y / (np.abs(y).max() + 1e-12)
    lp = lambda fc, o=2: (lambda f: 1.0 / (1.0 + (f / fc) ** (2 * o)) ** 0.5)
    hp = lambda fc, o=2: (lambda f: 1.0 / (1.0 + (fc / f) ** (2 * o)) ** 0.5)
    bp = lambda lo, hi, o=2: (lambda f: hp(lo, o)(f) * lp(hi, o)(f))

    def env(attack, tau, delay=0.0):                         # linear attack, exponential decay, silent before `delay`
        u = t - delay
        return np.where(u < 0, 0.0, np.minimum(np.maximum(u, 0) / max(attack, 1e-6), 1.0) * np.exp(-np.maximum(u, 0) / tau))

    def sweep(f0, f1, tau, delay=0.0, ph=0.0):               # sine whose pitch falls from f0 to f1, starting at `delay`
        u = np.maximum(t - delay, 0.0)
        return np.sin(2 * np.pi * np.cumsum((f1 + (f0 - f1) * np.exp(-u / tau)) * (t >= delay)) / sr + ph) * (t >= delay)
    sat = lambda x, drive: np.tanh(drive * x) / np.tanh(drive)

    def swept_band(x, f_of_t, q):                            # state-variable band-pass with a moving centre
        out = np.zeros(n); lo = bd = 0.0; g = 2.0 * np.sin(np.pi * np.minimum(f_of_t, sr / 6.5) / sr)
        for i in range(n):
            lo += g[i] * bd; hi_ = x[i] - lo - bd / q; bd += g[i] * hi_; out[i] = bd
        return out / (np.abs(out).max() + 1e-12)

    def dc_block(x, fc=22.0):                                # causal one-pole high-pass: no pre-ringing before the shot
        r = 1.0 - 2.0 * np.pi * fc / sr; y = np.zeros(len(x)); px = py = 0.0
        for i in range(len(x)):
            py = x[i] - px + r * py; px = x[i]; y[i] = py
        return y

    def limit(x, thr, look=0.0005, rel=0.030):               # look-ahead peak limiter (instant attack, smooth release)
        a = np.abs(x); L = max(1, int(look * sr)); pad = np.concatenate([a, np.zeros(L)])
        peak = np.max(np.lib.stride_tricks.sliding_window_view(pad, L + 1), axis=1)
        want = np.minimum(1.0, thr / np.maximum(peak, 1e-9)); g = np.empty(n); cur = 1.0; c = np.exp(-1.0 / (rel * sr))
        for i in range(n):
            cur = want[i] if want[i] < cur else 1.0 - (1.0 - cur) * c
            cur = min(cur, want[i]); g[i] = cur
        return x * g

    outs = []
    if layer == 'trigger':                                   # (e) sear clack, then the bolt carrier returning
        d2 = jit(0.056, 0.068); y = np.zeros(n)
        for delay, amp, pitch, damp in ((0.0, 1.0, k, 1.0), (d2, 0.55 * db(2), k * jit(0.80, 0.88), 1.3)):
            for f0, tau, a in ((1730, .009, 1.0), (2610, .007, .8), (3890, .005, .65), (5270, .004, .5), (7400, .003, .3)):
                y += amp * a * np.sin(2 * np.pi * f0 * pitch * jit(.97, 1.03) * (t - delay) + jit(0, 6.28)) * env(.0002, tau * damp, delay)
            y += amp * 1.2 * noise(bp(1500, 9000)) * env(.0001, .0016 * damp, delay)
        y = sat(0.5 * y, 1.6)
        outs = [y] * channels
    elif layer == 'boom':                                    # (a) crack + (c) muzzle blast + low-mid body
        L = int(0.00045 * sr); click = np.zeros(n); click[:L] = 1.0; click[L:2 * L] = -1.0          # bipolar pulse
        crack = noise(hp(700)) * (0.6 * env(.0002, .004) + 0.4 * env(.0002, jit(.018, .026)))
        turb = 1.0 + 0.55 * noise(lp(70))                                                           # slow turbulence
        blast = noise(bp(1000 * k, 4000 * k)) * env(.002, jit(.034, .042)) * turb
        body = noise(bp(180 * k, 900 * k)) * env(.001, jit(.026, .034))
        low = sweep(150 * k, 72 * k, .020) * env(.0005, .028)
        mix = 1.5 * click + 1.5 * db(2) * crack + 1.25 * db(2) * blast + 0.8 * db(2) * body + 0.22 * low
        y = np.clip(1.2 * sat(mix, 3.0), -1.0, 1.0)                                                 # clipped on purpose
        outs = [y] * channels
    elif layer == 'kick':                                    # (b) body thump + (d) rocket kick
        d = jit(0.012, 0.019)
        f0, ts, h2 = 180 * k * jit(.94, 1.06), jit(.023, .031), jit(.2, .5)
        thump = (sweep(f0, 60 * k, ts) + h2 * sweep(2 * f0, 120 * k, ts, ph=jit(0, 1.5))) * env(.0008, jit(.036, .050))
        punch = noise(lp(2500)) * env(.0002, .003)
        motor = sweep(96 * k, 48 * k, .035, delay=d) * env(.006, jit(.036, .050), d)
        core = sat(1.0 * thump + 0.35 * punch + 0.5 * db(2) * motor, 2.2)
        fc = 450 * k + 1700 * k * np.exp(-np.maximum(t - d, 0) / jit(.040, .060))                   # 2.1 kHz -> 450 Hz
        wg = 0.6 * db(2)
        for c in range(channels):
            whoosh = swept_band(rng.standard_normal(n), fc, 1.3) * env(.008, .046, d)
            outs.append(core + wg * whoosh)
    else:                                                    # (f) early reflections + short diffuse wash
        src = noise(bp(150, 2600 * k)) * env(.0005, .011)
        m = int(0.045 * sr); wash_tau = jit(.045, .060)
        for c in range(channels):
            ir = np.zeros(int(0.115 * sr)); taps = np.sort(rng.uniform(0.0, 0.110, 14)); taps[0] = 0.0
            for tp in taps: ir[int(tp * sr)] += rng.choice([-1.0, 1.0]) * np.exp(-tp / 0.050) * jit(.6, 1.0)
            refl = np.convolve(src[:m], ir)[:n]; refl = np.pad(refl, (0, max(0, n - len(refl))))
            wash = noise(bp(250, 2800)) * env(.020, wash_tau)
            rumble = noise(bp(45, 170)) * env(.015, .060)
            outs.append((refl / np.abs(refl).max() + 0.40 * db(2) * wash + 0.45 * rumble) * np.minimum(t / 0.003, 1.0))
    fin = []
    for y in outs:
        y = dc_block(y); y = limit(y / np.abs(y).max(), 0.98)
        fade = int((0.040 if layer == 'tail' else 0.020) * sr)
        y[-fade:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade)))                            # raised cosine to zero
        fin.append(y)
    y = np.stack(fin, axis=1); y[-1] = 0.0; y *= BOLTER_PEAK[layer] / np.abs(y).max()
    return np.round(y * 32767.0).astype('<i2')


def bolter_media(bank):
    """-> [(stock media id, new media id, layer, variant, wem bytes)] in BOLTER_LAYERS order; channel count and sample
    rate follow the stock sample each one stands in for."""
    bk = bnk_parse(bank); idx = {i: (o, n) for i, o, n in bk['didx']}; do = bk['data'][0]; out = []
    for layer, ids in BOLTER_LAYERS:
        for v, sid in enumerate(ids):
            o, n = idx[sid]; tag, chn, sr, _ = bnk_wem_info(bank[do + o:do + o + n])
            assert tag == 0xFFFF and sr == 48000, 'stock sample is not 48 kHz Wwise Vorbis'
            out.append((sid, NEW_MEDIA_BASE + len(out), layer, v, pcm_wem(synth_bolter(layer, v, chn, sr), sr)))
    return out


def patch_bank(bank, wav_dir=None):
    """append the bolter media and repoint the SFX_01 pistol Sound objects. Returns the new bank bytes."""
    bk = bnk_parse(bank); c = bk['c']; b = bank
    assert hashlib.sha256(bank).hexdigest() == BANK_SHA256, 'Global.bnk is not the 1.6.0.2 original'
    ids = [i for i, _, _ in bk['didx']]; assert ids == sorted(ids) and max(ids) < NEW_MEDIA_BASE
    align = U('<I', b, c[b'BKHD'][0] + 12)[0] & 0xFFFF; assert align == 16
    assert all(o % align == 0 for _, o, _ in bk['didx']) and c[b'DATA'][0] % align == 0
    # the event -> switch -> SFX_01 route this patch relies on
    for ev in PISTOL_EVENTS:
        _, p, _ = bk['items'][(4, ev)]; assert b[p] == 1
        _, ap, _ = bk['items'][(3, U('<I', b, p + 1)[0])]; assert U('<HI', b, ap) == (0x0403, PISTOL_SWITCH), 'event route changed'
    _, sp_, ssz = bk['items'][(SWITCH, PISTOL_SWITCH)]
    assert struct.pack('<II', SFX01_STATE, 1) + struct.pack('<I', SFX01_ROOT) in b[sp_:sp_ + ssz], 'SFX_01 does not map to the expected node'
    assert bnk_parent(b, bk, SFX01_ROOT) == PISTOL_SWITCH
    media = bolter_media(bank); new_of = {sid: (nid, w) for sid, nid, _, _, w in media}
    assert (12 * len(media)) % align == 0, 'DIDX growth would break the 16-byte alignment of DATA'
    out = bytearray(bank); hits = {}
    for (t, iid) in bk['order']:
        if t != SOUND: continue
        codec, stream, src, msz, bits, p = bnk_sound(b, bk, iid)
        if src in new_of and bnk_under(b, bk, iid, SFX01_ROOT):
            assert codec == CODEC_VORBIS and stream == 0 and b[p + 15] == 0, ('unexpected Sound', iid)
            nid, w = new_of[src]; struct.pack_into('<IBII', out, p, CODEC_PCM, 0, nid, len(w)); hits.setdefault(src, []).append(iid)
    assert sorted(hits) == sorted(new_of) and all(len(v) == 2 for v in hits.values()), 'expected each sample twice (menu + gameplay)'
    do, dn = c[b'DATA']; xo, xn = c[b'DIDX']
    new_idx = b''; blob = b''; end = dn
    for sid, nid, layer, v, w in media:
        pad = -end % align; blob += b'\0' * pad + w; new_idx += struct.pack('<III', nid, end + pad, len(w)); end += pad + len(w)
    head = bytes(out[:xo - 4]) + struct.pack('<I', xn + len(new_idx)) + bytes(out[xo:xo + xn]) + new_idx
    res = head + b'DATA' + struct.pack('<I', end) + bytes(out[do:do + dn]) + blob + bytes(out[do + dn:])
    assert len(res) == len(bank) + len(new_idx) + len(blob)
    if wav_dir:                                              # plain .wav copies to audition on the desktop
        import wave, numpy as np
        os.makedirs(wav_dir, exist_ok=True); layers = {}
        for sid, nid, layer, v, w in media:
            tag, chn, sr, ck = bnk_wem_info(w); o, n = ck[b'data']
            with wave.open(os.path.join(wav_dir, 'bolter_%s_%d.wav' % (layer, v)), 'wb') as wf:
                wf.setnchannels(chn); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(w[o:o + n])
            layers[(layer, v)] = np.frombuffer(w[o:o + n], '<i2').reshape(-1, chn).astype(float).mean(axis=1)
        def shot(v, at, mix):                                # one shot as the game schedules it (BOLTER_DELAY / _GAIN_DB)
            for layer in BOLTER_DELAY:
                x = layers[(layer, 0 if layer == 'trigger' else v)]; q = int((at + BOLTER_DELAY[layer]) * 48000)
                mix[q:q + len(x)] += x[:len(mix) - q] * 10 ** (BOLTER_GAIN_DB[layer] / 20)
        for name, shots in (('bolter_mix_preview.wav', [(0, 0.0)]),
                            ('bolter_rapid_preview.wav', [((7 * i + 3) % 5, 0.125 * i) for i in range(12)])):
            mix = np.zeros(int((shots[-1][1] + 0.45) * 48000))
            for v, at in shots: shot(v, at, mix)
            mix *= 30000.0 / np.abs(mix).max()               # the game's bus levels and limiter are not modelled
            with wave.open(os.path.join(wav_dir, name), 'wb') as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(48000); wf.writeframes(mix.astype('<i2').tobytes())
    print('bank: %d PCM media appended (ids %d..%d, %d bytes), %d Sound objects of pistol set SFX_01 repointed, bank %d -> %d bytes'
          % (len(media), media[0][1], media[-1][1], len(blob), sum(len(v) for v in hits.values()), len(bank), len(res)))
    return res


# ------------------------------------------------------------------ OBB (zip) rewrite: replace STORED entries
def rewrite_obb(obb, out_path, repl):
    """copy the zip `obb` to `out_path`, replacing the STORED entries named in repl = {name: file path}. Everything else
    (local headers, extra fields, order, central directory fields) is copied byte for byte; only offsets move."""
    import zlib
    src = open(obb, 'rb'); size = os.path.getsize(obb)
    src.seek(size - 22); eocd = src.read(22); assert eocd[:4] == b'PK\x05\x06', 'zip comment/zip64 not supported'
    n, cdsize, cdoff = U('<HII', eocd, 10)
    src.seek(cdoff); cd = src.read(cdsize); ents = []; p = 0
    for _ in range(n):
        assert cd[p:p + 4] == b'PK\x01\x02'
        nl, el, cl = U('<HHH', cd, p + 28); rec = bytearray(cd[p:p + 46 + nl + el + cl]); ents.append(rec); p += len(rec)
    off = lambda r: U('<I', r, 42)[0]
    name = lambda r: bytes(r[46:46 + U('<H', r, 28)[0]]).decode('utf8')
    assert set(repl) <= {name(r) for r in ents}, 'entry to replace not found'
    by_off = sorted(ents, key=off); bounds = [off(r) for r in by_off] + [cdoff]
    with open(out_path, 'wb') as out:
        def copy(f, start, length):
            f.seek(start)
            while length:
                blk = f.read(min(length, 1 << 24)); assert blk; out.write(blk); length -= len(blk)
        assert bounds[0] == 0
        for r, start, nxt in zip(by_off, bounds, bounds[1:]):
            new_off = out.tell()
            if name(r) in repl:
                method, flags = U('<H', r, 10)[0], U('<H', r, 8)[0]
                assert method == 0 and not flags & 8, 'expected a STORED entry without data descriptor'
                src.seek(start); lh = bytearray(src.read(30)); nl, el = U('<HH', lh, 26); tail = src.read(nl + el)
                assert start + 30 + nl + el + U('<I', r, 20)[0] == nxt, 'unexpected bytes after the entry'
                path = repl[name(r)]; nsize = os.path.getsize(path); crc = 0; assert nsize < 0xFFFFFFFF
                with open(path, 'rb') as nf:
                    for blk in iter(lambda: nf.read(1 << 24), b''): crc = zlib.crc32(blk, crc)
                    lh[14:26] = struct.pack('<III', crc, nsize, nsize); r[16:28] = struct.pack('<III', crc, nsize, nsize)
                    out.write(lh); out.write(tail); copy(nf, 0, nsize)
            else:
                copy(src, start, nxt - start)
            r[42:46] = struct.pack('<I', new_off)
        new_cdoff = out.tell(); newcd = b''.join(bytes(r) for r in ents)
        out.write(newcd); out.write(eocd[:12] + struct.pack('<II', len(newcd), new_cdoff) + eocd[20:])
    print('wrote %s (%d bytes, %+d), replaced %s' % (out_path, os.path.getsize(out_path), os.path.getsize(out_path) - size, sorted(repl)))


# ------------------------------------------------------------------ loose files (a game installed as a folder)
MANIFEST_NAME = 'gunkata-manifest.json'


class LooseData:
    """The serialized files of a game folder, opened one by one and shaped like an opened data.unity3d: `.files` is
    {name: SerializedFile} and each file's `.parent` is this object, which is all the kit's steps use.
    With `overlay`, a file that exists in that folder is read from there instead (the patched files of a build)."""

    def __init__(self, game_dir, overlay=None):
        import UnityPy
        self.files, self.envs, self.sources = {}, [], {}
        data_dir = P.container('data_folder')
        overlays = [o for o in (overlay if isinstance(overlay, (list, tuple)) else [overlay]) if o]    # later ones win
        for name in P.container('data', 'files'):
            rel = '%s/%s' % (data_dir, name); path = os.path.join(game_dir, data_dir, name)
            for o in overlays:
                if os.path.isfile(os.path.join(o, data_dir, name)): path = os.path.join(o, data_dir, name)
            env = UnityPy.load(path); f = env.file; assert hasattr(f, 'objects') and f.name == name, (name, 'is not a serialized file')
            f.parent = self; self.files[name] = f; self.envs.append(env); self.sources[rel] = path


def original_path(game_dir, rel, originals=None):
    """where the original of `rel` is read from: the saved original in `originals` (the files folder of a backup, for a
    game folder that holds a Gunkata build) when it is there, else the game folder."""
    saved = os.path.join(originals, *rel.split('/')) if originals else None
    return saved if saved and os.path.isfile(saved) else os.path.join(game_dir, *rel.split('/'))


def loose_originals(game_dir, originals=None):
    """Every file the description lists has the recorded sha256: the folder (with the saved originals in `originals`
    standing in for the files a patch replaced) holds the original files of this build.
    -> {relative path: (sha256, bytes)}"""
    out = {}
    for rel, want in sorted(P.container('files').items()):
        path = original_path(game_dir, rel, originals); assert os.path.isfile(path), '%s is missing from the game folder' % rel
        got = sha256(path)
        assert got == want['sha256'], '%s is not the original file of %s (sha256 %s)' % (rel, P.id, got)
        out[rel] = (got, os.path.getsize(path))
    return out


def _outside(game_dir, out_dir):
    g, o = os.path.realpath(game_dir), os.path.realpath(out_dir)
    assert o != g and not (o + os.sep).startswith(g + os.sep) and not (g + os.sep).startswith(o + os.sep), \
        'the output folder must be outside the game folder: the kit never writes into a game folder'


def cmd_build_loose(a):
    """a.obb = the game folder (only read), a.out = an empty folder OUTSIDE it. Writes the files that change, at
    their paths relative to the game folder, and gunkata-manifest.json: which files, with the sha256 and size each
    has before and after. Nothing else is copied, and nothing is written to the game folder."""
    import json
    game, out = os.path.abspath(a.obb), os.path.abspath(a.out)
    assert os.path.isdir(game), '%s is not a folder' % game
    _outside(game, out); originals = getattr(a, 'originals', None)
    if originals: _outside(originals, out)
    pm = import_meshpatch(a.meshpatch); os.makedirs(out, exist_ok=True)
    before = loose_originals(game, originals)
    bf = LooseData(game, overlay=originals)
    found = platforms.crosscheck(P, bf.files)
    print('build description %s: %d objects found by name, %d through their GameObject, %d told apart by id only, '
          '%d in a file that is not opened; %d script classes; all agree with the recorded ids'
          % (P.id, found['by_name'], found['by_owner'], found['pinned'], found['absent_file'], found['scripts']))
    blocks, ledger = apply_steps(pm, bf, None, a, list(a.packs))
    print('new pathIDs in %s: %s' % (SA1, '; '.join('%s %d..%d' % b for b in blocks)))
    data_dir = P.container('data_folder'); written = {}
    for name, f in bf.files.items():
        if not getattr(f, 'is_changed', False): continue
        rel = '%s/%s' % (data_dir, name); assert rel in before, (rel, 'changed, but the description does not list it as a file the kit replaces')
        path = os.path.join(out, *rel.split('/')); os.makedirs(os.path.dirname(path), exist_ok=True)
        t = time.time(); data = f.save()
        with open(path, 'wb') as fh: fh.write(data)
        print('saved %s  %d bytes  %.1fs' % (rel, len(data), time.time() - t)); written[rel] = path
    if not a.no_sound:
        with open(original_path(game, BANK_NAME, originals), 'rb') as fh: bank = fh.read()
        if build_guns(a): nb = import_gun().add_sound_sets(bank, build_guns(a))
        else: nb = patch_bank(bank, None)
        path = os.path.join(out, *BANK_NAME.split('/')); os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh: fh.write(nb)
        written[BANK_NAME] = path
    manifest = {'format': 1, 'tool': 'gunkata-modkit', 'build': P.id, 'game_version': P.doc['game']['version'],
                'note': 'The files of the game this build replaces, relative to the game folder. Every other file of the game is unchanged.',
                'files': {rel: {'before': {'sha256': before[rel][0], 'bytes': before[rel][1]},
                                'after': {'sha256': sha256(path), 'bytes': os.path.getsize(path)}} for rel, path in sorted(written.items())}}
    with open(os.path.join(out, MANIFEST_NAME), 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True); fh.write('\n')
    for rel, entry in manifest['files'].items():
        print('changed %s: %d -> %d bytes, sha256 %s' % (rel, entry['before']['bytes'], entry['after']['bytes'], entry['after']['sha256']))
    after = loose_originals(game, originals); assert after == before, 'a file of the game folder changed while building'
    print('built', out, '(%d files; the game folder was only read)' % len(written))
    return ledger


def open_loose_pair(a):
    """verify, loose files: the manifest against both folders. -> (A, B, bank_old, bank_new)"""
    import json
    game, out = os.path.abspath(a.obb), os.path.abspath(a.out); _outside(game, out); originals = getattr(a, 'originals', None)
    before = loose_originals(game, originals)
    with open(os.path.join(out, MANIFEST_NAME), encoding='utf-8') as fh: manifest = json.load(fh)
    assert manifest.get('build') == P.id, ('the manifest is of another build', manifest.get('build'))
    have = sorted(os.path.relpath(os.path.join(d, n), out).replace(os.sep, '/') for d, _, ns in os.walk(out) for n in ns)
    assert have == sorted(list(manifest['files']) + [MANIFEST_NAME]), ('the output folder holds other files than the manifest lists', have)
    for rel, entry in manifest['files'].items():
        path = os.path.join(out, *rel.split('/'))
        assert rel in before and (entry['before']['sha256'], entry['before']['bytes']) == before[rel], (rel, 'was not built from this original')
        assert (sha256(path), os.path.getsize(path)) == (entry['after']['sha256'], entry['after']['bytes']), (rel, 'is not the file the manifest records')
    data_dir = P.container('data_folder')
    data = sorted(rel for rel in manifest['files'] if rel != BANK_NAME)
    assert set(data) <= {'%s/%s' % (data_dir, SA1), '%s/%s' % (data_dir, LV1), '%s/%s' % (data_dir, RES)}, data
    print('folder: %d files replaced (%s), each built from the recorded original and equal to the manifest; nothing else in the output'
          % (len(manifest['files']), ', '.join(sorted(manifest['files']))))
    bank_old = bank_new = None
    if BANK_NAME in manifest['files']:
        with open(original_path(game, BANK_NAME, originals), 'rb') as fh: bank_old = fh.read()
        with open(os.path.join(out, *BANK_NAME.split('/')), 'rb') as fh: bank_new = fh.read()
    return LooseData(game, overlay=originals), LooseData(game, overlay=[originals, out]), bank_old, bank_new


# ------------------------------------------------------------------ build
def apply_boltgun(pm, bf, data_path, obj):
    """run pw_meshpatch.cmd_replace unchanged on the bundle that is already open (its load/save are stubbed so the
    other additions land in the same single save)."""
    keep = pm.load, pm.save
    pm.load = lambda p: (None, bf); pm.save = lambda b, out: None
    try:
        pm.cmd_replace(argparse.Namespace(bundle=data_path, pid=BOLT_MESH, file=SA1, obj=obj, out=None, bone=0,
                                          bone_map='magazine=0,default=2', no_flip=True, uv_default='0,1'))
    finally:
        pm.load, pm.save = keep


def build_guns(a):
    """the kit guns a build puts into the gun case (pw_gun.GUNS): none (the boltgun replaces the default pistol),
    the Boltgun alone (--gun-entry) or all of them (--gun-case), and with a.saber_test_variants (a headset test aid)
    the Laser Sword's test variants after them (pw_gun.SABER_TEST_VARIANTS)."""
    entry, case = bool(getattr(a, 'gun_entry', False)), bool(getattr(a, 'gun_case', False))
    return import_gun().guns_for(entry, case, bool(getattr(a, 'saber_test_variants', False))) if entry or case else []


def apply_steps(pm, bf, data, a, packs):
    """everything the kit puts into the opened bundle, in its one order: the base steps (boltgun mesh on the pistol,
    obstacle set "Hidden", Flat and Paint prop materials), then the asset packs, then the guns of the gun case, if
    the build has any (then the default pistol keeps its own mesh), then, with a.menus_on_top, the menus drawn in
    front of scenery (pw_menus: stock objects of resources.assets and level1 change, nothing is added).
    -> (blocks = [(label, first pathID, last pathID)], ledger of pw_packs.apply)"""
    guns = build_guns(a)
    assert not (guns and a.no_boltgun), 'a gun-case build has the boltgun as its own gun; drop --no-boltgun'
    if not a.no_boltgun and not guns: apply_boltgun(pm, bf, data, a.boltgun)
    # every step below appends objects to sharedassets1 at max(pathID) + 1 as it stands when the step runs, so the
    # steps cannot collide in any order; this is asserted per step (one contiguous block above everything before it)
    sa1 = bf.files[SA1]; blocks = []; ledger = []

    def step(label, fn):
        before = set(sa1.objects); top = max(before); fn(bf)
        new = sorted(set(sa1.objects) - before)
        assert new and new[0] == top + 1 and new == list(range(new[0], new[-1] + 1)) and before <= set(sa1.objects), \
            ('pathID allocation of step', label)
        blocks.append((label, new[0], new[-1]))
    step('obstacle set Hidden', add_hidden_obstacle_set)
    step('Flat materials', add_flat_materials)
    step('Paint materials', add_paint_materials)
    if packs:                                                # enemy sets with their shots and deaths, prop materials: all pack data
        step('packs %s' % ', '.join(sorted(p.id for p in packs)), lambda bf: ledger.extend(import_packs().apply(bf, packs)))
        assert (blocks[-1][1], blocks[-1][2]) == (min(l[2] for l in ledger), max(l[3] for l in ledger))
    for gun in guns:                                         # each as its own gun-case entry; Glock and SFX_01 stay stock
        G = import_gun()
        step('gun entry %s' % gun['name'], lambda bf, gun=gun: G.add_gun_entry(bf, obj=a.boltgun, gun=gun, sound=not a.no_sound))
    if getattr(a, 'forgiving_deflector', False):             # opt-in, global: the Deflector modifier's catch settings
        import_gun().apply_forgiving_deflector(bf)
    if getattr(a, 'menus_on_top', False):
        MN = import_menus()
        assert MN.available(), 'menus_on_top is not available on %s: %s' % (P.id, MN.SECTION.get('why'))
        before = set(sa1.objects); MN.apply(bf); assert set(sa1.objects) == before, 'menus_on_top added objects'
    return blocks, ledger


def cmd_build(a):
    """a.packs = the asset packs to apply (packs.Pack objects, already read and checked); a.opaque_see_through: the
    see-through prop materials as opaque stand-ins (default off)."""
    with see_through_option(a):
        return cmd_build_loose(a) if CONTAINER == 'loose-files' else _cmd_build_obb(a)


def _cmd_build_obb(a):
    for p in (a.obb, a.out):
        ap = os.path.realpath(p)
        assert a.out != a.obb
        assert '/PistolWhipBolterMod/patched/' not in os.path.realpath(a.out) and '/PistolWhipBolterMod/original/' not in os.path.realpath(a.out), 'refusing to write there'
    pm = import_meshpatch(a.meshpatch)
    os.makedirs(a.work, exist_ok=True); os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    data = extract_data(a.obb, os.path.join(a.work, 'orig', 'data.unity3d'))
    got = sha256(data)
    assert got == DATA_SHA256 or a.force, 'data.unity3d is not the 1.6.0.2 original (sha256 %s); --force to try anyway' % got
    env, bf = pm.load(data)
    # every object the description names is found again in this file by its class and name; a recorded id that is
    # not the object of that name stops the build here, before anything is changed
    found = platforms.crosscheck(P, bf.files)
    print('build description %s: %d objects found by name, %d through their GameObject, %d told apart by id only, '
          '%d in a file that is not in this container; %d script classes; all agree with the recorded ids'
          % (P.id, found['by_name'], found['by_owner'], found['pinned'], found['absent_file'], found['scripts']))
    blocks, ledger = apply_steps(pm, bf, data, a, list(a.packs))
    print('new pathIDs in %s: %s' % (SA1, '; '.join('%s %d..%d' % b for b in blocks)))
    new_data = os.path.join(a.work, 'new', 'data.unity3d'); os.makedirs(os.path.dirname(new_data), exist_ok=True)
    pm.save(bf, new_data)
    repl = {DATA_NAME: new_data}
    if not a.no_sound:
        with zipfile.ZipFile(a.obb) as z: bank = z.read(BANK_NAME)
        new_bank = os.path.join(a.work, 'new', 'Global.bnk')
        if build_guns(a): nb = import_gun().add_sound_sets(bank, build_guns(a))
        else: nb = patch_bank(bank, os.path.join(a.work, 'bolter_wav'))
        with open(new_bank, 'wb') as f: f.write(nb)
        repl[BANK_NAME] = new_bank
    rewrite_obb(a.obb, a.out, repl)
    print('built', a.out, 'sha256', sha256(a.out))
    return ledger


# ------------------------------------------------------------------ verify
def verify_bank(old, new):
    """the patched Global.bnk against the stock one: structure, every stock byte, every repointed Sound, every new wem."""
    import numpy as np
    assert hashlib.sha256(old).hexdigest() == BANK_SHA256
    A, B = bnk_parse(old), bnk_parse(new); ca, cb = A['c'], B['c']
    assert old[ca[b'BKHD'][0]:ca[b'BKHD'][0] + ca[b'BKHD'][1]] == new[cb[b'BKHD'][0]:cb[b'BKHD'][0] + cb[b'BKHD'][1]]
    na = len(A['didx']); media = bolter_media(old)
    assert B['didx'][:na] == A['didx'] and len(B['didx']) == na + len(media), 'stock media index changed'
    assert new[cb[b'DATA'][0]:cb[b'DATA'][0] + ca[b'DATA'][1]] == old[ca[b'DATA'][0]:ca[b'DATA'][0] + ca[b'DATA'][1]], 'stock media bytes changed'
    assert cb[b'DATA'][0] % 16 == 0 and A['order'] == B['order'] and cb[b'HIRC'][1] == ca[b'HIRC'][1]
    ids = [i for i, _, _ in B['didx']]; assert ids == sorted(ids) and len(set(ids)) == len(ids)
    idx = {i: (o, n) for i, o, n in B['didx']}; do, dn = cb[b'DATA']; spans = sorted((o, o + n) for _, o, n in B['didx'])
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])) and spans[-1][1] == dn and all(o % 16 == 0 for o, _ in spans)
    for (sid, nid, layer, v, w), (i, o, n) in zip(media, B['didx'][na:]):
        got = new[do + o:do + o + n]; assert i == nid and got == w, 'new media differs from the synthesis'
        tag, chn, sr, ck = bnk_wem_info(got); so, sn = idx[sid]; _, chn0, sr0, _ = bnk_wem_info(old[ca[b'DATA'][0] + so:ca[b'DATA'][0] + so + sn])
        fo, fn = ck[b'fmt ']; po, pn = ck[b'data']
        assert (tag, chn, sr, fn) == (0xFFFE, chn0, sr0, 24) and U('<IHHH', got, fo + 8) == (sr * chn * 2, chn * 2, 16, 6)
        assert pn % (chn * 2) == 0 and po % 16 == 0 and po + pn == len(got)
        x = np.frombuffer(got[po:po + pn], '<i2').astype(float) / 32768.0
        # no DC, silent last frame, and the whole shot over within 0.4 s of the trigger
        assert abs(x.mean()) < 1e-3 and not x[-chn:].any() and np.abs(x[-48 * chn:]).max() < 0.01, 'DC or a click at the end'
        assert BOLTER_DELAY[layer] + pn / (chn * 2) / sr <= 0.40 and abs(np.abs(x).max() - BOLTER_PEAK[layer]) < 1e-3
        print('  media %d (%s %d, stands in for %d): PCM16 %d ch %d Hz, %.3f s, peak %.2f, rms %.3f, %d bytes'
              % (nid, layer, v, sid, chn, sr, pn / (chn * 2) / sr, np.abs(x).max(), np.sqrt((x ** 2).mean()), n))
    new_of = {sid: nid for sid, nid, _, _, _ in media}; changed = []; sounds = 0
    for key in A['order']:
        (t, pa, sz), (_, pb, szb) = A['items'][key], B['items'][key]; assert sz == szb
        a_, b_ = old[pa - 9:pa + sz], new[pb - 9:pb + sz]
        if t == SOUND:
            codec, stream, src, msz, bits, _ = bnk_sound(new, B, key[1]); sounds += 1
            if stream == 0 and codec in (CODEC_VORBIS, CODEC_PCM):
                assert src in idx and idx[src][1] == msz, ('Sound %d: in-memory size does not match the media index' % key[1])
                tag = U('<H', new, do + idx[src][0] + 20)[0]; assert tag == {CODEC_VORBIS: 0xFFFF, CODEC_PCM: 0xFFFE}[codec], 'codec id does not match the wem'
        if a_ != b_:
            assert t == SOUND and a_[:9] == b_[:9] and a_[22:] == b_[22:], ('unexpected HIRC change', key)
            c0, s0, src0, m0, bits0, _ = bnk_sound(old, A, key[1]); c1, s1, src1, m1, bits1, _ = bnk_sound(new, B, key[1])
            assert (c0, c1, s0, s1, bits0) == (CODEC_VORBIS, CODEC_PCM, 0, 0, bits1) and src1 == new_of[src0]
            assert bnk_under(new, B, key[1], SFX01_ROOT) and bnk_parent(new, B, SFX01_ROOT) == PISTOL_SWITCH
            changed.append(key[1])
    assert len(changed) == 2 * len(media), len(changed)
    # nothing outside the SFX_01 branch may reach the new media, and nothing inside it may still play the stock shot
    stock_shot = set(new_of)
    for key in B['order']:
        if key[0] != SOUND: continue
        codec, stream, src, msz, bits, _ = bnk_sound(new, B, key[1]); inside = bnk_under(new, B, key[1], SFX01_ROOT)
        assert (src >= NEW_MEDIA_BASE and src in idx) == (key[1] in changed) and not (inside and src in stock_shot)
    print('bank: version 140, chunks BKHD/DIDX/DATA/HIRC, %d stock media and all stock DATA bytes identical, %d PCM media appended;'
          % (na, len(media)))
    print('      HIRC: %d items, %d Sound objects checked against the media index, %d repointed (all under node %d = pistol '
          'SFX_01), every other item byte-identical' % (len(A['order']), sounds, len(changed), SFX01_ROOT))


# ------------------------------------------------------------------ verify (fresh reload of the produced OBB)
def cmd_verify(a):
    """a.opaque_see_through: the build was made with that option (the record beside it says so)."""
    with see_through_option(a):
        return _cmd_verify(a)


def _cmd_verify(a):
    import UnityPy
    t = time.time()
    if CONTAINER == 'loose-files':
        A, B, bank_old, bank_new = open_loose_pair(a); od = None
    else:
        with zipfile.ZipFile(a.obb) as zo, zipfile.ZipFile(a.out) as zn:
            io, inn = zo.infolist(), zn.infolist()
            assert [i.filename for i in io] == [i.filename for i in inn], 'entry list differs'
            diff = [x.filename for x, y in zip(io, inn) if (x.CRC, x.file_size, x.compress_type) != (y.CRC, y.file_size, y.compress_type)]
            assert sorted(diff) in ([DATA_NAME], sorted([DATA_NAME, BANK_NAME])), diff
            bad = zn.testzip(); assert bad is None, bad
            bank_old, bank_new = (zo.read(BANK_NAME), zn.read(BANK_NAME)) if BANK_NAME in diff else (None, None)
        print('zip: %d entries, same names/order, CRC test OK, only %s differ' % (len(io), diff))
        od = os.path.join(a.work, 'orig', 'data.unity3d')
        if not os.path.exists(od) or sha256(od) != DATA_SHA256: extract_data(a.obb, od)
        nd = extract_data(a.out, os.path.join(a.work, 'verify', 'data.unity3d'))
        A = list(UnityPy.load(od).files.values())[0]; B = list(UnityPy.load(nd).files.values())[0]
    assert list(A.files) == list(B.files)
    changed, added = {}, {}
    for fn, fa in A.files.items():
        fb = B.files[fn]
        if not hasattr(fa, 'objects'):
            assert bytes(fa.bytes) == bytes(fb.bytes), fn + ' differs'; continue
        assert ext_names(fa) == ext_names(fb) and len(fa.types) == len(fb.types), fn
        assert not set(fa.objects) - set(fb.objects), 'objects lost in ' + fn
        for pid, o in fa.objects.items():
            n = fb.objects[pid]
            assert (o.type_id, o.class_id) == (n.type_id, n.class_id)
            if o.get_raw_data() != n.get_raw_data(): changed.setdefault(fn, []).append((pid, o.type.name))
        added[fn] = sorted(set(fb.objects) - set(fa.objects))
    print('existing objects changed:', {k: v for k, v in changed.items()})
    print('objects added:', {k: (len(v), v[0], v[-1]) for k, v in added.items() if v})
    # allowed edits: the two list objects, the gun mesh, and the SkinnedMeshRenderer bounds pw_meshpatch refreshes;
    # with menus_on_top, the rigs' overlay cameras (resources.assets) and the menu objects (level1), field by field
    menus = bool(getattr(a, 'menus_on_top', False))
    assert set(changed) <= ({SA1, LV1, RES} if menus else {SA1, LV1}), ('stock objects changed in', sorted(changed))
    allowed = {(SA1, LEVEL_ASSET_DB), (SA1, BOLT_MESH), (LV1, SCENE_APPEARANCE)}
    # packs with enemy sets grow EnemyDB and RagdollDB: both or neither. Nothing else of the game changes for a pack:
    # its shots and deaths edit EnemyDB (the new sets' entries, appended pool sizes) and objects the pack itself added
    packs = list(a.packs); PX = import_packs(); M = import_marine(); F = import_fx()
    pack_dbs = {(SA1, M.ENEMY_DB), (SA1, M.RAGDOLL_DB)}
    hit = pack_dbs & {(SA1, pid) for pid, _ in changed.get(SA1, [])}
    assert hit == (pack_dbs if PX.has_enemy_sets(packs) else set()), ('EnemyDB / RagdollDB changed, or did not, against the pack list', hit)
    allowed |= hit
    G = import_gun(); guns = G.guns_in(B); has_gun = bool(guns)
    assert guns in ([], G.GUNS[:1], G.GUNS, G.ALL_GUNS), ('not a set of guns the kit builds', [g['name'] for g in guns])
    if has_gun:                                              # --gun-entry / --gun-case: Glock mesh and every renderer stay stock
        allowed.discard((SA1, BOLT_MESH))
        gun_ids, gun_changed = G.verify_gun_entry(A, B, set(added[SA1])); allowed |= set(gun_changed)
        assert not any(tn == 'SkinnedMeshRenderer' for l in changed.values() for _, tn in l), 'a stock renderer changed'
    else:
        gun_ids = set()
    deflector = G.verify_deflector(A, B)
    if deflector: allowed.add((SA1, G.DEFLECTOR['object']))
    if bank_new and has_gun: G.verify_sound_sets(bank_old, bank_new, guns)
    elif bank_new: verify_bank(bank_old, bank_new)
    else: print('bank: Global.bnk is the stock file (built with --no-sound)')
    menu_ids = import_menus().verify(A, B, changed, menus); allowed |= menu_ids
    for fn, lst in changed.items():
        for pid, tn in lst:
            assert (fn, pid) in allowed or tn == 'SkinnedMeshRenderer' and fn != RES, ('unexpected change', fn, pid, tn)
    assert all(k in [(fn, pid) for fn, l in changed.items() for pid, _ in l] for k in allowed)
    assert not any(v for k, v in added.items() if k != SA1)

    f = B.files[SA1]; new_ids = set(added[SA1])
    # --- obstacle sets
    old = parse_level_asset_db(A.files[SA1].objects[LEVEL_ASSET_DB].get_raw_data())
    new = parse_level_asset_db(f.objects[LEVEL_ASSET_DB].get_raw_data())
    assert [s[:2] for s in new['sets'][:15]] == [s[:2] for s in old['sets']], 'stock sets moved or changed'
    name, slots = new['sets'][15][:2]; assert name == NEW_SET and len(new['sets']) == 16
    rocks = old['sets'][3][1]
    print('obstacleSets: %s' % [s[0] for s in new['sets']])
    labels = ['sidestep', 'sidestep.b', 'limboTall', 'limboTall.noBar', 'limboShort', 'limboShort.noBar', 'wall', 'wall.b',
              'tunnelTall', 'tunnelTall.noBar', 'tunnelShort', 'tunnelShort.noBar']
    seen = set(); tot = dict(objs=0, mr=0, col=0, rise=0, killer=0); hidden_ids = set()
    for lab, (fid, pid), (_, opid) in zip(labels, slots, rocks):
        if not pid: assert not opid; continue
        assert fid == 0 and pid in new_ids and opid not in new_ids
        ids = collect_prefab(f, pid); inside = set(ids); assert inside <= new_ids
        oids = collect_prefab(A.files[SA1], opid); assert len(oids) == len(ids)
        g = f.objects[pid].read_typetree()
        kinds = []
        for i in ids:
            o = f.objects[i]; tn = o.type.name; raw = o.get_raw_data()
            if tn == 'MonoBehaviour':
                (gf, gp), en, script, _, body = mb_head(raw); assert gf == 0 and gp in inside and en == 1
                refs = [U('<iq', raw, p) for p in range(body, len(raw) - 11, 4)]
                refs = [r for r in refs if r[0] == 0 and (r[1] in inside or r[1] in set(oids))]
                assert all(r[1] in inside for r in refs), 'clone script still points at the original prefab'
                osrc = A.files[SA1].objects[oids[ids.index(i)]].get_raw_data()
                assert mb_head(osrc)[2] == script and len(osrc) == len(raw)
                tgt = [f.objects[r[1]].type.name for r in refs]
                if 'BoxCollider' in tgt: tot['killer'] += 1; kinds.append('PlayerKiller->%d colliders' % len(tgt))
                elif 'Transform' in tgt: tot['rise'] += 1; kinds.append('DynamicObstacleRise->%d targets' % len(tgt))
            else:
                d = o.read_typetree()

                def chk(pp):
                    if pp['m_FileID'] == 0 and pp['m_PathID']:
                        assert pp['m_PathID'] in f.objects, 'dangling PPtr'
                        assert pp['m_PathID'] in inside or pp['m_PathID'] not in new_ids
                        assert pp['m_PathID'] not in set(oids), 'clone points at the original prefab'
                walk_pptrs(d, chk)
                if tn != 'GameObject': assert d['m_GameObject']['m_PathID'] in inside
                if tn == 'GameObject':
                    for c in d['m_Component']:
                        co = f.objects[c['component']['m_PathID']]; cr = co.get_raw_data()
                        gp = U('<iq', cr, 0)[1] if co.type.name == 'MonoBehaviour' else co.read_typetree()['m_GameObject']['m_PathID']
                        assert gp == i, 'component does not point back at its GameObject'
                if tn == 'MeshRenderer': assert d['m_Enabled'] in (False, 0); tot['mr'] += 1
                if tn == 'BoxCollider': assert d['m_Enabled'] in (True, 1); tot['col'] += 1
        if pid not in seen:
            assert not inside & hidden_ids, 'Hidden prefabs share objects'
            seen.add(pid); tot['objs'] += len(ids); hidden_ids |= inside
            print('  %-17s GameObject pathID %d  %-34s %3d objects  %s' % (lab, pid, g['m_Name'], len(ids), ', '.join(kinds)))
        else:
            print('  %-17s GameObject pathID %d  (same prefab as above)' % (lab, pid))
    assert tot['objs'] == len(hidden_ids)
    print('  totals: %(objs)d cloned objects, %(mr)d MeshRenderers all disabled, %(col)d BoxColliders enabled' % tot)
    # --- materials
    lv = B.files[LV1]; live, end = parse_live_materials(lv.objects[SCENE_APPEARANCE].get_raw_data())
    olive, _ = parse_live_materials(A.files[LV1].objects[SCENE_APPEARANCE].get_raw_data())
    kit_mats = 36 + len(FLAT_COLOURS) + len(PAINT_COLOURS); pack_mats = [x for p in PX.PK.apply_order(packs) for k in PX.PK.PROP_KIND_ORDER for x in p.prop_materials if x['kind'] == k]
    assert live[:36] == olive and len(live) == kit_mats + len(pack_mats)
    sid = file_id(lv, SA1); names = []; mat_ids = {p for (_, mp), (_, lp), _ in live[36:kit_mats] for p in (mp, lp)}
    assert len(mat_ids) == N_NEW_MATERIAL_OBJECTS and all(f.objects[p].type.name == 'Material' for p in mat_ids)
    for (mf, mp), (lf, lp), props in live:
        ff = B.files[ext_names(lv)[lf - 1]]; names.append(ff.objects[lp].read_typetree()['m_Name'])
    nf = 36 + len(FLAT_COLOURS)
    for ((mf, mp), (lf, lp), props), (cname, rgb) in zip(live[36:nf], FLAT_COLOURS):
        assert mf == lf == sid and mp in new_ids and lp in new_ids and props == []
        for pid in (mp, lp):
            d = f.objects[pid].read_typetree(); sh = d['m_Shader']
            assert (ext_names(f)[sh['m_FileID'] - 1], sh['m_PathID']) == GLOW_SHADER
            col = dict(d['m_SavedProperties']['m_Colors'])['_Color']
            assert all(abs(col[k] - v) < 1e-6 for k, v in zip('rgb', rgb))
        print('  material "%s" live pathID %d ref pathID %d  _Color %s  shader globalgamemanagers.assets#102 (HighEnd/Glow)'
              % (f.objects[lp].read_typetree()['m_Name'], lp, mp, rgb))
    assert names[36:nf] == ['(DoNotEdit)LiveMat_Flat_' + c for c, _ in FLAT_COLOURS]
    # shaded paints: same shader/keywords/textures/values as stock LiveMat_Props_NoDistortion except the three colours
    res_b = B.files[RES]; src_pair = [x for x in olive if x[1] == (file_id(lv, RES), LIVE_PROPS_ND)][0][:2]
    flat = lambda d: dict([(k, v) for k, v in d['m_SavedProperties']['m_Floats']] + [(k, tuple(v[c] for c in 'rgba')) for k, v in d['m_SavedProperties']['m_Colors']])
    for ((mf, mp), (lf, lp), props), (cname, rgb) in zip(live[nf:kit_mats], PAINT_COLOURS):
        assert mf == lf == sid and mp in new_ids and lp in new_ids and props == []
        for pid, (sfid, spid), nm in zip((mp, lp), src_pair, ('RefMat_Paint_', '(DoNotEdit)LiveMat_Paint_')):
            d = f.objects[pid].read_typetree(); sh = d['m_Shader']; assert d['m_Name'] == nm + cname
            s0 = B.files[ext_names(lv)[sfid - 1]].objects[spid].read_typetree()
            assert (ext_names(f)[sh['m_FileID'] - 1], sh['m_PathID']) == PROPS_SHADER and d['m_ValidKeywords'] == PAINT_KEYWORDS == s0['m_ValidKeywords']
            assert all(d[k] == s0[k] for k in ('m_InvalidKeywords', 'm_LightmapFlags', 'm_EnableInstancingVariants', 'm_CustomRenderQueue', 'stringTagMap', 'disabledShaderPasses'))
            tex = d['m_SavedProperties']['m_TexEnvs']; assert [k for k, _ in tex] == [k for k, _ in s0['m_SavedProperties']['m_TexEnvs']]
            for (k, v), (_, v0) in zip(tex, s0['m_SavedProperties']['m_TexEnvs']):
                tp = v['m_Texture']; tf = B.files[ext_names(f)[tp['m_FileID'] - 1]] if tp['m_FileID'] else f
                assert tp['m_PathID'] == v0['m_Texture']['m_PathID'] and tf.objects[tp['m_PathID']].type.name == 'Texture2D', 'paint texture does not resolve'
            a_, b_ = flat(d), flat(s0); dif = sorted(k for k in a_ if a_[k] != b_[k]); assert set(a_) == set(b_)
            assert set(dif) <= {'_HueMaster', '_EdgeLightHue', '_LineColor'}, dif
            assert all(abs(x - y) < 1e-6 for x, y in zip(a_['_HueMaster'][:3], rgb))
        print('  material "%s" live pathID %d ref pathID %d  _HueMaster %s  shader %s#%d (HighEnd/PW_Props) keywords %s, no animated properties'
              % (f.objects[lp].read_typetree()['m_Name'], lp, mp, rgb, PROPS_SHADER[0], PROPS_SHADER[1], PAINT_KEYWORDS))
    assert names[nf:kit_mats] == ['(DoNotEdit)LiveMat_Paint_' + c for c, _ in PAINT_COLOURS] and len(set(names[36:])) == len(names[36:])
    assert names[kit_mats:] == [x['material'] for x in pack_mats] and all(props == [] and mf == lf == sid and {mp, lp} <= new_ids for (mf, mp), (lf, lp), props in live[kit_mats:])
    if pack_mats: print('  prop materials of packs: %s' % names[kit_mats:])
    flat_ref = [f.objects[p].read_typetree() for p in (live[36][0][1], live[36][1][1])]    # RefMat_Flat_Red, LiveMat_Flat_Red
    for ((mf, mp), (lf, lp), props), x in zip(live[kit_mats:], pack_mats):
        if x['kind'] not in TRANSLUCENT:
            continue
        if not translucent_supported():                      # an opaque stand-in (add_standin_materials)
            got = [verify_standin(f, pid, x['kind'], x['name'], x['colour'], ref) for pid, ref in zip((mp, lp), flat_ref)]
            assert got == ['RefMat_%s_%s' % (x['kind'], x['name']), x['material']], got
            print('  see-through material "%s" live pathID %d ref pathID %d: OPAQUE stand-in (%s), a Flat clone, shader %s#%d '
                  '(HighEnd/Glow), _Color %s' % (x['material'], lp, mp, 'built with --opaque-see-through' if OPAQUE_SEE_THROUGH else
                                                 'this build has no see-through materials', GLOW_SHADER[0], GLOW_SHADER[1],
                                                 tuple(round(c, 6) for c in standin_colour(x['colour']))))
            continue
        src = A.files[SA1].objects[translucent_sources()[x['kind']]['material']].read_typetree()
        got = [verify_translucent(f, pid, x['kind'], x['name'], x['colour'], x.get('opacity'), src) for pid in (mp, lp)]
        assert got == ['RefMat_%s_%s' % (x['kind'], x['name']), x['material']], got
        print('  see-through material "%s" live pathID %d ref pathID %d: %s, shader %s#%d, queue %d, no texture, %s %s'
              % (x['material'], lp, mp, src['m_Name'] + ' clone', SA1, translucent_sources()[x['kind']]['shader'],
                 TRANSLUCENT[x['kind']]['queue'], *translucent_colours(x['kind'], x['colour'], x.get('opacity'))))
    assert not set(names[36:]) & set(names[:36])
    print('LiveMaterial list: %d entries, stock 36 unchanged and in place' % len(live))
    # --- an independent rebuild: original -> the kit's steps -> packs (-> gun entry) in memory must equal the file on
    # disk object for object. It also says which pack each added object belongs to (the ledger of pw_packs.apply).
    import io, contextlib
    home = os.path.dirname(os.path.abspath(__file__)); pm = import_meshpatch(os.path.join(home, 'pw_meshpatch.py'))
    boltgun = A.files[SA1].objects[BOLT_MESH].get_raw_data() != f.objects[BOLT_MESH].get_raw_data()
    assert not (has_gun and boltgun), 'a gun-entry build must leave the stock pistol mesh alone'
    sound = has_gun and A.files[SA1].objects[G.GUN_PARAMS].get_raw_data() != f.objects[G.GUN_PARAMS].get_raw_data()
    env, E = (None, LooseData(os.path.abspath(a.obb), overlay=getattr(a, 'originals', None))) if CONTAINER == 'loose-files' else pm.load(od)
    with contextlib.redirect_stdout(io.StringIO()):
        blocks, ledger = apply_steps(pm, E, od, argparse.Namespace(no_boltgun=not boltgun and not has_gun, gun_entry=guns == G.GUNS[:1],
                                                                    gun_case=len(guns) > 1, saber_test_variants=guns == G.ALL_GUNS, no_sound=not sound, menus_on_top=menus,
                                                                    forgiving_deflector=deflector,
                                                                    boltgun=os.path.join(home, 'boltgun.obj')), packs)
    exp = F._snapshot(E)
    got = {(fn, pid): F._digest(o.get_raw_data()) for fn, fl in B.files.items() if hasattr(fl, 'objects') for pid, o in fl.objects.items()}
    assert set(got) == set(exp), ('object lists differ from the rebuild', len(got), len(exp))
    bad = [k for k in exp if exp[k] != got[k]]
    # A mesh is regenerated from numbers, and a few operations round differently from one computer to the next (see
    # pw_meshpatch.MESH_ATOL): a mesh object may differ from the rebuild's by that noise and nothing else. Every other
    # object, and everything in a mesh that is not float data, must be byte for byte the rebuild's.
    noise = []
    for fn, pid in list(bad):
        o = B.files[fn].objects[pid]
        if o.type.name == 'Mesh':
            worst, why = pm.mesh_close(o.read_typetree(), F.rtree(E.files[fn].objects[pid]))
            assert not why, ('mesh differs from the rebuild', fn, pid, why)
            noise.append(worst); bad.remove((fn, pid))
    assert not bad, ('reloaded objects differ from the rebuild', bad[:8])
    if noise:
        print('rebuild: %d meshes differ from it by rounding only (largest %.3g, allowed %.0e plus 2 ulp)' % (len(noise), max(noise), pm.MESH_ATOL))
    print('reload: all %d objects of the produced data.unity3d equal an independent rebuild (original -> kit -> packs%s), byte for byte'
          % (len(got), ' -> gun case: %s' % ', '.join(g['name'] for g in guns) if has_gun else ''))
    del E, env
    # --- the packs (checks owned by pw_packs), then: every added object belongs to exactly one step or pack
    owned = PX.verify(A, B, new_ids, packs, ledger)
    if getattr(a, 'deep', False):
        # the kit's two own packs, and nothing else: the checks the kit had before packs, which regenerate every mesh
        # from the model code (kit/pinned_models) and compare each clone with its stock source field by field
        try:
            M._kit()
        except ImportError:
            print('deep check: skipped, the model code (kit/pinned_models) is not here')
        else:
            others = any(not p.id.startswith('gunkata.') for p in packs)
            marine_ids = M.verify_marine_set(A, B, new_ids, fx=F.Allowance(), others=others); fx_ids = F.verify_fx(A, B, new_ids, others=others)
            own = set().union(*(v for k, v in owned.items() if k.startswith('gunkata.')))      # the kit's own packs (reserved ids)
            assert marine_ids | fx_ids == own and not marine_ids & fx_ids, 'the pack objects are not the ones the model code accounts for'
            others = sorted(k for k in owned if not k.startswith('gunkata.'))
            print('deep check: the %d objects of the kit\'s own packs are exactly what the kit\'s model code generates (pw_marine / pw_fx checks passed)%s'
                  % (len(marine_ids | fx_ids), '; other packs (%s) checked by the pack checks above' % ', '.join(others) if others else ''))
    parts = [('Hidden', hidden_ids), ('materials', mat_ids)] + [('pack ' + k, v) for k, v in sorted(owned.items())] + [('gun case', gun_ids)]
    union = set().union(*(v for _, v in parts))
    assert sum(len(v) for _, v in parts) == len(union), 'steps share pathIDs'
    assert union == new_ids, ('added objects not accounted for', sorted(new_ids - union)[:8])
    print('added objects: %d = %s; no pathID used twice, none unaccounted for'
          % (len(new_ids), ' + '.join('%d %s (%d..%d)' % (len(v), k, min(v), max(v)) for k, v in parts if v)))
    # --- boltgun mesh
    m_new = f.objects[BOLT_MESH].read_typetree(); m_old = A.files[SA1].objects[BOLT_MESH].read_typetree()
    print('mesh %d "%s": %d -> %d vertices' % (BOLT_MESH, m_new['m_Name'], m_old['m_VertexData']['m_VertexCount'], m_new['m_VertexData']['m_VertexCount']))
    if a.compare_mesh:
        cd = extract_data(a.compare_mesh, os.path.join(a.work, 'compare', 'data.unity3d'))
        C = list(UnityPy.load(cd).files.values())[0].files[SA1]
        same = C.objects[BOLT_MESH].get_raw_data() == f.objects[BOLT_MESH].get_raw_data()
        CB = list(UnityPy.load(cd).files.values())[0]
        smr = [(fn, pid) for fn, l in changed.items() for pid, tn in l if tn == 'SkinnedMeshRenderer']
        same_smr = all(CB.files[fn].objects[p].get_raw_data() == B.files[fn].objects[p].get_raw_data() for fn, p in smr)
        print('boltgun mesh identical to %s: %s; %d SkinnedMeshRenderers identical: %s' % (a.compare_mesh, same, len(smr), same_smr))
        assert same and same_smr
    print('VERIFY OK  (%.0fs)  %s' % (time.time() - t, 'build %s, folder %s' % (P.id, a.out) if CONTAINER == 'loose-files' else 'sha256 %s' % sha256(a.out)))


if __name__ == '__main__':
    sys.exit('Run modkit/gunkata_modkit.py: it reads the asset packs and calls cmd_build / cmd_verify here.')
