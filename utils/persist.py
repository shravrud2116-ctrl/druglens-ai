"""Tiny LOCAL custom component for DrugLens AI state persistence.

Two jobs only:
1. On the first Streamlit run, read `druglens_state_v1` from the browser's
   sessionStorage and send it back to Python.
2. On every Streamlit run, save the current small setting (page, theme, large
   screen mode) into that same sessionStorage entry.

Nothing leaves this browser tab. No CDN, no internet. No molecule data, files
or images are stored - only small text values.

Privacy line (honest): survives a refresh and is wiped when this tab is
closed. Some browsers can restore a closed tab and bring this back; the app
does not rely on that behaviour.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit.components.v1 as components

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
COMPONENT_DIR = STATIC_DIR / "persist_component"

# Declared once, when this module is imported.
_bridge = components.declare_component("dl_persist_bridge", path=str(COMPONENT_DIR))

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

PAGES = ("Home", "Molecule Analyzer", "AI Toxicity Prediction",
         "Compare Molecules", "Batch Screening", "Model Performance",
         "What This Model Knows", "Lab Tools", "Methodology & About")


def _valid(key: str, value):
    if key == "page":
        return value if value in PAGES else None
    if key in ("dark_mode", "presentation"):
        return value if value in ("0", "1") else None
    if key in ("analyzer_name", "analyzer_smiles", "compare_custom",
               "batch_csv", "batch_pasted", "lab_formula"):
        if not isinstance(value, str):
            return None
        text = value.strip()
        return text or None
    if key in ("analyzer_example", "compare_names", "batch_sort", "batch_order", "lab_tool"):
        if not isinstance(value, list):
            return None
        items = [str(x) for x in value if str(x).strip()]
        return items or None
    if key in ("analyzer_method", "perf_model", "perf_split", "tox_endpoint",
               "lab_c_unit", "lab_v_unit"):
        return value if isinstance(value, str) else None
    if key in ("lab_c1", "lab_v1", "lab_c2", "lab_v2", "lab_molarity",
               "lab_volume", "lab_mass"):
        return value if isinstance(value, (int, float)) else None
    return None


def load_persisted_state() -> dict:
    """Read persisted small-input state from the browser, empty dict when absent.

    This runs exactly once near the top of main(), before any page is drawn.
    """
    try:
        value = _bridge(default={}, report=True, key="dl_persist_load")
    except Exception:
        return {}
    if not isinstance(value, dict):
        return {}
    out = {}
    for key, raw in value.items():
        if key not in ALLOWED_TOPICS:
            continue
        cleaned = _valid(key, raw)
        if cleaned is not None:
            out[key] = cleaned
    return out


def _write(values: dict, key: str) -> None:
    allowed = {k: v for k, v in values.items() if k in ALLOWED_TOPICS}
    if not allowed:
        return
    try:
        _bridge(default=None, save=json.dumps(allowed, separators=(",", ":")), key=key)
    except Exception:
        return


def save_key(key_name: str, value: str) -> None:
    """Write ONE small setting to sessionStorage, keeping the other keys."""
    _write({key_name: value}, f"dl_persist_kv_{key_name}")


def save_persisted_state(state: dict) -> None:
    """Write several small settings to sessionStorage."""
    _write(state, "dl_persist_save")
