// Minimal protobuf wire codec for the watch-face scene graph.
//
// Wire types 0 (varint) and 2 (length-delimited) cover the whole 25-face corpus.
// Field order, duplicates and present-but-zero-length fields are preserved, so
// parse -> serialize is byte-exact (verified 25/25). This is a wire codec, not a
// schema: nothing is dropped, sorted or canonicalised.

const MAX_FIELD = 4096;

export class ProtobufError extends Error {}

export function readVarint(buf, pos) {
  let value = 0n;
  let shift = 0n;
  let at = pos;
  for (let i = 0; i < 10; i++) {
    if (at >= buf.length) throw new ProtobufError(`truncated varint at byte ${pos}`);
    const b = buf[at++];
    value |= BigInt(b & 0x7f) << shift;
    if ((b & 0x80) === 0) return [value, at];
    shift += 7n;
  }
  throw new ProtobufError(`varint longer than 10 bytes at byte ${pos}`);
}

export function writeVarint(value) {
  let v = BigInt(value);
  if (v < 0n) v &= 0xffffffffffffffffn;
  const out = [];
  do {
    let b = Number(v & 0x7fn);
    v >>= 7n;
    if (v > 0n) b |= 0x80;
    out.push(b);
  } while (v > 0n);
  return Buffer.from(out);
}

// Nodes: { field, wire, value } where value is BigInt for wire 0 and Buffer for
// wires 1, 2, 5. Buffers are slices (no copy) for speed.
export function parse(buf) {
  const nodes = [];
  let pos = 0;
  while (pos < buf.length) {
    let key;
    [key, pos] = readVarint(buf, pos);
    const field = Number(key >> 3n);
    const wire = Number(key & 7n);
    if (field === 0 || field > MAX_FIELD) {
      throw new ProtobufError(`bad field ${field} at byte ${pos}`);
    }
    if (wire === 0) {
      let v;
      [v, pos] = readVarint(buf, pos);
      nodes.push({ field, wire, value: v });
    } else if (wire === 2) {
      let len;
      [len, pos] = readVarint(buf, pos);
      const n = Number(len);
      if (pos + n > buf.length) throw new ProtobufError(`field ${field} overruns buffer`);
      nodes.push({ field, wire, value: buf.subarray(pos, pos + n) });
      pos += n;
    } else if (wire === 1 || wire === 5) {
      const n = wire === 1 ? 8 : 4;
      if (pos + n > buf.length) throw new ProtobufError(`fixed field ${field} overruns buffer`);
      nodes.push({ field, wire, value: buf.subarray(pos, pos + n) });
      pos += n;
    } else {
      throw new ProtobufError(`unsupported wire type ${wire} (field ${field})`);
    }
  }
  return nodes;
}

export function serialize(nodes) {
  const parts = [];
  for (const node of nodes) {
    parts.push(writeVarint(BigInt((node.field << 3) | node.wire)));
    if (node.wire === 0) parts.push(writeVarint(node.value));
    else if (node.wire === 2) {
      parts.push(writeVarint(BigInt(node.value.length)), node.value);
    } else parts.push(node.value);
  }
  return Buffer.concat(parts);
}

export function tryParse(buf) {
  try {
    return parse(buf);
  } catch {
    return null;
  }
}

export function isPrintable(buf) {
  if (buf.length === 0) return false;
  for (const b of buf) if (b < 32 || b > 126) return false;
  return true;
}

export function getField(nodes, field) {
  return nodes.find((n) => n.field === field);
}

export function getAll(nodes, field) {
  return nodes.filter((n) => n.field === field);
}

// A length-delimited payload is either a string, a sub-message, or opaque bytes.
// This mirrors the heuristic the original Node tool used: printable ASCII is a
// string; otherwise try a full recursive parse; otherwise keep the raw bytes.
export function classify(node) {
  const buf = node.value;
  if (isPrintable(buf)) return { kind: "string", text: buf.toString("latin1") };
  if (buf.length === 0) return { kind: "message", nodes: [] };
  const sub = tryParse(buf);
  if (sub && serialize(sub).equals(buf)) return { kind: "message", nodes: sub };
  return { kind: "bytes" };
}

export function num(value) {
  return typeof value === "bigint" ? Number(value) : value;
}
