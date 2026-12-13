"""Fates 15b. Check the authored contacts before export, including rows marked as a peak braid.

The candidate uses the player's approved phrases. These regressions keep the precise recovery
constraints visible. Only the assembled level can establish the view at a contact.
"""
from collections import Counter
import unittest

from gunkata.design.load import load_design
from gunkata.levels.fates_rework import DESIGN, adjusted_design


class FatesContactTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        design = adjusted_design(load_design(DESIGN))
        cls.actors = [r for r in design.rows if r['kind'] == 'enemy']
        cls.dodges = [r for r in design.rows if r['kind'] == 'obstacle']
        cls.adjacent = []
        for obstacle in cls.dodges:
            for actor in cls.actors:
                delta = round(actor['t'] - obstacle['t'], 3)
                if -.70 <= delta < 1:
                    cls.adjacent.append((actor, obstacle, delta))

    def test_contact_counts_distinguish_one_swing_from_multiple_targets(self):
        self.assertEqual(len(self.actors), 204)
        self.assertEqual(len(self.dodges), 80)
        self.assertEqual(len({r['t'] for r in self.actors + self.dodges}), 279)
        times = Counter(row['t'] for row in self.actors)
        self.assertEqual({t: n for t, n in times.items() if n > 1},
                         {113.4: 2, 137.19: 3, 188.59: 3})

    def test_every_fast_exit_stays_on_the_open_side_including_peak_rows(self):
        quick = []
        for actor, obstacle, delta in self.adjacent:
            if actor['role'] != 'shoot' or not 0 <= delta < .32:
                continue
            quick.append(actor['t'])
            with self.subTest(at=actor['t']):
                self.assertEqual(obstacle['what'], 'pillar')
                side = {'L': -1, 'R': 1}[obstacle['lean_to']]
                self.assertGreater(actor['x'] * side, .8)
                self.assertGreaterEqual(delta, .10)
                self.assertEqual(actor['what'], 'grunt')
                if actor['t'] != 63.93:  # the short interruption before the bar
                    self.assertGreaterEqual(actor['ahead'], 6)
        self.assertEqual(len(quick), 16)

    def test_count_both_obstacles_at_each_tight_transfer(self):
        shots = Counter()
        before = set()
        for actor, obstacle, delta in self.adjacent:
            if actor['role'] == 'shoot':
                shots[actor['t']] += 1
                if obstacle['what'] == 'duck':
                    self.assertLessEqual(actor['y'], .3, actor['t'])
            elif delta < 0:
                before.add((actor['t'], obstacle['t']))
                self.assertLessEqual(delta, -.35)
            else:
                self.assertGreaterEqual(delta, .35)
        self.assertEqual(Counter(shots.values()), {1: 44, 2: 6})
        self.assertEqual(before, {(51.49, 51.99), (57.98, 58.4), (137.61, 137.98),
                                  (139.24, 139.65), (143.28, 143.78), (155.12, 155.53)})

    def test_added_notes_do_not_cross_the_pillar_or_acquire_new_conflicts(self):
        six = {85.16, 88.4, 138.38, 175.14, 177.43, 184.76}
        self.assertEqual(Counter(r['t'] for r in self.actors if r['t'] in six), Counter(six))
        pairs = []
        for actor, obstacle, delta in self.adjacent:
            if actor['t'] not in six:
                continue
            self.assertEqual(obstacle['what'], 'pillar')
            self.assertEqual(actor['role'], 'shoot')
            self.assertGreaterEqual(actor['ahead'], 7.5)
            self.assertEqual('R' if actor['x'] > 0 else 'L', obstacle['lean_to'])
            pairs.append((actor['t'], delta))
        self.assertCountEqual(pairs, [(85.16, .18), (88.40, .13), (138.38, .40),
                                      (177.43, -.55), (184.76, .21)])
