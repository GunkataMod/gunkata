"""Synthetic checks for the song map."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gunkata.hear import song_map


class MapTest(unittest.TestCase):
    def setUp(self):
        self.acc = {'bpm': 120, 'offset': 0, 'bars': [
            {'bar': i + 1, 'beat': i * 4, 'time': i * 2, 'pattern': 'K...............' if i not in (2, 3) else '................',
             'level': [-20, -10, -9, -9, -4, -4, -4, -4][i], 'notes': ['fill'] if i == 4 else []} for i in range(8)]}
        self.notes = {'drums': {'kick': [[8, .9]], 'snare': [[8, .8]], 'hihat': [[8.5, .5]]},
                      'notes': {'bass': [[8, 8.2, 40, .5]], 'other': [[8, 8.1, 60, .4], [8.5, 8.6, 62, .4]],
                                'vocals': [[8, 8.1, 60, .7], [8.5, 8.6, 62, .7]]},
                      'words': [[8.25, 8.4, 1, .5]]}
        self.gestures = {'stems': {'other': {'gestures': [{'bar': 4, 'beat': .25, 'kind': 'swell', 'size': 7.2, 'recurs': True}]}}}

    def test_map_and_output(self):
        found = song_map.song_map(self.acc, self.notes, self.gestures)
        row = found['rows'][4]
        self.assertEqual(list(row), found['columns'])
        self.assertEqual(found['rows'][0]['loudness_class'], 'quiet')
        self.assertEqual(row['loudness_class'], 'loud')
        self.assertEqual(row['drums_notes'][0], 'B')
        self.assertEqual(row['drums_notes'][4], 'h')
        self.assertEqual(row['bass'][0], 'x')
        self.assertEqual(row['lead_stem'], 'vocals')
        self.assertEqual(row['lead'][4], 'x')
        self.assertEqual(row['voice'][2], 'v')
        self.assertIn('big moment', row['events'])
        self.assertIn('swell@1.25* (7.2)', row['slow_gestures'])
        self.assertTrue(found['sections'])
        self.assertIsInstance(row['tension'], int)
        with tempfile.TemporaryDirectory() as tmp:
            csvpath, md = Path(tmp)/'map.csv', Path(tmp)/'map.md'
            song_map.write_csv(found, csvpath)
            song_map.write_markdown(found, md)
            with csvpath.open() as f:
                self.assertEqual(list(csv.DictReader(f))[4]['lead_stem'], 'vocals')
            self.assertIn('## Legend', md.read_text())
            self.assertIn('95th-percentile reference is -4.00 dB', md.read_text())
            self.assertIn('1-based beats and *', md.read_text())

    def test_thresholds_and_section_blip(self):
        notes = {'notes': {'bass': [[0, .1, 40, .34], [.5, .6, 40, .35]],
                           'other': [[0, .1, 60, .39], [.5, .6, 60, .4]],
                           'vocals': [[0, .1, 60, .39], [.5, .6, 60, .39]]}}
        with patch.object(song_map.score_sheet, 'sections', return_value=list('AABAAACC')):
            found = song_map.song_map(self.acc, notes)
        self.assertEqual(found['rows'][0]['bass'][0], '.')
        self.assertEqual(found['rows'][0]['bass'][4], 'x')
        self.assertEqual(found['rows'][0]['lead_stem'], 'other')
        self.assertEqual(found['rows'][0]['lead'][0], '.')
        self.assertEqual(found['rows'][2]['section_letter'], 'B')
        self.assertEqual([(s['letter'], s['first'], s['last']) for s in found['sections']],
                         [('A', 1, 6), ('C', 7, 8)])
        explicit = song_map.song_map(self.acc, notes, amp=.3)
        self.assertEqual(explicit['rows'][0]['bass'][0], 'x')
        self.assertEqual(explicit['rows'][0]['lead'][0], 'x')

    def test_missing_and_grid(self):
        found = song_map.song_map(self.acc)
        self.assertEqual(found['rows'][0]['drums_notes'], '')
        self.assertEqual(found['rows'][0]['slow_gestures'], '')
        self.assertEqual(song_map.step_of(-.0625, found['grid'][0]), 0)
        self.assertIsNone(song_map.step_of(1.9375, found['grid'][0]))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'map.md'
            song_map.write_markdown(found, p)
            self.assertIn('motif table cannot be made', p.read_text())
            self.assertIn('slow gestures are unavailable', p.read_text())
