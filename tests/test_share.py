"""The audio-free sharing format: pack, install, offset correction, refusals, requirements, validation."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import skeleton_fixture  # synthetic skeletons, and small_pack(): a little valid asset pack
import importlib.util
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
import zlib

try:
    import numpy as np
except ImportError:                                    # pragma: no cover
    np = None

TOOL = Path(__file__).resolve().parents[1] / 'tools' / 'share_level.py'
spec = importlib.util.spec_from_file_location('share_level', TOOL)
share = importlib.util.module_from_spec(spec)
spec.loader.exec_module(share)

FFMPEG = shutil.which('ffmpeg')
RATE = 48000
SECONDS = 40
SOURCE = 'https://example.org/watch?v=charted'


def song(seed, seconds=SECONDS):
    """An irregular pattern of clicks and short notes: stereo float32 at 48 kHz, no two seeds alike."""
    rng = np.random.default_rng(seed)
    out = np.zeros(seconds * RATE, dtype=np.float32)
    at = 0.8
    while at < seconds - 1:
        start = int(at * RATE)
        length = int(rng.uniform(0.08, 0.35) * RATE)
        t = np.arange(length) / RATE
        note = np.sin(2 * np.pi * rng.choice([110, 165, 220, 330, 440, 660, 880, 1320]) * t) * np.exp(-t * 9)
        out[start:start + length] += 0.5 * note[:len(out) - start].astype(np.float32)
        click = rng.standard_normal(480).astype(np.float32) * np.linspace(1, 0, 480, dtype=np.float32)
        out[start:start + 480] += 0.4 * click
        at += rng.choice([0.23, 0.31, 0.47, 0.62, 0.94])
    out += 0.002 * rng.standard_normal(len(out)).astype(np.float32)
    return np.stack([out, out * 0.9], axis=1)


def write_wav(path, samples, rate=RATE):
    import wave
    with wave.open(str(path), 'wb') as file:
        file.setnchannels(samples.shape[1])
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes((np.clip(samples, -1, 1) * 32767).astype('<i2').tobytes())


def shifted(samples, seconds):
    """The same recording starting ``seconds`` later (positive) or earlier (negative)."""
    count = int(round(abs(seconds) * RATE))
    if seconds >= 0:
        return np.concatenate([np.zeros((count, 2), dtype=np.float32), samples])
    return samples[count:]


def png(width=64, height=64):
    """A real, plain grey PNG."""
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    rows = (b'\x00' + b'\x80' * width) * height
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


SEQUENCE_NAMES = ('__DefaultEnemySequence', 'BeatSpawn_Stationary')


def sequence_dictionary(names=SEQUENCE_NAMES):
    """A built level's sequence dictionary, with the synthetic definitions the tests use."""
    wanted = [entry for entry in sequence_fixture.sequences() if entry['name'] in names]
    return json.dumps({'version': '0.4', 'sequences': wanted}, ensure_ascii=False, separators=(',', ':')).encode()


