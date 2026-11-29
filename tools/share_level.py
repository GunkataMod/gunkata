#!/usr/bin/env python3
"""Share a Pistol Whip level without its song, and put the song back on the player's machine.

    python3 tools/share_level.py pack LEVEL.zip OUTDIR [--song-title T] [--artist A]
    python3 tools/share_level.py install FOLDER --audio SONG.mp3 OUT.zip [--sequences CACHE.json]
    python3 tools/share_level.py check FOLDER --audio SONG.mp3
    python3 tools/share_level.py index DIR
    python3 tools/share_level.py validate FOLDER [FOLDER...] | --all DIR  [--strict] [--json]

``pack`` writes OUTDIR/<slug>/ with the level minus its audio and minus the game's enemy
sequence definitions (only their names stay), a manifest, the cover and a few preview frames.
``install`` takes the player's own copy of the song, checks that it is the recording the level
was charted to, lines it up with the chart, puts the sequence definitions back from the player's
own sequence cache (``python3 -m gunkata setup --game-file ...``) and writes a ZIP the game imports. ``index`` lists every packed level in a folder for static hosting.
``validate`` checks packed folders before they are published: schema, hashes, sizes, images,
and that no audio, no sequence definition and nothing else unexpected is inside.

The manifest carries a fingerprint of the song (two small tables of numbers, described in
docs/sharing.md), never audio. Nothing here edits a chart.

The sequence cache is the file ``gunkata setup`` writes: ``--sequences PATH``, else the
GUNKATA_SEQUENCES environment variable, else local-data/sequences.json beside this tool's folder.

``pack``, ``install`` and ``check`` need numpy and ffmpeg (``--ffmpeg PATH`` or the
GUNKATA_FFMPEG environment variable when it is not on PATH); ``index`` and ``validate`` need
neither. This file has no other dependency so it can be copied and run alone.
"""
import argparse
import base64
import hashlib
import html
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

FORMAT = 2                  # 2: the level carries sequence names only (format 1 carried the game's definitions)
TOOL = 'gunkata-share'
TOOL_VERSION = '2.0.0'
LEVEL_ZIP = 'level.gunkata.zip'
# Shares packed before the project was renamed. They are still read, validated and installed; "pack" writes LEVEL_ZIP.
LEGACY_LEVEL_ZIPS = ('level.whipfit.zip',)
LEVEL_ZIPS = (LEVEL_ZIP, *LEGACY_LEVEL_ZIPS)
MANIFEST = 'manifest.json'
MODKIT_GAME_VERSION = '1.6.0.2'
SEQUENCE_SUFFIX = '.pw_seq'
SEQUENCES_ENV = 'GUNKATA_SEQUENCES'
OBB_NAME = 'main.2105.com.cloudheadgames.pistolwhip.obb'

# Fingerprint parameters. Changing any of them changes every fingerprint: bump FINGERPRINT_VERSION.
FINGERPRINT_VERSION = 1
SR = 12000                  # analysis sample rate, mono
HOP = 120                   # 100 envelope frames per second
WINDOW = 960                # 80 ms Hann window
FRAME_RATE = SR / HOP
BAND_EDGES_HZ = (80, 125, 190, 280, 400, 570, 800, 1120, 1560, 2160, 2950, 3900, 5000)
FLOOR_DB = -60.0            # band levels below this (relative to the song's RMS) count as silence
COARSE_SECONDS = 1.0

# Decisions. See docs/sharing.md for how they were chosen.
MIN_ONSET_SCORE = 0.35      # correlation of the two onset envelopes at the best offset
MIN_BAND_SCORE = 0.60       # correlation of the two per-second band tables at that offset
MAX_SEARCH_SECONDS = 60.0   # how far apart the two recordings may start and still be compared
DEFAULT_MAX_OFFSET = 5.0    # larger offsets are refused unless the player raises --max-offset
ALIGNED_SECONDS = 0.002     # offsets smaller than this are left alone
GROSS_LENGTH_SECONDS = 45.0  # a length difference beyond this is refused before fingerprinting
TAIL_WARNING_SECONDS = 2.0
SONG_LENGTH_TOLERANCE = 0.0005

MODKIT_OBSTACLE_SETS = ('Hidden',)
MODKIT_ENEMY_SETS = ('Marines', 'Programs')
MODKIT_MATERIAL = re.compile(r'\(DoNotEdit\)LiveMat_(Paint|Flat)_[A-Za-z0-9]+')


class ShareError(Exception):
    """A problem the user can act on. ``code`` is stable for callers that parse --json."""

    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.details = details


# ---------------------------------------------------------------- audio in and out

def ffmpeg_path(explicit=None):
    choice = explicit or os.environ.get('GUNKATA_FFMPEG') or shutil.which('ffmpeg')
    if not choice or not (shutil.which(choice) or Path(choice).is_file()):
        raise ShareError('no_ffmpeg', 'ffmpeg was not found. Install it (https://ffmpeg.org/download.html) '
                         'or pass --ffmpeg with its full path.')
    return str(choice)


def _run(command, **options):
    flags = {'creationflags': 0x08000000} if os.name == 'nt' else {}   # no console window on Windows
    return subprocess.run(command, capture_output=True, **flags, **options)


def decode(ffmpeg, path, rate, channels):
    """Decode the first audio stream to float32 samples, shape (n,) for mono or (n, channels)."""
    import numpy as np
    result = _run([ffmpeg, '-v', 'error', '-nostdin', '-i', str(path), '-map', '0:a:0', '-vn',
                   '-f', 'f32le', '-ac', str(channels), '-ar', str(rate), '-'])
    if result.returncode or not result.stdout:
        reason = result.stderr.decode(errors='replace').strip().splitlines()[-1:] or ['no audio stream']
        raise ShareError('unreadable_audio', f'ffmpeg could not read {Path(path).name}: {reason[0]}')
    samples = np.frombuffer(result.stdout, dtype=np.float32)
    return samples if channels == 1 else samples.reshape(-1, channels)


def encode_ogg(ffmpeg, samples, rate, output):
    """Encode float32 samples (n, channels) to Ogg Vorbis. Returns the encoder name used."""
    import numpy as np
    channels = samples.shape[1]
    pcm = np.clip(samples, -1.0, 1.0).astype('<f4').tobytes()
    head = [ffmpeg, '-v', 'error', '-nostdin', '-y', '-f', 'f32le', '-ar', str(rate), '-ac', str(channels),
            '-i', '-', '-map_metadata', '-1']
    # libvorbis where the build has it; FFmpeg's own encoder (stereo only) otherwise.
    attempts = [('libvorbis', ['-c:a', 'libvorbis', '-q:a', '6'])]
    if channels == 2:
        attempts.append(('vorbis', ['-c:a', 'vorbis', '-strict', 'experimental', '-q:a', '6']))
    errors = []
    for name, codec in attempts:
        result = _run(head + codec + ['-f', 'ogg', str(output)], input=pcm)
        if result.returncode == 0 and Path(output).stat().st_size > 0:
            return name
        errors.append(result.stderr.decode(errors='replace').strip().splitlines()[-1:] or ['failed'])
    raise ShareError('encode_failed', f'ffmpeg could not write Ogg Vorbis ({errors[-1][0]}). '
                     'Use an ffmpeg build with the libvorbis encoder.')


def ogg_info(data):
    """(seconds, sample rate, channels) of one Ogg Vorbis stream, read from its page headers."""
    rate = channels = None
    last = -1
    offset = 0
    while offset + 27 <= len(data) and data[offset:offset + 4] == b'OggS':
        granule = struct.unpack_from('<q', data, offset + 6)[0]
        segments = data[offset + 26]
        payload = offset + 27 + segments
        end = payload + sum(data[offset + 27:payload])
        if rate is None:
            if data[payload:payload + 7] != b'\x01vorbis':
                raise ShareError('not_vorbis', 'The level audio is not Ogg Vorbis.')
            channels = data[payload + 11]
            rate = struct.unpack_from('<I', data, payload + 12)[0]
        if granule >= 0:
            last = max(last, granule)
        offset = end
    if not rate or last <= 0:
        raise ShareError('not_vorbis', 'The level audio is not a complete Ogg Vorbis stream.')
    return last / rate, rate, channels


# ---------------------------------------------------------------- fingerprint

def band_levels(mono):
    """Per-frame level in dB of twelve frequency bands, relative to the recording's own RMS.

    Dividing by the RMS first makes the table independent of how loud the file is; the
    bands stop at 5 kHz, below where lossy encoders start discarding sound.
    """
    import numpy as np
    mono = np.asarray(mono, dtype=np.float32)
    if len(mono) < WINDOW * 4:
        raise ShareError('too_short', 'The audio is too short to fingerprint.')
    rms = float(np.sqrt(np.mean(np.square(mono, dtype=np.float64))))
    if rms < 1e-6:
        raise ShareError('silent_audio', 'The audio is silent.')
    mono = mono / rms
    frames = 1 + (len(mono) - WINDOW) // HOP
    window = np.hanning(WINDOW).astype(np.float32)
    frequencies = np.fft.rfftfreq(WINDOW, 1 / SR)
    bins = [np.flatnonzero((frequencies >= low) & (frequencies < high))
            for low, high in zip(BAND_EDGES_HZ, BAND_EDGES_HZ[1:])]
    levels = np.empty((frames, len(bins)), dtype=np.float32)
    index = np.arange(WINDOW)[None, :]
    floor = 10 ** (FLOOR_DB / 10)
    for start in range(0, frames, 4096):
        stop = min(frames, start + 4096)
        block = mono[(np.arange(start, stop) * HOP)[:, None] + index] * window
        power = np.square(np.abs(np.fft.rfft(block, axis=1))) / (WINDOW * WINDOW / 4)
        for band, members in enumerate(bins):
            levels[start:stop, band] = power[:, members].sum(axis=1)
    return 10 * np.log10(np.maximum(levels, floor))


