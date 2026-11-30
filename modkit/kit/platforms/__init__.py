"""platforms - what the mod kit knows about each build of the game it can patch. Standard library only.

Everything that holds for one build of Pistol Whip and no other lives in one data file beside this module, one per
build (a JSON document inside a Python module, so that it is frozen with the kit's code): how the game data is packaged (one OBB zip, or a folder of loose files), the names of the serialized files,
the object ids the kit starts from, the byte offsets of the structures it parses by hand, the known hashes, where
the sound bank is and where the game reads custom levels. The kit's modules take their constants from the active
build (`active()`), so they name objects by symbol and never by number.

    quest_1_6_0_2.py       "quest-1.6.0.2", the one supported build: Meta Quest, game 1.6.0.2
    steam_windows_1_6_0_3.py  "steam-windows-1.6.0.3": Windows (Steam), game 1.6.0.3. Supported (experimental): a game
                           folder can be patched in place; seen to run in a Windows VM, not played in a headset. See docs/steam.md

What a description holds about the game is identification, not content: hashes, ids, names, sizes, offsets.

Objects are also found BY NAME AND CLASS in the file being patched (`crosscheck`), wherever a name is unique:
    resolve "name"    an asset found by its class and its own name (a Mesh, a Material, a named MonoBehaviour)
    resolve "owner"   a component found by its class, script and size on the one GameObject of a given name
    resolve "pinned"  the name is shared by several objects of the build, so only the recorded id tells them apart
The recorded id is then a cross-check: the build stops when the two disagree. A new build is described by running
tools/probe_game.py on it and tools/compare_probe.py on the report, which find the same objects by the same names.

A description has a status:
    "supported"          built, verified and played. The only status that lets a game folder be patched in place.
                         With "experimental": true beside it: run, but not yet played in a headset.
    "desktop-verified"   the kit builds from it and its own checks pass, into an output folder; not played.
    "stub" / "draft"     not usable: the kit refuses it.

Adding a build: run the probe on it, `tools/compare_probe.py quest.json other.json --draft FILE`, put the draft in a
module like steam_windows_1_6_0_3.py, import it below, and add its container type to CONTAINERS if it is a new one.
"""
import struct

from . import quest_1_6_0_2, steam_windows_1_6_0_3

# The extension point: one module per build, each with BUILD = the description.
_MODULES = (quest_1_6_0_2, steam_windows_1_6_0_3)
BUILDABLE = ('supported', 'desktop-verified')
DEFAULT = 'quest-1.6.0.2'
FORMAT = 1
# How a build's game data is packaged. 'obb-zip' is pw_modkit.rewrite_obb; 'loose-files' is platforms/loose.py.
CONTAINERS = ('obb-zip', 'loose-files')
RESOLVE = ('name', 'owner', 'pinned')
_U = struct.unpack_from


class PlatformError(AssertionError):
    """A build description is missing, incomplete or disagrees with the file being patched. It is an assertion
    like every other check of the kit: "this is not the file I was written for"."""


