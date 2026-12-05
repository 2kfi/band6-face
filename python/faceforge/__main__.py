"""Command line entry point: ``python3 -m faceforge ...`` from ``python/``."""

import argparse
import json
import os
import sys

from . import author
from . import face
from . import scene
from . import png
from .protobuf import parse as parse_pb
from .render import FakeTime
from .web import start_server


def _read(path):
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError as err:
        raise SystemExit(f"faceforge: cannot read {path}: {err}")


def _print_tree(nodes, depth=0):
    for node in nodes:
        indent = "  " * depth
        if node["kind"] == "varint":
            print(f"{indent}{node['field']}: {node['value']}")
        elif node["kind"] == "string":
            print(f"{indent}{node['field']}: {json.dumps(node['text'])}")
        elif node["kind"] == "bytes":
            print(f"{indent}{node['field']}: <{node['length']} bytes>")
        elif node["kind"] == "truncated":
            print(f"{indent}...")
        else:
            print(f"{indent}{node['field']}: {{{' ...' if node.get('truncated') else ''}")
            _print_tree(node.get("children") or [], depth + 1)
            print(f"{indent}}}")


def _load_background(path):
    buf = _read(path)
    if path.lower().endswith(".png"):
        image = png.decode(buf)
        if image["width"] != 194 or image["height"] != 368:
            raise SystemExit(f"faceforge: background PNG is {image['width']}x{image['height']}; "
                             "the panel is 194x368")
        return image["pixels"]
    return buf


