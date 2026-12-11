"""Browser checks for the Home hero animation (the 3D DNA, molecule, atom and
binding scenes). Run with the app serving on 127.0.0.1:8501:

    ./.venv/Scripts/python.exe scripts/test_hero.py

Prints PASS or FAIL for each check and a short measurement block at the end.
It uses the hero's own test hook (window.__dlHeroSeek) to land on an exact
scene, so a check does not wait 28 seconds for the loop.
"""

from __future__ import annotations

import json
import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8501"
FAILURES: list[str] = []

# Scene starts in the loop: molecule 0-9.5 s, atom 9.5-18.5 s, binding 18.5-28.5 s.
SEEKS = [
    (4.0, "molecule", None),
    (11.0, "atom", None),
    (19.6, "binding", "approach"),
    (21.6, "binding", "dock"),
    (23.6, "binding", "bound"),
    (26.8, "binding", "release"),
]


def log(name: str, ok: bool, detail: str = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def ready(page) -> None:
    page.wait_for_function(
        """() => {
            const m = document.querySelector('[data-testid="stMainBlockContainer"]');
            return m && m.innerText.trim().length > 150;
        }""",
        timeout=120000,
    )
    page.wait_for_timeout(1500)


def hero_frames(page):
    found = []
    for frame in page.frames:
        if frame is page.main_frame:
            continue
        try:
            if frame.locator("#net").count():
                found.append(frame)
        except Exception:
            continue
    return found


def open_home(page, theme: str = "dark") -> None:
    page.goto(f"{BASE}/?theme={theme}&page=Home", wait_until="load")
    ready(page)


def state(frame) -> dict:
    return frame.evaluate("() => ({scene: window.__dlHeroScene, state: window.__dlHeroState,"
                          " frames: window.__dlHeroFrames, sprites: window.__dlHeroSprites})")


def main() -> int:
    with sync_playwright() as play:
        browser = play.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 950})
        page = context.new_page()
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        open_home(page)

        frames = hero_frames(page)
        log("one hero instance on Home", len(frames) == 1, f"{len(frames)} iframes")
        if not frames:
            print(json.dumps({"errors": errors[:5]}))
            return 1
        hero = frames[0]

        info = state(hero)
        log("hero uses the 7 reference molecules", info["sprites"] == 7, f"{info['sprites']}")
        log("hero reports a scene", info["scene"] in {"molecule", "atom", "binding"}, str(info))

        text = hero.locator("body").inner_text()
        log("caption keeps the honesty sentence",
            "It is not a simulation and does not show real results" in text)
        log("hero shows no prediction wording",
            "toxic" not in text.lower() and "safe" not in text.lower())

        # Frame rate: count frames over two seconds.
        before = hero.evaluate("() => window.__dlHeroFrames")
        page.wait_for_timeout(2000)
        after = hero.evaluate("() => window.__dlHeroFrames")
        fps = (after - before) / 2
        log("frame rate is in the 30-60 range", 30 <= fps <= 62, f"{fps:.0f} fps")

        # Every scene and every binding step shows.
        for seek, scene, sub in SEEKS:
            hero.evaluate(f"() => window.__dlHeroSeek({seek})")
            page.wait_for_timeout(450)
            got = state(hero)
            ok = got["scene"] == scene and (sub is None or got["state"] == sub)
            log(f"scene {scene}{'/' + sub if sub else ''} shows", ok, str(got))

        # Crossfade: during a scene change no frame has zero scenes drawn.
        hero.evaluate("() => window.__dlHeroSeek(9.0)")
        blank = 0
        for _ in range(24):
            if hero.evaluate("() => window.__dlHeroScene || ''") == "":
                blank += 1
            page.wait_for_timeout(60)
        log("scene change never blanks the canvas", blank == 0, f"{blank} blank samples")

        # Hidden tab pauses the loop; coming back resumes it. Headless Chromium
        # keeps every page visible, so the check sets document.hidden and sends
        # the same visibilitychange event the browser sends.
        hide = """() => {
            Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
            document.dispatchEvent(new Event('visibilitychange'));
        }"""
        show = """() => {
            Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});
            document.dispatchEvent(new Event('visibilitychange'));
        }"""
        hero.evaluate(hide)
        paused_before = hero.evaluate("() => window.__dlHeroFrames")
        page.wait_for_timeout(1500)
        paused_after = hero.evaluate("() => window.__dlHeroFrames")
        log("hidden tab pauses the animation", paused_after - paused_before == 0,
            f"{paused_after - paused_before} frames while hidden")
        hero.evaluate(show)
        page.wait_for_timeout(1200)
        resumed = hero.evaluate("() => window.__dlHeroFrames")
        log("animation resumes when the tab is visible again", resumed > paused_after,
            f"{resumed - paused_after} frames")

        # Theme switch keeps one instance and keeps the same place in the loop.
        # Streamlit may replace the iframe; the loop clock lives on the parent
        # page, so the scene continues instead of starting again.
        count_before = len(hero_frames(page))
        loop_before = hero.evaluate("() => window.__dlHeroLoopMs")
        page.get_by_text("Dark theme", exact=True).click()
        page.wait_for_timeout(3500)
        count_after = len(hero_frames(page))
        again = hero_frames(page)
        loop_after = again[0].evaluate("() => window.__dlHeroLoopMs") if again else -1
        delta = (loop_after - loop_before) % 28500 if loop_after >= 0 else -1
        log("theme switch keeps one hero and the loop position",
            count_before == 1 and count_after == 1 and 1000 < delta < 8000,
            f"{count_before}->{count_after}, loop {loop_before:.0f}->{loop_after:.0f} ms")
        page.get_by_text("Dark theme", exact=True).click()
        page.wait_for_timeout(1500)

        # Twenty fast page switches: still one hero, no duplicate canvas.
        names = ["Molecule Analyzer", "Home", "Model Performance", "Home", "Lab Tools", "Home"]
        for i in range(20):
            name = names[i % len(names)]
            page.locator('[data-testid="stRadioOption"]').filter(has_text=name).first.click()
            page.wait_for_timeout(220)
        page.wait_for_timeout(2500)
        after_switch = hero_frames(page)
        log("20 fast page switches leave exactly one hero", len(after_switch) == 1,
            f"{len(after_switch)} iframes")

        # Memory and CPU for the animation page (Chromium metrics).
        session = context.new_cdp_session(page)
        session.send("Performance.enable")
        m1 = {m["name"]: m["value"] for m in session.send("Performance.getMetrics")["metrics"]}
        heap = page.evaluate("() => (performance.memory ? performance.memory.usedJSHeapSize : 0)")
        page.wait_for_timeout(4000)
        m2 = {m["name"]: m["value"] for m in session.send("Performance.getMetrics")["metrics"]}
        task = m2.get("TaskDuration", 0) - m1.get("TaskDuration", 0)
        log("console has no errors", not errors, str(errors[:3]))
        print("\nmeasurements")
        print(f"  frames per second: {fps:.0f}")
        print(f"  main-thread busy time over 4 s: {task:.2f} s ({task / 4 * 100:.0f}% of one core)")
        print(f"  JS heap in this tab: {heap / (1024 * 1024):.1f} MB")
        print(f"  iframes with a hero canvas: {len(after_switch)}")

        context.close()

        # Reduced motion: one calm frame, no loop.
        calm = browser.new_context(viewport={"width": 1440, "height": 950},
                                   reduced_motion="reduce")
        cpage = calm.new_page()
        open_home(cpage)
        cframes = hero_frames(cpage)
        ok = len(cframes) == 1
        drawn = cframes[0].evaluate("() => window.__dlHeroFrames") if cframes else 0
        still = cframes[0].evaluate("() => window.__dlHeroFrames") if cframes else 0
        cpage.wait_for_timeout(1800)
        still2 = cframes[0].evaluate("() => window.__dlHeroFrames") if cframes else 0
        log("reduced motion draws one calm frame", ok and drawn >= 1 and still == still2,
            f"{drawn} frames, {still2 - still} later")
        cframes[0].locator("body").screenshot(path="screenshots/hero_after/reduced_motion.png")
        calm.close()
        browser.close()

    print(f"\n{len(FAILURES)} failure(s)")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