class Build:
    """One build description. `doc` is the JSON as read."""

    def __init__(self, doc):
        self.doc = doc
        self.id = doc['id']
        self.files = dict(doc.get('files') or {})
        self.objects = doc.get('objects') or {}

    # ---- status
    @property
    def supported(self):
        return self.doc.get('status') == 'supported'

    @property
    def buildable(self):
        return self.doc.get('status') in BUILDABLE

    def require_buildable(self):
        if not self.buildable:
            raise PlatformError('The build "%s" cannot be built yet: its description has the status "%s". See docs/steam.md.'
                                % (self.id, self.doc.get('status')))
        return self

    # ---- lookups the kit's modules use for their constants
    def file(self, key):
        """Name of a serialized file by its key ('sa1', 'lv1', 'res', 'scripts')."""
        name = self.files.get(key)
        if not name:
            raise PlatformError('%s: no file "%s"' % (self.id, key))
        return name

    def obj(self, symbol):
        """The recorded id (pathID) of an object."""
        entry = self.objects.get(symbol)
        if entry is None or entry.get('path_id') is None:
            raise PlatformError('%s: object "%s" is not described' % (self.id, symbol))
        return entry['path_id']

    def ref(self, symbol):
        """(serialized file name, pathID) of an object."""
        return (self.file(self.objects[symbol]['file']) if symbol in self.objects else None, self.obj(symbol))

    def name(self, symbol):
        entry = self.objects[symbol]
        return entry.get('name') or entry.get('on')

    def layout(self, key):
        value = (self.doc.get('layouts') or {}).get(key)
        if value is None:
            raise PlatformError('%s: layout "%s" is not described' % (self.id, key))
        return value

    def wwise(self, key):
        value = (self.doc.get('wwise') or {}).get(key)
        if value is None:
            raise PlatformError('%s: Wwise id "%s" is not described' % (self.id, key))
        return value

    def container(self, *keys, **options):
        """A field of the container section; `default=` instead of an error when the build has no such field."""
        value = self.doc.get('container') or {}
        for key in keys:
            value = (value or {}).get(key)
        if value is None:
            if 'default' in options:
                return options['default']
            raise PlatformError('%s: container field "%s" is not described' % (self.id, '.'.join(keys)))
        return value

    def base(self, name):
        return self.doc['pack_bases']['bases'][name]

    def shot(self, name):
        return self.doc['pack_bases']['shots'][name]

    def symbols(self, feature=None):
        return [s for s, e in self.objects.items() if feature is None or feature in e.get('features', ())]

    def probe_targets(self):
        """What tools/probe_game.py looks for in any build: every object the kit depends on, by class and name, with
        no id of this build; the script classes; the Wwise ids (hashes of names); and, under "reference", what
        identifies THIS build, so the probe can name it and its script classes when it is given this very file.
        tools/probe_game.py carries a copy (--update-targets); tests/test_platforms.py keeps the two in step."""
        bases = (self.doc.get('pack_bases') or {}).get('bases') or {}
        roots = {b[k] for b in bases.values() for k in ('live', 'rag')}
        objects = {}
        for symbol, e in sorted(self.objects.items()):
            target = {'file': self.files.get(e['file']), 'class': e['class'], 'features': e.get('features', [])}
            for key in ('name', 'on', 'script', 'role', 'via'):
                if e.get(key) is not None:
                    target[key] = e[key]
            if symbol in roots or symbol.startswith(('projectile.', 'muzzle_flash.')) or symbol in ('gun.player_prefab', 'gun.display_prefab'):
                target['tree'] = True                 # also count the objects of the prefab under it
            objects[symbol] = target
        scripts = {name: {'ref': s['ref'], 'sizes': s['sizes']} for name, s in sorted((self.doc.get('scripts') or {}).items())}
        sequences = (self.doc.get('sequences') or {}).get('scripts') or {}
        wwise = {k: v for k, v in (self.doc.get('wwise') or {}).items() if k not in ('note', 'new_media_base', 'new_node_base')}
        reference = {'id': self.id, 'game_version': self.doc['game']['version'], 'unity': self.doc['game']['unity'],
                     'container_sha256': self.container('sha256', default=None), 'data_sha256': self.container('data', 'sha256', default=None),
                     'data_entry': self.container('data', 'entry', default=None), 'sound_bank_entry': self.container('sound_bank', 'entry', default=None),
                     'scripts_file': self.files.get('scripts'),
                     'object_ids': {symbol: [self.files.get(e['file']), e['path_id']] for symbol, e in sorted(self.objects.items())},
                     'script_ids': dict(sorted({**{name: s['script_id'] for name, s in (self.doc.get('scripts') or {}).items()},
                                               **sequences}.items()))}
        return {'from': self.id, 'files': self.files, 'objects': objects, 'scripts': scripts,
                'sequence_scripts': sorted(sequences), 'wwise': wwise, 'reference': reference}


def available():
    """Ids of every build that has a description, supported or not."""
    return sorted(module.BUILD['id'] for module in _MODULES)


def load(build_id=DEFAULT):
    found = [module.BUILD for module in _MODULES if module.BUILD.get('id') == build_id]
    if not found:
        raise PlatformError('There is no build description "%s". Known: %s.' % (build_id, ', '.join(available())))
    doc = found[0]
    if doc.get('format') != FORMAT:
        raise PlatformError('"%s" is not a build description this kit reads (format %r).' % (build_id, doc.get('format')))
    if (doc.get('container') or {}).get('type') not in CONTAINERS:
        raise PlatformError('%s: unknown container type %r.' % (build_id, (doc.get('container') or {}).get('type')))
    return Build(doc)


_active = None


def active():
    """The build the kit's modules take their constants from. The Quest build unless `select` chose another
    before the kit was imported."""
    global _active
    if _active is None:
        _active = load(DEFAULT).require_buildable()
    return _active


def select(build_id):
    """Choose the build. It has to happen before pw_modkit is imported: the modules bind their constants on import."""
    global _active
    build = load(build_id).require_buildable()
    if _active is not None and _active.id != build.id:
        raise PlatformError('The kit is already bound to "%s"; a build is chosen before the kit is imported.' % _active.id)
    _active = build
    return build


# ---------------------------------------------------------------------------------------------------------------
# Finding the described objects in the file being patched, by name and class. Read only.

def _head(o, n):
    """The first n bytes of an object (never more than it has)."""
    reader = o.reader
    reader.Position = o.byte_start
    return bytes(reader.read_bytes(min(n, o.byte_size)))


def _first_string(o, at=0):
    """A length-prefixed string at a fixed offset: the name of a Mesh or Material (0) or of a MonoBehaviour (28)."""
    head = _head(o, at + 4)
    if len(head) < at + 4:
        return None
    n = _U('<I', head, at)[0]
    if n > 512 or at + 4 + n > o.byte_size:
        return None
    return _head(o, at + 4 + n)[at + 4:].decode('utf-8', 'replace')


def _game_object(o):
    """(name, [component pathIDs of the same file]) of a GameObject: counted PPtr list, layer, name."""
    raw = o.get_raw_data()
    n = _U('<I', raw, 0)[0]
    at = 4 + 12 * n + 4
    length = _U('<I', raw, at)[0]
    comps = [_U('<iq', raw, 4 + 12 * i) for i in range(n)]
    return raw[at + 4:at + 4 + length].decode('utf-8', 'replace'), [pid for fid, pid in comps if fid == 0]


