"""Place one transparent subject render on a fixed canvas so every role shares one hotspot."""

import argparse
from pathlib import Path

from PIL import Image

MAX_CANVAS = 256


def alpha_bbox(image: Image.Image) -> tuple[int, int, int, int]:
    box = image.getchannel("A").getbbox()
    if box is None:
        raise ValueError("subject image is fully transparent")
    return box


def compose(subject_path: Path, target: Path, canvas: int, anchor: tuple[int, int],
            subject_anchor: tuple[float, float], fill: float, opacity: float,
            allow_clip: bool) -> tuple[int, int, int, int]:
    with Image.open(subject_path) as raw:
        subject = raw.convert("RGBA")
        box = alpha_bbox(subject)
        subject = subject.crop(box)

    longest = max(subject.width, subject.height)
    scale = (fill * canvas) / longest
    size = (max(1, round(subject.width * scale)), max(1, round(subject.height * scale)))
    subject = subject.resize(size, Image.Resampling.LANCZOS)

    if opacity < 1.0:
        alpha = subject.getchannel("A").point(lambda value: round(value * opacity))
        subject.putalpha(alpha)

    anchor_x = round(subject_anchor[0] * subject.width)
    anchor_y = round(subject_anchor[1] * subject.height)
    left = anchor[0] - anchor_x
    top = anchor[1] - anchor_y
    overflow = (max(0, -left), max(0, -top),
                max(0, left + subject.width - canvas), max(0, top + subject.height - canvas))
    if any(overflow) and not allow_clip:
        raise ValueError(
            "subject does not fit the canvas at this anchor/fill: "
            f"overflow left={overflow[0]} top={overflow[1]} right={overflow[2]} bottom={overflow[3]}; "
            "lower --fill, move --anchor away from the near edge, or pass --allow-clip"
        )

    canvas_image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    canvas_image.alpha_composite(subject, (left, top))
    target.parent.mkdir(parents=True, exist_ok=True)
    canvas_image.save(target)
    return canvas_image.getchannel("A").getbbox()


def image_is_blank(image: Image.Image) -> bool:
    return image.getchannel("A").getextrema()[1] == 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subject", type=Path, help="transparent PNG of the character, any size")
    parser.add_argument("target", type=Path, help="256 canvas PNG to write")
    parser.add_argument("--canvas", type=int, default=MAX_CANVAS, choices=[c for c in (64, 96, 128, 256)])
    parser.add_argument("--anchor", required=True, help="hotspot x,y on the canvas")
    parser.add_argument("--subject-anchor", default="0,0",
                        help="normalized point of the subject that sits on the hotspot, default 0,0 (top-left tip)")
    parser.add_argument("--fill", type=float, default=0.8, help="subject longest side as a fraction of the canvas")
    parser.add_argument("--opacity", type=float, default=1.0, help="multiply subject alpha, 0 to 1")
    parser.add_argument("--allow-clip", action="store_true", help="clip instead of failing when the subject overflows")
    args = parser.parse_args()
    for label, value, low, high in (("--fill", args.fill, 0.0, 1.0), ("--opacity", args.opacity, 0.0, 1.0)):
        if not low < value <= high:
            raise SystemExit(f"{label} must be between {low} and {high}")
    try:
        anchor = tuple(int(n) for n in args.anchor.split(","))
        subject_anchor = tuple(float(n) for n in args.subject_anchor.split(","))
        if len(anchor) != 2 or len(subject_anchor) != 2:
            raise ValueError()
    except ValueError as exc:
        raise SystemExit("--anchor must be x,y and --subject-anchor must be fx,fy") from exc
    if not (0 <= anchor[0] < args.canvas and 0 <= anchor[1] < args.canvas):
        raise SystemExit("--anchor must be inside the canvas")
    if not (0.0 <= subject_anchor[0] <= 1.0 and 0.0 <= subject_anchor[1] <= 1.0):
        raise SystemExit("--subject-anchor must be normalized 0 to 1")
    bbox = compose(args.subject, args.target, args.canvas, anchor, subject_anchor,
                   args.fill, args.opacity, args.allow_clip)
    print(args.target.resolve())
    print(f"canvas {args.canvas}px, subject bbox {bbox}, hotspot {anchor}")


if __name__ == "__main__":
    main()
