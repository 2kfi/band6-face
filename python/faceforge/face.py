"""High-level face operations used by the CLI and the web server."""

import json
import os
import re

from . import archive as zipmod
from . import container as container_mod
from . import image as image_mod
from . import png as png_mod
from . import hashcode as hash_mod
from .protobuf import parse as parse_pb, serialize as serialize_pb
from .scene import summary, repoint_background, move_time, set_title
from .render import render, FakeTime, PANEL

WATCHFACE = "com.huawei.watchface"
DESCRIPTION = "description.xml"
MEMBER_ORDER = [WATCHFACE, DESCRIPTION, "preview/cover.jpg", "preview/icon_small.jpg"]


class FaceError(Exception):
    pass


def open_face(buf):
    members = zipmod.read(buf)
    watchface = zipmod.member(members, WATCHFACE)
    if not watchface:
        raise FaceError(f"{WATCHFACE} member missing")
    container = container_mod.parse(watchface["data"])
    return {"members": members, "watchface": watchface, "container": container}


def inspect(buf):
    opened = open_face(buf)
    members, watchface, container = opened["members"], opened["watchface"], opened["container"]
    scene = summary(container["sceneRaw"])
    images = []
    for i, entry in enumerate(container["entries"]):
        images.append({
            "index": i,
            "id": container_mod.image_id(i),
            "addressable": not entry["thumbnail"] and entry["size"] > 0,
            "thumbnail": entry["thumbnail"],
            "offset": entry["offset"],
            "size": entry["size"],
            **_image_header(container, i),
        })
    return {
        "bytes": len(buf),
        "watchfaceBytes": len(watchface["data"]),
        "members": [{"name": m["name"], "size": len(m["data"]), "method": m["method"]} for m in members],
        "header": {
            "magic": container["magic"],
            "sceneLength": len(container["sceneRaw"]),
            "indexLength": len(container["entries"]) * 8,
            "blobLength": len(container["blob"]),
            "pad": container["pad"],
        },
        "imageCount": sum(1 for i in images if i["addressable"]),
        "images": images,
        "scene": scene,
        "description": _description_info(members),
        "hashCode": hash_mod.status(members),
    }


def _image_header(container, index):
    entry = container["entries"][index]
    if entry["size"] < 8:
        return {}
    try:
        image = image_mod.decode(container_mod.entry_bytes(container, index))
        return {"width": image["width"], "height": image["height"],
                "magic": f"0x{image['magic']:x}", "minRun": image["minRun"]}
    except image_mod.ImageError:
        return {}


def _description_info(members):
    member = zipmod.member(members, DESCRIPTION)
    if not member:
        return None
    xml = member["data"].decode("utf-8", "replace")

    def pick(tag):
        match = re.search(rf"<{tag}>([\s\S]*?)</{tag}>", xml)
        return match.group(1).strip() if match else None

    return {
        "title": pick("title"), "titleCn": pick("title-cn"), "author": pick("author"),
        "designer": pick("designer"), "screen": pick("screen"), "version": pick("version"),
        "bytes": len(member["data"]),
    }


def roundtrip(buf):
    opened = open_face(buf)
    members, watchface, container = opened["members"], opened["watchface"], opened["container"]
    checks = {}
    checks["container"] = container_mod.serialize(container) == watchface["data"]
    nodes = parse_pb(container["sceneRaw"])
    checks["protobuf"] = serialize_pb(nodes) == container["sceneRaw"]
    ok_images = 0
    total_images = 0
    failures = []
    for i, entry in enumerate(container["entries"]):
        if entry["size"] == 0:
            continue
        total_images += 1
        try:
            data = container_mod.entry_bytes(container, i)
            if image_mod.encode(image_mod.decode(data)) == data:
                ok_images += 1
            else:
                failures.append({"index": i, "reason": "re-encode mismatch"})
        except Exception as err:  # noqa: BLE001 - report every undecodable entry
            failures.append({"index": i, "reason": str(err)})
    checks["images"] = {"ok": ok_images, "total": total_images, "failures": failures}
    checks["zip"] = zipmod.write(members) == buf
    checks["ok"] = checks["container"] and checks["protobuf"] and ok_images == total_images
    return checks


def render_face(buf, time=None, scale=1, annotate=True):
    container = open_face(buf)["container"]
    rendered = render(container, time=time or FakeTime(), scale=scale, annotate=annotate)
    return {**rendered, "png": png_mod.encode(rendered["width"], rendered["height"],
                                               rendered["pixels"])}


def extract(buf, out_dir):
    opened = open_face(buf)
    members, container = opened["members"], opened["container"]
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for member in members:
        if member["name"].endswith("/"):
            os.makedirs(_safe_join(out_dir, member["name"]), exist_ok=True)
            continue
        target = _safe_join(out_dir, member["name"])
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(member["data"])
        written.append(member["name"])
    manifest = []
    for i, entry in enumerate(container["entries"]):
        if entry["size"] == 0:
            continue
        image = container_mod.decode_entry(container, i)
        image_id_value = container_mod.image_id(i)
        file_name = f"images/img_{image_id_value}.png"
        os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)
        with open(os.path.join(out_dir, file_name), "wb") as handle:
            handle.write(png_mod.encode(image["width"], image["height"], image["pixels"]))
        manifest.append({
            "index": i, "id": image_id_value, "addressable": not entry["thumbnail"],
            "file": file_name, "width": image["width"], "height": image["height"],
            "magic": f"0x{image['magic']:x}", "minRun": image["minRun"],
            "offset": entry["offset"], "size": entry["size"],
        })
        written.append(file_name)
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
    written.append("manifest.json")
    return written


