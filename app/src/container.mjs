// com.huawei.watchface container.
//
//   offset 0   16 B   <2H3L: magic, sceneLen, indexLen, blobLen, pad
//   +16        sceneLen   protobuf scene graph
//   +          indexLen   N * <2L: offset, size  (offsets relative to binStart)
//   +          blobLen    RLE image blob
//
// Index entry 0 is a real 126x238 gallery thumbnail, not addressable from the
// scene graph: ids are 1-based and start at "002". `serialize()` keeps sceneRaw
// verbatim, so parse -> serialize is byte-exact (verified 25/25).

import { decode as decodeImage, encode as encodeImage } from "./image.mjs";

export const HEADER_SIZE = 16;
export const MAGIC = 0x0002;
export const IMAGE_ID_DIGITS = 3;
export const FIRST_IMAGE_ID = 2;

export class ContainerError extends Error {}

export function imageId(index) {
  return String(index + 1).padStart(IMAGE_ID_DIGITS, "0");
}

export function imageIndex(id) {
  if (typeof id !== "string" || !/^\d{3}$/.test(id)) {
    throw new ContainerError(`image id ${JSON.stringify(id)} is not 3 ASCII digits`);
  }
  const n = Number(id);
  if (n < FIRST_IMAGE_ID) {
    throw new ContainerError(`image id ${id} is below the first addressable id 002`);
  }
  return n - 1;
}

export function parse(data) {
  if (data.length < HEADER_SIZE) throw new ContainerError(`too short: ${data.length} bytes`);
  const magic = data.readUInt16LE(0);
  const sceneLen = data.readUInt16LE(2);
  const indexLen = data.readUInt32LE(4);
  const blobLen = data.readUInt32LE(8);
  const pad = data.readUInt32LE(12);
  if (HEADER_SIZE + sceneLen + indexLen + blobLen !== data.length) {
    throw new ContainerError(
      `header arithmetic wrong: 16+${sceneLen}+${indexLen}+${blobLen} != ${data.length}`,
    );
  }
  if (indexLen % 8 !== 0) throw new ContainerError(`index length ${indexLen} is not a multiple of 8`);
  const sceneRaw = data.subarray(HEADER_SIZE, HEADER_SIZE + sceneLen);
  const indexStart = HEADER_SIZE + sceneLen;
  const binStart = indexStart + indexLen;
  const entries = [];
  for (let i = 0; i < indexLen / 8; i++) {
    const offset = data.readUInt32LE(indexStart + i * 8);
    const size = data.readUInt32LE(indexStart + i * 8 + 4);
    entries.push({ offset, size, thumbnail: i === 0 });
  }
  return {
    magic,
    pad,
    sceneRaw,
    entries,
    blob: data.subarray(binStart, binStart + blobLen),
    sceneStart: HEADER_SIZE,
    indexStart,
    binStart,
  };
}

export function entryBytes(container, index) {
  const e = container.entries[index];
  return container.blob.subarray(e.offset, e.offset + e.size);
}

export function decodeEntry(container, index) {
  return decodeImage(entryBytes(container, index));
}

export function encodeEntry(container, index) {
  return encodeImage(decodeEntry(container, index));
}

export function serialize(container) {
  const index = Buffer.alloc(container.entries.length * 8);
  container.entries.forEach((e, i) => {
    if (e.offset > 0xffffffff || e.size > 0xffffffff) {
      throw new ContainerError(`index entry ${i} does not fit u32`);
    }
    index.writeUInt32LE(e.offset, i * 8);
    index.writeUInt32LE(e.size, i * 8 + 4);
  });
  const header = Buffer.alloc(HEADER_SIZE);
  header.writeUInt16LE(container.magic, 0);
  header.writeUInt16LE(container.sceneRaw.length, 2);
  header.writeUInt32LE(index.length, 4);
  header.writeUInt32LE(container.blob.length, 8);
  header.writeUInt32LE(container.pad, 12);
  return Buffer.concat([header, container.sceneRaw, index, container.blob]);
}

// Append an encoded image entry; returns its 0-based blob index.
export function appendImage(container, encoded) {
  const offset = container.blob.length;
  container.blob = Buffer.concat([container.blob, encoded]);
  container.entries.push({ offset, size: encoded.length, thumbnail: false });
  return container.entries.length - 1;
}
