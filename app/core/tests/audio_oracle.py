#!/usr/bin/env python3
"""What tools/share_level.py makes of a set of audio files, for the Rust port to be compared with.

    audio_oracle.py OUTDIR   ->  OUTDIR/library/test-song-test-stage/   a level packed by the Python tool
                                 OUTDIR/players/*                       the charted song in several formats and shifts
                                 OUTDIR/python.zip                      the Python tool's install of players/late.wav
                                 OUTDIR/sequences.json, built.pw_seq    the sequence cache used, and the built level's dictionary
                                 OUTDIR/oracle.json                     the Python tool's check of every player file,
                                                                        and its fingerprint of players/late.wav

Needs numpy and ffmpeg, like the tool itself. The Rust tests skip the comparison without them.
"""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo), str(repo / 'tests')]     # the gunkata package, and the tests' synthetic sequences
spec = importlib.util.spec_from_file_location('test_share', repo / 'tests' / 'test_share.py')
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
share = helpers.share

out = Path(sys.argv[1])
players = out / 'players'
players.mkdir(parents=True, exist_ok=True)
ffmpeg = shutil.which('ffmpeg')
samples = helpers.song(11, 24)
share.encode_ogg(ffmpeg, samples, helpers.RATE, out / 'charted.ogg')
level = helpers.level_zip(out / 'level.zip', (out / 'charted.ogg').read_bytes())
folder = share.pack(level, out / 'library', previews=False, source_url='https://example.org/watch?v=charted')
# The player's own sequence cache (here the tests' synthetic one), and the dictionary of the level as built.
shutil.copy(helpers.sequence_fixture.PATH, out / 'sequences.json')
(out / 'built.pw_seq').write_bytes(helpers.sequence_dictionary())

helpers.write_wav(players / 'same.wav', samples)
helpers.write_wav(players / 'late.wav', helpers.shifted(samples, 0.25))
helpers.write_wav(players / 'early.wav', helpers.shifted(samples, -0.4))
helpers.write_wav(players / 'far.wav', helpers.shifted(samples, 7.0))
helpers.write_wav(players / 'wrong.wav', helpers.song(12, 24))
helpers.write_wav(players / 'long.wav', helpers.song(11, 75))


def convert(name, *options, source='late.wav'):
    done = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-y', '-i', str(players / source), *options, str(players / name)],
                          capture_output=True)
    if done.returncode:                 # an ffmpeg build without that encoder: the Rust test leaves the file out
        (players / name).unlink(missing_ok=True)


convert('late.mp3', '-c:a', 'libmp3lame', '-b:a', '128k')
convert('late.flac')
share.encode_ogg(ffmpeg, helpers.shifted(samples, 0.25), helpers.RATE, players / 'late.ogg')
convert('late.m4a', '-c:a', 'aac', '-b:a', '128k')
convert('quiet-mono-22k.wav', '-ac', '1', '-ar', '22050', '-af', 'volume=-9dB')
convert('late-44k.wav', '-ar', '44100')

checks = {}
for path in sorted(players.iterdir()):
    try:
        checks[path.name] = share.install(folder, path, None, check_only=True)
    except share.ShareError as error:
        checks[path.name] = {'ok': False, 'code': error.code, 'message': str(error)}
print_ = share.fingerprint(share.decode(ffmpeg, players / 'late.wav', share.SR, 1))
report = share.install(folder, players / 'late.wav', out / 'python.zip', overwrite=True)
(out / 'oracle.json').write_text(json.dumps({'checks': checks, 'fingerprint': print_, 'install': report}, indent=1))
