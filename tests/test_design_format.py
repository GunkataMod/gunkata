import csv
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from gunkata import reference
from gunkata.design import load_design, write_bars_csv
from gunkata.design.cli import scaffold

FIXTURE = Path(__file__).parent / 'fixtures' / 'design_ringfall'

class DesignFormatTests(unittest.TestCase):
    def test_fixture(self):
        d = load_design(FIXTURE)
        self.assertEqual(d.problems, [])
        self.assertEqual([sum(r['kind'] == k for r in d.rows) for k in ('enemy', 'obstacle', 'setpiece')], [243, 62, 28])
        self.assertFalse([x for x in d.notes if x.startswith('derived column')], d.notes)
        for bar, beat in [(1, 1), (20, 4.25), (21, 1), (164, 4.75)]:
            self.assertEqual(d.song.bar_beat(d.song.t(bar, beat)), (bar, beat))
        for bar, section, place in [(20, 'chant', 'shore'), (21, 'strings', 'pass'), (164, 'escape', 'run')]:
            self.assertEqual(next(s.name for s in d.sections if s.first <= bar <= s.last), section)
            self.assertEqual(next(p.key for p in d.places if p.first_bar <= bar <= p.last_bar), place)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bars.csv'; write_bars_csv(d, path)
            with path.open(newline='') as f:
                self.assertEqual(len(list(csv.DictReader(f))), len(d.rows))

    def test_bad_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'design'; shutil.copytree(FIXTURE, folder)
            def change(name, fn):
                path = folder / name
                with path.open(newline='') as f: reader = csv.DictReader(f); fields = reader.fieldnames; rows = list(reader)
                fn(rows)
                with path.open('w', newline='') as f: w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
            change('places.csv', lambda rows: rows[0].update(last_bar='19'))
            def bars(rows):
                enemy = next(r for r in rows if r['kind'] == 'enemy'); enemy['what'] = 'unknown'; enemy['beat'] = '5'
                pillar = next(r for r in rows if r['kind'] == 'obstacle' and r['what'] == 'pillar'); pillar['where'] = ''
            change('bars.csv', bars)
            change('loudness.csv', lambda rows: rows.pop())
            problems = '\n'.join(load_design(folder).problems)
            for word in ('places.csv', 'unknown enemy', 'beat must', 'pillar where', 'missing bar'):
                self.assertIn(word, problems)

    def test_scaffold(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = scaffold('example', levels_root=tmp)
            d = load_design(folder)
            self.assertEqual(d.problems, [])
            self.assertEqual(d.rows, [])
            with self.assertRaises(FileExistsError): scaffold('example', levels_root=tmp)
            with self.assertRaises(ValueError): scaffold('../bad', levels_root=tmp)

    def test_reference(self):
        self.assertEqual(reference.bounds('P6c', 'open'), (0.0, 40.0))
        shipped = reference.load('identity')
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'GUNKATA_STUDY_DIR': tmp}):
            local = Path(tmp) / 'reference'; local.mkdir()
            self.assertEqual(reference.load('identity'), shipped)
            own = dict(shipped, extra='local'); (local / 'identity.json').write_text(json.dumps(own))
            reference._cache.clear()
            self.assertEqual(reference.load('identity')['extra'], 'local')
            own['schema'] = 'different'; (local / 'identity.json').write_text(json.dumps(own))
            reference._cache.clear()
            self.assertEqual(reference.load('identity'), shipped)
            self.assertIn('shipped', reference.source('identity'))

if __name__ == '__main__': unittest.main()
