#!/usr/bin/env node
// faceforge CLI. Zero dependencies.

import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import * as face from "../src/face.mjs";
import * as scene from "../src/scene.mjs";
import * as png from "../src/png.mjs";
import { parse as parsePb } from "../src/protobuf.mjs";
import { FakeTime } from "../src/render.mjs";
import { startServer } from "../src/server.mjs";

const HELP = `faceforge - HUAWEI Band 6 .hwt reverse-engineering workbench

Usage:
  faceforge inspect <face.hwt> [--json]        header, members, images, scene summary
  faceforge scene <face.hwt> [--json] [--depth N]
                                               protobuf scene-graph tree
  faceforge extract <face.hwt> <dir>           members + every image as PNG + manifest
  faceforge render <face.hwt> [--out p.png] [--scale 1|3] [--time HH:MM[:SS]]
                                               render a preview PNG (emulator, not device)
  faceforge roundtrip <face.hwt> [--json]      byte-identity checks
  faceforge survey <dir> [--json]              roundtrip every .hwt in a corpus
  faceforge unpack <face.hwt> <dir>            write ZIP members
  faceforge repack <dir> <out.hwt>             rebuild from unpacked members
  faceforge build <base.hwt> -o <out.hwt> [--background panel.rgba|panel.png]
                  [--time-y N] [--title TEXT]  rebuild with a new background/clock/title
  faceforge serve [--host H] [--port 8770]     web workbench
`;

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    json: { type: "boolean", default: false },
    out: { type: "string", short: "o" },
    scale: { type: "string", default: "1" },
    time: { type: "string" },
    depth: { type: "string", default: "6" },
    background: { type: "string" },
    "time-y": { type: "string" },
    title: { type: "string" },
    "no-annotate": { type: "boolean", default: false },
    host: { type: "string", default: "127.0.0.1" },
    port: { type: "string", default: "8770" },
    help: { type: "boolean", short: "h", default: false },
  },
});

const [command, ...rest] = positionals;

function fail(message) {
  console.error(`faceforge: ${message}`);
  process.exit(2);
}

function read(file) {
  try {
    return fs.readFileSync(file);
  } catch (err) {
    fail(`cannot read ${file}: ${err.message}`);
  }
}

function print(value) {
  console.log(JSON.stringify(value, null, 2));
}

function pad(text, width) {
  return String(text).padEnd(width);
}

