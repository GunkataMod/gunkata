"""tools/feel_check.py: the tens' numbers on synthetic charts, and the reference holds aggregates only."""
import json
import unittest

from tools import chart_patterns as cp
from tools import feel_check as fc


def official(rows, bpm=120.0, length=120.0):
    unit = 60 / bpm
    beats = [{'time': beat * unit, 'beat': beat, 'targets': targets, 'obstacles': obstacles, 'dynamicObstacles': []}
             for beat, targets, obstacles in rows]
    return {'meta': {'tempoSections': [{'bpm': bpm}], 'songLength': length, 'trackName': 'synthetic'}, 'beats': beats}


def enemy(col, row=0, kind='Normal', seq='__DefaultEnemySequence', dist='Middle'):
    return {'enemyType': kind, 'placement': [col, row], 'offset': [0.0, 0.0, 0.0, 0, 1, 0, 0], 'distance': dist,
            'sequence': seq, 'isShielded': False}


def pillar(where):
    return {'type': 'Sidestep', 'placement': where}


DUCK = {'type': 'LimboTall', 'placement': 'Center'}


def measure(rows, music=None, bpm=120.0):
    events, _ = cp.read_official(official(rows, bpm))
    grid = cp.Grid.regular(bpm, 0.0, 120.0)
    return fc.measure(events, grid, music)


class FeelCheckTest(unittest.TestCase):
    def test_a_target_on_the_lean_and_a_compound_dodge(self):
        # beat 16: a pillar on the right (the body goes left) with a Near enemy on the left: two verbs at once.
        # beat 18: a pillar and a shallow bar together: a compound dodge. beat 20: a lone pillar.
        rows = [(16, [enemy(-1, dist='Near')], [pillar('Right')]), (18, [], [pillar('Left'), DUCK]),
                (20, [], [pillar('Right')])]
        m = measure(rows)
        self.assertAlmostEqual(m['dodges carrying an enemy %'], 100 / 4)       # one of four obstacle events
        self.assertAlmostEqual(m['compound dodges %'], 100 / 3)                # one of three dodge moments
        self.assertAlmostEqual(m['two verbs on one moment %'], 100 / 3)
        self.assertEqual(m['Near enemies %'], 100)

    def test_obstacles_on_whole_beats(self):
        m = measure([(16, [], [pillar("Left")]), (17.5, [], [DUCK])])
        self.assertEqual(m["obstacles on whole beats %"], 50)

    def test_lean_shots_body_side_and_across(self):
        # pillar right: the body goes left. A shot on the left follows the body, one on the right goes across it.
        rows = [(16, [enemy(-1)], [pillar('Right')]), (20, [enemy(1)], [pillar('Right')]),
                (24, [enemy(-1)], [pillar('Right')]), (28, [enemy(1)], [pillar('Right')])]
        m = measure(rows)
        self.assertEqual(m['lean-shots on the body side %'], 50)
        self.assertEqual(m['lean-shots across the body %'], 50)

    def test_dodge_chains_and_a_repeated_cell(self):
        # The same bar four times: a lean on each beat, left and right in turn.
        rows = []
        for bar in range(4):
            for beat in range(4):
                rows.append((16 + 4 * bar + beat, [], [pillar('Left' if beat % 2 else 'Right')]))
        m = measure(rows)
        self.assertEqual(m['dodges in chains %'], 100)
        self.assertEqual(m['bars in a repeated cell %'], 100)
        self.assertEqual(m['sides alternate %'], 100)

    def test_loud_and_quiet_bars_and_drum_hits(self):
        # Bar 4 (beats 16-19) is loud and holds two dodges; bar 6 (beats 24-27) is quiet and holds one.
        rows = [(16, [], [pillar('Left')]), (18, [], [pillar('Right')]), (24, [], [pillar('Left')]), (30, [enemy(0)], [])]
        levels = [None] * 10
        levels[4], levels[5], levels[6], levels[7] = -1.0, -5.0, -12.0, -5.0
        hits = [16 * .5, 24 * .5 + .2]               # a drum hit on the first dodge only (the other is 0.2 s away)
        m = measure(rows, {'bar_levels': levels, 'drum_times': hits})
        self.assertEqual(m['body moves per loud bar'], 2)
        self.assertEqual(m['body moves per quiet bar'], 1)
        self.assertAlmostEqual(m['moves on a drum hit %'], 100 / 3)

    def test_rhythm_repeats_with_the_music(self):
        rows = [(16, [enemy(-1)], []), (18, [enemy(1)], []), (32, [enemy(-1)], []), (34, [enemy(1)], []),
                (48, [enemy(0)], []), (49, [enemy(0)], [])]
        repeat_of = [[None, None]] * 16
        repeat_of = [list(r) for r in repeat_of]
        repeat_of[8] = [4, .9]            # bar 8 (beat 32) repeats bar 4: the chart repeats its rhythm
        repeat_of[12] = [8, .9]           # bar 12 repeats bar 8: the chart does not
        repeat_of[13] = [4, .9]
        for i in range(14, 16):
            repeat_of[i] = [4, .5]
        # Six pairs are needed before the number is given: repeat the first figure further on.
        rows += [(64 + 16 * k, [enemy(-1)], []) for k in range(4)] + [(66 + 16 * k, [enemy(1)], []) for k in range(4)]
        repeat_of += [[4, .9] if i % 4 == 0 else [None, None] for i in range(16, 32)]
        m = measure(rows, {'repeat_of': repeat_of})
        self.assertIn('rhythm repeats with the music %', m)
        self.assertGreater(m['rhythm repeats with the music %'], 50)

    def test_the_reference_holds_aggregates_only(self):
        ref = fc.load_reference()
        if ref is None:
            self.skipTest('no reference written')
        self.assertEqual(set(ref), {'charts', 'tens', 'rated', 'numbers'})
        for key, row in ref['numbers'].items():
            self.assertIn(key, fc.LEGEND)
            self.assertLessEqual(set(row), {'charts', 'p10', 'median', 'p90', 'tens_min', 'tens_median', 'tens_max',
                                            'rated_median'})
        self.assertNotIn('beats', json.dumps(ref))

    def test_report_flags_numbers_outside_the_tens(self):
        ref = {'numbers': {'dodges/min': {'charts': 43, 'p10': 3, 'median': 12, 'p90': 30, 'tens_min': 13,
                                          'tens_median': 20, 'tens_max': 24, 'rated_median': 21},
                           'shots/min': {'charts': 43, 'p10': 55, 'median': 68, 'p90': 80, 'tens_min': 27,
                                         'tens_median': 56, 'tens_max': 72, 'rated_median': 57}}}
        text = fc.report('x', {'dodges/min': 5.0, 'shots/min': 90.0}, ref)
        self.assertTrue(any(line.startswith('< dodges/min') for line in text.splitlines()))
        self.assertTrue(any(line.startswith('> shots/min') for line in text.splitlines()))


if __name__ == '__main__':
    unittest.main()
