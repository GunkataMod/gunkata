"""Enemy packs for a level, made from modelkit shapes (docs/packs.md, "Making your own enemies").

A level can bring its own enemies. They travel as an asset pack: a folder of plain data (`pack.json` and
mesh files) that the mod kit writes into the player's game. This module turns models into such a folder:

    from gunkata import packkit
    from gunkata.modelkit import Shape

    def enemy_pack():
        pack = packkit.EnemyPack('yourname.wardens', 'Wardens', author='Your name')
        wardens = pack.enemy_set('Wardens', based_on='Normal')
        wardens.body('Slate', (.10, .14, .22))                  # a lit paint that keeps its colour
        wardens.glow('Ember', (1.0, .35, .05))                  # an unlit, glowing colour of the pack's own
        grunt = wardens.enemy('Normal', 'henchman_1sh')
        J = grunt.joints                                        # where the game's skeleton has its joints
        chest = Shape(); chest.box(tuple(J['Spine2']), (.4, .3, .25))
        grunt.part('Spine2', 'Slate', chest)                    # every part is rigid on one bone
        visor = Shape(); visor.box(tuple(J['Head'] + (0, .1, .1)), (.16, .04, .03))
        grunt.part('Head', packkit.GLOW, visor)                 # the level's own glow colour: keep one
        return pack

    python3 -m gunkata pack build KEY        writes gunkata/levels/KEY/packs/<id>/ and checks it
    python3 -m gunkata pack preview KEY      draws every enemy

Space: metres, +y up, the enemy faces +z and its left is -x. A part's triangles are given where they
sit in the bind pose of the base's skeleton (`enemy.joints`). The joints are the game's, so they are read
from the player's own game file by `python3 -m gunkata setup --game-file ...` into `local-data/skeletons.json`
and are never in the repository; the pack holds only the author's own geometry.

The pack is written and read back by the mod kit's own code (`modkit/kit/packs.py`), so a pack this
module accepts is one the kit accepts. Nothing in a pack is executed, here or anywhere.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / 'modkit' / 'kit'
KNOWN_BUILDS = ROOT / 'modkit' / 'known_builds.json'
LEVELS = Path(__file__).resolve().parent / 'levels'
SKELETONS_ENV = 'GUNKATA_SKELETONS'
DEFAULT_SKELETONS = ROOT / 'local-data' / 'skeletons.json'
SKELETON_FORMAT = 1
META_NAME = 'gunkata.pw_meta'           # the entry of a built level that records the packs it needs
META_FORMAT = 1

GLOW = 'stock:glow'                     # the level's own glow colour: what makes an enemy stand out in any palette
KEEP = 'stock:keep'                     # whatever the stock renderer has (guns, flashes)
BODY, PART_GLOW = 'body', 'glow'        # the two material roles of a shield or a static part
STOCK_SETS = ('Normal', 'Robots', 'Outlaws', 'Targets', 'TheWayHome', 'Majesty', 'Skeletons', 'Fantasy')
SLOT_SUFFIX = {'Normal': '1SH', 'Tough': '2SH', 'Heavy': '4SH', 'FlyingBomb': 'Flyer', 'MinigunTurret': 'Minigun',
               'Shield': 'Shield', 'Turret': 'Turret', 'Mounted': 'Mounted', 'Trap': 'Trap'}


class PackKitError(ValueError):
    """A pack that cannot be made or used. The message says what to change."""


class SkeletonsMissing(PackKitError):
    """The joints of the game's skeletons have not been read from the player's game file yet."""


# ---------------------------------------------------------------- the kit's reader

def reader():
    """(packs, pack_bases): the mod kit's own pack reader and allow-list. They need numpy and nothing of the game."""
    if not (KIT / 'packs.py').is_file():
        raise PackKitError(f'The mod kit is not beside this package (looked for {KIT}). Packs are checked with its reader.')
    if str(KIT) not in sys.path:
        sys.path.insert(0, str(KIT))
    import pack_bases
    import packs
    return packs, pack_bases


def kit_version():
    text = (ROOT / 'modkit' / 'gunkata_modkit.py').read_text(encoding='utf-8')
    return re.search(r"^KIT_VERSION = '([0-9.]+)'", text, re.MULTILINE).group(1)


def builtin_packs():
    """The kit's own packs: [{id, version, sha256, folder}]."""
    return json.loads(KNOWN_BUILDS.read_text(encoding='utf-8'))['builtin_packs']


_LOADED = {}


def load_pack(path):
    """Read and check a pack folder or zip with the kit's reader. -> its Pack. Raises PackKitError."""
    packs, _ = reader()
    path = Path(path)
    # One read per pack and process: the kit's own packs are megabytes, and a level asks for them at every build.
    try:
        stamp = (str(path), hashlib.sha256((path / 'pack.json').read_bytes()).hexdigest()) if path.is_dir() else None
    except OSError:
        stamp = None
    if stamp in _LOADED:
        return _LOADED[stamp]
    try:
        pack = packs.load(str(path), kit_version=kit_version(), builtin_hashes={entry['sha256'] for entry in builtin_packs()})
    except packs.PackError as error:
        raise PackKitError(f'{path} is not a valid pack ({error.code}): {error}') from error
    if stamp and pack.builtin:
        _LOADED[stamp] = pack
    return pack


