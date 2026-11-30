"""pw_menus - kit feature "menus_on_top": the game's death and pause menus drawn in front of everything.

In a Gunkata level the game's obstacles are invisible and the level's own scenery stands round them. The death and
pause menus are world-space canvases about 6.3 m ahead of the player, so scenery between the player and the menu
hides it, and the player thinks the game froze (seen in a headset, twice). Scenery is made by code at run time and
cannot be put on another layer in data, and it cannot react to death or pause. So the kit moves the menus instead:

A. resources.assets, each camera rig the game may use on this build: the rig already carries an Overlay camera in
   its main camera's URP camera stack (OverlayCamera: inactive, disabled, culling mask layer 15, depth not cleared).
   The kit switches it on, makes it draw layer 31 alone and makes it clear depth first:
       GameObject    m_IsActive        0 -> 1
       Camera        m_Enabled         0 -> 1
       Camera        m_CullingMask     0x00008000 -> 0x80000000
       UniversalAdditionalCameraData (URP, raw)  m_ClearDepth (int at its byte offset, 96)  0 -> 1
   The main camera already leaves layer 31 out (mask 0x7FFFFFFF) and is not changed.
B. level1: every GameObject under the three menu canvases (death, pause, soft pause) that carries no Collider or
   Rigidbody goes to layer 31. The button triggers keep their layer, so the laser pointer (layers 5 and 25) still
   hits them.

Everything is found again in the file being patched by PATH and CLASS, and compared with what the build description
pins (`menus_on_top` in kit/platforms/*.py, written by modkit/tools/describe_menus.py from the original data). Any
difference stops the build before anything is changed. The rule that keeps a menu from vanishing: the canvases move
to layer 31 only when EVERY rig the description says the game may use on that build draws layer 31 after the patch
(through its patched overlay camera, or because its main camera already draws every layer). A description in which
that does not hold for some rig does not apply the feature at all (`applies`: false), and `plan` refuses one that
says otherwise. Steam 1.6.0.3 is such a build: see the description's `why`.
"""
import struct

import platforms

P = platforms.active()
U = struct.unpack_from
FEATURE = 'menus_on_top'
SECTION = P.doc.get(FEATURE) or {}
PHYSICS = ('BoxCollider', 'SphereCollider', 'CapsuleCollider', 'MeshCollider', 'Rigidbody')
OVERLAY_NAME = 'OverlayCamera'
OVERLAY_STOCK_MASK = 1 << 15
BASE, OVERLAY = 0, 1                 # URP CameraRenderType


class MenusError(platforms.PlatformError):
    """The data or the description is not what this feature was written for: nothing is changed."""


def _need(cond, *why):
    if not cond:
        raise MenusError('menus_on_top (%s): %s' % (P.id, ' '.join(str(w) for w in why)))


# ---------------------------------------------------------------------------------------------- reading objects
# UnityPy keeps an edited object's new bytes in `o.data` and goes on reading the OLD bytes through read_typetree and
# get_raw_data. Everything here reads through these two, so that checks made after `apply` in the same session (and
# the tests) see the edited objects, as a reload from disk does.
def _raw(o):
    data = getattr(o, 'data', None)
    return bytes(data) if data is not None else o.get_raw_data()


def _tree(o):
    if getattr(o, 'data', None) is None:
        return o.read_typetree()
    from UnityPy.helpers import TypeTreeHelper
    from UnityPy.streams import EndianBinaryReader
    return TypeTreeHelper.read_typetree(o._get_typetree_node(), EndianBinaryReader(bytes(o.data), endian=o.reader.endian), as_dict=True,
                                        byte_size=len(o.data), assetsfile=o.assets_file)


# ---------------------------------------------------------------------------------------------- the URP camera data
def uacd(raw, script_id):
    """The fields of a UniversalAdditionalCameraData MonoBehaviour (URP 14, empty name) this feature reads, with the
    byte offset of m_ClearDepth. Asserts the layout: script, empty name, renderer index -1, m_Version 2, total size."""
    _need(len(raw) >= 64 and U('<iq', raw, 16)[1] == script_id and U('<I', raw, 28)[0] == 0, 'not a URP camera data object with an empty name')
    ctype = U('<i', raw, 44)[0]; n = U('<I', raw, 48)[0]
    _need(n < 8, 'camera stack of', n)
    stack = [list(U('<iq', raw, 52 + 12 * i)) for i in range(n)]
    p = 52 + 12 * n                                   # rendererIndex
    clear_at = p + 4 + 4 + 12 + 4 + 4 + 4 + 4 + 4 + 4  # ... volumeLayerMask, volumeTrigger, update mode, postFX, AA, AA quality, stopNaN, dithering
    version_at = clear_at + 4 * 3 + 4 + 16 + 16 + 4 + 4
    _need(len(raw) == version_at + 4 + 24, 'URP camera data of', len(raw), 'bytes')
    _need(U('<f', raw, version_at)[0] == 2.0 and U('<i', raw, p)[0] == -1, 'URP camera data version or renderer index')
    return dict(type=ctype, stack=stack, clear_at=clear_at, clear=U('<i', raw, clear_at)[0], allow_xr=U('<i', raw, clear_at + 4)[0])


