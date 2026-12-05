"""Scene-graph inspection and surgical edits over raw protobuf nodes.

Everything here works on the raw node tree, never on a typed schema, so an
untouched message is re-emitted byte-for-byte and fields the model does not
understand survive edits.
"""

from .protobuf import parse, serialize, classify, get_field, get_all, num
from .container import image_id

GROUP_BACKGROUND = 0
GROUP_TIME = 1
GROUP_DAY = 2
GROUP_WIDGETS = 3

FIELD_NAMES = {
    50: "unidentified", 51: "unidentified", 52: "day_of_week",
    53: "weather_condition", 54: "unidentified",
    59: "hours_tens", 60: "hours_ones", 61: "minutes_tens", 62: "minutes_ones",
    63: "seconds_tens", 64: "seconds_ones",
    70: "day_tens", 71: "day_ones", 73: "temperature_unit",
    86: "unidentified", 92: "unidentified", 134: "opaque", 135: "unidentified",
    138: "opaque", 149: "opaque", 150: "unidentified", 153: "unidentified",
    154: "unidentified", 163: "unidentified", 164: "unidentified", 169: "opaque",
    244: "unidentified", 245: "unidentified", 246: "unidentified", 247: "unidentified",
}

FORM_NAMES = {
    0: "textbox", 1: "image", 2: "glyphs", 3: "number",
    5: "hand", 6: "quad-image", 7: "hand-wide", 10: "textbox-wide",
}


def _message(node):
    if node is None:
        return []
    if node._nodes is None:
        node._nodes = parse(node.value)
    return node._nodes


def _set_message(node, nodes):
    node._nodes = nodes
    node.value = serialize(nodes)


def _as_string(node):
    return node.value.decode("latin-1") if node is not None else None


def _set_string(node, text):
    node.value = text.encode("latin-1")


def _num_of(node):
    return num(node.value) if node is not None else None


def _groups_of(nodes):
    groups = []
    for node in get_all(nodes, 1):
        body = _message(node)
        groups.append({"node": node, "body": body, "id": _num_of(get_field(body, 1))})
    return groups


def to_tree(nodes, depth=6, max_nodes=4000):
    budget = max_nodes

    def walk(items, level):
        nonlocal budget
        out = []
        for node in items:
            budget -= 1
            if budget < 0:
                out.append({"field": node.field, "wire": node.wire, "kind": "truncated"})
                break
            if node.wire == 0:
                out.append({"field": node.field, "wire": 0, "kind": "varint", "value": num(node.value)})
            elif node.wire != 2:
                out.append({"field": node.field, "wire": node.wire, "kind": "fixed",
                            "bytes": len(node.value)})
            else:
                classified = classify(node)
                if classified["kind"] == "string":
                    out.append({"field": node.field, "wire": 2, "kind": "string",
                                "text": classified["text"]})
                elif classified["kind"] == "message" and level < depth:
                    out.append({"field": node.field, "wire": 2, "kind": "message",
                                "children": walk(classified["nodes"], level + 1)})
                elif classified["kind"] == "message":
                    out.append({"field": node.field, "wire": 2, "kind": "message",
                                "children": [], "truncated": True})
                else:
                    out.append({"field": node.field, "wire": 2, "kind": "bytes",
                                "length": len(node.value)})
        return out

    return walk(nodes, 0)


def _point(node):
    if node is None or node.wire != 2:
        return None
    body = _message(node)
    return {"x": _num_of(get_field(body, 1)) or 0, "y": _num_of(get_field(body, 2)) or 0}


def _rect(node):
    if node is None or node.wire != 2:
        return None
    body = _message(node)
    return {"x": _num_of(get_field(body, 1)) or 0, "y": _num_of(get_field(body, 2)) or 0,
            "w": _num_of(get_field(body, 3)) or 0, "h": _num_of(get_field(body, 4)) or 0}


def _slot_view(slot_nodes):
    form = _num_of(get_field(slot_nodes, 2))
    view = {"index": _num_of(get_field(slot_nodes, 1)), "form": form,
            "formName": FORM_NAMES.get(form, "unknown")}
    if form == 1:
        img = _message(get_field(slot_nodes, 4))
        view["image"] = _as_string(get_field(img, 1))
        view["position"] = _point(get_field(img, 2))
    elif form == 2:
        glyphs = _message(get_field(slot_nodes, 5))
        view["table"] = [_as_string(n) for n in get_all(glyphs, 1)]
        view["position"] = _point(get_field(glyphs, 2))
        view["field"] = _num_of(get_field(glyphs, 3))
        view["fieldName"] = FIELD_NAMES.get(view["field"], "unidentified")
    elif form == 0:
        box = _message(get_field(slot_nodes, 3))
        view["box"] = _rect(get_field(box, 1))
        view["field"] = _num_of(get_field(box, 3))
        view["fieldName"] = FIELD_NAMES.get(view["field"], "unidentified")
        view["selector"] = _num_of(get_field(box, 5))
    elif form == 3:
        number = _message(get_field(slot_nodes, 6))
        view["digits"] = [_as_string(n) for n in get_all(number, 1)]
        view["position"] = _point(get_field(number, 3))
        view["selector"] = _num_of(get_field(number, 5))
    return view


