const fs = require('fs');
const zlib = require('zlib');
const path = require('path');

const stage = 'C:\\Users\\Home\\AppData\\Local\\Temp\\opencode\\hwt_work\\build\\stage';
const outFile = 'C:\\Users\\Home\\AppData\\Local\\Temp\\opencode\\hwt_work\\build\\beloved.hwt';

// forward-slash names, in the same order as the original .hwt
const entries = [
  ['com.huawei.watchface', path.join(stage, 'com.huawei.watchface')],
  ['description.xml', path.join(stage, 'description.xml')],
  ['preview/cover.jpg', path.join(stage, 'preview', 'cover.jpg')],
  ['preview/icon_small.jpg', path.join(stage, 'preview', 'icon_small.jpg')],
];

function crc32(buf) {
  let c, t = crc32.t;
  if (!t) { t = crc32.t = []; for (let n = 0; n < 256; n++) { c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } }
  c = 0xffffffff; for (let i = 0; i < buf.length; i++) c = t[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

// fixed DOS timestamp (2024-01-01 00:00:00) so builds are reproducible
const DOS_TIME = 0, DOS_DATE = ((2024 - 1980) << 9) | (1 << 5) | 1;

const locals = [], central = [];
let offset = 0;
for (const [name, file] of entries) {
  const data = fs.readFileSync(file);
  const comp = zlib.deflateRawSync(data, { level: 9 });
  const nameBuf = Buffer.from(name, 'utf8');
  const crc = crc32(data);

  const lh = Buffer.alloc(30);
  lh.writeUInt32LE(0x04034b50, 0);
  lh.writeUInt16LE(20, 4);        // version needed
  lh.writeUInt16LE(0, 6);         // flags
  lh.writeUInt16LE(8, 8);         // method = deflate
  lh.writeUInt16LE(DOS_TIME, 10);
  lh.writeUInt16LE(DOS_DATE, 12);
  lh.writeUInt32LE(crc, 14);
  lh.writeUInt32LE(comp.length, 18);
  lh.writeUInt32LE(data.length, 22);
  lh.writeUInt16LE(nameBuf.length, 26);
  lh.writeUInt16LE(0, 28);
  locals.push(lh, nameBuf, comp);

  const ch = Buffer.alloc(46);
  ch.writeUInt32LE(0x02014b50, 0);
  ch.writeUInt16LE(20, 4);        // version made by
  ch.writeUInt16LE(20, 6);        // version needed
  ch.writeUInt16LE(0, 8);
  ch.writeUInt16LE(8, 10);
  ch.writeUInt16LE(DOS_TIME, 12);
  ch.writeUInt16LE(DOS_DATE, 14);
  ch.writeUInt32LE(crc, 16);
  ch.writeUInt32LE(comp.length, 20);
  ch.writeUInt32LE(data.length, 24);
  ch.writeUInt16LE(nameBuf.length, 28);
  ch.writeUInt16LE(0, 30);        // extra len
  ch.writeUInt16LE(0, 32);        // comment len
  ch.writeUInt16LE(0, 34);        // disk start
  ch.writeUInt16LE(0, 36);        // internal attrs
  ch.writeUInt32LE(0, 38);        // external attrs
  ch.writeUInt32LE(offset, 42);   // local header offset
  central.push(ch, nameBuf);

  offset += lh.length + nameBuf.length + comp.length;
  console.log(`  ${name.padEnd(24)} ${String(data.length).padStart(7)} -> ${String(comp.length).padStart(7)}`);
}

const cdBuf = Buffer.concat(central);
const eocd = Buffer.alloc(22);
eocd.writeUInt32LE(0x06054b50, 0);
eocd.writeUInt16LE(0, 4);
eocd.writeUInt16LE(0, 6);
eocd.writeUInt16LE(entries.length, 8);
eocd.writeUInt16LE(entries.length, 10);
eocd.writeUInt32LE(cdBuf.length, 12);
eocd.writeUInt32LE(offset, 16);
eocd.writeUInt16LE(0, 20);

const zip = Buffer.concat([...locals, cdBuf, eocd]);
fs.writeFileSync(outFile, zip);

const origPath = 'C:\\Users\\Home\\Documents\\lost+found\\ia19e-623876-e4fe678a13.hwt';
if (fs.existsSync(origPath)) {
  const orig = fs.statSync(origPath).size;
  console.log(`\noriginal .hwt: ${orig} bytes (${(orig / 1024).toFixed(1)} KB)`);
} else {
  console.log('\noriginal .hwt: not present (size comparison skipped)');
}
console.log(`new .hwt     : ${zip.length} bytes (${(zip.length / 1024).toFixed(1)} KB)  -> ${outFile}`);
