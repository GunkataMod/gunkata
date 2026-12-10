"""Synthetic checks for recurring musical figures and the hearing CLI."""
import csv
import json
import random
import tempfile
import unittest
from pathlib import Path

from gunkata.hear import cli, motifs


def fixture(doubled=False, noise=False):
    acc = {'bpm': 120, 'offset': 0, 'bars': [{'bar': b, 'beat': (b-1)*4, 'time': (b-1)*2,
           'pattern': 'K...............', 'level': -5, 'notes': []} for b in range(1, 49)]}
    notes = {'notes': {'other': [], 'bass': [], 'vocals': []}}
    def add(stem, bar, step, pitch):
        t = (bar-1)*2 + step/8
        notes['notes'][stem].append([t, t+.05, pitch, .5])
    for b in range(1, 49):
        add('other', b, 0, 53)
        for step in (0, 8):
            add('bass', b, step, 43)
    for b in (5, 13, 21, 37, 45):
        add('other', b, 4, 60)
    for b in (8, 16, 24, 32, 40, 48):
        for step in (0, 6, 13):
            add('other', b, step, 58)
            if doubled or step == 6:
                add('vocals', b, step, 70)
    gestures = {'stems': {'other': {'gestures': [{'bar': b-1, 'beat': 0, 'kind': 'swell'} for b in (12, 28, 44)]}}}
    if noise:
        rng = random.Random(7)
        for _ in range(60):
            add('other', rng.randint(1, 48), rng.randrange(16), 48 + rng.randrange(12))
    return acc, notes, gestures


class MotifsTest(unittest.TestCase):
    def test_worked_example(self):
        found = motifs.find_motifs(*fixture(noise=True))
        stab = next(m for m in found if m.steps == [4] and m.pitch_classes == ['C'] and m.period_bars == 8)
        self.assertEqual(stab.bars, [5, 13, 21, 29, 37, 45])
        self.assertEqual(stab.statements[3].evidence, [])
        answer = next(m for m in found if m.steps == [0, 6, 13] and m.pitch_classes == ['A#']*3)
        self.assertEqual(answer.bars, [8, 16, 24, 32, 40, 48])
        self.assertEqual(answer.confidence, 'guess')
        self.assertTrue(any(m.period_bars == 16 and m.pitch_classes == ['*'] and m.bars == [12, 28, 44] for m in found))
        self.assertLessEqual(len(found), 5)

    def test_doubled(self):
        found = motifs.find_motifs(*fixture(doubled=True))
        self.assertEqual(next(m for m in found if m.steps == [0, 6, 13]).confidence, 'sure')
        self.assertEqual(motifs.find_motifs(fixture()[0], {}), [])

    def test_description_span_and_late_attack(self):
        acc, notes, gestures = fixture()
        found = motifs.find_motifs(acc, notes, gestures)
        answer = next(m for m in found if m.steps == [0, 6, 13])
        self.assertIn('every 8 bars from bar 8 to 48, heard in 6 of those 6 bars', answer.description)
        self.assertIn('heard a sixteenth late on beat 4.25: a slow attack may belong a sixteenth earlier',
                      answer.description)
        self.assertEqual(answer.statements[2].beat, 4.25)
        acc['bars'] = [{'bar': b, 'beat': (b-1)*4, 'time': (b-1)*2,
                        'pattern': '', 'level': -5, 'notes': []} for b in range(1, 81)]
        notes = {'notes': {'other': [[(b-1)*2 + .125, 0, 60, .5] for b in range(1, 74, 8)]}}
        long = next(m for m in motifs.find_motifs(acc, notes) if m.steps == [1])
        self.assertIn('heard in 10 of those 10 bars', long.description)
        self.assertNotIn('(bars ', long.description)
        self.assertIn('heard a sixteenth late on beat 1.25:', long.description)
        notes['notes']['other'].extend([[(b-1)*2 + .875, 0, 62, .5] for b in range(1, 74, 8)])
        multi = next(m for m in motifs.find_motifs(acc, notes) if m.steps == [1, 7])
        self.assertIn('(heard a sixteenth late on beats 1.25, 2.75: a slow attack may belong a sixteenth earlier)',
                      multi.description)
        self.assertEqual(multi.description.count('heard a sixteenth late'), 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'motifs.md'
            motifs.write_markdown([long], path)
            self.assertIn('horns, swells and pads', path.read_text())
            self.assertIn('| 73 | 1.25 |', path.read_text())

    def test_output_and_cli(self):
        acc, notes, gestures = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for name, obj in [('a', acc), ('n', notes), ('g', gestures)]:
                (p/name).write_text(json.dumps(obj))
            args = ['motifs', '--accents', str(p/'a'), '--notes', str(p/'n'), '--gestures', str(p/'g'), '-o', str(p/'out'), '--markdown', str(p/'md')]
            self.assertEqual(cli.main(args), 0)
            first = (p/'out').read_text()
            self.assertEqual(cli.main(args), 0)
            self.assertEqual(first, (p/'out').read_text())
            with (p/'out').open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(list(rows[0]), ['motif', 'bar', 'beat', 'time_s', 'step_of_figure', 'confidence', 'source', 'status', 'answer', 'note'])
            self.assertTrue(any(r['status'] == 'predicted' for r in rows))
            self.assertEqual(cli.main(['map', '--accents', str(p/'a'), '-o', str(p/'map')]), 0)
            self.assertEqual(cli.main(['map', '--accents', str(p/'missing'), '-o', str(p/'map')]), 1)
