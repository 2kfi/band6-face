"""A complete starter watch face drawn in code, as an editable document.

Used by the web editor's "New face" action. It is the same construction as
``python/examples/make_clock.py`` but keeps everything in memory: a gradient
background, a 5x7 digit font, a thumbnail and a group of time glyph slots.
"""

import base64

from . import png
from .container import image_id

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


def _doc_image(index, width, height, pixels, label, magic="normal"):
    return {
        "id": image_id(index), "width": width, "height": height,
        "magic": magic, "minRun": 2, "label": label,
        "png": base64.b64encode(png.encode(width, height, pixels)).decode("ascii"),
    }


def starter(title="New face", theme="NEWFACE"):
    """Return a document the editor can drag, edit and export unchanged."""
    width, height, pixels = background(PANEL_W, PANEL_H)
    images = [_doc_image(1, width, height, pixels, "background")]

    tables = {}
    for value in "0123456789":
        gw, gh, gp = glyph(value)
        tables[value] = len(images)
        images.append(_doc_image(len(images) + 1, gw, gh, gp, value))

    def table(count):
        return [images[tables[str(n)]]["id"] for n in range(count)]

    def slot(key, x, y, field, count):
        return {"key": key, "form": 2, "field": field, "glyphs": table(count),
                "x": x, "y": y}

    tw, th, tp = background(THUMB_W, THUMB_H)
    return {
        "version": 1,
        "title": title,
        "theme": theme,
        "description": {
            "author": "faceforge", "designer": "faceforge", "version": "1.0",
            "briefinfo": "{\"en_US\":\"Made in the faceforge web editor.\"}",
        },
        "thumbnail": {"png": base64.b64encode(png.encode(tw, th, tp)).decode("ascii")},
        "previews": {},
        "images": images,
        "groups": [
            {"id": 0, "f2": 0, "f3": 0, "f4": "", "slots": [
                {"key": "g0s0", "form": 1, "image": images[0]["id"], "x": 0, "y": 0},
            ]},
            {"id": 1, "f2": 0, "f3": 0, "f4": "", "slots": [
                slot("g1s0", 22, 130, 59, 3), slot("g1s1", 50, 130, 60, 10),
                slot("g1s2", 114, 130, 61, 6), slot("g1s3", 142, 130, 62, 10),
                slot("g1s4", 69, 196, 63, 6), slot("g1s5", 97, 196, 64, 10),
            ]},
        ],
    }
