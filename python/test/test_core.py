"""Round-trip gates for the Python port. Run: cd python && python3 -m unittest discover -s test"""

import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from faceforge import archive, container, face, image, png  # noqa: E402
from faceforge.protobuf import parse, serialize, write_varint, read_varint  # noqa: E402
from faceforge.scene import summary  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.normpath(os.path.join(HERE, "..", "..", "app", "test", "fixtures"))
CORPUS = os.path.normpath(os.path.join(HERE, "..", "..", "watchfaces"))
SAMPLE = os.path.join(FIXTURES, "beloved-IA19E-FULL.hwt")
FACES = sorted(n for n in os.listdir(FIXTURES) if n.endswith(".hwt"))


def read(path):
    with open(path, "rb") as handle:
        return handle.read()


def watchface(buf):
    return archive.member(archive.read(buf), "com.huawei.watchface")["data"]


class WireTests(unittest.TestCase):
    def test_varint_roundtrips_64_bit_values(self):
        for value in [0, 1, 127, 128, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF - 89]:
            encoded = write_varint(value)
            decoded, end = read_varint(encoded, 0)
            self.assertEqual(decoded, value)
            self.assertEqual(end, len(encoded))

    def test_scene_reemit_is_byte_exact(self):
        for name in FACES:
            raw = container.parse(watchface(read(os.path.join(FIXTURES, name))))["sceneRaw"]
            self.assertEqual(serialize(parse(raw)), raw, name)

    def test_container_reemit_is_byte_exact(self):
        for name in FACES:
            raw = watchface(read(os.path.join(FIXTURES, name)))
            self.assertEqual(container.serialize(container.parse(raw)), raw, name)

    def test_every_image_reencodes_byte_identically(self):
        for name in FACES:
            parsed = container.parse(watchface(read(os.path.join(FIXTURES, name))))
            for i, entry in enumerate(parsed["entries"]):
                if entry["size"] == 0:
                    continue
                data = container.entry_bytes(parsed, i)
                self.assertEqual(image.encode(image.decode(data)), data, f"{name} image {i}")

    def test_rle_escapes_lone_escape_pixel(self):
        escape_pixel = bytes([0x45, 0x67, 0x89, 0x23])
        pixels = escape_pixel + bytes([0x10, 0x20, 0x30, 0xFF]) * 3
        encoded = image.encode_pixels(image.MAGIC_NORMAL, 4, 1, pixels, 2)
        self.assertEqual(int.from_bytes(encoded[:4], "little"), image.MAGIC_NORMAL)
        self.assertEqual(encoded[8:12], image.ESCAPE_MARKER)
        self.assertEqual(image.decode(encoded)["pixels"], pixels)
        self.assertEqual(image.encode(image.decode(encoded)), encoded)

    def test_zip_roundtrip_preserves_data_and_order(self):
        members = archive.read(read(os.path.join(FIXTURES, FACES[0])))
        rewritten = archive.read(archive.write(members))
        self.assertEqual([m["name"] for m in rewritten], [m["name"] for m in members])
        for before, after in zip(members, rewritten):
            self.assertEqual(before["data"], after["data"])

    def test_png_roundtrips_rgba(self):
        width, height = 7, 5
        pixels = bytearray((i * 37) & 0xFF for i in range(width * height * 4))
        decoded = png.decode(png.encode(width, height, pixels))
        self.assertEqual((decoded["width"], decoded["height"]), (width, height))
        self.assertEqual(decoded["pixels"], pixels)

    def test_corpus_payload_is_byte_exact(self):
        if not os.path.isdir(CORPUS):
            self.skipTest("watchfaces corpus not present")
        names = sorted(n for n in os.listdir(CORPUS) if n.endswith(".hwt"))
        self.assertEqual(len(names), 25)
        for name in names:
            parsed = container.parse(watchface(read(os.path.join(CORPUS, name))))
            self.assertEqual(container.serialize(parsed),
                             watchface(read(os.path.join(CORPUS, name))), name)
            self.assertEqual(serialize(parse(parsed["sceneRaw"])), parsed["sceneRaw"], name)
            for i, entry in enumerate(parsed["entries"]):
                if entry["size"] == 0:
                    continue
                data = container.entry_bytes(parsed, i)
                self.assertEqual(image.encode(image.decode(data)), data, f"{name} image {i}")


