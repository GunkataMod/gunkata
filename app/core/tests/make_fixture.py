#!/usr/bin/env python3
"""Build a small level library and audio files for the Rust tests, with the repository's own tools.

    make_fixture.py OUTDIR   ->  OUTDIR/library/{index.json, stock-song-arena/, kit-song-arena/, cleared-song-arena/}
                                 OUTDIR/built-kit.zip (a built level with its song), built-stock.zip, built-paint.zip, OUTDIR/preview.png, OUTDIR/ratings.json
                                 OUTDIR/right.wav (the charted song, starting 250 ms late), OUTDIR/wrong.wav
                                 OUTDIR/sequences.json (a synthetic sequence cache), OUTDIR/built.pw_seq
                                 OUTDIR/built-pack.zip and built-pack.packs/ (a level with its own enemy pack), OUTDIR/library-packs/ (it, shared)
"""
import importlib.util
from pathlib import Path
import shutil
import sys

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo), str(repo / 'tests')]     # the gunkata package, and the tests' synthetic sequences
spec = importlib.util.spec_from_file_location('test_share', repo / 'tests' / 'test_share.py')
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
share = helpers.share

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
ffmpeg = shutil.which('ffmpeg')
samples = helpers.song(11, 20)
share.encode_ogg(ffmpeg, samples, helpers.RATE, out / 'charted.ogg')
audio = (out / 'charted.ogg').read_bytes()
SOURCE = 'https://example.org/watch?v=charted'
for title, options in (('Stock Song - Arena', {}), ("Kit Song - Arena", {'obstacle_set': 'Hidden', 'enemy_set': 'Marines'})):
    level = helpers.level_zip(out / 'level.zip', audio, title=title, **options)
    share.pack(level, out / 'library', previews=False, source_url=SOURCE, tags=['arena'], added='2026-11-01')
# A level whose submitter cleared the audio: it is hosted beside the level and needs no fetching.
level = helpers.level_zip(out / 'level.zip', audio, title='Cleared Song - Arena')
share.pack(level, out / 'library', previews=False, source_url=SOURCE, include_audio=True, licence='own work',
           licence_note='I wrote and recorded this piece myself.', added='2026-11-20')
# A built level, song inside, as the Submit page takes it.
helpers.level_zip(out / 'built-kit.zip', audio, title='Kit Song - Arena', obstacle_set='Hidden', enemy_set='Marines')
# The stock-game build of the same level: the Submit page refuses it.
helpers.level_zip(out / 'built-stock.zip', audio, title='Kit Song - Arena (stock)')
# A level that needs the kit only for its prop colours.
helpers.level_zip(out / 'built-paint.zip', audio, title='Paint Song - Arena', material='(DoNotEdit)LiveMat_Paint_Red')
(out / 'preview.png').write_bytes(helpers.png(96, 64))
(out / 'ratings.json').write_text('{"format": 1, "repository": "o/r", "levels": {"stock-song-arena": {"average": 4.25, "count": 4, '
                                  '"thread": "https://github.com/o/r/issues/7"}, "kit-song-arena": {"average": null, "count": 0, '
                                  '"thread": "https://github.com/o/r/issues/8"}, "cleared-song-arena": {"average": 5, "count": 1, '
                                  '"thread": "https://evil.example/x"}}}')
share.build_index(out / 'library')
# A level that brings its own enemies, made by the real tools: the test level's pack (docs/packs.md), a built level
# that names it with the pack beside it ("Name.packs/"), and a library of that level packed in format 4.
pack_source = repo / 'gunkata' / 'levels' / 'sentinels_test' / 'packs' / 'example.sentinel-squad'
pack = share.read_pack(pack_source)
helpers.level_zip(out / 'built-pack.zip', audio, title='Squad Song - Arena', obstacle_set='Hidden',
                  enemy_set=pack.provides['enemy_sets'][0], packs=[helpers.needs(pack)])
shutil.rmtree(out / 'built-pack.packs', ignore_errors=True)
shutil.copytree(pack_source, out / 'built-pack.packs' / pack.id)
shared = share.pack(out / 'built-pack.zip', out / 'library-packs', previews=False, source_url=SOURCE, added='2026-11-29')
shutil.copytree(out / 'library' / 'kit-song-arena', out / 'library-packs' / 'kit-song-arena')
share.build_index(out / 'library-packs')
# What the fake helper "reads from the game file", and the dictionary a built level carries.
shutil.copy(helpers.sequence_fixture.PATH, out / 'sequences.json')
(out / 'built.pw_seq').write_bytes(helpers.sequence_dictionary())
helpers.write_wav(out / 'right.wav', helpers.shifted(samples, 0.25))
helpers.write_wav(out / 'wrong.wav', helpers.song(12, 20))