def record(pack):
    """What a level writes down about a pack it needs."""
    return {'id': pack.id, 'version': pack.version, 'sha256': pack.sha256, 'name': pack.name,
            'enemy_sets': list(pack.provides['enemy_sets'])}


# ---------------------------------------------------------------- the game's skeletons (local-data, never committed)

def skeletons_path():
    override = os.environ.get(SKELETONS_ENV)
    return Path(override).expanduser() if override else DEFAULT_SKELETONS


def load_skeletons():
    path = skeletons_path()
    if not path.is_file():
        raise SkeletonsMissing(
            f"The joints of the game's skeletons have not been read yet (looked for {path}).\n"
            "Enemy models are fitted to the game's own skeletons, and those are read from your own copy of the game,\n"
            'like the enemy sequences. Run the setup step again; it writes both:\n'
            '     .venv/bin/python -m gunkata setup --game-file /path/to/main.2105.com.cloudheadgames.pistolwhip.obb\n'
            'See CLAUDE.md, step 1.')
    return json.loads(path.read_text(encoding='utf-8'))['bases']


def joints(base, mount=False):
    """{bone name: np.array((x, y, z))}: the bind-pose joints of a base (docs/packs.md lists the bases)."""
    bases = load_skeletons()
    if base not in bases:
        raise PackKitError(f'There is no base called {base!r}. `python3 -m gunkata pack bases` lists them.')
    entry = bases[base].get('mount', {}) if mount else bases[base]
    if 'joints' not in entry:
        raise PackKitError(f'{base} has no {"mount" if mount else "skeleton"}: it is made of static parts.')
    return {name: np.array(point, float) for name, point in entry['joints'].items()}


def read_skeletons(game_file):
    """Read the joints of every base out of the player's own game file. Needs UnityPy (the mod kit's environment).

    -> {base: {'joints': {bone: [x, y, z]}, 'parents': {bone: parent}, 'bounds': [low, high] of the stock mesh,
               'mount': {...}, 'parts': {part: [low, high] of the stock part}}}
    """
    import tempfile
    import types
    import zipfile

    if str(KIT) not in sys.path:
        sys.path.insert(0, str(KIT))
    try:
        import pack_bases as B
        import pw_modkit as K
    except ImportError as error:
        raise PackKitError(f'Reading the skeletons needs the mod kit\'s environment (UnityPy): {error}') from error
    M, P = K.import_marine(), K.import_packs()
    with tempfile.TemporaryDirectory(prefix='gunkata-skeletons-') as folder:
        data = str(game_file)
        if zipfile.is_zipfile(game_file):
            data = K.extract_data(str(game_file), os.path.join(folder, 'data.unity3d'))
        if K.sha256(data) != K.DATA_SHA256:
            raise PackKitError('The skeletons are read from the original Pistol Whip 1.6.0.2 game file only.')
        pm = M.meshpatch()
        _, bundle = pm.load(data)
        file = bundle.files[K.SA1]
        vector = lambda values: [round(float(value), 5) for value in values]
        out = {}
        for name, base in B.BASES.items():
            enemy = dict(slot=base['slot'], base=name, prefab_name='x', scale=1.0, mesh=None, static_materials={}, gun=None,
                         shield=None, mount=types.SimpleNamespace(unity_name='x') if 'mount' in base else None,
                         parts={part: None for part in base.get('parts', {})}, share='Normal')
            source = M.resolve(file, P.model_spec({'name': 'X'}, enemy))['live']
            entry = {}
            for key, renderer in (('', source['smr'] if base['bones'] is not None else None), ('mount', source.get('mount'))):
                if renderer is None:
                    continue
                skeleton = M.read_skeleton(file, renderer)
                points = pm.decode(skeleton['mesh'])['pos']
                found = {'joints': {bone: vector(skeleton['J'][bone]) for bone in skeleton['names']},
                         'parents': {bone: (skeleton['names'][parent] if parent >= 0 else None)
                                     for bone, parent in zip(skeleton['names'], skeleton['parents'])},
                         'bounds': [vector(points.min(0)), vector(points.max(0))]}
                if key:
                    entry[key] = found
                else:
                    entry.update(found)
            for part, (mesh_filter, _) in source['statics'].items():
                pointer = file.objects[mesh_filter].read_typetree()['m_Mesh']
                mesh = M._file(file, pointer['m_FileID']).objects[pointer['m_PathID']].read_typetree()
                points = pm.decode(mesh)['pos']
                entry.setdefault('parts', {})[part] = [vector(points.min(0)), vector(points.max(0))]
            out[name] = entry
    return out


def setup_skeletons(game_file):
    """Write local-data/skeletons.json from the player's game file. -> (path, number of bases)"""
    bases = read_skeletons(game_file)
    path = skeletons_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'version': SKELETON_FORMAT, 'game_version': '1.6.0.2', 'bases': bases},
                               separators=(',', ':')), encoding='utf-8')
    return path, len(bases)


# ---------------------------------------------------------------- geometry

def triangles_of(shape):
    """(n, 3, 3) corners of a modelkit Shape or of an array of triangles."""
    if hasattr(shape, 'triangles'):
        shape = shape.triangles
    return np.asarray(shape, float).reshape(-1, 3, 3)