def onset_envelope(levels):
    """How much louder each band got since the previous frame, summed over bands (dB, never negative)."""
    import numpy as np
    rise = np.maximum(np.diff(levels, axis=0, prepend=levels[:1]), 0).sum(axis=1)
    return rise.astype(np.float32)


def first_onset(levels):
    """Seconds to the middle of the first frame within 20 dB of the song's loud passages."""
    import numpy as np
    loudness = 10 * np.log10(np.power(10, levels / 10).sum(axis=1))
    threshold = np.percentile(loudness, 95) - 20
    return round((float(np.argmax(loudness >= threshold)) * HOP + WINDOW / 2) / SR, 3)


def coarse_table(levels, start_frame=0, rows=None):
    """Mean band level per second, starting at ``start_frame`` (frames before 0 or past the end are silence)."""
    import numpy as np
    block = int(round(COARSE_SECONDS * FRAME_RATE))
    if rows is None:
        rows = (len(levels) - start_frame) // block
    table = np.full((rows, levels.shape[1]), FLOOR_DB, dtype=np.float32)
    known = np.zeros(rows, dtype=bool)
    for row in range(rows):
        low = start_frame + row * block
        if low >= 0 and low + block <= len(levels):
            table[row] = levels[low:low + block].mean(axis=0)
            known[row] = True
    return table, known


def _pack(values, peak):
    import numpy as np
    quantized = np.clip(np.round(np.asarray(values, dtype=np.float64) / peak * 255), 0, 255).astype(np.uint8)
    return base64.b64encode(zlib.compress(quantized.tobytes(), 9)).decode('ascii')


def _unpack(text, shape=None):
    import numpy as np
    values = np.frombuffer(zlib.decompress(base64.b64decode(text)), dtype=np.uint8).astype(np.float32)
    return values if shape is None else values.reshape(shape)


def fingerprint(mono):
    """The manifest's description of a recording. ``mono`` is float32 at SR."""
    import numpy as np
    levels = band_levels(mono)
    onsets = onset_envelope(levels)
    peak = float(np.percentile(onsets, 99.9)) or 1.0
    table, _ = coarse_table(levels)
    return {
        'version': FINGERPRINT_VERSION,
        'sample_rate': SR, 'hop': HOP, 'window': WINDOW, 'band_edges_hz': list(BAND_EDGES_HZ),
        'floor_db': FLOOR_DB,
        'first_onset_seconds': first_onset(levels),
        'onset_frames': int(len(onsets)),
        'onset_envelope': _pack(onsets, peak),
        'band_rows': int(len(table)),
        'band_table': _pack(table - FLOOR_DB, -FLOOR_DB),
    }


def estimate_offset(reference, candidate):
    """Where ``candidate`` best lines up with ``reference``: (seconds, score).

    Positive seconds mean the same sound happens later in the candidate, so that much
    must be cut from its start. The score is the correlation of the two envelopes at
    that offset: near 1 for the same recording, near 0 for unrelated ones.
    """
    import numpy as np
    a = np.asarray(reference, dtype=np.float64)
    b = np.asarray(candidate, dtype=np.float64)
    a = a - a.mean()
    b = b - b.mean()
    size = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    correlation = np.fft.irfft(np.conj(np.fft.rfft(a, size)) * np.fft.rfft(b, size), size)
    reach = int(min(MAX_SEARCH_SECONDS * FRAME_RATE, max(len(a), len(b)) - 1))
    lags = np.arange(-reach, reach + 1)
    values = correlation[lags % size]
    best = int(np.argmax(values))
    lag = int(lags[best])
    # Score over the part the two actually share, so a lead-in does not lower it.
    low, high = max(0, -lag), min(len(a), len(b) - lag)
    if high - low < FRAME_RATE * 5:
        return lag / FRAME_RATE, 0.0
    x, y = a[low:high], b[low + lag:high + lag]
    x = x - x.mean()
    y = y - y.mean()
    denominator = float(np.sqrt((x * x).sum() * (y * y).sum()))
    score = float((x * y).sum() / denominator) if denominator else 0.0
    # Parabola through the peak and its neighbours: a tenth of a frame instead of a whole one.
    fine = 0.0
    if 0 < best < len(values) - 1:
        left, mid, right = values[best - 1], values[best], values[best + 1]
        curve = left - 2 * mid + right
        if curve < 0:
            fine = float(np.clip(0.5 * (left - right) / curve, -0.5, 0.5))
    return (lag + fine) / FRAME_RATE, score


def band_score(reference_table, levels, offset_seconds):
    """Correlation of the per-second band tables once the candidate is shifted by the offset."""
    import numpy as np
    start = int(round(offset_seconds * FRAME_RATE))
    table, known = coarse_table(levels, start, len(reference_table))
    if known.sum() < 10:
        return 0.0
    # The fingerprint is stored in 8 bits; quantise the candidate the same way.
    step = -FLOOR_DB / 255
    x = reference_table[known]
    y = np.round((table[known] - FLOOR_DB) / step) * step
    x = x - x.mean(axis=0)          # per band, so the shape every song shares (more bass than treble) cancels
    y = y - y.mean(axis=0)
    denominator = float(np.sqrt((x * x).sum() * (y * y).sum()))
    return float((x * y).sum() / denominator) if denominator else 0.0


def compare(stored, mono):
    """Compare a manifest fingerprint with a decoded recording: offset, scores, verdict."""
    if stored.get('version') != FINGERPRINT_VERSION or stored.get('sample_rate') != SR \
            or stored.get('hop') != HOP or list(stored.get('band_edges_hz', ())) != list(BAND_EDGES_HZ):
        raise ShareError('unsupported_fingerprint', 'This level was packed with a different fingerprint '
                         'version. Update share_level.py (or the app) and try again.')
    levels = band_levels(mono)
    reference_onsets = _unpack(stored['onset_envelope'])
    reference_table = _unpack(stored['band_table'], (stored['band_rows'], len(BAND_EDGES_HZ) - 1)) \
        * (-FLOOR_DB / 255)
    offset, onset_score = estimate_offset(reference_onsets, onset_envelope(levels))
    bands = band_score(reference_table, levels, offset)
    return {
        'offset_seconds': round(offset, 4),
        'onset_score': round(onset_score, 3),
        'band_score': round(bands, 3),
        'first_onset_seconds': first_onset(levels),
        'match': onset_score >= MIN_ONSET_SCORE and bands >= MIN_BAND_SCORE,
    }


# ---------------------------------------------------------------- enemy sequences
#
# A built level carries a sequence dictionary: for every sequence name its chart uses, the definition
# (what the enemy does and when). The definitions are the game's data. A shared level carries a stub
# instead, the names alone, and ``install`` puts the definitions back from the player's own cache.

def _dump(value):
    """JSON the way gunkata/export.py writes level files, so a rebuilt dictionary has the bytes of the original."""
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def sequence_cache_path(explicit=None):
    if explicit:
        return Path(explicit).expanduser()
    override = os.environ.get(SEQUENCES_ENV)
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parents[1] / 'local-data' / 'sequences.json'


def _setup_instructions():
    return ('Read them once from your own copy of the game:\n'
            f'  python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt\n'
            f'  .venv/bin/python -m gunkata setup --game-file /path/to/{OBB_NAME}\n'
            'or pass --sequences with the path of a sequences.json that "gunkata setup" wrote. '
            'CLAUDE.md, step 1, says how to get the game file.')


def load_sequence_cache(explicit=None):
    """{name: definition} from the player's sequence cache."""
    path = sequence_cache_path(explicit)
    if not path.is_file():
        raise ShareError('no_sequences',
                         f"The game's enemy sequences have not been read on this computer (looked for {path}). "
                         'A shared level names them and does not carry them. ' + _setup_instructions())
    try:
        entries = json.loads(path.read_text(encoding='utf-8'))['sequences']
        return {entry['name']: entry for entry in entries}
    except (ValueError, KeyError, TypeError) as error:
        raise ShareError('no_sequences', f'{path} is not a sequence cache written by "gunkata setup" '
                         f'({type(error).__name__}). ' + _setup_instructions()) from None


