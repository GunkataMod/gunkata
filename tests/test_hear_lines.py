"""tools/hear_lines.py on synthetic audio: note starts by new pitch, not by loudness."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import hear_lines as HL  # noqa: E402

SR = HL.SR


def tone(freq, seconds, attack=0.01, level=0.3):
    t = np.arange(int(seconds * SR)) / SR
    x = sum(np.sin(2 * np.pi * freq * h * t) / h for h in (1, 2, 3))
    env = np.minimum(1.0, t / attack) * np.minimum(1.0, (seconds - t) / 0.02)
    return (level * x * env).astype(np.float32)


def place(n, items):
    y = np.zeros(n, dtype=np.float32)
    for start, x in items:
        i = int(start * SR)
        y[i:i + len(x)] += x[:n - i]
    return y


def near(notes, t, tol=0.035, strength=0.3):
    return [n for n in notes if abs(n['time'] - t) <= tol and n['strength'] >= strength]


class Lines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        n = 16 * SR
        # the lead: four notes, the second and third LEGATO (no gap, no louder: only the pitch changes),
        # then a long held note that swells slowly at 7.5 s (not a note), then silence from 10 s
        held = tone(294, 4.0)
        t = np.arange(len(held)) / SR
        held *= (1 + 0.8 * np.clip((t - 2.0) / 1.0, 0, 1)).astype(np.float32)        # the swell, over a second
        cls.lead_times = [1.0, 1.5, 2.0, 3.0, 5.5]
        lead = place(n, [(1.0, tone(220, 0.5)), (1.5, tone(262, 0.5)), (2.0, tone(330, 0.9)),
                         (3.0, tone(392, 0.4, attack=0.06, level=0.12)),              # a soft note
                         (5.5, held)])
        rng = np.random.default_rng(1)
        click = (rng.standard_normal(int(0.03 * SR)) * np.exp(-np.arange(int(0.03 * SR)) / 150)).astype(np.float32) * 0.5
        cls.drum_times = [10.0 + 0.25 * i for i in range(24)]
        drums = place(n, [(t0, click) for t0 in cls.drum_times])
        cls.layers = {'mix': lead + drums, 'other': lead, 'drums': drums}
        cls.rep = HL.analyse(cls.layers, bpm=120, offset=0.0, downbeat=0, bars=2)

    def test_every_note_start_is_found_including_legato_and_soft(self):
        for t in self.lead_times:
            self.assertTrue(near(self.rep['notes']['other'], t, strength=0.12), 'no note near %.2f s' % t)
        soft = near(self.rep['notes']['other'], 3.0, strength=0.12)[0]
        self.assertLess(soft['strength'], near(self.rep['notes']['other'], 2.0)[0]['strength'])    # graded

    def test_a_swell_of_a_held_note_is_not_a_note(self):
        inside = [n for n in self.rep['notes']['other'] if 5.7 < n['time'] < 9.8]
        self.assertEqual(inside, [], 'notes reported inside a held note: %r' % inside)

    def test_timing_is_within_thirty_milliseconds(self):
        for t in (1.0, 1.5, 2.0, 5.5):
            n = near(self.rep['notes']['other'], t)[0]
            self.assertLess(abs(n['time'] - t), 0.03)
        for t in self.drum_times:
            self.assertTrue(near(self.rep['notes']['drums'], t, tol=0.03))

    def test_passages_follow_the_layer_that_plays(self):
        by = {p['label']: p for p in self.rep['passages']}
        self.assertEqual(by['bars 1-2']['follows'], 'other')            # 0-4 s: the lead alone
        self.assertEqual(by['bars 7-8']['follows'], 'drums')            # 12-16 s: drums alone
        self.assertEqual(by['bars 5-6']['layers']['other']['notes'], 0)  # 8-12 s: the held note ends; no new note

    def test_a_loud_held_line_is_flagged_for_the_ear(self):
        asks = ' '.join(q['ask'] for q in self.rep['questions'] if q['start'] < 8.0 and q['end'] > 4.0)
        self.assertIn('held', asks)

    def test_change_point_where_the_drums_enter(self):
        self.assertTrue(any(abs(c['time'] - 10.0) <= 2.0 for c in self.rep['change_points']), self.rep['change_points'])

    def test_picture_and_markdown(self):
        with tempfile.TemporaryDirectory() as d:
            marks = HL.draw(self.rep, ['other', 'mix'], 0.5, 4.5, Path(d) / 'p.png')
            self.assertTrue((Path(d) / 'p.png').stat().st_size > 5000)
            self.assertGreaterEqual(len(marks), 4)
        text = HL.markdown({k: v for k, v in self.rep.items() if not k.startswith('_')})
        self.assertIn('| bars 1-2 |', text)


if __name__ == '__main__':
    unittest.main()