def _weld(groups):
    """groups = [(submesh, bone index or None, (n,3,3))] in submesh order -> positions, normals, bone per vertex,
    triangles, triangles per submesh. Flat shaded: a vertex is shared only inside one face direction of one part."""
    seen, positions, normals, bones, triangles = {}, [], [], [], []
    counts = {}
    for submesh, bone, corners in groups:
        for corner in corners:
            normal = np.cross(corner[1] - corner[0], corner[2] - corner[0])
            length = np.linalg.norm(normal)
            if length < 1e-9:
                continue                                    # a sliver the game could not shade
            normal = normal / length
            row = []
            for point in corner:
                key = (submesh, bone, tuple(np.round(point, 5)), tuple(np.round(normal, 4)))
                if key not in seen:
                    seen[key] = len(positions)
                    positions.append(point)
                    normals.append(normal)
                    bones.append(-1 if bone is None else bone)
                row.append(seen[key])
            if len(set(row)) == 3:
                triangles.append(row)
                counts[submesh] = counts.get(submesh, 0) + 1
    return (np.array(positions, float), np.array(normals, float), np.array(bones, int),
            np.array(triangles, int), counts)


class _Mesh:
    """One mesh of the pack being made: its name, the arrays and the pack.json entry."""

    def __init__(self, name, unity_name, groups, materials, bone_names=None, where=''):
        P, N, bone, T, counts = _weld(groups)
        if not len(T):
            raise PackKitError(f'{where}: there is no geometry.')
        missing = [material for index, material in enumerate(materials) if not counts.get(index)]
        if missing:
            raise PackKitError(f'{where}: nothing is drawn in {missing[0]!r}. Every material slot needs at least one triangle.')
        self.name, self.unity_name, self.P, self.N, self.T = name, unity_name, P, N, T
        self.bone, self.bone_names = (bone if bone_names is not None else None), bone_names
        self.submeshes = [(material, counts[index]) for index, material in enumerate(materials)]
        self.where = where

    def check(self, limits):
        if len(self.P) > limits.MAX_MESH_VERTICES or len(self.T) > limits.MAX_MESH_TRIANGLES:
            raise PackKitError(f'{self.where}: {len(self.T)} triangles and {len(self.P)} vertices. One mesh may have at most '
                               f'{limits.MAX_MESH_TRIANGLES} triangles and {limits.MAX_MESH_VERTICES} vertices: use fewer sides '
                               'and bands on tubes and domes, or drop detail the player cannot see from four metres.')
        if np.abs(self.P).max() > limits.MAX_COORD:
            raise PackKitError(f'{self.where}: a vertex is more than {limits.MAX_COORD:g} m from the origin. Parts are given in '
                               'metres, where they sit on the skeleton.')

    def spec(self):
        entry = {'file': f'meshes/{self.name.lower()}.mesh', 'float': 'f4', 'vertices': len(self.P), 'triangles': len(self.T),
                 'unity_name': self.unity_name}
        if self.bone_names is not None:
            entry['bones'] = list(self.bone_names)
        entry['submeshes'] = [{'material': material, 'triangles': int(count)} for material, count in self.submeshes]
        return entry


# ---------------------------------------------------------------- the builder

