const fs = require('fs');
const zlib = require('zlib');
const FILE = 'C:\\Users\\Home\\AppData\\Local\\Temp\\opencode\\hwt_work\\build\\com.huawei.watchface';
const b = fs.readFileSync(FILE);
const OUT = 'C:\\Users\\Home\\AppData\\Local\\Temp\\opencode\\hwt_work\\build';

const xmllen = b.readUInt16LE(2), indexlen = b.readUInt32LE(4), binlen = b.readUInt32LE(8);
const sgStart = 16, sgEnd = 16 + xmllen, idxStart = sgEnd, binStart = idxStart + indexlen;
console.log(`header: xmllen=${xmllen} indexlen=${indexlen} binlen=${binlen} total=${16 + xmllen + indexlen + binlen} actual=${b.length} ${16 + xmllen + indexlen + binlen === b.length ? 'OK' : 'BAD'}`);

const index = [];
for (let p = idxStart; p + 8 <= binStart; p += 8) index.push({ off: b.readUInt32LE(p), size: b.readUInt32LE(p + 4) });
let chain = true; for (let i = 0; i < index.length - 1; i++) if (index[i].off + index[i].size !== index[i + 1].off) chain = false;
console.log(`index: ${index.length} entries, contiguous=${chain}, ends at ${binStart + index[index.length - 1].off + index[index.length - 1].size} / EOF ${b.length}`);

function readVarint(buf, p) { let r = 0, s = 0; while (p < buf.length) { const x = buf[p++]; r += (x & 0x7f) * 2 ** s; if (!(x & 0x80)) break; s += 7; } return [r, p]; }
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
      let nd = null; if (len > 0 && !printable(sub)) nd = tryParse(sub); else if (len === 0) nd = [];
      out.push({ f, w, v: nd !== null ? nd : sub }); p += len;
    } else return null;
  }
  return out;
}
const isM = n => Array.isArray(n.v);
const gF = (ns, f) => ns.filter(n => n.f === f);
const fF = (ns, f) => ns.find(n => n.f === f);
const sg = tryParse(b.slice(sgStart, sgEnd));

let bgRef = null; const slots = [];
for (const node of sg) {
  if (!isM(node) || node.f !== 1) continue;
  const gid = fF(node.v, 1).v;
  if (gid === 0) (function w(ns) { for (const n of ns) { if (n.f === 1 && !isM(n) && Buffer.isBuffer(n.v) && !bgRef) bgRef = n.v.toString('latin1'); else if (isM(n)) w(n.v); } })(node.v);
  if (gid === 1) for (const s of gF(node.v, 5)) {
    const inner = fF(s.v, 5), pos = fF(inner.v, 2), fld = fF(inner.v, 3);
    slots.push({ field: fld.v, x: pos.v[0].v, y: pos.v[1].v, glyphs: gF(inner.v, 1).map(n => n.v.toString('latin1')) });
  }
}
console.log(`\nscene graph: background="${bgRef}", ${slots.length} time slots`);
slots.sort((a, b2) => a.field - b2.field).forEach(s => console.log(`  field ${s.field}: (${s.x},${s.y})  glyphs ${s.glyphs.length} [${s.glyphs[0]}..${s.glyphs[s.glyphs.length - 1]}]`));

