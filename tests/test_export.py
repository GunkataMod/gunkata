import io
import json
import struct
import unittest
import zipfile
from dataclasses import replace

from gunkata.cinematic import Stage
from gunkata.export import ExportError, build_scene, ogg_duration
from gunkata.generate import plan


def ogg_identification_fixture(seconds, rate=44100):
    """Minimal Ogg pages for granule and packaging tests. They do not contain playable audio."""
    def page(flags, position, index, payload):
        return (b'OggS\0' + struct.pack('<BqIIIB', flags, position, 1, index, 0, 1)
                + bytes([len(payload)]) + payload)

    header = b'\x01vorbis' + struct.pack('<IBI', 0, 2, rate) + bytes(14)
    return page(2, 0, 0, header) + page(4, round(seconds * rate), 1, b'\x00')


class ExportTests(unittest.TestCase):
    def test_scene_has_matching_references_and_uses_ogg_sample_rate(self):
        draft = plan(bpm=124, offset=0.12, duration=24, seed=31)
        audio = ogg_identification_fixture(24)
        with zipfile.ZipFile(io.BytesIO(build_scene(draft, title='Original', audio=audio))) as scene:
            self.assertIsNone(scene.testzip())
            level = json.loads(scene.read('level.pw'))
            base, = level['maps']
            for reference in ('songLocation', 'art', 'sharedLevelArt', 'sequenceDictionary'):
                self.assertIn(level[reference], scene.namelist())
            self.assertEqual(scene.read(level['songLocation']), audio)
            event = json.loads(scene.read(f'{base}.pw_event'))['tempoSections'][0]
            self.assertEqual(event['startSample'], round(0.12 * 44100))
            self.assertAlmostEqual(event['samplesPerBeat'], 44100 * 60 / 124, places=4)
            entries = json.loads(scene.read(f'{base}.pw_beat'))['beatData']
            sequenced = json.loads(scene.read(level['sequenceDictionary']))['sequences']
            self.assertEqual(len(entries), len(draft['events']))
            for entry in entries:
                self.assertEqual(int(entry['sample']), round(float(entry['time']) * 44100))
                for target in entry['targets']:
                    self.assertIn(target['enemySequence'], {item['name'] for item in sequenced})
            geo = json.loads(scene.read(f'{base}.pw_geo'))
            self.assertEqual(len(geo['chunkSlices']), 1)
            self.assertEqual(geo['chunkSlices'][0]['tris'], [])
            art = json.loads(scene.read(level['sharedLevelArt']))
            self.assertTrue(all(palette['enemyColor'] == '000000' for palette in art['colors']))

    def test_enemy_animation_keeps_the_quest_test_sequence(self):
        draft = plan(bpm=120, duration=24)
        audio = ogg_identification_fixture(24)
        with zipfile.ZipFile(io.BytesIO(build_scene(draft, title='Animation', audio=audio))) as scene:
            level = json.loads(scene.read('level.pw'))
            sequences = json.loads(scene.read(level['sequenceDictionary']))['sequences']
            for sequence in sequences:
                actions = sequence['enemySequence']
                movement = actions[0]['properties']
                self.assertEqual(actions[0]['enemyAction'], 'EnemyActionMove')
                self.assertNotEqual(movement['LocalStartingPoint'], movement['LocalEndingPoint'])
                active_until = 0
                for action in actions:
                    props = action['properties']
                    self.assertLessEqual(float(props['SequenceStartTime']), active_until)
                    active_until = max(active_until, float(props['SequenceStartTime']) + float(props['Duration']))
                self.assertEqual(sequence['name'], 'Stationary')
                self.assertGreaterEqual(active_until, 5.5)
                self.assertEqual(actions[3]['enemyAction'], 'EnemyActionFire')
                self.assertEqual(float(actions[3]['properties']['SequenceStartTime']), 3.5)
                self.assertEqual(actions[-1]['enemyAction'], 'EnemyActionWait')

    def test_unusable_audio_rejected(self):
        with self.assertRaises(ExportError):
            ogg_duration(b'OggS\x00bad')
        with self.assertRaises(ExportError):
            ogg_duration(ogg_identification_fixture(12) + ogg_identification_fixture(12))
        draft = plan(bpm=120, duration=12)
        with self.assertRaisesRegex(ExportError, 'Audio lasts 14.00s'):
            build_scene(draft, title='Timing mismatch', audio=ogg_identification_fixture(14))

    def test_difficulty_variants_share_music_and_keep_separate_chart_files(self):
        base = plan(bpm=120, duration=12)
        move = {'kind': 'target', 'time': 1, 'lane': 'left', 'target_sequence': 'Guard'}
        normal = {**base, 'events': [move], 'target_sequences': [
            {'name': 'Guard', 'playerActionLerp': 0, 'enemySequence': []}]}
        hard = {**base, 'events': [{**move, 'enemy_type': 'Tough'},
                                  {'kind': 'duck', 'time': 2, 'lane': 'center'}], 'target_sequences': [
            {'name': 'Guard', 'playerActionLerp': .1, 'enemySequence': []}]}
        phases = {phase['name']: 'FFFFFF' for phase in base['phases']}
        stage = Stage(phases, {'propsDictionary': [], 'staticProps': [], 'staticCullingRanges': []},
                      ((3, 'NormalSetpiece'),))
        geometry = {'version': '0.4', 'chunkData': [], 'chunkSlices': []}
        hard_stage = replace(stage, geometry=geometry, events=((4, 'HardSetpiece'),))
        audio = ogg_identification_fixture(12)

        content = build_scene(normal, title='Two difficulties', audio=audio, stage=stage,
                              variants={'Hard': (hard, hard_stage)})
        with zipfile.ZipFile(io.BytesIO(content)) as scene:
            self.assertIsNone(scene.testzip())
            level = json.loads(scene.read('level.pw'))
            normal_map, hard_map = level['maps']
            self.assertTrue(normal_map.startswith('Normal/'))
            self.assertEqual(hard_map, f'Hard/{normal_map.split("/")[1]}_Hard')
            self.assertNotIn('difficulty', level)
            self.assertEqual([name for name in scene.namelist() if name.endswith('.ogg')], ['song.ogg'])
            self.assertIn(level['sharedLevelArt'], scene.namelist())
            self.assertEqual(json.loads(scene.read(f'{hard_map}.pw_geo')), geometry)
            for name, trigger in ((normal_map, 'NormalSetpiece'), (hard_map, 'HardSetpiece')):
                self.assertEqual(json.loads(scene.read(f'{name}.pw_art'))['props'], [])
                track = json.loads(scene.read(f'{name}.pw_event'))['eventsData'][1]
                self.assertEqual([event['payload'] for event in track['events']], [trigger])
            rows = [json.loads(scene.read(f'{name}.pw_beat'))['beatData'] for name in level['maps']]
            self.assertEqual([len(chart) for chart in rows], [1, 2])
            self.assertEqual([chart[0]['targets'][0]['enemySequence'] for chart in rows], ['Guard', 'Hard_Guard'])
            self.assertEqual(rows[1][0]['targets'][0]['enemyType'], 'Tough')
            self.assertEqual(rows[1][1]['obstacles'], [{'type': 'LimboShort', 'placement': 'Center'}])
            seqs = json.loads(scene.read(level['sequenceDictionary']))['sequences']
            self.assertEqual([seq['name'] for seq in seqs], ['Stationary', 'Guard', 'Hard_Guard'])

    def test_single_hard_chart_has_flat_paths_and_header_difficulty(self):
        draft = plan(bpm=120, duration=12)
        audio = ogg_identification_fixture(12)
        args = {'title': 'Single difficulty', 'audio': audio}
        self.assertEqual(build_scene(draft, **args), build_scene(draft, **args, variants={}))
        with zipfile.ZipFile(io.BytesIO(build_scene(draft, **args, difficulty='Hard'))) as scene:
            level = json.loads(scene.read('level.pw'))
            self.assertEqual(level['difficulty'], 'Hard')
            chart, = level['maps']
            self.assertNotIn('/', chart)
            self.assertIn(f'{chart}.pw_beat', scene.namelist())
        with self.assertRaisesRegex(ExportError, 'each extra difficulty once'):
            build_scene(draft, **args, variants={'Normal': (draft, None)})
        with self.assertRaisesRegex(ExportError, 'draft lasts 13.00s'):
            build_scene(draft, **args, variants={'Hard': ({**draft, 'duration': 13}, None)})
