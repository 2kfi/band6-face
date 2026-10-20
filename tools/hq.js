const fs = require('fs');
const zlib = require('zlib');
const BUILD = 'C:\\Users\\Home\\AppData\\Local\\Temp\\opencode\\hwt_work\\build';
const CW = 369, CH = 700, DW = 194, DH = 368;

const raw = fs.readFileSync(`${BUILD}\\crop16.raw`);
if (raw.length !== CW * CH * 6) throw new Error(`crop16.raw ${raw.length} != ${CW * CH * 6}`);
// widen 8-bit -> 16-bit working buffer
const src = new Uint16Array(CW * CH * 3);
for (let i = 0, j = 0; i < CW * CH; i++) { src[j++] = raw[i * 6]; src[j++] = raw[i * 6 + 2]; src[j++] = raw[i * 6 + 4]; }

// exact area-average box resample (best anti-aliasing for a ~1.9x downscale)
function resample(dstW, dstH) {
  const out = new Float64Array(dstW * dstH * 3);
  const sx = CW / dstW, sy = CH / dstH;
  for (let y = 0; y < dstH; y++) {
    const y0 = y * sy, y1 = (y + 1) * sy;
    for (let x = 0; x < dstW; x++) {
      const x0 = x * sx, x1 = (x + 1) * sx;
      let r = 0, g = 0, bl = 0, wsum = 0;
      for (let yy = Math.floor(y0); yy < Math.min(CH, Math.ceil(y1)); yy++) {
        const wy = Math.min(y1, yy + 1) - Math.max(y0, yy);
        if (wy <= 0) continue;
        for (let xx = Math.floor(x0); xx < Math.min(CW, Math.ceil(x1)); xx++) {
          const wx = Math.min(x1, xx + 1) - Math.max(x0, xx);
          if (wx <= 0) continue;
          const wgt = wx * wy, si = (yy * CW + xx) * 3;
          r += src[si] * wgt; g += src[si + 1] * wgt; bl += src[si + 2] * wgt; wsum += wgt;
        }
      }
      const di = (y * dstW + x) * 3;
      out[di] = r / wsum; out[di + 1] = g / wsum; out[di + 2] = bl / wsum;
    }
  }
  return out;
}

function blur(src, w, h, radius) {
  const tmp = new Float64Array(src.length), out = new Float64Array(src.length);
  const n = radius * 2 + 1;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) {
    let s = 0;
    for (let k = -radius; k <= radius; k++) { const xx = Math.min(w - 1, Math.max(0, x + k)); s += src[(y * w + xx) * 3 + c]; }
    tmp[(y * w + x) * 3 + c] = s / n;
  }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) {
    let s = 0;
    for (let k = -radius; k <= radius; k++) { const yy = Math.min(h - 1, Math.max(0, y + k)); s += tmp[(yy * w + x) * 3 + c]; }
    out[(y * w + x) * 3 + c] = s / n;
  }
  return out;
}

function toRGBA(f, w, h) {
  const o = Buffer.alloc(w * h * 4);
  for (let i = 0; i < w * h; i++) {
    for (let c = 0; c < 3; c++) o[i * 4 + c] = Math.max(0, Math.min(255, Math.round(f[i * 3 + c])));
    o[i * 4 + 3] = 255;
  }
  return o;
}
function crc32(x){let c,t=crc32.t;if(!t){t=crc32.t=[];for(let n=0;n<256;n++){c=n;for(let k=0;k<8;k++)c=c&1?0xedb88320^(x=0,c)>>>1:c>>>1;t[n]=c>>>0;}}return 0;}
function png(w,h,rgba){ // minimal writer
  const { createHash } = require('crypto');
  const table = (() => { let t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  const crc = buf => { let c = 0xffffffff; for (const x of buf) c = table[(c ^ x) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (ty, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(ty), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 6;
  const r = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) rgba.copy(r, y * (w * 4 + 1) + 1, y * w * 4, (y + 1) * w * 4);
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(r)), chunk('IEND', Buffer.alloc(0))]);
}

const base = resample(DW, DH);
fs.writeFileSync(`${BUILD}\\hq_plain.png`, png(DW, DH, toRGBA(base, DW, DH)));

// mild unsharp mask: crisp up the downscale without haloes
const AMOUNT = parseFloat(process.env.SHARP || '0.55');
const RADIUS = 1;
const bl = blur(base, DW, DH, RADIUS);
const sharp = new Float64Array(base.length);
for (let i = 0; i < base.length; i++) sharp[i] = base[i] + AMOUNT * (base[i] - bl[i]);
const rgba = toRGBA(sharp, DW, DH);
fs.writeFileSync(`${BUILD}\\hq_sharp.png`, png(DW, DH, rgba));
fs.writeFileSync(`${BUILD}\\photo194.rgba`, rgba);
console.log(`resampled ${CW}x${CH} -> ${DW}x${DH} (exact area average)`);
console.log(`unsharp mask: amount=${AMOUNT} radius=${RADIUS}`);
console.log(`wrote hq_plain.png, hq_sharp.png, photo194.rgba (shadow+colon applied separately)`);
