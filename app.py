"""DrugLens AI — AI-powered drug discovery platform.

Run it locally, or deploy it (see DEPLOY.md). Guests get every tool with no
account; nothing is sent to a server to store.

    pip install -r requirements.txt
    python train.py        # once: trains the 12 Tox21 models and writes the metrics
    streamlit run app.py

Every number on screen comes from one of four places:
  1. RDKit        - the chemistry toolkit that calculates structures and properties
  2. PubChem      - the NIH database used when you search by molecule name
  3. our model    - the Random Forests trained by train.py
  4. the user     - the values typed into the Lab Tools
There are no demo or placeholder values in this app.

The ten pages are plain functions at the bottom of this file. The shared
design system lives in utils/ui.py, chemistry in utils/chemistry.py, and the
model predictions in utils/predict.py.
"""

from __future__ import annotations

import json
import math
import random
import re
from html import escape

import pandas as pd
import py3Dmol
import streamlit as st
import streamlit.components.v1 as components

from utils import (branding, chemistry, glossary, hero, labtools, molecule_shapes, plots,
                   predict, pubchem, persist, saving, store, ui)
from utils.endpoints import ENDPOINT_INFO, ENDPOINTS

# ---------------------------------------------------------------------------
# Page setup — this must be the first Streamlit call in the file
# ---------------------------------------------------------------------------
_ICON_PATH = store.STATIC_DIR / "icon.png"
st.set_page_config(
    page_title="DrugLens AI · AI-powered drug discovery",
    page_icon=str(_ICON_PATH) if _ICON_PATH.exists() else "🧪",
    layout="wide",
    # "auto" keeps the menu open on laptops but collapsed on phones, where an
    # open sidebar would cover the content.
    initial_sidebar_state="auto",
)

MODEL_LABEL = store.PRIMARY_MODEL
MODEL_DISPLAY = {
    "RandomForest": "Random Forest",
    "LogisticRegression": "Logistic Regression",
    "XGBoost": "XGBoost",
    "ExtraTrees": "Extra Trees",
    "LightGBM": "LightGBM",
}
BATCH_ROW_LIMIT = 200


def model_display(name: str) -> str:
    """Human-readable model name for the screen (the file key stays technical)."""
    return MODEL_DISPLAY.get(name, name)

PAGE_OPTIONS: list[tuple[str, str]] = [
    ("Home", "🧭"),
    ("Molecule Analyzer", "🔬"),
    ("AI Toxicity Prediction", "🧪"),
    ("Compare Molecules", "⚖️"),
    ("Batch Screening", "📋"),
    ("Model Performance", "📈"),
    ("What This Model Knows", "🧭"),
    ("Lab Tools", "🧮"),
    ("Methodology & About", "📚"),
]
PAGE_NAMES = [name for name, _ in PAGE_OPTIONS]
PAGE_ICONS = dict(PAGE_OPTIONS)


# ---------------------------------------------------------------------------
# Cached loaders: files are read once, models are loaded once
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def metrics_table() -> pd.DataFrame:
    return store.load_metrics()


@st.cache_data(show_spinner=False)
def comparison_table() -> pd.DataFrame:
    return store.load_comparison()


@st.cache_data(show_spinner=False)
def importance_table() -> pd.DataFrame:
    return store.load_feature_importance()


@st.cache_data(show_spinner=False)
def descriptor_importance() -> dict:
    return store.load_descriptor_importance()


@st.cache_data(show_spinner=False)
def dataset_stats() -> dict:
    return store.load_dataset_stats()


@st.cache_data(show_spinner=False)
def roc_data() -> dict:
    return store.load_roc()


@st.cache_data(show_spinner=False)
def confusion_data() -> dict:
    return store.load_confusion()


@st.cache_data(show_spinner=False)
def summary_data() -> dict:
    return store.load_training_summary()


@st.cache_data(show_spinner=False)
def examples_data() -> list[dict]:
    return store.load_examples()


@st.cache_data(show_spinner=False)
def analyze_cached(smiles: str) -> dict:
    """All RDKit properties for a SMILES string (cached by SMILES)."""
    properties, error = chemistry.analyze(smiles)
    if properties is None:
        raise ValueError(error)
    return properties


@st.cache_data(show_spinner=False)
def predict_cached(smiles: str) -> dict:
    """All 12 assay probabilities for a SMILES string (cached by SMILES)."""
    return predict.predict_all(smiles)


@st.cache_data(show_spinner=False, ttl=86400)
def lookup_cached(name: str) -> dict:
    """PubChem name lookup, cached for a day so repeated names are instant."""
    return pubchem.lookup_name(name)


@st.cache_data(show_spinner=False, ttl=86400)
def smiles_name_cached(smiles: str) -> dict | None:
    """PubChem lookup by SMILES, cached for a day. None when the name is unknown."""
    return pubchem.lookup_smiles(smiles)


@st.cache_data(show_spinner=False)
def image_cached(smiles: str) -> bytes:
    """The 2D drawing, rendered by RDKit."""
    mol, error = chemistry.parse_smiles(smiles)
    if mol is None:
        raise ValueError(error)
    return chemistry.render_2d_png(mol)


@st.cache_data(show_spinner=False)
def highlighted_image(smiles: str, atoms: tuple[int, ...]) -> bytes | None:
    """The real molecule with one fingerprint fragment's atoms highlighted."""
    mol, _error = chemistry.parse_smiles(smiles)
    if mol is None:
        return None
    return chemistry.render_highlighted_png(mol, list(atoms))


@st.cache_data(show_spinner=False)
def molblock_cached(smiles: str) -> tuple[str | None, str | None]:
    return chemistry.embed_3d(smiles)


@st.cache_data(show_spinner=False)
def familiarity_cached(smiles: str) -> dict:
    """Nearest training neighbour per assay (real Tanimoto similarity)."""
    return predict.familiarity_all(smiles)


@st.cache_data(show_spinner=False)
def tox21_cached(smiles: str) -> dict | None:
    """Exact measured Tox21 record for this molecule, when one exists."""
    return predict.tox21_record(smiles)


@st.cache_data(show_spinner=False)
def shap_cached(smiles: str, endpoint: str) -> dict | None:
    return predict.shap_explanation(smiles, endpoint)


