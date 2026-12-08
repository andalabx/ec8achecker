#!/usr/bin/env python3
"""Generate fixtures/sample_sheet_stub.png, the image the reader tests pass in.

The stub extractor reads no pixels, so this file exists only to give the entry point a
real path to a real image. It is a blank placeholder with rule bars where a Form EC8A
would have a header, four totals and a party block. It is not a photograph of a result
sheet, it carries no numbers, and it must not be used as one.

Geometry and palette are fixed, so regenerating on the same Python produces the same
bytes. No third-party dependency: the PNG is assembled with zlib and struct.
"""

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fixtures" / "sample_sheet_stub.png"

WIDTH, HEIGHT = 826, 1169  # A4 portrait at roughly 100 dpi
WHITE = (255, 255, 255)
INK = (32, 32, 32)
RULE = (128, 128, 128)


def build_pixels():
    pixels = bytearray(b"\xff" * (WIDTH * HEIGHT * 3))

    def band(y0, y1, x0, x1, colour):
        row = bytes(colour) * (x1 - x0)
        for y in range(y0, y1):
            start = (y * WIDTH + x0) * 3
            pixels[start : start + (x1 - x0) * 3] = row

    # Page frame.
    band(40, 43, 40, WIDTH - 40, RULE)
    band(HEIGHT - 43, HEIGHT - 40, 40, WIDTH - 40, RULE)
    band(40, HEIGHT - 40, 40, 43, RULE)
    band(40, HEIGHT - 40, WIDTH - 43, WIDTH - 40, RULE)

    # Header: title bar and subtitle rule.
    band(80, 98, 80, 620, INK)
    band(112, 122, 80, 420, RULE)

    # Four totals boxes down the left, where the counted fields sit on the real form.
    for top in (210, 800, 850, 900):
        band(top, top + 22, 96, 300, INK)
        band(top + 22, top + 24, 96, 300, RULE)

    # Six party rows, each a label bar and a vote bar.
    for index in range(6):
        top = 300 + index * 70
        band(top, top + 20, 330, 430, INK)
        band(top, top + 20, 560, 660, INK)

    return pixels


def chunk(tag, payload):
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def encode_png(pixels):
    stride = WIDTH * 3
    raw = b"".join(
        b"\x00" + bytes(pixels[y * stride : (y + 1) * stride]) for y in range(HEIGHT)
    )
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)  # 8-bit RGB
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pixels = build_pixels()
    OUT.write_bytes(encode_png(pixels))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes, {WIDTH}x{HEIGHT})")


if __name__ == "__main__":
    main()
