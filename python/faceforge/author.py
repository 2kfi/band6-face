"""Build a .hwt from nothing: a declarative spec plus images, no base face.

The spec is plain JSON-compatible data (see ``python/examples/clock.json``):

    {
      "title": "Demo", "theme": "DEMO",
      "thumbnail": {"path": "thumb.png"},        # optional; pair-encoded entry 0
      "images": [{"path": "bg.png"}, ...],       # id 002, 003, ... in this order
      "groups": [
        {"id": 0, "f3": 0, "f4": "", "slots": [
          {"form": 1, "image": "002", "x": 0, "y": 0},
          {"form": 2, "field": 59, "glyphs": ["004", "005", "006"], "x": 2, "y": 290}
        ]}
      ],
      "description": {"author": "...", "version": "1.0", "screen": "HWHD07"},
      "previews": {"cover": "cover.jpg", "icon_small": "icon.jpg"}
    }

Image references are scene-graph ids (``"002"`` is the first addressable image).
Integers in an image reference are 0-based indices into ``images``.

Only structures measured in the 25-face corpus are emitted: slot forms
0/1/2/3/5/6/7/10 and ``f8`` widget containers. Form 7's ``f4``..``f8`` and form
10's ``f4``/``f6``/``f7`` are unnamed trailing params copied from the spec.
Everything is generated in ascending field order, the order every face uses.
"""

import json
import os

from . import archive as zipmod
from . import container as container_mod
from . import image as image_mod
from . import png as png_mod
from .protobuf import Node, serialize

PANEL_W, PANEL_H = 194, 368
SCREEN = "HWHD07"
# Exact glyph-table length per data field, measured across the 25-face corpus
# (docs/reverse-engineering/R2-fields-widgets.md 1.2). Field 86 has two lengths.
FIELD_DOMAINS = {
    50: 3, 51: 13, 52: 8, 53: 11, 54: 11,
    59: 3, 60: 10, 61: 6, 62: 10, 63: 6, 64: 10,
    70: 4, 71: 10, 72: 2, 73: 2, 92: 13,
    244: 6, 245: 10, 246: 6, 247: 10,
}


class AuthorError(Exception):
    pass


# ---- protobuf node helpers -------------------------------------------------

def _v(field, value):
    return Node(field, 0, int(value))


def _s(field, text):
    return Node(field, 2, text.encode("latin-1"))


def _msg(field, children):
    return Node(field, 2, serialize(children))


def _point(x, y):
    return [_v(1, int(x)), _v(2, int(y))]


def _rect(x, y, w, h):
    return [_v(1, int(x)), _v(2, int(y)), _v(3, int(w)), _v(4, int(h))]


def _get(spec, key, default=None):
    if key in spec:
        return spec[key]
    if default is None:
        raise AuthorError(f"missing required key {key!r}")
    return default


# ---- spec -> scene graph ---------------------------------------------------

def _image_ref(ref, ids):
    if isinstance(ref, bool):
        raise AuthorError(f"bad image reference {ref!r}")
    if isinstance(ref, int):
        if not 0 <= ref < len(ids):
            raise AuthorError(f"image index {ref} out of range 0..{len(ids) - 1}")
        return ids[ref]
    if isinstance(ref, str) and ref in ids:
        return ref
    raise AuthorError(f"unknown image reference {ref!r}; available {ids}")


