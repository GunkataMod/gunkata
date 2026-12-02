"""packs.py - read and check an asset pack (docs/packs.md). Data only: nothing in a pack is ever executed.

    pack = load(path)            a folder or a .zip; raises PackError(code, message)

A pack is `pack.json` plus the binary files it lists, each with its size and sha256. This module is the only
reader: it parses the JSON strictly (no duplicate keys, no unknown keys, finite numbers only), reads the listed
files and nothing else (never a path outside the pack, never a link), enforces every limit below and checks every
cross reference against the allow-list in pack_bases.py. What it returns is plain dicts and numpy arrays; the
patcher (pw_packs.py) works from those and never opens the pack again.

It needs numpy and the standard library. It does not import UnityPy and never touches a game file.
"""
import hashlib
import json
import math
import os
import re
import stat
import zipfile

import numpy as np

import pack_bases as B

FORMAT = 1
FEATURES = ('enemy-set/1', 'prop-materials/1', 'prop-materials/2')     # what this kit can apply
SEE_THROUGH_FEATURE = 'prop-materials/2'               # the see-through kinds, glass and additive (opaque stand-ins on Steam)
RESERVED_CONTENT = ('player_guns', 'sounds')            # specified in docs/packs.md, not applied by this kit

# ---- limits (docs/packs.md, "Limits"). The loader refuses anything beyond them.
MAX_JSON_BYTES = 256 << 10
MAX_FILE_BYTES = 1 << 20
MAX_PACK_BYTES = 8 << 20
MAX_FILES = 64
MAX_SETS = 2
MAX_MATERIALS = 16                                      # per enemy set
MAX_PROP_MATERIALS = 16
MAX_MESHES = 48                                         # per pack
MAX_MESH_VERTICES = 12000
MAX_MESH_TRIANGLES = 3000
MAX_ENEMY_TRIANGLES = 3000                              # skinned mesh + its gun; all static parts; the mount
MAX_PACK_TRIANGLES = 60000
MAX_COORD = 8.0                                         # metres, any vertex coordinate
SCALE_RANGE = (0.5, 1.5)
MUZZLE_RANGE = 1.5
IMPULSE_RANGE = 5.0                                     # each component, m/s
IMPULSE_MAX = 6.0                                       # length
SPIN_RANGE = (0.0, 20.0)
MASS_RANGE = (0.05, 10.0)
MASS_SCALE_RANGE = (0.25, 4.0)
CUBES_RANGE = (4, 40)
CUBE_EDGE_RANGE = (0.03, 0.40)
DETACH_MAX = 4
DETACH_MIN_VERTICES = 12
RANK_MAX = 999                                          # layout ranks, which only the kit's own packs carry

RE_ID = re.compile(r'^[a-z0-9]+(?:[.-][a-z0-9]+)*$')
RE_SEMVER = re.compile(r'^(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})$')
RE_SET = re.compile(r'^[A-Z][A-Za-z0-9]{2,23}$')
RE_NAME = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,31}$')            # materials, meshes: names used inside the pack
RE_UNITY = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_ .-]{0,47}$')    # names the objects get in the game file
RE_FILE = re.compile(r'^(?:[a-z0-9][a-z0-9_-]{0,31}/)?[a-z0-9][a-z0-9_.-]{0,63}$')
RE_SHA = re.compile(r'^[0-9a-f]{64}$')
RESERVED_ID_PREFIX = 'gunkata.'
RESERVED_SETS = ('Marines', 'Programs')
RESERVED_PROP = {'Flat': ('Red', 'Gold', 'Blue', 'Bone'),
                 'Paint': ('Blue', 'Red', 'Gold', 'Bone', 'Gunmetal', 'Black', 'Green', 'White'),
                 'Glass': (), 'Additive': ()}
MATERIAL_KINDS = ('enemy_body', 'enemy_glow')
PROP_KINDS = {'paint': 'Paint', 'flat': 'Flat', 'glass': 'Glass', 'additive': 'Additive'}
PROP_KIND_ORDER = ('Flat', 'Paint', 'Glass', 'Additive')     # the order a pack's prop materials are written in
SEE_THROUGH = ('Glass', 'Additive')
OPACITY_RANGE = (0.05, 0.95)                            # glass: the share of the colour over what is behind it
STOCK_GLOW, STOCK_KEEP, ROLE_BODY, ROLE_GLOW = 'stock:glow', 'stock:keep', 'role:body', 'role:glow'


