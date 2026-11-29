import unittest

from gunkata.generate import DraftError, plan


class DraftTests(unittest.TestCase):
    def test_composes_on_grid_and_leaves_room_around_movements(self):
        result = plan(bpm=240, duration=64, profile='intervals', seed=42, offset=0.13, density=1.35)
        self.assertTrue(all(result['counts'].values()))
        self.assertIn('Recovery', [phase['name'] for phase in result['phases']])
        movements, targets, sides = [], [], []
        for event in result['events']:
            time = event['time']
            self.assertAlmostEqual(time, 0.13 + event['beat'] * 60 / 240)
            self.assertGreaterEqual(time, 1.5)
            self.assertLessEqual(time, 64 - 1.25)
            if event['kind'] == 'target':
                targets.append(time)
            else:
                movements.append(time)
                if event['kind'] == 'sidestep':
                    sides.append(event['lane'])
                phase, = [phase for phase in result['phases'] if phase['start'] <= time < phase['end']]
                self.assertEqual(phase['name'], 'Push')
        self.assertTrue(all(abs(a - b) > 0.8 - 1e-7 for a in targets for b in movements))
        self.assertTrue(all(b - a >= 2.5 - 1e-7 for a, b in zip(movements, movements[1:])))
        self.assertTrue(all(a != b for a, b in zip(sides, sides[1:])))

    def test_seed_reproduces_choreography(self):
        settings = {'bpm': 112, 'duration': 45, 'profile': 'legs', 'seed': 100}
        self.assertEqual(plan(**settings), plan(**settings))
        original_events = plan(**settings)['events']
        settings['seed'] += 1
        self.assertNotEqual(original_events, plan(**settings)['events'])

    def test_invalid_beat_grid_rejected(self):
        with self.assertRaises(DraftError):
            plan(bpm=120, duration=45, offset=0.5)
        with self.assertRaises(DraftError):
            plan(bpm=float('nan'), duration=45)
