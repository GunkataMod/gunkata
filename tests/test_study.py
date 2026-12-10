"""Synthetic, offline tests for the study readers and passage comparison."""
import contextlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock

from gunkata.study import cli, common, nrbf, pack, songs
from gunkata.body import versus


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        saved = {name: getattr(common, name) for name in ('OUT', 'CHARTS', 'PACK', 'OBB')}
        self.addCleanup(lambda: [setattr(common, name, value) for name, value in saved.items()])

    def test_check_out(self):
        with self.assertRaises(common.StudyError):
            common.check_out(common.REPO / 'tracked-study')
        local = common.REPO / 'local-data' / 'study'
        self.assertEqual(common.check_out(local), local.resolve())
        self.assertEqual(common.check_out(self.path), self.path.resolve())

    def test_configure(self):
        out = self.path / 'study'
        self.assertEqual(common.configure(out), out.resolve())
        self.assertTrue(out.is_dir())
        self.assertEqual(common.OUT, out.resolve())
        self.assertEqual(common.CHARTS, common.OUT / 'charts')
        self.assertEqual(common.PACK, common.OUT / 'pack')

    def test_nrbf_string_and_primitive_array(self):
        header = b'\x00' + struct.pack('<iiii', 1, -1, 1, 0)
        string = b'\x06' + struct.pack('<i', 1) + b'\x05hello'
        array = b'\x0f' + struct.pack('<iiBiii', 1, 3, 8, 4, -2, 9)
        for record, expected in ((string, 'hello'), (array, [4, -2, 9])):
            stream = header + record + b'\x0b'
            with self.subTest(expected=expected):
                value, consumed = nrbf.load(stream)
                self.assertEqual(value, expected)
                self.assertEqual(consumed, len(stream))

    def test_official_grid_sections_and_duplicate_start(self):
        def section(name, start, samples, bpm, new):
            return dict(name=name, startSample=start, samplesPerBeat=samples, bpm=bpm,
                        beatsPerMeasure=4, startNewMeasure=new)
        first = section('first', 0, 22050, 120, True)
        second = section('second', 66150, 14700, 180, False)
        grid = songs.official_grid({'sampleRate': 44100, 'tempoSectionsAsStored': [first, second]}, 3)
        self.assertEqual(grid['beats'], [0, 0.5, 1, 1.5, 1.83333, 2.16667, 2.5, 2.83333])
        self.assertEqual(grid['barStarts'], [0, 4])
        self.assertEqual([s['firstBeat'] for s in grid['sections']], [0, 3])
        old = section('old', 66150, 22050, 120, True)
        duplicate = songs.official_grid({'sampleRate': 44100,
                                         'tempoSectionsAsStored': [first, old, second]}, 3)
        self.assertEqual(duplicate, grid)

    def test_music_rows_and_structure(self):
        layers = ('kick', 'snare', 'hats', 'crash', 'bass', 'other', 'vocals', 'mix')
        feat = {'steps': {layer: [i + 0.126 for i in range(16)] for layer in layers},
                'grid': {'beats': [0.0, 0.8, 1.4, 2.4]},
                'bars': [{'bar': 7, 'beats': 2, 'firstBeat': 1, 'loud_db': {'mix': -9.5}, 'time': 0.8}],
                'structure': {'segments': [{'label': 'verse'}], 'repeat_of': [None], 'novelty': [0.2]},
                'events': [{'time': 1}], 'key': 'C'}
        rows = songs.music_rows(feat)
        self.assertEqual([r['t'] for r in rows[:8]], [0, .2, .4, .6, .8, .95, 1.1, 1.25])
        self.assertEqual((rows[0]['bar'], rows[0]['beat_in_bar'], rows[0]['bar_db']), (None, None, None))
        self.assertEqual((rows[4]['bar'], rows[4]['beat_in_bar'], rows[4]['bar_db']), (7, 0, -9.5))
        self.assertEqual((rows[8]['bar'], rows[8]['beat_in_bar']), (7, 1))
        self.assertIsNone(rows[12]['bar'])
        self.assertEqual(rows[5]['step'], 5)
        for layer in layers:
            self.assertEqual(rows[5][layer], 5.13)
        result = songs.structure(feat, 120)
        self.assertEqual(result['bpm'], 120)
        for key in ('segments', 'repeat_of', 'novelty'):
            self.assertEqual(result[key], feat['structure'][key])
        self.assertEqual(result['events'], feat['events'])
        self.assertEqual(result['key'], 'C')
        self.assertEqual(result['bars'][0], {'bar': 7, 'time': .8, 'db': -9.5,
                                             'vocal_presence': None, 'flags': None, 'feel': None})

    def test_scene_wem(self):
        xml = ('<SoundBanks><File Id="123"><ShortName>Music\\X.wav</ShortName></File>'
               '<File Id="456"><ShortName>Music\\Y.wav</ShortName></File></SoundBanks>')
        for scene, audio in [('A', 'audio/x.WAV'), ('B', 'audio/Y.wav'), ('C', 'audio/no.wav')]:
            (self.path / (scene + '_Hard.json')).write_text(json.dumps({'meta': {'scene': scene, 'audioPath': audio}}))
        self.assertEqual(songs.scene_wem(xml, self.path), {'A': '123', 'B': '456'})

    def test_decoder(self):
        with mock.patch.dict(os.environ, {'PATH': str(self.path)}, clear=True):
            with self.assertRaisesRegex(common.StudyError, 'vgmstream'):
                songs.decoder()
            os.environ['GUNKATA_VGMSTREAM'] = str(self.path / 'decoder')
            self.assertEqual(songs.decoder(), str(self.path / 'decoder'))

    def test_koreography_grid(self):
        chart = {'meta': {'tempoSections': [{'startTime': .5, 'bpm': 120}]}}
        grid = pack.koreography_grid(chart, 10)
        self.assertEqual(grid['beat_times'][:6], [.5, 1, 1.5, 2, 2.5, 3])
        self.assertEqual(grid['bars'][:3], [{'bar': 0, 'beat': 0, 't': .5},
                                            {'bar': 1, 'beat': 4, 't': 2.5},
                                            {'bar': 2, 'beat': 8, 't': 4.5}])
        chart['meta']['tempoSections'].append({'startTime': 2, 'bpm': 60})
        self.assertEqual(pack.koreography_grid(chart, 10)['beat_times'][:6], [.5, 1, 1.5, 2, 3, 4])

    def test_cli_errors(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                cli.main(['--only', 'nonsense'])
            self.assertEqual(caught.exception.code, 2)
        for args in (['--out', str(self.path), '--only', 'charts'],
                     ['songs', '--out', str(self.path), '--game-file', str(self.path / 'missing.obb')]):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(cli.main(args), 2)
                self.assertIn('study:', err.getvalue())

    def test_versus_compare(self):
        windows = []
        for i in range(4):
            windows.append({'bar0': i * 8, 'counts': {'shots': i + 1, 'whips': 4 - i,
                            'leans': i % 2, 'squats': i, 'gates': 0},
                            'exertion': i + 1, 'rest_offsets': list(range(i)), 'db': -10 + i,
                            '_bag': {'a': i + 1, 'b': 4 - i, 'c': i % 2}})
        result = versus.compare({'wins': windows}, {'wins': windows})
        for key in ('verbs', 'effort', 'rests'):
            self.assertEqual(result['parts'][key], 1.0)
        self.assertGreater(result['agreement'], .5)
        empty = versus.compare({'wins': windows}, {'wins': []})
        self.assertEqual(len(empty['windows']), 4)


if __name__ == '__main__':
    unittest.main()


class SongsRunWithoutDecoderTests(unittest.TestCase):
    """study songs end to end on a fake game file, a fake decoder and a stand-in analysis: no audio, no vgmstream."""

    def test_one_batch_at_a_time_and_nothing_left_in_temp(self):
        import json
        import os
        import sys
        import tempfile
        import zipfile
        from concurrent.futures import ThreadPoolExecutor
        from pathlib import Path
        from unittest import mock
        from gunkata.study import common, songs

        saved = (common.OUT, common.CHARTS, common.PACK, common.OBB)
        self.addCleanup(lambda: setattr(common, 'OUT', saved[0]) or setattr(common, 'CHARTS', saved[1])
                        or setattr(common, 'PACK', saved[2]) or setattr(common, 'OBB', saved[3]))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            study, temp = root / 'study', root / 'tmp'
            (study / 'charts').mkdir(parents=True)
            temp.mkdir()
            (study / 'charts' / 'INDEX.json').write_text('{}')
            for scene, short in (('A', 'a.wav'), ('B', 'b.wav'), ('C', 'a.wav')):
                (study / 'charts' / f'{scene}_Hard.json').write_text(json.dumps({'meta': {'scene': scene, 'audioPath': 'Music/' + short}}))
            xml = ('<File Id="11"><ShortName>Music\\a.wav</ShortName></File>'
                   '<File Id="22"><ShortName>Music\\b.wav</ShortName></File>')
            obb = root / 'game.obb'
            with zipfile.ZipFile(obb, 'w') as z:
                z.writestr(songs.XML, xml)
                z.writestr(songs.WEM % '11', b'wem')
                z.writestr(songs.WEM % '22', b'wem')
            decoder = root / 'fake-vgmstream'
            decoder.write_text('#!%s\nimport sys\nopen(sys.argv[2], "wb").write(b"RIFF")\n' % sys.executable)
            decoder.chmod(0o755)
            alive = []
            real_mkdtemp = tempfile.mkdtemp

            def analyse(job):
                scene, chart, audio, out = job
                alive.append(len(list(Path(audio).parent.glob('*.wav'))))
                Path(out).write_text(json.dumps({'duration': 10.0}))
                return scene, 0.0, 1.0, 4, 0.0

            with mock.patch.dict(os.environ, {'GUNKATA_VGMSTREAM': str(decoder)}), \
                    mock.patch.object(songs, '_analyse', analyse), \
                    mock.patch.object(songs, 'ProcessPoolExecutor', ThreadPoolExecutor), \
                    mock.patch.object(songs.tempfile, 'mkdtemp', lambda prefix='': real_mkdtemp(prefix=prefix, dir=temp)), \
                    mock.patch('gunkata.study.index.main'):
                songs.run(str(obb), str(study), jobs=1, log=lambda s: None)
            index = json.loads((study / 'songs' / 'INDEX.json').read_text())
            self.assertEqual(index['scene_wem'], {'A': '11', 'B': '22', 'C': '11'})
            self.assertEqual(index['scene_recording']['C'], 'A')
            self.assertEqual(sorted(p.name for p in (study / 'songs').glob('*.json')), ['A.json', 'B.json', 'C.json', 'INDEX.json'])
            self.assertEqual(max(alive), 1)               # jobs=1: one decoded recording at a time
            self.assertEqual(list(temp.iterdir()), [])    # the audio is gone
