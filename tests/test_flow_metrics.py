"""The flow comparison works from a fresh clone: the reference figures are in the repository."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from tools import flow_metrics
from tools.flow_metrics import LEGEND, REFERENCE, load_reference, measure_official, metrics, table


def enemy(time, kind="Normal"):
    return {"time": time, "kind": "strike" if kind == "Shield" else "shot", "type": kind, "x": 0, "y": 0, "ahead": 12}


def level(folder, times):
    path = Path(folder) / "level.zip"
    target = {"enemyType": "Normal", "placement": "0,0", "enemyOffset": "0,0,0,0,1,0,0", "distance": "Middle"}
    rows = [{"time": str(time), "targets": [target], "obstacles": []} for time in times]
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("level.pw", json.dumps({"maps": ["Chart"], "tempo": "120", "songLength": "60"}))
        archive.writestr("Chart.pw_beat", json.dumps({"beatData": rows}))
    return path


class FlowMetricsTests(unittest.TestCase):
    def test_rest_bars_are_bars_with_no_enemy_and_long_gaps_are_something_else(self):
        # 120 BPM: a bar is 2 s. Enemies in bars 1, 2 and 4, a pillar alone in bar 3, then four empty bars
        # and one more enemy: 5 of 9 bars have no enemy, and the only gap of two bars or more is 6.5 to 16 s.
        events = [enemy(0), enemy(2.5), {"time": 4.5, "kind": "move", "duck": False}, enemy(6.5), enemy(16)]
        result = metrics(events, 120, 60)
        self.assertAlmostEqual(result["rest bars % (no enemy)"], 100 * 5 / 9)
        self.assertAlmostEqual(result["long gaps % (2+ bars)"], 100 * 9.5 / 60)
        self.assertNotIn("rest share %", result)
        self.assertEqual(set(result), set(LEGEND))          # every row is explained

    def test_the_reference_ships_with_the_repository_and_prints_by_default(self):
        reference = load_reference()
        self.assertGreaterEqual(reference["charts"], 40)
        self.assertIn("flow_metrics.py --official", reference["about"])
        self.assertEqual(set(reference["metrics"]), set(LEGEND))
        for low, middle, high in reference["metrics"].values():
            self.assertLessEqual(low, middle)
            self.assertLessEqual(middle, high)
        # charting.md: "One bar in five has no enemy."
        self.assertAlmostEqual(reference["metrics"]["rest bars % (no enemy)"][1], 20, delta=3)
        # Statistics only: numbers, and no chart content.
        self.assertFalse({"beats", "targets", "beatData"} & set(json.dumps(reference).replace('"', " ").split()))
        self.assertLess(REFERENCE.stat().st_size, 4000)
        with tempfile.TemporaryDirectory() as work:
            argv, sys.argv = sys.argv, ["flow_metrics.py", str(level(work, [1, 2, 3, 9]))]
            try:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    flow_metrics.main()
            finally:
                sys.argv = argv
        text = out.getvalue()
        row = next(line for line in text.splitlines() if line.startswith("enemies/min"))
        low, middle, high = reference["metrics"]["enemies/min"]
        self.assertEqual(row.split()[1:], ["4.0", f"{low:.1f}", f"{middle:.1f}", f"{high:.1f}"])
        self.assertIn(f"Reference: {reference['charts']} built-in Hard charts", text)
        self.assertIn("  rest bars % (no enemy): share of four-beat bars", text)

    def test_official_charts_are_measured_again_on_request(self):
        with tempfile.TemporaryDirectory() as work:
            for name, step in (("A_Hard", 1.0), ("B_Hard", 1.5), ("C_Easy", 1.0)):
                rows = [{"time": index * step, "obstacles": [], "dynamicObstacles": [],
                         "targets": [{"enemyType": "Normal", "placement": [0, 0], "offset": [0, 0, 0],
                                      "distance": "Middle"}]} for index in range(1, 70)]
                meta = {"tempoSections": [{"bpm": 120}], "songLength": 120.0}
                (Path(work) / f"{name}.json").write_text(json.dumps({"meta": meta, "beats": rows}))
            reference = measure_official(work)
            self.assertEqual(reference["charts"], 2)
            self.assertEqual(reference["metrics"]["enemies/min"], [34.5, 34.5, 34.5])
            self.assertIn("built-in Hard:", table([], reference | {"source": "test"}))
            with self.assertRaisesRegex(ValueError, "No built-in Hard charts"):
                measure_official(Path(work) / "nowhere")


if __name__ == "__main__":
    unittest.main()
