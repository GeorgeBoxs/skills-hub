"""Check game sprites using bounded RGB/RGBA PNG input."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from sprite_png import load_png


def parse_size(value: str) -> tuple[int, int]:
    try:
        width_text, height_text = value.lower().split("x", 1)
        width, height = int(width_text), int(height_text)
    except (ValueError, AttributeError) as exc:
        raise argparse.ArgumentTypeError("size must look like WIDTHxHEIGHT") from exc
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("size dimensions must be positive")
    return width, height


def inspect(path: Path, max_colors: int | None) -> dict[str, Any]:
    width, height, rgba, has_alpha = load_png(path)
    alpha = rgba[3::4]
    limit = min(65535, max_colors or 65535)
    colors = set()
    for i in range(0, len(rgba), 4):
        colors.add(rgba[i:i + 4])
        if len(colors) > limit:
            break
    return dict(path=str(path), format="PNG", mode="RGBA" if has_alpha else "RGB",
                width=width, height=height, bytes=path.stat().st_size,
                has_alpha=has_alpha, alpha_min=min(alpha), alpha_max=max(alpha),
                transparent_pixels=alpha.count(0),
                color_count=len(colors) if len(colors) <= limit else f">{limit}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="Raster image files to inspect")
    parser.add_argument("--expect-size", type=parse_size, metavar="WIDTHxHEIGHT")
    parser.add_argument(
        "--require-alpha",
        action="store_true",
        help="fail unless the image has an alpha channel with at least one transparent pixel",
    )
    parser.add_argument("--max-colors", type=int)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    if args.max_colors is not None and not 1 <= args.max_colors <= 65535:
        parser.error("--max-colors must be between 1 and 65535")

    reports: list[dict[str, Any]] = []
    failed = False
    for path in args.paths:
        problems: list[str] = []
        if not path.is_file():
            reports.append({"path": path.as_posix(), "problems": ["file does not exist"]})
            failed = True
            continue
        try:
            report = inspect(path, args.max_colors)
        except (OSError, ValueError) as exc:
            reports.append({"path": path.as_posix(), "problems": [f"cannot read image: {exc}"]})
            failed = True
            continue

        if args.expect_size and (report["width"], report["height"]) != args.expect_size:
            problems.append(
                f"size is {report['width']}x{report['height']}; expected "
                f"{args.expect_size[0]}x{args.expect_size[1]}"
            )
        if args.require_alpha and not report["has_alpha"]:
            problems.append("image has no alpha channel")
        elif args.require_alpha and report["alpha_min"] == 255:
            # An RGBA file with every pixel opaque usually means a baked background
            # (often a fake checkerboard) rather than real transparency.
            problems.append("alpha channel is fully opaque; no pixel is transparent")
        if args.max_colors is not None and isinstance(report["color_count"], str):
            problems.append(f"image has more than {args.max_colors} colors")
        report["problems"] = problems
        reports.append(report)
        failed = failed or bool(problems)

    if args.as_json:
        print(json.dumps({"ok": not failed, "assets": reports}, indent=2))
    else:
        for report in reports:
            if "width" not in report:
                print(f"FAIL {report['path']}: {', '.join(report['problems'])}")
                continue
            state = "PASS" if not report["problems"] else "FAIL"
            print(
                f"{state} {report['path']} {report['width']}x{report['height']} "
                f"{report['mode']} colors={report['color_count']} alpha={report['has_alpha']}"
            )
            for problem in report["problems"]:
                print(f"  - {problem}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
