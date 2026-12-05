"""The editable document: a face as data the web editor can drag and export.

A document is plain JSON-compatible data (base64 PNGs plus numbers), so the
browser holds the whole face and sends it back on every save. ``to_document``
converts an opened ``.hwt`` into one; ``build`` turns one back into bytes.

Every slot form the 25-face corpus contains is modelled (0/1/2/3/5/6/7/10).
Null and unknown group data (``f7``/``f9`` descriptors, widget bodies) is kept
as raw protobuf and spliced back untouched, so opening a face and exporting it
does not quietly drop structures the editor cannot draw.
"""

import base64
import xml.etree.ElementTree as ET

from . import archive as zipmod
from . import author
from . import container as container_mod
from . import face as face_mod
from . import image as image_mod
from . import png as png_mod
from . import render as render_mod
from .protobuf import parse, get_field, get_all, num
from .scene import FIELD_NAMES, FORM_NAMES

PAYLOAD = {0: 3, 1: 4, 2: 5, 3: 6, 5: 8, 6: 9, 7: 10, 10: 11}
KNOWN_GROUP_EXTRA = {7, 9}
TEXTURE = {0: "textbox", 1: "image", 2: "glyphs", 3: "number",
           5: "hand", 6: "quad", 7: "hand-wide", 10: "textbox-wide"}


class DocumentError(Exception):
    pass


def _b64(data):
    return base64.b64encode(data).decode("ascii")


def _unb64(text):
    return base64.b64decode(text or "")


def _n(nodes, field, default=None):
    node = get_field(nodes, field)
    return num(node.value) if node is not None and node.wire == 0 else default


def _text(nodes, field):
    node = get_field(nodes, field)
    return node.value.decode("latin-1") if node is not None and node.wire == 2 else None


def _quad(nodes, field):
    node = get_field(nodes, field)
    if node is None or node.wire != 2:
        return None
    body = parse(node.value)
    return [_n(body, i, 0) for i in range(1, 5)]


def _point(nodes, field):
    node = get_field(nodes, field)
    if node is None or node.wire != 2:
        return None
    body = parse(node.value)
    return [_n(body, 1, 0), _n(body, 2, 0)]


# ---- .hwt -> document ------------------------------------------------------

def _slot(slot_nodes, key):
    form = _n(slot_nodes, 2)
    payload = get_field(slot_nodes, PAYLOAD.get(form, -1))
    if payload is None or payload.wire != 2:
        raise DocumentError(f"slot {key}: form {form} has no known payload")
    body = parse(payload.value)
    slot = {"key": key, "form": form, "index": _n(slot_nodes, 1)}

    if form == 1:
        slot["image"] = _text(body, 1)
        slot["x"], slot["y"] = _point(body, 2) or [0, 0]
    elif form == 2:
        slot["glyphs"] = [_text_node(n) for n in get_all(body, 1)]
        slot["x"], slot["y"] = _point(body, 2) or [0, 0]
        slot["field"] = _n(body, 3)
    elif form == 3:
        slot["digits"] = [_text_node(n) for n in get_all(body, 1)]
        aux = [_text_node(n) for n in get_all(body, 2)]
        if aux:
            slot["aux"] = aux[0]
        slot["x"], slot["y"] = _point(body, 3) or [0, 0]
        if _n(body, 4) is not None:
            slot["anchor"] = _n(body, 4)
        slot["selector"] = _n(body, 5)
        aux2 = [_text_node(n) for n in get_all(body, 6)]
        if aux2:
            slot["aux2"] = aux2[0]
    elif form in (0, 10):
        slot["box"] = _quad(body, 1)
        slot["color"] = _quad(body, 2)
        slot["field"] = _n(body, 3)
        if form == 0:
            slot["f4"] = _n(body, 4)
            slot["selector"] = _n(body, 5)
        else:
            slot["f4"] = _n(body, 4)
            slot["selector"] = _n(body, 5)
            slot["f6"] = _n(body, 6)
            slot["f7"] = _n(body, 7)
    elif form == 6:
        slot["image"] = _text(body, 1)
        slot["box"] = _quad(body, 2)
        slot["f3"] = _n(body, 3)
    elif form == 5:
        slot["image"] = _text(body, 1)
        slot["box"] = _quad(body, 2)
        slot["pivot"] = _point(body, 3)
        slot["f4"] = _n(body, 4)
        slot["sweep"] = _n(body, 5)
        slot["f6"] = _n(body, 6)
    elif form == 7:
        slot["image"] = _text(body, 1)
        slot["box"] = _quad(body, 2)
        slot["pivot"] = _point(body, 3)
        for field in (4, 5, 6, 8):
            slot[f"f{field}"] = _n(body, field)
        slot["sweep"] = _n(body, 7)
    return slot


