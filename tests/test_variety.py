"""tools/variety.py: figure types of synthetic rows, the flags, and the table of the ringfall fixture."""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, "tools")
import variety                                        # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "design_ringfall"


def row(t, bar, arrival, y=0.0, seq='def', what='grunt', anchor_kind='floor mark', x=2.0, ahead=8.0, anchor=''):
    return {'kind': 'enemy', 't': t, 'bar': bar, 'arrival': arrival, 'y': y, 'seq': seq, 'what': what,
            'anchor_kind': anchor_kind, 'anchor': anchor, 'x': x, 'ahead': ahead, 'note': ''}


class FigureTypeTest(unittest.TestCase):
    def test_classifier(self):
        ft = variety.figure_type
        self.assertEqual(ft(row(10, 1, 'guard'), [9.4]), 'obstacle then punch')
        self.assertEqual(ft(row(10, 1, 'guard'), [5.0]), 'guard figure')
        self.assertEqual(ft(row(10, 1, 'pop', what='jackal')), 'guard figure')
        self.assertEqual(ft(row(10, 1, 'drop')), 'drop from above')
        self.assertEqual(ft(row(10, 1, 'pop', y=4)), 'raised line (wall, balcony, ledge)')
        self.assertEqual(ft(row(10, 1, 'pop')), 'pop-in from cover or opening')
        self.assertEqual(ft(row(10, 1, 'run', seq='rfs')), 'charge (runs in, ends near)')
        self.assertEqual(ft(row(10, 1, 'run', anchor_kind='doorway (1.75 m)')), 'runner out of a door')
        self.assertEqual(ft(row(10, 1, 'run', y=2)), 'raised runner')
        self.assertEqual(ft(row(10, 1, 'run')), 'runner to cover')
        self.assertEqual(ft(row(10, 1, 'rider', seq='rideBeat')), 'rider')
        self.assertEqual(ft(row(10, 1, 'pop', anchor_kind='lower deck rail')), 'lower deck')

    def test_flags(self):
        rows = [row(i, 1 + i // 4, 'pop', y=4) for i in range(8)] + [row(20, 3, 'run')]
        rep = variety.analyse(rows, [('a', 1, 1), ('b', 2, 2), ('c', 3, 3)])
        flags = ' '.join(rep['flags'])
        self.assertIn('(a) raised line', flags)
        self.assertIn('(b) a and b', flags)
        self.assertIn('(c) the mid band', flags)
        self.assertIn('(d) 2 arrival kinds', flags)
        self.assertEqual(rep['parts'][2]['dominant'], 'runner to cover')

    def test_parse_parts(self):
        self.assertEqual(variety.parse_parts('intro:1-16, drop:17-32'), [('intro', 1, 16), ('drop', 17, 32)])

    def test_fixture_table(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(variety.main([str(FIXTURE)]), 0)
        text = out.getvalue()
        self.assertIn('| chant | 1-20 |', text)
        self.assertIn('Whole level', text)


if __name__ == "__main__":
    unittest.main()
