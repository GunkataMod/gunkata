#!/usr/bin/env python3
"""Share a Pistol Whip level without its song, and put the song back on the player's machine.

    python3 tools/share_level.py pack LEVEL.zip OUTDIR --source-url URL [--level-version 1.0.0] [--index]
    python3 tools/share_level.py set-source FOLDER --source-url URL
    python3 tools/share_level.py previews LEVEL.zip FOLDER [--preview-times S S S] [--stand-ins]
    python3 tools/share_level.py install FOLDER --audio SONG.mp3 OUT.zip [--sequences CACHE.json]
    python3 tools/share_level.py check FOLDER --audio SONG.mp3
    python3 tools/share_level.py index DIR
    python3 tools/share_level.py validate FOLDER [FOLDER...] | --all DIR  [--strict] [--json]

``pack`` writes OUTDIR/<slug>/ with the level minus its audio and minus the game's enemy
sequence definitions (only their names stay), a manifest, the cover and a few preview frames.
``install`` takes the player's own copy of the song, checks that it is the recording the level
was charted to, lines it up with the chart, puts the sequence definitions back from the player's
own sequence cache (``python3 -m gunkata setup --game-file ...``) and writes a ZIP the game imports. ``index`` lists every packed level in a folder for static hosting.
The preview frames show the mod kit's own enemy models at the level's best moments (its densest groups of
enemies and each set piece's peak, chosen from the chart); ``previews`` renders them again for a packed folder
and changes nothing else. ``--preview-times`` names the moments by hand and ``--stand-ins`` keeps the
simulator's plain figures.
A folder may also carry ``poster.jpg``, a 576 x 1024 copy of the cover's picture: ``pack --poster FILE`` writes
it, and without that option ``pack`` uses a poster beside the level that matches the cover (``--no-poster``:
none). Posters need Pillow; without it ``pack`` writes none.
``validate`` checks packed folders before they are published: schema, hashes, sizes, images,
and that no audio, no sequence definition and nothing else unexpected is inside.

The public index and the desktop app carry mod-kit levels only: ``pack --index`` and ``validate --strict``
refuse a stock-game level (one whose ``requires`` is empty). Plain ``pack`` still packs one for local use.
A level's own version (``pack --level-version``, default 1.0.0) is the manifest's ``version``; titles and
slugs carry none.

Every level records where the recording it was charted to can be found (``source``, an https link).
``pack`` takes it as ``--source-url``; ``--no-source`` leaves it out for local use, and ``set-source``
adds it to a packed folder later without the built level. A level may carry its audio beside the level
ZIP only when the submitter declares the right to share it (``pack --include-audio --licence ...``).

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

# 3: adds source (the link to the charted recording), tags, the workout summary, the date added and audio the
# submitter has cleared. 2 was the same without them. 1 carried the game's sequence definitions.
FORMAT = 3                  # a level that needs nothing beyond the kit's base and its own two enemy packs
FORMAT_PACKS = 4            # a level that brings asset packs of its own (docs/packs.md), under packs/<id>/
FORMATS = (FORMAT, FORMAT_PACKS)
TOOL = 'gunkata-share'
TOOL_VERSION = '4.0.0'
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
# The game's own enemy sets. Any other name in level.pw is a set some asset pack has to provide.
STOCK_ENEMY_SETS = ('Normal', 'Robots', 'Outlaws', 'Targets', 'TheWayHome', 'Majesty', 'Skeletons', 'Fantasy')
# The prop materials the kit's base adds. Any other LiveMat_Paint_* or LiveMat_Flat_* name comes from a pack.
KIT_PROP_MATERIALS = {'Flat': ('Red', 'Gold', 'Blue', 'Bone'),
                      'Paint': ('Blue', 'Red', 'Gold', 'Bone', 'Gunmetal', 'Black', 'Green', 'White')}
# ---- asset packs (docs/packs.md): a level's own enemies and materials, as plain data
META_NAME = 'gunkata.pw_meta'       # the entry of a built level that records the packs it needs
PACKS_DIR = 'packs'                 # in a shared folder: packs/<id>/pack.json and the files it lists
KIT_VERSION = '0.10.0'               # the mod kit whose reader checks the packs (modkit/gunkata_modkit.py)
MAX_PACKS = 4                       # packs of its own that one level may bring
MAX_PACKS_BYTES = 8 * 1024 * 1024   # all of them together
PACK_ID = re.compile(r'[a-z0-9]+(?:[.-][a-z0-9]+)*')
PACK_FILE = re.compile(r'(?:[a-z0-9][a-z0-9_-]{0,31}/)?[a-z0-9][a-z0-9_.-]{0,63}')
PACK_DATA_SUFFIXES = ('.mesh',)     # besides pack.json, the only kind of file a shared pack holds
# The kit's own packs: every Gunkata game has them, so they are named and never carried. (modkit/known_builds.json
# is the authority; tests/test_share.py checks that this copy agrees with it.)
BUILTIN_PACKS = (
    {'id': 'gunkata.marines', 'version': '1.0.0', 'sha256': '7ad54a48eb664efe6b6e15753355716ee9774b931cd4656b8f4feca7a58d0466',
     'name': 'Marines', 'author': 'Gunkata', 'enemy_sets': ['Marines'], 'prop_materials': []},
    {'id': 'gunkata.programs', 'version': '1.0.0', 'sha256': '2cdc7cfdfe26657840a679b20225ae0418ede18a0eeec45c565c4d00b8f2cc25',
     'name': 'Programs', 'author': 'Gunkata', 'enemy_sets': ['Programs'], 'prop_materials': []},
)
MODKIT_MATERIAL = re.compile(r'\(DoNotEdit\)LiveMat_(Paint|Flat)_[A-Za-z0-9]+')
# A level's own version: three numbers. A manifest written before levels carried one has no "version".
LEVEL_VERSION = re.compile(r'(?:0|[1-9]\d{0,5})\.(?:0|[1-9]\d{0,5})\.(?:0|[1-9]\d{0,5})')
DEFAULT_LEVEL_VERSION = '1.0.0'
# The public index and the desktop app carry mod-kit levels only (docs/sharing.md, "What the index accepts").
STOCK_LEVEL_MESSAGE = ('This is a stock-game level: it uses nothing the mod kit adds. The public index and the '
                       'Gunkata app carry only levels that need the kit (its enemies, colours or hidden obstacles); '
                       'a plain remix is something players can already make and share with the game\'s own tools. '
                       'Rebuild it as a Gunkata level: "python3 -m gunkata cinematic OUT.zip --track KEY --audio SONG" '
                       'without --stock, with the level using at least one kit feature (docs/worlds.md).')

# Audio hosted beside a level, allowed only with a declaration of the right to share it (docs/sharing.md).
HOSTED_AUDIO_NAMES = {'audio.ogg': ('Ogg Vorbis',), 'audio.opus': ('Ogg Opus',), 'audio.mp3': ('MP3',)}
MAX_AUDIO_BYTES = 12 * 1024 * 1024
MAX_AUDIO_BITS_PER_SECOND = 192_000     # the whole file's bytes over its length
AUDIO_LICENCES = ('own work', 'permission', 'CC0-1.0', 'CC-BY-3.0', 'CC-BY-4.0', 'CC-BY-SA-3.0', 'CC-BY-SA-4.0',
                  'CC-BY-NC-3.0', 'CC-BY-NC-4.0', 'CC-BY-NC-SA-3.0', 'CC-BY-NC-SA-4.0')
MIN_LICENCE_NOTE_CHARS, MAX_LICENCE_NOTE_CHARS = 20, 600
MAX_URL_CHARS = 500
MAX_TAGS = 8
TAG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
DATE = re.compile(r'\d{4}-\d{2}-\d{2}')
FROZEN = bool(getattr(sys, 'frozen', False))
RESOURCES = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))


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


def _ogg_pages(data):
    """(first packet, last granule, complete) of an Ogg file: every byte must belong to a page."""
    first, last, offset = None, -1, 0
    while offset + 27 <= len(data) and data[offset:offset + 4] == b'OggS':
        granule = struct.unpack_from('<q', data, offset + 6)[0]
        segments = data[offset + 26]
        payload = offset + 27 + segments
        end = payload + sum(data[offset + 27:payload])
        if end > len(data):
            break
        if first is None:
            first = data[payload:end]
        if granule >= 0:
            last = max(last, granule)
        offset = end
    return first, last, offset == len(data) and first is not None


_MP3_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
_MP3_KBPS = {True: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
             False: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}


def _mp3_seconds(data):
    """Length of an MP3 (MPEG audio layer III) by walking its frames; None when it is not one throughout."""
    offset = 0
    if data[:3] == b'ID3' and len(data) > 10:
        offset = 10 + ((data[6] & 0x7F) << 21 | (data[7] & 0x7F) << 14 | (data[8] & 0x7F) << 7 | data[9] & 0x7F)
    end = len(data) - (128 if data[-128:-125] == b'TAG' else 0)
    seconds, frames = 0.0, 0
    while offset + 4 <= end:
        head = struct.unpack_from('>I', data, offset)[0]
        version, layer = head >> 19 & 3, head >> 17 & 3
        bitrate, rate = head >> 12 & 15, head >> 10 & 3
        if head >> 21 != 0x7FF or version == 1 or layer != 1 or bitrate in (0, 15) or rate == 3:
            return None
        hertz = _MP3_RATES[version][rate]
        kbps = _MP3_KBPS[version == 3][bitrate]
        samples = 1152 if version == 3 else 576
        offset += samples // 8 * kbps * 1000 // hertz + (head >> 9 & 1)
        seconds += samples / hertz
        frames += 1
    return seconds if frames >= 10 and offset == end else None


def probe_audio(data):
    """(format name, seconds) of a compressed audio file: Ogg Vorbis, Ogg Opus or MP3. Needs no ffmpeg.

    Raises ValueError saying what is wrong when the bytes are anything else, or are not one of
    those from the first byte to the last.
    """
    if data[:4] == b'OggS':
        first, last, complete = _ogg_pages(data)
        if not complete or last <= 0:
            raise ValueError('it is not a complete Ogg stream')
        if first[:7] == b'\x01vorbis' and len(first) >= 16:
            rate = struct.unpack_from('<I', first, 12)[0]
            if not rate:
                raise ValueError('its Vorbis header has no sample rate')
            return 'Ogg Vorbis', last / rate
        if first[:8] == b'OpusHead' and len(first) >= 12:
            return 'Ogg Opus', max(0, last - struct.unpack_from('<H', first, 10)[0]) / 48000
        raise ValueError('it is an Ogg file with neither Vorbis nor Opus in it')
    seconds = _mp3_seconds(data)
    if seconds is None:
        raise ValueError('it is not Ogg Vorbis, Ogg Opus or MP3 (uncompressed and lossless audio are not accepted)')
    return 'MP3', seconds


def source_problem(source):
    """Why ``source`` is not a usable link record, or None. No network is used."""
    from urllib.parse import urlsplit
    if not isinstance(source, dict):
        return 'source must be an object with "kind" and "url"'
    if set(source) - {'kind', 'url', 'start_offset_hint'}:
        return 'source has keys other than kind, url and start_offset_hint'
    if source.get('kind') != 'link':
        return 'source.kind must be "link"'
    url = source.get('url')
    if not isinstance(url, str) or not url or len(url) > MAX_URL_CHARS:
        return f'source.url must be text of at most {MAX_URL_CHARS} characters'
    if any(ord(character) <= 32 or ord(character) == 127 for character in url):
        return 'source.url contains a space or control character'
    try:
        parts = urlsplit(url)
        host = parts.hostname or ''
        parts.port
    except ValueError:
        return 'source.url is not a well-formed address'
    if parts.scheme != 'https':
        return 'source.url must start with https://'
    if parts.username or parts.password:
        return 'source.url must not carry a user name or password'
    if '.' not in host.strip('.') or not re.fullmatch(r'[a-z0-9.-]+', host):
        return 'source.url has no proper host name'
    hint = source.get('start_offset_hint')
    if hint is not None and (isinstance(hint, bool) or not isinstance(hint, (int, float)) or hint != hint
                             or not -600 <= hint <= 600):
        return 'source.start_offset_hint must be a number of seconds between -600 and 600'
    return None


MAX_BACKUP_SOURCES = 5
MAX_RELEASE_CHARS = 200
MAX_RELEASE_NOTES_CHARS = 1000     # the app's library::MAX_RELEASE_NOTES


def release_problem(release):
    """Why the optional ``release`` note (which release of the song: an album, a year) is not usable, or None."""
    if not isinstance(release, str) or not release.strip() or len(release) > MAX_RELEASE_CHARS:
        return f'release must be text of 1 to {MAX_RELEASE_CHARS} characters'
    if any(ord(character) < 32 or ord(character) == 127 for character in release):
        return 'release contains a control character'
    return None


def release_notes_problem(notes):
    """Why the optional ``release_notes`` (what changed in this version of the level, which parts to try again) are
    not usable, or None. Line breaks are allowed; other control characters are not."""
    if not isinstance(notes, str) or not notes.strip() or len(notes) > MAX_RELEASE_NOTES_CHARS:
        return f'release_notes must be text of 1 to {MAX_RELEASE_NOTES_CHARS} characters'
    if any((ord(character) < 32 and character != '\n') or ord(character) == 127 for character in notes):
        return 'release_notes contains a control character other than a line break'
    return None


def updated_problem(updated):
    """Why the optional ``updated`` (the day this version of the level was published, YYYY-MM-DD) is not usable, or None."""
    if not isinstance(updated, str) or not DATE.fullmatch(updated):
        return 'updated must be a date as YYYY-MM-DD'
    try:
        import datetime
        datetime.date.fromisoformat(updated)
    except ValueError:
        return f'updated is not a real date: {updated}'
    return None


def clean_updated(updated):
    """``--updated`` as written into a manifest; today's date when not given."""
    if updated is None:
        import datetime
        return datetime.date.today().isoformat()
    updated = str(updated).strip()
    problem = updated_problem(updated)
    if problem:
        raise ShareError('bad_date', problem + '.')
    return updated


def clean_release_notes(notes):
    """``--release-notes`` as written into a manifest: trimmed, Windows line breaks made plain; None for none."""
    if notes is None:
        return None
    notes = notes.replace('\r\n', '\n').strip()
    if not notes:
        return None
    problem = release_notes_problem(notes)
    if problem:
        raise ShareError('bad_release_notes', problem + '.')
    return notes


