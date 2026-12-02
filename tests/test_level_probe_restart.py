"""The restart probe (gunkata/levels/probe_restart.py) and the reader of its recording (gunkata/probe_read.py).

The full self-test of the reader renders synthetic recordings with the simulator and takes minutes:
`python3 -m gunkata.probe_read --self-test local-scenes/probe-selftest`. These tests are the quick part.
"""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

import numpy as np

from test_export import ogg_identification_fixture
from gunkata.export import build_scene
from gunkata.levels import probe_restart as probe
from gunkata.scenes import SONGS, song_scene

KEY = 'probe_restart'


class ProbeRestartLevelTests(unittest.TestCase):
    def build(self):
        draft, stage, _ = song_scene(KEY, probe.DURATION, modkit=True)
        scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1],
                            audio=ogg_identification_fixture(probe.DURATION), stage=stage)
        return ZipFile(BytesIO(scene))

    def test_it_builds_and_fires_exactly_250_events(self):
        with self.build() as archive:
            level = json.loads(archive.read('level.pw'))
            self.assertEqual(level['sceneDisplayName'], 'Gunkata Probe - Restart')
            self.assertEqual(level['enemySet'], 'Normal')           # no pack needed
            events = json.loads(archive.read(level['maps'][0] + '.pw_event'))
            fired = [e for track in events['eventsData'] if track['track'] == 'Event' for e in track['events']]
            self.assertEqual(len(fired), 250)
            art = json.loads(archive.read(level['sharedLevelArt']))
            self.assertTrue(all(group['members'] for group in art['dynamicCullingRanges']))

    def test_load_variants_fire_their_event_counts(self):
        for variant, total in probe.TARGET_EVENTS.items():
            self.assertEqual(len(probe.assemble(variant).events), total)
        props = probe.assemble('Props')
        self.assertEqual([key for key, _, _ in props.order[:8]],
                         [f'PrLoadDepth{d}' for d in probe.LOAD_DEPTHS] + [f'PrLoadTweens{n}' for n in probe.LOAD_TWEENS])

    def test_no_event_name_is_fired_twice_except_the_repeat_test(self):
        names = [signal for _, signal in probe.assemble('A').events]
        twice = {name for name in names if names.count(name) > 1}
        self.assertEqual(twice, {'PrRep'})

    def test_every_instrument_is_read_while_its_station_is_in_view(self):
        from gunkata.probe_read import station_window

        for inst in probe.probe_map()['instruments']:
            lo, hi = station_window(inst)
            when = inst.get('starts', inst.get('fires', inst.get('fires_b')))
            if isinstance(when, list):
                when = when[-1]
            if when is None or inst['question'] in ('Q1', 'Q3', 'Q8'):
                continue                       # read at the start of the next run, or listening for the game
            self.assertLessEqual(when, hi, inst['id'])

    def test_the_cues_are_where_the_script_says(self):
        events = dict((signal, at) for at, signal in probe.assemble('A').events)
        self.assertEqual(events['PrRLamp'], probe.R_TIME)
        self.assertEqual(events['PrPLamp'], probe.P_TIME)
        self.assertEqual(events['PrSweepGo'], probe.R_TIME - 3)


class ProbeReaderTests(unittest.TestCase):
    def test_the_click_track_lines_up_runs_and_pauses(self):
        from gunkata import probe_read as reader

        ref, rate = reader.reference_audio(), reader.AUDIO_RATE
        rec = np.concatenate([np.zeros(3 * rate), ref[:20 * rate], np.zeros(4 * rate), ref[:6 * rate],
                              np.zeros(3 * rate), ref[6 * rate:16 * rate]])
        rec = rec + np.random.default_rng(0).normal(0, .02, len(rec))
        runs = reader.segment(reader.align(rec, ref))
        self.assertEqual(len(runs), 2)
        self.assertAlmostEqual(runs[0].start, 3.0, delta=.02)
        self.assertAlmostEqual(runs[1].start, 27.0, delta=.02)
        (at, seconds), = runs[1].pauses()
        self.assertAlmostEqual(seconds, 3.0, delta=.05)

    def test_the_game_model_tells_the_hypotheses_apart(self):
        from pathlib import Path
        import tempfile

        from gunkata import probe_read as reader

        with self.build_zip() as level:
            art = reader.Art(level)
            persist = {}
            for hyp in reader.HYPOTHESES:
                model = reader.GameModel(art, hyp, reader._fix_plan(reader.default_plan()))
                persist[hyp.name] = model.raw(1, .5).get(('PrStart', 'PrPersistS', 'S'))
            self.assertIsNone(persist['clean'])
            self.assertEqual(persist['sticky'], (1.0, 1.0, 1.0))

    def build_zip(self):
        import contextlib
        from pathlib import Path
        import tempfile

        @contextlib.contextmanager
        def made():
            draft, stage, _ = song_scene(KEY, probe.DURATION, modkit=True)
            scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1],
                                audio=ogg_identification_fixture(probe.DURATION), stage=stage)
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'probe.zip'
                path.write_bytes(scene)
                yield path
        return made()


if __name__ == '__main__':
    unittest.main()
