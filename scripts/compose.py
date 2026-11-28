"""Put a state badge to the right of a real Windows pointer, on a fixed canvas.

The pointer glyph itself is never redrawn: it is loaded from a .cur file, scaled, and
pasted so its own hotspot lands on --anchor. The character badge goes to its right,
vertically centred on the pointer, and the hotspot of the final cursor stays --anchor.
"""

import argparse
import struct
from pathlib import Path

from PIL import Image

MAX_CANVAS = 256
DEFAULT_BASE = Path(r"C:\Windows\Cursors\aero_arrow.cur")


def alpha_bbox(image: Image.Image) -> tuple[int, int, int, int]:
    box = image.getchannel("A").getbbox()
    if box is None:
        raise ValueError("image is fully transparent")
    return box


def _palette(data: bytes, offset: int, header_size: int, bit_count: int, used: int) -> list[tuple[int, int, int]]:
    if bit_count > 8:
        return []
    count = used or (1 << bit_count)
    start = offset + header_size
    entries = []
    for index in range(count):
        blue, green, red = data[start + index * 4:start + index * 4 + 3]
        entries.append((red, green, blue))
    return entries


def _decode_layer(data: bytes, offset: int, size: int) -> Image.Image:
    header_size, dib_width, dib_height, planes, bit_count, compression = struct.unpack_from("<IiiHHI", data, offset)
    (size_image, _, _, used, _) = struct.unpack_from("<IiiII", data, offset + 20)
    if header_size < 40 or planes != 1 or compression != 0:
        raise ValueError("unsupported CUR layer header")
    if dib_width != size or dib_height != size * 2 or bit_count not in (1, 4, 8, 24, 32):
        raise ValueError(f"unsupported CUR layer ({bit_count}-bit {dib_width}x{dib_height // 2})")
    colours = _palette(data, offset, header_size, bit_count, used)
    xor_stride = ((size * bit_count + 31) // 32) * 4
    mask_stride = ((size + 31) // 32) * 4
    xor_start = offset + header_size + len(colours) * 4
    mask_start = xor_start + xor_stride * size
    if mask_start + mask_stride * size > len(data):
        raise ValueError("truncated CUR layer")

    pixels = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    output = pixels.load()
    transparent_by_mask = False
    for row in range(size):
        xor_row = xor_start + (size - 1 - row) * xor_stride
        mask_row = mask_start + (size - 1 - row) * mask_stride
        for col in range(size):
            masked = bool(data[mask_row + col // 8] & (0x80 >> (col % 8)))
            if masked:
                transparent_by_mask = True
                continue
            if bit_count == 32:
                blue, green, red, alpha = data[xor_row + col * 4:xor_row + col * 4 + 4]
                output[col, row] = (red, green, blue, alpha)
            elif bit_count == 24:
                blue, green, red = data[xor_row + col * 3:xor_row + col * 3 + 3]
                output[col, row] = (red, green, blue, 255)
            else:
                if bit_count == 8:
                    index = data[xor_row + col]
                elif bit_count == 4:
                    byte = data[xor_row + col // 2]
                    index = (byte >> 4) if col % 2 == 0 else (byte & 0x0F)
                else:
                    byte = data[xor_row + col // 8]
                    index = 1 if byte & (0x80 >> (col % 8)) else 0
                red, green, blue = colours[index] if index < len(colours) else (0, 0, 0)
                output[col, row] = (red, green, blue, 255)

    if bit_count == 32 and transparent_by_mask and pixels.getchannel("A").getextrema()[1] == 0:
        # Old-style 32-bit cursors keep transparency only in the AND mask.
        for row in range(size):
            mask_row = mask_start + (size - 1 - row) * mask_stride
            for col in range(size):
                if not data[mask_row + col // 8] & (0x80 >> (col % 8)):
                    red, green, blue, _ = output[col, row]
                    output[col, row] = (red, green, blue, 255)
    return pixels


def read_cur_layer(path: Path, prefer: int = MAX_CANVAS) -> tuple[Image.Image, tuple[int, int], int]:
    """Return (image, hotspot, bitmap size) choosing the layer closest to `prefer`."""
    if path.suffix.lower() != ".cur":
        raise ValueError(f"base pointer must be a static .cur file: {path}")
    data = path.read_bytes()
    if len(data) < 22:
        raise ValueError(f"Invalid or incomplete CUR file: {path}")
    reserved, kind, count = struct.unpack_from("<HHH", data)
    if (reserved, kind) != (0, 2) or count < 1:
        raise ValueError(f"Expected a static CUR file: {path}")
    header_end = 6 + 16 * count
    best = None
    for index in range(count):
        width, height, _, _, hot_x, hot_y, length, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * index)
        width = width or 256
        height = height or 256
        if width != height:
            continue
        score = (abs(width - prefer), -width)
        if best is None or score < best[0]:
            best = (score, width, hot_x, hot_y, offset, length)
    if best is None:
        raise ValueError(f"No square layer in {path}")
    _, size, hot_x, hot_y, offset, length = best
    if offset < header_end or offset + length > len(data):
        raise ValueError(f"Invalid CUR image offset: {path}")
    try:
        image = _decode_layer(data, offset, size)
    except (ValueError, struct.error) as exc:
        raise ValueError(f"Unsupported CUR layer in {path}: {exc}") from exc
    return image, (hot_x, hot_y), size


def scale_to_longest(image: Image.Image, target: int) -> Image.Image:
    longest = max(image.width, image.height)
    factor = target / longest
    size = (max(1, round(image.width * factor)), max(1, round(image.height * factor)))
    return image.resize(size, Image.Resampling.LANCZOS)


def compose(subject_path: Path, target: Path, canvas: int, anchor: tuple[int, int] | None,
            subject_anchor: tuple[float, float], fill: float, opacity: float,
            allow_clip: bool, base_path: Path | None = None, base_fill: float = 0.7,
            gap_ratio: float = 0.02, margin_ratio: float = 0.04) -> dict:
    canvas_image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    base_box = None
    hotspot = anchor

    if base_path is not None:
        base, (hot_x, hot_y), size = read_cur_layer(base_path, canvas)
        scaled = scale_to_longest(base, max(1, round(base_fill * canvas)))
        if anchor is None:
            margin = round(margin_ratio * canvas)
            left, top = margin, margin
        else:
            left = anchor[0] - round(hot_x * scaled.width / size)
            top = anchor[1] - round(hot_y * scaled.height / size)
        if left < 0 or top < 0 or left + scaled.width > canvas or top + scaled.height > canvas:
            raise ValueError(
                f"pointer bitmap does not fit at {left},{top} (size {scaled.width}): "
                "lower --base-fill, change --margin, or pass an --anchor further from the edge"
            )
        canvas_image.alpha_composite(scaled, (left, top))
        base_box = canvas_image.getchannel("A").getbbox()
        if base_box is None:
            raise ValueError("base pointer is fully transparent after scaling")
        hotspot = (left + round(hot_x * scaled.width / size), top + round(hot_y * scaled.height / size))

    with Image.open(subject_path) as raw:
        subject = raw.convert("RGBA")
        subject = subject.crop(alpha_bbox(subject))
    subject = scale_to_longest(subject, max(1, round(fill * canvas)))

    if base_path is not None:
        gap = max(1, round(gap_ratio * canvas))
        left = base_box[2] + gap
        # Vertically the badge is cosmetic, so keep it inside the canvas instead of failing.
        top = (base_box[1] + base_box[3]) // 2 - subject.height // 2
        if subject.height > canvas:
            raise ValueError(f"badge is taller than the canvas ({subject.height} > {canvas}); lower --fill")
        top = min(max(top, 0), canvas - subject.height)
    else:
        if anchor is None:
            raise ValueError("--anchor is required when no --base-cursor is used")
        left = anchor[0] - round(subject_anchor[0] * subject.width)
        top = anchor[1] - round(subject_anchor[1] * subject.height)

    if opacity < 1.0:
        subject.putalpha(subject.getchannel("A").point(lambda value: round(value * opacity)))

    overflow = (max(0, -left), max(0, -top),
                max(0, left + subject.width - canvas), max(0, top + subject.height - canvas))
    if any(overflow) and not allow_clip:
        raise ValueError(
            "badge does not fit the canvas at this anchor/fill: "
            f"overflow left={overflow[0]} top={overflow[1]} right={overflow[2]} bottom={overflow[3]}; "
            "lower --fill or --base-fill, move --anchor away from the right edge, or pass --allow-clip"
        )

    canvas_image.alpha_composite(subject, (left, top))
    target.parent.mkdir(parents=True, exist_ok=True)
    canvas_image.save(target)
    return {
        "base_box": base_box,
        "badge_box": (left, top, left + subject.width, top + subject.height),
        "alpha_box": canvas_image.getchannel("A").getbbox(),
        "hotspot": hotspot,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subject", type=Path, help="transparent PNG of the character badge, any size")
    parser.add_argument("target", type=Path, help="canvas PNG to write")
    parser.add_argument("--canvas", type=int, default=MAX_CANVAS, choices=[64, 96, 128, 256])
    parser.add_argument("--anchor", default=None,
                        help="pin the hotspot at x,y instead of placing the pointer by --margin")
    parser.add_argument("--margin", type=float, default=0.04,
                        help="pointer bitmap offset from the canvas corner, as a fraction of the canvas")
    parser.add_argument("--base-cursor", type=Path, default=None,
                        help=f"static .cur used as the unchanged pointer, default {DEFAULT_BASE}")
    parser.add_argument("--base-fill", type=float, default=0.7,
                        help="pointer bitmap size as a fraction of the canvas")
    parser.add_argument("--gap", type=float, default=0.02,
                        help="gap between pointer and badge, as a fraction of the canvas")
    parser.add_argument("--subject-anchor", default="0,0",
                        help="only used without --base-cursor: normalized point of the badge on the hotspot")
    parser.add_argument("--fill", type=float, default=0.4, help="badge longest side as a fraction of the canvas")
    parser.add_argument("--opacity", type=float, default=1.0, help="multiply badge alpha, 0 to 1")
    parser.add_argument("--allow-clip", action="store_true", help="clip instead of failing when the badge overflows")
    args = parser.parse_args()

    base = args.base_cursor
    if base is None and DEFAULT_BASE.is_file():
        base = DEFAULT_BASE
    for label, value in (("--fill", args.fill), ("--base-fill", args.base_fill), ("--opacity", args.opacity)):
        if not 0.0 < value <= 1.0:
            raise SystemExit(f"{label} must be between 0 and 1")
    if not 0.0 <= args.gap < 1.0:
        raise SystemExit("--gap must be between 0 and 1")
    if not 0.0 <= args.margin < 0.5:
        raise SystemExit("--margin must be between 0 and 0.5")

    anchor = None
    if args.anchor:
        try:
            anchor = tuple(int(n) for n in args.anchor.split(","))
            if len(anchor) != 2:
                raise ValueError()
        except ValueError as exc:
            raise SystemExit("--anchor must be x,y") from exc
        if not (0 <= anchor[0] < args.canvas and 0 <= anchor[1] < args.canvas):
            raise SystemExit("--anchor must be inside the canvas")
    elif base is None:
        raise SystemExit("--anchor is required when no --base-cursor is available")

    try:
        subject_anchor = tuple(float(n) for n in args.subject_anchor.split(","))
        if len(subject_anchor) != 2:
            raise ValueError()
    except ValueError as exc:
        raise SystemExit("--subject-anchor must be fx,fy") from exc
    if not (0.0 <= subject_anchor[0] <= 1.0 and 0.0 <= subject_anchor[1] <= 1.0):
        raise SystemExit("--subject-anchor must be normalized 0 to 1")

    result = compose(args.subject, args.target, args.canvas, anchor, subject_anchor,
                     args.fill, args.opacity, args.allow_clip, base, args.base_fill,
                     args.gap, args.margin)
    print(args.target.resolve())
    print(f"canvas {args.canvas}px")
    if base is not None:
        print(f"pointer: {base}  box {result['base_box']}")
    print(f"badge box {result['badge_box']}  alpha box {result['alpha_box']}")
    print(f"hotspot {result['hotspot'][0]},{result['hotspot'][1]}")


if __name__ == "__main__":
    main()
