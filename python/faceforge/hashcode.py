"""The optional ``hashCode`` member: four uppercase-hex SHA-256 digests.

Digest 0..2 are sha256(description.xml), sha256(com.huawei.watchface) and
sha256(ability.xml). Digest 3 is unexplained and preserved verbatim.
"""

import hashlib
import re

HASH_MEMBER = "hashCode"
_HEX64 = re.compile(r"^[0-9A-F]{64}$")


def sha256(buf):
    return hashlib.sha256(buf).hexdigest().upper()


def parse(text):
    parts = [part.strip() for part in text.strip().split(",")]
    return parts if len(parts) == 4 and all(_HEX64.match(part) for part in parts) else None


def recompute(members, digest3):
    def by_name(name):
        member = next((m for m in members if m["name"] == name), None)
        return member["data"] if member else b""

    return ",".join([sha256(by_name("description.xml")), sha256(by_name("com.huawei.watchface")),
                     sha256(by_name("ability.xml")), digest3])


def status(members):
    member = next((m for m in members if m["name"] == HASH_MEMBER), None)
    if not member:
        return {"present": False}
    digests = parse(member["data"].decode("latin-1"))
    if not digests:
        return {"present": True, "valid": False}
    expected = [
        sha256((next((m for m in members if m["name"] == "description.xml"), None) or {"data": b""})["data"]),
        sha256((next((m for m in members if m["name"] == "com.huawei.watchface"), None) or {"data": b""})["data"]),
        sha256((next((m for m in members if m["name"] == "ability.xml"), None) or {"data": b""})["data"]),
    ]
    return {
        "present": True,
        "valid": True,
        "digests": digests,
        "match": [digests[i] == expected[i] for i in range(3)],
        "digest3": digests[3],
    }
