"""Generate a complete watch face from nothing: code -> PNG assets -> .hwt.

No base face is read. Everything is drawn here and emitted through
``faceforge.author``. Run from ``python/``:

    python3 examples/make_clock.py [out_dir]
"""

import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from faceforge import author, face, png  # noqa: E402
from faceforge.render import FakeTime  # noqa: E402

PANEL_W, PANEL_H = 194, 368
THUMB_W, THUMB_H = 126, 238

# 5x7 bitmap font, one string row per pixel line.
FONT = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}
CELL_W, CELL_H, SCALE = 34, 50, 6


def glyph(ch):
    """White digit on a transparent CELL_W x CELL_H cell."""
    pixels = bytearray(CELL_W * CELL_H * 4)
    offset_x = (CELL_W - 5 * SCALE) // 2
    offset_y = (CELL_H - 7 * SCALE) // 2
    for row, line in enumerate(FONT[ch]):
        for col, bit in enumerate(line):
            if bit != "1":
                continue
            for dy in range(SCALE):
                for dx in range(SCALE):
                    x = offset_x + col * SCALE + dx
                    y = offset_y + row * SCALE + dy
                    i = (y * CELL_W + x) * 4
                    pixels[i:i + 4] = b"\xff\xff\xff\xff"
    return CELL_W, CELL_H, bytes(pixels)


def background(width, height):
    pixels = bytearray(width * height * 4)
    for y in range(height):
        t = y / max(1, height - 1)
        r = round(10 + 34 * t)
        g = round(12 + 10 * t)
        b = round(30 + 48 * t)
        for x in range(width):
            i = (y * width + x) * 4
            pixels[i:i + 4] = bytes((r, g, b, 255))
    return width, height, bytes(pixels)


def write_png(path, image):
    width, height, pixels = image
    with open(path, "wb") as handle:
        handle.write(png.encode(width, height, pixels))


def make(out_dir):
    os.makedirs(out_dir, exist_ok=True)

    def asset(name, image):
        write_png(os.path.join(out_dir, name), image)
        return name

    asset("background.png", background(PANEL_W, PANEL_H))
    asset("thumb.png", background(THUMB_W, THUMB_H))

    images = [{"path": "background.png"}]
    tables = {}
    for value in "0123456789":
        asset(f"digit_{value}.png", glyph(value))
        tables[value] = len(images)
        images.append({"path": f"digit_{value}.png"})
    # A glyph table starts at table["0"]; index n is digit n, so length n+1.
    def table(count):
        return [tables[str(n)] for n in range(count)]

    def slot(x, y, field, count):
        return {"form": 2, "field": field, "glyphs": table(count), "x": x, "y": y}

    previews = {}
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        for key, size in (("cover", "506x960"), ("icon_small", "206x390")):
            name = f"preview_{key}.jpg"
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i",
                            os.path.join(out_dir, "background.png"),
                            "-vf", f"scale={size}", os.path.join(out_dir, name)],
                           check=True)
            previews[key] = name

    spec = {
        "previews": previews,
        "title": "Generated",
        "theme": "GENCLOCK",
        "thumbnail": {"path": "thumb.png"},
        "images": images,
        "groups": [
            {"id": 0, "f3": 0, "f4": "", "slots": [
                {"form": 1, "image": 0, "x": 0, "y": 0},
            ]},
            {"id": 1, "f3": 0, "f4": "", "slots": [
                slot(22, 130, 59, 3), slot(50, 130, 60, 10),
                slot(114, 130, 61, 6), slot(142, 130, 62, 10),
                slot(69, 196, 63, 6), slot(97, 196, 64, 10),
            ]},
        ],
        "description": {
            "author": "faceforge", "designer": "faceforge", "version": "1.0",
            "briefinfo": "{\"en_US\":\"Generated from code by faceforge.\"}",
        },
    }
    with open(os.path.join(out_dir, "spec.json"), "w", encoding="utf-8") as handle:
        json.dump(spec, handle, indent=2)

    data = author.build(spec, base_dir=out_dir)
    out = os.path.join(out_dir, "generated.hwt")
    with open(out, "wb") as handle:
        handle.write(data)
    print(f"wrote {out} ({len(data)} bytes)")

    rendered = face.render_face(data, time=FakeTime(hour=10, minute=8, second=36),
                                scale=3, annotate=False)
    with open(os.path.join(out_dir, "preview.png"), "wb") as handle:
        handle.write(rendered["png"])
    return out


if __name__ == "__main__":
    make(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "clock"))