def _slot_body(spec, ids, index=None):
    form = int(_get(spec, "form"))
    if index is None:
        index = int(spec.get("index", 0))
    head = [_v(1, index), _v(2, form)]

    if form == 1:
        return head + [_msg(4, [
            _s(1, _image_ref(_get(spec, "image"), ids)),
            _msg(2, _point(_get(spec, "x"), _get(spec, "y"))),
        ])]

    if form == 2:
        field = int(_get(spec, "field"))
        glyphs = [_image_ref(g, ids) for g in _get(spec, "glyphs")]
        _check_domain(field, len(glyphs))
        inner = [_s(1, g) for g in glyphs]
        inner += [_msg(2, _point(_get(spec, "x"), _get(spec, "y"))), _v(3, field)]
        return head + [_msg(5, inner)]

    if form == 3:
        inner = [_s(1, _image_ref(g, ids)) for g in _get(spec, "digits")]
        if "aux" in spec:
            inner.append(_s(2, _image_ref(spec["aux"], ids)))
        inner.append(_msg(3, _point(_get(spec, "x"), _get(spec, "y"))))
        if "anchor" in spec:
            inner.append(_v(4, int(spec["anchor"])))
        inner.append(_v(5, int(_get(spec, "selector"))))
        if "aux2" in spec:
            inner.append(_s(6, _image_ref(spec["aux2"], ids)))
        return head + [_msg(6, inner)]

    if form == 0:
        box = _get(spec, "box")
        if len(box) != 4:
            raise AuthorError("form 0 box must be [x, y, w, h]")
        colour = spec.get("color", [255, 255, 255, 255])
        if len(colour) != 4:
            raise AuthorError("form 0 color must be [r, g, b, a]")
        payload = [
            _msg(1, _rect(*box)),
            _msg(2, [_v(1, colour[0]), _v(2, colour[1]),
                     _v(3, colour[2]), _v(4, colour[3])]),
            _v(3, int(_get(spec, "field"))),
            _v(4, int(spec.get("f4", 1))),
            _v(5, int(_get(spec, "selector"))),
        ]
        return head + [_msg(3, payload)]

    if form == 5:
        payload = [
            _s(1, _image_ref(_get(spec, "image"), ids)),
            _msg(2, _rect(*_get(spec, "box"))),
            _msg(3, _point(*_get(spec, "pivot"))),
            _v(4, int(spec.get("f4", 0))),
            _v(5, int(spec.get("sweep", 360))),
            _v(6, int(spec.get("f6", 150))),
        ]
        return head + [_msg(8, payload)]

    if form == 6:
        payload = [
            _s(1, _image_ref(_get(spec, "image"), ids)),
            _msg(2, _rect(*_get(spec, "box"))),
            _v(3, int(spec.get("f3", 150))),
        ]
        return head + [_msg(9, payload)]

    if form == 7:
        # Wide hand: same head as form 5 plus two unnamed trailing params.
        payload = [
            _s(1, _image_ref(_get(spec, "image"), ids)),
            _msg(2, _rect(*_get(spec, "box"))),
            _msg(3, _point(*_get(spec, "pivot"))),
            _v(4, int(spec.get("f4", 0))),
            _v(5, int(spec.get("f5", 0))),
            _v(6, int(spec.get("f6", 0))),
            _v(7, int(spec.get("sweep", 360))),
            _v(8, int(spec.get("f8", 0))),
        ]
        return head + [_msg(10, payload)]

    if form == 10:
        # Wide textbox: form 0's payload plus two trailing params.
        box = _get(spec, "box")
        colour = spec.get("color", [255, 255, 255, 255])
        if len(box) != 4 or len(colour) != 4:
            raise AuthorError("form 10 needs box and color of length 4")
        payload = [
            _msg(1, _rect(*box)),
            _msg(2, [_v(1, colour[0]), _v(2, colour[1]),
                     _v(3, colour[2]), _v(4, colour[3])]),
            _v(3, int(_get(spec, "field"))),
            _v(4, int(spec.get("f4", 0))),
            _v(5, int(_get(spec, "selector"))),
            _v(6, int(spec.get("f6", 0))),
            _v(7, int(spec.get("f7", 0))),
        ]
        return head + [_msg(11, payload)]

    raise AuthorError(f"unsupported slot form {form}")


def _check_domain(field, length):
    expected = FIELD_DOMAINS.get(field)
    if expected is not None and length != expected:
        raise AuthorError(
            f"field {field} needs {expected} glyphs (its value domain), got {length}"
        )


