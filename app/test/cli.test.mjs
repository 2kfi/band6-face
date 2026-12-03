import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CLI = path.join(HERE, "..", "bin", "faceforge.mjs");
const FIXTURE = path.join(HERE, "fixtures", "beloved-IA19E-FULL.hwt");

function run(args) {
  return execFileSync(process.execPath, [CLI, ...args], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
}

test("CLI inspect prints header and scene summary", () => {
  const out = run(["inspect", FIXTURE]);
  assert.match(out, /magic=2/);
  assert.match(out, /scene=/);
  assert.match(out, /IA19E/);
});

test("CLI roundtrip exits 0 and reports byte-identical images", () => {
  const out = run(["roundtrip", FIXTURE]);
  assert.match(out, /container   OK/);
  assert.match(out, /protobuf    OK/);
  assert.match(out, /byte-identical/);
});

test("CLI scene dumps the protobuf tree", () => {
  const out = run(["scene", FIXTURE]);
  assert.match(out, /1: /);
  assert.match(out, /IA19E/);
});

test("CLI render writes a PNG", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "hwt-render-"));
  const out = path.join(dir, "preview.png");
  run(["render", FIXTURE, "--out", out, "--scale", "1"]);
  const png = fs.readFileSync(out);
  assert.equal(png.subarray(1, 4).toString("latin1"), "PNG");
  assert.equal(png.readUInt32BE(16), 194);
  assert.equal(png.readUInt32BE(20), 368);
});

test("CLI survey reports across a directory", () => {
  const out = run(["survey", path.join(HERE, "fixtures")]);
  assert.match(out, /face-identical|byte-identical/);
});

test("CLI build writes a rebuilt face", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "hwt-build-"));
  const out = path.join(dir, "out.hwt");
  run(["build", FIXTURE, "-o", out, "--title", "CLI Build"]);
  const rebuilt = run(["inspect", out]);
  assert.match(rebuilt, /CLI Build/);
});