class Enemy:
    """One enemy of a set: a re-skin of one stock prefab (its base), which keeps the stock skeleton, animations,
    hit capsules and ragdoll physics."""

    def __init__(self, owner, slot, base, scale, info):
        self.set, self.slot, self.base, self.scale, self.info = owner, slot, base, float(scale), info
        self._parts, self._mount, self._statics, self._shield = [], [], {}, None
        self._gun = self._death = self._share = None
        self._static_materials = {}
        self._joints = None

    @property
    def joints(self):
        """Bind-pose joints of this enemy's skeleton: {bone: np.array((x, y, z))}, from the player's own game."""
        if self._joints is None:
            self._joints = joints(self.base)
        return self._joints

    @property
    def mount_joints(self):
        return joints(self.base, mount=True)

    @property
    def where(self):
        return f'{self.set.name}/{self.slot}'

    def part(self, bone, material, shape):
        """Add geometry that moves rigidly with one bone. `material` is a material of the set or packkit.GLOW."""
        if self.info['bones'] is None:
            raise PackKitError(f'{self.where}: {self.base} is made of static parts. Use static_part().')
        if bone not in self.info['bones']:
            raise PackKitError(f'{self.where}: {bone!r} is not a bone of {self.base}. Its bones: {", ".join(self.info["bones"])}.')
        self.set._material(material, self.where)
        self._parts.append((bone, material, triangles_of(shape)))
        return self

    def gun(self, shape, muzzle=None):
        """Replace the gun. With `muzzle` (x, y, z in the gun's space: muzzle toward +z, grip top at the origin) it is
        the one gun the enemy aims ("main"); without, every stock gun mesh on the prefab is swapped and the muzzles stay."""
        mode = 'main' if muzzle is not None else 'swap'
        if mode not in self.info['guns']:
            allowed = ' or '.join(self.info['guns']) or 'no gun change'
            raise PackKitError(f'{self.where}: {self.base} allows {allowed}' +
                               (': give a muzzle position.' if allowed == 'main' else ': leave the muzzle out.' if allowed == 'swap' else '.'))
        self._gun = (mode, triangles_of(shape), None if muzzle is None else [float(value) for value in muzzle])
        return self

    def shield(self, body, glow):
        """The shield of a shield base: one shape for its body material and one for its glow."""
        if 'shield' not in self.info:
            raise PackKitError(f'{self.where}: {self.base} carries no shield.')
        self._shield = {BODY: triangles_of(body), PART_GLOW: triangles_of(glow)}
        return self

    def static_part(self, part, **shapes):
        """A static part (a turret's base, body, barrel...; a trap's orb): `body=Shape, glow=Shape` as the part has."""
        roles = self.info.get('parts', {}).get(part)
        if roles is None:
            raise PackKitError(f'{self.where}: {self.base} has no part {part!r}. Its parts: {", ".join(self.info.get("parts", {})) or "none"}.')
        if sorted(shapes) != sorted(roles):
            raise PackKitError(f'{self.where}: the part {part!r} takes exactly {", ".join(f"{role}=" for role in roles)}.')
        self._statics[part] = {role: triangles_of(shape) for role, shape in shapes.items()}
        return self

    def mount_part(self, bone, material, shape):
        """Geometry on a bone of the mount (the horse skeleton of a mounted base)."""
        mount = self.info.get('mount')
        if mount is None or bone not in mount['bones']:
            raise PackKitError(f'{self.where}: {bone!r} is not a bone of the mount of {self.base}.')
        self.set._material(material, self.where)
        self._mount.append((bone, material, triangles_of(shape)))
        return self

    def static_materials(self, body=None, glow=None, shield_glow=None):
        """Materials of the set that replace the stock body and glow on static parts and shields."""
        for key, value, kind in (('body', body, 'enemy_body'), ('glow', glow, 'enemy_glow'), ('shield_glow', shield_glow, 'enemy_glow')):
            if value is not None:
                if self.set.materials.get(value, {}).get('kind') != kind:
                    raise PackKitError(f'{self.where}: {key} needs a {"body" if kind == "enemy_body" else "glow"} material of the set, not {value!r}.')
                self._static_materials[key] = value
        return self

    def share_ragdoll(self, slot):
        """Use the ragdoll of the enemy in another slot of this set (trap bases must)."""
        self._share = slot
        return self

    def detach(self, bone, impulse=(0, 3.0, -1.5), spin=6.0, variance=.5, mass=2.0, name=None):
        """On death, everything on `bone` breaks off as one piece and flies with `impulse` (m/s, bind space)."""
        if 'detach' not in self.info['death']:
            raise PackKitError(f'{self.where}: {self.base} has no death options.')
        if self._death and 'cubes' in self._death:
            raise PackKitError(f'{self.where}: cubes replace the whole body. Choose cubes or detached pieces.')
        self._death = self._death or {}
        pieces = self._death.setdefault('detach', [])
        pieces.append({'bone': bone, 'name': name or f'{self.set.name}_{self.slot}_{bone}_Detach', 'impulse': [float(v) for v in impulse],
                       'spin': float(spin), 'variance': float(variance), 'mass': float(mass)})
        return self

    def mass_scale(self, factor):
        """Multiply the masses of the ragdoll's bodies (with detach): heavier bodies fall harder."""
        if self._death and 'cubes' in self._death:
            raise PackKitError(f'{self.where}: cubes replace the whole body: mass_scale goes with detach().')
        self._death = self._death or {}
        self._death['mass_scale'] = float(factor)
        return self

    def cubes(self, count=24, edge=(.08, .15)):
        """On death the body shatters into `count` cubes in the model's own colours. Humanoids only."""
        if 'cubes' not in self.info['death']:
            raise PackKitError(f'{self.where}: {self.base} cannot shatter into cubes.')
        if self._death:
            raise PackKitError(f'{self.where}: cubes replace the whole body. Choose cubes or detached pieces.')
        self._death = {'cubes': {'count': int(count), 'edge': [float(edge[0]), float(edge[1])]}}
        return self

    # -- writing --------------------------------------------------------------------------------
    def _skinned(self, parts, bones_allowed, name, unity, humanoid):
        used = [material for material in dict.fromkeys(material for _, material, _ in parts)]
        order = used
        if humanoid:
            bodies = [material for material in used if material != GLOW and self.set.materials[material]['kind'] == 'enemy_body']
            if not bodies:
                raise PackKitError(f'{self.where}: the model needs a body material (set.body(...)). The game shows hits and '
                                   'shields on the first material of an enemy.')
            if GLOW not in used:
                raise PackKitError(f'{self.where}: the model has no glow element. Give one part the material packkit.GLOW (a visor, '
                                   'a chest light, a weapon edge): it takes the level\'s glow colour and is what makes the enemy '
                                   'readable against any scene.')
            size = lambda material: sum(len(corners) for _, m, corners in parts if m == material)
            first = max(bodies, key=size)
            order = [first, GLOW] + [material for material in used if material not in (first, GLOW)]
        bone_names = sorted({bone for bone, _, _ in parts})
        groups = [(index, bone_names.index(bone), corners) for index, material in enumerate(order)
                  for bone, m, corners in parts if m == material]
        return _Mesh(name, unity, groups, order, bone_names, where=self.where)

    def _static(self, shapes, roles, name, unity):
        groups = [(index, None, shapes[role]) for index, role in enumerate(roles)]
        return _Mesh(name, unity, groups, [f'role:{role}' for role in roles], where=f'{self.where} {name}')

    def _build(self, meshes):
        """-> the pack.json entry of this enemy; its meshes are added to `meshes`."""
        key = f'{self.set.name}_{SLOT_SUFFIX[self.slot]}'
        entry = {'slot': self.slot, 'base': self.base, 'prefab_name': f'Enemy_{key}'}
        if self._share or self.info['ragdoll'] == 'share':
            if not self._share:
                raise PackKitError(f'{self.where}: {self.base} has no ragdoll of its own. Call share_ragdoll(slot) with the slot '
                                   'of an enemy of this set that has (the Normal one, usually).')
            entry['ragdoll'] = {'share': self._share}
        else:
            entry['ragdoll_name'] = f'Ragdoll_Enemy_{key}'
        if self.scale != 1.0:
            entry['scale'] = self.scale
        if self.info['bones'] is not None:
            if not self._parts:
                raise PackKitError(f'{self.where}: the enemy has no parts. Add geometry with part(bone, material, shape).')
            mesh = self._skinned(self._parts, self.info['bones'], f'{key}_body', f'enm_{key}_geo', self.info.get('rig') != 'skull')
            meshes.append(mesh)
            entry['mesh'] = mesh.name
        if self._gun:
            mode, corners, muzzle = self._gun
            gun = _Mesh(f'{key}_gun', f'EnemyGun_{key}', [(0, None, corners)], [KEEP], where=f'{self.where} gun')
            meshes.append(gun)
            entry['gun'] = {'mode': mode, 'mesh': gun.name, **({'muzzle': muzzle} if muzzle else {})}
        if self._shield:
            shield = self._static(self._shield, self.info['shield'], f'{key}_shield', f'EnemyShield_{key}')
            meshes.append(shield)
            entry['shield'] = shield.name
        if self._mount:
            mount = self._skinned(self._mount, self.info['mount']['bones'], f'{key}_mount', f'enm_{key}_mount_geo', False)
            meshes.append(mount)
            entry['mount'] = mount.name
        if self._statics:
            entry['parts'] = {}
            for part, shapes in self._statics.items():
                mesh = self._static(shapes, self.info['parts'][part], f'{key}_{part}', f'Enemy_{key}_{part}')
                meshes.append(mesh)
                entry['parts'][part] = mesh.name
        if self._static_materials:
            entry['static_materials'] = dict(self._static_materials)
        if self._death:
            death = dict(self._death)
            if 'cubes' not in death:
                if not death.get('detach'):
                    raise PackKitError(f'{self.where}: mass_scale goes with detach(). Add a piece that breaks off.')
                for piece in death['detach']:
                    carried = sum(len(corners) for bone, _, corners in self._parts if bone == piece['bone'])
                    if carried < 4:
                        raise PackKitError(f'{self.where}: nothing substantial sits on {piece["bone"]!r}, so nothing can break off '
                                           'there. Detach a bone that carries a part (Head for a helmet, a Shoulder for a pauldron).')
            entry['death'] = death
        return entry


