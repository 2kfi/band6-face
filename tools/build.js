const fs = require('fs');
const path = require('path');

const SRC_DIR = 'C:\\Users\\Home\\AppData\\Local\\Temp\\opencode\\hwt_work\\build';
const BUILD = 'C:\\Users\\Home\\AppData\\Local\\Temp\\opencode\\hwt_work\\build';
// ORIG_WF lets the runner point at the preserved pristine copy when the source .hwt is absent
const ORIG = process.env.ORIG_WF || path.join(SRC_DIR, 'orig_com.huawei.watchface');
const b = fs.readFileSync(ORIG);
console.log(`source watchface: ${ORIG} (${b.length} bytes)`);

const xmllen = b.readUInt16LE(2), indexlen = b.readUInt32LE(4), binlen = b.readUInt32LE(8);
const sgStart = 16, sgEnd = 16 + xmllen, idxStart = sgEnd, binStart = idxStart + indexlen;

// ---------- protobuf ----------
function readVarint(buf, p) { let r = 0, s = 0; while (p < buf.length) { const x = buf[p++]; r += (x & 0x7f) * 2 ** s; if (!(x & 0x80)) break; s += 7; } return [r, p]; }
function writeVarint(v) { const o = []; do { let x = v & 0x7f; v = Math.floor(v / 128); if (v) x |= 0x80; o.push(x); } while (v); return Buffer.from(o); }
function printable(buf) { if (!buf.length) return false; for (const c of buf) if (c < 32 || c > 126) return false; return true; }
function tryParse(buf) {
  const out = []; let p = 0;
  while (p < buf.length) {
    let key; [key, p] = readVarint(buf, p);
    const f = key >>> 3, w = key & 7;
    if (f === 0 || f > 4096) return null;
    if (w === 0) { let v; [v, p] = readVarint(buf, p); out.push({ f, w, v }); }
    else if (w === 1) { out.push({ f, w, v: Buffer.from(buf.slice(p, p + 8)) }); p += 8; }
    else if (w === 5) { out.push({ f, w, v: Buffer.from(buf.slice(p, p + 4)) }); p += 4; }
    else if (w === 2) {
      let len; [len, p] = readVarint(buf, p);
      if (p + len > buf.length) return null;
      const sub = Buffer.from(buf.slice(p, p + len));
      let nd = null;
      if (len > 0 && !printable(sub)) nd = tryParse(sub);
      else if (len === 0) nd = [];
      out.push({ f, w, v: nd !== null ? nd : sub }); p += len;
    } else return null;
  }
  return out;
}
function ser(nodes) {
  const parts = [];
  for (const n of nodes) {
    parts.push(writeVarint(n.f * 8 + n.w));
    if (n.w === 0) parts.push(writeVarint(n.v));
    else if (n.w === 1 || n.w === 5) parts.push(n.v);
    else { const pl = Array.isArray(n.v) ? ser(n.v) : n.v; parts.push(writeVarint(pl.length)); parts.push(Buffer.from(pl)); }
  }
  return Buffer.concat(parts);
}
const isMsg = n => Array.isArray(n.v);
const getF = (ns, f) => ns.filter(n => n.f === f);
const firstF = (ns, f) => ns.find(n => n.f === f);

// ---------- codec ----------
function encodeImg(magic, w, h, pair, rgba, minRun) {
  const total = w * h, out = [], npair = pair ? total / 2 : total, stride = pair ? 8 : 4;
  for (let i = 0; i < npair;) {
    const j = i * stride, R = rgba[j], G = rgba[j + 1], B = rgba[j + 2], A = rgba[j + 3];
    let run = 1;
    while (i + run < npair) { const k = (i + run) * stride; if (rgba[k] === R && rgba[k + 1] === G && rgba[k + 2] === B && rgba[k + 3] === A) run++; else break; }
    out.push([B, G, R, A, run]); i += run;
  }
  const parts = [];
  const hdr = Buffer.alloc(8);
  hdr.writeUInt32LE(magic >>> 0, 0); hdr.writeUInt16LE(w, 4); hdr.writeUInt16LE(h, 6);
  parts.push(hdr);
  for (const [B, G, R, A, run] of out) {
    if (run >= minRun) {
      const e = Buffer.alloc(12);
      e[0] = 0x89; e[1] = 0x67; e[2] = 0x45; e[3] = 0x23;
      e[4] = B; e[5] = G; e[6] = R; e[7] = A; e.writeUInt32LE(run, 8);
      parts.push(e);
    } else for (let k = 0; k < run; k++) parts.push(Buffer.from([B, G, R, A]));
  }
  return Buffer.concat(parts);
}

// ---------- new assets ----------
const BG_W = 194, BG_H = 368, GW = 44, GH = 52;
const bgRgba = fs.readFileSync(path.join(BUILD, 'bg.rgba'));
if (bgRgba.length !== BG_W * BG_H * 4) throw new Error('bg.rgba size mismatch');
const bgImg = encodeImg(0x88882345, BG_W, BG_H, false, bgRgba, 2);
const glyphImgs = [];
for (let d = 0; d <= 9; d++) {
  const g = fs.readFileSync(path.join(BUILD, `glyph_${d}.rgba`));
  if (g.length !== GW * GH * 4) throw new Error(`glyph_${d} size mismatch`);
  glyphImgs.push(encodeImg(0x88882345, GW, GH, false, g, 2));
}
console.log(`assets: background ${bgImg.length} B, 10 glyphs ${glyphImgs.map(x => x.length).join('/')} B`);