def unpack(buf, out_dir):
    members = open_face(buf)["members"]
    os.makedirs(out_dir, exist_ok=True)
    for member in members:
        if member["name"].endswith("/"):
            os.makedirs(_safe_join(out_dir, member["name"]), exist_ok=True)
            continue
        target = _safe_join(out_dir, member["name"])
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(member["data"])
    return [m["name"] for m in members]


def pack_from_dir(directory):
    names = _list_files(directory)
    ordered = [n for n in MEMBER_ORDER if n in names] + sorted(n for n in names if n not in MEMBER_ORDER)
    if WATCHFACE not in ordered:
        raise FaceError(f"{WATCHFACE} not found in {directory}")
    members = []
    for name in ordered:
        with open(os.path.join(directory, name), "rb") as handle:
            members.append({"name": name, "data": handle.read(), "method": 8})
    _refresh_hash_code(members)
    return zipmod.write(members)


def _refresh_hash_code(members):
    member = zipmod.member(members, hash_mod.HASH_MEMBER)
    if not member:
        return
    digests = hash_mod.parse(member["data"].decode("latin-1"))
    if not digests:
        return
    member["data"] = hash_mod.recompute(members, digests[3]).encode("latin-1")
    member.pop("compressed", None)


def _list_files(root, prefix=""):
    out = []
    for entry in os.scandir(os.path.join(root, prefix) if prefix else root):
        rel = f"{prefix}/{entry.name}" if prefix else entry.name
        if entry.is_dir():
            out.extend(_list_files(root, rel))
        else:
            out.append(rel)
    return out


def _safe_join(root, name):
    target = os.path.realpath(os.path.join(root, name))
    if not target.startswith(os.path.realpath(root) + os.sep):
        raise FaceError(f"unsafe member path {name}")
    return target


def build(buf, background=None, time_y=None, title=None):
    opened = open_face(buf)
    members, container = opened["members"], opened["container"]
    if background is not None:
        if len(background) != PANEL["w"] * PANEL["h"] * 4:
            raise FaceError(f"background must be {PANEL['w']}x{PANEL['h']} RGBA "
                            f"({PANEL['w'] * PANEL['h'] * 4} bytes)")
        encoded = image_mod.encode_pixels(image_mod.MAGIC_NORMAL, PANEL["w"], PANEL["h"],
                                          background, image_mod.DEFAULT_MIN_RUN)
        index = container_mod.append_image(container, encoded)
        result = repoint_background(container["sceneRaw"], container_mod.image_id(index))
        if result["changed"] == 0:
            raise FaceError("could not find a background image reference to repoint")
        container["sceneRaw"] = result["sceneRaw"]
    if time_y is not None:
        container["sceneRaw"] = move_time(container["sceneRaw"], time_y)["sceneRaw"]
    if title:
        container["sceneRaw"] = set_title(container["sceneRaw"], title)["sceneRaw"]

    out_members = []
    for member in members:
        if member["name"] == WATCHFACE:
            out_members.append({"name": member["name"],
                                "data": container_mod.serialize(container), "method": 8})
        elif member["name"] == DESCRIPTION and title:
            xml = member["data"].decode("utf-8", "replace")
            xml = re.sub(r"<title>[\s\S]*?</title>", f"<title>{_escape_xml(title)}</title>", xml)
            out_members.append({"name": member["name"], "data": xml.encode("utf-8"), "method": 8})
        else:
            out_members.append({"name": member["name"], "data": member["data"],
                                "compressed": member.get("compressed"),
                                "method": member["method"]})
    _refresh_hash_code(out_members)
    return zipmod.write(out_members)


def _escape_xml(text):
    return text.translate(str.maketrans({"<": "&lt;", ">": "&gt;", "&": "&amp;",
                                          "'": "&apos;", '"': "&quot;"}))


def survey(directory):
    rows = []
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".hwt"):
            continue
        with open(os.path.join(directory, name), "rb") as handle:
            buf = handle.read()
        row = {"name": name, "bytes": len(buf)}
        try:
            result = roundtrip(buf)
            row.update({
                "container": result["container"], "protobuf": result["protobuf"],
                "images": f"{result['images']['ok']}/{result['images']['total']}",
                "zip": result["zip"], "ok": result["ok"],
                "title": summary(open_face(buf)["container"]["sceneRaw"])["title"],
            })
        except Exception as err:  # noqa: BLE001 - one bad face must not stop a survey
            row["error"] = str(err)
            row["ok"] = False
        rows.append(row)
    return rows
