"""The editable document: open -> edit -> build -> verify. Run from python/."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from faceforge import document, face, template  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.normpath(os.path.join(HERE, "..", "..", "app", "test", "fixtures"))
CORPUS = os.path.normpath(os.path.join(HERE, "..", "..", "watchfaces"))
FACES = sorted(n for n in os.listdir(FIXTURES) if n.endswith(".hwt"))


def read(path):
    with open(path, "rb") as handle:
        return handle.read()


def opaque_raws(doc):
    widgets = [w["raw"] for g in doc["groups"] for w in g.get("widgets", [])]
    extras = [e["body"] for g in doc["groups"] for e in g.get("extras", [])]
    return widgets, extras


class DocumentTests(unittest.TestCase):
    def test_starter_builds_and_reopens(self):
        doc = template.starter("Starter", "STARTER")
        data = document.build(doc)
        self.assertTrue(face.roundtrip(data)["ok"])
        reopened = document.to_document(data)
        self.assertEqual(reopened["title"], "Starter")
        self.assertEqual(reopened["theme"], "STARTER")
        self.assertEqual(len(reopened["images"]), len(doc["images"]))
        self.assertEqual(len(document.elements(reopened)), 7)

    def test_every_fixture_survives_open_edit_build(self):
        for name in FACES:
            original = read(os.path.join(FIXTURES, name))
            doc = document.to_document(original)
            out = document.build(doc)
            self.assertTrue(face.roundtrip(out)["ok"], name)
            reopened = document.to_document(out)
            self.assertEqual(reopened["title"], doc["title"], name)
            self.assertEqual(reopened["theme"], doc["theme"], name)
            self.assertEqual(len(reopened["groups"]), len(doc["groups"]), name)
            self.assertEqual(len(reopened["images"]), len(doc["images"]), name)
            self.assertEqual(
                [(g["id"], len(g["slots"])) for g in reopened["groups"]],
                [(g["id"], len(g["slots"])) for g in doc["groups"]], name)

    def test_corpus_widgets_and_descriptors_are_preserved_raw(self):
        if not os.path.isdir(CORPUS):
            self.skipTest("watchfaces corpus not present")
        name = "appeladlen_2.1.2-115170-dec4be3997.hwt"
        original = read(os.path.join(CORPUS, name))
        doc = document.to_document(original)
        widgets, extras = opaque_raws(doc)
        self.assertTrue(widgets)
        self.assertTrue(extras)
        reopened = document.to_document(document.build(doc))
        self.assertEqual(opaque_raws(reopened), (widgets, extras))

    def test_geometry_edit_moves_element(self):
        doc = document.to_document(read(os.path.join(FIXTURES, "blackred.hwt")))
        slot = next(s for g in doc["groups"] for s in g["slots"] if s["form"] == 0)
        slot["box"][0] += 17
        reopened = document.to_document(document.build(doc))
        moved = next(s for g in reopened["groups"] for s in g["slots"]
                     if s.get("field") == slot.get("field") and s["form"] == 0)
        self.assertEqual(moved["box"][0], slot["box"][0])
        self.assertEqual(moved["color"], slot["color"])

    def test_colour_edit_roundtrips(self):
        doc = document.to_document(read(os.path.join(FIXTURES, "blackred.hwt")))
        slot = next(s for g in doc["groups"] for s in g["slots"] if s["form"] == 0)
        slot["color"] = [12, 34, 56, 200]
        reopened = document.to_document(document.build(doc))
        colors = [s["color"] for g in reopened["groups"] for s in g["slots"]
                  if s["form"] == 0 and s.get("field") == slot.get("field")]
        self.assertIn([12, 34, 56, 200], colors)

    def test_add_and_delete_slot_rebuilds(self):
        doc = template.starter()
        before = len(document.elements(doc))
        group = doc["groups"][0]
        group["slots"].append({"key": "extra", "form": 1,
                               "image": doc["images"][1]["id"], "x": 4, "y": 4})
        self.assertEqual(len(document.elements(doc)), before + 1)
        self.assertTrue(face.roundtrip(document.build(doc))["ok"])
        group["slots"].pop()
        self.assertEqual(len(document.elements(doc)), before)
        self.assertTrue(face.roundtrip(document.build(doc))["ok"])

    def test_swapping_image_content_keeps_references(self):
        doc = template.starter()
        reference = doc["images"][0]["id"]
        doc["images"][0] = {**doc["images"][0], "width": 2, "height": 2,
                            "png": doc["images"][1]["png"]}
        data = document.build(doc)
        self.assertTrue(face.roundtrip(data)["ok"])
        reopened = document.to_document(data)
        self.assertEqual(reopened["images"][0]["id"], reference)


if __name__ == "__main__":
    unittest.main()
