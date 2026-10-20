const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const xmllen = b.readUInt16LE(2), indexlen = b.readUInt32LE(4), binlen = b.readUInt32LE(8);
const indexStart = 16 + xmllen, binStart = indexStart + indexlen;
const index = [];
for (let p = indexStart; p + 8 <= binStart; p += 8) index.push({ off: b.readUInt32LE(p), size: b.readUInt32LE(p + 4) });

// ---- decoders ----
function decodeImg(e) {
  const s = binStart + e.off;
  const magic = b.readUInt32LE(s), w = b.readUInt16LE(s + 4), h = b.readUInt16LE(s + 6);
  const pair = (magic >>> 0) === 0xf5652345;
  const total = w * h;
  let p = s + 8, units = (e.size - 8) / 4, u = 0, n = 0;
  const px = Buffer.alloc(total * 4); // RGBA
  const put = (bl, g, r, a) => {
    const times = pair ? 2 : 1;
    for (let k = 0; k < times && n < total; k++) { px[n * 4] = r; px[n * 4 + 1] = g; px[n * 4 + 2] = bl; px[n * 4 + 3] = a; n++; }
  };
  while (u < units && n < total) {
    const bl = b[p], g = b[p + 1], r = b[p + 2], a = b[p + 3];
    if (bl === 137 && g === 103 && r === 69 && a === 35) {
      const nb = b[p + 4], ng = b[p + 5], nr = b[p + 6], na = b[p + 7];
      const cnt = b.readUInt32LE(p + 8);
      for (let k = 0; k < cnt; k++) put(nb, ng, nr, na);
      p += 12; u += 3;
    } else { put(bl, g, r, a); p += 4; u += 1; }
  }
  return { magic, w, h, pair, px, n, total };
}

// ---- encoder ----
function encodeImg(magic, w, h, pair, rgba, minRun) {
  const total = w * h;
  const out = [];
  if (pair) {
    // flat sequence of horizontal pairs; runs may cross row boundaries
    const npair = total / 2;
    for (let i = 0; i < npair; i++) {
      const j = i * 8; // 2 pixels = 8 bytes
      const R = rgba[j], G = rgba[j + 1], B = rgba[j + 2], A = rgba[j + 3];
      let run = 1;
      while (i + run < npair) {
        const k = (i + run) * 8;
        if (rgba[k] === R && rgba[k + 1] === G && rgba[k + 2] === B && rgba[k + 3] === A) run++;
        else break;
      }
      out.push([B, G, R, A, run]);
      i += run - 1;
    }
  } else {
    let i = 0;
    while (i < total) {
      const j = i * 4;
      const R = rgba[j], G = rgba[j + 1], B = rgba[j + 2], A = rgba[j + 3];
      let run = 1;
      while (i + run < total) {
        const k = (i + run) * 4;
        if (rgba[k] === R && rgba[k + 1] === G && rgba[k + 2] === B && rgba[k + 3] === A) run++;
        else break;
      }
      out.push([B, G, R, A, run]);
      i += run;
    }
  }
  // emit
  const parts = [];
  const hdr = Buffer.alloc(8);
  hdr.writeUInt32LE(magic >>> 0, 0); hdr.writeUInt16LE(w, 4); hdr.writeUInt16LE(h, 6);
  parts.push(hdr);
  for (const [B, G, R, A, run] of out) {
    if (run >= minRun) {
      const e = Buffer.alloc(12);
      e[0] = 0x89; e[1] = 0x67; e[2] = 0x45; e[3] = 0x23;
      e[4] = B; e[5] = G; e[6] = R; e[7] = A;
      e.writeUInt32LE(run, 8);
      parts.push(e);
    } else {
      for (let k = 0; k < run; k++) parts.push(Buffer.from([B, G, R, A]));
    }
  }
  return Buffer.concat(parts);
}

// ---- round-trip test ----
const MINRUN = parseInt(process.argv[3] || '2', 10);
let allOk = true, totalOrig = 0, totalRe = 0, bad = 0;
const report = [];
for (let i = 0; i < index.length; i++) {
  const e = index[i];
  if (e.size === 0) { report.push(`#${i} empty`); continue; }
  const d = decodeImg(e);
  if (d.n !== d.total) { report.push(`#${i} DECODE INCOMPLETE ${d.n}/${d.total}`); allOk = false; bad++; continue; }
  const re = encodeImg(d.magic, d.w, d.h, d.pair, d.px, MINRUN);
  const orig = b.slice(binStart + e.off, binStart + e.off + e.size);
  const same = re.length === orig.length && re.equals(orig);
  totalOrig += orig.length; totalRe += re.length;
  if (!same) {
    allOk = false; bad++;
    let firstDiff = -1;
    for (let k = 0; k < Math.min(re.length, orig.length); k++) if (re[k] !== orig[k]) { firstDiff = k; break; }
    if (firstDiff === -1) firstDiff = `len(${orig.length} vs ${re.length})`;
    report.push(`#${i} ${d.w}x${d.h} pair=${d.pair} orig=${orig.length} re=${re.length} firstDiff@${firstDiff}`);
  }
}
console.log(`minRun=${MINRUN}  mismatches: ${bad}`);
if (report.length) console.log(report.slice(0, 25).join('\n'));
console.log(`byte-identical: ${allOk}`);
console.log(`original image bytes: ${totalOrig}, re-encoded: ${totalRe}`);
