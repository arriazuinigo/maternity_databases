"""Build a wide comparison panel from the NHANES dashboard and risk chart."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_NHANES = PROJECT_ROOT / "MIMO_score_output" / "nhanes_dashboard.png"
DEFAULT_RISK = (
    PROJECT_ROOT
    / "MIMO_score_output"
    / "risk_analysis"
    / "risk_score_composition_by_tier.png"
)
DEFAULT_OUTPUT = PROJECT_ROOT / "MIMO_score_output" / "nhanes_risk_comparison_rectangle.png"

try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:  # pragma: no cover - compatibility for older Pillow.
    RESAMPLE = Image.LANCZOS


# Fractional crop boxes for the three panels to keep from nhanes_dashboard.png.
# Coordinates are left, top, right, bottom as fractions of the source image.
NHANES_PANEL_CROPS = {
    "risk_tier_distribution": (0.00, 0.045, 0.50, 0.505),
    "mean_systolic_bp": (0.50, 0.045, 1.00, 0.505),
    "risk_score_distribution": (0.00, 0.510, 0.50, 1.00),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a wide 2x2 comparison rectangle: three cropped NHANES "
            "dashboard panels plus the risk score composition chart."
        )
    )
    parser.add_argument("--nhanes-dashboard", type=Path, default=DEFAULT_NHANES)
    parser.add_argument("--risk-composition", type=Path, default=DEFAULT_RISK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--width",
        type=int,
        default=2400,
        help="Output width in pixels. Height defaults to 60%% of this value.",
    )
    parser.add_argument(
        "--height-ratio",
        type=float,
        default=0.60,
        help="Output height as a fraction of width.",
    )
    return parser.parse_args()


def crop_fraction(image: Image.Image, box: tuple[float, float, float, float]) -> Image.Image:
    width, height = image.size
    left, top, right, bottom = box
    pixel_box = (
        round(left * width),
        round(top * height),
        round(right * width),
        round(bottom * height),
    )
    return image.crop(pixel_box)


def fit_to_slot(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Center an image in a white slot without distorting the source chart."""
    slot = Image.new("RGB", size, "white")
    fitted = ImageOps.contain(trim_white_border(image), size, method=RESAMPLE)
    x = (size[0] - fitted.width) // 2
    y = (size[1] - fitted.height) // 2
    slot.paste(fitted, (x, y))
    return slot


def trim_white_border(
    image: Image.Image,
    tolerance: int = 8,
    padding: int = 10,
) -> Image.Image:
    rgb = image.convert("RGB")
    white = Image.new("RGB", rgb.size, "white")
    diff = ImageChops.difference(rgb, white).convert("L")
    mask = diff.point(lambda value: 255 if value > tolerance else 0)
    bbox = mask.getbbox()
    if bbox is None:
        return rgb

    left, top, right, bottom = bbox
    left = max(0, left - padding)
    top = max(0, top - padding)
    right = min(rgb.width, right + padding)
    bottom = min(rgb.height, bottom + padding)
    return rgb.crop((left, top, right, bottom))


def draw_slot(
    canvas: Image.Image,
    image: Image.Image,
    xy: tuple[int, int],
    size: tuple[int, int],
    border: str = "#D9DEE8",
) -> None:
    draw = ImageDraw.Draw(canvas)
    x, y = xy
    canvas.paste(fit_to_slot(image, size), xy)
    draw.rectangle((x, y, x + size[0] - 1, y + size[1] - 1), outline=border, width=2)


def build_comparison(
    nhanes_path: Path,
    risk_path: Path,
    output_path: Path,
    width: int,
    height_ratio: float,
) -> Path:
    if not nhanes_path.exists():
        raise FileNotFoundError(f"NHANES dashboard not found: {nhanes_path}")
    if not risk_path.exists():
        raise FileNotFoundError(f"Risk composition chart not found: {risk_path}")

    height = round(width * height_ratio)
    margin = round(width * 0.02)
    gap = round(width * 0.012)
    inner_width = width - (2 * margin) - gap
    inner_height = height - (2 * margin) - gap

    left_width = round(inner_width * 0.46)
    right_width = inner_width - left_width
    row_height = inner_height // 2

    x_left = margin
    x_right = margin + left_width + gap
    y_top = margin
    y_bottom = margin + row_height + gap

    canvas = Image.new("RGB", (width, height), "white")
    nhanes = Image.open(nhanes_path)
    risk = Image.open(risk_path)

    draw_slot(
        canvas,
        crop_fraction(nhanes, NHANES_PANEL_CROPS["risk_tier_distribution"]),
        (x_left, y_top),
        (left_width, row_height),
    )
    draw_slot(
        canvas,
        crop_fraction(nhanes, NHANES_PANEL_CROPS["mean_systolic_bp"]),
        (x_right, y_top),
        (right_width, row_height),
    )
    draw_slot(
        canvas,
        crop_fraction(nhanes, NHANES_PANEL_CROPS["risk_score_distribution"]),
        (x_left, y_bottom),
        (left_width, row_height),
    )
    draw_slot(canvas, risk, (x_right, y_bottom), (right_width, row_height))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, optimize=True)
    return output_path


def main() -> None:
    args = parse_args()
    output = build_comparison(
        nhanes_path=args.nhanes_dashboard,
        risk_path=args.risk_composition,
        output_path=args.output,
        width=args.width,
        height_ratio=args.height_ratio,
    )
    print(f"Comparison rectangle saved -> {output}")


if __name__ == "__main__":
    main()