function decodeImg(i) {
  const e = index[i], s = binStart + e.off;
  const magic = b.readUInt32LE(s), w = b.readUInt16LE(s + 4), h = b.readUInt16LE(s + 6);
  const pair = (magic >>> 0) === 0xf5652345, total = w * h;
  let p = s + 8, units = (e.size - 8) / 4, u = 0, n = 0;
  const px = Buffer.alloc(total * 4);
  const put = (B, G, R, A) => { for (let k = 0; k < (pair ? 2 : 1) && n < total; k++) { px[n * 4] = R; px[n * 4 + 1] = G; px[n * 4 + 2] = B; px[n * 4 + 3] = A; n++; } };
  while (u < units && n < total) {
    const B = b[p], G = b[p + 1], R = b[p + 2], A = b[p + 3];
    if (B === 137 && G === 103 && R === 69 && A === 35) {
      const nB = b[p + 4], nG = b[p + 5], nR = b[p + 6], nA = b[p + 7], cnt = b.readUInt32LE(p + 8);
      for (let k = 0; k < cnt; k++) put(nB, nG, nR, nA);
      p += 12; u += 3;
    } else { put(B, G, R, A); p += 4; u += 1; }
  }
  return { w, h, px, complete: n === total && u === units };
}
const bg = decodeImg(parseInt(bgRef, 10) - 1);
console.log(`\nbackground "${bgRef}" -> ${bg.w}x${bg.h} complete=${bg.complete}`);
// sanity: every referenced glyph id must exist
let bad = 0;
for (const s of slots) for (const g of s.glyphs) { const i = parseInt(g, 10) - 1; if (i < 0 || i >= index.length) { console.log(`  !! glyph ${g} out of range`); bad++; } }
console.log(`glyph refs in range: ${bad === 0 ? 'all OK' : bad + ' BAD'}`);

function crc32(x){let c,t=crc32.t;if(!t){t=crc32.t=[];for(let n=0;n<256;n++){c=n;for(let k=0;k<8;k++)c=c&1?0xedb88320^(c>>>1):c>>>1;t[n]=c>>>0;}}c=0xffffffff;for(let i=0;i<x.length;i++)c=t[(c^x[i])&0xff]^(c>>>8);return(c^0xffffffff)>>>0;}
function chunk(ty,d){const l=Buffer.alloc(4);l.writeUInt32BE(d.length);const td=Buffer.concat([Buffer.from(ty,'ascii'),d]);const c=Buffer.alloc(4);c.writeUInt32BE(crc32(td));return Buffer.concat([l,td,c]);}
function writePNG(p,w,h,rgba){const ih=Buffer.alloc(13);ih.writeUInt32BE(w,0);ih.writeUInt32BE(h,4);ih[8]=8;ih[9]=6;const raw=Buffer.alloc((w*4+1)*h);for(let y=0;y<h;y++)rgba.copy(raw,y*(w*4+1)+1,y*w*4,(y+1)*w*4);fs.writeFileSync(p,Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',ih),chunk('IDAT',zlib.deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]));}

// composite the real time 10:08 using positions + glyphs read from the file
const SHOW = [1, 0, 0, 8];
const canvas = Buffer.from(bg.px);
for (let k = 0; k < slots.length; k++) {
  const s = slots[k], d = SHOW[k];
  const gi = parseInt(s.glyphs[d], 10) - 1;
  const g = decodeImg(gi);
  for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) {
    const si = (y * g.w + x) * 4, a = g.px[si + 3] / 255;
    if (a === 0) continue;
    const dx = s.x + x, dy = s.y + y;
    if (dx < 0 || dy < 0 || dx >= bg.w || dy >= bg.h) continue;
    const di = (dy * bg.w + dx) * 4;
    for (let c = 0; c < 3; c++) canvas[di + c] = Math.round(g.px[si + c] * a + canvas[di + c] * (1 - a));
    canvas[di + 3] = 255;
  }
}
writePNG(`${OUT}\\final_composite.png`, bg.w, bg.h, canvas);
const S = 3, DW = bg.w * S, DH = bg.h * S;
const up = Buffer.alloc(DW * DH * 4);
for (let y = 0; y < DH; y++) for (let x = 0; x < DW; x++) {
  const si = ((y / S | 0) * bg.w + (x / S | 0)) * 4, di = (y * DW + x) * 4;
  up[di] = canvas[si]; up[di + 1] = canvas[si + 1]; up[di + 2] = canvas[si + 2]; up[di + 3] = 255;
}
writePNG(`${OUT}\\final_3x.png`, DW, DH, up);
console.log(`\nwrote final_composite.png (${bg.w}x${bg.h}) and final_3x.png (${DW}x${DH})`);
