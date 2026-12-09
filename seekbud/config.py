"""Settings that persist between runs, stored in a small JSON file.

Location: %APPDATA%\\Seekbud\\config.json on Windows, ~/.config/seekbud/config.json
elsewhere. Holds the access token baked into the QR link (so a Home Screen
shortcut keeps working) and, if you chose to save it, the VLC password.
"""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any


def default_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Seekbud" / "config.json"
    return Path.home() / ".config" / "seekbud" / "config.json"


def load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def ensure_token(data: dict[str, Any]) -> bool:
    """Make sure ``data`` has an access token. Returns True if one was created."""
    if isinstance(data.get("token"), str) and len(data["token"]) >= 16:
        return False
    data["token"] = secrets.token_urlsafe(16)
    return True