def _widget_node(spec, ids):
    body = [_v(1, int(spec.get("index", 0))), _v(2, int(spec.get("f2", 0)))]
    if "box" in spec:
        body.append(_msg(5, _rect(*spec["box"])))
    for i, child in enumerate(_get(spec, "children")):
        body.append(_msg(6, _slot_body(child, ids, i)))
    body.append(_s(7, _image_ref(spec["image"], ids)) if "image" in spec else Node(7, 2, b""))
    body.append(_v(8, int(_get(spec, "type"))))
    return _msg(8, body)


def scene_bytes(spec, ids):
    nodes = []
    slot_index = 0
    for group in _get(spec, "groups"):
        body = [_v(1, int(_get(group, "id"))), _v(2, int(group.get("f2", 0)))]
        if "f3" in group:
            body.append(_v(3, int(group["f3"])))
        if "background" in group:
            body.append(_s(4, _image_ref(group["background"], ids)))
        elif "f4" in group:
            body.append(_s(4, str(group["f4"])))
        for slot in group.get("slots", []):
            body.append(_msg(5, _slot_body(slot, ids, int(slot.get("index", slot_index)))))
            slot_index += 1
        for widget in group.get("widgets", []):
            # A preserved widget is re-emitted from its raw body, never re-parsed.
            body.append(Node(8, 2, bytes(widget["raw"])) if "raw" in widget
                        else _widget_node(widget, ids))
        for extra in group.get("extras", []):
            body.append(Node(int(extra["field"]), 2, bytes(extra["body"])))
        body.sort(key=lambda node: node.field)
        nodes.append(_msg(1, body))
    nodes.append(_s(2, str(_get(spec, "title"))))
    nodes.append(_s(3, str(_get(spec, "theme"))))
    return serialize(nodes)


# ---- images ----------------------------------------------------------------

def _load_image(spec, base_dir):
    if "rgba" in spec:
        width, height = int(_get(spec, "width")), int(_get(spec, "height"))
        pixels = bytes(spec["rgba"])
    elif "pixels" in spec:
        width, height = int(_get(spec, "width")), int(_get(spec, "height"))
        pixels = bytes(spec["pixels"])
    else:
        path = os.path.join(base_dir, _get(spec, "path"))
        with open(path, "rb") as handle:
            decoded = png_mod.decode(handle.read())
        width, height, pixels = decoded["width"], decoded["height"], decoded["pixels"]
    if len(pixels) != width * height * 4:
        raise AuthorError(f"image {width}x{height} has {len(pixels)} pixel bytes")
    magic = image_mod.MAGIC_PAIR if spec.get("magic") in ("pair", "f5652345") \
        else image_mod.MAGIC_NORMAL
    if magic == image_mod.MAGIC_PAIR and width % 2:
        raise AuthorError("pair images need an even width")
    return {
        "magic": magic, "width": width, "height": height, "pixels": pixels,
        "minRun": int(spec.get("minRun", image_mod.DEFAULT_MIN_RUN)),
    }


def _check_extent(spec, images_by_id, ids):
    panel_w, panel_h = PANEL_W, PANEL_H

    def size_of(ref):
        encoded = images_by_id[_image_ref(ref, ids)]
        return encoded["width"], encoded["height"]

    for group in _get(spec, "groups"):
        for slot in list(group.get("slots", [])) + [
            child for widget in group.get("widgets", [])
            if "raw" not in widget for child in widget.get("children", [])
        ]:
            form = int(slot.get("form"))
            if form == 1:
                w, h = size_of(slot["image"])
                x, y = int(slot["x"]), int(slot["y"])
                if x < 0 or y < 0 or x + w > panel_w or y + h > panel_h:
                    raise AuthorError(f"image {slot['image']} at ({x},{y}) leaves {panel_w}x{panel_h}")
            elif form == 2:
                sizes = [size_of(g) for g in slot["glyphs"]]
                w = max(s[0] for s in sizes)
                h = max(s[1] for s in sizes)
                x, y = int(slot["x"]), int(slot["y"])
                if x < 0 or y < 0 or x + w > panel_w or y + h > panel_h:
                    raise AuthorError(f"glyph slot {slot['field']} at ({x},{y}) leaves the panel")
            elif form in (0, 7, 10):
                x, y, w, h = (int(v) for v in slot["box"])
                if x < 0 or y < 0 or x + w > panel_w or y + h > panel_h:
                    raise AuthorError(f"box at ({x},{y},{w},{h}) leaves the panel")


