"""QR code helpers (pure Python via the ``qrcode`` package, no Pillow needed)."""

from __future__ import annotations

import io
import sys

import qrcode
import qrcode.image.svg


def svg(data: str) -> str:
    qr = qrcode.QRCode(border=2)
    qr.add_data(data)
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    return img.to_string(encoding="unicode")


def print_terminal(data: str) -> None:
    """Print the QR code in the console. Quietly skipped if the console can't draw it."""
    qr = qrcode.QRCode(border=2)
    qr.add_data(data)
    buf = io.StringIO()
    qr.print_ascii(out=buf, invert=True)
    try:
        sys.stdout.write(buf.getvalue())
        sys.stdout.flush()
    except UnicodeEncodeError:
        print("(Your console can't draw the QR code here. Use the browser tab that just opened.)")