// ids: background is appended first -> index N, id "0(N+1)"
const index = [];
for (let p = idxStart; p + 8 <= binStart; p += 8) index.push({ off: b.readUInt32LE(p), size: b.readUInt32LE(p + 4) });
const bgIndex = index.length;                 // 0-based
const bgId = String(bgIndex + 1).padStart(3, '0');
const glyphBase = bgIndex + 1;                // 0-based index of digit 0
const GLYPH_ID = d => String(glyphBase + 1 + d).padStart(3, '0');
console.log(`background -> index ${bgIndex} id "${bgId}";  digits -> indices ${glyphBase}..${glyphBase + 9} ids "${GLYPH_ID(0)}".."${GLYPH_ID(9)}"`);

// ---------- scene graph edits ----------
// single-line time: 4 digits at 44px wide + 10px gap for the baked colon
const TIME_Y = parseInt(process.env.TIME_Y || '230', 10);
const MOVES = { 59: [2, TIME_Y], 60: [46, TIME_Y], 61: [100, TIME_Y], 62: [144, TIME_Y] };
const KEEP = [59, 60, 61, 62];
const REMAP = {};                             // old glyph id -> new glyph id
for (let n = 2; n <= 11; n++) REMAP[String(n).padStart(3, '0')] = GLYPH_ID(n - 2);

const sg = tryParse(b.slice(sgStart, sgEnd));
if (!sg) throw new Error('scene graph parse failed');
const chk = ser(sg);
if (chk.length !== xmllen || !chk.equals(b.slice(sgStart, sgEnd))) throw new Error('protobuf round-trip failed');
console.log('protobuf round-trip: OK');

const log = [];
const out = [];
for (const node of sg) {
  if (!isMsg(node) || node.f !== 1) { out.push(node); continue; }
  const gid = firstF(node.v, 1) ? firstF(node.v, 1).v : null;
  if (gid === 0) {
    (function walk(ns) {
      for (const n of ns) {
        if (n.f === 1 && !isMsg(n) && Buffer.isBuffer(n.v) && n.v.toString('latin1') === '093') { n.v = Buffer.from(bgId, 'latin1'); log.push(`background ref 093 -> ${bgId}`); }
        else if (isMsg(n)) walk(n.v);
      }
    })(node.v);
    out.push(node);
  } else if (gid === 1) {
    const keep = [];
    for (const s of getF(node.v, 5)) {
      const inner = firstF(s.v, 5);
      const fld = inner ? firstF(inner.v, 3) : null;
      const id = fld ? fld.v : null;
      if (!KEEP.includes(id)) { log.push(`slot field ${id}: removed`); continue; }
      let remapped = 0;
      for (const g of getF(inner.v, 1)) {
        if (!isMsg(g) && Buffer.isBuffer(g.v)) {
          const s2 = g.v.toString('latin1');
          if (REMAP[s2]) { g.v = Buffer.from(REMAP[s2], 'latin1'); remapped++; }
        }
      }
      const pos = firstF(inner.v, 2);
      if (pos) { pos.v[0].v = MOVES[id][0]; pos.v[1].v = MOVES[id][1]; }
      log.push(`slot field ${id}: -> (${MOVES[id][0]},${MOVES[id][1]}), ${remapped} glyphs remapped`);
      keep.push(s);
    }
    node.v = node.v.filter(n => n.f !== 5);
    node.v.push(...keep);
    out.push(node);
  } else log.push(`group ${gid}: removed`);
}
const newSg = ser(out);
console.log('\nedits:'); log.forEach(l => console.log('  ' + l));

// ---------- rebuild ----------
const newIndex = index.slice();
let cursor = binlen;
newIndex.push({ off: cursor, size: bgImg.length }); cursor += bgImg.length;
for (const g of glyphImgs) { newIndex.push({ off: cursor, size: g.length }); cursor += g.length; }

const idxBuf = Buffer.alloc(newIndex.length * 8);
newIndex.forEach((e, i) => { idxBuf.writeUInt32LE(e.off, i * 8); idxBuf.writeUInt32LE(e.size, i * 8 + 4); });
const bin = Buffer.concat([b.slice(binStart, binStart + binlen), bgImg, ...glyphImgs]);
const hdr = Buffer.alloc(16);
hdr.writeUInt16LE(b.readUInt16LE(0), 0);
hdr.writeUInt16LE(newSg.length, 2);
hdr.writeUInt32LE(idxBuf.length, 4);
hdr.writeUInt32LE(bin.length, 8);
hdr.writeUInt32LE(b.readUInt32LE(12), 12);
const outFile = Buffer.concat([hdr, newSg, idxBuf, bin]);
fs.writeFileSync(path.join(BUILD, 'com.huawei.watchface'), outFile);
console.log(`\ncom.huawei.watchface: ${b.length} -> ${outFile.length} bytes`);
console.log(`  scene graph ${xmllen} -> ${newSg.length}, index ${index.length} -> ${newIndex.length} entries, bin ${binlen} -> ${bin.length}`);