def _text_node(node):
    return node.value.decode("latin-1") if node.wire == 2 else str(num(node.value))


def _description(members):
    member = zipmod.member(members, "description.xml")
    if not member:
        return {}
    try:
        root = ET.fromstring(member["data"])
    except ET.ParseError:
        return {}
    out = {}
    names = {"title-cn": "titleCn", "font-cn": "fontCn"}
    for child in root:
        name = child.tag.split("}")[-1]
        out[names.get(name, name)] = (child.text or "").strip()
    return out


def to_document(buf):
    opened = face_mod.open_face(buf)
    container = opened["container"]
    nodes = parse(container["sceneRaw"])
    images = []
    thumbnail = None
    for i, entry in enumerate(container["entries"]):
        if entry["size"] == 0:
            continue
        try:
            image = container_mod.decode_entry(container, i)
        except image_mod.ImageError:
            continue
        png_bytes = png_mod.encode(image["width"], image["height"], image["pixels"])
        record = {
            "id": container_mod.image_id(i), "width": image["width"],
            "height": image["height"], "minRun": image["minRun"],
            "magic": "pair" if image["magic"] == image_mod.MAGIC_PAIR else "normal",
            "png": _b64(png_bytes),
        }
        if entry["thumbnail"]:
            record["thumbnail"] = True
            thumbnail = {"png": record["png"]}
        else:
            images.append(record)

    groups = []
    for group_node in get_all(nodes, 1):
        body = parse(group_node.value)
        group_id = _n(body, 1)
        group = {"id": group_id, "f2": _n(body, 2, 0)}
        if _n(body, 3) is not None:
            group["f3"] = _n(body, 3)
        background = _text(body, 4)
        if background is None:
            pass
        elif background and background in {im["id"] for im in images}:
            group["background"] = background
            group["f4"] = ""
        else:
            group["f4"] = background
        slots = []
        for si, slot_node in enumerate(get_all(body, 5)):
            if slot_node.wire != 2:
                continue
            slots.append(_slot(parse(slot_node.value), f"g{group_id}s{si}"))
        group["slots"] = slots
        widgets = []
        for widget_node in get_all(body, 8):
            if widget_node.wire != 2:
                continue
            wbody = parse(widget_node.value)
            box = _quad(wbody, 5)
            widgets.append({
                "raw": _b64(widget_node.value),
                "type": _n(wbody, 8),
                "box": box,
                "children": len(get_all(wbody, 6)),
            })
        group["widgets"] = widgets
        group["extras"] = [
            {"field": n.field, "body": _b64(n.value)}
            for n in body if n.field in KNOWN_GROUP_EXTRA and n.wire == 2
        ]
        groups.append(group)

    previews = {}
    for key, name in (("cover", "preview/cover.jpg"), ("icon_small", "preview/icon_small.jpg")):
        member = zipmod.member(opened["members"], name)
        if member:
            previews[key] = _b64(member["data"])

    description = _description(opened["members"])
    return {
        "version": 1,
        "title": _text(nodes, 2) or "",
        "theme": _text(nodes, 3) or "",
        "description": description,
        "thumbnail": thumbnail,
        "previews": previews,
        "images": images,
        "groups": groups,
    }


# ---- document -> .hwt ------------------------------------------------------

def _map_refs(slot, mapping):
    out = dict(slot)
    if "image" in out:
        out["image"] = mapping.get(out["image"], out["image"])
    for field in ("glyphs", "digits"):
        if field in out:
            out[field] = [mapping.get(ref, ref) for ref in out[field]]
    for field in ("aux", "aux2"):
        if field in out:
            out[field] = mapping.get(out[field], out[field])
    return out


