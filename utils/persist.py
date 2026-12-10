"""Tiny LOCAL custom component for DrugLens AI state persistence.

Two jobs only:
1. On the first Streamlit run, read `druglens_state_v1` from sessionStorage
   and send it back to Python.
2. On every Streamlit run, save the current small input state into that same
   sessionStorage entry so a refresh keeps the inputs.

Nothing leaves this browser tab. No CDN, no new internet dependency. No
molecule data, files or images are stored — only small text inputs.

Privacy line (honest): survives a refresh and is wiped when this tab is
closed. Some browsers can restore a closed tab and bring this back; the app
does not rely on that behaviour.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit.components.v1 as components

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
JS_PATH = STATIC_DIR / "druglens-persist.js"

ALLOWED_TOPICS = frozenset({
    "page", "dark_mode", "presentation",
    "analyzer_method", "analyzer_name", "analyzer_smiles", "analyzer_example",
    "compare_names", "compare_custom",
    "batch_csv", "batch_pasted", "batch_sort", "batch_order",
    "tox_endpoint",
    "perf_model", "perf_split",
    "lab_tool", "lab_formula", "lab_c1", "lab_v1", "lab_c2", "lab_v2",
    "lab_c_unit", "lab_v_unit", "lab_molarity", "lab_volume", "lab_mass",
})


def _persist_js() -> str:
    return JS_PATH.read_text(encoding="utf-8")


def load_persisted_state() -> dict:
    """Read persisted small-input state from the browser, empty dict when absent.

    This runs exactly once near the top of main(), before any page is drawn.
    """
    try:
        comp = components.html(
            _persist_js(),
            height=0,
            scrolling=False,
            key="dl_persist_load",
        )
    except Exception:
        return {}
    if not isinstance(comp, dict):
        return {}
    seen = set()
    out = {}
    for k, v in comp.items():
        if k not in ALLOWED_TOPICS:
            continue
        if k in seen:
            continue
        seen.add(k)
        if k == "page" and v not in ("Home", "Molecule Analyzer", "AI Toxicity Prediction",
                                        "Compare Molecules", "Batch Screening",
                                        "Model Performance", "What This Model Knows", "Lab Tools",
                                        "Methodology & About"):
            continue
        if k == "dark_mode" and v not in ("0", "1"):
            continue
        if k == "presentation" and v not in ("0", "1"):
            continue
        if k in ("analyzer_name", "analyzer_smiles", "compare_custom",
                 "batch_csv", "batch_pasted", "lab_formula"):
            if not isinstance(v, str):
                continue
            v = v.strip()
            if v == "":
                continue
        if k in ("analyzer_example", "compare_names", "batch_sort", "batch_order",
                 "lab_tool"):
            if not isinstance(v, list):
                continue
            v = [str(x) for x in v if str(x).strip()]
            if not v:
                continue
        if k in ("analyzer_method", "perf_model", "perf_split", "tox_endpoint",
                 "lab_c_unit", "lab_v_unit"):
            if not isinstance(v, str):
                continue
        if k in ("lab_c1", "lab_v1", "lab_c2", "lab_v2", "lab_molarity",
                 "lab_volume", "lab_mass"):
            if not isinstance(v, (int, float)):
                continue
        out[k] = v
    return out


def save_persisted_state(state: dict) -> None:
    """Ask the browser to write the current small-input state to sessionStorage."""
    allowed = {k: v for k, v in state.items() if k in ALLOWED_TOPICS}
    try:
        components.html(
            _persist_js(),
            height=0,
            scrolling=False,
            key="dl_persist_save",
            args=[json.dumps(allowed, separators=(",", ":"))],
        )
    except Exception:
        return
