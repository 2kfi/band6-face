// High-level face operations used by the CLI and the web server.

import fs from "node:fs";
import path from "node:path";
import * as zip from "./zip.mjs";
import * as containerMod from "./container.mjs";
import * as imageMod from "./image.mjs";
import * as png from "./png.mjs";
import * as hash from "./hash.mjs";
import { parse as parsePb, serialize as serializePb } from "./protobuf.mjs";
import { summary, repointBackground, moveTime, setTitle } from "./scene.mjs";
import { render, FakeTime, PANEL } from "./render.mjs";

export const WATCHFACE = "com.huawei.watchface";
export const DESCRIPTION = "description.xml";
export const MEMBER_ORDER = [WATCHFACE, DESCRIPTION, "preview/cover.jpg", "preview/icon_small.jpg"];

export class FaceError extends Error {}

export function open(buf) {
  const members = zip.read(buf);
  const wf = zip.member(members, WATCHFACE);
  if (!wf) throw new FaceError(`${WATCHFACE} member missing`);
  const container = containerMod.parse(wf.data);
  return { members, watchface: wf, container };
}

export function inspect(buf) {
  const { members, watchface, container } = open(buf);
  const scene = summary(container.sceneRaw);
  const images = container.entries.map((entry, i) => ({
    index: i,
    id: containerMod.imageId(i),
    addressable: !entry.thumbnail && entry.size > 0,
    thumbnail: entry.thumbnail,
    offset: entry.offset,
    size: entry.size,
    ...imageHeader(container, i),
  }));
  return {
    bytes: buf.length,
    watchfaceBytes: watchface.data.length,
    members: members.map((m) => ({ name: m.name, size: m.data.length, method: m.method })),
    header: {
      magic: container.magic,
      sceneLength: container.sceneRaw.length,
      indexLength: container.entries.length * 8,
      blobLength: container.blob.length,
      pad: container.pad,
    },
    imageCount: images.filter((i) => i.addressable).length,
    images,
    scene,
    description: descriptionInfo(members),
    hashCode: hash.status(members),
  };
}

function imageHeader(container, index) {
  const entry = container.entries[index];
  if (entry.size < 8) return {};
  try {
    const data = containerMod.entryBytes(container, index);
    const image = imageMod.decode(data);
    return { width: image.width, height: image.height, magic: `0x${image.magic.toString(16)}`, minRun: image.minRun };
  } catch {
    return {};
  }
}

function descriptionInfo(members) {
  const member = zip.member(members, DESCRIPTION);
  if (!member) return null;
  const xml = member.data.toString("utf8");
  const pick = (tag) => {
    const m = new RegExp(`<${tag}>([\\s\\S]*?)</${tag}>`).exec(xml);
    return m ? m[1].trim() : null;
  };
  return {
    title: pick("title"),
    titleCn: pick("title-cn"),
    author: pick("author"),
    designer: pick("designer"),
    screen: pick("screen"),
    version: pick("version"),
    bytes: member.data.length,
  };
}

export function roundtrip(buf) {
  const { members, watchface, container } = open(buf);
  const checks = {};
  checks.container = containerMod.serialize(container).equals(watchface.data);
  const nodes = parsePb(container.sceneRaw);
  checks.protobuf = serializePb(nodes).equals(container.sceneRaw);
  let okImages = 0;
  let totalImages = 0;
  const imageFailures = [];
  for (let i = 0; i < container.entries.length; i++) {
    if (container.entries[i].size === 0) continue;
    totalImages++;
    try {
      const data = containerMod.entryBytes(container, i);
      if (imageMod.encode(imageMod.decode(data)).equals(data)) okImages++;
      else imageFailures.push({ index: i, reason: "re-encode mismatch" });
    } catch (err) {
      imageFailures.push({ index: i, reason: err.message });
    }
  }
  checks.images = { ok: okImages, total: totalImages, failures: imageFailures };
  checks.zip = zip.write(members).equals(buf);
  checks.ok = checks.container && checks.protobuf && okImages === totalImages;
  return checks;
}

export function renderFace(buf, { time = new FakeTime(), scale = 1, annotate = true } = {}) {
  const { container } = open(buf);
  const rendered = render(container, { time, scale, annotate });
  return {
    ...rendered,
    png: png.encode(rendered.width, rendered.height, rendered.pixels),
  };
}