class _Index:
    """Names of one serialized file, built on first use: assets by (class, name), GameObjects by name."""

    def __init__(self, file):
        self.file, self.assets, self.game_objects = file, None, None

    def named(self, cls, name):
        if self.assets is None:
            self.assets = {}
            for pid, o in self.file.objects.items():
                tn = o.type.name
                if tn in ('Mesh', 'Material'):
                    self.assets.setdefault((tn, _first_string(o)), []).append(pid)
                elif tn == 'MonoBehaviour':
                    name_ = _first_string(o, 28)
                    if name_:
                        self.assets.setdefault((tn, name_), []).append(pid)
        if cls == 'GameObject':
            return sorted(self.owners(name))
        return self.assets.get((cls, name), [])

    def owners(self, name):
        if self.game_objects is None:
            self.game_objects = {}
            for pid, o in self.file.objects.items():
                if o.type.name == 'GameObject':
                    self.game_objects.setdefault(_game_object(o)[0], []).append(pid)
        return self.game_objects.get(name, [])

    def components(self, owner_name, cls, size=None, script_id=None):
        out = []
        for go in self.owners(owner_name):
            for pid in _game_object(self.file.objects[go])[1]:
                o = self.file.objects.get(pid)
                if o is None or o.type.name != cls:
                    continue
                if cls == 'MonoBehaviour':
                    if size is not None and o.byte_size != size:
                        continue
                    if script_id is not None and _U('<iq', _head(o, 28), 16)[1] != script_id:
                        continue
                out.append(pid)
        return out


def find(index, entry):
    """Every object of one serialized file that fits a description entry by class and name (never by id)."""
    cls = entry['class']
    if entry.get('name') is not None and (cls != 'MonoBehaviour' or 'on' not in entry):
        return index.named(cls, entry['name'])
    if entry.get('on') is not None:
        return index.components(entry['on'], cls, entry.get('size'), entry.get('script_id'))
    return []


def crosscheck(build, files):
    """Find every described object of `files` ({serialized file name: UnityPy SerializedFile}, the ORIGINAL game
    data) by name and class and compare with the recorded ids. Reads only.

    -> {'by_name': n, 'by_owner': n, 'pinned': n, 'absent_file': n, 'scripts': n}; raises PlatformError on the first
    disagreement, so nothing is written from a description that does not fit the file."""
    indexes, counts = {}, {'by_name': 0, 'by_owner': 0, 'pinned': 0, 'absent_file': 0, 'scripts': 0}
    for symbol, e in build.objects.items():
        file = files.get(build.file(e['file']))
        if e.get('via'):                                          # a shader: it is whatever a named material uses
            m = build.objects[e['via']]; mfile = files[build.file(m['file'])]; raw = mfile.objects[m['path_id']].get_raw_data()
            at = 4 + (_U('<I', raw, 0)[0] + 3) // 4 * 4; fid, pid = _U('<iq', raw, at)
            target = build.file(m['file']) if fid == 0 else mfile.externals[fid - 1].path.replace('\\', '/').rsplit('/', 1)[-1]
            if (target, pid) != (build.file(e['file']), e['path_id']):
                raise PlatformError('%s: "%s" is %s %s, recorded as %s' % (build.id, symbol, target, pid, e['path_id']))
            counts['by_name'] += 1
            continue
        if file is None or not hasattr(file, 'objects'):          # e.g. the scripts file, which is not in the Quest OBB
            counts['absent_file'] += 1
            continue
        index = indexes.setdefault(e['file'], _Index(file))
        o = file.objects.get(e['path_id'])
        if o is None or o.type.name != e['class']:
            raise PlatformError('%s: "%s" should be a %s with id %s in %s' % (build.id, symbol, e['class'], e['path_id'], build.file(e['file'])))
        if e.get('size') is not None and o.byte_size != e['size']:
            raise PlatformError('%s: "%s" has %d bytes, the description says %d' % (build.id, symbol, o.byte_size, e['size']))
        found = find(index, e)
        how = e.get('resolve')
        if how in ('name', 'owner'):
            if found != [e['path_id']]:
                raise PlatformError('%s: "%s" found by name as %s, recorded as %s' % (build.id, symbol, found, e['path_id']))
            counts['by_' + how] += 1
        else:
            if e['path_id'] not in found:
                raise PlatformError('%s: "%s" (id %s) is not among the objects of that name' % (build.id, symbol, e['path_id']))
            counts['pinned'] += 1
    for name, s in (build.doc.get('scripts') or {}).items():
        e = build.objects[s['ref']]
        file = files.get(build.file(e['file']))
        if file is None:
            continue
        if _U('<iq', _head(file.objects[e['path_id']], 28), 16)[1] != s['script_id']:
            raise PlatformError('%s: the script of "%s" is not the recorded %s' % (build.id, s['ref'], name))
        counts['scripts'] += 1
    return counts
