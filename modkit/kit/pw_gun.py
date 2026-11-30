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
BONE_MAP = 'magazine=0,default=2'    # as K.apply_boltgun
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
#                        the stock bank: the kit creates it); synth: which synthesiser fills its 16 samples
GUNS = [
    dict(slot=0, key='gun_boltgun', name='Boltgun', title='Boltgun', obj='boltgun.obj', mesh='Boltgun_geo',
         player='Player Gun (Boltgun)', display='Display Boltgun (Inert)', muzzle=None, icon='render',
         sound=dict(state='SFX_07', state_id=2872857546, root=469617510, synth='bolter')),
    dict(slot=1, key='gun_magnum', name='Magnum', title='Magnum', obj='magnum.obj', mesh='Magnum_geo',
         player='Player Gun (Magnum)', display='Display Magnum (Inert)', muzzle=(0.0, 0.052, 0.152), icon='render',
         sound=dict(state='SFX_08', state_id=2872857541, root=401190565, synth='magnum')),
]
assert [g['slot'] for g in GUNS] == list(range(len(GUNS))) and len({g['key'] for g in GUNS}) == len(GUNS)
MUZZLE_NODES = ('BulletSpawn', 'TrueMuzzle')     # the two children of the player prefab's Pivot that mark the barrel end
MESH_NODE = 'U3DMesh'                            # the GameObject that carries the SkinnedMeshRenderer
NEW_KEY, NEW_NAME, NEW_TITLE = GUNS[0]['key'], GUNS[0]['name'], GUNS[0]['title']       # the first gun, as before the list


def gun_named(name):
    hit = [g for g in GUNS if g['name'] == name]; assert len(hit) == 1, name
    return hit[0]


def guns_for(gun_entry=False, gun_case=False):
    """the guns a build option stands for: --gun-entry is the first alone, --gun-case all of them."""
    assert not (gun_entry and gun_case), '--gun-entry (the Boltgun alone) and --gun-case (every kit gun) are two builds: name one'
    return list(GUNS) if gun_case else GUNS[:1] if gun_entry else []
# same-prefab PPtr offsets of every script object of "Player Gun (Glock 22)", found by scanning for
# (fileID 0, pathID inside the prefab) on 4-byte boundaries and pinned here; the build asserts the scan still
# gives exactly this, so a coincidental bit pattern cannot be rewritten unnoticed.
PLAYER_REFS = {P.obj(r['object']): list(r['pptr_offsets']) for r in P.layout('gun_player_refs')}


def meshpatch():
    return K.import_meshpatch(os.path.join(HOME, 'pw_meshpatch.py'))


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
    n = U('<I', raw, DEFAULT_SOUNDS_AT)[0]; assert N_STOCK_DEFAULT_SOUNDS <= n <= N_STOCK_DEFAULT_SOUNDS + len(GUNS), n; out = []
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
    script = K.mb_head(K.raw_of(f.objects[STATE_REF_LIKE]))[2]; hits = []
    group = U('<iq', K.raw_of(f.objects[STATE_REF_LIKE]), len(K.raw_of(f.objects[STATE_REF_LIKE])) - 12)
    for pid, o in f.objects.items():
        if o.type.name != 'MonoBehaviour': continue
        raw = K.raw_of(o); h = K.mb_head(raw)
        if h[2] == script and len(raw) > h[4] + 8 and K.rstring(raw, h[4])[0] == state and U('<iq', raw, len(raw) - 12) == group:
            hits.append(pid)
    assert len(hits) == 1, (state, hits); return hits[0]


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


def boltgun_mesh(f, obj, name=None):
    """-> typetree dict of a gun's Mesh from its OBJ: exactly what K.apply_boltgun writes into 742 for boltgun.obj,
    but returned, not saved. `name` is the mesh's own name (default: the first gun's)."""
    pm = meshpatch(); proxy = _Proxy(copy.deepcopy(f.objects[SRC_MESH].read_typetree()))
    keep = pm.load, pm.save
    pm.load = lambda p: (None, _Bundle(proxy)); pm.save = lambda b, out: None
    try:
        pm.cmd_replace(argparse.Namespace(bundle=None, pid=SRC_MESH, file=SA1, obj=obj, out=None, bone=0,
                                          bone_map=BONE_MAP, no_flip=True, uv_default='0,1'))
    finally:
        pm.load, pm.save = keep
    d = proxy.saved; assert d is not None and len(d['m_BindPose']) == 4
    d['m_Name'] = name or GUNS[0]['mesh']
    return d


