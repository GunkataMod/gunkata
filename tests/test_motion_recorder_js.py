"""The recorder page's logic under Node (skipped without node): the clock, the
buttons, the log, a simulated desktop rehearsal whose log the analyser reads,
and a syntax check of the page's WebXR script."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "tools" / "motion_recorder.html"
sys.path.insert(0, str(ROOT / "tools"))

import motion_events as me  # noqa: E402
import motion_server as ms  # noqa: E402
import tap_moments as tm  # noqa: E402

NODE = shutil.which("node")

SCRIPT = r"""
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const html = fs.readFileSync(process.argv[2], 'utf8');
const core = html.match(/<script id="motion-core">([\s\S]*?)<\/script>/)[1];
const ui = html.match(/<\/script>\s*<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(ui, { filename: 'ui.js' });          // the page's own script parses
const sandbox = { module: { exports: {} } };
vm.runInNewContext(core, sandbox, { filename: 'core.js' });
const C = sandbox.module.exports;
// arrays made inside the vm context are another realm's: compare as JSON
const same = (a, b) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b));

// --- clock: output timestamp extrapolated to the frame, start, offset
const clock = { startCtx: 10, songFrom: 0, running: true, offsetMs: 0 };
const ts = { contextTime: 12.0, performanceTime: 5000 };
assert(Math.abs(C.songTime(clock, ts, 5000) - 2.0) < 1e-9);
assert(Math.abs(C.songTime(clock, ts, 5500) - 2.5) < 1e-9);
clock.offsetMs = 40;
assert(Math.abs(C.songTime(clock, ts, 5000) - 1.96) < 1e-9);
clock.offsetMs = 0;
// countdown: before the start time the song position is negative
assert(Math.abs(C.songTime(clock, { contextTime: 7, performanceTime: 1 }, 1) + 3) < 1e-9);
// fallback without a timestamp: scheduling clock minus reported latency
const fb = { startCtx: 1, songFrom: 0, running: true, currentTime: 3.0, outputLatency: 0.05 };
assert(Math.abs(C.songTime(fb, null, 0) - 1.95) < 1e-9);
// paused: frozen
const pz = { startCtx: 1, songFrom: 0, running: false, frozenCtx: 4.0 };
assert(Math.abs(C.songTime(pz, ts, 99999) - 3.0) < 1e-9);
// restart from a position
assert(Math.abs(C.songTime({ startCtx: 10, songFrom: 30, running: true }, ts, 5000) - 32) < 1e-9);

// --- gamepads and actions
const pressed = (ids, n) => ({ buttons: Array.from({ length: n || 7 }, (_, i) => ({ pressed: ids.includes(i), value: ids.includes(i) ? 1 : 0 })), axes: [0, 0, 0.5, -1] });
const g = C.gamepadState(pressed([0, 4]));
assert.strictEqual(g.mask, (1 << 0) | (1 << 4)); assert.strictEqual(g.trigger, 1); assert.strictEqual(g.sx, 0.5);
const rec = new C.Recorder({ song: 'x' });
const head = { p: [0, 1.7, 0], q: [0, 0, 0, 1] };
const hands = (lb, rb) => ({ l: { grip: head, aim: head, gp: C.gamepadState(pressed(lb)) }, r: { grip: head, aim: head, gp: C.gamepadState(pressed(rb)) } });
let acts = [];
acts = acts.concat(rec.frame(0.0, 0, head, hands([], []), false));
acts = acts.concat(rec.frame(0.1, 100, head, hands([], [4]), false));   // A down: mark
acts = acts.concat(rec.frame(0.2, 200, head, hands([], [4]), false));   // held: no second mark
acts = acts.concat(rec.frame(0.3, 300, head, hands([4], [5]), false));  // X: mark, B: pause
same(acts, ['mark', 'mark', 'pause']);
same(rec.marks.map(m => m.by), ['A', 'X']);
let r2 = [];
for (let tf = 400; tf <= 1600; tf += 100) r2 = r2.concat(rec.frame(tf / 1000, tf, head, hands([5], []), false));
same(r2, ['restart']);                               // Y held one second, once
assert.strictEqual(rec.rows[0].length, C.COLUMNS.length);
// a missing controller is nulls, not a crash
rec.frame(2, 2000, null, { l: null, r: null }, true);
const last = rec.rows[rec.rows.length - 1];
assert.strictEqual(last.length, C.COLUMNS.length); assert.strictEqual(last[4], null); assert.strictEqual(last[3], 1);