def _walk(value):
    """Every object nested anywhere in a parsed JSON value, without recursion."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            yield item
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)


def sequence_bodies(parsed):
    """How many objects in a parsed level file carry part of a sequence definition.

    That is any object with an ``enemyAction`` key (one action and its timing), a ``playerActionLerp``
    key, or an ``enemySequence`` key whose value is not text. A beat file's targets name their sequence
    as text under ``enemySequence``; that is a name and does not count.
    """
    return sum(1 for item in _walk(parsed)
               if 'enemyAction' in item or 'playerActionLerp' in item
               or ('enemySequence' in item and not isinstance(item['enemySequence'], str)))


def stub_names(parsed):
    """The names in a sequence stub, or None when ``parsed`` is anything but a stub.

    A stub is ``{"version": text, "sequences": [{"name": text}, ...]}`` and nothing more.
    """
    if not isinstance(parsed, dict) or set(parsed) - {'version', 'sequences'} \
            or not isinstance(parsed.get('sequences'), list):
        return None
    names = []
    for entry in parsed['sequences']:
        if not isinstance(entry, dict) or set(entry) != {'name'} or not isinstance(entry['name'], str) \
                or not entry['name']:
            return None
        names.append(entry['name'])
    return names if len(set(names)) == len(names) else None


def strip_sequences(name, data, cache):
    """A built level's sequence dictionary as a stub: (bytes, names).

    Every definition must be the one in the local cache under the same name, so that the
    player's own cache gives the level back as it was built.
    """
    try:
        parsed = _loads_lenient(data.decode('utf-8-sig'))
        entries = parsed['sequences']
        names = [entry['name'] for entry in entries]
    except (ValueError, KeyError, TypeError):
        raise ShareError('bad_level', f'{name} is not a sequence dictionary.') from None
    if set(parsed) - {'version', 'sequences'} or len(set(names)) != len(names):
        raise ShareError('bad_level', f'{name} has keys or repeated names a sequence dictionary does not have.')
    own = [entry['name'] for entry in entries if cache.get(entry['name']) != entry]
    if own:
        raise ShareError('custom_sequence',
                         f"{name} defines {', '.join(own)} differently from your sequence cache, or the cache "
                         'does not have that name. A shared level carries sequence names only, so every sequence '
                         "must be one of the game's own, unchanged. Rebuild the level with stock sequences "
                         '(or run "gunkata setup" again if your cache is from another game version). '
                         'Nothing was written.')
    stub = {**({'version': parsed['version']} if 'version' in parsed else {}),
            'sequences': [{'name': entry} for entry in names]}
    return _dump(stub), names


def embed_sequences(name, data, cache):
    """A stub with the definitions put back from the cache: (bytes, names)."""
    try:
        parsed = json.loads(data.decode('utf-8-sig'))
    except ValueError:
        parsed = None
    names = stub_names(parsed)
    if names is None:
        raise ShareError('sequence_data_in_level',
                         f'{name} is not a list of sequence names. This level was not written by the current '
                         '"pack": ask whoever shared it to pack it again.')
    missing = [entry for entry in names if entry not in cache]
    if missing:
        raise ShareError('missing_sequences',
                         f"Your sequence cache has no {', '.join(missing)}, which this level uses. "
                         'The cache is from another game version or is incomplete. ' + _setup_instructions(),
                         missing=missing)
    return _dump({**({'version': parsed['version']} if 'version' in parsed else {}),
                  'sequences': [cache[entry] for entry in names]}), names


# ---------------------------------------------------------------- level inspection

def _json(archive, name):
    return json.loads(archive.read(name).decode('utf-8-sig'))


def _walk_meshes(node):
    """Yield the triangle count of every node under a prop."""
    triangles = 0
    for component in node.get('components', ()):
        if component.get('type') == 'MeshFilter':
            triangles += len(component.get('tris', ())) // 3
    yield triangles
    for child in node.get('children', ()):
        yield from _walk_meshes(child)


def inspect_level(archive):
    """Read what the manifest reports from an open level ZIP."""
    names = set(archive.namelist())
    if 'level.pw' not in names:
        raise ShareError('not_a_level', 'This ZIP has no level.pw, so it is not a Pistol Whip level.')
    level = _json(archive, 'level.pw')
    requires = []
    if level.get('obstacleSet') in MODKIT_OBSTACLE_SETS:
        requires.append(f"obstacleSet:{level['obstacleSet']}")
    if level.get('enemySet') in MODKIT_ENEMY_SETS:
        requires.append(f"enemySet:{level['enemySet']}")
    art_names = [name for name in names if name.endswith('.pw_art')]
    families = set()
    prop_triangles = {}
    placed = 0
    for name in art_names:
        text = archive.read(name).decode('utf-8-sig')
        families.update(match.group(1) for match in MODKIT_MATERIAL.finditer(text))
        art = json.loads(text)
        for entry in art.get('propsDictionary', ()):
            prop_triangles[entry.get('key')] = sum(_walk_meshes(entry.get('object', {})))
        for prop in art.get('staticProps', ()) + art.get('dynamicProps', ()):
            if isinstance(prop, dict):
                placed += sum(_walk_meshes(prop))
        for kind in ('staticCullingRanges', 'dynamicCullingRanges'):
            for window in art.get(kind, ()):
                placed += sum(prop_triangles.get(member.get('name'), 0) for member in window.get('members', ()))
    requires += [f'materials:{family}' for family in sorted(families)]
    ground = 0
    enemies = {}
    obstacles = {}
    sequences = []
    for name in sorted(names):
        if name.endswith(SEQUENCE_SUFFIX):
            listed = _json(archive, name).get('sequences', ())
            sequences += [entry['name'] for entry in listed if entry['name'] not in sequences]
        elif name.endswith('.pw_geo'):
            ground += sum(len(chunk.get('tris', ())) // 3 for chunk in _json(archive, name).get('chunkData', ()))
        elif name.endswith('.pw_beat'):
            difficulty = name.split('/')[0] if '/' in name else level.get('difficulty', 'Normal')
            beats = _json(archive, name).get('beatData', ())
            enemies[difficulty] = sum(len(beat.get('targets', ())) for beat in beats)
            obstacles[difficulty] = sum(len(beat.get('obstacles', ())) + len(beat.get('dynamicObstacles', ()))
                                        for beat in beats)
    return {
        'level': level, 'requires': requires, 'sequences': sequences,
        'counts': {'prop_models': len(prop_triangles), 'model_triangles': sum(prop_triangles.values()),
                   'placed_triangles': placed, 'ground_triangles': ground,
                   'enemies': enemies, 'obstacles': obstacles},
    }


def slugify(text):
    slug = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    return slug[:80] or 'level'


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for block in iter(lambda: file.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def preview_frames(level_zip, folder, duration, count=3):
    """Render frames with tools/preview_scene.py when it and Pillow are available. Returns file names."""
    script = Path(__file__).resolve().parent / 'preview_scene.py'
    if not script.is_file():
        return []
    try:
        sys.path.insert(0, str(script.parent))
        spec = importlib.util.spec_from_file_location('gunkata_preview_scene', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        scene = module.Scene(level_zip, encounters=True)
        names = []
        for index in range(count):
            at = duration * (index + 1) / (count + 1)
            frame, _ = module.render(scene, at, (960, 540), eye_x=0, eye_y=1.65, speed=3.0, fov=94)
            name = f'preview-{index + 1}.png'
            frame.save(folder / name, 'PNG', optimize=True)
            names.append(name)
        return names
    except Exception as error:          # previews are optional: anything wrong here must not stop a pack
        print(f'No preview frames ({type(error).__name__}: {error}).', file=sys.stderr)
        return []
    finally:
        if sys.path and sys.path[0] == str(script.parent):
            sys.path.pop(0)


# ---------------------------------------------------------------- pack

def pack(level_zip, outdir, *, song_title=None, artist=None, mapper=None, slug=None, previews=True,
         ffmpeg=None, overwrite=False, sequences=None):
    """Write OUTDIR/<slug>/ for one level. Returns the folder."""
    ffmpeg = ffmpeg_path(ffmpeg)
    level_zip = Path(level_zip)
    with zipfile.ZipFile(level_zip) as archive:
        found = inspect_level(archive)
        level = found['level']
        # Before anything is written: every sequence the level carries must be one the player's cache gives back.
        stubs = {}
        if found['sequences']:
            cache = load_sequence_cache(sequences)
            stubs = {item.filename: strip_sequences(item.filename, archive.read(item.filename), cache)[0]
                     for item in archive.infolist() if item.filename.endswith(SEQUENCE_SUFFIX)}
        song_name = level.get('songLocation') or 'song.ogg'
        if song_name not in archive.namelist():
            raise ShareError('no_audio', f'{level_zip.name} has no {song_name}: pack needs the built level '
                             'with its audio, to fingerprint it.')
        audio = archive.read(song_name)
        cover_name = level.get('art') or 'cover.png'
        cover = archive.read(cover_name) if cover_name in archive.namelist() else None
        title = str(level.get('sceneDisplayName') or level_zip.stem)
        folder = Path(outdir) / (slug or slugify(title))
        if folder.exists():
            if not overwrite:
                raise ShareError('exists', f'{folder} already exists. Pass --overwrite to replace it.')
            if not (folder / MANIFEST).is_file():
                raise ShareError('exists', f'{folder} exists and is not a packed level. Remove it yourself.')
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        seconds, rate, channels = ogg_info(audio)
        with tempfile.TemporaryDirectory(prefix='gunkata-share-') as scratch:
            source = Path(scratch) / 'song.ogg'
            source.write_bytes(audio)
            print_ = fingerprint(decode(ffmpeg, source, SR, 1))
        stripped = folder / LEVEL_ZIP
        with zipfile.ZipFile(stripped, 'w') as output:
            for item in archive.infolist():
                if item.filename != song_name:
                    # Fixed timestamps: the same level always packs to the same bytes.
                    entry = zipfile.ZipInfo(item.filename)
                    entry.compress_type = item.compress_type
                    output.writestr(entry, stubs.get(item.filename) or archive.read(item.filename))
    if cover:
        (folder / 'cover.png').write_bytes(cover)
    frames = preview_frames(level_zip, folder, seconds) if previews else []
    guessed_song = title.split(' - ')[0].strip() if ' - ' in title else title
    manifest = {
        'format': FORMAT,
        'slug': folder.name,
        'title': title,
        'description': level.get('description', ''),
        'song': {'title': song_title or guessed_song, 'artist': artist or level.get('songArtist', '')},
        'mapper': mapper or level.get('mapper', ''),
        'tool': {'name': TOOL, 'version': TOOL_VERSION},
        'duration_seconds': round(seconds, 4),
        'tempo_bpm': float(level['tempo']) if str(level.get('tempo', '')).replace('.', '', 1).isdigit() else None,
        'difficulties': sorted(found['counts']['enemies']),
        'audio': {'file': song_name, 'sample_rate': rate, 'channels': channels, 'fingerprint': print_},
        'requires': found['requires'],
        'modkit': {'game_version': MODKIT_GAME_VERSION} if found['requires'] else None,
        'sequences': found['sequences'],
        'counts': found['counts'],
        'files': {'level': LEVEL_ZIP, 'level_sha256': sha256_file(stripped),
                  'level_bytes': stripped.stat().st_size,
                  'cover': 'cover.png' if cover else None, 'previews': frames},
    }
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return folder


# ---------------------------------------------------------------- install

def load_manifest(folder):
    folder = Path(folder)
    path = folder / MANIFEST
    if not path.is_file():
        raise ShareError('not_a_share', f'{folder} has no {MANIFEST}: choose a folder written by "pack".')
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('format') != FORMAT:
        older = isinstance(manifest.get('format'), int) and manifest['format'] < FORMAT
        raise ShareError('unsupported_format', f"This level uses sharing format {manifest.get('format')}; "
                         f'this tool reads format {FORMAT}. '
                         + ('Ask whoever shared it to pack it again with the current tool.' if older
                            else 'Update the tool.'))
    level = folder / manifest['files']['level']
    if Path(manifest['files']['level']).name != manifest['files']['level'] or not level.is_file():
        raise ShareError('incomplete_share', f"{folder} is missing {manifest['files']['level']}.")
    if sha256_file(level) != manifest['files']['level_sha256']:
        raise ShareError('damaged_level', f'{level.name} does not match the hash in its manifest. '
                         'Download the level again.')
    return manifest, level


def clock(seconds):
    return f'{int(seconds // 60)}:{seconds % 60:04.1f}'


def install(folder, audio, output, *, max_offset=DEFAULT_MAX_OFFSET, ffmpeg=None, overwrite=False,
            check_only=False, say=lambda text: None, sequences=None):
    """Match the player's audio to the level and write a playable ZIP. Returns a report dict."""
    import numpy as np
    ffmpeg = ffmpeg_path(ffmpeg)
    manifest, level_zip = load_manifest(folder)
    audio = Path(audio)
    if not audio.is_file():
        raise ShareError('no_audio_file', f'{audio} does not exist.')
    output = Path(output) if output else None
    if output and output.exists() and not overwrite and not check_only:
        raise ShareError('exists', f'{output} already exists. Choose another name or pass --overwrite.')
    wanted = float(manifest['duration_seconds'])
    song = manifest['song']
    name = ' - '.join(part for part in (song.get('artist'), song.get('title')) if part) or manifest['title']
    # The sequence definitions come from the player's own cache. Found out first: it is the cheapest refusal.
    embedded, sequence_problem = {}, None
    with zipfile.ZipFile(level_zip) as archive:
        stubs = {item.filename: archive.read(item.filename) for item in archive.infolist()
                 if item.filename.endswith(SEQUENCE_SUFFIX)}
    try:
        if any(stub_names_of(data) != [] for data in stubs.values()):
            cache = load_sequence_cache(sequences)
            embedded = {entry: embed_sequences(entry, data, cache) for entry, data in stubs.items()}
    except ShareError as error:
        if not check_only or error.code == 'sequence_data_in_level':
            raise
        sequence_problem = str(error)

    say('Decoding your audio')
    mono = decode(ffmpeg, audio, SR, 1)
    have = len(mono) / SR
    report = {'ok': False, 'title': manifest['title'], 'expected_seconds': wanted, 'audio_seconds': round(have, 3)}
    if abs(have - wanted) > GROSS_LENGTH_SECONDS:
        raise ShareError('different_recording',
                         f'This file runs {clock(have)}; the level was charted to a recording of {name} that '
                         f'runs {clock(wanted)}. It is a different recording or edit. Nothing was written.',
                         **report)
    say('Comparing it with the charted recording')
    result = compare(manifest['audio']['fingerprint'], mono)
    del mono
    report.update(result)
    if not result['match']:
        scores = (f"Rhythm match {result['onset_score']:.2f} (needs {MIN_ONSET_SCORE}), "
                  f"tone match {result['band_score']:.2f} (needs {MIN_BAND_SCORE}).")
        if result['band_score'] >= MIN_BAND_SCORE:
            raise ShareError('different_recording',
                             f'This sounds like {name}, but its timing drifts away from the charted recording: '
                             f'it is a different edit or plays at a slightly different speed. {scores} '
                             'Use the same release of the song. Nothing was written.', **report)
        raise ShareError('different_recording',
                         f'This does not sound like the recording the level was charted to ({name}, '
                         f'{clock(wanted)}). {scores} Use the same release of the song: live versions, '
                         'rearranged remasters, radio edits and sped-up copies will not line up. '
                         'Nothing was written.', **report)
    offset = result['offset_seconds']
    if abs(offset) > max_offset:
        later = 'later' if offset > 0 else 'earlier'
        raise ShareError('offset_too_large',
                         f'It is the right recording, but the music starts {abs(offset):.2f} s {later} in your '
                         f'file than in the charted one, beyond the {max_offset:g} s this tool adjusts without '
                         f'asking. If your copy just has a longer or shorter lead-in, run again with '
                         f'--max-offset {abs(offset) + 1:.0f}. Nothing was written.', **report)
    if abs(offset) < ALIGNED_SECONDS:
        action = 'none'
    else:
        action = 'trim_start' if offset > 0 else 'pad_start'
    report['action'] = action
    report['warnings'] = [sequence_problem] if sequence_problem else []
    report['sequences'] = [entry for _, names in embedded.values() for entry in names]
    if check_only:
        report['ok'] = True
        return report

    say('Lining the audio up with the chart')
    rate = int(manifest['audio']['sample_rate'])
    channels = int(manifest['audio'].get('channels') or 2)
    samples = decode(ffmpeg, audio, rate, 2)       # stereo always: every ffmpeg can encode stereo Vorbis
    shift = 0 if action == 'none' else int(round(offset * rate))
    if shift > 0:
        samples = samples[shift:]
    elif shift < 0:
        samples = np.concatenate([np.zeros((-shift, 2), dtype=np.float32), samples])
    target = int(round(wanted * rate))
    difference = (len(samples) - target) / rate
    if difference > 0:
        samples = samples[:target]
    elif difference < 0:
        samples = np.concatenate([samples, np.zeros((target - len(samples), 2), dtype=np.float32)])
    if abs(difference) > TAIL_WARNING_SECONDS:
        report['warnings'].append(
            f'After lining up, your file ended {abs(difference):.1f} s '
            f"{'later' if difference > 0 else 'earlier'} than the charted one; the end was "
            f"{'cut' if difference > 0 else 'filled with silence'}.")
    report['tail_seconds'] = round(difference, 3)

    say('Encoding Ogg Vorbis')
    with tempfile.TemporaryDirectory(prefix='gunkata-share-') as scratch:
        encoded = Path(scratch) / 'song.ogg'
        report['encoder'] = encode_ogg(ffmpeg, samples, rate, encoded)
        del samples
        data = encoded.read_bytes()
    seconds, encoded_rate, _ = ogg_info(data)
    if encoded_rate != rate:
        raise ShareError('encode_failed', f'ffmpeg wrote {encoded_rate} Hz audio; the chart needs {rate} Hz.')
    report['channels_charted'] = channels

    say('Writing the level')
    with zipfile.ZipFile(level_zip) as archive:
        level_text = archive.read('level.pw').decode('utf-8-sig')
        level = json.loads(level_text)
        song_name = level.get('songLocation') or manifest['audio'].get('file') or 'song.ogg'
        declared = float(level.get('songLength') or 0)
        report['song_length_changed'] = abs(declared - seconds) > SONG_LENGTH_TOLERANCE
        if report['song_length_changed']:
            # Only this one field, as text, so nothing else in level.pw is reformatted.
            fixed = re.sub(r'("songLength"\s*:\s*"?)[0-9.eE+-]+',
                           lambda found: found.group(1) + _number(seconds), level_text, count=1)
            json.loads(fixed)
            level_text = fixed
            report['song_length'] = {'was': declared, 'now': float(_number(seconds))}
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as result_zip:
            for item in archive.infolist():
                entry = zipfile.ZipInfo(item.filename)
                entry.compress_type = item.compress_type
                if item.filename == 'level.pw':
                    body = level_text.encode('utf-8')
                elif item.filename in embedded:
                    body = embedded[item.filename][0]
                else:
                    body = archive.read(item.filename)
                result_zip.writestr(entry, body)
            result_zip.writestr(zipfile.ZipInfo(song_name), data)       # stored: Vorbis does not compress
    with open(output, 'wb' if overwrite else 'xb') as file:
        file.write(buffer.getvalue())
    report.update(ok=True, output=str(output), sha256=hashlib.sha256(buffer.getvalue()).hexdigest(),
                  bytes=len(buffer.getvalue()), requires=manifest.get('requires', []))
    return report


