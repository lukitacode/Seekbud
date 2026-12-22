"""Tiny client for VLC's built-in HTTP (Lua web) interface.

VLC exposes ``/requests/status.json``. Every call returns the player status
and can optionally carry a ``command``. Authentication is HTTP Basic with an
empty user name and the password set in VLC's preferences.

Only the standard library is used so there is nothing extra to install.
"""

from __future__ import annotations

import base64
import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


class VlcError(Exception):
    """Something went wrong talking to VLC. ``message`` is safe to show the user."""

    def __init__(self, message: str, kind: str = "error") -> None:
        super().__init__(message)
        self.message = message
        # kind: "unreachable", "auth", "bad_response", "error"
        self.kind = kind


@dataclass
class VlcStatus:
    state: str  # "playing", "paused", "stopped"
    time: int  # seconds
    length: int  # seconds
    title: str
    volume: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "time": self.time,
            "length": self.length,
            "title": self.title,
            "volume": self.volume,
        }


def _title_from(raw: dict[str, Any]) -> str:
    meta = (raw.get("information") or {}).get("category", {}).get("meta", {}) or {}
    return str(meta.get("title") or meta.get("filename") or "")


def parse_status(raw: dict[str, Any]) -> VlcStatus:
    return VlcStatus(
        state=str(raw.get("state", "stopped")),
        time=int(raw.get("time") or 0),
        length=int(raw.get("length") or 0),
        title=_title_from(raw),
        volume=int(raw.get("volume") or 0),
    )


class VlcClient:
    def __init__(
        self,
        password: str,
        host: str = "127.0.0.1",
        port: int = 8080,
        timeout: float = 2.0,
    ) -> None:
        self.base_url = f"http://{host}:{port}/requests/status.json"
        self.timeout = timeout
        token = base64.b64encode(f":{password}".encode("utf-8")).decode("ascii")
        self._auth_header = f"Basic {token}"
        self.port = port
        # VLC is on this same laptop: never route through a system/Windows proxy.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    # -- low level ---------------------------------------------------------
    def _request(self, params: dict[str, str] | None = None) -> dict[str, Any]:
        url = self.base_url
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Authorization": self._auth_header})
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                body = resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                raise VlcError(
                    "VLC rejected the password. Check the Lua HTTP password in VLC "
                    "preferences matches the one Seekbud is using.",
                    kind="auth",
                ) from exc
            if exc.code == 403:
                raise VlcError(
                    "VLC refused the connection (403). Seekbud must run on the same "
                    "laptop as VLC.",
                    kind="auth",
                ) from exc
            raise VlcError(f"VLC answered with HTTP {exc.code}.") from exc
        except (urllib.error.URLError, ConnectionError, socket.timeout, TimeoutError) as exc:
            raise VlcError(
                "Can't reach VLC. Is VLC open, and is its Web interface turned on "
                f"(port {self.port})? See the README, step 1.",
                kind="unreachable",
            ) from exc
        try:
            return json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise VlcError("VLC sent a reply Seekbud couldn't read.", kind="bad_response") from exc

    # -- commands ----------------------------------------------------------
    def status(self) -> VlcStatus:
        return parse_status(self._request())

    def seek_relative(self, seconds: int) -> VlcStatus:
        """Jump forward (positive) or back (negative) by ``seconds``."""
        seconds = int(seconds)
        if seconds == 0:
            return self.status()
        val = f"{seconds:+d}s"  # e.g. "+10s" / "-10s"
        return parse_status(self._request({"command": "seek", "val": val}))

    def toggle_pause(self) -> VlcStatus:
        """Play/pause toggle. If VLC is stopped this starts playback."""
        current = self.status()
        if current.state == "stopped":
            return parse_status(self._request({"command": "pl_play"}))
        return parse_status(self._request({"command": "pl_pause"}))
