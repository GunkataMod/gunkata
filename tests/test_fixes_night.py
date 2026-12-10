"""Faults found while building levels with the design, body, places, hear and gates tools."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / 'tests' / 'fixtures' / 'design_ringfall'


def copy_design(folder):
    target = Path(folder) / 'design'
    shutil.copytree(FIXTURE, target)
    return target


class DesignChartTests(unittest.TestCase):
    def test_early_pop_in_converts_and_says_so(self):
        """An enemy due in the first beats still converts: its due beat moves to the first playable cue."""
        from gunkata.design.to_chart import design_chart
        with tempfile.TemporaryDirectory() as folder:
            design = copy_design(folder)
            import csv
            path = design / 'bars.csv'
            rows = list(csv.DictReader(path.read_text(encoding='utf-8').splitlines()))
            pops = [r for r in rows if r['kind'] == 'enemy' and r['arrival'] == 'pop']
            pops[0].update(bar='1', beat='3')
            with path.open('w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            data = json.loads((design / 'design.json').read_text())
            data['song']['offset'] = 0
            (design / 'design.json').write_text(json.dumps(data))
            chart, notes = design_chart(design)
            self.assertFalse([n for n in notes if 'outside the playable' in n], notes)
            self.assertTrue([n for n in notes if 'due beat moved' in n], notes)

    def test_drift_reaches_the_chart(self):
        """The design's song drift is the chart's drift, and Song.t follows it."""
        from gunkata.design.load import load_design
        from gunkata.design.to_chart import design_chart
        with tempfile.TemporaryDirectory() as folder:
            design = copy_design(folder)
            data = json.loads((design / 'design.json').read_text())
            data['song']['drift'] = [[0, 0.0], [40, 0.2]]
            (design / 'design.json').write_text(json.dumps(data))
            loaded = load_design(design)
            self.assertEqual(loaded.song.drift, ((0.0, 0.0), (40.0, 0.2)))
            self.assertAlmostEqual(loaded.song.t(11) - (loaded.song.offset + 40 * loaded.song.beat_s), 0.2)
            self.assertEqual(loaded.song.bar_beat(loaded.song.t(7, 3.0)), (7, 3.0))
            chart, _ = design_chart(loaded)
            self.assertEqual(chart.drift, [(0.0, 0.0), (40.0, 0.2)])

    def test_new_writes_under_out(self):
        from gunkata.design.cli import main
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['new', 'scratch_key', '--out', folder]), 0)
            self.assertTrue((Path(folder) / 'scratch_key' / 'design' / 'design.json').exists())


class BodyTests(unittest.TestCase):
    def test_shield_man_arriving_by_running_packs(self):
        from gunkata.body import pack
        from gunkata.design.load import load_design
        with tempfile.TemporaryDirectory() as folder:
            design = load_design(copy_design(folder))
            rows = [dict(r) for r in design.rows if r['kind'] == 'enemy'][:1]
            rows[0].update(what='jackal', arrival='run', seq='shield')
            events = pack.convert(rows)
            self.assertEqual(events[0]['kind'], 'guard')
            self.assertEqual(events[0]['etype'], 'Shield')

    def test_body_tools_do_not_need_tools_folder(self):
        code = ("import sys; sys.modules['tools'] = None\n"
                "import gunkata.body.pack, gunkata.body.score, gunkata.body.skeleton, gunkata.body.versus")
        done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


class PlacesTests(unittest.TestCase):
    def test_check_with_a_mixed_place(self):
        from gunkata.places.cli import main
        with tempfile.TemporaryDirectory() as folder:
            design = copy_design(folder)
            text = (design / 'places.csv').read_text(encoding='utf-8').replace(',open,teal dawn', ',mixed,teal dawn')
            (design / 'places.csv').write_text(text, encoding='utf-8')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main(['check', str(design)])
            self.assertEqual(code, 0, out.getvalue())
            self.assertNotIn('Cannot build places', out.getvalue())


class HearTests(unittest.TestCase):
    def test_drift_parse_and_like_grid(self):
        from gunkata.hear import like
        from gunkata.hear.drift import parse_drift
        self.assertEqual(parse_drift('8:0.02,0:0'), [(0.0, 0.0), (8.0, 0.02)])
        with self.assertRaises(ValueError):
            parse_drift('8')
        grid = like.Grid(120, 0.5, 0, drift=parse_drift('0:0,40:0.2'))
        plain = like.Grid(120, 0.5, 0)
        self.assertAlmostEqual(grid.time(11) - plain.time(11), 0.2)
        self.assertEqual(grid.bar_beat(grid.time(7, 3.0)), (7, 3.0))
        self.assertEqual(like.parse_seed('7:3', grid), [grid.time(7, 3.0)])

    def test_salience_grid_drift_and_phrase_blocks_start_at_bar_one(self):
        from gunkata.hear.salience import Grid, sections_from
        grid = Grid(120, 0.5, downbeat=2, drift=[(0, 0.0), (40, 0.2)])
        k, t, _ = grid.cells(60)
        self.assertAlmostEqual(t[160] - (0.5 + 160 * grid.step), 0.2, places=6)
        blocks = sections_from(None, Grid(120, 0.5, downbeat=2), 400)
        self.assertEqual(blocks[0][0], 'bars 1-8')
        self.assertEqual(blocks[0][1], 0)          # the pickup before bar 1 is in the first block
        self.assertNotIn('bars 0-7', [b[0] for b in blocks])

    def test_predicted_statement_is_refused_as_a_seed(self):
        from gunkata.hear.like import seed_from_csv
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'motifs.csv'
            path.write_text('motif,bar,beat,time_s,step_of_figure,confidence,source,status,answer,note\n'
                            'M1,3,1,4.0,1,high,notes,heard,,\nM1,3,2,4.5,2,high,notes,heard,,\n'
                            'M1,7,1,12.0,1,high,,predicted,,\nM1,7,2,12.5,2,high,,predicted,,\n')
            self.assertEqual(seed_from_csv(f'{path}:M1:1'), [4.0, 4.5])
            with self.assertRaisesRegex(ValueError, 'predicted'):
                seed_from_csv(f'{path}:M1:2')

    def test_hear_help_lists_map_and_motifs(self):
        from gunkata.hear.cli import main
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            main(['--help'])
        self.assertIn('the song bar by bar', out.getvalue())
        self.assertIn('recurring melodic figures', out.getvalue())


class GatesTests(unittest.TestCase):
    def test_design_song_grid_with_drift_reaches_from_zip(self):
        """gates --design hands the eyes the design's song grid, drift included; with none it warns."""
        from unittest.mock import patch
        from gunkata.gates import cli
        from gunkata.body.pack import grid_from_song_map
        with tempfile.TemporaryDirectory() as folder:
            design = copy_design(folder)
            data = json.loads((design / 'design.json').read_text())
            data['song']['drift'] = [[0, 0.0], [40, 0.2]]
            (design / 'design.json').write_text(json.dumps(data))
            seen = {}

            def fake_run(zip_path, *args, **kw):
                seen.update(kw)
                raise SystemExit(0)
            with patch.object(cli, 'run', fake_run), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit):
                    cli.main(['x.zip', '--design', str(design)])
            music = seen['music']
            grid = grid_from_song_map(music)
            from gunkata.design.load import load_design
            song = load_design(design).song
            self.assertAlmostEqual(grid['beat_times'][44], song.t(12), places=2)     # beat 44, past the drift
            err = io.StringIO()
            with patch.object(cli, 'run', fake_run), contextlib.redirect_stderr(err):
                with self.assertRaises(SystemExit):
                    cli.main(['x.zip'])
            self.assertIn('no song grid', err.getvalue())


if __name__ == '__main__':
    unittest.main()