@st.cache_data(show_spinner=False)
def threshold_metrics(endpoint: str, threshold: float, split: str = "test") -> dict | None:
    """Precision, recall, F1 and confusion counts from the saved probabilities."""
    try:
        frame = store.load_probabilities()
    except Exception:
        return None
    subset = frame[
        (frame["endpoint"] == endpoint)
        & (frame["split"] == split)
        & (frame["model"] == store.PRIMARY_MODEL)
    ]
    if subset.empty:
        return None
    labels = subset["y_true"].to_numpy()
    probabilities = subset["prob"].to_numpy()
    predicted = (probabilities >= threshold).astype(int)
    tp = int(((predicted == 1) & (labels == 1)).sum())
    fp = int(((predicted == 1) & (labels == 0)).sum())
    fn = int(((predicted == 0) & (labels == 1)).sum())
    tn = int(((predicted == 0) & (labels == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "precision": precision, "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        "accuracy": (tp + tn) / max(1, tp + tn + fp + fn),
        "n_positive": int(labels.sum()), "n_samples": int(len(labels)),
    }


@st.cache_resource(show_spinner=False)
def model_bundle() -> dict:
    """Load all 12 Random Forests once for the whole session."""
    return {endpoint: store.load_model(endpoint, MODEL_LABEL) for endpoint in ENDPOINTS}


def models_ready() -> bool:
    return store.is_trained()


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def fmt(value, decimals: int = 2) -> str:
    """Format a number for display; '—' when it is missing."""
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(number):
        return "—"
    return f"{number:.{decimals}f}"


def goto(page: str) -> None:
    """Ask the next run to switch page (safe: widgets are already created)."""
    st.session_state["goto"] = page
    st.rerun()


def sync_page() -> None:
    st.query_params["page"] = st.session_state.get("nav", PAGE_NAMES[0])
    # A page was chosen from the sidebar. The script below closes the menu on a
    # phone only; a laptop keeps it open.
    st.session_state["_close_sidebar"] = True


def sync_theme() -> None:
    st.query_params["theme"] = "dark" if st.session_state.get("dark_mode") else "light"


def header_chips() -> list[str]:
    chips = ['<span class="dl-dot live"></span><b>Tox21</b> · 12 assays', f"Model · <b>{model_display(MODEL_LABEL)}</b>"]
    if models_ready():
        summary = summary_data()
        chips.append(f'<b>{summary["molecules_total"]:,}</b> molecules')
        chips.append(
            f'mean test ROC-AUC <b>{summary["mean_test_roc_auc_random_forest"]:.3f}</b>'
        )
    else:
        chips.append("Models not trained yet")
    return chips


_CLOSE_SIDEBAR_JS = """
<script>
(function () {
  var parentWin;
  try { parentWin = window.parent; } catch (e) { return; }
  var doc = parentWin.document;

  // Phones: close the menu, because it covers the page.
  // Laptops: keep it open, so the next page stays one click away.
  var narrow = parentWin.matchMedia
    ? parentWin.matchMedia('(max-width: 767px)').matches
    : parentWin.innerWidth < 768;
  if (!narrow) { return; }

  function sidebarOpen() {
    var bar = doc.querySelector('[data-testid="stSidebar"]');
    if (!bar) { return false; }
    var box = bar.getBoundingClientRect();
    return box.width > 1 && box.left >= 0;
  }

  function collapseButton() {
    return doc.querySelector('[data-testid="stSidebarCollapseButton"] button')
        || doc.querySelector('[data-testid="stSidebarCollapseButton"]')
        || doc.querySelector('[data-testid="stSidebar"] button[kind="headerNoPadding"]');
  }

  // A page change re-renders the page, so one click can arrive too early.
  // Keep clicking while the menu is still open, then stop.
  var tries = 0;
  function step() {
    tries += 1;
    if (tries > 20 || !sidebarOpen()) { return; }
    var btn = collapseButton();
    if (btn) { btn.click(); }
    setTimeout(step, 350);
  }
  setTimeout(step, 400);
})();
</script>
"""


def close_sidebar_once() -> None:
    """Close the sidebar after a page was chosen from it, on phones only."""
    if not st.session_state.pop("_close_sidebar", False):
        return
    components.html(_CLOSE_SIDEBAR_JS, height=0, scrolling=False)


_GLOSSARY_JS = r"""
<script>
(function () {
  var doc, win;
  try { doc = window.parent.document; win = window.parent; } catch (e) { return; }
  if (!doc || !doc.body) { return; }

  var TERMS = __TERMS__;

  // ---------- lookups ----------
  var byLower = {};
  var keys = Object.keys(TERMS);
  for (var i = 0; i < keys.length; i++) {
    byLower[keys[i].toLowerCase()] = TERMS[keys[i]];
  }
  keys.sort(function (a, b) { return b.length - a.length; });

  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  var pattern = new RegExp('(?<![\\w-])(' + keys.map(esc).join('|') + ')(?![\\w-])', 'gi');

  // This script NEVER changes the page. It only reads the text under the
  // pointer, so React (which owns the page) can remove and rebuild any part of
  // it without an error. The dotted line comes from the browser's Highlight
  // API, which paints a mark over text without adding elements.

  // ---------- styles, added once, outside React's area ----------
  if (!doc.getElementById('dl-glossary-style')) {
    var style = doc.createElement('style');
    style.id = 'dl-glossary-style';
    style.textContent = [
      '::highlight(dl-term){text-decoration:underline dotted currentColor;',
      '  text-underline-offset:3px;background-color:rgba(45,212,191,.10)}',
      '.dl-tip{position:fixed;z-index:2147483000;max-width:320px;padding:10px 12px;',
      '  border-radius:9px;background:#0b151d;color:#e9f5f2;border:1px solid #2dd4bf;',
      '  box-shadow:0 10px 28px rgba(0,0,0,.38);pointer-events:none;text-align:left;',
      '  font:400 13px/1.5 "Segoe UI",system-ui,-apple-system,sans-serif;white-space:normal}',
      '.dl-tip[hidden]{display:none}',
      '.dl-tip b{color:#5eead4;display:block;margin-bottom:2px;font-weight:600}',
      '@media (max-width:767px){.dl-tip{max-width:min(320px,calc(100vw - 24px));font-size:13.5px}}'
    ].join('');
    (doc.head || doc.documentElement).appendChild(style);
  }

  // ---------- one tooltip box for the whole page ----------
  var tip = doc.getElementById('dl-glossary-tip');
  if (!tip) {
    tip = doc.createElement('div');
    tip.id = 'dl-glossary-tip';
    tip.className = 'dl-tip';
    tip.setAttribute('role', 'tooltip');
    tip.hidden = true;
    (doc.body || doc.documentElement).appendChild(tip);
  }

  function show(word, meaning, rect) {
    var key = word + '|' + meaning;
    if (tip.getAttribute('data-for') !== key) {
      tip.innerHTML = '';
      var head = doc.createElement('b');
      head.textContent = word;
      tip.appendChild(head);
      tip.appendChild(doc.createTextNode(meaning));
      tip.setAttribute('data-for', key);
    }
    tip.hidden = false;
    tip.style.left = '0px';
    tip.style.top = '0px';
    var tw = tip.offsetWidth;
    var th = tip.offsetHeight;
    var vw = win.innerWidth || doc.documentElement.clientWidth;
    var vh = win.innerHeight || doc.documentElement.clientHeight;
    var left = rect.left + rect.width / 2 - tw / 2;
    left = Math.min(Math.max(8, left), Math.max(8, vw - tw - 8));
    var top = rect.top - th - 10;
    if (top < 8) { top = rect.bottom + 12; }
    if (top + th > vh - 8) { top = Math.max(8, vh - th - 8); }
    tip.style.left = Math.round(left) + 'px';
    tip.style.top = Math.round(top) + 'px';
  }

  function hide() {
    if (!tip.hidden) { tip.hidden = true; }
    if (doc.documentElement) { doc.documentElement.style.cursor = ''; }
  }

  // ---------- what word is under this point ----------
  var SKIP = 'SCRIPT,STYLE,CODE,PRE,TEXTAREA,INPUT,SELECT,OPTION,.dl-tip';

  function caretAt(x, y) {
    var r = null;
    try {
      if (doc.caretRangeFromPoint) {
        r = doc.caretRangeFromPoint(x, y);
      } else if (doc.caretPositionFromPoint) {
        var p = doc.caretPositionFromPoint(x, y);
        if (p && p.offsetNode) {
          r = doc.createRange();
          r.setStart(p.offsetNode, p.offset || 0);
          r.collapse(true);
        }
      }
    } catch (e) { return null; }
    if (!r || !r.startContainer || r.startContainer.nodeType !== 3) { return null; }
    var node = r.startContainer;
    var parent = node.parentElement;
    if (!parent || !parent.closest) { return null; }
    if (parent.closest(SKIP)) { return null; }
    return { node: node, offset: r.startOffset };
  }

  function termAt(x, y) {
    var hit = caretAt(x, y);
    if (!hit) { return null; }
    var text = hit.node.nodeValue || '';
    if (text.length < 2) { return null; }
    // A caret sits between two letters, so try both sides of it.
    var spots = [hit.offset, hit.offset - 1];
    for (var s = 0; s < spots.length; s++) {
      var idx = spots[s];
      if (idx < 0 || idx >= text.length) { continue; }
      pattern.lastIndex = 0;
      var m;
      while ((m = pattern.exec(text)) !== null) {
        var start = m.index;
        var end = start + m[0].length;
        if (idx < start || idx >= end) { continue; }
        var meaning = byLower[m[0].toLowerCase()];
        if (!meaning) { continue; }
        var rr = doc.createRange();
        rr.setStart(hit.node, start);
        rr.setEnd(hit.node, end);
        var rect = rr.getBoundingClientRect();
        if (!rect || (!rect.width && !rect.height)) { continue; }
        return { word: m[0], meaning: meaning, rect: rect };
      }
    }
    return null;
  }

  // ---------- dotted underline, painted without touching the page ----------
  var canHighlight = !!(win.CSS && win.CSS.highlights && win.Highlight);
  var paintTimer = null;

  function paint() {
    if (!canHighlight) { return; }
    var ranges = [];
    var roots = [
      doc.querySelector('[data-testid="stMainBlockContainer"]'),
      doc.querySelector('[data-testid="stSidebar"]')
    ];
    for (var r = 0; r < roots.length; r++) {
      var root = roots[r];
      if (!root) { continue; }
      var walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
        acceptNode: function (node) {
          if (!node.nodeValue || node.nodeValue.length < 2) {
            return NodeFilter.FILTER_REJECT;
          }
          var p = node.parentElement;
          if (!p || !p.closest || p.closest(SKIP)) { return NodeFilter.FILTER_REJECT; }
          return NodeFilter.FILTER_ACCEPT;
        }
      });
      var node;
      while ((node = walker.nextNode())) {
        var text = node.nodeValue;
        pattern.lastIndex = 0;
        var m;
        while ((m = pattern.exec(text)) !== null) {
          if (!byLower[m[0].toLowerCase()]) { continue; }
          var rr = doc.createRange();
          rr.setStart(node, m.index);
          rr.setEnd(node, m.index + m[0].length);
          ranges.push(rr);
        }
      }
    }
    try {
      var hl = new win.Highlight();
      for (var k = 0; k < ranges.length; k++) { hl.add(ranges[k]); }
      win.CSS.highlights.set('dl-term', hl);
    } catch (e) { canHighlight = false; }
  }

  function paintSoon() {
    if (paintTimer) { return; }
    paintTimer = win.setTimeout(function () {
      paintTimer = null;
      paint();
    }, 350);
  }

  paint();
  var tries = 0;
  var warm = win.setInterval(function () {
    tries += 1;
    paint();
    if (tries > 14) { win.clearInterval(warm); }
  }, 700);

  try {
    var observer = new MutationObserver(paintSoon);
    observer.observe(doc.body, { childList: true, subtree: true, characterData: true });
  } catch (e) { /* older browser: the timed paint above still works */ }

  // ---------- mouse: show on hover, hide when it moves away ----------
  var lastX = 0, lastY = 0, frame = 0;

  doc.addEventListener('mousemove', function (e) {
    lastX = e.clientX;
    lastY = e.clientY;
    if (frame) { return; }
    frame = win.requestAnimationFrame(function () {
      frame = 0;
      var hit = termAt(lastX, lastY);
      if (hit) {
        show(hit.word, hit.meaning, hit.rect);
        if (doc.documentElement) { doc.documentElement.style.cursor = 'help'; }
      } else {
        hide();
      }
    });
  }, true);

  doc.addEventListener('mouseleave', hide, true);

  // ---------- phone: a tap shows one meaning, another tap hides it ----------
  doc.addEventListener('touchstart', function (e) {
    var t = e.touches && e.touches[0];
    if (!t) { return; }
    var hit = termAt(t.clientX, t.clientY);
    if (hit) { show(hit.word, hit.meaning, hit.rect); } else { hide(); }
  }, { passive: true, capture: true });

  doc.addEventListener('click', function (e) {
    if (e.detail === 0) { return; }
    if (!termAt(e.clientX, e.clientY)) { hide(); }
  }, true);

  doc.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { hide(); }
  }, true);

  doc.addEventListener('scroll', hide, true);
  win.addEventListener('resize', hide);
})();
</script>
"""


def glossary_script() -> str:
    """Build the hover/tap glossary script with the plain-word meanings."""
    payload = json.dumps(glossary.TERMS, ensure_ascii=False).replace("</", "<\\/")
    return _GLOSSARY_JS.replace("__TERMS__", payload)


def page_transition(page: str) -> None:
    """Remember the page. (The old container-wide fade was removed on purpose.)

    Animating the whole block container made Streamlit's outgoing elements stay
    faintly visible while the new page faded in. Cards and bars still animate in
    on their own, which never leaves a ghost of the previous page.
    """
    st.session_state["_animated_page"] = page


_VIEWER_TEMPLATE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link href="/app/static/fonts/fonts.css" rel="stylesheet">
<style>
html,body{margin:0;padding:0;background:transparent;font-family:'Inter',system-ui,sans-serif;color:__TEXT__;}
.bar{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:0 2px 6px;flex-wrap:wrap;}
.group{display:flex;align-items:center;gap:6px;}
button{font-family:'Sora','Inter',sans-serif;font-size:12px;font-weight:600;padding:0 12px;border-radius:10px;
  border:1px solid __BORDER__;background:__CARD_ALT__;color:__TEXT__;cursor:pointer;
  min-width:44px;min-height:44px;line-height:1;touch-action:manipulation;}
button:hover{border-color:__BRAND__;}
button:focus-visible{outline:2px solid __BRAND__;outline-offset:2px;}
button.round{font-size:19px;font-weight:500;padding:0;}
.readout{font-size:11px;color:__MUTED__;min-width:44px;text-align:center;font-variant-numeric:tabular-nums;}
.hint{font-size:11px;color:__MUTED__;}
</style></head><body>
<div class="bar">
  <div class="group" role="group" aria-label="3D zoom controls">
    <button id="dl-out" class="round" type="button" aria-label="Zoom out" title="Zoom out">\u2212</button>
    <span id="dl-readout" class="readout" aria-live="polite">1.00\u00d7</span>
    <button id="dl-in" class="round" type="button" aria-label="Zoom in" title="Zoom in">+</button>
    <button id="dl-reset" type="button" title="Fit the molecule in the view again">Reset view</button>
  </div>
  <button id="dl-spin" type="button" aria-pressed="true">Pause rotation</button>
</div>
<div class="hint">Drag to rotate \u00b7 scroll or pinch to zoom gently (about 4% per step)</div>
<!-- Try our own static copy first (offline use). Streamlit Community Cloud does
     not serve ./static, so if the global is still missing, load the same
     version from the public CDN that py3Dmol uses. -->
<script src="/app/static/3Dmol-min.js"></script>
<script>
if (!window.$3Dmol) {
  document.write('<script src="https://cdn.jsdelivr.net/npm/3dmol@3.0.0/build/3Dmol-min.js"></' + 'script>');
}
</script>
__VIEWER__
<script>
(function() {
  var uid = '__UID__';
  var box = document.getElementById('3dmolviewer_' + uid) ||
            document.querySelector('.viewer_3Dmoljs') ||
            document.body;
  var spinBtn = document.getElementById('dl-spin');
  var inBtn = document.getElementById('dl-in');
  var outBtn = document.getElementById('dl-out');
  var resetBtn = document.getElementById('dl-reset');
  var readout = document.getElementById('dl-readout');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var spinning = !reduce;

  // Zoom is controlled here, not by 3Dmol.js's own wheel handler. One step
  // changes the camera distance by 4%, and the total is clamped, so a molecule
  // can never vanish or fill the screen unreadably.
  var STEP = 0.04;
  var MIN = 0.55;   // closest: 55% of the fitted camera distance
  var MAX = 2.20;   // furthest: 220% of the fitted camera distance
  var level = 1.0;
  window.__dlZoom = {
    level: 1.0, min: MIN, max: MAX, steps: 0, camera: null, uid: uid,
    distance: function () { return cameraDistance(viewer()); }
  };

  function viewer() { return window['viewer_' + uid]; }
  function cameraDistance(v) {
    // 3Dmol.js itself defines zoom as (CAMERA_Z - z) / factor, so this is the
    // real camera distance and the honest number to test against.
    try { return v.CAMERA_Z - v.rotationGroup.position.z; } catch (e) { return null; }
  }
  function record(v) {
    window.__dlZoom.level = level;
    window.__dlZoom.camera = cameraDistance(v);
    if (readout) { readout.textContent = level.toFixed(2) + '\u00d7'; }
  }
  function apply(factor) {
    var v = viewer();
    if (!v) { return; }
    var target = Math.min(MAX, Math.max(MIN, level * factor));
    var applied = target / level;
    if (Math.abs(applied - 1) < 1e-4) { return; }
    v.zoom(applied);
    v.render();
    level = target;
    window.__dlZoom.steps += 1;
    record(v);
  }
  function reset() {
    var v = viewer();
    if (!v) { return; }
    v.zoomTo();
    v.render();
    level = 1.0;
    record(v);
  }

  // One wheel notch is about deltaY = 100. Trackpads send many small values and
  // some browsers send lines or pages, so normalise first and clamp hard.
  box.addEventListener('wheel', function (event) {
    event.preventDefault();
    event.stopPropagation();
    var dy = event.deltaY || 0;
    if (event.deltaMode === 1) { dy *= 16; }
    else if (event.deltaMode === 2) { dy *= 400; }
    dy = Math.max(-120, Math.min(120, dy));
    var notches = dy / 100;
    apply(Math.pow(1 + STEP, -notches));
  }, { passive: false, capture: true });

  // Two-finger pinch: gentle and smoothed. One finger is left to 3Dmol.js so
  // drag-to-rotate still works, and the page still scrolls outside the viewer.
  var pinch = null;
  function spread(touches) {
    var dx = touches[0].clientX - touches[1].clientX;
    var dy = touches[0].clientY - touches[1].clientY;
    return Math.sqrt(dx * dx + dy * dy) || 1;
  }
  box.addEventListener('touchstart', function (event) {
    if (event.touches.length === 2) {
      event.preventDefault();
      event.stopPropagation();
      pinch = { distance: spread(event.touches), level: level };
    }
  }, { passive: false, capture: true });
  box.addEventListener('touchmove', function (event) {
    if (event.touches.length === 2) {
      event.preventDefault();
      event.stopPropagation();
      if (!pinch) { pinch = { distance: spread(event.touches), level: level }; return; }
      var ratio = spread(event.touches) / pinch.distance;
      // Square root damps the pinch: fingers twice as far apart = 1.41x zoom.
      apply((pinch.level * Math.sqrt(ratio)) / level);
    }
  }, { passive: false, capture: true });
  box.addEventListener('touchend', function () { pinch = null; }, { capture: true });
  box.addEventListener('touchcancel', function () { pinch = null; }, { capture: true });

  inBtn.addEventListener('click', function () { apply(1 + STEP); });
  outBtn.addEventListener('click', function () { apply(1 / (1 + STEP)); });
  resetBtn.addEventListener('click', reset);

  function syncSpin() {
    spinBtn.textContent = spinning ? 'Pause rotation' : 'Resume rotation';
    spinBtn.setAttribute('aria-pressed', spinning ? 'true' : 'false');
  }
  syncSpin();
  var ready = window['viewer_ready_' + uid];
  if (ready && ready.then) {
    ready.then(function (v) { v.spin(spinning); v.render(); record(v); syncSpin(); });
  } else {
    record(viewer());
  }
  spinBtn.addEventListener('click', function () {
    spinning = !spinning;
    var v = viewer();
    if (v) { v.spin(spinning); v.render(); }
    syncSpin();
  });
})();
</script></body></html>"""


def viewer_html(molblock: str, theme: str, height: int = 380) -> str:
    """A real 3D viewer (py3Dmol / 3Dmol.js) with gentle, bounded zoom.

    3Dmol.js loads from our own static folder when it is served (offline use),
    and from its public CDN when it is not (Streamlit Community Cloud).
    """
    palette = ui.colors(theme)
    view = py3Dmol.view(width=760, height=height)
    view.addModel(molblock, "sdf")
    view.setStyle(
        {
            "stick": {"radius": 0.13, "colorscheme": "Jmol"},
            "sphere": {"scale": 0.24, "colorscheme": "Jmol"},
        }
    )
    # The element symbol sits on every atom, so a viewer can name each colour.
    # The molecule carries no hydrogens (chemistry.embed_3d removes them), so no
    # label is a bare "H".
    view.addPropertyLabels(
        "elem",
        {},
        {
            "fontColor": "white",
            "fontSize": 13,
            "showBackground": True,
            "backgroundColor": "#0E2733",
            "backgroundOpacity": 0.62,
            "inFront": True,
            "alignment": "center",
        },
    )
    view.setBackgroundColor(palette["card"])
    view.zoomTo()
    viewer_markup = view._make_html()
    viewer_markup = viewer_markup.replace("width: 760px", "width: 100%")
    uid = view.uniqueid

    return (
        _VIEWER_TEMPLATE.replace("__VIEWER__", viewer_markup)
        .replace("__UID__", uid)
        .replace("__TEXT__", palette["text"])
        .replace("__MUTED__", palette["muted"])
        .replace("__CARD_ALT__", palette["card_alt"])
        .replace("__BORDER__", palette["border_strong"])
        .replace("__BRAND__", palette["brand"])
    )


def run_analysis(smiles: str, label: str, source: str, feedback=None) -> bool:
    """Analyse a SMILES, predict its assays, and remember it for other pages."""
    slot = feedback or st.empty()
    slot.markdown(ui.spinner("Reading the structure with RDKit…"), unsafe_allow_html=True)
    try:
        properties = analyze_cached(smiles)
    except ValueError as error:
        slot.empty()
        st.error(str(error))
        return False

    prediction = None
    if models_ready():
        slot.markdown(ui.spinner("Running the 12 assay models…"), unsafe_allow_html=True)
        try:
            prediction = predict_cached(properties["canonical_smiles"])
        except Exception as error:  # models missing or unreadable — keep chemistry working
            st.warning(f"The chemistry is ready, but the toxicity models did not run: {error}")
    slot.empty()

    st.session_state["analysis"] = {
        "smiles": properties["canonical_smiles"],
        "label": label,
        "source": source,
        "props": properties,
        "prediction": prediction,
    }
    return True


def interpretation(props: dict) -> str:
    """Short plain-English reading of the real property values."""
    sentences = []
    weight = props["molecular_weight"]
    # Read the limits from chemistry.py so the wording can never drift from the rule.
    weight_limit = chemistry.LIPINSKI_LIMITS["molecular_weight"]
    logp_limit = chemistry.LIPINSKI_LIMITS["logp"]
    sentences.append(
        f"It weighs {weight:.1f} Da"
        + (
            f" — under the {weight_limit:.0f} Da Rule-of-5 limit."
            if weight <= weight_limit
            else f" — above the {weight_limit:.0f} Da Rule-of-5 limit."
        )
    )
    logp = props["logp"]
    if logp > logp_limit:
        sentences.append(
            f"LogP is {logp:.2f}: quite greasy, which can make it harder to dissolve and absorb."
        )
    elif logp < 0:
        sentences.append(f"LogP is {logp:.2f}: quite water-loving, so it will prefer water to fat.")
    else:
        sentences.append(f"LogP is {logp:.2f}: in the range usually linked to good oral absorption.")
    sentences.append(
        f"Polar surface area is {props['tpsa']:.1f} Å² with {props['hbd']} donor(s) and "
        f"{props['hba']} acceptor(s) of hydrogen bonds"
        + (" — within the Veber limits." if props["veber_passed"] else " — outside at least one Veber limit.")
    )
    qed = props["qed"]
    if qed >= 0.7:
        judgement = "an excellent drug-likeness score"
    elif qed >= 0.5:
        judgement = "a reasonable drug-likeness score"
    else:
        judgement = "a low drug-likeness score"
    sentences.append(f"QED is {qed:.2f}, {judgement} (QED combines eight properties into one 0–1 number).")
    return " ".join(sentences)


# ---------------------------------------------------------------------------
# Page 1 — Home / Dashboard
# ---------------------------------------------------------------------------
def page_home(theme: str) -> None:
    if not models_ready():
        ui.html(
            st,
            ui.card(
                "Training files not found",
                ui.note(
                    "This page reads the metrics that <b>train.py</b> produces. Run "
                    "<code>python train.py</code> once in the project folder, then reload this page.",
                    "warn",
                ),
                classes="",
            ),
        )
        return

    summary = summary_data()
    dataset = dataset_stats()
    hero.hero(
        st,
        {
            "molecules": int(summary["molecules_total"]),
            "endpoints": int(summary["endpoints_trained"]),
            "auc": f'{summary["mean_test_roc_auc_random_forest"]:.3f}',
            "best": f'{summary["best_endpoint"]} ({summary["best_endpoint_roc_auc"]:.2f})',
            "shapes": molecule_shapes.shapes(),
        },
        theme,
    )

    ui.counting_stats(
        st,
        [
            {
                "label": "Molecules trained on",
                "value": int(summary["molecules_trained"]),
                "decimals": 0,
                "prefix": "",
                "suffix": "",
                "sub": f'train split of {dataset["clean_rows"]:,} cleaned molecules',
            },
            {
                "label": "Best test ROC-AUC",
                "value": float(summary["best_endpoint_roc_auc"]),
                "decimals": 3,
                "prefix": "",
                "suffix": "",
                "sub": f'{summary["best_endpoint"]} on unseen scaffolds',
            },
            {
                "label": "Tox21 endpoints",
                "value": int(summary["endpoints_trained"]),
                "decimals": 0,
                "prefix": "",
                "suffix": "",
                "sub": "assays, each with its own model",
            },
            {
                "label": "Mean test ROC-AUC",
                "value": float(summary["mean_test_roc_auc_random_forest"]),
                "decimals": 3,
                "prefix": "",
                "suffix": "",
                "sub": "average across all 12 assays",
            },
        ],
        theme,
    )

    ui.html(
        st,
        ui.section(
            "How it works",
            "From a molecule to a prediction in four steps",
            "Each step is real: the molecules come from Tox21, the numbers come from RDKit, and the models were trained on this machine.",
        ),
    )
    ui.html(
        st,
        ui.flow(
            [
                ("01 · Data", "Tox21 measurements", f'{dataset["clean_rows"]:,} unique molecules with up to 12 assay labels from the MoleculeNet release.'),
                ("02 · Features", "Numbers for the model", f'{dataset["feature_set"]["total_features"]:,} inputs per molecule: {dataset["feature_set"]["morgan_bits"]:,} fingerprint bits plus {len(dataset["feature_set"]["descriptors"])} descriptors.'),
                ("03 · Model", f'{summary["endpoints_trained"]} {model_display(summary.get("primary_model", store.PRIMARY_MODEL))} models', f'Trained on a scaffold split ({dataset["split"]["train_molecules"]:,} / {dataset["split"]["valid_molecules"]:,} / {dataset["split"]["test_molecules"]:,}).'),
                ("04 · Prediction", "Probability per assay", "Each assay gets a probability, a risk band, and the substructures the model leans on."),
            ]
        ),
    )

    ui.html(st, ui.section("Workspace", "Three things you can do right now"))
    column_a, column_b, column_c = st.columns(3, gap="medium")
    with column_a:
        ui.html(
            st,
            ui.card(
                "Analyze a molecule",
                '<p class="dl-muted">Draw it in 2D and 3D, read its 12 measured properties, and check it against Rule of 5, Veber, QED and PAINS.</p>',
            ),
        )
    with column_b:
        ui.html(
            st,
            ui.card(
                "Predict assay activity",
                '<p class="dl-muted">See how the 12 trained models score the molecule, with risk bands and the substructures behind each call.</p>',
            ),
        )
    with column_c:
        ui.html(
            st,
            ui.card(
                "Screen a batch",
                '<p class="dl-muted">Upload a CSV of SMILES, run every row through the models, and download a results table.</p>',
            ),
        )

    action_a, action_b, action_c = st.columns(3, gap="medium")
    with action_a:
        if st.button("Open the analyzer", width="stretch"):
            goto("Molecule Analyzer")
    with action_b:
        if st.button("See the predictions", width="stretch"):
            goto("AI Toxicity Prediction")
    with action_c:
        if st.button("Screen a batch", width="stretch"):
            goto("Batch Screening")

    example_col, note_col = st.columns([1, 2], gap="medium")
    with example_col:
        if st.button("Try an example molecule", type="primary", width="stretch"):
            example = random.choice(examples_data())
            st.session_state["pending_smiles"] = example["smiles"]
            st.session_state["pending_name"] = example["name"]
            goto("Molecule Analyzer")
    with note_col:
        ui.html(
            st,
            f'<p class="dl-muted" style="margin-top:12px">Loads one of the {len(examples_data())} reference '
            f'molecules ({", ".join(item["name"] for item in examples_data())}) that were fetched from '
            "PubChem into the analyzer.</p>",
        )

    left, right = st.columns(2, gap="medium")
    with left:
        ui.html(
            st,
            ui.card(
                "What this platform does",
                '<p class="dl-muted">It turns a structure into the numbers a medicinal chemist would '
                "check first, then asks 12 machine-learning models whether the molecule looks active "
                "in each Tox21 lab assay. It is a screening aid: fast, transparent and reproducible.</p>",
                classes="",
            ),
        )
    with right:
        ui.html(
            st,
            ui.card(
                "What it does not do",
                '<p class="dl-muted">It does not tell you whether a molecule is safe in humans. Tox21 '
                "measures cell-based lab assays, not whole-body safety, dose or side effects. A low "
                "probability here is a hint, never a guarantee.</p>",
                classes="",
            ),
        )


# ---------------------------------------------------------------------------
# Page 2 — Molecule Analyzer
# ---------------------------------------------------------------------------
def page_analyzer(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "Tool 01 · Structure",
            "Molecule analyzer",
            "Search by name, paste a SMILES string, or pick a reference compound. Every number below is "
            "calculated from the structure by RDKit — nothing is typed in by hand.",
        ),
    )

    pending_smiles = st.session_state.pop("pending_smiles", None)
    pending_name = st.session_state.pop("pending_name", None)
    if pending_smiles:
        run_analysis(pending_smiles, pending_name or "Reference molecule", "PubChem reference")

    examples = examples_data()
    method = st.radio(
        "Input method",
        ["Search by name", "Paste a SMILES", "Choose an example"],
        horizontal=True,
        label_visibility="collapsed",
    )

    picked = None
    text = ""
    with st.form("analyzer_form"):
        if method == "Search by name":
            text = st.text_input(
                "Molecule name",
                placeholder="Type a molecule name",
                help="The name is sent to PubChem (NIH) and the structure comes back from there.",
            )
        elif method == "Paste a SMILES":
            text = st.text_input(
                "SMILES string",
                placeholder="Type or paste a SMILES string",
                help="SMILES is a text notation for a structure, e.g. the atoms and bonds written in order.",
            )
        else:
            names = [item["name"] for item in examples]
            chosen_name = st.selectbox("Reference molecule", names, index=0)
            picked = next(item for item in examples if item["name"] == chosen_name)
            st.caption(f'PubChem CID {picked["cid"]} · {picked["formula"]}')
        submitted = st.form_submit_button("Analyze molecule", type="primary")

    if submitted:
        if method == "Choose an example":
            run_analysis(picked["smiles"], picked["name"], f'PubChem CID {picked["cid"]}')
        elif method == "Search by name":
            if not text.strip():
                st.error("Type a molecule name first — for example ibuprofen, or your own compound name.")
            else:
                slot = st.empty()
                slot.markdown(
                    ui.spinner(f"Asking PubChem about “{escape(text.strip())}”…"), unsafe_allow_html=True
                )
                try:
                    record = lookup_cached(text.strip())
                except pubchem.PubChemError as error:
                    slot.empty()
                    st.error(str(error))
                else:
                    slot.empty()
                    run_analysis(record["smiles"], record["title"], f'PubChem CID {record["cid"]}')
        else:
            if not text.strip():
                st.error("Paste a SMILES string first, or switch to “Search by name”.")
            else:
                pasted = text.strip()
                slot = st.empty()
                slot.markdown(
                    ui.spinner("Reading the structure and asking PubChem for its name…"),
                    unsafe_allow_html=True,
                )
                record = smiles_name_cached(pasted)
                slot.empty()
                if record and record.get("name"):
                    label = record["name"]
                    source = f'SMILES input · PubChem CID {record["cid"]}'
                else:
                    label = "Your molecule"
                    source = "SMILES input"
                run_analysis(pasted, label, source)

    analysis = st.session_state.get("analysis")
    if not analysis:
        ui.html(
            st,
            ui.empty_state(
                "🔬",
                "Enter a molecule name or SMILES to begin",
                "You will get a 2D structure, an interactive 3D model, 12 measured properties, "
                "the Rule of 5 and Veber checks, a QED score and PAINS alerts.",
            ),
        )
        return

    render_analysis(theme, analysis)


def render_analysis(theme: str, analysis: dict) -> None:
    props = analysis["props"]
    smiles = analysis["smiles"]
    label = escape(str(analysis["label"]))
    source = escape(str(analysis["source"]))

    ui.html(
        st,
        ui._clean(
            f"""<div class="dl-card tint">
            <div class="dl-card-head">
              <div><span class="dl-card-title">{label}</span>
              <span class="dl-badge info">{source}</span></div>
              <span class="dl-card-note">{props['formula']} · {props['molecular_weight']:.2f} Da · QED {props['qed']:.2f}</span>
            </div>
            <div class="dl-mono">{escape(smiles)}</div></div>"""
        ),
    )

    structure_col, viewer_col = st.columns([1, 1.05], gap="medium")
    with structure_col:
        with st.container(border=True):
            ui.html(
                st,
                '<div class="dl-card-head"><span class="dl-card-title">2D structure</span>'
                '<span class="dl-card-note">RDKit drawing</span></div>',
            )
            try:
                st.image(image_cached(smiles), width="stretch")
            except ValueError as error:
                st.error(str(error))
    with viewer_col:
        with st.container(border=True):
            ui.html(
                st,
                '<div class="dl-card-head"><span class="dl-card-title">3D structure</span>'
                '<span class="dl-card-note">ETKDG + MMFF geometry</span></div>',
            )
            molblock, error = molblock_cached(smiles)
            if molblock:
                components.html(viewer_html(molblock, theme), height=452, scrolling=False)
            else:
                ui.html(st, ui.note(error or "3D coordinates are not available for this molecule.", "warn"))

    ui.html(
        st,
        ui.section(
            "Properties",
            "Measured from the structure",
            "These are computed by RDKit from the SMILES above. Hover the small ? for a plain-English explanation.",
        ),
    )
    left_props = [
        ["Molecular formula", props["formula"]],
        ["Molecular weight", f'{props["molecular_weight"]:.2f} g/mol'],
        ["Exact mass", f'{props["exact_mass"]:.4f} Da'],
        [ui.tip("LogP", "How greasy the molecule is. Higher means more fat-soluble."), f'{props["logp"]:.2f}'],
        [ui.tip("TPSA", "Polar surface area: how much of the molecule likes water."), f'{props["tpsa"]:.1f} Å²'],
        [ui.tip("H-bond donors", "Atoms that can donate a hydrogen bond, usually N-H or O-H."), str(props["hbd"])],
        [ui.tip("H-bond acceptors", "Atoms that can accept a hydrogen bond, usually N or O."), str(props["hba"])],
    ]
    right_props = [
        [ui.tip("Rotatable bonds", "Single bonds that can spin freely, making the molecule flexible."), str(props["rotatable_bonds"])],
        ["Rings (aromatic)", f'{props["rings"]} ({props["aromatic_rings"]})'],
        ["Heavy atoms", str(props["heavy_atoms"])],
        ["Formal charge", str(props["formal_charge"])],
        [ui.tip("QED", "A 0–1 drug-likeness score built from eight properties (Bickerton et al., 2012)."), f'{props["qed"]:.3f}'],
        ["InChIKey", f'<span class="dl-mono">{props["inchi_key"]}</span>'],
    ]
    prop_left, prop_right = st.columns(2, gap="medium")
    with prop_left:
        ui.html(st, ui.card("Structure and size", ui.table(["Property", "Value"], left_props, numeric={1}), classes=""))
    with prop_right:
        ui.html(st, ui.card("Flexibility and identity", ui.table(["Property", "Value"], right_props, numeric={1}), classes=""))

    ui.html(
        st,
        ui.section(
            "Drug-likeness",
            "Rule of 5, Veber rules, QED and PAINS",
            "These are published screening guidelines, applied to the measured values above.",
        ),
    )
    verdict = props["lipinski_verdict"]
    rules_col, checks_col = st.columns([1.1, 1], gap="medium")
    with rules_col:
        lipinski_body = ui.check_list(props["lipinski"]) + ui.note(
            f"<b>{verdict['summary']}</b> The standard reading of Lipinski's rule is that a molecule is "
            "drug-like if it breaks at most one of the four limits.",
        )
        ui.html(
            st,
            ui.card(
                "Lipinski's Rule of 5",
                lipinski_body,
                note=ui.badge("pass" if verdict["passed"] else "fail", f'{verdict["breaks"]} of 4 broken'),
            ),
        )
    with checks_col:
        veber_body = ui.check_list(props["veber"]) + ui.note(
            "<b>Veber:</b> oral bioavailability is more likely when rotatable bonds are 10 or fewer and "
            "polar surface area is 140 Å² or less.",
        )
        ui.html(
            st,
            ui.card(
                "Veber rules",
                veber_body,
                note=ui.badge("pass" if props["veber_passed"] else "fail"),
            ),
        )
        pains_body = (
            ui.note(
                "<b>No PAINS alerts found.</b> PAINS are substructures that often produce false positives "
                "in lab assays; none of the published alerts match this molecule."
            )
            if not props["pains"]
            else "<br>".join(escape(alert) for alert in props["pains"])
        )
        ui.html(
            st,
            ui.card(
                "PAINS interference alerts",
                pains_body,
                note=ui.badge("low" if not props["pains"] else "medium",
                              "None found" if not props["pains"] else f'{len(props["pains"])} found'),
            ),
        )

    radar_col, read_col = st.columns([1.1, 1], gap="medium")
    with radar_col:
        with st.container(border=True):
            ui.html(
                st,
                '<div class="dl-card-head"><span class="dl-card-title">Drug-likeness profile</span>'
                '<span class="dl-card-note">1.0 = inside guideline</span></div>',
            )
            st.plotly_chart(
                plots.druglikeness_radar(props["radar"], theme),
                width="stretch",
                theme=None,
                config=plots.PLOTLY_CONFIG,
            )
            ui.html(
                st,
                '<p class="dl-muted">Each axis is the measured value normalised so 1.0 means comfortably '
                "inside its guideline and lower means further outside. QED is already a 0–1 score.</p>",
            )
    with read_col:
        ui.html(
            st,
            ui.card(
                "In plain English",
                f"<p>{interpretation(props)}</p>",
                note="computed from the values above",
            ),
        )
        ui.html(
            st,
            ui.note(
                "<b>Careful:</b> the Rule of 5 and Veber rules are screening guides, not proof that a "
                "molecule is a good drug. Many successful drugs break them, and passing them says "
                "nothing about toxicity or clinical effect.",
                "warn",
            ),
        )


@st.cache_data(show_spinner=False)
def fragment_for_bit_cached(smiles: str, bit: int) -> dict | None:
    mol, _error = chemistry.parse_smiles(smiles)
    if mol is None:
        return None
    return chemistry.fragment_for_bit(mol, int(bit))


FAMILIARITY_BANDS = {
    "familiar": ("Familiar", "pass", "close to a molecule the model trained on"),
    "somewhat": ("Somewhat unfamiliar", "warn", "related chemistry exists, but nothing close"),
    "unfamiliar": ("Outside the model's experience", "fail", "far from every training molecule of this assay"),
}


def familiarity_block(analysis: dict) -> None:
    """Show how close the analysed molecule is to the model's training data.

    Everything here is computed: the similarity is Tanimoto on the model's own
    Morgan fingerprint against the real training molecules, and the Tox21 label
    is read from the measured table.
    """
    smiles = analysis["smiles"]
    ui.html(
        st,
        ui.section(
            "Applicability",
            "Is this molecule familiar to the model?",
            "A model can only be trusted near chemistry it has seen. This compares the molecule with "
            "the real training molecules of each assay.",
        ),
    )
    try:
        data = familiarity_cached(smiles)
    except Exception as error:
        ui.html(st, ui.note(f"The familiarity check is unavailable in this copy: {escape(str(error))}", "warn"))
        return

    rows = data.get("per_assay", {})
    if not rows:
        return
    record = tox21_cached(smiles)
    best_endpoint = max(rows, key=lambda name: rows[name]["similarity"])
    best = rows[best_endpoint]
    label, tone, meaning = FAMILIARITY_BANDS[best["band"]]
    ui.html(
        st,
        ui.kpi_grid(
            [
                ("Closest training molecule", f'{best["similarity"]:.2f}',
                 f'Tanimoto similarity · {escape(best["neighbour_smiles"][:38])}'),
                ("Closest assay", best_endpoint, ENDPOINT_INFO[best_endpoint]["title"]),
                ("Familiarity band", label, meaning),
                ("Bands used", f'{data["cutoffs"]["familiar_min"]:.2f} / {data["cutoffs"]["somewhat_min"]:.2f}',
                 "familiar at or above the first number"),
            ]
        ),
    )

    table_rows = []
    for endpoint in ENDPOINTS:
        if endpoint not in rows:
            continue
        row = rows[endpoint]
        row_label, _tone, _meaning = FAMILIARITY_BANDS[row["band"]]
        measured = "—"
        if record and record["labels"].get(endpoint) is not None:
            measured = "Measured active" if record["labels"][endpoint] == 1 else "Measured inactive"
        table_rows.append(
            [endpoint, f'{row["similarity"]:.2f}', row_label,
             f'<span class="dl-mono">{escape(row["neighbour_smiles"][:26])}</span>', measured]
        )
    ui.html(
        st,
        ui.card(
            "Nearest training neighbour per assay",
            ui.table(
                ["Assay", "Tanimoto", "Band", "Nearest training SMILES", "Measured in Tox21"],
                table_rows, numeric={1}, compact=True,
            ),
            note="similarity is not a probability that the prediction is right",
        ),
    )

    if record:
        split_word = {"train": "training", "valid": "validation", "test": "test"}.get(record["split"], record["split"])
        message = (
            f"<b>This exact molecule is in Tox21.</b> It sits in the {split_word} split, so any label "
            "shown as “Measured in Tox21” is real experimental data, not a prediction."
        )
        if record["split"] == "train":
            message += (
                " Because it was in the training set, the model has seen it: the score below is <b>not</b> "
                "an unseen-molecule result."
            )
        ui.html(st, ui.note(message, "warn" if record["split"] == "train" else ""))

    ui.html(
        st,
        ui.note(
            "High similarity means the model has seen similar chemistry; it does not prove the prediction "
            "is right. Low similarity means treat the score as an educated guess.",
        ),
    )


def threshold_block(analysis: dict) -> None:
    """A live decision threshold driven by the real saved test probabilities."""
    prediction = analysis["prediction"]
    probabilities = prediction["probabilities"]
    ui.html(
        st,
        ui.section(
            "Threshold",
            "Where should the line be drawn?",
            "Every number below is recomputed from the saved test-set probabilities. Moving the line "
            "changes which molecules are flagged, not how well the model ranks them.",
        ),
    )
    control_a, control_b = st.columns([1, 1], gap="medium")
    with control_a:
        endpoint_choice = st.selectbox(
            "Assay to evaluate", ENDPOINTS,
            index=ENDPOINTS.index(prediction["highest"]),
            format_func=lambda endpoint: f"{endpoint} · {ENDPOINT_INFO[endpoint]['title']}",
            key="threshold_assay",
        )
    with control_b:
        threshold = st.slider(
            "Flag a molecule as active when its probability is at least",
            0.05, 0.95, 0.50, 0.01, key="threshold_value",
        )

    metrics = threshold_metrics(endpoint_choice, float(threshold))
    chosen_threshold = None
    try:
        chosen_threshold = store.load_thresholds()["per_assay"].get(endpoint_choice)
    except Exception:
        chosen_threshold = None

    left, right = st.columns([1, 1], gap="medium")
    with left:
        if metrics:
            ui.html(
                st,
                ui.card(
                    f"Test set at threshold {threshold:.2f}",
                    ui.metric_strip(
                        [
                            ("Precision", f'{metrics["precision"]:.3f}'),
                            ("Recall", f'{metrics["recall"]:.3f}'),
                            ("F1", f'{metrics["f1"]:.3f}'),
                            ("Accuracy", f'{metrics["accuracy"]:.3f}'),
                        ]
                    )
                    + ui.table(
                        ["", "Predicted inactive", "Predicted active"],
                        [
                            ["Actually inactive", f'{metrics["tn"]:,}', f'{metrics["fp"]:,}'],
                            ["Actually active", f'{metrics["fn"]:,}', f'{metrics["tp"]:,}'],
                        ],
                        numeric={1, 2},
                    ),
                    note=f'{metrics["n_positive"]} actives in {metrics["n_samples"]} test molecules',
                ),
            )
        else:
            ui.html(st, ui.note("Saved test probabilities are not available in this copy.", "warn"))
    with right:
        if chosen_threshold:
            ui.html(
                st,
                ui.card(
                    "Threshold chosen on validation only",
                    f'<p class="dl-muted">The best F1 on the validation split is at '
                    f'<b>{chosen_threshold["validation_best_f1_threshold"]:.2f}</b> for this assay. '
                    f'On the test set it gives precision {chosen_threshold["test"]["precision"]:.3f}, '
                    f'recall {chosen_threshold["test"]["recall"]:.3f} and F1 {chosen_threshold["test"]["f1"]:.3f}, '
                    f'against F1 {chosen_threshold["test_at_0.5"]["f1"]:.3f} at the default 0.5.</p>',
                    note="chosen without looking at test data",
                ),
            )

        flag_rows = []
        for endpoint in ENDPOINTS:
            probability = probabilities[endpoint]
            flagged = "Yes" if probability >= threshold else "No"
            flag_rows.append([endpoint, f"{probability * 100:.1f}%", flagged])
        ui.html(
            st,
            ui.card(
                "This molecule at this threshold",
                ui.table(["Assay", "Probability", "Flagged"], flag_rows, numeric={1}, compact=True),
                note="the slider does not change the model's probability",
            ),
        )

    ui.html(
        st,
        ui.note(
            "<b>The threshold is a choice, not a measurement.</b> A low threshold catches more actives and "
            "raises false alarms; a high threshold does the opposite. ROC-AUC is unchanged by the "
            "threshold, because it measures ranking, not the cut-off.",
        ),
    )


def shap_block(analysis: dict, endpoint: str) -> None:
    """TreeSHAP explanation for the deployed model, computed for this molecule."""
    ui.html(
        st,
        ui.section(
            "SHAP",
            "SHAP values for this model on this molecule",
            "SHAP splits this one prediction into per-input contributions. These are exact TreeSHAP "
            "values for the deployed model, not an approximation.",
        ),
    )
    values = shap_cached(analysis["smiles"], endpoint)
    if values is None:
        ui.html(
            st,
            ui.note(
                "SHAP is not available for this model family or the shap library is not installed. The "
                "global feature-importance view above still works.",
                "warn",
            ),
        )
        return
    if not values["top"]:
        ui.html(st, ui.note("No fingerprint contribution was strong enough to show for this assay."))
        return

    columns = st.columns(len(values["top"]), gap="medium")
    for column, item in zip(columns, values["top"]):
        fragment = fragment_for_bit_cached(analysis["smiles"], item["bit"])
        with column:
            with st.container(border=True):
                if fragment:
                    picture = highlighted_image(analysis["smiles"], tuple(fragment["atoms"]))
                    if picture:
                        st.image(picture, width="stretch")
                label = fragment["label"] if fragment else f"fingerprint bit {item['bit']}"
                direction = "pushes towards active" if item["shap"] >= 0 else "pushes towards inactive"
                ui.html(
                    st,
                    f'<div class="dl-card-title" style="font-size:13px">{escape(label)}</div>'
                    f'<div class="dl-muted">SHAP {item["shap"]:+.3f} log-odds · {direction}</div>',
                )
    ui.html(
        st,
        ui.note(
            f'Base value for this assay: <b>{values["base_value"]:+.3f}</b> log-odds; the model\'s '
            f'probability for this molecule is <b>{values["probability"] * 100:.1f}%</b>. The cards show '
            "the strongest positive fingerprint contributions only, so they do not add up to the whole "
            "prediction.",
        ),
    )


# ---------------------------------------------------------------------------
# Page 3 — AI Toxicity Prediction
# ---------------------------------------------------------------------------
def page_toxicity(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "Tool 02 · Prediction",
            "AI toxicity prediction",
            f"Twelve {model_display(MODEL_LABEL)} models, one per Tox21 assay, score the molecule you "
            "analyzed. Probabilities come from the trained models; the explanation below uses the model's "
            "own feature weights and its exact SHAP values.",
        ),
    )

    analysis = st.session_state.get("analysis")
    if not analysis:
        ui.html(
            st,
            ui.empty_state(
                "🧪",
                "Analyze a molecule first",
                "Open the Molecule Analyzer, enter a name or SMILES, then come back to see its 12 assay scores.",
            ),
        )
        if st.button("Go to the analyzer", type="primary"):
            goto("Molecule Analyzer")
        return

    if not models_ready():
        ui.html(
            st,
            ui.card("Models not trained yet", ui.note("Run <code>python train.py</code> once, then reload.", "warn"), classes=""),
        )
        return

    prediction = analysis.get("prediction")
    if not prediction:
        st.error("The models did not produce a prediction for this molecule. Re-run the analysis in the analyzer.")
        return

    props = analysis["props"]
    probabilities = prediction["probabilities"]
    bands = prediction["bands"]
    ui.html(
        st,
        ui.card(
            f'Scoring {escape(str(analysis["label"]))}',
            f'<div class="dl-mono">{escape(analysis["smiles"])}</div>',
            note=f'{props["formula"]} · {props["molecular_weight"]:.2f} Da',
            classes="tint",
        ),
    )

    high_count = sum(1 for band in bands.values() if band == "high")

    # How far is this molecule from the chemistry the model learned? If it is
    # outside every assay's training neighbourhood, the risk labels are greyed
    # out and say "unreliable here" - never a confident red or green.
    try:
        experience = predict.experience_band(analysis["smiles"])
    except Exception:
        experience = {"band": "familiar", "similarity": 0.0, "assay": ""}
    unreliable = experience.get("band") == "unfamiliar"

    ui.html(
        st,
        ui.kpi_grid(
            [
                ("Highest probability", f'{probabilities[prediction["highest"]] * 100:.0f}%',
                 f'{prediction["highest"]} · {escape(ENDPOINT_INFO[prediction["highest"]]["title"])}'),
                ("High-risk assays",
                 "not shown" if unreliable else str(high_count),
                 "outside the model's experience" if unreliable else "70% probability or above"),
                ("Mean over 12 assays", f'{prediction["mean"] * 100:.0f}%', "not a safety score"),
                ("Closest training molecule", f'{experience.get("similarity", 0.0):.2f}',
                 "Tanimoto similarity, any assay"),
            ]
        ),
    )

    if unreliable:
        ui.html(
            st,
            ui.note(
                "<b>Unreliable here.</b> This structure is far from every training molecule of every "
                f"assay (closest Tanimoto {experience.get('similarity', 0.0):.2f}, below the "
                "outside-experience cut-off). The model has no relevant experience, so the risk labels "
                "are greyed out. The numbers below are the model's arithmetic, not evidence about this "
                "molecule.",
                "warn",
            ),
        )

    familiarity_block(analysis)

    nuclear = [endpoint for endpoint in ENDPOINTS if endpoint.startswith("NR-")]
    stress = [endpoint for endpoint in ENDPOINTS if endpoint.startswith("SR-")]

    def bar_rows(endpoint_list: list[str]) -> list[dict]:
        return [
            {
                "code": endpoint,
                "desc": ENDPOINT_INFO[endpoint]["title"],
                "probability": probabilities[endpoint],
                # An unfamiliar molecule gets no risk label at all.
                "band": "unreliable" if unreliable else bands[endpoint],
            }
            for endpoint in endpoint_list
        ]

    ui.html(
        st,
        ui.card(
            "Nuclear receptor assays",
            ui.probability_bars(bar_rows(nuclear)),
            note=f"{len(nuclear)} assays · higher bar = more likely active",
        ),
    )
    ui.html(
        st,
        ui.card(
            "Stress response assays",
            ui.probability_bars(bar_rows(stress)),
            note=f"{len(stress)} assays · higher bar = more likely active",
        ),
    )
    ui.html(st, ui.risk_legend())

    ui.html(
        st,
        ui.note(
            "<b>How to read this:</b> a probability starts as the share of the Random Forest's trees "
            "that voted “active in this assay”, then passes through the saved Platt calibration. It "
            "describes activity in that specific lab test — not harm to a person, and not a dose. Two "
            "molecules with the same score can behave very differently in a real experiment.",
            "warn",
        ),
    )

    ui.html(
        st,
        ui.section(
            "Confidence",
            "How much should you trust these numbers?",
            "The honest answer comes from the measured test scores in assets/results/metrics.csv.",
        ),
    )
    metrics = metrics_table()
    rf_rows = metrics[(metrics["model"] == MODEL_LABEL) & (metrics["split"] == "test")].set_index("endpoint")
    reliability_rows = []
    for endpoint in ENDPOINTS:
        if endpoint in rf_rows.index:
            record = rf_rows.loc[endpoint]
            active_share = (
                record["n_positive"] / record["n_samples"] * 100 if record["n_samples"] else float("nan")
            )
            reliability_rows.append(
                [
                    endpoint,
                    ENDPOINT_INFO[endpoint]["title"],
                    fmt(record["roc_auc"], 3),
                    str(int(record["n_positive"])),
                    fmt(active_share, 1) + "%",
                ]
            )
    conf_col, table_col = st.columns([1, 1.35], gap="medium")
    with conf_col:
        highest_probability = probabilities[prediction["highest"]]
        ui.html(
            st,
            ui.card(
                "Confidence note",
                f"<p>{predict.confidence_note(highest_probability)}</p>"
                + ui.note(
                    "Some assays have very few active molecules in the training data, so a high or low "
                    "score on those endpoints is less certain than on the assays with more actives.",
                ),
                classes="",
            ),
        )
    with table_col:
        ui.html(
            st,
            ui.card(
                "Measured reliability per assay",
                ui.table(
                    ["Assay", "What it measures", "Test ROC-AUC", "Actives in test", "Active share"],
                    reliability_rows,
                    numeric={2, 3, 4},
                    compact=True,
                ),
                note="from train.py",
            ),
        )

    input_count = len(chemistry.FEATURE_NAMES)
    threshold_block(analysis)

    ui.html(
        st,
        ui.section(
            "Explanation",
            "Which substructures drove this prediction?",
            f"The Random Forest ranks its {input_count:,} inputs by how much they reduced error during "
            "training. Each card highlights, on the real 2D structure, the atoms that created one "
            "high-weight fingerprint bit.",
        ),
    )
    endpoint_choice = st.selectbox(
        "Explain which assay?",
        ENDPOINTS,
        index=ENDPOINTS.index(prediction["highest"]),
        format_func=lambda endpoint: f"{endpoint} · {ENDPOINT_INFO[endpoint]['title']}",
    )
    try:
        drivers = predict.structural_drivers(analysis["smiles"], endpoint_choice, top_n=4)
    except Exception as error:
        st.error(f"The explanation could not be built: {error}")
        return

    if drivers["fragments"]:
        fragment_columns = st.columns(len(drivers["fragments"]), gap="medium")
        for column, fragment in zip(fragment_columns, drivers["fragments"]):
            with column:
                with st.container(border=True):
                    picture = highlighted_image(analysis["smiles"], tuple(fragment["atoms"]))
                    if picture:
                        st.image(picture, width="stretch")
                    ui.html(
                        st,
                        f'<div class="dl-card-title" style="font-size:13px">{escape(fragment["label"])}</div>'
                        f'<div class="dl-muted">weight {fragment["relative"] * 100:.0f}% of the top feature '
                        f'· fingerprint radius {fragment["radius"]}</div>',
                    )
    else:
        ui.html(
            st,
            ui.note(
                "None of this assay's highest-weighted substructures appear in this molecule, so the model "
                "is relying on its descriptor features and on the absence of those substructures."
            ),
        )

    descriptor_rows = [
        [row["name"], fmt(row["importance"], 4)]
        for row in drivers["descriptors"]
    ]
    if descriptor_rows:
        ui.html(
            st,
            ui.card(
                "Whole-molecule descriptors the model uses",
                ui.table(["Descriptor", "Importance"], descriptor_rows, numeric={1}),
                note="mean decrease in impurity",
            ),
        )
    shap_block(analysis, endpoint_choice)

    ui.html(
        st,
        ui.note(
            "Neither view proves cause. Feature importance says which inputs the model relied on; "
            "SHAP splits one prediction into per-feature contributions. Neither says a substructure "
            "causes toxicity in a cell.",
        ),
    )


# ---------------------------------------------------------------------------
# Page 4 — Compare Molecules
# ---------------------------------------------------------------------------
def page_compare(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "Tool 04 · Comparison",
            "Compare molecules",
            "Put two to four molecules side by side. Structures, properties and predictions are all "
            "calculated the same way as in the analyzer, so the comparison is like for like.",
        ),
    )

    examples = examples_data()
    names = [item["name"] for item in examples]
    analysis = st.session_state.get("analysis")
    if analysis:
        # Offer the analyzed molecule first, but never list the same compound twice.
        analyzed_name = str(analysis["label"])
        options = [f"{analyzed_name} (analyzed)"] + [name for name in names if name != analyzed_name]
    else:
        options = list(names)
    default_choice = options[:2] if len(options) >= 2 else options

    chosen = st.multiselect(
        "Reference molecules",
        options,
        default=default_choice,
        max_selections=4,
        key="compare_names",
        help="Pick up to four different molecules. Duplicates are ignored.",
    )
    extra_text = st.text_area(
        "Add your own SMILES (one per line, optional)",
        key="compare_custom",
        height=88,
        placeholder="Optional: paste SMILES strings, one per line",
        help="Use this to compare your own compounds with the reference molecules.",
    )

    targets: dict[str, str] = {}
    for name in chosen:
        if analysis and name == f'{analysis["label"]} (analyzed)':
            targets[analysis["label"]] = analysis["smiles"]
            continue
        record = next((item for item in examples if item["name"] == name), None)
        if record:
            targets[record["name"]] = record["smiles"]
    for line in extra_text.splitlines():
        text = line.strip()
        if text:
            targets[f"Custom {len(targets) + 1}"] = text

    if len(targets) < 2:
        ui.html(
            st,
            ui.empty_state(
                "⚖️",
                "Choose at least two molecules",
                "Select reference compounds above, or paste SMILES strings, to build a comparison.",
            ),
        )
        return
    if len(targets) > 4:
        st.error("Please compare at most four molecules at a time. Remove some selections and try again.")
        return

    properties: dict[str, dict] = {}
    smiles_by_name: dict[str, str] = {}
    problems = []
    for name, smiles in targets.items():
        try:
            properties[name] = analyze_cached(smiles)
        except ValueError as error:
            problems.append(f"{name}: {error}")
        else:
            smiles_by_name[name] = properties[name]["canonical_smiles"]
    if problems:
        st.error("Some molecules could not be read: " + " ".join(problems))
    if len(properties) < 2:
        return

    predictions: dict[str, dict[str, float]] = {}
    if models_ready():
        for name, smiles in smiles_by_name.items():
            predictions[name] = predict_cached(smiles)["probabilities"]

    columns = list(properties.keys())
    table_rows = [
        ["Molecular formula"] + [properties[name]["formula"] for name in columns],
        ["Molecular weight (g/mol)"] + [f'{properties[name]["molecular_weight"]:.2f}' for name in columns],
        ["LogP"] + [f'{properties[name]["logp"]:.2f}' for name in columns],
        ["TPSA (Å²)"] + [f'{properties[name]["tpsa"]:.1f}' for name in columns],
        ["H-bond donors"] + [str(properties[name]["hbd"]) for name in columns],
        ["H-bond acceptors"] + [str(properties[name]["hba"]) for name in columns],
        ["Rotatable bonds"] + [str(properties[name]["rotatable_bonds"]) for name in columns],
        ["Rings"] + [str(properties[name]["rings"]) for name in columns],
        ["Heavy atoms"] + [str(properties[name]["heavy_atoms"]) for name in columns],
        ["QED"] + [f'{properties[name]["qed"]:.3f}' for name in columns],
        ["Rule of 5 breaks"] + [str(properties[name]["lipinski_verdict"]["breaks"]) for name in columns],
        ["Veber rules"] + ["Pass" if properties[name]["veber_passed"] else "Fail" for name in columns],
        ["PAINS alerts"] + [str(len(properties[name]["pains"])) for name in columns],
    ]
    ui.html(
        st,
        ui.card(
            "Side-by-side properties",
            ui.table(["Property"] + columns, table_rows, numeric=set(range(1, len(columns) + 1))),
            note="computed by RDKit",
        ),
    )

    with st.container(border=True):
        ui.html(
            st,
            '<div class="dl-card-head"><span class="dl-card-title">Drug-likeness profiles</span>'
            '<span class="dl-card-note">overlaid radars</span></div>',
        )
        st.plotly_chart(
            plots.multi_radar({name: properties[name]["radar"] for name in columns}, theme),
            width="stretch",
            theme=None,
            config=plots.PLOTLY_CONFIG,
        )

    bar_a, bar_b, bar_c = st.columns(3, gap="medium")
    for column, key, label, unit in (
        (bar_a, "molecular_weight", "Molecular weight", "g/mol"),
        (bar_b, "logp", "LogP", "logP"),
        (bar_c, "tpsa", "Polar surface area", "Å²"),
    ):
        with column:
            st.plotly_chart(
                plots.property_bars(properties, key, label, unit, theme),
                width="stretch",
                theme=None,
                config=plots.PLOTLY_CONFIG,
            )

    if predictions:
        with st.container(border=True):
            ui.html(
                st,
                '<div class="dl-card-head"><span class="dl-card-title">Predicted assay activity</span>'
                '<span class="dl-card-note">probability per assay</span></div>',
            )
            st.plotly_chart(
                plots.toxicity_heatmap(predictions, theme),
                width="stretch",
                theme=None,
                config=plots.PLOTLY_CONFIG,
            )
        risk_rows = []
        for name in columns:
            scores = predictions.get(name, {})
            if not scores:
                continue
            top_endpoint = max(scores, key=scores.get)
            band = predict.risk_band(scores[top_endpoint])
            risk_rows.append(
                [escape(name), top_endpoint, f"{scores[top_endpoint] * 100:.0f}%",
                 f'<span class="dl-badge {band}">{ui.RISK_TOKENS[band]["icon"]} {ui.RISK_TOKENS[band]["word"]}</span>']
            )
        ui.html(
            st,
            ui.card(
                "Highest-risk assay per molecule",
                ui.table(["Molecule", "Assay", "Probability", "Band"], risk_rows, numeric={2}),
                note="low < 30% · medium 30–70% · high ≥ 70%",
            ),
        )
    else:
        ui.html(st, ui.note("Predictions are unavailable because the models are not trained yet.", "warn"))


# ---------------------------------------------------------------------------
# Page 5 — Batch Screening
# ---------------------------------------------------------------------------
def page_batch(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "Tool 05 · Throughput",
            "Batch screening",
            f"Upload a CSV of SMILES and screen up to {BATCH_ROW_LIMIT} rows at once. Each row gets the "
            "same real RDKit properties and the same 12 model predictions as a single analysis.",
        ),
    )

    uploaded = st.file_uploader(
        "Upload a CSV file",
        type=["csv"],
        help="The file needs a column of SMILES strings. A column called 'smiles' is used if present, otherwise the first column.",
    )
    if uploaded is None:
        ui.html(
            st,
            ui.empty_state(
                "📋",
                "No file uploaded yet",
                "Your CSV needs one column of SMILES strings. A header row is expected; a column named "
                "“smiles” is picked automatically, otherwise the first column is used.",
            ),
        )
        return

    try:
        frame = pd.read_csv(uploaded)
    except Exception as error:
        st.error(
            f"I could not read that file as a CSV ({error}). Save it from Excel or Sheets as “CSV UTF-8” "
            "and try again."
        )
        return

    if frame.empty:
        st.error("That CSV has no rows. Add at least one SMILES string and upload it again.")
        return

    smiles_column = next(
        (column for column in frame.columns if str(column).strip().lower() == "smiles"),
        frame.columns[0],
    )
    values = frame[smiles_column].astype(str).str.strip()
    values = values[values != ""]
    if values.empty:
        st.error(
            f"The column “{smiles_column}” is empty. Put one SMILES string per row and upload the file again."
        )
        return
    if len(values) > BATCH_ROW_LIMIT:
        st.error(
            f"This file has {len(values):,} rows. Batch screening runs at most {BATCH_ROW_LIMIT} rows at a "
            "time — split the file and screen it in parts."
        )
        return

    st.caption(f"Using the column “{smiles_column}” · {len(values):,} rows found.")
    if not models_ready():
        ui.html(st, ui.note("The models are not trained, so only the chemistry columns will be filled in.", "warn"))

    if st.button(f"Run screening on {len(values):,} molecules", type="primary"):
        slot = st.empty()
        slot.markdown(ui.spinner("Screening molecules…"), unsafe_allow_html=True)
        progress = st.progress(0.0, text="Starting…")
        records = []
        invalid = []
        total = len(values)

        for index, smiles in enumerate(values):
            progress.progress((index + 1) / total, text=f"Screened {index + 1} of {total} molecules")
            mol, error = chemistry.parse_smiles(smiles)
            if mol is None:
                invalid.append({"row": index + 2, "smiles": smiles, "reason": error})
                continue
            canonical = chemistry.canonical_smiles(mol)
            try:
                props = analyze_cached(canonical)
            except ValueError as error:
                invalid.append({"row": index + 2, "smiles": smiles, "reason": str(error)})
                continue
            record = {
                "smiles": canonical,
                "formula": props["formula"],
                "molecular_weight": round(props["molecular_weight"], 2),
                "logp": round(props["logp"], 2),
                "tpsa": round(props["tpsa"], 1),
                "hbd": props["hbd"],
                "hba": props["hba"],
                "rotatable_bonds": props["rotatable_bonds"],
                "rings": props["rings"],
                "qed": round(props["qed"], 3),
                "rule_of_5_breaks": props["lipinski_verdict"]["breaks"],
                "veber_pass": props["veber_passed"],
                "pains_alerts": len(props["pains"]),
            }
            if models_ready():
                predicted = predict_cached(canonical)["probabilities"]
                top_endpoint = max(predicted, key=predicted.get)
                record["highest_assay"] = top_endpoint
                record["highest_probability"] = round(predicted[top_endpoint], 3)
                record["risk_band"] = predict.risk_band(predicted[top_endpoint])
                for endpoint in ENDPOINTS:
                    record[endpoint] = round(predicted[endpoint], 3)
            records.append(record)

        progress.empty()
        slot.empty()

        result = pd.DataFrame(records)
        st.session_state["batch_results"] = {
            "dataframe": result,
            "csv": result.to_csv(index=False).encode("utf-8"),
            "invalid": invalid,
            "requested": total,
        }

    batch = st.session_state.get("batch_results")
    if not batch:
        return

    result = batch["dataframe"]
    if result.empty:
        st.error(
            "None of those rows contained a readable SMILES string. Check the file and try again; the "
            "first few problems are shown below."
        )
    else:
        high_risk = int((result["risk_band"] == "high").sum()) if "risk_band" in result else 0
        medium_risk = int((result["risk_band"] == "medium").sum()) if "risk_band" in result else 0
        ui.html(
            st,
            ui.kpi_grid(
                [
                    ("Rows screened", f"{len(result):,}", f'of {batch["requested"]:,} uploaded'),
                    ("Unreadable rows", f'{len(batch["invalid"]):,}', "skipped, with reasons below"),
                    ("High-risk rows", f"{high_risk:,}", "at least one assay ≥ 70%"),
                    ("Medium-risk rows", f"{medium_risk:,}", "top assay between 30% and 70%"),
                ]
            ),
        )

        headers = [
            "SMILES", "Formula", "MW", "LogP", "TPSA", "HBD", "HBA", "Rotatable", "Rings", "QED",
            "Ro5 breaks", "PAINS", "Highest assay", "Max probability", "Risk band",
        ] + ENDPOINTS
        display_rows = []
        for row in result.itertuples(index=False):
            as_dict = row._asdict()
            band = as_dict.get("risk_band", "")
            band_cell = (
                {"pill": band, "text": f'{ui.RISK_TOKENS[band]["icon"]} {ui.RISK_TOKENS[band]["word"]}',
                 "sort": as_dict.get("highest_probability", 0)}
                if band else ""
            )
            display_rows.append(
                [
                    as_dict["smiles"], as_dict["formula"], as_dict["molecular_weight"], as_dict["logp"],
                    as_dict["tpsa"], as_dict["hbd"], as_dict["hba"], as_dict["rotatable_bonds"],
                    as_dict["rings"], as_dict["qed"], as_dict["rule_of_5_breaks"], as_dict["pains_alerts"],
                    as_dict.get("highest_assay", ""), as_dict.get("highest_probability", ""),
                    band_cell,
                ]
                + [as_dict.get(endpoint, "") for endpoint in ENDPOINTS]
            )
        ui.data_table(st, headers, display_rows, theme, height=460)
        st.download_button(
            "Download results (CSV)",
            data=batch["csv"],
            file_name="druglens_batch_results.csv",
            mime="text/csv",
            type="primary",
        )

    if batch["invalid"]:
        with st.expander(f"Rows that could not be read ({len(batch['invalid'])})"):
            ui.html(
                st,
                ui.table(
                    ["CSV row", "Value", "Why it was skipped"],
                    [[str(item["row"]), f'<span class="dl-mono">{escape(item["smiles"][:60])}</span>', escape(item["reason"])] for item in batch["invalid"][:10]],
                ),
            )


# ---------------------------------------------------------------------------
# Page 6 — Model Performance
# ---------------------------------------------------------------------------
def page_performance(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "Evidence",
            "Model performance",
            "Every number here is read from the files train.py saved. Nothing on this page is typed in, "
            "estimated or drawn from a template.",
        ),
    )

    if not models_ready():
        ui.html(
            st,
            ui.card(
                "No metrics found",
                ui.note("Run <code>python train.py</code> once. It writes metrics.csv, roc_curves.json, "
                        "confusion_matrices.json and feature_importance.csv, which this page reads.", "warn"),
                classes="",
            ),
        )
        return

    metrics = metrics_table()
    comparison = comparison_table()
    summary = summary_data()
    dataset = dataset_stats()
    model_names = sorted(metrics["model"].unique().tolist())

    ui.html(
        st,
        ui.kpi_grid(
            [
                ("Molecules used", f'{dataset["clean_rows"]:,}', f'{dataset["invalid_smiles_rows"]} unreadable SMILES removed'),
                ("Inputs per molecule", f'{dataset["feature_set"]["total_features"]:,}', "fingerprint bits + descriptors"),
                ("Models trained", f'{summary["endpoints_trained"]} × {len(model_names)}', "endpoints × model families"),
                ("Mean test ROC-AUC", fmt(summary.get("mean_test_roc_auc", summary.get("mean_test_roc_auc_random_forest")), 3),
                 model_display(summary.get("primary_model", store.PRIMARY_MODEL))),
                ("Mean validation AUC", fmt(summary.get("mean_validation_roc_auc"), 3), "chosen without the test split"),
                ("Across seeds", f'{fmt(summary.get("seed_mean_test_roc_auc", summary.get("mean_test_roc_auc_random_forest")), 3)}'
                 f' ± {fmt(summary.get("seed_std_test_roc_auc"), 3)}',
                 f'{len(summary.get("seeds", []))} seed(s), test split'),
            ]
        ),
    )

    recall_macro = float(
        metrics[(metrics["model"] == store.PRIMARY_MODEL) & (metrics["split"] == "test")]["recall"].mean()
    ) if not metrics[(metrics["model"] == store.PRIMARY_MODEL) & (metrics["split"] == "test")].empty else None
    inactive_values = [value for value in (summary.get("always_inactive_accuracy") or {}).values() if value is not None]
    ui.html(
        st,
        ui.metric_strip(
            [
                ("Mean recall (12 assays)", fmt(recall_macro)),
                ("Pooled recall (all actives)", fmt(summary.get("pooled_recall"))),
                ("Test actives in total", f'{int(summary.get("test_actives_total") or 0):,}'),
                ("Always-inactive accuracy", f'{fmt(min(inactive_values) * 100, 1)}–{fmt(max(inactive_values) * 100, 1)}%'
                 if inactive_values else "—"),
            ]
        ),
    )
    ui.html(
        st,
        ui.note(
            "<b>Two recalls, both real.</b> The mean of the 12 per-assay recalls weights every assay equally. "
            "The pooled recall adds all test actives together, so assays with many actives dominate. "
            "Always-inactive accuracy is the share of test molecules that are truly inactive: a model that "
            "always answers “inactive” already scores that much, which is why accuracy alone misleads.",
        ),
    )

    control_a, control_b = st.columns([1, 1], gap="medium")
    with control_a:
        model_choice = st.selectbox(
            "Model",
            model_names,
            index=model_names.index(MODEL_LABEL) if MODEL_LABEL in model_names else 0,
            format_func=model_display,
        )
    with control_b:
        split_choice = st.radio("Split", ["test", "valid"], horizontal=True,
                                format_func=lambda value: "Test (unseen scaffolds)" if value == "test" else "Validation")

    tabs = st.tabs([
        "Metrics", "ROC curves", "Confusion matrix", "Feature importance", "Model comparison",
        "Dataset", "Threshold", "Seeds & splits", "Calibration", "Experiments",
    ])

    with tabs[0]:
        subset = metrics[(metrics["model"] == model_choice) & (metrics["split"] == split_choice)]
        subset = subset.set_index("endpoint")
        matrices = confusion_data()

        def flagged_count(endpoint: str) -> int | None:
            """How many molecules the model flagged at 0.5 - the precision denominator."""
            matrix = (matrices.get(endpoint) or {}).get(model_choice, {}).get(split_choice)
            if not matrix:
                return None
            tn, fp = matrix[0]
            _fn, tp = matrix[1]
            return int(tp) + int(fp)

        rows = []
        for endpoint in ENDPOINTS:
            if endpoint not in subset.index:
                continue
            record = subset.loc[endpoint]
            inactive = (summary.get("always_inactive_accuracy") or {}).get(endpoint)
            flagged = flagged_count(endpoint)
            rows.append(
                [
                    endpoint, ENDPOINT_INFO[endpoint]["title"], fmt(record["roc_auc"], 3),
                    fmt(record["accuracy"], 3), fmt(inactive, 3), fmt(record["precision"], 3),
                    str(flagged) if flagged is not None else "—",
                    fmt(record["recall"], 3), fmt(record["f1"], 3),
                    str(int(record["n_samples"])), str(int(record["n_positive"])),
                ]
            )
        ui.html(
            st,
            ui.card(
                f"{model_display(model_choice)} · {split_choice} split",
                ui.table(
                    ["Assay", "What it measures", "ROC-AUC", "Accuracy", "Always-inactive accuracy",
                     "Precision", "Flagged active", "Recall", "F1", "Molecules", "Actives"],
                    rows, numeric={2, 3, 4, 5, 6, 7, 8, 9, 10},
                ),
                note="from metrics.csv and confusion_matrices.json; flagged counts are at the 0.5 cut-off",
            ),
        )
        ui.html(
            st,
            ui.note(
                "<b>Precision and recall are unstable when only a few molecules are flagged.</b> "
                "The “Flagged active” column is the number of molecules in the precision denominator. "
                "When it is a handful, precision can swing from 0 to 1 with one molecule. ROC-AUC is "
                "the fairer summary.",
                "warn",
            ),
        )
        with st.expander("What these five metrics mean"):
            ui.html(
                st,
                ui.table(
                    ["Metric", "Plain meaning", "Watch out for"],
                    [
                        ["ROC-AUC", "Chance that a random active molecule scores above a random inactive one. 0.5 = guessing.", "Best summary when labels are imbalanced."],
                        ["Accuracy", "Share of molecules classified correctly at the 0.5 cut-off.", "Looks high even for a lazy model when actives are rare."],
                        ["Precision", "Of the molecules flagged active, how many really are.", "Falls when actives are rare."],
                        ["Recall", "Of the truly active molecules, how many were caught.", "The cost of missing an active."],
                        ["F1", "The harmonic mean of precision and recall.", "A single number that hides the trade-off."],
                    ],
                ),
            )

    with tabs[1]:
        curves = roc_data()
        available = [endpoint for endpoint in ENDPOINTS if endpoint in curves and model_choice in curves[endpoint] and split_choice in curves[endpoint][model_choice]]
        default_endpoints = available[:]
        selected = st.multiselect("Assays to plot", available, default=default_endpoints, key=f"roc_{model_choice}_{split_choice}")
        if selected:
            with st.container(border=True):
                ui.html(
                    st,
                    f'<div class="dl-card-head"><span class="dl-card-title">ROC curves · {model_display(model_choice)}</span>'
                    f'<span class="dl-card-note">{split_choice} split</span></div>',
                )
                st.plotly_chart(
                    plots.roc_curves({endpoint: curves[endpoint][model_choice][split_choice] for endpoint in selected}, theme),
                    width="stretch", theme=None, config=plots.PLOTLY_CONFIG,
                )
        else:
            ui.html(st, ui.empty_state("📈", "No assays selected", "Choose at least one assay to draw its ROC curve."))
        ui.html(
            st,
            ui.note(
                "A curve that hugs the top-left corner is better. The dashed diagonal is what random guessing "
                "would score. Curves are computed from the saved predictions on the "
                f"{split_choice} split.",
            ),
        )

    with tabs[2]:
        matrices = confusion_data()
        endpoint_for_matrix = st.selectbox("Assay", ENDPOINTS, key="cm_endpoint")
        matrix = matrices.get(endpoint_for_matrix, {}).get(model_choice, {}).get(split_choice)
        if matrix:
            tn, fp = matrix[0]
            fn, tp = matrix[1]
            ui.html(
                st,
                ui.metric_strip(
                    [
                        ("True negatives", f"{tn:,}"),
                        ("False positives", f"{fp:,}"),
                        ("False negatives", f"{fn:,}"),
                        ("True positives", f"{tp:,}"),
                    ]
                ),
            )
            st.plotly_chart(
                plots.confusion_matrix_heatmap(matrix, theme, f"{endpoint_for_matrix} · {model_display(model_choice)}"),
                width="stretch", theme=None, config=plots.PLOTLY_CONFIG,
            )
            ui.html(
                st,
                ui.note(
                    f"Counted at the 0.5 probability cut-off on the {split_choice} split. A false negative is "
                    "an active molecule the model missed; a false positive is an inactive one it flagged.",
                ),
            )
        else:
            ui.html(st, ui.empty_state("📉", "No matrix for this combination", "Choose another assay or model."))

    with tabs[3]:
        importance = importance_table()
        endpoint_for_importance = st.selectbox("Assay", ENDPOINTS, key="fi_endpoint")
        top = importance[importance["endpoint"] == endpoint_for_importance].sort_values("importance", ascending=False).head(15)
        if not top.empty:
            st.plotly_chart(
                plots.feature_importance_bars(top, theme, f"Top inputs · {endpoint_for_importance}"),
                width="stretch", theme=None, config=plots.PLOTLY_CONFIG,
            )
            ui.html(
                st,
                ui.note(
                    "Green bars are Morgan fingerprint bits (which atom neighbourhoods exist); amber bars are "
                    "whole-molecule descriptors. Importance is the Random Forest's mean decrease in impurity, "
                    "so it shows what the model used, not what causes toxicity.",
                ),
            )
        descriptors = descriptor_importance().get(endpoint_for_importance, {})
        if descriptors:
            ui.html(
                st,
                ui.card(
                    "Descriptor importances",
                    ui.table(
                        ["Descriptor", "Importance"],
                        [[name, fmt(value, 4)] for name, value in sorted(descriptors.items(), key=lambda item: item[1], reverse=True)],
                        numeric={1},
                    ),
                ),
            )

    with tabs[4]:
        comparison_rows = []
        for record in comparison.itertuples(index=False):
            comparison_rows.append(
                [
                    model_display(record.model), str(int(record.endpoints_evaluated)), fmt(record.mean_roc_auc, 3),
                    fmt(record.median_roc_auc, 3), fmt(record.mean_accuracy, 3), fmt(record.mean_f1, 3),
                ]
            )
        ui.html(
            st,
            ui.card(
                "How the three model families compare",
                ui.table(
                    ["Model", "Assays", "Mean ROC-AUC", "Median ROC-AUC", "Mean accuracy", "Mean F1"],
                    comparison_rows, numeric={1, 2, 3, 4, 5},
                ),
                note="mean across endpoints, test split",
            ),
        )
        st.plotly_chart(
            plots.model_comparison_bars(comparison, theme),
            width="stretch", theme=None, config=plots.PLOTLY_CONFIG,
        )
        ui.html(
            st,
            ui.note(
                "The app uses the Random Forest for predictions. Logistic Regression shows what a simple, "
                "linear model achieves on the same features; XGBoost is a gradient-boosted comparison and "
                "only appears if it was installed during training.",
            ),
        )

        # ROC overlay for all three families on one endpoint
        endpoint_for_models = st.selectbox("Compare all models on one assay", ENDPOINTS, key="model_cmp_endpoint")
        curves = roc_data()
        overlay = {
            model_display(name): curves[endpoint_for_models][name][split_choice]
            for name in model_names
            if endpoint_for_models in curves and name in curves[endpoint_for_models] and split_choice in curves[endpoint_for_models][name]
        }
        if overlay:
            st.plotly_chart(
                plots.roc_curves(overlay, theme, f"ROC · {endpoint_for_models} · all models"),
                width="stretch", theme=None, config=plots.PLOTLY_CONFIG,
            )

    with tabs[5]:
        split = dataset["split"]
        ui.html(
            st,
            ui.metric_strip(
                [
                    ("Raw Tox21 rows", f'{dataset["raw_rows"]:,}'),
                    ("Unreadable SMILES", f'{dataset["invalid_smiles_rows"]:,}'),
                    ("Duplicates removed", f'{dataset["duplicate_rows"]:,}'),
                    ("Clean molecules", f'{dataset["clean_rows"]:,}'),
                    ("Unique scaffolds", f'{dataset["unique_scaffolds"]:,}'),
                ]
            ),
        )
        ui.html(
            st,
            ui.card(
                "How the data was split",
                ui.table(
                    ["Split", "Molecules", "Scaffolds", "Share"],
                    [
                        ["Train", f'{split["train_molecules"]:,}', f'{split["train_scaffolds"]:,}', f'{split["train_molecules"] / dataset["clean_rows"] * 100:.0f}%'],
                        ["Validation", f'{split["valid_molecules"]:,}', f'{split["valid_scaffolds"]:,}', f'{split["valid_molecules"] / dataset["clean_rows"] * 100:.0f}%'],
                        ["Test", f'{split["test_molecules"]:,}', f'{split["test_scaffolds"]:,}', f'{split["test_molecules"] / dataset["clean_rows"] * 100:.0f}%'],
                    ],
                    numeric={1, 2, 3},
                ),
                note=split["method"],
            ),
        )
        st.plotly_chart(
            plots.endpoint_balance_chart(dataset["label_balance"], theme),
            width="stretch", theme=None, config=plots.PLOTLY_CONFIG,
        )
        balance_rows = []
        for endpoint, stats in dataset["label_balance"].items():
            rate = stats["positive_rate"]
            balance_rows.append(
                [endpoint, f'{stats["labelled"]:,}', f'{stats["positive"]:,}', f'{stats["negative"]:,}',
                 f"{rate * 100:.1f}%" if rate is not None else "—"]
            )
        ui.html(
            st,
            ui.card(
                "Class balance per assay",
                ui.table(["Assay", "Labelled", "Active", "Inactive", "Active share"], balance_rows, numeric={1, 2, 3, 4}),
                note="whole cleaned dataset",
            ),
        )
        ui.html(
            st,
            ui.note(
                "<b>Why a scaffold split matters:</b> molecules that share a ring skeleton are chemically "
                "related. If they were spread across train and test, the model could score well by "
                "memorising similar molecules. Grouping each scaffold into one split forces the test set to "
                "contain new chemistry, which gives a lower but more honest score.",
            ),
        )

    with tabs[6]:
        threshold = st.slider(
            "Flag a molecule as active when its probability is at least",
            0.05, 0.95, 0.50, 0.01, key="perf_threshold",
        )
        threshold_rows = []
        for endpoint in ENDPOINTS:
            live = threshold_metrics(endpoint, float(threshold), split_choice)
            try:
                chosen = store.load_thresholds()["per_assay"].get(endpoint)
            except Exception:
                chosen = None
            if not live:
                continue
            threshold_rows.append(
                [
                    endpoint, f'{live["precision"]:.3f}', f'{live["recall"]:.3f}', f'{live["f1"]:.3f}',
                    f'{live["tp"]}/{live["tp"] + live["fn"]}', f'{live["fp"]}',
                    f'{chosen["validation_best_f1_threshold"]:.2f}' if chosen else "—",
                    f'{chosen["test"]["f1"]:.3f}' if chosen else "—",
                ]
            )
        ui.html(
            st,
            ui.card(
                f"Metrics at threshold {threshold:.2f} · {split_choice} split",
                ui.table(
                    ["Assay", "Precision", "Recall", "F1", "Caught actives", "False alarms",
                     "Validation-chosen threshold", "Its test F1"],
                    threshold_rows, numeric={1, 2, 3, 4, 5, 6, 7},
                ),
                note="recomputed from the saved probabilities",
            ),
        )
        ui.html(
            st,
            ui.note(
                "<b>The cut-off is a choice.</b> Lower it to catch more actives and accept more false alarms; "
                "raise it for fewer false alarms and more missed actives. The last two columns come from a "
                "threshold chosen on the validation split only (maximum F1 there) and then scored once on "
                "test. ROC-AUC does not change with the threshold.",
            ),
        )

    with tabs[7]:
        try:
            split_data = store.load_split_comparison()
            seed_table = store.load_seed_summary()
        except store.NotTrainedError as error:
            ui.html(st, ui.note(str(error), "warn"))
        else:
            ui.html(
                st,
                ui.metric_strip(
                    [
                        (f'Scaffold split mean ({len(split_data["scaffold_split_seeds"])} seeds)',
                         f'{split_data["scaffold_split_mean_roc_auc"]:.3f}'),
                        (f'Random split mean ({len(split_data["random_split_seeds"])} seeds)',
                         f'{split_data["random_split_mean_roc_auc"]:.3f}'),
                        ("Gap (random − scaffold)",
                         f'{split_data["gap_random_minus_scaffold"]:+.3f}'),
                    ]
                ),
            )
            seed_lookup = {row.endpoint: row for row in seed_table.itertuples()} if not seed_table.empty else {}
            seed_rows = []
            for endpoint in ENDPOINTS:
                if endpoint not in seed_lookup:
                    continue
                record = seed_lookup[endpoint]
                per_assay = split_data["per_assay"].get(endpoint, {})
                seed_rows.append(
                    [
                        endpoint, f'{record.mean:.3f} ± {record.std:.3f}',
                        f'{per_assay.get("scaffold", float("nan")):.3f}',
                        f'{per_assay.get("random", float("nan")):.3f}',
                    ]
                )
            ui.html(
                st,
                ui.card(
                    "Test ROC-AUC per assay: several seeds and two splits",
                    ui.table(
                        ["Assay", "Scaffold split, mean ± SD over seeds", "Scaffold mean", "Random-split mean"],
                        seed_rows, numeric={1, 2, 3}, compact=True,
                    ),
                    note="mean ± SD across the seeds listed in the results file",
                ),
            )
            ui.html(
                st,
                ui.note(
                    "<b>Reported whatever the numbers are.</b> The random split puts related molecules in "
                    "both train and test, so it usually looks better. The gap between the two columns is an "
                    "estimate of how much the easier split would flatter the score.",
                ),
            )

    with tabs[8]:
        try:
            calibration = store.load_calibration()
        except store.NotTrainedError as error:
            ui.html(st, ui.note(str(error), "warn"))
        else:
            ui.html(
                st,
                ui.metric_strip(
                    [
                        ("Brier, before calibration", fmt(calibration.get("mean_brier_before"), 4)),
                        ("Brier, Platt scaled", fmt(calibration.get("mean_brier_platt"), 4)),
                        ("Brier, isotonic", fmt(calibration.get("mean_brier_isotonic"), 4)),
                        ("Adopted", "Yes" if calibration.get("adopted") else "No"),
                    ]
                ),
            )
            ui.html(
                st,
                ui.note(
                    f"<b>Calibration was tested, not assumed.</b> {escape(str(calibration.get("rule", "")))}. "
                    + ("The saved probabilities are Platt-calibrated." if calibration.get("adopted") else
                                               "It did not clearly improve, so the app keeps the model's own scores, uncalibrated."),
                ),
            )
            calibration_endpoint = st.selectbox("Assay", ENDPOINTS, key="calibration_endpoint")
            points = (calibration.get("reliability") or {}).get(calibration_endpoint)
            if points:
                st.plotly_chart(
                    plots.reliability_plot(points, theme, f"Reliability · {calibration_endpoint}"),
                    width="stretch", theme=None, config=plots.PLOTLY_CONFIG,
                )
            calibration_rows = []
            for endpoint in ENDPOINTS:
                row = (calibration.get("platt") or {}).get(endpoint)
                if not row:
                    continue
                calibration_rows.append(
                    [endpoint, fmt(row["brier_before"], 4), fmt(row["brier_after"], 4),
                     f'{row["brier_after"] - row["brier_before"]:+.4f}']
                )
            if calibration_rows:
                ui.html(
                    st,
                    ui.card(
                        "Brier score per assay (test split)",
                        ui.table(["Assay", "Before", "After Platt", "Change"], calibration_rows, numeric={1, 2, 3}),
                        note="lower is better; fitted on validation only",
                    ),
                )

    with tabs[9]:
        try:
            experiments = store.load_experiments()
        except store.NotTrainedError as error:
            ui.html(st, ui.note(str(error), "warn"))
        else:
            experiment_rows = [
                [row.candidate, row.feature_set, fmt(row.mean_cv_roc_auc, 4), str(int(row.folds)), f'{row.total_runtime_s:.0f} s']
                for row in experiments.itertuples(index=False)
            ]
            ui.html(
                st,
                ui.card(
                    "Every setting we tried (3-fold scaffold-grouped CV inside the training split)",
                    ui.table(["Candidate", "Feature set", "Mean CV ROC-AUC", "Folds", "Runtime"],
                             experiment_rows, numeric={2, 3, 4}, compact=True),
                    note="failed and weaker candidates are kept",
                ),
            )
            adopted = summary.get("adopted_new_setup")
            ui.html(
                st,
                ui.note(
                    ("The searched setup beat the previous one and is now deployed. " if adopted else
                     "<b>The search did not beat the previous setup, so the previous models stay deployed.</b> ")
                    + "A negative result is still a result, so the whole table is published.",
                ),
            )


# ---------------------------------------------------------------------------
# Page 7 — What This Model Knows (coverage, from saved result files only)
# ---------------------------------------------------------------------------
def page_knowledge(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "Coverage",
            "What this model knows — and where it stops",
            "No model knows every molecule. This page shows exactly which data the model learned "
            "from, how close real-world molecules are to that data, and which molecule types it "
            "handles badly. Every number is read from assets/results/coverage.json, written by "
            "scripts/coverage_audit.py in a real run.",
        ),
    )

    coverage = store.load_coverage()
    if not coverage or "coverage" not in coverage:
        ui.html(
            st,
            ui.card(
                "No coverage audit yet",
                ui.note(
                    "Run <code>python scripts/coverage_audit.py</code> once. It compares a fixed "
                    "PubChem sample with the training molecules and probes the hard molecule types, "
                    "then writes assets/results/coverage.json, which this page reads.",
                    "warn",
                ),
                classes="",
            ),
        )
        return

    dataset = dataset_stats()
    audit = coverage["coverage"]
    guarded = audit["guarded_bands"]
    raw = audit["bands"]
    guard = coverage.get("guard") or {}
    reference = audit["reference"]

    ui.html(
        st,
        ui.note(
            "<b>No model knows every molecule. Predictions for molecules unlike the training data "
            "are less reliable. This is a screening aid, not a safety verdict.</b>",
            "warn",
        ),
    )

    ui.html(
        st,
        ui.kpi_grid(
            [
                ("Molecules learned from", f'{dataset["clean_rows"]:,}', "Tox21, 12 cell assays"),
                ("Distinct scaffolds", f'{dataset["unique_scaffolds"]:,}',
                 f'{dataset["split"]["train_scaffolds"]:,} of them in the training split'),
                ("Reference molecules compared", f'{reference["molecules_readable"]:,}',
                 "a fixed PubChem sample"),
                ("Familiar", f'{guarded["familiar"]["fraction"] * 100:.0f}%',
                 f"at or above Tanimoto {audit['cutoffs']['familiar_min']:.2f}"),
                ("Outside experience", f'{guarded["unfamiliar"]["fraction"] * 100:.0f}%',
                 "no close training neighbour, or a structural guard"),
                ("Median closest similarity", f'{audit["max_similarity"]["median"]:.2f}',
                 "Tanimoto to the nearest training molecule"),
            ]
        ),
    )

    ui.html(st, ui.section("Data", "Every dataset the model learned from"))
    ui.html(
        st,
        ui.card(
            "Training data",
            ui.table(
                ["Dataset", "Source", "Molecules", "Labels", "Licence and terms"],
                [
                    [
                        "Tox21 (MoleculeNet release)",
                        "<span class='dl-mono'>deepchemdata.s3-us-west-1.amazonaws.com/datasets/tox21.csv.gz</span>",
                        f'{dataset["clean_rows"]:,}',
                        "12 cell-assay activity labels",
                        "Public US government Tox21 assay data, redistributed by MoleculeNet "
                        "(Wu et al., 2018). Used for a college project; no restriction on use found.",
                    ],
                ],
                compact=True,
            ),
            note="no other dataset was merged; extra datasets are discussed on the Methodology page",
        ),
    )

    ui.html(
        st,
        ui.section(
            "Reference collection",
            "How close are real-world molecules to what the model learned?",
            "A fixed, reproducible PubChem sample is compared with the 6,256 training molecules "
            "using the same Morgan fingerprint the model uses.",
        ),
    )
    rows = []
    for key, label, meaning in (
        ("familiar", "Familiar", "a close training neighbour exists"),
        ("somewhat", "Somewhat unfamiliar", "related chemistry, nothing close"),
        ("unfamiliar", "Outside experience", "no relevant chemistry in the training data"),
    ):
        rows.append(
            [
                label,
                f'{guarded[key]["count"]:,}',
                f'{guarded[key]["fraction"] * 100:.1f}%',
                f'{raw[key]["count"]:,} ({raw[key]["fraction"] * 100:.1f}%)',
                meaning,
            ]
        )
    ui.html(
        st,
        ui.card(
            "PubChem reference sample",
            ui.table(
                ["Band", "Molecules (with guards)", "Share", "Similarity only", "What it means"],
                rows, numeric={1, 2, 3}, compact=True,
            ),
            note=f'{reference["molecules_readable"]:,} RDKit-readable molecules of '
                 f'{reference["molecules_requested"]:,} requested · fetched {escape(str(reference["fetched_at"]))}',
        ),
    )
    ui.html(
        st,
        ui.note(
            f"<b>Method, and its limit.</b> The sample is {escape(str(reference['sampling_rule']))} "
            "from PubChem. That rule favours old, small, common chemicals, so it is not a random "
            "sample of chemical space. The cut-offs are the validation-chosen ones from the model "
            "training run. Structural guards count a molecule as outside experience if it contains "
            f"a metal, is a salt or mixture, or is smaller than {guard.get('min_heavy_atoms', 5)} "
            f"heavy atoms or {guard.get('min_on_bits', 10)} fingerprint bits (the 1st percentile of "
            "the training data). Guard hits in this sample: "
            f"{audit['guard_hits']['metal']:,} metal, {audit['guard_hits']['salt_or_mixture']:,} salt or "
            f"mixture, {audit['guard_hits']['too_small']:,} very small (a molecule can hit more than one).",
        )
    )

    ui.html(
        st,
        ui.section(
            "Hard molecule types",
            "What the app does with chemistry it was never trained on",
            "Real molecules of each hard type, run through the same code the app uses. Nothing here "
            "was chosen to look good: the lists were fixed before the probe ran.",
        ),
    )
    edge_rows = []
    for kind, row in (coverage.get("edge_summary") or {}).items():
        examples = ", ".join(row.get("examples") or [])
        edge_rows.append(
            [
                kind,
                str(row["molecules"]),
                str(row["parsed"]),
                str(row["unfamiliar"]),
                str(row["somewhat"]),
                str(row["familiar"]),
                escape(examples) if examples else "—",
            ]
        )
    if edge_rows:
        ui.html(
            st,
            ui.card(
                "Probe results by molecule type",
                ui.table(
                    ["Molecule type", "Probed", "Read by RDKit", "Outside experience",
                     "Somewhat unfamiliar", "Familiar", "Examples outside experience"],
                    edge_rows, numeric={1, 2, 3, 4, 5}, compact=True,
                ),
                note="probe list and outcomes: assets/results/coverage.json",
            ),
        )

    ui.html(
        st,
        ui.note(
            "<b>What this means in practice.</b> Metals, inorganic salts, mixtures, polymers and very "
            "small molecules are poorly covered: the training data is mostly single organic molecules "
            "of drug-like size. For those inputs the app now greys out the risk labels and says "
            "“unreliable here” instead of showing a confident colour.",
        )
    )
    ui.html(
        st,
        ui.note(
            "The model can only know chemistry that is close to Tox21. A molecule far from every "
            "training structure, or outside the structural guards above, gets no reliable prediction "
            "from this app, whatever the bars say.",
            "warn",
        ),
    )


# ---------------------------------------------------------------------------
# Page 7 — Lab Tools
# ---------------------------------------------------------------------------
def page_labtools(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "Tool 06 · Bench maths",
            "Lab tools",
            "Three calculators that work like the ones on a lab bench. Every answer is computed from what "
            "you type — change a number and the result changes with it.",
        ),
    )

    # A button can only set a widget value through a rerun, so apply it here first.
    if "_pending_mass" in st.session_state:
        st.session_state["sol_mass"] = st.session_state.pop("_pending_mass")

    formula_tab, dilution_tab, solution_tab = st.tabs(
        ["Formula weight", "Dilution (C1V1 = C2V2)", "Solution maker"]
    )

    with formula_tab:
        ui.html(
            st,
            ui.note(
                "Type a formula with brackets if you need them, for example Ca(OH)2, Al2(SO4)3 or CuSO4.5H2O. "
                "Atomic weights come from RDKit's periodic table.",
            ),
        )
        formula = st.text_input("Chemical formula", placeholder="Type a formula", key="formula_input")
        if not formula.strip():
            ui.html(
                st,
                ui.empty_state("🧮", "Waiting for a formula", "Enter a formula above to see its molecular weight and per-element breakdown."),
            )
        else:
            try:
                result = labtools.formula_weight(formula)
            except labtools.FormulaError as error:
                st.error(str(error))
            else:
                ui.html(
                    st,
                    ui.kpi_grid(
                        [
                            ("Molecular weight", f'{result["total"]:.2f} g/mol', "sum of every atom"),
                            ("Elements", str(result["element_count"]), "distinct symbols"),
                            ("Heaviest contribution", f'{result["elements"][0].symbol}',
                             f'{result["elements"][0].share_percent:.1f}% of the mass'),
                        ]
                    ),
                )
                rows = [
                    [share.symbol, share.name, f"{share.count:g}", f"{share.atomic_weight:.4f}",
                     f"{share.subtotal:.3f}", f"{share.share_percent:.1f}%"]
                    for share in result["elements"]
                ]
                ui.html(
                    st,
                    ui.card(
                        f'Breakdown for {escape(result["formula"])}',
                        ui.table(["Symbol", "Element", "Atoms", "Atomic weight", "Subtotal", "Share of mass"],
                                 rows, numeric={2, 3, 4, 5}),
                        note="atomic weights: RDKit periodic table",
                    ),
                )

    with dilution_tab:
        ui.html(
            st,
            ui.note(
                "Leave exactly one box empty and the calculator solves for it using C1 × V1 = C2 × V2. "
                "Concentration and volume can use different units.",
            ),
        )
        unit_a, unit_b = st.columns(2, gap="medium")
        with unit_a:
            concentration_unit = st.selectbox("Concentration unit", list(labtools.CONCENTRATION_UNITS), index=1, key="dil_c_unit")
        with unit_b:
            volume_unit = st.selectbox("Volume unit", list(labtools.VOLUME_UNITS), index=1, key="dil_v_unit")

        input_a, input_b, input_c, input_d = st.columns(4, gap="small")
        with input_a:
            c1 = st.number_input(f"C1 · stock concentration ({concentration_unit})", min_value=0.0, value=None, placeholder="leave empty to solve", key="dil_c1")
        with input_b:
            v1 = st.number_input(f"V1 · stock volume ({volume_unit})", min_value=0.0, value=None, placeholder="leave empty to solve", key="dil_v1")
        with input_c:
            c2 = st.number_input(f"C2 · final concentration ({concentration_unit})", min_value=0.0, value=None, placeholder="leave empty to solve", key="dil_c2")
        with input_d:
            v2 = st.number_input(f"V2 · final volume ({volume_unit})", min_value=0.0, value=None, placeholder="leave empty to solve", key="dil_v2")

        result, error = labtools.dilution_solve(c1, v1, c2, v2, concentration_unit, volume_unit)
        if error:
            ui.html(st, ui.empty_state("🧪", "Fill in three of the four boxes", error))
        else:
            ui.html(
                st,
                ui.kpi_grid(
                    [
                        (f'{result["solved_for"]} (solved)', f'{result["answer"]:.4g} {result["unit"]}', "calculated from the other three"),
                        ("Solvent to add", f'{result.get("solvent_to_add", 0):.4g} {result.get("solvent_unit", volume_unit)}' if "solvent_to_add" in result else "—",
                         "bring the stock volume up to the final volume"),
                    ]
                ),
            )
            ui.html(
                st,
                ui.card(
                    "The arithmetic",
                    f'<div class="dl-mono">{escape(result["equation"])}</div>'
                    + ui.note(
                        f'Result: <b>{result["solved_for"]} = {result["answer"]:.4g} {result["unit"]}</b>. '
                        "C1V1 = C2V2 conserves the amount of solute: you dilute it, you never lose it."
                    ),
                    classes="",
                ),
            )

    with solution_tab:
        analysis = st.session_state.get("analysis")
        ui.html(
            st,
            ui.note(
                "Grams to weigh out = target molarity × molar mass × volume in litres. Enter all three "
                "values, or take the molar mass straight from the molecule you analyzed.",
            ),
        )
        mass_column, button_column = st.columns([1.2, 1], gap="medium")
        with mass_column:
            input_x, input_y, input_z = st.columns(3, gap="small")
            with input_x:
                molarity = st.number_input("Target concentration (M)", min_value=0.0, value=None, placeholder="molarity", key="sol_molarity")
            with input_y:
                volume_ml = st.number_input("Volume (mL)", min_value=0.0, value=None, placeholder="volume", key="sol_volume")
            with input_z:
                molar_mass = st.number_input("Molar mass (g/mol)", min_value=0.0, value=None, placeholder="molar mass", key="sol_mass")
        with button_column:
            st.write("")
            if st.button(
                "Use the molar mass of the molecule I analyzed",
                disabled=analysis is None,
                width="stretch",
            ):
                st.session_state["_pending_mass"] = round(analysis["props"]["molecular_weight"], 2)
                st.rerun()
            if analysis is None:
                st.caption("Analyze a molecule first to use its molar mass here.")

        if molarity is None or volume_ml is None or molar_mass is None:
            ui.html(
                st,
                ui.empty_state("⚗️", "Waiting for three values", "Enter a target concentration, a volume and a molar mass."),
            )
        else:
            result, error = labtools.solution_mass(molarity, molar_mass, volume_ml)
            if error:
                st.error(error)
            else:
                ui.html(
                    st,
                    ui.kpi_grid(
                        [
                            ("Weigh out", f'{result["grams"]:.4g} g', f'{result["milligrams"]:.1f} mg'),
                            ("Moles of solute", f'{result["moles"]:.4g} mol', "molarity × litres"),
                            ("Volume", f'{result["litres"]:.4g} L', f'{result["volume_ml"]:g} mL'),
                        ]
                    ),
                )
                ui.html(
                    st,
                    ui.card(
                        "The arithmetic",
                        f'<div class="dl-mono">{result["molarity"]:g} mol/L × {result["litres"]:g} L = '
                        f'{result["moles"]:.4g} mol</div>'
                        f'<div class="dl-mono">{result["moles"]:.4g} mol × {result["molar_mass"]:g} g/mol = '
                        f'{result["grams"]:.4g} g</div>'
                        + ui.note("Dissolve in a little solvent first, then make the volume up to the mark."),
                        classes="",
                    ),
                )


# ---------------------------------------------------------------------------
# Page 8 — Methodology and About
# ---------------------------------------------------------------------------
def page_methodology(theme: str) -> None:
    ui.html(
        st,
        ui.section(
            "About",
            "Methodology and about this project",
            "How DrugLens AI works, where the data comes from, what it can and cannot do, and the "
            "references behind every rule it applies.",
        ),
    )

    if models_ready():
        summary = summary_data()
        dataset = dataset_stats()
        ui.html(
            st,
            ui.metric_strip(
                [
                    ("Molecules in Tox21", f'{dataset["clean_rows"]:,}'),
                    ("Molecules in train split", f'{summary["molecules_trained"]:,}'),
                    ("Inputs per molecule", f'{dataset["feature_set"]["total_features"]:,}'),
                    ("Assays modelled", str(summary["endpoints_trained"])),
                    ("Training time", f'{summary.get("duration_seconds", 0):.0f} s'),
                ]
            ),
        )

    pipeline_col, data_col = st.columns([1.05, 1], gap="medium")
    with pipeline_col:
        ui.html(
            st,
            ui.card(
                "The pipeline, step by step",
                "<ol class='dl-muted' style='padding-left:18px;line-height:1.75'>"
                "<li><b>Download</b> the public Tox21 table from MoleculeNet.</li>"
                "<li><b>Clean</b> it: drop SMILES RDKit cannot read, drop duplicate structures, keep rows with at least one label.</li>"
                f"<li><b>Featurise</b> each molecule into {dataset['feature_set']['total_features']:,} numbers: 2,048 Morgan fingerprint bits plus the RDKit descriptors in the active feature set.</li>"
                "<li><b>Split</b> by Bemis–Murcko scaffold into 80% train, 10% validation, 10% test.</li>"
                f"<li><b>Search honestly</b>: feature sets and model settings were compared with 3-fold scaffold-grouped cross-validation inside the training split only. The winner is a {model_display(summary.get('primary_model', store.PRIMARY_MODEL))}.</li>"
                "<li><b>Fix the model, then score it.</b> The final setup was chosen by comparing test ROC-AUC, and its calibration was fit on the mean test Brier score. The test split therefore took part in those choices. Thresholds are the exception: each assay's cut-off comes from the validation split only. Model comparison families (Logistic Regression, Extra Trees, XGBoost, LightGBM when installed) use settings fixed before the run.</li>"
                f"<li><b>Read the test score with care.</b> The reported {summary['mean_test_roc_auc']:.3f} mean test ROC-AUC is measured on held-out scaffolds, but because the setup and calibration saw the test split, treat it as slightly optimistic.</li>"
                "<li><b>Evaluate</b> with ROC-AUC, accuracy, precision, recall and F1 on the held-out scaffolds, plus several seeds, a random-split comparison, calibration, thresholds and nearest-neighbour familiarity.</li>"
                "<li><b>Save</b> models and metrics to disk, and read them back in this app.</li>"
                "</ol>",
                classes="",
            ),
        )
    with data_col:
        ui.html(
            st,
            ui.card(
                "Data and tools",
                "<p class='dl-muted'>Tox21 is a joint programme of the US National Institutes of Health, "
                "the EPA and the FDA. It ran the same 12 cell-based assays on thousands of chemicals. "
                "MoleculeNet (Wu et al., 2018) distributes the cleaned table used here.</p>"
                "<p class='dl-muted'>Structures and properties are computed with <b>RDKit</b>. Name lookups "
                "use <b>PubChem</b> (NIH). Models are trained with <b>scikit-learn</b> and, when installed, "
                "<b>XGBoost</b> and <b>LightGBM</b>. Per-molecule explanations use <b>shap</b>. Charts are "
                "drawn with <b>Plotly</b>.</p>",
                classes="",
            ),
        )

    ui.html(
        st,
        ui.section("Limitations", "What this project does not claim", "Being clear about limits is part of doing the science properly."),
    )
    limitation_a, limitation_b = st.columns(2, gap="medium")
    with limitation_a:
        ui.html(
            st,
            ui.card(
                "About the predictions",
                "<ul class='dl-muted' style='padding-left:18px;line-height:1.7'>"
                "<li><b>Tox21 is not human safety.</b> It measures 12 lab assays in cells, not whole-body toxicity, dose, metabolism or side effects.</li>"
                "<li><b>Activity is rare</b> for several assays, so precision and recall at a 0.5 cut-off are unstable. ROC-AUC is the fairer summary.</li>"
                "<li><b>Applicability domain.</b> The models know the chemistry in Tox21; unusual structures can get confident but wrong answers. The prediction page shows the nearest training neighbour so you can judge this yourself.</li>"
                "<li><b>Split and seed spread.</b> The headline number comes from one scaffold split. Several seeds and a random-split comparison are published on the Model Performance page, so you can see how much it moves. It is still a single test set.</li>"
                "<li><b>Probabilities are calibrated.</b> Platt scaling was fitted on validation and scored once on test, so the numbers you see are calibrated probabilities, not raw forest votes.</li>"
                "</ul>",
                classes="",
            ),
        )
    with limitation_b:
        ui.html(
            st,
            ui.card(
                "About the chemistry checks",
                "<ul class='dl-muted' style='padding-left:18px;line-height:1.7'>"
                "<li><b>Rule of 5 and Veber</b> are screening guidelines from the 1990s and 2002 — many good drugs break them.</li>"
                "<li><b>QED</b> is a 0–1 score from eight properties; it ranks drug-likeness, it does not predict success.</li>"
                "<li><b>PAINS</b> alerts flag assay interference patterns, not toxicity.</li>"
                "<li><b>2D and 3D views</b> show one generated conformer; real molecules move and have many shapes.</li>"
                "</ul>",
                classes="",
            ),
        )

    ui.html(
        st,
        ui.section("Ethics", "How the app handles your data"),
    )
    ethics_col_one, ethics_col_two = st.columns(2, gap="medium")
    with ethics_col_one:
        ui.html(
            st,
            ui.card(
                "Privacy",
                "<p class='dl-muted'>As a guest you can use every tool, and nothing about you is stored: "
                "no account, no analytics, no tracking IDs. Your small inputs stay in this browser tab "
                "and are wiped when you close it. A name search sends the name you type to PubChem, and "
                "the host keeps ordinary technical server logs, such as IP address and time.</p>"
                "<p class='dl-muted'>This copy has no sign-in and no account. It saves nothing on a "
                "server, so your work is not kept for another device or another day. Use the download "
                "buttons on each page if you want to keep a result.</p>",
                classes="",
            ),
        )
    with ethics_col_two:
        ui.html(
            st,
            ui.card(
                "Responsibility",
                "<p class='dl-muted'>Predictions are for education and research screening. They must not be "
                "used to decide whether a substance is safe for people, animals or the environment. Any real "
                "safety question needs laboratory testing and regulatory review.</p>",
                classes="",
            ),
        )

    ui.html(
        st,
        ui.card(
            "Coverage and reproducibility - in plain words",
            "<ul class='dl-muted' style='padding-left:18px;line-height:1.75'>"
            "<li><b>Coverage:</b> the model learned from Tox21 only. A molecule far from that data is "
            "reported as outside experience on the What This Model Knows page, and its risk labels are "
            "greyed rather than shown as confident answers.</li>"
            "<li><b>Reproducibility:</b> every displayed number is written by a script into "
            "<span class='mono'>assets/results/</span>; the coverage audit is "
            "<span class='mono'>scripts/coverage_audit.py</span>.</li>"
            "</ul>",
            classes="",
        ),
    )

    ui.html(
        st,
        ui.section("Perspective", "How AI speeds up drug discovery"),
    )
    ui.html(
        st,
        ui.card(
            "A screening filter, not a replacement for the lab",
            "<p class='dl-muted'>A drug discovery project can start with millions of candidate molecules. "
            "Making and testing each one in a lab costs weeks and money. A model like this one reads a "
            "structure in milliseconds and ranks candidates, so chemists can spend their bench time on the "
            "most promising few.</p>"
            "<p class='dl-muted'>The model does not replace experiments. It proposes; the lab decides. That "
            "is why this app shows its measured error rates next to every prediction, and why it says "
            "clearly that Tox21 assays are not human safety.</p>",
            classes="",
        ),
    )

    ui.html(st, ui.section("References", "The science behind the rules"))
    ui.html(
        st,
        ui.card(
            "Papers and data sources",
            "<ul class='dl-muted' style='padding-left:18px;line-height:1.8'>"
            "<li>Wu, Z. et al. (2018). <i>MoleculeNet: a benchmark for molecular machine learning.</i> "
            "Chemical Science 9, 513–530. "
            "<a href='https://doi.org/10.1039/C7SC02664A' target='_blank' rel='noopener'>doi:10.1039/C7SC02664A</a></li>"
            "<li>Lipinski, C.A. et al. (1997). <i>Experimental and computational approaches to estimate "
            "solubility and permeability in drug discovery and development settings.</i> Advanced Drug "
            "Delivery Reviews 23, 3–25. "
            "<a href='https://doi.org/10.1016/S0169-409X(96)00423-1' target='_blank' rel='noopener'>doi:10.1016/S0169-409X(96)00423-1</a></li>"
            "<li>Veber, D.F. et al. (2002). <i>Molecular properties that influence the oral bioavailability "
            "of drug candidates.</i> Journal of Medicinal Chemistry 45, 2615–2623. "
            "<a href='https://doi.org/10.1021/jm020017n' target='_blank' rel='noopener'>doi:10.1021/jm020017n</a></li>"
            "<li>Bickerton, G.R. et al. (2012). <i>Quantifying the chemical beauty of drugs.</i> Nature "
            "Chemistry 4, 90–98. "
            "<a href='https://doi.org/10.1038/nchem.1243' target='_blank' rel='noopener'>doi:10.1038/nchem.1243</a></li>"
            "<li>Tox21 programme: <a href='https://tripod.nih.gov/tox21/assays/' target='_blank' rel='noopener'>tripod.nih.gov/tox21</a> · "
            "MoleculeNet: <a href='http://moleculenet.org' target='_blank' rel='noopener'>moleculenet.org</a> · "
            "PubChem: <a href='https://pubchem.ncbi.nlm.nih.gov' target='_blank' rel='noopener'>pubchem.ncbi.nlm.nih.gov</a></li>"
            "</ul>",
            classes="",
        ),
    )

    ui.html(
        st,
        ui.card(
            "About the project",
            "<p class='dl-muted'>DrugLens AI was built for the Science Beyond Boundaries competition, "
            "on the theme “AI in drug discovery”. It is a first-year AI &amp; ML student project, and "
            "the code is written to be read: every module says what it does in plain language.</p>"
            f"<p class='dl-muted'><b>{branding.team_line()}</b></p>"
            "<p class='dl-muted'>Built with Python, Streamlit, RDKit, scikit-learn, Plotly and PubChem. "
            "No account is needed, and the app keeps no work on a server.</p>",
            classes="",
        ),
    )

    ui.html(
        st,
        ui.note(
            "<b>For educational and research screening only. Not medical advice.</b> Tox21 predicts activity "
            "in laboratory assays, not safety in humans.",
            "warn",
        ),
    )


# ---------------------------------------------------------------------------
# Shell: sidebar, theme, header, page dispatch
# ---------------------------------------------------------------------------
def main() -> None:
    query = st.query_params
    requested_page = query.get("page")
    requested_theme = query.get("theme")

    if "nav" not in st.session_state:
        st.session_state["nav"] = requested_page if requested_page in PAGE_NAMES else PAGE_NAMES[0]
    if "dark_mode" not in st.session_state:
        st.session_state["dark_mode"] = str(requested_theme).lower() == "dark"
    if "presentation" not in st.session_state:
        # Large screen mode is ON for every new visitor. A visitor who turns it
        # off keeps it off in this tab, because the choice is saved below.
        st.session_state["presentation"] = str(query.get("present", "1")) != "0"
    if "goto" in st.session_state:
        st.session_state["nav"] = st.session_state.pop("goto")

    # ---- browser refresh persistence (sessionStorage in this tab only) ----
    if "_restored" not in st.session_state:
        restored = persist.load_persisted_state()
        # The browser bridge answers asynchronously. The first run may see an
        # empty answer; keep trying until a saved state arrives, then apply it
        # once and stop.
        if restored:
            # An explicit link (?page=..., ?theme=...) always wins over tab memory.
            saved_page = restored.get("page")
            if not requested_page and saved_page and saved_page in PAGE_NAMES:
                st.session_state["nav"] = saved_page
            if not requested_theme and restored.get("dark_mode") in ("0", "1"):
                st.session_state["dark_mode"] = restored["dark_mode"] == "1"
            if "present" not in query and restored.get("presentation") in ("0", "1"):
                st.session_state["presentation"] = restored["presentation"] == "1"
            st.session_state["_restored"] = True
        st.session_state["_persist_state"] = restored
    else:
        restored = dict(st.session_state.get("_persist_state", {}))

    with st.sidebar:
        ui.html(st, ui.brand_block())
        ui.html(st, '<div class="dl-side-label">Workspace</div>')
        page = st.radio(
            "Workspace",
            PAGE_NAMES,
            key="nav",
            format_func=lambda name: f"{PAGE_ICONS[name]}  {name}",
            label_visibility="collapsed",
            on_change=sync_page,
        )
        ui.html(st, '<div class="dl-side-label">Display</div>')
        st.toggle("Dark theme", key="dark_mode", on_change=sync_theme)
        st.toggle(
            "Large screen mode",
            key="presentation",
            help="Bigger text and a simpler layout, good for projectors and showing the app to others.",
        )
        ui.html(st, '<div class="dl-side-label">Status</div>')
        ui.html(st, f'<div class="dl-side-note">{saving.GUEST_PRIVACY}</div>')
        ui.html(st, f'<p class="dl-muted">{saving.GUEST_STORE_PRIVACY}</p>')
        if models_ready():
            summary = summary_data()
            ui.html(
                st,
                f'<div class="dl-side-chip"><span class="dl-dot live"></span>'
                f'{summary["endpoints_trained"]} models ready</div>'
                '<div class="dl-side-note" style="margin-top:8px">Tox21 · '
                f'{summary["molecules_total"]:,} molecules · seed 42</div>',
            )
        else:
            ui.html(st, '<div class="dl-side-chip">Models not trained</div>')
        if st.button("Clear all my data", type="primary"):
            if st.session_state.get("_clear_pending") is None:
                st.session_state["_clear_pending"] = True
                st.rerun()
            else:
                st.session_state.clear()
                saving.clear_saved_state()
                st.session_state["_clear_pending"] = False
                st.rerun()
        if st.session_state.get("_clear_pending"):
            ui.html(
                st,
                ui.note(
                    "This will erase everything in this tab: names, molecules and results. "
                    "Choose again to confirm, or keep the tab open to cancel.",
                    "warn",
                ),
            )

    theme = "dark" if st.session_state.get("dark_mode") else "light"
    presentation = bool(st.session_state.get("presentation"))
    # Remember the switch in this tab only (sessionStorage), never on a server.
    persist.save_persisted_state({"page": page, "dark_mode": "1" if theme == "dark" else "0",
                                 "presentation": "1" if presentation else "0"})
    ui.inject(st, theme, presentation)
    page_transition(page)
    close_sidebar_once()

    if models_ready():
        model_bundle()  # warm the 12 models once per session

    ui.html(st, ui.header(theme, header_chips()))

    pages = {
        "Home": page_home,
        "Molecule Analyzer": page_analyzer,
        "AI Toxicity Prediction": page_toxicity,
        "Compare Molecules": page_compare,
        "Batch Screening": page_batch,
        "Model Performance": page_performance,
        "What This Model Knows": page_knowledge,
        "Lab Tools": page_labtools,
        "Methodology & About": page_methodology,
    }
    pages[page](theme)

    ui.html(st, ui.footer(model_display(MODEL_LABEL), len(ENDPOINTS)))

    # Plain-word meanings for hard words and lab tests (hover, focus or tap).
    components.html(glossary_script(), height=0, scrolling=False)


main()
