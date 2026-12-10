"""Checks for the paper report and its command."""
import csv
import contextlib
import io
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from gunkata.design.cli import main
from gunkata.design.load import AUTHORED, load_design
from gunkata.design.cli import scaffold
from gunkata.design.paper import check

FIXTURE = Path(__file__).parent / 'fixtures' / 'design_ringfall'


class PaperTests(unittest.TestCase):
    def test_fixture_statistics_and_seams(self):
        design = load_design(FIXTURE)
        self.assertEqual([], design.problems)
        report = check(design)
        text = (FIXTURE / 'expected_CHECKS.md').read_text()
        expected = json.loads(re.search(r'## Identity numbers.*?```\s*(.*?)\s*```', text, re.S).group(1))
        self.assertEqual(expected, json.loads(json.dumps(report.stats)))
        self.assertEqual(45, len(report.seams))
        self.assertEqual(['magazine down to 1 at 51.3', 'magazine down to 1 at 82.4',
                          'magazine down to 2 at 123.3'], report.notes[:3])
        self.assertEqual(0, next(row['value'] for row in report.bounded if row['gate'] == 'P9f'))
        self.assertEqual(0, next(row['value'] for row in report.bounded if row['gate'] == "P9f'"))
        self.assertEqual([], report.problems)
        self.assertEqual([
            'magazine down to 1 at 51.3', 'magazine down to 1 at 82.4',
            'magazine down to 2 at 123.3',
            "P9f': 16 punch targets fire on the run from 2.5-5 m "
            '(allowed: a close runner you punch may fire on the run)',
            '14 figures in bars.csv are not in the palette: ARRIVAL; GATEKEEPER; ONE IN EACH DOORWAY; '
            'REST; SHIELD MAN TAUGHT; THE DOOR AT THE END; '
            'THE GAUNTLET (lean wide round the slab, hit the man who comes round it); THE LAST PAIR; '
            'THE PEAK (lean wide, two above, lean back, the heavy, the horn); THE RANK COMES DOWN; '
            'THE SEARCHERS; THE SHOULDERS OF THE DOOR; THE STOMP ANSWER (lean, two, a heavier punch); '
            "THE SWAY (the walker's beam)",
        ], report.notes)
        for name, bars, loud, enemies, rate, punches, obstacles in re.findall(
                r'^\| (\w+) \| (\d+-\d+) \| (\w+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$',
                text, re.M):
            self.assertEqual(dict(bars=bars, loud=loud, enemies=int(enemies), per_minute=int(rate),
                                  punches=int(punches), obstacles=int(obstacles)), report.per_section[name])

    def test_write_preserves_authored_bars(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'design'
            shutil.copytree(FIXTURE, folder)
            before = (folder / 'bars.csv').read_bytes()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, main(['check', str(folder), '--write']))
            self.assertEqual(before, (folder / 'bars.csv').read_bytes())
            self.assertIn('## Bounded', (folder / 'CHECKS.md').read_text())
            self.assertEqual(46, len((folder / 'reload_seams.csv').read_text().splitlines()))

    def make_design(self, rows=(), motifs=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = scaffold('small', last_bar=4, levels_root=tmp.name)
        with (folder / 'bars.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=AUTHORED)
            writer.writeheader()
            writer.writerows(rows)
        d = load_design(folder)
        d.motifs = list(motifs)
        return d

    @staticmethod
    def enemy(beat=1, **changes):
        row = dict(bar=1, beat=beat, kind='enemy', what='grunt', role='shoot', x=0,
                   y=0, ahead=8, anchor='door', anchor_kind='door', arrival='pop', seq='def')
        row.update(changes)
        return row

    @staticmethod
    def obstacle(beat=1, **changes):
        row = dict(bar=1, beat=beat, kind='obstacle', what='pillar', where='L', prop='wall')
        row.update(changes)
        return row

    def test_individual_checks(self):
        e, o = self.enemy, self.obstacle
        punch = lambda beat: e(beat, role='punch', ahead=1, seq='nofire')
        cases = [
            ('E1 fires', [e(seq='rfs', arrival='drop')], None),
            ('E3 firing enemy stops', [e(ahead=2)], None),
            ('E3 punch target with seq', [e(role='punch', ahead=1)], None),
            ('punch target not in his path', [e(role='punch', ahead=2, seq='nofire')], None),
            ('E4 not separable', [e(), e(1.5)], None),
            ('E5 unanchored', [e()], 'anchor'),
            ('E6 appears', [e(x=20, ahead=2)], None),
            ('E6 due', [e(x=20, ahead=2)], None),
            ('E8 section', [], None),
            ('E9 obstacle', [e(role='punch', ahead=1, seq='shield'), o(2)], None),
            ('E10', [e(what='elite'), o(1)], None),
            ('E11', [e(what='brute'), e(2)], None),
            ('E12 punches', [punch(1), punch(2)], None),
            ('more than two shot targets', [e(), e(x=3), e(x=-3)], None),
            ('two on one instant', [e(x=-4), e(x=4)], None),
            ('two beats needed', [e(), punch(2)], None),
            ('same-hand punches', [punch(1), punch(2)], None),
            ('then dodge', [punch(1), o(2)], None),
            ('magazine empty', [e(1 + i * .25, what='brute') for i in range(5)], None),
            ('opposite leans', [o(1), o(2, where='R')], None),
            ('hidden at its beat', [e(1, ahead=8), o(2, where='C')], None),
        ]
        for message, rows, blank in cases:
            with self.subTest(message=message):
                d = self.make_design(rows)
                if blank:
                    d.rows[0][blank] = ''
                self.assertTrue(any(message in p for p in check(d).problems), check(d).problems)

    def test_motif_answers_and_exemption(self):
        motif = lambda beat: dict(motif='horn', bar=1, beat=beat, answer='punch', status='accepted')
        d = self.make_design([], [motif(1)])
        self.assertTrue(any('has 0 answers' in p for p in check(d).problems))
        p = self.enemy(role='punch', ahead=1, seq='nofire', run_tag='horn')
        d = self.make_design([p, self.obstacle(1)], [motif(1)])
        self.assertTrue(any('something else due' in p for p in check(d).problems))
        p2 = dict(p, beat=2)
        d = self.make_design([p, p2], [motif(1), motif(2)])
        self.assertFalse(any('same-hand punches' in p for p in check(d).problems))
        d.motifs[1]['motif'] = 'other'
        self.assertTrue(any('same-hand punches' in p for p in check(d).problems))

    def test_bounds_distinguish_hard_and_range(self):
        d = self.make_design([self.enemy(role='punch', ahead=1, seq='nofire')])
        report = check(d)
        soft = next(b for b in report.bounded if b['gate'] == 'P6c')
        self.assertFalse(soft['ok'])
        self.assertTrue(any('P6c outside bounds' in n for n in report.notes))
        self.assertFalse(any('P6c outside bounds' in p for p in report.problems))
        d = self.make_design([self.enemy(arrival='run', seq='rfs', ahead=.1)])
        d.rows[0]['start_ahead'] = .1
        report = check(d)
        self.assertFalse(next(b for b in report.bounded if b['gate'] == 'P9f')['ok'])
        self.assertTrue(any('P9f outside bounds' in p for p in report.problems))

    def test_fire_distance_gates(self):
        cases = [
            ('P9e', dict(arrival='pop', seq='rfs', ahead=2), 0),
            ('P9e', dict(arrival='pop', seq='rideBeat', ahead=2), 1),
            ('P9e', dict(arrival='run', seq='rfs', ahead=.1, start_ahead=.1), 0),
            ('P9f', dict(arrival='run', seq='rfs', ahead=1), 0),
            ('P9f', dict(arrival='run', seq='rfs', ahead=1, start_ahead=1), 1),
            ('P9f', dict(arrival='pop', seq='rfs', ahead=1), 0),
            ("P9f'", dict(arrival='run', seq='rfs', ahead=1), 1),
            ("P9f'", dict(arrival='run', seq='rfs', ahead=6, start_ahead=6), 0),
            ("P9f'", dict(arrival='pop', seq='rfs', ahead=2), 0),
            ('P9j', dict(arrival='run', seq='def', ahead=4, x=1), 1),
            ('P9j', dict(arrival='run', seq='def', ahead=6, x=1), 0),
            ('P9j', dict(arrival='pop', seq='def', ahead=4, x=1), 0),
        ]
        for gate, params, expected in cases:
            with self.subTest(gate=gate, params=params):
                start = params.pop('start_ahead', None)
                d = self.make_design([self.enemy(**params)])
                if start is not None: d.rows[0]['start_ahead'] = start
                self.assertEqual(expected, next(b['value'] for b in check(d).bounded if b['gate'] == gate))

    def test_palette_prefix_and_alias(self):
        d = self.make_design([self.enemy(figure='line, lean, punch taught')])
        (d.folder / 'palette.md').write_text(
            '## FILE, LEAN, PUNCH\n\n- also: LINE, LEAN, PUNCH; ANOTHER\n'
            '- use: leading\n- stands in: doors\n- comes out of: gaps\n- ladder: grows\n')
        d = load_design(d.folder)
        self.assertEqual(('LINE, LEAN, PUNCH', 'ANOTHER'), d.palette[0].aliases)
        self.assertFalse(any('palette' in n for n in check(d).notes))


if __name__ == '__main__':
    unittest.main()
