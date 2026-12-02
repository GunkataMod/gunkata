import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from gunkata import cover, lighting, modelkit
from gunkata.cinematic import Stage
from gunkata.levels import Level, _problem, placement, static_ranges
from gunkata.lighting import Family, Look, family_phases, stage_colours
from gunkata.modelkit import BODY, Node, euler
from gunkata.terrain import street_geometry

ROOT = Path(__file__).resolve().parent.parent
PNG = b'\x89PNG\r\n\x1a\n'


def png_size(data):
    return struct.unpack('>II', data[16:24])


class ScaffoldTests(unittest.TestCase):
    """`python3 -m gunkata new-level` in a copy of the package: the repository itself is not touched."""

    @classmethod
    def setUpClass(cls):
        cls.ffmpeg = shutil.which('ffmpeg')
        cls.folder = tempfile.TemporaryDirectory(prefix='gunkata-scaffold-')
        cls.copy = Path(cls.folder.name)
        shutil.copytree(ROOT / 'gunkata', cls.copy / 'gunkata', ignore=shutil.ignore_patterns('__pycache__'))
        # The build's footholds use the checks' own models (tools/check_paths.py and its neighbours), as a checkout has.
        shutil.copytree(ROOT / 'tools', cls.copy / 'tools', ignore=shutil.ignore_patterns('__pycache__', 'official_study'))
        (cls.copy / 'tests').mkdir()
        for name in ('sequence_fixture.py', 'test_export.py'):
            shutil.copy(ROOT / 'tests' / name, cls.copy / 'tests' / name)
        cls.created = cls.run_in_copy('-m', 'gunkata', 'new-level', 'zz_scaffold_check', '--title', 'My Song',
                                      '--artist', 'Unknown artist', '--world', 'Night Drive', '--bpm', '100')

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    @classmethod
    def run_in_copy(cls, *arguments):
        environment = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
        environment.pop('PYTHONPATH', None)
        return subprocess.run([sys.executable, *arguments], cwd=cls.copy, env=environment,
                              capture_output=True, text=True)

    def test_it_writes_a_module_and_a_test_and_edits_nothing_else(self):
        self.assertEqual(self.created.returncode, 0, self.created.stderr)
        self.assertTrue((self.copy / 'gunkata' / 'levels' / 'zz_scaffold_check.py').is_file())
        self.assertTrue((self.copy / 'tests' / 'test_level_zz_scaffold_check.py').is_file())
        for name in ('scenes.py', 'productions.py', 'terrain.py'):
            self.assertEqual((self.copy / 'gunkata' / name).read_bytes(), (ROOT / 'gunkata' / name).read_bytes())
        self.assertIn("--track zz_scaffold_check", self.created.stdout)

    def test_the_level_is_registered_everywhere_the_build_looks(self):
        listed = self.run_in_copy('-c', (
            'import sys; sys.path.insert(0, "tests"); import sequence_fixture\n'
            'from gunkata import productions, scenes, terrain\n'
            'k = "zz_scaffold_check"\n'
            'print(scenes.SONGS[k], scenes.VERSIONS[k], scenes.ENEMY_SETS[k], scenes.DOWNBEATS[k], scenes.PERCH_STYLES[k],'
            ' k in scenes.BUILDERS, productions.BRIEFINGS[k][0], productions.PALETTE_CUES[k],'
            ' k in productions.FAMILIES, len(terrain.DISTRICTS[k]))'))
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(listed.stdout.strip(),
                         "('My Song - Night Drive', 'Unknown artist') 1.0.0 Normal 0 grid True 0 () True 1")

    def test_its_own_test_passes(self):
        result = self.run_in_copy('-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_level_zz_scaffold_check.py')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Ran 1 test', result.stderr)

    def test_a_second_scaffold_of_the_same_key_is_refused(self):
        again = self.run_in_copy('-m', 'gunkata', 'new-level', 'zz_scaffold_check', '--title', 'x', '--artist', 'y')
        self.assertEqual(again.returncode, 1)
        self.assertIn('already', again.stderr)
        bad = self.run_in_copy('-m', 'gunkata', 'new-level', 'Night-Drive', '--title', 'x', '--artist', 'y')
        self.assertEqual(bad.returncode, 1)
        taken = self.run_in_copy('-m', 'gunkata', 'new-level', 'derezzed', '--title', 'x', '--artist', 'y')
        self.assertEqual(taken.returncode, 1)

    def test_it_builds_from_the_command_line_and_overwrite_replaces_the_file(self):
        if not self.ffmpeg:
            self.skipTest('needs ffmpeg')
        tone = self.copy / 'tone.ogg'
        made = subprocess.run([self.ffmpeg, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=30',
                               str(tone)], capture_output=True, text=True)
        if made.returncode:
            self.skipTest(f'ffmpeg could not write a test tone: {made.stderr.strip()[:120]}')
        build = ('-m', 'gunkata', 'cinematic', 'out.zip', '--track', 'zz_scaffold_check', '--audio', 'tone.ogg')
        first = self.run_in_copy(*build)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn('default cover made from the title', first.stdout)
        import json
        from zipfile import ZipFile

        with ZipFile(self.copy / 'out.zip') as archive:
            level = json.loads(archive.read('level.pw'))
            self.assertEqual(level['sceneDisplayName'], 'My Song - Night Drive')        # no version, no suffix
            self.assertEqual(level['songArtist'], 'Unknown artist')
            self.assertEqual(level['enemySet'], 'Normal')
            self.assertEqual(archive.read('cover.png')[:8], PNG)
            self.assertEqual(png_size(archive.read('cover.png')), (180, 320))
        refused = self.run_in_copy(*build)
        self.assertEqual(refused.returncode, 1)
        self.assertIn('--overwrite', refused.stderr)
        before = (self.copy / 'out.zip').read_bytes()
        replaced = self.run_in_copy(*build, '--overwrite', '--title', 'My Song - Night Drive (take two)')
        self.assertEqual(replaced.returncode, 0, replaced.stderr)
        self.assertNotEqual((self.copy / 'out.zip').read_bytes(), before)
        # --modkit is the default now and still accepted; --stock is the marked variant.
        same = self.run_in_copy(*build, '--overwrite', '--modkit')
        self.assertEqual(same.returncode, 0, same.stderr)
        with ZipFile(self.copy / 'out.zip') as archive:
            again = json.loads(archive.read('level.pw'))
            self.assertEqual([again[key] for key in ('sceneDisplayName', 'enemySet', 'obstacleSet')],
                             [level[key] for key in ('sceneDisplayName', 'enemySet', 'obstacleSet')])
        stock = self.run_in_copy(*build, '--overwrite', '--stock')
        self.assertEqual(stock.returncode, 0, stock.stderr)
        with ZipFile(self.copy / 'out.zip') as archive:
            self.assertEqual(json.loads(archive.read('level.pw'))['sceneDisplayName'], 'My Song - Night Drive (stock)')
        both = self.run_in_copy(*build, '--overwrite', '--stock', '--modkit')
        self.assertEqual(both.returncode, 1)
        self.assertIn('opposites', both.stderr)