def _number(value):
    text = f'{value:.7f}'.rstrip('0').rstrip('.')
    return text or '0'


def stub_names_of(data):
    """The names in a stub's bytes, or None when the bytes are not a stub."""
    try:
        return stub_names(json.loads(data.decode('utf-8-sig')))
    except ValueError:
        return None


def describe(report):
    """The report as sentences for a person."""
    offset = report['offset_seconds']
    lines = [f"Match: rhythm {report['onset_score']:.2f}, tone {report['band_score']:.2f}. "
             'It is the charted recording.']
    if report['action'] == 'none':
        lines.append(f'Offset {round(offset * 1000) + 0:+d} ms: already lined up, nothing shifted.')
    elif report['action'] == 'trim_start':
        lines.append(f'Your file starts {offset * 1000:.0f} ms late: that much '
                     + ('is cut from its start.' if not report.get('output') else 'was cut from its start.'))
    else:
        lines.append(f'Your file starts {-offset * 1000:.0f} ms early: that much silence '
                     + ('is added at its start.' if not report.get('output') else 'was added at its start.'))
    lines += report.get('warnings', [])
    if report.get('song_length_changed'):
        lines.append(f"songLength corrected from {report['song_length']['was']} to {report['song_length']['now']}.")
    if report.get('output'):
        if report.get('sequences'):
            lines.append(f"{len(report['sequences'])} enemy sequences added from your own sequence cache.")
        lines.append(f"Wrote {report['output']} ({report['bytes'] / 1e6:.1f} MB).")
        if report.get('requires'):
            lines.append('This level needs the mod kit: ' + ', '.join(report['requires']) + '.')
        lines.append('Copy it to CustomLevels/zip on the headset and start the game; it appears under '
                     'Remixes > Local.')
    return lines


# ---------------------------------------------------------------- index