def main(argv=None):
    parser = argparse.ArgumentParser(prog="faceforge", description=(
        "HUAWEI Band 6 .hwt workbench (Python). Commands: inspect, scene, extract, "
        "render, roundtrip, survey, unpack, repack, build, serve."))
    sub = parser.add_subparsers(dest="command")

    for name, help_text in [("inspect", "header, members, images, scene summary"),
                            ("roundtrip", "byte-identity checks"),
                            ("scene", "protobuf scene-graph tree")]:
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("file")
        cmd.add_argument("--json", action="store_true")
        if name == "scene":
            cmd.add_argument("--depth", type=int, default=6)

    cmd = sub.add_parser("extract", help="members + every image as PNG + manifest")
    cmd.add_argument("file")
    cmd.add_argument("dir")

    cmd = sub.add_parser("render", help="render a preview PNG (emulator, not device)")
    cmd.add_argument("file")
    cmd.add_argument("--out")
    cmd.add_argument("--scale", type=int, default=1)
    cmd.add_argument("--time")
    cmd.add_argument("--no-annotate", action="store_true")

    cmd = sub.add_parser("survey", help="roundtrip every .hwt in a corpus")
    cmd.add_argument("dir")
    cmd.add_argument("--json", action="store_true")

    cmd = sub.add_parser("unpack", help="write ZIP members")
    cmd.add_argument("file")
    cmd.add_argument("dir")

    cmd = sub.add_parser("repack", help="rebuild from unpacked members")
    cmd.add_argument("dir")
    cmd.add_argument("out")

    cmd = sub.add_parser("build", help="rebuild with a new background/clock/title")
    cmd.add_argument("file")
    cmd.add_argument("-o", "--out", required=True)
    cmd.add_argument("--background")
    cmd.add_argument("--time-y", type=int)
    cmd.add_argument("--title")

    cmd = sub.add_parser("author", help="build a .hwt from a JSON spec and PNG assets, no base face")
    cmd.add_argument("spec")
    cmd.add_argument("-o", "--out", required=True)

    cmd = sub.add_parser("serve", help="web workbench")
    cmd.add_argument("--host", default="127.0.0.1")
    cmd.add_argument("--port", type=int, default=8770)

    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    try:
        if args.command == "inspect":
            info = face.inspect(_read(args.file))
            if args.json:
                print(json.dumps(info, indent=2))
            else:
                print(f"{info['description']['title'] if info['description'] else '(untitled)'}"
                      f"  -  {info['bytes']} bytes")
                print("members: " + ", ".join(f"{m['name']} ({m['size']})" for m in info["members"]))
                h = info["header"]
                print(f"header: magic={h['magic']} scene={h['sceneLength']} "
                      f"index={h['indexLength']} blob={h['blobLength']} pad={h['pad']}")
                print(f"images: {info['imageCount']} addressable (+ thumbnail)")
                s = info["scene"]
                print(f"scene: title={json.dumps(s['title'])} theme={json.dumps(s['theme'])} "
                      f"slots={s['slotCount']} widgets={s['widgetCount']}")
                for group in s["groups"]:
                    image = f", image {group['image']}" if group["image"] else ""
                    print(f"  group {group['id']}: {group['slots']} slots, "
                          f"{group['widgets']} widgets{image}")
                if s["time"]:
                    print("  clock: " + " ".join(
                        f"field {slot['field']}@{slot['position']['x']},{slot['position']['y']}"
                        for slot in s["time"]))
                if info["hashCode"]["present"]:
                    valid = info["hashCode"].get("valid")
                    state = "unreadable" if not valid else ("valid" if all(info["hashCode"]["match"])
                                                            else "STALE")
                    print(f"hashCode: {state}")
        elif args.command == "scene":
            container = face.open_face(_read(args.file))["container"]
            tree = scene.to_tree(parse_pb(container["sceneRaw"]), depth=args.depth)
            if args.json:
                print(json.dumps(tree, indent=2))
            else:
                _print_tree(tree)
        elif args.command == "extract":
            files = face.extract(_read(args.file), args.dir)
            print(f"wrote {len(files)} files")
        elif args.command == "render":
            result = face.render_face(_read(args.file),
                                      time=FakeTime.parse(args.time) if args.time else None,
                                      scale=args.scale, annotate=not args.no_annotate)
            out = args.out or f"{os.path.basename(args.file).removesuffix('.hwt')}-{args.scale}x.png"
            with open(out, "wb") as handle:
                handle.write(result["png"])
            print(f"wrote {out} ({result['width']}x{result['height']})")
        elif args.command == "roundtrip":
            result = face.roundtrip(_read(args.file))
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(f"container   {'OK' if result['container'] else 'FAIL'}")
                print(f"protobuf    {'OK' if result['protobuf'] else 'FAIL'}")
                print(f"images      {result['images']['ok']}/{result['images']['total']} byte-identical")
                print(f"zip         {'OK (whole file)' if result['zip'] else 'differs (packer/zlib family, payload still exact)'}")
                for failure in result["images"]["failures"]:
                    print(f"  image {failure['index']}: {failure['reason']}")
            return 0 if result["ok"] else 1
        elif args.command == "survey":
            rows = face.survey(args.dir)
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                print(f"{'face':52} {'container':10} {'protobuf':9} {'images':12} zip")
                for row in rows:
                    print(f"{row['name']:52} "
                          f"{'ERROR' if row.get('error') else ('exact' if row['container'] else 'DIFF'):10} "
                          f"{'-' if row.get('error') else ('exact' if row['protobuf'] else 'DIFF'):9} "
                          f"{row.get('images', '-'):12} "
                          f"{'-' if row.get('error') else ('exact' if row['zip'] else 'differs')}")
                exact = sum(1 for row in rows if row["ok"])
                print(f"\n{exact}/{len(rows)} faces: container + protobuf + every image byte-identical")
        elif args.command == "unpack":
            print(f"unpacked {len(face.unpack(_read(args.file), args.dir))} members")
        elif args.command == "repack":
            with open(args.out, "wb") as handle:
                handle.write(face.pack_from_dir(args.dir))
            print(f"wrote {args.out}")
        elif args.command == "build":
            options = {}
            if args.background:
                options["background"] = _load_background(args.background)
            if args.time_y is not None:
                options["time_y"] = args.time_y
            if args.title:
                options["title"] = args.title
            with open(args.out, "wb") as handle:
                handle.write(face.build(_read(args.file), **options))
            print(f"wrote {args.out}")
        elif args.command == "author":
            with open(args.spec, "r", encoding="utf-8") as handle:
                spec = json.load(handle)
            base_dir = os.path.dirname(os.path.abspath(args.spec))
            data = author.build(spec, base_dir=base_dir)
            with open(args.out, "wb") as handle:
                handle.write(data)
            print(f"wrote {args.out} ({len(data)} bytes)")
        elif args.command == "serve":
            start_server(host=args.host, port=args.port)
        return 0
    except Exception as err:  # noqa: BLE001 - CLI reports, never tracebacks at the user
        print(f"faceforge: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
