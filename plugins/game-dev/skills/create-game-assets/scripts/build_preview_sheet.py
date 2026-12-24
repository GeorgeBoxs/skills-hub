"""Nearest-neighbor contact sheet. Composite onto a checkerboard in argument order."""
import argparse
from pathlib import Path
import struct
import zlib

from sprite_png import MAGIC, chunk, load_png


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--cell-size", type=int, default=192)
    parser.add_argument("--padding", type=int, default=12)
    args = parser.parse_args()
    size = args.cell_size
    if not (1 <= size <= 1024 and 0 <= args.padding <= 128 and
            1 <= args.columns <= 32 and len(args.inputs) <= 128):
        parser.error("Use up to 128 inputs, 32 columns, 1024 px cells and 128 px padding")
    span = size + 2 * args.padding
    width = min(args.columns, len(args.inputs)) * span
    height = ((len(args.inputs) + args.columns - 1) // args.columns) * span
    if width * height > 4194304 or max(width, height) > 8192:
        parser.error("Sheet exceeds 4 megapixels or 8192 px on one side")
    stride = 3 * width + 1
    image = bytearray((b"\x00" + b"\x24" * (stride - 1)) * height)
    for index, src in enumerate(args.inputs):
        w, h, data, _ = load_png(src)
        scale = max(w, h)
        dw, dh = max(1, w * size // scale), max(1, h * size // scale)
        left = (index % args.columns) * span + (span - dw) // 2
        top = (index // args.columns) * span + (span - dh) // 2
        for y in range(dh):
            for x in range(dw):
                pos = (top + y) * stride + 1 + 3 * (left + x)
                i = 4 * (y * h // dh * w + x * w // dw)
                alpha = data[i + 3]
                bg = 160 if (x // 8 + y // 8) % 2 else 215
                for c in range(3):
                    image[pos + c] = (data[i + c] * alpha + bg * (255 - alpha)) // 255
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = MAGIC + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(image)) + chunk(b"IEND", b"")
    with args.out.open("xb") as stream:
        stream.write(png)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