export function extract(buf, outDir) {
  const { members, container } = open(buf);
  fs.mkdirSync(outDir, { recursive: true });
  const written = [];
  for (const member of members) {
    const target = safeJoin(outDir, member.name);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, member.data);
    written.push(member.name);
  }
  const manifest = [];
  for (let i = 0; i < container.entries.length; i++) {
    const entry = container.entries[i];
    if (entry.size === 0) continue;
    const image = containerMod.decodeEntry(container, i);
    const id = containerMod.imageId(i);
    const file = `images/img_${id}.png`;
    fs.mkdirSync(path.join(outDir, "images"), { recursive: true });
    fs.writeFileSync(path.join(outDir, file), png.encode(image.width, image.height, image.pixels));
    manifest.push({
      index: i,
      id,
      addressable: !entry.thumbnail,
      file,
      width: image.width,
      height: image.height,
      magic: `0x${image.magic.toString(16)}`,
      minRun: image.minRun,
      offset: entry.offset,
      size: entry.size,
    });
    written.push(file);
  }
  fs.writeFileSync(path.join(outDir, "manifest.json"), JSON.stringify(manifest, null, 2));
  written.push("manifest.json");
  return written;
}

export function unpack(buf, outDir) {
  const { members } = open(buf);
  fs.mkdirSync(outDir, { recursive: true });
  for (const member of members) {
    const target = safeJoin(outDir, member.name);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, member.data);
  }
  return members.map((m) => m.name);
}

export function packFromDir(dir) {
  const names = listFiles(dir);
  const ordered = [
    ...MEMBER_ORDER.filter((n) => names.includes(n)),
    ...names.filter((n) => !MEMBER_ORDER.includes(n)).sort(),
  ];
  if (!ordered.includes(WATCHFACE)) throw new FaceError(`${WATCHFACE} not found in ${dir}`);
  const members = ordered.map((name) => ({
    name,
    data: fs.readFileSync(path.join(dir, name)),
    method: 8,
  }));
  refreshHashCode(members);
  return zip.write(members);
}

function refreshHashCode(members) {
  const member = zip.member(members, hash.HASH_MEMBER);
  if (!member) return;
  const digests = hash.parse(member.data.toString("latin1"));
  if (!digests) return;
  member.data = Buffer.from(hash.recompute(members, digests[3]), "latin1");
  delete member.compressed;
}

function listFiles(root, prefix = "") {
  const out = [];
  for (const entry of fs.readdirSync(path.join(root, prefix), { withFileTypes: true })) {
    const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
    if (entry.isDirectory()) out.push(...listFiles(root, rel));
    else out.push(rel);
  }
  return out;
}

function safeJoin(root, name) {
  const target = path.resolve(root, name);
  if (!target.startsWith(path.resolve(root) + path.sep)) throw new FaceError(`unsafe member path ${name}`);
  return target;
}

// Replace the background with a 194x368 RGBA panel, move the clock, retitle.
// The scene is edited as raw protobuf nodes, so every field this app does not
// model survives unchanged.
export function build(buf, { background, timeY, title } = {}) {
  const { members, container } = open(buf);
  if (background) {
    if (background.length !== PANEL.w * PANEL.h * 4) {
      throw new FaceError(`background must be ${PANEL.w}x${PANEL.h} RGBA (${PANEL.w * PANEL.h * 4} bytes)`);
    }
    const encoded = imageMod.encodePixels(imageMod.MAGIC_NORMAL, PANEL.w, PANEL.h, background, imageMod.DEFAULT_MIN_RUN);
    const index = containerMod.appendImage(container, encoded);
    const id = containerMod.imageId(index);
    const result = repointBackground(container.sceneRaw, id);
    if (result.changed === 0) throw new FaceError("could not find a background image reference to repoint");
    container.sceneRaw = result.sceneRaw;
  }
  if (timeY != null) container.sceneRaw = moveTime(container.sceneRaw, timeY).sceneRaw;
  if (title) container.sceneRaw = setTitle(container.sceneRaw, title).sceneRaw;

  const outMembers = members.map((member) => {
    if (member.name === WATCHFACE) {
      return { name: member.name, data: containerMod.serialize(container), method: 8 };
    }
    if (member.name === DESCRIPTION && title) {
      const xml = member.data.toString("utf8").replace(/<title>[\s\S]*?<\/title>/, `<title>${escapeXml(title)}</title>`);
      return { name: member.name, data: Buffer.from(xml, "utf8"), method: 8 };
    }
    return { name: member.name, data: member.data, compressed: member.compressed, method: member.method };
  });
  refreshHashCode(outMembers);
  return zip.write(outMembers);
}

function escapeXml(text) {
  return text.replace(/[<>&'"]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", "'": "&apos;", '"': "&quot;" })[c]);
}

export function survey(dir) {
  const rows = [];
  for (const name of fs.readdirSync(dir).sort()) {
    if (!name.endsWith(".hwt")) continue;
    const buf = fs.readFileSync(path.join(dir, name));
    const row = { name, bytes: buf.length };
    try {
      const result = roundtrip(buf);
      Object.assign(row, {
        container: result.container,
        protobuf: result.protobuf,
        images: `${result.images.ok}/${result.images.total}`,
        zip: result.zip,
        ok: result.ok,
      });
      row.title = summary(open(buf).container.sceneRaw).title;
    } catch (err) {
      row.error = err.message;
      row.ok = false;
    }
    rows.push(row);
  }
  return rows;
}
