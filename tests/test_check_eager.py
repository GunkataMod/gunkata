"""tools/check_eager.py: the eager player's actions and the gaps between them."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import check_eager  # noqa: E402


def enemy(i, due, appear, hits=1, x=3.0, ahead=10.0, kind='enemy'):
    return dict(id=i, kind=kind, etype='grunt', hits=hits, t_due=due, t_appear=appear,
                x_due=x, y_due=0.0, ahead_due=ahead)


class EagerPlayer(unittest.TestCase):
    def test_shoots_on_sight_one_at_a_time(self):
        acts = check_eager.actions([enemy('a', 5.0, 1.0), enemy('b', 5.0, 1.0, hits=2)])
        times = [round(t, 2) for t, kind, _ in acts if kind == 'shot']
        self.assertEqual(times, [1.25, 1.5])

    def test_punch_targets_wait_for_their_beat(self):
        acts = check_eager.actions([enemy('g', 6.0, 4.0, kind='guard'),
                                    enemy('close', 7.0, 5.0, x=0.2, ahead=1.0)])
        self.assertEqual([(t, k) for t, k, _ in acts], [(6.0, 'punch'), (7.0, 'punch')])

    def test_eyes_clear_time_overrides_appearance(self):
        acts = check_eager.actions([enemy('a', 5.0, 1.0)], clear={'a': 3.0})
        self.assertAlmostEqual(acts[0][0], 3.25)

    def test_gap_after_a_row_is_found_and_classed(self):
        events = [enemy(f'r{i}', 10.0, 8.0) for i in range(4)]
        events.append(dict(id='o', kind='obstacle', otype='Sidestep', t_contact=14.0))
        acts = check_eager.actions(events)
        found = check_eager.gaps(acts, gap=1.9, loudness_at=lambda t0, t1: 'loud')
        self.assertEqual(len(found), 1)
        t0, t1, cls, _, after = found[0]
        self.assertEqual(cls, 'loud')
        self.assertAlmostEqual(t1, 14.0)
        self.assertTrue(after.startswith('dodge'))

    def test_short_gaps_are_not_listed(self):
        acts = check_eager.actions([enemy('a', 2.0, 1.0), enemy('b', 3.0, 2.5)])
        self.assertEqual(check_eager.gaps(acts, gap=1.9), [])


if __name__ == '__main__':
    unittest.main()
