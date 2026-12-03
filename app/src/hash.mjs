// The optional `hashCode` member: four uppercase-hex SHA-256 digests separated
// by commas. Digest 0..2 are sha256(description.xml), sha256(com.huawei.watchface)
// and sha256(ability.xml). Digest 3 is unexplained and preserved verbatim.

import crypto from "node:crypto";

export const HASH_MEMBER = "hashCode";

export function sha256(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex").toUpperCase();
}

export function parse(text) {
  const parts = text.trim().split(",").map((s) => s.trim());
  return parts.length === 4 && parts.every((p) => /^[0-9A-F]{64}$/.test(p)) ? parts : null;
}

export function recompute(members, digest3) {
  const byName = (name) => members.find((m) => m.name === name)?.data ?? Buffer.alloc(0);
  return [
    sha256(byName("description.xml")),
    sha256(byName("com.huawei.watchface")),
    sha256(byName("ability.xml")),
    digest3,
  ].join(",");
}

export function status(members) {
  const member = members.find((m) => m.name === HASH_MEMBER);
  if (!member) return { present: false };
  const digests = parse(member.data.toString("latin1"));
  if (!digests) return { present: true, valid: false };
  const expected = [sha256(members.find((m) => m.name === "description.xml")?.data ?? Buffer.alloc(0)), sha256(members.find((m) => m.name === "com.huawei.watchface")?.data ?? Buffer.alloc(0)), sha256(members.find((m) => m.name === "ability.xml")?.data ?? Buffer.alloc(0))];
  return {
    present: true,
    valid: true,
    digests,
    match: digests.slice(0, 3).map((d, i) => d === expected[i]),
    digest3: digests[3],
  };
}