def _to_spec(doc):
    images = []
    mapping = {}
    for i, image in enumerate(doc.get("images", [])):
        decoded = png_mod.decode(_unb64(image["png"]))
        images.append({
            "rgba": decoded["pixels"], "width": decoded["width"],
            "height": decoded["height"], "magic": image.get("magic", "normal"),
            "minRun": image.get("minRun", 2),
        })
        mapping[image["id"]] = container_mod.image_id(i + 1)

    groups = []
    for group in doc.get("groups", []):
        out = {"id": int(group["id"]), "f2": int(group.get("f2", 0)),
               "slots": [_map_refs(slot, mapping) for slot in group.get("slots", [])],
               "widgets": [{"raw": _unb64(widget["raw"])} if "raw" in widget else widget
                           for widget in group.get("widgets", [])],
               "extras": [{"field": int(extra["field"]), "body": _unb64(extra["body"])}
                          for extra in group.get("extras", [])]}
        if "f3" in group:
            out["f3"] = int(group["f3"])
        if "background" in group:
            out["background"] = mapping.get(group["background"], group["background"])
        if "f4" in group:
            out["f4"] = str(group["f4"])
        groups.append(out)

    spec = {
        "title": doc.get("title") or "Untitled",
        "theme": doc.get("theme") or "THEME",
        "description": doc.get("description") or {},
        "images": images,
        "groups": groups,
        # Opened corpus faces place glyphs partly off-panel; only brand-new
        # specs are held to the panel bounds.
        "allow_overflow": True,
    }
    if doc.get("thumbnail"):
        thumb = png_mod.decode(_unb64(doc["thumbnail"]["png"]))
        spec["thumbnail"] = {"rgba": thumb["pixels"], "width": thumb["width"],
                             "height": thumb["height"]}
    previews = doc.get("previews") or {}
    spec["previews"] = {key: {"data": _unb64(value)} for key, value in previews.items() if value}
    return spec


def build(doc):
    """Return the bytes of a complete .hwt for ``doc``."""
    return author.build(_to_spec(doc))


def open_built(data):
    return face_mod.open_face(data)


def preview(doc, scale=1, annotate=True):
    container = author.build_container(_to_spec(doc))
    rendered = render_mod.render(container, scale=scale, annotate=annotate)
    return {
        "png": _b64(png_mod.encode(rendered["width"], rendered["height"],
                                  rendered["pixels"])),
        "width": rendered["width"], "height": rendered["height"],
        "container": container,
    }


# ---- element geometry for the drag overlay --------------------------------

def _image_sizes(doc):
    return {image["id"]: (image["width"], image["height"])
            for image in doc.get("images", [])}


def slot_rect(slot, sizes):
    form = slot.get("form")
    if form in (0, 5, 6, 7, 10):
        return list(slot.get("box") or [0, 0, 0, 0])
    if form == 1:
        w, h = sizes.get(slot.get("image"), (0, 0))
        return [slot.get("x", 0), slot.get("y", 0), w, h]
    if form == 2:
        glyphs = [sizes.get(ref, (0, 0)) for ref in slot.get("glyphs") or []] or [(0, 0)]
        return [slot.get("x", 0), slot.get("y", 0),
                max(w for w, _ in glyphs), max(h for _, h in glyphs)]
    if form == 3:
        digits = [sizes.get(ref, (0, 0)) for ref in slot.get("digits") or []]
        return [slot.get("x", 0), slot.get("y", 0),
                sum(w for w, _ in digits), max((h for _, h in digits), default=0)]
    return [0, 0, 0, 0]


def elements(doc):
    sizes = _image_sizes(doc)
    out = []
    for group in doc.get("groups", []):
        for slot in group.get("slots", []):
            form = slot.get("form")
            field = slot.get("field")
            label = FORM_NAMES.get(form, TEXTURE.get(form, "slot"))
            if field is not None:
                label += f" · {FIELD_NAMES.get(field, field)}"
            out.append({
                "key": slot.get("key"), "group": group["id"], "form": form,
                "label": label, "rect": slot_rect(slot, sizes),
                "field": field,
            })
    return out
