"""Small bounded PNG subset for exported game sprites. Ignore ancillary metadata."""
from pathlib import Path
import struct
import zlib

MAGIC = b"\x89PNG\r\n\x1a\n"
LIMIT = 16 * 1024 * 1024


def paeth(a, b, c):
    p = a + b - c
    return min((a, b, c), key=lambda v: abs(p - v))


def load_png(path: Path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("Expected a regular PNG file up to 16 MiB")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT or not data.startswith(MAGIC):
        raise ValueError("Invalid or oversized PNG")
    pos = 8
    compressed = bytearray()
    for index in range(4096):
        if pos + 12 > len(data):
            raise ValueError("Missing PNG chunk")
        size, tag = struct.unpack_from(">I4s", data, pos)
        end = pos + 8 + size
        if end + 4 > len(data) or zlib.crc32(data[pos + 4:end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("Invalid PNG checksum")
        block = data[pos + 8:end]
        pos = end + 4
        if index == 0:
            if tag != b"IHDR" or size != 13:
                raise ValueError("Expected PNG header")
            w, h, depth, mode, comp, filt, interlace = struct.unpack(">IIBBBBB", block)
            if (not 1 <= w <= 8192 or not 1 <= h <= 8192 or w * h > 4194304
                    or depth != 8 or mode not in (2, 6) or comp or filt or interlace):
                raise ValueError("Use 8-bit RGB/RGBA, non-interlaced, at most 4 megapixels")
            channels = 4 if mode == 6 else 3
        elif tag == b"IDAT":
            compressed.extend(block)
        elif tag == b"IEND" and not size and pos == len(data):
            break
        elif tag in (b"tRNS", b"acTL") or not tag[:1].islower():
            raise ValueError("Export a flat RGB or RGBA sprite")
    else:
        raise ValueError("Too many chunks")
    stride = w * channels
    expected = (stride + 1) * h
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(compressed, expected + 1)
    except zlib.error as exc:
        raise ValueError("Invalid PNG data") from exc
    if len(raw) != expected or not decoder.eof or decoder.unused_data:
        raise ValueError("Unexpected decompressed size")
    pixels = bytearray()
    previous = bytearray(stride)
    for offset in range(0, expected, stride + 1):
        method = raw[offset]
        if method > 4:
            raise ValueError("Invalid PNG row filter")
        row = bytearray(raw[offset + 1:offset + 1 + stride])
        if method:
            for i, value in enumerate(row):
                a = row[i - channels] if i >= channels else 0
                b = previous[i]
                c = previous[i - channels] if i >= channels else 0
                predictor = (a if method == 1 else b if method == 2 else
                             (a + b) // 2 if method == 3 else paeth(a, b, c))
                row[i] = (value + predictor) & 255
        previous = row
        if channels == 4:
            pixels.extend(row)
        else:
            rgba = bytearray(b"\xff") * (4 * w)
            for i in range(3):
                rgba[i::4] = row[i::3]
            pixels.extend(rgba)
    return w, h, bytes(pixels), channels == 4


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