// --- a desktop rehearsal: 12 s at 72 Hz, lean right at 2-4 s, punch at 6 s, mark at 8 s
const d = new C.Recorder({ song: 'synthetic.wav', mode: 'desktop', bpm: 120, offset: 0, beats_per_bar: 4 });
const st = { mx: 0, my: 0, punch: { l: null, r: null }, markUntil: 0 };
const dclock = { startCtx: 2, songFrom: 0, running: true, offsetMs: 0 };
for (let i = 0; i < 14 * 72; i++) {
  const now = 1000 + i * 1000 / 72;                       // performance.now() ms
  const tsx = { contextTime: (now - 1000) / 1000, performanceTime: now };
  const t = C.songTime(dclock, tsx, now);              // starts at -2 s (countdown)
  st.mx = (t > 2 && t < 4) ? 0.6 : 0;
  if (Math.abs(t - 6) < 0.007 && st.punch.r == null) st.punch.r = now;
  if (Math.abs(t - 8) < 0.007) st.markUntil = now + 50;
  const pose = C.desktopPose(st, now);
  d.frame(t, now, pose.head, pose.hands, false);
}
const log = d.finish({ why: 'test' });
assert.strictEqual(log.format, 'gunkata-motion/1');
assert(Math.abs(log.meta.frame_rate - 72) < 0.5);
assert.strictEqual(log.marks.length, 1);
fs.writeFileSync(process.argv[3], JSON.stringify(log));
assert.strictEqual(C.fmtTime(65.4), '1:05'); assert.strictEqual(C.fmtTime(-3), '-0:03');
const b = C.beatAt(2.25, 120, 0, 4); assert.strictEqual(b.index, 4); assert(b.downbeat); assert(Math.abs(b.phase - 0.5) < 1e-9);
// --- tap mode
const T = new C.TapRecorder({ song: 's.wav', mode: 'tap' });
T.down('k', 'tap', 1.0, 'key', 0.04); assert(T.down('k', 'tap', 1.05, 'key', 0.04) === null);   // no double press
T.up('k', 1.1);                                                     // short: a tap
T.down('k', 'tap', 2.0, 'key', 0.04);                               // no pass yet: ignored
T.startPass(0, null);
T.down('k', 'tap', 1.0, 'key', 0.04); T.up('k', 1.1);
T.down('g', 'big', 2.0, 'key', 0.04); T.up('g', 2.05);
T.down('k', 'tap', 3.0, 'key', 0.04); T.up('k', 3.6);               // held 0.6 s
T.change(4.0, 'key', 0.04);
T.down('k', 'tap', 5.0, 'key', 0.04);
T.endPass(5.5);                                                     // closes the press at the pass end: held 0.5
same(T.rows.map(r => r[2]), ['tap', 'big', 'held', 'change', 'held']);
assert(Math.abs(T.rows[0][1] - 0.96) < 1e-9 && T.rows[1][6] === 1 && Math.abs(T.rows[2][3] - 0.6) < 1e-9);
T.startPass(0.5, null); T.down('k', 'tap', 1.5, 'key', 0.04); T.up('k', 1.55); T.endPass(2.5);   // replaces 0.5-2.5
same(T.moments().map(m => m.kind), ['tap', 'held', 'change', 'held']);
for (let p = 0; p < 3; p++) {                                       // a loop 6-8 s, three passes
  T.startPass(6, 7);
  [6.2, 6.7, 7.4].forEach((x, i) => { if (!(p === 2 && i === 2)) { T.down('k', 'tap', x + p * 0.01, 'key', 0); T.up('k', x + p * 0.01 + 0.05); } });
  if (p === 0) { T.down('k', 'tap', 7.8, 'key', 0); T.up('k', 7.85); }          // once only: dropped
  T.endPass(8);
}
const loopM = T.moments().filter(m => m.t >= 6);
same(loopM.map(m => [Math.round(m.t * 100) / 100, m.hits, m.of]), [[6.21, 3, 3], [6.71, 3, 3], [7.41, 2, 3]]);
fs.writeFileSync(process.argv[4], JSON.stringify(T.finish({})));
// calibration: taps 30 ms late with a little scatter
const clicks = Array.from({ length: 40 }, (_, i) => 10 + i * 0.6);
const taps = clicks.map((c, i) => c + 0.03 + (i % 2 ? 0.01 : -0.01));
const cal = C.calibrate(taps, clicks);
assert.strictEqual(cal.n, 40); assert(Math.abs(cal.offset_ms - 30) <= 10); assert(cal.spread_ms >= 9 && cal.spread_ms <= 11);
assert.strictEqual(C.calibrate(taps.slice(0, 5), clicks).offset_ms, null);
console.log('ok');
"""


@unittest.skipUnless(NODE, "node is not installed")
class TestRecorderPage(unittest.TestCase):
    def test_core_and_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            js = Path(d) / "check.js"
            js.write_text(SCRIPT)
            log_path = Path(d) / "desk.json"
            tap_path = Path(d) / "tap.json"
            res = subprocess.run([NODE, str(js), str(PAGE), str(log_path), str(tap_path)], capture_output=True,
                                 text=True, timeout=60)
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            # the page's merge and the analyser's merge agree on the same log
            tap = json.loads(tap_path.read_text())
            self.assertIsNone(ms.validate_log(tap))
            py = tm.log_moments(tap)
            self.assertEqual([(round(m["t"], 4), m["kind"]) for m in py],
                             [(round(m["t"], 4), m["kind"]) for m in tap["moments"]])
            log = json.loads(log_path.read_text())
            self.assertIsNone(ms.validate_log(log))
            out = me.analyse(log_path, d)
            ev = out["events"]
            leans = [e for e in ev if e.kind == "lean"]
            self.assertEqual(len(leans), 1)
            self.assertEqual(leans[0].side, "right")
            self.assertAlmostEqual(leans[0].amplitude, 0.27, delta=0.02)
            punches = [e for e in ev if e.kind == "punch"]
            self.assertEqual([p.side for p in punches], ["right"])
            self.assertAlmostEqual(punches[0].t, 6.05, delta=0.1)
            self.assertEqual([round(e.t) for e in ev if e.kind == "mark"], [8])
            self.assertEqual(out["tracks"].frame.source, "countdown")

    def test_page_is_self_contained(self):
        html = PAGE.read_text()
        self.assertNotRegex(html, r"(src|href)\s*=\s*[\"']https?://")
        self.assertNotRegex(html, r"@import|<link\b")
        self.assertEqual(len(re.findall(r"<script\b[^>]*\bsrc=", html)), 0)


if __name__ == "__main__":
    unittest.main()