# ---------------------------------------------------------------------------------------------- hierarchy, by path
class Tree:
    """Paths of one serialized file, read lazily from its Transforms. Only what is asked for is parsed."""

    def __init__(self, file):
        self.file, self.index = file, platforms._Index(file)
        self._tr = {}

    def go(self, pid):
        return _tree(self.file.objects[pid])

    def transform(self, go_pid):
        """(transform pathID, its typetree) of a GameObject."""
        if go_pid not in self._tr:
            for c in self.go(go_pid)['m_Component']:
                o = self.file.objects[c['component']['m_PathID']]
                if o.type.name in ('Transform', 'RectTransform'):
                    self._tr[go_pid] = (o.path_id, _tree(o)); break
            else:
                raise MenusError('GameObject %d has no Transform' % go_pid)
        return self._tr[go_pid]

    def children(self, go_pid):
        out = []
        for ch in self.transform(go_pid)[1]['m_Children']:
            out.append(_tree(self.file.objects[ch['m_PathID']])['m_GameObject']['m_PathID'])
        return out

    def name(self, go_pid):
        return self.go(go_pid)['m_Name']

    def find(self, path):
        """The one GameObject at `path` (names joined by '/', from a root). Two at one path stop the build."""
        parts = path.split('/')
        level = [g for g in self.index.owners(parts[0]) if self.transform(g)[1]['m_Father']['m_PathID'] == 0]
        for part in parts[1:]:
            level = [c for g in level for c in self.children(g) if self.name(c) == part]
        _need(len(level) == 1, 'expected one GameObject at', repr(path), 'found', level)
        return level[0]

    def components(self, go_pid):
        return [(self.file.objects[c['component']['m_PathID']].type.name, c['component']['m_PathID']) for c in self.go(go_pid)['m_Component']]


# ---------------------------------------------------------------------------------------------- what the data says
def _rig(tree, root, script_id, layer):
    """Every camera of one rig prefab, and whether the rig can draw `layer` now and after the patch."""
    cams = []
    for rel, g in _walk_rel(tree, root):
        for kind, cid in tree.components(g):
            if kind != 'Camera':
                continue
            d = _tree(tree.file.objects[cid])
            data = [m for k, m in tree.components(g) if k == 'MonoBehaviour' and U('<iq', _raw(tree.file.objects[m]), 16)[1] == script_id]
            _need(len(data) == 1, 'camera', cid, 'at', rel, 'has', len(data), 'URP camera data objects')
            u = uacd(_raw(tree.file.objects[data[0]]), script_id)
            cams.append({'path': rel, 'game_object': g, 'camera': cid, 'urp_data': data[0], 'active': _active(tree, root, g),
                         'enabled': int(d['m_Enabled']), 'mask': d['m_CullingMask']['m_Bits'], 'type': u['type'],
                         'stack': [pid for fid, pid in u['stack'] if fid == 0], 'clear_depth': u['clear'], 'allow_xr': u['allow_xr'],
                         'clear_depth_at': u['clear_at']})
    return cams


def _walk_rel(tree, root):
    out, stack = [], [('', root)]
    while stack:
        rel, g = stack.pop(0)
        out.append((rel, g))
        stack[0:0] = [((rel + '/' if rel else '') + tree.name(c), c) for c in tree.children(g)]
    return out


def _active(tree, root, g):
    """The GameObject and every ancestor up to the rig root are active."""
    while True:
        if not tree.go(g)['m_IsActive']:
            return False
        if g == root:
            return True
        father = tree.transform(g)[1]['m_Father']['m_PathID']
        g = _tree(tree.file.objects[father])['m_GameObject']['m_PathID']


