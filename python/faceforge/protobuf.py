"""Minimal protobuf wire codec for the watch-face scene graph.

Wire types 0 (varint) and 2 (length-delimited) cover the whole 25-face corpus.
Field order, duplicates and present-but-zero-length fields are preserved, so
parse -> serialize is byte-exact. This is a wire codec, not a schema.
"""

MAX_FIELD = 4096


class ProtobufError(Exception):
    pass


class Node:
    __slots__ = ("field", "wire", "value", "_nodes")

    def __init__(self, field, wire, value):
        self.field = field
        self.wire = wire
        self.value = value
        self._nodes = None


def read_varint(buf, pos):
    value = 0
    shift = 0
    at = pos
    for _ in range(10):
        if at >= len(buf):
            raise ProtobufError(f"truncated varint at byte {pos}")
        b = buf[at]
        at += 1
        value |= (b & 0x7F) << shift
        if not b & 0x80:
            return value, at
        shift += 7
    raise ProtobufError(f"varint longer than 10 bytes at byte {pos}")


def write_varint(value):
    v = int(value)
    if v < 0:
        v &= 0xFFFFFFFFFFFFFFFF
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            b |= 0x80
        out.append(b)
        if not v:
            return bytes(out)


def parse(buf):
    nodes = []
    pos = 0
    while pos < len(buf):
        key, pos = read_varint(buf, pos)
        field = key >> 3
        wire = key & 7
        if field == 0 or field > MAX_FIELD:
            raise ProtobufError(f"bad field {field} at byte {pos}")
        if wire == 0:
            v, pos = read_varint(buf, pos)
            nodes.append(Node(field, wire, v))
        elif wire == 2:
            length, pos = read_varint(buf, pos)
            if pos + length > len(buf):
                raise ProtobufError(f"field {field} overruns buffer")
            nodes.append(Node(field, wire, bytes(buf[pos:pos + length])))
            pos += length
        elif wire in (1, 5):
            n = 8 if wire == 1 else 4
            if pos + n > len(buf):
                raise ProtobufError(f"fixed field {field} overruns buffer")
            nodes.append(Node(field, wire, bytes(buf[pos:pos + n])))
            pos += n
        else:
            raise ProtobufError(f"unsupported wire type {wire} (field {field})")
    return nodes


def serialize(nodes):
    parts = []
    for node in nodes:
        parts.append(write_varint((node.field << 3) | node.wire))
        if node.wire == 0:
            parts.append(write_varint(node.value))
        elif node.wire == 2:
            parts.append(write_varint(len(node.value)))
            parts.append(node.value)
        else:
            parts.append(node.value)
    return b"".join(parts)


def try_parse(buf):
    try:
        return parse(buf)
    except ProtobufError:
        return None


def is_printable(buf):
    if len(buf) == 0:
        return False
    return all(32 <= b <= 126 for b in buf)


def get_field(nodes, field):
    return next((n for n in nodes if n.field == field), None)


def get_all(nodes, field):
    return [n for n in nodes if n.field == field]


def classify(node):
    """A payload is a string, a sub-message, or opaque bytes."""
    buf = node.value
    if is_printable(buf):
        return {"kind": "string", "text": buf.decode("latin-1")}
    if len(buf) == 0:
        return {"kind": "message", "nodes": []}
    sub = try_parse(buf)
    if sub is not None and serialize(sub) == buf:
        return {"kind": "message", "nodes": sub}
    return {"kind": "bytes"}


def num(value):
    return int(value)
