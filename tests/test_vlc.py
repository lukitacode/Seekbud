import pytest

from seekbud.vlc import VlcClient, VlcError, parse_status


def client(fake, password="secret"):
    return VlcClient(password=password, port=fake.port, timeout=2)


def test_status_reads_fields(fake_vlc):
    st = client(fake_vlc).status()
    assert (st.state, st.time, st.length, st.title) == ("playing", 100, 3600, "Movie.mkv")


def test_seek_forward_and_back_sends_signed_seconds(fake_vlc):
    c = client(fake_vlc)
    assert c.seek_relative(10).time == 110
    assert c.seek_relative(-10).time == 100
    assert [r["val"] for r in fake_vlc.requests if r.get("command") == "seek"] == ["+10s", "-10s"]


def test_seek_clamps_at_start(fake_vlc):
    fake_vlc.time = 3
    assert client(fake_vlc).seek_relative(-10).time == 0


def test_seek_zero_is_just_status(fake_vlc):
    client(fake_vlc).seek_relative(0)
    assert all("command" not in r for r in fake_vlc.requests)


def test_toggle_pauses_and_resumes(fake_vlc):
    c = client(fake_vlc)
    assert c.toggle_pause().state == "paused"
    assert c.toggle_pause().state == "playing"


def test_toggle_when_stopped_starts_playback(fake_vlc):
    fake_vlc.state = "stopped"
    assert client(fake_vlc).toggle_pause().state == "playing"
    assert fake_vlc.requests[-1]["command"] == "pl_play"


def test_wrong_password_is_auth_error(fake_vlc):
    with pytest.raises(VlcError) as exc:
        client(fake_vlc, password="nope").status()
    assert exc.value.kind == "auth"
    assert "password" in exc.value.message


def test_vlc_not_running_is_friendly(closed_port):
    with pytest.raises(VlcError) as exc:
        VlcClient(password="x", port=closed_port, timeout=1).status()
    assert exc.value.kind == "unreachable"
    assert "Is VLC open" in exc.value.message


def test_garbage_reply(fake_vlc):
    fake_vlc.broken = True
    with pytest.raises(VlcError) as exc:
        client(fake_vlc).status()
    assert exc.value.kind == "bad_response"


def test_parse_status_handles_missing_fields():
    st = parse_status({})
    assert (st.state, st.time, st.length, st.title) == ("stopped", 0, 0, "")


def test_parse_status_prefers_title_over_filename():
    raw = {"information": {"category": {"meta": {"title": "Nice", "filename": "x.mkv"}}}}
    assert parse_status(raw).title == "Nice"
