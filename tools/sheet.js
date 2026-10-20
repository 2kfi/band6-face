const fs = require('fs');
const zlib = require('zlib');
const dir = process.argv[2], outFile = process.argv[3];
const man = JSON.parse(fs.readFileSync(`${dir}/manifest.json`, 'utf8')).filter(m => !m.empty && m.w > 0 && m.ok !== undefined);

// re-decode each image into raw rgba
const src = process.argv[4];
const b = fs.readFileSync(src);
const xmllen = b.readUInt16LE(2), indexlen = b.readUInt32LE(4);
const indexStart = 16 + xmllen, binStart = indexStart + indexlen;
const index = [];
for (let p = indexStart; p + 8 <= binStart; p += 8) index.push({ off: b.readUInt32LE(p), size: b.readUInt32LE(p + 4) });

function decode(e, maxPx) {
  const s = binStart + e.off;
  const w = b.readUInt16LE(s + 4), h = b.readUInt16LE(s + 6);
  const total = w * h, want = Math.min(total, maxPx || total);
  let p = s + 8, units = (e.size - 8) / 4, u = 0, n = 0;
  const px = Buffer.alloc(total * 4);
  while (u < units && n < want) {
    const bl = b[p], g = b[p + 1], r = b[p + 2], a = b[p + 3];
    if (bl === 137 && g === 103 && r === 69 && a === 35) {
      const nb = b[p + 4], ng = b[p + 5], nr = b[p + 6], na = b[p + 7];
      const cnt = b.readUInt32LE(p + 8);
      for (let k = 0; k < cnt && n < want; k++) { px[n * 4] = nb; px[n * 4 + 1] = ng; px[n * 4 + 2] = nr; px[n * 4 + 3] = na; n++; }
      p += 12; u += 3;
    } else { px[n * 4] = bl; px[n * 4 + 1] = g; px[n * 4 + 2] = r; px[n * 4 + 3] = a; n++; p += 4; u += 1; }
  }
  return { w, h, px, n };
}

// contact sheet: cell 100x100, scale to fit, checkerboard behind
const COLS = 10, CELL = 104, PAD = 4;
const rows = Math.ceil(man.length / COLS);
const W = COLS * CELL, H = rows * CELL;
const canvas = Buffer.alloc(W * H * 4);
for (let i = 0; i < W * H; i++) { const c = (((i / 1 | 0) % 2 + ((i / W | 0) % 2)) % 2) ? 60 : 40; canvas[i * 4] = c; canvas[i * 4 + 1] = c; canvas[i * 4 + 2] = c; canvas[i * 4 + 3] = 255; }

man.forEach((m, k) => {
  const d = decode(index[m.i], 40000);
  const cx = (k % COLS) * CELL + PAD, cy = Math.floor(k / COLS) * CELL + PAD;
  const avail = CELL - PAD * 2;
  const sc = Math.min(avail / d.w, avail / d.h, 3);
  const dw = Math.max(1, Math.round(d.w * sc)), dh = Math.max(1, Math.round(d.h * sc));
  const ox = cx + ((avail - dw) >> 1), oy = cy + ((avail - dh) >> 1);
  for (let y = 0; y < dh; y++) for (let x = 0; x < dw; x++) {
    const sx = Math.min(d.w - 1, Math.floor(x / sc)), sy = Math.min(d.h - 1, Math.floor(y / sc));
    const si = (sy * d.w + sx) * 4;
    const a = d.px[si + 3] / 255;
    const di = ((oy + y) * W + (ox + x)) * 4;
    for (let c = 0; c < 3; c++) canvas[di + c] = Math.round(d.px[si + c] * a + canvas[di + c] * (1 - a));
    canvas[di + 3] = 255;
  }
});

function crc32(buf) { let c, t = crc32.t; if (!t) { t = crc32.t = []; for (let n = 0; n < 256; n++) { c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } } c = 0xffffffff; for (let i = 0; i < buf.length; i++) c = t[(c ^ buf[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }
function chunk(type, data) { const l = Buffer.alloc(4); l.writeUInt32BE(data.length); const td = Buffer.concat([Buffer.from(type, 'ascii'), data]); const c = Buffer.alloc(4); c.writeUInt32BE(crc32(td)); return Buffer.concat([l, td, c]); }
const ih = Buffer.alloc(13); ih.writeUInt32BE(W, 0); ih.writeUInt32BE(H, 4); ih[8] = 8; ih[9] = 6;
const raw = Buffer.alloc((W * 4 + 1) * H);
for (let y = 0; y < H; y++) canvas.copy(raw, y * (W * 4 + 1) + 1, y * W * 4, (y + 1) * W * 4);
fs.writeFileSync(outFile, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
console.log(`contact sheet ${W}x${H}, ${man.length} images -> ${outFile}`);
console.log('order (index: wxh):');
console.log(man.map((m, k) => `${k}:${m.w}x${m.h}`).join('  '));