INDEX_PAGE = '''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;margin:0;background:#14171c;color:#e6e9ee}}
main{{max-width:980px;margin:0 auto;padding:24px}}
h1{{font-size:28px;margin:0 0 4px}} p.lead{{color:#9aa6b5;margin:0 0 24px}}
article{{display:grid;grid-template-columns:160px 1fr;gap:16px;padding:16px 0;border-top:1px solid #2a303a}}
article img.cover{{width:160px;height:160px;object-fit:cover;border-radius:6px;background:#222}}
h2{{font-size:20px;margin:0}} .meta{{color:#9aa6b5}} .tag{{display:inline-block;padding:1px 8px;border-radius:10px;
font-size:13px;margin-right:6px;background:#22303d;color:#9fd3ff}} .tag.kit{{background:#3d2f22;color:#ffcf9f}}
.frames img{{height:90px;border-radius:4px;margin:8px 8px 0 0}} a{{color:#9fd3ff}}
@media(max-width:600px){{article{{grid-template-columns:1fr}}}}
</style>
<main><h1>{title}</h1>
<p class="lead">Levels for Pistol Whip, shared without audio and without any of the game's data. You supply your
own copy of each song; the installer checks it is the right recording, lines it up, and adds the enemy movements
from your own copy of the game. Index for the app: <a href="index.json">index.json</a>.</p>
{items}
</main></html>
'''


def build_index(directory, title='Gunkata levels'):
    """Write index.json and index.html for every packed level directly inside ``directory``."""
    directory = Path(directory)
    levels = []
    # Sorted by folder name and free of dates, so rebuilding an unchanged library changes no byte.
    for path in sorted(directory.iterdir(), key=lambda entry: entry.name):
        if path.name.startswith('.') or not (path / MANIFEST).is_file():
            continue
        manifest = json.loads((path / MANIFEST).read_text(encoding='utf-8'))
        if manifest.get('format') != FORMAT:
            print(f'Skipped {path.name}: sharing format {manifest.get("format")}.', file=sys.stderr)
            continue
        files = manifest['files']
        levels.append({
            'slug': path.name, 'path': path.name + '/', 'manifest': f'{path.name}/{MANIFEST}',
            'title': manifest['title'], 'description': manifest.get('description', ''),
            'song': manifest['song'], 'mapper': manifest.get('mapper', ''),
            'duration_seconds': manifest['duration_seconds'], 'tempo_bpm': manifest.get('tempo_bpm'),
            'difficulties': manifest.get('difficulties', []),
            'requires': manifest.get('requires', []), 'modkit': manifest.get('modkit'),
            'sequences': manifest.get('sequences', []),
            'counts': manifest.get('counts', {}),
            'level': f"{path.name}/{files['level']}", 'level_sha256': files['level_sha256'],
            'level_bytes': files.get('level_bytes'),
            'cover': f"{path.name}/{files['cover']}" if files.get('cover') else None,
            'previews': [f'{path.name}/{name}' for name in files.get('previews', [])],
        })
    index = {'format': FORMAT, 'title': title, 'tool': {'name': TOOL, 'version': TOOL_VERSION}, 'levels': levels}
    (directory / 'index.json').write_bytes((json.dumps(index, indent=1, ensure_ascii=False) + '\n').encode('utf-8'))
    items = []
    for entry in levels:
        e = html.escape
        tags = ''.join(f'<span class="tag kit">{e(name)}</span>' for name in entry['requires']) \
            or '<span class="tag">stock game</span>'
        cover = f'<img class="cover" src="{e(entry["cover"])}" alt="">' if entry['cover'] else '<div></div>'
        frames = ''.join(f'<img src="{e(name)}" alt="" loading="lazy">' for name in entry['previews'])
        song = ' - '.join(part for part in (entry['song'].get('artist'), entry['song'].get('title')) if part)
        items.append(
            f'<article>{cover}<div><h2>{e(entry["title"])}</h2>'
            f'<div class="meta">{e(song)} &middot; {clock(entry["duration_seconds"])} &middot; '
            f'mapped by {e(entry["mapper"] or "unknown")}</div>'
            f'<p>{e(entry["description"])}</p><div>{tags}</div>'
            f'<div class="frames">{frames}</div>'
            f'<p><a href="{e(entry["level"])}">{e(entry["level"].rsplit("/", 1)[-1])}</a> (no audio, no game data) &middot; '
            f'<a href="{e(entry["manifest"])}">manifest</a></p></div></article>')
    page = INDEX_PAGE.format(title=html.escape(title), items='\n'.join(items))
    (directory / 'index.html').write_bytes(page.encode('utf-8'))     # bytes: the same line ends on every system
    return index


# ---------------------------------------------------------------- validate

# Limits for a level folder in a public library. docs/sharing.md lists them with the reasons.
MAX_LEVEL_ZIP_BYTES = 16 * 1024 * 1024      # level.gunkata.zip; the largest level so far is under 1 MiB
MAX_UNPACKED_BYTES = 128 * 1024 * 1024      # sum of the sizes the ZIP's entries unpack to
MAX_ZIP_ENTRIES = 500
MAX_COVER_BYTES = 2 * 1024 * 1024
MAX_PREVIEW_BYTES = 2 * 1024 * 1024         # each
MAX_PREVIEWS = 6
MAX_MANIFEST_BYTES = 256 * 1024
MAX_FOLDER_BYTES = 24 * 1024 * 1024         # everything in the folder
MIN_IMAGE_SIDE, MAX_IMAGE_SIDE = 64, 4096   # pixels, cover and previews
MIN_DURATION_SECONDS, MAX_DURATION_SECONDS = 10.0, 1200.0
DURATION_TOLERANCE_SECONDS = 1.0            # between duration_seconds and the fingerprint's length
MAX_NAME_CHARS = 120                        # title, song title, artist, mapper
MAX_DESCRIPTION_CHARS = 2000

SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
PREVIEW_NAME = re.compile(r'preview-[1-9][0-9]?\.png')
ROOT_FILES = ('index.json', 'index.html', 'README.md', 'LICENSE', 'CONTRIBUTING.md')
AUDIO_EXTENSIONS = frozenset(
    '.ogg .oga .opus .mp3 .mp2 .mpga .wav .wave .flac .m4a .m4b .mp4 .aac .wma .asf .aif .aiff .aifc .ape .wv '
    '.mka .webm .weba .mid .midi .amr .au .snd .caf .ac3 .dts .tta .3gp .mov'.split())
EXECUTABLE_EXTENSIONS = frozenset(
    '.exe .dll .com .scr .msi .bat .cmd .ps1 .vbs .js .jar .apk .so .dylib .sh .py .app .elf .bin .lnk'.split())
AUDIO_MAGIC = ((0, b'OggS', 'Ogg'), (0, b'RIFF', 'RIFF (WAV)'), (0, b'RF64', 'RF64 (WAV)'), (0, b'FORM', 'AIFF'),
               (0, b'fLaC', 'FLAC'), (0, b'ID3', 'MP3 (ID3 tag)'), (4, b'ftyp', 'MPEG-4'),
               (0, b'\x30\x26\xb2\x75\x8e\x66\xcf\x11', 'ASF (WMA)'), (0, b'\x1a\x45\xdf\xa3', 'Matroska or WebM'),
               (0, b'wvpk', 'WavPack'), (0, b'MAC ', "Monkey's Audio"), (0, b'.snd', 'AU'), (0, b'caff', 'CAF'),
               (0, b'#!AMR', 'AMR'), (0, b'MThd', 'MIDI'), (0, b'TTA1', 'TTA'))
EXECUTABLE_MAGIC = ((b'MZ', 'Windows program'), (b'\x7fELF', 'ELF program'), (b'#!', 'script'),
                    (b'\xfe\xed\xfa\xce', 'Mach-O program'), (b'\xfe\xed\xfa\xcf', 'Mach-O program'),
                    (b'\xce\xfa\xed\xfe', 'Mach-O program'), (b'\xcf\xfa\xed\xfe', 'Mach-O program'),
                    (b'\xca\xfe\xba\xbe', 'Mach-O or Java program'), (b'dex\n', 'Android program'),
                    (b'PK\x03\x04', 'ZIP archive'))
PNG_MAGIC = b'\x89PNG\r\n\x1a\n'
TRAILING_COMMA = re.compile(r'"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])', re.DOTALL)

_NUMBER = (int, float)
_TEXT_OR_NONE = (str, type(None))
MANIFEST_SCHEMA = {
    'format': int, 'slug': str, 'title': str, 'description': str,
    'song': {'title': str, 'artist': str}, 'mapper': str,
    'tool': {'name': str, 'version': str},
    'duration_seconds': _NUMBER, 'tempo_bpm': (int, float, type(None)), 'difficulties': [str],
    'audio': {'file': str, 'sample_rate': int, 'channels': int, 'fingerprint': {
        'version': int, 'sample_rate': int, 'hop': int, 'window': int, 'band_edges_hz': [_NUMBER],
        'floor_db': _NUMBER, 'first_onset_seconds': _NUMBER, 'onset_frames': int, 'onset_envelope': str,
        'band_rows': int, 'band_table': str}},
    'requires': [str], 'modkit': (dict, type(None)), 'sequences': [str],
    'counts': {'prop_models': int, 'model_triangles': int, 'placed_triangles': int, 'ground_triangles': int,
               'enemies': dict, 'obstacles': dict},
    'files': {'level': str, 'level_sha256': str, 'level_bytes': int, 'cover': _TEXT_OR_NONE, 'previews': [str]},
}


