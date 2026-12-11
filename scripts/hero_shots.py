"""Screenshots of the Home hero for the before/after comparison.

Run with the app serving on 127.0.0.1:8501:

    ./.venv/Scripts/python.exe scripts/hero_shots.py before
    ./.venv/Scripts/python.exe scripts/hero_shots.py after

Each run writes one PNG per width into screenshots/hero_<tag>/.
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8501"
ROOT = Path(__file__).resolve().parents[1]
SIZES = [(1920, 1080), (1440, 950), (1024, 900), (390, 844)]


def shot(page, path: Path, kind: str) -> None:
    frame_el = page.locator('iframe[title="streamlitApp"], iframe[title="st.iframe"]').first
    if kind == "hero" and frame_el.count():
        frame_el.screenshot(path=str(path))
    else:
        page.screenshot(path=str(path), full_page=False)


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "before"
    out = ROOT / "screenshots" / f"hero_{tag}"
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        browser = play.chromium.launch()
        for width, height in SIZES:
            context = browser.new_context(
                viewport={"width": width, "height": height},
                device_scale_factor=1,
            )
            page = context.new_page()
            page.goto(f"{BASE}/?theme=dark&page=Home", wait_until="load")
            page.wait_for_function(
                """() => {
                    const m = document.querySelector('[data-testid="stMainBlockContainer"]');
                    return m && m.innerText.trim().length > 150;
                }""",
                timeout=120000,
            )
            page.wait_for_timeout(3500)
            shot(page, out / f"{width}_viewport.png", "viewport")
            shot(page, out / f"{width}_hero.png", "hero")
            print(f"{width}x{height}: {out / f'{width}_hero.png'}")
            context.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
