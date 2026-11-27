"""Convert a transparent PNG to one static 32-bit Windows .cur file."""

import argparse
import struct
from pathlib import Path

from PIL import Image


def make_cur(source: Path, target: Path, size: int, hotspot: tuple[int, int]) -> None:
    if not 1 <= size <= 256:
        raise ValueError("size must be between 1 and 256")
    x, y = hotspot
    if not (0 <= x < size and 0 <= y < size):
        raise ValueError("hotspot must be inside the cursor")
    with Image.open(source) as image:
        image = image.convert("RGBA")
        if image.width != image.height:
            raise ValueError("source PNG must be square; prepare the approved canvas first")
        if image.getchannel("A").getextrema() == (255, 255):
            raise ValueError("source PNG has no transparency")
        image = image.resize((size, size), Image.Resampling.LANCZOS)
        pixels = image.load()

    xor_rows = []
    mask_rows = []
    mask_stride = ((size + 31) // 32) * 4
    for row in range(size - 1, -1, -1):
        xor_row = bytearray()
        mask_row = bytearray(mask_stride)
        for col in range(size):
            red, green, blue, alpha = pixels[col, row]
            xor_row.extend((blue, green, red, alpha))
            if alpha == 0:
                mask_row[col // 8] |= 0x80 >> (col % 8)
        xor_rows.append(xor_row)
        mask_rows.append(mask_row)

    bitmap = b"".join(xor_rows) + b"".join(mask_rows)
    dib = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
                      len(bitmap), 0, 0, 0, 0) + bitmap
    header = struct.pack("<HHH", 0, 2, 1)
    entry = struct.pack("<BBBBHHII", 0 if size == 256 else size,
                        0 if size == 256 else size, 0, 0, x, y,
                        len(dib), len(header) + 16)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(header + entry + dib)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--size", type=int, default=48)
    parser.add_argument("--hotspot", required=True, help="x,y pixel coordinates")
    args = parser.parse_args()
    try:
        hotspot = tuple(int(n) for n in args.hotspot.split(","))
        if len(hotspot) != 2:
            raise ValueError()
    except ValueError as exc:
        raise SystemExit("--hotspot must be x,y") from exc
    make_cur(args.source, args.target, args.size, hotspot)
    print(args.target.resolve())


if __name__ == "__main__":
    main()

