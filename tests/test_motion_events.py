"""The motion analyser on synthetic recordings: a sine lean, a squat, a punch,
an aim snap, a rest and a mark, in a lane faced straight and turned."""

import csv
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import motion_events as me  # noqa: E402

COLUMNS = ["t", "tf", "take", "paused", "hx", "hy", "hz", "hqx", "hqy", "hqz", "hqw"]
for _s in "lr":
    for _k in "ga":
        COLUMNS += [_s + _k + c for c in ("x", "y", "z", "qx", "qy", "qz", "qw")]
    COLUMNS += [_s + "trig", _s + "sq", _s + "btn", _s + "sx", _s + "sy"]


def yaw_quat(yaw_left):
    return [0.0, math.sin(yaw_left / 2), 0.0, math.cos(yaw_left / 2)]


def synth(fn, start=-2.0, end=20.0, fps=72.0, facing=0.0, origin=(0.3, 0.0, -0.4), marks=(), take=0):
    """fn(t) -> dict(lat, height, rhand=(lat, up, ahead) rel. to head, aim_right_deg).
    facing: the player's WebXR yaw (positive = turned left); origin: lane centre."""
    rows = []
    c, s = math.cos(facing), math.sin(facing)

    def world(lat, y, ahead):
        # lane frame -> world: forward is (-sin f, 0, -cos f), right is (cos f, 0, -sin f)
        return [origin[0] + lat * c - ahead * s, y, origin[2] - lat * s - ahead * c]

    n = int((end - start) * fps)
    for i in range(n):
        t = start + i / fps
        st = fn(t)
        lat, h = st.get("lat", 0.0), st.get("height", 1.7)
        head = world(lat, h, 0.0)
        hq = yaw_quat(facing)
        row = [t, 1000 + (t - start) * 1000, take, 0] + head + hq
        for side in "lr":
            rel = st.get(side + "hand", (0.22 if side == "r" else -0.22, -0.45, 0.3))
            p = world(lat + rel[0], h + rel[1], rel[2])
            q = yaw_quat(facing - math.radians(st.get("aim", 0.0) if side == "r" else 0.0))
            pose = p + q
            row += pose + pose + [0, 0, 0, 0, 0]
        rows.append([round(v, 5) if isinstance(v, float) else v for v in row])
    return {"format": "gunkata-motion/1",
            "meta": {"song": "synthetic.wav", "mode": "test", "bpm": 120.0, "offset": 0.0, "beats_per_bar": 4,
                     "frame_rate": fps},
            "columns": list(COLUMNS), "rows": rows,
            "marks": [{"t": m, "take": take, "by": "A"} for m in marks], "events": []}


def scene(t):
    st = {}
    if 0 <= t < 8:
        st["lat"] = 0.25 * math.sin(2 * math.pi * t / 4)          # right at 1 and 5, left at 3 and 7
    if 9.6 <= t < 11.2:                                          # squat: down 0.35 m, bottom at 10.2-10.6
        u = t - 9.6
        if u < 0.6:
            d = 0.35 * (1 - math.cos(math.pi * u / 0.6)) / 2
        elif u < 1.0:
            d = 0.35
        else:
            d = 0.35 * (1 + math.cos(math.pi * (u - 1.0) / 0.6)) / 2
        st["height"] = 1.7 - d
    if 14.0 <= t < 14.45:                                        # right punch forward
        u = t - 14.0
        ext = 0.4 * math.sin(math.pi * u / 0.24) if u < 0.12 else 0.4 * math.cos(math.pi * (u - 0.12) / 0.66)
        st["rhand"] = (0.22, -0.45, 0.3 + max(0.0, ext))
    if t >= 17.0:                                                # gun snaps 60 degrees right
        st["aim"] = min(60.0, (t - 17.0) / 0.1 * 60.0)
    return st


