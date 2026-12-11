#!/usr/bin/env python3
"""Serve the choreography recorder to a headset browser and keep its logs.

Standard library only. It serves one page (tools/motion_recorder.html), the
audio files of one folder the person names, and receives each finished
recording into local-scenes/motion/<song>/<timestamp>.json.

    python3 tools/motion_server.py --songs "/path/to/my/songs"
    # then, with the lead's adb reverse in place, open http://localhost:8765
    # in the Quest browser (docs/motion_capture.md)

It binds to 127.0.0.1 by default: with `adb reverse` the headset reaches it
through the USB (or wireless adb) link, and nothing on the network can. The
songs and the logs never leave this computer. --host 0.0.0.0 with --cert and
--key serves HTTPS on the LAN instead (a self-signed certificate the person
accepts once in the headset browser).

A song can carry its beat grid for the page's beat pulse: a sidecar
`<stem>.grid.json` ({"bpm": 120, "offset": 0.17, "beats_per_bar": 4}) or the
`<stem>.rhythm.json` that `python3 -m gunkata rhythm` writes, next to it.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import ssl
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
PAGE = Path(__file__).resolve().parent / "motion_recorder.html"
DEFAULT_OUT = ROOT / "local-scenes" / "motion"
DEFAULT_PORT = 8765
AUDIO_TYPES = {
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
    ".opus": "audio/ogg",
}
MAX_LOG_BYTES = 256 * 1024 * 1024
LOG_FORMAT = "gunkata-motion/1"


def list_songs(songs_dir: Path) -> list[dict]:
    """The audio files directly inside songs_dir (no subfolders), with any grid."""
    out = []
    if not songs_dir.is_dir():
        return out
    for p in sorted(songs_dir.iterdir(), key=lambda q: q.name.lower()):
        if not p.is_file() or p.name.startswith("."):
            continue
        if p.suffix.lower() not in AUDIO_TYPES:
            continue
        entry = {"name": p.name, "bytes": p.stat().st_size}
        entry.update(read_grid(p))
        out.append(entry)
    return out


def read_grid(audio: Path) -> dict:
    """bpm/offset/beats_per_bar from a sidecar, or {} when there is none."""
    for side in (audio.with_suffix(".grid.json"), audio.with_suffix(".rhythm.json")):
        if not side.is_file():
            continue
        try:
            data = json.loads(side.read_text())
        except (OSError, ValueError):
            continue
        grid = data.get("grid", data) if isinstance(data, dict) else {}
        try:
            out = {"bpm": float(grid["bpm"]), "offset": float(grid.get("offset", 0.0))}
        except (KeyError, TypeError, ValueError):
            continue
        bpb = grid.get("beats_per_bar", data.get("beats_per_bar", 4))
        try:
            out["beats_per_bar"] = int(bpb)
        except (TypeError, ValueError):
            out["beats_per_bar"] = 4
        return out
    return {}


def resolve_song(songs_dir: Path, name: str) -> Path | None:
    """The file for a song name, or None. Only names in the listing are served:
    no separators, no dot-files, no '..', and the resolved path must sit
    directly in songs_dir (a symlink pointing elsewhere is refused)."""
    if not name or "/" in name or "\\" in name or "\x00" in name:
        return None
    if name.startswith(".") or name in (".", ".."):
        return None
    if Path(name).suffix.lower() not in AUDIO_TYPES:
        return None
    base = songs_dir.resolve()
    cand = (songs_dir / name)
    try:
        real = cand.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if real.parent != base or not real.is_file():
        return None
    return real


def safe_stem(song: str) -> str:
    """A folder name for a song's logs: its stem, reduced to safe characters."""
    stem = Path(song.replace("\\", "/").split("/")[-1]).stem
    stem = re.sub(r"[^A-Za-z0-9 _.\-]+", "_", stem).strip(" ._")
    return stem[:80] or "unnamed"


def save_log(out_dir: Path, song: str, payload: dict, now: _dt.datetime | None = None) -> Path:
    now = now or _dt.datetime.now()
    folder = out_dir / safe_stem(song)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y%m%d-%H%M%S")
    path = folder / f"{stamp}.json"
    n = 1
    while path.exists():
        n += 1
        path = folder / f"{stamp}-{n}.json"
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(payload, separators=(",", ":")))
    os.replace(tmp, path)
    return path