def _check_schema(value, schema, where, bad):
    """Report every missing key and wrong type under ``value``. Names are dotted paths."""
    if isinstance(schema, dict):
        if not isinstance(value, dict):
            bad('manifest_wrong_type', f'{where or "the manifest"} must be an object.')
            return
        for key, inner in schema.items():
            path = f'{where}.{key}' if where else key
            if key not in value:
                bad('manifest_missing_key', f'{path} is missing.')
            else:
                _check_schema(value[key], inner, path, bad)
    elif isinstance(schema, list):
        if not isinstance(value, list):
            bad('manifest_wrong_type', f'{where} must be a list.')
            return
        for index, item in enumerate(value):
            _check_schema(item, schema[0], f'{where}[{index}]', bad)
    else:
        kinds = schema if isinstance(schema, tuple) else (schema,)
        finite = not isinstance(value, float) or value == value and abs(value) != float('inf')
        if isinstance(value, bool) or not isinstance(value, kinds) or not finite:
            names = ' or '.join('null' if kind is type(None) else {int: 'a whole number', float: 'a number',
                                str: 'text', dict: 'an object'}[kind] for kind in kinds)
            bad('manifest_wrong_type', f'{where} must be {names}.')


def _table_length(text, expected):
    """Bytes a packed fingerprint table unpacks to, reading no more than one past ``expected``."""
    unpacker = zlib.decompressobj()
    data = unpacker.decompress(base64.b64decode(text, validate=True), expected + 1)
    if not unpacker.eof or unpacker.unused_data:
        raise ValueError('it is longer than declared or has bytes after its end')
    return len(data)


def _check_manifest(manifest, folder_name, bad):
    """Everything the manifest can be checked for on its own. The schema has already passed."""
    slug = manifest['slug']
    if not SLUG.fullmatch(slug) or len(slug) > 80:
        bad('bad_slug', f'slug {slug!r} must be lowercase letters, digits and single hyphens, at most 80 long.')
    if slug != folder_name:
        bad('slug_mismatch', f'slug {slug!r} is not the folder name {folder_name!r}.')
    texts = (('title', manifest['title'], MAX_NAME_CHARS), ('description', manifest['description'],
                                                            MAX_DESCRIPTION_CHARS),
             ('song.title', manifest['song']['title'], MAX_NAME_CHARS),
             ('song.artist', manifest['song']['artist'], MAX_NAME_CHARS),
             ('mapper', manifest['mapper'], MAX_NAME_CHARS))
    for name, text, limit in texts:
        if len(text) > limit:
            bad('manifest_value', f'{name} is {len(text)} characters; the limit is {limit}.')
    if not manifest['title'].strip():
        bad('manifest_value', 'title is empty.')
    audio = manifest['audio']
    if not 8000 <= audio['sample_rate'] <= 192000 or not 1 <= audio['channels'] <= 8:
        bad('manifest_value', 'audio.sample_rate or audio.channels is not a plausible value.')
    if manifest['tempo_bpm'] is not None and not 20 <= manifest['tempo_bpm'] <= 400:
        bad('manifest_value', f"tempo_bpm {manifest['tempo_bpm']} is not a plausible tempo.")

    duration = manifest['duration_seconds']
    if not MIN_DURATION_SECONDS <= duration <= MAX_DURATION_SECONDS:
        bad('bad_duration', f'duration_seconds {duration} is outside {MIN_DURATION_SECONDS:g} to '
                            f'{MAX_DURATION_SECONDS:g}.')
    stored = manifest['audio']['fingerprint']
    if (stored['version'], stored['sample_rate'], stored['hop'], stored['window'], stored['band_edges_hz'],
            stored['floor_db']) != (FINGERPRINT_VERSION, SR, HOP, WINDOW, list(BAND_EDGES_HZ), FLOOR_DB):
        bad('unsupported_fingerprint', f'The fingerprint parameters are not those of version {FINGERPRINT_VERSION}.')
    else:
        frames, rows = stored['onset_frames'], stored['band_rows']
        frame_limit = int((MAX_DURATION_SECONDS + DURATION_TOLERANCE_SECONDS) * FRAME_RATE)
        if not 0 < frames <= frame_limit or rows != frames // int(round(COARSE_SECONDS * FRAME_RATE)):
            bad('bad_fingerprint', f'onset_frames {frames} and band_rows {rows} do not describe one recording.')
        else:
            tables = (('onset_envelope', frames), ('band_table', rows * (len(BAND_EDGES_HZ) - 1)))
            for name, expected in tables:
                try:
                    found = _table_length(stored[name], expected)
                except (ValueError, zlib.error) as error:
                    bad('bad_fingerprint', f'{name} does not unpack: {error}.')
                    continue
                if found != expected:
                    bad('bad_fingerprint', f'{name} unpacks to {found} bytes; the manifest declares {expected}.')
            if abs(frames / FRAME_RATE - duration) > DURATION_TOLERANCE_SECONDS:
                bad('bad_duration', f'duration_seconds {duration} does not fit a fingerprint of '
                                    f'{frames / FRAME_RATE:.1f} s.')
        if not 0 <= stored['first_onset_seconds'] <= max(duration, 0):
            bad('bad_fingerprint', 'first_onset_seconds is outside the song.')

    files = manifest['files']
    if files['level'] not in LEVEL_ZIPS:
        bad('bad_file_name', f"files.level is {files['level']!r}; it must be the bare name {LEVEL_ZIP}.")
    if not re.fullmatch(r'[0-9a-f]{64}', files['level_sha256']):
        bad('manifest_value', 'files.level_sha256 is not 64 lowercase hexadecimal digits.')
    if files['cover'] is None:
        bad('no_cover', 'The level has no cover (files.cover is null).')
    elif files['cover'] != 'cover.png':
        bad('bad_file_name', f"files.cover is {files['cover']!r}; it must be cover.png.")
    previews = files['previews']
    if not previews:
        bad('no_preview', 'The level has no preview image (files.previews is empty).')
    if len(previews) > MAX_PREVIEWS or len(set(previews)) != len(previews) \
            or not all(PREVIEW_NAME.fullmatch(name) for name in previews):
        bad('bad_file_name', f'files.previews must be up to {MAX_PREVIEWS} different names like preview-1.png.')

    requires, kit = manifest['requires'], manifest['modkit']
    version = kit.get('game_version') if kit else None
    if requires and not (isinstance(version, str) and version.strip()):
        bad('modkit_mismatch', 'requires is not empty, so modkit.game_version must name a game version.')
    if not requires and kit is not None:
        bad('modkit_mismatch', 'requires is empty, so modkit must be null.')


def png_size(data):
    """(width, height) of a complete PNG. Raises ValueError saying what is wrong with it."""
    if data[:8] != PNG_MAGIC:
        raise ValueError('it does not start as a PNG file')
    offset, size = 8, None
    while True:
        if offset + 12 > len(data):
            raise ValueError('it ends before the end of the image')
        length, kind = struct.unpack_from('>I4s', data, offset)
        end = offset + 12 + length
        if end > len(data):
            raise ValueError('it ends before the end of the image')
        if zlib.crc32(data[offset + 4:end - 4]) != struct.unpack_from('>I', data, end - 4)[0]:
            raise ValueError('a chunk fails its checksum')
        if size is None:
            if kind != b'IHDR' or length != 13:
                raise ValueError('it does not start with an image header')
            size = struct.unpack_from('>II', data, offset + 8)
        offset = end
        if kind == b'IEND':
            break
    if offset != len(data):
        raise ValueError(f'{len(data) - offset} bytes follow the end of the image')
    return size


def sniff_audio(head):
    """Name of the audio container these first bytes belong to, or None."""
    for at, magic, name in AUDIO_MAGIC:
        if head[at:at + len(magic)] == magic:
            return name
    # An MPEG audio frame (MP3, or AAC in ADTS): eleven set bits, then a valid layer, bit rate and sample rate.
    if len(head) >= 3 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[1] & 0x18 != 0x08 \
            and head[2] & 0xF0 != 0xF0 and head[2] & 0x0C != 0x0C:
        return 'MPEG audio'
    return None


def sniff_executable(head):
    for magic, name in EXECUTABLE_MAGIC:
        if head.startswith(magic):
            return name
    return None


def _unsafe_name(name):
    """Why a ZIP entry name must not be unpacked, or None."""
    parts = name.rstrip('/').split('/')
    if not name or name.startswith('/') or '\\' in name or ':' in name:
        return 'is absolute or uses a backslash or colon'
    if any(part in ('', '.', '..') for part in parts):
        return 'leaves or repeats its folder'
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        return 'has a control character'
    return None


def _zip_layout(path, archive):
    """Problems with where the bytes of a ZIP sit: anything that is not an entry ``pack`` would have written.

    A ZIP reader skips bytes before the first entry, between entries, after a compressed
    stream and after the directory, so audio could ride there unseen. ``pack`` leaves none.
    """
    problems = []
    with open(path, 'rb') as file:
        size = file.seek(0, 2)
        position = 0
        for info in sorted(archive.infolist(), key=lambda item: item.header_offset):
            file.seek(info.header_offset)
            header = file.read(30)
            if info.header_offset != position or header[:4] != b'PK\x03\x04':
                problems.append(f'{info.header_offset - position} bytes sit before entry {info.orig_filename!r}')
                if header[:4] != b'PK\x03\x04':
                    return problems
            name_length, extra_length = struct.unpack_from('<HH', header, 26)
            if info.flag_bits & 0x08 or extra_length or info.extra or info.comment:
                problems.append(f'entry {info.orig_filename!r} has a data descriptor, extra field or comment')
            file.seek(name_length + extra_length, 1)
            packed = file.read(info.compress_size)
            if info.compress_type == zipfile.ZIP_STORED:
                complete = info.compress_size == info.file_size
            elif info.compress_type == zipfile.ZIP_DEFLATED:
                unpacker = zlib.decompressobj(-15)
                try:
                    length = len(unpacker.decompress(packed, info.file_size + 1))
                    complete = unpacker.eof and not unpacker.unused_data and length == info.file_size
                except zlib.error:
                    complete = False
            else:
                problems.append(f'entry {info.orig_filename!r} uses a compression other than stored or deflate')
                complete = True
            if not complete:
                problems.append(f'entry {info.orig_filename!r} holds bytes beyond its declared contents')
            position = file.tell()
        file.seek(max(0, size - 22))
        end = file.read(22)
        if end[:4] != b'PK\x05\x06' or len(end) < 22:
            problems.append('the file does not end with an empty-comment ZIP end record')
        else:
            directory_size, directory_at = struct.unpack_from('<II', end, 12)
            if position != directory_at or directory_at + directory_size + 22 != size:
                problems.append('bytes sit between the last entry and the directory, or after it')
    return problems


