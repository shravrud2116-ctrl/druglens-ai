"""The Home hero: a glossy 3D DNA layer, molecules, an atom and a binding event.

What is real here:
  * the molecule shapes are the seven PubChem reference molecules in
    assets/data/examples.json, with 3D coordinates from RDKit
    (utils/molecule_shapes.py), built once into assets/data/molecule_shapes.json.

What is NOT real, and says so on screen:
  * the DNA, the atom and the receptor are stylised drawings, not structures;
  * the docking is an illustration, not a simulation;
  * the scene shows no prediction, no result number and no drug-target claim.

Rules kept here:
  * no CDN, no external library: one local HTML file, canvas 2D, our own
    projection and pre-shaded sphere sprites;
  * pointer-events: none, so it never blocks a click;
  * about 60 fps on a laptop, fewer elements and simpler shading on a phone;
  * paused when the tab is hidden, one calm frame for reduced motion;
  * one stable instance: the iframe content depends only on the payload, so a
    theme switch or a Streamlit rerun does not restart the animation.
"""

from __future__ import annotations

import json
from pathlib import Path

from utils import branding

HERO_HTML = Path(__file__).resolve().parents[1] / "static" / "hero" / "hero.html"


def _template() -> str:
    """Read the local hero player. Small file, read on each run so an edit shows at once."""
    return HERO_HTML.read_text(encoding="utf-8")


def _payload(stats: dict) -> str:
    return json.dumps({
        "molecules": int(stats["molecules"]),
        "endpoints": int(stats["endpoints"]),
        "auc": str(stats["auc"]),
        "best": str(stats["best"]),
        "shapes": stats.get("shapes", []),
        "team": branding.team_line(),
        "teamName": branding.TEAM_NAME,
    }, separators=(",", ":"))


def hero(st, stats: dict, theme: str, height: int = 428) -> None:
    """Draw the Home hero and start its local animation."""
    import streamlit.components.v1 as components

    try:
        markup = _template().replace("__PAYLOAD__", _payload(stats))
    except OSError:
        markup = (
            "<div style=\"padding:24px;font-family:system-ui;color:#F4F8FA\">"
            "The illustration file <code>static/hero/hero.html</code> is missing."
            "</div>"
        )
    # A keyed container keeps the same element position across Streamlit reruns,
    # so a theme switch or a page change does not replace (restart) the iframe.
    with st.container(key="dl_hero_box"):
        components.html(markup, height=height, scrolling=False)
