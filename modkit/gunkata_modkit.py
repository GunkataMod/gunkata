#!/usr/bin/env python3
"""The mod kit's command line: one narrow interface for people, for the app and for the frozen helper.

    gunkata_modkit.py version
    gunkata_modkit.py status  GAME.obb
    gunkata_modkit.py build   ORIGINAL.obb OUT.obb --work DIR [--packs PACK ...] [--legacy-pistol-swap] [--menus-on-top]
                              [--saber-test-variants] [--forgiving-deflector] [--opaque-see-through]
    gunkata_modkit.py verify  ORIGINAL.obb OUT.obb --work DIR [--packs PACK ...] [--opaque-see-through]
    gunkata_modkit.py packs validate PACK ...
    gunkata_modkit.py packs list OUT.obb | OUT.obb.json [--sha256 HASH]
    gunkata_modkit.py packs key [--packs PACK ...] [--legacy-pistol-swap] [--menus-on-top]
    gunkata_modkit.py packs bases
    gunkata_modkit.py guns
    gunkata_modkit.py sequences GAME.obb OUT.json [--known-sha256 HASH]
    gunkata_modkit.py platforms
    gunkata_modkit.py --platform steam-windows-1.6.0.3 build|verify GAME_FOLDER OUT_FOLDER --work DIR
    gunkata_modkit.py --platform steam-windows-1.6.0.3 status  GAME_FOLDER
    gunkata_modkit.py --platform steam-windows-1.6.0.3 patch   GAME_FOLDER --work DIR [--packs PACK ...] [--legacy-pistol-swap]
                                                               [--opaque-see-through]
    gunkata_modkit.py --platform steam-windows-1.6.0.3 restore GAME_FOLDER

Everything it prints on stdout is one JSON object per line:

    {"event": "progress", "message": "..."}        any number of these
    {"event": "result", "ok": true, ...}           exactly one, last

The exit status is 0 when the result is ok, 2 for a refusal the user can act on (a file that
is not the supported game file, for example) and 1 for anything else. Tracebacks go to stderr.

``build`` reads the player's own game file and writes a patched copy beside a small JSON
file, ``OUT.obb.json``, that says what the copy is: the hashes of the input and the output,
the game version, the kit version and the names a level can use. ``status`` names a file
from its sha256: the original, a build listed in ``known_builds.json``, a build described
by the JSON beside it, or unknown.

``sequences`` reads the enemy sequence definitions out of the player's own game file and writes them
to ``OUT.json``, the cache that ``python3 -m gunkata setup`` writes. The file is the original or any
build of the mod kit: the kit's patches do not touch the sequence database, so both give the same
definitions. A build is recognised by its sha256 (``known_builds.json``, the JSON beside it, or
``--known-sha256`` from a caller that keeps its own record of builds). A level shared
without game data names its sequences; whoever installs it puts the definitions back from this file.
The reading is done by ``gunkata/sequences.py``, the same code ``setup`` runs.

The guns (kit 0.9.0 and later): the default pistol stays the game's own, mesh and sound, and every gun of the kit's
list (``guns`` prints it: the Boltgun, the Magnum, the Blaster, the Laser Sword, the Flintlock and the Revolver) is added to
the gun case: the five pistols after the last stock pistol, each with its own sound and its own icon, and the Laser Sword (a melee-only Brawler,
cloned from the stock sword, with its own sound set) after the last stock melee weapon. ``--legacy-pistol-swap`` builds what kits before 0.9.0 built by default instead (the
boltgun mesh and the bolter shot on the default pistol), byte for byte: the builds players installed before 0.9.0 are
reproducible with it and ``status`` names them as older Gunkata builds (``older: true``). ``--gun-case`` and
``--gun-entry`` are still accepted and mean the default.

``--forgiving-deflector`` (opt-in, not played in a headset; never part of a default build): the Deflector modifier's
catch sphere, one size for every weapon (``GameplayDatabase``), grows from 0.20 / 0.23 m to 0.32 / 0.36 m and a deflect
takes a slower swing (0.9 instead of 1.25), for every weapon while the modifier is on (``kit/pw_gun.py``). Quest 1.6.0.2
only; Steam refuses it, and so does ``--legacy-pistol-swap``.

``--opaque-see-through`` (opt-in, default off; ``build``, ``verify``, ``patch`` and ``packs key``): the see-through
prop materials of packs (kinds ``glass`` and ``additive``) are built as opaque stand-ins of the same names (flat unlit
clones in their colour) instead of see-through clones, on any build of the game. A fallback, so that a build can go
back to stand-ins without a code change if the see-through look turns out wrong in a headset. It is recorded in the
JSON beside the build (``options.opaque_see_through``) and in the build key; ``verify`` takes it from that record.

``--menus-on-top`` (EXPERIMENTAL, opt-in, not played in a headset; never part of a default build): the game's death
and pause menus are drawn by the camera rig's own overlay camera after the world, so a level's scenery cannot hide
them (``kit/pw_menus.py``). Quest 1.6.0.2 only; Steam 1.6.0.3 refuses it (its OpenXR rig cannot draw the menu layer,
see the description's ``why``), and so does ``--legacy-pistol-swap``.

For a game installed as a folder (``--platform steam-windows-1.6.0.3``) ``status``, ``patch`` and ``restore`` work on
the game folder itself: ``patch`` builds into the work folder, verifies, saves the originals beside the game folder
(``Pistol Whip.gunkata-backup``) and only then replaces the files (``kit/platforms/loose.py`` has the rules).

A build is the base kit (hidden obstacles, prop materials, the guns) plus an ordered set of
asset packs: folders or zips of plain data (``docs/packs.md``) that add enemy sets and prop materials. A PACK
is a path, ``builtin`` (the kit's own packs, all of them: the default) or ``builtin:NAME`` (one of them);
``--packs`` with nothing after it builds the base alone. Packs are applied in the order of their ids whatever
order they are named in, so one set of packs gives one file. ``packs validate`` checks packs without a game
file, ``packs list`` reads the JSON beside a build (base version, each pack's id, version and sha256),
``packs key`` says which build a set of packs would give, ``packs bases`` prints the allow-list a pack chooses from.

It never talks to a headset and never changes its input. Nothing in a pack is ever executed. The patching itself
is in ``kit/``.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

FORMAT = 1
TOOL = 'gunkata-modkit'
KIT_VERSION = '0.10.0'
GAME_VERSION = '1.6.0.2'
NEEDED_BYTES = 4 << 30           # the patched file (1.6 GB) and two unpacked copies of the game data

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = bool(getattr(sys, 'frozen', False))
# Frozen: PyInstaller unpacks data files under sys._MEIPASS. From source: this folder.
RESOURCES = getattr(sys, '_MEIPASS', HERE)
# The kit's modules look for pw_meshpatch.py and boltgun.obj beside themselves; frozen, that is the top folder.
KIT = RESOURCES if FROZEN else os.path.join(HERE, 'kit')
# Source files whose contents decide the bytes of a build. The models come from kit/pinned_models/, the kit's
# frozen copy of gunkata/imperium.py and gunkata/modelkit.py (see kit/pinned_models/__init__.py).
KIT_SOURCES = ('pw_modkit.py', 'pw_marine.py', 'pw_models.py', 'pw_fx.py', 'pw_gun.py', 'pw_meshpatch.py', 'boltgun.obj', 'magnum.obj',
               'boltgun_mk2.obj', 'blaster.obj', 'lasersword.obj', 'gun_sounds.py', 'magnum_shot_cc0.wav', 'magnum_reload_cc0.wav', 'boltgun_reload_cc0.wav',
               'flintlock.obj', 'revolver.obj', 'flintlock_shot_pan_cc0.wav', 'flintlock_shot_flash_cc0.wav', 'flintlock_shot_musket_cc0.wav',
               'flintlock_reload_ratchet_cc0.wav', 'flintlock_reload_halfcock_cc0.wav', 'revolver_shot_service_cc0.wav',
               'revolver_shot_blackpowder_cc0.wav', 'revolver_shot_range_cc0.wav', 'revolver_reload_break_cc0.wav', 'revolver_reload_clicks_cc0.wav',
               'packs.py', 'pack_bases.py', 'pw_packs.py', 'pw_menus.py',
               # the description of the one supported build (object ids, offsets, hashes) and the code that reads it
               'platforms/__init__.py', 'platforms/quest_1_6_0_2.py', 'platforms/steam_windows_1_6_0_3.py', 'platforms/loose.py')
PINNED_MODELS = ('imperium.py', 'modelkit.py')
# Sidecars written before the project was renamed carry the old tool name; they are still believed.
TOOLS = (TOOL, 'whipfit-modkit')


# The kit's own asset packs: beside this file from source, under the unpacked resources when frozen.
PACKS_DIR = os.path.join(RESOURCES, 'packs')
BASE_FEATURES = ('obstacleSet:Hidden', 'materials:Flat', 'materials:Paint')
# A change of the game itself rather than something a level names: the death and pause menus drawn in front of level
# scenery (kit/pw_menus.py). Experimental and opt-in (--menus-on-top); never in a default build or in kit_features.
MENUS_FEATURE = 'menus_on_top'


class Refusal(Exception):
    """A problem the user can act on. ``code`` is stable for callers; ``extra`` goes into the result as it is."""

    def __init__(self, code, message, **extra):
        super().__init__(message)
        self.code = code
        self.extra = extra


_REAL_STDOUT = sys.stdout


def emit(record):
    # ASCII only (JSON escapes the rest): a pipe on Windows takes the console's code page, not UTF-8, so a path with
    # an umlaut would reach the app as other bytes, and one outside that code page would stop the helper.
    _REAL_STDOUT.write(json.dumps(record, ensure_ascii=True) + '\n')
    _REAL_STDOUT.flush()


def progress(message):
    emit({'event': 'progress', 'message': message})


class _Lines:
    """Stands in for sys.stdout while the kit runs: each line the kit prints becomes a progress event."""

    def __init__(self):
        self.pending = ''

    def write(self, text):
        self.pending += text
        while '\n' in self.pending:
            line, self.pending = self.pending.split('\n', 1)
            if line.strip():
                progress(line.rstrip())
        return len(text)

    def flush(self):
        pass

    def close(self):
        if self.pending.strip():
            progress(self.pending.rstrip())
        self.pending = ''


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for block in iter(lambda: file.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


def known_builds():
    with open(os.path.join(RESOURCES, 'known_builds.json'), encoding='utf-8') as file:
        return json.load(file)


def source_digest():
    """One hash over the kit's source and the pinned model code it imports.

    Two helpers with the same digest run the same patching code. Frozen helpers carry the
    value computed when they were built (``source_digest.txt``).
    """
    baked = os.path.join(RESOURCES, 'source_digest.txt')
    if os.path.isfile(baked):
        with open(baked, encoding='ascii') as file:
            return file.read().strip()
    digest = hashlib.sha256()
    files = [os.path.join(KIT, name) for name in KIT_SOURCES]
    files += [os.path.join(KIT, 'pinned_models', name) for name in PINNED_MODELS]
    files.append(os.path.abspath(__file__))
    for path in files:
        with open(path, 'rb') as file:
            body = file.read().replace(b'\r\n', b'\n')
        digest.update(os.path.basename(path).encode() + b'\0' + str(len(body)).encode() + b'\0' + body)
    return digest.hexdigest()


def pinned_models_digest():
    """One hash over kit/pinned_models/imperium.py and modelkit.py, the code the kit's meshes are generated from."""
    digest = hashlib.sha256()
    for name in PINNED_MODELS:
        with open(os.path.join(KIT, 'pinned_models', name), 'rb') as file:
            body = file.read().replace(b'\r\n', b'\n')
        digest.update(name.encode() + b'\0' + str(len(body)).encode() + b'\0' + body)
    return digest.hexdigest()


