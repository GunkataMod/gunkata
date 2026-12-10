"""tools/check_multihit_view.py on synthetic events: in-view time, the never-firing exception and a crowded brute."""
import sys
import unittest

sys.path.insert(0, "tools")
import check_multihit_view as cmv                    # noqa: E402


def foe(i, due, visible, hits, fires=True, kind='enemy'):
    return {'id': f'e{i}', 'kind': kind, 'etype': 'Tough', 'seq': 'Run', 'hits': hits, 't_due': due,
            't_visible': visible, 't_first_fire': due - .2 if fires else None}


class MultiHitTest(unittest.TestCase):
    def test_short_two_hit_fails(self):
        rows = cmv.multihit_rows([foe(0, 10, 9.5, 2)])
        self.assertTrue(rows[0]['short'] and rows[0]['bad'])
        self.assertFalse(cmv.multihit_rows([foe(0, 10, 9.0, 2)])[0]['bad'])

    def test_never_firing_is_listed_not_failed(self):
        rows = cmv.multihit_rows([foe(0, 10, 9.9, 4, fires=False)])
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['silent'] and rows[0]['short'])
        self.assertFalse(rows[0]['bad'])

    def test_brute_needs_company_outside_window(self):
        events = [foe(0, 10, 8, 4), foe(1, 10.5, 9, 1)]
        self.assertTrue(cmv.multihit_rows(events)[0]['bad'])
        self.assertEqual(cmv.multihit_rows(events)[0]['crowd'], [10.5])
        self.assertFalse(cmv.multihit_rows(events, alone=.4)[0]['bad'])
        self.assertFalse(cmv.multihit_rows([foe(0, 10, 8, 4), foe(1, 10.7, 9, 1)])[0]['bad'])

    def test_guards_and_obstacles_ignored(self):
        events = [foe(0, 10, 9.9, 2, kind='guard'), {'id': 'o0', 'kind': 'obstacle', 't': 10}, foe(1, 5, 9.9, 1)]
        self.assertEqual(cmv.multihit_rows(events), [])


if __name__ == "__main__":
    unittest.main()
