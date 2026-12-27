#!/usr/bin/env python3
"""Write simple PNG icon and logo files without extra dependencies."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1] / "ytm_firefox_cookie_sync"


def chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path: Path, width: int, height: int, pixel) -> None:
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw.extend(pixel(x, y, width, height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def icon_pixel(x: int, y: int, w: int, h: int) -> bytes:
    cx, cy, r = w / 2, h / 2, w * 0.42
    dx, dy = x - cx, y - cy
    if dx * dx + dy * dy <= r * r:
        # music note mark
        if 46 <= x <= 58 and 34 <= y <= 86:
            return b"\xff\xff\xff\xff"
        if 58 <= x <= 86 and 34 <= y <= 46:
            return b"\xff\xff\xff\xff"
        if (x - 42) ** 2 + (y - 88) ** 2 <= 12 ** 2:
            return b"\xff\xff\xff\xff"
        if (x - 82) ** 2 + (y - 78) ** 2 <= 12 ** 2:
            return b"\xff\xff\xff\xff"
        return b"\x1d\xb9\x54\xff"
    return b"\x00\x00\x00\x00"


def logo_pixel(x: int, y: int, w: int, h: int) -> bytes:
    if 8 <= x <= 56 and 8 <= y <= 56:
        return icon_pixel(x - 8, y - 8, 48, 48) if icon_pixel(x - 8, y - 8, 48, 48)[3] else b"\x10\x18\x20\xff"
    if y > 70:
        return b"\x10\x18\x20\xff"
    return b"\x10\x18\x20\xff"


def main() -> None:
    write_png(ADDON / "icon.png", 128, 128, icon_pixel)
    write_png(ADDON / "logo.png", 256, 80, logo_pixel)


if __name__ == "__main__":
    main()