PLATFORM = None                  # --platform: the build of the game to work on; None is the Quest build


def platform_build():
    """The description of the build this run works on (kit/platforms/). It is chosen before the kit is imported."""
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    import platforms
    try:
        return platforms.select(PLATFORM) if PLATFORM else platforms.active()
    except platforms.PlatformError as error:
        raise Refusal('bad_platform', str(error)) from error


def load_kit():
    """Import the kit. Its modules and its pinned model code are all under kit/; nothing else of the repository is used."""
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    platform_build()
    try:
        import pw_modkit
    except ImportError as error:
        raise Refusal('missing_dependency', f'The mod kit could not start: {error}. It needs Python 3.12 with '
                      'UnityPy and numpy (see modkit/requirements.txt).') from error
    return pw_modkit


# ---------------------------------------------------------------- what a build contains

def load_pack_reader():
    """kit/packs.py, the one reader of asset packs. It needs numpy and nothing of the game."""
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    try:
        import packs
    except ImportError as error:
        raise Refusal('missing_dependency', f'The mod kit could not start: {error}. It needs Python 3.12 with '
                      'UnityPy and numpy (see modkit/requirements.txt).') from error
    return packs


def builtin_packs():
    """The kit's own packs as known_builds.json records them: [{id, version, sha256, folder}]."""
    return known_builds()['builtin_packs']


def load_packs(tokens):
    """The asset packs a command names, read and checked, in the order they are applied (by id).

    ``tokens`` is what followed ``--packs``: paths, ``builtin`` or ``builtin:NAME``. None means the default,
    every built-in pack; an empty list means none.
    """
    reader = load_pack_reader()
    own = builtin_packs()
    wanted = []
    for token in (['builtin'] if tokens is None else tokens):
        if token == 'builtin':
            wanted += [(os.path.join(PACKS_DIR, entry['folder']), entry) for entry in own]
        elif token.startswith('builtin:'):
            match = [entry for entry in own if token[8:] in (entry['folder'], entry['id'])]
            if not match:
                raise Refusal('no_pack', f"There is no built-in pack \"{token[8:]}\". The kit has: "
                              + ', '.join(entry['folder'] for entry in own) + '.')
            wanted.append((os.path.join(PACKS_DIR, match[0]['folder']), match[0]))
        else:
            wanted.append((os.path.abspath(token), None))
    loaded = []
    for path, entry in wanted:
        if entry and not os.path.isfile(os.path.join(path, 'pack.json')):
            raise Refusal('missing_builtin_packs', f"The kit's own pack {entry['id']} is not at {path}. A frozen helper has to "
                          'carry modkit/packs/ as data (app/helper/gunkata-modkit.spec). Nothing was written.')
        try:
            pack = reader.load(path, kit_version=KIT_VERSION, game_version=GAME_VERSION,
                               builtin_hashes={item['sha256'] for item in own})
        except reader.PackError as error:
            raise Refusal('bad_pack', f'{path} is not a pack this kit can use: {error}. Nothing was written.',
                          pack=path, pack_error=error.code) from error
        if entry and (pack.id, pack.version, pack.sha256) != (entry['id'], entry['version'], entry['sha256']):
            raise Refusal('bad_pack', f"The built-in pack {entry['id']} is not the one this kit was released with "
                          f"(sha256 {pack.sha256}).", pack=path, pack_error='builtin_changed')
        loaded.append(pack)
    try:
        return reader.check_together(loaded)
    except reader.PackError as error:
        raise Refusal('pack_conflict', f'These packs cannot go into one build: {error}. Nothing was written.',
                      pack_error=error.code) from error


def pack_records(packs):
    return [{'id': pack.id, 'version': pack.version, 'sha256': pack.sha256, 'name': pack.name,
             'provides': pack.provides} for pack in packs]


def build_key(input_digest, options, packs):
    """One hash that names a build before it is made: the kit's source, the game file, the options and the packs.

    Two builds with the same key are the same bytes (on one operating system and numpy; see the README), so a
    caller can tell whether the build it wants is the one it already has without building it.
    """
    lines = ['gunkata-build-key 1', source_digest(), input_digest, 'gun_entry=%d' % bool(options.get('gun_entry'))]
    if options.get('gun_case'):                     # lines of their own, so the key of a build without them keeps its form
        lines.append('gun_case=1')
    if options.get('legacy_pistol_swap'):
        lines.append('legacy_pistol_swap=1')
    if options.get('menus_on_top'):
        lines.append('menus_on_top=1')
    if options.get('saber_test_variants'):
        lines.append('saber_test_variants=1')
    if options.get('forgiving_deflector'):
        lines.append('forgiving_deflector=1')
    if options.get('opaque_see_through'):
        lines.append('opaque_see_through=1')
    lines += ['%s %s %s' % (pack['id'], pack['version'], pack['sha256']) for pack in sorted(packs, key=lambda p: p['id'])]
    return hashlib.sha256('\n'.join(lines).encode()).hexdigest()