def _slot_ids(slot):
    if slot["form"] == 1:
        return [slot["image"]] if slot.get("image") else []
    if slot["form"] == 2:
        return slot.get("table") or []
    if slot["form"] == 3:
        return slot.get("digits") or []
    return []


def summary(scene_raw):
    nodes = parse(scene_raw)
    title = _as_string(get_field(nodes, 2))
    theme = _as_string(get_field(nodes, 3))
    groups = []
    image_ids = set()
    fields = {}
    slot_count = 0
    widget_count = 0
    time = []
    for group in _groups_of(nodes):
        slots = [_slot_view(_message(n)) for n in get_all(group["body"], 5)]
        widgets = [_message(n) for n in get_all(group["body"], 8)]
        group_image = _as_string(get_field(group["body"], 4))
        if group_image:
            image_ids.add(group_image)
        forms = {}
        for slot in slots:
            slot_count += 1
            forms[slot["form"]] = forms.get(slot["form"], 0) + 1
            image_ids.update(_slot_ids(slot))
            if slot.get("field") is not None:
                fields[slot["field"]] = fields.get(slot["field"], 0) + 1
            if group["id"] == GROUP_TIME and slot["form"] == 2:
                time.append(slot)
        for widget in widgets:
            widget_count += 1
            for child in get_all(widget, 6):
                slot = _slot_view(_message(child))
                slot_count += 1
                image_ids.update(_slot_ids(slot))
                if slot.get("field") is not None:
                    fields[slot["field"]] = fields.get(slot["field"], 0) + 1
        groups.append({
            "id": group["id"], "slots": len(slots), "widgets": len(widgets),
            "forms": forms, "image": group_image or None,
            "time": slots if group["id"] == GROUP_TIME else None,
        })
    return {
        "title": title, "theme": theme, "groups": groups, "time": time,
        "slotCount": slot_count, "widgetCount": widget_count,
        "imagesReferenced": sorted(i for i in image_ids if i),
        "fields": [{"id": i, "count": c, "name": FIELD_NAMES.get(i, "unidentified")}
                   for i, c in fields.items()],
    }


def repoint_background(scene_raw, new_image_id):
    nodes = parse(scene_raw)
    changed = 0
    for group in _groups_of(nodes):
        if group["id"] != GROUP_BACKGROUND:
            continue
        body = _message(group["node"])
        ref = get_field(body, 4)
        if ref is not None and ref.wire == 2:
            _set_string(ref, new_image_id)
            changed += 1
        for slot_node in get_all(body, 5):
            slot = _message(slot_node)
            if _num_of(get_field(slot, 2)) != 1:
                continue
            img = get_field(slot, 4)
            if img is None:
                continue
            img_body = _message(img)
            ref2 = get_field(img_body, 1)
            if ref2 is not None:
                _set_string(ref2, new_image_id)
                changed += 1
            _set_message(img, img_body)
            _set_message(slot_node, slot)
        _set_message(group["node"], body)
    return {"sceneRaw": serialize(nodes), "changed": changed}


def move_time(scene_raw, y):
    nodes = parse(scene_raw)
    changed = 0
    for group in _groups_of(nodes):
        if group["id"] != GROUP_TIME:
            continue
        for slot_node in get_all(group["body"], 5):
            slot = _message(slot_node)
            if _num_of(get_field(slot, 2)) != 2:
                continue
            glyph_node = get_field(slot, 5)
            if glyph_node is None:
                continue
            glyphs = _message(glyph_node)
            field = _num_of(get_field(glyphs, 3))
            if field not in (59, 60, 61, 62):
                continue
            pt_node = get_field(glyphs, 2)
            if pt_node is None:
                continue
            pt = _message(pt_node)
            y_node = get_field(pt, 2)
            if y_node is None:
                continue
            y_node.value = y
            _set_message(pt_node, pt)
            _set_message(glyph_node, glyphs)
            _set_message(slot_node, slot)
            changed += 1
        if changed > 0:
            _set_message(group["node"], group["body"])
    return {"sceneRaw": serialize(nodes), "changed": changed}


def set_title(scene_raw, title):
    nodes = parse(scene_raw)
    node = get_field(nodes, 2)
    if node is None:
        return {"sceneRaw": scene_raw, "changed": 0}
    _set_string(node, title)
    return {"sceneRaw": serialize(nodes), "changed": 1}


def title_of(scene_raw):
    return _as_string(get_field(parse(scene_raw), 2))


def next_image_id(container):
    return image_id(len(container["entries"]))