def gun_obj(gun, obj=None):
    """the OBJ of a gun: beside this file. `obj` overrides it for the first gun (the build passes boltgun.obj)."""
    return obj if (obj and gun['slot'] == 0) else os.path.join(HOME, gun['obj'])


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
    None."""
    gun = gun or GUNS[0]
    if sound is None: sound = bool(sound_state)
    assert sound_state in (None, gun['sound']['state']), sound_state
    pm = meshpatch(); f = bf.files[SA1]; obj = gun_obj(gun, obj)
    dbs = parse_settings(K.raw_of(f.objects[GUN_SETTINGS])); assert dbs[-1] == GUN_DB and len(dbs) == 13, dbs
    keys = {}
    for db in dbs:
        for _, pid in parse_gun_db(K.raw_of(f.objects[db]))['unlock']:
            keys[parse_unlock(K.raw_of(f.objects[pid]))['key']] = pid
    assert gun['key'] not in keys, 'gun entry already present (input is not an original OBB?)'
    assert [k for k in keys if k in [g['key'] for g in GUNS]] == [g['key'] for g in GUNS[:gun['slot']] if g['key'] in keys], 'kit guns out of order'
    src = parse_unlock(K.raw_of(f.objects[SRC_UNLOCK]))
    assert build_unlock(src) == K.raw_of(f.objects[SRC_UNLOCK]), 'GunSkinUnlockData rebuild is not byte exact'
    assert (src['key'], src['unlockable'], src['visible'], src['gun_type']) == ('gun_glock22', 0, 1, 0)
    assert src['prefab'] == (0, SRC_PLAYER_GO) and src['locked'] == src['unlocked'] == (0, SRC_DISPLAY_GO)
    mesh = boltgun_mesh(f, obj, gun['mesh']); like = f.objects[SRC_MESH]
    assert K.write_tree(like, like.read_typetree()) == K.raw_of(like), 'Mesh typetree round trip is not byte exact'
    muzzle_ids, offset = muzzle_plan(f, SRC_PLAYER_GO) if gun['muzzle'] else ({}, None)
    next_id = max(f.objects) + 1; first = next_id
    mesh_id = next_id; next_id += 1
    K.add_object(f, like, K.write_tree(like, mesh), mesh_id)
    roots = {}
    for root, smr_id, name, count, pinned, moved in ((SRC_DISPLAY_GO, SRC_DISPLAY_SMR, gun['display'], N_DISPLAY, {}, {}),
                                                     (SRC_PLAYER_GO, SRC_PLAYER_SMR, gun['player'], N_PLAYER, PLAYER_REFS, muzzle_ids)):
        hit = set()

        def edit(old, tn, d, root=root, smr_id=smr_id, name=name, hit=hit, moved=moved):
            if old == root: d['m_Name'] = name; hit.add('name')
            if tn == 'SkinnedMeshRenderer':
                assert old == smr_id and d['m_Mesh'] == {'m_FileID': 0, 'm_PathID': SRC_MESH} and len(d['m_Bones']) == 4
                d['m_Mesh']['m_PathID'] = mesh_id; d['m_AABB'] = smr_aabb(pm, mesh, d); hit.add('smr')
            if old in moved:
                assert tn == 'Transform'; d['m_LocalPosition'] = muzzle_local(gun, offset); hit.add(moved[old])
        idmap, nxt = clone_tree(f, root, next_id, pinned, edit)
        assert hit == {'name', 'smr'} | set(moved.values()) and nxt - next_id == count, (name, hit, nxt - next_id)
        roots[root] = idmap[root]; next_id = nxt
    new = dict(src, name=gun['name'], key=gun['key'], title=gun['title'], prefab=(0, roots[SRC_PLAYER_GO]),
               locked=(0, roots[SRC_DISPLAY_GO]), unlocked=(0, roots[SRC_DISPLAY_GO]))
    if gun['icon'] is None: new['sprite'] = (0, 0)
    elif gun['icon'] == 'render': new['sprite'] = (0, add_icon(f, gun, obj, next_id)); next_id += 2
    else: assert gun['icon'] == 'pistol'
    unlock_id = next_id; next_id += 1
    K.add_object(f, f.objects[SRC_UNLOCK], build_unlock(new), unlock_id)
    db = f.objects[GUN_DB]; db.set_raw_data(grow_gun_db(K.raw_of(db), unlock_id, gun['key']))
    state_id = None
    if sound:
        state_id = state_ref(f, gun['sound']['state']); gp = f.objects[GUN_PARAMS]
        gp.set_raw_data(grow_default_sounds(K.raw_of(gp), unlock_id, state_id))
    f.mark_changed()
    print('gun entry "%s" (key %s): mesh %d "%s" %d verts, display prefab %d, player prefab %d, GunSkinUnlockData %d, '
          '%d new objects (pathID %d..%d) in %s; appended to database %d%s'
          % (gun['name'], gun['key'], mesh_id, gun['mesh'], mesh['m_VertexData']['m_VertexCount'], roots[SRC_DISPLAY_GO],
             roots[SRC_PLAYER_GO], unlock_id, next_id - first, first, next_id - 1, SA1, GUN_DB,
             '; default sound %s (state reference %d)' % (gun['sound']['state'], state_id) if sound else '; default sound left on SFX_01'))
    if gun['muzzle']: print('  muzzle points %s moved to %s of the mesh (Pivot space %s)' % (', '.join(MUZZLE_NODES), gun['muzzle'], tuple(round(v, 4) for v in muzzle_local(gun, offset).values())))
    return dict(mesh=mesh_id, unlock=unlock_id, player=roots[SRC_PLAYER_GO], display=roots[SRC_DISPLAY_GO])


# ------------------------------------------------------------------ verify (shared with pw_modkit.py verify)
def guns_in(B):
    """the kit guns a produced bundle holds, in the order of GUNS. They are the last guns of the database."""
    f = B.files[SA1]; keys = [g[0] for g in parse_gun_db(f.objects[GUN_DB].get_raw_data())['guns']]
    mine = [g for g in GUNS if g['key'] in keys]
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
            state_id = state_ref(f, gun['sound']['state']); assert state_id in oa.objects
            exp = grow_default_sounds(exp, unlock_id, state_id); said.append('%s -> %s (state reference %d)' % (gun['name'], gun['sound']['state'], state_id))
        assert n_gp == exp, 'GunParameters differs beyond the appended default sounds'
        changed.add((SA1, GUN_PARAMS))
        print('  GunParameters.defaultGunSounds: %d entries, the last %d = %s, all of PlayerWeaponSoundSet' % (len(lst) + k, k, '; '.join(said)))
    else:
        print('  GunParameters unchanged: the kit\'s guns play the default set (SFX_01) until another is chosen in the case')
    return mine, changed


def _verify_one_gun(A, B, new_ids, gun, unlock_id, obj, pm):
    """one gun's GunSkinUnlockData, its two cloned prefabs and its mesh. -> the pathIDs that are this gun's."""
    oa, f = A.files[SA1], B.files[SA1]; raw = lambda ff, pid: ff.objects[pid].get_raw_data()
    u = parse_unlock(raw(f, unlock_id)); s = parse_unlock(raw(oa, SRC_UNLOCK))
    exp = dict(s, name=gun['name'], key=gun['key'], title=gun['title'], prefab=u['prefab'], locked=u['locked'], unlocked=u['unlocked'])
    if gun['icon'] is None: exp['sprite'] = (0, 0)
    elif gun['icon'] == 'render': exp['sprite'] = u['sprite']
    assert build_unlock(exp) == raw(f, unlock_id) and u['locked'] == u['unlocked'] and u['unlockable'] == 0 and u['visible'] == 1
    assert u['cheevo'] == (0, 0), 'the entry must not be tied to an achievement'
    assert f.objects[u['skin'][1]].get_raw_data() == oa.objects[s['skin'][1]].get_raw_data()
    mine = {unlock_id}; mesh_ids = set()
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
    muzzle_src, offset = muzzle_plan(oa, SRC_PLAYER_GO)
    for root, src_root, name, count, pinned, moved in ((u['unlocked'][1], SRC_DISPLAY_GO, gun['display'], N_DISPLAY, {}, {}),
                                                       (u['prefab'][1], SRC_PLAYER_GO, gun['player'], N_PLAYER, PLAYER_REFS, muzzle_src if gun['muzzle'] else {})):
        ids = collect(f, root); oids = collect(oa, src_root); inside = set(ids); oset = set(oids); back = dict(zip(ids, oids))
        assert len(ids) == len(oids) == count and inside <= new_ids and not inside & mine; mine |= inside
        assert f.objects[root].read_typetree()['m_Name'] == name; nref = 0; kinds = {}; nmoved = []
        for i in ids:
            o = f.objects[i]; tn = o.type.name; so = oa.objects[back[i]]; assert so.type.name == tn and o.type_id == so.type_id
            kinds[tn] = kinds.get(tn, 0) + 1
            if tn == 'MonoBehaviour':
                r, sr = o.get_raw_data(), so.get_raw_data(); ref = bytearray(sr)
                for p in pinned[back[i]]:
                    pid = U('<q', r, p + 4)[0]; assert pid in inside and back[pid] == U('<q', sr, p + 4)[0]
                    struct.pack_into('<q', ref, p + 4, pid); nref += 1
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
                        assert pp['m_PathID'] in inside or pp['m_PathID'] not in new_ids or f.objects[pp['m_PathID']].type.name == 'Mesh'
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
                    sd = so.read_typetree(); want = dict(sd['m_LocalPosition'])
                    if back[i] in moved: want = muzzle_local(gun, offset); nmoved.append(moved[back[i]])
                    assert all(abs(d['m_LocalPosition'][c] - want[c]) < 1e-6 for c in 'xyz'), ('Transform position', i)
                    assert d['m_LocalRotation'] == sd['m_LocalRotation'] and d['m_LocalScale'] == sd['m_LocalScale'], ('Transform', i)
                if tn == 'SkinnedMeshRenderer':
                    sd = so.read_typetree(); mesh_ids.add(d['m_Mesh']['m_PathID'])
                    assert sd['m_Mesh']['m_PathID'] == SRC_MESH and d['m_Materials'] == sd['m_Materials']
                    assert [back[b['m_PathID']] for b in d['m_Bones']] == [b['m_PathID'] for b in sd['m_Bones']]
                    md = f.objects[d['m_Mesh']['m_PathID']].read_typetree()
                    want = smr_aabb(pm, md, d)
                    assert all(abs(d['m_AABB'][k][c] - want[k][c]) < 1e-6 for k in ('m_Center', 'm_Extent') for c in 'xyz'), 'SMR bounds'
                    for k in sd:
                        if k not in ('m_Mesh', 'm_AABB', 'm_Bones', 'm_RootBone', 'm_GameObject'): assert d[k] == sd[k], k
        assert sorted(nmoved) == sorted(moved.values()), ('muzzle points', nmoved)
        print('  %-26s %3d objects (%d script), %d references resolve inside the clone, to the new mesh or to stock objects%s'
              % (name, len(ids), kinds.get('MonoBehaviour', 0), nref,
                 '; %s at the gun\'s muzzle %s' % (' and '.join(sorted(nmoved)), gun['muzzle']) if nmoved else ''))
    assert len(mesh_ids) == 1; mesh_id = mesh_ids.pop(); assert mesh_id in new_ids and mesh_id not in mine; mine.add(mesh_id)
    md = f.objects[mesh_id].read_typetree(); m = pm.decode(md); om = oa.objects[SRC_MESH].read_typetree()
    assert K.write_tree(f.objects[mesh_id], boltgun_mesh(oa, obj, gun['mesh'])) == raw(f, mesh_id), 'gun mesh differs from a fresh conversion of its OBJ'
    assert md['m_BindPose'] == om['m_BindPose'] and md['m_VertexData']['m_Channels'] == om['m_VertexData']['m_Channels']
    assert m['idx'].max() < len(m['pos']) and m['bi'].max() < 4 and md['m_Name'] == gun['mesh']
    print('  mesh %d "%s": %d vertices, %d triangles, 4 bind poses as stock mesh %d (which is byte-identical to the original)'
          % (mesh_id, gun['mesh'], len(m['pos']), len(m['idx']) // 3, SRC_MESH))
    return mine


# ------------------------------------------------------------------ Wwise bank: an own pistol sound set per gun
# The pistol switch container (K.PISTOL_SWITCH, state group PlayerWeaponSoundSet) has six children: the branches of
# SFX_01..SFX_06, every one the default set of some stock gun. Its state list also names SFX_07 .. SFX_24: SFX_07
# maps to node 469617510, which does not exist in the bank (a pistol on SFX_07 is silent), the others map to nothing.
# Its per-child parameter list has entries for three nodes that do not exist: 469617510, 401190565 and 558452882.
# add_pistol_sound_sets creates such a node for each gun: a copy of the 47 HIRC items of the SFX_01 branch (3 switch,
# 4 blend, 8 random, 32 Sound) under new ids, the root under the gun's `root` id, its Sounds pointing at the gun's
# own PCM media; the root is added to the switch's child list and, where the state maps to nothing yet, to the
# state's node list. SFX_01 itself is not touched.
SFX07_STATE, SFX07_ROOT, SFX07_NAME = GUNS[0]['sound']['state_id'], GUNS[0]['sound']['root'], GUNS[0]['sound']['state']
NEW_NODE_BASE = P.wwise('new_node_base')           # unused HIRC ids (checked against every 4-byte pattern of the HIRC chunk)
N_BRANCH = P.wwise('branch_nodes')
N_MEDIA = 16                                       # samples of one pistol sound set: 1 trigger, 5 kick, 5 boom, 5 tail
SWITCH_GROUP = 2605511097                          # the id of PlayerWeaponSoundSet, as the switch container holds it


def node_base(gun): return NEW_NODE_BASE + gun['slot'] * (N_BRANCH - 1)
def media_base(gun): return K.NEW_MEDIA_BASE + gun['slot'] * N_MEDIA


# ---- the Magnum's shot. The game plays a pistol shot as four layers (K.BOLTER_DELAY): the trigger sample at once,
# kick and boom 20 ms later, the tail 100 ms later. The Magnum's three-part report sits on them as: boom = the
# crack, kick = the low thump, tail = the short tail; the trigger sample is the hammer.
MAGNUM_DUR = {'trigger': 0.085, 'kick': 0.26, 'boom': 0.25, 'tail': 0.24}       # shot ends 0.34 s after the trigger
MAGNUM_PEAK = {'trigger': 0.70, 'kick': 0.72, 'boom': 0.92, 'tail': 0.30}
MAGNUM_SYNTH_VERSION = 1


def synth_magnum(layer, variant, channels, sr=48000):
    """one layer of the Magnum shot as int16 (n, channels). numpy only, seeded, no samples from anywhere.
    A heavy sidearm heard close: a hard, dry crack with a little of the slide's steel in it, a deep thump under it
    and a short slap of the room. No motor and no whoosh: that is the bolter.
      trigger (mono)  : one dry hammer tick, three short inharmonic partials and a click;
      boom (mono)     : the crack. A sub-millisecond pulse, a broadband burst gone in ~5 ms, a 500-2600 Hz bark
                        decaying over ~25 ms, and four inharmonic steel partials ringing ~40 ms, quietly;
      kick (stereo)   : the thump. A sine falling 150 -> 50 Hz with a strong second harmonic, a 56 Hz push behind it, soft
                        saturation; left and right differ only by a low noise bed;
      tail (stereo)   : the short tail. One slap 30-45 ms after the report and two fainter ones, a 60 ms wash, and
                        the last of the steel ring, at about -10 dB.
    Every variant is its own take: own noise, pitch (+-5 %), balance (+-1.5 dB), decay times and slap times."""
    import numpy as np
    li = ['trigger', 'kick', 'boom', 'tail'].index(layer)
    rng = np.random.default_rng([0x3A6D11, li, variant])
    n = int(sr * MAGNUM_DUR[layer]); t = np.arange(n) / sr
    jit = lambda lo, hi: float(rng.uniform(lo, hi))
    db = lambda spread: 10.0 ** (jit(-spread, spread) / 20.0)
    k = jit(0.95, 1.05)                                      # pitch of this take

    def noise(shape):                                        # noise coloured in the frequency domain (no DC bin)
        X = np.fft.rfft(rng.standard_normal(n)); f = np.fft.rfftfreq(n, 1.0 / sr)
        H = shape(np.maximum(f, 1.0)); H[0] = 0.0
        y = np.fft.irfft(X * H, n); return y / (np.abs(y).max() + 1e-12)
    lp = lambda fc, o=2: (lambda f: 1.0 / (1.0 + (f / fc) ** (2 * o)) ** 0.5)
    hp = lambda fc, o=2: (lambda f: 1.0 / (1.0 + (fc / f) ** (2 * o)) ** 0.5)
    bp = lambda lo, hi, o=2: (lambda f: hp(lo, o)(f) * lp(hi, o)(f))

    def env(attack, tau, delay=0.0):                         # linear attack, exponential decay, silent before `delay`
        u = t - delay
        return np.where(u < 0, 0.0, np.minimum(np.maximum(u, 0) / max(attack, 1e-6), 1.0) * np.exp(-np.maximum(u, 0) / tau))

    def sweep(f0, f1, tau, ph=0.0):                          # sine whose pitch falls from f0 to f1
        return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t / tau)) / sr + ph)
    sat = lambda x, drive: np.tanh(drive * x) / np.tanh(drive)
    STEEL = ((1180.0, .040, 1.0), (1935.0, .034, .8), (2870.0, .026, .6), (4350.0, .018, .4))      # Hz, decay s, level

    def ring(scale, delay=0.0):                              # the slide's steel: inharmonic damped partials
        y = np.zeros(n)
        for f0, tau, a in STEEL:
            y += a * np.sin(2 * np.pi * f0 * k * jit(.985, 1.015) * (t - delay) + jit(0, 6.28)) * env(.0004, tau * scale, delay)
        return y / (np.abs(y).max() + 1e-12)

    def dc_block(x, fc=22.0):                                # causal one-pole high-pass: no pre-ringing before the shot
        r = 1.0 - 2.0 * np.pi * fc / sr; y = np.zeros(len(x)); px = py = 0.0
        for i in range(len(x)):
            py = x[i] - px + r * py; px = x[i]; y[i] = py
        return y

    outs = []
    if layer == 'trigger':                                   # the hammer
        y = 1.1 * noise(bp(1800, 10000)) * env(.0001, .0013)
        for f0, tau, a in ((2240, .0065, 1.0), (3460, .0050, .75), (5150, .0035, .5)):
            y += a * np.sin(2 * np.pi * f0 * k * jit(.97, 1.03) * t + jit(0, 6.28)) * env(.0002, tau)
        outs = [sat(0.5 * y, 1.5)] * channels
    elif layer == 'boom':                                    # the crack
        L = int(0.00035 * sr); click = np.zeros(n); click[:L] = 1.0; click[L:2 * L] = -1.0          # bipolar pulse
        burst = noise(hp(900)) * (0.7 * env(.0001, .0030) + 0.3 * env(.0002, jit(.010, .014)))
        bark = noise(bp(500 * k, 2600 * k)) * env(.0008, jit(.021, .028))
        chest = noise(bp(160 * k, 520 * k)) * env(.0010, jit(.030, .040))
        mix = 1.6 * click + 1.7 * db(1.5) * burst + 1.55 * db(1.5) * bark + 0.70 * db(1.5) * chest + 0.45 * db(1.5) * ring(1.0, 0.0006)
        outs = [np.clip(1.12 * sat(mix, 2.4), -1.0, 1.0)] * channels
    elif layer == 'kick':                                    # the thump
        f0, ts = 150 * k * jit(.95, 1.05), jit(.026, .034)
        thump = (sweep(f0, 50 * k, ts) + jit(.45, .60) * sweep(2 * f0, 100 * k, ts, ph=jit(0, 1.5))) * env(.0010, jit(.046, .058))
        push = np.sin(2 * np.pi * 56 * k * t + jit(0, 1.0)) * env(.012, jit(.050, .062))
        knock = noise(lp(1800)) * env(.0002, .0035)
        core = sat(1.0 * thump + 0.35 * db(1.5) * push + 0.40 * knock, 2.6)
        for c in range(channels):
            outs.append(core + 0.10 * noise(bp(80, 600)) * env(.004, .045))
    else:                                                    # the short tail
        src = noise(bp(220, 3200 * k)) * env(.0004, .0080)
        m = int(0.030 * sr); first = jit(.030, .045); tau = jit(.050, .065)
        for c in range(channels):
            ir = np.zeros(int(0.120 * sr)); taps = [0.0, first + jit(-.004, .004), first + jit(.022, .034), first + jit(.048, .062)]
            for j, tp in enumerate(taps): ir[int(tp * sr)] += (1.0, .62, -.40, .24)[j] * jit(.85, 1.0)
            slap = np.convolve(src[:m], ir)[:n]; slap = np.pad(slap, (0, max(0, n - len(slap))))
            wash = noise(bp(300, 2400)) * env(.012, tau)
            outs.append((slap / np.abs(slap).max() + 0.38 * db(1.5) * wash + 0.16 * ring(1.6)) * np.minimum(t / 0.002, 1.0))
    fin = []
    for y in outs:
        y = dc_block(y); y = y / np.abs(y).max()
        fade = int((0.040 if layer == 'tail' else 0.020) * sr)
        y[-fade:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade)))                            # raised cosine to zero
        fin.append(y)
    y = np.stack(fin, axis=1); y[-1] = 0.0; y *= MAGNUM_PEAK[layer] / np.abs(y).max()
    return np.round(y * 32767.0).astype('<i2')


SYNTHS = {'bolter': (K.synth_bolter, K.BOLTER_DUR, K.BOLTER_PEAK), 'magnum': (synth_magnum, MAGNUM_DUR, MAGNUM_PEAK)}


def gun_media(bank, gun):
    """-> [(stock media id, new media id, layer, variant, wem bytes)] of one gun's sound set, in K.BOLTER_LAYERS order:
    one PCM sample for each sample of the stock SFX_01 shot, with its channel count and sample rate. For the first
    gun this is K.bolter_media: the samples the default build puts on SFX_01."""
    synth = SYNTHS[gun['sound']['synth']][0]
    if synth is K.synth_bolter and gun['slot'] == 0: return K.bolter_media(bank)
    bk = K.bnk_parse(bank); idx = {i: (o, n) for i, o, n in bk['didx']}; do = bk['data'][0]; out = []
    for layer, ids in K.BOLTER_LAYERS:
        for v, sid in enumerate(ids):
            o, n = idx[sid]; tag, chn, sr, _ = K.bnk_wem_info(bank[do + o:do + o + n])
            assert tag == 0xFFFF and sr == 48000, 'stock sample is not 48 kHz Wwise Vorbis'
            out.append((sid, media_base(gun) + len(out), layer, v, K.pcm_wem(synth(layer, v, chn, sr), sr)))
    assert len(out) == N_MEDIA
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


def _branch(bank, bk, root):
    sub = [k for k in bk['order'] if k[0] in (K.SOUND, K.RANSEQ, K.SWITCH, K.MIXER, K.BLEND) and K.bnk_under(bank, bk, k[1], root)]
    pos = {k: n for n, k in enumerate(bk['order'])}; at = [pos[k] for k in sub]
    assert at == list(range(at[0], at[0] + len(sub))) and sub[-1] == (K.SWITCH, root), 'branch is not one block ending in its root'
    return sub, at[-1]


def _switch_parts(bank, bk):
    """the pistol switch container, cut where it grows -> dict(at = offset of numChildren inside the bank, kids,
    states = [(state id, [nodes])] in file order, params = node ids of the per-child parameter list, tail_at =
    offset of that list inside the bank)."""
    _, p, sz = bk['items'][(K.SWITCH, K.PISTOL_SWITCH)]; body = bank[p:p + sz]
    mark = struct.pack('<BI', 1, SWITCH_GROUP); q = body.find(mark); assert q > 0 and body.count(mark) == 1
    r = q + 5 + 4 + 1; n = U('<I', body, r)[0]; kids = [U('<I', body, r + 4 + 4 * i)[0] for i in range(n)]
    s = r + 4 + 4 * n; g = U('<I', body, s)[0]; s += 4; states = []
    for _ in range(g):
        sid, c = U('<II', body, s); states.append((sid, [U('<I', body, s + 8 + 4 * i)[0] for i in range(c)])); s += 8 + 4 * c
    m = U('<I', body, s)[0]; assert s + 4 + 14 * m == sz, 'switch container layout'
    assert len({sid for sid, _ in states}) == len(states)
    return dict(at=p + r, kids=kids, states=states, params=[U('<I', body, s + 4 + 14 * i)[0] for i in range(m)], tail_at=p + s)


def _switch_children(bank, bk):
    """-> (offset of numChildren inside the bank, child ids, {state: [nodes]}) of the pistol switch container."""
    sw = _switch_parts(bank, bk)
    return sw['at'], sw['kids'], dict(sw['states'])


def _pack_states(states):
    return struct.pack('<I', len(states)) + b''.join(struct.pack('<II', sid, len(nodes)) + b''.join(struct.pack('<I', x) for x in nodes)
                                                    for sid, nodes in states)


def add_pistol_sound_sets(bank, guns):
    """bank = the stock Global.bnk; guns = the guns of GUNS to give a sound set, in list order.
    -> new bank bytes: each gun's media appended to DIDX/DATA (as K.patch_bank does), its branch created after the
    SFX_01 branch. SFX_01 stays stock."""
    import hashlib
    assert hashlib.sha256(bank).hexdigest() == K.BANK_SHA256, 'Global.bnk is not the 1.6.0.2 original'
    assert guns and [g['slot'] for g in guns] == sorted({g['slot'] for g in guns})
    bk = K.bnk_parse(bank); c = bk['c']; b = bank
    sw = _switch_parts(b, bk); kids, states = sw['kids'], dict(sw['states'])
    assert states[K.SFX01_STATE] == [K.SFX01_ROOT] and kids == sorted(kids) and K.SFX01_ROOT in kids
    hirc0 = b[c[b'HIRC'][0]:c[b'HIRC'][0] + c[b'HIRC'][1]]
    sub, last = _branch(b, bk, K.SFX01_ROOT); assert len(sub) == N_BRANCH
    taken = {i for i, _, _ in bk['didx']} | {i for _, i in bk['order']}
    clones = b''; all_media = []; new_states = list(sw['states'])
    for gun in guns:
        snd = gun['sound']; root = snd['root']; media = gun_media(bank, gun)
        # the state is the switch's, its node is named by the switch (state list or parameter list) and by nothing else
        assert snd['state_id'] in states and states[snd['state_id']] in ([root], []) and root not in kids and K.bnk_node(bk, root) is None
        assert root in sw['params'] and hirc0.count(struct.pack('<I', root)) == 1 + len(states[snd['state_id']]), \
            'node %d is referenced from somewhere unexpected' % root
        new_states = [(sid, [root] if sid == snd['state_id'] else nodes) for sid, nodes in new_states]
        idmap = {K.SFX01_ROOT: root}
        for t, i in sub[:-1]: idmap[i] = node_base(gun) + len(idmap) - 1
        assert all(hirc0.find(struct.pack('<I', v)) < 0 for v in idmap.values() if v != root), 'new node id already in HIRC'
        new_of = {sid: (nid, w) for sid, nid, _, _, w in media}; assert len(new_of) == N_MEDIA
        fresh = {nid for nid, _ in new_of.values()} | set(idmap.values())
        assert not fresh & taken, 'new media or node id in use'; taken |= fresh
        pat = {struct.pack('<I', o): struct.pack('<I', n) for o, n in idmap.items()}; used = set()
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
    # the switch container: one more child per gun (list kept sorted), and the node of a state that had none
    _, sp, ssz = bk['items'][(K.SWITCH, K.PISTOL_SWITCH)]; nk = sorted(kids + [g['sound']['root'] for g in guns])
    grown = _pack_states(new_states); was = _pack_states(sw['states']); assert b[sw['tail_at'] - len(was):sw['tail_at']] == was
    body = (b[sp - 4:sw['at']] + struct.pack('<I', len(nk)) + b''.join(struct.pack('<I', x) for x in nk) + grown + b[sw['tail_at']:sp + ssz])
    swi = b[sp - 9:sp - 8] + struct.pack('<I', len(body)) + body
    ho, hn = c[b'HIRC']; _, lp, lsz = bk['items'][sub[-1]]; cut = lp + lsz
    hirc = (struct.pack('<I', U('<I', b, ho)[0] + N_BRANCH * len(guns)) + b[ho + 4:cut] + clones + b[cut:sp - 9] + swi + b[sp + ssz:ho + hn])
    # media: appended exactly as K.patch_bank does
    align = U('<I', b, c[b'BKHD'][0] + 12)[0] & 0xFFFF; assert align == 16 and (12 * len(all_media)) % align == 0
    do, dn = c[b'DATA']; xo, xn = c[b'DIDX']; new_idx = b''; blob = b''; end = dn
    for sid, nid, layer, v, w in all_media:
        pad = -end % align; blob += b'\0' * pad + w; new_idx += struct.pack('<III', nid, end + pad, len(w)); end += pad + len(w)
    assert ho + hn == len(b) and do + dn + 8 == ho, 'HIRC is expected to be the last chunk, right after DATA'
    res = (b[:xo - 4] + struct.pack('<I', xn + len(new_idx)) + b[xo:xo + xn] + new_idx + b'DATA' + struct.pack('<I', end)
           + b[do:do + dn] + blob + b'HIRC' + struct.pack('<I', len(hirc)) + hirc)
    for gun in guns:
        print('bank: pistol sound set %s of the %s created as node %d: %d PCM media (ids %d..%d), %d HIRC items cloned from the '
              'SFX_01 branch (new ids %d..%d)' % (gun['sound']['state'], gun['name'], gun['sound']['root'], N_MEDIA, media_base(gun),
                                                  media_base(gun) + N_MEDIA - 1, N_BRANCH, node_base(gun), node_base(gun) + N_BRANCH - 2))
    print('bank: switch %d has %d children; bank %d -> %d bytes' % (K.PISTOL_SWITCH, len(nk), len(bank), len(res)))
    return res


def add_pistol_sound_set(bank, media=None):
    """the first gun's set alone (--gun-entry)."""
    return add_pistol_sound_sets(bank, GUNS[:1])