class EnemySet:
    def __init__(self, pack, name, based_on):
        self.pack, self.name, self.based_on = pack, name, based_on
        self.materials, self.enemies, self._shots = {}, {}, None

    def body(self, name, colour, edge=None):
        """A lit paint for bodies and armour. Colours are linear RGB, 0 to 1. `edge` is the rim light
        (default: the colour mixed half way to white)."""
        return self._add_material(name, 'enemy_body', colour, edge)

    def glow(self, name, colour):
        """An unlit, glowing colour that belongs to the pack (packkit.GLOW is the level's own instead)."""
        return self._add_material(name, 'enemy_glow', colour, None)

    def _add_material(self, name, kind, colour, edge):
        if name in self.materials or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', name) or name in ('glow', 'main'):
            raise PackKitError(f'{self.name}: {name!r} cannot be a material name here (a letter, then letters, digits and "_"; '
                               'each name once; not "glow" or "main").')
        for value in (colour, edge):
            if value is not None and (len(value) != 3 or not all(0 <= float(channel) <= 1 for channel in value)):
                raise PackKitError(f'{self.name}: the colour of {name} must be three numbers from 0 to 1 (linear RGB), not {value!r}.')
        entry = {'name': name, 'kind': kind, 'colour': [float(channel) for channel in colour]}
        if edge is not None:
            entry['edge'] = [float(channel) for channel in edge]
        self.materials[name] = entry
        return name

    def _material(self, material, where):
        if material != GLOW and material not in self.materials:
            raise PackKitError(f'{where}: there is no material {material!r} in the set. Add it with body() or glow(), or use '
                               f'packkit.GLOW. The set has: {", ".join(self.materials) or "none yet"}.')

    def enemy(self, slot, base, scale=1.0):
        """Fill a slot (Normal, Tough, Heavy, ...) with a re-skin of the stock prefab `base`."""
        packs, bases = reader()
        if base not in bases.BASES:
            raise PackKitError(f'{self.name}: there is no base {base!r}. Bases: {", ".join(bases.BASES)}.')
        info = bases.BASES[base]
        if info['slot'] != slot:
            fits = [name for name, entry in bases.BASES.items() if entry['slot'] == slot]
            raise PackKitError(f'{self.name}: {base} fills the slot {info["slot"]}, not {slot}. '
                               + (f'Bases for {slot}: {", ".join(fits)}.' if fits else f'No base fills {slot}.'))
        if slot in self.enemies:
            raise PackKitError(f'{self.name}: the slot {slot} is filled twice.')
        low, high = packs.SCALE_RANGE
        if not low <= scale <= high:
            raise PackKitError(f'{self.name}/{slot}: scale {scale:g} is outside {low:g} to {high:g}. The scale grows the whole '
                               'enemy, hit capsules included; make a bigger enemy mostly with bigger parts.')
        self.enemies[slot] = Enemy(self, slot, base, scale, info)
        return self.enemies[slot]

    def shots(self, projectile, cheap, flash, gradient=None, tint=None):
        """Re-shape what the set shoots. `projectile` and `cheap` are shape dicts ({'kind': 'slug', ...}, docs/packs.md,
        "Shots"), `flash` a Shape about one unit across, `gradient` three colours, `tint` five colours (Robots only)."""
        self._shots = dict(projectile=dict(projectile), cheap=dict(cheap), flash=triangles_of(flash),
                           gradient=None if gradient is None else [[float(c) for c in colour] for colour in gradient],
                           tint=None if tint is None else {key: [float(c) for c in colour] for key, colour in tint.items()})
        return self

    def _build(self, files, limits):
        meshes, enemies = [], []
        for enemy in self.enemies.values():
            enemies.append(enemy._build(meshes))
        shots = None
        if self._shots:
            flash = _Mesh(f'{self.name}_flash', f'EnemyMuzzleFlashMesh_{self.name}',
                          [(0, None, self._shots['flash'])], [KEEP], where=f'{self.name} muzzle flash')
            # a flash is unwelded: three vertices for each triangle, in order
            corners = flash.P[flash.T]
            flash.P = corners.reshape(-1, 3)
            flash.N = np.repeat(flash.N[flash.T[:, 0]], 3, axis=0)
            flash.T = np.arange(len(flash.P)).reshape(-1, 3)
            meshes.append(flash)
            shots = {'projectile': {'shape': self._shots['projectile'], 'mesh_name': f'{self.name}Round', 'prefab_name': f'EnemyProjectile_{self.name}'},
                     'cheap': {'shape': self._shots['cheap'], 'mesh_name': f'{self.name}RoundCheap', 'prefab_name': f'EnemyProjectileCheap_{self.name}'},
                     'flash': {'mesh': flash.name, 'material_name': f'MuzzleFlash_{self.name}', 'prefab_name': f'EnemyMuzzleFlash_{self.name}'}}
            if self._shots['gradient']:
                shots['flash']['gradient'] = self._shots['gradient']
            if self._shots['tint']:
                shots['tint'] = {'material_name': f'EnemyBolt_{self.name}', **self._shots['tint']}
        if not enemies:
            raise PackKitError(f'{self.name}: the set has no enemy. Fill at least the Normal slot.')
        used = {material for enemy in self.enemies.values() for _, material, _ in enemy._parts + enemy._mount}
        used |= {material for enemy in self.enemies.values() for material in enemy._static_materials.values()}
        unused = [name for name in self.materials if name not in used]
        if unused:
            raise PackKitError(f'{self.name}: no enemy uses the material {unused[0]!r}. Remove it or use it.')
        spec = {}
        for mesh in meshes:
            mesh.check(limits)
            entry = mesh.spec()
            files[entry['file']] = limits.mesh_bytes(mesh.P, mesh.N, mesh.T, mesh.bone, 'f4')
            spec[mesh.name] = entry
        for enemy, entry in zip(self.enemies.values(), enemies):
            count = sum(spec[name]['triangles'] for name in (entry.get('mesh'), (entry.get('gun') or {}).get('mesh')) if name)
            if count > limits.MAX_ENEMY_TRIANGLES:
                raise PackKitError(f'{enemy.where}: the body and its gun have {count} triangles. An enemy may have at most '
                                   f'{limits.MAX_ENEMY_TRIANGLES} (the game draws dozens at once): use fewer sides and bands.')
        out = {'name': self.name, 'based_on': self.based_on}
        if self.materials:
            out['materials'] = list(self.materials.values())
        out['meshes'] = spec
        out['enemies'] = enemies
        if shots:
            out['shots'] = shots
        return out


