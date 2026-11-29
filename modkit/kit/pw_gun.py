#!/usr/bin/env python3
"""pw_gun.py - ADDITIVE gun-case entry "Boltgun" for Pistol Whip (Quest, 1.6.0.2). Local files only.

  python pw_gun.py test [--work DIR]      build data.unity3d only (no OBB), reload it and verify. Desktop check.
  python pw_gun.py banktest               build the Global.bnk variant in memory and verify it. Writes nothing.

Imports pw_modkit.py (same folder) for its helpers and pw_meshpatch.py for the obj -> mesh code. Meant to be called
by `pw_modkit.py build --gun-entry` as a step AFTER the Marine step and INSTEAD of K.apply_boltgun: with this step
the stock Glock mesh (742) and its 15 SkinnedMeshRenderers stay byte-identical.

What add_gun_entry(bf) puts into sharedassets1.assets (one contiguous block of new pathIDs):
  * Mesh "Boltgun_geo": the stock pistol mesh 742 run through pw_meshpatch.cmd_replace with boltgun.obj (same call
    as K.apply_boltgun, but on a copy), i.e. the geometry already seen in the headset, as its own object.
  * clone of "Display Glock (Inert)" (15 objects) -> "Display Boltgun (Inert)" and of "Player Gun (Glock 22)"
    (124 objects) -> "Player Gun (Boltgun)"; only the SkinnedMeshRenderer mesh/bounds and the root names differ.
  * a GunSkinUnlockData "Boltgun" (copy of "Glock 22": unlockableKey "gun_boltgun", isUnlockableGun 0, GunType
    Pistol, DefaultGunSkin, same icon sprite), pointing at the two clones.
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
GUN_SETTINGS = 38398                 # GunSkinManagerSettings "GunSkinManager Settings (Launch)"
GUN_DB = 38171                       # "Gun Skin Database (Fantasy Pack)" = last of additionalSkinDatabases
GUN_PARAMS, DEFAULT_SOUNDS_AT = 38531, 928       # GunParameters; offset of defaultGunSounds (count)
SRC_UNLOCK = 38378                   # GunSkinUnlockData "Glock 22" (key gun_glock22)
SRC_PLAYER_GO, SRC_PLAYER_SMR, N_PLAYER = 9421, 31910, 124      # "Player Gun (Glock 22)"
SRC_DISPLAY_GO, SRC_DISPLAY_SMR, N_DISPLAY = 7869, 31884, 15    # "Display Glock (Inert)"
SRC_MESH = K.BOLT_MESH               # 742, the stock pistol mesh (4 bones)
STATE_REF_LIKE = 37857               # WwiseStateReference of SFX_01 (identifies the script class)
NEW_KEY, NEW_NAME, NEW_TITLE = 'gun_boltgun', 'Boltgun', 'Boltgun'
PLAYER_NAME, DISPLAY_NAME, MESH_NAME = 'Player Gun (Boltgun)', 'Display Boltgun (Inert)', 'Boltgun_geo'
BONE_MAP = 'magazine=0,default=2'    # as K.apply_boltgun
# same-prefab PPtr offsets of every script object of "Player Gun (Glock 22)", found by scanning for
# (fileID 0, pathID inside the prefab) on 4-byte boundaries and pinned here; the build asserts the scan still
# gives exactly this, so a coincidental bit pattern cannot be rewritten unnoticed.
PLAYER_REFS = {40482: [0], 42719: [0], 42717: [0, 68, 80, 104, 116, 128, 400], 42715: [0, 32],
               42713: [0, 32, 44, 68, 80, 92], 45264: [0, 32, 80], 43055: [0, 36], 39277: [0],
               42283: [0, 32, 52, 64, 76], 45590: [0, 488], 43368: [0, 52], 43397: [0, 492], 42928: [0], 42786: [0],
               44643: [0, 52], 44667: [0, 488], 44638: [0, 488], 39065: [0, 32], 42723: [0, 32],
               42725: [0, 32, 44, 56, 68], 43169: [0, 52, 64], 39355: [0, 488], 42721: [0, 32], 39054: [0, 32]}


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
    n = U('<I', raw, DEFAULT_SOUNDS_AT)[0]; assert n == 30, n; out = []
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


def boltgun_mesh(f, obj):
    """-> typetree dict of the boltgun Mesh: exactly what K.apply_boltgun writes into 742, but returned, not saved."""
    pm = meshpatch(); proxy = _Proxy(copy.deepcopy(f.objects[SRC_MESH].read_typetree()))
    keep = pm.load, pm.save
    pm.load = lambda p: (None, _Bundle(proxy)); pm.save = lambda b, out: None
    try:
        pm.cmd_replace(argparse.Namespace(bundle=None, pid=SRC_MESH, file=SA1, obj=obj, out=None, bone=0,
                                          bone_map=BONE_MAP, no_flip=True, uv_default='0,1'))
    finally:
        pm.load, pm.save = keep
    d = proxy.saved; assert d is not None and len(d['m_BindPose']) == 4
    d['m_Name'] = MESH_NAME
    return d


def smr_aabb(pm, mesh, smr):
    """m_AABB of a SkinnedMeshRenderer for `mesh`, in root-bone space (the formula of pw_meshpatch.fix_bounds)."""
    P = pm.decode(mesh)['pos'].astype('f8'); bps = pm.bindposes(mesh)
    root = [i for i, b in enumerate(smr['m_Bones']) if b == smr['m_RootBone']]; assert len(root) == 1
    bp = bps[root[0]]; return pm.aabb((bp[:3, :3] @ P.T).T + bp[:3, 3])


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
def add_gun_entry(bf, obj=None, sound_state=None):
    """append the "Boltgun" entry. obj = boltgun.obj (default: ~/PistolWhipBolterMod/boltgun.obj); sound_state =
    name of the PlayerWeaponSoundSet state the gun should default to (e.g. 'SFX_07'), or None to leave it on the
    game's default set (SFX_01)."""
    pm = meshpatch(); f = bf.files[SA1]; obj = obj or os.path.join(HOME, 'boltgun.obj')
    dbs = parse_settings(K.raw_of(f.objects[GUN_SETTINGS])); assert dbs[-1] == GUN_DB and len(dbs) == 13, dbs
    keys = {}
    for db in dbs:
        for _, pid in parse_gun_db(K.raw_of(f.objects[db]))['unlock']:
            keys[parse_unlock(K.raw_of(f.objects[pid]))['key']] = pid
    assert NEW_KEY not in keys, 'gun entry already present (input is not an original OBB?)'
    src = parse_unlock(K.raw_of(f.objects[SRC_UNLOCK]))
    assert build_unlock(src) == K.raw_of(f.objects[SRC_UNLOCK]), 'GunSkinUnlockData rebuild is not byte exact'
    assert (src['key'], src['unlockable'], src['visible'], src['gun_type']) == ('gun_glock22', 0, 1, 0)
    assert src['prefab'] == (0, SRC_PLAYER_GO) and src['locked'] == src['unlocked'] == (0, SRC_DISPLAY_GO)
    mesh = boltgun_mesh(f, obj); like = f.objects[SRC_MESH]
    assert K.write_tree(like, like.read_typetree()) == K.raw_of(like), 'Mesh typetree round trip is not byte exact'
    next_id = max(f.objects) + 1; first = next_id
    mesh_id = next_id; next_id += 1
    K.add_object(f, like, K.write_tree(like, mesh), mesh_id)
    roots = {}
    for root, smr_id, name, count, pinned in ((SRC_DISPLAY_GO, SRC_DISPLAY_SMR, DISPLAY_NAME, N_DISPLAY, {}),
                                              (SRC_PLAYER_GO, SRC_PLAYER_SMR, PLAYER_NAME, N_PLAYER, PLAYER_REFS)):
        hit = set()

        def edit(old, tn, d, root=root, smr_id=smr_id, name=name, hit=hit):
            if old == root: d['m_Name'] = name; hit.add('name')
            if tn == 'SkinnedMeshRenderer':
                assert old == smr_id and d['m_Mesh'] == {'m_FileID': 0, 'm_PathID': SRC_MESH} and len(d['m_Bones']) == 4
                d['m_Mesh']['m_PathID'] = mesh_id; d['m_AABB'] = smr_aabb(pm, mesh, d); hit.add('smr')
        idmap, nxt = clone_tree(f, root, next_id, pinned, edit)
        assert hit == {'name', 'smr'} and nxt - next_id == count, (name, hit, nxt - next_id)
        roots[root] = idmap[root]; next_id = nxt
    new = dict(src, name=NEW_NAME, key=NEW_KEY, title=NEW_TITLE, prefab=(0, roots[SRC_PLAYER_GO]),
               locked=(0, roots[SRC_DISPLAY_GO]), unlocked=(0, roots[SRC_DISPLAY_GO]))
    unlock_id = next_id; next_id += 1
    K.add_object(f, f.objects[SRC_UNLOCK], build_unlock(new), unlock_id)
    db = f.objects[GUN_DB]; db.set_raw_data(grow_gun_db(K.raw_of(db), unlock_id, NEW_KEY))
    state_id = None
    if sound_state:
        state_id = state_ref(f, sound_state); gp = f.objects[GUN_PARAMS]
        gp.set_raw_data(grow_default_sounds(K.raw_of(gp), unlock_id, state_id))
    f.mark_changed()
    print('gun entry "%s" (key %s): mesh %d "%s" %d verts, display prefab %d, player prefab %d, GunSkinUnlockData %d, '
          '%d new objects (pathID %d..%d) in %s; appended to database %d%s'
          % (NEW_NAME, NEW_KEY, mesh_id, MESH_NAME, mesh['m_VertexData']['m_VertexCount'], roots[SRC_DISPLAY_GO],
             roots[SRC_PLAYER_GO], unlock_id, next_id - first, first, next_id - 1, SA1, GUN_DB,
             '; default sound %s (state reference %d)' % (sound_state, state_id) if sound_state else '; default sound left on SFX_01'))
    return dict(mesh=mesh_id, unlock=unlock_id, player=roots[SRC_PLAYER_GO], display=roots[SRC_DISPLAY_GO])


