"""Test the person's page and identity form."""
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from gunkata.design.cli import main
from gunkata.design.form import compare, ranges_table
from gunkata.design.load import load_design
from gunkata.design.page import render_page
from gunkata.design.paper import check

FIXTURE = Path(__file__).parent / 'fixtures' / 'design_ringfall'


class DesignPageTests(unittest.TestCase):
    """Exercise the Ringfall page and command entry points."""

    @classmethod
    def setUpClass(cls):
        """Load and check the shared fixture."""
        cls.design = load_design(FIXTURE)
        cls.report = check(cls.design)

    def test_page(self):
        """Show the journey, body, decisions and checks in order."""
        page = render_page(self.design, self.report)
        headings = ['# Ringfall:', '**What it is about.**', '**Act 1,', '**Act 2,', '**Act 3,',
                    '**On the body.**', '**What changed since the page you saw.**',
                    '**What I took from what you said.**', '**What I decided because nobody said.**',
                    '**Checks on paper.**', '**Tell me what is wrong.**']
        positions = [page.index(heading) for heading in headings]
        self.assertEqual(positions, sorted(positions))
        acts = page.split('**Act ')[1:]
        self.assertEqual([part.split('**On the body.**')[0].count('\n- *') for part in acts], [5, 5, 4])
        self.assertIn('61 punches', page)
        self.assertIn('45 places to reload', page)
        self.assertLess(len(page.split()), 900)
        self.assertNotIn('None', page)
        self.assertNotIn('nan', page.lower())
        self.assertNotIn('The corridor (1:12).* The ground', page)

    def test_optional_changed_and_no_acts(self):
        """Omit a missing change and group places without act labels."""
        design = load_design(FIXTURE)
        design.identity['sections'].pop('Changed')
        for place in design.places:
            place.act = ''
        page = render_page(design, self.report)
        self.assertNotIn('What changed since', page)
        self.assertNotIn('**Act ', page.split('**On the body.**')[0])
        self.assertEqual(page.split('**On the body.**')[0].count('\n- *'), 14)

    def test_form(self):
        """Include all twelve measurements and mark their positions in the ranges."""
        self.assertEqual(len(ranges_table().splitlines()), 14)
        rows = compare(self.design, self.report)
        self.assertEqual(rows, self.report.descriptive)
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(row['status'] in ('inside', 'below', 'above') for row in rows))
        self.assertTrue(all(row['target'] is not None and row['measured'] is not None for row in rows))
        self.assertEqual(next(row for row in rows if row['key'] == 'grouped')['status'], 'below')

    def test_cli(self):
        """Write the page and print both forms from the CLI."""
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'design'
            shutil.copytree(FIXTURE, folder)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(['page', str(folder)]), 0)
                self.assertEqual(main(['form', str(folder)]), 0)
                self.assertEqual(main(['form', '--nearest']), 0)
            self.assertTrue((folder / 'PAGE.md').exists())
            self.assertIn('not available yet', out.getvalue())
            self.assertIn('target | measured', out.getvalue())
            self.assertIn('Density by loudness', out.getvalue())


if __name__ == '__main__':
    unittest.main()