def validate_log(payload) -> str | None:
    """None if the payload looks like a recorder log, else the reason."""
    if not isinstance(payload, dict):
        return "not a JSON object"
    if payload.get("format") != LOG_FORMAT:
        return f"format is not {LOG_FORMAT}"
    cols, rows = payload.get("columns"), payload.get("rows")
    if not isinstance(cols, list) or not isinstance(rows, list):
        return "columns and rows must be lists"
    for r in rows[:5]:
        if not isinstance(r, list) or len(r) != len(cols):
            return "a row does not match the columns"
    return None


def make_handler(songs_dir: Path, out_dir: Path, page: Path = PAGE, quiet: bool = False):
    songs_dir = Path(songs_dir)
    out_dir = Path(out_dir)

    class Handler(BaseHTTPRequestHandler):
        server_version = "GunkataMotion/1"

        def log_message(self, fmt, *args):  # noqa: N802
            if not quiet:
                sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

        def _send(self, code, body: bytes, ctype="application/json", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj).encode())

        def do_HEAD(self):  # noqa: N802
            self.do_GET()

        def do_GET(self):  # noqa: N802
            url = urlparse(self.path)
            path = url.path
            if path in ("/", "/index.html"):
                try:
                    body = page.read_bytes()
                except OSError:
                    return self._json(500, {"error": "recorder page missing"})
                csp = ("default-src 'self'; script-src 'self' 'unsafe-inline'; "
                       "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                       "media-src 'self' blob:; connect-src 'self'")
                return self._send(200, body, "text/html; charset=utf-8",
                                  {"Content-Security-Policy": csp})
            if path == "/api/songs":
                return self._json(200, {"songs": list_songs(songs_dir)})
            if path.startswith("/songs/"):
                name = unquote(path[len("/songs/"):])
                real = resolve_song(songs_dir, name)
                if real is None:
                    return self._json(404, {"error": "no such song"})
                ctype = AUDIO_TYPES[real.suffix.lower()]
                return self._send(200, real.read_bytes(), ctype)
            if path == "/api/ping":
                return self._json(200, {"ok": True})
            return self._json(404, {"error": "not found"})

        def do_POST(self):  # noqa: N802
            url = urlparse(self.path)
            if url.path != "/api/log":
                return self._json(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if length <= 0 or length > MAX_LOG_BYTES:
                return self._json(413 if length > MAX_LOG_BYTES else 400,
                                  {"error": "bad length"})
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw)
            except ValueError:
                return self._json(400, {"error": "not JSON"})
            why = validate_log(payload)
            if why:
                return self._json(400, {"error": why})
            song = (parse_qs(url.query).get("song") or [""])[0] or \
                str(payload.get("meta", {}).get("song", ""))
            path = save_log(out_dir, song, payload)
            try:
                shown = str(path.relative_to(ROOT))
            except ValueError:
                shown = str(path)
            if not quiet:
                sys.stderr.write(f"saved {shown} ({len(payload['rows'])} rows)\n")
            return self._json(200, {"ok": True, "saved": shown, "rows": len(payload["rows"])})

    return Handler


def make_server(songs_dir, out_dir=DEFAULT_OUT, host="127.0.0.1", port=DEFAULT_PORT,
                cert=None, key=None, quiet=False):
    httpd = ThreadingHTTPServer((host, port), make_handler(Path(songs_dir), Path(out_dir), quiet=quiet))
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    return httpd


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--songs", required=True, help="folder holding the audio files to offer")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="where logs go (default local-scenes/motion)")
    ap.add_argument("--host", default="127.0.0.1", help="address to bind (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--cert", help="PEM certificate: serve HTTPS (for the LAN route)")
    ap.add_argument("--key", help="PEM private key for --cert")
    a = ap.parse_args(argv)
    songs = Path(a.songs).expanduser()
    if not songs.is_dir():
        print(f"No such folder: {songs}", file=sys.stderr)
        return 2
    if bool(a.cert) != bool(a.key):
        print("--cert and --key go together", file=sys.stderr)
        return 2
    loop = a.host in ("127.0.0.1", "localhost", "::1")
    if not loop and not a.cert:
        print("Warning: plain HTTP on a network address. The headset browser will not "
              "allow WebXR there (not a secure context) and anyone on the network can "
              "fetch the songs. Use --cert/--key, or the default localhost with adb reverse.",
              file=sys.stderr)
    httpd = make_server(songs, a.out, a.host, a.port, a.cert, a.key)
    scheme = "https" if a.cert else "http"
    n = len(list_songs(songs))
    print(f"Serving {n} song(s) from {songs}")
    print(f"Logs go to {Path(a.out).resolve()}")
    print(f"Open {scheme}://{'localhost' if loop else a.host}:{a.port}/  (Ctrl-C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