class PackError(Exception):
    """A pack that is refused. ``code`` is stable for callers; the message says what and where."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def fail(code, where, message):
    raise PackError(code, '%s: %s' % (where, message) if where else message)


# ------------------------------------------------------------------ strict JSON
def _no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise PackError('bad_json', 'pack.json: the key "%s" appears twice in one object' % key)
        out[key] = value
    return out


def _no_constant(text):
    raise PackError('bad_number', 'pack.json: %s is not a number a pack may hold' % text)


def parse_json(raw):
    if len(raw) > MAX_JSON_BYTES:
        fail('too_large', 'pack.json', '%d bytes, the limit is %d' % (len(raw), MAX_JSON_BYTES))
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        fail('bad_json', 'pack.json', 'not UTF-8')
    try:
        return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_no_constant)
    except PackError:
        raise
    except (ValueError, RecursionError) as error:
        fail('bad_json', 'pack.json', 'not JSON (%s)' % error)


class Check:
    """Reads one JSON object and remembers which keys were read, so that an unknown key is an error."""

    def __init__(self, value, where):
        if not isinstance(value, dict):
            fail('bad_type', where, 'expected an object')
        self.d, self.where, self.seen = value, where, set()

    def at(self, key):
        return '%s.%s' % (self.where, key) if self.where else key

    def has(self, key):
        return key in self.d

    def raw(self, key, required=True):
        self.seen.add(key)
        if key not in self.d:
            if required:
                fail('missing_key', self.where, 'the key "%s" is missing' % key)
            return None
        return self.d[key]

    def text(self, key, pattern=None, most=80, required=True, default=None):
        value = self.raw(key, required)
        if value is None:
            return default
        if not isinstance(value, str) or not value or len(value) > most or any(ord(c) < 32 for c in value):
            fail('bad_text', self.at(key), 'expected text of 1 to %d characters without control characters' % most)
        if pattern is not None and not pattern.match(value):
            fail('bad_name', self.at(key), '"%s" does not match %s' % (value, pattern.pattern))
        return value

    def choice(self, key, options, required=True, default=None):
        value = self.raw(key, required)
        if value is None:
            return default
        if not isinstance(value, str) or value not in options:
            fail('bad_choice', self.at(key), '%r is not one of %s' % (value, ', '.join(options)))
        return value

    def number(self, key, low, high, required=True, default=None):
        value = self.raw(key, required)
        if value is None:
            return default
        return number(value, self.at(key), low, high)

    def integer(self, key, low, high, required=True, default=None):
        value = self.raw(key, required)
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            fail('bad_number', self.at(key), 'expected a whole number from %d to %d' % (low, high))
        return value

    def vector(self, key, n, low, high, required=True, default=None):
        value = self.raw(key, required)
        if value is None:
            return default
        if not isinstance(value, list) or len(value) != n:
            fail('bad_type', self.at(key), 'expected a list of %d numbers' % n)
        return [number(v, '%s[%d]' % (self.at(key), i), low, high) for i, v in enumerate(value)]

    def items(self, key, most, required=True):
        value = self.raw(key, required)
        if value is None:
            return []
        if not isinstance(value, list) or len(value) > most:
            fail('bad_type' if not isinstance(value, list) else 'too_many', self.at(key), 'expected a list of at most %d entries' % most)
        return value

    def child(self, key, required=True):
        value = self.raw(key, required)
        return None if value is None else Check(value, self.at(key))

    def done(self):
        unknown = sorted(set(self.d) - self.seen)
        if unknown:
            fail('unknown_key', self.where, 'unknown key "%s"' % unknown[0])


def number(value, where, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        fail('bad_number', where, 'expected a number')
    value = float(value)
    if not math.isfinite(value):
        fail('bad_number', where, 'not a finite number')
    if not low <= value <= high:
        fail('out_of_range', where, '%r is outside %r to %r' % (value, low, high))
    return value


def version_tuple(text):
    return tuple(int(part) for part in text.split('.'))


# ------------------------------------------------------------------ the files of a pack
def _read_folder(path):
    """-> {relative name: bytes} of every regular file under a pack folder. Links and odd names are refused."""
    out, total = {}, 0
    for folder, folders, names in os.walk(path, followlinks=False):
        rel = os.path.relpath(folder, path).replace(os.sep, '/')
        for name in sorted(folders + names):
            full = os.path.join(folder, name)
            relative = name if rel == '.' else rel + '/' + name
            mode = os.lstat(full).st_mode
            if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                fail('bad_path', relative, 'a pack holds plain files only (no links, no devices)')
            if stat.S_ISDIR(mode):
                if rel != '.':
                    fail('bad_path', relative, 'folders may be one level deep')
                continue
            if relative != 'pack.json' and not RE_FILE.match(relative):
                fail('bad_path', relative, 'file names are lower case letters, digits, "_", "-" and ".", at most one folder deep')
            size = os.path.getsize(full)
            total += size
            if len(out) >= MAX_FILES + 1 or size > max(MAX_FILE_BYTES, MAX_JSON_BYTES) or total > MAX_PACK_BYTES:
                fail('too_large', relative, 'the pack is over its limits (%d files, %d bytes a file, %d bytes in all)'
                     % (MAX_FILES, MAX_FILE_BYTES, MAX_PACK_BYTES))
            with open(full, 'rb') as file:
                out[relative] = file.read(size + 1)
    return out


def _read_zip(path):
    out, total = {}, 0
    if os.path.getsize(path) > MAX_PACK_BYTES:
        fail('too_large', os.path.basename(path), 'the archive is over %d bytes' % MAX_PACK_BYTES)
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as error:
        fail('bad_zip', os.path.basename(path), 'not a zip archive (%s)' % error)
    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_FILES + 1:
            fail('too_large', os.path.basename(path), 'more than %d files' % MAX_FILES)
        for info in infos:
            name = info.filename
            if name.endswith('/') and RE_FILE.match(name[:-1] + '/x'):
                continue                                             # a folder entry
            if name != 'pack.json' and not RE_FILE.match(name):
                fail('bad_path', name, 'file names are lower case letters, digits, "_", "-" and ".", at most one folder deep, '
                     'and never absolute or with ".."')
            if name in out:
                fail('duplicate', name, 'the archive holds this name twice')
            if info.flag_bits & 0x1 or (info.external_attr >> 16) & 0o170000 == 0o120000:
                fail('bad_path', name, 'encrypted entries and links are refused')
            total += info.file_size
            if info.file_size > max(MAX_FILE_BYTES, MAX_JSON_BYTES) or total > MAX_PACK_BYTES:
                fail('too_large', name, 'the pack is over its limits (%d bytes a file, %d bytes in all)' % (MAX_FILE_BYTES, MAX_PACK_BYTES))
            try:
                with archive.open(info) as file:
                    data = file.read(info.file_size + 1)
            except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as error:
                fail('bad_zip', name, 'cannot be read (%s)' % error)
            if len(data) != info.file_size:
                fail('bad_zip', name, 'is not the size the archive says')
            out[name] = data
    return out


def read_files(path):
    if os.path.isdir(path):
        return _read_folder(path)
    if os.path.isfile(path):
        return _read_zip(path)
    fail('no_pack', str(path), 'is neither a pack folder nor a pack archive')


# ------------------------------------------------------------------ meshes
class Mesh:
    """One mesh of a pack: positions and normals as float64 (V, 3), triangles (T, 3), submeshes [(material, triangles)],
    and for a skinned mesh `bones` (names) and `bone` (index into them per vertex)."""

    def __init__(self, name, unity_name, positions, normals, triangles, submeshes, bones, bone, rank):
        self.name, self.unity_name, self.P, self.N, self.T = name, unity_name, positions, normals, triangles
        self.submeshes, self.bones, self.bone, self.rank = submeshes, bones, bone, rank
        self.users = []

    @property
    def tris(self):
        return len(self.T)

    def sub_triangles(self):
        out, at = [], 0
        for _, n in self.submeshes:
            out.append(self.T[at:at + n]); at += n
        return out


def read_mesh(name, spec, where, files, used_files, trusted):
    c = Check(spec, where)
    file_name = c.raw('file')
    if not isinstance(file_name, str) or not RE_FILE.match(file_name):
        fail('bad_path', c.at('file'), '%r: file names are lower case letters, digits, "_", "-" and ".", at most one folder deep, '
             'never absolute and never with ".."' % (file_name,))
    kind = c.choice('float', ('f4', 'f8'))
    nv = c.integer('vertices', 3, MAX_MESH_VERTICES)
    nt = c.integer('triangles', 1, MAX_MESH_TRIANGLES)
    unity = c.text('unity_name', RE_UNITY, 48)
    rank = read_rank(c, trusted)
    bones = None
    if c.has('bones'):
        bones = [b for b in c.items('bones', 64)]
        if not bones or not all(isinstance(b, str) and RE_UNITY.match(b) for b in bones) or len(set(bones)) != len(bones):
            fail('bad_name', c.at('bones'), 'expected a list of different bone names')
    subs = []
    for i, entry in enumerate(c.items('submeshes', 8)):
        s = Check(entry, '%s.submeshes[%d]' % (where, i))
        material = s.text('material', None, 40)
        subs.append((material, s.integer('triangles', 1, MAX_MESH_TRIANGLES))); s.done()
    c.done()
    if not subs or sum(n for _, n in subs) != nt:
        fail('bad_mesh', where, 'the submeshes must hold the %d triangles between them' % nt)
    if file_name not in files:
        fail('missing_file', where, 'the file "%s" is not in the pack' % file_name)
    if file_name in used_files:
        fail('duplicate', where, 'the file "%s" is used by two meshes' % file_name)
    used_files.add(file_name)
    data = files[file_name]; width = 4 if kind == 'f4' else 8
    want = nv * 6 * width + (nv if bones else 0) + nt * 6
    if len(data) != want:
        fail('bad_mesh', where, '"%s" is %d bytes; %d vertices and %d triangles as %s%s take %d'
             % (file_name, len(data), nv, nt, kind, ' with bones' if bones else '', want))
    at = nv * 3 * width
    P = np.frombuffer(data, '<' + kind, nv * 3, 0).reshape(nv, 3).astype('f8')
    N = np.frombuffer(data, '<' + kind, nv * 3, at).reshape(nv, 3).astype('f8'); at *= 2
    bone = None
    if bones:
        bone = np.frombuffer(data, 'u1', nv, at).astype(int); at += nv
        if bone.max() >= len(bones):
            fail('unknown_bone', where, 'a vertex names bone %d; the mesh lists %d bones' % (bone.max(), len(bones)))
        if sorted(set(bone.tolist())) != list(range(len(bones))):
            fail('bad_mesh', where, 'every listed bone must carry at least one vertex')
    T = np.frombuffer(data, '<u2', nt * 3, at).reshape(nt, 3).astype(int)
    if not (np.isfinite(P).all() and np.isfinite(N).all()):
        fail('bad_number', where, 'a position or normal is not a finite number')
    if np.abs(P).max() > MAX_COORD:
        fail('out_of_range', where, 'a vertex lies more than %g m from the origin' % MAX_COORD)
    if np.abs(np.linalg.norm(N, axis=1) - 1.0).max() > 1e-3:
        fail('bad_mesh', where, 'normals must have length 1')
    if T.max() >= nv:
        fail('bad_mesh', where, 'a triangle names vertex %d; the mesh has %d' % (T.max(), nv))
    # vertices belong to one submesh each and are stored submesh after submesh, as the game's own meshes are
    owner = np.full(nv, -1); at = 0
    for i, (_, n) in enumerate(subs):
        used = np.unique(T[at:at + n]); at += n
        if (owner[used] != -1).any():
            fail('bad_mesh', where, 'two submeshes share a vertex')
        owner[used] = i
    if (owner < 0).any() or (np.diff(owner) < 0).any():
        fail('bad_mesh', where, 'every vertex must be used, and vertices must be stored submesh after submesh')
    # winding: cross(b - a, c - a) must agree with the normal of the triangle's first vertex (the game's convention)
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    if not ((g * N[T[:, 0]]).sum(1) > 0).all():
        fail('bad_mesh', where, 'a triangle is degenerate or wound against its normal')
    return Mesh(name, unity, P, N, T, subs, bones, bone, rank)


def read_rank(c, trusted):
    """`rank` places an object in the layout the kit's own packs share (pw_packs.py). No other pack may carry one."""
    if c.has('rank') and not trusted:
        fail('reserved', c.at('rank'), '"rank" is kept for the kit\'s own packs')
    return c.integer('rank', 0, RANK_MAX, required=False, default=RANK_MAX)


