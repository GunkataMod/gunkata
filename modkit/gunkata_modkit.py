#!/usr/bin/env python3
"""The mod kit's command line: one narrow interface for people, for the app and for the frozen helper.

    gunkata_modkit.py version
    gunkata_modkit.py status  GAME.obb
    gunkata_modkit.py build   ORIGINAL.obb OUT.obb --work DIR [--gun-entry]
    gunkata_modkit.py verify  ORIGINAL.obb OUT.obb --work DIR
    gunkata_modkit.py sequences GAME.obb OUT.json [--known-sha256 HASH]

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

It never talks to a headset and never changes its input. The patching itself is in ``kit/``.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

FORMAT = 1
TOOL = 'gunkata-modkit'
KIT_VERSION = '0.7.0'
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
KIT_SOURCES = ('pw_modkit.py', 'pw_marine.py', 'pw_models.py', 'pw_fx.py', 'pw_gun.py', 'pw_meshpatch.py', 'boltgun.obj')
PINNED_MODELS = ('imperium.py', 'modelkit.py')
# Sidecars written before the project was renamed carry the old tool name; they are still believed.
TOOLS = (TOOL, 'whipfit-modkit')


class Refusal(Exception):
    """A problem the user can act on. ``code`` is stable for callers."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


_REAL_STDOUT = sys.stdout


def emit(record):
    _REAL_STDOUT.write(json.dumps(record, ensure_ascii=False) + '\n')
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


def load_kit():
    """Import the kit. Its modules and its pinned model code are all under kit/; nothing else of the repository is used."""
    if KIT not in sys.path:
        sys.path.insert(0, KIT)
    try:
        import pw_modkit
    except ImportError as error:
        raise Refusal('missing_dependency', f'The mod kit could not start: {error}. It needs Python 3.12 with '
                      'UnityPy and numpy (see modkit/requirements.txt).') from error
    return pw_modkit


# ---------------------------------------------------------------- what a build contains

def describe_build(kit, options):
    """Features (the strings a level's ``requires`` uses) and the names a level can write."""
    flat = [f'(DoNotEdit)LiveMat_Flat_{name}' for name, _ in kit.FLAT_COLOURS]
    paint = [f'(DoNotEdit)LiveMat_Paint_{name}' for name, _ in kit.PAINT_COLOURS]
    features = [f'obstacleSet:{kit.NEW_SET}', 'materials:Flat', 'materials:Paint']
    names = {'obstacle_sets': [kit.NEW_SET], 'materials': flat + paint, 'enemy_sets': [], 'guns': []}
    extras = []
    if not options.get('no_marines'):
        names['enemy_sets'] = ['Marines', 'Programs']
        features += ['enemySet:Marines', 'enemySet:Programs']
        if not options.get('no_fx'):
            extras.append('themed projectiles, muzzle flashes and deaths for the two enemy sets')
    if options.get('gun_entry'):
        names['guns'] = ['Boltgun']
        extras.append('Boltgun as its own gun-case entry with its own sound; the default pistol is unchanged')
    else:
        extras.append('boltgun mesh on the default pistol')
        if not options.get('no_sound'):
            extras.append('bolter shot on the default pistol sound set')
    return features, names, extras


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
            return answer
    record = read_sidecar(path)
    if record and record.get('output_sha256') == digest:
        answer.update(kind='patched', game_version=record.get('game_version'),
                      label=f"Mod kit {record.get('kit_version', '?')} built on this computer",
                      features=record.get('features', []), source='sidecar', kit_version=record.get('kit_version'),
                      names=record.get('names', {}))
    return answer


def cmd_version(args):
    known = known_builds()
    return {'tool': TOOL, 'kit_version': KIT_VERSION, 'game_version': GAME_VERSION, 'frozen': FROZEN,
            'source_sha256': source_digest(), 'python': sys.version.split()[0],
            'originals': [entry['sha256'] for entry in known['files'] if entry['kind'] == 'original']}


def cmd_status(args):
    if not os.path.isfile(args.file):
        raise Refusal('no_file', f'{args.file} does not exist.')
    progress('Hashing the file')
    return classify(args.file)


def _options(args):
    return {'gun_entry': bool(args.gun_entry), 'no_sound': False, 'no_marines': False, 'no_fx': False,
            'no_boltgun': False, 'no_enemy_colours': False}


def cmd_build(args):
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
        no_boltgun=options['no_boltgun'], no_sound=options['no_sound'], no_marines=options['no_marines'],
        no_enemy_colours=options['no_enemy_colours'], no_fx=options['no_fx'], gun_entry=options['gun_entry']))
    progress('Hashing the patched file')
    output_digest = sha256_file(partial)
    features, names, extras = describe_build(kit, options)
    record = {
        'format': FORMAT, 'tool': TOOL, 'kit_version': KIT_VERSION, 'kit_source_sha256': source_digest(),
        'game_version': GAME_VERSION,
        'input_sha256': input_digest, 'input_bytes': os.path.getsize(original),
        'output_sha256': output_digest, 'output_bytes': os.path.getsize(partial),
        'options': {'gun_entry': options['gun_entry']},
        'features': features, 'names': names, 'also': extras,
    }
    os.replace(partial, output)
    write_atomic(sidecar_path(output), json.dumps(record, indent=1) + '\n')
    return dict(record, output=output, sidecar=sidecar_path(output))


def cmd_verify(args):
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
    kit = load_kit()
    os.makedirs(work, exist_ok=True)
    kit.cmd_verify(argparse.Namespace(obb=original, out=output, work=work, compare_mesh=None))
    return {'verified': True, 'input_sha256': input_digest, 'output_sha256': output_digest,
            'kit_version': record.get('kit_version'), 'features': record.get('features', [])}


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


def cmd_sequences(args):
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
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('version', help='Say which kit this is.')
    p = commands.add_parser('status', help='Name a game file from its hash.')
    p.add_argument('file')
    p = commands.add_parser('build', help='Write a patched copy of the original game file.')
    p.add_argument('original')
    p.add_argument('out')
    p.add_argument('--work', required=True, help='Folder for intermediate files (about 3 GB while it runs).')
    p.add_argument('--gun-entry', action='store_true',
                   help='Add the Boltgun as its own gun instead of replacing the default pistol. Not yet played.')
    p = commands.add_parser('verify', help="Reload a patched file and run the kit's own checks on it.")
    p.add_argument('original')
    p.add_argument('out')
    p.add_argument('--work', required=True)
    p = commands.add_parser('sequences', help="Read the enemy sequences out of the player's own game file.")
    p.add_argument('original', help='The game file (.obb), original or patched by the kit, or a data.unity3d '
                                    'taken out of the original.')
    p.add_argument('out', help='Where to write the sequence cache (JSON).')
    p.add_argument('--known-sha256', action='append', metavar='HASH',
                   help='sha256 of a game file the caller knows to be a build of the kit (may be repeated).')
    args = parser.parse_args(argv)
    lines = _Lines()
    sys.stdout = lines
    status = 0
    try:
        result = dict(globals()['cmd_' + args.command](args), event='result', ok=True)
    except Refusal as error:
        result, status = {'event': 'result', 'ok': False, 'code': error.code, 'message': str(error)}, 2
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