class EnemyPack:
    """A pack being made. `id` is yours and unique: `yourname.packname`, lower case (ids under `gunkata.` are the kit's)."""

    def __init__(self, id, name, *, version='1.0.0', author, license='MIT', description=''):
        self.id, self.name, self.version, self.author, self.license, self.description = id, name, version, author, license, description
        self.sets, self.props = [], []

    def enemy_set(self, name, based_on='Normal'):
        """A new enemy set. `name` is what the level writes as its enemy set (CamelCase, 3 to 24 letters and digits).
        It is a copy of the stock set `based_on` (Normal or Robots): every slot you do not fill, the sounds, the hit
        effects and, unless you call shots(), the projectiles are that set's."""
        if based_on not in ('Normal', 'Robots'):
            raise PackKitError(f'{name}: a set is based on Normal or Robots, not {based_on!r}.')
        if not re.fullmatch(r'[A-Z][A-Za-z0-9]{2,23}', name) or name in STOCK_SETS or name in ('Marines', 'Programs'):
            raise PackKitError(f'{name!r} cannot be an enemy set name: a capital letter, then 2 to 23 letters and digits, and not '
                               'one of the game\'s or the kit\'s own sets.')
        if len(self.sets) >= 2:
            raise PackKitError('A pack holds at most two enemy sets.')
        self.sets.append(EnemySet(self, name, based_on))
        return self.sets[-1]

    def prop_material(self, kind, name, colour, opacity=None):
        """A fixed-colour material for scenery, which a level names `(DoNotEdit)LiveMat_<Kind>_<name>`:
        'paint' (shaded), 'flat' (unlit), and two see-through kinds (mod kit 0.10; opaque stand-ins on Steam; docs/packs.md):
        'glass', a tinted sheet that `opacity` (0.05 to 0.95) of its colour covers what is behind with, and
        'additive', light added to what is behind (`colour` is about the light added; black adds nothing)."""
        if kind not in ('paint', 'flat', 'glass', 'additive'):
            raise PackKitError(f'{name}: a prop material is paint, flat, glass or additive, not {kind!r}.')
        if (kind == 'glass') != (opacity is not None):
            raise PackKitError(f'{name}: a glass material takes an opacity, and only a glass material does.')
        entry = {'kind': kind, 'name': name, 'colour': [float(channel) for channel in colour]}
        if opacity is not None:
            entry['opacity'] = float(opacity)
        self.props.append(entry)
        return f'(DoNotEdit)LiveMat_{kind.capitalize()}_{name}'

    def manifest(self):
        """-> (pack.json contents without the file list, {file name: bytes})"""
        packs, _ = reader()
        files = {}
        sets = [group._build(files, packs) for group in self.sets]
        see_through = any(prop['kind'] in ('glass', 'additive') for prop in self.props)
        features = ((['enemy-set/1'] if sets else []) + (['prop-materials/1'] if self.props else [])
                    + (['prop-materials/2'] if see_through else []))
        provides = {}
        if sets:
            provides['enemy_sets'] = [group['name'] for group in sets]
        if self.props:
            provides['prop_materials'] = [f"(DoNotEdit)LiveMat_{prop['kind'].capitalize()}_{prop['name']}" for prop in self.props]
        manifest = {'format': 1, 'id': self.id, 'name': self.name, 'version': self.version, 'author': self.author,
                    'license': self.license}
        if self.description:
            manifest['description'] = self.description
        manifest.update(requires={'game': '1.6.0.2', 'kit': '0.10.0' if see_through else '0.8.0', 'features': features}, provides=provides, files=None)
        if sets:
            manifest['enemy_sets'] = sets
        if self.props:
            manifest['prop_materials'] = self.props
        return manifest, files

    def write(self, folder):
        """Write the pack folder (replacing a pack this module wrote there before) and check it with the kit's reader.
        -> the kit's Pack. The same models always give the same bytes."""
        packs, _ = reader()
        manifest, files = self.manifest()
        folder = Path(folder)
        if folder.exists():
            if not (folder / 'pack.json').is_file():
                raise PackKitError(f'{folder} exists and is not a pack folder. Choose another place.')
            shutil.rmtree(folder)
        packs.write_pack(str(folder), manifest, files)
        try:
            return load_pack(folder)
        except PackKitError:
            shutil.rmtree(folder, ignore_errors=True)       # an invalid pack is never left where a build would find it
            raise


