"""The motion recorder's server: song list, song files, traversal refused, logs written."""

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import motion_server as ms  # noqa: E402


def tiny_log(rows=3):
    cols = ["t", "tf", "take", "paused"]
    return {"format": ms.LOG_FORMAT, "meta": {"song": "a.wav"}, "columns": cols,
            "rows": [[i * 0.01, i * 10.0, 0, 0] for i in range(rows)], "marks": [], "events": []}


class TestServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.songs = base / "songs"
        self.out = base / "out"
        self.songs.mkdir()
        (self.songs / "a.wav").write_bytes(b"RIFFfake")
        (self.songs / "b song.mp3").write_bytes(b"ID3fake")
        (self.songs / "a.grid.json").write_text(json.dumps({"bpm": 128, "offset": 0.25}))
        (self.songs / "notes.txt").write_text("not audio")
        (self.songs / ".hidden.mp3").write_bytes(b"x")
        (base / "secret.mp3").write_bytes(b"SECRET")
        try:
            os.symlink(base / "secret.mp3", self.songs / "link.mp3")
        except OSError:
            pass
        self.httpd = ms.make_server(self.songs, self.out, "127.0.0.1", 0, quiet=True)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def post(self, path, body: bytes):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body,
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_binds_localhost_by_default(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")

    def test_page(self):
        code, body, headers = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn(b"motion-core", body)
        self.assertIn("connect-src 'self'", headers["Content-Security-Policy"])
        # the page loads nothing from outside: no http(s) URLs in src/href
        text = body.decode()
        self.assertNotRegex(text, r"(src|href)\s*=\s*[\"']https?://")

    def test_song_list(self):
        code, body, _ = self.get("/api/songs")
        songs = json.loads(body)["songs"]
        self.assertEqual([s["name"] for s in songs if s["name"] != "link.mp3"], ["a.wav", "b song.mp3"])
        a = songs[0]
        self.assertEqual((a["bpm"], a["offset"], a["beats_per_bar"]), (128.0, 0.25, 4))

    def test_song_file(self):
        code, body, headers = self.get("/songs/b%20song.mp3")
        self.assertEqual((code, body), (200, b"ID3fake"))
        self.assertEqual(headers["Content-Type"], "audio/mpeg")

    def test_traversal_refused(self):
        for p in ("/songs/..%2Fsecret.mp3", "/songs/%2e%2e%2fsecret.mp3", "/songs/../secret.mp3",
                  "/songs/notes.txt", "/songs/.hidden.mp3", "/songs/link.mp3", "/songs/",
                  "/songs/..%5Csecret.mp3", "/songs/%2Fetc%2Fpasswd", "/../secret.mp3",
                  "/tools/motion_server.py"):
            code, body, _ = self.get(p)
            self.assertEqual(code, 404, p)
            self.assertNotIn(b"SECRET", body, p)

    def test_log_written(self):
        code, d = self.post("/api/log?song=a.wav", json.dumps(tiny_log()).encode())
        self.assertEqual(code, 200, d)
        files = list((self.out / "a").glob("*.json"))
        self.assertEqual(len(files), 1)
        self.assertEqual(json.loads(files[0].read_text())["rows"][2][0], 0.02)
        # a second log in the same second gets its own file
        self.post("/api/log?song=a.wav", json.dumps(tiny_log()).encode())
        self.assertEqual(len(list((self.out / "a").glob("*.json"))), 2)

    def test_log_song_name_cannot_escape(self):
        code, d = self.post("/api/log?song=../../evil/x.wav", json.dumps(tiny_log()).encode())
        self.assertEqual(code, 200)
        written = [p for p in self.out.rglob("*.json")]
        self.assertEqual(len(written), 1)
        self.assertEqual(written[0].parent.parent, self.out)
        self.assertFalse((Path(self.tmp.name) / "evil").exists())

    def test_bad_logs_refused(self):
        for body in (b"not json", json.dumps({"format": "other"}).encode(),
                     json.dumps({"format": ms.LOG_FORMAT, "columns": ["a"], "rows": [[1, 2]]}).encode()):
            code, d = self.post("/api/log?song=a.wav", body)
            self.assertEqual(code, 400, body)
        self.assertFalse(self.out.exists() and any(self.out.rglob("*.json")))

    def test_safe_stem(self):
        self.assertEqual(ms.safe_stem("../../x y!.wav"), "x y")
        self.assertEqual(ms.safe_stem(""), "unnamed")
        self.assertEqual(ms.safe_stem("..\\..\\a.mp3"), "a")


if __name__ == "__main__":
    unittest.main()
