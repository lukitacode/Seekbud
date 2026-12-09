"""Find the laptop's address on the home network."""

from __future__ import annotations

import socket


def guess_lan_ip() -> str:
    """Return the IPv4 address this machine uses to reach the outside world.

    Connecting a UDP socket sends no packets; it just asks the OS which local
    address it would use. Falls back to 127.0.0.1 when there is no network.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))  # TEST-NET address, never actually contacted
        ip = sock.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        sock.close()
    return ip
