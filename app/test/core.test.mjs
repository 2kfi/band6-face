import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as pb from "../src/protobuf.mjs";
import * as image from "../src/image.mjs";
import * as container from "../src/container.mjs";
import * as zip from "../src/zip.mjs";
import * as png from "../src/png.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FIXTURES = path.join(HERE, "fixtures");
const CORPUS = path.join(HERE, "..", "..", "watchfaces");
const faces = fs.readdirSync(FIXTURES).filter((n) => n.endsWith(".hwt"));

function watchface(file) {
  const members = zip.read(fs.readFileSync(file));
  return zip.member(members, "com.huawei.watchface").data;
}

test("varint round-trips negative 64-bit values", () => {
  for (const value of [0n, 1n, 127n, 128n, 0xffffffffn, 0xffffffffffffffffn - 89n]) {
    const encoded = pb.writeVarint(value);
    const [decoded, end] = pb.readVarint(encoded, 0);
    assert.equal(decoded, value);
    assert.equal(end, encoded.length);
  }
});

test("protobuf parse/serialize is byte-exact on every fixture scene", () => {
  for (const name of faces) {
    const raw = container.parse(watchface(path.join(FIXTURES, name))).sceneRaw;
    assert.ok(pb.serialize(pb.parse(raw)).equals(raw), name);
  }
});

test("container parse/serialize is byte-exact on every fixture", () => {
  for (const name of faces) {
    const raw = watchface(path.join(FIXTURES, name));
    assert.ok(container.serialize(container.parse(raw)).equals(raw), name);
  }
});

test("every fixture image re-encodes byte-identically", () => {
  for (const name of faces) {
    const parsed = container.parse(watchface(path.join(FIXTURES, name)));
    for (let i = 0; i < parsed.entries.length; i++) {
      if (parsed.entries[i].size === 0) continue;
      const data = container.entryBytes(parsed, i);
      assert.ok(image.encode(image.decode(data)).equals(data), `${name} image ${i}`);
    }
  }
});

test("RLE escapes a lone escape-valued pixel and honours the run threshold", () => {
  // 4x1 RGBA: a lone pixel whose on-disk value is 0x23456789 (must always
  // escape; its on-disk bytes equal the escape marker) + three identical pixels
  // (a run of 3 >= min_run 2, so it escapes too).
  const escapePixel = [0x45, 0x67, 0x89, 0x23]; // RGBA -> on-disk B,G,R,A = 89 67 45 23
  const pixels = Buffer.from([...escapePixel, 0x10, 0x20, 0x30, 0xff, 0x10, 0x20, 0x30, 0xff, 0x10, 0x20, 0x30, 0xff]);
  const encoded = image.encodePixels(image.MAGIC_NORMAL, 4, 1, pixels, 2);
  assert.equal(encoded.readUInt32LE(0), image.MAGIC_NORMAL);
  assert.ok(encoded.subarray(8, 12).equals(image.ESCAPE_MARKER), "lone escape pixel is escaped");
  const decoded = image.decode(encoded);
  assert.ok(decoded.pixels.equals(pixels));
  // and a literal escape-valued pixel can never round-trip as a raw literal
  assert.ok(image.encode(image.decode(encoded)).equals(encoded));
});

test("ZIP write/read preserves member data and order", () => {
  const members = zip.read(fs.readFileSync(path.join(FIXTURES, faces[0])));
  const rewritten = zip.read(zip.write(members));
  assert.deepEqual(rewritten.map((m) => m.name), members.map((m) => m.name));
  for (let i = 0; i < members.length; i++) {
    assert.ok(rewritten[i].data.equals(members[i].data));
  }
});

test("PNG encode/decode round-trips RGBA", () => {
  const width = 7;
  const height = 5;
  const pixels = Buffer.alloc(width * height * 4);
  for (let i = 0; i < pixels.length; i++) pixels[i] = (i * 37) & 0xff;
  const decoded = png.decode(png.encode(width, height, pixels));
  assert.equal(decoded.width, width);
  assert.equal(decoded.height, height);
  assert.ok(decoded.pixels.equals(pixels));
});

test("corpus: every face is payload byte-exact", { skip: !fs.existsSync(CORPUS) }, () => {
  const names = fs.readdirSync(CORPUS).filter((n) => n.endsWith(".hwt"));
  assert.equal(names.length, 25);
  for (const name of names) {
    const parsed = container.parse(watchface(path.join(CORPUS, name)));
    assert.ok(container.serialize(parsed).equals(watchface(path.join(CORPUS, name))), name);
    assert.ok(pb.serialize(pb.parse(parsed.sceneRaw)).equals(parsed.sceneRaw), name);
    for (let i = 0; i < parsed.entries.length; i++) {
      if (parsed.entries[i].size === 0) continue;
      const data = container.entryBytes(parsed, i);
      assert.ok(image.encode(image.decode(data)).equals(data), `${name} image ${i}`);
    }
  }
});
