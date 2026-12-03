// Zero-dependency web workbench server. Local by default: the UI is a viewer,
// not a service. Every route is read-only except the in-memory build endpoint.

import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as face from "./face.mjs";
import * as scene from "./scene.mjs";
import * as png from "./png.mjs";
import { parse as parsePb } from "./protobuf.mjs";
import { decodeEntry, imageId } from "./container.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const WEB = path.join(HERE, "..", "web");
const FIXTURES = path.join(HERE, "..", "test", "fixtures");
const MAX_BODY = 12 * 1024 * 1024;

export function startServer({ host = "127.0.0.1", port = 8770 } = {}) {
  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, `http://${req.headers.host}`);
      if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html")) {
        return send(res, 200, "text/html; charset=utf-8", fs.readFileSync(path.join(WEB, "index.html")));
      }
      if (req.method === "GET" && url.pathname === "/api/samples") {
        return sendJson(res, { samples: sampleNames() });
      }
      if (req.method === "GET" && url.pathname.startsWith("/api/samples/")) {
        const name = decodeURIComponent(url.pathname.slice("/api/samples/".length));
        if (!sampleNames().includes(name)) return sendJson(res, { error: "unknown sample" }, 404);
        return send(res, 200, "application/octet-stream", fs.readFileSync(path.join(FIXTURES, name)));
      }
      if (req.method === "POST" && url.pathname === "/api/analyze") {
        const body = await readJson(req);
        const buf = Buffer.from(body.data ?? "", "base64");
        if (!buf.length) return sendJson(res, { error: "empty file" }, 400);
        return sendJson(res, analyze(buf, body.name ?? "upload.hwt"));
      }
      if (req.method === "POST" && url.pathname === "/api/build") {
        const body = await readJson(req);
        const base = Buffer.from(body.data ?? "", "base64");
        if (!base.length) return sendJson(res, { error: "empty base" }, 400);
        const options = {};
        if (body.background) options.background = png.decode(Buffer.from(body.background, "base64")).pixels;
        if (body.timeY != null) options.timeY = Number(body.timeY);
        if (body.title) options.title = String(body.title).slice(0, 80);
        const out = face.build(base, options);
        return sendJson(res, { data: out.toString("base64"), inspect: face.inspect(out) });
      }
      return sendJson(res, { error: "not found" }, 404);
    } catch (err) {
      return sendJson(res, { error: err.message }, 400);
    }
  });
  server.listen(port, host, () => {
    console.log(`faceforge web workbench: http://${host}:${port}`);
  });
  return server;
}

function analyze(buf, name) {
  const opened = face.open(buf);
  const info = face.inspect(buf);
  const roundtrip = face.roundtrip(buf);
  const preview = face.renderFace(buf, { scale: 1 });
  const preview3x = face.renderFace(buf, { scale: 3 });
  const images = [];
  for (let i = 0; i < opened.container.entries.length; i++) {
    const entry = opened.container.entries[i];
    if (entry.size === 0) continue;
    try {
      const image = decodeEntry(opened.container, i);
      images.push({
        index: i,
        id: imageId(i),
        addressable: !entry.thumbnail,
        width: image.width,
        height: image.height,
        png: png.encode(image.width, image.height, image.pixels).toString("base64"),
      });
    } catch {
      // undecodable entry: leave it out of the gallery, roundtrip already reported it
    }
  }
  return {
    name,
    inspect: info,
    roundtrip,
    scene: scene.toTree(parsePb(opened.container.sceneRaw), { depth: 5, maxNodes: 2500 }),
    preview: preview.png.toString("base64"),
    preview3x: preview3x.png.toString("base64"),
    images,
  };
}

function sampleNames() {
  try {
    return fs.readdirSync(FIXTURES).filter((n) => n.endsWith(".hwt")).sort();
  } catch {
    return [];
  }
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on("data", (chunk) => {
      size += chunk.length;
      if (size > MAX_BODY) {
        reject(new Error("upload too large"));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}"));
      } catch {
        reject(new Error("invalid JSON"));
      }
    });
    req.on("error", reject);
  });
}

function sendJson(res, value, status = 200) {
  send(res, status, "application/json; charset=utf-8", Buffer.from(JSON.stringify(value)));
}

function send(res, status, type, body) {
  res.writeHead(status, { "content-type": type, "content-length": body.length, "cache-control": "no-store" });
  res.end(body);
}
