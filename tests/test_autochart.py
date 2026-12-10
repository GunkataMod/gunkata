"""The automatic first-draft charter, on synthetic accent maps (no audio needed)."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import json
import tempfile
import unittest
from pathlib import Path

from gunkata.autochart import draft_chart, explain, to_source
from gunkata.chartkit import Chart

BPM, OFFSET = 120, 0.2
# (bars, level in dB, sixteen-step pattern): a drumless intro, a groove, a drumless build into the
# biggest jump, the peak, a silent break, the groove again and a quiet ending.
LAYOUT = [
    (8, -9.0, 'm...m...m...m...'),
    (16, -4.0, 'K...S...K...S...'),
    (8, -9.5, 'm...m...m...m...'),
    (16, -1.5, 'K...B...K.K.B...'),
    (8, -16.0, '................'),
    (16, -4.0, 'K...S...K.m.S...'),
    (6, -15.0, 'm.......m.......'),
]


def synthetic(layout=LAYOUT, bpm=BPM, offset=OFFSET):
    unit = 60 / bpm
    bars, grid = [], []
    for count, level, pattern in layout:
        for _ in range(count):
            beat = len(bars) * 4
            bars.append({'bar': len(bars) + 1, 'beat': beat, 'time': round(offset + beat * unit, 3), 'pattern': pattern,
                         'kicks': sum(ch in 'KB' for ch in pattern), 'snares': sum(ch in 'SB' for ch in pattern),
                         'level': level, 'notes': []})
            for k, ch in enumerate(pattern):
                grid.append({'beat': beat + k / 4, 'time': round(offset + (beat + k / 4) * unit, 4),
                             'kick': .9 if ch in 'KB' else 0.0, 'snare': .8 if ch in 'SB' else 0.0,
                             'tune': .8 if ch == 'm' else 0.0})
    return {'bpm': bpm, 'offset': offset, 'drift': [], 'duration': round(offset + len(bars) * 4 * unit + 3, 3),
            'separated': True, 'bars': bars, 'grid': grid}


def bar_span(accents, index):
    start = accents['bars'][index]['time']
    return start - 1e-6, start + 4 * 60 / accents['bpm'] - 1e-6


def obstacle_times(chart):
    return [t for t, row in sorted(chart.rows.items()) if row['obstacles'] or row.get('dynamic')]


class AutoChartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.accents = synthetic()
        cls.chart = draft_chart(cls.accents, seed=1)

    def test_same_seed_same_chart_and_another_seed_differs(self):
        again = draft_chart(self.accents, seed=1)
        self.assertEqual(self.chart.beat_data(), again.beat_data())
        self.assertEqual(to_source(self.chart), to_source(again))
        self.assertEqual(explain(self.chart), explain(again))
        self.assertNotEqual(self.chart.beat_data(), draft_chart(self.accents, seed=2).beat_data())

    def test_every_draft_passes_the_chart_report(self):
        for style in ('balanced', 'melee', 'gun', 'cardio'):
            for difficulty in ('hard', 'normal', 'easy'):
                for seed in range(3):
                    chart = draft_chart(self.accents, seed=seed, style=style, difficulty=difficulty)
                    self.assertEqual(chart.report()[1], [], (style, difficulty, seed))
                    self.assertGreater(len(chart.hits), 40)
        for bpm in (86, 150, 175):
            chart = draft_chart(synthetic(bpm=bpm), seed=4, style='melee', open_sky=True)
            self.assertEqual(chart.report()[1], [], bpm)

    def test_bar_before_a_big_jump_is_thin(self):
        bars = self.accents['bars']
        jumps = [i for i in range(1, len(bars)) if bars[i]['level'] - bars[i - 1]['level'] >= 6]
        self.assertEqual(len(jumps), 2)
        for seed in range(4):
            chart = draft_chart(self.accents, seed=seed, style='cardio')
            for i in jumps:
                lo, hi = bar_span(self.accents, i - 1)
                actions = [h for h in chart.hits if lo <= h[0] < hi]
                moves = [t for t, row in chart.rows.items() if lo <= t < hi and row["obstacles"]]
                self.assertLessEqual(len(actions) + len(moves), 1, (seed, i))
                # ... and the jump itself is answered on its downbeat.
                self.assertTrue([h for h in chart.hits if abs(h[0] - bars[i]['time']) < .01], (seed, i))

    def test_strikes_land_on_drum_cells(self):
        cells = {round(c['time'], 2): max(c['kick'], c['snare']) for c in self.accents['grid']}
        total = 0
        for seed in range(4):
            chart = draft_chart(self.accents, seed=seed, style='melee')
            strikes = [h for h in chart.hits if h[1] == 's']
            total += len(strikes)
            for at, *_ in strikes:
                self.assertGreaterEqual(cells.get(round(at, 2), 0), .4, at)
            self.assertIn(f'strikes on a drum hit: {len(strikes)}/{len(strikes)}', ' '.join(chart.against(self.accents)))
            shots = [h for h in chart.hits if h[1] != 's']
            self.assertIn(f'shots on a drum or note: {len(shots)}/{len(shots)}', ' '.join(chart.against(self.accents)))
        self.assertGreater(total, 20)

    def test_drumless_sections_hold_only_footwork(self):
        bars = self.accents['bars']
        drumless = [i for i, bar in enumerate(bars) if bar['kicks'] + bar['snares'] == 0]
        for seed in range(4):
            chart = draft_chart(self.accents, seed=seed)
            moves = obstacle_times(chart)
            inside = 0
            for i in drumless:
                lo, hi = bar_span(self.accents, i)
                self.assertFalse([h for h in chart.hits if lo <= h[0] < hi], (seed, i))
                inside += sum(lo <= t < hi for t in moves)
            self.assertGreater(inside, 8)
        # The other reading of a drumless stretch, on request: a few enemies that appear in place.
        sparse = draft_chart(self.accents, seed=0, drumless='sparse')
        lo, hi = bar_span(self.accents, 2)[0], bar_span(self.accents, 6)[1]
        self.assertTrue([h for h in sparse.hits if lo <= h[0] < hi])

    def test_easier_difficulties_keep_the_measured_share_of_cues(self):
        shares = {'normal': [], 'easy': []}
        for seed in range(6):
            hard = draft_chart(self.accents, seed=seed)
            for difficulty in shares:
                softer = draft_chart(self.accents, seed=seed, difficulty=difficulty)
                shares[difficulty].append(len(softer.rows) / len(hard.rows))
                self.assertLessEqual(len(softer.hits), len(hard.hits))
                heavy = lambda c: sum(h[1] == 'c' for h in c.hits)      # noqa: E731
                self.assertLessEqual(heavy(softer), heavy(hard))
        easy, normal = (sum(v) / len(v) for v in (shares['easy'], shares['normal']))
        self.assertTrue(.60 <= easy <= .80, easy)
        self.assertTrue(.74 <= normal <= .92, normal)
        self.assertLess(easy, normal)
        self.assertTrue(all(.55 <= v <= .85 for v in shares['easy']), shares['easy'])

    def test_body_rules(self):
        unit = 60 / BPM
        for seed in range(4):
            chart = draft_chart(self.accents, seed=seed, style='cardio')
            leans = [(t, o['placement']) for t, row in sorted(chart.rows.items()) for o in row['obstacles']
                     if o['type'] == 'Sidestep' and o['placement'] in ('Left', 'Right')]
            for (a, side), (b, other) in zip(leans, leans[1:]):
                if side != other:
                    self.assertGreaterEqual(b - a, 2 * unit - 1e-6)
                    self.assertGreaterEqual(b - a, .46)
            strikes = [h[0] for h in chart.hits if h[1] == 's']
            for t in obstacle_times(chart):
                self.assertFalse([s for s in strikes if 0 <= t - s < unit - 1e-6], t)
            together = {}
            for at, kind, *_ in chart.hits:
                together[round(at, 3)] = together.get(round(at, 3), 0) + 1
            self.assertLessEqual(max(together.values()), 6)
            self.assertFalse([s for s in strikes if s < 6.0])
            self.assertLess(max(h[0] for h in chart.hits), self.accents['duration'] - 1.6)

    def test_ceiling_limits_raised_enemies(self):
        flat = draft_chart(self.accents, seed=3, ceiling=0)
        self.assertFalse([h for h in flat.hits if h[3] > 0])
        self.assertFalse(flat.perches)
        self.assertLessEqual(max(h[3] for h in draft_chart(self.accents, seed=3).hits), 1)
        self.assertTrue([h for h in draft_chart(self.accents, seed=3).hits if h[3] == 1])

    def test_source_rebuilds_the_same_chart(self):
        source = to_source(self.chart, name='my_chart')
        scope = {'Chart': Chart}
        exec(source, scope)                                         # the text an assistant would paste and edit
        rebuilt = scope['my_chart'](self.accents['duration'])
        self.assertEqual(rebuilt.beat_data(), self.chart.beat_data())
        self.assertEqual(rebuilt.sections, self.chart.sections)
        self.assertIn("c.phrase(", source)

    def test_explanation_has_a_line_for_every_section(self):
        lines = explain(self.chart).splitlines()
        sections = self.chart.plan['sections']
        self.assertGreaterEqual(len(sections), 6)
        body = [line for line in lines if line.startswith('bars ')]
        self.assertEqual(len(body), len(sections))
        for line in body:
            self.assertIn('heard', line)
            self.assertIn('Chose', line)
        labels = [s['label'] for s in sections]
        self.assertEqual(labels[0], 'intro')
        self.assertIn('drop', labels)
        # No two neighbours share an idea.
        ideas = [s['idea'] for s in sections]
        self.assertFalse([a for a, b in zip(ideas, ideas[1:]) if a == b and a not in ('rest',)])

    def test_reads_the_saved_map_and_rejects_bad_options(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'song.accents.json'
            path.write_text(json.dumps(self.accents))
            self.assertEqual(draft_chart(path, seed=1).beat_data(), self.chart.beat_data())
        with self.assertRaises(ValueError):
            draft_chart(self.accents, style='polka')
        with self.assertRaises(ValueError):
            draft_chart(self.accents, difficulty='expert')


if __name__ == '__main__':
    unittest.main()
