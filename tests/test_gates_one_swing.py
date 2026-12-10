"""R1a: a pair of shield guards under 0.35 s apart passes only as a declared one-swing pair; every other case fails."""
import unittest

from gunkata.gates import rules as RU


def guard(t, x=0.3, ahead=1.0):
    return {'kind': 'guard', 'etype': 'Shield', 't_due': t, 'x_due': x, 'ahead_due': ahead, 'hits': 1}


def r1a(events, declared):
    gates = RU.play_rules({'events': events}, None, 0.5, declared)
    return next(g for g in gates if g['id'] == 'R1a')


PAIR = [guard(10.0, -0.3), guard(10.25, 0.3)]


class OneSwingTests(unittest.TestCase):
    def test_declared_pair_passes_and_is_named(self):
        g = r1a(PAIR, [(10.0, 10.25)])
        self.assertEqual(g['status'], 'PASS')
        self.assertIn('1 one-swing pairs allowed', g['detail'])

    def test_undeclared_pair_fails(self):
        self.assertEqual(r1a(PAIR, [])['status'], 'FAIL')
        self.assertEqual(r1a(PAIR, [(20.0, 20.25)])['status'], 'FAIL')

    def test_gap_over_limit_fails(self):
        g = r1a([guard(10.0, -0.3), guard(10.33, 0.3)], [(10.0, 10.33)])
        self.assertEqual(g['status'], 'FAIL')

    def test_too_far_sideways_fails(self):
        g = r1a([guard(10.0, -0.5), guard(10.25, 0.5)], [(10.0, 10.25)])      # 1.0 m apart
        self.assertEqual(g['status'], 'FAIL')

    def test_too_far_in_depth_fails(self):
        g = r1a([guard(10.0, -0.3, 0.7), guard(10.25, 0.3, 1.2)], [(10.0, 10.25)])
        self.assertEqual(g['status'], 'FAIL')

    def test_not_in_reach_fails(self):
        g = r1a([guard(10.0, -0.3, 2.0), guard(10.25, 0.3, 2.0)], [(10.0, 10.25)])
        self.assertEqual(g['status'], 'FAIL')

    def test_a_third_strike_close_fails(self):
        g = r1a(PAIR + [guard(10.5, 0.0)], [(10.0, 10.25)])
        self.assertEqual(g['status'], 'FAIL')
        g = r1a([guard(9.8, 0.0)] + PAIR, [(10.0, 10.25)])
        self.assertEqual(g['status'], 'FAIL')

    def test_a_non_guard_is_refused(self):
        a = {'kind': 'enemy', 'etype': 'Normal', 't_due': 10.0, 'x_due': -0.3, 'ahead_due': 1.0, 'hits': 1}
        b = {'kind': 'enemy', 'etype': 'Normal', 't_due': 10.25, 'x_due': 0.3, 'ahead_due': 1.0, 'hits': 1}
        self.assertEqual(r1a([a, b], [(10.0, 10.25)])['status'], 'FAIL')


class BruteTests(unittest.TestCase):
    def _r3(self, brute):
        neighbour = {'kind': 'enemy', 'etype': 'Normal', 't_due': 10.3, 'x_due': 3.0, 'ahead_due': 9.0, 'hits': 1}
        gates = RU.play_rules({'events': [brute, neighbour]}, None, 0.5, [])
        return next(g for g in gates if g['id'] == 'R3')

    def test_a_shot_brute_with_company_fails(self):
        brute = {'kind': 'enemy', 'etype': 'ChuckNorris', 't_due': 10.0, 'x_due': 2.8, 'ahead_due': 14.0, 'hits': 4}
        self.assertEqual(self._r3(brute)['status'], 'FAIL')

    def test_a_punched_brute_in_reach_is_not_a_shot_brute(self):
        brute = {'kind': 'enemy', 'etype': 'ChuckNorris', 't_due': 10.0, 'x_due': 0.0, 'ahead_due': 1.2, 'hits': 4}
        self.assertEqual(self._r3(brute)['status'], 'PASS')


if __name__ == '__main__':
    unittest.main()
