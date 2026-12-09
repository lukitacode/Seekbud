"""The web server the phone talks to.

Routes
  GET  /              phone remote page (needs ?t=<token> or the cookie)
  GET  /qr            QR code page shown on the laptop (localhost only)
  GET  /manifest.json, /icon.svg, /apple-touch-icon.png   Home Screen support
  GET  /api/status    current VLC status
  POST /api/seek      body {"seconds": -10}
  POST /api/toggle    play/pause

The token travels in the QR link. The page stores it and sends it back in the
``X-Seekbud-Token`` header, so other devices on the Wi-Fi can't drive VLC
without having scanned the code.
"""

from __future__ import annotations

import hmac
import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any, Callable, Protocol
from urllib.parse import parse_qs, urlparse

from seekbud.vlc import VlcError, VlcStatus

MAX_SEEK_SECONDS = 3600
COOKIE_NAME = "seekbud_t"


class Player(Protocol):
    def status(self) -> VlcStatus: ...
    def seek_relative(self, seconds: int) -> VlcStatus: ...
    def toggle_pause(self) -> VlcStatus: ...


def _static(name: str) -> bytes:
    return resources.files("seekbud").joinpath("static", name).read_bytes()


class SeekbudServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # fail loudly if the port is already taken

    def __init__(
        self,
        address: tuple[str, int],
        player: Player,
        token: str,
        jump: int = 10,
        qr_svg: Callable[[], str] | None = None,
        phone_url: str = "",
    ) -> None:
        super().__init__(address, SeekbudHandler)
        self.player = player
        self.token = token
        self.jump = jump
        self.qr_svg = qr_svg
        self.phone_url = phone_url
        # VLC's HTTP interface doesn't love concurrent commands; serialise them.
        self.player_lock = threading.Lock()


class SeekbudHandler(BaseHTTPRequestHandler):
    server: SeekbudServer
    server_version = "Seekbud"

    # Quieter console: only log errors, not every button press.
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass

    # -- helpers -----------------------------------------------------------
    def _send(self, status: int, body: bytes, content_type: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json")

    def _cookie_token(self) -> str:
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            name, _, value = part.strip().partition("=")
            if name == COOKIE_NAME:
                return value
        return ""

    def _token_ok(self, candidate: str) -> bool:
        return bool(candidate) and hmac.compare_digest(candidate.encode(), self.server.token.encode())

    def _api_authorised(self) -> bool:
        return self._token_ok(self.headers.get("X-Seekbud-Token", "")) or self._token_ok(self._cookie_token())

    def _is_local(self) -> bool:
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _player_call(self, fn: Callable[[], VlcStatus]) -> None:
        try:
            with self.server.player_lock:
                st = fn()
        except VlcError as exc:
            self._json(HTTPStatus.BAD_GATEWAY, {"ok": False, "error": exc.message, "kind": exc.kind})
            return
        self._json(HTTPStatus.OK, {"ok": True, "status": st.to_dict()})

    def _read_json(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if length > 10_000:
            return None
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return None
        return data if isinstance(data, dict) else None

    # -- routes ------------------------------------------------------------
    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        path = url.path

        if path == "/":
            query_token = (parse_qs(url.query).get("t") or [""])[0]
            if self._token_ok(query_token) or self._token_ok(self._cookie_token()):
                html = _static("index.html").replace(b"__JUMP__", str(self.server.jump).encode())
                cookie = f"{COOKIE_NAME}={self.server.token}; Path=/; Max-Age=31536000; SameSite=Strict"
                self._send(HTTPStatus.OK, html, "text/html; charset=utf-8", {"Set-Cookie": cookie})
            else:
                self._send(HTTPStatus.FORBIDDEN, _static("forbidden.html"), "text/html; charset=utf-8")
            return

        if path == "/qr":
            if not self._is_local() or self.server.qr_svg is None:
                self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")
                return
            html = (
                _static("qr.html")
                .replace(b"__QR_SVG__", self.server.qr_svg().encode("utf-8"))
                .replace(b"__URL__", self.server.phone_url.encode("utf-8"))
            )
            self._send(HTTPStatus.OK, html, "text/html; charset=utf-8")
            return

        if path == "/manifest.json":
            self._send(HTTPStatus.OK, _static("manifest.json"), "application/manifest+json")
            return
        if path == "/icon.svg":
            self._send(HTTPStatus.OK, _static("icon.svg"), "image/svg+xml")
            return
        if path == "/apple-touch-icon.png":
            self._send(HTTPStatus.OK, _static("apple-touch-icon.png"), "image/png")
            return

        if path == "/api/status":
            if not self._api_authorised():
                self._json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Scan the QR code again.", "kind": "token"})
                return
            self._player_call(self.server.player.status)
            return

        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path not in ("/api/seek", "/api/toggle"):
            self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")
            return
        if not self._api_authorised():
            self._json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Scan the QR code again.", "kind": "token"})
            return

        if path == "/api/toggle":
            self._player_call(self.server.player.toggle_pause)
            return

        body = self._read_json()
        seconds = body.get("seconds") if body else None
        if isinstance(seconds, bool) or not isinstance(seconds, int) or abs(seconds) > MAX_SEEK_SECONDS:
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "seconds must be a whole number", "kind": "input"})
            return
        self._player_call(lambda: self.server.player.seek_relative(seconds))
