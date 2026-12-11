"""Record the Home hero: a 25 second video and 12 scene screenshots.

Run with the app serving on 127.0.0.1:8501:

    ./.venv/Scripts/python.exe scripts/hero_record.py

Files land in screenshots/hero_scenes/ (PNG) and screenshots/hero_video/ (WebM).
The video is a real browser capture of the running page, not a rendered film.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8501"
ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "screenshots" / "hero_scenes"
VIDEO = ROOT / "screenshots" / "hero_video"

# 12 moments spread over the 28.5 s loop, so every scene and every binding step
# appears in the still images too.
MOMENTS = [
    (1.0, "01_molecule_aspirin"),
    (5.0, "02_molecule_aspirin_tumble"),
    (9.0, "03_crossfade_to_atom"),
    (11.0, "04_atom"),
    (14.5, "05_atom_turn"),
    (18.4, "06_crossfade_to_binding"),
    (19.8, "07_binding_approach"),
    (21.6, "08_binding_dock"),
    (23.8, "09_binding_bound"),
    (24.4, "10_binding_bound_lines"),
    (27.0, "11_binding_release"),
    (28.3, "12_binding_gone"),
]


def ready(page) -> None:
    page.wait_for_function(
        """() => {
            const m = document.querySelector('[data-testid="stMainBlockContainer"]');
            return m && m.innerText.trim().length > 150;
        }""",
        timeout=120000,
    )
    page.wait_for_timeout(1500)


def hero_frame(page):
    for frame in page.frames:
        if frame is page.main_frame:
            continue
        try:
            if frame.locator("#net").count():
                return frame
        except Exception:
            continue
    return None


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    if VIDEO.exists():
        shutil.rmtree(VIDEO)
    VIDEO.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as play:
        browser = play.chromium.launch()

        # 1) the still images, one per moment
        context = browser.new_context(viewport={"width": 1440, "height": 950})
        page = context.new_page()
        page.goto(f"{BASE}/?theme=dark&page=Home", wait_until="load")
        ready(page)
        frame = hero_frame(page)
        if frame is None:
            print("hero frame not found")
            return 1
        for seconds, name in MOMENTS:
            frame.evaluate(f"() => window.__dlHeroSeek({seconds})")
            page.wait_for_timeout(420)
            state = frame.evaluate("() => ({scene: window.__dlHeroScene, state: window.__dlHeroState})")
            path = SHOTS / f"{name}.png"
            frame.locator("body").screenshot(path=str(path))
            print(f"{name}: {state} -> {path}")
        context.close()

        # 2) a 25 second video of the real page
        video_context = browser.new_context(
            viewport={"width": 1440, "height": 950},
            record_video_dir=str(VIDEO),
            record_video_size={"width": 1440, "height": 950},
        )
        vpage = video_context.new_page()
        vpage.goto(f"{BASE}/?theme=dark&page=Home", wait_until="load")
        ready(vpage)
        vframe = hero_frame(vpage)
        if vframe is not None:
            vframe.evaluate("() => window.__dlHeroSeek(0)")
        vpage.wait_for_timeout(25000)
        video_context.close()
        browser.close()

    for file in VIDEO.glob("*.webm"):
        print(f"video: {file} ({file.stat().st_size / 1024:.0f} KB)")
    print(f"{len(MOMENTS)} stills in {SHOTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
