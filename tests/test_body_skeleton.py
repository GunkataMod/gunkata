"""Body model checks using synthetic events and the paper design fixture."""
import json
import math

import numpy as np
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from gunkata.body import pack, phrases, skeleton


def enemy(name, due, hits=1, x=3, ahead=8, kind='enemy', arrival='runs_in'):
    return {'id': name, 'kind': kind, 'etype': 'Shield' if kind == 'guard' else 'Normal', 'hits': hits,
            't_cue': due, 't_appear': due - 1, 't_visible': due - 1, 't_due': due,
            't_first_fire': None, 'x_due': x, 'y_due': 0, 'ahead_due': ahead, 'arrival': arrival,
            'path': [[due - 1, x, 0, 3 * due + ahead], [due, x, 0, 3 * due + ahead]]}


def fixture():
    grid = pack.chart_grid(120, 0, 12)
    events = [enemy('one', 2), enemy('four', 2.4, 4), enemy('two', 4, 2, arrival='pops_in'),
              enemy('drop', 5, arrival='drops'), enemy('guard', 7, x=0, ahead=1, kind='guard'),
              {'id': 'pillar', 'kind': 'obstacle', 'otype': 'pillar', 't': 8, 't_contact': 8,
               'placement': 'Left', 'x_center': -.375, 'body_side': 'right', 'gate': False},
              {'id': 'duck', 'kind': 'obstacle', 'otype': 'duck_deep', 't': 9, 't_contact': 9,
               'placement': 'Center', 'underside_m': 1.375, 'gate': False}]
    return {'id': 'fixture', 'origin': 'synthetic', 'duration': 12, 'grid': grid,
            'music': pack.music_fields(None), 'events': events}


class SkeletonTests(unittest.TestCase):
    def setUp(self):
        previous = skeleton.profile()
        self.addCleanup(skeleton.set_profile, previous)
        skeleton.set_profile('measured')

    def test_profiles_and_measured_aim(self):
        measured = {key: skeleton.CONST[key] for key in skeleton.LEGACY}
        skeleton.set_profile('legacy')
        self.assertEqual({key: skeleton.CONST[key] for key in skeleton.LEGACY}, skeleton.LEGACY)
        skeleton.set_profile('measured')
        self.assertEqual({key: skeleton.CONST[key] for key in skeleton.LEGACY}, measured)

        class Position:
            def __init__(self, yaw):
                self.x = 10 * math.tan(math.radians(yaw))

            def rel(self, times):
                return np.array([self.x]), np.array([.4]), np.array([10.0])

        for angle, needed in ((10, .19), (100, .55)):
            targets = [{'t_act': 2, 'how': 'shoot', 'kind': 'enemy', 'hits': 1, '_p': Position(15)},
                       {'t_act': 3, 'how': 'shoot', 'kind': 'enemy', 'hits': 1, '_p': Position(15 - angle)}]
            acts, _ = skeleton.assign_hands(targets, np.zeros(500), np.zeros(500))
            self.assertAlmostEqual(1 - acts[1]['aim_slack'], needed, places=3)

    def test_measured_four_hit_burst(self):
        result = skeleton.analyse(fixture())
        shot = next(shot for shot in result['score'] if shot['type'] == 'shot' and shot['hits'] == 4)
        pulls = shot['pulls_on_beat']
        for first, second in zip(pulls, pulls[1:]):
            self.assertAlmostEqual(second - first, .18)
        self.assertAlmostEqual(pulls[0], shot['t'])

    def test_synthetic_analysis_and_comparison(self):
        chart = fixture()
        result = skeleton.analyse(chart)
        self.assertTrue({'targets', 'score', 'bars', 'flags', 'uncertain', 'totals'} <= result.keys())
        guard = next(t for t in result['targets'] if t['id'] == 'guard')
        self.assertEqual((guard['how'], guard['hand']), ('strike', 'R'))
        comparison = skeleton.compare_pull_gaps(chart)
        self.assertIn('four', [t['id'] for t in comparison['targets']])
        self.assertEqual(skeleton.CONST['PULL_GAP'], .18)
        self.assertEqual(result['constants']['PULL_GAP'], .18)
        self.assertEqual(skeleton.analyse(chart, .25)['constants']['PULL_GAP'], .25)
        self.assertIsInstance(phrases.phrases(result, skeleton.Grid(chart), chart), dict)

    def test_design_and_cli(self):
        chart = pack.from_design('tests/fixtures/design_ringfall')
        result = skeleton.analyse(chart)
        self.assertEqual(len(result['targets']), 243)
        with tempfile.TemporaryDirectory() as folder:
            inp = Path(folder) / 'input.json'
            out = Path(folder) / 'result.json'
            strip = Path(folder) / 'strip.txt'
            pack.save(fixture(), inp)
            subprocess.run([sys.executable, '-m', 'gunkata.body.skeleton', str(inp), '--json', str(out),
                            '--strip', str(strip), '--pull-gap', '.25', '--compare-gaps'],
                           check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(out.read_text())['constants']['PULL_GAP'], .25)
            self.assertTrue(strip.read_text())


if __name__ == '__main__':
    unittest.main()
