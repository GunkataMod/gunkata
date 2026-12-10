"""Prove the nine levels still build to the same bytes.

Builds each registered level the way `python3 -m gunkata cinematic` does (Hard chart, the Gunkata mod-kit build
by default, `--stock` for the stock-game one), but with the tests' synthetic enemy sequences and skeletons
(tests/sequence_fixture.py, tests/skeleton_fixture.py) and a silent Ogg stand-in for the song, so it needs no game file and no recording.
Each member of the ZIP is hashed except `song.ogg`; the hashes are compared with tests/fixtures/build_hashes.json.

    python3 tools/build_hashes.py              # compare every level with the recorded hashes; exit 1 on a change
    python3 tools/build_hashes.py --write      # record the current hashes (only when a change is intended)
    python3 tools/build_hashes.py halo pirates # only these levels

The stand-in is a two-page Ogg Vorbis stream that holds a valid identification header and the song's length,
and no sound. The builds are not playable levels: they exist to be hashed.

A change in a level's hashes is either intended (a level was revised: say so and rewrite the record with
`--write`) or a regression in shared code. The plan's promise is that only a declared revision changes a level.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
RECORD = ROOT / 'tests' / 'fixtures' / 'build_hashes.json'
RATE = 48000

# The nine levels and the length of the recording each is charted to (the same lengths as their own tests).
LEVELS = {
    'derezzed': 105.047,
    'genesis': 235.009,
    'emperor': 259.738,
    'halo': 238.336,
    'fates': 202.501,
    'saga': 196.905,
    'matrix': 285.4,
    'pirates': 183.577,
    'rapture': 254.05,
}


def _crc(data):
    """The Ogg page checksum (CRC-32, polynomial 0x04C11DB7, no reflection)."""
    value = 0
    for byte in data:
        value ^= byte << 24
        for _ in range(8):
            value = ((value << 1) ^ 0x04C11DB7) if value & 0x80000000 else value << 1
            value &= 0xFFFFFFFF
    return value


def _page(flags, granule, sequence, payload):
    header = b'OggS\x00' + bytes([flags]) + struct.pack('<qII', granule, 0x67756E6B, sequence) + b'\x00\x00\x00\x00'
    lacing = bytes([255] * (len(payload) // 255) + [len(payload) % 255])
    page = bytearray(header + bytes([len(lacing)]) + lacing + payload)
    page[22:26] = struct.pack('<I', _crc(bytes(page)))
    return bytes(page)


def stand_in(seconds, rate=RATE):
    """A silent Ogg Vorbis stand-in of the given length: an identification header and an end page, no sound."""
    ident = (b'\x01vorbis' + struct.pack('<IBIiii', 0, 2, rate, 0, 0, 0) + bytes([0xB8]) + b'\x01')
    return _page(2, 0, 0, ident) + _page(4, round(seconds * rate), 1, b'')


def _prepare():
    for folder in (ROOT, ROOT / 'tests', ROOT / 'tools'):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    import sequence_fixture  # noqa: F401  points gunkata.sequences at the synthetic definitions
    import skeleton_fixture  # noqa: F401  and gunkata.packkit at synthetic skeletons: no game file is read


def build(key, *, modkit=True):
    """The ZIP bytes of one level, built as `cinematic` builds it, on synthetic sequences and the silent stand-in."""
    _prepare()
    from gunkata.export import build_scene
    from gunkata.scenes import SONGS, song_scene

    # At the recording's whole length, as the levels' own tests build them. (`cinematic` cuts the song of a level
    # with `ends` set and builds on the cut; the harness does not, so that it needs no recording to cut.)
    seconds = LEVELS[key]
    import sequence_fixture
    with sequence_fixture.with_extras():          # the stock names released levels use beyond the chart kit's
        draft, stage, _ = song_scene(key, seconds, modkit=modkit, difficulty='Hard')
    title, artist = SONGS[key]
    if not modkit:
        title += ' (stock)'
    return build_scene(draft, title=title, audio=stand_in(seconds), artist=artist, stage=stage, variants=None)


def hashes(key, *, modkit=True):
    """sha256 of every ZIP member but the song, by member name, and of them all together."""
    import io
    import zipfile

    members = {}
    with zipfile.ZipFile(io.BytesIO(build(key, modkit=modkit))) as archive:
        for name in sorted(archive.namelist()):
            if name != 'song.ogg':
                members[name] = hashlib.sha256(archive.read(name)).hexdigest()
    whole = hashlib.sha256(json.dumps(members, sort_keys=True).encode()).hexdigest()
    return {'all': whole, 'members': members}


def record():
    return json.loads(RECORD.read_text()) if RECORD.exists() else {}


def compare(keys, *, builds=('modkit', 'stock'), report=print):
    """Rebuild and compare; return a list of (key, build, what differs)."""
    saved = record()
    changed = []
    for key in keys:
        for kind in builds:
            started = time.time()
            now = hashes(key, modkit=kind == 'modkit')
            then = saved.get(key, {}).get(kind)
            if then is None:
                changed.append((key, kind, 'no recorded hash'))
                state = 'NOT RECORDED'
            elif then['all'] != now['all']:
                names = sorted(set(then['members']) | set(now['members']))
                # A member's name carries the level's identity hash, so a change shows as one name gone, one new.
                differ = [n for n in names if then['members'].get(n) != now['members'].get(n)]
                changed.append((key, kind, ', '.join(differ)))
                state = 'CHANGED: ' + ', '.join(differ)
            else:
                state = 'same'
            report(f'{key:10} {kind:7} {time.time() - started:5.1f} s  {state}')
    return changed


def write(keys, *, builds=('modkit', 'stock'), report=print):
    saved = record()
    for key in keys:
        for kind in builds:
            saved.setdefault(key, {})[kind] = hashes(key, modkit=kind == 'modkit')
            report(f'{key:10} {kind:7} recorded {saved[key][kind]["all"][:16]}')
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(json.dumps(saved, indent=1, sort_keys=True) + '\n')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('levels', nargs='*', help='Level keys (default: all nine).')
    parser.add_argument('--write', action='store_true', help='Record the current hashes instead of comparing.')
    parser.add_argument('--modkit-only', action='store_true', help='Only the Gunkata (mod-kit) build.')
    args = parser.parse_args(argv)
    unknown = [key for key in args.levels if key not in LEVELS]
    if unknown:
        parser.error(f'not one of the nine: {", ".join(unknown)}')
    keys = args.levels or list(LEVELS)
    builds = ('modkit',) if args.modkit_only else ('modkit', 'stock')
    if args.write:
        write(keys, builds=builds)
        return 0
    changed = compare(keys, builds=builds)
    if changed:
        print(f'\n{len(changed)} build(s) differ from {RECORD.relative_to(ROOT)}. If the change is intended, '
              'say which level was revised and why, then run with --write.')
        return 1
    print('\nEvery build matches its recorded hash.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