def _loads_lenient(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Pistol Mix exports can leave trailing commas; "gunkata inspect" accepts them the same way.
        return json.loads(TRAILING_COMMA.sub(lambda found: '' if found[0] == ',' else found[0], text))


def _check_entry(name, data, bad):
    """One file inside the level ZIP: no audio, no program, and only level JSON or PNG images."""
    suffix = Path(name).suffix.lower()
    kind = sniff_audio(data[:16])
    if kind or suffix in AUDIO_EXTENSIONS:
        bad('audio_in_level', f'The level ZIP holds audio: {name!r} '
                              + (f'starts as {kind} data.' if kind else 'has an audio file name.'))
        return
    kind = sniff_executable(data[:16])
    if kind or suffix in EXECUTABLE_EXTENSIONS:
        bad('executable_in_level', f'The level ZIP holds a program or archive: {name!r}'
                                   + (f' starts as a {kind}.' if kind else '.'))
        return
    if suffix == '.png':
        try:
            png_size(data)
        except ValueError as error:
            bad('bad_level_entry', f'{name!r} in the level ZIP is not a clean PNG: {error}.')
    elif suffix == '.pw' or suffix.startswith('.pw_'):
        try:
            parsed = _loads_lenient(data.decode('utf-8-sig'))
            if not isinstance(parsed, (dict, list)):
                raise ValueError('not an object')
        except (ValueError, RecursionError) as error:
            bad('bad_level_entry', f'{name!r} in the level ZIP is not JSON ({type(error).__name__}).')
            return
        bodies = sequence_bodies(parsed)
        if bodies:
            bad('sequence_data_in_level',
                f"{name!r} in the level ZIP holds enemy sequence definitions ({bodies} objects with actions or "
                "timing). They are the game's data: a shared level carries sequence names only. Pack the level "
                'again with the current tool.')
        elif suffix == SEQUENCE_SUFFIX and stub_names(parsed) is None:
            bad('sequence_data_in_level',
                f'{name!r} in the level ZIP is not a list of sequence names: it must be '
                '{"version": ..., "sequences": [{"name": ...}]} and nothing more.')
    else:
        bad('unexpected_entry', f'{name!r} in the level ZIP is neither a .pw level file nor a PNG.')


def _check_level_zip(path, manifest, bad):
    """Open level.gunkata.zip and check its entries. Returns True when "gunkata inspect" may read it."""
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError, ValueError) as error:
        bad('bad_zip', f'{path.name} is not a readable ZIP: {error}.')
        return False
    with archive:
        infos = archive.infolist()
        unpacked = sum(info.file_size for info in infos)
        if len(infos) > MAX_ZIP_ENTRIES or unpacked > MAX_UNPACKED_BYTES:
            bad('zip_too_large', f'{path.name} declares {len(infos)} entries unpacking to {unpacked} bytes; the '
                                 f'limits are {MAX_ZIP_ENTRIES} and {MAX_UNPACKED_BYTES}. Nothing in it was read.')
            return False
        names = [info.orig_filename for info in infos]
        for name in sorted(set(name for name in names if names.count(name) > 1)):
            bad('duplicate_entry', f'The level ZIP has more than one entry named {name!r}.')
        readable = True
        for info in infos:
            name = info.orig_filename
            reason = _unsafe_name(name)
            if reason or (info.external_attr >> 16) & 0o170000 == 0o120000:
                bad('unsafe_entry', f"Entry {name!r} in the level ZIP {reason or 'is a symbolic link'}.")
            if info.is_dir():
                if info.file_size:
                    bad('unexpected_entry', f'Folder entry {name!r} in the level ZIP carries data.')
                continue
            try:
                if info.flag_bits & 0x01:
                    raise zipfile.BadZipFile('it is encrypted')
                data = archive.read(info)
            except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError, OSError) as error:
                bad('bad_zip', f'Entry {name!r} in the level ZIP cannot be read: {error}.')
                readable = False
                continue
            _check_entry(name, data, bad)
        for problem in _zip_layout(path, archive):
            bad('zip_hidden_data', f'{path.name}: {problem}.')
        if not readable:
            return False
        if 'level.pw' not in names:
            bad('not_a_level', 'The level ZIP has no level.pw.')
            return False
        try:
            found = inspect_level(archive)
            song = found['level'].get('songLocation') or 'song.ogg'
            if not isinstance(song, str):
                raise ValueError('songLocation is not text')
        except Exception as error:      # any malformed level file: report it, keep checking other folders
            bad('bad_level', f'The level files cannot be read ({type(error).__name__}: {error}).')
            return False
        if song in names:
            bad('song_in_level', f'The level ZIP still holds its song, {song!r}.')
        if _unsafe_name(song) or '/' in song:
            bad('unsafe_entry', f'songLocation in level.pw is {song!r}; it must be a bare file name.')
        if manifest:
            if manifest['requires'] != found['requires']:
                bad('requires_mismatch', f"requires is {manifest['requires']!r}; the level files give "
                                         f"{found['requires']!r}.")
            mismatched = [name for name, stated, real in (
                ('counts', manifest['counts'], found['counts']),
                ('difficulties', manifest['difficulties'], sorted(found['counts']['enemies'])),
                ('sequences', manifest['sequences'], found['sequences']),
                ('audio.file', manifest['audio']['file'], song)) if stated != real]
            if mismatched:
                bad('metadata_mismatch', f"{', '.join(mismatched)} in the manifest "
                                         f"{'does' if len(mismatched) == 1 else 'do'} not match the level files.")
    return True


def gunkata_command():
    """How to run ``python3 -m gunkata``: (command, environment), or None when the package is not available."""
    root = Path(__file__).resolve().parents[1]
    environment = dict(os.environ)
    if (root / 'gunkata' / '__main__.py').is_file():
        environment['PYTHONPATH'] = os.pathsep.join(filter(None, [str(root), environment.get('PYTHONPATH')]))
    elif importlib.util.find_spec('gunkata') is None:
        return None
    return [sys.executable, '-m', 'gunkata'], environment


def _check_inspect(path, strict, bad, skip):
    """Run ``python3 -m gunkata inspect --json`` on the stripped level, as it is.

    The inspector reads level.pw and the beat files only, so the missing song does not
    matter and nothing is copied or added.
    """
    found = gunkata_command()
    if found is None:
        message = 'The gunkata package is not beside this tool or installed, so "gunkata inspect" did not run.'
        (bad if strict else skip)('inspect_unavailable', message)
        return
    command, environment = found
    try:
        result = _run(command + ['inspect', '--json', str(path.resolve())], env=environment, timeout=300)
        report = json.loads(result.stdout.decode('utf-8', errors='replace')) if result.returncode == 0 else None
    except (subprocess.TimeoutExpired, OSError, ValueError) as error:
        bad('inspect_failed', f'"gunkata inspect" did not finish ({type(error).__name__}).')
        return
    if not isinstance(report, dict):
        reason = result.stderr.decode(errors='replace').strip().splitlines()[-1:] or ['no report']
        bad('inspect_failed', f'"gunkata inspect" refused the level: {reason[0]!r}.')
        return
    for warning in report.get('warnings') or ():
        bad('inspect_failed', f'"gunkata inspect" warns: {str(warning)!r}.')
    if not report.get('scene_name'):
        bad('inspect_failed', '"gunkata inspect" found no scene name in level.pw.')
    if not any(beat.get('targets') for beat in report.get('beat_data') or ()):
        bad('inspect_failed', '"gunkata inspect" found no targets in any beat file.')