def describe_build(kit, options, packs=()):
    """Features (the strings a level's ``requires`` uses) and the names a level can write."""
    flat = [f'(DoNotEdit)LiveMat_Flat_{name}' for name, _ in kit.FLAT_COLOURS]
    paint = [f'(DoNotEdit)LiveMat_Paint_{name}' for name, _ in kit.PAINT_COLOURS]
    features = [f'obstacleSet:{kit.NEW_SET}', 'materials:Flat', 'materials:Paint']
    assert tuple(features) == BASE_FEATURES
    features += base_extra(options)
    names = {'obstacle_sets': [kit.NEW_SET], 'materials': flat + paint, 'enemy_sets': [], 'guns': []}
    extras = []
    for pack in packs:                              # in the order they are applied
        names['enemy_sets'] += pack.provides['enemy_sets']
        names['materials'] += pack.provides['prop_materials']
        features += [f'enemySet:{name}' for name in pack.provides['enemy_sets']]
        features += [f'material:{name}' for name in pack.provides['prop_materials']]
        if any(group['shots'] or any(enemy['death'] for enemy in group['enemies']) for group in pack.sets):
            extras.append(f'themed projectiles, muzzle flashes and deaths for the enemy sets of {pack.id}')
    if options.get('gun_case'):
        guns = kit.import_gun().GUNS; names['guns'] = [gun['name'] for gun in guns]
        if options.get('saber_test_variants'):
            names['guns'] += [gun['name'] for gun in kit.import_gun().SABER_TEST_VARIANTS]
        pistols = [gun['name'] for gun in guns if gun.get('base', 'pistol') == 'pistol']
        melee = [gun['name'] for gun in guns if gun.get('base', 'pistol') == 'sword']
        extras.append('gun case: ' + ' and '.join(pistols) + ' after the last stock pistol, each with its own sound and icon'
                      + ('; ' + ' and '.join(melee) + ' after the last stock melee weapon (melee only, its own swing, hit, ignition and deflect sounds)' if melee else '')
                      + '; the default pistol is stock')
    elif options.get('gun_entry'):
        names['guns'] = ['Boltgun']
        extras.append('Boltgun as its own gun-case entry with its own sound; the default pistol is unchanged')
    else:
        extras.append('boltgun mesh on the default pistol (legacy pistol swap)')
        if not options.get('no_sound'):
            extras.append('bolter shot on the default pistol sound set')
    if options.get('saber_test_variants'):
        extras.append('saber_test_variants: a headset test aid, not a release: ' + ' and '.join(
            gun['name'] for gun in kit.import_gun().SABER_TEST_VARIANTS) + ' after the kit\'s guns: the three swords played in a headset on 2026-12-02, each the Laser Sword of 2026-12-01 '
            'with one change (Gun.pivot mid-blade; the muzzle points mid-blade; at the tip), to compare with the Laser Sword, which has '
            'the first and the third together')
    if options.get('forgiving_deflector'):
        extras.append('forgiving_deflector: the Deflector modifier catches shots in a larger sphere and deflects them on a slower swing, '
                      'for every weapon (not played in a headset)')
    if options.get('opaque_see_through'):
        extras.append('opaque_see_through: the see-through prop materials of the packs (glass, additive) built as opaque '
                      'stand-ins of the same names, flat unlit in their colour')
    if options.get('menus_on_top'):
        extras.append('menus_on_top: the death and pause menus drawn by the camera rig\'s overlay camera after the world, '
                      'so level scenery cannot hide them')
    return features, names, extras


def base_extra(options):
    """The kit features of the base beyond BASE_FEATURES that a build's options switch on."""
    return [MENUS_FEATURE] if options.get('menus_on_top') else []


def menus_available():
    """Does the build description of the build this run works on apply menus_on_top (kit/pw_menus.py)? Standard
    library only: the description says it, with why."""
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    import platforms
    try:                                            # the description only: reading it binds nothing
        section = platforms.load(PLATFORM or platforms.DEFAULT).doc.get(MENUS_FEATURE) or {}
    except platforms.PlatformError as error:
        raise Refusal('bad_platform', str(error)) from error
    return bool(section.get('applies')), section.get('why', 'the build description has no menus_on_top section')


def deflector_available():
    """Does the build description of the build this run works on describe the Deflector settings that
    --forgiving-deflector changes? Standard library only."""
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    import platforms
    try:
        doc = platforms.load(PLATFORM or platforms.DEFAULT).doc
    except platforms.PlatformError as error:
        raise Refusal('bad_platform', str(error)) from error
    return bool((doc.get('layouts') or {}).get('deflector_settings'))


CURRENT_GUN_LAYOUT = 'gun-case'


def gun_layout(options):
    """Where a build's guns are, from the options its record holds: 'gun-case' (0.9.0 default: the stock pistol and the
    kit's guns in the case), 'pistol-swap' (the default before 0.9.0, and --legacy-pistol-swap) or 'gun-entry' (the
    Boltgun alone in the case, a 0.8 test build). A record written before options existed is a pistol swap."""
    options = options or {}
    return 'gun-case' if options.get('gun_case') else 'gun-entry' if options.get('gun_entry') else 'pistol-swap'


def _version_tuple(text):
    try:
        return tuple(int(part) for part in str(text).split('.'))
    except ValueError:
        return (0,)


def is_older(kit_version, layout):
    """A Gunkata build the app should offer to replace: made by an older kit, or without the gun case."""
    return _version_tuple(kit_version or '0') < _version_tuple(KIT_VERSION) or layout != CURRENT_GUN_LAYOUT


def sidecar_path(output):
    return str(output) + '.json'


def read_sidecar(path):
    try:
        with open(sidecar_path(path), encoding='utf-8') as file:
            record = json.load(file)
        return record if isinstance(record, dict) and record.get('tool') in TOOLS else None
    except (OSError, ValueError):
        return None


def write_atomic(path, text):
    partial = path + '.part'
    with open(partial, 'w', encoding='utf-8', newline='\n') as file:
        file.write(text)
    os.replace(partial, path)


# ---------------------------------------------------------------- commands

def classify(path, digest=None):
    """What a game file is, from its sha256, the bundled list and the JSON beside it."""
    digest = digest or sha256_file(path)
    known = known_builds()
    answer = {'sha256': digest, 'bytes': os.path.getsize(path), 'kind': 'unknown', 'game_version': None,
              'label': 'Not a game file this kit knows', 'features': [], 'source': None}
    for entry in known['files']:
        if entry['sha256'] == digest:
            answer.update(kind=entry['kind'], game_version=entry['game_version'], label=entry['label'],
                          features=entry['features'], source='known_builds')
            if entry['kind'] == 'patched':
                answer.update(kit_version=entry.get('kit_version'), gun_layout=entry.get('gun_layout', 'pistol-swap'),
                              packs=entry.get('packs'), status=entry.get('status'))
                answer['older'] = is_older(answer['kit_version'], answer['gun_layout'])
            return answer
    record = read_sidecar(path)
    if record and record.get('output_sha256') == digest:
        layout = gun_layout(record.get('options'))
        answer.update(kind='patched', game_version=record.get('game_version'),
                      label=f"Mod kit {record.get('kit_version', '?')} built on this computer",
                      features=record.get('features', []), source='sidecar', kit_version=record.get('kit_version'),
                      names=record.get('names', {}), packs=record.get('packs'), build_key=record.get('build_key'),
                      options=record.get('options', {}), gun_layout=layout, older=is_older(record.get('kit_version'), layout))
    return answer


def cmd_version(args):
    known = known_builds()
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    import platforms
    listed = [{'id': build_id, 'status': platforms.load(build_id).doc.get('status'),
               'experimental': bool(platforms.load(build_id).doc.get('experimental'))} for build_id in platforms.available()]
    return {'tool': TOOL, 'kit_version': KIT_VERSION, 'game_version': GAME_VERSION, 'frozen': FROZEN,
            'source_sha256': source_digest(), 'python': sys.version.split()[0],
            'originals': [entry['sha256'] for entry in known['files'] if entry['kind'] == 'original'],
            'pack_format': 1, 'builtin_packs': known['builtin_packs'], 'gun_layout': CURRENT_GUN_LAYOUT,
            'default_build': known['reference_builds']['default'], 'platforms': listed}


def cmd_status(args):
    build = platform_build()
    if build.container('type') == 'loose-files':
        return folder_status(args.file, build)
    if not os.path.isfile(args.file):
        raise Refusal('no_file', f'{args.file} does not exist.')
    progress('Hashing the file')
    return classify(args.file)


