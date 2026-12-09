"""Command-line entry point: ``python -m seekbud``."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
import threading
import webbrowser
from pathlib import Path

from seekbud import __version__, config, netutil, qr
from seekbud.server import SeekbudServer
from seekbud.vlc import VlcClient, VlcError

DEFAULT_PORT = 8765


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="seekbud",
        description="Couch remote for VLC. Scan the QR code with your phone, then seek and play/pause.",
    )
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port for the phone page (default {DEFAULT_PORT})")
    p.add_argument("--jump", type=int, default=10, help="seconds per seek button press (default 10)")
    p.add_argument("--vlc-port", type=int, default=None, help="VLC web interface port (default 8080, or the saved value)")
    p.add_argument("--vlc-password", default=None, help="VLC web interface password (otherwise SEEKBUD_VLC_PASSWORD, saved value, or a prompt)")
    p.add_argument("--host-ip", default=None, help="laptop IP to put in the QR code, if the guess is wrong")
    p.add_argument("--no-browser", action="store_true", help="don't open the QR code page in the laptop browser")
    p.add_argument("--forget", action="store_true", help="forget the saved VLC password and make a new phone link")
    p.add_argument("--config", type=Path, default=None, help=argparse.SUPPRESS)
    p.add_argument("--version", action="version", version=f"Seekbud {__version__}")
    return p


def resolve_password(args: argparse.Namespace, cfg: dict) -> tuple[str, bool]:
    """Return (password, came_from_prompt)."""
    if args.vlc_password is not None:
        return args.vlc_password, False
    env = os.environ.get("SEEKBUD_VLC_PASSWORD")
    if env:
        return env, False
    if isinstance(cfg.get("vlc_password"), str) and cfg["vlc_password"]:
        return cfg["vlc_password"], False
    print("Enter the password you set in VLC for its Web interface")
    print("(VLC > Tools > Preferences > All > Interface > Main interfaces > Lua > Password).")
    return getpass.getpass("VLC password: "), True


def check_vlc(client: VlcClient) -> bool:
    try:
        st = client.status()
    except VlcError as exc:
        print(f"\n[!] {exc.message}")
        if exc.kind == "auth":
            return False
        print("    Seekbud will keep running and connect as soon as VLC is ready.\n")
        return True
    print(f"\nConnected to VLC ({st.state}{': ' + st.title if st.title else ''}).")
    return True


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg_path = args.config or config.default_config_path()
    cfg = {} if args.forget else config.load(cfg_path)
    dirty = config.ensure_token(cfg) or args.forget

    vlc_port = args.vlc_port or int(cfg.get("vlc_port") or 8080)
    password, prompted = resolve_password(args, cfg)
    client = VlcClient(password=password, port=vlc_port)

    if not check_vlc(client):
        print("    Fix the password and run Seekbud again. Use --forget to clear a saved password.")
        return 2

    if prompted and password:
        answer = input("Save this password so you're not asked next time? [Y/n] ").strip().lower()
        if answer in ("", "y", "yes"):
            cfg["vlc_password"] = password
            dirty = True
    if args.vlc_port and cfg.get("vlc_port") != args.vlc_port:
        cfg["vlc_port"] = args.vlc_port
        dirty = True
    if dirty:
        try:
            config.save(cfg_path, cfg)
        except OSError as exc:
            print(f"[!] Couldn't save settings to {cfg_path}: {exc}")

    ip = args.host_ip or netutil.guess_lan_ip()
    phone_url = f"http://{ip}:{args.port}/?t={cfg['token']}"

    try:
        server = SeekbudServer(
            ("0.0.0.0", args.port),
            player=client,
            token=cfg["token"],
            jump=args.jump,
            qr_svg=lambda: qr.svg(phone_url),
            phone_url=phone_url,
        )
    except OSError as exc:
        print(f"\n[!] Couldn't start on port {args.port} ({exc.strerror or exc}).")
        print("    Is Seekbud already running in another window? Or try: --port 8766")
        return 3

    if ip.startswith("127."):
        print("\n[!] Couldn't find this laptop's Wi-Fi address. Is it connected to Wi-Fi?")

    print("\nScan this with your iPhone camera:\n")
    qr.print_terminal(phone_url)
    print(f"\n  {phone_url}\n")
    print("Windows may ask to allow Python through the firewall: tick 'Private networks' and click Allow.")
    print("Leave this window open while you watch. Press Ctrl+C (or close the window) to stop.\n")

    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}/qr")).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSeekbud stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
