import json
import threading
import urllib.error
import urllib.request

import pytest

from seekbud.server import SeekbudServer
from seekbud.vlc import VlcClient

TOKEN = "t" * 22


@pytest.fixture
def seekbud(fake_vlc):
    client = VlcClient(password="secret", port=fake_vlc.port, timeout=2)
    srv = SeekbudServer(("127.0.0.1", 0), player=client, token=TOKEN, jump=10,
                        qr_svg=lambda: "<svg id='qr'></svg>", phone_url="http://x/?t=" + TOKEN)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", fake_vlc
    srv.shutdown()
    srv.server_close()


_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def req(url, method="GET", body=None, token=TOKEN, headers=None):
    h = dict(headers or {})
    if token:
        h["X-Seekbud-Token"] = token
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with _direct.open(r, timeout=5) as resp:
            return resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def test_phone_page_needs_token(seekbud):
    base, _ = seekbud
    code, body, _ = req(base + "/", token=None)
    assert code == 403 and b"Scan the QR code" in body


def test_phone_page_with_token_sets_cookie_and_jump(seekbud):
    base, _ = seekbud
    code, body, headers = req(base + "/?t=" + TOKEN, token=None)
    assert code == 200
    assert b"+10s" in body and b"__JUMP__" not in body
    assert TOKEN in headers["Set-Cookie"]


def test_cookie_also_works(seekbud):
    base, _ = seekbud
    code, _, _ = req(base + "/api/status", token=None, headers={"Cookie": f"seekbud_t={TOKEN}"})
    assert code == 200


def test_status(seekbud):
    base, _ = seekbud
    code, body, _ = req(base + "/api/status")
    data = json.loads(body)
    assert code == 200 and data["ok"] and data["status"]["time"] == 100


@pytest.mark.parametrize("path,method", [("/api/status", "GET"), ("/api/toggle", "POST"), ("/api/seek", "POST")])
def test_api_rejects_wrong_token(seekbud, path, method):
    base, fake = seekbud
    code, body, _ = req(base + path, method=method, body={"seconds": 10} if method == "POST" else None, token="wrong")
    assert code == 403 and json.loads(body)["kind"] == "token"
    assert fake.requests == []


def test_seek(seekbud):
    base, fake = seekbud
    code, body, _ = req(base + "/api/seek", "POST", {"seconds": -10})
    assert code == 200 and json.loads(body)["status"]["time"] == 90


def test_toggle(seekbud):
    base, _ = seekbud
    code, body, _ = req(base + "/api/toggle", "POST", b"")
    assert code == 200 and json.loads(body)["status"]["state"] == "paused"


@pytest.mark.parametrize("payload", [{}, {"seconds": "10"}, {"seconds": 1.5}, {"seconds": True}, {"seconds": 99999}, b"{not json"])
def test_seek_rejects_bad_input(seekbud, payload):
    base, fake = seekbud
    code, body, _ = req(base + "/api/seek", "POST", payload)
    assert code == 400 and json.loads(body)["kind"] == "input"
    assert all("command" not in r for r in fake.requests)


def test_vlc_down_gives_friendly_502(fake_vlc, closed_port):
    client = VlcClient(password="secret", port=closed_port, timeout=1)
    srv = SeekbudServer(("127.0.0.1", 0), player=client, token=TOKEN)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        code, body, _ = req(f"http://127.0.0.1:{srv.server_address[1]}/api/status")
    finally:
        srv.shutdown()
        srv.server_close()
    data = json.loads(body)
    assert code == 502 and data["kind"] == "unreachable" and "Is VLC open" in data["error"]


def test_qr_page_served_locally(seekbud):
    base, _ = seekbud
    code, body, _ = req(base + "/qr", token=None)
    assert code == 200 and b"<svg id='qr'>" in body and TOKEN.encode() in body


def test_static_assets(seekbud):
    base, _ = seekbud
    for path, ctype in [("/manifest.json", "manifest"), ("/icon.svg", "svg"), ("/apple-touch-icon.png", "png")]:
        code, _, headers = req(base + path, token=None)
        assert code == 200 and ctype in headers["Content-Type"]


def test_unknown_path_404(seekbud):
    base, _ = seekbud
    assert req(base + "/nope")[0] == 404
    assert req(base + "/api/nope", "POST", {})[0] == 404