def _options(args):
    """The build's options. The gun case is the default; --gun-case and --gun-entry (0.8) are accepted and mean it."""
    legacy = bool(getattr(args, 'legacy_pistol_swap', False))
    if legacy and (getattr(args, 'gun_entry', False) or getattr(args, 'gun_case', False)):
        raise Refusal('bad_options', '--legacy-pistol-swap puts the boltgun on the default pistol and adds no gun to the case; '
                      'it does not go with --gun-case or --gun-entry. Nothing was written.')
    # menus_on_top: experimental and opt-in (--menus-on-top), never in a default build; refused where the build
    # description does not apply it, and with --legacy-pistol-swap, which reproduces what kits before 0.9.0 built
    menus = bool(getattr(args, 'menus_on_top', False))
    if menus and legacy:
        raise Refusal('bad_options', '--menus-on-top does not go with --legacy-pistol-swap. Nothing was written.')
    if menus and os.environ.get('GUNKATA_UNFINISHED_MENUS') != '1':
        # Parked: built and verified at the desk (build, verify and its field accounting pass), but nobody has seen
        # it in a headset. Until a headset test passes, only a build that asks for it on purpose carries it.
        raise Refusal('bad_options', '--menus-on-top is experimental and not played in a headset; it is built only with '
                      'GUNKATA_UNFINISHED_MENUS=1 set. Nothing was written.')
    if menus and not menus_available()[0]:
        raise Refusal('bad_options', '--menus-on-top is not available on this build of the game: %s. Nothing was written.' % menus_available()[1])
    # saber_test_variants: a headset test aid (three more Laser Swords, each testing where a strike is measured from), opt-in only
    saber = bool(getattr(args, 'saber_test_variants', False))
    if saber and legacy:
        raise Refusal('bad_options', '--saber-test-variants adds guns to the gun case; it does not go with --legacy-pistol-swap. Nothing was written.')
    # forgiving_deflector: opt-in, global (the Deflector modifier for every weapon); refused where the description
    # does not describe it (Steam) and with --legacy-pistol-swap
    deflector = bool(getattr(args, 'forgiving_deflector', False))
    if deflector and legacy:
        raise Refusal('bad_options', '--forgiving-deflector does not go with --legacy-pistol-swap. Nothing was written.')
    if deflector and not deflector_available():
        raise Refusal('bad_options', '--forgiving-deflector is not available on this build of the game: its Deflector settings are '
                      'described for Quest 1.6.0.2 only (not confirmed in a Steam copy). Nothing was written.')
    options = {'gun_entry': False, 'gun_case': not legacy, 'legacy_pistol_swap': legacy, 'no_sound': False, 'no_boltgun': False,
               'menus_on_top': menus}
    if saber:
        options['saber_test_variants'] = True
    if deflector:
        options['forgiving_deflector'] = True
    # opaque_see_through: opt-in fallback, any build of the game: see-through prop materials as opaque stand-ins
    if getattr(args, 'opaque_see_through', False):
        options['opaque_see_through'] = True
    return options


def _recorded_options(options):
    """The options as the JSON beside a build records them. ``gun_case`` and ``legacy_pistol_swap`` are written only
    when set. A record with neither is a pistol swap (every default build before 0.9.0)."""
    record = {'gun_entry': options['gun_entry']}
    if options.get('gun_case'):
        record['gun_case'] = True
    if options.get('legacy_pistol_swap'):
        record['legacy_pistol_swap'] = True
    if options.get('menus_on_top'):
        record['menus_on_top'] = True
    if options.get('saber_test_variants'):
        record['saber_test_variants'] = True
    if options.get('forgiving_deflector'):
        record['forgiving_deflector'] = True
    if options.get('opaque_see_through'):
        record['opaque_see_through'] = True
    return record


def _standins(kit, packs, options=None):
    """{'see_through_opaque': N} when this build makes N see-through prop materials of the packs as opaque stand-ins
    (a build description without see-through sources, or the option opaque_see_through), else {}. Informational: the
    level's names all resolve either way, so a caller may ignore it."""
    opaque = kit.standins(packs, opaque=bool((options or {}).get('opaque_see_through')))
    return {'see_through_opaque': len(opaque)} if opaque else {}


def _folder_digest(build):
    """One hash for the original files of a game folder: what the build key takes as "the game file"."""
    lines = ['%s %s' % (rel, info['sha256']) for rel, info in sorted(build.container('files').items())]
    return hashlib.sha256('\n'.join([build.id] + lines).encode()).hexdigest()


def build_folder(args, build, originals=None):
    """``build`` for a game installed as a folder (the PC builds): ORIGINAL is the game folder, which is only
    read; OUT is a new folder outside it that gets the files that change and a manifest. Nothing is installed.
    `originals`: the files folder of a backup, whose saved originals stand in for the files a Gunkata build replaced."""
    original, output, work = (os.path.abspath(path) for path in (args.original, args.out, args.work))
    if not os.path.isdir(original):
        raise Refusal('no_file', f'{original} is not a folder. For {build.id} the original is the game folder.')
    if os.path.isdir(output) and os.listdir(output):
        raise Refusal('not_empty', f'{output} is not empty. Name a new folder: nothing is ever overwritten.')
    progress('Reading the asset packs')
    packs = load_packs(args.packs)
    kit = load_kit()
    options = _options(args)
    os.makedirs(work, exist_ok=True)
    os.makedirs(output, exist_ok=True)
    free = shutil.disk_usage(output).free
    if free < (1 << 30):
        raise Refusal('no_space', f'Building needs about 1 GB free in {output}; there are {free / 1e9:.1f} GB. Nothing was written.')
    progress('Checking that these are the original game files')
    kit.cmd_build(argparse.Namespace(
        obb=original, out=output, work=work, force=False, originals=originals,
        meshpatch=os.path.join(KIT, 'pw_meshpatch.py'), boltgun=os.path.join(KIT, 'boltgun.obj'),
        no_boltgun=options['no_boltgun'], no_sound=options['no_sound'], gun_entry=options['gun_entry'],
        gun_case=options['gun_case'], saber_test_variants=bool(options.get('saber_test_variants')),
        forgiving_deflector=bool(options.get('forgiving_deflector')), menus_on_top=options['menus_on_top'], packs=packs,
        opaque_see_through=bool(options.get('opaque_see_through'))))
    with open(os.path.join(output, kit.MANIFEST_NAME), encoding='utf-8') as file:
        manifest = json.load(file)
    features, names, extras = describe_build(kit, options, packs)
    applied = pack_records(packs)
    input_digest = _folder_digest(build)
    record = {
        'format': FORMAT, 'tool': TOOL, 'kit_version': KIT_VERSION, 'kit_source_sha256': source_digest(),
        'platform': build.id, 'platform_status': build.doc.get('status'), 'game_version': build.doc['game']['version'],
        'input_sha256': input_digest, 'files': manifest['files'],
        'options': _recorded_options(options),
        'base': {'kit_version': KIT_VERSION, 'features': list(BASE_FEATURES) + base_extra(options)},
        'packs': applied,
        'build_key': build_key(input_digest, options, applied),
        'features': features, 'names': names, 'also': extras, 'gun_layout': gun_layout(_recorded_options(options)),
    }
    record.update(_standins(kit, packs, options))
    write_atomic(sidecar_path(output), json.dumps(record, indent=1) + '\n')
    return dict(record, output=output, sidecar=sidecar_path(output))


def verify_folder(args, build, originals=None):
    original, output, work = (os.path.abspath(path) for path in (args.original, args.out, args.work))
    for path in (original, output):
        if not os.path.isdir(path):
            raise Refusal('no_file', f'{path} is not a folder.')
    record = read_sidecar(output)
    if record is None or record.get('platform') != build.id:
        raise Refusal('no_description', f'{sidecar_path(output)} is missing or is of another build: verify checks a folder '
                      'that "build" wrote, together with the JSON beside it.')
    progress('Reading the asset packs')
    recorded = record.get('packs')
    packs = load_packs(args.packs)
    have = [(pack.id, pack.version, pack.sha256) for pack in packs]
    if have != [(pack.get('id'), pack.get('version'), pack.get('sha256')) for pack in recorded]:
        raise Refusal('packs_mismatch', 'This folder was built with other asset packs than the ones given.', packs=recorded)
    own = {(entry['id'], entry['version'], entry['sha256']) for entry in builtin_packs()}
    kit = load_kit()
    os.makedirs(work, exist_ok=True)
    with open(os.path.join(output, kit.MANIFEST_NAME), encoding='utf-8') as file:
        if json.load(file)['files'] != record.get('files'):
            raise Refusal('hash_mismatch', 'The manifest in the folder is not the one recorded when it was built. Build it again.')
    options = _verify_options(args, record)
    kit.cmd_verify(argparse.Namespace(obb=original, out=output, work=work, compare_mesh=None, packs=packs, originals=originals,
                                      deep=own <= set(have), menus_on_top=bool(options.get('menus_on_top')),
                                      opaque_see_through=bool(options.get('opaque_see_through'))))
    return {'verified': True, 'platform': build.id, 'platform_status': build.doc.get('status'), 'files': record['files'],
            'kit_version': record.get('kit_version'), 'features': record.get('features', []), 'packs': pack_records(packs),
            **_standins(kit, packs, options)}


