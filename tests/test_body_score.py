"""Synthetic checks of scoring and its local reference."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from gunkata.body import pack, score
from test_body_skeleton import enemy


def chart(n):
    return {'id': str(n), 'origin': 'synthetic', 'duration': 24,
            'grid': pack.chart_grid(120, 0, 24), 'music': pack.music_fields(None),
            'events': [enemy(str(i), 2 + i * 12 / n) for i in range(n)]}


def reference_data():
    pct = {'10': 0, '25': .2, '50': .5, '90': 1}
    return {'schema': 'gunkata.reference.body_score/1',
            'reference': {'exertion': {'mean': {k: 1 for k in score.COMPONENTS},
                                      'effector_weights': {'gun': 1, 'torso': 0, 'arm': 0},
                                      'fav_by_class': {k: [0, 1] for k in ('quiet', 'mid', 'loud')},
                                      'fav_pct': {'loud': pct}},
                          'loudness': {'quiet_below': -5, 'loud_above': -2},
                          'likeness_builtin_cv': pct, 'likeness_fav_cv': pct,
                          'flag_rates_pm': {}, 'dodge_slack_fav': {'bow': {'2': 0}},
                          'dodge_to_whip_fav': {'5': 0},
                          'level': {'fav': {'loud_below_p10': pct, 'loud_median': pct},
                                    'arc_rho': {'fav': pct}, 'loudest_in_top_quarter': {'fav': pct}}},
            'model': {'features': ['act_per_bar'],
                      'models': {'__all__': {'mu': [1], 'sd': [1], 'w': [1, 0]}}}}


class ScoreTests(unittest.TestCase):
    def test_aim_effort_by_profile(self):
        previous = score.S.profile()
        self.addCleanup(score.set_profile, previous)
        result = {'score': [{'type': 'shot', 't': 1, 'hits': 1, 'aim_travel': 100}],
                  'trace': {'dt': .1, 'x': [0] * 30, 'y': [0] * 30}}
        score.set_profile('measured')
        counts = score.effort_counts(result, 0, 2, {})
        self.assertAlmostEqual(counts['aim_torso_deg'], .9 * (100 - 15))
        self.assertIn('aim_torso_deg', score.EFFECTORS['torso'])
        score.set_profile('legacy')
        counts = score.effort_counts(result, 0, 2, {})
        self.assertNotIn('aim_torso_deg', counts)
        self.assertNotIn('aim_gun_deg', counts)

    def test_missing_reference_is_clear(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, GUNKATA_STUDY_DIR=folder):
            with patch.object(score.reference, 'load', side_effect=FileNotFoundError):
                with self.assertRaisesRegex(FileNotFoundError, 'scorer needs reference windows'):
                    score.score_pack(chart(8))

    def test_local_reference_and_ranking(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, GUNKATA_STUDY_DIR=folder):
            path = Path(folder) / 'reference' / 'body_score.json'
            path.parent.mkdir()
            path.write_text(json.dumps(reference_data()))
            better = score.score_pack(chart(16))
            worse = score.score_pack(chart(4))
            self.assertTrue({'id', 'song', 'origin', 'active_bars', 'minutes', 'hard_faults', 'flag_excess',
                             'effort', 'windows', 'likeness', 'bodies', 'reference_rates', 'seconds'} <= better.keys())
            self.assertGreater(better['likeness']['likeness'], worse['likeness']['likeness'])
            self.assertTrue(better['windows'])

    def test_short_coda_is_kept_and_marked_partial(self):
        """The window holding the last action is kept when under half of it is inside the span."""
        class Grid:
            bpb = 4
            def pos(self, t): return int(t // 2), 0
            def bar_t(self, bar): return bar * 2.0
            def beat_len(self, t): return .5
            def db(self, bar): return -6.0
        res = {'score': [{'type': 'shot', 't': t} for t in (1.0, 17.0, 33.0)]}   # bars 0, 8 and 16
        wins = score.windows(None, res, Grid())
        self.assertEqual([(w['bar0'], w['partial']) for w in wins], [(0, False), (8, False), (16, True)])
        res = {'score': [{'type': 'shot', 't': t} for t in (1.0, 17.0, 25.0)]}   # ends 4 bars into a window
        self.assertEqual([w['partial'] for w in score.windows(None, res, Grid())], [False, False])


if __name__ == '__main__':
    unittest.main()