def colour(c, key, required=True):
    return c.vector(key, 3, 0.0, 1.0, required)


# ------------------------------------------------------------------ enemy sets
def read_set(spec, where, files, used_files, trusted):
    c = Check(spec, where)
    name = c.text('name', RE_SET, 24)
    based_on = c.choice('based_on', B.BASED_ON)
    if name in B.STOCK_SETS:
        fail('reserved', c.at('name'), '"%s" is one of the game\'s own enemy sets' % name)
    if name in RESERVED_SETS and not trusted:
        fail('reserved', c.at('name'), '"%s" is kept for the kit\'s own pack' % name)
    materials = {}
    for i, entry in enumerate(c.items('materials', MAX_MATERIALS, required=False)):
        m = Check(entry, '%s.materials[%d]' % (where, i))
        mname = m.text('name', RE_NAME, 32)
        if mname in materials or mname in ('glow', 'main'):
            fail('duplicate', m.at('name'), 'two materials are called "%s", or the name is "glow" or "main"' % mname)
        kind = m.choice('kind', MATERIAL_KINDS)
        col = colour(m, 'colour'); edge = colour(m, 'edge', required=False)
        if edge is not None and kind != 'enemy_body':
            fail('bad_choice', m.at('edge'), 'only an enemy_body material has an edge colour')
        unity = m.text('unity_name', RE_UNITY, 40, required=False, default='%s_%s' % (name, mname))
        materials[mname] = dict(name=mname, kind=kind, colour=col, edge=edge, unity_name=unity, rank=read_rank(m, trusted), index=i)
        m.done()
    meshes = {}
    mesh_specs = c.raw('meshes', required=False) or {}
    if not isinstance(mesh_specs, dict) or len(mesh_specs) > MAX_MESHES:
        fail('too_many', c.at('meshes'), 'expected an object of at most %d meshes' % MAX_MESHES)
    for mname, entry in mesh_specs.items():
        if not RE_NAME.match(mname):
            fail('bad_name', '%s.meshes' % where, '"%s" does not match %s' % (mname, RE_NAME.pattern))
        meshes[mname] = read_mesh(mname, entry, '%s.meshes.%s' % (where, mname), files, used_files, trusted)
        meshes[mname].index = len(meshes) - 1

    def mesh(owner, key, role, required=False):
        ref = owner.text(key, RE_NAME, 32, required=required)
        if ref is None:
            return None
        if ref not in meshes:
            fail('unknown_mesh', owner.at(key), 'the set has no mesh "%s"' % ref)
        meshes[ref].users.append(role)
        return meshes[ref]

    def material_ref(ref, at):
        if ref not in materials:
            fail('unknown_material', at, 'the set has no material "%s"' % ref)
        return ref

    def skin_materials(msh, at, stock_count, glow_at=None):
        """submesh materials of a skinned mesh: all "stock:keep" (the stock renderer's own materials, so as many
        submeshes as the stock mesh has), or each one a material of the set or "stock:glow" (the palette glow)."""
        refs = [m for m, _ in msh.submeshes]
        if all(r == STOCK_KEEP for r in refs):
            if len(refs) != stock_count:
                fail('bad_mesh', at, '"stock:keep" needs the %d submeshes of the stock mesh, this mesh has %d' % (stock_count, len(refs)))
            return None
        for r in refs:
            if r == STOCK_KEEP:
                fail('bad_choice', at, '"stock:keep" must be on every submesh or on none')
            if r != STOCK_GLOW: material_ref(r, at)
        if len(refs) < 2:
            fail('bad_mesh', at, 'a recoloured skinned mesh needs at least two submeshes')
        if glow_at is not None and (refs[glow_at] != STOCK_GLOW or refs[0] == STOCK_GLOW or materials[refs[0]]['kind'] != 'enemy_body'):
            fail('bad_choice', at, 'submesh 0 must be an enemy_body material and submesh %d "stock:glow": the game swaps its '
                 'shielded materials in by those indices' % glow_at)
        return refs

    def roles(msh, at, want):
        got = [m for m, _ in msh.submeshes]
        if got != want:
            fail('bad_mesh', at, 'its submesh materials must be %s, in this order (the stock part\'s), not %s' % (want, got))

    enemies = []; slots = {}; prefab_names = set()
    for i, entry in enumerate(c.items('enemies', len(B.SLOTS))):
        ew = '%s.enemies[%d]' % (where, i); e = Check(entry, ew)
        slot = e.choice('slot', B.SLOTS); base_name = e.choice('base', sorted(B.BASES))
        base = B.BASES[base_name]
        if base['slot'] != slot:
            fail('bad_choice', e.at('base'), '"%s" fills the slot %s, not %s' % (base_name, base['slot'], slot))
        if slot in slots:
            fail('duplicate', e.at('slot'), 'two enemies fill the slot %s' % slot)
        out = dict(slot=slot, base=base_name, index=i, rank=read_rank(e, trusted),
                   prefab_name=e.text('prefab_name', RE_UNITY, 48), scale=e.number('scale', *SCALE_RANGE, required=False, default=1.0))
        slots[slot] = out
        # ragdoll
        share = e.child('ragdoll', required=False)
        if share is not None:
            out['share'] = share.choice('share', B.SLOTS); share.done()
            if base['ragdoll'] == 'own':
                fail('bad_choice', e.at('ragdoll'), '"%s" has a ragdoll of its own' % base_name)
            if e.has('ragdoll_name'):
                fail('bad_choice', e.at('ragdoll_name'), 'an enemy that shares a ragdoll does not name one')
        else:
            if base['ragdoll'] == 'share':
                fail('missing_key', ew, '"%s" must share the ragdoll of another enemy of the set ("ragdoll": {"share": slot})' % base_name)
            out['ragdoll_name'] = e.text('ragdoll_name', RE_UNITY, 48)
        for n in (out['prefab_name'], out.get('ragdoll_name')):
            if n is not None:
                if n in prefab_names:
                    fail('duplicate', ew, 'two prefabs of the set are called "%s"' % n)
                prefab_names.add(n)
        # skinned mesh
        if base['bones'] is None:
            if e.has('mesh'):
                fail('bad_choice', e.at('mesh'), '"%s" is made of static parts and has no skinned mesh' % base_name)
            out['mesh'] = None
        else:
            msh = out['mesh'] = mesh(e, 'mesh', 'skin', required=True)
            if msh.bones is None:
                fail('bad_mesh', e.at('mesh'), 'the mesh "%s" has no bones' % msh.name)
            for b in msh.bones:
                if b not in base['bones']:
                    fail('unknown_bone', e.at('mesh'), '"%s" is not a bone of %s' % (b, base_name))
            out['slots'] = skin_materials(msh, e.at('mesh'), base['submeshes'], None if base.get('rig') == 'skull' else 1)
        # gun
        out['gun'] = None
        g = e.child('gun', required=False)
        if g is not None:
            mode = g.choice('mode', ('main', 'swap'))
            if mode not in base['guns']:
                fail('bad_choice', g.at('mode'), '"%s" allows the gun modes %s' % (base_name, base['guns'] or 'none'))
            gm = mesh(g, 'mesh', 'gun', required=True)
            roles(gm, g.at('mesh'), [STOCK_KEEP])
            out['gun'] = dict(mode=mode, mesh=gm, muzzle=g.vector('muzzle', 3, -MUZZLE_RANGE, MUZZLE_RANGE, required=(mode == 'main')))
            if mode == 'swap' and out['gun']['muzzle'] is not None:
                fail('bad_choice', g.at('muzzle'), 'the "swap" mode keeps the stock muzzle')
            g.done()
        # shield, mount, parts
        out['shield'] = None
        if e.has('shield'):
            if 'shield' not in base:
                fail('bad_choice', e.at('shield'), '"%s" carries no shield' % base_name)
            out['shield'] = mesh(e, 'shield', 'shield'); roles(out['shield'], e.at('shield'), ['role:' + r for r in base['shield']])
        out['mount'] = None
        if e.has('mount'):
            if 'mount' not in base:
                fail('bad_choice', e.at('mount'), '"%s" has no mount' % base_name)
            mt = out['mount'] = mesh(e, 'mount', 'mount')
            if mt.bones is None or any(b not in base['mount']['bones'] for b in mt.bones):
                fail('unknown_bone', e.at('mount'), 'the mount mesh must be skinned to bones of the mount of %s' % base_name)
            out['mount_slots'] = skin_materials(mt, e.at('mount'), base['mount']['submeshes'])
        out['parts'] = {}
        parts = e.child('parts', required=False)
        if parts is not None:
            for part in base.get('parts', {}):
                if parts.has(part):
                    out['parts'][part] = mesh(parts, part, 'part')
                    roles(out['parts'][part], parts.at(part), ['role:' + r for r in base['parts'][part]])
            parts.done()
        sm = e.child('static_materials', required=False); out['static_materials'] = {}
        if sm is not None:
            for key in ('body', 'glow', 'shield_glow'):
                ref = sm.text(key, RE_NAME, 32, required=False)
                if ref is not None:
                    material_ref(ref, sm.at(key))
                    want = 'enemy_body' if key == 'body' else 'enemy_glow'
                    if materials[ref]['kind'] != want:
                        fail('bad_choice', sm.at(key), 'needs an %s material' % want)
                    out['static_materials'][key] = ref
            sm.done()
        # death
        out['death'] = None
        d = e.child('death', required=False)
        if d is not None:
            if 'share' in out or out['mesh'] is None:
                fail('bad_choice', e.at('death'), 'only an enemy with a skinned mesh and a ragdoll of its own has death options')
            death = {}
            if d.has('cubes'):
                if 'cubes' not in base['death']:
                    fail('bad_choice', d.at('cubes'), '"%s" cannot shatter into cubes' % base_name)
                q = d.child('cubes'); edge = q.vector('edge', 2, *CUBE_EDGE_RANGE)
                if edge[0] > edge[1]:
                    fail('out_of_range', q.at('edge'), 'smallest edge first')
                death['cubes'] = dict(count=q.integer('count', *CUBES_RANGE), edge=edge); q.done()
                if d.has('detach') or d.has('mass_scale'):
                    fail('bad_choice', e.at('death'), '"cubes" replaces the whole ragdoll mesh: no other death option goes with it')
            else:
                if 'detach' not in base['death']:
                    fail('bad_choice', e.at('death'), '"%s" has no death options' % base_name)
                pieces = []; msh = out['mesh']
                for j, entry_ in enumerate(d.items('detach', DETACH_MAX)):
                    pw = '%s.death.detach[%d]' % (ew, j); p = Check(entry_, pw)
                    bone = p.text('bone', RE_UNITY, 48)
                    if bone not in msh.bones:
                        fail('unknown_bone', p.at('bone'), 'the mesh "%s" has nothing on "%s"' % (msh.name, bone))
                    on = msh.bone == msh.bones.index(bone); tri_on = on[msh.T]
                    if on.sum() < DETACH_MIN_VERTICES or not (tri_on.all(1) | ~tri_on.any(1)).all():
                        fail('bad_mesh', pw, 'a piece needs at least %d vertices on its bone and no triangle that leaves the bone' % DETACH_MIN_VERTICES)
                    impulse = p.vector('impulse', 3, -IMPULSE_RANGE, IMPULSE_RANGE)
                    if not 0 < math.sqrt(sum(v * v for v in impulse)) < IMPULSE_MAX:
                        fail('out_of_range', p.at('impulse'), 'its length must be above 0 and below %g' % IMPULSE_MAX)
                    pieces.append(dict(bone=bone, name=p.text('name', RE_UNITY, 40), impulse=impulse, spin=p.number('spin', *SPIN_RANGE),
                                       variance=p.number('variance', 0.0, 1.0), mass=p.number('mass', *MASS_RANGE)))
                    p.done()
                if not pieces or len({p['name'] for p in pieces}) != len(pieces) or len({p['bone'] for p in pieces}) != len(pieces):
                    fail('bad_choice', e.at('death'), '"detach" needs one to %d pieces with different names and bones' % DETACH_MAX)
                death['detach'] = pieces
                death['mass_scale'] = d.number('mass_scale', *MASS_SCALE_RANGE, required=False)
            d.done(); out['death'] = death
        e.done()
        tris = (out['mesh'].tris if out['mesh'] else 0) + (out['gun']['mesh'].tris if out['gun'] else 0)
        for label, n in (('skinned mesh and gun', tris), ('static parts', sum(p.tris for p in out['parts'].values()))):
            if n > MAX_ENEMY_TRIANGLES:
                fail('too_large', ew, 'the %s have %d triangles, the limit is %d' % (label, n, MAX_ENEMY_TRIANGLES))
        enemies.append(out)
    if not enemies:
        fail('missing_key', where, 'a set needs at least one enemy')
    for out in enemies:                                              # shared ragdolls
        if 'share' in out:
            owner = slots.get(out['share'])
            ok = owner is not None and 'share' not in owner and owner is not out and owner['scale'] == out['scale'] \
                and B.BASES[owner['base']]['rag'] == B.BASES[out['base']]['rag'] and B.BASES[owner['base']]['objects'][1]
            if not ok:
                fail('bad_choice', '%s.enemies[%d].ragdoll' % (where, out['index']),
                     'the slot %s must hold an enemy of this set with a ragdoll of its own, on the same stock ragdoll and at the same scale' % out['share'])
    # shots
    shots = None
    s = c.child('shots', required=False)
    if s is not None:
        stock = B.SHOTS[based_on]; shots = {}
        for key in ('projectile', 'cheap'):
            p = s.child(key); sh = p.child('shape'); kind = sh.choice('kind', stock[key]['shapes'])
            if kind == 'slug':
                shape = dict(kind=kind, nose_radius=sh.number('nose_radius', 0.02, 0.2), nose_length=sh.number('nose_length', 0.02, 0.6),
                             tip_z=sh.number('tip_z', 0.0, 0.3), trail_length=sh.number('trail_length', 0.2, 4.0),
                             trail_radius=sh.number('trail_radius', 0.25, 2.0), trail_z=sh.number('trail_z', -0.5, 0.0))
            elif kind == 'streak':
                shape = dict(kind=kind, radius=sh.number('radius', 0.25, 2.0), length=sh.number('length', 0.2, 4.0), tip_z=sh.number('tip_z', 0.0, 0.3))
            else:
                shape = dict(kind=kind, scale=sh.number('scale', 0.25, 2.0))
            sh.done()
            shots[key] = dict(shape=shape, mesh_name=p.text('mesh_name', RE_UNITY, 48), prefab_name=p.text('prefab_name', RE_UNITY, 48)); p.done()
        fl = s.child('flash'); fm = mesh(fl, 'mesh', 'flash', required=True); roles(fm, fl.at('mesh'), [STOCK_KEEP])
        if len(fm.P) != 3 * fm.tris or not (fm.T.reshape(-1) == np.arange(3 * fm.tris)).all():
            fail('bad_mesh', fl.at('mesh'), 'a flash mesh is unwelded: three vertices for each triangle, in order')
        gradient = None
        if fl.has('gradient'):
            gradient = [[number(v, fl.at('gradient'), 0.0, 1.0) for v in key] if isinstance(key, list) and len(key) == 3 else
                        fail('bad_type', fl.at('gradient'), 'expected three colours') for key in fl.items('gradient', 3)]
            if len(gradient) != 3:
                fail('bad_type', fl.at('gradient'), 'expected three colours')
        shots['flash'] = dict(mesh=fm, material_name=fl.text('material_name', RE_UNITY, 48), prefab_name=fl.text('prefab_name', RE_UNITY, 48), gradient=gradient)
        fl.done()
        shots['tint'] = None
        t = s.child('tint', required=False)
        if t is not None:
            if not stock['tint']:
                fail('bad_choice', s.at('tint'), 'only a set based on "Robots" can tint its bolts')
            shots['tint'] = dict(material_name=t.text('material_name', RE_UNITY, 48), colours={k: colour(t, k) for k in B.TINTS})
            t.done()
        s.done()
    c.done()
    # every mesh is used, in one kind of place; skinned meshes, mounts and parts belong to one enemy
    for msh in meshes.values():
        kinds = set(msh.users)
        if not msh.users:
            fail('unused', '%s.meshes.%s' % (where, msh.name), 'no enemy uses this mesh')
        if len(kinds) != 1 or (len(msh.users) > 1 and kinds & {'skin', 'mount', 'part', 'flash'}):
            fail('bad_choice', '%s.meshes.%s' % (where, msh.name), 'a mesh has one use; only gun and shield meshes may serve several enemies')
        if (msh.bones is not None) != bool(kinds & {'skin', 'mount'}):
            fail('bad_mesh', '%s.meshes.%s' % (where, msh.name), 'bones belong on a skinned mesh or a mount, and on nothing else')
        msh.kind = msh.users[0]
    used = {r for e in enemies for r in (e.get('slots') or []) + (e.get('mount_slots') or []) + list(e['static_materials'].values())}
    for mname in materials:
        if mname not in used:
            fail('unused', '%s.materials' % where, 'no enemy uses the material "%s"' % mname)
    unity = [m.unity_name for m in meshes.values()] + [m['unity_name'] for m in materials.values()]
    if len(set(unity)) != len(unity):
        fail('duplicate', where, 'two meshes or materials of the set have the same unity_name')
    return dict(name=name, based_on=based_on, materials=materials, meshes=meshes, enemies=enemies, shots=shots)