class RegistryTests(unittest.TestCase):
    def test_a_level_is_checked_before_it_is_registered(self):
        good = Level('demo', 'Demo', 'Nobody', lambda duration, modkit=False: None)
        self.assertIsNone(_problem(good, 'demo'))
        self.assertIn('three numbers', _problem(Level('demo', 'x', 'y', print, version='v2'), 'demo'))
        self.assertIn('lower-case', _problem(Level('Demo', 'x', 'y', print), 'demo'))
        self.assertIn('whole number', _problem(Level('demo', 'x', 'y', print, briefing=(12.5, '')), 'demo'))
        self.assertIn('function', _problem(Level('demo', 'x', 'y', None), 'demo'))

    def test_placement_and_static_ranges(self):
        put = placement('Lamp', 5, 0, 40, yaw=180)
        self.assertEqual(put, {'name': 'Lamp', 'point': '5,0,40,0,1,0,6.1232e-17', 'scale': '1,1,1'})
        ranges = static_ranges([placement('Lamp', 5, 0, z) for z in (8, 15, 40)])
        self.assertEqual([(group['range'], len(group['members'])) for group in ranges], [('-1,2', 2), ('-1,4', 1)])

    def test_a_raised_enemy_without_a_perch_style_is_explained(self):
        from gunkata import scenes
        from gunkata.chartkit import Chart

        def builder(duration, modkit=False):
            chart = Chart(120, 0, duration)
            chart.phrase(8, 'n-1^ . . .')
            art = {'propsDictionary': [], 'staticCullingRanges': [], 'dynamicCullingRanges': []}
            return chart, [('All', 0, duration)], Stage({'All': '2A3550'}, art, ())

        with mock.patch.dict(scenes.BUILDERS, {'bare': builder}), mock.patch.dict(scenes.DOWNBEATS, {'bare': 0}):
            with self.assertRaisesRegex(ValueError, 'no perch style'):
                scenes.song_scene('bare', 30.0)