def _verify_options(args, record):
    """The options a build was made with, from the JSON beside it. --opaque-see-through given to verify must agree
    with that record: a build made without it is refused rather than checked against the wrong expectation."""
    options = record.get('options') or {}
    if getattr(args, 'opaque_see_through', False) and not options.get('opaque_see_through'):
        raise Refusal('options_mismatch', 'This build was made without --opaque-see-through (its see-through materials are '
                      'see-through, as the JSON beside it records). Verify it without the option.')
    return options


# ---------------------------------------------------------------- a game folder patched in place (PC builds)

GAME_EXE = 'Pistol Whip.exe'


def load_loose():
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    from platforms import loose
    return loose


def game_running():
    """True when the game is running, False when it is not, None when this computer cannot tell (only Windows can:
    the task list). The caller (the app) checks this itself before it calls patch or restore; the kit checks again."""
    if os.name != 'nt':
        return None
    import subprocess
    try:
        out = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {GAME_EXE}', '/FO', 'CSV', '/NH'], capture_output=True,
                             timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    # Bytes, decoded leniently: on a Windows that is not in English the task list answers in the console's own code
    # page ("...ausgeführt" on a German one), which is not UTF-8, and a strict decode lost the whole answer.
    return GAME_EXE.lower() in (out or b'').decode('utf-8', 'replace').lower()


def _refuse_running():
    if game_running():
        raise Refusal('game_running', f'Pistol Whip is running. Close it, then try again. Nothing was changed.')


def _loose_refusal(error):
    return Refusal(error.code, str(error))


def _originals(build):
    return {rel: info['sha256'] for rel, info in build.container('files').items()}


def _known_patched(build):
    """{relative path: sha256 of every Gunkata build of this game folder that known_builds.json lists}"""
    out = {}
    for entry in known_builds().get('folder_builds', []):
        if entry.get('platform') == build.id:
            for rel, digest in entry['files'].items():
                out.setdefault(rel, set()).add(digest)
    return out


def _known_folder_build(build, files):
    """the known_builds.json entry whose files are exactly these (the replaced ones; every other file original)"""
    originals = _originals(build)
    for entry in known_builds().get('folder_builds', []):
        if entry.get('platform') != build.id:
            continue
        if all(files.get(rel) == entry['files'].get(rel, originals[rel]) for rel in originals) and set(entry['files']) <= set(originals):
            return entry
    return None


def folder_status(game_dir, build):
    """What a game folder holds now: original, a Gunkata build (which one) or unknown, and the state of the backup."""
    loose = load_loose()
    game_dir = os.path.abspath(game_dir)
    originals = _originals(build)
    progress('Hashing the game files')
    try:
        now = loose.status(game_dir, originals)
    except loose.LooseError as error:
        raise _loose_refusal(error) from error
    backup = {'folder': loose.backup_dir(game_dir), 'present': now['backup'], 'intact': None, 'files': []}
    if now['backup']:
        try:
            manifest = loose.read_backup(game_dir)
            backup.update(intact=True, files=sorted(manifest['files']))
        except loose.LooseError:
            backup['intact'] = False
    answer = {'platform': build.id, 'platform_status': build.doc.get('status'), 'experimental': bool(build.doc.get('experimental')),
              'game_dir': game_dir, 'game_version': build.doc['game']['version'], 'state': now['state'], 'files': now['files'],
              'originals': originals, 'backup': backup, 'game_running': game_running(), 'kit': KIT_VERSION}
    record = now['installed'] if now['state'] == 'patched' else None
    known = _known_folder_build(build, now['files']) if now['state'] == 'unknown' else None
    if known and backup['intact'] and set(known['files']) <= set(backup['files']):
        answer['state'], record = 'patched', dict(known, source='known_builds')
    elif known:                                      # a known build copied in by hand, without the kit's backup
        answer['looks_like'] = known.get('label')
    if answer['state'] == 'patched':
        layout = record.get('gun_layout') or gun_layout(record.get('options'))
        answer.update(kit_version=record.get('kit_version'), build_key=record.get('build_key'), packs=record.get('packs', []),
                      features=record.get('features', []), names=record.get('names', {}), options=record.get('options', {}),
                      gun_layout=layout, older=is_older(record.get('kit_version'), layout), replaced=sorted(record.get('files', {})),
                      source=record.get('source', 'installed.json'),
                      label=f"Gunkata build {(record.get('build_key') or '?')[:12]} (kit {record.get('kit_version', '?')})")
        answer['can_restore'] = bool(backup['intact'])
    elif answer['state'] == 'original':
        answer.update(label=f"Original game files ({build.id})", can_restore=False)
    else:
        answer.update(label='Not files this kit knows: neither the originals nor a Gunkata build with an intact backup',
                      can_restore=bool(backup['intact']))
    return answer


def _release_game_files(game_dir):
    """Close every file object of this process that reads from the game folder. The build and its check read the
    originals through UnityPy, which keeps each file open to read it lazily; Windows will not replace a file that is
    open, so they are closed before anything is installed. -> how many were open."""
    import gc, io
    gc.collect()
    root = os.path.normcase(os.path.abspath(game_dir)) + os.sep
    closed = 0
    for obj in gc.get_objects():
        try:
            if isinstance(obj, io.IOBase) and not obj.closed and os.path.normcase(os.path.abspath(str(getattr(obj, 'name', '')))).startswith(root):
                obj.close(); closed += 1
        except Exception:                            # noqa: BLE001 - an object that cannot say what it is, is not ours
            continue
    return closed


def cmd_patch(args):
    """Build the patch for the game folder itself, verify it, save the originals beside the folder and replace the files."""
    build = platform_build()
    if build.container('type') != 'loose-files':
        raise Refusal('bad_platform', f'{build.id} is not a game folder: build a patched copy with "build" instead.')
    loose = load_loose()
    try:
        loose.require_enabled(build)
    except loose.LooseError as error:
        raise _loose_refusal(error) from error
    game_dir, work = os.path.abspath(args.game_dir), os.path.abspath(args.work)
    g, w = os.path.realpath(game_dir), os.path.realpath(work)
    if w == g or w.startswith(g + os.sep) or g.startswith(w + os.sep):
        raise Refusal('bad_work', 'The work folder must be outside the game folder, and must not hold it. Nothing was changed.')
    _refuse_running()
    progress('Reading the asset packs')
    load_packs(args.packs)                           # a bad pack stops here, before anything is hashed or written
    now = folder_status(game_dir, build)
    if now['state'] not in ('original', 'patched'):
        raise Refusal('not_original', f"{now['label']}. Let Steam verify the game files (Properties, Installed Files, \"Verify "
                      'integrity of game files\"), then try again. Nothing was changed.', state=now['state'])
    if now['backup']['present'] and not now['backup']['intact']:
        raise Refusal('backup_damaged', f"The backup in {now['backup']['folder']} is damaged. It was not touched, and nothing was changed.")
    originals = None
    if now['state'] == 'patched':
        if not now['backup']['intact'] or not set(now['replaced']) <= set(now['backup']['files']):
            raise Refusal('no_backup', 'The game holds a Gunkata build but its originals are not all in the backup. Let Steam verify '
                          'the game files, then try again. Nothing was changed.')
        originals = os.path.join(now['backup']['folder'], loose.FILES)
    os.makedirs(work, exist_ok=True)
    staged = os.path.join(work, 'gunkata-staged')
    if os.path.isdir(staged):                        # the kit's own staging folder of an earlier run
        shutil.rmtree(staged)
    progress('Building the patched files')
    built = build_folder(argparse.Namespace(original=game_dir, out=staged, work=os.path.join(work, 'build'), packs=args.packs,
                                            legacy_pistol_swap=args.legacy_pistol_swap,
                                            opaque_see_through=bool(getattr(args, 'opaque_see_through', False)),
                                            gun_entry=False, gun_case=False), build, originals)
    progress('Verifying the patched files')
    verify_folder(argparse.Namespace(original=game_dir, out=staged, work=os.path.join(work, 'build'), packs=args.packs), build, originals)
    replacements = {rel: os.path.join(staged, *rel.split('/')) for rel in built['files']}
    if originals:                                    # a file the installed build replaced and this one does not: its original
        for rel in now['replaced']:
            replacements.setdefault(rel, os.path.join(originals, *rel.split('/')))
    _refuse_running()
    _release_game_files(game_dir)
    progress('Saving the originals beside the game folder and replacing the files')
    record = {key: built[key] for key in ('kit_version', 'kit_source_sha256', 'platform', 'game_version', 'input_sha256', 'options',
                                          'packs', 'build_key', 'features', 'names', 'gun_layout')}
    record.update({key: built[key] for key in ('see_through_opaque',) if key in built})
    try:
        installed = loose.install(build, game_dir, replacements, record=record, known_patched=_known_patched(build))
    except loose.LooseError as error:
        raise _loose_refusal(error) from error
    after = folder_status(game_dir, build)
    if after['state'] != 'patched' or after.get('build_key') != built['build_key']:
        raise Refusal('hash_mismatch', 'The game folder does not hold the build that was installed. Restore the originals.', status=after)
    shutil.rmtree(staged, ignore_errors=True)
    return dict(after, installed=installed['files'], previous=now['state'], **{key: built[key] for key in ('see_through_opaque',) if key in built})


