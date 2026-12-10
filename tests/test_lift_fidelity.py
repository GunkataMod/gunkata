"""tools/lift_fidelity.py on synthetic pack charts: a copy scores ~100, a mirrored and shifted copy high, an unrelated
passage low; the baseline verdicts."""
import random
import sys
import unittest

sys.path.insert(0, "tools")
import lift_fidelity as lf                            # noqa: E402

BPM = 120.0


def enemy(beat, x, ahead=10.0, hits=1, kind='enemy', arrival='pops_in'):
    t = beat * 60 / BPM
    return {'kind': kind, 'beat_due': beat, 't_due': t, 'x_due': x, 'y_due': 0.0, 'ahead_due': ahead, 'hits': hits,
            'arrival': arrival, 'seq': 'BeatSpawn_Stationary', 'run_m': 0.0}


def chart(events, beats=200):
    return {'grid': {'bpm': BPM, 'beat_times': [b * 60 / BPM for b in range(beats)],
                     'bars': [{'bar': b // 4, 'beat': b, 't': b * 60 / BPM} for b in range(0, beats, 4)]},
            'events': events}


def source_events():
    ev = []
    for b in range(0, 24, 2):
        ev.append(enemy(b, -3.0 if b % 4 else 3.0, ahead=8 + b % 5, hits=2 if b % 6 == 0 else 1))
    ev += [enemy(9, -2.5), enemy(9, 2.5)]                     # a mirrored pair, due together
    ev.append(enemy(13, 0.2, kind='guard', arrival='runs_in'))
    ev.append({'kind': 'obstacle', 'beat': 15.0, 't': 7.5, 'otype': 'duck_deep'})
    return ev


def random_events(seed, n=15):
    r = random.Random(seed)
    return [enemy(r.randrange(0, 96) / 4, r.choice([-4, -1.5, 0, 1.5, 4]), ahead=r.uniform(4, 20),
                  hits=r.choice([1, 1, 2, 4])) for _ in range(n)]


class LiftTest(unittest.TestCase):
    def setUp(self):
        self.S, self.SO = lf.items(chart(source_events()), 0, 24)

    def test_copy_scores_full(self):
        F, POS, comp, shift, mirror = lf.best_alignment(self.S, self.SO, self.S, self.SO, 24, 24)
        self.assertGreater(F, 99)
        self.assertEqual((shift, mirror), (0, 1))
        self.assertIn('G', comp)
        self.assertIn('P', comp)
        self.assertIn('O', comp)

    def test_mirrored_shifted_copy_scores_high(self):
        T, TO = lf.control_items(self.S, self.SO, shift=2.0, scale=.8)
        F, POS, _, shift, mirror = lf.best_alignment(self.S, self.SO, T, TO, 24, 26)
        self.assertGreater(F, 95)
        self.assertGreater(POS, 95)
        self.assertEqual((shift, mirror), (2.0, -1))

    def test_shifted_part_found_inside_longer_level(self):
        level = chart([dict(e, beat_due=e['beat_due'] + 40 if 'beat_due' in e else None,
                            beat=e.get('beat', 0) + 40) for e in source_events()])
        T, TO = lf.items(level, 36, 32)
        F, _, _, shift, _ = lf.best_alignment(self.S, self.SO, T, TO, 24, 32)
        self.assertGreater(F, 99)
        self.assertEqual(shift, 4.0)

    def test_unrelated_passage_scores_low(self):
        T, TO = lf.items(chart(random_events(3)), 0, 24)
        F, _, _, _, _ = lf.best_alignment(self.S, self.SO, T, TO, 24, 24)
        self.assertLess(F, 60)

    def test_baseline_and_verdict(self):
        charts = [chart(random_events(s, 60)) for s in range(4)]
        base = lf.baseline_scores(charts, len(self.S), 24, self.S, self.SO, 24, count=10, seed=7)
        self.assertTrue(base)
        self.assertEqual(lf.verdict(100.0, base), 'REAL LIFT')
        self.assertEqual(lf.verdict(min(base) - 1, base), 'NAME ONLY')
        self.assertEqual(lf.verdict(70, [50, 55, 60, 75]), 'LOOSE')
        self.assertIsNone(lf.verdict(70, []))


if __name__ == "__main__":
    unittest.main()