class CoverTests(unittest.TestCase):
    def test_the_default_cover_is_a_png_of_the_games_size(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest('needs Pillow')
        made = cover.default_cover('My Song - Dry Gulch at Dusk v1', '7A5234', 'C9703C', 'FFE3A6')
        self.assertEqual(made[:8], PNG)
        self.assertEqual(png_size(made), cover.SIZE)
        self.assertNotEqual(made, cover.default_cover('My Song - Dry Gulch at Dusk v1'))      # the colours are the level's
        self.assertNotEqual(made, cover.default_cover('Another', '7A5234', 'C9703C', 'FFE3A6'))
        long = cover.default_cover('A Very Long Song Title That Goes On And On - A World With A Long Name v12 (mod kit)')
        self.assertEqual(png_size(long), cover.SIZE)

    def test_without_the_mark_or_pillow_it_falls_back_to_the_plain_poster(self):
        from gunkata.export import _cover

        with mock.patch.object(cover, 'MARK', cover.MARK.with_name('missing.svg')):
            self.assertEqual(cover.default_cover('Title'), _cover())
        with mock.patch.dict(sys.modules, {'PIL': None}):
            self.assertEqual(cover.default_cover('Title'), _cover())

    def test_the_mark_is_read_from_the_branding_file(self):
        shapes, (width, height) = cover.mark_polygons()
        self.assertEqual((len(shapes), width, height), (6, 629, 640))
        self.assertTrue(all(0 <= x <= width and 0 <= y <= height for points, _ in shapes for x, y in points))

    def test_a_cover_file_wins_and_a_missing_one_is_made(self):
        stage = Stage({'Intro': '2A3550'}, {}, (), lighting={'Intro': ('1C2438', 'A8D8FF')})
        phases = [('Intro', 0, 10)]
        data, note = cover.cover_for('derezzed', 'Title', stage, phases)
        self.assertEqual(data, (cover.COVERS / 'derezzed.png').read_bytes())
        self.assertIsNone(note)
        data, note = cover.cover_for('no_such_level', 'Title', stage, phases)
        self.assertEqual(data[:8], PNG)
        self.assertIn('gunkata/covers/no_such_level.png', note)
        self.assertEqual(cover.opening_colours(stage, phases), ('2A3550', '1C2438', 'A8D8FF'))
        self.assertEqual(cover.opening_colours(Stage({'Intro': '2A3550'}, {}, ()), phases), ('2A3550', '2A3550', 'EBE9FF'))

    def test_the_tool_writes_the_default_cover_of_a_registered_level(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest('needs Pillow')
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'cover.png'
            result = subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_cover.py'), 'derezzed', '-o', str(out)],
                                    capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(png_size(out.read_bytes()), cover.SIZE)
            again = subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_cover.py'), 'derezzed', '-o', str(out)],
                                   capture_output=True, text=True, cwd=ROOT)
            self.assertNotEqual(again.returncode, 0)                 # it does not overwrite unasked
            missing = subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_cover.py'), 'nope', '-o',
                                      str(Path(folder) / 'x.png')], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(missing.returncode, 1)
            self.assertIn('No level named nope', missing.stderr)