# ------------------------------------------------------------------ a pack
class Pack:
    def __init__(self, **fields):
        self.__dict__.update(fields)

    def summary(self):
        return {'id': self.id, 'version': self.version, 'sha256': self.sha256, 'name': self.name, 'author': self.author,
                'license': self.license, 'provides': self.provides, 'requires': self.requires, 'builtin': self.builtin,
                'bytes': self.bytes, 'triangles': self.triangles}


def load(path, kit_version='0.0.0', game_version='1.6.0.2', builtin_hashes=()):
    """Read and check the pack at `path` (a folder or a zip). A pack whose sha256 is in `builtin_hashes` is one of
    the kit's own and may use the reserved names and layout ranks. -> Pack, or raises PackError."""
    files = read_files(path)
    if 'pack.json' not in files:
        fail('no_pack', str(path), 'has no pack.json')
    raw = files.pop('pack.json'); digest = hashlib.sha256(raw).hexdigest(); trusted = digest in builtin_hashes
    c = Check(parse_json(raw), '')
    if c.integer('format', 1, 1 << 16) != FORMAT:
        fail('unsupported', 'format', 'this kit reads pack format %d' % FORMAT)
    pid = c.text('id', RE_ID, 64)
    if len(pid) < 3:
        fail('bad_name', 'id', 'at least three characters')
    if pid.startswith(RESERVED_ID_PREFIX) and not trusted:
        fail('reserved', 'id', 'ids that begin with "%s" are kept for the kit\'s own packs' % RESERVED_ID_PREFIX)
    fields = dict(id=pid, name=c.text('name', None, 80), version=c.text('version', RE_SEMVER, 20), author=c.text('author', None, 80),
                  license=c.text('license', None, 80), description=c.text('description', None, 500, required=False, default=''))
    r = c.child('requires'); game = r.text('game', None, 20); kit = r.text('kit', RE_SEMVER, 20)
    features = r.items('features', 16)
    r.done()
    if game != game_version:
        fail('unsupported', 'requires.game', 'the pack is for game version %s, this kit patches %s' % (game, game_version))
    if version_tuple(kit) > version_tuple(kit_version):
        fail('unsupported', 'requires.kit', 'the pack needs mod kit %s or later, this is %s' % (kit, kit_version))
    for feature in features:
        if feature not in FEATURES:
            fail('unsupported', 'requires.features', 'this kit does not have the feature %r' % (feature,))
    # the files: every file listed with its size and hash, and no file that is not listed
    listed = c.raw('files')
    if not isinstance(listed, dict) or len(listed) > MAX_FILES:
        fail('too_many', 'files', 'expected an object of at most %d files' % MAX_FILES)
    for name, entry in listed.items():
        if not isinstance(name, str) or not RE_FILE.match(name):
            fail('bad_path', 'files', '"%s": file names are lower case letters, digits, "_", "-" and ".", at most one folder deep, '
                 'never absolute and never with ".."' % (name,))
        f = Check(entry, 'files.%s' % name)
        if not f.has('sha256'):
            fail('missing_hash', 'files.%s' % name, 'every file is listed with its sha256')
        size = f.integer('bytes', 1, MAX_FILE_BYTES); want = f.text('sha256', RE_SHA, 64); f.done()
        if name not in files:
            fail('missing_file', 'files.%s' % name, 'the file is not in the pack')
        if len(files[name]) != size or hashlib.sha256(files[name]).hexdigest() != want:
            fail('wrong_hash', 'files.%s' % name, 'the file does not have the size and sha256 that pack.json records')
    for name in files:
        if name not in listed:
            fail('unlisted_file', name, 'the file is not listed in pack.json')
    for key in RESERVED_CONTENT:
        if c.has(key):
            fail('unsupported', key, 'this content type is specified but this kit does not apply it')
    used_files = set(); sets = []
    for i, entry in enumerate(c.items('enemy_sets', MAX_SETS, required=False)):
        sets.append(read_set(entry, 'enemy_sets[%d]' % i, files, used_files, trusted))
    if len({s['name'] for s in sets}) != len(sets):
        fail('duplicate', 'enemy_sets', 'two sets of the pack have the same name')
    props = []
    for i, entry in enumerate(c.items('prop_materials', MAX_PROP_MATERIALS, required=False)):
        p = Check(entry, 'prop_materials[%d]' % i)
        kind = PROP_KINDS[p.choice('kind', sorted(PROP_KINDS))]; name = p.text('name', RE_NAME, 24)
        if name in RESERVED_PROP[kind]:
            fail('reserved', p.at('name'), 'the kit itself adds the %s material "%s"' % (kind, name))
        entry = dict(kind=kind, name=name, colour=colour(p, 'colour'), material='(DoNotEdit)LiveMat_%s_%s' % (kind, name))
        if kind == 'Glass':
            entry['opacity'] = p.number('opacity', *OPACITY_RANGE)
        if kind in SEE_THROUGH and SEE_THROUGH_FEATURE not in features:
            fail('bad_choice', p.at('kind'), 'a %s material needs "%s" in requires.features' % (p.raw('kind'), SEE_THROUGH_FEATURE))
        props.append(entry); p.done()
    if len({p['material'] for p in props}) != len(props):
        fail('duplicate', 'prop_materials', 'two prop materials have the same kind and name')
    for name in listed:
        if name not in used_files:
            fail('unused', 'files.%s' % name, 'nothing in the pack uses this file')
    pv = c.child('provides')
    declared = (sorted(pv.items('enemy_sets', MAX_SETS, required=False)), sorted(pv.items('prop_materials', MAX_PROP_MATERIALS, required=False)))
    pv.done(); c.done()
    actual = (sorted(s['name'] for s in sets), sorted(p['material'] for p in props))
    if declared != actual:
        fail('bad_choice', 'provides', 'must list exactly what the pack holds: %s' % json.dumps({'enemy_sets': actual[0], 'prop_materials': actual[1]}))
    if not sets and not props:
        fail('missing_key', '', 'the pack holds nothing')
    triangles = sum(m.tris for s in sets for m in s['meshes'].values())
    if sum(len(s['meshes']) for s in sets) > MAX_MESHES or triangles > MAX_PACK_TRIANGLES:
        fail('too_large', 'enemy_sets', 'a pack holds at most %d meshes and %d triangles' % (MAX_MESHES, MAX_PACK_TRIANGLES))
    return Pack(sha256=digest, builtin=trusted, sets=sets, prop_materials=props, source=str(path),
                requires={'game': game, 'kit': kit, 'features': features},
                provides={'enemy_sets': actual[0], 'prop_materials': actual[1]},
                bytes=len(raw) + sum(len(v) for v in files.values()), triangles=triangles, **fields)