def validate_folder(folder, *, strict=False):
    """Check one packed level folder. Returns {'folder', 'slug', 'ok', 'problems', 'skipped'}.

    Every problem is reported, each as {'code', 'message'}. Nothing is written or unpacked to disk.
    """
    folder = Path(folder)
    problems, skipped = [], []
    result = {'folder': str(folder), 'slug': folder.resolve().name, 'ok': False,
              'problems': problems, 'skipped': skipped}

    def bad(code, message):
        problems.append({'code': code, 'message': message})

    def skip(code, message):
        skipped.append({'code': code, 'message': message})

    if folder.is_symlink() or not folder.is_dir():
        bad('not_a_folder', f'{str(folder)!r} is not a folder.')
        return result

    manifest = None
    path = folder / MANIFEST
    if path.is_symlink() or not path.is_file():
        bad('no_manifest', f'There is no {MANIFEST}: this is not a folder written by "pack".')
    elif path.stat().st_size > MAX_MANIFEST_BYTES:
        bad('file_too_large', f'{MANIFEST} is {path.stat().st_size} bytes; the limit is {MAX_MANIFEST_BYTES}.')
    else:
        try:
            manifest = json.loads(path.read_text(encoding='utf-8'))
        except (ValueError, RecursionError) as error:
            bad('bad_manifest_json', f'{MANIFEST} is not JSON ({type(error).__name__}).')
        if manifest is not None:
            before = len(problems)
            _check_schema(manifest, MANIFEST_SCHEMA, '', bad)
            if len(problems) == before and manifest['format'] != FORMAT:
                bad('unsupported_format', f"format is {manifest['format']}; this tool checks format {FORMAT}.")
            if len(problems) != before:
                manifest = None     # checks that read manifest values are left out; file checks still run
            else:
                _check_manifest(manifest, result['slug'], bad)

    listed = [name for name in (manifest['files']['previews'] if manifest else ())
              if PREVIEW_NAME.fullmatch(name)]
    # The one level archive the manifest names: the current name, or the name used before the rename.
    if manifest and manifest['files']['level'] in LEVEL_ZIPS:
        level_name = manifest['files']['level']
    else:
        level_name = next((name for name in LEVEL_ZIPS if (folder / name).is_file()), LEVEL_ZIP)
    expected = {MANIFEST, level_name, 'cover.png', *listed}
    total = 0
    present = set()
    for entry in sorted(folder.iterdir(), key=lambda item: item.name):
        plain = entry.is_file() and not entry.is_symlink()
        total += entry.stat().st_size if plain else 0
        if not plain or entry.name not in expected and not (manifest is None and PREVIEW_NAME.fullmatch(entry.name)):
            bad('unexpected_file', f'{entry.name!r} is not a file "pack" writes or the manifest lists.')
        else:
            present.add(entry.name)
    if total > MAX_FOLDER_BYTES:
        bad('folder_too_large', f'The folder holds {total} bytes; the limit is {MAX_FOLDER_BYTES}.')

    images = [('cover.png', MAX_COVER_BYTES)] + [(name, MAX_PREVIEW_BYTES) for name in sorted(present)
                                                 if PREVIEW_NAME.fullmatch(name)]
    for name, limit in images:
        if name not in present:
            if not manifest or manifest['files']['cover'] is not None:
                bad('missing_file', f'{name} is missing.')
            continue
        size = (folder / name).stat().st_size
        if size > limit:
            bad('file_too_large', f'{name} is {size} bytes; the limit is {limit}.')
            continue
        try:
            width, height = png_size((folder / name).read_bytes())
            if not (MIN_IMAGE_SIDE <= width <= MAX_IMAGE_SIDE and MIN_IMAGE_SIDE <= height <= MAX_IMAGE_SIDE):
                raise ValueError(f'it is {width} x {height} pixels; each side must be {MIN_IMAGE_SIDE} to '
                                 f'{MAX_IMAGE_SIDE}')
        except ValueError as error:
            bad('bad_png', f"{name} is not a usable PNG: {error}.")
    for name in listed:
        if name not in present:
            bad('missing_file', f'{name} is listed in files.previews and is missing.')
    if manifest is None and not any(PREVIEW_NAME.fullmatch(name) for name in present):
        bad('no_preview', 'The folder has no preview image.')

    level = folder / level_name
    if level_name not in present:
        bad('missing_file', f'{level_name} is missing.')
    elif level.stat().st_size > MAX_LEVEL_ZIP_BYTES:
        bad('file_too_large', f'{level_name} is {level.stat().st_size} bytes; the limit is {MAX_LEVEL_ZIP_BYTES}. '
                              'It was not opened.')
    else:
        if manifest:
            if level.stat().st_size != manifest['files']['level_bytes']:
                bad('size_mismatch', f"{level_name} is {level.stat().st_size} bytes; the manifest says "
                                     f"{manifest['files']['level_bytes']}.")
            if sha256_file(level) != manifest['files']['level_sha256']:
                bad('hash_mismatch', f'{level_name} does not match files.level_sha256.')
        if _check_level_zip(level, manifest, bad):
            _check_inspect(level, strict, bad, skip)
    result['ok'] = not problems
    return result


def validate(folders=(), *, all_in=None, strict=False):
    """Check level folders, and with ``all_in`` every folder in a library and the library's own files."""
    problems = []
    folders = [Path(folder) for folder in folders]
    if all_in is not None:
        root = Path(all_in)
        if not root.is_dir():
            raise ShareError('not_a_folder', f'{root} is not a folder.')
        for entry in sorted(root.iterdir(), key=lambda item: item.name):
            if entry.name.startswith('.'):
                continue                    # .git, .github, .gitignore, .nojekyll
            if entry.is_dir() and not entry.is_symlink():
                folders.append(entry)
            elif entry.name not in ROOT_FILES or entry.is_symlink():
                problems.append({'code': 'unexpected_file',
                                 'message': f'{entry.name!r} is neither a level folder nor one of '
                                            f"{', '.join(ROOT_FILES)}."})
    levels = [validate_folder(folder, strict=strict) for folder in folders]
    seen = {}
    for level in levels:
        seen.setdefault(level['slug'], []).append(level['folder'])
    for slug, places in sorted(seen.items()):
        if len(places) > 1:
            problems.append({'code': 'duplicate_slug', 'message': f'{slug!r} was given {len(places)} times.'})
    return {'ok': not problems and all(level['ok'] for level in levels), 'strict': strict,
            'problems': problems, 'levels': levels}


def describe_validation(report):
    lines = [f"  {problem['code']}: {problem['message']}" for problem in report['problems']]
    if lines:
        lines.insert(0, 'FAIL  the library folder')
    for level in report['levels']:
        # A folder name is a stranger's text: one with a line break is shown quoted, so it cannot forge a line.
        name = level['folder'] if level['folder'].isprintable() else repr(level['folder'])
        lines.append(f"{'ok  ' if level['ok'] else 'FAIL'}  {name}")
        lines += [f"  {problem['code']}: {problem['message']}" for problem in level['problems']]
        lines += [f"  skipped {note['code']}: {note['message']}" for note in level['skipped']]
    failed = sum(not level['ok'] for level in report['levels']) + bool(report['problems'])
    lines.append(f"{len(report['levels'])} level folders checked, {failed} failed." if failed
                 else f"{len(report['levels'])} level folders checked, all passed.")
    return lines


# ---------------------------------------------------------------- command line

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--ffmpeg', help='Path to ffmpeg when it is not on PATH.')
    commands = parser.add_subparsers(dest='command', required=True)
    p = commands.add_parser('pack', help='Strip the audio from a built level and describe it.')
    p.add_argument('level', type=Path)
    p.add_argument('outdir', type=Path)
    p.add_argument('--song-title')
    p.add_argument('--artist')
    p.add_argument('--mapper')
    p.add_argument('--slug')
    p.add_argument('--no-previews', action='store_true')
    p.add_argument('--overwrite', action='store_true')
    sequences_help = ('The sequence cache "gunkata setup" wrote (default: $GUNKATA_SEQUENCES, '
                      'else local-data/sequences.json).')
    p.add_argument('--sequences', type=Path, help=sequences_help)
    for name, text in (('install', 'Add your own audio to a shared level.'),
                       ('check', 'Only compare your audio with a shared level; write nothing.')):
        p = commands.add_parser(name, help=text)
        p.add_argument('folder', type=Path)
        if name == 'install':
            p.add_argument('output', type=Path)
            p.add_argument('--overwrite', action='store_true')
        p.add_argument('--audio', type=Path, required=True)
        p.add_argument('--sequences', type=Path, help=sequences_help)
        p.add_argument('--max-offset', type=float, default=DEFAULT_MAX_OFFSET,
                       help=f'Largest start difference to correct, in seconds (default {DEFAULT_MAX_OFFSET:g}).')
        p.add_argument('--json', action='store_true', help='Print JSON lines instead of sentences.')
    p = commands.add_parser('index', help='List every packed level in a folder for static hosting.')
    p.add_argument('directory', type=Path)
    p.add_argument('--title', default='Gunkata levels')
    p = commands.add_parser('validate', help='Check packed level folders before they are published.')
    p.add_argument('folders', type=Path, nargs='*', metavar='FOLDER')
    p.add_argument('--all', type=Path, metavar='DIR', help='Check every folder directly inside DIR, and DIR itself.')
    p.add_argument('--strict', action='store_true',
                   help='Fail when the "gunkata inspect" check cannot run, instead of skipping it.')
    p.add_argument('--json', action='store_true', help='Print one JSON report instead of sentences.')
    args = parser.parse_args(argv)
    as_json = getattr(args, 'json', False)
    try:
        if args.command == 'validate':
            if not args.folders and args.all is None:
                raise ShareError('nothing_to_validate', 'Name at least one level folder, or pass --all DIR.')
            report = validate(args.folders, all_in=args.all, strict=args.strict)
            print(json.dumps(report) if as_json else '\n'.join(describe_validation(report)))
            return 0 if report['ok'] else 1
        if args.command != 'index':
            try:
                import numpy  # noqa: F401
            except ImportError:
                raise ShareError('no_numpy', 'This command needs numpy: python3 -m pip install numpy') from None
        if args.command == 'pack':
            folder = pack(args.level, args.outdir, song_title=args.song_title, artist=args.artist,
                          mapper=args.mapper, slug=args.slug, previews=not args.no_previews,
                          ffmpeg=args.ffmpeg, overwrite=args.overwrite, sequences=args.sequences)
            manifest = json.loads((folder / MANIFEST).read_text(encoding='utf-8'))
            print(f'Packed {folder}')
            print(f"  requires: {', '.join(manifest['requires']) or 'stock game'}")
            print(f"  previews: {len(manifest['files']['previews'])}")
            print(f"  sequences: {len(manifest['sequences'])} named, none carried")
        elif args.command in ('install', 'check'):
            say = (lambda text: print(json.dumps({'progress': text}), flush=True)) if as_json \
                else (lambda text: print(text + '...', flush=True))
            checking = args.command == 'check'
            report = install(args.folder, args.audio, None if checking else args.output,
                             max_offset=args.max_offset, ffmpeg=args.ffmpeg,
                             overwrite=getattr(args, 'overwrite', False), check_only=checking, say=say,
                             sequences=args.sequences)
            print(json.dumps(report) if as_json else '\n'.join(describe(report)))
        else:
            index = build_index(args.directory, args.title)
            print(f"Indexed {len(index['levels'])} levels in {args.directory}")
    except ShareError as error:
        if as_json:
            print(json.dumps({'ok': False, 'code': error.code, 'message': str(error), **error.details}))
        else:
            print(f'Error: {error}', file=sys.stderr)
        return 2
    except (zipfile.BadZipFile, ValueError, KeyError, OSError, zlib.error) as error:
        message = f'{type(error).__name__}: {error}'
        if as_json:
            print(json.dumps({'ok': False, 'code': 'bad_input', 'message': message}))
        else:
            print(f'Error: {message}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
