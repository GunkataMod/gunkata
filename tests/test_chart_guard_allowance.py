"""Chart.allowed_guard_pairs: empty by default; an un-tagged pair of shield guards under the limit is still refused."""
import unittest

from gunkata.chartkit import Chart


def _chart(pairs=()):
    chart = Chart(120, 0.2, 20.0)
    chart.shield(4)
    chart.shield(4.5)           # 0.25 s later: under the 0.28 s limit
    if pairs:
        chart.allowed_guard_pairs = pairs
    return chart


class GuardAllowanceTests(unittest.TestCase):
    def test_empty_by_default(self):
        self.assertEqual(Chart.allowed_guard_pairs, ())
        self.assertEqual(Chart(120, 0.2, 20.0).allowed_guard_pairs, ())

    def test_untagged_pair_is_refused(self):
        _, problems = _chart().report()
        self.assertTrue(any('shield guards' in p for p in problems), problems)

    def test_listed_pair_is_allowed_and_others_still_refused(self):
        chart = _chart()
        times = sorted(chart.rows)
        pair = (times[0], times[1])
        chart.allowed_guard_pairs = (pair,)
        _, problems = chart.report()
        self.assertFalse(any('shield guards' in p for p in problems), problems)
        other = Chart(120, 0.2, 20.0)
        other.allowed_guard_pairs = ((1.0, 2.0),)
        other.shield(4)
        other.shield(4.5)
        _, problems = other.report()
        self.assertTrue(any('shield guards' in p for p in problems), problems)



class CrowdingAllowanceTests(unittest.TestCase):
    def test_empty_by_default(self):
        self.assertEqual(Chart.allowed_crowding, ())


if __name__ == '__main__':
    unittest.main()