try {
  if (!command || values.help) {
    console.log(HELP);
    process.exit(0);
  }

  if (command === "inspect") {
    const info = face.inspect(read(rest[0] ?? fail("inspect needs a .hwt file")));
    if (values.json) print(info);
    else {
      console.log(`${info.description?.title ?? "(untitled)"}  -  ${info.bytes} bytes`);
      console.log(`members: ${info.members.map((m) => `${m.name} (${m.size})`).join(", ")}`);
      console.log(`header: magic=${info.header.magic} scene=${info.header.sceneLength} index=${info.header.indexLength} blob=${info.header.blobLength} pad=${info.header.pad}`);
      console.log(`images: ${info.imageCount} addressable (+ thumbnail)`);
      console.log(`scene: title=${JSON.stringify(info.scene.title)} theme=${JSON.stringify(info.scene.theme)} slots=${info.scene.slotCount} widgets=${info.scene.widgetCount}`);
      for (const group of info.scene.groups) {
        console.log(`  group ${group.id}: ${group.slots} slots, ${group.widgets} widgets${group.image ? `, image ${group.image}` : ""}`);
      }
      if (info.scene.time.length) {
        console.log(`  clock: ${info.scene.time.map((s) => `field ${s.field}@${s.position.x},${s.position.y}`).join(" ")}`);
      }
      if (info.hashCode.present) console.log(`hashCode: ${info.hashCode.valid ? (info.hashCode.match.every(Boolean) ? "valid" : "STALE") : "unreadable"}`);
    }
  } else if (command === "scene") {
    const buf = read(rest[0] ?? fail("scene needs a .hwt file"));
    const { container } = face.open(buf);
    const tree = scene.toTree(parsePb(container.sceneRaw), { depth: Number(values.depth) });
    if (values.json) print(tree);
    else printTree(tree, 0);
  } else if (command === "extract") {
    const files = face.extract(read(rest[0]), rest[1] ?? fail("extract needs <file> <dir>"));
    console.log(`wrote ${files.length} files`);
  } else if (command === "render") {
    const result = face.renderFace(read(rest[0]), {
      time: values.time ? FakeTime.parse(values.time) : undefined,
      scale: Number(values.scale),
      annotate: !values["no-annotate"],
    });
    const out = values.out ?? `${path.basename(rest[0] ?? "face", ".hwt")}-${values.scale}x.png`;
    fs.writeFileSync(out, result.png);
    console.log(`wrote ${out} (${result.width}x${result.height})`);
  } else if (command === "roundtrip") {
    const result = face.roundtrip(read(rest[0] ?? fail("roundtrip needs a .hwt file")));
    if (values.json) print(result);
    else {
      console.log(`container   ${result.container ? "OK" : "FAIL"}`);
      console.log(`protobuf    ${result.protobuf ? "OK" : "FAIL"}`);
      console.log(`images      ${result.images.ok}/${result.images.total} byte-identical`);
      console.log(`zip         ${result.zip ? "OK (whole file)" : "differs (packer/zlib family, payload still exact)"}`);
      for (const failure of result.images.failures) console.log(`  image ${failure.index}: ${failure.reason}`);
    }
    process.exit(result.ok ? 0 : 1);
  } else if (command === "survey") {
    const rows = face.survey(rest[0] ?? fail("survey needs a directory"));
    if (values.json) print(rows);
    else {
      console.log(`${pad("face", 52)} ${pad("container", 10)} ${pad("protobuf", 9)} ${pad("images", 12)} zip`);
      for (const row of rows) {
        console.log(
          `${pad(row.name, 52)} ${pad(row.error ? "ERROR" : row.container ? "exact" : "DIFF", 10)} ${pad(row.error ? "-" : row.protobuf ? "exact" : "DIFF", 9)} ${pad(row.images ?? "-", 12)} ${row.error ? "-" : row.zip ? "exact" : "differs"}`,
        );
      }
      const exact = rows.filter((r) => r.ok).length;
      console.log(`\n${exact}/${rows.length} faces: container + protobuf + every image byte-identical`);
    }
  } else if (command === "unpack") {
    const names = face.unpack(read(rest[0]), rest[1] ?? fail("unpack needs <file> <dir>"));
    console.log(`unpacked ${names.length} members`);
  } else if (command === "repack") {
    const out = rest[1] ?? fail("repack needs <dir> <out.hwt>");
    fs.writeFileSync(out, face.packFromDir(rest[0] ?? fail("repack needs <dir> <out.hwt>")));
    console.log(`wrote ${out}`);
  } else if (command === "build") {
    const base = read(rest[0] ?? fail("build needs a base .hwt"));
    const out = values.out ?? fail("build needs -o <out.hwt>");
    const opts = {};
    if (values.background) opts.background = loadBackground(values.background);
    if (values["time-y"] != null) opts.timeY = Number(values["time-y"]);
    if (values.title) opts.title = values.title;
    fs.writeFileSync(out, face.build(base, opts));
    console.log(`wrote ${out}`);
  } else if (command === "serve") {
    startServer({ host: values.host, port: Number(values.port) });
  } else {
    fail(`unknown command ${JSON.stringify(command)}`);
  }
} catch (err) {
  fail(err.message);
}

function loadBackground(file) {
  const buf = read(file);
  if (file.endsWith(".png")) {
    const image = png.decode(buf);
    if (image.width !== 194 || image.height !== 368) {
      fail(`background PNG is ${image.width}x${image.height}; the panel is 194x368`);
    }
    return image.pixels;
  }
  return buf;
}

function printTree(nodes, depth) {
  for (const node of nodes) {
    const indent = "  ".repeat(depth);
    if (node.kind === "varint") console.log(`${indent}${node.field}: ${node.value}`);
    else if (node.kind === "string") console.log(`${indent}${node.field}: ${JSON.stringify(node.text)}`);
    else if (node.kind === "bytes") console.log(`${indent}${node.field}: <${node.length} bytes>`);
    else if (node.kind === "truncated") console.log(`${indent}...`);
    else {
      console.log(`${indent}${node.field}: {${node.truncated ? " ..." : ""}`);
      if (node.children) printTree(node.children, depth + 1);
      console.log(`${indent}}`);
    }
  }
}
