"""Checks for hearing maps and their use by design and body tools."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from gunkata.body import pack, skeleton
from gunkata.design import cli as design_cli
from gunkata.design.load import load_design
from gunkata.hear import cli as hear_cli, song_map
from tools import song_notes


def accents():
    """Make bars with sustained changes and a returning signature."""
    levels = [-15] * 8 + [-2] * 8 + [-2] * 8 + [-15] * 8
    drums = [False] * 16 + [True] * 8 + [False] * 8
    return {'bpm': 120, 'offset': 0, 'bars': [
        {'bar': i + 1, 'time': i * 2, 'beat': i * 4, 'level': level,
         'pattern': 'K...............' if drums[i] else '................'}
        for i, level in enumerate(levels)]}


class G1Tests(unittest.TestCase):
    def test_scaffold_relative_path_and_page(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'map.csv'
            source.write_text('bar,loudness_class\n1,quiet\n')
            folder = design_cli.scaffold('sample', last_bar=1, song_map=source, levels_root=root / 'levels')
            data = json.loads((folder / 'design.json').read_text())
            self.assertFalse(Path(data['song']['song_map']).is_absolute())
            design = load_design(folder)
            self.assertEqual(design.loudness[1], 'quiet')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(design_cli.page_command(folder), 0)
            page = (folder / 'PAGE.md').read_text()
            self.assertNotIn('medians', page)
            for placeholder in design_cli.PLACEHOLDERS.values():
                self.assertNotIn(placeholder, page)

    def test_sections_and_json_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'accents.json').write_text(json.dumps(accents()))
            with patch.object(song_map.score_sheet, 'sections', return_value=['A'] * 32):
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    result = hear_cli.main(['map', '--accents', str(root / 'accents.json'),
                                            '-o', str(root / 'map.csv'), '--json', str(root / 'map.json'),
                                            '--markdown', str(root / 'map.md')])
            self.assertEqual(result, 0)
            found = song_map.load_map(root / 'map.json')
            self.assertTrue(found['sections_guessed'])
            self.assertEqual([(s['first'], s['last']) for s in found['sections']],
                             [(1, 8), (9, 16), (17, 24), (25, 32)])
            self.assertEqual(found['sections'][0]['letter'], found['sections'][-1]['letter'])
            self.assertIn(song_map.GUESS_WARNING, output.getvalue())
            self.assertIn(song_map.GUESS_WARNING, (root / 'map.md').read_text())
            self.assertNotEqual(pack.music_fields(found)['bar_db'][1], 0)
            (root / 'bad.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'song map'):
                song_map.load_map(root / 'bad.json')
        with patch.object(song_map.score_sheet, 'sections', return_value=['A'] * 16 + ['B'] * 16):
            found = song_map.song_map(accents())
        self.assertFalse(found['sections_guessed'])
        self.assertEqual([s['letter'] for s in found['sections']], ['A', 'B'])

    def test_design_loudness_and_music_forwarding(self):
        chart = pack.from_design('tests/fixtures/design_ringfall')
        values = set(v for v in chart['music']['bar_db'] if v is not None)
        self.assertIn(-12, values)
        self.assertIn(0, values)
        music = {'some': 'data'}
        with patch.object(pack, 'from_zip', return_value={}) as convert:
            skeleton.load('chart.zip', music=music)
        convert.assert_called_once_with(Path('chart.zip'), music=music)

    def test_notes_missing_layers(self):
        empty = {'drums': {}, 'notes': {}, 'words': [], 'tools': {'drums': 'none'}}
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'notes.json'
            err = io.StringIO()
            with patch.object(song_notes, 'analyse', return_value=empty), contextlib.redirect_stderr(err):
                self.assertEqual(song_notes.main(['input', '-o', str(out)]), 1)
            self.assertFalse(out.exists())
            self.assertIn('error:', err.getvalue())
            partial = dict(empty, drums={'kick': [[0, 1]]})
            err = io.StringIO()
            with patch.object(song_notes, 'analyse', return_value=partial), contextlib.redirect_stderr(err):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(song_notes.main(['input', '-o', str(out)]), 0)
            self.assertTrue(out.exists())
            self.assertIn('warning:', err.getvalue())
            self.assertIn('notes', err.getvalue())
            self.assertIn('words', err.getvalue())


if __name__ == '__main__':
    unittest.main()