def cmd_restore(args):
    """Put the saved originals back and check them against the build description."""
    build = platform_build()
    if build.container('type') != 'loose-files':
        raise Refusal('bad_platform', f'{build.id} is not a game folder: on Quest, copy the saved original back.')
    loose = load_loose()
    try:
        loose.require_enabled(build)
    except loose.LooseError as error:
        raise _loose_refusal(error) from error
    game_dir = os.path.abspath(args.game_dir)
    _refuse_running()
    progress('Putting the originals back')
    try:
        restored = loose.restore(build, game_dir)
    except loose.LooseError as error:
        raise _loose_refusal(error) from error
    after = folder_status(game_dir, build)
    wrong = sorted(rel for rel in restored['restored'] if after['files'].get(rel) != after['originals'].get(rel))
    if wrong:
        raise Refusal('hash_mismatch', 'Restored, but these files are not the originals: ' + ', '.join(wrong) + '.', status=after)
    return dict(after, restored=restored['restored'])


def cmd_build(args):
    build = platform_build()
    if build.container('type') == 'loose-files':
        return build_folder(args, build)
    original, output, work = (os.path.abspath(path) for path in (args.original, args.out, args.work))
    if not os.path.isfile(original):
        raise Refusal('no_file', f'{original} does not exist.')
    if os.path.realpath(original) == os.path.realpath(output):
        raise Refusal('same_file', 'The output must not be the original game file.')
    progress('Checking that this is the original game file')
    input_digest = sha256_file(original)
    found = classify(original, input_digest)
    if found['kind'] != 'original' or found['game_version'] != GAME_VERSION:
        raise Refusal('not_original', f"This is not the original Pistol Whip {GAME_VERSION} game file "
                      f"(sha256 {input_digest}: {found['label']}). The kit only patches that exact file. "
                      'Nothing was written.')
    progress('Reading the asset packs')
    packs = load_packs(args.packs)                  # before anything is written: a bad pack stops here
    kit = load_kit()
    options = _options(args)
    os.makedirs(work, exist_ok=True)
    os.makedirs(os.path.dirname(output), exist_ok=True)
    for folder in {work, os.path.dirname(output)}:
        free = shutil.disk_usage(folder).free
        if free < NEEDED_BYTES:
            raise Refusal('no_space', f'Building needs about {NEEDED_BYTES / 1e9:.0f} GB free in {folder}; '
                          f'there are {free / 1e9:.1f} GB. Nothing was written.')
    partial = output + '.part'
    for stale in (partial, sidecar_path(output)):
        if os.path.exists(stale):
            os.remove(stale)
    kit.cmd_build(argparse.Namespace(
        obb=original, out=partial, work=work, force=False,
        meshpatch=os.path.join(KIT, 'pw_meshpatch.py'), boltgun=os.path.join(KIT, 'boltgun.obj'),
        no_boltgun=options['no_boltgun'], no_sound=options['no_sound'], gun_entry=options['gun_entry'],
        gun_case=options['gun_case'], saber_test_variants=bool(options.get('saber_test_variants')),
        forgiving_deflector=bool(options.get('forgiving_deflector')), menus_on_top=options['menus_on_top'], packs=packs,
        opaque_see_through=bool(options.get('opaque_see_through'))))
    progress('Hashing the patched file')
    output_digest = sha256_file(partial)
    features, names, extras = describe_build(kit, options, packs)
    applied = pack_records(packs)
    record = {
        'format': FORMAT, 'tool': TOOL, 'kit_version': KIT_VERSION, 'kit_source_sha256': source_digest(),
        'game_version': GAME_VERSION,
        'input_sha256': input_digest, 'input_bytes': os.path.getsize(original),
        'output_sha256': output_digest, 'output_bytes': os.path.getsize(partial),
        'options': _recorded_options(options),
        'base': {'kit_version': KIT_VERSION, 'features': list(BASE_FEATURES) + base_extra(options)},
        'packs': applied,
        'build_key': build_key(input_digest, options, applied),
        'features': features, 'names': names, 'also': extras, 'gun_layout': gun_layout(_recorded_options(options)),
    }
    record.update(_standins(kit, packs, options))
    os.replace(partial, output)
    write_atomic(sidecar_path(output), json.dumps(record, indent=1) + '\n')
    return dict(record, output=output, sidecar=sidecar_path(output))


def cmd_verify(args):
    build = platform_build()
    if build.container('type') == 'loose-files':
        return verify_folder(args, build)
    original, output, work = (os.path.abspath(path) for path in (args.original, args.out, args.work))
    for path in (original, output):
        if not os.path.isfile(path):
            raise Refusal('no_file', f'{path} does not exist.')
    record = read_sidecar(output)
    if record is None:
        raise Refusal('no_description', f'{sidecar_path(output)} is missing: verify checks a file that '
                      '"build" wrote, together with the JSON beside it.')
    progress('Hashing both files')
    input_digest, output_digest = sha256_file(original), sha256_file(output)
    if record.get('input_sha256') != input_digest or record.get('output_sha256') != output_digest:
        raise Refusal('hash_mismatch', 'The files do not match the hashes recorded when the patched file was '
                      'built. Build it again.')
    progress('Reading the asset packs')
    recorded = record.get('packs')                  # a JSON written before packs (kit 0.7) has none: the default applies
    packs = load_packs(args.packs)
    have = [(pack.id, pack.version, pack.sha256) for pack in packs]
    if recorded is not None and have != [(pack.get('id'), pack.get('version'), pack.get('sha256')) for pack in recorded]:
        raise Refusal('packs_mismatch', 'This file was built with other asset packs than the ones given. It needs: '
                      + (', '.join(f"{pack.get('id')} {pack.get('version')}" for pack in recorded) or 'none')
                      + '. Name exactly those with --packs.', packs=recorded)
    own = {(entry['id'], entry['version'], entry['sha256']) for entry in builtin_packs()}
    kit = load_kit()
    os.makedirs(work, exist_ok=True)
    options = _verify_options(args, record)
    kit.cmd_verify(argparse.Namespace(obb=original, out=output, work=work, compare_mesh=None, packs=packs,
                                      deep=own <= set(have), menus_on_top=bool(options.get('menus_on_top')),
                                      opaque_see_through=bool(options.get('opaque_see_through'))))
    return {'verified': True, 'input_sha256': input_digest, 'output_sha256': output_digest,
            'kit_version': record.get('kit_version'), 'features': record.get('features', []),
            'packs': pack_records(packs), **_standins(kit, packs, options)}


