"""A stand-in for VLC's HTTP interface, good enough for tests."""

from __future__ import annotations

import base64
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


class FakeVlc:
    def __init__(self, password: str = "secret") -> None:
        self.password = password
        self.state = "playing"
        self.time = 100
        self.length = 3600
        self.title = "Movie.mkv"
        self.requests: list[dict[str, str]] = []
        self.broken = False  # when True, reply with junk
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):  # silence
                pass

            def do_GET(self):  # noqa: N802
                url = urlparse(self.path)
                expected = "Basic " + base64.b64encode(f":{fake.password}".encode()).decode()
                if self.headers.get("Authorization") != expected:
                    self.send_response(401)
                    self.end_headers()
                    return
                if url.path != "/requests/status.json":
                    self.send_response(404)
                    self.end_headers()
                    return
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                fake.requests.append(q)
                fake.apply(q)
                body = b"not json" if fake.broken else json.dumps(fake.status_json()).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self._thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)

    def apply(self, q: dict[str, str]) -> None:
        cmd = q.get("command")
        if cmd == "pl_pause":
            self.state = "paused" if self.state == "playing" else "playing"
        elif cmd == "pl_play":
            self.state = "playing"
        elif cmd == "seek":
            m = re.fullmatch(r"([+-])(\d+)s", q.get("val", ""))
            assert m, f"unexpected seek value {q.get('val')!r}"
            delta = int(m.group(2)) * (1 if m.group(1) == "+" else -1)
            self.time = max(0, min(self.length, self.time + delta))

    def status_json(self) -> dict:
        return {
            "state": self.state,
            "time": self.time,
            "length": self.length,
            "volume": 256,
            "information": {"category": {"meta": {"filename": self.title}}},
        }

    def __enter__(self) -> "FakeVlc":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
