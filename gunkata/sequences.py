"""The game's enemy sequences, read from the player's own copy of the game.

A level names an enemy sequence for every target ("__DefaultEnemySequence", "BeatSpawn_Stationary", ...)
and carries a sequence dictionary file. The definitions are the game's data, so they are not in this
repository. `python3 -m gunkata setup --game-file PATH` reads them out of the player's game file once
and keeps them in a local, git-ignored cache; every build reads that cache.

The layouts parsed here hold for Pistol Whip 1.6.0.2 (Quest). Every structure is checked while it is
read, and any other game file is refused unless `force` is given.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import zipfile

GAME_VERSION = '1.6.0.2'
OBB_NAME = 'main.2105.com.cloudheadgames.pistolwhip.obb'
OBB_ON_HEADSET = f'/sdcard/Android/obb/com.cloudheadgames.pistolwhip/{OBB_NAME}'
DATA_NAME = 'assets/bin/Data/data.unity3d'
DATA_SHA256 = 'cd7e73c5c5b589901db9df601db424b25e8d2ccf4211ba17ed4152efed549f07'   # data.unity3d of 1.6.0.2
FORMAT = '0.4'
CACHE_ENV = 'GUNKATA_SEQUENCES'
DEFAULT_CACHE = Path(__file__).resolve().parent.parent / 'local-data' / 'sequences.json'

# Names of the game's ActorAction enum, in order (the game data stores the number).
ACTOR_ACTIONS = (
    'Wait', 'Move', 'AimStart', 'AimStop', 'Fire', 'AimAndFire', 'Crouch', 'Stand', 'Slide', 'Roll', 'Vault',
    'StandingCoverIdle', 'MeleeKick', 'PopOut', 'HideStanding', 'StopFiring', 'Guard', 'Dance_01', 'Dance_02',
    'Fly', 'AirshipPilot', 'Crawl', 'Land', 'Roadie', 'StrafeFire', 'Shield', 'ShieldRun', 'FacePlayerStart',
    'FacePlayerStop', 'AimWithoutFacingStart', 'Despawn', 'JetpackIdle', 'Dance_03', 'PlayAnimClip', 'MoveCurved',
    'GuardInvulnerable')
FACINGS = ('Forward', 'Player', 'Custom')
# Script ids (in globalgamemanagers.assets) of the classes read here. Identification, not content.
SCRIPT_FILE = 'globalgamemanagers.assets'
SCRIPTS = {
    4252: 'SequenceDatabase', 2663: 'EnemySequence',
    4074: 'EnemyActionAimAndFire', 5396: 'EnemyActionAimStart', 208: 'EnemyActionAimStop',
    2326: 'EnemyActionAimWithoutFacing', 3898: 'EnemyActionDespawn', 3103: 'EnemyActionFacePlayerStart',
    4133: 'EnemyActionFire', 2909: 'EnemyActionGuardInvulnerable', 457: 'EnemyActionInstant',
    5180: 'EnemyActionMove', 3555: 'EnemyActionMoveCurve', 5401: 'EnemyActionPlayAnimationClip',
    2635: 'EnemyActionRootMotion', 3982: 'EnemyActionStopFiring', 1607: 'EnemyActionStrafe',
    2335: 'EnemyActionWait',
}
_U = struct.unpack_from


class SequencesMissing(RuntimeError):
    """The local sequence cache has not been made yet."""


class ExtractionError(RuntimeError):
    """The game file is not one this code can read."""


def cache_path():
    """Where the extracted sequences live: $GUNKATA_SEQUENCES, or local-data/sequences.json in the repository."""
    override = os.environ.get(CACHE_ENV)
    return Path(override).expanduser() if override else DEFAULT_CACHE


def load():
    """The cached sequence definitions, as the list a `.pw_seq` file holds."""
    path = cache_path()
    if not path.is_file():
        raise SequencesMissing(
            f"The game's enemy sequences have not been extracted yet (looked for {path}).\n"
            f"They are read from your own copy of Pistol Whip {GAME_VERSION} and are not part of Gunkata.\n"
            f"You need the game file {OBB_NAME} (1.6 GB), not the headset.\n"
            f"1. Make the environment that can read it (UnityPy, on Python 3.12; the mod kit uses the same one):\n"
            f"     python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt\n"
            f"2a. If the file is already on this computer, read it where it is. It is not copied or changed,\n"
            f"    and no headset is needed:\n"
            f"     .venv/bin/python -m gunkata setup --game-file /path/to/{OBB_NAME}\n"
            f"2b. Otherwise copy it off your headset first (USB, developer mode on):\n"
            f"     mkdir -p local-data && adb pull {OBB_ON_HEADSET} local-data/\n"
            f"     .venv/bin/python -m gunkata setup --game-file local-data/{OBB_NAME}\n"
            f"2c. With Pistol Whip on Steam (1.6.0.3) instead, read the game folder (only read; no Quest needed):\n"
            f"     .venv/bin/python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 sequences \"/path/to/Pistol Whip\" local-data/sequences.json\n"
            f"setup takes the {GAME_VERSION} original or a file Gunkata patched from it (the game file on a headset\n"
            f"that already has Gunkata works as it is) and refuses anything else, so its success is also the\n"
            f"version check.\n"
            f"See CLAUDE.md, step 1.")
    return json.loads(path.read_text())['sequences']


def used(sequences, names):
    """The definitions a chart refers to, in dictionary order: all a level needs to carry."""
    names = set(names)
    known = {sequence['name'] for sequence in sequences}
    if names - known:
        raise KeyError(f"Not in the game's sequence dictionary: {', '.join(sorted(names - known))}")
    return [sequence for sequence in sequences if sequence['name'] in names]


def _g7(value):
    """A 32-bit float the way the game's own exporter prints it: seven significant digits."""
    text = f'{value:.7g}'
    if text in ('-0', 'nan', 'inf', '-inf'):
        return '0' if text == '-0' else text
    if 'e' in text:
        mantissa, exponent = text.split('e')
        return f'{mantissa}E{exponent[0]}{int(exponent[1:]):02d}'
    return text