def backup_sources_problem(backups, source=None):
    """Why the optional ``backup_sources`` list is not usable, or None.

    Each entry is a link record exactly like ``source`` (the primary). They are other uploads of the same
    recording, for players the primary is blocked for. The fingerprint, not the link, decides that a fetched
    file is the right recording.
    """
    if not isinstance(backups, list):
        return 'backup_sources must be a list of links'
    if not backups:
        return 'backup_sources is empty: leave it out instead'
    if len(backups) > MAX_BACKUP_SOURCES:
        return f'backup_sources holds {len(backups)} links; at most {MAX_BACKUP_SOURCES}'
    if source is None:
        return 'backup_sources needs a primary source link'
    seen = {source.get('url')} if isinstance(source, dict) else set()
    for number, backup in enumerate(backups, 1):
        problem = source_problem(backup)
        if problem:
            return f'backup link {number}: ' + problem.replace('source.', '').replace('source ', 'it ')
        if backup['url'] in seen:
            return f'backup link {number} repeats a link already given ({backup["url"]})'
        seen.add(backup['url'])
    return None


def parse_backup_url(text):
    """``"URL"`` or ``"URL SECONDS"`` (the start-offset hint for that upload) as (url, hint or None)."""
    parts = (text or '').split()
    if len(parts) == 2:
        try:
            return parts[0], float(parts[1])
        except ValueError:
            pass
    if len(parts) != 1:
        raise ShareError('bad_source', f'{text!r}: give a backup link as "https://..." or "https://... SECONDS".')
    return parts[0], None


def make_backup_sources(entries, source):
    """The manifest's ``backup_sources`` from (url, hint) pairs or "URL [SECONDS]" text, checked; None when empty."""
    backups = []
    for entry in entries or ():
        url, hint = parse_backup_url(entry) if isinstance(entry, str) else entry
        backup = {'kind': 'link', 'url': (url or '').strip()}
        if hint is not None:
            backup['start_offset_hint'] = float(hint)
        backups.append(backup)
    if not backups:
        return None
    problem = backup_sources_problem(backups, source)
    if problem:
        raise ShareError('bad_source', f'{problem}. A backup link is another upload of the exact recording the '
                         'level was charted to.')
    return backups


def make_source(url, start_offset_hint=None):
    """The manifest's ``source`` for a link, checked. Raises ShareError('bad_source')."""
    source = {'kind': 'link', 'url': (url or '').strip()}
    if start_offset_hint is not None:
        source['start_offset_hint'] = float(start_offset_hint)
    problem = source_problem(source)
    if problem:
        raise ShareError('bad_source', f'{problem}. Give the https link where the exact recording the level was '
                         'charted to can be found.')
    return source


def workout_summary(beats, seconds):
    """What a chart asks of the body, per minute, from a level's beat data.

    A squat is a moment with a bar to duck under; a lean is a moment with a pillar on one side;
    a strike is a shield guard (the enemy that has to be hit by hand). ``intensity`` is one number
    for sorting: squats count double.
    """
    squats = leans = strikes = 0
    for beat in beats:
        things = [item for item in list(beat.get('obstacles') or ()) + list(beat.get('dynamicObstacles') or ())
                  if isinstance(item, dict)]
        squats += any(item.get('type') and item.get('type') != 'Sidestep' for item in things)
        sides = set()
        for item in things:
            if item.get('type') == 'Sidestep':
                placement = str(item.get('placement', ''))
                try:
                    x = float(str(item['localOffset']).split(',')[0]) if 'localOffset' in item else \
                        (-1 if 'Left' in placement else 1 if 'Right' in placement else 0)
                except ValueError:
                    x = 0
                sides.add('right' if x < 0 else 'left' if x > 0 else 'either')
        leans += len(sides) == 1
        strikes += sum(1 for target in beat.get('targets') or ()
                       if isinstance(target, dict) and target.get('enemyType') == 'Shield')
    minutes = max(seconds, 1.0) / 60
    per_minute = [round(count / minutes, 1) for count in (squats, leans, strikes)]
    return {'squats_per_minute': per_minute[0], 'leans_per_minute': per_minute[1],
            'strikes_per_minute': per_minute[2],
            'intensity': round(2 * per_minute[0] + per_minute[1] + per_minute[2], 1)}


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
            'or, with Pistol Whip on Steam (1.6.0.3), from the game folder:\n'
            '  .venv/bin/python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 sequences "/path/to/Pistol Whip" local-data/sequences.json\n'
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


# ---------------------------------------------------------------- asset packs

def pack_reader():
    """The mod kit's own pack reader (modkit/kit/packs.py), or None when the kit is not beside this tool.

    It is the one reader of packs: strict, data only, and it executes nothing. It needs numpy."""
    kit = RESOURCES.parent / 'modkit' / 'kit'
    if not FROZEN:
        if not (kit / 'packs.py').is_file():
            return None
        if str(kit) not in sys.path:
            sys.path.insert(0, str(kit))
    try:
        reader = importlib.import_module('packs')
    except ImportError:
        return None
    return reader if hasattr(reader, 'PackError') and hasattr(reader, 'load') else None


def read_pack(path, name=None):
    """A pack folder read and checked by the kit's reader. Raises ShareError `bad_pack`, or
    `pack_validator_unavailable` when the kit is not here."""
    reader = pack_reader()
    if reader is None:
        raise ShareError('pack_validator_unavailable', 'This level brings an asset pack, and packs are checked with the mod '
                         "kit's reader (modkit/kit/packs.py, with numpy), which is not beside this tool.")
    try:
        return reader.load(str(path), kit_version=KIT_VERSION, game_version=MODKIT_GAME_VERSION,
                           builtin_hashes={entry['sha256'] for entry in BUILTIN_PACKS})
    except reader.PackError as error:
        raise ShareError('bad_pack', f'The pack {name or Path(path).name} is not one the mod kit accepts: {error} '
                                     f'({error.code}).', pack=name or Path(path).name, pack_error=error.code) from error


def builtin_pack(record):
    """The kit's own pack a record names by id, version and sha256, or None."""
    for entry in BUILTIN_PACKS:
        if all(record.get(key) == entry[key] for key in ('id', 'version', 'sha256')):
            return entry
    return None


def level_packs(archive):
    """The packs a built level says it needs: [{'id', 'version', 'sha256', ...}] from its gunkata.pw_meta, [] without."""
    if META_NAME not in archive.namelist():
        return []
    try:
        listed = _json(archive, META_NAME)['requires']['packs']
        ok = isinstance(listed, list) and all(
            isinstance(entry, dict) and isinstance(entry.get('id'), str) and PACK_ID.fullmatch(entry['id'])
            and isinstance(entry.get('version'), str) and LEVEL_VERSION.fullmatch(entry['version'])
            and isinstance(entry.get('sha256'), str) and re.fullmatch(r'[0-9a-f]{64}', entry['sha256'])
            for entry in listed)
    except (ValueError, KeyError, TypeError):
        ok = False
    if not ok or len({entry['id'] for entry in listed}) != len(listed):
        raise ShareError('bad_level', f'{META_NAME} does not list the level\'s packs as '
                                      '{"requires": {"packs": [{"id", "version", "sha256"}]}}.')
    return [{'id': entry['id'], 'version': entry['version'], 'sha256': entry['sha256']} for entry in listed]


def pack_record(pack, slug_path=None, preview=None):
    """A manifest's entry for a pack of the level's own, from the pack as the kit read it."""
    return {'id': pack.id, 'version': pack.version, 'sha256': pack.sha256, 'name': pack.name, 'author': pack.author,
            'license': pack.license, 'description': getattr(pack, 'description', '') or '', 'builtin': False,
            'enemy_sets': list(pack.provides['enemy_sets']), 'prop_materials': list(pack.provides['prop_materials']),
            'path': slug_path, 'bytes': int(pack.bytes), 'triangles': int(pack.triangles), 'preview': preview}


def builtin_record(entry):
    return {'id': entry['id'], 'version': entry['version'], 'sha256': entry['sha256'], 'name': entry['name'],
            'author': entry['author'], 'builtin': True, 'enemy_sets': list(entry['enemy_sets']),
            'prop_materials': list(entry['prop_materials']), 'path': None, 'bytes': None, 'triangles': None,
            'preview': None}


def pack_preview_name(pack_id):
    return f'pack-{pack_id}.png'


def pack_preview(pack_folder, output):
    """Draw every enemy of a pack with tools/enemy_models.py (the simulator's own models). True when it was drawn."""
    script = RESOURCES / 'enemy_models.py'
    if not script.is_file():
        return False
    try:
        sys.path.insert(0, str(script.parent))
        spec = importlib.util.spec_from_file_location('gunkata_enemy_models', script)
        module = sys.modules.get('gunkata_enemy_models') or importlib.util.module_from_spec(spec)
        if 'gunkata_enemy_models' not in sys.modules:
            sys.modules['gunkata_enemy_models'] = module
            spec.loader.exec_module(module)
        module.pack_sheet(pack_folder, output)
        return True
    except Exception as error:          # like the frames: a picture must not stop a pack
        sys.modules.pop('gunkata_enemy_models', None)
        print(f'No preview of the pack ({type(error).__name__}: {error}).', file=sys.stderr)
        return False
    finally:
        if sys.path and sys.path[0] == str(script.parent):
            sys.path.pop(0)


def gather_packs(needed, packs_dir):
    """The packs a level needs, found and checked before anything is written.

    -> [(manifest record, kit Pack or None for one of the kit's own, {file name: bytes})]"""
    out, loaded, total = [], [], 0
    for record in needed:
        own = builtin_pack(record)
        if own:
            out.append((builtin_record(own), None, {}))
            continue
        folder = Path(packs_dir) / record['id'] if packs_dir else None
        if folder is None or not (folder / 'pack.json').is_file():
            raise ShareError('missing_pack', f"This level needs the enemy pack {record['id']} {record['version']}, and it is not at "
                             f"{folder or 'hand'}. The level builder writes a level's packs beside the ZIP, in a folder named like "
                             'it with ".packs" in place of ".zip": keep the two together, or name the folder with --packs-dir.',
                             pack=record['id'])
        pack = read_pack(folder, record['id'])
        if (pack.id, pack.version, pack.sha256) != (record['id'], record['version'], record['sha256']):
            raise ShareError('pack_mismatch', f"The pack at {folder} is {pack.id} {pack.version} ({pack.sha256[:12]}), not the "
                             f"{record['id']} {record['version']} ({record['sha256'][:12]}) the level was built with. Build the "
                             'level again, or put the pack it was built with back.', pack=record['id'])
        files = pack_reader().read_files(str(folder))
        total += sum(len(data) for data in files.values())
        loaded.append(pack)
        out.append((pack_record(pack, f'{PACKS_DIR}/{pack.id}'), pack, files))
    if len(loaded) > MAX_PACKS or total > MAX_PACKS_BYTES:
        raise ShareError('packs_too_large', f'The level brings {len(loaded)} packs of {total} bytes in all; a level may bring '
                         f'{MAX_PACKS} packs and {MAX_PACKS_BYTES} bytes.')
    if loaded:
        reader = pack_reader()
        try:
            reader.check_together(loaded)
        except reader.PackError as error:
            raise ShareError('pack_collision', f'The level\'s packs cannot go into one game: {error}.') from error
    return out


def provided_by(packs):
    """The `requires` features a level's packs satisfy."""
    return ({f'enemySet:{name}' for entry in packs for name in entry.get('enemy_sets', ())}
            | {f'material:{name}' for entry in packs for name in entry.get('prop_materials', ())})


def catalogue(library, skip_slug=None, scan=False):
    """The packs a library already holds, for the collision rule: [{'id','version','sha256','enemy_sets',
    'prop_materials','levels'}]. `library` is a folder of packed levels or an index.json (a path, or its parsed
    contents); `scan` reads the folder's manifests even when it has an index.json. The level `skip_slug` is left
    out: a level may replace its own packs."""
    entries = {}

    def add(slug, pack):
        if pack.get('builtin') or slug == skip_slug:
            return
        key = (pack.get('id'), pack.get('version'), pack.get('sha256'))
        found = entries.setdefault(key, {'id': key[0], 'version': key[1], 'sha256': key[2],
                                         'enemy_sets': list(pack.get('enemy_sets') or ()),
                                         'prop_materials': list(pack.get('prop_materials') or ()), 'levels': []})
        found['levels'].append(slug)

    if isinstance(library, dict):
        index = library
    else:
        library = Path(library)
        if library.is_dir() and (scan or not (library / 'index.json').is_file()):
            index = None
            for path in sorted(library.iterdir(), key=lambda entry: entry.name):
                try:
                    manifest = json.loads((path / MANIFEST).read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                for pack in manifest.get('packs') or () if isinstance(manifest, dict) else ():
                    if isinstance(pack, dict):
                        add(path.name, pack)
        else:
            path = library / 'index.json' if library.is_dir() else library
            try:
                index = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError) as error:
                raise ShareError('bad_index', f'{path} cannot be read as a library index ({error}).') from error
    if index is not None:
        if not isinstance(index, dict) or not isinstance(index.get('levels'), list):
            raise ShareError('bad_index', 'The library index has no list of levels.')
        for level in index['levels']:
            for pack in (level.get('packs') or ()) if isinstance(level, dict) else ():
                if isinstance(pack, dict):
                    add(level.get('slug'), pack)
    return sorted(entries.values(), key=lambda entry: (str(entry['id']), str(entry['version']), str(entry['sha256'])))


def collisions(packs, held):
    """Why a level's own packs cannot join a library that holds `held` (from `catalogue`). -> [messages]

    A pack id belongs to one version and one hash, and an enemy set or prop material name to one pack: the game
    holds every installed level's packs at once, and two packs that share a name cannot be in one game. The
    same pack (id, version and sha256 all equal) may be brought by any number of levels."""
    out = []
    for pack in packs:
        if pack.get('builtin'):
            continue
        for other in held:
            where = ', '.join(str(slug) for slug in other['levels'])
            same = (pack['id'], pack['version'], pack['sha256']) == (other['id'], other['version'], other['sha256'])
            if same:
                continue
            if pack['id'] == other['id']:
                out.append(f"the pack id {pack['id']} is already in the library as version {other['version']} "
                           f"({str(other['sha256'])[:12]}, used by {where}); this level brings version {pack['version']} "
                           f"({pack['sha256'][:12]}). Use that exact pack, or give yours another id")
                continue
            for kind, key in (('enemy set', 'enemy_sets'), ('prop material', 'prop_materials')):
                for name in sorted(set(pack.get(key) or ()) & set(other.get(key) or ())):
                    out.append(f"the {kind} name {name!r} already belongs to the pack {other['id']} (used by {where}). "
                               'Choose another name')
    return out


