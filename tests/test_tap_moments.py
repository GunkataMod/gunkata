"""Tap mode's analyser on synthetic taps: a known lag, replaced passes, loops, takes, onsets, the clip."""

import csv
import json
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import tap_moments as tm  # noqa: E402

COLS = ["t_raw", "t", "kind", "dur", "pass", "input", "big"]
LAG = 0.045   # the person taps 45 ms late


def tap_log(passes, rows, cal_ms=45, bpm=120.0):
    """rows: (true_time, kind, dur, pass, big). t_raw = true + LAG; t = t_raw - cal."""
    out = []
    for true, kind, dur, p, big in rows:
        raw = true + LAG
        out.append([round(raw, 4), round(raw - cal_ms / 1000, 4), kind, dur, p, "key", big])
    return {"format": "gunkata-motion/1",
            "meta": {"song": "s.wav", "mode": "tap", "bpm": bpm, "offset": 0.0, "beats_per_bar": 4,
                     "passes": passes, "calibration": {"desk:key": {"offset_ms": cal_ms, "spread_ms": 12, "n": 40}}},
            "columns": COLS, "rows": out, "moments": [], "marks": [], "events": []}


ONE_PASS = [{"id": 0, "from": 0.0, "to": 10.0, "loop": None}]


class TestTapMoments(unittest.TestCase):
    def test_calibrated_times_and_kinds(self):
        log = tap_log(ONE_PASS, [(1.0, "tap", 0, 0, 0), (2.0, "big", 0, 0, 1), (3.0, "held", 0.75, 0, 0),
                                 (4.0, "change", 0, 0, 0)])
        ms = tm.log_moments(log)
        self.assertEqual([round(m["t"], 3) for m in ms], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual([tm.label(m) for m in ms], ["tap", "big", "held", "change"])
        # --lag-ms overrides the stored calibration
        ms0 = tm.log_moments(log, lag_ms=0)
        self.assertAlmostEqual(ms0[0]["t"], 1.045, places=3)

    def test_later_pass_replaces_its_range(self):
        passes = ONE_PASS + [{"id": 1, "from": 0.5, "to": 2.5, "loop": None}]
        log = tap_log(passes, [(1.0, "tap", 0, 0, 0), (2.0, "big", 0, 0, 1), (3.0, "tap", 0, 0, 0),
                               (1.5, "tap", 0, 1, 0)])
        self.assertEqual([round(m["t"], 2) for m in tm.log_moments(log)], [1.5, 3.0])

    def test_loop_consensus(self):
        passes = [{"id": i, "from": 4.0, "to": 8.0, "loop": 1} for i in range(4)]
        jitter = (-0.02, -0.005, 0.01, 0.02)
        rows = []
        for p in range(4):
            for true in (4.5, 5.0, 6.0):
                rows.append((true + jitter[p], "tap", 0, p, 0))
            if p == 0:
                rows.append((7.0, "tap", 0, p, 0))          # once only: dropped
        ms = tm.log_moments(tap_log(passes, rows))
        self.assertEqual([round(m["t"], 1) for m in ms], [4.5, 5.0, 6.0])
        self.assertTrue(all(m["hits"] == 4 and m["of"] == 4 for m in ms))
        self.assertTrue(all(abs(m["sd_ms"] - 17.5) < 0.5 for m in ms), [m["sd_ms"] for m in ms])
        out = tm.across_takes([ms])
        self.assertEqual(out[0]["loop_hits"], 4)

    def test_agreement_across_takes(self):
        a = tm.log_moments(tap_log(ONE_PASS, [(1.0, "tap", 0, 0, 0), (2.0, "big", 0, 0, 1), (3.0, "tap", 0, 0, 0)]))
        b = tm.log_moments(tap_log(ONE_PASS, [(1.02, "tap", 0, 0, 0), (2.01, "big", 0, 0, 1)]))
        out = tm.across_takes([a, b])
        self.assertEqual([(round(m["t"], 2), m["takes"], m["of"]) for m in out], [(1.01, 2, 2), (2.0, 2, 2), (3.0, 1, 2)])
        self.assertAlmostEqual(out[0]["spread_ms"], 14.1, delta=0.5)

    def test_outputs_onsets_and_grid(self):
        log = tap_log(ONE_PASS, [(1.0, "tap", 0, 0, 0), (2.5, "held", 1.0, 0, 0), (4.0, "change", 0, 0, 0)])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            lp = d / "take.json"
            lp.write_text(json.dumps(log))
            lines = d / "lines.json"
            lines.write_text(json.dumps({"notes": {"drums": [{"time": 1.012, "strength": 0.9}],
                                                   "bass": [{"time": 2.43, "strength": 0.5}, {"time": 9.0, "strength": 1}]}}))
            gest = d / "g.json"
            gest.write_text(json.dumps({"gestures": [{"start": 3.98, "end": 3.98, "type": "IMPACT", "layer": "drums"}]}))
            moments, grid, meta = tm.analyse([lp], lines=str(lines), gestures=str(gest))
            files = tm.write_outputs(d / "m", moments, grid, meta)
            with open(files["csv"]) as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual([r["onset_layer"] for r in rows], ["drums", "bass", ""])
            self.assertEqual([r["onset_ms"] for r in rows], ["12", "-70", ""])
            self.assertEqual(rows[2]["gesture"], "IMPACT drums")
            self.assertEqual([r["bar"] for r in rows], ["1", "2", "3"])     # 120 BPM: 2 s a bar
            md = Path(files["md"]).read_text()
            self.assertIn("held 2.0 beats", md)
            self.assertIn("45 ms", md)
            self.assertEqual(len(Path(files["cues"]).read_text().splitlines()), 3)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_clip_with_words(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            song = d / "song.wav"
            sr = 48000
            with wave.open(str(song), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
                w.writeframes(np.zeros(sr * 4, dtype="<i2").tobytes())
            words = d / "words"
            words.mkdir()
            for k in tm.KINDS:
                with wave.open(str(words / f"{k}.wav"), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
                    w.writeframes((np.sin(np.arange(2400) / 5) * 8000).astype("<i2").tobytes())
            moments = [{"t": 1.0, "kind": "tap", "big": 0, "dur": 0}, {"t": 2.0, "kind": "held", "big": 0, "dur": 0.5}]
            out = tm.make_clip(song, moments, d / "clip.wav", words=words)
            with wave.open(out) as w:
                x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float)
            loud = lambda t0, t1: np.abs(x[int(t0 * sr):int(t1 * sr)]).max()
            self.assertGreater(loud(1.0, 1.04), 5000)        # the click
            self.assertGreater(loud(2.5, 2.54), 2000)        # the held moment's end
            self.assertLess(loud(0.2, 0.9), 10)              # silence elsewhere


if __name__ == "__main__":
    unittest.main()
