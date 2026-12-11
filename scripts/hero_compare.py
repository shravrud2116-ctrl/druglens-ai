"""Build one before/after image from the Home hero screenshots.

Run after scripts/hero_shots.py before and scripts/hero_shots.py after:

    ./.venv/Scripts/python.exe scripts/hero_compare.py

Writes screenshots/hero_before_after.png (1440 px, stacked) and
screenshots/hero_before_after_phone.png (390 px, side by side).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
BEFORE = ROOT / "screenshots" / "hero_before"
AFTER = ROOT / "screenshots" / "hero_after"
BAND = 46
BG = (9, 22, 31)
INK = (232, 246, 250)


def band(width: int, text: str) -> Image.Image:
    strip = Image.new("RGB", (width, BAND), BG)
    draw = ImageDraw.Draw(strip)
    draw.text((18, 16), text, fill=INK)
    return strip


def stack(name: str, label_before: str, label_after: str, out: Path) -> None:
    a = Image.open(BEFORE / name).convert("RGB")
    b = Image.open(AFTER / name).convert("RGB")
    width = max(a.width, b.width)
    canvas = Image.new("RGB", (width, a.height + b.height + BAND * 2), BG)
    canvas.paste(band(width, label_before), (0, 0))
    canvas.paste(a, (0, BAND))
    canvas.paste(band(width, label_after), (0, BAND + a.height))
    canvas.paste(b, (0, BAND * 2 + a.height))
    canvas.save(out)
    print(f"{out} ({canvas.width}x{canvas.height})")


def side_by_side(out: Path) -> None:
    a = Image.open(BEFORE / "390_hero.png").convert("RGB")
    b = Image.open(AFTER / "390_hero.png").convert("RGB")
    gap = 16
    canvas = Image.new("RGB", (a.width + b.width + gap, max(a.height, b.height) + BAND), BG)
    canvas.paste(band(canvas.width, "390 px: before (left) and after (right)"), (0, 0))
    canvas.paste(a, (0, BAND))
    canvas.paste(b, (a.width + gap, BAND))
    canvas.save(out)
    print(f"{out} ({canvas.width}x{canvas.height})")


def main() -> int:
    stack("1440_hero.png", "1440 px — before", "1440 px — after",
          ROOT / "screenshots" / "hero_before_after.png")
    side_by_side(ROOT / "screenshots" / "hero_before_after_phone.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