def cmd_packs(args):
    """``packs validate | list | key | bases``: everything about asset packs that needs no game file."""
    if args.action == 'validate':
        reader = load_pack_reader()
        own = {entry['sha256'] for entry in builtin_packs()}
        out = []
        for path in args.pack:
            progress(f'Checking {path}')
            try:
                out.append(dict(reader.load(os.path.abspath(path), kit_version=KIT_VERSION, game_version=GAME_VERSION,
                                            builtin_hashes=own).summary(), path=os.path.abspath(path)))
            except reader.PackError as error:
                raise Refusal('bad_pack', f'{path} is not a pack this kit can use: {error}.',
                              pack=os.path.abspath(path), pack_error=error.code) from error
        return {'packs': out, 'pack_format': reader.FORMAT, 'kit_version': KIT_VERSION}
    if args.action == 'list':
        path = args.file if args.file.endswith('.json') else sidecar_path(args.file)
        try:
            with open(path, encoding='utf-8') as file:
                record = json.load(file)
        except (OSError, ValueError) as error:
            raise Refusal('no_description', f'{path} cannot be read as the JSON beside a build ({error}).') from error
        if not isinstance(record, dict) or record.get('tool') not in TOOLS or not isinstance(record.get('output_sha256'), str):
            raise Refusal('no_description', f'{path} is not the JSON this kit writes beside a build.')
        packs = record.get('packs')
        if packs is None:                           # written by a kit before packs: the two sets were part of the kit
            packs = [dict(entry, name=entry['folder'].capitalize()) for entry in builtin_packs()] \
                if 'enemySet:Marines' in record.get('features', []) else []
        answer = {'output_sha256': record['output_sha256'], 'game_version': record.get('game_version'),
                  'base': record.get('base') or {'kit_version': record.get('kit_version'), 'features': list(BASE_FEATURES)},
                  'packs': packs, 'options': record.get('options', {}), 'features': record.get('features', []),
                  'names': record.get('names', {}), 'build_key': record.get('build_key'),
                  'kit_version': record.get('kit_version'), 'gun_layout': gun_layout(record.get('options'))}
        answer['older'] = is_older(answer['kit_version'], answer['gun_layout'])
        if args.sha256:
            answer['matches'] = args.sha256.lower() == record['output_sha256']
        return answer
    if args.action == 'key':
        packs = pack_records(load_packs(args.packs))
        original = [entry['sha256'] for entry in known_builds()['files'] if entry['kind'] == 'original'][0]
        options = _recorded_options(_options(args))
        return {'build_key': build_key(original, options, packs), 'packs': packs, 'options': options,
                'kit_source_sha256': source_digest(), 'input_sha256': original}
    load_pack_reader()
    kit = load_kit()
    return dict(kit.import_packs().public_bases(), pack_format=1)


def cmd_guns(args):
    """The kit's gun list: what every build since 0.9.0 puts into the gun case. Needs no game file."""
    kit = load_kit()
    guns = kit.import_gun().GUNS
    return {'guns': [{'name': gun['name'], 'key': gun['key'], 'title': gun['title'], 'mesh': gun['obj'], 'muzzle': gun['muzzle'],
                      'icon': gun['icon'], 'base': gun.get('base', 'pistol'), 'sound_state': gun['sound']['state'],
                      'sound': gun['sound'].get('synth') or ('own melee set' if gun['sound'].get('melee') else 'stock')} for gun in guns],
            'builds': {'default': [gun['name'] for gun in guns], '--legacy-pistol-swap': []},
            'gun_layout': CURRENT_GUN_LAYOUT,
            'note': 'The default build leaves the default pistol stock and adds these guns to the end of the pistols in the gun '
                    'case. Desktop-verified, not played. --legacy-pistol-swap puts the boltgun on the default pistol instead.'}


def cmd_platforms(args):
    """Every build of the game the kit has a description for, and whether it is supported. Needs no game file."""
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    import platforms
    builds = []
    for build_id in platforms.available():
        doc = platforms.load(build_id).doc
        note = {'supported': 'built, verified and played', 'desktop-verified': 'builds and verifies on a desktop into an output folder; not played, so not installed'}
        if doc.get('experimental') and doc.get('status') == 'supported':
            note['supported'] = 'supported (experimental): a game folder can be patched in place (status, patch, restore)'
        builds.append({'id': build_id, 'status': doc.get('status'), 'experimental': bool(doc.get('experimental')), 'platform': doc.get('platform'),
                       'game_version': (doc.get('game') or {}).get('version'),
                       'container': (doc.get('container') or {}).get('type'),
                       'objects': len(doc.get('objects') or {}), 'means': note.get(doc.get('status'), 'not usable')})
    return {'default': platforms.DEFAULT, 'builds': builds}


