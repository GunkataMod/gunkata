import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import zipfile

from gunkata import sequences
from gunkata.chartkit import Chart, SEQUENCES, stock_sequences
from gunkata.export import ExportError, build_scene
from test_export import ogg_identification_fixture


class SequenceCacheTests(unittest.TestCase):
    def test_no_game_data_is_in_the_repository(self):
        root = Path(sequences.__file__).resolve().parent.parent
        self.assertFalse((root / "gunkata" / "data" / "stock_sequences.json").exists())
        ignored = (root / ".gitignore").read_text().split()
        self.assertIn("local-data/", ignored)
        self.assertEqual(sequences.DEFAULT_CACHE.parent, root / "local-data")

    def test_a_missing_cache_says_how_to_make_it(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.dict(os.environ, {sequences.CACHE_ENV: str(Path(folder) / "none.json")}):
                with self.assertRaises(sequences.SequencesMissing) as caught:
                    Chart(120, 0, 30).draft([("Steady", 0, 30)])
        message = str(caught.exception)
        self.assertIn("python -m gunkata setup --game-file", message)
        self.assertIn("adb pull " + sequences.OBB_ON_HEADSET, message)

    def test_the_command_line_reports_a_missing_cache_without_a_traceback(self):
        from gunkata.__main__ import main

        with tempfile.TemporaryDirectory() as folder, mock.patch("sys.stderr", new=io.StringIO()) as errors:
            with mock.patch.dict(os.environ, {sequences.CACHE_ENV: str(Path(folder) / "none.json")}):
                self.assertEqual(main(["setup"]), 1)
        self.assertIn("have not been extracted yet", errors.getvalue())

    def test_setup_refuses_a_file_that_is_not_the_game(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "not-the-game.obb"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("readme.txt", "nothing")
            with self.assertRaises(sequences.ExtractionError):
                sequences.extract(path)
            with self.assertRaises(sequences.ExtractionError):
                sequences.extract(Path(folder) / "absent.obb")

    def test_the_fixture_is_synthetic_and_covers_every_name_a_chart_can_use(self):
        entries = stock_sequences()
        self.assertEqual(json.loads(Path(sequence_fixture.PATH).read_text())["source"]["game_version"],
                         "synthetic test fixture")
        self.assertEqual({entry["name"] for entry in entries}, set(SEQUENCES.values()))
        for entry in entries:
            self.assertEqual(set(entry), {"name", "playerActionLerp", "enemySequence"})
            for action in entry["enemySequence"]:
                self.assertTrue(action["enemyAction"].startswith("EnemyAction"))
                self.assertLessEqual({"Duration", "LocalStartingPoint", "LocalEndingPoint", "SequenceStartTime"},
                                     set(action["properties"]))

    def test_numbers_are_printed_as_the_game_file_format_has_them(self):
        self.assertEqual([sequences._g7(value) for value in (0.0, 5.0, 1.25, 0.09090909361839294, 1.2757180929183960,
                                                             -4.411148071289062, 1e-05, -0.0)],
                         ["0", "5", "1.25", "0.09090909", "1.275718", "-4.411148", "1E-05", "0"])
        self.assertEqual(sequences._vector((0.0, -4.411148071289062, 5.0)), "0,-4.411148,5")
        self.assertEqual((sequences._number(1.0), sequences._number(0.2570000112056732)), (1, 0.257))

    def test_a_level_carries_only_the_sequences_it_names(self):
        chart = Chart(120, 0, 30)
        chart.phrase(4, "n-1 . s0 . n+1:bs . . .")
        draft = chart.draft([("Steady", 0, 30)])
        named = {target["enemySequence"] for group in draft["beat_data"] for target in group["targets"]}
        self.assertEqual({entry["name"] for entry in draft["sequence_dictionary"]}, named)
        self.assertLess(len(named), len(stock_sequences()))
        with zipfile.ZipFile(io.BytesIO(build_scene(draft, title="Few", audio=ogg_identification_fixture(30)))) as scene:
            level = json.loads(scene.read("level.pw"))
            packed = json.loads(scene.read(level["sequenceDictionary"]))["sequences"]
        self.assertEqual(packed, sequences.used(stock_sequences(), named))
        with self.assertRaises(KeyError):
            sequences.used(stock_sequences(), {"NotAStockSequence"})
        draft["sequence_dictionary"] = draft["sequence_dictionary"][1:]
        with self.assertRaises(ExportError):
            build_scene(draft, title="Few", audio=ogg_identification_fixture(30))


if __name__ == "__main__":
    unittest.main()
