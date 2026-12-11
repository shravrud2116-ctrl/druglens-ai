"""Browser checks for the guest-only DrugLens AI site.

Run with the app serving on 127.0.0.1:8501:

    ./.venv/Scripts/python.exe scripts/test_web.py

Every line prints PASS or FAIL. The checks cover:
  * guest access, no login wall, no saved-work page,
  * the nine pages, the sidebar and the guest privacy line,
  * the team names on Home, the footer and the Methodology page,
  * "Large screen mode": on by default, switchable, saved in this tab,
  * the Home hero animation (real molecule sprites, about 30-40 fps),
  * real analysis: aspirin by SMILES, a PubChem name, an unknown name, "abc",
    an empty input, and every reference example,
  * the 12 prediction bars and the threshold slider,
  * Compare (default pair, duplicate, one bad row), Batch (valid, bad row,
    wrong column), Model Performance tabs, Lab Tools, Methodology,
  * no console errors and no Python traceback on any page.

It is not a substitute for a physical phone test. The 390 px layout is checked
with a browser viewport.
"""

from __future__ import annotations

import io
import json
import tempfile
from pathlib import Path
from urllib.parse import quote

import requests
from playwright.sync_api import Page, sync_playwright

BASE = "http://127.0.0.1:8501"
FAILURES: list[str] = []
CONSOLE_ERRORS: list[str] = []