def load_sequence_reader():
    """gunkata/sequences.py, loaded from its path: beside the kit when frozen, in the repository otherwise.

    Loaded as one file, so the level package itself is not imported. It needs UnityPy only.
    """
    import importlib.util
    path = os.path.join(RESOURCES, 'sequences.py') if FROZEN \
        else os.path.join(os.path.dirname(HERE), 'gunkata', 'sequences.py')
    if not os.path.isfile(path):
        raise Refusal('missing_dependency', 'The sequence reader (gunkata/sequences.py) is missing.')
    spec = importlib.util.spec_from_file_location('gunkata_sequence_reader', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sequences_folder(args, build):
    """``sequences`` for a game installed as a folder (Steam): ORIGINAL is the game folder, original or patched by this
    kit (its sequence database is in none of the files the kit replaces). The same reader as for the Quest file, with
    the script ids of this build's description, over the serialized files it names. The folder is only read."""
    import struct
    game_dir, output = os.path.abspath(args.original), os.path.abspath(args.out)
    if not os.path.isdir(game_dir):
        raise Refusal('no_folder', f'{game_dir} is not a folder. For {build.id} the game is its folder.')
    now = folder_status(game_dir, build)
    # A known Gunkata build copied in by hand has no kit backup (`looks_like`): its sequence database is untouched all
    # the same, as it is in none of the files a build replaces, so it reads like the original.
    if now['state'] not in ('original', 'patched') and not (now['state'] == 'unknown' and now.get('looks_like')):
        raise Refusal('not_original', f"{now['label']}, so its enemy sequences are not read. Let Steam verify the game files "
                      '(Properties, Installed Files, "Verify integrity of game files"), then try again. Nothing was written.', state=now['state'])
    reader = load_sequence_reader()
    doc = build.doc
    described = doc.get('sequences') or {}
    if not described.get('scripts'):
        raise Refusal('disabled', f'The description of {build.id} does not say where its enemy sequences are. Nothing was written.')
    reader.SCRIPTS = {script_id: name for name, script_id in described['scripts'].items()}
    reader.SCRIPT_FILE = doc['files'][described['scripts_file']].lower()
    data_dir = os.path.join(game_dir, doc['container']['data_folder'])
    names = sorted(set(doc['container']['data']['files']) | {doc['files'][described['scripts_file']]})
    try:
        import UnityPy
    except ImportError as error:
        raise Refusal('missing_dependency', 'Reading the game files needs UnityPy (modkit/requirements.txt). Nothing was written.') from error

    class FolderData(reader._GameData):
        """The serialized files of a game folder, by lower-case name, as `_GameData` keeps those of a bundle."""
        def __init__(self, paths):
            self.files = {}
            for file in UnityPy.load(*paths).files.values():
                if hasattr(file, 'objects') and hasattr(file, 'externals'):
                    self.files.setdefault(file.name.replace('\\', '/').rsplit('/', 1)[-1].lower(), file)

    progress('Reading the enemy sequences from your game files')
    missing = [name for name in names if not os.path.isfile(os.path.join(data_dir, name))]
    if missing:
        raise Refusal('not_original', f"The game folder has no {', '.join(missing)}. Let Steam verify the game files. Nothing was written.")
    try:
        sequences = reader._read(FolderData([os.path.join(data_dir, name) for name in names]))
    except (reader.ExtractionError, struct.error, KeyError, IndexError, UnicodeDecodeError) as error:
        raise Refusal('not_original', f'The game files do not have the layout of {build.id}: {error}. Nothing was written.') from error
    digest = _folder_digest(build)
    os.makedirs(os.path.dirname(output), exist_ok=True)
    contents = {'version': reader.FORMAT, 'source': {'data_sha256': digest, 'game_version': doc['game']['version'],
                                                     'read_from': 'patched' if now.get('looks_like') else now['state'],
                                                     'platform': build.id},
                'sequences': sequences}
    write_atomic(output, json.dumps(contents, ensure_ascii=False, separators=(',', ':')))
    return {'output': output, 'count': len(sequences), 'data_sha256': digest, 'game_version': doc['game']['version'],
            'read_from': 'patched' if now.get('looks_like') else now['state'], 'platform': build.id, 'names': [sequence['name'] for sequence in sequences]}


def cmd_sequences(args):
    build = platform_build()
    if build.container('type') == 'loose-files':
        return sequences_folder(args, build)
    original, output = os.path.abspath(args.original), os.path.abspath(args.out)
    if not os.path.isfile(original):
        raise Refusal('no_file', f'{original} does not exist.')
    reader = load_sequence_reader()
    progress('Reading the enemy sequences from your game file')
    try:
        sequences, digest, kind = reader.extract_from(original, accept=tuple(args.known_sha256 or ()))
    except reader.ExtractionError as error:
        if 'UnityPy' in str(error):
            raise Refusal('missing_dependency', 'Reading the game file needs UnityPy (modkit/requirements.txt). '
                          'Nothing was written.') from error
        if 'not the game data' in str(error) or 'not the Pistol Whip game file' in str(error):
            raise Refusal('not_original', f'This is neither the original Pistol Whip {GAME_VERSION} game file nor a '
                          'file Gunkata patched from it, so its enemy sequences cannot be read. Use the game file '
                          'from your headset. Nothing was written.') from error
        raise Refusal('not_original', f'{error} Nothing was written.') from error
    os.makedirs(os.path.dirname(output), exist_ok=True)
    contents = {'version': reader.FORMAT, 'source': {'data_sha256': digest, 'game_version': GAME_VERSION,
                                                     'read_from': kind},
                'sequences': sequences}
    write_atomic(output, json.dumps(contents, ensure_ascii=False, separators=(',', ':')))
    return {'output': output, 'count': len(sequences), 'data_sha256': digest, 'game_version': GAME_VERSION,
            'read_from': kind, 'names': [sequence['name'] for sequence in sequences]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--platform', metavar='BUILD', help='The build of the game to work on (see "platforms"). Default: the '
                        'Quest build. For a PC build, ORIGINAL is the game folder (only read) and OUT a new folder for the files that change.')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('version', help='Say which kit this is.')
    p = commands.add_parser('status', help='Name a game file from its hash (with --platform of a PC build: a game folder).')
    p.add_argument('file')
    p = commands.add_parser('build', help='Write a patched copy of the original game file.')
    p.add_argument('original')
    p.add_argument('out')
    p.add_argument('--work', required=True, help='Folder for intermediate files (about 3 GB while it runs).')
    legacy_help = ('Build what kits before 0.9.0 built by default: the boltgun mesh and the bolter shot on the default pistol, '
                   'no gun added to the case. Reproduces those builds byte for byte.')
    p.add_argument('--legacy-pistol-swap', action='store_true', help=legacy_help)
    menus_help = ('EXPERIMENTAL, not played in a headset: draw the death and pause menus in front of level scenery (menus_on_top, '
                  'kit/pw_menus.py). Off by default; Quest 1.6.0.2 only.')
    p.add_argument('--menus-on-top', action='store_true', help=menus_help)
    saber_help = ('HEADSET TEST AID, not a release: add, after the kit\'s guns, the three Laser Swords played in a headset on '
                  '2026-12-02, to compare with the Laser Sword (blue: pivot mid-blade and muzzle points at the tip together): '
                  '"Laser Sword (pivot fwd)" (red: the Gun\'s pivot transform mid-blade, nothing seen moves; it killed with the '
                  'blade), "Laser Sword (muzzle mid)" (green: the muzzle points mid-blade) and "Laser Sword (muzzle tip)" '
                  '(yellow: at the tip).')
    p.add_argument('--saber-test-variants', action='store_true', help=saber_help)
    deflector_help = ('Opt-in, global: a larger catch sphere for the Deflector modifier and a slower swing to deflect, for every '
                      'weapon while the modifier is on (Quest 1.6.0.2 only). Not played in a headset.')
    p.add_argument('--forgiving-deflector', action='store_true', help=deflector_help)
    opaque_help = ('Fallback, off by default: build the see-through prop materials of packs (glass, additive) as opaque '
                   'stand-ins of the same names (flat, unlit, in their colour) instead of see-through clones. Recorded in the '
                   'JSON beside the build; verify takes it from there.')
    p.add_argument('--opaque-see-through', action='store_true', help=opaque_help)
    p.add_argument('--gun-entry', action='store_true', help='Accepted for 0.8 callers: the default (the gun case).')
    p.add_argument('--gun-case', action='store_true', help='Accepted for 0.8 callers: the default (the gun case).')
    packs_help = ('Asset packs to apply: folders, zips, "builtin" or "builtin:NAME". Default: every built-in pack. '
                  '--packs with nothing after it: none.')
    p.add_argument('--packs', nargs='*', default=None, metavar='PACK', help=packs_help)
    p = commands.add_parser('verify', help="Reload a patched file and run the kit's own checks on it.")
    p.add_argument('original')
    p.add_argument('out')
    p.add_argument('--work', required=True)
    p.add_argument('--packs', nargs='*', default=None, metavar='PACK', help='The packs the file was built with. ' + packs_help)
    p.add_argument('--opaque-see-through', action='store_true', help='The build was made with --opaque-see-through. Optional: '
                   'verify reads it from the JSON beside the build, and refuses it when that JSON says otherwise.')
    p = commands.add_parser('packs', help='Check asset packs, or say which ones a build holds.')
    actions = p.add_subparsers(dest='action', required=True)
    q = actions.add_parser('validate', help='Read and check packs. Needs no game file.')
    q.add_argument('pack', nargs='+')
    q = actions.add_parser('list', help='The base version and the packs of a build, from the JSON beside it.')
    q.add_argument('file', help='The built game file, or the JSON beside it.')
    q.add_argument('--sha256', help='sha256 of a game file (the one on a headset, say): does the JSON describe it?')
    q = actions.add_parser('key', help='The build key a set of packs would give, without building.')
    q.add_argument('--packs', nargs='*', default=None, metavar='PACK', help=packs_help)
    q.add_argument('--legacy-pistol-swap', action='store_true', help=legacy_help)
    q.add_argument('--menus-on-top', action='store_true', help=menus_help)
    q.add_argument('--saber-test-variants', action='store_true', help=saber_help)
    q.add_argument('--forgiving-deflector', action='store_true', help=deflector_help)
    q.add_argument('--opaque-see-through', action='store_true', help=opaque_help)
    q.add_argument('--gun-entry', action='store_true')
    q.add_argument('--gun-case', action='store_true')
    actions.add_parser('bases', help='The allow-list a pack chooses from: slots, bases, bones, options.')
    commands.add_parser('platforms', help='The builds of the game the kit has a description for.')
    p = commands.add_parser('patch', help='PC builds (--platform): save the originals beside the game folder, then patch it in place.')
    p.add_argument('game_dir')
    p.add_argument('--work', required=True, help='Folder for the build (about 1 GB while it runs); not inside the game folder.')
    p.add_argument('--packs', nargs='*', default=None, metavar='PACK', help=packs_help)
    p.add_argument('--legacy-pistol-swap', action='store_true', help=legacy_help)
    p.add_argument('--opaque-see-through', action='store_true', help=opaque_help)
    p = commands.add_parser('restore', help='PC builds (--platform): put the saved originals back into the game folder.')
    p.add_argument('game_dir')
    commands.add_parser('guns', help="The kit's gun list: what --gun-case adds to the gun case.")
    p = commands.add_parser('sequences', help="Read the enemy sequences out of the player's own game file.")
    p.add_argument('original', help='The game file (.obb), original or patched by the kit, or a data.unity3d '
                                    'taken out of the original. For a PC build (--platform): the game folder.')
    p.add_argument('out', help='Where to write the sequence cache (JSON).')
    p.add_argument('--known-sha256', action='append', metavar='HASH',
                   help='sha256 of a game file the caller knows to be a build of the kit (may be repeated).')
    args = parser.parse_args(argv)
    global PLATFORM
    PLATFORM = args.platform
    lines = _Lines()
    sys.stdout = lines
    status = 0
    try:
        result = dict(globals()['cmd_' + args.command](args), event='result', ok=True)
    except Refusal as error:
        result, status = dict(error.extra, event='result', ok=False, code=error.code, message=str(error)), 2
    except AssertionError as error:
        # The kit asserts every structure it parses: a failed assertion means "not the file I was written for".
        import traceback
        traceback.print_exc()
        code = 'verify_failed' if args.command == 'verify' else 'kit_assertion'
        result, status = {'event': 'result', 'ok': False, 'code': code,
                          'message': f'The kit stopped at a check: {error}' if str(error) else 'The kit stopped at a check.'}, 1
    except Exception as error:                      # noqa: BLE001 - the caller needs one JSON line whatever happens
        import traceback
        traceback.print_exc()
        result, status = {'event': 'result', 'ok': False, 'code': 'failed',
                          'message': f'{type(error).__name__}: {error}'}, 1
    finally:
        lines.close()
        sys.stdout = _REAL_STDOUT
    emit(result)
    return status


if __name__ == '__main__':
    sys.exit(main())
