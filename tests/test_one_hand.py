"""One-hand timing and Hard chart extraction."""
import sequence_fixture  # noqa: F401
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from test_export import ogg_identification_fixture
from gunkata.chartkit import Chart
from gunkata.export import build_scene
from tools import one_hand


def fixture(path, audio=None):
    """Write a tiny level with a synthetic Hard chart."""
    chart = Chart(120, 0, 6)
    chart.phrase(4, 'n0 t+1 s- |L')
    draft = chart.draft([('Steady', 0, 6)])
    path.write_bytes(build_scene(draft, title='Fixture', audio=audio or ogg_identification_fixture(6),
                                 difficulty='Hard'))
    return path


class OneHandTests(unittest.TestCase):
    def test_heavy_can_pass_fast_and_fail_slow(self):
        acts = [one_hand.Act(1, 'shoot', 1, 0, 'single'), one_hand.Act(1.5, 'shoot', 4, 0, 'heavy')]
        result = one_hand.compare(acts, slow=.25)
        self.assertEqual([r['act'].label for r in result['only_fast_passes']], ['heavy'])
        self.assertFalse(one_hand.problems(result['fast']))

    def test_punch_is_delayed_by_a_pull_and_dodge(self):
        acts = [one_hand.Act(1, 'shoot', 1, 0, 'shot'), one_hand.Act(1.2, 'punch', 1, 0, 'punch')]
        self.assertAlmostEqual(one_hand.schedule(acts, .25)[1]['done'], 1.3)
        acts.append(one_hand.Act(1.4, 'dodge', 1, 0, 'wall'))
        self.assertAlmostEqual(one_hand.schedule(acts, .25)[1]['done'], 1.7)

    def test_zip_and_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            path = fixture(Path(temp) / 'level.zip')
            acts = one_hand.acts_from_zip(path)
            self.assertEqual({(a.kind, a.hits) for a in acts}, {('shoot', 1), ('shoot', 2),
                                                                ('punch', 1), ('dodge', 1)})
            result = subprocess.run([sys.executable, 'tools/one_hand.py', str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('One-hand body model: measured profile', result.stdout)
            simple = subprocess.run([sys.executable, 'tools/one_hand.py', str(path), '--simple'],
                                    capture_output=True, text=True)
            self.assertEqual(simple.returncode, 0, simple.stderr)
            self.assertIn('passes only at a fast double-tap', simple.stdout)

    def test_measured_flags_and_legacy(self):
        calibration = {'one_hand': {'slack_flag_s': -.45,
                                   'rate_per_min_builtin': {'p10': 1, 'median': 2, 'p90': 3},
                                   'rate_per_min_reference_levels': {'p10': 1, 'median': 2, 'p90': 3}}}
        shots = [{'type': 'shot', 't': 1, 'hits': 4, 'aim_slack': -.46, 'aim_travel': 100},
                 {'type': 'shot', 't': 2, 'hits': 1, 'aim_slack': -.44, 'aim_travel': 10}]
        chart = {'duration': 60, 'grid': one_hand.pack.chart_grid(120, 0, 60), 'music': {}}
        with mock.patch.object(one_hand.reference, 'load', return_value=calibration):
            with mock.patch.object(one_hand.skeleton, 'analyse', return_value={'score': shots}):
                text, flagged = one_hand.body_report(chart)
                self.assertTrue(flagged)
                self.assertIn('FLAGGED moments: 1', text)
                self.assertIn('FLAGGED level: no', text)
                shots.pop(0)
                text, flagged = one_hand.body_report(chart)
                self.assertFalse(flagged)
                self.assertIn('FLAGGED moments: 0', text)
                chart['duration'] = 10
                text, flagged = one_hand.body_report(chart)
                self.assertTrue(flagged)
                self.assertIn('FLAGGED level: yes', text)
                with mock.patch.object(one_hand.pack, 'from_zip', return_value=chart):
                    with mock.patch.object(sys, 'argv', ['one_hand', 'level.zip', '--strict']):
                        with mock.patch('builtins.print'):
                            self.assertEqual(one_hand.main(), 1)
                text, flagged = one_hand.body_report(chart, legacy=True)
                self.assertFalse(flagged)
                self.assertIn('Thresholds belong to the measured profile', text)


if __name__ == '__main__':
    unittest.main()
