"""tools/check_duck_window.py on synthetic events: a man due under a duck is listed, the punch after it is allowed."""
import sys
import unittest

sys.path.insert(0, "tools")
import check_duck_window as cdw                      # noqa: E402


def obstacle(t, otype='duck_deep', placement='Center', gate=False):
    return {'id': f'o{t}', 'kind': 'obstacle', 'otype': otype, 'placement': placement, 't': t, 't_contact': t,
            'gate': gate}


def foe(due, kind='enemy', x=2.0, ahead=8.0):
    return {'id': f'e{due}', 'kind': kind, 'etype': 'Shield' if kind == 'guard' else 'Normal', 'seq': 'S',
            't_due': due, 'x_due': x, 'y_due': 0.0, 'ahead_due': ahead}


class DuckWindowTest(unittest.TestCase):
    def test_man_under_duck_listed(self):
        rows = cdw.dodge_window_men([obstacle(10), foe(10.2), foe(12)])
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0][7])

    def test_guard_after_duck_allowed(self):
        rows = cdw.dodge_window_men([obstacle(10), foe(10.5, kind='guard')])
        self.assertTrue(rows[0][7])

    def test_gate_not_read_but_lean_pillar_is(self):
        self.assertEqual(cdw.dodge_window_men([obstacle(10, 'pillar', 'Left', gate=True), foe(10.1)]), [])
        rows = cdw.dodge_window_men([obstacle(10, 'pillar', 'Left'), foe(10.1)])
        self.assertEqual(rows[0][1], 'pillar Left')


if __name__ == "__main__":
    unittest.main()