def check_together(packs):
    """Packs that go into one build: no id twice, no enemy set or prop material from two packs. Raises PackError."""
    ids, sets, props = {}, {}, {}
    for p in packs:
        if p.id in ids:
            fail('pack_conflict', p.id, 'the pack is listed twice (versions %s and %s)' % (ids[p.id].version, p.version))
        ids[p.id] = p
        for kind, names, seen in (('enemy set', p.provides['enemy_sets'], sets), ('prop material', p.provides['prop_materials'], props)):
            for name in names:
                if name in seen:
                    fail('pack_conflict', name, 'the packs %s and %s both provide the %s "%s"; one build takes one of them'
                         % (seen[name].id, p.id, kind, name))
                seen[name] = p
    return apply_order(packs)


def apply_order(packs):
    """the order packs are applied in, whatever order they were named in: the kit's own first, then the others, each by id"""
    return sorted(packs, key=lambda p: (not p.builtin, p.id))


# ------------------------------------------------------------------ writing (for the tools that make packs)
def mesh_bytes(positions, normals, triangles, bone=None, kind='f8'):
    """the bytes of a mesh file: positions, normals, [one bone index byte per vertex], triangle indices (uint16)."""
    out = np.asarray(positions, '<' + kind).tobytes() + np.asarray(normals, '<' + kind).tobytes()
    if bone is not None:
        out += np.asarray(bone, 'u1').tobytes()
    return out + np.asarray(triangles, '<u2').tobytes()


def dump_json(manifest):
    """pack.json as the tools write it: keys in the order given, one-space indent, a final newline, and floats in
    Python's shortest form that reads back to the same number."""
    return (json.dumps(manifest, indent=1, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def write_pack(folder, manifest, files):
    """write a pack folder: `files` = {name: bytes}; their sizes and hashes are put into manifest['files']."""
    manifest = dict(manifest)
    manifest['files'] = {name: {'bytes': len(files[name]), 'sha256': hashlib.sha256(files[name]).hexdigest()} for name in sorted(files)}
    for name, data in files.items():
        path = os.path.join(folder, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as file:
            file.write(data)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'pack.json'), 'wb') as file:
        file.write(dump_json(manifest))
    return manifest