def _vector(values):
    return ','.join(_g7(value) for value in values)


def _number(value):
    value = float(_g7(value))
    return int(value) if value == int(value) else value


def _boolean(value):
    return 'True' if value else 'False'


def _header(raw):
    """A MonoBehaviour's header: (game object file id, path id, script file id, path id, name, body offset)."""
    length = _U('<I', raw, 28)[0]
    if length > 256:
        raise ExtractionError('Unexpected object layout.')
    return (*_U('<iq', raw, 0), *_U('<iq', raw, 16), raw[32:32 + length].decode(), 32 + (length + 3) // 4 * 4)


class _GameData:
    def __init__(self, path):
        try:
            import UnityPy
        except ImportError as error:
            raise ExtractionError('Reading the game file needs UnityPy. Make the mod kit\'s environment and use it:\n'
                                  '  python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt\n'
                                  '  .venv/bin/python -m gunkata setup --game-file PATH') from error
        self.files = {}
        environment = UnityPy.load(str(path))
        pending = list(environment.files.values())
        while pending:       # bundles hold serialized files; only those have objects
            file = pending.pop()
            if hasattr(file, 'objects') and hasattr(file, 'externals'):
                self.files.setdefault(file.name.lower(), file)
            elif isinstance(getattr(file, 'files', None), dict):
                pending.extend(file.files.values())

    @staticmethod
    def _external(file, file_id):
        external = file.externals[file_id - 1]
        return (getattr(external, 'name', None) or external.path).replace('\\', '/').rsplit('/', 1)[-1].lower()

    def other(self, file, file_id):
        """The serialized file a pointer's file id refers to."""
        if file_id == 0:
            return file
        name = self._external(file, file_id)
        if name not in self.files:
            raise ExtractionError(f'The game data refers to {name}, which was not found.')
        return self.files[name]

    def find(self, file, file_id, path_id):
        file = self.other(file, file_id)
        return file, file.objects[path_id]

    def class_name(self, file, raw):
        """The script class of a MonoBehaviour, or None for a class this module does not read.

        The scripts themselves are in the game's program, not in its data file, so a class is
        recognised by the id of its script in 1.6.0.2.
        """
        _, _, script_file, script_id, _, _ = _header(raw)
        if script_file == 0 or self._external(file, script_file) != SCRIPT_FILE:
            return None
        return SCRIPTS.get(script_id)

    def behaviours(self, class_name):
        for file in self.files.values():
            for item in file.objects.values():
                if item.type.name == 'MonoBehaviour':
                    raw = item.get_raw_data()
                    if self.class_name(file, raw) == class_name:
                        yield file, item, raw

    def object_name(self, file, file_id, path_id):
        """The name of a named object (it is the first field of its data)."""
        _, item = self.find(file, file_id, path_id)
        raw = item.get_raw_data()
        return raw[4:4 + _U('<I', raw, 0)[0]].decode()


def _action(data, file, pointer):
    file, item = data.find(file, *pointer)
    raw = item.get_raw_data()
    kind = data.class_name(file, raw)
    if not kind or not kind.startswith('EnemyAction'):
        raise ExtractionError(f'Expected an enemy action in the game data, found {kind or "an unknown script"}.')
    body = _header(raw)[5]
    duration, = _U('<f', raw, body)
    start, start_rotation = _U('<3f', raw, body + 4), _U('<4f', raw, body + 16)
    end, end_rotation = _U('<3f', raw, body + 32), _U('<4f', raw, body + 44)
    start_time, = _U('<f', raw, body + 72)
    tail = body + 76
    own = {}
    if kind == 'EnemyActionMove':
        speed, override, override_speed, facing = _U('<4i', raw, tail + 28)
        own = {'destinationPoint': _vector(_U('<3f', raw, tail)), 'destionationRotation': '',
               'speed': str(speed), 'isOverrideAnimationSpeed': _boolean(override),
               'animationSpeedOverride': str(override_speed),
               'facing': FACINGS[facing] if 0 <= facing < len(FACINGS) else str(facing)}
    elif kind == 'EnemyActionWait':
        own = {'waitTime': _g7(_U('<f', raw, tail)[0])}
    elif kind == 'EnemyActionInstant':
        action, trigger = _U('<2i', raw, tail)
        own = {'action': ACTOR_ACTIONS[action] if 0 <= action < len(ACTOR_ACTIONS) else str(action),
               'triggerHash': str(trigger)}
    elif kind == 'EnemyActionAimAndFire':
        length, stop_facing, stop_looking, fire = _U('<fiif', raw, tail)
        own = {'actionDuration': _g7(length), 'stopFacingOnExit': _boolean(stop_facing),
               'stopLookingOnExit': _boolean(stop_looking), 'fireTime': _g7(fire)}
    elif kind == 'EnemyActionAimStop':
        stop_facing, stop_looking = _U('<2i', raw, tail)
        own = {'stopFacing': _boolean(stop_facing), 'stopLooking': _boolean(stop_looking)}
    elif kind == 'EnemyActionPlayAnimationClip':
        clip = _U('<iq', raw, tail)
        enter, leave = _U('<2f', raw, tail + 12)
        name = data.object_name(file, *clip) if clip[1] else ''
        own = {'clip': f'{name} (UnityEngine.AnimationClip)' if name else '',
               'enterTime': _g7(enter), 'exitTime': _g7(leave)}
    # Other kinds (curved moves, root motion, strafing, invulnerable guard) keep only the common
    # fields below; their own fields are not decoded. No stock chart sequence Gunkata names uses them.
    return {'enemyAction': kind, 'properties': {
        **own, 'Duration': _g7(duration),
        'LocalStartingPoint': _vector(start), 'LocalStartingRotation': _vector(start_rotation),
        'LocalEndingPoint': _vector(end), 'LocalEndingRotation': _vector(end_rotation),
        'SequenceStartTime': _g7(start_time)}}


def _sequence(data, file, raw, name):
    body = _header(raw)[5]
    count, = _U('<I', raw, body + 28)
    if count > 200:
        raise ExtractionError(f'Unexpected action count in sequence {name}.')
    pointers = [_U('<iq', raw, body + 32 + 12 * index) for index in range(count)]
    lerp, = _U('<f', raw, body + 32 + 12 * count)
    return {'name': name, 'playerActionLerp': _number(lerp),
            'enemySequence': [_action(data, file, pointer) for pointer in pointers if pointer[1]]}


def _read(data):
    databases = list(data.behaviours('SequenceDatabase'))
    if len(databases) != 1:
        raise ExtractionError(f'Expected one sequence database in the game data, found {len(databases)}.')
    file, _, raw = databases[0]
    body = _header(raw)[5]
    count, = _U('<I', raw, body)
    if not 0 < count < 2000:
        raise ExtractionError('Unexpected sequence database layout.')
    pointers = [_U('<iq', raw, body + 4 + 12 * index) for index in range(count)]
    at = body + 4 + 12 * count
    names_count, = _U('<I', raw, at)
    if names_count != count:
        raise ExtractionError('Unexpected sequence database layout.')
    at += 4
    names = []
    for _ in range(count):
        length, = _U('<I', raw, at)
        names.append(raw[at + 4:at + 4 + length].decode())
        at += 4 + (length + 3) // 4 * 4
    sequences = {}
    for name, pointer in zip(names, pointers):
        if not pointer[1] or name in sequences:
            continue
        owner, item = data.find(file, *pointer)
        candidates = [(owner, item)]
        if item.type.name == 'GameObject':
            # A prefab: m_Component is a counted list of pointers at the start of a GameObject.
            source = item.get_raw_data()
            candidates = [data.find(owner, *_U('<iq', source, 4 + 12 * index))
                          for index in range(_U('<I', source, 0)[0])]
        for holder, candidate in candidates:
            if candidate.type.name != 'MonoBehaviour':
                continue
            contents = candidate.get_raw_data()
            if data.class_name(holder, contents) == 'EnemySequence':
                sequences[name] = _sequence(data, holder, contents, name)
                break
    if not sequences:
        raise ExtractionError('No enemy sequences found in the game data.')
    return sorted(sequences.values(), key=lambda sequence: sequence['name'].lower())


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as source:
        for block in iter(lambda: source.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


KNOWN_BUILDS = 'known_builds.json'
SIDECAR_TOOLS = ('gunkata-modkit', 'whipfit-modkit')


def known_patched_builds():
    """sha256 of every game file (OBB) a Gunkata mod kit is known to have built, from the kit's own list.

    The list is `modkit/known_builds.json` in the repository; the frozen helper carries it beside this file.
    """
    here = Path(__file__).resolve().parent
    for path in (here / KNOWN_BUILDS, here.parent / 'modkit' / KNOWN_BUILDS):
        try:
            entries = json.loads(path.read_text(encoding='utf-8'))['files']
        except (OSError, ValueError, KeyError):
            continue
        return {entry['sha256'] for entry in entries
                if entry.get('kind') == 'patched' and entry.get('game_version') == GAME_VERSION}
    return set()


def _built_here(game_file, digest):
    """The JSON the mod kit writes beside a file it built says this is that file."""
    try:
        record = json.loads(Path(str(game_file) + '.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    return (isinstance(record, dict) and record.get('tool') in SIDECAR_TOOLS
            and record.get('output_sha256') == digest and record.get('game_version') == GAME_VERSION)


def extract(game_file, *, force=False, accept=()):
    """Read the sequence dictionary from the game's OBB (or from a `data.unity3d` taken out of it).

    The file may be the 1.6.0.2 original or any game file a Gunkata mod kit built from it: the kit's
    patches add meshes, materials and enemy sets and leave the sequence database as it was
    (tests/test_sequences.py reads both and compares). A patched file is recognised by its sha256:
    the kit's list of known builds, the JSON the kit wrote beside it, or a hash given in `accept`.

    Returns (sequences, sha256 of data.unity3d). Nothing is written and the game file is not changed.
    """
    return _extract(game_file, force=force, accept=accept)[:2]


def extract_from(game_file, *, force=False, accept=()):
    """Like `extract`, and also says what the file was: 'original', 'patched' or 'forced'."""
    return _extract(game_file, force=force, accept=accept)


def _extract(game_file, *, force, accept):
    game_file = Path(game_file).expanduser()
    if not game_file.is_file():
        raise ExtractionError(f'No such file: {game_file}')
    with tempfile.TemporaryDirectory(prefix='gunkata-setup-') as folder:
        data_file = game_file
        packed = zipfile.is_zipfile(game_file)
        if packed:
            data_file = Path(folder) / 'data.unity3d'
            with zipfile.ZipFile(game_file) as archive:
                if DATA_NAME not in archive.namelist():
                    raise ExtractionError(f'{game_file.name} is not the Pistol Whip game file: it has no {DATA_NAME}.')
                with archive.open(DATA_NAME) as source, open(data_file, 'wb') as target:
                    for block in iter(lambda: source.read(1 << 22), b''):
                        target.write(block)
        digest = _sha256(data_file)
        kind = 'original'
        if digest != DATA_SHA256:
            kind = 'forced'
            if packed:
                whole = _sha256(game_file)
                if whole in known_patched_builds() or whole in set(accept) or _built_here(game_file, whole):
                    kind = 'patched'
            if kind == 'forced' and not force:
                raise ExtractionError(
                    f'This is not the game data of Pistol Whip {GAME_VERSION} (sha256 {digest[:12]}…), nor a game '
                    f'file a Gunkata mod kit built from it. The sequence layouts are known for that version only. '
                    f'Use the game file from your headset or your saved original. --force tries anyway; every '
                    f'structure is still checked as it is read.')
        try:
            return _read(_GameData(data_file)), digest, kind
        except (struct.error, KeyError, IndexError, UnicodeDecodeError) as error:
            raise ExtractionError(f'The game data does not have the layout of {GAME_VERSION}: {error!r}') from error


def setup(game_file, *, force=False):
    """Extract the sequences and write the local cache. Returns (cache path, number of sequences)."""
    sequences, digest, kind = extract_from(game_file, force=force)
    path = cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    contents = {'version': FORMAT,
                'source': {'data_sha256': digest, 'game_version': GAME_VERSION if kind != 'forced' else 'unknown',
                           'read_from': kind},
                'sequences': sequences}
    path.write_text(json.dumps(contents, ensure_ascii=False, separators=(',', ':')))
    return path, len(sequences)