def draws(cams, layer):
    """Does a rig with these cameras draw `layer`: an active, enabled Base camera whose mask has it, or an active,
    enabled Overlay camera whose mask has it and that is in the stack of an active, enabled Base camera."""
    bit = 1 << layer
    live = [c for c in cams if c['active'] and c['enabled']]
    stacked = {pid for c in live if c['type'] == BASE for pid in c['stack']}
    return any(c['mask'] & bit and (c['type'] == BASE or c['type'] == OVERLAY and c['camera'] in stacked) for c in live)


def verdict(cams, layer):
    """-> ('draws', why) | ('overlay', why, base, overlay) | ('cannot', why) for one rig, from its stock cameras."""
    if draws(cams, layer):
        return ('draws', 'a camera of the rig already draws layer %d' % layer)
    bases = [c for c in cams if c['active'] and c['enabled'] and c['type'] == BASE]
    over = [c for c in cams if c['path'].rsplit('/', 1)[-1] == OVERLAY_NAME]
    if len(over) != 1:
        return ('cannot', 'the rig has %d cameras named %s' % (len(over), OVERLAY_NAME))
    o = over[0]
    holders = [b for b in bases if o['camera'] in b['stack']]
    if len(holders) != 1:
        return ('cannot', 'its %s is in the camera stack of %d active main cameras (the stack is empty in the data)' % (OVERLAY_NAME, len(holders)))
    b = holders[0]
    stock = (o['type'] == OVERLAY and o['clear_depth'] == 0 and o['allow_xr'] == 1 and o['mask'] == OVERLAY_STOCK_MASK
             and not o['enabled'] and b['mask'] & (1 << layer) == 0
             and _parent_path(o['path']) == b['path'] and not o['active'])
    if not stock:
        return ('cannot', 'its %s is not the stock overlay camera this feature was written for' % OVERLAY_NAME)
    return ('overlay', 'its %s is in the main camera\'s stack: switched on, it draws layer %d after the world, depth cleared' % (OVERLAY_NAME, layer), b, o)


def _parent_path(path):
    return path.rsplit('/', 1)[0] if '/' in path else ''


def describe(files, section=None):
    """What the data says, for the description: every possible rig's cameras and verdict, the canvases and the
    objects under them that move or stay, and whether the feature applies. `files` = {name: SerializedFile} of
    the ORIGINAL data. The names it starts from (rigs, canvases, layer, URP script) are the section's own."""
    s = section or SECTION
    layer, script = s['layer'], s['urp_camera_data_script']
    res, lv = files[P.file('res')], files[P.file('lv1')]
    rt = Tree(res)
    rigs = {}
    for name in s['possible_rigs']:
        root = rt.find(name)
        cams = _rig(rt, root, script, layer)
        v = verdict(cams, layer)
        entry = {'root': root, 'verdict': v[0], 'why': v[1],
                 'cameras': [{k: c[k] for k in ('path', 'game_object', 'camera', 'urp_data', 'active', 'enabled', 'mask', 'type', 'stack', 'clear_depth')}
                             for c in cams]}
        if v[0] == 'overlay':
            b, o = v[2], v[3]
            entry['patch'] = {'game_object': o['game_object'], 'camera': o['camera'], 'urp_data': o['urp_data'],
                              'clear_depth_at': o['clear_depth_at'], 'base_camera': b['camera']}
        rigs[name] = entry
    applies = all(r['verdict'] in ('overlay', 'draws') for r in rigs.values())
    lt = Tree(lv)
    canvases = []
    for path in s['canvases']:
        root = lt.find(path)
        moved, kept = [], []
        for rel, g in _walk_rel(lt, root):
            kinds = {k for k, _ in lt.components(g)}
            layer_now = lt.go(g)['m_Layer']
            (kept if kinds & set(PHYSICS) else moved).append([g, layer_now])
        moved.sort(); kept.sort()
        canvases.append({'path': path, 'game_object': root, 'moved': moved, 'kept': kept})
    why = ('every rig the game may use on this build draws layer %d after the patch' % layer if applies else
           'not applied: %s' % '; '.join('%s %s' % (n, r['why']) for n, r in sorted(rigs.items()) if r['verdict'] == 'cannot'))
    return {'applies': applies, 'why': why, 'rigs': rigs, 'menu_objects': canvases}


FOUND_KEYS = ('applies', 'why', 'rigs', 'menu_objects')


def found_of(section=None):
    s = section or SECTION
    return {k: s[k] for k in FOUND_KEYS if k in s}


def available(section=None):
    s = section or SECTION
    return bool(s) and bool(s.get('applies'))


