"""com.huawei.watchface container.

    offset 0   16 B   <HHI II: magic, sceneLen, indexLen, blobLen, pad
    +16        sceneLen   protobuf scene graph
    +          indexLen   N * <2I: offset, size  (offsets relative to binStart)
    +          blobLen    RLE image blob

Index entry 0 is a real gallery thumbnail, not addressable from the scene graph:
ids are 1-based and start at "002". serialize() keeps sceneRaw verbatim, so
parse -> serialize is byte-exact.
"""

import struct

from . import image as image_mod

HEADER_SIZE = 16
MAGIC = 0x0002
IMAGE_ID_DIGITS = 3
FIRST_IMAGE_ID = 2


class ContainerError(Exception):
    pass


def image_id(index):
    return str(index + 1).zfill(IMAGE_ID_DIGITS)


def image_index(image_id_value):
    if not isinstance(image_id_value, str) or len(image_id_value) != 3 or not image_id_value.isdigit():
        raise ContainerError(f"image id {image_id_value!r} is not 3 ASCII digits")
    n = int(image_id_value)
    if n < FIRST_IMAGE_ID:
        raise ContainerError(f"image id {image_id_value} is below the first addressable id 002")
    return n - 1


def parse(data):
    if len(data) < HEADER_SIZE:
        raise ContainerError(f"too short: {len(data)} bytes")
    magic, scene_len, index_len, blob_len, pad = struct.unpack_from("<HHIII", data, 0)
    if HEADER_SIZE + scene_len + index_len + blob_len != len(data):
        raise ContainerError(
            f"header arithmetic wrong: 16+{scene_len}+{index_len}+{blob_len} != {len(data)}"
        )
    if index_len % 8 != 0:
        raise ContainerError(f"index length {index_len} is not a multiple of 8")
    scene_raw = bytes(data[HEADER_SIZE:HEADER_SIZE + scene_len])
    index_start = HEADER_SIZE + scene_len
    bin_start = index_start + index_len
    entries = []
    for i in range(index_len // 8):
        offset, size = struct.unpack_from("<II", data, index_start + i * 8)
        entries.append({"offset": offset, "size": size, "thumbnail": i == 0})
    return {
        "magic": magic,
        "pad": pad,
        "sceneRaw": scene_raw,
        "entries": entries,
        "blob": bytes(data[bin_start:bin_start + blob_len]),
        "sceneStart": HEADER_SIZE,
        "indexStart": index_start,
        "binStart": bin_start,
    }


def entry_bytes(container, index):
    entry = container["entries"][index]
    return container["blob"][entry["offset"]:entry["offset"] + entry["size"]]


def decode_entry(container, index):
    return image_mod.decode(entry_bytes(container, index))


def encode_entry(container, index):
    return image_mod.encode(decode_entry(container, index))


def serialize(container):
    index = bytearray(len(container["entries"]) * 8)
    for i, entry in enumerate(container["entries"]):
        if entry["offset"] > 0xFFFFFFFF or entry["size"] > 0xFFFFFFFF:
            raise ContainerError(f"index entry {i} does not fit u32")
        struct.pack_into("<II", index, i * 8, entry["offset"], entry["size"])
    scene = container["sceneRaw"]
    blob = container["blob"]
    header = struct.pack("<HHIII", container["magic"], len(scene), len(index), len(blob),
                         container["pad"])
    return header + scene + bytes(index) + blob


def append_image(container, encoded):
    offset = len(container["blob"])
    container["blob"] = container["blob"] + encoded
    container["entries"].append({"offset": offset, "size": len(encoded), "thumbnail": False})
    return len(container["entries"]) - 1
