"""Zero-dependency web workbench server (Python port + editor)."""

import base64
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import document, face, png, template
from .protobuf import parse as parse_pb
from .scene import to_tree
from .container import decode_entry, image_id
from .render import render, FakeTime

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
FIXTURES = os.path.normpath(os.path.join(HERE, "..", "..", "app", "test", "fixtures"))
MAX_BODY = 48 * 1024 * 1024


def analyze(buf, name):
    opened = face.open_face(buf)
    info = face.inspect(buf)
    roundtrip = face.roundtrip(buf)
    preview = face.render_face(buf, scale=1)
    preview3x = face.render_face(buf, scale=3)
    images = []
    for i, entry in enumerate(opened["container"]["entries"]):
        if entry["size"] == 0:
            continue
        try:
            image = decode_entry(opened["container"], i)
        except Exception:  # noqa: BLE001 - undecodable entry is already in roundtrip
            continue
        images.append({
            "index": i,
            "id": image_id(i),
            "addressable": not entry["thumbnail"],
            "width": image["width"],
            "height": image["height"],
            "png": base64.b64encode(png.encode(image["width"], image["height"],
                                               image["pixels"])).decode("ascii"),
        })
    return {
        "name": name,
        "inspect": info,
        "roundtrip": roundtrip,
        "scene": to_tree(parse_pb(opened["container"]["sceneRaw"]), depth=5, max_nodes=2500),
        "preview": base64.b64encode(preview["png"]).decode("ascii"),
        "preview3x": base64.b64encode(preview3x["png"]).decode("ascii"),
        "images": images,
    }


def _b64(data):
    return base64.b64encode(data).decode("ascii")


def build_view(doc, data=None, name="", full=True, time=None):
    """One response shape shared by new/open/save: bytes + render + metadata."""
    if data is None:
        data = document.build(doc)
    container = face.open_face(data)["container"]
    rendered = render(container, time=FakeTime.parse(time) if time else None,
                      scale=1, annotate=False)
    view = {
        "name": name,
        "document": doc,
        "data": _b64(data),
        "preview": _b64(png.encode(rendered["width"], rendered["height"],
                                   rendered["pixels"])),
        "elements": document.elements(doc),
        "images": [{key: image[key] for key in ("id", "width", "height", "png", "label")
                    if key in image} for image in doc.get("images", [])],
        "inspect": face.inspect(data),
    }
    if full:
        view["roundtrip"] = face.roundtrip(data)
        view["scene"] = to_tree(parse_pb(container["sceneRaw"]), depth=5, max_nodes=3000)
    return view


def sample_names():
    try:
        return sorted(n for n in os.listdir(FIXTURES) if n.endswith(".hwt"))
    except OSError:
        return []


def build(payload):
    base = base64.b64decode(payload.get("data") or "")
    if not base:
        raise ValueError("empty base")
    options = {}
    if payload.get("background"):
        options["background"] = png.decode(base64.b64decode(payload["background"]))["pixels"]
    if payload.get("timeY") is not None:
        options["time_y"] = int(payload["timeY"])
    if payload.get("title"):
        options["title"] = str(payload["title"])[:80]
    out = face.build(base, **options)
    return {"data": base64.b64encode(out).decode("ascii"), "inspect": face.inspect(out)}


class Handler(BaseHTTPRequestHandler):
    server_version = "faceforge-python"

    def log_message(self, fmt, *args):  # keep the console quiet like the Node app
        pass

    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("content-type", content_type)
        self.send_header("content-length", str(len(body)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value, status=200):
        self._send(status, "application/json; charset=utf-8", json.dumps(value).encode("utf-8"))

    def do_GET(self):
        try:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                with open(os.path.join(WEB, "index.html"), "rb") as handle:
                    return self._send(200, "text/html; charset=utf-8", handle.read())
            if path == "/favicon.ico":
                return self._send(204, "image/x-icon", b"")
            if path == "/api/samples":
                return self._json({"samples": sample_names()})
            if path.startswith("/api/samples/"):
                from urllib.parse import unquote
                name = unquote(path[len("/api/samples/"):])
                if name not in sample_names():
                    return self._json({"error": "unknown sample"}, 404)
                with open(os.path.join(FIXTURES, name), "rb") as handle:
                    return self._send(200, "application/octet-stream", handle.read())
            return self._json({"error": "not found"}, 404)
        except Exception as err:  # noqa: BLE001 - report as JSON
            return self._json({"error": str(err)}, 400)

    def do_POST(self):
        try:
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("content-length") or 0)
            if length > MAX_BODY:
                return self._json({"error": "upload too large"}, 413)
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if path == "/api/analyze":
                buf = base64.b64decode(body.get("data") or "")
                if not buf:
                    return self._json({"error": "empty file"}, 400)
                return self._json(analyze(buf, body.get("name") or "upload.hwt"))
            if path == "/api/new":
                doc = template.starter(str(body.get("title") or "New face")[:80],
                                       str(body.get("theme") or "NEWFACE")[:24])
                return self._json(build_view(doc, name="new-face.hwt", full=True,
                                             time=body.get("time")))
            if path == "/api/open":
                buf = base64.b64decode(body.get("data") or "")
                if not buf:
                    return self._json({"error": "empty file"}, 400)
                doc = document.to_document(buf)
                return self._json(build_view(doc, data=buf,
                                             name=body.get("name") or "upload.hwt",
                                             full=True, time=body.get("time")))
            if path == "/api/save":
                doc = body.get("document")
                if not isinstance(doc, dict):
                    return self._json({"error": "document missing"}, 400)
                name = body.get("name") or "edited.hwt"
                return self._json(build_view(doc, name=name,
                                             full=body.get("full", True),
                                             time=body.get("time")))
            if path == "/api/build":
                return self._json(build(body))
            return self._json({"error": "not found"}, 404)
        except Exception as err:  # noqa: BLE001 - report as JSON
            return self._json({"error": str(err)}, 400)


def start_server(host="127.0.0.1", port=8770):
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"faceforge web workbench: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