def plan(section=None):
    """The changes the description asks for: {(file key, pathID): [(field, old, new)]}. Refuses a description whose
    canvases would land on a layer some possible rig cannot draw (the invariant), whatever `applies` says."""
    s = section or SECTION
    _need(s, 'the build description has no menus_on_top section')
    layer = s['layer']
    changes = {}
    if not s['applies']:
        return changes
    for name in s['possible_rigs']:
        r = s['rigs'][name]
        _need(r['verdict'] in ('overlay', 'draws'), 'the description applies the feature, but the rig', name, 'cannot draw layer', layer)
        after = [dict(c) for c in r['cameras']]
        if r['verdict'] == 'overlay':
            p = r['patch']
            for c in after:
                if c['camera'] == p['camera']:
                    c.update(active=True, enabled=1, mask=1 << layer)
            changes[('res', p['game_object'])] = [('m_IsActive', 0, 1)]
            changes[('res', p['camera'])] = [('m_Enabled', 0, 1), ('m_CullingMask.m_Bits', OVERLAY_STOCK_MASK, 1 << layer)]
            changes[('res', p['urp_data'])] = [('m_ClearDepth@%d' % p['clear_depth_at'], 0, 1)]
        _need(draws(after, layer), 'after the patch the rig', name, 'would not draw layer', layer)
    for c in s['menu_objects']:
        for g, old in c['moved']:
            _need(old != layer, 'a menu object is already on layer', layer)
            changes[('lv1', g)] = [('m_Layer', old, layer)]
    return changes


def pinned_objects(section=None):
    """Every stock object this feature may change, whether or not the description applies it."""
    s = section or SECTION
    out = set()
    for r in (s.get('rigs') or {}).values():
        if r.get('patch'):
            out |= {('res', r['patch'][k]) for k in ('game_object', 'camera', 'urp_data')}
    for c in s.get('menu_objects') or []:
        out |= {('lv1', g) for g, _ in c['moved']}
    return out


# ---------------------------------------------------------------------------------------------- build
def _roundtrip(o):
    from UnityPy.helpers import TypeTreeHelper
    from UnityPy.streams import EndianBinaryWriter

    def write(d):
        w = EndianBinaryWriter(endian=o.reader.endian)
        TypeTreeHelper.write_typetree(d, o._get_typetree_node(), w, o.assets_file)
        return bytes(w.bytes)
    return write


def _get(d, field):
    for part in field.split('.'):
        d = d[part]
    return d


def _set(d, field, value):
    parts = field.split('.')
    for part in parts[:-1]:
        d = d[part]
    old = d[parts[-1]]
    d[parts[-1]] = type(old)(value) if isinstance(old, (bool, int)) else value


def expected_bytes(o, fields):
    """The original object `o` with exactly `fields` changed: [(field, old, new)]. A typetree field is written
    through the typetree (whose round trip is checked to be byte exact); 'm_ClearDepth@N' is the int at byte N."""
    raw = _raw(o)
    tree_fields = [f for f in fields if '@' not in f[0]]
    if tree_fields:
        write = _roundtrip(o); d = _tree(o)
        _need(write(d) == raw, 'the typetree of object', o.path_id, 'does not write back byte for byte')
        for field, old, new in tree_fields:
            _need(int(_get(d, field)) == old, 'object', o.path_id, field, 'is', _get(d, field), 'not', old)
            _set(d, field, new)
        raw = write(d)
    b = bytearray(raw)
    for field, old, new in fields:
        if '@' in field:
            at = int(field.split('@')[1])
            _need(U('<i', b, at)[0] == old, 'object', o.path_id, field, 'is', U('<i', b, at)[0], 'not', old)
            struct.pack_into('<i', b, at, new)
    return bytes(b)


def apply(bf, section=None):
    """Patch the opened original data (bf.files). Re-derives the section from the data first and stops on any
    difference from the description. -> number of objects changed (0 when the description does not apply it)."""
    s = section or SECTION
    got = describe(bf.files, s)
    _need(got == found_of(s), 'the data is not what the description pins; run modkit/tools/describe_menus.py and compare')
    changes = plan(s)
    for (key, pid), fields in sorted(changes.items()):
        o = bf.files[P.file(key)].objects[pid]
        o.set_raw_data(expected_bytes(o, fields))
    if changes:
        check_drawn(bf.files, s)
    print('menus on top: %s; %d stock objects changed (%s)' % (
        s['why'], len(changes), ', '.join('%d in %s' % (sum(1 for k, _ in changes if k == key), P.file(key)) for key in ('res', 'lv1'))))
    return len(changes)


