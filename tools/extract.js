const fs = require('fs');
const zlib = require('zlib');
const src = process.argv[2], outDir = process.argv[3];
const b = fs.readFileSync(src);

const header = b.readUInt16LE(0), xmllen = b.readUInt16LE(2);
const indexlen = b.readUInt32LE(4), binlen = b.readUInt32LE(8);
console.log(`header=${header} xmllen=${xmllen} indexlen=${indexlen} binlen=${binlen} blank=${b.readUInt32LE(12)}`);
console.log(`file=${b.length} expected=${16 + xmllen + indexlen + binlen} match=${16 + xmllen + indexlen + binlen === b.length}`);

const xmlStart = 16, indexStart = xmlStart + xmllen, binStart = indexStart + indexlen;
fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(`${outDir}/scene.bin`, b.slice(xmlStart, indexStart));
const index = [];
for (let p = indexStart; p + 8 <= binStart; p += 8) index.push({ off: b.readUInt32LE(p), size: b.readUInt32LE(p + 4) });
console.log(`index entries: ${index.length}`);
fs.writeFileSync(`${outDir}/gui.bin`, b.slice(binStart));

function crc32(buf) {
  let c, t = crc32.t;
  if (!t) { t = crc32.t = []; for (let n = 0; n < 256; n++) { c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } }
  c = 0xffffffff; for (let i = 0; i < buf.length; i++) c = t[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const l = Buffer.alloc(4); l.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const c = Buffer.alloc(4); c.writeUInt32BE(crc32(td));
  return Buffer.concat([l, td, c]);
}
function writePNG(path, w, h, rgba) {
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 6;
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) rgba.copy(raw, y * (w * 4 + 1) + 1, y * w * 4, (y + 1) * w * 4);
  fs.writeFileSync(path, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
}

const manifest = [];
index.forEach((e, i) => {
  if (e.size === 0) { manifest.push({ i, ...e, empty: true }); return; }
  const s = binStart + e.off;
  if (s + 8 > b.length) { manifest.push({ i, ...e, err: 'oob' }); return; }
  const ihdr = b.readUInt32LE(s), w = b.readUInt16LE(s + 4), h = b.readUInt16LE(s + 6);
  const total = w * h;
  let p = s + 8, units = (e.size - 8) / 4, u = 0, n = 0;
  const px = [];
  while (u < units && n < total) {
    const bl = b[p], g = b[p + 1], r = b[p + 2], a = b[p + 3];
    if (bl === 137 && g === 103 && r === 69 && a === 35) {
      const nb = b[p + 4], ng = b[p + 5], nr = b[p + 6], na = b[p + 7];
      const cnt = b.readUInt32LE(p + 8);
      for (let k = 0; k < cnt && n < total; k++) px.push((na << 24) | (nr << 16) | (ng << 8) | nb);
      n += cnt; p += 12; u += 3;
    } else { px.push((a << 24) | (r << 16) | (g << 8) | bl); n++; p += 4; u += 1; }
  }
  const ok = (n === total) && (u === units);
  if (w > 0 && h > 0 && w < 2000 && h < 2000 && n === total) {
    const rgba = Buffer.alloc(total * 4);
    for (let k = 0; k < total; k++) { const v = px[k]; rgba[k * 4] = v & 0xff; rgba[k * 4 + 1] = (v >> 8) & 0xff; rgba[k * 4 + 2] = (v >> 16) & 0xff; rgba[k * 4 + 3] = (v >>> 24); }
    writePNG(`${outDir}/A100_${String(i + 1).padStart(3, '0')}.png`, w, h, rgba);
  }
  manifest.push({ i, idx: i + 1, off: e.off, size: e.size, ihdr: ihdr.toString(16), w, h, pxEmitted: n, unitsUsed: u, unitsTotal: units, ok });
});

console.log('\nidx    off    size   ihdr      w x h     px     units      ok');
manifest.forEach(m => {
  if (m.empty) { console.log(`#${String(m.i).padStart(3)}  (size 0, empty)`); return; }
  console.log(`#${String(m.i).padStart(3)} ${String(m.off).padStart(6)} ${String(m.size).padStart(6)}   ${m.ihdr}  ${String(m.w).padStart(4)}x${String(m.h).padStart(4)} ${String(m.pxEmitted).padStart(7)} ${String(m.unitsUsed)}/${m.unitsTotal}   ${m.ok ? 'OK' : 'MISMATCH'}${m.err ? ' ' + m.err : ''}`);
});
fs.writeFileSync(`${outDir}/manifest.json`, JSON.stringify(manifest, null, 1));
const good = manifest.filter(m => m.ok).length;
console.log(`\n${good}/${manifest.length} images decoded cleanly -> PNG in ${outDir}`);
