"""Opt-in: the real recorder page, end to end, in headless Chrome.

    GUNKATA_BROWSER_TEST=1 python3 -m unittest tests.test_motion_browser

Serves a generated tone (no music) from a temp folder, opens the page with
#selftest in a throwaway Chrome profile (desktop rehearsal with a scripted
lean, punch and mark), waits for the log to arrive and analyses it. Skipped
unless the variable is set and Chrome is found (CHROME=/path overrides).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import motion_events as me  # noqa: E402
import motion_server as ms  # noqa: E402


def find_chrome():
    for c in (os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if c and Path(c).exists():
            return c
    return None


CHROME = find_chrome()


@unittest.skipUnless(os.environ.get("GUNKATA_BROWSER_TEST") == "1" and CHROME,
                     "set GUNKATA_BROWSER_TEST=1 (needs Chrome)")
class TestRecorderInBrowser(unittest.TestCase):
    def run_page(self, d, anchor):
        """Serve a tone from d, open the page at #anchor in headless Chrome, return the logs that arrive."""
        if True:
            songs, out = d / "songs", d / "out"
            songs.mkdir()
            sr = 48000
            t = np.arange(sr * 10) / sr
            x = 0.2 * np.sin(2 * np.pi * 440 * t) * (np.mod(t, 0.5) < 0.05)
            with wave.open(str(songs / "tone.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sr)
                w.writeframes((x * 32767).astype("<i2").tobytes())
            (songs / "tone.grid.json").write_text('{"bpm": 120, "offset": 0}')
            httpd = ms.make_server(songs, out, "127.0.0.1", 0, quiet=True)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            port = httpd.server_address[1]
            errlog = open(d / "chrome.log", "w")
            proc = subprocess.Popen(
                [CHROME, "--headless=new", f"--user-data-dir={d / 'profile'}", "--no-first-run",
                 "--autoplay-policy=no-user-gesture-required", f"http://localhost:{port}/#{anchor}"],
                stdout=subprocess.DEVNULL, stderr=errlog)
            try:
                logs = []
                for _ in range(120):   # a cold Chrome start can take a while
                    time.sleep(0.5)
                    logs = list(out.rglob("*.json"))
                    if logs:
                        break
            finally:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                errlog.close()
                httpd.shutdown()
                httpd.server_close()
            self.assertEqual(len(logs), 1, "no log arrived from the page: " + (d / "chrome.log").read_text()[-3000:])
            return logs

    def test_selftest_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            logs = self.run_page(d, "selftest")
            res = me.analyse(logs[0], d, make_plot=False)
            kinds = [e.kind for e in res["events"]]
            self.assertIn("lean", kinds)
            self.assertIn("punch", kinds)
            self.assertIn("mark", kinds)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(os.environ.get("GUNKATA_BROWSER_TEST") == "1" and CHROME,
                     "set GUNKATA_BROWSER_TEST=1 (needs Chrome)")
class TestTapModeInBrowser(TestRecorderInBrowser):
    def test_selftest_round_trip(self):
        pass

    def test_tap_mode_round_trip(self):
        import tap_moments as tm
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            logs = self.run_page(d, "taptest")
            log = json.loads(logs[0].read_text())
            self.assertEqual(log["meta"]["mode"], "tap")
            self.assertEqual([r[2] for r in log["rows"]], ["tap", "big", "held", "change", "tap"])
            moments = tm.log_moments(log)
            # the jump back to 0 replaced the first tap and the big one; the held and the change remain
            self.assertEqual([m["kind"] for m in moments], ["tap", "held", "change"])
            self.assertAlmostEqual(moments[0]["t"], 0.7, delta=0.05)
            self.assertAlmostEqual(moments[1]["dur"], 0.5, delta=0.05)