def verify_pistol_sound_sets(old, new, guns):
    """the bank made by add_pistol_sound_sets against the stock one."""
    import hashlib, numpy as np
    assert hashlib.sha256(old).hexdigest() == K.BANK_SHA256
    A, B = K.bnk_parse(old), K.bnk_parse(new); ca, cb = A['c'], B['c']
    seg = lambda x, cc, t: x[cc[t][0]:cc[t][0] + cc[t][1]]
    assert seg(old, ca, b'BKHD') == seg(new, cb, b'BKHD')
    media_of = {g['name']: gun_media(old, g) for g in guns}; media = [m for g in guns for m in media_of[g['name']]]
    na = len(A['didx']); assert B['didx'][:na] == A['didx'] and len(B['didx']) == na + len(media)
    assert new[cb[b'DATA'][0]:cb[b'DATA'][0] + ca[b'DATA'][1]] == seg(old, ca, b'DATA') and cb[b'DATA'][0] % 16 == 0
    ids = [i for i, _, _ in B['didx']]; assert ids == sorted(ids) and len(set(ids)) == len(ids)
    idx = {i: (o, n) for i, o, n in B['didx']}; do, dn = cb[b'DATA']; spans = sorted((o, o + n) for _, o, n in B['didx'])
    assert all(x[1] <= y[0] for x, y in zip(spans, spans[1:])) and spans[-1][1] == dn and all(o % 16 == 0 for o, _ in spans)
    for (sid, nid, layer, v, w), (i, o, n) in zip(media, B['didx'][na:]):
        assert i == nid and new[do + o:do + o + n] == w, 'new media differs'
    # every sample: the format of the stock sample it stands in for, no DC, a silent end, over within 0.4 s, its peak
    oidx = {i: (o, n) for i, o, n in A['didx']}; da = ca[b'DATA'][0]
    for gun in guns:
        _, dur, peak = SYNTHS[gun['sound']['synth']]; worst = 0.0
        for sid, nid, layer, v, w in media_of[gun['name']]:
            tag, chn, sr, ck = K.bnk_wem_info(w); so, sn = oidx[sid]; _, chn0, sr0, _ = K.bnk_wem_info(old[da + so:da + so + sn])
            fo, fn = ck[b'fmt ']; po, pn = ck[b'data']
            assert (tag, chn, sr, fn) == (0xFFFE, chn0, sr0, 24) and U('<IHHH', w, fo + 8) == (sr * chn * 2, chn * 2, 16, 6)
            assert pn % (chn * 2) == 0 and po % 16 == 0 and po + pn == len(w)
            x = np.frombuffer(w[po:po + pn], '<i2').astype(float) / 32768.0
            assert abs(x.mean()) < 1e-3 and not x[-chn:].any() and np.abs(x[-48 * chn:]).max() < 0.01, 'DC or a click at the end'
            assert K.BOLTER_DELAY[layer] + pn / (chn * 2) / sr <= 0.40 and abs(np.abs(x).max() - peak[layer]) < 1e-3
            worst = max(worst, K.BOLTER_DELAY[layer] + pn / (chn * 2) / sr)
        print('  %s: %d PCM16 48 kHz samples (media %d..%d) in the formats of the stock samples they stand in for; no DC, '
              'silent ends, peaks %s, shot over %.2f s after the trigger' % (gun['name'], N_MEDIA, media_base(gun), media_base(gun) + N_MEDIA - 1,
                                                                            ' '.join('%s %.2f' % kv for kv in peak.items()), worst))
    sub, last = _branch(old, A, K.SFX01_ROOT); roots = [g['sound']['root'] for g in guns]
    nsubs = [_branch(new, B, r)[0] for r in roots]
    assert all(len(ns) == len(sub) == N_BRANCH and K.bnk_parent(new, B, r) == K.PISTOL_SWITCH for ns, r in zip(nsubs, roots))
    assert B['order'] == A['order'][:last + 1] + [k for ns in nsubs for k in ns] + A['order'][last + 1:], 'HIRC order'
    all_ids = [i for _, i in B['order']]; assert len(set(all_ids)) == len(all_ids), 'HIRC id used twice'
    item = lambda x, P, k: x[P['items'][k][1] - 9:P['items'][k][1] + P['items'][k][2]]
    for k in A['order']:
        if k != (K.SWITCH, K.PISTOL_SWITCH): assert item(old, A, k) == item(new, B, k), ('stock HIRC item changed', k)
    sa, sb = _switch_parts(old, A), _switch_parts(new, B); st_a = dict(sa['states']); want = dict(st_a)
    for g in guns:
        assert st_a[g['sound']['state_id']] in ([], [g['sound']['root']]); want[g['sound']['state_id']] = [g['sound']['root']]
    assert [sid for sid, _ in sb['states']] == [sid for sid, _ in sa['states']] and dict(sb['states']) == want, 'switch state list'
    assert sb['kids'] == sorted(sa['kids'] + roots) and sb['params'] == sa['params'] and all(r in sa['params'] for r in roots)
    so, sn = item(old, A, (K.SWITCH, K.PISTOL_SWITCH)), item(new, B, (K.SWITCH, K.PISTOL_SWITCH))
    grew = 4 * len(roots) + 4 * sum(1 for g in guns if not st_a[g['sound']['state_id']])
    ea, eb = (P_['items'][(K.SWITCH, K.PISTOL_SWITCH)][1] + P_['items'][(K.SWITCH, K.PISTOL_SWITCH)][2] for P_ in (A, B))
    assert len(sn) == len(so) + grew and sn[:1] == so[:1] and sn[5:9] == so[5:9] and old[sa['tail_at']:ea] == new[sb['tail_at']:eb]
    pa, pb = A['items'][(K.SWITCH, K.PISTOL_SWITCH)][1], B['items'][(K.SWITCH, K.PISTOL_SWITCH)][1]
    assert old[pa:sa['at']] == new[pb:sb['at']], 'switch container changed before its child list'
    assert all(K.bnk_node(B, k) is not None for k in sb['kids']), 'switch child without a node'
    played = {}
    for gun, nsub in zip(guns, nsubs):
        root = gun['sound']['root']
        idmap = {o[1]: n[1] for o, n in zip(sub, nsub)}; assert all(o[0] == n[0] for o, n in zip(sub, nsub))
        assert sorted(v for v in idmap.values() if v != root) == list(range(node_base(gun), node_base(gun) + N_BRANCH - 1))
        back = {struct.pack('<I', n): struct.pack('<I', o) for o, n in idmap.items()}; new_of = {sid: nid for sid, nid, _, _, _ in media_of[gun['name']]}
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
            assert K.bnk_parent(new, B, ni) == (K.PISTOL_SWITCH if oi == K.SFX01_ROOT else idmap[K.bnk_parent(old, A, oi)])
    fresh = {nid for _, nid, _, _, _ in media}
    for k in B['order']:                                     # only the cloned Sounds may play the new media, each its own gun's
        if k[0] == K.SOUND:
            src = K.bnk_sound(new, B, k[1])[2]; assert (src in fresh) == (k in played) and (k not in played or played[k] == src)
    print('bank: stock media, stock DATA bytes and %d stock HIRC items identical; switch %d gained %s; '
          '%d cloned items per set equal the SFX_01 branch up to ids, their 32 Sounds play that set\'s %d PCM media; SFX_01 untouched'
          % (len(A['order']) - 1, K.PISTOL_SWITCH, ', '.join('child %d (state %s, %s)' % (g['sound']['root'], g['sound']['state'], g['name']) for g in guns),
             N_BRANCH, N_MEDIA))


def verify_pistol_sound_set(old, new, media=None):
    """the first gun's set alone (--gun-entry)."""
    verify_pistol_sound_sets(old, new, GUNS[:1])


def cmd_banktest(a):
    import zipfile
    with zipfile.ZipFile(a.obb) as z: bank = z.read(K.BANK_NAME)
    for guns in (GUNS[:1], GUNS):
        new = add_pistol_sound_sets(bank, guns); verify_pistol_sound_sets(bank, new, guns)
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
