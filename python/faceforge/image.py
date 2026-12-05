"""RLE image codec for the .hwt image blob.

One entry: u32 magic, u16 width, u16 height, then BGRA pixels.

    magic 0x88882345 = normal
    magic 0xf5652345 = horizontal pair (one stored unit = 2 pixels; data w/2 x h)

A run of >= min_run identical pixels is stored as
    89 67 45 23 | B G R A | u32le count
A literal pixel equal to 0x23456789 must always be escaped. min_run is not
stored; decode recovers it by trial re-encode (2, 3 or 4).
"""

import struct

MAGIC_NORMAL = 0x88882345
MAGIC_PAIR = 0xF5652345
ESCAPE_MARKER = b"\x89\x67\x45\x23"
ESCAPE_PIXEL = 0x23456789
MIN_RUN_CANDIDATES = (2, 3, 4)
DEFAULT_MIN_RUN = 2
MAX_IMAGE_PIXELS = 1 << 20


class ImageError(Exception):
    pass


def header(data):
    """Dimensions and magic without decoding pixels."""
    if len(data) < 8:
        raise ImageError(f"image entry truncated: {len(data)} bytes")
    magic, width, height = struct.unpack_from("<IHH", data, 0)
    return {"magic": magic, "width": width, "height": height}


def decode(data):
    if len(data) < 8:
        raise ImageError(f"image entry truncated: {len(data)} bytes")
    magic, width, height = struct.unpack_from("<IHH", data, 0)
    total = width * height
    if total > MAX_IMAGE_PIXELS:
        raise ImageError(f"image {width}x{height} exceeds {MAX_IMAGE_PIXELS} pixel cap")
    pair = magic == MAGIC_PAIR
    pixels = bytearray(total * 4)
    units = (len(data) - 8) // 4
    pos = 8
    used = 0
    n = 0

    def put(b, g, r, a):
        nonlocal n
        for _ in range(2 if pair else 1):
            if n >= total:
                return
            pixels[n * 4] = r
            pixels[n * 4 + 1] = g
            pixels[n * 4 + 2] = b
            pixels[n * 4 + 3] = a
            n += 1

    while used < units and n < total:
        if data[pos:pos + 4] == ESCAPE_MARKER:
            if pos + 12 > len(data):
                raise ImageError("truncated RLE escape")
            b, g, r, a, count = struct.unpack_from("<BBBB I", data, pos + 4)
            for _ in range(count):
                if n >= total:
                    break
                put(b, g, r, a)
            pos += 12
            used += 3
        else:
            put(data[pos], data[pos + 1], data[pos + 2], data[pos + 3])
            pos += 4
            used += 1
    if n != total:
        raise ImageError(f"incomplete image {width}x{height}: {n}/{total}")
    if used != units:
        raise ImageError(f"trailing data in image {width}x{height}")
    return {"magic": magic, "width": width, "height": height, "pixels": pixels,
            "minRun": infer_min_run(magic, width, height, pixels, data)}


def pixel_value(pixels, off):
    r, g, b, a = pixels[off], pixels[off + 1], pixels[off + 2], pixels[off + 3]
    return ((a << 24) | (r << 16) | (g << 8) | b) & 0xFFFFFFFF


def encode_raw(magic, width, height, pixels, min_run):
    total = width * height
    if len(pixels) != total * 4:
        raise ImageError(f"expected {total * 4} pixel bytes, got {len(pixels)}")
    pair = magic == MAGIC_PAIR
    units = total >> 1 if pair else total
    stride = 8 if pair else 4
    head = struct.pack("<IHH", magic & 0xFFFFFFFF, width, height)
    parts = [head]
    unit = 0
    while unit < units:
        start = unit * stride
        r, g, b, a = pixels[start], pixels[start + 1], pixels[start + 2], pixels[start + 3]
        run = 1
        at = start + stride
        while (at + 4 <= len(pixels) and pixels[at] == r and pixels[at + 1] == g
               and pixels[at + 2] == b and pixels[at + 3] == a):
            run += 1
            at += stride
        unit += run
        lone_escape = run == 1 and pixel_value(pixels, start) == ESCAPE_PIXEL
        if run >= min_run or lone_escape:
            parts.append(ESCAPE_MARKER + struct.pack("<BBBB I", b, g, r, a, run))
        else:
            lit = bytearray(4 * run)
            for k in range(run):
                lit[k * 4] = b
                lit[k * 4 + 1] = g
                lit[k * 4 + 2] = r
                lit[k * 4 + 3] = a
            parts.append(lit)
    return b"".join(parts)


def infer_min_run(magic, width, height, pixels, original):
    for candidate in MIN_RUN_CANDIDATES:
        if encode_raw(magic, width, height, pixels, candidate) == original:
            return candidate
    raise ImageError(
        f"cannot re-encode {width}x{height} at any of {','.join(map(str, MIN_RUN_CANDIDATES))}"
    )


def encode(image, min_run=None):
    return encode_raw(image["magic"], image["width"], image["height"], image["pixels"],
                      image["minRun"] if min_run is None else min_run)


def encode_pixels(magic, width, height, pixels, min_run=DEFAULT_MIN_RUN):
    return encode_raw(magic, width, height, pixels, min_run)