def inspect_level(archive):
    """Read what the manifest reports from an open level ZIP."""
    names = set(archive.namelist())
    if 'level.pw' not in names:
        raise ShareError('not_a_level', 'This ZIP has no level.pw, so it is not a Pistol Whip level.')
    level = _json(archive, 'level.pw')
    requires = []
    if level.get('obstacleSet') in MODKIT_OBSTACLE_SETS:
        requires.append(f"obstacleSet:{level['obstacleSet']}")
    enemy_set = level.get('enemySet')
    if isinstance(enemy_set, str) and enemy_set and enemy_set not in STOCK_ENEMY_SETS:
        requires.append(f'enemySet:{enemy_set}')        # the kit's Marines or Programs, or a set from a pack
    art_names = [name for name in names if name.endswith('.pw_art')]
    families = set()
    materials = set()
    prop_triangles = {}
    placed = 0
    for name in art_names:
        text = archive.read(name).decode('utf-8-sig')
        for match in MODKIT_MATERIAL.finditer(text):
            families.add(match.group(1))
            if match.group(0).rsplit('_', 1)[-1] not in KIT_PROP_MATERIALS[match.group(1)]:
                materials.add(match.group(0))           # not one of the kit's twelve: a pack's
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
    requires += [f'material:{name}' for name in sorted(materials)]
    ground = 0
    enemies = {}
    obstacles = {}
    sequences = []
    first_beats = None
    for name in sorted(names):
        if name.endswith(SEQUENCE_SUFFIX):
            listed = _json(archive, name).get('sequences', ())
            sequences += [entry['name'] for entry in listed if entry['name'] not in sequences]
        elif name.endswith('.pw_geo'):
            ground += sum(len(chunk.get('tris', ())) // 3 for chunk in _json(archive, name).get('chunkData', ()))
        elif name.endswith('.pw_beat'):
            difficulty = name.split('/')[0] if '/' in name else level.get('difficulty', 'Normal')
            beats = _json(archive, name).get('beatData', ())
            if first_beats is None:
                first_beats = beats
            enemies[difficulty] = sum(len(beat.get('targets', ())) for beat in beats)
            obstacles[difficulty] = sum(len(beat.get('obstacles', ())) + len(beat.get('dynamicObstacles', ()))
                                        for beat in beats)
    return {
        'level': level, 'requires': requires, 'sequences': sequences, 'beats': first_beats or (),
        'packs': level_packs(archive),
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


PREVIEW_SIZE = (960, 540)
PREVIEW_FOV = 72        # narrower than the simulator's 94 degrees: enemies and set pieces fill more of a small picture


def preview_frames(level_zip, folder, duration, count=3, *, times=None, enemy_models=True, packs=None):
    """Render frames with tools/preview_scene.py when it and Pillow are available. Returns file names.

    The frames are the level's advertisement in the library, so they differ from design-time renders: enemies
    are drawn with the mod kit's own models (a plain grey figure for a level on the game's stock enemies), the
    moments are the ones preview_scene.preview_moments picks from the chart (the densest groups of enemies and
    each set piece's peak) unless `times` gives them, and the red collider boxes are left out when the level
    hides the game's obstacles. enemy_models=False keeps the amber stand-ins."""
    script = RESOURCES / 'preview_scene.py'
    if not script.is_file():
        return []
    try:
        sys.path.insert(0, str(script.parent))
        spec = importlib.util.spec_from_file_location('gunkata_preview_scene', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # Enemies of the level's own packs are drawn from the packs: beside the ZIP, or the folders given.
        scene = module.Scene(level_zip, encounters=True, enemy_models=enemy_models, packs=packs)
        scene.show_colliders = scene.level.get('obstacleSet') != 'Hidden'
        if times is None:
            times = module.preview_moments(scene, count, fov=PREVIEW_FOV)
        names = []
        for index, at in enumerate(times):
            frame, _ = module.render(scene, min(max(float(at), 0.0), duration), PREVIEW_SIZE, eye_x=0, eye_y=1.65,
                                     speed=3.0, fov=PREVIEW_FOV)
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


def repreview(level_zip, folder, *, times=None, enemy_models=True, count=3):
    """Render a packed level's preview frames again from the level it was packed from, and nothing else:
    the shared level, its hashes and the rest of the manifest stay as they are. Returns the file names."""
    folder = Path(folder)
    manifest = read_manifest(folder)
    with zipfile.ZipFile(level_zip) as archive:
        level = json.loads(archive.read('level.pw'))
    if level.get('sceneDisplayName') != manifest['title']:
        raise ShareError('wrong_level', f"{Path(level_zip).name} is \"{level.get('sceneDisplayName')}\", "
                                        f"and {folder.name} holds \"{manifest['title']}\". Choose the level it was packed from.")
    with tempfile.TemporaryDirectory() as scratch:
        frames = preview_frames(level_zip, Path(scratch), float(level['songLength']), count,
                                times=times, enemy_models=enemy_models)
        if not frames:
            raise ShareError('no_preview', 'No preview frame could be rendered (the reason is printed above).')
        for old in folder.glob('preview-*.png'):
            old.unlink()
        for name in frames:
            shutil.copyfile(Path(scratch) / name, folder / name)
    if manifest['files'].get('previews') != frames:
        manifest['files']['previews'] = frames
        write_manifest(folder, manifest)
    return frames


# ---------------------------------------------------------------- pack

def hosted_audio(data, seconds):
    """Check audio that is to be hosted beside a level: (file name, problems).

    ``problems`` is a list of (code, message). The rules are the ones ``validate`` enforces.
    """
    problems = []
    try:
        kind, length = probe_audio(data)
    except ValueError as error:
        return None, [('bad_audio_file', f'The audio is not accepted: {error}.')]
    name = next(name for name, kinds in HOSTED_AUDIO_NAMES.items() if kind in kinds)
    if len(data) > MAX_AUDIO_BYTES:
        problems.append(('audio_too_large', f'The audio is {len(data)} bytes; the limit is {MAX_AUDIO_BYTES}.'))
    rate = len(data) * 8 / max(length, 0.001)
    if rate > MAX_AUDIO_BITS_PER_SECOND:
        problems.append(('audio_bitrate', f'The audio averages {rate / 1000:.0f} kbit/s; the limit is '
                                          f'{MAX_AUDIO_BITS_PER_SECOND // 1000}.'))
    if abs(length - seconds) > DURATION_TOLERANCE_SECONDS:
        problems.append(('audio_duration', f'The audio runs {length:.1f} s; the manifest says {seconds:.1f} s.'))
    return name, problems


def licence_problem(licence, note):
    """Why a declaration of the right to share audio is not acceptable, or None."""
    if licence not in AUDIO_LICENCES:
        return f"audio.licence must be one of: {', '.join(AUDIO_LICENCES)}"
    if not isinstance(note, str) or not MIN_LICENCE_NOTE_CHARS <= len(note.strip()) <= MAX_LICENCE_NOTE_CHARS:
        return (f'audio.licence_note must say in a sentence why you may share this recording '
                f'({MIN_LICENCE_NOTE_CHARS} to {MAX_LICENCE_NOTE_CHARS} characters)')
    return None


def clean_tags(tags):
    """Tags as the manifest stores them: lowercase words joined by hyphens, no repeats."""
    cleaned = []
    for tag in tags or ():
        tag = re.sub(r'[^a-z0-9]+', '-', str(tag).lower()).strip('-')[:24].strip('-')
        if tag and tag not in cleaned:
            cleaned.append(tag)
    if len(cleaned) > MAX_TAGS:
        raise ShareError('bad_tags', f'A level takes at most {MAX_TAGS} tags.')
    return cleaned


# The optional larger poster: the same picture as the 180 x 320 cover, as a 576 x 1024 JPEG (docs/sharing.md).
POSTER_NAME = 'poster.jpg'
POSTER_SIZE = (576, 1024)
POSTER_QUALITY = 88                 # lowered in steps only when a picture would pass MAX_POSTER_BYTES
POSTER_RATIO_TOLERANCE = 0.02       # pack crops nothing: it refuses a picture further than this from 9:16
COVER_SIZE = (180, 320)             # gunkata/cover.py SIZE, the cover tools/make_cover.py reduces a poster to
# Mean absolute difference per channel (0 to 255) between a poster found beside the ZIP, reduced as
# tools/make_cover.py reduces it, and the ZIP's cover.png. Measured: 0.0 for each of the nine posters against its
# own cover from its 1152 x 2048 master, 1.4 to 2.2 from the 576 x 1024 poster.jpg pack writes; 32.8 for the closest two
# different levels.
POSTER_MATCH = 6.0


def _pillow():
    try:
        from PIL import Image
    except ImportError:
        return None
    return Image


def _as_cover(image):
    """A picture reduced to a cover as tools/make_cover.py image_cover reduces it: centre-cropped to 9:16,
    reduced to 180 x 320 with LANCZOS, lightly sharpened when the crop is more than twice as wide."""
    from PIL import Image, ImageFilter

    image = image.convert('RGB')
    width, height = image.size
    if width * COVER_SIZE[1] > height * COVER_SIZE[0]:          # too wide: trim the sides
        keep = round(height * COVER_SIZE[0] / COVER_SIZE[1])
        image = image.crop(((width - keep) // 2, 0, (width - keep) // 2 + keep, height))
    else:                                                        # too tall: trim top and bottom
        keep = round(width * COVER_SIZE[1] / COVER_SIZE[0])
        image = image.crop((0, (height - keep) // 2, width, (height - keep) // 2 + keep))
    cover = image.resize(COVER_SIZE, Image.LANCZOS)
    if image.width > 2 * COVER_SIZE[0]:
        cover = cover.filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=1))
    return cover


def poster_difference(candidate, cover):
    """How far a poster, reduced to a cover, is from the cover (PNG bytes): mean absolute difference per channel."""
    from PIL import Image, ImageChops, ImageStat

    with Image.open(candidate) as source:
        reduced = _as_cover(source)
    with Image.open(io.BytesIO(cover)) as source:
        target = source.convert('RGB')
    if target.size != COVER_SIZE:
        target = target.resize(COVER_SIZE, Image.LANCZOS)
    return sum(ImageStat.Stat(ImageChops.difference(reduced, target)).mean) / 3


def poster_candidates(level_zip):
    """Where pack looks for a poster: Name.poster.png and Name.poster.jpg beside Name.zip, then every PNG in
    posters/ beside it (where tools/make_poster.py writes the masters)."""
    level_zip = Path(level_zip)
    found = [level_zip.with_name(level_zip.stem + '.poster' + suffix) for suffix in ('.png', '.jpg')]
    shelf = level_zip.parent / 'posters'
    if shelf.is_dir():
        found += sorted(path for path in shelf.iterdir() if path.suffix.lower() == '.png')
    return [path for path in found if path.is_file() and not path.is_symlink()]


def find_poster(level_zip, cover):
    """The poster beside a built level that is the same picture as its cover.

    Returns (path, difference), or (None, a sentence saying why none was used)."""
    if not cover:
        return None, 'the level has no cover to compare a poster with'
    if _pillow() is None:
        return None, 'not looked for: Pillow is not installed (python3 -m pip install Pillow)'
    scored = []
    for path in poster_candidates(level_zip):
        try:
            scored.append((poster_difference(path, cover), path.name, path))
        except (OSError, ValueError):
            continue                    # not an image Pillow reads: not a poster
    if not scored:
        return None, 'none found beside the level'
    difference, name, path = min(scored)
    if difference >= POSTER_MATCH:
        return None, (f'none of {len(scored)} found is the picture on the cover (closest: {name}, '
                      f'difference {difference:.1f}; a match is under {POSTER_MATCH:g})')
    return path, difference


def make_poster(path):
    """poster.jpg's bytes from a PNG or JPEG near 9:16: resized to 576 x 1024, baseline JPEG, no metadata."""
    Image = _pillow()
    if Image is None:
        raise ShareError('no_pillow', '--poster needs Pillow to resize the picture: python3 -m pip install Pillow')
    path = Path(path)
    try:
        with Image.open(path) as source:
            kind = source.format
            image = source.convert('RGB')
    except (OSError, ValueError) as error:
        raise ShareError('bad_poster', f'{path.name} is not a picture that can be read ({error}).') from None
    if kind not in ('PNG', 'JPEG'):
        raise ShareError('bad_poster', f'{path.name} is {kind}; the poster must be a PNG or a JPEG.')
    width, height = image.size
    if abs(height * 9 / (width * 16) - 1) > POSTER_RATIO_TOLERANCE:
        raise ShareError('bad_poster', f'{path.name} is {width} x {height} pixels, not portrait 9:16 (within '
                                       f'{POSTER_RATIO_TOLERANCE:.0%}). pack crops nothing: give it a 9:16 picture, '
                                       'such as 1152 x 2048.')
    image = image.resize(POSTER_SIZE, Image.LANCZOS)
    for quality in (POSTER_QUALITY, 80, 72, 64):
        out = io.BytesIO()
        image.save(out, 'JPEG', quality=quality, optimize=True, progressive=False)
        if out.tell() <= MAX_POSTER_BYTES:
            return out.getvalue()
    raise ShareError('bad_poster', f'{path.name} does not fit in {MAX_POSTER_BYTES} bytes as a {POSTER_SIZE[0]} x '
                                   f'{POSTER_SIZE[1]} JPEG.')


def pack(level_zip, outdir, *, song_title=None, artist=None, mapper=None, slug=None, previews=True,
         preview_times=None, preview_models=True,
         ffmpeg=None, overwrite=False, sequences=None, source_url=None, start_offset_hint=None, no_source=False,
         backup_urls=(), release_note=None, release_notes=None, updated=None, description=None, tags=(), added=None, include_audio=False, audio_file=None, licence=None,
         licence_note=None, fingerprint_data=None, level_version=None, for_index=False, packs_dir=None,
         poster=None, no_poster=False):
    """Write OUTDIR/<slug>/ for one level. Returns the folder.

    ``poster`` is a PNG or JPEG near 9:16 written as poster.jpg (576 x 1024). Without it, and without
    ``no_poster``, a poster beside the ZIP that is the same picture as the level's cover is used
    (``find_poster``). One line on stderr says which poster was used, or why none was.

    A level that brings asset packs of its own (its ``gunkata.pw_meta`` names them) has them read from
    ``packs_dir`` (default: beside the ZIP, ``Name.packs/``), checked with the mod kit's reader and copied to
    ``packs/<id>/``; an invalid, missing or different pack stops the pack before anything is written.

    ``level_version`` is the level's own version (``1.0.0`` when not given); ``release_notes`` says in a few lines
    what changed in it (optional, shown by the app under "Update available"). ``updated`` is the day this version
    was published, YYYY-MM-DD (today when not given): the app compares it with when an installed copy arrived. ``for_index`` applies the
    public index's rule that a level must need the mod kit: a stock-game level is refused.

    ``fingerprint_data`` is a fingerprint computed elsewhere with the same definition (the desktop app's);
    with it neither ffmpeg nor numpy is needed.
    """
    if source_url:
        source = make_source(source_url, start_offset_hint)
    elif no_source:
        source = None
    else:
        raise ShareError('no_source', 'Give the link where the recording this level was charted to can be found: '
                         '--source-url https://... (a level cannot enter the public index without it). '
                         'For a pack that stays on this computer, pass --no-source.')
    backups = make_backup_sources(backup_urls, source)
    release_note = release_note.strip() if release_note else None
    if release_note and release_problem(release_note):
        raise ShareError('bad_release', release_problem(release_note) + '.')
    release_notes = clean_release_notes(release_notes)
    updated = clean_updated(updated)
    tags = clean_tags(tags)
    level_version = DEFAULT_LEVEL_VERSION if level_version is None else str(level_version).strip()
    if not LEVEL_VERSION.fullmatch(level_version):
        raise ShareError('bad_version', f'--level-version takes three numbers like 1.0.0, not {level_version!r}.')
    if added is not None and not DATE.fullmatch(added):
        raise ShareError('bad_date', '--added takes a date as YYYY-MM-DD.')
    if include_audio:
        problem = licence_problem(licence, licence_note)
        if problem:
            raise ShareError('bad_audio_licence', f'{problem}. Audio is only hosted with that declaration.')
    elif audio_file or licence or licence_note:
        raise ShareError('bad_audio_licence', '--licence, --licence-note and --audio-file only go with --include-audio.')
    if poster is not None and no_poster:
        raise ShareError('bad_poster', 'Choose --poster FILE or --no-poster, not both.')
    poster_data = make_poster(poster) if poster is not None else None
    if fingerprint_data is None:
        ffmpeg = ffmpeg_path(ffmpeg)
    level_zip = Path(level_zip)
    with zipfile.ZipFile(level_zip) as archive:
        found = inspect_level(archive)
        level = found['level']
        if for_index and not found['requires']:
            raise ShareError('stock_level', STOCK_LEVEL_MESSAGE + ' Nothing was written.')
        if packs_dir is None:
            packs_dir = level_zip.with_name(level_zip.stem + '.packs')
        gathered = gather_packs(found['packs'], packs_dir)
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
        seconds, rate, channels = ogg_info(audio)
        hosted = hosted_name = None
        if include_audio:
            hosted = Path(audio_file).read_bytes() if audio_file else audio
            hosted_name, problems = hosted_audio(hosted, seconds)
            over = [code for code, _ in problems if code in ('audio_too_large', 'audio_bitrate')]
            if over and len(over) == len(problems) and not audio_file:
                # The level's own audio is over a limit: encode it again, smaller, when ffmpeg is here to do it.
                hosted = _smaller_ogg(ffmpeg, audio)
                hosted_name, problems = hosted_audio(hosted, seconds) if hosted else (hosted_name, problems)
            if problems:
                raise ShareError(problems[0][0], ' '.join(message for _, message in problems)
                                 + ' Nothing was written.')
        cover_name = level.get('art') or 'cover.png'
        cover = archive.read(cover_name) if cover_name in archive.namelist() else None
        if poster is not None:
            poster_note = f'Poster: {Path(poster).name}, as {POSTER_NAME}.'
        elif no_poster:
            poster_note = 'Poster: none (--no-poster).'
        else:
            found_poster, why = find_poster(level_zip, cover)
            poster_note = f'Poster: none ({why}).'
            if found_poster is not None:
                try:
                    poster_data = make_poster(found_poster)
                    poster_note = (f'Poster: {found_poster.name}, the picture on the cover (difference {why:.2f}), '
                                   f'as {POSTER_NAME}.')
                except ShareError as error:
                    poster_note = f'Poster: none ({found_poster.name} matches the cover but: {error})'
        title = str(level.get('sceneDisplayName') or level_zip.stem)
        folder = Path(outdir) / (slug or slugify(title))
        if folder.exists():
            if not overwrite:
                raise ShareError('exists', f'{folder} already exists. Pass --overwrite to replace it.')
            if not (folder / MANIFEST).is_file():
                raise ShareError('exists', f'{folder} exists and is not a packed level. Remove it yourself.')
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        if fingerprint_data is not None:
            print_ = fingerprint_data
        else:
            with tempfile.TemporaryDirectory(prefix='gunkata-share-') as scratch:
                source_file = Path(scratch) / 'song.ogg'
                source_file.write_bytes(audio)
                print_ = fingerprint(decode(ffmpeg, source_file, SR, 1))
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
    if poster_data:
        (folder / POSTER_NAME).write_bytes(poster_data)
    print(poster_note, file=sys.stderr)
    if hosted:
        (folder / hosted_name).write_bytes(hosted)
    # The level's own packs: exactly pack.json and the files it lists, as the kit's reader read them.
    packs = []
    for record, loaded, files in gathered:
        if loaded is not None:
            for name, data in files.items():
                target = folder / PACKS_DIR / loaded.id / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            if previews and pack_preview(folder / PACKS_DIR / loaded.id, folder / pack_preview_name(loaded.id)):
                record['preview'] = pack_preview_name(loaded.id)
        packs.append(record)
    own_packs = [folder / PACKS_DIR / record['id'] for record in packs if not record['builtin']]
    frames = preview_frames(level_zip, folder, seconds, times=preview_times,
                            enemy_models=preview_models, packs=own_packs) if previews else []
    guessed_song = title.split(' - ')[0].strip() if ' - ' in title else title
    audio_record = {'file': song_name, 'sample_rate': rate, 'channels': channels, 'included': bool(hosted)}
    if hosted:
        audio_record.update(licence=licence, licence_note=licence_note.strip())
    audio_record['fingerprint'] = print_
    manifest = {
        'format': FORMAT_PACKS if own_packs else FORMAT,
        'slug': folder.name,
        'title': title,
        'version': level_version,
        **({'release_notes': release_notes} if release_notes else {}),
        'updated': updated,
        'description': description if description is not None else level.get('description', ''),
        'song': {'title': song_title or guessed_song, 'artist': artist or level.get('songArtist', '')},
        **({'release': release_note} if release_note else {}),
        'mapper': mapper or level.get('mapper', ''),
        'tool': {'name': TOOL, 'version': TOOL_VERSION},
        'source': source,
        **({'backup_sources': backups} if backups else {}),
        'tags': tags,
        'added': added,
        'duration_seconds': round(seconds, 4),
        'tempo_bpm': float(level['tempo']) if str(level.get('tempo', '')).replace('.', '', 1).isdigit() else None,
        'difficulties': sorted(found['counts']['enemies']),
        'workout': workout_summary(found['beats'], round(seconds, 4)),
        'audio': audio_record,
        'requires': found['requires'],
        'modkit': {'game_version': MODKIT_GAME_VERSION} if found['requires'] else None,
        'sequences': found['sequences'],
        'counts': found['counts'],
        'files': {'level': LEVEL_ZIP, 'level_sha256': sha256_file(stripped),
                  'level_bytes': stripped.stat().st_size,
                  'cover': 'cover.png' if cover else None, 'previews': frames,
                  'audio': hosted_name, 'audio_sha256': hashlib.sha256(hosted).hexdigest() if hosted else None,
                  'audio_bytes': len(hosted) if hosted else None},
    }
    if poster_data:
        manifest['files']['poster'] = POSTER_NAME     # optional: absent in a folder without one
    if own_packs:
        manifest['packs'] = packs       # every pack the level needs, the kit's own included; format 4 only
    write_manifest(folder, manifest)
    return folder


def _smaller_ogg(ffmpeg, audio):
    """The level's audio encoded again, smaller, or None when that cannot be done here.

    Ogg Vorbis at about 128 kbit/s where this ffmpeg has libvorbis, MP3 at 160 kbit/s otherwise. (FFmpeg's own
    Vorbis encoder is not used: it fails at low settings.) An MP3 starts a few tens of milliseconds late;
    the installer measures and removes that like any other offset.
    """
    try:
        ffmpeg = ffmpeg_path(ffmpeg)
    except ShareError:
        return None
    with tempfile.TemporaryDirectory(prefix='gunkata-share-') as scratch:
        source = Path(scratch) / 'in.ogg'
        source.write_bytes(audio)
        for name, codec in (('out.ogg', ['-c:a', 'libvorbis', '-q:a', '4', '-f', 'ogg']),
                            ('out.mp3', ['-c:a', 'libmp3lame', '-b:a', '160k', '-id3v2_version', '0',
                                         '-write_xing', '0', '-f', 'mp3'])):
            smaller = Path(scratch) / name
            result = _run([ffmpeg, '-v', 'error', '-nostdin', '-y', '-i', str(source), '-map_metadata', '-1', '-vn',
                           *codec, str(smaller)])
            if result.returncode == 0 and smaller.is_file() and smaller.stat().st_size:
                return smaller.read_bytes()
        return None


def write_manifest(folder, manifest):
    (Path(folder) / MANIFEST).write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


def read_manifest(folder):
    """A packed folder's manifest as written, without the checks ``load_manifest`` makes before an install."""
    path = Path(folder) / MANIFEST
    if not path.is_file():
        raise ShareError('not_a_share', f'{folder} has no {MANIFEST}: choose a folder written by "pack".')
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or manifest.get('format') not in FORMATS:
        raise ShareError('unsupported_format', f'{folder} is not in sharing format {FORMAT} or {FORMAT_PACKS}. Pack the level again.')
    return manifest


def set_source(folder, url=None, start_offset_hint=None, *, add_backups=(), remove_backups=(), clear_backups=False,
               release_notes=None, updated=None):
    """Record the link to the charted recording, and its backup links, in a folder that is already packed.

    ``url`` replaces the primary link (None keeps it). ``add_backups`` are "URL [SECONDS]" texts or (url, hint)
    pairs appended to the backups; ``remove_backups`` are URLs taken out; ``clear_backups`` drops them all
    first. ``release_notes`` replaces the level's release notes; an empty text takes them out. ``updated`` sets the
    day this version was published (YYYY-MM-DD). Nothing else changes.
    """
    manifest = read_manifest(folder)
    if url is not None:
        manifest['source'] = make_source(url, start_offset_hint)
    elif start_offset_hint is not None:
        raise ShareError('bad_source', 'A start-offset hint for the primary link needs --source-url with it.')
    backups = [] if clear_backups else list(manifest.get('backup_sources') or [])
    gone = {text.strip() for text in remove_backups}
    missing = gone - {backup.get('url') for backup in backups}
    if missing and not clear_backups:
        raise ShareError('bad_source', f'{sorted(missing)[0]} is not one of this level\'s backup links.')
    backups = [(backup['url'], backup.get('start_offset_hint')) for backup in backups if backup.get('url') not in gone]
    backups += [parse_backup_url(entry) if isinstance(entry, str) else entry for entry in add_backups]
    if backups and manifest.get('source') is None:
        raise ShareError('bad_source', 'Backup links need a primary link first: --source-url https://...')
    made = make_backup_sources(backups, manifest.get('source'))
    manifest.pop('backup_sources', None)
    if made:
        # Beside source, where a person reading the manifest looks for it.
        manifest = {key: value for pair in manifest.items()
                    for key, value in ([pair, ('backup_sources', made)] if pair[0] == 'source' else [pair])}
    if release_notes is not None:
        notes = clean_release_notes(release_notes)
        manifest.pop('release_notes', None)
        if notes:
            # Beside version, which they are about.
            manifest = {key: value for pair in manifest.items()
                        for key, value in ([pair, ('release_notes', notes)] if pair[0] == 'version' else [pair])}
            manifest.setdefault('release_notes', notes)
    if updated is not None:
        day = clean_updated(updated)
        manifest.pop('updated', None)
        anchor = 'release_notes' if 'release_notes' in manifest else 'version'
        manifest = {key: value for pair in manifest.items()
                    for key, value in ([pair, ('updated', day)] if pair[0] == anchor else [pair])}
        manifest.setdefault('updated', day)
    write_manifest(folder, manifest)
    return manifest


def set_details(folder, *, added=None, tags=None):
    """Set the date a level entered a library, or its tags, in a packed folder."""
    manifest = read_manifest(folder)
    if added is not None:
        if not DATE.fullmatch(added):
            raise ShareError('bad_date', 'The date must be YYYY-MM-DD.')
        manifest['added'] = added
    if tags is not None:
        manifest['tags'] = clean_tags(tags)
    write_manifest(folder, manifest)
    return manifest


# ---------------------------------------------------------------- install

def load_manifest(folder):
    folder = Path(folder)
    path = folder / MANIFEST
    if not path.is_file():
        raise ShareError('not_a_share', f'{folder} has no {MANIFEST}: choose a folder written by "pack".')
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('format') not in FORMATS:
        older = isinstance(manifest.get('format'), int) and manifest['format'] < FORMAT
        raise ShareError('unsupported_format', f"This level uses sharing format {manifest.get('format')}; "
                         f'this tool reads formats {FORMAT} and {FORMAT_PACKS}. '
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


def minutes(seconds):
    """Minutes and whole seconds, as ``4:45`` (the app's ``library::minutes``)."""
    whole = int(max(seconds, 0) + 0.5)
    return f'{whole // 60}:{whole % 60:02d}'


def install(folder, audio, output, *, max_offset=DEFAULT_MAX_OFFSET, ffmpeg=None, overwrite=False,
            check_only=False, say=lambda text: None, sequences=None):
    """Match the player's audio to the level and write a playable ZIP. Returns a report dict."""
    import numpy as np
    ffmpeg = ffmpeg_path(ffmpeg)
    manifest, level_zip = load_manifest(folder)
    if audio is None:
        # No file given: use the audio the level carries, when its submitter cleared it for sharing.
        hosted = manifest['files'].get('audio') if manifest['audio'].get('included') else None
        if not hosted or hosted not in HOSTED_AUDIO_NAMES or not (Path(folder) / hosted).is_file():
            raise ShareError('no_audio_file', 'This level carries no audio: pass --audio with your own copy of the '
                             'song' + (f" (the level was charted to {manifest['source']['url']})."
                                       if manifest.get('source') else '.'))
        if sha256_file(Path(folder) / hosted) != manifest['files'].get('audio_sha256'):
            raise ShareError('damaged_level', f'{hosted} does not match the hash in its manifest. '
                             'Download the level again.')
        audio = Path(folder) / hosted
    audio = Path(audio)
    if not audio.is_file():
        raise ShareError('no_audio_file', f'{audio} does not exist.')
    output = Path(output) if output else None
    if output and output.exists() and not overwrite and not check_only:
        raise ShareError('exists', f'{output} already exists. Choose another name or pass --overwrite.')
    wanted = float(manifest['duration_seconds'])
    song = manifest['song']
    name = ' - '.join(part for part in (song.get('artist'), song.get('title')) if part) or manifest['title']
    if isinstance(manifest.get('release'), str) and manifest['release'].strip():
        name = f"{name} ({manifest['release'].strip()})"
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
                         f'Yours is {minutes(have)}, the level needs {minutes(wanted)} ({name}): this looks like a '
                         'different version of the song. Nothing was written.',
                         **report)
    say('Comparing it with the charted recording')
    result = compare(manifest['audio']['fingerprint'], mono)
    del mono
    report.update(result)
    if not result['match']:
        scores = (f"Rhythm match {result['onset_score']:.2f} (needs {MIN_ONSET_SCORE}), "
                  f"tone match {result['band_score']:.2f} (needs {MIN_BAND_SCORE}). "
                  f"Yours is {minutes(have)}, the level needs {minutes(wanted)}.")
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
                  bytes=len(buffer.getvalue()), requires=manifest.get('requires', []),
                  # The ZIP for the headset never holds pack files: the game file there has to contain these packs.
                  packs=[{key: entry.get(key) for key in ('id', 'version', 'sha256', 'name', 'builtin', 'path')}
                         for entry in manifest.get('packs') or ()])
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
        own = [entry for entry in report.get('packs') or () if not entry.get('builtin')]
        if own:
            lines.append('It brings its own enemies, which have to be in the game file on the headset before it plays: '
                         + ', '.join(f"{entry['name']} ({entry['id']} {entry['version']})" for entry in own)
                         + '. The desktop app adds them when it sends the level. By hand, build the game file with '
                           '"gunkata_modkit.py build ... --packs builtin ' + ' '.join(f"FOLDER/{entry['path']}" for entry in own)
                         + '" (modkit/README.md).')
        lines.append('Copy it to CustomLevels/zip on the headset and start the game; it appears under '
                     'Remixes > Local.')
    return lines


# ---------------------------------------------------------------- index

# Where Pistol Whip's own Hard levels lie: the 10th percentile, the median and the 90th percentile of 43 of them
# (tools/official_study/flow_reference.json, "enemies/min" and "body moves/min"). The app's library holds the same
# figures and the same rule (app/ui/view.js, HARD_LEVELS); a test on each side reads that file.
HARD_LEVELS = {'enemies': (53.31, 64.54, 77.71), 'moves': (2.95, 11.36, 25.42)}
INTENSITY_NAMES = {'light': 'Light', 'moderate': 'Moderate', 'high': 'High'}
INTENSITY_RULE = ("The intensity word sets enemies a minute, and squats and leans a minute, against Pistol Whip's own "
                  "Hard levels: high when either is above nine in ten of them or both are above the middle one, light "
                  "when both are below the middle one, moderate otherwise.")


def _figure(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def enemies_per_minute(entry):
    # The enemies of the level's chart (of its largest, when it has several difficulties) over its length.
    counts = [count for count in ((entry.get('counts') or {}).get('enemies') or {}).values() if _figure(count)]
    seconds = entry.get('duration_seconds')
    if not counts or not _figure(seconds) or seconds <= 0:
        return None
    return max(counts) * 60 / seconds


def moves_per_minute(entry):
    # Squats and leans a minute, from the workout summary: they match the reference's "body moves".
    workout = entry.get('workout')
    if not isinstance(workout, dict) or not all(_figure(workout.get(key)) for key in ('squats_per_minute', 'leans_per_minute')):
        return None
    return workout['squats_per_minute'] + workout['leans_per_minute']


def intensity_band(entry):
    # "high" when either figure is at or above the Hard levels' 90th percentile, or both are above their median;
    # "light" when both are below their median; "moderate" otherwise; None without both figures.
    enemies, moves = enemies_per_minute(entry), moves_per_minute(entry)
    if enemies is None or moves is None:
        return None
    (_, enemies_mid, enemies_top), (_, moves_mid, moves_top) = HARD_LEVELS['enemies'], HARD_LEVELS['moves']
    if enemies >= enemies_top or moves >= moves_top or (enemies > enemies_mid and moves > moves_mid):
        return 'high'
    if enemies < enemies_mid and moves < moves_mid:
        return 'light'
    return 'moderate'


INDEX_PAGE = '''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;margin:0;background:#14171c;color:#e6e9ee}}
main{{max-width:980px;margin:0 auto;padding:24px}}
h1{{font-size:28px;margin:0 0 4px}} p.lead{{color:#9aa6b5;margin:0 0 24px}}
article{{display:grid;grid-template-columns:200px 1fr;gap:20px;padding:20px 0;border-top:1px solid #2a303a;scroll-margin-top:12px}}
.poster{{display:block;box-sizing:border-box;aspect-ratio:9/16;width:100%;object-fit:contain;border-radius:6px;background:#0d1014}}
div.poster{{display:grid;place-items:center;padding:12px;text-align:center;color:#9aa6b5;font-weight:600}}
.wall{{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:14px;margin:0 0 28px}}
.wall a{{display:block;border-radius:6px;color:#9aa6b5;text-decoration:none;font-size:13px;line-height:1.3}}
.wall a:hover .poster,.wall a:focus-visible .poster{{outline:2px solid #78d6c4;outline-offset:2px}} .wall a:focus-visible{{outline:none}}
.wall span{{display:block;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.wall a[hidden]{{display:none}}
h2{{font-size:20px;margin:0}} .meta{{color:#9aa6b5}} .tag{{display:inline-block;padding:1px 8px;border-radius:10px;
font-size:13px;margin-right:6px;background:#22303d;color:#9fd3ff}} .tag.kit{{background:#3d2f22;color:#ffcf9f}}
.frames img{{height:90px;border-radius:4px;margin:8px 8px 0 0}} a{{color:#9fd3ff}}
.workout{{margin:6px 0}} .high{{color:#ffcf9f}} .moderate{{color:#78d6c4}} .light{{color:#9fe3a8}} .note{{color:#9aa6b5;font-size:14px}}
form{{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:end;margin:0 0 8px}} form[hidden],[hidden]{{display:none}}
label{{display:flex;flex-direction:column;font-size:14px;color:#9aa6b5}}
select{{font:inherit;font-size:15px;padding:5px 8px;border-radius:6px;border:1px solid #2a303a;background:#1c2128;color:#e6e9ee}}
select:focus-visible{{outline:2px solid #78d6c4}} #shown{{color:#9aa6b5;font-size:14px;padding-bottom:6px}}
@media(max-width:600px){{article{{grid-template-columns:1fr}} article .poster{{width:min(200px,100%)}} label{{flex:1 1 40%}} .wall{{grid-template-columns:repeat(auto-fill,minmax(100px,1fr));gap:10px}}}}
/* A reader whose system is set light gets the page light; the posters are the same either way. */
@media(prefers-color-scheme:light){{body{{background:#f4f5f7;color:#1b1f24}} p.lead,.meta,.note,#shown,label,.wall a{{color:#566170}}
article{{border-top-color:#d9dde3}} .poster{{background:#e3e6ea}} a{{color:#0a5bb5}} .tag{{background:#dde9f5;color:#164a7a}}
.tag.kit{{background:#f6e6d3;color:#7a4510}} select{{background:#fff;color:#1b1f24;border-color:#c9ced6}}
.high{{color:#a4520c}} .moderate{{color:#0b7564}} .light{{color:#2a7a35}} select:focus-visible,.wall a:hover .poster,.wall a:focus-visible .poster{{outline-color:#0b7564}}}}
</style>
<main><h1>{title}</h1>
<p class="lead">Levels for Pistol Whip, shared without any of the game's data and, unless a level says its audio is
included, without audio. Each level links to the recording it was charted to; the installer checks your copy is that
recording, lines it up, and adds the enemy movements from your own copy of the game. Index for the app: <a href="index.json">index.json</a>.</p>
<form id="choose" hidden aria-label="Sort and filter the levels" data-split="{split_exact}">
<label>Sort<select id="sort">
<option value="">Library order</option><option value="newest">Newest</option><option value="shortest">Shortest first</option>
<option value="longest">Longest first</option><option value="intense">Most intense first</option>
<option value="gentle">Gentlest first</option><option value="squats">Most squats</option><option value="leans">Most leans</option>
</select></label>
<label>Length<select id="length">
<option value="">Any length</option><option value="0-120">Under 2 minutes</option><option value="120-240">2 to 4 minutes</option>
<option value="240-">Over 4 minutes</option></select></label>
<label>Intensity<select id="band">
<option value="">Any intensity</option><option value="light">Light</option><option value="moderate">Moderate</option>
<option value="high">High</option></select></label>
<label>Squats and leans<select id="moves">
<option value="">Any</option><option value="few">Under {split} a minute</option><option value="many">{split} or more a minute</option>
</select></label>
<span id="shown" role="status" aria-live="polite"></span>
</form>
<p class="note">{rule}</p>
<nav class="wall" id="wall" aria-label="The levels">
{wall}
</nav>
<div id="levels">
{items}
</div>
<p id="none" hidden>No levels match. Choose "Any" in a list above to see more.</p>
</main>
<script>
{script}
</script></html>
'''

# Sort and filter for the page above, with no library and no build step. Without JavaScript the form stays hidden
# and the page is the plain list in library order. A level without workout figures is shown unless a workout
# filter is chosen, and sorts last by them.
INDEX_SCRIPT = '''(function () {
  var form = document.getElementById('choose'), box = document.getElementById('levels'), wall = document.getElementById('wall');
  if (!form || !box || !box.querySelectorAll) return;
  var cards = Array.prototype.slice.call(box.querySelectorAll('article'));
  var split = Number(form.getAttribute('data-split'));
  function num(card, key) { var v = card.getAttribute('data-' + key); return v === null || v === '' ? null : Number(v); }
  var keys = {
    newest: function (c) { var a = c.getAttribute('data-added'); return a ? -Date.parse(a) : null; },
    shortest: function (c) { return num(c, 'seconds'); },
    longest: function (c) { var s = num(c, 'seconds'); return s === null ? null : -s; },
    intense: function (c) { var r = num(c, 'rank'); return r === null ? null : -(r * 1000 + num(c, 'score')); },
    gentle: function (c) { var r = num(c, 'rank'); return r === null ? null : r * 1000 + num(c, 'score'); },
    squats: function (c) { var s = num(c, 'squats'); return s === null ? null : -s; },
    leans: function (c) { var s = num(c, 'leans'); return s === null ? null : -s; }
  };
  function update() {
    var sort = form.sort.value, length = form.length.value, band = form.band.value, moves = form.moves.value;
    var low = 0, high = 0;
    if (length) { var parts = length.split('-'); low = Number(parts[0]) || 0; high = Number(parts[1]) || 0; }
    var order = cards.map(function (card, place) { return { card: card, place: place }; });
    if (keys[sort]) {
      order.forEach(function (item) { item.key = keys[sort](item.card); });
      order.sort(function (a, b) {
        if ((a.key === null) !== (b.key === null)) return a.key === null ? 1 : -1;
        return (a.key === null || a.key === b.key) ? a.place - b.place : a.key - b.key;
      });
    }
    var shown = 0;
    order.forEach(function (item) {
      var c = item.card, seconds = num(c, 'seconds'), m = num(c, 'moves');
      var ok = (!low || seconds >= low) && (!high || seconds <= high)
        && (!band || c.getAttribute('data-band') === band)
        && (!moves || (m !== null && (moves === 'few' ? m < split : m >= split)));
      c.hidden = !ok;
      if (ok) shown += 1;
      box.appendChild(c);
      var tile = wall && wall.querySelector('a[href="#' + c.id + '"]');
      if (tile) { tile.hidden = !ok; wall.appendChild(tile); }
    });
    document.getElementById('shown').textContent = shown === cards.length ? cards.length + ' levels' : shown + ' of ' + cards.length + ' levels';
    document.getElementById('none').hidden = shown > 0;
  }
  form.addEventListener('change', update);
  form.addEventListener('submit', function (event) { event.preventDefault(); });
  form.hidden = false;
  update();
})();'''


def _workout_line(entry):
    # The workout facts on a level's card, in plain words; only what the manifest holds or the stated rule derives.
    e = html.escape
    band = entry.get('intensity_band')
    workout = entry.get('workout') if isinstance(entry.get('workout'), dict) else None
    if not workout:
        return '<p class="workout note">Workout not measured.</p>'
    parts = [f'<strong class="{e(band)}">{INTENSITY_NAMES[band]} intensity</strong>'] if band else []
    one = lambda value: f'{value:.1f}' if _figure(value) else '?'
    parts.append(f"{one(workout.get('squats_per_minute'))} squats and {one(workout.get('leans_per_minute'))} leans a minute")
    if entry.get('enemies_per_minute') is not None:
        parts.append(f"{entry['enemies_per_minute']:.1f} enemies a minute")
    parts.append(f"{one(workout.get('strikes_per_minute'))} strikes a minute")
    return '<p class="workout">' + ' &middot; '.join(parts) + '</p>'


def _card_data(entry):
    # What the page's sort and filter read, as data- attributes. Empty when the level does not say.
    workout = entry.get('workout') if isinstance(entry.get('workout'), dict) else {}
    rank = {'light': 1, 'moderate': 2, 'high': 3}.get(entry.get('intensity_band'))
    values = {'seconds': entry.get('duration_seconds'), 'added': entry.get('added'), 'band': entry.get('intensity_band'),
              'rank': rank, 'score': workout.get('intensity'), 'squats': workout.get('squats_per_minute'),
              'leans': workout.get('leans_per_minute'), 'moves': entry.get('moves_per_minute')}
    return ''.join(f' data-{name}="{html.escape(str(value)) if value is not None and value != "" else ""}"'
                   for name, value in values.items())


def build_index(directory, title='Gunkata levels'):
    """Write index.json and index.html for every packed level directly inside ``directory``."""
    directory = Path(directory)
    levels = []
    held = {}
    newest = FORMAT
    # Sorted by folder name and free of dates, so rebuilding an unchanged library changes no byte.
    for path in sorted(directory.iterdir(), key=lambda entry: entry.name):
        if path.name.startswith('.') or not (path / MANIFEST).is_file():
            continue
        manifest = json.loads((path / MANIFEST).read_text(encoding='utf-8'))
        if manifest.get('format') not in FORMATS:
            print(f'Skipped {path.name}: sharing format {manifest.get("format")}.', file=sys.stderr)
            continue
        files = manifest['files']
        newest = max(newest, manifest['format'])
        level_packs_ = []
        for pack in manifest.get('packs') or ():
            inside = lambda name: f'{path.name}/{name}' if name else None
            level_packs_.append({'id': pack['id'], 'version': pack['version'], 'sha256': pack['sha256'], 'name': pack.get('name'),
                                 'author': pack.get('author'), 'builtin': bool(pack.get('builtin')),
                                 'enemy_sets': pack.get('enemy_sets', []), 'prop_materials': pack.get('prop_materials', []),
                                 'preview': inside(pack.get('preview'))})
            if not pack.get('builtin'):
                # The catalogue: each pack once, fetched from the first level (by folder name) that carries it.
                entry = held.setdefault((pack['id'], pack['version'], pack['sha256']), {
                    'id': pack['id'], 'version': pack['version'], 'sha256': pack['sha256'], 'name': pack.get('name'),
                    'author': pack.get('author'), 'license': pack.get('license'), 'description': pack.get('description', ''),
                    'bytes': pack.get('bytes'), 'triangles': pack.get('triangles'),
                    'enemy_sets': pack.get('enemy_sets', []), 'prop_materials': pack.get('prop_materials', []),
                    'path': inside(pack.get('path')), 'preview': inside(pack.get('preview')), 'levels': []})
                entry['levels'].append(path.name)
        levels.append({
            'slug': path.name, 'path': path.name + '/', 'manifest': f'{path.name}/{MANIFEST}',
            'title': manifest['title'], 'version': manifest.get('version'),
            'description': manifest.get('description', ''),
            'song': manifest['song'], 'mapper': manifest.get('mapper', ''),
            'source': manifest.get('source'),
            **({'backup_sources': manifest['backup_sources']} if manifest.get('backup_sources') else {}),
            **({'release': manifest['release']} if manifest.get('release') else {}),
            **({'release_notes': manifest['release_notes']} if manifest.get('release_notes') else {}),
            **({'updated': manifest['updated']} if manifest.get('updated') else {}),
            'tags': manifest.get('tags', []), 'added': manifest.get('added'),
            'workout': manifest.get('workout'), 'page': f'index.html#{path.name}',
            'audio_included': bool(manifest['audio'].get('included')),
            'audio_licence': manifest['audio'].get('licence') if manifest['audio'].get('included') else None,
            'audio': f"{path.name}/{files['audio']}" if manifest['audio'].get('included') and files.get('audio')
            else None,
            'audio_sha256': files.get('audio_sha256'), 'audio_bytes': files.get('audio_bytes'),
            'duration_seconds': manifest['duration_seconds'], 'tempo_bpm': manifest.get('tempo_bpm'),
            'difficulties': manifest.get('difficulties', []),
            'requires': manifest.get('requires', []), 'modkit': manifest.get('modkit'),
            'sequences': manifest.get('sequences', []),
            'counts': manifest.get('counts', {}),
            'level': f"{path.name}/{files['level']}", 'level_sha256': files['level_sha256'],
            'level_bytes': files.get('level_bytes'),
            'cover': f"{path.name}/{files['cover']}" if files.get('cover') else None,
            # Added with the optional poster (576 x 1024 JPEG of the cover's picture); null without one. Older
            # apps ignore it: no field was renamed or removed.
            'poster': f"{path.name}/{files['poster']}" if files.get('poster') else None,
            'previews': [f'{path.name}/{name}' for name in files.get('previews', [])],
        })
        # Added in 0.3.1, derived from the fields above by the rule beside HARD_LEVELS; null when the level lacks them.
        # Older apps ignore them: no field was renamed or removed.
        enemies, moves = enemies_per_minute(levels[-1]), moves_per_minute(levels[-1])
        levels[-1].update({'enemies_per_minute': None if enemies is None else round(enemies, 1),
                           'moves_per_minute': None if moves is None else round(moves, 1),
                           'intensity_band': intensity_band(levels[-1])})
        if manifest['format'] == FORMAT_PACKS:
            levels[-1]['packs'] = level_packs_
    # An index of format 3 levels is written as it always was, so an app that reads format 3 keeps reading it.
    # With the first level that brings a pack the index is format 4 and gains the catalogue of packs.
    index = {'format': newest, 'title': title, 'tool': {'name': TOOL, 'version': TOOL_VERSION},
             'levels': levels}
    if newest == FORMAT_PACKS:
        index['packs'] = sorted(held.values(), key=lambda entry: (entry['id'], entry['version'], entry['sha256']))
    (directory / 'index.json').write_bytes((json.dumps(index, indent=1, ensure_ascii=False) + '\n').encode('utf-8'))
    items, walls = [], []
    for entry in levels:
        e = html.escape
        tags = ''.join(f'<span class="tag kit">{e(name)}</span>' for name in entry['requires']) \
            or '<span class="tag">stock game</span>'
        # The poster whole at 9:16: the larger poster.jpg when the folder carries one, else the game's cover.
        picture = entry.get('poster') or entry['cover']
        alt = e(f'Poster for {entry["title"]}')
        cover = (f'<img class="poster" src="{e(picture)}" alt="{alt}" loading="lazy">' if picture
                 else f'<div class="poster" aria-hidden="true">{e(entry["title"])}</div>')
        walls.append(f'<a href="#{e(entry["slug"])}">'
                     + (f'<img class="poster" src="{e(picture)}" alt="" loading="lazy">' if picture
                        else '<div class="poster"></div>')
                     + f'<span>{e(entry["title"])}</span></a>')
        frames = ''.join(f'<img src="{e(name)}" alt="" loading="lazy">' for name in entry['previews'])
        song = ' - '.join(part for part in (entry['song'].get('artist'), entry['song'].get('title')) if part)
        if isinstance(entry.get('release'), str) and not release_problem(entry['release']):
            song += f" ({entry['release']})"
        if entry['audio_included']:
            where = f'<p>Audio included ({e(entry["audio_licence"] or "")}).</p>'
        elif entry['source'] and source_problem(entry['source']) is None:
            where = (f'<p>Charted to this recording: <a rel="noopener nofollow" href="{e(entry["source"]["url"])}">'
                     f'{e(entry["source"]["url"])}</a></p>')
            backups = [backup for backup in entry.get('backup_sources') or [] if source_problem(backup) is None]
            if backups:
                where += ('<p>The same recording elsewhere, if that link does not play where you are: '
                          + ', '.join(f'<a rel="noopener nofollow" href="{e(backup["url"])}">{e(backup["url"])}</a>'
                                      for backup in backups) + '</p>')
        else:
            where = '<p>No link to the charted recording yet.</p>'
        tags += ''.join(f'<span class="tag">{e(tag)}</span>' for tag in entry['tags'])
        items.append(
            f'<article id="{e(entry["slug"])}"{_card_data(entry)}>{cover}<div><h2>{e(entry["title"])}</h2>'
            f'<div class="meta">{e(song)} &middot; {clock(entry["duration_seconds"])} &middot; '
            f'mapped by {e(entry["mapper"] or "unknown")}</div>{_workout_line(entry)}'
            f'<p>{e(entry["description"])}</p>{where}<div>{tags}</div>'
            f'<div class="frames">{frames}</div>'
            f'<p><a href="{e(entry["level"])}">{e(entry["level"].rsplit("/", 1)[-1])}</a> (no game data) &middot; '
            f'<a href="{e(entry["manifest"])}">manifest</a></p></div></article>')
    page = INDEX_PAGE.format(title=html.escape(title), items='\n'.join(items), wall='\n'.join(walls), rule=html.escape(INTENSITY_RULE),
                             split=f"{HARD_LEVELS['moves'][1]:.1f}", split_exact=HARD_LEVELS['moves'][1],
                             script=INDEX_SCRIPT)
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
MAX_POSTER_BYTES = 512 * 1024               # poster.jpg, optional
POSTER_WIDTHS = (288, 1152)                 # pixels; pack writes 576 x 1024
POSTER_RATIOS = (1.76, 1.795)               # height over width: 9:16 within 1%
MAX_MANIFEST_BYTES = 256 * 1024
MAX_FOLDER_BYTES = 24 * 1024 * 1024         # everything in the folder
MIN_IMAGE_SIDE, MAX_IMAGE_SIDE = 64, 4096   # pixels, cover and previews
MIN_DURATION_SECONDS, MAX_DURATION_SECONDS = 10.0, 1200.0
DURATION_TOLERANCE_SECONDS = 1.0            # between duration_seconds and the fingerprint's length
MAX_NAME_CHARS = 120                        # title, song title, artist, mapper
MAX_DESCRIPTION_CHARS = 2000

SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
PREVIEW_NAME = re.compile(r'preview-[1-9][0-9]?\.png')
ROOT_FILES = ('index.json', 'index.html', 'ratings.json', 'app-config.json', 'README.md', 'LICENSE', 'CONTRIBUTING.md')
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
    'source': (dict, type(None)), 'tags': [str], 'added': _TEXT_OR_NONE,
    'workout': {'squats_per_minute': _NUMBER, 'leans_per_minute': _NUMBER, 'strikes_per_minute': _NUMBER,
                'intensity': _NUMBER},
    'duration_seconds': _NUMBER, 'tempo_bpm': (int, float, type(None)), 'difficulties': [str],
    'audio': {'file': str, 'sample_rate': int, 'channels': int, 'included': bool, 'fingerprint': {
        'version': int, 'sample_rate': int, 'hop': int, 'window': int, 'band_edges_hz': [_NUMBER],
        'floor_db': _NUMBER, 'first_onset_seconds': _NUMBER, 'onset_frames': int, 'onset_envelope': str,
        'band_rows': int, 'band_table': str}},
    'requires': [str], 'modkit': (dict, type(None)), 'sequences': [str],
    'counts': {'prop_models': int, 'model_triangles': int, 'placed_triangles': int, 'ground_triangles': int,
               'enemies': dict, 'obstacles': dict},
    'files': {'level': str, 'level_sha256': str, 'level_bytes': int, 'cover': _TEXT_OR_NONE, 'previews': [str],
              'audio': _TEXT_OR_NONE, 'audio_sha256': _TEXT_OR_NONE, 'audio_bytes': (int, type(None))},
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
        wrong = not isinstance(value, kinds) if bool in kinds else isinstance(value, bool) or not isinstance(value, kinds)
        if wrong or not finite:
            names = ' or '.join('null' if kind is type(None) else {int: 'a whole number', float: 'a number',
                                str: 'text', dict: 'an object', bool: 'true or false'}[kind] for kind in kinds)
            bad('manifest_wrong_type', f'{where} must be {names}.')


def _table_length(text, expected):
    """Bytes a packed fingerprint table unpacks to, reading no more than one past ``expected``."""
    unpacker = zlib.decompressobj()
    data = unpacker.decompress(base64.b64decode(text, validate=True), expected + 1)
    if not unpacker.eof or unpacker.unused_data:
        raise ValueError('it is longer than declared or has bytes after its end')
    return len(data)


def _check_manifest(manifest, folder_name, bad, strict=False, skip=None):
    """Everything the manifest can be checked for on its own. The schema has already passed."""
    source = manifest['source']
    if source is None:
        message = ('source is null: the level does not say where the recording it was charted to can be found. '
                   'Add it with "set-source FOLDER --source-url https://...".')
        (bad if strict or skip is None else skip)('no_source', message)
    else:
        problem = source_problem(source)
        if problem:
            bad('bad_source', f'{problem}.')
    if 'backup_sources' in manifest:
        problem = backup_sources_problem(manifest['backup_sources'], source)
        if problem:
            bad('bad_source', f'{problem}.')
    if 'release' in manifest and release_problem(manifest['release']):
        bad('manifest_value', release_problem(manifest['release']) + '.')
    if 'release_notes' in manifest and release_notes_problem(manifest['release_notes']):
        bad('manifest_value', release_notes_problem(manifest['release_notes']) + '.')
    if 'updated' in manifest and updated_problem(manifest['updated']):
        bad('manifest_value', updated_problem(manifest['updated']) + '.')
    tags = manifest['tags']
    if len(tags) > MAX_TAGS or len(set(tags)) != len(tags) \
            or not all(TAG.fullmatch(tag) and len(tag) <= 24 for tag in tags):
        bad('bad_tags', f'tags must be up to {MAX_TAGS} different lowercase words (letters, digits, hyphens; '
                        'at most 24 characters each).')
    if manifest['added'] is not None and not DATE.fullmatch(manifest['added']):
        bad('manifest_value', 'added must be a date as YYYY-MM-DD, or null.')
    declared = manifest['audio']
    hosted = manifest['files']['audio']
    if declared['included']:
        problem = licence_problem(declared.get('licence'), declared.get('licence_note'))
        if problem:
            bad('bad_audio_licence', f'audio.included is true, so {problem}.')
        if hosted not in HOSTED_AUDIO_NAMES:
            bad('bad_file_name', f"files.audio is {hosted!r}; it must be one of {', '.join(HOSTED_AUDIO_NAMES)}.")
        if not re.fullmatch(r'[0-9a-f]{64}', manifest['files']['audio_sha256'] or ''):
            bad('manifest_value', 'files.audio_sha256 is not 64 lowercase hexadecimal digits.')
    elif hosted is not None or 'licence' in declared or 'licence_note' in declared:
        bad('undeclared_audio', 'audio.included is false, so files.audio must be null and audio must carry no '
                                'licence: a level hosts audio only with the declaration that it may be shared.')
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
    poster = files.get('poster')
    if poster is not None and poster != POSTER_NAME:
        bad('bad_file_name', f'files.poster is {poster!r}; it must be {POSTER_NAME}, or null.')

    if 'version' in manifest and not (isinstance(manifest['version'], str)
                                      and LEVEL_VERSION.fullmatch(manifest['version'])):
        bad('manifest_value', 'version must be the level\'s version as three numbers, like 1.0.0.')
    requires, kit = manifest['requires'], manifest['modkit']
    if strict and not requires:
        bad('stock_level', STOCK_LEVEL_MESSAGE)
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


JPEG_FRAMES = (0xC0, 0xC1, 0xC2)            # baseline, extended sequential, progressive (Huffman coded)
JPEG_OTHER_FRAMES = frozenset((0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF))


def jpeg_size(data):
    """(width, height) of a complete JPEG, read from its frame header. Raises ValueError saying what is wrong.

    The marker segments are walked from the start-of-image marker to the end-of-image marker, through the
    compressed data of each scan; nothing may follow the end. Nothing is decoded."""
    if data[:2] != b'\xff\xd8':
        raise ValueError('it does not start as a JPEG file')
    offset, size = 2, None
    while True:
        if offset >= len(data):
            raise ValueError('it ends before the end of the image')
        if data[offset] != 0xFF:
            raise ValueError(f'there is no segment marker at byte {offset}')
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1                 # fill bytes before a marker
        if offset >= len(data):
            raise ValueError('it ends before the end of the image')
        marker = data[offset]
        offset += 1
        if marker == 0xD9:
            break
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            continue                    # markers without a segment
        if marker in (0x00, 0xD8):
            raise ValueError(f'it has a misplaced marker at byte {offset - 2}')
        if offset + 2 > len(data):
            raise ValueError('it ends before the end of the image')
        length = struct.unpack_from('>H', data, offset)[0]
        if length < 2 or offset + length > len(data):
            raise ValueError('it ends before the end of the image')
        if marker in JPEG_FRAMES:
            if size is not None:
                raise ValueError('it has more than one frame header')
            if length < 8:
                raise ValueError('its frame header is too short')
            height, width = struct.unpack_from('>HH', data, offset + 3)
            if not width or not height:
                raise ValueError('its frame header gives no size')
            size = (width, height)
        elif marker in JPEG_OTHER_FRAMES:
            raise ValueError('it is not a baseline or progressive JPEG')
        offset += length
        if marker == 0xDA:
            if size is None:
                raise ValueError('its image data comes before the frame header')
            while True:                 # the scan's data runs to the next marker that is not a stuffed byte
                at = data.find(b'\xff', offset)
                if at < 0 or at + 1 >= len(data):
                    raise ValueError('it ends before the end of the image')
                following = data[at + 1]
                if following == 0x00 or 0xD0 <= following <= 0xD7:
                    offset = at + 2
                elif following == 0xFF:
                    offset = at + 1
                else:
                    offset = at
                    break
    if size is None:
        raise ValueError('it has no frame header')
    if offset != len(data):
        raise ValueError(f'{len(data) - offset} bytes follow the end of the image')
    return size


def _check_poster(path, bad):
    """poster.jpg: a complete JPEG, portrait 9:16 within 1%, a sensible width, under the size limit."""
    size = path.stat().st_size
    if size > MAX_POSTER_BYTES:
        bad('file_too_large', f'{path.name} is {size} bytes; the limit is {MAX_POSTER_BYTES}.')
        return
    try:
        width, height = jpeg_size(path.read_bytes())
        if not (POSTER_WIDTHS[0] <= width <= POSTER_WIDTHS[1] and POSTER_RATIOS[0] <= height / width <= POSTER_RATIOS[1]):
            raise ValueError(f'it is {width} x {height} pixels; it must be portrait 9:16 (height over width '
                             f'{POSTER_RATIOS[0]} to {POSTER_RATIOS[1]}), {POSTER_WIDTHS[0]} to {POSTER_WIDTHS[1]} wide')
    except ValueError as error:
        bad('bad_jpeg', f'{path.name} is not a usable JPEG: {error}.')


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
            stated = [(entry.get('id'), entry.get('version'), entry.get('sha256'))
                      for entry in manifest.get('packs') or () if isinstance(entry, dict)]
            real = [(entry['id'], entry['version'], entry['sha256']) for entry in found['packs']]
            if manifest['format'] == FORMAT_PACKS and stated != real:
                bad('pack_mismatch', f'packs in the manifest are not the packs the level was built with ({META_NAME} '
                                     f"names {', '.join(f'{name} {version}' for name, version, _ in real) or 'none'}).")
            elif manifest['format'] == FORMAT:
                own = [entry for entry in found['packs'] if not builtin_pack(entry)]
                if own:
                    bad('missing_pack', f"The level was built with the pack {own[0]['id']} {own[0]['version']}, and the folder "
                                        f'does not bring it (format {FORMAT} carries no packs). Pack the level again.')
            mismatched = [name for name, stated, real in (
                ('counts', manifest['counts'], found['counts']),
                ('difficulties', manifest['difficulties'], sorted(found['counts']['enemies'])),
                ('sequences', manifest['sequences'], found['sequences']),
                ('workout', manifest['workout'], workout_summary(found['beats'], manifest['duration_seconds'])),
                ('audio.file', manifest['audio']['file'], song)) if stated != real]
            if mismatched:
                bad('metadata_mismatch', f"{', '.join(mismatched)} in the manifest "
                                         f"{'does' if len(mismatched) == 1 else 'do'} not match the level files.")
    return True


def _check_hosted_audio(path, name, manifest, present, bad):
    """The audio a level hosts: compressed, small, as long as the manifest says, and the file the manifest hashes."""
    if not present:
        bad('missing_file', f'{name} is listed as files.audio and is missing.')
        return
    size = path.stat().st_size
    if size > MAX_AUDIO_BYTES:
        bad('audio_too_large', f'{name} is {size} bytes; the limit is {MAX_AUDIO_BYTES}. It was not opened.')
        return
    data = path.read_bytes()
    if size != manifest['files']['audio_bytes']:
        bad('size_mismatch', f"{name} is {size} bytes; the manifest says {manifest['files']['audio_bytes']}.")
    if hashlib.sha256(data).hexdigest() != manifest['files']['audio_sha256']:
        bad('hash_mismatch', f'{name} does not match files.audio_sha256.')
    found, problems = hosted_audio(data, manifest['duration_seconds'])
    for code, message in problems:
        bad(code, f'{name}: {message}')
    if found and found != name:
        bad('bad_audio_file', f'{name} holds {HOSTED_AUDIO_NAMES[found][0]} audio; it must be named {found}.')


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
    scene = RESOURCES / 'scene.py'
    if FROZEN and scene.is_file():
        # Frozen (the app's helper): there is no "python3 -m gunkata", so the same reader is loaded from its file.
        try:
            spec = importlib.util.spec_from_file_location('gunkata_scene_reader', scene)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _judge_inspect(module.inspect_scene(str(path.resolve())), bad)
        except Exception as error:      # the reader refuses a level by raising
            bad('inspect_failed', f'"gunkata inspect" refused the level: {str(error)!r}.')
        return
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
    _judge_inspect(report, bad)


def _judge_inspect(report, bad):
    for warning in report.get('warnings') or ():
        bad('inspect_failed', f'"gunkata inspect" warns: {str(warning)!r}.')
    if not report.get('scene_name'):
        bad('inspect_failed', '"gunkata inspect" found no scene name in level.pw.')
    if not any(beat.get('targets') for beat in report.get('beat_data') or ()):
        bad('inspect_failed', '"gunkata inspect" found no targets in any beat file.')


_PACK_ENTRY = {'id': str, 'version': str, 'sha256': str, 'name': str, 'author': str, 'builtin': bool,
               'enemy_sets': [str], 'prop_materials': [str], 'path': _TEXT_OR_NONE, 'bytes': (int, type(None)),
               'triangles': (int, type(None)), 'preview': _TEXT_OR_NONE}


def _check_packs(folder, manifest, bad, skip, strict, held):
    """The asset packs of a level folder: none in format 3; in format 4 the manifest's `packs`, each of the level's
    own under packs/<id>/ as plain data the mod kit's reader accepts. -> the preview files the manifest lists."""
    packs_dir = folder / PACKS_DIR
    previews = set()
    if manifest['format'] == FORMAT:
        if 'packs' in manifest:
            bad('manifest_value', f'packs belongs to format {FORMAT_PACKS}; this manifest is format {FORMAT}.')
        if packs_dir.exists() or packs_dir.is_symlink():
            bad('unexpected_file', f'{PACKS_DIR!r} is in the folder and the manifest (format {FORMAT}) brings no packs.')
        return previews
    listed = manifest.get('packs')
    if not isinstance(listed, list) or not listed:
        bad('manifest_missing_key', f'packs is missing: a format {FORMAT_PACKS} manifest lists the packs the level needs.')
        return previews
    before = []
    _check_schema(listed, [_PACK_ENTRY], 'packs', lambda code, message: before.append((code, message)))
    for code, message in before:
        bad(code, message)
    if before:
        return previews
    for entry in listed:
        if not (PACK_ID.fullmatch(entry['id']) and 3 <= len(entry['id']) <= 64 and LEVEL_VERSION.fullmatch(entry['version'])
                and re.fullmatch(r'[0-9a-f]{64}', entry['sha256'])):
            bad('manifest_value', f"packs: {entry['id']!r} needs an id like yourname.packname, a version of three numbers "
                                  'and a sha256 of 64 lowercase hexadecimal digits.')
            return previews
    if len({entry['id'] for entry in listed}) != len(listed):
        bad('manifest_value', 'packs names one pack twice.')
        return previews
    own = [entry for entry in listed if not entry['builtin']]
    for entry in listed:
        if entry['builtin'] and (builtin_pack(entry) is None or entry != builtin_record(builtin_pack(entry))):
            bad('pack_mismatch', f"packs: {entry['id']} is marked as one of the kit's own packs and is not one "
                                 '(id, version and sha256 must be the kit\'s, with no path).')
    if not own:
        bad('manifest_value', f'format {FORMAT_PACKS} is for a level that brings a pack of its own; this one names only the '
                              f"kit's. Pack it again: it is a format {FORMAT} level.")
    if len(own) > MAX_PACKS:
        bad('packs_too_large', f'The level brings {len(own)} packs; a level may bring {MAX_PACKS}.')
    total, loaded = 0, []
    reader = pack_reader()
    for entry in own:
        name = entry['id']
        if entry['path'] != f'{PACKS_DIR}/{name}':
            bad('bad_file_name', f"packs: the path of {name} is {entry['path']!r}; it must be {PACKS_DIR}/{name}.")
            continue
        root = packs_dir / name
        if packs_dir.is_symlink() or root.is_symlink() or not root.is_dir():
            bad('missing_pack', f'{PACKS_DIR}/{name} is missing: the manifest says the level brings this pack.')
            continue
        clean = True
        for place, folders, names in os.walk(root, followlinks=False):
            for item in sorted(folders + names):
                full = Path(place) / item
                relative = full.relative_to(root).as_posix()
                shown = f'{PACKS_DIR}/{name}/{relative}'
                if full.is_symlink() or not (full.is_dir() or full.is_file()):
                    bad('unexpected_pack_file', f'{shown!r} is a link or a special file. A pack holds plain data files only.')
                    clean = False
                elif full.is_dir():
                    if '/' in relative:
                        bad('unexpected_pack_file', f'{shown!r}: a pack\'s folders are one level deep.')
                        clean = False
                else:
                    total += full.stat().st_size
                    with open(full, 'rb') as file:
                        head = file.read(16)
                    data = relative == 'pack.json' or (PACK_FILE.fullmatch(relative) and relative.endswith(PACK_DATA_SUFFIXES))
                    kind = None if data else sniff_executable(head)
                    if full.suffix.lower() in EXECUTABLE_EXTENSIONS or kind:
                        bad('executable_in_pack', f"{shown!r} is a program ({kind or 'by its name'}). A pack is data: nothing in "
                                                  'it is ever run, and nothing that could be is accepted.')
                        clean = False
                    elif not data:
                        bad('unexpected_pack_file', f"{shown!r} is not a file a shared pack holds: only pack.json and the "
                                                    f"{', '.join(PACK_DATA_SUFFIXES)} files it lists.")
                        clean = False
        if not clean:
            continue
        if reader is None:
            (bad if strict else skip)('pack_validator_unavailable',
                                      f'{PACKS_DIR}/{name} was not checked: packs are checked with the mod kit\'s reader '
                                      '(modkit/kit/packs.py, with numpy), which is not beside this tool.')
            continue
        try:
            pack = read_pack(root, name)
        except ShareError as error:
            bad(error.code, str(error))
            continue
        loaded.append(pack)
        real = pack_record(pack, entry['path'], entry['preview'])
        wrong = sorted(key for key in real if entry.get(key) != real[key])
        if wrong:
            bad('pack_mismatch', f"packs: the entry for {name} does not describe the pack in {PACKS_DIR}/{name} "
                                 f"({', '.join(wrong)} differ" + ('; the sha256 of its pack.json is ' + pack.sha256
                                                                   if 'sha256' in wrong else '') + ').')
        if entry['preview'] is not None:
            if entry['preview'] != pack_preview_name(name):
                bad('bad_file_name', f"packs: the preview of {name} is {entry['preview']!r}; it must be {pack_preview_name(name)}.")
            else:
                previews.add(entry['preview'])
    if packs_dir.is_dir() and not packs_dir.is_symlink():
        for extra in sorted(packs_dir.iterdir(), key=lambda item: item.name):
            if extra.name not in {entry['id'] for entry in own}:
                bad('unexpected_pack_file', f'{PACKS_DIR}/{extra.name!r} is not a pack the manifest lists.')
    if total > MAX_PACKS_BYTES:
        bad('packs_too_large', f'The level\'s packs hold {total} bytes in all; the limit is {MAX_PACKS_BYTES}.')
    if reader is not None and len(loaded) > 1:
        try:
            reader.check_together(loaded)
        except reader.PackError as error:
            bad('pack_collision', f'The level\'s packs cannot go into one game: {error}.')
    for message in collisions(own, held or ()):
        bad('pack_collision', f'This level cannot join the library as it is: {message}.')
    return previews


def validate_folder(folder, *, strict=False, held=None):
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
            if len(problems) == before and manifest['format'] not in FORMATS:
                bad('unsupported_format', f"format is {manifest['format']}; this tool checks formats {FORMAT} and {FORMAT_PACKS}.")
            if len(problems) != before:
                manifest = None     # checks that read manifest values are left out; file checks still run
            else:
                _check_manifest(manifest, result['slug'], bad, strict, skip)

    listed = [name for name in (manifest['files']['previews'] if manifest else ())
              if PREVIEW_NAME.fullmatch(name)]
    # The one level archive the manifest names: the current name, or the name used before the rename.
    if manifest and manifest['files']['level'] in LEVEL_ZIPS:
        level_name = manifest['files']['level']
    else:
        level_name = next((name for name in LEVEL_ZIPS if (folder / name).is_file()), LEVEL_ZIP)
    hosted = manifest['files']['audio'] if manifest and manifest['audio']['included'] \
        and manifest['files']['audio'] in HOSTED_AUDIO_NAMES else None
    # The level's own asset packs (format 4): packs/<id>/ and one preview sheet for each.
    pack_previews = _check_packs(folder, manifest, bad, skip, strict, held) if manifest else set()
    brings = bool(manifest) and manifest['format'] == FORMAT_PACKS
    # The optional poster: expected only when files.poster names it, so an unlisted poster.jpg is a stray file.
    poster = POSTER_NAME if manifest and manifest['files'].get('poster') == POSTER_NAME else None
    expected = {MANIFEST, level_name, 'cover.png', *listed, *([hosted] if hosted else []), *pack_previews,
                *([poster] if poster else [])}
    total = 0
    present = set()
    for entry in sorted(folder.iterdir(), key=lambda item: item.name):
        if entry.name == PACKS_DIR and (brings or manifest is None) and entry.is_dir() and not entry.is_symlink():
            total += sum(file.stat().st_size for file in entry.rglob('*') if file.is_file() and not file.is_symlink())
            continue                    # checked file by file above
        if entry.name == PACKS_DIR and manifest and not brings:
            continue                    # reported above
        plain = entry.is_file() and not entry.is_symlink()
        total += entry.stat().st_size if plain else 0
        if plain and entry.name not in expected and (entry.suffix.lower() in AUDIO_EXTENSIONS
                                                     or entry.name in HOSTED_AUDIO_NAMES):
            bad('undeclared_audio', f'{entry.name!r} is audio the manifest does not declare. A level hosts audio only '
                                    'as files.audio, with audio.included, a licence and a statement.')
        elif not plain or entry.name not in expected and not (manifest is None and (PREVIEW_NAME.fullmatch(entry.name)
                                                                                    or entry.name == POSTER_NAME)):
            bad('unexpected_file', f'{entry.name!r} is not a file "pack" writes or the manifest lists.')
        else:
            present.add(entry.name)
    if total > MAX_FOLDER_BYTES:
        bad('folder_too_large', f'The folder holds {total} bytes; the limit is {MAX_FOLDER_BYTES}.')

    images = [('cover.png', MAX_COVER_BYTES)] + [(name, MAX_PREVIEW_BYTES) for name in sorted(present)
                                                 if PREVIEW_NAME.fullmatch(name) or name in pack_previews]
    for name in sorted(pack_previews - present):
        bad('missing_file', f'{name} is listed as the preview of a pack and is missing.')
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
    if poster:
        if poster in present:
            _check_poster(folder / poster, bad)
        else:
            bad('missing_file', f'{poster} is listed in files.poster and is missing.')
    if manifest is None and not any(PREVIEW_NAME.fullmatch(name) for name in present):
        bad('no_preview', 'The folder has no preview image.')

    if hosted:
        _check_hosted_audio(folder / hosted, hosted, manifest, hosted in present, bad)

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
    if manifest and manifest['format'] == FORMAT_PACKS:
        result['packs'] = manifest.get('packs')
    return result


def validate(folders=(), *, all_in=None, strict=False, index=None):
    """Check level folders, and with ``all_in`` every folder in a library and the library's own files.

    ``index`` is a library (a folder of packed levels, or its index.json) the levels are meant to join: a pack id,
    enemy-set name or prop-material name it already holds under another pack is reported (``pack_collision``).
    With ``all_in`` the library is checked against itself in the same way."""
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
    def held(folder):
        slug = Path(folder).resolve().name
        found = catalogue(index, skip_slug=slug) if index is not None else []
        if all_in is not None:
            found = found + catalogue(all_in, skip_slug=slug, scan=True)
        return found

    levels = [validate_folder(folder, strict=strict, held=held(folder)) for folder in folders]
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
    preview_options = (
        (('--preview-times',), dict(type=float, nargs='+', metavar='SECONDS',
                                    help='Render the preview frames at these times instead of the moments chosen from '
                                         'the chart (its densest groups of enemies and each set piece\'s peak).')),
        (('--stand-ins',), dict(action='store_true',
                                help='Draw enemies as the simulator\'s amber stand-ins instead of the mod kit\'s models.')))
    for names, options in preview_options:
        p.add_argument(*names, **options)
    p.add_argument('--overwrite', action='store_true')
    sequences_help = ('The sequence cache "gunkata setup" wrote (default: $GUNKATA_SEQUENCES, '
                      'else local-data/sequences.json).')
    p.add_argument('--sequences', type=Path, help=sequences_help)
    p.add_argument('--source-url', help='https link to the exact recording the level was charted to. Needed for '
                                        'the public index.')
    p.add_argument('--start-offset-hint', type=float,
                   help='Seconds into the linked recording at which the charted audio starts, when it is not 0.')
    p.add_argument('--backup-url', action='append', default=[], metavar='"URL [SECONDS]"',
                   help=f'Another upload of the same recording, tried when the first link fails (blocked in a '
                        f'country, taken down). Repeat for up to {MAX_BACKUP_SOURCES}; a number after a space is '
                        'that upload\'s start-offset hint.')
    p.add_argument('--release-note', help='Which release of the song the level was charted to, in a few words '
                                          '(an album, a year, "radio edit"). Shown to players looking for it.')
    p.add_argument('--release-notes', help=f'What changed in this version of the level and which parts to try again, '
                                           f'in a few lines (at most {MAX_RELEASE_NOTES_CHARS} characters). Shown in '
                                           'the app beside "Update available".')
    p.add_argument('--no-source', action='store_true', help='Pack without a link, for local use only.')
    p.add_argument('--description', help='Replaces the description in level.pw.')
    p.add_argument('--tag', action='append', default=[], help='A world or theme tag; repeat for several.')
    p.add_argument('--added', help='The date the level entered the library, YYYY-MM-DD.')
    p.add_argument('--updated', help='The day this version of the level is published, YYYY-MM-DD (default: today). '
                                     'The app offers "Update" to copies installed before it.')
    p.add_argument('--include-audio', action='store_true',
                   help='Host the audio beside the level. Only with --licence and --licence-note.')
    p.add_argument('--audio-file', type=Path, help='The file to host instead of the level\'s own audio (Ogg or MP3).')
    p.add_argument('--licence', help=f"Why the audio may be shared: one of {', '.join(AUDIO_LICENCES)}.")
    p.add_argument('--licence-note', help='A sentence saying so in your own words.')
    p.add_argument('--level-version', help=f"The level's own version, three numbers (default {DEFAULT_LEVEL_VERSION}).")
    p.add_argument('--index', action='store_true',
                   help='Pack for the public index: refuse a stock-game level (the index carries mod-kit levels only).')
    p.add_argument('--fingerprint', type=Path,
                   help='A fingerprint already computed with the same definition, as JSON (the desktop app passes it).')
    p.add_argument('--packs-dir', type=Path,
                   help='Where the level\'s own asset packs are, one folder per pack id. Default: beside the level, '
                        '"Name.packs" for "Name.zip", where the level builder writes them.')
    p.add_argument('--poster', type=Path, metavar='FILE',
                   help='A larger copy of the cover (PNG or JPEG, portrait 9:16 within 2%%; nothing is cropped), written '
                        'as poster.jpg, 576 x 1024. Without it pack uses "Name.poster.png", "Name.poster.jpg" or a PNG '
                        'in posters/ beside the level, when it is the same picture as the cover. Needs Pillow.')
    p.add_argument('--no-poster', action='store_true', help='Write no poster, and look for none.')
    p.add_argument('--json', action='store_true', help='Print one JSON line instead of sentences.')
    p = commands.add_parser('previews', help='Render a packed level\'s preview frames again; nothing else changes.')
    p.add_argument('level', type=Path, help='The built level the folder was packed from.')
    p.add_argument('folder', type=Path)
    for names, options in preview_options:
        p.add_argument(*names, **options)
    p = commands.add_parser('set-source', help='Record the link to the charted recording in a packed folder.')
    p.add_argument('folder', type=Path)
    p.add_argument('--source-url', help='Replace the primary link.')
    p.add_argument('--start-offset-hint', type=float)
    p.add_argument('--backup-url', action='append', default=[], metavar='"URL [SECONDS]"',
                   help='Add a backup link (another upload of the same recording); repeat for several.')
    p.add_argument('--remove-backup-url', action='append', default=[], metavar='URL', help='Take a backup link out.')
    p.add_argument('--clear-backups', action='store_true', help='Take every backup link out.')
    p.add_argument('--release-notes', help='Replace the release notes (what changed in this version); "" takes them out.')
    p.add_argument('--updated', help='The day this version of the level was published, YYYY-MM-DD.')
    for name, text in (('install', 'Add your own audio to a shared level.'),
                       ('check', 'Only compare your audio with a shared level; write nothing.')):
        p = commands.add_parser(name, help=text)
        p.add_argument('folder', type=Path)
        if name == 'install':
            p.add_argument('output', type=Path)
            p.add_argument('--overwrite', action='store_true')
        p.add_argument('--audio', type=Path, help='Your copy of the song. Not needed when the level includes its audio.')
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
                   help='The public index\'s rules: also fail a level with no source link, a stock-game level '
                        '(one that needs nothing of the mod kit), and a "gunkata inspect" check that cannot run.')
    p.add_argument('--index', type=Path, metavar='LIBRARY',
                   help='The library the levels are meant to join: a folder of packed levels, or its index.json. A pack '
                        'id, enemy-set name or prop-material name it already has from another pack is refused '
                        '(pack_collision); the same pack, byte for byte, is fine.')
    p.add_argument('--json', action='store_true', help='Print one JSON report instead of sentences.')
    args = parser.parse_args(argv)
    as_json = getattr(args, 'json', False)
    try:
        if args.command == 'validate':
            if not args.folders and args.all is None:
                raise ShareError('nothing_to_validate', 'Name at least one level folder, or pass --all DIR.')
            report = validate(args.folders, all_in=args.all, strict=args.strict, index=args.index)
            print(json.dumps(report) if as_json else '\n'.join(describe_validation(report)))
            return 0 if report['ok'] else 1
        if args.command == 'set-source':
            if not (args.source_url or args.backup_url or args.remove_backup_url or args.clear_backups
                    or args.release_notes is not None or args.updated is not None):
                raise ShareError('bad_source', 'Give --source-url, --backup-url, --remove-backup-url, --clear-backups, '
                                               '--release-notes or --updated.')
            manifest = set_source(args.folder, args.source_url, args.start_offset_hint, add_backups=args.backup_url,
                                  remove_backups=args.remove_backup_url, clear_backups=args.clear_backups,
                                  release_notes=args.release_notes, updated=args.updated)
            print(f"{args.folder}: source is now {manifest['source']['url'] if manifest['source'] else 'none'}")
            for backup in manifest.get('backup_sources') or []:
                print(f"  backup: {backup['url']}")
            return 0
        precomputed = getattr(args, 'fingerprint', None)
        if args.command != 'index' and not precomputed:
            try:
                import numpy  # noqa: F401
            except ImportError:
                raise ShareError('no_numpy', 'This command needs numpy: python3 -m pip install numpy') from None
        if args.command == 'pack':
            folder = pack(args.level, args.outdir, song_title=args.song_title, artist=args.artist,
                          mapper=args.mapper, slug=args.slug, previews=not args.no_previews,
                          preview_times=args.preview_times, preview_models=not args.stand_ins,
                          ffmpeg=args.ffmpeg, overwrite=args.overwrite, sequences=args.sequences,
                          source_url=args.source_url, start_offset_hint=args.start_offset_hint,
                          backup_urls=args.backup_url, release_note=args.release_note, release_notes=args.release_notes, updated=args.updated, no_source=args.no_source, description=args.description, tags=args.tag, added=args.added,
                          include_audio=args.include_audio, audio_file=args.audio_file, licence=args.licence,
                          licence_note=args.licence_note, level_version=args.level_version, for_index=args.index,
                          packs_dir=args.packs_dir, poster=args.poster, no_poster=args.no_poster,
                          fingerprint_data=json.loads(precomputed.read_text(encoding='utf-8')) if precomputed else None)
            manifest = json.loads((folder / MANIFEST).read_text(encoding='utf-8'))
            if as_json:
                print(json.dumps({'ok': True, 'folder': str(folder), 'slug': manifest['slug'],
                                  'title': manifest['title'], 'version': manifest['version'],
                                  'requires': manifest['requires'], 'previews': len(manifest['files']['previews']),
                                  'source': manifest['source'], 'backup_sources': manifest.get('backup_sources', []),
                                  'audio_included': manifest['audio']['included'],
                                  'format': manifest['format'], 'packs': manifest.get('packs', []),
                                  'poster': manifest['files'].get('poster')}))
                return 0
            print(f'Packed {folder}')
            print(f"  source: {manifest['source']['url'] if manifest['source'] else 'none (TODO: set-source before it is published)'}")
            for backup in manifest.get('backup_sources') or []:
                print(f"  backup: {backup['url']}")
            if manifest['audio']['included']:
                print(f"  audio: included as {manifest['files']['audio']} ({manifest['audio']['licence']})")
            print(f"  version: {manifest['version']}")
            print(f"  requires: {', '.join(manifest['requires']) or 'nothing (a stock-game level: not for the public index)'}")
            print(f"  previews: {len(manifest['files']['previews'])}")
            print(f"  poster: {manifest['files'].get('poster') or 'none'}")
            print(f"  sequences: {len(manifest['sequences'])} named, none carried")
            for entry in manifest.get('packs', []):
                print(f"  pack: {entry['id']} {entry['version']}" + (' (the kit\'s own)' if entry['builtin'] else
                      f" \"{entry['name']}\" by {entry['author']}, {entry['bytes']} bytes, in {entry['path']}/"))
        elif args.command == 'previews':
            frames = repreview(args.level, args.folder, times=args.preview_times, enemy_models=not args.stand_ins)
            print(f"Rendered {len(frames)} preview frame(s) in {args.folder}")
        elif args.command in ('install', 'check'):
            say = (lambda text: print(json.dumps({'progress': text}), flush=True)) if as_json \
                else (lambda text: print(text + '...', flush=True))
            checking = args.command == 'check'
            report = install(args.folder, args.audio or None, None if checking else args.output,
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