def check_drawn(files, section=None):
    """The invariant, on data as it now is: every menu object is on a layer that every possible rig draws."""
    s = section or SECTION
    res, lv = files[P.file('res')], files[P.file('lv1')]
    rt, lt = Tree(res), Tree(lv)
    rigs = {name: _rig(rt, s['rigs'][name]['root'], s['urp_camera_data_script'], s['layer']) for name in s['possible_rigs']}
    layers = set()
    for c in s['menu_objects']:
        for g, _ in c['moved']:
            layers.add(lt.go(g)['m_Layer'])
    for name, cams in sorted(rigs.items()):
        for layer in layers:
            _need(draws(cams, layer), 'the rig', name, 'does not draw layer', layer, 'that a menu is on')
    return {name: sorted(layers) for name in rigs}


# ---------------------------------------------------------------------------------------------- verify
def tree_diff(a, b, prefix=''):
    """[(field path, old, new)] of every leaf that differs between two typetrees."""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append((prefix + k, a.get(k), b.get(k)))
            else:
                out += tree_diff(a[k], b[k], prefix + k + '.')
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append((prefix.rstrip('.'), len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            out += tree_diff(x, y, prefix + '%d.' % i)
    elif a != b:
        out.append((prefix.rstrip('.'), a, b))
    return out


def raw_diff(a, b):
    """[(byte offset of a 4-byte int, old, new)] where two raw objects of one size differ."""
    _need(len(a) == len(b), 'raw sizes differ', len(a), len(b))
    spans = sorted({i // 4 * 4 for i in range(len(a)) if a[i] != b[i]})
    return [(at, U('<i', a, at)[0], U('<i', b, at)[0]) for at in spans]


def account(old_obj, new_obj, fields):
    """Fail unless the new object differs from the old one in exactly `fields` [(field, old, new)] and nothing else:
    typetree fields by a full typetree comparison (both objects round-trip byte exact, so no byte outside the tree
    can differ), raw fields ('name@offset') by a byte comparison."""
    a, b = _raw(old_obj), _raw(new_obj)
    want_tree = sorted((f, o, n) for f, o, n in fields if '@' not in f)
    want_raw = sorted((int(f.split('@')[1]), o, n) for f, o, n in fields if '@' in f)
    if want_raw:
        _need(not want_tree, 'mixed raw and typetree fields')
        got = raw_diff(a, b)
        _need(got == want_raw, 'object', new_obj.path_id, 'differs in', got, 'expected exactly', want_raw)
        return
    wa, wb = _roundtrip(old_obj), _roundtrip(new_obj)
    ta, tb = _tree(old_obj), _tree(new_obj)
    _need(wa(ta) == a and wb(tb) == b, 'object', new_obj.path_id, 'does not round-trip through its typetree')
    got = sorted((f, int(o), int(n)) for f, o, n in tree_diff(ta, tb))
    _need(got == want_tree, 'object', new_obj.path_id, 'differs in', got, 'expected exactly', want_tree)


def verify(A, B, changed, expected, section=None):
    """Account for every stock object this feature changes. `changed` = {file name: [(pathID, class)]} of the stock
    objects that differ between the original A and the build B; `expected` = whether the build record says the
    feature is on. -> the set {(file name, pathID)} it accounts for. Anything else this feature could touch must be
    unchanged."""
    s = section or SECTION
    differ = {(fn, pid) for fn, lst in changed.items() for pid, _ in lst}
    pinned = {(P.file(k), pid) for k, pid in pinned_objects(s)}
    if not expected:
        _need(not (differ & pinned), 'objects of the menus feature changed in a build without it:', sorted(differ & pinned)[:8])
        print('menus on top: not in this build; its %d objects are stock' % len(pinned))
        return set()
    _need(available(s), 'the build records the feature, but the description does not apply it on this build')
    changes = {(P.file(k), pid): f for (k, pid), f in plan(s).items()}
    _need(set(changes) <= differ, 'objects the feature changes are stock in the build:', sorted(set(changes) - differ)[:8])
    for (fn, pid), fields in sorted(changes.items()):
        account(A.files[fn].objects[pid], B.files[fn].objects[pid], fields)
    check_drawn(B.files, s)
    kinds = {}
    for (fn, pid) in changes:
        kinds[B.files[fn].objects[pid].type.name] = kinds.get(B.files[fn].objects[pid].type.name, 0) + 1
    print('menus on top: %d stock objects changed field by field as named and nothing else (%s); every possible rig (%s) '
          'draws layer %d, where the menus are' % (len(changes), ', '.join('%d %s' % (n, k) for k, n in sorted(kinds.items())),
                                                  ', '.join(s['possible_rigs']), s['layer']))
    return set(changes)
