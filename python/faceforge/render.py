"""Scene-graph preview renderer. Emulator, not the device.

It draws images and positions the scene graph proves, and marks firmware-drawn
values it cannot know with a magenta outline. No fonts are rendered; every
visible glyph is an image from the face itself.
"""

import math

from .protobuf import parse, get_field, get_all, num
from .container import image_index, decode_entry

PANEL = {"w": 194, "h": 368}
PLACEHOLDER = (255, 64, 200, 255)
FRAME = (120, 120, 120, 255)
DEFAULT_BG = (24, 24, 24, 255)


class RenderError(Exception):
    pass


def _round(value):
    # JS Math.round: half away from +infinity; blend inputs are non-negative.
    return math.floor(value + 0.5)


class FakeTime:
    def __init__(self, hour=10, minute=8, second=36, weekday=4, day=18):
        if not 0 <= hour <= 23:
            raise RenderError(f"hour {hour} out of range")
        if not 0 <= minute <= 59:
            raise RenderError(f"minute {minute} out of range")
        if not 0 <= second <= 59:
            raise RenderError(f"second {second} out of range")
        if not 1 <= weekday <= 7:
            raise RenderError(f"weekday {weekday} out of range")
        if not 1 <= day <= 31:
            raise RenderError(f"day {day} out of range")
        self.hour, self.minute, self.second = hour, minute, second
        self.weekday, self.day = weekday, day

    @classmethod
    def parse(cls, text):
        import re
        match = re.match(r"^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$", text)
        if not match:
            raise RenderError(f"time {text!r} not understood; use HH:MM[:SS]")
        return cls(hour=int(match.group(1)), minute=int(match.group(2)),
                   second=int(match.group(3) or 0))

    def value_of(self, field):
        if field == 59:
            return self.hour // 10
        if field == 60:
            return self.hour % 10
        if field == 61:
            return self.minute // 10
        if field == 62:
            return self.minute % 10
        if field == 63:
            return self.second // 10
        if field == 64:
            return self.second % 10
        if field == 52:
            return self.weekday
        if field == 70:
            return self.day // 10
        if field == 71:
            return self.day % 10
        return None


def _message(node):
    if node is None:
        return []
    if node._nodes is None:
        node._nodes = parse(node.value)
    return node._nodes


def _num_of(node):
    return num(node.value) if node is not None else None


def _as_string(node):
    return node.value.decode("latin-1") if node is not None else None


def _point(node):
    if node is None:
        return None
    body = _message(node)
    return {"x": _num_of(get_field(body, 1)) or 0, "y": _num_of(get_field(body, 2)) or 0}


def _rect(node):
    if node is None:
        return None
    body = _message(node)
    return {"x": _num_of(get_field(body, 1)) or 0, "y": _num_of(get_field(body, 2)) or 0,
            "w": _num_of(get_field(body, 3)) or 0, "h": _num_of(get_field(body, 4)) or 0}