class LightingHelperTests(unittest.TestCase):
    family = Family(acts=((0.0, Look('2A3550', '1C2438', 'A8D8FF')), (8.0, Look('503A2A', '38261C', 'FFD0A0')),
                          (500.0, Look('000000', '111111', '222222'))),
                    accent=Look('5A1622', '4A1A2A', 'FF6A4A'))

    def test_phases_follow_the_acts_that_start_inside_the_song(self):
        self.assertEqual(family_phases(self.family, 60.0), [('Act 1', 0.0, 8.0), ('Act 2', 8.0, 60.0)])

    def test_stage_colours_are_the_familys_looks(self):
        colors, lights = stage_colours(self.family, [('Intro', 0.0, 4.0), ('Verse', 4.0, 8.0), ('Drop', 8.0, 60.0)])
        self.assertEqual(colors, {'Intro': '2A3550', 'Verse': '2A3550', 'Drop': '503A2A'})
        self.assertEqual(lights, {'Intro': ('1C2438', 'A8D8FF'), 'Verse': ('1C2438', 'A8D8FF'),
                                  'Drop': ('38261C', 'FFD0A0')})

    def test_the_example_levels_do_not_use_them(self):
        # Their colours are pinned by hand; these helpers are for new levels.
        for name in ('grid_chase.py', 'hotel.py', 'fortress.py', 'scenes.py'):
            self.assertNotIn('stage_colours', (ROOT / 'gunkata' / name).read_text())


class TerrainTests(unittest.TestCase):
    def test_too_few_districts_is_a_clear_error(self):
        plan = {'duration': 60, 'phases': [{'start': s} for s in (0, 10, 20, 30, 40)]}
        with self.assertRaisesRegex(ValueError, r"DISTRICTS\['derezzed'\] has 4 entries and the level has 5 phases"):
            street_geometry(plan, 'derezzed', themed=True)
        with self.assertRaisesRegex(ValueError, 'no DISTRICTS entry for nowhere'):
            street_geometry(plan, 'nowhere', themed=True)


class ModelkitTests(unittest.TestCase):
    @staticmethod
    def bounds(node):
        points = [point for _, triangle in node.world_triangles() for point in triangle]
        return [(round(min(p[k] for p in points), 6), round(max(p[k] for p in points), 6)) for k in range(3)]

    def test_a_node_may_rest_stretched_along_its_own_axes(self):
        node = Node('Tank', at=(1, 0, 0), rot=euler(z=90), scale=(2, 1, 1))
        node.shape(BODY).box((0, 0, 0), (1, 1, 1))
        # Two metres along its own x, which the turn has stood upright.
        self.assertEqual(self.bounds(node), [(.5, 1.5), (-1, 1), (-.5, .5)])
        self.assertEqual(node.transform_values(), '1,0,0,0,0,0.7071,0.7071,2,1,1')
        child = node.child('Cap', at=(1, 0, 0), scale=.5)
        child.shape(BODY).box((0, 0, 0), (1, 1, 1))
        self.assertEqual(self.bounds(node), [(.5, 1.5), (-1, 2.5), (-.5, .5)])     # the child inherits the stretch

    def test_three_equal_numbers_are_the_same_as_one(self):
        def model(scale):
            node = Node('A', at=(1, 2, 3), rot=euler(x=20, y=30, z=40), scale=scale)
            node.shape(BODY).tube((0, 0, 0), (0, 2, 0), .5)
            node.child('B', at=(0, 2, 0), rot=euler(y=45), scale=.5).shape(BODY).box((0, .5, 0), (1, 1, 2))
            return [point for _, triangle in node.world_triangles() for point in triangle]

        for one, three in zip(model(1.5), model((1.5, 1.5, 1.5))):
            for a, b in zip(one, three):
                self.assertAlmostEqual(a, b, places=9)

    def test_a_malformed_scale_is_refused_by_name(self):
        for wrong in ((1, 2), 'big', (1, 'x', 1), None):
            with self.assertRaisesRegex(ValueError, "Node 'Tank': scale must be one number or three"):
                Node('Tank', scale=wrong)

    def test_rotation_signs(self):
        # Positive x tips the top of a post forward (+z, the way the player travels); positive y turns
        # its front (+z) to the player's right (+x); positive z tips its top to the player's left (-x).
        def turned(vector, **angles):
            return tuple(round(v, 6) + 0.0 for v in modelkit._apply(euler(**angles), vector))

        self.assertEqual(turned((0, 1, 0), x=90), (0, 0, 1))
        self.assertEqual(turned((0, 0, 1), y=90), (1, 0, 0))
        self.assertEqual(turned((0, 1, 0), z=90), (-1, 0, 0))


class ListenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from tools import listen
        except ImportError as error:
            raise unittest.SkipTest(f'needs numpy and scipy ({error})')
        cls.listen = listen

    def heard(self, shift=0.0, drift=0.0):
        kicks = [(.5 * beat + shift + drift * beat / 100, 1.0) for beat in range(200)]
        return {'duration': 100.0, 'kick': kicks, 'snare': [], 'tune': [], 'loud': __import__('numpy').ones(2000),
                'separated': False}

    def test_lateness_is_signed_and_follows_the_drift_corrections(self):
        self.assertAlmostEqual(self.listen.lateness(1.012, 120, 0.0), 12.0, places=6)
        self.assertAlmostEqual(self.listen.lateness(0.990, 120, 0.0), -10.0, places=6)
        self.assertAlmostEqual(self.listen.lateness(50.03, 120, 0.0, [(0, 0.0), (200, .06)]), 0.0, places=1)

    def test_a_steady_figure_is_an_offset_and_a_trend_is_drift(self):
        late = self.listen.accent_map(self.heard(shift=.012), 120, 0.0)
        self.assertAlmostEqual(late['kick_lands_ms'], 12.0, places=1)
        self.assertEqual(late['kick_lands_by_quarter_ms'], [12.0, 12.0, 12.0, 12.0])
        self.assertAlmostEqual(self.listen.accent_map(self.heard(shift=.012), 120, 0.012)['kick_lands_ms'], 0.0, places=1)
        drifting = self.listen.accent_map(self.heard(drift=.02), 120, 0.0)['kick_lands_by_quarter_ms']
        self.assertEqual(drifting, sorted(drifting))
        self.assertGreater(drifting[3] - drifting[0], 20)
        fixed = self.listen.accent_map(self.heard(drift=.02), 120, 0.0, drift=[(0, 0.0), (200, .04)])
        self.assertTrue(all(abs(value) < 1 for value in fixed['kick_lands_by_quarter_ms']))

    def test_the_output_explains_itself(self):
        found = self.listen.accent_map(self.heard(), 120, 0.0)
        text = self.listen.describe(found, legend=True)
        for phrase in ('by quarter of the recording', 'K kick, S snare, B both', 'one for every 3 dB', '--downbeat',
                       'middle half', 'without stems'):
            self.assertIn(phrase, text)
        self.assertNotIn('How to read this', self.listen.describe(found))
        silent = self.listen.accent_map({**self.heard(), 'kick': []}, 120, 0.0)
        self.assertIn('no strong kick was heard', self.listen.describe(silent))


class SetupMessageTests(unittest.TestCase):
    def test_the_missing_cache_message_offers_both_routes(self):
        from gunkata import sequences

        with mock.patch.dict(os.environ, {sequences.CACHE_ENV: '/nonexistent/sequences.json'}):
            with self.assertRaises(sequences.SequencesMissing) as caught:
                sequences.load()
        text = str(caught.exception)
        self.assertIn('already on this computer', text)
        self.assertIn('adb pull', text)
        self.assertIn('--game-file /path/to/' + sequences.OBB_NAME, text)
        self.assertIn('no headset is needed', text)

    def test_setup_says_how_much_it_copies_and_where(self):
        import zipfile

        from gunkata.__main__ import _setup_cost
        from gunkata.sequences import DATA_NAME

        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder) / 'game.obb'
            with zipfile.ZipFile(game, 'w') as archive:
                archive.writestr(DATA_NAME, bytes(2_500_000))
            cost = _setup_cost(game)
            self.assertIn('0.0 GB', cost)
            self.assertIn(tempfile.gettempdir(), cost)
            self.assertEqual(_setup_cost(Path(folder) / 'missing.obb'), 'read only')


class DraftSourceTests(unittest.TestCase):
    def test_the_pasted_function_is_not_named_after_the_drafting_function(self):
        import inspect

        from gunkata.autochart import to_source

        self.assertNotEqual(inspect.signature(to_source).parameters['name'].default, 'draft_chart')


if __name__ == '__main__':
    unittest.main()