# ---- archive ---------------------------------------------------------------

def _description_xml(spec):
    info = spec.get("description") or {}
    screen = info.get("screen", SCREEN)
    if screen != SCREEN:
        raise AuthorError(f"screen must be {SCREEN}, got {screen!r}")

    def tag(name, value):
        if value is None:
            return ""
        escaped = (str(value).replace("&", "&amp;").replace("<", "&lt;")
                   .replace(">", "&gt;").replace("'", "&apos;").replace('"', "&quot;"))
        return f"        <{name}>{escaped}</{name}>\n"

    xml = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n  <HwTheme>\n"
    xml += tag("title", info.get("title", spec.get("title")))
    xml += tag("title-cn", info.get("titleCn"))
    xml += tag("author", info.get("author"))
    xml += tag("designer", info.get("designer"))
    xml += tag("screen", screen)
    xml += tag("version", info.get("version"))
    xml += tag("font", info.get("font", "Default"))
    xml += tag("font-cn", info.get("fontCn", "默认"))
    xml += tag("briefinfo", info.get("briefinfo"))
    xml += "  </HwTheme>\n"
    return xml.encode("utf-8")


def build_container(spec, base_dir="."):
    """Return the assembled inner container (scene + images), no ZIP."""
    if not isinstance(spec, dict):
        raise AuthorError("spec must be an object")
    images = [_load_image(item, base_dir) for item in spec.get("images", [])]
    ids = [container_mod.image_id(i + 1) for i in range(len(images))]
    scene = scene_bytes(spec, ids)

    encoded = [image_mod.encode(image) for image in images]
    if not spec.get("allow_overflow"):
        _check_extent(spec, dict(zip(ids, images)), ids)

    entries = []
    blob = b""
    thumbnail = spec.get("thumbnail")
    if thumbnail:
        thumb = _load_image(thumbnail, base_dir)
        # Every corpus face's entry 0 is a 126x238 pair image.
        if (thumb["width"], thumb["height"]) != (126, 238):
            raise AuthorError(f"thumbnail must be 126x238, got "
                              f"{thumb['width']}x{thumb['height']}")
        data = image_mod.encode({**thumb, "magic": image_mod.MAGIC_PAIR})
        entries.append({"offset": 0, "size": len(data), "thumbnail": True})
        blob += data
    else:
        entries.append({"offset": 0, "size": 0, "thumbnail": True})
    for data in encoded:
        entries.append({"offset": len(blob), "size": len(data), "thumbnail": False})
        blob += data

    return {
        "magic": container_mod.MAGIC, "pad": 0, "sceneRaw": scene,
        "entries": entries, "blob": blob,
    }


def build(spec, base_dir="."):
    """Return the bytes of a complete .hwt generated from ``spec``."""
    if not isinstance(spec, dict):
        raise AuthorError("spec must be an object")
    container = build_container(spec, base_dir)
    members = [{"name": "com.huawei.watchface",
                "data": container_mod.serialize(container), "method": 8}]
    members.append({"name": "description.xml", "data": _description_xml(spec), "method": 8})
    previews = spec.get("previews") or {}
    for key, name in (("cover", "preview/cover.jpg"), ("icon_small", "preview/icon_small.jpg")):
        if key not in previews:
            continue
        value = previews[key]
        if isinstance(value, dict):
            data = value.get("data") or b""
        else:
            with open(os.path.join(base_dir, value), "rb") as handle:
                data = handle.read()
        members.append({"name": name, "data": data, "method": 8})
    return zipmod.write(members)