class FaceTests(unittest.TestCase):
    def test_inspect_reports_structure(self):
        info = face.inspect(read(SAMPLE))
        self.assertEqual(info["header"]["magic"], 2)
        self.assertEqual(info["scene"]["title"], "Info Active")
        self.assertGreaterEqual(info["imageCount"], 90)
        h = info["header"]
        self.assertEqual(h["sceneLength"] + h["indexLength"] + h["blobLength"] + 16,
                         info["watchfaceBytes"])

    def test_roundtrip_is_payload_exact_for_every_fixture(self):
        for name in FACES:
            result = face.roundtrip(read(os.path.join(FIXTURES, name)))
            self.assertTrue(result["container"], name)
            self.assertTrue(result["protobuf"], name)
            self.assertEqual(result["images"]["ok"], result["images"]["total"], name)
            self.assertTrue(result["ok"], name)

    def test_render_dimensions(self):
        one = face.render_face(read(SAMPLE), scale=1)
        self.assertEqual((one["width"], one["height"]), (194, 368))
        three = face.render_face(read(SAMPLE), scale=3)
        self.assertEqual((three["width"], three["height"]), (582, 1104))
        self.assertGreater(len(one["png"]), 0)

    def test_build_without_edits_reproduces_container(self):
        original = read(SAMPLE)
        out = face.build(original)
        self.assertEqual(watchface(out), watchface(original))
        self.assertTrue(face.roundtrip(out)["ok"])

    def test_build_edits_background_clock_title(self):
        original = read(SAMPLE)
        parsed = container.parse(watchface(original))
        background = bytes([0xFF]) * (194 * 368 * 4)
        out = face.build(original, background=background, time_y=300, title="Midnight")
        rebuilt = container.parse(watchface(out))
        rescene = summary(rebuilt["sceneRaw"])
        self.assertEqual(rescene["title"], "Midnight")
        self.assertEqual(len(rebuilt["entries"]), len(parsed["entries"]) + 1)
        self.assertIn(str(len(rebuilt["entries"])).zfill(3), rescene["imagesReferenced"])
        ys = [s["position"]["y"] for s in rescene["time"] if s["field"] in (59, 60, 61, 62)]
        self.assertTrue(ys and all(y == 300 for y in ys), ys)
        self.assertTrue(face.roundtrip(out)["ok"])
        desc = archive.member(face.open_face(out)["members"], "description.xml")["data"]
        self.assertIn(b"<title>Midnight</title>", desc)

    def test_unpack_pack_roundtrip(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            face.unpack(read(SAMPLE), directory)
            rebuilt = face.pack_from_dir(directory)
        self.assertTrue(face.roundtrip(rebuilt)["ok"])

    def test_extract_writes_manifest(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            files = face.extract(read(SAMPLE), directory)
            self.assertIn("com.huawei.watchface", files)
            self.assertIn("manifest.json", files)
            with open(os.path.join(directory, "manifest.json"), encoding="utf-8") as handle:
                manifest = json.load(handle)
        self.assertGreaterEqual(len(manifest), 90)
        self.assertEqual(manifest[0]["id"], "001")
        self.assertEqual(manifest[1]["id"], "002")

    def test_survey_of_fixtures_is_clean(self):
        rows = face.survey(FIXTURES)
        self.assertEqual(len(rows), len(FACES))
        for row in rows:
            self.assertTrue(row["ok"], row)


if __name__ == "__main__":
    unittest.main()
