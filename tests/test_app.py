import json

from seekbud import app, config, qr


def test_ensure_token_is_stable(tmp_path):
    data = {}
    assert config.ensure_token(data) is True
    tok = data["token"]
    assert config.ensure_token(data) is False and data["token"] == tok
    p = tmp_path / "c.json"
    config.save(p, data)
    assert config.load(p)["token"] == tok


def test_load_tolerates_missing_or_broken_file(tmp_path):
    assert config.load(tmp_path / "missing.json") == {}
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert config.load(bad) == {}


def test_password_precedence(monkeypatch):
    args = app.build_parser().parse_args(["--vlc-password", "cli"])
    monkeypatch.setenv("SEEKBUD_VLC_PASSWORD", "env")
    assert app.resolve_password(args, {"vlc_password": "saved"}) == ("cli", False)
    args = app.build_parser().parse_args([])
    assert app.resolve_password(args, {"vlc_password": "saved"}) == ("env", False)
    monkeypatch.delenv("SEEKBUD_VLC_PASSWORD")
    assert app.resolve_password(args, {"vlc_password": "saved"}) == ("saved", False)


def test_wrong_password_exits_early(tmp_path, fake_vlc, capsys):
    rc = app.main(["--config", str(tmp_path / "c.json"), "--vlc-port", str(fake_vlc.port),
                   "--vlc-password", "wrong", "--no-browser"])
    assert rc == 2
    assert "rejected the password" in capsys.readouterr().out


def test_qr_svg_is_svg():
    out = qr.svg("http://192.168.1.2:8765/?t=abc")
    assert out.lstrip().startswith("<svg") or out.lstrip().startswith("<?xml")


def test_cli_defaults():
    a = app.build_parser().parse_args([])
    assert (a.port, a.jump, a.vlc_port) == (8765, 10, None)
