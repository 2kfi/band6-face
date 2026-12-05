"""From-scratch authoring: spec -> .hwt with no base face. Run from python/."""

import io
import os
import sys
import unittest
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from faceforge import author, face  # noqa: E402
from faceforge.protobuf import parse, get_all, get_field, num  # noqa: E402


def solid(width, height, colour=(255, 255, 255, 255)):
    return {"width": width, "height": height, "pixels": bytes(colour) * (width * height)}


def spec(**overrides):
    value = {
        "title": "Test",
        "theme": "TEST",
        "thumbnail": solid(126, 238),
        "images": [solid(4, 2), solid(2, 2)],
        "groups": [
            {"id": 0, "f3": 0, "f4": "", "slots": [
                {"form": 1, "image": 0, "x": 0, "y": 0},
            ]},
            {"id": 1, "f3": 0, "f4": "", "slots": [
                {"form": 2, "field": 59, "glyphs": [1, 1, 1], "x": 10, "y": 10},
            ]},
        ],
        "description": {"author": "tests", "version": "1.0"},
    }
    value.update(overrides)
    return value


class AuthorTests(unittest.TestCase):
    def test_build_from_spec_roundtrips(self):
        data = author.build(spec())
        result = face.roundtrip(data)
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["container"])
        self.assertTrue(result["protobuf"])
        self.assertEqual(result["images"]["ok"], result["images"]["total"])

        # Independent readers: stdlib ZIP and XML, not faceforge.
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            self.assertIn("com.huawei.watchface", names)
            root = ET.fromstring(archive.read("description.xml"))
        self.assertEqual(root.findtext("title"), "Test")
        self.assertEqual(root.findtext("screen"), "HWHD07")

        info = face.inspect(data)
        self.assertEqual(info["scene"]["title"], "Test")
        self.assertEqual(info["scene"]["slotCount"], 2)
        self.assertEqual(info["scene"]["time"][0]["field"], 59)
        self.assertEqual(info["imageCount"], 2)

    def test_slot_indices_are_sequential(self):
        built = spec(groups=[
            {"id": 1, "slots": [
                {"form": 2, "field": 59, "glyphs": [1, 1, 1], "x": 0, "y": 0},
                {"form": 2, "field": 60, "glyphs": [1] * 10, "x": 0, "y": 40},
                {"form": 2, "field": 61, "glyphs": [1] * 6, "x": 0, "y": 80},
            ]},
        ])
        container = face.open_face(author.build(built))["container"]
        group = parse(container["sceneRaw"])[0]
        slots = get_all(parse(group.value), 5)
        self.assertEqual([num(get_field(parse(s.value), 1).value) for s in slots], [0, 1, 2])

    def test_field_domain_is_enforced(self):
        bad = spec(groups=[
            {"id": 1, "slots": [
                {"form": 2, "field": 59, "glyphs": [1, 1], "x": 0, "y": 0},
            ]},
        ])
        with self.assertRaises(author.AuthorError):
            author.build(bad)

    def test_thumbnail_size_is_enforced(self):
        with self.assertRaises(author.AuthorError):
            author.build(spec(thumbnail=solid(8, 8)))

    def test_unknown_image_reference_is_rejected(self):
        with self.assertRaises(author.AuthorError):
            author.build(spec(groups=[{"id": 0, "slots": [
                {"form": 1, "image": 99, "x": 0, "y": 0},
            ]}]))

    def test_every_supported_form_builds_and_colours_are_rgba(self):
        built = spec(images=[solid(4, 2), solid(2, 2), solid(10, 40)], groups=[
            {"id": 0, "slots": [{"form": 1, "image": 0, "x": 0, "y": 0}]},
            {"id": 1, "slots": [{"form": 2, "field": 59, "glyphs": [1, 1, 1], "x": 0, "y": 0}]},
            {"id": 2, "slots": [
                {"form": 0, "field": 134, "selector": 0, "box": [0, 0, 50, 20],
                 "color": [1, 2, 3, 4]},
                {"form": 3, "digits": [1], "x": 0, "y": 40, "selector": 2},
                {"form": 10, "field": 134, "selector": 5, "box": [0, 0, 50, 20],
                 "color": [255, 255, 255, 255], "f4": 1, "f6": 9, "f7": 255},
            ]},
            {"id": 9, "slots": [
                {"form": 5, "image": 2, "box": [0, 0, 20, 100],
                 "pivot": [10, 80], "sweep": 360},
                {"form": 7, "image": 2, "box": [0, 0, 20, 100], "pivot": [10, 80],
                 "f4": 24, "f5": 4, "f6": 0, "f8": 161},
            ]},
        ])
        data = author.build(built)
        self.assertTrue(face.roundtrip(data)["ok"])

        container = face.open_face(data)["container"]
        groups = get_all(parse(container["sceneRaw"]), 1)
        forms = {}
        for group in groups:
            for slot in get_all(parse(group.value), 5):
                body = parse(slot.value)
                forms[num(get_field(body, 2).value)] = body
        payload = parse(get_field(forms[0], 3).value)   # form-0 payload
        colour = parse(get_field(payload, 2).value)     # f2 = colour
        self.assertEqual([n.field for n in colour], [1, 2, 3, 4])
        self.assertEqual(num(colour[0].value), 1)
        self.assertEqual(num(colour[3].value), 4)
        self.assertIsNotNone(get_field(forms[3], 6))    # number payload
        self.assertIsNotNone(get_field(forms[5], 8))    # hand payload
        self.assertIsNotNone(get_field(forms[7], 10))   # wide hand payload
        self.assertIsNotNone(get_field(forms[10], 11))  # wide textbox payload

    def test_widget_container_emits_and_parses(self):
        built = spec(groups=[
            {"id": 3, "widgets": [{
                "index": 0, "type": 17, "box": [0, 0, 40, 40],
                "children": [
                    {"form": 1, "image": 0, "x": 0, "y": 0},
                    {"form": 2, "field": 59, "glyphs": [1, 1, 1], "x": 0, "y": 0},
                ],
            }]},
        ])
        container = face.open_face(author.build(built))["container"]
        group = parse(parse(container["sceneRaw"])[0].value)
        widget = get_field(group, 8)
        self.assertIsNotNone(widget)
        body = parse(widget.value)
        self.assertEqual(num(get_field(body, 8).value), 17)
        self.assertEqual(len(get_all(body, 6)), 2)


if __name__ == "__main__":
    unittest.main()
