// RLE image codec for the image blob.
//
// One blob entry: u32 magic, u16 width, u16 height, then BGRA pixels.
//   magic 0x88882345 = normal
//   magic 0xf5652345 = horizontal-pair (one stored unit = 2 pixels; data w/2 x h)
// A run of >= min_run identical pixels is stored as
//   89 67 45 23 | B G R A | u32le count
// A literal pixel equal to 0x23456789 must always be escaped.
// min_run is not stored; decode recovers it by trial re-encode (2, 3 or 4).

export const MAGIC_NORMAL = 0x88882345;
export const MAGIC_PAIR = 0xf5652345;
export const ESCAPE_MARKER = Buffer.from([0x89, 0x67, 0x45, 0x23]);
export const ESCAPE_PIXEL = 0x23456789;
export const MIN_RUN_CANDIDATES = [2, 3, 4];
export const DEFAULT_MIN_RUN = 2;
export const MAX_IMAGE_PIXELS = 1 << 20;

export class ImageError extends Error {}

export function decode(data) {
  if (data.length < 8) throw new ImageError(`image entry truncated: ${data.length} bytes`);
  const magic = data.readUInt32LE(0);
  const width = data.readUInt16LE(4);
  const height = data.readUInt16LE(6);
  const total = width * height;
  if (total > MAX_IMAGE_PIXELS) {
    throw new ImageError(`image ${width}x${height} exceeds ${MAX_IMAGE_PIXELS} pixel cap`);
  }
  const pair = magic === MAGIC_PAIR;
  const pixels = Buffer.alloc(total * 4);
  const units = Math.floor((data.length - 8) / 4);
  let pos = 8;
  let used = 0;
  let n = 0;
  const put = (b, g, r, a) => {
    for (let k = 0; k < (pair ? 2 : 1); k++) {
      if (n >= total) return;
      pixels[n * 4] = r;
      pixels[n * 4 + 1] = g;
      pixels[n * 4 + 2] = b;
      pixels[n * 4 + 3] = a;
      n++;
    }
  };
  while (used < units && n < total) {
    if (data.subarray(pos, pos + 4).equals(ESCAPE_MARKER)) {
      if (pos + 12 > data.length) throw new ImageError("truncated RLE escape");
      const b = data[pos + 4];
      const g = data[pos + 5];
      const r = data[pos + 6];
      const a = data[pos + 7];
      const count = data.readUInt32LE(pos + 8);
      for (let k = 0; k < count && n < total; k++) put(b, g, r, a);
      pos += 12;
      used += 3;
    } else {
      put(data[pos], data[pos + 1], data[pos + 2], data[pos + 3]);
      pos += 4;
      used += 1;
    }
  }
  if (n !== total) throw new ImageError(`incomplete image ${width}x${height}: ${n}/${total}`);
  if (used !== units) throw new ImageError(`trailing data in image ${width}x${height}`);
  const img = { magic, width, height, pixels, minRun: DEFAULT_MIN_RUN };
  img.minRun = inferMinRun(img, data);
  return img;
}

export function pixelValue(pixels, off) {
  return (
    pixels[off + 2] | (pixels[off + 1] << 8) | (pixels[off] << 16) | (pixels[off + 3] << 24)
  ) >>> 0;
}

function encodeRaw(image, minRun) {
  const { magic, width, height, pixels } = image;
  const total = width * height;
  if (pixels.length !== total * 4) {
    throw new ImageError(`expected ${total * 4} pixel bytes, got ${pixels.length}`);
  }
  const pair = magic === MAGIC_PAIR;
  const units = pair ? total >> 1 : total;
  const stride = pair ? 8 : 4;
  const parts = [Buffer.alloc(8)];
  parts[0].writeUInt32LE(magic >>> 0, 0);
  parts[0].writeUInt16LE(width, 4);
  parts[0].writeUInt16LE(height, 6);
  let unit = 0;
  while (unit < units) {
    const start = unit * stride;
    const r = pixels[start];
    const g = pixels[start + 1];
    const b = pixels[start + 2];
    const a = pixels[start + 3];
    let run = 1;
    let at = start + stride;
    while (
      at + 4 <= pixels.length &&
      pixels[at] === r &&
      pixels[at + 1] === g &&
      pixels[at + 2] === b &&
      pixels[at + 3] === a
    ) {
      run++;
      at += stride;
    }
    unit += run;
    const loneEscape = run === 1 && pixelValue(pixels, start) === ESCAPE_PIXEL;
    if (run >= minRun || loneEscape) {
      const esc = Buffer.alloc(12);
      ESCAPE_MARKER.copy(esc, 0);
      esc[4] = b;
      esc[5] = g;
      esc[6] = r;
      esc[7] = a;
      esc.writeUInt32LE(run, 8);
      parts.push(esc);
    } else {
      const lit = Buffer.alloc(4 * run);
      for (let k = 0; k < run; k++) {
        lit[k * 4] = b;
        lit[k * 4 + 1] = g;
        lit[k * 4 + 2] = r;
        lit[k * 4 + 3] = a;
      }
      parts.push(lit);
    }
  }
  return Buffer.concat(parts);
}

export function inferMinRun(image, original) {
  for (const candidate of MIN_RUN_CANDIDATES) {
    if (encodeRaw(image, candidate).equals(original)) return candidate;
  }
  throw new ImageError(
    `cannot re-encode ${image.width}x${image.height} at any of ${MIN_RUN_CANDIDATES.join(",")}`,
  );
}

export function encode(image, minRun = image.minRun) {
  return encodeRaw(image, minRun);
}

export function encodePixels(magic, width, height, pixels, minRun = DEFAULT_MIN_RUN) {
  return encodeRaw({ magic, width, height, pixels }, minRun);
}