class TestAnalyser(unittest.TestCase):
    def run_scene(self, facing=0.0):
        log = synth(scene, facing=facing, marks=(12.0,))
        tr = me.build_tracks(log)
        return tr, me.find_events(tr, log)

    def check_events(self, ev):
        leans = [e for e in ev if e.kind == "lean"]
        self.assertEqual([e.side for e in leans], ["right", "left", "right", "left"])
        for e, want in zip(leans, (1, 3, 5, 7)):
            self.assertAlmostEqual(e.t, want, delta=0.1)
            self.assertAlmostEqual(e.amplitude, 0.25, delta=0.02)
        ducks = [e for e in ev if e.kind == "duck"]
        self.assertEqual(len(ducks), 1)
        self.assertAlmostEqual(ducks[0].amplitude, 0.35, delta=0.02)
        self.assertTrue(10.1 <= ducks[0].t <= 10.7)
        self.assertEqual(len([e for e in ev if e.kind == "rise"]), 1)
        punches = [e for e in ev if e.kind == "punch"]
        self.assertEqual(len(punches), 1, punches)
        self.assertEqual(punches[0].side, "right")
        self.assertTrue(punches[0].detail.startswith("forward"))
        self.assertAlmostEqual(punches[0].t, 14.06, delta=0.08)
        snaps = [e for e in ev if e.kind == "snap"]
        self.assertEqual(len(snaps), 1)
        self.assertEqual(snaps[0].side, "right")
        self.assertAlmostEqual(snaps[0].t, 17.05, delta=0.08)
        rests = [e for e in ev if e.kind == "rest"]
        self.assertTrue(any(e.start <= 18.0 and e.end >= 19.5 for e in rests))
        self.assertEqual([e.t for e in ev if e.kind == "mark"], [12.0])

    def test_events_facing_forward(self):
        tr, ev = self.run_scene()
        self.assertEqual(tr.frame.source, "countdown")
        self.assertAlmostEqual(tr.frame.stand, 1.7, delta=0.01)
        self.check_events(ev)

    def test_events_in_a_turned_room(self):
        tr, ev = self.run_scene(facing=math.radians(70))
        self.assertAlmostEqual(tr.frame.yaw, math.radians(70), delta=1e-3)
        self.check_events(ev)

    def test_still_player_has_no_motion_events(self):
        log = synth(lambda t: {}, end=10.0)
        ev = me.find_events(me.build_tracks(log), log)
        self.assertEqual({e.kind for e in ev}, {"rest"})

    def test_bars_and_outputs(self):
        log = synth(scene, marks=(12.0,))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "take.json"
            import json
            p.write_text(json.dumps(log))
            res = me.analyse(p, d)
            for f in res["files"].values():
                self.assertTrue(Path(f).is_file(), f)
            bars = {r["bar"]: r for r in res["bars"]}
            # 120 BPM, 4/4: bar n starts at 2(n-1) s. Punch at 14.06 -> bar 8; duck at ~10.4 -> bar 6.
            self.assertEqual(bars[8]["punch_right"], 1)
            self.assertEqual(bars[6]["ducks"], 1)
            self.assertGreaterEqual(bars[6]["duck_cm"], 33)
            self.assertEqual(bars[7]["marks"], 1)
            self.assertGreaterEqual(bars[9]["aim_travel_deg"], 55)
            self.assertGreaterEqual(bars[9]["widest_swing_deg"], 55)
            with open(res["files"]["events"]) as fh:
                rows = list(csv.DictReader(fh))
            punch = [r for r in rows if r["kind"] == "punch"][0]
            self.assertEqual(punch["bar"], "8")
            self.assertIn("| bar |", Path(res["files"]["bars_md"]).read_text())

    def test_pauses_and_takes(self):
        a = synth(scene, end=5.0, take=0)
        b = synth(lambda t: {"lat": 0.3} if 1 < t < 2 else {}, end=5.0, take=1)
        a["rows"] += b["rows"]
        # a paused stretch in take 1 at a lean is ignored
        for r in a["rows"]:
            if r[2] == 1 and 3.0 < r[0] < 3.5:
                r[3] = 1
                r[4] += 1.0
        tr = me.build_tracks(a)
        self.assertEqual(tr.take, 1)
        ev = me.find_events(tr, a)
        self.assertEqual([e.side for e in ev if e.kind == "lean"], ["right"])

    def test_quaternion_helpers(self):
        q = np.array([yaw_quat(math.radians(90))])
        f = me.quat_rotate(q, (0, 0, -1))[0]
        self.assertTrue(np.allclose(f, [-1, 0, 0], atol=1e-9))   # turned left faces -x
        self.assertAlmostEqual(me.heading(q)[0], math.radians(90))

    def test_timing_against_beats(self):
        g = me.Grid(120, 0.0, 4)
        ev = [me.Event("punch", b * 0.5 + 0.03) for b in range(8)] + [me.Event("lean", 0.2)]
        med, q25, q75, n = me.timing_against_beats(ev, g)
        self.assertEqual(n, 8)
        self.assertAlmostEqual(med, 30.0, places=6)
        self.assertIsNone(me.timing_against_beats(ev[:2], g))

    def test_grid(self):
        g = me.Grid(120, 0.5, 4)
        self.assertEqual(g.bar_beat(0.5), (1, 1.0))
        self.assertEqual(g.bar_beat(2.5)[0], 2)
        self.assertAlmostEqual(g.bar_beat(1.25)[1], 2.5)


if __name__ == "__main__":
    unittest.main()