def level_zip(path, audio, *, title='Test Song - Test Stage', obstacle_set='Rocks', enemy_set='Normal',
              material='(DoNotEdit)LiveMat_Props', song_length=None, sequences=None, packs=None):
    info = share.ogg_info(audio)
    level = {'version': '0.4', 'sceneDisplayName': title, 'songDisplayName': title,
             'songLength': song_length or share._number(info[0]), 'songLocation': 'song.ogg',
             'description': 'A test.', 'mapper': 'Tester', 'songArtist': 'Nobody', 'tempo': '120',
             'previewTime': 7, 'art': 'cover.png', 'maps': ['Map'], 'sharedLevelArt': 'Map_SharedArt.pw_art',
             'sequenceDictionary': 'Map_sequenceDictionary.pw_seq',
             'obstacleSet': obstacle_set, 'enemySet': enemy_set, 'difficulty': 'Normal'}
    prop = {'name': 'Box', 'components': [{'type': 'Transform', 'values': '0,0,0,0,0,0,1,1,1,1'}],
            'children': [{'name': 'Mesh', 'children': [], 'components': [
                {'type': 'MeshRenderer', 'materials': [material]},
                {'type': 'MeshFilter', 'verts': ['0,0,0', '1,0,0', '0,1,0', '1,1,0'], 'tris': [0, 1, 2, 1, 3, 2]}]}]}
    art = {'version': '0.4', 'colors': [], 'staticProps': [], 'dynamicProps': [],
           'propsDictionary': [{'key': 'Box', 'object': prop}],
           'staticCullingRanges': [{'range': '0,1', 'members': [{'name': 'Box'}, {'name': 'Box'}]}],
           'dynamicCullingRanges': []}
    beats = {'version': '0.4', 'beatData': [
        {'time': '1', 'targets': [{'enemyType': 'Normal', 'enemySequence': '__DefaultEnemySequence'}],
         'obstacles': [], 'dynamicObstacles': []},
        {'time': '2', 'targets': [{'enemySequence': 'BeatSpawn_Stationary'}, {}], 'obstacles': [{}],
         'dynamicObstacles': []}]}
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('level.pw', json.dumps(level), compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr('Map.pw_beat', json.dumps(beats), compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr('Map_SharedArt.pw_art', json.dumps(art), compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr('Map_sequenceDictionary.pw_seq', sequences or sequence_dictionary(),
                         compress_type=zipfile.ZIP_DEFLATED)
        if packs is not None:           # what the level builder records: the packs the level needs
            archive.writestr('gunkata.pw_meta', json.dumps({'format': 1, 'requires': {'packs': packs}}),
                             compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr('cover.png', png())
        archive.writestr('song.ogg', audio)
    return path


def kit_level_zip(path, audio, **options):
    """A level the public index takes: one that needs the mod kit (here, its hidden obstacles)."""
    return level_zip(path, audio, **{'obstacle_set': 'Hidden', **options})


@unittest.skipUnless(np is not None and FFMPEG, 'needs numpy and ffmpeg')
class ShareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = Path(tempfile.mkdtemp(prefix='gunkata-share-test-'))
        cls.samples = song(1)
        ogg = cls.scratch / 'charted.ogg'
        share.encode_ogg(FFMPEG, cls.samples, RATE, ogg)
        cls.audio = ogg.read_bytes()
        cls.level = level_zip(cls.scratch / 'level.zip', cls.audio)
        cls.shared = share.pack(cls.level, cls.scratch / 'shared', previews=False, source_url=SOURCE)
        cls.manifest = json.loads((cls.shared / 'manifest.json').read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)

    def wav(self, name, samples, rate=RATE):
        path = self.scratch / name
        write_wav(path, samples, rate)
        return path

    def test_pack_strips_the_audio_and_describes_the_level(self):
        manifest = self.manifest
        with zipfile.ZipFile(self.shared / 'level.gunkata.zip') as archive:
            self.assertNotIn('song.ogg', archive.namelist())
            self.assertIn('level.pw', archive.namelist())
        self.assertEqual(manifest['format'], 3)
        self.assertEqual(manifest['title'], 'Test Song - Test Stage')
        self.assertEqual(manifest['song'], {'title': 'Test Song', 'artist': 'Nobody'})
        self.assertEqual(manifest['mapper'], 'Tester')
        self.assertAlmostEqual(manifest['duration_seconds'], SECONDS, delta=0.05)
        self.assertEqual(manifest['audio']['sample_rate'], RATE)
        self.assertEqual(manifest['requires'], [])
        self.assertIsNone(manifest['modkit'])
        self.assertEqual(manifest['counts']['enemies'], {'Normal': 3})
        self.assertEqual(manifest['counts']['model_triangles'], 2)
        self.assertEqual(manifest['counts']['placed_triangles'], 4)
        self.assertEqual(manifest['files']['level_sha256'], share.sha256_file(self.shared / 'level.gunkata.zip'))
        self.assertTrue((self.shared / 'cover.png').is_file())
        self.assertAlmostEqual(manifest['audio']['fingerprint']['first_onset_seconds'], 0.8, delta=0.06)
        # The manifest is small and holds no audio: two packed byte tables and a few numbers.
        self.assertLess((self.shared / 'manifest.json').stat().st_size, 40_000)

    def test_packing_twice_gives_the_same_bytes(self):
        again = share.pack(self.level, self.scratch / 'again', previews=False, source_url=SOURCE)
        self.assertEqual(json.loads((again / 'manifest.json').read_text()), self.manifest)

    def test_round_trip_with_the_same_recording(self):
        out = self.scratch / 'same.zip'
        report = share.install(self.shared, self.wav('same.wav', self.samples), out)
        self.assertTrue(report['ok'])
        self.assertEqual(report['action'], 'none')
        self.assertGreater(report['onset_score'], 0.9)
        self.assertFalse(report['song_length_changed'])
        with zipfile.ZipFile(self.level) as before, zipfile.ZipFile(out) as after:
            self.assertEqual(sorted(before.namelist()), sorted(after.namelist()))
            for name in before.namelist():
                if name != 'song.ogg':
                    self.assertEqual(before.read(name), after.read(name), name)
            seconds, rate, _ = share.ogg_info(after.read('song.ogg'))
            self.assertEqual(rate, RATE)
            self.assertAlmostEqual(seconds, float(json.loads(after.read('level.pw'))['songLength']), delta=0.001)
            self.assertIsInstance(json.loads(after.read('level.pw'))['previewTime'], int)
        self.assertEqual(report['sha256'], share.sha256_file(out))
        self.assertEqual(report['sequences'], sorted(SEQUENCE_NAMES, key=str.lower))

    def test_a_shared_level_names_its_sequences_and_carries_none(self):
        self.assertEqual(self.manifest['sequences'], sorted(SEQUENCE_NAMES, key=str.lower))
        with zipfile.ZipFile(self.shared / 'level.gunkata.zip') as archive:
            stub = json.loads(archive.read('Map_sequenceDictionary.pw_seq'))
            self.assertEqual(stub, {'version': '0.4', 'sequences': [{'name': name}
                                                                    for name in self.manifest['sequences']]})
            for name in archive.namelist():
                body = archive.read(name)
                for word in (b'enemyAction', b'playerActionLerp', b'SequenceStartTime', b'LocalEndingPoint'):
                    self.assertNotIn(word, body, name)
        with zipfile.ZipFile(self.level) as built:
            self.assertIn(b'enemyAction', built.read('Map_sequenceDictionary.pw_seq'))

    def test_install_needs_the_players_own_sequences(self):
        audio = self.wav('needs.wav', self.samples)
        out = self.scratch / 'needs.zip'
        nowhere = self.scratch / 'no-such-cache.json'
        with self.assertRaises(share.ShareError) as caught:
            share.install(self.shared, audio, out, sequences=nowhere)
        self.assertEqual(caught.exception.code, 'no_sequences')
        self.assertIn('gunkata setup --game-file', str(caught.exception))
        # A cache from elsewhere that lacks a name the level uses.
        partial = self.scratch / 'partial-cache.json'
        entries = [entry for entry in sequence_fixture.sequences() if entry['name'] != 'BeatSpawn_Stationary']
        partial.write_text(json.dumps({'version': '0.4', 'sequences': entries}))
        with self.assertRaises(share.ShareError) as caught:
            share.install(self.shared, audio, out, sequences=partial)
        self.assertEqual(caught.exception.code, 'missing_sequences')
        self.assertIn('BeatSpawn_Stationary', str(caught.exception))
        self.assertFalse(out.exists())
        # "check" still compares the audio, and says what is missing.
        report = share.install(self.shared, audio, None, check_only=True, sequences=nowhere)
        self.assertTrue(report['ok'])
        self.assertIn('gunkata setup', report['warnings'][0])
        # The cache can be named explicitly.
        report = share.install(self.shared, audio, out, sequences=sequence_fixture.PATH)
        with zipfile.ZipFile(self.level) as before, zipfile.ZipFile(out) as after:
            self.assertEqual(before.read('Map_sequenceDictionary.pw_seq'),
                             after.read('Map_sequenceDictionary.pw_seq'))

    def test_pack_refuses_a_sequence_that_is_not_the_games_own(self):
        changed = json.loads(sequence_dictionary())
        changed['sequences'][0]['playerActionLerp'] = 0.5
        invented = json.loads(sequence_dictionary())
        invented['sequences'][0]['name'] = 'MyOwnDance'
        for number, dictionary in enumerate((changed, invented)):
            level = level_zip(self.scratch / f'own-{number}.zip', self.audio, title=f'Own {number}',
                              sequences=json.dumps(dictionary))
            with self.assertRaises(share.ShareError) as caught:
                share.pack(level, self.scratch / 'own', previews=False, source_url=SOURCE)
            self.assertEqual(caught.exception.code, 'custom_sequence')
            self.assertFalse((self.scratch / 'own' / f'own-{number}').exists())
        with self.assertRaises(share.ShareError) as caught:
            share.pack(self.level, self.scratch / 'own', previews=False, source_url=SOURCE, sequences=self.scratch / 'none.json')
        self.assertEqual(caught.exception.code, 'no_sequences')

    def test_a_share_in_the_format_that_carried_sequences_is_refused(self):
        old = Path(shutil.copytree(self.shared, self.scratch / 'format-1' / self.shared.name))
        manifest = json.loads((old / 'manifest.json').read_text())
        manifest['format'] = 1
        (old / 'manifest.json').write_text(json.dumps(manifest))
        with self.assertRaises(share.ShareError) as caught:
            share.install(old, self.wav('format-1.wav', self.samples), self.scratch / 'format-1.zip')
        self.assertEqual(caught.exception.code, 'unsupported_format')
        self.assertIn('pack it again', str(caught.exception))

    def check_offset(self, name, seconds, **encode):
        """Install a shifted copy, then measure the audio that was written against the chart."""
        source = self.wav(name + '.wav', shifted(self.samples, seconds), **encode)
        out = self.scratch / (name + '.zip')
        report = share.install(self.shared, source, out)
        self.assertAlmostEqual(report['offset_seconds'], seconds, delta=0.003)
        self.assertEqual(report['action'], 'trim_start' if seconds > 0 else 'pad_start')
        with zipfile.ZipFile(out) as archive:
            fixed = self.scratch / (name + '.ogg')
            fixed.write_bytes(archive.read('song.ogg'))
        again = share.install(self.shared, fixed, None, check_only=True)
        self.assertLess(abs(again['offset_seconds']), 0.003)
        self.assertEqual(again['action'], 'none')
        return report

    def test_late_start_is_trimmed(self):
        self.check_offset('late', 0.300)

    def test_early_start_is_padded(self):
        self.check_offset('early', -0.215)

    def test_odd_offset_in_a_resampled_quieter_copy(self):
        source = self.scratch / 'resampled.wav'
        write_wav(self.scratch / 'loud.wav', shifted(self.samples, 1.2345) * 0.3)
        subprocess.run([FFMPEG, '-v', 'error', '-y', '-i', str(self.scratch / 'loud.wav'), '-ar', '22050',
                        '-ac', '1', str(source)], check=True)
        report = share.install(self.shared, source, None, check_only=True)
        self.assertAlmostEqual(report['offset_seconds'], 1.2345, delta=0.003)
        self.assertGreater(report['band_score'], 0.9)

    def test_lossy_copy_still_matches(self):
        source = self.scratch / 'lossy.mp3'
        write_wav(self.scratch / 'lossy.wav', shifted(self.samples, 0.5))
        made = subprocess.run([FFMPEG, '-v', 'error', '-y', '-i', str(self.scratch / 'lossy.wav'),
                               '-b:a', '96k', str(source)], capture_output=True)
        if made.returncode:
            self.skipTest('this ffmpeg has no MP3 encoder')
        report = share.install(self.shared, source, None, check_only=True)
        self.assertTrue(report['match'])
        self.assertAlmostEqual(report['offset_seconds'], 0.5, delta=0.004)

    def test_a_different_song_is_refused(self):
        out = self.scratch / 'wrong.zip'
        with self.assertRaises(share.ShareError) as caught:
            share.install(self.shared, self.wav('wrong.wav', song(2)), out)
        self.assertEqual(caught.exception.code, 'different_recording')
        self.assertIn('Nothing was written', str(caught.exception))
        self.assertLess(caught.exception.details['onset_score'], share.MIN_ONSET_SCORE)
        self.assertFalse(out.exists())

    def test_a_much_longer_file_is_refused_by_length(self):
        with self.assertRaises(share.ShareError) as caught:
            share.install(self.shared, self.wav('long.wav', song(1, SECONDS + 60)), self.scratch / 'long.zip')
        self.assertEqual(caught.exception.code, 'different_recording')
        self.assertIn('Yours is 1:', str(caught.exception))
        self.assertIn(', the level needs 0:', str(caught.exception))
        self.assertIn('this looks like a different version', str(caught.exception))

    def test_a_large_offset_needs_permission(self):
        source = self.wav('far.wav', shifted(self.samples, 8.0))
        out = self.scratch / 'far.zip'
        with self.assertRaises(share.ShareError) as caught:
            share.install(self.shared, source, out)
        self.assertEqual(caught.exception.code, 'offset_too_large')
        self.assertFalse(out.exists())
        report = share.install(self.shared, source, out, max_offset=10)
        self.assertAlmostEqual(report['offset_seconds'], 8.0, delta=0.003)

    def test_song_length_is_corrected_only_when_wrong(self):
        level = level_zip(self.scratch / 'badlength.zip', self.audio, song_length='39.5')
        shared = share.pack(level, self.scratch / 'badlength', previews=False, source_url=SOURCE)
        out = self.scratch / 'badlength-out.zip'
        report = share.install(shared, self.wav('same2.wav', self.samples), out)
        self.assertTrue(report['song_length_changed'])
        with zipfile.ZipFile(out) as archive:
            level = json.loads(archive.read('level.pw'))
        self.assertAlmostEqual(float(level['songLength']), SECONDS, delta=0.05)
        self.assertIsInstance(level['songLength'], str)       # still the string the exporter wrote
        self.assertEqual(level['previewTime'], 7)

    def test_a_damaged_download_is_refused(self):
        copy = self.scratch / 'damaged'
        shutil.copytree(self.shared, copy)
        with open(copy / 'level.gunkata.zip', 'ab') as file:
            file.write(b'x')
        with self.assertRaises(share.ShareError) as caught:
            share.install(copy, self.wav('same3.wav', self.samples), self.scratch / 'damaged.zip')
        self.assertEqual(caught.exception.code, 'damaged_level')

    def test_requires_lists_the_mod_kit_names_a_level_uses(self):
        cases = [
            (dict(), []),
            (dict(obstacle_set='Hidden'), ['obstacleSet:Hidden']),
            (dict(enemy_set='Marines'), ['enemySet:Marines']),
            (dict(enemy_set='Programs', material='(DoNotEdit)LiveMat_Paint_Gold'),
             ['enemySet:Programs', 'materials:Paint']),
            (dict(obstacle_set='Hidden', material='(DoNotEdit)LiveMat_Flat_Red'),
             ['obstacleSet:Hidden', 'materials:Flat']),
            (dict(material='(DoNotEdit)LiveMat_GlowInvert', enemy_set='Robots'), []),
        ]
        for index, (options, expected) in enumerate(cases):
            buffer = io.BytesIO()
            level_zip(buffer, self.audio, **options)
            with zipfile.ZipFile(buffer) as archive:
                self.assertEqual(share.inspect_level(archive)['requires'], expected, options)

    def test_index_lists_every_packed_level(self):
        root = self.scratch / 'site'
        share.pack(self.level, root, previews=False, source_url=SOURCE)
        kit = level_zip(self.scratch / 'kit.zip', self.audio, title='Other - Kit Stage', obstacle_set='Hidden')
        share.pack(kit, root, previews=False, source_url=SOURCE)
        (root / 'not-a-level').mkdir()
        index = share.build_index(root)
        self.assertEqual([entry['slug'] for entry in index['levels']], ['other-kit-stage', 'test-song-test-stage'])
        self.assertEqual(index['levels'][0]['requires'], ['obstacleSet:Hidden'])
        self.assertEqual(index['levels'][1]['level'], 'test-song-test-stage/level.gunkata.zip')
        self.assertEqual(json.loads((root / 'index.json').read_text()), index)
        page = (root / 'index.html').read_text()
        self.assertIn('Other - Kit Stage', page)
        self.assertIn('stock game', page)

    def test_a_share_packed_under_the_former_name_installs_and_is_indexed(self):
        root = self.scratch / 'old-site'
        old = Path(shutil.copytree(self.shared, root / self.shared.name))
        (old / 'level.gunkata.zip').rename(old / 'level.whipfit.zip')
        manifest = json.loads((old / 'manifest.json').read_text())
        manifest['files']['level'] = 'level.whipfit.zip'
        manifest['tool']['name'] = 'whipfit-share'
        manifest['mapper'] = 'WhipFit'
        (old / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
        out = self.scratch / 'old-share.zip'
        report = share.install(old, self.wav('old-share.wav', self.samples), out)
        self.assertTrue(report['ok'])
        with zipfile.ZipFile(self.level) as before, zipfile.ZipFile(out) as after:
            self.assertEqual(before.read('Map.pw_beat'), after.read('Map.pw_beat'))
        index = share.build_index(root)
        self.assertEqual(index['levels'][0]['level'], 'test-song-test-stage/level.whipfit.zip')
        self.assertIn('>level.whipfit.zip</a>', (root / 'index.html').read_text())
        # "pack" writes the new name.
        self.assertEqual(self.manifest['files']['level'], 'level.gunkata.zip')
        self.assertEqual(self.manifest['tool']['name'], 'gunkata-share')

    def test_command_line_reports_refusals_as_json(self):
        wrong = self.wav('wrong-cli.wav', song(3))
        out = self.scratch / 'cli.zip'
        result = subprocess.run([sys.executable, str(TOOL), 'install', str(self.shared), '--audio', str(wrong),
                                 str(out), '--json'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        last = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual((last['ok'], last['code']), (False, 'different_recording'))
        good = subprocess.run([sys.executable, str(TOOL), 'install', str(self.shared), '--audio',
                               str(self.wav('cli.wav', shifted(self.samples, 0.1))), str(out), '--json'],
                              capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        lines = [json.loads(line) for line in good.stdout.strip().splitlines()]
        self.assertTrue(all('progress' in line for line in lines[:-1]))
        self.assertTrue(lines[-1]['ok'])
        self.assertTrue(out.is_file())


TEST_PACK = Path(__file__).resolve().parents[1] / 'gunkata' / 'levels' / 'sentinels_test' / 'packs' / 'example.sentinel-squad'


def needs(pack):
    return {'id': pack.id, 'version': pack.version, 'sha256': pack.sha256, 'name': pack.name,
            'enemy_sets': pack.provides['enemy_sets']}


@unittest.skipUnless(np is not None and FFMPEG, 'needs numpy and ffmpeg')
class PackShareTests(unittest.TestCase):
    """A level that brings its own enemies: format 4, packs/<id>/, the catalogue and the collision rule."""

    @classmethod
    def setUpClass(cls):
        cls.scratch = Path(tempfile.mkdtemp(prefix='gunkata-pack-share-test-'))
        ogg = cls.scratch / 'charted.ogg'
        share.encode_ogg(FFMPEG, song(6), RATE, ogg)
        cls.audio = ogg.read_bytes()
        cls.pack = share.read_pack(TEST_PACK)
        cls.level = cls.built('Sentinel Song - Stage', cls.pack, TEST_PACK)
        cls.good = cls.shared(cls.level, cls.scratch / 'site')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)

    @classmethod
    def built(cls, title, pack, source, enemy_set=None, extra=()):
        """A built level and its packs beside it, as `python3 -m gunkata cinematic` leaves them."""
        folder = Path(tempfile.mkdtemp(dir=cls.scratch))
        path = folder / 'Level.zip'
        level_zip(path, cls.audio, title=title, enemy_set=enemy_set or pack.provides['enemy_sets'][0],
                  packs=[needs(pack), *extra])
        shutil.copytree(source, folder / 'Level.packs' / pack.id)
        return path

    @classmethod
    def shared(cls, level, site, **options):
        folder = share.pack(level, site, previews=False, source_url=SOURCE, **options)
        (folder / 'preview-1.png').write_bytes(png(96, 64))
        ValidateTests.edit(folder, lambda manifest: manifest['files'].update(previews=['preview-1.png']))
        return folder

    def copy(self, name=None):
        parent = Path(tempfile.mkdtemp(dir=self.scratch))
        return Path(shutil.copytree(self.good, parent / (name or self.good.name)))

    def codes(self, folder, **options):
        report = share.validate_folder(folder, strict=True, **options)
        return sorted(problem['code'] for problem in report['problems'])

    def refused(self, level, **options):
        site = Path(tempfile.mkdtemp(dir=self.scratch))
        with self.assertRaises(share.ShareError) as caught:
            share.pack(level, site, previews=False, source_url=SOURCE, **options)
        self.assertEqual(list(site.iterdir()), [], 'a refused pack writes nothing')
        return caught.exception

    def test_the_tool_agrees_with_the_kit_about_its_own_packs_and_version(self):
        known = json.loads((TOOL.parents[1] / 'modkit' / 'known_builds.json').read_text())['builtin_packs']
        self.assertEqual([(entry['id'], entry['version'], entry['sha256']) for entry in share.BUILTIN_PACKS],
                         [(entry['id'], entry['version'], entry['sha256']) for entry in known])
        self.assertIn(f"KIT_VERSION = '{share.KIT_VERSION}'", (TOOL.parents[1] / 'modkit' / 'gunkata_modkit.py').read_text())
        reader = share.pack_reader()
        for entry, record in zip(known, share.BUILTIN_PACKS):
            pack = share.read_pack(TOOL.parents[1] / 'modkit' / 'packs' / entry['folder'])
            self.assertEqual((pack.name, pack.author, pack.provides['enemy_sets']), (record['name'], record['author'], record['enemy_sets']))
        self.assertEqual((reader.MAX_PACK_BYTES, share.STOCK_ENEMY_SETS), (share.MAX_PACKS_BYTES, tuple(__import__('pack_bases').STOCK_SETS)))

    def test_a_level_with_its_own_pack_is_format_4_and_carries_the_pack_as_data(self):
        manifest = json.loads((self.good / 'manifest.json').read_text())
        self.assertEqual((manifest['format'], manifest['requires']), (4, ['enemySet:Sentinels']))
        self.assertEqual(manifest['packs'], [share.pack_record(self.pack, 'packs/example.sentinel-squad')])
        carried = sorted(path.relative_to(self.good / 'packs').as_posix() for path in (self.good / 'packs').rglob('*') if path.is_file())
        self.assertEqual(carried, sorted(f'example.sentinel-squad/{path.relative_to(TEST_PACK).as_posix()}'
                                         for path in TEST_PACK.rglob('*') if path.is_file()))
        self.assertEqual(share.read_pack(self.good / 'packs' / 'example.sentinel-squad').sha256, self.pack.sha256)
        with zipfile.ZipFile(self.good / 'level.gunkata.zip') as archive:
            self.assertIn('gunkata.pw_meta', archive.namelist())
            self.assertFalse([name for name in archive.namelist() if name.endswith('.mesh')])
        self.assertEqual(self.codes(self.good), [])
        self.assertEqual(share.validate_folder(self.good, strict=True)['packs'], manifest['packs'])

    def test_a_pack_gets_a_preview_sheet_of_its_enemies(self):
        folder = Path(tempfile.mkdtemp(dir=self.scratch)) / 'sheet.png'
        self.assertTrue(share.pack_preview(TEST_PACK, folder))
        width, height = share.png_size(folder.read_bytes())
        self.assertEqual((width, height), (1080, 1080 + 26))       # three rows, and the caption line under them

    def test_pack_refuses_a_missing_a_different_and_an_invalid_pack(self):
        lonely = Path(tempfile.mkdtemp(dir=self.scratch)) / 'Level.zip'
        level_zip(lonely, self.audio, title='Lonely - Stage', enemy_set='Sentinels', packs=[needs(self.pack)])
        self.assertEqual(self.refused(lonely).code, 'missing_pack')
        self.assertEqual(self.refused(lonely, packs_dir=self.scratch / 'nowhere').code, 'missing_pack')
        # The packs can be named instead of found beside the ZIP.
        self.assertTrue((share.pack(lonely, self.scratch / 'named', previews=False, source_url=SOURCE,
                                    packs_dir=self.level.with_name('Level.packs')) / 'packs').is_dir())
        other = skeleton_fixture.small_pack(self.scratch / 'other-version', self.pack.id, 'Sentinels', version='1.0.1')
        self.assertNotEqual(other.sha256, self.pack.sha256)
        self.assertEqual(self.refused(self.built('Swapped - Stage', self.pack, self.scratch / 'other-version')).code, 'pack_mismatch')
        broken = self.built('Broken - Stage', self.pack, TEST_PACK)
        mesh = next((broken.with_name('Level.packs') / self.pack.id / 'meshes').iterdir())
        mesh.write_bytes(mesh.read_bytes()[:-1] + b'\x00')
        error = self.refused(broken)
        self.assertEqual((error.code, error.details['pack_error']), ('bad_pack', 'wrong_hash'))

    def test_a_level_on_the_kits_own_enemies_stays_format_3(self):
        level = Path(tempfile.mkdtemp(dir=self.scratch)) / 'Level.zip'
        level_zip(level, self.audio, title='Marine Song - Stage', enemy_set='Marines',
                  packs=[{key: share.BUILTIN_PACKS[0][key] for key in ('id', 'version', 'sha256')}])
        folder = self.shared(level, Path(tempfile.mkdtemp(dir=self.scratch)))
        manifest = json.loads((folder / 'manifest.json').read_text())
        self.assertEqual((manifest['format'], manifest['requires'], 'packs' in manifest), (3, ['enemySet:Marines'], False))
        self.assertFalse((folder / 'packs').exists())
        self.assertEqual(self.codes(folder), [])
        # Carrying a pack in a format 3 folder is refused: the manifest is what says what a folder holds.
        shutil.copytree(TEST_PACK, folder / 'packs' / self.pack.id)
        self.assertEqual(self.codes(folder), ['unexpected_file'])

    def test_a_pack_material_is_named_in_requires(self):
        level = Path(tempfile.mkdtemp(dir=self.scratch)) / 'Level.zip'
        level_zip(level, self.audio, material='(DoNotEdit)LiveMat_Paint_Teal')
        with zipfile.ZipFile(level) as archive:
            self.assertEqual(share.inspect_level(archive)['requires'],
                             ['materials:Paint', 'material:(DoNotEdit)LiveMat_Paint_Teal'])
        level_zip(level, self.audio, material='(DoNotEdit)LiveMat_Paint_Gunmetal')      # one of the kit's twelve
        with zipfile.ZipFile(level) as archive:
            self.assertEqual(share.inspect_level(archive)['requires'], ['materials:Paint'])

    def test_validate_rejects_what_is_not_the_pack_the_manifest_names(self):
        pack_dir = lambda folder: folder / 'packs' / self.pack.id
        folder = self.copy()
        shutil.rmtree(folder / 'packs')
        self.assertEqual(self.codes(folder), ['missing_pack'])
        folder = self.copy()
        mesh = next((pack_dir(folder) / 'meshes').iterdir())
        mesh.write_bytes(mesh.read_bytes()[:-1] + b'\x00')
        self.assertEqual(self.codes(folder), ['bad_pack'])
        folder = self.copy()
        ValidateTests.edit(folder, lambda manifest: manifest['packs'][0].update(sha256='0' * 64))
        self.assertEqual(self.codes(folder), ['pack_mismatch', 'pack_mismatch'])        # the files, and the level's own record
        folder = self.copy()
        ValidateTests.edit(folder, lambda manifest: manifest['packs'][0].update(author='Somebody else', triangles=3))
        self.assertEqual(self.codes(folder), ['pack_mismatch'])
        folder = self.copy()
        ValidateTests.edit(folder, lambda manifest: manifest.pop('packs'))
        self.assertEqual(self.codes(folder), ['manifest_missing_key', 'pack_mismatch'])
        folder = self.copy()
        ValidateTests.edit(folder, lambda manifest: manifest.update(format=3))
        self.assertIn('missing_pack', self.codes(folder))
        folder = self.copy()
        ValidateTests.edit(folder, lambda manifest: manifest['packs'].append(dict(share.builtin_record(share.BUILTIN_PACKS[0]), sha256='1' * 64)))
        self.assertIn('pack_mismatch', self.codes(folder))

    def test_validate_rejects_programs_and_strange_files_in_a_pack(self):
        pack_dir = lambda folder: folder / 'packs' / self.pack.id
        for name, body, code in (('run.sh', b'#!/bin/sh\necho hi\n', 'executable_in_pack'),
                                 ('meshes/tool.exe', b'MZ\x90\x00', 'executable_in_pack'),
                                 ('payload.bin', b'\x7fELF\x02\x01\x01', 'executable_in_pack'),
                                 ('notes.txt', b'hello', 'unexpected_pack_file'),
                                 ('meshes/extra.mesh', b'\x00' * 64, 'bad_pack'),            # data, but not listed in pack.json
                                 ('meshes/deep/x.mesh', b'\x00' * 64, 'unexpected_pack_file'),
                                 ('readme.md', b'# hi', 'unexpected_pack_file')):
            with self.subTest(name=name):
                folder = self.copy()
                target = pack_dir(folder) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body)
                self.assertEqual(set(self.codes(folder)), {code})
        folder = self.copy()
        (pack_dir(folder) / 'meshes' / 'link.mesh').symlink_to(pack_dir(folder) / 'pack.json')
        self.assertEqual(self.codes(folder), ['unexpected_pack_file'])
        folder = self.copy()
        shutil.copytree(TEST_PACK, folder / 'packs' / 'stowaway.pack')
        self.assertEqual(self.codes(folder), ['unexpected_pack_file'])
        folder = self.copy()
        (folder / 'packs' / 'loose.mesh').write_bytes(b'\x00' * 8)
        self.assertEqual(self.codes(folder), ['unexpected_pack_file'])
        folder = self.copy()
        with mock.patch.object(share, 'MAX_PACKS_BYTES', 1000):
            self.assertEqual(self.codes(folder), ['packs_too_large'])

    def test_without_the_kits_reader_a_pack_is_not_passed(self):
        with mock.patch.object(share, 'pack_reader', lambda: None):
            report = share.validate_folder(self.good, strict=False)
            self.assertEqual((report['ok'], [note['code'] for note in report['skipped']]), (True, ['pack_validator_unavailable']))
            self.assertEqual(self.codes(self.good), ['pack_validator_unavailable'])
            with self.assertRaises(share.ShareError) as caught:
                share.pack(self.level, self.scratch / 'no-reader', previews=False, source_url=SOURCE)
            self.assertEqual(caught.exception.code, 'pack_validator_unavailable')

    def test_the_index_lists_each_levels_packs_and_a_catalogue_to_fetch_them_from(self):
        site = Path(tempfile.mkdtemp(dir=self.scratch))
        first = self.shared(self.level, site)
        second = self.shared(self.built('Another Sentinel Song - Stage', self.pack, TEST_PACK), site)      # the same pack again
        plain = share.pack(kit_level_zip(self.scratch / 'plain.zip', self.audio, title='Plain - Stage'), site,
                           previews=False, source_url=SOURCE)
        index = share.build_index(site)
        self.assertEqual(index['format'], 4)
        by_slug = {entry['slug']: entry for entry in index['levels']}
        self.assertNotIn('packs', by_slug[plain.name])
        self.assertEqual([(pack['id'], pack['sha256'], pack['builtin']) for pack in by_slug[first.name]['packs']],
                         [(self.pack.id, self.pack.sha256, False)])
        (entry,) = index['packs']
        self.assertEqual((entry['id'], entry['version'], entry['sha256'], entry['bytes'], entry['enemy_sets']),
                         (self.pack.id, self.pack.version, self.pack.sha256, self.pack.bytes, ['Sentinels']))
        self.assertEqual(entry['levels'], sorted([first.name, second.name]))
        self.assertEqual(entry['path'], f'{sorted([first.name, second.name])[0]}/packs/{self.pack.id}')
        # What the app does with it: pack.json at that path has the catalogue's hash, and lists every other file.
        fetched = site / entry['path'] / 'pack.json'
        self.assertEqual(share.hashlib.sha256(fetched.read_bytes()).hexdigest(), entry['sha256'])
        for name, listed in json.loads(fetched.read_text())['files'].items():
            self.assertEqual(share.hashlib.sha256((site / entry['path'] / name).read_bytes()).hexdigest(), listed['sha256'])
        self.assertEqual([problem['code'] for level in share.validate(all_in=site, strict=True)['levels']
                          for problem in level['problems'] if problem['code'].startswith('pack')], [])

    def test_a_library_of_format_3_levels_keeps_a_format_3_index(self):
        site = Path(tempfile.mkdtemp(dir=self.scratch))
        share.pack(kit_level_zip(self.scratch / 'plain3.zip', self.audio, title='Plain - Stage'), site, previews=False, source_url=SOURCE)
        index = share.build_index(site)
        self.assertEqual((index['format'], 'packs' in index, 'packs' in index['levels'][0]), (3, False, False))

    def test_a_name_another_pack_holds_cannot_join_the_library(self):
        site = Path(tempfile.mkdtemp(dir=self.scratch))
        self.shared(self.level, site)
        share.build_index(site)

        def submitted(title, pack_id, set_name, version='1.0.0'):
            source = Path(tempfile.mkdtemp(dir=self.scratch)) / pack_id
            pack = skeleton_fixture.small_pack(source, pack_id, set_name, version=version)
            return self.shared(self.built(title, pack, source), Path(tempfile.mkdtemp(dir=self.scratch)))

        def against(folder, library):
            report = share.validate([folder], strict=True, index=library)
            return [(problem['code'], problem['message']) for problem in report['levels'][0]['problems']]

        for library in (site, site / 'index.json'):
            # Another pack that wants the enemy-set name "Sentinels".
            found = against(submitted('Impostor - Stage', 'tests.impostor', 'Sentinels'), library)
            self.assertEqual([code for code, _ in found], ['pack_collision'])
            self.assertIn("'Sentinels' already belongs to the pack example.sentinel-squad", found[0][1])
            # The same id under another version and hash.
            found = against(submitted('Fork - Stage', self.pack.id, 'Forked', version='2.0.0'), library)
            self.assertEqual([code for code, _ in found], ['pack_collision'])
            self.assertIn('already in the library as version 1.0.0', found[0][1])
            # A pack of its own names, and the very same pack brought by another level, are both fine.
            self.assertEqual(against(submitted('Fresh - Stage', 'tests.fresh', 'Freshers'), library), [])
            self.assertEqual(against(self.shared(self.built('Reuse - Stage', self.pack, TEST_PACK),
                                                 Path(tempfile.mkdtemp(dir=self.scratch))), library), [])
        # A level may replace its own pack: its own entry in the library is not held against it.
        revised = submitted('Sentinel Song - Stage', self.pack.id, 'Sentinels', version='1.1.0')
        self.assertEqual(revised.name, self.good.name)
        self.assertEqual(against(revised, site), [])
        # A library is checked against itself with --all.
        clash = Path(tempfile.mkdtemp(dir=self.scratch))
        shutil.copytree(self.good, clash / self.good.name)
        shutil.copytree(submitted('Impostor - Stage', 'tests.impostor', 'Sentinels'), clash / 'impostor-stage')
        codes = [problem['code'] for level in share.validate(all_in=clash, strict=True)['levels'] for problem in level['problems']]
        self.assertEqual(codes, ['pack_collision', 'pack_collision'])

    def test_two_packs_of_one_level_that_share_a_name_are_refused(self):
        source = Path(tempfile.mkdtemp(dir=self.scratch)) / 'tests.twin'
        twin = skeleton_fixture.small_pack(source, 'tests.twin', 'Sentinels')
        level = self.built('Twins - Stage', self.pack, TEST_PACK, extra=[needs(twin)])
        shutil.copytree(source, level.with_name('Level.packs') / twin.id)
        self.assertEqual(self.refused(level).code, 'pack_collision')

    def test_install_names_the_packs_and_puts_none_in_the_level(self):
        wav = self.scratch / 'player.wav'
        write_wav(wav, song(6))
        out = self.scratch / 'installed.zip'
        report = share.install(self.good, wav, out)
        self.assertEqual([(pack['id'], pack['builtin'], pack['path']) for pack in report['packs']],
                         [(self.pack.id, False, 'packs/example.sentinel-squad')])
        self.assertIn('brings its own enemies', '\n'.join(share.describe(report)))
        with zipfile.ZipFile(out) as archive:
            self.assertFalse([name for name in archive.namelist() if 'pack.json' in name or name.endswith('.mesh')])
            self.assertEqual(json.loads(archive.read('gunkata.pw_meta'))['requires']['packs'][0]['sha256'], self.pack.sha256)

    def test_the_command_line_reports_pack_refusals_and_collisions_as_json(self):
        lonely = Path(tempfile.mkdtemp(dir=self.scratch)) / 'Level.zip'
        level_zip(lonely, self.audio, title='Lonely - Stage', enemy_set='Sentinels', packs=[needs(self.pack)])
        ran = subprocess.run([sys.executable, str(TOOL), 'pack', str(lonely), str(self.scratch / 'cli'), '--source-url', SOURCE, '--json'],
                             capture_output=True, text=True)
        answer = json.loads(ran.stdout.strip().splitlines()[-1])
        self.assertEqual((ran.returncode, answer['ok'], answer['code'], answer['pack']), (2, False, 'missing_pack', self.pack.id))
        ran = subprocess.run([sys.executable, str(TOOL), 'validate', '--strict', '--json', '--index', str(self.good.parent), str(self.good)],
                             capture_output=True, text=True)
        report = json.loads(ran.stdout)
        self.assertEqual((ran.returncode, report['ok'], report['levels'][0]['packs'][0]['id']), (0, True, self.pack.id))


@unittest.skipUnless(np is not None and FFMPEG, 'needs numpy and ffmpeg')
class ValidateTests(unittest.TestCase):
    """``validate`` passes what ``pack`` writes and names each way a folder can be wrong."""

    @classmethod
    def setUpClass(cls):
        cls.scratch = Path(tempfile.mkdtemp(prefix='gunkata-validate-test-'))
        ogg = cls.scratch / 'charted.ogg'
        share.encode_ogg(FFMPEG, song(4), RATE, ogg)
        cls.audio = ogg.read_bytes()
        cls.good = share.pack(kit_level_zip(cls.scratch / 'level.zip', cls.audio), cls.scratch / 'site', previews=False, source_url=SOURCE)
        # The synthetic level is too bare for tools/preview_scene.py, so the preview is put in by hand.
        (cls.good / 'preview-1.png').write_bytes(png(96, 64))
        cls.edit(cls.good, lambda manifest: manifest['files'].update(previews=['preview-1.png']))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)

    @staticmethod
    def edit(folder, change):
        path = folder / 'manifest.json'
        manifest = json.loads(path.read_text())
        change(manifest)
        path.write_text(json.dumps(manifest, indent=1) + '\n')

    def copy(self, name=None):
        """A fresh copy of the good folder, under its own slug unless ``name`` is given."""
        parent = Path(tempfile.mkdtemp(dir=self.scratch))
        return Path(shutil.copytree(self.good, parent / (name or self.good.name)))

    def rezip(self, folder, add):
        """Add entries to the level ZIP the way pack writes them, and make the manifest agree with the file."""
        path = folder / 'level.gunkata.zip'
        with zipfile.ZipFile(path) as archive:
            entries = [(item.filename, item.compress_type, archive.read(item)) for item in archive.infolist()]
        with zipfile.ZipFile(path, 'w') as archive:
            for name, method, body in entries + [(name, zipfile.ZIP_STORED, body) for name, body in add.items()]:
                entry = zipfile.ZipInfo(name)
                entry.compress_type = method
                archive.writestr(entry, body)
        self.seal(folder)

    def seal(self, folder):
        path = folder / 'level.gunkata.zip'
        self.edit(folder, lambda manifest: manifest['files'].update(level_sha256=share.sha256_file(path),
                                                                    level_bytes=path.stat().st_size))

    def codes(self, folder, **options):
        report = share.validate_folder(folder, strict=True, **options)
        self.assertEqual(report['ok'], not report['problems'])
        return sorted(problem['code'] for problem in report['problems'])

    def test_a_packed_folder_passes(self):
        report = share.validate_folder(self.good, strict=True)
        self.assertEqual(report['problems'], [])
        self.assertEqual(report['skipped'], [])
        self.assertTrue(report['ok'])
        whole = share.validate(all_in=self.good.parent, strict=True)
        self.assertTrue(whole['ok'], whole)
        self.assertEqual([level['slug'] for level in whole['levels']], ['test-song-test-stage'])

    def test_audio_under_an_innocent_name_is_found(self):
        folder = self.copy()
        self.rezip(folder, {'Map_notes.pw_meta': self.audio})
        self.assertEqual(self.codes(folder), ['audio_in_level'])
        for body in (b'ID3\x04' + b'\0' * 64, b'RIFF\x24\0\0\0WAVEfmt ', b'fLaC' + b'\0' * 64,
                     b'\xff\xfb\x90\x64' + b'\0' * 64, b'\0\0\0\x20ftypM4A ' + b'\0' * 64):
            folder = self.copy()
            self.rezip(folder, {'cover2.png': body})
            self.assertEqual(self.codes(folder), ['audio_in_level'], body[:12])

    def test_sequence_definitions_are_found_wherever_they_are(self):
        built = sequence_dictionary()

        def replaced(folder, name, body):
            path = folder / 'level.gunkata.zip'
            with zipfile.ZipFile(path) as archive:
                entries = [(item.filename, item.compress_type, archive.read(item)) for item in archive.infolist()]
            with zipfile.ZipFile(path, 'w') as archive:
                for entry_name, method, old in entries:
                    entry = zipfile.ZipInfo(entry_name)
                    entry.compress_type = method
                    archive.writestr(entry, body if entry_name == name else old)
            self.seal(folder)

        # The dictionary as a built level has it: what format 1 shipped.
        folder = self.copy()
        replaced(folder, 'Map_sequenceDictionary.pw_seq', built)
        self.assertEqual(self.codes(folder), ['sequence_data_in_level'])
        # One definition among names, a single action, a lone timing value.
        one = json.loads(built)['sequences'][0]
        for sequences in ([{'name': 'BeatSpawn_Stationary'}, one],
                          [{'name': 'A', 'enemySequence': one['enemySequence'][:1]}],
                          [{'name': 'A', 'playerActionLerp': 0.1}],
                          [{'name': 'A', 'enemySequence': []}],
                          [{'name': 'A', 'note': 'x'}], [{'name': ''}], [{'name': 'A'}, {'name': 'A'}], ['A']):
            folder = self.copy()
            replaced(folder, 'Map_sequenceDictionary.pw_seq', json.dumps({'version': '0.4', 'sequences': sequences}))
            self.assertIn('sequence_data_in_level', self.codes(folder), sequences)
        # Hidden in another level file, at any depth, or under an escaped key.
        for name, body in (('Map_notes.pw_meta', built),
                           ('Map_extra.pw_art', json.dumps({'props': [{'deep': [{'x': one['enemySequence'][0]}]}]})),
                           ('Map_extra.pw_meta', '{"a":{"enemy\\u0041ction":"EnemyActionFire"}}')):
            folder = self.copy()
            self.rezip(folder, {name: body})
            self.assertEqual(self.codes(folder), ['sequence_data_in_level'], name)
        # A target naming its sequence is a name, not a definition; so is the stub.
        self.assertEqual(self.codes(self.good), [])
        # The manifest's list is the stub's.
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(sequences=['__DefaultEnemySequence']))
        self.assertEqual(self.codes(folder), ['metadata_mismatch'])

    def test_audio_by_name_or_outside_the_entries_is_found(self):
        folder = self.copy()
        self.rezip(folder, {'song.ogg': b'not really audio'})
        self.assertEqual(self.codes(folder), ['audio_in_level', 'song_in_level'])
        folder = self.copy()
        self.rezip(folder, {'bonus.mp3': b'{}'})
        self.assertEqual(self.codes(folder), ['audio_in_level'])
        # Bytes a ZIP reader skips: after the directory, and before the first entry.
        for place in ('after', 'before'):
            folder = self.copy()
            path = folder / 'level.gunkata.zip'
            body = path.read_bytes()
            path.write_bytes(body + self.audio[:2000] if place == 'after' else self.audio[:2000] + body)
            self.seal(folder)
            self.assertIn('zip_hidden_data', self.codes(folder), place)
        folder = self.copy()
        (folder / 'cover.png').write_bytes(png() + self.audio[:4096])
        self.assertEqual(self.codes(folder), ['bad_png'])

    def test_a_wrong_hash_is_found(self):
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest['files'].update(level_sha256='0' * 64))
        self.assertEqual(self.codes(folder), ['hash_mismatch'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest['files'].update(level_bytes=1))
        self.assertEqual(self.codes(folder), ['size_mismatch'])

    def test_the_slug_must_be_the_folder_name_and_safe(self):
        self.assertEqual(self.codes(self.copy('another-name')), ['slug_mismatch'])
        folder = self.copy('Bad Name')
        self.edit(folder, lambda manifest: manifest.update(slug='Bad Name'))
        self.assertEqual(self.codes(folder), ['bad_slug'])

    def test_requires_must_match_the_level_files(self):
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(requires=['obstacleSet:Hidden', 'enemySet:Marines']))
        self.assertEqual(self.codes(folder), ['requires_mismatch'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(modkit=None))
        self.assertEqual(self.codes(folder), ['modkit_mismatch'])
        kit = share.pack(level_zip(self.scratch / 'kit.zip', self.audio, title='Kit - Stage', obstacle_set='Hidden'),
                         self.scratch / 'kit', previews=False, source_url=SOURCE)
        (kit / 'preview-1.png').write_bytes(png())
        self.edit(kit, lambda manifest: manifest['files'].update(previews=['preview-1.png']))
        self.assertEqual(self.codes(kit), [])
        self.edit(kit, lambda manifest: manifest.update(requires=[], modkit=None))
        self.assertEqual(self.codes(kit), ['requires_mismatch', 'stock_level'])

    def test_a_stock_game_level_is_for_local_use_only(self):
        """The public index carries mod-kit levels only: --strict and pack --index refuse a stock-game level."""
        stock = level_zip(self.scratch / 'stock.zip', self.audio, title='Stock - Stage')
        folder = share.pack(stock, self.scratch / 'stock', previews=False, source_url=SOURCE)
        (folder / 'preview-1.png').write_bytes(png())
        self.edit(folder, lambda manifest: manifest['files'].update(previews=['preview-1.png']))
        self.assertEqual(self.codes(folder), ['stock_level'])
        loose = share.validate_folder(folder)
        self.assertTrue(loose['ok'], loose)                       # a local pack of a stock level is still a good pack
        with self.assertRaises(share.ShareError) as refused:
            share.pack(stock, self.scratch / 'stock-index', previews=False, source_url=SOURCE, for_index=True)
        self.assertEqual(refused.exception.code, 'stock_level')
        self.assertIn('without --stock', str(refused.exception))
        self.assertFalse((self.scratch / 'stock-index').exists())
        kit = kit_level_zip(self.scratch / 'forindex.zip', self.audio, title='For Index - Stage')
        packed = share.pack(kit, self.scratch / 'kit-index', previews=False, source_url=SOURCE, for_index=True)
        self.assertEqual(json.loads((packed / 'manifest.json').read_text())['requires'], ['obstacleSet:Hidden'])

    def test_a_level_carries_its_own_version(self):
        self.assertEqual(json.loads((self.good / 'manifest.json').read_text())['version'], '1.0.0')
        level = kit_level_zip(self.scratch / 'versioned.zip', self.audio, title='Versioned - Stage')
        folder = share.pack(level, self.scratch / 'versioned', previews=False, source_url=SOURCE, level_version='2.3.10')
        self.assertEqual(folder.name, 'versioned-stage')                    # the slug carries no version
        self.assertEqual(json.loads((folder / 'manifest.json').read_text())['version'], '2.3.10')
        self.assertEqual(share.build_index(self.scratch / 'versioned')['levels'][0]['version'], '2.3.10')
        with self.assertRaises(share.ShareError) as refused:
            share.pack(level, self.scratch / 'versioned-bad', previews=False, source_url=SOURCE, level_version='v27')
        self.assertEqual(refused.exception.code, 'bad_version')
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(version='v27'))
        self.assertEqual(self.codes(folder), ['manifest_value'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.pop('version'))        # packed before levels carried one
        self.assertEqual(self.codes(folder), [])

    def test_a_missing_preview_is_found(self):
        folder = self.copy()
        (folder / 'preview-1.png').unlink()
        self.assertEqual(self.codes(folder), ['missing_file'])
        self.edit(folder, lambda manifest: manifest['files'].update(previews=[]))
        self.assertEqual(self.codes(folder), ['no_preview'])
        folder = self.copy()
        (folder / 'preview-1.png').write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 32)
        self.assertEqual(self.codes(folder), ['bad_png'])
        (folder / 'preview-1.png').write_bytes(png(8, 8))
        self.assertEqual(self.codes(folder), ['bad_png'])

    def test_oversize_files_are_found(self):
        folder = self.copy()
        with mock.patch.object(share, 'MAX_COVER_BYTES', 50):
            self.assertEqual(self.codes(folder), ['file_too_large'])
        with mock.patch.object(share, 'MAX_LEVEL_ZIP_BYTES', 500):
            self.assertEqual(self.codes(folder), ['file_too_large'])
        with mock.patch.object(share, 'MAX_FOLDER_BYTES', 500):
            self.assertEqual(self.codes(folder), ['folder_too_large'])
        # A small ZIP that unpacks to a great deal is refused from its directory, before anything is read.
        with zipfile.ZipFile(folder / 'level.gunkata.zip', 'a') as archive:
            archive.writestr('Map_pad.pw_meta', b' ' * 4_000_000 + b'{}', compress_type=zipfile.ZIP_DEFLATED)
        self.seal(folder)
        self.assertLess((folder / 'level.gunkata.zip').stat().st_size, 50_000)
        with mock.patch.object(share, 'MAX_UNPACKED_BYTES', 1_000_000):
            self.assertEqual(self.codes(folder), ['zip_too_large'])

    def test_entry_names_that_leave_the_folder_are_found(self):
        for name in ('../escape.pw_meta', '/abs.pw_meta', 'a/../../b.pw_meta', 'C:\\x.pw_meta'):
            folder = self.copy()
            self.rezip(folder, {name: b'{}'})
            self.assertEqual(self.codes(folder), ['unsafe_entry'], name)

    def test_programs_and_stray_files_are_found(self):
        folder = self.copy()
        self.rezip(folder, {'helper.pw_meta': b'MZ\x90\x00' + b'\0' * 64, 'run.sh': b'echo', 'notes.txt': b'hello'})
        self.assertEqual(self.codes(folder), ['executable_in_level', 'executable_in_level', 'unexpected_entry'])
        folder = self.copy()
        (folder / 'song.mp3').write_bytes(b'x')
        (folder / '.DS_Store').write_bytes(b'x')
        (folder / 'extra').mkdir()
        self.assertEqual(self.codes(folder), ['undeclared_audio', 'unexpected_file', 'unexpected_file'])

    # ---- the link to the charted recording

    def test_a_level_without_a_source_link_passes_only_when_not_strict(self):
        level = kit_level_zip(self.scratch / 'nosource.zip', self.audio, title='No Link - Stage')
        with self.assertRaises(share.ShareError) as caught:
            share.pack(level, self.scratch / 'nosource', previews=False)
        self.assertEqual(caught.exception.code, 'no_source')
        self.assertFalse((self.scratch / 'nosource').exists())
        folder = share.pack(level, self.scratch / 'nosource', previews=False, no_source=True)
        (folder / 'preview-1.png').write_bytes(png(96, 64))
        self.edit(folder, lambda manifest: manifest['files'].update(previews=['preview-1.png']))
        loose = share.validate_folder(folder)
        self.assertTrue(loose['ok'], loose)
        self.assertEqual([note['code'] for note in loose['skipped']], ['no_source'])
        self.assertEqual(self.codes(folder), ['no_source'])
        # The link is added later without the built level: the level ZIP does not change.
        before = (folder / 'level.gunkata.zip').read_bytes()
        self.assertEqual(share.main(['set-source', str(folder), '--source-url', 'https://example.org/v/1',
                                     '--start-offset-hint', '1.5']), 0)
        self.assertEqual(json.loads((folder / 'manifest.json').read_text())['source'],
                         {'kind': 'link', 'url': 'https://example.org/v/1', 'start_offset_hint': 1.5})
        self.assertEqual((folder / 'level.gunkata.zip').read_bytes(), before)
        self.assertEqual(self.codes(folder), [])

    def test_the_source_must_be_a_well_formed_https_link(self):
        for url in ('http://example.org/a', 'javascript:alert(1)', 'https://', 'https://user:pw@example.org/a',
                    'https://exa mple.org/a', 'ftp://example.org/a', 'https://localhost/a', 'example.org/a',
                    'https://example.org/' + 'a' * 600):
            self.assertIsNotNone(share.source_problem({'kind': 'link', 'url': url}), url)
            with self.assertRaises(share.ShareError) as caught:
                share.make_source(url)
            self.assertEqual(caught.exception.code, 'bad_source')
        for url in ('https://www.youtube.com/watch?v=abc_DEF-123', 'https://youtu.be/abc', 'https://example.org:8443/a?b=c#d'):
            self.assertIsNone(share.source_problem({'kind': 'link', 'url': url}), url)
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest['source'].update(url='http://example.org/a'))
        self.assertEqual(self.codes(folder), ['bad_source'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest['source'].update(kind='file'))
        self.assertEqual(self.codes(folder), ['bad_source'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.pop('source'))
        self.assertEqual(self.codes(folder), ['manifest_missing_key'])

    def test_backup_links_are_optional_checked_and_carried_to_the_index(self):
        # Without them the manifest has no backup_sources key at all: older readers see what they always saw.
        folder = self.copy()
        self.assertNotIn('backup_sources', json.loads((folder / 'manifest.json').read_text()))
        self.assertNotIn('release', json.loads((folder / 'manifest.json').read_text()))
        before = (folder / 'level.gunkata.zip').read_bytes()
        self.assertEqual(share.main(['set-source', str(folder), '--backup-url', 'https://example.org/b1',
                                     '--backup-url', 'https://example.net/b2 2.5']), 0)
        manifest = json.loads((folder / 'manifest.json').read_text())
        self.assertEqual(manifest['backup_sources'], [{'kind': 'link', 'url': 'https://example.org/b1'},
                                                      {'kind': 'link', 'url': 'https://example.net/b2', 'start_offset_hint': 2.5}])
        self.assertEqual(list(manifest).index('backup_sources'), list(manifest).index('source') + 1)
        self.assertEqual(manifest['source']['url'], SOURCE)
        self.assertEqual((folder / 'level.gunkata.zip').read_bytes(), before)
        self.assertEqual(self.codes(folder), [])
        self.assertNotIn('bad_source', [p['code'] for p in share.validate_folder(folder, strict=True)['problems']])
        # Removed one at a time, or all at once; the key goes when the list is empty.
        self.assertEqual(share.main(['set-source', str(folder), '--remove-backup-url', 'https://example.org/b1']), 0)
        self.assertEqual([b['url'] for b in json.loads((folder / 'manifest.json').read_text())['backup_sources']],
                         ['https://example.net/b2'])
        with self.assertRaises(share.ShareError):
            share.set_source(folder, remove_backups=['https://example.org/never'])
        self.assertEqual(share.main(['set-source', str(folder), '--clear-backups']), 0)
        self.assertNotIn('backup_sources', json.loads((folder / 'manifest.json').read_text()))
        # The same rules as the primary link, no repeats, at most five.
        for backups in (['http://example.org/a'], [SOURCE], ['https://example.org/a', 'https://example.org/a'],
                        [f'https://example.org/{n}' for n in range(6)], ['https://example.org/a 999'],
                        ['https://example.org/a b c']):
            with self.assertRaises(share.ShareError, msg=backups) as caught:
                share.make_backup_sources(backups, share.make_source(SOURCE))
            self.assertEqual(caught.exception.code, 'bad_source')
        for bad in ([], 'https://example.org/a', [{'kind': 'link', 'url': 'https://example.org/a', 'extra': 1}],
                    [{'kind': 'link', 'url': SOURCE}]):
            folder = self.copy()
            self.edit(folder, lambda manifest: manifest.update(backup_sources=bad))
            self.assertEqual(self.codes(folder), ['bad_source'], bad)
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(release='x' * 300))
        self.assertEqual(self.codes(folder), ['manifest_value'])

    def test_pack_takes_backup_links_and_a_release_note_and_the_page_lists_them(self):
        root = Path(tempfile.mkdtemp(dir=self.scratch))
        level = kit_level_zip(self.scratch / 'backed.zip', self.audio, title='Backed - Stage')
        share.pack(level, root, previews=False, source_url=SOURCE, start_offset_hint=1.0,
                   backup_urls=['https://example.org/mirror', 'https://example.net/other 3'],
                   release_note='Album version, 2003')
        manifest = json.loads((root / 'backed-stage' / 'manifest.json').read_text())
        self.assertEqual(manifest['backup_sources'][1], {'kind': 'link', 'url': 'https://example.net/other', 'start_offset_hint': 3.0})
        self.assertEqual(manifest['release'], 'Album version, 2003')
        entry = share.build_index(root)['levels'][0]
        self.assertEqual(entry['backup_sources'], manifest['backup_sources'])
        self.assertEqual(entry['release'], 'Album version, 2003')
        page = (root / 'index.html').read_text()
        self.assertIn('href="https://example.org/mirror"', page)
        self.assertIn('href="https://example.net/other"', page)
        self.assertIn('Album version, 2003', page)
        with self.assertRaises(share.ShareError):
            share.pack(level, Path(tempfile.mkdtemp(dir=self.scratch)), previews=False, no_source=True,
                       backup_urls=['https://example.org/mirror'])
        # A level without them has no such keys in its index entry either.
        plain = Path(tempfile.mkdtemp(dir=self.scratch))
        share.pack(level, plain, previews=False, source_url=SOURCE)
        entry = share.build_index(plain)['levels'][0]
        self.assertNotIn('backup_sources', entry)
        self.assertNotIn('release', entry)

    def test_release_notes_are_optional_checked_and_carried_to_the_index(self):
        # Without them the manifest has no release_notes key: older apps and validators see what they always saw.
        folder = self.copy()
        self.assertNotIn('release_notes', json.loads((folder / 'manifest.json').read_text()))
        before = (folder / 'level.gunkata.zip').read_bytes()
        self.assertEqual(share.main(['set-source', str(folder), '--release-notes',
                                     ' Faster second half.\r\nTry the drop at 1:10 again. ']), 0)
        manifest = json.loads((folder / 'manifest.json').read_text())
        self.assertEqual(manifest['release_notes'], 'Faster second half.\nTry the drop at 1:10 again.')
        self.assertEqual(list(manifest).index('release_notes'), list(manifest).index('version') + 1)
        self.assertEqual(manifest['source']['url'], SOURCE, 'the link is left as it was')
        self.assertEqual((folder / 'level.gunkata.zip').read_bytes(), before)
        self.assertEqual(self.codes(folder), [])
        # "" takes them out again.
        self.assertEqual(share.main(['set-source', str(folder), '--release-notes', '']), 0)
        self.assertNotIn('release_notes', json.loads((folder / 'manifest.json').read_text()))
        for bad in ('x' * (share.MAX_RELEASE_NOTES_CHARS + 1), 'tab\there', 'bell\x07'):
            with self.assertRaises(share.ShareError, msg=bad) as caught:
                share.set_source(folder, release_notes=bad)
            self.assertEqual(caught.exception.code, 'bad_release_notes')
        for bad in ('', '   ', 7, 'x' * (share.MAX_RELEASE_NOTES_CHARS + 1), 'nul\x00'):
            folder = self.copy()
            self.edit(folder, lambda manifest: manifest.update(release_notes=bad))
            self.assertEqual(self.codes(folder), ['manifest_value'], repr(bad))

    def test_pack_takes_release_notes_and_the_index_carries_them_only_when_given(self):
        level = kit_level_zip(self.scratch / 'noted.zip', self.audio, title='Noted - Stage')
        root = Path(tempfile.mkdtemp(dir=self.scratch))
        share.pack(level, root, previews=False, source_url=SOURCE, level_version='1.1.0',
                   release_notes='Two new set pieces.\nThe ending is two bars shorter.')
        manifest = json.loads((root / 'noted-stage' / 'manifest.json').read_text())
        self.assertEqual((manifest['version'], manifest['release_notes']), ('1.1.0', 'Two new set pieces.\nThe ending is two bars shorter.'))
        entry = share.build_index(root)['levels'][0]
        self.assertEqual(entry['release_notes'], manifest['release_notes'])
        with self.assertRaises(share.ShareError) as caught:
            share.pack(level, Path(tempfile.mkdtemp(dir=self.scratch)), previews=False, source_url=SOURCE,
                       release_notes='x' * (share.MAX_RELEASE_NOTES_CHARS + 1))
        self.assertEqual(caught.exception.code, 'bad_release_notes')
        plain = Path(tempfile.mkdtemp(dir=self.scratch))
        share.pack(level, plain, previews=False, source_url=SOURCE, release_notes='   ')
        self.assertNotIn('release_notes', json.loads((plain / 'noted-stage' / 'manifest.json').read_text()))
        self.assertNotIn('release_notes', share.build_index(plain)['levels'][0])

    def test_the_day_a_version_was_published_is_written_checked_and_carried_to_the_index(self):
        import datetime
        level = kit_level_zip(self.scratch / 'dated.zip', self.audio, title='Dated - Stage')
        root = Path(tempfile.mkdtemp(dir=self.scratch))
        share.pack(level, root, previews=False, source_url=SOURCE)
        folder = root / 'dated-stage'
        manifest = json.loads((folder / 'manifest.json').read_text())
        self.assertEqual(manifest['updated'], datetime.date.today().isoformat(), 'pack writes today by default')
        self.assertEqual(share.build_index(root)['levels'][0]['updated'], manifest['updated'])
        self.assertEqual(share.main(['set-source', str(folder), '--updated', '2026-12-05']), 0)
        manifest = json.loads((folder / 'manifest.json').read_text())
        self.assertEqual(manifest['updated'], '2026-12-05')
        self.assertEqual(list(manifest).index('updated'), list(manifest).index('version') + 1)
        self.assertNotIn('manifest_value', self.codes(folder))
        given = Path(tempfile.mkdtemp(dir=self.scratch))
        share.pack(level, given, previews=False, source_url=SOURCE, updated='2026-11-30', release_notes='Shorter.')
        manifest = json.loads((given / 'dated-stage' / 'manifest.json').read_text())
        self.assertEqual(list(manifest)[list(manifest).index('version') + 1:][:2], ['release_notes', 'updated'])
        self.assertEqual(manifest['updated'], '2026-11-30')
        for bad in ('2026-13-01', '30/11/2026', '2026-02-30'):
            with self.assertRaises(share.ShareError, msg=bad) as caught:
                share.pack(level, Path(tempfile.mkdtemp(dir=self.scratch)), previews=False, source_url=SOURCE, updated=bad)
            self.assertEqual(caught.exception.code, 'bad_date')
            with self.assertRaises(share.ShareError, msg=bad):
                share.set_source(folder, updated=bad)
        # A manifest packed before the field: no key, still valid, and none in the index.
        old = self.copy()
        self.edit(old, lambda manifest: manifest.pop('updated', None))
        self.assertEqual(self.codes(old), [])
        for bad in ('2026-1-1', 20261201, '', None):
            folder = self.copy()
            self.edit(folder, lambda manifest: manifest.update(updated=bad))
            self.assertEqual(self.codes(folder), ['manifest_value'], repr(bad))

    def test_tags_and_the_workout_are_checked(self):
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(tags=['Neon Grid']))
        self.assertEqual(self.codes(folder), ['bad_tags'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest['workout'].update(squats_per_minute=99))
        self.assertEqual(self.codes(folder), ['metadata_mismatch'])
        self.assertEqual(share.clean_tags(['Neon Grid', 'neon-grid', ' Hotel! ']), ['neon-grid', 'hotel'])

    # ---- audio hosted with the level

    def included(self, name, **options):
        level = kit_level_zip(self.scratch / f'{name}.zip', self.audio, title=f'{name} - Stage')
        folder = share.pack(level, Path(tempfile.mkdtemp(dir=self.scratch)), previews=False, source_url=SOURCE,
                            include_audio=True, licence='own work',
                            licence_note='I wrote and recorded this piece myself.', **options)
        (folder / 'preview-1.png').write_bytes(png(96, 64))
        self.edit(folder, lambda manifest: manifest['files'].update(previews=['preview-1.png']))
        return folder

    def test_audio_is_hosted_only_with_a_declaration(self):
        level = kit_level_zip(self.scratch / 'undeclared.zip', self.audio, title='Undeclared - Stage')
        for options in ({}, {'licence': 'all rights reserved', 'licence_note': 'I bought the single in a shop.'},
                        {'licence': 'own work', 'licence_note': 'mine'}):
            with self.assertRaises(share.ShareError) as caught:
                share.pack(level, self.scratch / 'undeclared', previews=False, source_url=SOURCE,
                           include_audio=True, **options)
            self.assertEqual(caught.exception.code, 'bad_audio_licence')
        folder = self.included('Cleared')
        manifest = json.loads((folder / 'manifest.json').read_text())
        self.assertEqual((manifest['audio']['included'], manifest['audio']['licence']), (True, 'own work'))
        self.assertIn(manifest['files']['audio'], ('audio.ogg', 'audio.mp3'))   # encoded again when over the limit
        self.assertEqual(self.codes(folder), [])
        with zipfile.ZipFile(folder / 'level.gunkata.zip') as archive:
            self.assertNotIn('song.ogg', archive.namelist())     # hosted beside the level, never inside it
        # Such a level installs with no audio from the player.
        out = self.scratch / 'cleared-installed.zip'
        report = share.install(folder, None, out)
        self.assertTrue(report['ok'])
        self.assertLess(abs(report['offset_seconds']), 0.06)     # an MP3's encoder delay is measured and removed
        # A level without the declaration has no audio to install from, and says where the recording is.
        with self.assertRaises(share.ShareError) as caught:
            share.install(self.good, None, self.scratch / 'none.zip')
        self.assertEqual(caught.exception.code, 'no_audio_file')
        self.assertIn(SOURCE, str(caught.exception))

    def test_hosted_audio_must_keep_to_the_rules(self):
        folder = self.included('Rules')

        hosted = json.loads((folder / 'manifest.json').read_text())['files']['audio']

        def reseal(target):
            data = (target / hosted).read_bytes()
            self.edit(target, lambda manifest: manifest['files'].update(
                audio_bytes=len(data), audio_sha256=share.hashlib.sha256(data).hexdigest()))

        def copy():
            parent = Path(tempfile.mkdtemp(dir=self.scratch))
            return Path(shutil.copytree(folder, parent / folder.name))

        taken = copy()
        self.edit(taken, lambda manifest: (manifest['audio'].update(included=False), manifest['audio'].pop('licence'),
                                           manifest['audio'].pop('licence_note')))
        self.assertEqual(self.codes(taken), ['undeclared_audio', 'undeclared_audio'])
        vague = copy()
        self.edit(vague, lambda manifest: manifest['audio'].update(licence='fair use'))
        self.assertEqual(self.codes(vague), ['bad_audio_licence'])
        silent = copy()
        self.edit(silent, lambda manifest: manifest['audio'].update(licence_note='   '))
        self.assertEqual(self.codes(silent), ['bad_audio_licence'])
        tampered = copy()
        (tampered / hosted).write_bytes((tampered / hosted).read_bytes()[:-1] + b'\0')
        self.assertIn('hash_mismatch', self.codes(tampered))
        wav = copy()
        write_wav(wav / hosted, song(4)[:RATE])
        reseal(wav)
        self.assertEqual(self.codes(wav), ['bad_audio_file'])
        short = copy()
        (short / hosted).write_bytes((short / hosted).read_bytes()[:len((short / hosted).read_bytes()) // 2])
        reseal(short)
        self.assertIn(self.codes(short), (['audio_duration'], ['bad_audio_file']))
        with mock.patch.object(share, 'MAX_AUDIO_BITS_PER_SECOND', 8000):
            self.assertEqual(self.codes(copy()), ['audio_bitrate'])
        with mock.patch.object(share, 'MAX_AUDIO_BYTES', 1000):
            self.assertEqual(self.codes(copy()), ['audio_too_large'])
        missing = copy()
        (missing / hosted).unlink()
        self.assertEqual(self.codes(missing), ['missing_file'])

    def test_compressed_audio_is_recognised_without_ffmpeg(self):
        self.assertEqual(share.probe_audio(self.audio)[0], 'Ogg Vorbis')
        self.assertAlmostEqual(share.probe_audio(self.audio)[1], SECONDS, delta=0.05)
        wav = self.scratch / 'probe.wav'
        write_wav(wav, song(4)[:RATE * 12])
        for name, codec, kind in (('probe.mp3', 'libmp3lame', 'MP3'), ('probe.opus', 'libopus', 'Ogg Opus')):
            made = subprocess.run([FFMPEG, '-v', 'error', '-y', '-i', str(wav), '-c:a', codec, '-b:a', '96k',
                                   str(self.scratch / name)], capture_output=True)
            if made.returncode:
                continue                        # this ffmpeg build has no such encoder
            found, seconds = share.probe_audio((self.scratch / name).read_bytes())
            self.assertEqual(found, kind)
            self.assertAlmostEqual(seconds, 12, delta=0.1)
            self.assertEqual(share.hosted_audio((self.scratch / name).read_bytes(), 12.0),
                             ('audio' + Path(name).suffix, []))
        for junk in (wav.read_bytes(), b'fLaC' + b'\0' * 64, b'', self.audio[:-10], b'\xff\xfb\x90\x00' + b'\0' * 500):
            with self.assertRaises(ValueError):
                share.probe_audio(junk)

    def test_the_workout_is_counted_from_the_chart(self):
        beats = [{'obstacles': [{'type': 'LimboTall', 'placement': 'Center'}], 'targets': [{'enemyType': 'Shield'}]},
                 {'obstacles': [{'type': 'Sidestep', 'placement': 'Left'}], 'targets': [{'enemyType': 'Normal'}]},
                 {'obstacles': [{'type': 'Sidestep', 'placement': 'Left'}, {'type': 'Sidestep', 'placement': 'Right'}]},
                 {'dynamicObstacles': [{'type': 'LimboShort'}], 'obstacles': [{'type': 'Sidestep', 'localOffset': '-1,0,0'}]}]
        self.assertEqual(share.workout_summary(beats, 120.0),
                         {'squats_per_minute': 1.0, 'leans_per_minute': 1.0, 'strikes_per_minute': 0.5, 'intensity': 3.5})

    def test_the_index_carries_what_the_library_page_sorts_and_filters_by(self):
        root = Path(tempfile.mkdtemp(dir=self.scratch))
        level = kit_level_zip(self.scratch / 'listed.zip', self.audio, title='Listed - Stage')
        share.pack(level, root, previews=False, source_url=SOURCE, tags=['Neon Grid'], added='2026-11-01',
                   description='From the command line.')
        entry = share.build_index(root)['levels'][0]
        self.assertEqual((entry['source']['url'], entry['tags'], entry['added'], entry['audio_included'], entry['page']),
                         (SOURCE, ['neon-grid'], '2026-11-01', False, 'index.html#listed-stage'))
        self.assertEqual(entry['description'], 'From the command line.')
        self.assertEqual(set(entry['workout']), {'squats_per_minute', 'leans_per_minute', 'strikes_per_minute', 'intensity'})
        page = (root / 'index.html').read_text()
        self.assertIn('<article id="listed-stage" data-seconds=', page)
        self.assertIn(f'href="{SOURCE.replace("&", "&amp;")}"', page)

    def test_the_workout_rule_uses_the_reference_figures_of_the_games_own_hard_levels(self):
        reference = json.loads((Path(TOOL).parent / 'official_study' / 'flow_reference.json').read_text())['metrics']
        self.assertEqual(share.HARD_LEVELS, {'enemies': tuple(reference['enemies/min']), 'moves': tuple(reference['body moves/min'])})

    def test_each_level_gets_an_intensity_word_by_the_stated_rule(self):
        def entry(seconds, enemies, squats, leans):
            return {'duration_seconds': seconds, 'counts': {'enemies': {'Normal': enemies}},
                    'workout': {'squats_per_minute': squats, 'leans_per_minute': leans, 'strikes_per_minute': 0, 'intensity': 0}}
        # The four levels of the public library, as their manifests describe them.
        library = {'derezzed': entry(105.048, 96, 7.4, 20.6), 'emperor': entry(259.7387, 312, 3.0, 7.6),
                   'genesis': entry(235.0093, 244, 1.5, 5.9), 'halo': entry(231.54, 260, 4.1, 13.7)}
        self.assertEqual({name: share.intensity_band(level) for name, level in library.items()},
                         {'derezzed': 'high', 'emperor': 'moderate', 'genesis': 'light', 'halo': 'high'})
        self.assertEqual({name: round(share.enemies_per_minute(level), 1) for name, level in library.items()},
                         {'derezzed': 54.8, 'emperor': 72.1, 'genesis': 62.3, 'halo': 67.4})
        self.assertEqual(share.intensity_band(entry(60, 80, 0, 0)), 'high')        # at the 90th percentile of enemies
        self.assertEqual(share.intensity_band(entry(60, 0, 25.42, 0)), 'high')     # ... or of squats and leans
        self.assertEqual(share.intensity_band(entry(60, 65, 11.4, 0)), 'high')     # above both medians
        self.assertEqual(share.intensity_band(entry(60, 65, 11, 0)), 'moderate')
        self.assertEqual(share.intensity_band(entry(60, 64, 11, 0)), 'light')      # below both medians
        self.assertEqual(share.enemies_per_minute({'duration_seconds': 60, 'counts': {'enemies': {'Easy': 10, 'Hard': 70}}}), 70)
        for lacking in ({'duration_seconds': 60}, {'duration_seconds': 60, 'workout': None, 'counts': {'enemies': {'Normal': 5}}},
                        {'duration_seconds': 0, 'counts': {'enemies': {'Normal': 5}}, 'workout': library['halo']['workout']}):
            self.assertIsNone(share.intensity_band(lacking))

    def test_the_index_page_shows_the_workout_and_sorts_and_filters_by_it_with_or_without_javascript(self):
        root = Path(tempfile.mkdtemp(dir=self.scratch))
        for title in ('Alpha - Stage', 'Beta - Stage'):
            share.pack(kit_level_zip(self.scratch / f'{title}.zip', self.audio, title=title), root, previews=False,
                       source_url=SOURCE)
        before = share.build_index(root)
        # A level packed before manifests carried a workout summary: listed, without the figures.
        manifest = json.loads((root / 'beta-stage' / 'manifest.json').read_text())
        del manifest['workout']
        (root / 'beta-stage' / 'manifest.json').write_text(json.dumps(manifest))
        index = share.build_index(root)
        alpha, beta = index['levels']
        # Only added fields: every field of before is still there, with the same value, for the 0.3.0 and 0.2.1 apps.
        for old, new in zip(before['levels'], index['levels']):
            self.assertLessEqual(set(old), set(new))
        self.assertEqual({key: old for key, old in before['levels'][0].items()}, {key: alpha[key] for key in before['levels'][0]})
        self.assertEqual(set(alpha) - {'slug', 'path', 'manifest', 'title', 'version', 'description', 'song', 'mapper', 'source',
                                       'tags', 'added', 'workout', 'page', 'audio_included', 'audio_licence', 'audio',
                                       'audio_sha256', 'audio_bytes', 'duration_seconds', 'tempo_bpm', 'difficulties',
                                       'requires', 'modkit', 'sequences', 'counts', 'level', 'level_sha256', 'level_bytes',
                                       'cover', 'previews', 'packs', 'updated'},
                         {'enemies_per_minute', 'moves_per_minute', 'intensity_band', 'poster'})
        enemies = max(alpha['counts']['enemies'].values()) * 60 / alpha['duration_seconds']
        self.assertEqual(alpha['enemies_per_minute'], round(enemies, 1))
        self.assertEqual(alpha['intensity_band'], share.intensity_band(alpha))
        self.assertEqual((beta['workout'], beta['moves_per_minute'], beta['intensity_band']), (None, None, None))
        page = (root / 'index.html').read_text()
        self.assertIn(f'<strong class="{alpha["intensity_band"]}">', page)
        self.assertIn('squats and', page)
        self.assertIn('leans a minute', page)
        self.assertIn('Workout not measured.', page)
        self.assertIn('<form id="choose" hidden', page, 'without JavaScript the controls stay hidden: the plain list')
        self.assertIn("Pistol Whip&#x27;s own Hard levels", page)
        self.assertNotRegex(page, r'(?i)density|squats/min|per minute')
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed: the page script was not run')
        script = page.split('<script>\n', 1)[1].split('\n</script>', 1)[0]
        # A stand-in document: three cards (one without figures), the form, and the order they end up in.
        harness = '''
const cards = [
  {id: 'long-light', data: {seconds: '300', band: 'light', rank: '1', score: '10', squats: '1', leans: '2', moves: '3', added: '2026-01-01'}},
  {id: 'old', data: {seconds: '100', band: '', rank: '', score: '', squats: '', leans: '', moves: '', added: ''}},
  {id: 'short-high', data: {seconds: '90', band: 'high', rank: '3', score: '50', squats: '9', leans: '20', moves: '29', added: '2026-02-01'}},
].map((c) => ({id: c.id, hidden: false, getAttribute: (name) => name.startsWith('data-') ? c.data[name.slice(5)] : null}));
let order = cards.slice();
const box = {querySelectorAll: () => cards, appendChild: (c) => { order = order.filter((x) => x !== c).concat([c]); }};
const listeners = {};
const form = {hidden: true, sort: {value: ''}, length: {value: ''}, band: {value: ''}, moves: {value: ''},
  getAttribute: () => '11.36', addEventListener: (type, fn) => { listeners[type] = fn; }};
const nodes = {choose: form, levels: box, shown: {textContent: ''}, none: {hidden: true}};
global.document = {getElementById: (id) => nodes[id]};
SCRIPT
const look = () => order.filter((c) => !c.hidden).map((c) => c.id).join(',');
const out = {start: look(), formShown: !form.hidden, count: nodes.shown.textContent};
form.sort.value = 'intense'; listeners.change(); out.intense = look();
form.sort.value = 'gentle'; listeners.change(); out.gentle = look();
form.sort.value = 'shortest'; listeners.change(); out.shortest = look();
form.sort.value = 'squats'; listeners.change(); out.squats = look();
form.band.value = 'high'; listeners.change(); out.high = look(); out.highCount = nodes.shown.textContent;
form.band.value = ''; form.moves.value = 'few'; listeners.change(); out.few = look();
form.moves.value = ''; form.length.value = '0-120'; listeners.change(); out.short = look();
form.length.value = '240-'; form.band.value = 'high'; listeners.change(); out.none = look(); out.noneShown = !nodes.none.hidden;
console.log(JSON.stringify(out));
'''.replace('SCRIPT', script)
        result = json.loads(subprocess.run([node, '-e', harness], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(result, {'start': 'long-light,old,short-high', 'formShown': True, 'count': '3 levels',
                                  'intense': 'short-high,long-light,old', 'gentle': 'long-light,short-high,old',
                                  'shortest': 'short-high,old,long-light', 'squats': 'short-high,long-light,old',
                                  'high': 'short-high', 'highCount': '1 of 3 levels', 'few': 'long-light',
                                  'short': 'short-high,old', 'none': '', 'noneShown': True})

    def test_a_broken_fingerprint_table_is_found(self):
        def change(key, value):
            folder = self.copy()
            self.edit(folder, lambda manifest: manifest['audio']['fingerprint'].update({key: value}))
            return self.codes(folder)
        table = json.loads((self.good / 'manifest.json').read_text())['audio']['fingerprint']['band_table']
        self.assertEqual(change('band_table', table[:-8]), ['bad_fingerprint'])
        self.assertEqual(change('band_table', 'not base64!'), ['bad_fingerprint'])
        self.assertEqual(change('onset_envelope', table), ['bad_fingerprint'])
        self.assertEqual(change('band_rows', 12), ['bad_fingerprint'])
        self.assertEqual(change('hop', 240), ['unsupported_fingerprint'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(duration_seconds=95.0))
        self.assertEqual(self.codes(folder), ['bad_duration'])

    def test_manifest_schema_problems_are_all_reported(self):
        folder = self.copy()

        def spoil(manifest):
            del manifest['title']
            manifest['requires'] = 'none'
            manifest['files']['level_bytes'] = '12'
        self.edit(folder, spoil)
        self.assertEqual(self.codes(folder), ['manifest_missing_key', 'manifest_wrong_type', 'manifest_wrong_type'])
        self.edit(folder, lambda manifest: manifest.update(format=2, title='T', requires=[]))
        self.assertIn('manifest_wrong_type', self.codes(folder))
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest.update(format=1))
        self.assertEqual(self.codes(folder), ['unsupported_format'])
        folder = self.copy()
        self.edit(folder, lambda manifest: manifest['files'].update(level='../level.gunkata.zip'))
        self.assertEqual(self.codes(folder), ['bad_file_name'])

    def test_a_folder_with_the_former_archive_name_passes_and_is_still_checked(self):
        folder = self.copy()
        (folder / 'level.gunkata.zip').rename(folder / 'level.whipfit.zip')
        self.edit(folder, lambda manifest: manifest['files'].update(level='level.whipfit.zip'))
        self.assertEqual(self.codes(folder), [])
        with open(folder / 'level.whipfit.zip', 'ab') as file:
            file.write(b'!')
        self.assertIn('hash_mismatch', self.codes(folder))
        # One archive only: a second one under the other name is not a file the manifest lists.
        both = self.copy()
        shutil.copy(both / 'level.gunkata.zip', both / 'level.whipfit.zip')
        self.assertEqual(self.codes(both), ['unexpected_file'])
        missing = self.copy()
        (missing / 'level.gunkata.zip').unlink()
        self.assertEqual(self.codes(missing), ['missing_file'])

    def test_the_inspect_check_is_skipped_or_failed_without_the_package(self):
        with mock.patch.object(share, 'gunkata_command', lambda: None):
            relaxed = share.validate_folder(self.good)
            strict = share.validate_folder(self.good, strict=True)
        self.assertTrue(relaxed['ok'])
        self.assertEqual([note['code'] for note in relaxed['skipped']], ['inspect_unavailable'])
        self.assertEqual([problem['code'] for problem in strict['problems']], ['inspect_unavailable'])
        # A level whose beat file holds no targets is one "gunkata inspect" would not call playable.
        folder = self.copy()
        path = folder / 'level.gunkata.zip'
        with zipfile.ZipFile(path) as archive:
            entries = {item.filename: archive.read(item) for item in archive.infolist()}
        entries['Map.pw_beat'] = json.dumps({'version': '0.4', 'beatData': []}).encode()
        with zipfile.ZipFile(path, 'w') as archive:
            for name, body in entries.items():
                archive.writestr(zipfile.ZipInfo(name), body)
        self.seal(folder)
        self.edit(folder, lambda manifest: manifest['counts'].update(enemies={'Normal': 0}, obstacles={'Normal': 0}))
        self.assertEqual(self.codes(folder), ['inspect_failed'])

    def test_command_line_reports_every_folder_and_sets_the_exit_status(self):
        bad = self.copy('another-name')
        (bad / 'stray.txt').write_text('x')
        run = lambda *arguments: subprocess.run([sys.executable, str(TOOL), 'validate', *arguments],
                                                capture_output=True, text=True)
        good = run('--strict', str(self.good))
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        self.assertIn('all passed', good.stdout)
        both = run('--strict', '--json', str(self.good), str(bad))
        self.assertEqual(both.returncode, 1)
        report = json.loads(both.stdout)
        self.assertFalse(report['ok'])
        self.assertEqual([level['ok'] for level in report['levels']], [True, False])
        self.assertEqual(sorted(problem['code'] for problem in report['levels'][1]['problems']),
                         ['slug_mismatch', 'unexpected_file'])
        (self.good.parent / 'song.mp3').write_bytes(b'x')
        try:
            everything = run('--strict', '--json', '--all', str(self.good.parent))
        finally:
            (self.good.parent / 'song.mp3').unlink()
        self.assertEqual(everything.returncode, 1)
        self.assertEqual([problem['code'] for problem in json.loads(everything.stdout)['problems']],
                         ['unexpected_file'])
        self.assertEqual(run().returncode, 2)

    def test_the_index_is_the_same_bytes_every_time(self):
        root = self.good.parent
        try:
            share.build_index(root)
            first = (root / 'index.json').read_bytes(), (root / 'index.html').read_bytes()
            share.build_index(root)
            self.assertEqual(first, ((root / 'index.json').read_bytes(), (root / 'index.html').read_bytes()))
            self.assertTrue(share.validate(all_in=root, strict=True)['ok'])
        finally:
            (root / 'index.json').unlink()
            (root / 'index.html').unlink()


try:
    from PIL import Image, ImageDraw
except ImportError:                                    # pragma: no cover
    Image = None


def poster_master(seed, size=(1152, 2048)):
    """A synthetic 9:16 poster: a two-colour gradient with a few bold shapes, no two seeds alike."""
    rng = np.random.default_rng(seed)
    top, bottom = (tuple(int(value) for value in rng.integers(0, 256, 3)) for _ in range(2))
    mask = Image.linear_gradient('L').resize(size)
    image = Image.composite(Image.new('RGB', size, bottom), Image.new('RGB', size, top), mask)
    draw = ImageDraw.Draw(image)
    for _ in range(6):
        x, y = int(rng.integers(0, size[0] - 200)), int(rng.integers(0, size[1] - 200))
        side = int(rng.integers(120, 400))
        draw.ellipse((x, y, x + side, y + side), fill=tuple(int(value) for value in rng.integers(0, 256, 3)))
    return image


def image_bytes(image, kind='PNG', **options):
    out = io.BytesIO()
    image.save(out, kind, **options)
    return out.getvalue()


@unittest.skipUnless(np is not None and FFMPEG and Image is not None, 'needs numpy, ffmpeg and Pillow')
class PosterTests(unittest.TestCase):
    """The optional poster.jpg: pack writes it from --poster or finds it beside the ZIP; validate checks it."""

    @classmethod
    def setUpClass(cls):
        cls.scratch = Path(tempfile.mkdtemp(prefix='gunkata-poster-test-'))
        ogg = cls.scratch / 'charted.ogg'
        share.encode_ogg(FFMPEG, song(7), RATE, ogg)
        cls.audio = ogg.read_bytes()
        cls.master = poster_master(1)
        cls.other = poster_master(2)
        # The cover the build would carry: the master reduced the way tools/make_cover.py --image reduces it.
        cls.cover = image_bytes(share._as_cover(cls.master))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)

    def level(self, posters=None):
        """A kit level whose cover is the master's picture, in its own folder with ``posters`` beside it."""
        place = Path(tempfile.mkdtemp(dir=self.scratch))
        path = kit_level_zip(place / 'Poster Song - Stage.zip', self.audio)
        with zipfile.ZipFile(path) as archive:
            entries = [(item.filename, archive.read(item)) for item in archive.infolist()]
        with zipfile.ZipFile(path, 'w') as archive:
            for name, body in entries:
                archive.writestr(name, self.cover if name == 'cover.png' else body)
        for name, image in (posters or {}).items():
            (place / name).parent.mkdir(parents=True, exist_ok=True)
            image.save(place / name)
        return path

    def pack(self, level, **options):
        heard = io.StringIO()
        with mock.patch('sys.stderr', heard):
            folder = share.pack(level, level.parent / 'out', previews=False, source_url=SOURCE, **options)
        # The synthetic level is too bare for tools/preview_scene.py, so the preview is put in by hand.
        (folder / 'preview-1.png').write_bytes(png(96, 64))
        ValidateTests.edit(folder, lambda manifest: manifest['files'].update(previews=['preview-1.png']))
        return folder, json.loads((folder / 'manifest.json').read_text()), heard.getvalue()

    def codes(self, folder):
        return sorted(problem['code'] for problem in share.validate_folder(folder, strict=True)['problems'])

    def test_the_reduction_matches_and_different_pictures_do_not(self):
        master = self.scratch / 'master.png'
        self.master.save(master)
        self.assertLess(share.poster_difference(master, self.cover), 0.5)
        other = self.scratch / 'other.png'
        self.other.save(other)
        self.assertGreater(share.poster_difference(other, self.cover), 4 * share.POSTER_MATCH)

    def test_pack_with_a_poster_writes_a_576_by_1024_jpeg(self):
        level = self.level()
        given = level.parent / 'hand-made.png'
        self.master.resize((1080, 1920)).save(given)
        folder, manifest, heard = self.pack(level, poster=given)
        self.assertEqual(manifest['files']['poster'], 'poster.jpg')
        data = (folder / 'poster.jpg').read_bytes()
        self.assertEqual(share.jpeg_size(data), (576, 1024))
        self.assertIn(b'\xff\xc0', data)                    # baseline
        self.assertNotIn(b'Exif', data)
        self.assertLessEqual(len(data), share.MAX_POSTER_BYTES)
        self.assertIn('hand-made.png', heard)
        self.assertEqual(self.codes(folder), [])
        with Image.open(folder / 'poster.jpg') as written:
            self.assertEqual((written.format, written.size), ('JPEG', (576, 1024)))

    def test_pack_refuses_a_poster_that_is_not_9_16(self):
        level = self.level()
        square = level.parent / 'square.png'
        self.master.resize((1000, 1000)).save(square)
        with self.assertRaises(share.ShareError) as caught:
            share.pack(level, level.parent / 'out', previews=False, source_url=SOURCE, poster=square)
        self.assertEqual(caught.exception.code, 'bad_poster')
        self.assertIn('9:16', str(caught.exception))
        self.assertFalse((level.parent / 'out').exists())
        with self.assertRaises(share.ShareError):
            share.pack(level, level.parent / 'out', previews=False, source_url=SOURCE, poster=square, no_poster=True)

    def test_pack_finds_the_matching_poster_beside_the_zip_and_ignores_others(self):
        level = self.level({'posters/other.png': self.other, 'posters/mine.png': self.master})
        folder, manifest, heard = self.pack(level)
        self.assertEqual(manifest['files']['poster'], 'poster.jpg')
        self.assertIn('mine.png', heard)
        self.assertEqual(share.jpeg_size((folder / 'poster.jpg').read_bytes()), (576, 1024))
        # Name.poster.jpg beside the ZIP counts too, JPEG artefacts and all.
        level = self.level({'Poster Song - Stage.poster.jpg': self.master.resize((576, 1024))})
        self.assertEqual(self.pack(level)[1]['files']['poster'], 'poster.jpg')
        # A poster of another level is not used.
        level = self.level({'posters/other.png': self.other})
        folder, manifest, heard = self.pack(level)
        self.assertNotIn('poster', manifest['files'])
        self.assertFalse((folder / 'poster.jpg').exists())
        self.assertIn('other.png', heard)
        self.assertEqual(self.codes(folder), [])

    def test_no_poster_writes_none_even_when_one_matches(self):
        level = self.level({'posters/mine.png': self.master})
        folder, manifest, heard = self.pack(level, no_poster=True)
        self.assertNotIn('poster', manifest['files'])
        self.assertFalse((folder / 'poster.jpg').exists())
        self.assertIn('--no-poster', heard)
        self.assertEqual(self.codes(folder), [])

    def test_validate_checks_the_poster(self):
        level = self.level({'posters/mine.png': self.master})
        good, _, _ = self.pack(level)
        data = (good / 'poster.jpg').read_bytes()

        def variant(change):
            folder = Path(shutil.copytree(good, Path(tempfile.mkdtemp(dir=self.scratch)) / good.name))
            change(folder)
            return self.codes(folder)

        self.assertEqual(variant(lambda folder: None), [])
        # Older folders: no files.poster at all, or null.
        self.assertEqual(variant(lambda folder: ((folder / 'poster.jpg').unlink(), ValidateTests.edit(
            folder, lambda manifest: manifest['files'].pop('poster')))), [])
        self.assertEqual(variant(lambda folder: ((folder / 'poster.jpg').unlink(), ValidateTests.edit(
            folder, lambda manifest: manifest['files'].update(poster=None)))), [])
        self.assertEqual(variant(lambda folder: ValidateTests.edit(
            folder, lambda manifest: manifest['files'].update(poster='poster.png'))), ['bad_file_name', 'unexpected_file'])
        # An unlisted poster.jpg is a stray file; a listed one that is gone is missing.
        self.assertEqual(variant(lambda folder: ValidateTests.edit(
            folder, lambda manifest: manifest['files'].pop('poster'))), ['unexpected_file'])
        self.assertEqual(variant(lambda folder: (folder / 'poster.jpg').unlink()), ['missing_file'])
        # Cut short, bytes after the end, not a JPEG, the wrong shape.
        for body in (data[:len(data) // 2], data + b'\0\0', data[:-2], share.PNG_MAGIC + data,
                     image_bytes(self.master.resize((576, 576)), 'JPEG'),
                     image_bytes(self.master.resize((200, 356)), 'JPEG'),
                     image_bytes(self.master.resize((576, 1000)), 'JPEG')):
            self.assertEqual(variant(lambda folder: (folder / 'poster.jpg').write_bytes(body)), ['bad_jpeg'], body[:4])
        # A progressive JPEG and one of the widest size are fine.
        for body in (image_bytes(self.master.resize((576, 1024)), 'JPEG', progressive=True),
                     image_bytes(self.master.resize((1152, 2048)), 'JPEG', quality=70)):
            self.assertEqual(variant(lambda folder: (folder / 'poster.jpg').write_bytes(body)), [])
        # Over the size limit: comment segments pad a real JPEG past 512 KiB.
        padding = (b'\xff\xfe' + struct.pack('>H', 65535) + b'x' * 65533) * 9
        self.assertEqual(variant(lambda folder: (folder / 'poster.jpg').write_bytes(data[:2] + padding + data[2:])),
                         ['file_too_large'])

    def test_the_index_gives_the_poster_or_null(self):
        root = Path(tempfile.mkdtemp(dir=self.scratch))
        with_one = self.level({'posters/mine.png': self.master})
        without = self.level()
        with mock.patch('sys.stderr', io.StringIO()):
            share.pack(with_one, root, previews=False, source_url=SOURCE, slug='with-poster')
            share.pack(without, root, previews=False, source_url=SOURCE, slug='without-poster')
        levels = {entry['slug']: entry for entry in share.build_index(root)['levels']}
        self.assertEqual(levels['with-poster']['poster'], 'with-poster/poster.jpg')
        self.assertIsNone(levels['without-poster']['poster'])
        self.assertEqual(levels['with-poster']['cover'], 'with-poster/cover.png')


if __name__ == '__main__':
    unittest.main()