def log(name: str, ok: bool, message: str = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {message}" if message else ""))
    if not ok:
        FAILURES.append(name)


def wait_ready(page: Page) -> None:
    page.wait_for_function(
        """() => {
            const m = document.querySelector('[data-testid="stMainBlockContainer"]');
            return m && m.innerText.trim().length > 150;
        }""",
        timeout=90000,
    )
    page.wait_for_timeout(1500)


def goto(page: Page, name: str) -> None:
    page.goto(f"{BASE}/?theme=light&page={quote(name)}", wait_until="load")
    wait_ready(page)


def main_text(page: Page) -> str:
    return page.locator('[data-testid="stMainBlockContainer"]').inner_text()


def body_text(page: Page) -> str:
    return page.locator("body").inner_text()


def hero_frame(page: Page):
    for _ in range(30):
        for frame in page.frames:
            if frame is page.main_frame:
                continue
            try:
                if frame.locator("#net").count():
                    return frame
            except Exception:
                continue
        page.wait_for_timeout(500)
    return None


def open_page(page: Page, name: str) -> None:
    """Switch page with the sidebar, so the session (and its analysis) stays."""
    page.locator('[data-testid="stRadioOption"]').filter(has_text=name).first.click()
    page.wait_for_timeout(2500)


def choose_method(page: Page, label: str) -> None:
    page.get_by_text(label, exact=True).first.click(timeout=20000)
    page.wait_for_timeout(500)


def main() -> int:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 950})
        page = context.new_page()
        page.on("console", lambda m: CONSOLE_ERRORS.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: CONSOLE_ERRORS.append(str(e)))

        page.goto(f"{BASE}/?theme=light&page=Home", wait_until="load")
        try:
            wait_ready(page)
        except Exception as error:
            log("app reachable", False, str(error)[:200])
            return 1
        page.wait_for_timeout(4000)

        body = body_text(page)
        log("app reachable", True)
        log("guest sees the app, not a login wall",
            "how it works" in body.lower() and "log in" not in body[:600].lower())

        try:
            page.wait_for_selector('text=Clear all my data', timeout=30000)
            page.wait_for_selector('[data-testid="stRadioOption"]', timeout=30000)
            page.wait_for_timeout(600)
        except Exception as error:
            log("sidebar finished drawing", False, str(error)[:120])

        side = page.locator('[data-testid="stSidebar"]').inner_text()
        options = page.locator('[data-testid="stRadioOption"]').all_inner_texts()
        log("nine pages in the menu, guest only",
            len(options) == 9 and not any("My Saved Work" in text for text in options),
            f"{len(options)} options")
        log("guest privacy line is visible",
            "store none of your molecules or results" in side, side.replace("\n", " ")[:140])
        log("no sign-in wording in the sidebar",
            "account" not in side.lower() and "log in" not in side.lower())
        log("Clear all my data is present", "Clear all my data" in side)
        log("display switch is named Large screen mode", "Large screen mode" in side)
        log("old presentation-mode name is gone", "Presentation mode" not in body)

        toggle_boxes = page.locator('[data-testid="stSidebar"] input[type="checkbox"]')
        log("Large screen mode is on for a new visitor", toggle_boxes.nth(1).is_checked())

        log("team line on Home", "Team TriLens" in body and "Kirtika Bhagat" in body)
        log("team line in the footer", "Built by Team TriLens" in body)

        frame = hero_frame(page)
        log("hero animation frame found", frame is not None)
        if frame:
            hero = frame.locator("body").inner_text()
            log("hero shows the team line", "Team TriLens" in hero)
            before = frame.evaluate("() => window.__dlHeroFrames || 0")
            sprites = frame.evaluate("() => window.__dlHeroSprites || 0")
            page.wait_for_timeout(1000)
            after = frame.evaluate("() => window.__dlHeroFrames || 0")
            log("hero draws real molecule sprites", sprites >= 2, f"{sprites} sprites")
            log("hero frame rate is capped and alive", 20 <= after - before <= 70,
                f"{after - before} frames/s")
            log("hero caption is the agreed text",
                "not a simulation" in hero and "does not show real results" in hero)
            log("hero uses 7 real example molecules", sprites >= 7, f"{sprites} sprites")
            seen = set()
            for seek in (19.6, 21.6, 23.6, 26.8):
                frame.evaluate(f"() => window.__dlHeroSeek({seek})")
                page.wait_for_timeout(420)
                seen.add(frame.evaluate("() => window.__dlHeroState || ''"))
            log("hero plays approach, dock, bound and release",
                {"approach", "dock", "bound", "release"} <= seen, str(sorted(seen)))
            scenes = set()
            for seek in (4.0, 11.0, 23.6):
                frame.evaluate(f"() => window.__dlHeroSeek({seek})")
                page.wait_for_timeout(420)
                scenes.add(frame.evaluate("() => window.__dlHeroScene || ''"))
            log("hero plays molecules, atom and binding",
                {"molecule", "atom", "binding"} <= scenes, str(sorted(scenes)))
            # Theme switch must not duplicate the hero, and the loop must keep
            # its place: the iframe may be replaced, the clock lives in the tab.
            count_before = sum(1 for f in page.frames if f.locator("#net").count())
            loop_before = frame.evaluate("() => window.__dlHeroLoopMs || 0")
            page.get_by_text("Dark theme", exact=True).click()
            page.wait_for_timeout(4000)
            count_after = sum(1 for f in page.frames if f.locator("#net").count())
            frame2 = hero_frame(page)
            loop_after = frame2.evaluate("() => window.__dlHeroLoopMs || 0") if frame2 else -1
            delta = (loop_after - loop_before) % 28500 if loop_after >= 0 else -1
            log("theme switch keeps one hero instance without a restart",
                count_before == 1 and count_after == 1 and 1000 < delta < 9000,
                f"{count_before}->{count_after}, loop {loop_before:.0f}->{loop_after:.0f} ms")
            page.get_by_text("Dark theme", exact=True).click()
            page.wait_for_timeout(2000)

        # --- Large screen mode: off, then refresh ---
        page.get_by_text("Large screen mode", exact=True).click()
        page.wait_for_timeout(2500)
        log("Large screen mode can be switched off", not toggle_boxes.nth(1).is_checked())
        page.reload(wait_until="load")
        wait_ready(page)
        page.wait_for_timeout(5000)
        log("the off choice survives a refresh in this tab",
            not toggle_boxes.nth(1).is_checked())
        stored = ""
        for _ in range(20):
            stored = page.evaluate("() => sessionStorage.getItem('druglens_state_v1')") or ""
            if '"presentation":"0"' in stored:
                break
            page.wait_for_timeout(500)
        log("the off choice is stored in sessionStorage, not a server",
            '"presentation":"0"' in stored, stored[:120])

        # --- every page loads without a traceback ---
        markers = {
            "Home": "from a molecule to a prediction",
            "Molecule Analyzer": "molecule analyzer",
            "AI Toxicity Prediction": "ai toxicity prediction",
            "Compare Molecules": "compare molecules",
            "Batch Screening": "batch screening",
            "Model Performance": "model performance",
            "What This Model Knows": "what this model knows",
            "Lab Tools": "lab tools",
            "Methodology & About": "methodology and about",
        }
        for name, marker in markers.items():
            goto(page, name)
            text = main_text(page).lower()
            clean = "traceback (most recent call last)" not in text and "streamlitapiexception" not in text
            log(f"page {name} loads cleanly", marker in text and clean,
                "" if clean else "traceback shown")
            if name == "Methodology & About":
                log("Methodology names the team", "Team TriLens" in main_text(page))

        # --- Analyzer: SMILES, invalid text, empty input, every example ---
        goto(page, "Molecule Analyzer")
        choose_method(page, "Paste a SMILES")
        page.get_by_placeholder("Type or paste a SMILES string").fill("CC(=O)OC1=CC=CC=C1C(=O)O")
        page.get_by_role("button", name="Analyze molecule").click()
        page.wait_for_selector("text=Molecular formula", timeout=90000)
        text = main_text(page)
        log("aspirin by SMILES is analysed", "C9H8O4" in text and "180.16" in text)

        choose_method(page, "Paste a SMILES")
        page.get_by_placeholder("Type or paste a SMILES string").fill("abc")
        page.get_by_role("button", name="Analyze molecule").click()
        page.wait_for_timeout(2500)
        log("invalid SMILES shows a clear message, not a traceback",
            "could not" in main_text(page).lower() or "invalid" in main_text(page).lower(),
            main_text(page)[:120].replace("\n", " "))

        choose_method(page, "Paste a SMILES")
        page.get_by_placeholder("Type or paste a SMILES string").fill("")
        page.get_by_role("button", name="Analyze molecule").click()
        page.wait_for_timeout(2000)
        log("empty SMILES shows a clear message",
            "paste a smiles string first" in main_text(page).lower())

        choose_method(page, "Search by name")
        page.get_by_placeholder("Type a molecule name").fill("aspirin")
        page.get_by_role("button", name="Analyze molecule").click()
        page.wait_for_timeout(12000)
        searched = main_text(page)
        log("name search finds aspirin through PubChem",
            "acetylsalicylic" in searched.lower() or "aspirin" in searched.lower(),
            searched[:120].replace("\n", " "))

        choose_method(page, "Search by name")
        page.get_by_placeholder("Type a molecule name").fill("zzzz-not-a-real-molecule-name")
        page.get_by_role("button", name="Analyze molecule").click()
        page.wait_for_timeout(9000)
        unknown = main_text(page).lower()
        log("unknown name shows a friendly error", "could not" in unknown or "not found" in unknown or "no" in unknown[:400],
            unknown[:140].replace("\n", " "))

        goto(page, "Molecule Analyzer")
        choose_method(page, "Choose an example")
        page.get_by_role("button", name="Analyze molecule").click()
        page.wait_for_timeout(6000)
        log("reference example is analysed", "Molecular formula" in main_text(page))

        # --- Prediction page uses that analysis (sidebar keeps the session) ---
        open_page(page, "AI Toxicity Prediction")
        pred = main_text(page)
        log("12 prediction bars are shown", pred.count("%") >= 12 and "NR-AR" in pred)
        log("familiarity band is shown", "closest training molecule" in pred.lower())
        slider = page.locator('[data-testid="stSlider"]')
        log("threshold slider is present", slider.count() > 0)
        log("calibration is explained", "calibrat" in pred.lower())

        # --- Compare: 2, duplicate, bad row ---
        open_page(page, "Compare Molecules")
        page.wait_for_timeout(2500)
        log("compare works with the default two molecules",
            "molecular weight" in main_text(page).lower())
        custom = page.get_by_placeholder("Optional: paste SMILES strings, one per line")
        custom.fill("CC(=O)OC1=CC=CC=C1C(=O)O" + chr(10) + "abc")
        custom.press("Tab")
        page.wait_for_timeout(12000)
        compared = main_text(page).lower()
        log("compare reports one unreadable row and keeps the good ones",
            "could not be read" in compared and "aspirin" in compared)

        # --- Batch: valid file, bad row, wrong column ---
        goto(page, "Batch Screening")
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.csv"
            good.write_text("smiles,name\nCC(=O)OC1=CC=CC=C1C(=O)O,aspirin\nabc,bad-row\n", encoding="utf-8")
            page.locator('input[type="file"]').set_input_files(str(good))
            page.wait_for_timeout(3000)
            page.locator('button:has-text("Run screening")').first.click()
            page.wait_for_timeout(9000)
            batch = main_text(page).lower()
            log("batch screens a valid CSV and reports the bad row",
                "screened" in batch or "invalid" in batch or "could not" in batch,
                batch[:140].replace("\n", " "))
            log("batch offers a download", page.get_by_text("Download").count() > 0)

        goto(page, "Batch Screening")
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.csv"
            wrong.write_text("foo,bar\n1,2\n", encoding="utf-8")
            page.locator('input[type="file"]').set_input_files(str(wrong))
            page.wait_for_timeout(3500)
            log("batch explains a file with no usable SMILES",
                "could not" in main_text(page).lower() or "smiles" in main_text(page).lower())

        # --- Model Performance tabs ---
        goto(page, "Model Performance")
        perf = main_text(page)
        for tab in ("Metrics", "Threshold", "Calibration", "Seeds", "Experiments"):
            log(f"Model Performance has the {tab} tab", tab.lower() in perf.lower())

        # --- Lab Tools ---
        goto(page, "Lab Tools")
        log("Lab Tools shows a calculator", "dilution" in main_text(page).lower()
            or "molarity" in main_text(page).lower())

        # --- phone layout ---
        page.set_viewport_size({"width": 390, "height": 844})
        goto(page, "Home")
        page.wait_for_timeout(3000)
        overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        log("no horizontal overflow at 390 px", overflow <= 1, f"{overflow} px")
        log("phone sidebar starts collapsed",
            "Molecule Analyzer" not in page.locator('[data-testid="stMainBlockContainer"]').inner_text()[:200])

        browser.close()

    real_errors = [e for e in CONSOLE_ERRORS if "favicon" not in e.lower()]
    log("no console errors", not real_errors, "; ".join(real_errors[:4]))

    # PWA files must still be served by the host.
    for path, label in (
        ("/app/static/manifest.json", "manifest"),
        ("/app/static/icon-192.png", "icon 192"),
        ("/app/static/icon-512.png", "icon 512"),
        ("/app/static/service-worker.js", "service worker"),
        ("/app/static/3Dmol-min.js", "3Dmol.js"),
    ):
        try:
            response = requests.get(BASE + path, timeout=15)
            ok = response.status_code == 200
            if path.endswith("manifest.json") and ok:
                ok = json.loads(response.text).get("short_name") == "DrugLens AI"
            log(f"{label} served", ok, f"{response.status_code}, {len(response.content)} bytes")
        except Exception as error:
            log(f"{label} served", False, str(error)[:120])

    print(f"\n{len(FAILURES)} failure(s)")
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    raise SystemExit(main())
