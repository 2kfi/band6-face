const fs = require('fs');
const b = fs.readFileSync(process.argv[2]);
const xmllen = b.readUInt16LE(2);
const sg = b.slice(16, 16 + xmllen);

function readVarint(buf, pos) {
  let r = 0, s = 0, p = pos;
  while (p < buf.length) { const by = buf[p++]; r += (by & 0x7f) * Math.pow(2, s); if ((by & 0x80) === 0) break; s += 7; if (s > 63) break; }
  return [r, p];
}
function isPrintable(buf) {
  if (buf.length === 0) return false;
  for (const c of buf) if (c < 32 || c > 126) return false;
  return true;
}
// packed varints
function packedVarints(buf) {
  const out = []; let p = 0;
  while (p < buf.length) { let v; [v, p] = readVarint(buf, p); out.push(v); }
  return out;
}
function packedFloats(buf) {
  const out = []; for (let i = 0; i + 4 <= buf.length; i += 4) out.push(buf.readFloatLE(i)); return out;
}

function walk(buf, depth, path) {
  let pos = 0;
  while (pos < buf.length) {
    const st = pos;
    let key; [key, pos] = readVarint(buf, pos);
    if (key === null) { console.log(`${'  '.repeat(depth)}!! bad key @${st}`); return; }
    const f = key >>> 3, w = key & 7;
    const pad = '  '.repeat(depth);
    if (w === 0) { let v; [v, pos] = readVarint(buf, pos); console.log(`${pad}f${f} = ${v}${v > 1000 ? ` (0x${v.toString(16)})` : ''}`); }
    else if (w === 1) { const v = buf.readDoubleLE(pos); pos += 8; console.log(`${pad}f${f} = ${v} (fixed64/double)`); }
    else if (w === 5) { const v = buf.readFloatLE(pos); pos += 4; console.log(`${pad}f${f} = ${v} (fixed32/float)`); }
    else if (w === 2) {
      let len; [len, pos] = readVarint(buf, pos);
      if (pos + len > buf.length) { console.log(`${pad}f${f} LEN ${len} OVERRUN`); return; }
      const sub = buf.slice(pos, pos + len);
      if (isPrintable(sub)) console.log(`${pad}f${f} = "${sub.toString('latin1')}"`);
      else {
        const sub2 = sub;
        let p2 = 0, good = true, nf = 0;
        while (p2 < sub2.length) {
          let k2; [k2, p2] = readVarint(sub2, p2);
          const f2 = k2 >>> 3, w2 = k2 & 7;
          if (f2 === 0 || f2 > 4096) { good = false; break; }
          if (w2 === 0) { [, p2] = readVarint(sub2, p2); }
          else if (w2 === 1) p2 += 8;
          else if (w2 === 5) p2 += 4;
          else if (w2 === 2) { let l2; [l2, p2] = readVarint(sub2, p2); p2 += l2; }
          else { good = false; break; }
          if (p2 > sub2.length) { good = false; break; }
          nf++;
        }
        if (good && nf > 0) {
          console.log(`${pad}f${f} {`);
          walk(sub, depth + 1, path + '.' + f);
          console.log(`${pad}}`);
        } else {
          const pv = packedVarints(sub);
          if (pv.length > 1) console.log(`${pad}f${f} = [packed varints: ${pv.join(', ')}]`);
          else {
            const nz = sub.reduce((a, c) => a + (c !== 0 ? 1 : 0), 0);
            console.log(`${pad}f${f} = bytes[${len}] (${nz} non-zero) ${[...sub.slice(0, 24)].map(c => c.toString(16).padStart(2, '0')).join(' ')}${sub.length > 24 ? ' ...' : ''}`);
          }
        }
      }
      pos += len;
    }
    else { console.log(`${pad}!! wire ${w} @${st}`); return; }
  }
}
console.log(`scene graph: ${xmllen} bytes\n`);
walk(sg, 0, '');
