"""Convert a transparent PNG canvas into a static Windows .cur with several sizes."""

import argparse
import struct
from pathlib import Path

from PIL import Image

MAX_SIZE = 256
DEFAULT_SIZES = (32, 48, 64, 96, 128, 256)


def build_dib(image: Image.Image, size: int) -> bytes:
    resized = image.resize((size, size), Image.Resampling.LANCZOS)
    pixels = resized.load()
    mask_stride = ((size + 31) // 32) * 4
    xor_rows = []
    mask_rows = []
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
    return struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
                       len(bitmap), 0, 0, 0, 0) + bitmap


def scale_hotspot(hotspot: tuple[int, int], canvas: int, size: int) -> tuple[int, int]:
    x = round(hotspot[0] * size / canvas)
    y = round(hotspot[1] * size / canvas)
    return min(max(x, 0), size - 1), min(max(y, 0), size - 1)


def make_cur(source: Path, target: Path, sizes: list[int], hotspot: tuple[int, int]) -> int:
    with Image.open(source) as image:
        image = image.convert("RGBA")
        if image.width != image.height:
            raise ValueError("source PNG must be square; prepare the approved canvas first")
        canvas = image.width
        if not 0 <= hotspot[0] < canvas or not 0 <= hotspot[1] < canvas:
            raise ValueError("hotspot must be inside the source canvas")
        if image.getchannel("A").getextrema() == (255, 255):
            raise ValueError("source PNG has no transparency")
        layers = [(size, scale_hotspot(hotspot, canvas, size), build_dib(image, size)) for size in sizes]

    header = struct.pack("<HHH", 0, 2, len(layers))
    offset = len(header) + 16 * len(layers)
    directory = bytearray()
    body = bytearray()
    for size, (x, y), dib in layers:
        directory.extend(struct.pack("<BBBBHHII", 0 if size == 256 else size,
                                     0 if size == 256 else size, 0, 0, x, y,
                                     len(dib), offset))
        body.extend(dib)
        offset += len(dib)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(header + bytes(directory) + bytes(body))
    return canvas


def parse_sizes(parser: argparse.ArgumentParser, raw: str | None, legacy: int | None) -> list[int]:
    if raw is None:
        candidates = [legacy] if legacy is not None else list(DEFAULT_SIZES)
    else:
        try:
            candidates = [int(part) for part in raw.replace(" ", "").split(",") if part]
        except ValueError as exc:
            raise SystemExit("--sizes must be comma-separated integers") from exc
    if not candidates:
        parser.error("--sizes needs at least one size")
    ordered = []
    for size in candidates:
        if not 1 <= size <= MAX_SIZE:
            parser.error(f"size must be between 1 and {MAX_SIZE}: {size}")
        if size not in ordered:
            ordered.append(size)
    return ordered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--sizes", default=None,
                        help="comma-separated layers, default " + ",".join(str(n) for n in DEFAULT_SIZES))
    parser.add_argument("--size", type=int, default=None, help="single-size shorthand for --sizes")
    parser.add_argument("--hotspot", required=True,
                        help="x,y in source canvas pixels; scaled for every exported layer")
    args = parser.parse_args()
    try:
        hotspot = tuple(int(n) for n in args.hotspot.split(","))
        if len(hotspot) != 2:
            raise ValueError()
    except ValueError as exc:
        raise SystemExit("--hotspot must be x,y") from exc
    sizes = parse_sizes(parser, args.sizes, args.size)
    canvas = make_cur(args.source, args.target, sizes, hotspot)
    print(args.target.resolve())
    print("canvas: " + f"{canvas}px")
    print("layers: " + ", ".join(f"{size}px@{scale_hotspot(hotspot, canvas, size)}" for size in sizes))


if __name__ == "__main__":
    main()