class Canvas:
    def __init__(self, width, height, fill):
        self.width = width
        self.height = height
        self.pixels = bytearray(bytes(fill) * (width * height))

    def blend_pixel(self, x, y, r, g, b, a):
        if x < 0 or y < 0 or x >= self.width or y >= self.height or a == 0:
            return
        o = (y * self.width + x) * 4
        if a == 255:
            self.pixels[o] = r
            self.pixels[o + 1] = g
            self.pixels[o + 2] = b
            self.pixels[o + 3] = 255
            return
        da = self.pixels[o + 3] / 255
        sa = a / 255
        out_a = sa + da * (1 - sa)
        self.pixels[o] = _round((r * sa + self.pixels[o] * da * (1 - sa)) / (out_a or 1))
        self.pixels[o + 1] = _round((g * sa + self.pixels[o + 1] * da * (1 - sa)) / (out_a or 1))
        self.pixels[o + 2] = _round((b * sa + self.pixels[o + 2] * da * (1 - sa)) / (out_a or 1))
        self.pixels[o + 3] = _round(out_a * 255)

    def paste(self, image, x, y):
        pixels = image["pixels"]
        for sy in range(image["height"]):
            for sx in range(image["width"]):
                o = (sy * image["width"] + sx) * 4
                self.blend_pixel(x + sx, y + sy, pixels[o], pixels[o + 1], pixels[o + 2], pixels[o + 3])

    def outline(self, x, y, w, h, color):
        r, g, b, a = color
        for i in range(w):
            self.blend_pixel(x + i, y, r, g, b, a)
            self.blend_pixel(x + i, y + h - 1, r, g, b, a)
        for i in range(h):
            self.blend_pixel(x, y + i, r, g, b, a)
            self.blend_pixel(x + w - 1, y + i, r, g, b, a)

    def upscale(self, scale):
        if scale == 1:
            return self
        out = Canvas(self.width * scale, self.height * scale, DEFAULT_BG)
        for y in range(out.height):
            for x in range(out.width):
                o = ((y // scale) * self.width + (x // scale)) * 4
                d = (y * out.width + x) * 4
                out.pixels[d:d + 4] = self.pixels[o:o + 4]
        return out


def render(container, time=None, scale=1, annotate=True):
    if scale not in (1, 3):
        raise RenderError(f"scale {scale} not supported; use 1 or 3")
    time = time or FakeTime()
    cache = {}

    def resolve(image_id_value):
        if not image_id_value:
            raise RenderError("empty image id")
        if image_id_value not in cache:
            index = image_index(image_id_value)
            if index >= len(container["entries"]):
                raise RenderError(f"image id {image_id_value} is out of range")
            cache[image_id_value] = decode_entry(container, index)
        return cache[image_id_value]

    canvas = Canvas(PANEL["w"], PANEL["h"], DEFAULT_BG)
    nodes = parse(container["sceneRaw"])
    groups = [{"node": n, "body": _message(n)} for n in get_all(nodes, 1)]

    # Background group first: group-level image, then ordered layers.
    for group in groups:
        if _num_of(get_field(group["body"], 1)) != 0:
            continue
        ref = _as_string(get_field(group["body"], 4))
        if ref:
            canvas.paste(resolve(ref), 0, 0)
        for slot_node in get_all(group["body"], 5):
            _draw_slot(canvas, _message(slot_node), resolve, time, annotate)

    for group in groups:
        group_id = _num_of(get_field(group["body"], 1))
        if group_id == 0:
            continue
        if group_id == 3:
            for widget_node in get_all(group["body"], 8):
                widget = _message(widget_node)
                box = _rect(get_field(widget, 5))
                if box and annotate:
                    canvas.outline(box["x"], box["y"], box["w"], box["h"], FRAME)
                for child_node in get_all(widget, 6):
                    _draw_slot(canvas, _message(child_node), resolve, time, annotate)
            continue
        for slot_node in get_all(group["body"], 5):
            _draw_slot(canvas, _message(slot_node), resolve, time, annotate)

    scaled = canvas.upscale(scale)
    return {"width": scaled.width, "height": scaled.height, "pixels": scaled.pixels}


def _draw_slot(canvas, slot, resolve, time, annotate):
    form = _num_of(get_field(slot, 2))
    if form == 1:
        img = _message(get_field(slot, 4))
        image_id_value = _as_string(get_field(img, 1))
        at = _point(get_field(img, 2))
        if image_id_value and at:
            canvas.paste(resolve(image_id_value), at["x"], at["y"])
    elif form == 2:
        glyphs = _message(get_field(slot, 5))
        table = [_as_string(n) for n in get_all(glyphs, 1)]
        at = _point(get_field(glyphs, 2))
        field = _num_of(get_field(glyphs, 3))
        value = time.value_of(field)
        if not at or not table:
            return
        if value is None:
            sizes = [resolve(i) for i in table]
            w = max(i["width"] for i in sizes)
            h = max(i["height"] for i in sizes)
            canvas.outline(at["x"], at["y"], w, h, PLACEHOLDER)
        elif value < 0 or value >= len(table):
            raise RenderError(f"field {field} needs glyph {value} but table has {len(table)} entries")
        else:
            canvas.paste(resolve(table[value]), at["x"], at["y"])
    elif form == 0:
        payload = _message(get_field(slot, 3))
        box = _rect(get_field(payload, 1))
        colour = _rect(get_field(payload, 2))
        if box and colour:
            for y in range(box["y"], box["y"] + box["h"]):
                for x in range(box["x"], box["x"] + box["w"]):
                    canvas.blend_pixel(x, y, colour["x"], colour["y"],
                                       colour["w"], colour["h"])
            if annotate:
                canvas.outline(box["x"], box["y"], box["w"], box["h"], PLACEHOLDER)
    elif form == 10:
        payload = _message(get_field(slot, 11))
        box = _rect(get_field(payload, 1))
        colour = _rect(get_field(payload, 2))
        if box and colour:
            for y in range(box["y"], box["y"] + box["h"]):
                for x in range(box["x"], box["x"] + box["w"]):
                    canvas.blend_pixel(x, y, colour["x"], colour["y"],
                                       colour["w"], colour["h"])
            if annotate:
                canvas.outline(box["x"], box["y"], box["w"], box["h"], PLACEHOLDER)
    elif form in (5, 6, 7):
        payload = _message(get_field(slot, {5: 8, 6: 9, 7: 10}[form]))
        image_id_value = _as_string(get_field(payload, 1))
        box = _rect(get_field(payload, 2))
        if not image_id_value or not box:
            return
        # Editor preview only: the firmware rotates hands by a mapping the
        # bytes do not prove, so draw the asset in place and mark its box.
        image = resolve(image_id_value)
        for y in range(box["h"]):
            for x in range(box["w"]):
                sx, sy = box["x"] + x, box["y"] + y
                if sx < 0 or sy < 0 or sx >= canvas.width or sy >= canvas.height:
                    continue
                if x < image["width"] and y < image["height"]:
                    o = (y * image["width"] + x) * 4
                    canvas.blend_pixel(sx, sy, image["pixels"][o], image["pixels"][o + 1],
                                       image["pixels"][o + 2], image["pixels"][o + 3])
        if annotate:
            canvas.outline(box["x"], box["y"], box["w"], box["h"], FRAME)
            if form in (5, 7):
                pivot = _point(get_field(payload, 3))
                if pivot:
                    canvas.outline(pivot["x"] - 2, pivot["y"] - 2, 5, 5, PLACEHOLDER)
    elif form == 3:
        number = _message(get_field(slot, 6))
        at = _point(get_field(number, 3))
        if not at:
            return
        x = at["x"]
        for image_id_value in [_as_string(n) for n in get_all(number, 1)]:
            img = resolve(image_id_value)
            canvas.paste(img, x, at["y"])
            x += img["width"]