# ------------------------------------------------------------------ verify (shared with pw_modkit.py verify)
def has_gun_entry(B):
    f = B.files[SA1]
    return any(g[0] == NEW_KEY for g in parse_gun_db(f.objects[GUN_DB].get_raw_data())['guns'])


def verify_gun_entry(A, B, new_ids, obj=None):
    """A / B = original and produced bundle, new_ids = pathIDs B's sharedassets1 has and A's does not.
    -> (set of pathIDs this step added, set of (file, pathID) stock objects it changed)."""
    pm = meshpatch(); oa, f = A.files[SA1], B.files[SA1]; obj = obj or os.path.join(HOME, 'boltgun.obj')
    raw = lambda ff, pid: ff.objects[pid].get_raw_data()
    assert raw(oa, GUN_SETTINGS) == raw(f, GUN_SETTINGS) and parse_settings(raw(f, GUN_SETTINGS))[-1] == GUN_DB
    od, nd = parse_gun_db(raw(oa, GUN_DB)), parse_gun_db(raw(f, GUN_DB))
    n = len(od['guns']); assert nd['unlock'][:-1] == od['unlock'] and nd['all'][n] == nd['unlock'][-1]
    assert nd['all'][:n] + nd['all'][n + 1:] == od['all'] and nd['all'] == nd['unlock'] + nd['skins'] + nd['sounds'], 'unlockData order'
    assert (nd['skins'], nd['sounds']) == (od['skins'], od['sounds'])
    unlock_id = nd['unlock'][-1][1]; assert unlock_id in new_ids
    assert raw(f, GUN_DB) == grow_gun_db(raw(oa, GUN_DB), unlock_id, NEW_KEY), 'database differs beyond the appended gun'
    assert [g[:3] for g in nd['guns'][:-1]] == [g[:3] for g in od['guns']] and nd['guns'][-1][:3] == (NEW_KEY, '', (0, 0, 0, 1))
    # every key of every database is still unique, the stock ones are untouched
    keys = []
    for db in parse_settings(raw(f, GUN_SETTINGS)):
        if db != GUN_DB: assert raw(oa, db) == raw(f, db)
        for _, pid in parse_gun_db(raw(f, db))['unlock']: keys.append(parse_unlock(raw(f, pid))['key'])
    assert len(keys) == len(set(keys)) and keys[-1] == NEW_KEY and keys[0] == 'gun_glock22', 'duplicate or misplaced key'
    u = parse_unlock(raw(f, unlock_id)); s = parse_unlock(raw(oa, SRC_UNLOCK))
    assert raw(oa, SRC_UNLOCK) == raw(f, SRC_UNLOCK)
    exp = dict(s, name=NEW_NAME, key=NEW_KEY, title=NEW_TITLE, prefab=u['prefab'], locked=u['locked'], unlocked=u['unlocked'])
    assert build_unlock(exp) == raw(f, unlock_id) and u['locked'] == u['unlocked'] and u['unlockable'] == 0 and u['visible'] == 1
    assert u['cheevo'] == (0, 0), 'the entry must not be tied to an achievement'
    assert f.objects[u['skin'][1]].get_raw_data() == oa.objects[s['skin'][1]].get_raw_data() and u['sprite'][1] in oa.objects
    print('gun case: database %d "%s" has %d guns, last = %s "%s" (GunSkinUnlockData %d, type %d, not unlockable, visible); '
          '%d keys in %d databases, all unique' % (GUN_DB, nd['name'], len(nd['guns']), NEW_KEY, u['name'], unlock_id,
                                                    u['gun_type'], len(keys), 13))
    mine = {unlock_id}; mesh_ids = set(); changed = {(SA1, GUN_DB)}
    for root, src_root, name, count, pinned in ((u['unlocked'][1], SRC_DISPLAY_GO, DISPLAY_NAME, N_DISPLAY, {}),
                                                (u['prefab'][1], SRC_PLAYER_GO, PLAYER_NAME, N_PLAYER, PLAYER_REFS)):
        ids = collect(f, root); oids = collect(oa, src_root); inside = set(ids); oset = set(oids); back = dict(zip(ids, oids))
        assert len(ids) == len(oids) == count and inside <= new_ids and not inside & mine; mine |= inside
        assert f.objects[root].read_typetree()['m_Name'] == name; nref = 0; kinds = {}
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
                if tn == 'SkinnedMeshRenderer':
                    sd = so.read_typetree(); mesh_ids.add(d['m_Mesh']['m_PathID'])
                    assert sd['m_Mesh']['m_PathID'] == SRC_MESH and d['m_Materials'] == sd['m_Materials']
                    assert [back[b['m_PathID']] for b in d['m_Bones']] == [b['m_PathID'] for b in sd['m_Bones']]
                    md = f.objects[d['m_Mesh']['m_PathID']].read_typetree()
                    want = smr_aabb(pm, md, d)
                    assert all(abs(d['m_AABB'][k][c] - want[k][c]) < 1e-6 for k in ('m_Center', 'm_Extent') for c in 'xyz'), 'SMR bounds'
                    for k in sd:
                        if k not in ('m_Mesh', 'm_AABB', 'm_Bones', 'm_RootBone', 'm_GameObject'): assert d[k] == sd[k], k
        print('  %-26s %3d objects (%d script), %d references resolve inside the clone, to the new mesh or to stock objects'
              % (name, len(ids), kinds.get('MonoBehaviour', 0), nref))
    assert len(mesh_ids) == 1; mesh_id = mesh_ids.pop(); assert mesh_id in new_ids and mesh_id not in mine; mine.add(mesh_id)
    assert raw(oa, SRC_MESH) == raw(f, SRC_MESH), 'the stock pistol mesh was changed'
    md = f.objects[mesh_id].read_typetree(); m = pm.decode(md); om = oa.objects[SRC_MESH].read_typetree()
    assert K.write_tree(f.objects[mesh_id], boltgun_mesh(oa, obj)) == raw(f, mesh_id), 'boltgun mesh differs from a fresh conversion'
    assert md['m_BindPose'] == om['m_BindPose'] and md['m_VertexData']['m_Channels'] == om['m_VertexData']['m_Channels']
    assert m['idx'].max() < len(m['pos']) and m['bi'].max() < 4 and md['m_Name'] == MESH_NAME
    print('  mesh %d "%s": %d vertices, %d triangles, 4 bind poses as stock mesh %d (which is byte-identical to the original)'
          % (mesh_id, MESH_NAME, len(m['pos']), len(m['idx']) // 3, SRC_MESH))
    # sound default
    o_gp, n_gp = raw(oa, GUN_PARAMS), raw(f, GUN_PARAMS)
    if o_gp != n_gp:
        lst, _ = parse_default_sounds(o_gp); p = DEFAULT_SOUNDS_AT + 4 + 40 * len(lst); state_id = U('<iq', n_gp, p + 28)[1]
        assert n_gp == grow_default_sounds(o_gp, unlock_id, state_id), 'GunParameters differs beyond the appended default sound'
        sr = raw(f, state_id); name = K.rstring(sr, K.mb_head(sr)[4])[0]
        assert state_id in oa.objects and state_ref(f, name) == state_id
        changed.add((SA1, GUN_PARAMS))
        print('  GunParameters.defaultGunSounds: 31 entries, last = Boltgun -> PlayerWeaponSoundSet / %s (state reference %d)' % (name, state_id))
    else:
        print('  GunParameters unchanged: the Boltgun plays the default set (SFX_01) until another is chosen in the case')
    return mine, changed


# ------------------------------------------------------------------ Wwise bank: an own pistol sound set (SFX_07)
# The pistol switch container (K.PISTOL_SWITCH, state group PlayerWeaponSoundSet) has six children: the branches of
# SFX_01..SFX_06, every one the default set of some stock gun. Its switch list also maps SFX_07 to node 469617510,
# which does not exist in the bank (a pistol on SFX_07 is silent). add_pistol_sound_set creates that node: a copy of
# the 47 HIRC items of the SFX_01 branch (3 switch, 4 blend, 8 random, 32 Sound) under new ids, root id 469617510,
# Sounds pointing at the bolter PCM media, and adds the root to the switch's child list. SFX_01 itself is not touched.
SFX07_STATE, SFX07_ROOT, SFX07_NAME = 2872857546, 469617510, 'SFX_07'
NEW_NODE_BASE = 1074000001           # 46 unused HIRC ids (checked against every 4-byte pattern of the HIRC chunk)
N_BRANCH = 47


def _branch(bank, bk, root):
    sub = [k for k in bk['order'] if k[0] in (K.SOUND, K.RANSEQ, K.SWITCH, K.MIXER, K.BLEND) and K.bnk_under(bank, bk, k[1], root)]
    pos = {k: n for n, k in enumerate(bk['order'])}; at = [pos[k] for k in sub]
    assert at == list(range(at[0], at[0] + len(sub))) and sub[-1] == (K.SWITCH, root), 'branch is not one block ending in its root'
    return sub, at[-1]


def _switch_children(bank, bk):
    """-> (offset of numChildren inside the bank, child ids, {state: [nodes]}) of the pistol switch container."""
    _, p, sz = bk['items'][(K.SWITCH, K.PISTOL_SWITCH)]; body = bank[p:p + sz]
    q = body.find(struct.pack('<BI', 1, 2605511097)); assert q > 0 and body.count(struct.pack('<BI', 1, 2605511097)) == 1
    r = q + 5 + 4 + 1; n = U('<I', body, r)[0]; kids = [U('<I', body, r + 4 + 4 * i)[0] for i in range(n)]
    s = r + 4 + 4 * n; g = U('<I', body, s)[0]; s += 4; states = {}
    for _ in range(g):
        sid, c = U('<II', body, s); states[sid] = [U('<I', body, s + 8 + 4 * i)[0] for i in range(c)]; s += 8 + 4 * c
    m = U('<I', body, s)[0]; assert s + 4 + 14 * m == sz, 'switch container layout'
    return p + r, kids, states


def add_pistol_sound_set(bank, media):
    """bank = the stock Global.bnk; media = K.bolter_media(bank) = [(stock media id, new media id, layer, variant, wem)].
    -> new bank bytes: media appended to DIDX/DATA (as K.patch_bank does), SFX_07 branch created. SFX_01 stays stock."""
    import hashlib
    assert hashlib.sha256(bank).hexdigest() == K.BANK_SHA256, 'Global.bnk is not the 1.6.0.2 original'
    bk = K.bnk_parse(bank); c = bk['c']; b = bank
    kids_at, kids, states = _switch_children(b, bk)
    assert states[K.SFX01_STATE] == [K.SFX01_ROOT] and states[SFX07_STATE] == [SFX07_ROOT] and SFX07_ROOT not in kids
    assert kids == sorted(kids) and K.SFX01_ROOT in kids and K.bnk_node(bk, SFX07_ROOT) is None
    hh = b[c[b'HIRC'][0]:c[b'HIRC'][0] + c[b'HIRC'][1]]; assert hh.count(struct.pack('<I', SFX07_ROOT)) == 2, 'node 469617510 is referenced from somewhere unexpected'
    sub, last = _branch(b, bk, K.SFX01_ROOT); assert len(sub) == N_BRANCH
    idmap = {K.SFX01_ROOT: SFX07_ROOT}
    for t, i in sub[:-1]: idmap[i] = NEW_NODE_BASE + len(idmap) - 1
    hirc0 = b[c[b'HIRC'][0]:c[b'HIRC'][0] + c[b'HIRC'][1]]
    assert all(hirc0.find(struct.pack('<I', v)) < 0 for v in idmap.values() if v != SFX07_ROOT), 'new node id already in HIRC'
    new_of = {sid: (nid, w) for sid, nid, _, _, w in media}; assert len(new_of) == 16
    assert not {nid for nid, _ in new_of.values()} & ({i for i, _, _ in bk['didx']} | {i for _, i in bk['order']}), 'new media id in use'
    pat = {struct.pack('<I', o): struct.pack('<I', n) for o, n in idmap.items()}
    clones = b''; used = set()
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
    assert used == set(new_of)
    # the switch container: one more child (list kept sorted), item size + 4
    _, sp, ssz = bk['items'][(K.SWITCH, K.PISTOL_SWITCH)]; nk = sorted(kids + [SFX07_ROOT])
    sw = (b[sp - 9:sp - 8] + struct.pack('<I', ssz + 4 + 4) + b[sp - 4:kids_at] + struct.pack('<I', len(nk))
          + b''.join(struct.pack('<I', k) for k in nk) + b[kids_at + 4 + 4 * len(kids):sp + ssz])
    ho, hn = c[b'HIRC']; _, lp, lsz = bk['items'][sub[-1]]; cut = lp + lsz
    hirc = (struct.pack('<I', U('<I', b, ho)[0] + N_BRANCH) + b[ho + 4:cut] + clones + b[cut:sp - 9] + sw + b[sp + ssz:ho + hn])
    # media: appended exactly as K.patch_bank does
    align = U('<I', b, c[b'BKHD'][0] + 12)[0] & 0xFFFF; assert align == 16 and (12 * len(media)) % align == 0
    do, dn = c[b'DATA']; xo, xn = c[b'DIDX']; new_idx = b''; blob = b''; end = dn
    for sid, nid, layer, v, w in media:
        pad = -end % align; blob += b'\0' * pad + w; new_idx += struct.pack('<III', nid, end + pad, len(w)); end += pad + len(w)
    assert ho + hn == len(b) and do + dn + 8 == ho, 'HIRC is expected to be the last chunk, right after DATA'
    res = (b[:xo - 4] + struct.pack('<I', xn + len(new_idx)) + b[xo:xo + xn] + new_idx + b'DATA' + struct.pack('<I', end)
           + b[do:do + dn] + blob + b'HIRC' + struct.pack('<I', len(hirc)) + hirc)
    print('bank: %d PCM media appended (ids %d..%d), pistol sound set %s created as node %d: %d HIRC items cloned from the '
          'SFX_01 branch (new ids %d..%d), switch %d has %d children; bank %d -> %d bytes'
          % (len(media), media[0][1], media[-1][1], SFX07_NAME, SFX07_ROOT, N_BRANCH, NEW_NODE_BASE, NEW_NODE_BASE + N_BRANCH - 2,
             K.PISTOL_SWITCH, len(nk), len(bank), len(res)))
    return res


def verify_pistol_sound_set(old, new, media):
    """the bank made by add_pistol_sound_set against the stock one. media = K.bolter_media(old)."""
    import hashlib
    assert hashlib.sha256(old).hexdigest() == K.BANK_SHA256
    A, B = K.bnk_parse(old), K.bnk_parse(new); ca, cb = A['c'], B['c']
    seg = lambda x, cc, t: x[cc[t][0]:cc[t][0] + cc[t][1]]
    assert seg(old, ca, b'BKHD') == seg(new, cb, b'BKHD')
    na = len(A['didx']); assert B['didx'][:na] == A['didx'] and len(B['didx']) == na + len(media)
    assert new[cb[b'DATA'][0]:cb[b'DATA'][0] + ca[b'DATA'][1]] == seg(old, ca, b'DATA') and cb[b'DATA'][0] % 16 == 0
    ids = [i for i, _, _ in B['didx']]; assert ids == sorted(ids) and len(set(ids)) == len(ids)
    idx = {i: (o, n) for i, o, n in B['didx']}; do, dn = cb[b'DATA']; spans = sorted((o, o + n) for _, o, n in B['didx'])
    assert all(x[1] <= y[0] for x, y in zip(spans, spans[1:])) and spans[-1][1] == dn and all(o % 16 == 0 for o, _ in spans)
    for (sid, nid, layer, v, w), (i, o, n) in zip(media, B['didx'][na:]):
        assert i == nid and new[do + o:do + o + n] == w, 'new media differs'
    sub, last = _branch(old, A, K.SFX01_ROOT); nsub, nlast = _branch(new, B, SFX07_ROOT)
    assert len(sub) == len(nsub) == N_BRANCH and K.bnk_parent(new, B, SFX07_ROOT) == K.PISTOL_SWITCH
    assert B['order'] == A['order'][:last + 1] + nsub + A['order'][last + 1:], 'HIRC order'
    all_ids = [i for _, i in B['order']]; assert len(set(all_ids)) == len(all_ids), 'HIRC id used twice'
    item = lambda x, P, k: x[P['items'][k][1] - 9:P['items'][k][1] + P['items'][k][2]]
    for k in A['order']:
        if k != (K.SWITCH, K.PISTOL_SWITCH): assert item(old, A, k) == item(new, B, k), ('stock HIRC item changed', k)
    ka, kids_a, st_a = _switch_children(old, A); kb, kids_b, st_b = _switch_children(new, B)
    assert st_a == st_b and kids_b == sorted(kids_a + [SFX07_ROOT]) and st_b[SFX07_STATE] == [SFX07_ROOT]
    so, sn = item(old, A, (K.SWITCH, K.PISTOL_SWITCH)), item(new, B, (K.SWITCH, K.PISTOL_SWITCH))
    assert len(sn) == len(so) + 4 and sn[:1] == so[:1] and sn[5:9] == so[5:9] and old[ka + 4 + 4 * len(kids_a):A['items'][(K.SWITCH, K.PISTOL_SWITCH)][1] + A['items'][(K.SWITCH, K.PISTOL_SWITCH)][2]] == \
        new[kb + 4 + 4 * len(kids_b):B['items'][(K.SWITCH, K.PISTOL_SWITCH)][1] + B['items'][(K.SWITCH, K.PISTOL_SWITCH)][2]]
    assert all(K.bnk_node(B, k) is not None for k in kids_b), 'switch child without a node'
    idmap = {o[1]: n[1] for o, n in zip(sub, nsub)}; assert all(o[0] == n[0] for o, n in zip(sub, nsub))
    back = {struct.pack('<I', n): struct.pack('<I', o) for o, n in idmap.items()}; new_of = {sid: nid for sid, nid, _, _, _ in media}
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
            x[:13] = y[:13]
        assert x == y, ('cloned HIRC item differs from its source beyond ids', t, oi)
        assert K.bnk_parent(new, B, ni) == (K.PISTOL_SWITCH if oi == K.SFX01_ROOT else idmap[K.bnk_parent(old, A, oi)])
    for k in B['order']:                                     # only the 32 cloned Sounds may play the new media
        if k[0] == K.SOUND:
            src = K.bnk_sound(new, B, k[1])[2]; assert (src in new_of.values()) == (k in nsub)
    print('bank: stock media, stock DATA bytes and %d stock HIRC items identical; switch %d gained child %d (state %s); '
          '%d cloned items equal the SFX_01 branch up to ids, their 32 Sounds play the %d PCM media; SFX_01 untouched'
          % (len(A['order']) - 1, K.PISTOL_SWITCH, SFX07_ROOT, SFX07_NAME, N_BRANCH, len(media)))


def cmd_banktest(a):
    import zipfile
    with zipfile.ZipFile(a.obb) as z: bank = z.read(K.BANK_NAME)
    media = K.bolter_media(bank); new = add_pistol_sound_set(bank, media); verify_pistol_sound_set(bank, new, media)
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
    add_gun_entry(bf, sound_state=a.sound_state or None)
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
    p = sp.add_parser('banktest'); p.add_argument('obb', nargs='?', default=os.path.join(HOME, 'original', 'main.2105.com.cloudheadgames.pistolwhip.obb'))
    a = ap.parse_args(); globals()['cmd_' + a.cmd](a)