# ---------------------------------------------------------------- looking at a pack

def stats(pack):
    """Plain facts about a pack the kit has read: [(set, slot, base, triangles, death)] and totals."""
    rows = []
    for group in pack.sets:
        for enemy in group['enemies']:
            meshes = [mesh for mesh in [enemy['mesh'], enemy['mount'], enemy['shield'], *enemy['parts'].values()] if mesh is not None]
            if enemy['gun']:
                meshes.append(enemy['gun']['mesh'])
            death = 'cubes' if enemy['death'] and 'cubes' in enemy['death'] else 'detach' if enemy['death'] else ''
            rows.append((group['name'], enemy['slot'], enemy['base'], sum(mesh.tris for mesh in meshes), death))
    return rows


def _enemy_models():
    import importlib.util

    name = 'gunkata_enemy_models'
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / 'enemy_models.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def preview(path, output, size=360, *, headset=False, glow=None, background=None):
    """Draw every enemy of a pack (front, three-quarter, back) with the simulator's own model code. -> the notes

    `headset=True` draws the headset-style review sheet instead: dim tinted silhouettes with only the glow parts
    bright, near and at fighting distance (about 40 px tall). `glow` is the level's glow colour (RGB 0-255) for
    `GLOW` parts; `background` the headset sheet's backdrop."""
    load_pack(path)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    models = _enemy_models()
    options = {} if glow is None else {'glow': tuple(glow)}
    if headset:
        if background is not None:
            options['background'] = tuple(background)
        return models.headset_sheet(path, output, size, **options)[1]
    return models.pack_sheet(path, output, size, **options)[1]


