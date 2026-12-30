# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Write assets/icon.png (256x256 RGBA) using only zlib/struct. Deterministic.

Usage: python3 tools/make_assets.py [output.png]
"""
import os
import struct
import sys
import zlib

SIZE = 256
C1 = (0x7C, 0x5C, 0xFF)   # violet
C2 = (0x22, 0xD3, 0xEE)   # cyan
SS = 3                    # supersampling per axis (anti-aliasing)


def _in_round_rect(x, y, x0, y0, x1, y1, r):
    if x < x0 or x > x1 or y < y0 or y > y1:
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _pixel(px, py):
    """Return (r, g, b, a) for pixel px, py using SS x SS samples."""
    acc = [0.0, 0.0, 0.0, 0.0]
    for sy in range(SS):
        for sx in range(SS):
            x = px + (sx + 0.5) / SS
            y = py + (sy + 0.5) / SS
            if not _in_round_rect(x, y, 8, 8, SIZE - 8, SIZE - 8, 56):
                continue
            t = (x + y) / (2.0 * SIZE)
            col = [C1[i] + (C2[i] - C1[i]) * t for i in range(3)]
            if (_in_round_rect(x, y, 108, 56, 148, 200, 10)
                    or _in_round_rect(x, y, 56, 108, 200, 148, 10)):
                col = [255, 255, 255]
            for i in range(3):
                acc[i] += col[i]
            acc[3] += 1.0
    n = float(SS * SS)
    if acc[3] == 0:
        return (0, 0, 0, 0)
    return (int(round(acc[0] / acc[3])), int(round(acc[1] / acc[3])),
            int(round(acc[2] / acc[3])), int(round(255 * acc[3] / n)))


def _chunk(tag, data):
    body = tag + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def build_png():
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)  # filter type: none
        for x in range(SIZE):
            raw.extend(_pixel(x, y))
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b""))


def main(argv):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = argv[1] if len(argv) > 1 else os.path.join(root, "assets", "icon.png")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f:
        f.write(build_png())
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
