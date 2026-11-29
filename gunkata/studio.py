"""Offline browser interface and implementation of the Gunkata Studio API."""

from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Timer, BoundedSemaphore
from urllib.parse import urlsplit
from uuid import uuid4
import json
import shutil
import sys
import webbrowser

from .audio import DEMO_DURATION, analyze_audio, make_demo, convert_to_ogg
from .generate import plan
from .scene import inspect_scene

HOST = "127.0.0.1"
UI = Path(__file__).with_name("ui")
UPLOAD_LIMIT = 128 * 1024 * 1024
MIME_TYPES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/studio.css": ("studio.css", "text/css; charset=utf-8"),
    "/studio.js": ("studio.js", "text/javascript; charset=utf-8"),
}


class StudioServer(ThreadingHTTPServer):
    daemon_threads = False

    def __init__(self, port, folder):
        super().__init__((HOST, port), StudioHandler)
        self.folder = Path(folder)
        self.assets = {}
        self.assets_lock = Lock()
        self.upload_slots = BoundedSemaphore(8)
        self.demo = self.folder / "demo.wav"
        make_demo(self.demo)

    @property
    def address(self):
        return f"{HOST}:{self.server_port}"

    def add_asset(self, kind, producer):
        key = uuid4().hex
        asset = self.folder / key
        if not self.upload_slots.acquire(blocking=False):
            raise ValueError("Too many files are being processed. Try again in a moment.")
        try:
            data = producer(asset)
            with self.assets_lock:
                self.assets[key] = (kind, asset, data)
                if len(self.assets) > 16:
                    oldest = next(iter(self.assets))
                    self.assets.pop(oldest)[1].unlink(missing_ok=True)
            return key, data
        except BaseException:
            asset.unlink(missing_ok=True)
            raise
        finally:
            self.upload_slots.release()

    def materialize(self, key, kind, destination):
        if key is None and kind == "audio":
            return self.demo, {"duration": DEMO_DURATION}
        if not isinstance(key, str):
            raise ValueError(f"Choose a {kind} file first.")
        with self.assets_lock:
            asset = self.assets.get(key)
            if asset is None or asset[0] != kind:
                raise ValueError(f"Choose the {kind} file again. Its local copy has expired.")
            shutil.copyfile(asset[1], destination)
            return destination, asset[2]


class StudioHandler(BaseHTTPRequestHandler):
    server_version = "Gunkata"

    def setup(self):
        self.request.settimeout(25)
        super().setup()

    def log_message(self, fmt, *args):
        # Keep local file and request activity out of the launch window.
        pass

    def _response(self, status, content_type, size, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; media-src 'self' blob:; "
                         "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()

    def _json(self, data, status=HTTPStatus.OK):
        body = json.dumps(data, ensure_ascii=True, allow_nan=False).encode()
        self._response(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def _file(self, path, content_type, filename=None):
        with path.open("rb") as file:
            self._response(HTTPStatus.OK, content_type, path.stat().st_size, filename)
            shutil.copyfileobj(file, self.wfile)

    def _local_request(self):
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if (host != self.server.address or
                origin not in (None, f"http://{self.server.address}") or
                self.headers.get("Sec-Fetch-Site") == "cross-site"):
            self._json({"error": "Open Studio using its local address."}, HTTPStatus.FORBIDDEN)
            return False
        return True

    def _length(self, limit):
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid request size.") from exc
        if not 0 < size <= limit:
            raise ValueError(f"Choose a non-empty file under {limit // (1024 * 1024)} MB."
                             if limit >= 1024 * 1024 else "Invalid request size.")
        return size

    def _upload(self, kind):
        remaining = self._length(UPLOAD_LIMIT)

        def produce(destination):
            nonlocal remaining
            with destination.open("xb") as file:
                while remaining:
                    block = self.rfile.read(min(remaining, 256 * 1024))
                    if not block:
                        raise ValueError("File transfer ended early. Select the file again.")
                    file.write(block)
                    remaining -= len(block)
            if kind == "audio":
                return asdict(analyze_audio(destination))
            report = inspect_scene(destination)
            report.pop("archive", None)
            return report

        key, data = self.server.add_asset(kind, produce)
        self._json({"id": key, **data})

    def do_GET(self):
        if not self._local_request():
            return
        path = urlsplit(self.path).path
        if path == "/demo.wav":
            self._file(self.server.demo, "audio/wav")
        elif path in MIME_TYPES:
            filename, content_type = MIME_TYPES[path]
            self._file(UI / filename, content_type)
        else:
            self._json({"error": "Page not found."}, HTTPStatus.NOT_FOUND)

    @staticmethod
    def _draft(data, duration=None):
        return plan(bpm=data.get("bpm"), duration=duration if duration is not None else data.get("duration"),
                    profile=data.get("profile", "cardio"), offset=data.get("offset", 0),
                    seed=data.get("seed", 0), density=data.get("density", 1))

    def _export(self, data):
        from .export import write_scene

        title = data.get("title", "Gunkata Practice")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 72:
            raise ValueError("Enter a scene title between 1 and 72 characters.")
        with TemporaryDirectory(prefix="export-", dir=self.server.folder) as directory:
            folder = Path(directory)
            source, analysis = self.server.materialize(data.get("audio_id"), "audio", folder / "audio")
            draft = self._draft(data, analysis["duration"])
            track = folder / "track.ogg"
            convert_to_ogg(source, track)
            output = folder / "gunkata-remix.zip"
            write_scene(output, draft, title=title.strip(), audio_path=track)
            self._file(output, "application/zip", output.name)

    def do_POST(self):
        if not self._local_request():
            return
        try:
            if self.path in ("/api/audio", "/api/scene"):
                self._upload(self.path.rsplit("/", 1)[1])
            elif self.path in ("/api/plan", "/api/export"):
                data = json.loads(self.rfile.read(self._length(16384)))
                if not isinstance(data, dict):
                    raise ValueError("Invalid settings.")
                if self.path == "/api/plan":
                    self._json(self._draft(data))
                else:
                    self._export(data)
            else:
                self._json({"error": "Page not found."}, HTTPStatus.NOT_FOUND)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (ValueError, TypeError, OSError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)


def serve(port=8787, *, open_browser=True):
    with TemporaryDirectory(prefix="gunkata-") as folder:
        try:
            server = StudioServer(port, folder)
        except OSError as exc:
            print(f"Could not start Gunkata: {exc}. Try another port.", file=sys.stderr)
            return 1
        with server:
            address = f"http://{server.address}/"
            print(f"Gunkata Studio is running at {address}", flush=True)
            print("Press Ctrl+C to close Studio.", flush=True)
            if open_browser:
                timer = Timer(0.1, webbrowser.open, args=(address,))
                timer.daemon = True
                timer.start()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    return 0