def readability(path):
    """Things a player will trip over, that the format itself allows. -> [warnings]

    The three humanoid tiers take one, two and four hits. A player tells them apart at a glance or not at all, so
    they must differ in outline and in colour."""
    pack = load_pack(path)
    models = _enemy_models()
    models.register_pack(pack)
    warnings = []
    types = {slot: kind for kind, slot in models.SLOT_OF_TYPE.items()}
    for group in pack.sets:
        tiers = {}
        for enemy in group['enemies']:
            if enemy['slot'] not in ('Normal', 'Tough', 'Heavy') or enemy['mesh'] is None:
                continue
            model = models.enemy_model(group['name'], types[enemy['slot']])
            mask = models._draw(model, 0, 96, 96 / 2.6, (255, 255, 255), background=(0, 0, 0)).any(axis=2)
            area = {}
            for (reference, _), triangles in zip(enemy['mesh'].submeshes, enemy['mesh'].sub_triangles()):
                corners = enemy['mesh'].P[triangles]
                area[reference] = float(np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1).sum())
            paints = {reference: size for reference, size in area.items() if reference in group['materials']}
            main = max(paints, key=paints.get)
            second = sorted(paints, key=paints.get)[-2] if len(paints) > 1 else None
            tiers[enemy['slot']] = (mask, main, second, paints)
        names = list(tiers)
        for index, first in enumerate(names):
            for other in names[index + 1:]:
                a, b = tiers[first], tiers[other]
                overlap = (a[0] & b[0]).sum() / max(1, (a[0] | b[0]).sum())
                if overlap > .90:
                    warnings.append(f'{group["name"]}: {first} and {other} have nearly the same outline ({overlap * 100:.0f}% overlap seen '
                                    'from the front). Change the silhouette: a crest, pauldrons, a pack, a different head or width.')
                share_a = {name: size / sum(a[3].values()) for name, size in a[3].items()}
                share_b = {name: size / sum(b[3].values()) for name, size in b[3].items()}
                difference = sum(abs(share_a.get(name, 0) - share_b.get(name, 0)) for name in set(share_a) | set(share_b)) / 2
                if difference < .15:
                    warnings.append(f'{group["name"]}: {first} and {other} are painted alike ({(1 - difference) * 100:.0f}% of their '
                                    'surface in the same colours). Give each tier a colour of its own on a large area.')
    return warnings


# ---------------------------------------------------------------- a level's packs

def level_pack_folder(key, pack_id):
    """Where a level keeps a pack of its own: gunkata/levels/<key>/packs/<id>/."""
    return LEVELS / key / 'packs' / pack_id


def resolve(refs, enemy_set=None, key=None):
    """The packs a level names, read and checked. -> [{'id','version','sha256','name','enemy_sets','builtin','path'}]

    A ref is a built-in pack's id (`gunkata.marines`), or the folder of a pack: absolute, or relative to
    gunkata/levels/ (`KEY/packs/<id>`). With no refs, a level whose enemy set is one of the kit's own gets that
    built-in pack. Raises PackKitError when a pack is invalid, two packs cannot share a build, or none of them
    provides `enemy_set`: a level never builds with a pack the kit would refuse."""
    refs = list(refs or ())
    if not refs and (not enemy_set or enemy_set in STOCK_SETS or not (KIT / 'packs.py').is_file()):
        return []                       # nothing to bring; or the kit's own set, in a copy of this package without the kit
    packs, _ = reader()
    own = {entry['id']: entry for entry in builtin_packs()}
    loaded = []
    if not refs:
        refs = [entry['id'] for entry in own.values() if entry['folder'].capitalize() == enemy_set]
    for ref in refs:
        if ref in own:
            path = ROOT / 'modkit' / 'packs' / own[ref]['folder']
        else:
            path = Path(ref).expanduser()
            if not path.is_absolute():
                path = LEVELS / path
            if not path.exists():
                raise PackKitError(f'{"The level " + key + ": " if key else ""}there is no pack at {path}. Build it first: '
                                   f'python3 -m gunkata pack build {key or "KEY"}')
        pack = load_pack(path)
        loaded.append((pack, path))
    try:
        packs.check_together([pack for pack, _ in loaded])
    except packs.PackError as error:
        raise PackKitError(f'These packs cannot go into one game build: {error}') from error
    provided = {name for pack, _ in loaded for name in pack.provides['enemy_sets']}
    if enemy_set and enemy_set not in STOCK_SETS and enemy_set not in provided:
        raise PackKitError(f'{"The level " + key + ": " if key else ""}no pack provides the enemy set {enemy_set!r}'
                           + (f' (its packs provide: {", ".join(sorted(provided))}).' if provided else
                              '. Name the pack in the level\'s `packs` (docs/packs.md, "Making your own enemies").'))
    return [dict(record(pack), builtin=bool(pack.builtin), path=str(path)) for pack, path in loaded]


def meta(resolved):
    """The `gunkata.pw_meta` entry of a built level."""
    keys = ('id', 'version', 'sha256', 'name', 'enemy_sets')
    return {'format': META_FORMAT, 'requires': {'packs': [{key: entry[key] for key in keys} for entry in resolved]}}


def sidecar_folder(level_zip):
    """Where the pack files of a built level go: `Name.zip` -> `Name.packs/`."""
    level_zip = Path(level_zip)
    return level_zip.with_name(level_zip.stem + '.packs')


def copy_beside(resolved, level_zip):
    """Copy the level's own packs (not the kit's) beside the built ZIP. -> the folder, or None when there are none."""
    own = [entry for entry in resolved if not entry['builtin']]
    folder = sidecar_folder(level_zip)
    if folder.exists():
        shutil.rmtree(folder)
    if not own:
        return None
    for entry in own:
        target = folder / entry['id']
        source = Path(entry['path'])
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            import zipfile

            with zipfile.ZipFile(source) as archive:        # checked by the reader above: plain names, one folder deep
                archive.extractall(target)
        if hashlib.sha256((target / 'pack.json').read_bytes()).hexdigest() != entry['sha256']:
            raise PackKitError(f'The copy of {entry["id"]} beside the level is not the pack that was checked.')
    return folder
