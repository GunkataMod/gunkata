"""Synthetic conversion and serialization checks for body charts."""
import json
from pathlib import Path
import tempfile
import unittest

import sequence_fixture  # synthetic sequence definitions
from test_export import ogg_identification_fixture
from gunkata.body import pack
from gunkata.chartkit import Chart
from gunkata.export import build_scene


class PackTests(unittest.TestCase):
    def test_design_and_round_trip(self):
        chart = pack.from_design('tests/fixtures/design_ringfall')
        self.assertEqual(sum(e.get('gen', {}).get('role') == 'punch' for e in chart['events']), 61)
        self.assertEqual(chart['meta']['music_available'], 'loudness classes')
        self.assertEqual(chart['music']['step_t'], [])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'chart.json'
            pack.save(chart, path)
            self.assertEqual(pack.load(path), chart)
            self.assertIs(pack.load(chart), chart)

    def test_zip(self):
        chart = Chart(120, 0.0, 20)
        chart.phrase(8, 'n0 . _ . |L')
        draft = chart.draft([('Steady', 0, 20)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'level.zip'
            path.write_bytes(build_scene(draft, title='Fixture', audio=ogg_identification_fixture(20)))
            converted = pack.from_zip(path)
        self.assertTrue(any(e['kind'] == 'enemy' for e in converted['events']))
        self.assertTrue(any(e['kind'] == 'obstacle' for e in converted['events']))
        self.assertTrue(all('staging' not in e for e in converted['events']))
        self.assertFalse(converted['meta']['staging_available'])

    def test_zip_offset_grid(self):
        chart = Chart(120, 0.3, 20)
        chart.phrase(8, 'g0 . . . |L')
        chart.phrase(10, 'n0 . _ . |L')
        draft = chart.draft([('Steady', 0, 20)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'level.zip'
            path.write_bytes(build_scene(draft, title='Fixture', audio=ogg_identification_fixture(20)))
            converted = pack.from_zip(path)
        pops = [e for e in converted['events'] if e.get('arrival') == 'pops_in']
        self.assertTrue(pops)
        for e in pops:
            self.assertAlmostEqual(((e['t_due'] - 0.3) / 0.5 + 0.002) % 1, 0.002, delta=0.002)
            self.assertAlmostEqual(e['beat_due'] % 1, 0, delta=2e-3)
        for e in converted['events']:
            if e.get('arrival') == 'runs_in':
                self.assertEqual(e['t_due'], e['t_cue'])

    def test_zip_off_grid_pop_in(self):
        chart = Chart(120, 0.3, 20)
        chart.foe(10.37, 0, 0, 'n', 'M', 'bs')
        draft = chart.draft([('Steady', 0, 20)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'level.zip'
            path.write_bytes(build_scene(draft, title='Fixture', audio=ogg_identification_fixture(20)))
            converted = pack.from_zip(path)
        pops = [e for e in converted['events'] if e.get('arrival') == 'pops_in']
        self.assertEqual(len(pops), 1)
        self.assertAlmostEqual(pops[0]['t_due'], chart.time(10.37), delta=0.002)

    def test_zip_own_lead_pop_in(self):
        chart = Chart(120, 0.3, 20)
        chart.record_leads = True
        chart.foe(10, 0, 0, 'n', 'M', 'bs')
        chart.pop_lead = 3
        chart.foe(14.4, 1, 0, 'n', 'M', 'bs')
        chart.pop_lead = 1
        draft = chart.draft([('Steady', 0, 20)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'level.zip'
            path.write_bytes(build_scene(draft, title='Fixture', audio=ogg_identification_fixture(20)))
            converted = pack.from_zip(path)
        pops = sorted((e for e in converted['events'] if e.get('arrival') == 'pops_in'), key=lambda e: e['t_cue'])
        self.assertAlmostEqual(pops[0]['t_due'], chart.time(10), delta=0.002)
        self.assertAlmostEqual(pops[1]['t_due'], chart.time(14.4), delta=0.002)     # not cue + the default lead

    def test_default_lead_writes_no_record(self):
        chart = Chart(120, 0.3, 20)
        chart.foe(10, 0, 0, 'n', 'M', 'bs')
        draft = chart.draft([('Steady', 0, 20)])
        self.assertNotIn('due_marks', draft)
        other = Chart(120, 0.3, 20)         # a level that did not ask: its own lead leaves the build unchanged
        other.pop_lead = 3
        other.foe(10, 0, 0, 'n', 'M', 'bs')
        quiet = other.draft([('Steady', 0, 20)])
        self.assertNotIn('due_marks', quiet)
        with tempfile.TemporaryDirectory() as folder:
            data = build_scene(quiet, title='Fixture', audio=ogg_identification_fixture(20))
            import zipfile, io
            self.assertNotIn('gunkata_due.pw_meta', zipfile.ZipFile(io.BytesIO(data)).namelist())

    def test_song_map(self):
        music = {'bpm': 120, 'grid': [{'bar': 1, 'start': 0.2, 'end': 2.2}],
                 'rows': [{'bar': 1, 'loudness_db': -5}], 'loud_ref_db': -2,
                 'sections': [{'first': 1, 'last': 2, 'letter': 'A'}]}
        chart = pack.from_design('tests/fixtures/design_ringfall', music)
        self.assertEqual(chart['grid']['beat_times'][:2], [0.2, 0.7])
        self.assertEqual(chart['music']['bar_db'][1], -3)
        self.assertEqual(chart['music']['segments'][0]['endBar'], 3)


if __name__ == '__main__':
    unittest.main()
