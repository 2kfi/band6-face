"""Minimal ZIP read/write for the .hwt outer container.

Read: central-directory driven, raw inflate for method 8, stored for method 0.
Member order is preserved. Write: hand-rolled local + central headers, deflate
level 9, fixed DOS timestamp, no extra fields, no directory entries — the same
reproducible shape as the proven Node packer. `compressed` on a member is reused
verbatim when present, which lets callers reproduce an existing stream.
"""

import struct
import zlib

LOCAL = 0x04034B50
CENTRAL = 0x02014B50
EOCD = 0x06054B50
DOS_TIME = 0
DOS_DATE = ((2024 - 1980) << 9) | (1 << 5) | 1


class ZipError(Exception):
    pass


def crc32(buf):
    return zlib.crc32(buf) & 0xFFFFFFFF


def read(buf):
    eocd = -1
    start = max(0, len(buf) - 65557)
    for i in range(len(buf) - 22, start - 1, -1):
        if struct.unpack_from("<I", buf, i)[0] == EOCD:
            eocd = i
            break
    if eocd < 0:
        raise ZipError("no end-of-central-directory record")
    count = struct.unpack_from("<H", buf, eocd + 10)[0]
    cd_offset = struct.unpack_from("<I", buf, eocd + 16)[0]
    members = []
    pos = cd_offset
    for i in range(count):
        if struct.unpack_from("<I", buf, pos)[0] != CENTRAL:
            raise ZipError(f"bad central header {i}")
        version_made_by = struct.unpack_from("<H", buf, pos + 4)[0]
        flags = struct.unpack_from("<H", buf, pos + 8)[0]
        method = struct.unpack_from("<H", buf, pos + 10)[0]
        crc = struct.unpack_from("<I", buf, pos + 16)[0]
        comp_size = struct.unpack_from("<I", buf, pos + 20)[0]
        uncomp_size = struct.unpack_from("<I", buf, pos + 24)[0]
        name_len = struct.unpack_from("<H", buf, pos + 28)[0]
        extra_len = struct.unpack_from("<H", buf, pos + 30)[0]
        comment_len = struct.unpack_from("<H", buf, pos + 32)[0]
        local_offset = struct.unpack_from("<I", buf, pos + 42)[0]
        name = bytes(buf[pos + 46:pos + 46 + name_len]).decode("latin-1")
        pos += 46 + name_len + extra_len + comment_len
        if struct.unpack_from("<I", buf, local_offset)[0] != LOCAL:
            raise ZipError(f"bad local header for {name}")
        local_name_len = struct.unpack_from("<H", buf, local_offset + 26)[0]
        local_extra_len = struct.unpack_from("<H", buf, local_offset + 28)[0]
        data_start = local_offset + 30 + local_name_len + local_extra_len
        compressed = bytes(buf[data_start:data_start + comp_size])
        if method == 0:
            data = compressed
        elif method == 8:
            data = zlib.decompress(compressed, -15)
        else:
            raise ZipError(f"unsupported method {method} for {name}")
        members.append({
            "name": name, "data": data, "compressed": compressed, "method": method,
            "crc": crc, "compSize": comp_size, "uncompSize": uncomp_size,
            "flags": flags, "versionMadeBy": version_made_by, "localOffset": local_offset,
        })
    return members


def write(members, deflate_level=9):
    locals_ = []
    centrals = []
    offset = 0
    for member in members:
        name = member["name"].encode("latin-1")
        data = member.get("data", b"")
        method = member.get("method", 8)
        if member.get("compressed") and method == 8:
            compressed = member["compressed"]
        elif method == 0:
            compressed = data
        else:
            compressor = zlib.compressobj(deflate_level, zlib.DEFLATED, -15, 8, 0)
            compressed = compressor.compress(data) + compressor.flush()
        crc = member.get("crc", crc32(data))
        local = struct.pack("<IHHHHHIIIHH", LOCAL, 20, 0, method, DOS_TIME, DOS_DATE,
                            crc, len(compressed), len(data), len(name), 0)
        locals_.extend([local, name, compressed])
        central = struct.pack("<IHHHHHHIIIHHHHHII", CENTRAL, member.get("versionMadeBy", 20), 20,
                              0, method, DOS_TIME, DOS_DATE, crc, len(compressed), len(data),
                              len(name), 0, 0, 0, 0, 0, offset)
        centrals.extend([central, name])
        offset += 30 + len(name) + len(compressed)
    cd = b"".join(centrals)
    eocd = struct.pack("<IHHHHIIH", EOCD, 0, 0, len(members), len(members), len(cd), offset, 0)
    return b"".join(locals_) + cd + eocd


def member(members, name):
    return next((m for m in members if m["name"] == name), None)
