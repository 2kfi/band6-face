import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as face from "../src/face.mjs";
import * as zip from "../src/zip.mjs";
import * as container from "../src/container.mjs";
import { decodeEntry } from "../src/container.mjs";
import { summary } from "../src/scene.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FIXTURES = path.join(HERE, "fixtures");
const sample = () => fs.readFileSync(path.join(FIXTURES, "beloved-IA19E-FULL.hwt"));

test("inspect reports structure for a known face", () => {
  const info = face.inspect(sample());
  assert.equal(info.header.magic, 2);
  assert.equal(info.scene.title, "Info Active");
  assert.ok(info.imageCount >= 90);
  assert.equal(info.header.sceneLength + info.header.indexLength + info.header.blobLength + 16, info.watchfaceBytes);
  const wf = info.members.find((m) => m.name === "com.huawei.watchface");
  assert.ok(wf);
});

test("roundtrip is payload-exact for every fixture", () => {
  for (const name of fs.readdirSync(FIXTURES).filter((n) => n.endsWith(".hwt"))) {
    const result = face.roundtrip(fs.readFileSync(path.join(FIXTURES, name)));
    assert.ok(result.container, name);
    assert.ok(result.protobuf, name);
    assert.equal(result.images.ok, result.images.total, name);
    assert.ok(result.ok, name);
  }
});

test("render produces a 194x368 panel, 3x produces 582x1104", () => {
  const one = face.renderFace(sample(), { scale: 1 });
  assert.equal(one.width, 194);
  assert.equal(one.height, 368);
  assert.ok(one.png.length > 0);
  const three = face.renderFace(sample(), { scale: 3 });
  assert.equal(three.width, 582);
  assert.equal(three.height, 1104);
});

test("build with no edits reproduces the inner container byte-for-byte", () => {
  const original = sample();
  const out = face.build(original, {});
  const inWf = zipMember(original, "com.huawei.watchface");
  const outWf = zipMember(out, "com.huawei.watchface");
  assert.ok(outWf.equals(inWf), "untouched scene + images serialize identically");
  assert.ok(face.roundtrip(out).ok);
});

test("build appends a new panel, repoints background, moves clock, retitles", () => {
  const original = sample();
  const wf = zipMember(original, "com.huawei.watchface");
  const parsed = container.parse(wf);
  const scene = summary(parsed.sceneRaw);
  const background = Buffer.alloc(194 * 368 * 4, 0xff);
  const out = face.build(original, { background, timeY: 300, title: "Midnight" });
  const rebuilt = container.parse(zipMember(out, "com.huawei.watchface"));
  const rescene = summary(rebuilt.sceneRaw);
  assert.equal(rescene.title, "Midnight");
  assert.equal(rebuilt.entries.length, parsed.entries.length + 1, "one image appended");
  const bgGroup = rescene.groups.find((g) => g.id === 0);
  const referenced = [...new Set(rescene.imagesReferenced)];
  assert.ok(referenced.includes(String(rebuilt.entries.length).padStart(3, "0")), "background points at the appended image");
  const timeY = rescene.time.filter((s) => [59, 60, 61, 62].includes(s.field)).map((s) => s.position.y);
  assert.ok(timeY.length > 0 && timeY.every((y) => y === 300), `clock moved to y=300, got ${timeY.join(",")}`);
  assert.ok(face.roundtrip(out).ok);
  // description.xml title updated
  const outMembers = face.open(out).members;
  assert.match(outMembers.find((m) => m.name === "description.xml").data.toString("utf8"), /<title>Midnight<\/title>/);
  void scene;
  void bgGroup;
});

test("unpack / packFromDir round-trips a face", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "hwt-"));
  face.unpack(sample(), dir);
  const rebuilt = face.packFromDir(dir);
  assert.ok(face.roundtrip(rebuilt).ok);
  assert.equal(summary(container.parse(zipMember(rebuilt, "com.huawei.watchface")).sceneRaw).title, "Info Active");
});

test("extract writes members, images and a manifest", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "hwt-extract-"));
  const files = face.extract(sample(), dir);
  assert.ok(files.includes("com.huawei.watchface"));
  assert.ok(files.includes("manifest.json"));
  const manifest = JSON.parse(fs.readFileSync(path.join(dir, "manifest.json"), "utf8"));
  assert.ok(manifest.length >= 90);
  assert.equal(manifest[0].id, "001");
  assert.equal(manifest[1].id, "002");
});

function zipMember(buf, name) {
  return zip.member(zip.read(buf), name).data;
}
