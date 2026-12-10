"""The look and feel of DrugLens AI.

Everything visual lives here:
  * THEMES      - the two colour palettes (light and dark), used by the CSS and by the charts
  * build_css() - one stylesheet with design tokens, components and animations
  * components  - small HTML builders (header, cards, KPI tiles, badges, tables, bars)
  * motion      - the hero animation, the counting stats and the pulsing loader

The design rule is: one radius, one spacing scale, one type scale, and colour is
never the only signal (every badge also has an icon and a word).
"""

from __future__ import annotations

import json
import re

# ---------------------------------------------------------------------------
# Palettes
# ---------------------------------------------------------------------------
THEMES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#F4F8FA",
        "bg_alt": "#E9F2F6",
        "sidebar": "#FFFFFF",
        "card": "#FFFFFF",
        "card_alt": "#F2F8FA",
        "input": "#FFFFFF",
        "text": "#0B1F2A",
        "muted": "#4A6673",
        "border": "rgba(11,31,42,0.10)",
        "border_strong": "rgba(11,31,42,0.20)",
        "brand": "#0E7C86",
        "brand_ink": "#0B5B62",
        "accent": "#2EC4B6",
        "mint": "#2EC4B6",
        "hover": "rgba(14,124,134,0.08)",
        "active_bg": "rgba(46,196,182,0.16)",
        "active_border": "rgba(14,124,134,0.45)",
        "green_bg": "#E3F5EC",
        "green_ink": "#1B7A50",
        "amber_bg": "#FFF2DE",
        "amber_ink": "#8A5208",
        "amber": "#F2A541",
        "coral_bg": "#FCE9E3",
        "coral_ink": "#A83517",
        "coral": "#E4572E",
        "grid": "rgba(11,31,42,0.08)",
        "shadow": "0 10px 28px rgba(11,31,42,0.07)",
        "shadow_hover": "0 18px 40px rgba(11,31,42,0.12)",
        "hero_text": "#F4F8FA",
        "hero_bg": "linear-gradient(135deg,#0B1F2A 0%,#0E3D4A 55%,#0E7C86 100%)",
        "chart_bg": "#FFFFFF",
    },
    "dark": {
        "bg": "#0B1F2A",
        "bg_alt": "#081821",
        "sidebar": "#0A1B25",
        "card": "#112F3C",
        "card_alt": "#0E2733",
        "input": "#0E2733",
        "text": "#EAF3F6",
        "muted": "#A6C0CA",
        "border": "rgba(255,255,255,0.10)",
        "border_strong": "rgba(255,255,255,0.22)",
        "brand": "#2EC4B6",
        "brand_ink": "#7FE3D9",
        "accent": "#2EC4B6",
        "mint": "#2EC4B6",
        "hover": "rgba(46,196,182,0.10)",
        "active_bg": "rgba(46,196,182,0.18)",
        "active_border": "rgba(46,196,182,0.50)",
        "green_bg": "rgba(46,158,107,0.18)",
        "green_ink": "#8BE3B7",
        "amber_bg": "rgba(242,165,65,0.16)",
        "amber_ink": "#FFD49A",
        "amber": "#F2A541",
        "coral_bg": "rgba(228,87,46,0.20)",
        "coral_ink": "#FFB7A3",
        "coral": "#E4572E",
        "grid": "rgba(255,255,255,0.09)",
        "shadow": "0 12px 32px rgba(0,0,0,0.35)",
        "shadow_hover": "0 18px 44px rgba(0,0,0,0.45)",
        "hero_text": "#F4F8FA",
        "hero_bg": "linear-gradient(135deg,#071722 0%,#0B2C38 55%,#0A5D66 100%)",
        "chart_bg": "#112F3C",
    },
}

RISK_TOKENS = {
    "low": {"bg": "green_bg", "ink": "green_ink", "icon": "✓", "word": "Low risk"},
    "medium": {"bg": "amber_bg", "ink": "amber_ink", "icon": "!", "word": "Medium risk"},
    "high": {"bg": "coral_bg", "ink": "coral_ink", "icon": "▲", "word": "High risk"},
    "pass": {"bg": "green_bg", "ink": "green_ink", "icon": "✓", "word": "Pass"},
    "fail": {"bg": "coral_bg", "ink": "coral_ink", "icon": "✕", "word": "Fail"},
    "info": {"bg": "active_bg", "ink": "brand_ink", "icon": "•", "word": "Info"},
    "warn": {"bg": "amber_bg", "ink": "amber_ink", "icon": "!", "word": "Note"},
}


def colors(theme: str) -> dict[str, str]:
    return THEMES.get(theme, THEMES["light"])


# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------
_CSS_TEMPLATE = """
@import url('/app/static/fonts/fonts.css');

:root {
  --dl-radius: 14px;
  --dl-radius-pill: 999px;
  --dl-s1: 4px; --dl-s2: 8px; --dl-s3: 12px; --dl-s4: 16px; --dl-s5: 24px;
  --dl-s6: 32px; --dl-s7: 48px;
  --dl-scale: @@SCALE@@;

  --dl-bg: @@BG@@;
  --dl-bg-alt: @@BG_ALT@@;
  --dl-card: @@CARD@@;
  --dl-card-alt: @@CARD_ALT@@;
  --dl-input: @@INPUT@@;
  --dl-text: @@TEXT@@;
  --dl-muted: @@MUTED@@;
  --dl-border: @@BORDER@@;
  --dl-border-strong: @@BORDER_STRONG@@;
  --dl-brand: @@BRAND@@;
  --dl-brand-ink: @@BRAND_INK@@;
  --dl-accent: @@ACCENT@@;
  --dl-hover: @@HOVER@@;
  --dl-active-bg: @@ACTIVE_BG@@;
  --dl-active-border: @@ACTIVE_BORDER@@;
  --dl-green-bg: @@GREEN_BG@@; --dl-green-ink: @@GREEN_INK@@;
  --dl-amber-bg: @@AMBER_BG@@; --dl-amber-ink: @@AMBER_INK@@;
  --dl-coral-bg: @@CORAL_BG@@; --dl-coral-ink: @@CORAL_INK@@;
  --dl-grid: @@GRID@@;
  --dl-shadow: @@SHADOW@@;
  --dl-shadow-hover: @@SHADOW_HOVER@@;
  --dl-sidebar: @@SIDEBAR@@;
  --dl-chart-bg: @@CHART_BG@@;
  --dl-hero-bg: @@HERO_BG@@;

  --dl-font-body: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
  --dl-font-head: 'Sora', 'Inter', system-ui, sans-serif;
  --dl-fs-body: calc(15.5px * var(--dl-scale));
  --dl-fs-small: calc(13.2px * var(--dl-scale));
  --dl-fs-h1: calc(30px * var(--dl-scale));
  --dl-fs-h2: calc(21px * var(--dl-scale));
  --dl-fs-h3: calc(16.5px * var(--dl-scale));
}

/* ---------- app shell ---------- */
html, body { background: var(--dl-bg) !important; }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  background: var(--dl-bg) !important;
  color: var(--dl-text);
  font-family: var(--dl-font-body);
  font-size: var(--dl-fs-body);
}
[data-testid="stMainBlockContainer"], .block-container {
  padding: 0.9rem 1rem 3.2rem !important;
  max-width: 1280px;
}
@media (min-width: 900px) {
  [data-testid="stMainBlockContainer"], .block-container {
    padding: 1.6rem 2.2rem 4rem !important;
  }
}

/* Hide Streamlit's own chrome so the product's identity shows instead. */
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"], [data-testid="stHeaderActionElements"],
[data-testid="stMainMenu"] { display: none !important; }
/* Keep the toolbar itself: it holds the sidebar open/close button on phones. */
[data-testid="stToolbar"] { background: transparent !important; padding: 0 !important; }
[data-testid="stToolbar"] button:not([data-testid="stExpandSidebarButton"]) { display: none !important; }
header[data-testid="stHeader"] {
  background: transparent !important;
  height: 0 !important;
  min-height: 0 !important;
  overflow: visible !important;
}
/* Keep the sidebar open/close control reachable on phones. */
/* The app header is zero-height by design, so the menu button needs its own box. */
[data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] {
  position: fixed !important;
  top: 8px !important;
  left: 10px !important;
  z-index: 1000000 !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  width: 44px !important;
  height: 44px !important;
  min-width: 44px !important;
  min-height: 44px !important;
  background: var(--dl-card) !important;
  border: 1px solid var(--dl-border) !important;
  border-radius: 12px !important;
  box-shadow: var(--dl-shadow) !important;
  padding: 0 !important;
}
[data-testid="stSidebarCollapsedControl"]:hover, [data-testid="stExpandSidebarButton"]:hover {
  border-color: var(--dl-brand) !important;
}
[data-testid="stSidebarCollapsedControl"] svg, [data-testid="stExpandSidebarButton"] svg {
  width: 20px !important; height: 20px !important;
  fill: var(--dl-brand-ink) !important; color: var(--dl-brand-ink) !important;
}

/* ---------- typography ---------- */
h1, h2, h3, h4, h5 { font-family: var(--dl-font-head) !important; color: var(--dl-text) !important; letter-spacing: -0.01em; }
h1 { font-size: var(--dl-fs-h1) !important; line-height: 1.18 !important; font-weight: 600 !important; }
h2 { font-size: var(--dl-fs-h2) !important; font-weight: 600 !important; margin-top: var(--dl-s5) !important; }
h3 { font-size: var(--dl-fs-h3) !important; font-weight: 600 !important; }
p, li, .stMarkdown p, .stMarkdown li {
  color: var(--dl-text);
  font-size: var(--dl-fs-body);
  line-height: 1.62;
}
/* Streamlit ships "Source Sans"; make every readable element use Inter instead. */
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea,
.stApp button, .stApp select, .stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stCaptionContainer"] {
  font-family: var(--dl-font-body) !important;
}
.stApp .dl-mono, .stApp code, .stApp pre, .stApp .dl-check-value {
  font-family: ui-monospace, 'SFMono-Regular', Menlo, monospace !important;
}
/* Icon fonts (Streamlit uses Material Symbols ligatures); keep them as icons. */
.stApp [data-testid="stIconMaterial"], .stApp .material-icons, .stApp [class*="material-symbols"],
.stApp [class*="material-icons"], .stApp [data-testid="stExpanderToggleIcon"] {
  font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
  font-feature-settings: 'liga' !important;
  -webkit-font-feature-settings: 'liga' !important;
  letter-spacing: normal !important;
}
.stMarkdown strong { color: var(--dl-text); font-weight: 600; }
a { color: var(--dl-brand-ink); text-underline-offset: 2px; }
hr { border-color: var(--dl-border) !important; }
code, pre { font-family: 'JetBrains Mono', ui-monospace, monospace !important; }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] {
  background: var(--dl-sidebar) !important;
  border-right: 1px solid var(--dl-border);
}
[data-testid="stSidebarContent"] { padding-top: 0.5rem; }
[data-testid="stSidebarHeader"] { padding: 0.35rem 0.6rem 0 !important; min-height: 0 !important; height: auto !important; }
[data-testid="stSidebarUserContent"] { padding-top: 0.25rem !important; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { font-size: var(--dl-fs-small); color: var(--dl-muted); }
[data-testid="stSidebarCollapseButton"] svg { fill: var(--dl-muted) !important; }

.dl-brand { display:flex; align-items:center; gap:10px; margin: 2px 0 6px; }
.dl-brand-text { display:flex; flex-direction:column; line-height:1.15; }
.dl-brand-name { font-family: var(--dl-font-head); font-weight:700; font-size:17px; color: var(--dl-text); letter-spacing:-0.02em; }
.dl-brand-name span { color: var(--dl-brand); }
.dl-brand-tag { font-size:10.5px; letter-spacing:0.09em; text-transform:uppercase; color: var(--dl-muted); font-weight:500; }
.dl-side-label {
  font-family: var(--dl-font-head); font-size:10.5px; letter-spacing:0.12em;
  text-transform:uppercase; color: var(--dl-muted); margin: var(--dl-s4) 0 2px; font-weight:600;
}

/* nav pills: Streamlit 1.68 renders label[data-testid="stRadioOption"] inside a group */
[data-testid="stSidebar"] [data-testid="stRadioGroup"] { gap: 2px; }
[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div { width: 100%; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] {
  width: 100%; min-height: 44px; padding: 8px 10px; margin: 0;
  border-radius: 11px; border: 1px solid transparent;
  transition: background .18s ease, border-color .18s ease;
  align-items: center; cursor: pointer;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover { background: var(--dl-hover); }
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {
  background: var(--dl-active-bg);
  border-color: var(--dl-active-border);
}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:focus-visible) {
  outline: 2px solid var(--dl-accent); outline-offset: 2px;
}
/* hide the little circle but keep the real input focusable */
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {
  display: none;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p {
  font-size: calc(14.2px * var(--dl-scale)) !important;
  font-weight: 500 !important;
  color: var(--dl-text) !important;
  line-height: 1.25; white-space: normal;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p {
  color: var(--dl-brand-ink) !important; font-weight: 600 !important;
}

/* sidebar footer bits */
.dl-side-note { font-size: 11.5px; color: var(--dl-muted); line-height: 1.5; }
.dl-side-chip {
  display:inline-flex; align-items:center; gap:6px; padding: 4px 9px; margin-top:6px;
  border-radius: var(--dl-radius-pill); border:1px solid var(--dl-border);
  font-size: 11px; color: var(--dl-muted); background: var(--dl-card-alt);
}

/* ---------- widgets ---------- */
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label, .stRadio label p {
  font-size: var(--dl-fs-small) !important; font-weight: 500 !important; color: var(--dl-muted) !important;
}
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea, [data-testid="stDateInput"] input {
  background: var(--dl-input) !important;
  color: var(--dl-text) !important;
  border-radius: 11px !important;
  font-size: var(--dl-fs-body) !important;
  min-height: 44px;
  font-family: var(--dl-font-body) !important;
}
[data-testid="stTextInput"] > div > div, [data-testid="stNumberInput"] > div > div,
[data-testid="stTextArea"] > div > div {
  border-color: var(--dl-border-strong) !important;
  border-radius: 11px !important;
  background: var(--dl-input) !important;
}
[data-testid="stTextInput"] input::placeholder, [data-testid="stTextArea"] textarea::placeholder {
  color: var(--dl-muted) !important; opacity: 0.85;
}
[data-testid="stTextInput"] > div > div:focus-within,
[data-testid="stNumberInput"] > div > div:focus-within,
[data-testid="stTextArea"] > div > div:focus-within {
  border-color: var(--dl-brand) !important;
  box-shadow: 0 0 0 3px var(--dl-hover) !important;
}
[data-testid="stNumberInput"] button { background: transparent !important; border: none !important; }
[data-testid="stNumberInput"] button svg { fill: var(--dl-muted) !important; }

/* selectbox — Streamlit 1.68 renders these with react-aria, so the visible box
   is div[role="group"] inside .react-aria-ComboBox (the BaseWeb rules below
   are kept for older versions). */
[data-testid="stSelectbox"] div[role="group"],
[data-testid="stMultiSelect"] div[role="group"] {
  background: var(--dl-input) !important;
  border: 1px solid var(--dl-border-strong) !important;
  border-radius: 11px !important;
  min-height: 44px !important;
  color: var(--dl-text) !important;
  box-shadow: none !important;
}
[data-testid="stSelectbox"] div[role="group"]:focus-within,
[data-testid="stMultiSelect"] div[role="group"]:focus-within {
  border-color: var(--dl-brand) !important;
  box-shadow: 0 0 0 3px var(--dl-hover) !important;
}
[data-testid="stSelectbox"] div[role="group"] input,
[data-testid="stMultiSelect"] div[role="group"] input,
[data-testid="stSelectbox"] div[role="group"] button,
[data-testid="stMultiSelect"] div[role="group"] button {
  background: transparent !important;
  color: var(--dl-text) !important;
}
[data-testid="stSelectbox"] div[role="group"] svg,
[data-testid="stMultiSelect"] div[role="group"] svg {
  fill: var(--dl-muted) !important;
  color: var(--dl-muted) !important;
}
[role="listbox"] {
  background: var(--dl-card) !important;
  border: 1px solid var(--dl-border) !important;
  border-radius: 11px !important;
  color: var(--dl-text) !important;
  padding: 4px !important;
}
[role="listbox"] [role="option"] {
  background: transparent !important;
  color: var(--dl-text) !important;
  border-radius: 8px !important;
  min-height: 40px !important;
}
[role="listbox"] [role="option"][aria-selected="true"],
[role="listbox"] [role="option"][data-selected="true"] {
  background: var(--dl-active-bg) !important;
  color: var(--dl-brand-ink) !important;
}
[role="listbox"] [role="option"]:hover,
[role="listbox"] [role="option"][data-focused="true"] {
  background: var(--dl-hover) !important;
}

/* selectbox */
[data-testid="stSelectbox"] [data-baseweb="select"] > div {
  background: var(--dl-input) !important;
  border-color: var(--dl-border-strong) !important;
  border-radius: 11px !important;
  min-height: 44px;
  color: var(--dl-text) !important;
}
[data-testid="stSelectbox"] [data-baseweb="select"] div[role="button"] { color: var(--dl-text) !important; }
[data-testid="stSelectbox"] svg { fill: var(--dl-muted) !important; color: var(--dl-muted) !important; }
[data-testid="stSelectbox"] input { color: var(--dl-text) !important; }
[data-baseweb="popover"] [role="listbox"], [data-baseweb="menu"] {
  background: var(--dl-card) !important;
  color: var(--dl-text) !important;
  border: 1px solid var(--dl-border) !important;
  border-radius: 11px !important;
}
[data-baseweb="popover"] li[role="option"], [data-baseweb="menu"] li {
  color: var(--dl-text) !important; background: transparent !important;
}
[data-baseweb="popover"] li[role="option"]:hover, [data-baseweb="menu"] li:hover {
  background: var(--dl-hover) !important;
}

/* buttons */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  border-radius: 11px !important;
  min-height: 44px !important;
  padding: 0 18px !important;
  font-family: var(--dl-font-head) !important;
  font-weight: 600 !important;
  font-size: calc(14px * var(--dl-scale)) !important;
  border: 1px solid var(--dl-border-strong) !important;
  color: var(--dl-text) !important;
  background: var(--dl-card) !important;
  transition: transform .16s ease, box-shadow .16s ease, background .16s ease, border-color .16s ease;
  white-space: nowrap;
}
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
  transform: translateY(-1px);
  box-shadow: var(--dl-shadow);
  border-color: var(--dl-brand) !important;
  background: var(--dl-card-alt) !important;
}
.stButton > button:active, .stDownloadButton > button:active, [data-testid="stFormSubmitButton"] > button:active {
  transform: translateY(0) scale(0.995);
  box-shadow: none;
}
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {
  background: var(--dl-brand) !important;
  border-color: var(--dl-brand) !important;
  color: #FFFFFF !important;
}
.stButton > button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
.stDownloadButton > button[kind="primary"]:hover {
  background: var(--dl-brand-ink) !important;
}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible,
[data-testid="stFormSubmitButton"] > button:focus-visible {
  outline: 3px solid var(--dl-accent) !important; outline-offset: 2px !important;
}
.stButton > button:disabled { opacity: 0.55 !important; }

/* horizontal radio: input-method pills, split selector */
[data-testid="stMain"] [data-testid="stRadioGroup"] { gap: 6px; flex-wrap: wrap; }
[data-testid="stMain"] [data-testid="stRadioOption"] {
  border: 1px solid var(--dl-border) !important;
  border-radius: var(--dl-radius-pill) !important;
  padding: 7px 14px !important;
  min-height: 40px;
  background: var(--dl-card);
  transition: background .16s ease, border-color .16s ease;
  cursor: pointer;
}
[data-testid="stMain"] [data-testid="stRadioOption"]:hover { background: var(--dl-hover); }
[data-testid="stMain"] [data-testid="stRadioOption"][data-selected="true"] {
  background: var(--dl-active-bg); border-color: var(--dl-active-border) !important;
}
[data-testid="stMain"] [data-testid="stRadioOption"] > div > div:first-child { display: none; }
[data-testid="stMain"] [data-testid="stRadioOption"] p {
  color: var(--dl-text) !important; font-weight: 500 !important; font-size: var(--dl-fs-small) !important;
}
[data-testid="stMain"] [data-testid="stRadioOption"][data-selected="true"] p { color: var(--dl-brand-ink) !important; }

/* toggle / checkbox */
label[data-baseweb="checkbox"] span, [data-testid="stCheckbox"] p {
  color: var(--dl-text) !important; font-size: var(--dl-fs-small) !important;
}
[role="switch"] { background: var(--dl-border-strong) !important; }
[role="switch"][aria-checked="true"] { background: var(--dl-brand) !important; }

/* tabs */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
  gap: 4px; border-bottom: 1px solid var(--dl-border); padding-bottom: 0; flex-wrap: wrap;
}
[data-testid="stTabs"] button[data-baseweb="tab"] {
  background: transparent !important;
  border-radius: 10px 10px 0 0 !important;
  padding: 9px 14px !important;
  min-height: 42px;
  color: var(--dl-muted) !important;
  font-family: var(--dl-font-head) !important;
  font-size: calc(13.6px * var(--dl-scale)) !important;
  font-weight: 600 !important;
}
[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] { color: var(--dl-brand-ink) !important; }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: var(--dl-accent) !important; height: 2px !important; }
[data-testid="stTabs"] [data-baseweb="tab-border"] { background: var(--dl-border) !important; }

/* expander, alerts, progress, misc */
[data-testid="stExpander"] {
  border: 1px solid var(--dl-border) !important;
  border-radius: var(--dl-radius) !important;
  background: var(--dl-card) !important;
  box-shadow: none !important;
  overflow: hidden;
}
[data-testid="stExpander"] summary { color: var(--dl-text) !important; font-weight: 500 !important; }
[data-testid="stExpander"] summary:hover { color: var(--dl-brand-ink) !important; }
[data-testid="stExpander"] svg { fill: var(--dl-muted) !important; }
[data-testid="stAlert"] {
  border-radius: 11px !important; border: 1px solid var(--dl-border) !important;
  background: var(--dl-card-alt) !important; color: var(--dl-text) !important;
}
[data-testid="stAlert"] p { font-size: var(--dl-fs-small) !important; color: var(--dl-text) !important; }
[data-testid="stProgress"] > div > div > div { background: var(--dl-brand) !important; }
[data-testid="stProgress"] > div > div { background: var(--dl-hover) !important; }
[data-testid="stImage"] img { border-radius: 12px; }
[data-testid="stCaptionContainer"], .stCaption, [data-testid="stCaptionContainer"] p {
  color: var(--dl-muted) !important;
}

/* file uploader */
[data-testid="stFileUploader"] section {
  background: var(--dl-card) !important;
  border: 1px dashed var(--dl-border-strong) !important;
  border-radius: var(--dl-radius) !important;
  padding: 18px !important;
}
[data-testid="stFileUploader"] section:hover { border-color: var(--dl-brand) !important; }
[data-testid="stFileUploader"] p, [data-testid="stFileUploader"] span { color: var(--dl-muted) !important; }
[data-testid="stFileUploader"] small { color: var(--dl-muted) !important; }
[data-testid="stFileUploader"] button {
  border-radius: 10px !important; background: var(--dl-card-alt) !important;
  border: 1px solid var(--dl-border-strong) !important; color: var(--dl-text) !important;
}

/* dataframe fallback styling (kept light for readability by Streamlit) */
[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; border: 1px solid var(--dl-border) !important; }

/* ---------- product components ---------- */
.dl-header {
  display: flex; align-items: center; justify-content: space-between; gap: 14px;
  padding: 10px 4px 16px; margin-bottom: var(--dl-s2);
  flex-wrap: wrap;
}
.dl-header-left { display: flex; align-items: center; gap: 12px; min-width: 0; }
.dl-header-title { display: flex; flex-direction: column; line-height: 1.2; min-width: 0; }
.dl-header-title strong {
  font-family: var(--dl-font-head); font-size: calc(17px * var(--dl-scale));
  font-weight: 700; letter-spacing: -0.02em; color: var(--dl-text);
}
.dl-header-title span { font-size: 11.5px; color: var(--dl-muted); letter-spacing: 0.01em; }
.dl-header-chips { display: flex; gap: 6px; flex-wrap: wrap; }
.dl-chip {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 5px 10px; border-radius: var(--dl-radius-pill);
  background: var(--dl-card); border: 1px solid var(--dl-border);
  font-size: 11.5px; color: var(--dl-muted); white-space: nowrap;
}
.dl-chip b { color: var(--dl-text); font-weight: 600; }
.dl-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--dl-accent); display:inline-block; }
.dl-dot.live { box-shadow: 0 0 0 3px var(--dl-hover); }

.dl-section { margin: var(--dl-s5) 0 var(--dl-s3); }
.dl-eyebrow {
  font-family: var(--dl-font-head); font-size: 10.5px; letter-spacing: 0.14em;
  text-transform: uppercase; color: var(--dl-brand); font-weight: 600;
}
.dl-h2 { font-family: var(--dl-font-head); font-size: var(--dl-fs-h2); font-weight: 600; color: var(--dl-text); margin: 2px 0 4px; letter-spacing: -0.01em; }
.dl-sub { color: var(--dl-muted); font-size: var(--dl-fs-small); max-width: 72ch; margin: 0; }

.dl-card {
  background: var(--dl-card);
  border: 1px solid var(--dl-border);
  border-radius: var(--dl-radius);
  padding: var(--dl-s4);
  box-shadow: var(--dl-shadow);
  transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
  margin-bottom: var(--dl-s3);
  overflow-wrap: anywhere;
}
.dl-card.lift:hover { transform: translateY(-2px); box-shadow: var(--dl-shadow-hover); border-color: var(--dl-border-strong); }
.dl-card.flat { box-shadow: none; }
.dl-card.tint { background: var(--dl-card-alt); }
.dl-card-head { display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom: var(--dl-s3); flex-wrap: wrap; }
.dl-card-title { font-family: var(--dl-font-head); font-size: calc(15px * var(--dl-scale)); font-weight: 600; color: var(--dl-text); }
.dl-card-note { font-size: 11.5px; color: var(--dl-muted); }

.dl-kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(168px, 1fr)); gap: var(--dl-s3); margin-bottom: var(--dl-s3); }
.dl-kpi {
  background: var(--dl-card); border: 1px solid var(--dl-border);
  border-radius: var(--dl-radius); padding: var(--dl-s4);
  box-shadow: var(--dl-shadow); transition: transform .18s ease, box-shadow .18s ease;
}
.dl-kpi:hover { transform: translateY(-2px); box-shadow: var(--dl-shadow-hover); }
.dl-kpi-label { display:block; font-size: 11.5px; letter-spacing: 0.04em; text-transform: uppercase; color: var(--dl-muted); font-weight: 600; }
.dl-kpi-value { display:block; font-family: var(--dl-font-head); font-size: calc(28px * var(--dl-scale)); font-weight: 700; color: var(--dl-text); margin: 6px 0 2px; letter-spacing: -0.02em; line-height: 1.1; }
.dl-kpi-sub { display:block; font-size: 12px; color: var(--dl-muted); line-height: 1.45; }

.dl-badge {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 10px; border-radius: var(--dl-radius-pill);
  font-size: 12px; font-weight: 600; letter-spacing: 0.01em;
  white-space: nowrap; border: 1px solid transparent;
}
.dl-badge-icon { font-weight: 700; font-size: 11px; line-height: 1; display:inline-block; }
.dl-badge.low, .dl-badge.pass { background: var(--dl-green-bg); color: var(--dl-green-ink); border-color: var(--dl-green-ink); }
.dl-badge.medium, .dl-badge.warn { background: var(--dl-amber-bg); color: var(--dl-amber-ink); border-color: var(--dl-amber-ink); }
.dl-badge.high, .dl-badge.fail { background: var(--dl-coral-bg); color: var(--dl-coral-ink); border-color: var(--dl-coral-ink); }
.dl-badge.info { background: var(--dl-active-bg); color: var(--dl-brand-ink); border-color: var(--dl-active-border); }

.dl-table-wrap { width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; border-radius: 12px; }
table.dl-table { width: 100%; border-collapse: collapse; font-size: var(--dl-fs-small); min-width: 420px; }
table.dl-table th {
  text-align: left; font-family: var(--dl-font-head); font-size: 11px; font-weight: 600;
  letter-spacing: 0.06em; text-transform: uppercase; color: var(--dl-muted);
  padding: 9px 12px; border-bottom: 1px solid var(--dl-border); background: transparent; white-space: nowrap;
}
table.dl-table td {
  padding: 10px 12px; border-bottom: 1px solid var(--dl-border); color: var(--dl-text);
  vertical-align: top; line-height: 1.45;
}
table.dl-table tr:last-child td { border-bottom: none; }
table.dl-table tbody tr:hover td { background: var(--dl-hover); }
table.dl-table td.num, table.dl-table th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
table.dl-table td.mono, table.dl-table th.mono { font-family: ui-monospace, monospace; font-size: 12px; }
table.dl-table.dl-compact td { padding: 7px 10px; }
/* Assay codes such as NR-ER-LBD must not break in the middle of a word. */
table.dl-table.dl-compact td:first-child, table.dl-table.dl-compact th:first-child {
  white-space: nowrap;
}

/* animated probability bars */
.dl-bars { display: flex; flex-direction: column; gap: 10px; }
.dl-bar-row { display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(0, 2.4fr) 92px; gap: 12px; align-items: center; }
.dl-bar-name { min-width: 0; }
.dl-bar-code { font-family: var(--dl-font-head); font-size: 12.5px; font-weight: 600; color: var(--dl-text); display:block; }
.dl-bar-desc { font-size: 11px; color: var(--dl-muted); display:block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dl-bar-track { height: 12px; background: var(--dl-card-alt); border-radius: var(--dl-radius-pill); overflow: hidden; border: 1px solid var(--dl-border); }
.dl-bar-fill {
  height: 100%; width: var(--w); border-radius: var(--dl-radius-pill);
  animation: dlBarGrow .85s cubic-bezier(.22,.7,.3,1) both;
  animation-delay: var(--d, 0ms);
}
.dl-bar-fill.unreliable { background: var(--dl-muted); opacity: 0.35; }
.dl-badge.unreliable { background: var(--dl-card-alt); color: var(--dl-muted); border-color: var(--dl-border-strong); }
.dl-bar-fill.low { background: var(--dl-green-ink); }
.dl-bar-fill.medium { background: var(--dl-amber); }
.dl-bar-fill.high { background: var(--dl-coral); }
.dl-bar-value { display:flex; align-items:center; justify-content:flex-end; gap:8px; font-variant-numeric: tabular-nums; }
.dl-bar-pct { font-family: var(--dl-font-head); font-size: 12.5px; font-weight: 600; color: var(--dl-text); min-width: 46px; text-align: right; }

/* small pieces */
.dl-row { display:flex; gap: var(--dl-s3); flex-wrap: wrap; }
.dl-split { display:grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--dl-s3); }
.dl-muted { color: var(--dl-muted); font-size: var(--dl-fs-small); }
.dl-mono { font-family: ui-monospace, monospace; font-size: 12px; word-break: break-all; color: var(--dl-text); }
.dl-divider { height: 1px; background: var(--dl-border); margin: var(--dl-s4) 0; }
.dl-note {
  border-left: 3px solid var(--dl-accent); background: var(--dl-card-alt);
  padding: 10px 14px; border-radius: 0 10px 10px 0; color: var(--dl-muted);
  font-size: var(--dl-fs-small); line-height: 1.55;
}
.dl-note.warn { border-left-color: var(--dl-amber); }
.dl-note.danger { border-left-color: var(--dl-coral); }
.dl-note b { color: var(--dl-text); }

.dl-tip { position: relative; display: inline-flex; align-items: center; gap: 5px; }
.dl-tip-icon {
  display:inline-flex; align-items:center; justify-content:center;
  width: 15px; height: 15px; border-radius: 50%; font-size: 10px; font-weight: 700;
  background: var(--dl-active-bg); color: var(--dl-brand-ink); border: 1px solid var(--dl-active-border);
  cursor: help; user-select: none;
}
.dl-tip[data-tip]:hover::after, .dl-tip[data-tip]:focus-visible::after {
  content: attr(data-tip); position: absolute; z-index: 60; left: 0; top: 130%;
  width: min(260px, 70vw); padding: 9px 11px; border-radius: 10px;
  background: var(--dl-text); color: var(--dl-bg); font-size: 11.5px; line-height: 1.45;
  box-shadow: var(--dl-shadow-hover); white-space: normal;
}
.dl-tip:focus { outline: none; }

.dl-flow { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; }
.dl-step {
  position: relative; background: var(--dl-card); border: 1px solid var(--dl-border);
  border-radius: var(--dl-radius); padding: 14px; box-shadow: var(--dl-shadow);
  transition: transform .18s ease, border-color .18s ease;
}
.dl-step:hover { transform: translateY(-2px); border-color: var(--dl-active-border); }
.dl-step-num {
  font-family: var(--dl-font-head); font-size: 10.5px; font-weight: 700; letter-spacing: .1em;
  color: var(--dl-brand); text-transform: uppercase;
}
.dl-step-title { font-family: var(--dl-font-head); font-size: 14px; font-weight: 600; margin: 4px 0 3px; color: var(--dl-text); }
.dl-step-body { font-size: 12px; color: var(--dl-muted); line-height: 1.5; }

.dl-empty {
  text-align: center; padding: var(--dl-s6) var(--dl-s4);
  border: 1px dashed var(--dl-border-strong); border-radius: var(--dl-radius);
  background: var(--dl-card); color: var(--dl-muted);
}
.dl-empty-icon { font-size: 26px; display:block; margin-bottom: 8px; }
.dl-empty-title { font-family: var(--dl-font-head); font-size: 16px; font-weight: 600; color: var(--dl-text); margin-bottom: 4px; }

.dl-spinner { display:flex; align-items:center; gap: 12px; padding: 14px 16px; border-radius: var(--dl-radius); background: var(--dl-card-alt); border:1px solid var(--dl-border); }
.dl-spinner p { margin: 0; font-size: var(--dl-fs-small); color: var(--dl-muted); }
.dl-spinner-atom { position: relative; width: 26px; height: 26px; display:inline-block; }
.dl-spinner-atom span {
  position:absolute; inset:0; border: 2px solid var(--dl-brand); border-radius: 50%;
  animation: dlPulse 1.15s ease-in-out infinite;
}
.dl-spinner-atom span:nth-child(2) { animation-delay: .38s; border-color: var(--dl-accent); }
.dl-spinner-atom span:nth-child(3) { animation-delay: .76s; border-color: var(--dl-amber); }

.dl-footer {
  margin-top: var(--dl-s6); padding-top: var(--dl-s4);
  border-top: 1px solid var(--dl-border);
  display:flex; justify-content: space-between; gap: var(--dl-s3); flex-wrap: wrap;
  color: var(--dl-muted); font-size: 11.5px; line-height: 1.55;
}
.dl-footer b { color: var(--dl-text); font-weight: 600; }
.dl-footer .dl-fright { text-align: right; }

.dl-metric-strip { display:grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
.dl-metric { background: var(--dl-card-alt); border: 1px solid var(--dl-border); border-radius: 11px; padding: 10px 12px; }
.dl-metric span { display:block; font-size: 10.5px; letter-spacing: .05em; text-transform: uppercase; color: var(--dl-muted); font-weight: 600; }
.dl-metric b { font-family: var(--dl-font-head); font-size: 17px; color: var(--dl-text); font-variant-numeric: tabular-nums; }

.dl-check-list { display:flex; flex-direction:column; gap: 8px; }
.dl-check {
  display:grid; grid-template-columns: 1fr auto auto; gap: 10px; align-items: center;
  padding: 9px 12px; border-radius: 11px; background: var(--dl-card-alt);
  border: 1px solid var(--dl-border); font-size: var(--dl-fs-small);
}
.dl-check-name { color: var(--dl-text); font-weight: 500; }
.dl-check-value { color: var(--dl-muted); font-variant-numeric: tabular-nums; }
.dl-check-limit { color: var(--dl-muted); font-size: 11px; }

/* forms and bordered containers render as cards */
[data-testid="stForm"] {
  background: var(--dl-card); border: 1px solid var(--dl-border) !important;
  border-radius: var(--dl-radius) !important; padding: var(--dl-s4) !important;
  box-shadow: var(--dl-shadow);
}
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--dl-card);
  border: 1px solid var(--dl-border) !important;
  border-radius: var(--dl-radius) !important;
  box-shadow: var(--dl-shadow);
  padding: var(--dl-s3) var(--dl-s4) var(--dl-s4) !important;
}
[data-testid="stPlotlyChart"] { background: transparent !important; }

/* form submit buttons use their own kind names */
button[kind="primaryFormSubmit"] {
  background: var(--dl-brand) !important; border-color: var(--dl-brand) !important; color: #FFFFFF !important;
}
button[kind="primaryFormSubmit"]:hover { background: var(--dl-brand-ink) !important; }
button[kind="secondaryFormSubmit"] {
  background: var(--dl-card) !important; border: 1px solid var(--dl-border-strong) !important; color: var(--dl-text) !important;
}

/* multiselect */
[data-testid="stMultiSelect"] [data-baseweb="select"] > div {
  background: var(--dl-input) !important; border-color: var(--dl-border-strong) !important;
  border-radius: 11px !important; color: var(--dl-text) !important; min-height: 44px;
}
[data-testid="stMultiSelect"] input { color: var(--dl-text) !important; }
[data-testid="stMultiSelect"] [data-baseweb="tag"] {
  background: var(--dl-active-bg) !important; color: var(--dl-brand-ink) !important;
  border-radius: var(--dl-radius-pill) !important;
}
[data-testid="stMultiSelect"] [data-baseweb="tag"] span { color: var(--dl-brand-ink) !important; }
[data-testid="stMultiSelect"] svg { fill: var(--dl-muted) !important; }
/* Streamlit's help icon is stroke-only, so a blanket fill would fill the circle
   and hide the question mark. */
[data-testid="stTooltipIcon"] svg,
[data-testid="stTooltipHoverTarget"] svg {
  fill: none !important;
  stroke: var(--dl-muted) !important;
  stroke-width: 1.9 !important;
  width: 15px !important;
  height: 15px !important;
}
[data-testid="stTooltipIcon"] { background: transparent !important; }
[data-testid="stTooltipIcon"] svg:hover, [data-testid="stTooltipIcon"]:hover svg { stroke: var(--dl-brand) !important; }

/* Text inputs use the body font, never a browser serif fallback. */
input, textarea, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
  font-family: var(--dl-font-body) !important;
}

/* 44 px touch targets for the menu toggle and the display switches. */
[data-testid="stSidebarCollapseButton"] {
  width: 44px !important;
  height: 44px !important;
  min-width: 44px !important;
  min-height: 44px !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
}
[data-testid="stSidebarCollapseButton"] button {
  width: 44px !important;
  height: 44px !important;
  padding: 0 !important;
}
[data-testid="stCheckbox"], [data-testid="stCheckbox"] label {
  min-height: 44px !important;
  align-items: center !important;
}

/* toggles */
[data-testid="stToggle"] p, [data-testid="stCheckbox"] p {
  color: var(--dl-text) !important; font-size: var(--dl-fs-small) !important;
}
[data-testid="stToggle"] [role="switch"], [data-testid="stCheckbox"] [role="switch"] {
  background: var(--dl-border-strong) !important;
}
[data-testid="stToggle"] [role="switch"][aria-checked="true"],
[data-testid="stCheckbox"] [role="switch"][aria-checked="true"] {
  background: var(--dl-brand) !important;
}

/* ---------- motion ---------- */
@keyframes dlFadeUp { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
@keyframes dlPop { 0% { opacity: 0; transform: scale(.86); } 70% { transform: scale(1.04); } 100% { opacity: 1; transform: scale(1); } }
@keyframes dlBarGrow { from { width: 0; } to { width: var(--w); } }
@keyframes dlPulse { 0% { transform: scale(.55); opacity: .95; } 70% { transform: scale(1.35); opacity: 0; } 100% { opacity: 0; } }
@keyframes dlFloat { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-4px); } }

.dl-anim-page { animation: dlFadeUp .38s cubic-bezier(.2,.7,.3,1) both; }
.dl-anim-page > * { animation: dlFadeUp .4s cubic-bezier(.2,.7,.3,1) both; }
.dl-pop { animation: dlPop .36s cubic-bezier(.2,.9,.3,1.15) both; animation-delay: var(--d, 0ms); }

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: .001ms !important;
    animation-delay: 0ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: .001ms !important;
    scroll-behavior: auto !important;
  }
  .dl-bar-fill { width: var(--w) !important; }
}

/* Charts are drawn immediately. A scale/opacity animation here made the
   previous page's chart linger faintly under the new one during a rerun. */

/* ---------- responsive ---------- */
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"], .block-container { padding: 3.2rem 0.85rem 2.6rem !important; }
  .dl-header { padding-left: 42px; }
  .dl-header-chips { display: none; }
  .dl-bar-row { grid-template-columns: 1fr; gap: 6px; }
  .dl-bar-value { justify-content: flex-start; }
  .dl-kpi-grid { grid-template-columns: 1fr 1fr; }
  .dl-kpi-value { font-size: calc(22px * var(--dl-scale)); }
  .dl-check { grid-template-columns: 1fr auto; }
  .dl-check-limit { grid-column: 1 / -1; }
  .dl-footer { flex-direction: column; }
  .dl-footer .dl-fright { text-align: left; }
  table.dl-table { font-size: 12px; min-width: 0; }
  .dl-h2 { font-size: calc(19px * var(--dl-scale)); }
  [data-testid="stTabs"] button[data-baseweb="tab"] { padding: 8px 10px !important; }
}
@media (max-width: 400px) {
  .dl-kpi-grid { grid-template-columns: 1fr; }
}

/* ---------- presentation mode ---------- */
.dl-present .dl-present-hide { display: none !important; }
@@PRESENT@@
"""


def build_css(theme: str, presentation: bool = False) -> str:
    """Return the full stylesheet for the chosen theme."""
    t = colors(theme)
    css = _CSS_TEMPLATE
    tokens = {
        "BG": t["bg"],
        "BG_ALT": t["bg_alt"],
        "CARD": t["card"],
        "CARD_ALT": t["card_alt"],
        "INPUT": t["input"],
        "TEXT": t["text"],
        "MUTED": t["muted"],
        "BORDER": t["border"],
        "BORDER_STRONG": t["border_strong"],
        "BRAND": t["brand"],
        "BRAND_INK": t["brand_ink"],
        "ACCENT": t["accent"],
        "HOVER": t["hover"],
        "ACTIVE_BG": t["active_bg"],
        "ACTIVE_BORDER": t["active_border"],
        "GREEN_BG": t["green_bg"],
        "GREEN_INK": t["green_ink"],
        "AMBER_BG": t["amber_bg"],
        "AMBER_INK": t["amber_ink"],
        "CORAL_BG": t["coral_bg"],
        "CORAL_INK": t["coral_ink"],
        "GRID": t["grid"],
        "SHADOW": t["shadow"],
        "SHADOW_HOVER": t["shadow_hover"],
        "SIDEBAR": t["sidebar"],
        "CHART_BG": t["chart_bg"],
        "HERO_BG": t["hero_bg"],
        "SCALE": "1.14" if presentation else "1",
    }
    for key, value in tokens.items():
        css = css.replace(f"@@{key}@@", value)

    if presentation:
        css = css.replace(
            "@@PRESENT@@",
            """
.stApp .dl-card, .stApp .dl-kpi { padding: calc(var(--dl-s4) * 1.15); }
.stApp .dl-kpi-value { font-size: calc(32px * var(--dl-scale)); }
.stApp .dl-sub, .stApp .dl-muted { font-size: calc(15px * var(--dl-scale)); }
.stApp div[data-testid="stHorizontalBlock"] { gap: 1.4rem; }
""",
        )
    else:
        css = css.replace("@@PRESENT@@", "")
    return css


# ---------------------------------------------------------------------------
# HTML helpers
# ---------------------------------------------------------------------------
def _clean(markup: str) -> str:
    """Collapse newlines so Streamlit's Markdown never turns HTML into a code block."""
    return re.sub(r"\s+", " ", markup).strip()


def html(st, markup: str) -> None:
    st.markdown(_clean(markup), unsafe_allow_html=True)


def logo_svg(size: int = 34, theme: str = "light") -> str:
    """The DrugLens mark: a lens with an atom inside.

    Colours come from CSS variables, so the same mark follows the light/dark theme
    without needing to be rebuilt when the theme changes.
    """
    return _clean(
        f"""<svg width="{size}" height="{size}" viewBox="0 0 40 40" fill="none"
        xmlns="http://www.w3.org/2000/svg" role="img" aria-label="DrugLens AI logo">
        <rect width="40" height="40" rx="11" fill="var(--dl-brand)"/>
        <circle cx="19" cy="19" r="8.4" stroke="#FFFFFF" stroke-width="1.8" opacity="0.95"/>
        <ellipse cx="19" cy="19" rx="8.4" ry="4" stroke="var(--dl-accent)" stroke-width="1.5" transform="rotate(-32 19 19)"/>
        <ellipse cx="19" cy="19" rx="8.4" ry="4" stroke="#FFFFFF" stroke-width="1.2" opacity="0.55" transform="rotate(52 19 19)"/>
        <circle cx="19" cy="19" r="2.1" fill="var(--dl-accent)"/>
        <path d="M28.5 28.5L34 34" stroke="#FFFFFF" stroke-width="2.4" stroke-linecap="round"/>
        </svg>"""
    )


def brand_block(theme: str = "light") -> str:
    return _clean(
        f"""<div class="dl-brand">
        {logo_svg(34)}
        <div class="dl-brand-text">
          <span class="dl-brand-name">DrugLens <span>AI</span></span>
          <span class="dl-brand-tag">AI drug discovery</span>
        </div>
        </div>"""
    )


def header(theme: str, chips: list[str]) -> str:
    """Product header with the logo, tagline and live status chips."""
    chip_html = "".join(
        f'<span class="dl-chip">{chip}</span>' for chip in chips
    )
    return _clean(
        f"""<div class="dl-header">
        <div class="dl-header-left">
          {logo_svg(38)}
          <div class="dl-header-title">
            <strong>DrugLens AI</strong>
            <span>AI-powered drug discovery platform</span>
          </div>
        </div>
        <div class="dl-header-chips">{chip_html}</div>
        </div>"""
    )


def inject(st, theme: str, presentation: bool = False) -> None:
    """Apply the stylesheet for the active theme (once per page render)."""
    st.markdown(f"<style>{build_css(theme, presentation)}</style>", unsafe_allow_html=True)


def section(eyebrow: str, title: str, subtitle: str = "") -> str:
    sub = f'<p class="dl-sub">{subtitle}</p>' if subtitle else ""
    return _clean(
        f"""<div class="dl-section">
        <div class="dl-eyebrow">{eyebrow}</div>
        <div class="dl-h2">{title}</div>
        {sub}
        </div>"""
    )


def badge(tone: str, text: str | None = None) -> str:
    """A pass/fail or risk badge: icon + word + colour (never colour alone)."""
    token = RISK_TOKENS.get(tone, RISK_TOKENS["info"])
    label = text or token["word"]
    return (
        f'<span class="dl-badge {tone}"><span class="dl-badge-icon">{token["icon"]}</span>'
        f"{label}</span>"
    )


def card(title: str = "", body: str = "", note: str = "", classes: str = "lift") -> str:
    head = ""
    if title or note:
        head = (
            f'<div class="dl-card-head"><span class="dl-card-title">{title}</span>'
            f'<span class="dl-card-note">{note}</span></div>'
        )
    return _clean(f'<div class="dl-card {classes}">{head}{body}</div>')


def kpi(label: str, value: str, sub: str = "") -> str:
    return _clean(
        f"""<div class="dl-kpi"><span class="dl-kpi-label">{label}</span>
        <span class="dl-kpi-value">{value}</span>
        <span class="dl-kpi-sub">{sub}</span></div>"""
    )


def kpi_grid(tiles: list[tuple[str, str, str]]) -> str:
    """tiles = [(label, value, sub), ...]"""
    inner = "".join(kpi(label, value, sub) for label, value, sub in tiles)
    return f'<div class="dl-kpi-grid">{inner}</div>'


def metric_strip(items: list[tuple[str, str]]) -> str:
    inner = "".join(f'<div class="dl-metric"><span>{label}</span><b>{value}</b></div>' for label, value in items)
    return f'<div class="dl-metric-strip">{inner}</div>'


def table(headers: list[str], rows: list[list[str]], numeric: set[int] | None = None,
          mono: set[int] | None = None, compact: bool = False) -> str:
    """A static table that scrolls sideways on narrow screens."""
    numeric = numeric or set()
    mono = mono or set()
    head = "".join(
        f'<th class="{"num" if i in numeric else "mono" if i in mono else ""}">{name}</th>'
        for i, name in enumerate(headers)
    )
    body = ""
    for row in rows:
        cells = "".join(
            f'<td class="{"num" if i in numeric else "mono" if i in mono else ""}">{value}</td>'
            for i, value in enumerate(row)
        )
        body += f"<tr>{cells}</tr>"
    compact_class = " dl-compact" if compact else ""
    return _clean(
        f'<div class="dl-table-wrap"><table class="dl-table{compact_class}">'
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    )


def check_list(rows: list[dict], tone_map: tuple[str, str] = ("pass", "fail")) -> str:
    """Rule rows with staggered pop-in badges (pass tone, fail tone)."""
    inner = ""
    for index, row in enumerate(rows):
        tone = tone_map[0] if row["passed"] else tone_map[1]
        inner += (
            f'<div class="dl-check dl-pop" style="--d:{index * 90}ms">'
            f'<span class="dl-check-name">{row["name"]}'
            f'<span class="dl-check-limit"> · limit {row["limit"]}</span></span>'
            f'<span class="dl-check-value">{row["value"]}</span>'
            f"{badge(tone)}</div>"
        )
    return f'<div class="dl-check-list">{inner}</div>'


def tip(term: str, explanation: str) -> str:
    """A word with a small help dot that explains it in plain English."""
    safe = explanation.replace('"', "&quot;")
    return (
        f'<span class="dl-tip" tabindex="0" data-tip="{safe}">{term}'
        f'<span class="dl-tip-icon" aria-hidden="true">?</span></span>'
    )


def note(text: str, tone: str = "") -> str:
    return _clean(f'<div class="dl-note {tone}">{text}</div>')


def empty_state(icon: str, title: str, body: str) -> str:
    return _clean(
        f"""<div class="dl-empty"><span class="dl-empty-icon">{icon}</span>
        <div class="dl-empty-title">{title}</div><div>{body}</div></div>"""
    )


def flow(steps: list[tuple[str, str, str]]) -> str:
    """The Data → Features → Model → Prediction strip."""
    inner = "".join(
        f'<div class="dl-step"><div class="dl-step-num">{num}</div>'
        f'<div class="dl-step-title">{title}</div>'
        f'<div class="dl-step-body">{body}</div></div>'
        for num, title, body in steps
    )
    return f'<div class="dl-flow">{inner}</div>'


def probability_bars(rows: list[dict]) -> str:
    """Animated horizontal bars; each row carries its own risk badge and value.

    rows = [{"code","desc","probability","band"}, ...]
    The bar width is a CSS variable, so the animation is pure CSS and switches
    off cleanly under prefers-reduced-motion.
    """
    inner = ""
    for index, row in enumerate(rows):
        percent = max(0.0, min(1.0, float(row["probability"]))) * 100
        width = max(percent, 0.6)  # keep a visible sliver for near-zero values
        # A band outside low/medium/high means "this molecule is outside what the
        # model learned". The bar is greyed and the badge says so, so no confident
        # green or red label is shown where the model cannot support one.
        known_band = row["band"] in ("low", "medium", "high")
        css_band = row["band"] if known_band else "unreliable"
        badge_html = badge(row["band"]) if known_band else badge("unreliable", "Unreliable here")
        inner += (
            f'<div class="dl-bar-row">'
            f'<div class="dl-bar-name"><span class="dl-bar-code">{row["code"]}</span>'
            f'<span class="dl-bar-desc">{row["desc"]}</span></div>'
            f'<div class="dl-bar-track"><div class="dl-bar-fill {css_band}" '
            f'style="--w:{width:.2f}%;--d:{index * 55}ms" role="img" '
            f'aria-label="{row["code"]}: {percent:.0f} percent probability"></div></div>'
            f'<div class="dl-bar-value"><span class="dl-bar-pct">{percent:.0f}%</span>'
            f'{badge_html}</div>'
            f"</div>"
        )
    return f'<div class="dl-bars">{inner}</div>'


def risk_legend() -> str:
    return _clean(
        '<div class="dl-row" style="gap:8px;align-items:center">'
                f'{badge("low")}{badge("medium")}{badge("high")}'
        '<span class="dl-muted">Bands are presentation thresholds: low is under 30%, medium 30–70%, '
        'high 70% and above. A grey “Unreliable here” bar means the molecule is outside the model\'s '
        'experience, so no risk label is shown. Browser memory is wiped when you close this tab or '
        'press “Clear all my data”.</span></div>'
    )

def spinner(message: str) -> str:
    return _clean(
        f"""<div class="dl-spinner"><span class="dl-spinner-atom">
        <span></span><span></span><span></span></span><p>{message}</p></div>"""
    )


def footer(model_name: str, endpoints: int) -> str:
    return _clean(
        f"""<div class="dl-footer">
        <div><b>DrugLens AI</b> · Built for Science Beyond Boundaries ·
        Model: {model_name} over {endpoints} Tox21 assays<br>
        Data: Tox21 / MoleculeNet · PubChem (NIH) · RDKit descriptors and fingerprints</div>
        <div class="dl-fright"><b>For educational and research screening only.</b><br>
        Not medical advice. Tox21 measures lab assays, not safety in humans.</div>
        </div>"""
    )


# ---------------------------------------------------------------------------
# Motion components (rendered in small iframes so the scripts stay isolated)
# ---------------------------------------------------------------------------
def hero(st, stats: dict, theme: str, height: int = 408) -> None:
    """The signature hero: a slowly drifting molecular network behind the title."""
    import streamlit.components.v1 as components

    t = colors(theme)
    payload = json.dumps(
        {
            "bg": t["hero_bg"],
            "node": t["accent"],
            "bond": "rgba(255,255,255,0.30)",
            "molecules": stats["molecules"],
            "endpoints": stats["endpoints"],
            "auc": stats["auc"],
            "best": stats["best"],
        }
    )
    markup = """
<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link href="/app/static/fonts/fonts.css" rel="stylesheet">
<style>
  html,body{margin:0;padding:0;height:100%;font-family:'Inter',system-ui,sans-serif;color:#F4F8FA;background:#0B1F2A;overflow:hidden}
  .hero{position:relative;height:100%;box-sizing:border-box;padding:34px 38px;display:flex;flex-direction:column;justify-content:center;
        background:var(--hero-bg);border-radius:16px;overflow:hidden}
  canvas{position:absolute;inset:0;width:100%;height:100%;opacity:.85}
  .veil{position:absolute;inset:0;background:radial-gradient(ellipse at 20% 30%,rgba(11,31,42,0) 0%,rgba(11,31,42,.55) 78%);}
  .content{position:relative;z-index:2;max-width:640px}
  .eyebrow{display:inline-flex;align-items:center;gap:8px;font-family:'Sora',sans-serif;font-size:10.5px;letter-spacing:.16em;
           text-transform:uppercase;color:#2EC4B6;font-weight:600;padding:6px 12px;border:1px solid rgba(46,196,182,.4);
           border-radius:999px;background:rgba(46,196,182,.08);opacity:0;animation:rise .7s .05s ease both}
  h1{font-family:'Sora',sans-serif;font-size:clamp(24px,3.6vw,40px);line-height:1.14;margin:14px 0 10px;letter-spacing:-.02em;
     font-weight:700;max-width:19ch;opacity:0;animation:rise .8s .16s ease both}
  h1 em{font-style:normal;color:#2EC4B6}
  p.tag{font-size:clamp(12.5px,1.45vw,15px);line-height:1.6;color:rgba(244,248,250,.80);margin:0 0 18px;max-width:56ch;
        opacity:0;animation:rise .8s .26s ease both}
  .chips{display:flex;gap:8px;flex-wrap:wrap;opacity:0;animation:rise .8s .36s ease both}
  .chip{font-size:11.5px;padding:6px 11px;border-radius:999px;background:rgba(255,255,255,.10);
        border:1px solid rgba(255,255,255,.18);color:rgba(244,248,250,.92);white-space:nowrap}
  .chip b{color:#fff;font-weight:600}
  @keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
  @media (max-width:600px){
    .hero{padding:28px 20px;justify-content:flex-end}
    h1{max-width:100%;font-size:26px}
    .chips{gap:6px}
    .chip{font-size:10.5px;padding:5px 9px}
  }
  @media (prefers-reduced-motion: reduce){
    .eyebrow,h1,p.tag,.chips{animation:none;opacity:1}
  }
</style></head><body>
<div class="hero">
  <canvas id="net" aria-hidden="true"></canvas><div class="veil"></div>
  <div class="content">
    <span class="eyebrow">Science Beyond Boundaries · AI in drug discovery</span>
    <h1>See a molecule the way a <em>scientist</em> does.</h1>
    <p class="tag">Real chemistry, real Tox21 data, twelve trained models. Draw a structure, read its
    drug-likeness, and screen it against lab assays in seconds.</p>
    <div class="chips" id="chips"></div>
  </div>
</div>
<script>
const DATA = __PAYLOAD__;
document.getElementById('chips').innerHTML =
  '<span class="chip"><b>' + DATA.molecules.toLocaleString() + '</b> molecules learned from</span>' +
  '<span class="chip"><b>' + DATA.endpoints + '</b> Tox21 assays</span>' +
  '<span class="chip">mean test ROC-AUC <b>' + DATA.auc + '</b></span>' +
  '<span class="chip">best endpoint <b>' + DATA.best + '</b></span>';

const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const canvas = document.getElementById('net');
const ctx = canvas.getContext('2d');
let w = 0, h = 0, nodes = [], dpr = Math.min(window.devicePixelRatio || 1, 2);

function resize(){
  const rect = canvas.getBoundingClientRect();
  w = rect.width; h = rect.height;
  canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const target = Math.max(16, Math.min(64, Math.round(w * h / 16000)));
  nodes = Array.from({length: target}, () => ({
    x: Math.random() * w, y: Math.random() * h,
    vx: (Math.random() - .5) * .18, vy: (Math.random() - .5) * .18,
    r: 1.3 + Math.random() * 2.2, big: Math.random() > .82
  }));
  draw();
}

function draw(){
  ctx.clearRect(0, 0, w, h);
  const maxDist = Math.min(150, Math.max(90, w / 9));
  for (let i = 0; i < nodes.length; i++){
    for (let j = i + 1; j < nodes.length; j++){
      const dx = nodes[i].x - nodes[j].x, dy = nodes[i].y - nodes[j].y;
      const d = Math.hypot(dx, dy);
      if (d < maxDist){
        ctx.strokeStyle = 'rgba(255,255,255,' + (0.16 * (1 - d / maxDist)).toFixed(3) + ')';
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(nodes[i].x, nodes[i].y); ctx.lineTo(nodes[j].x, nodes[j].y); ctx.stroke();
      }
    }
  }
  for (const n of nodes){
    ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
    ctx.fillStyle = n.big ? 'rgba(46,196,182,.95)' : 'rgba(244,248,250,.62)';
    ctx.fill();
    if (n.big){ ctx.beginPath(); ctx.arc(n.x, n.y, n.r * 3.2, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(46,196,182,.28)'; ctx.lineWidth = 1; ctx.stroke(); }
  }
}

function step(){
  for (const n of nodes){
    n.x += n.vx; n.y += n.vy;
    if (n.x < 0 || n.x > w) n.vx *= -1;
    if (n.y < 0 || n.y > h) n.vy *= -1;
  }
  draw();
  requestAnimationFrame(step);
}

resize();
window.addEventListener('resize', resize);
if (!reduce) requestAnimationFrame(step);
document.addEventListener('visibilitychange', () => { if (!document.hidden && !reduce) requestAnimationFrame(step); });
</script></body></html>
""".replace("__PAYLOAD__", payload)
    components.html(markup, height=height, scrolling=False)


def counting_stats(st, tiles: list[dict], theme: str, height: int = 150) -> None:
    """KPI tiles whose numbers count up from zero, using the real values given."""
    import streamlit.components.v1 as components

    t = colors(theme)
    payload = json.dumps(
        {
            "tiles": tiles,
            "card": t["card"],
            "border": t["border"],
            "text": t["text"],
            "muted": t["muted"],
            "brand": t["brand"],
            "shadow": t["shadow"],
        }
    )
    markup = """
<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link href="/app/static/fonts/fonts.css" rel="stylesheet">
<style>
  html,body{margin:0;padding:0;background:transparent;font-family:'Inter',system-ui,sans-serif}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
  .tile{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:14px 16px;box-shadow:var(--shadow);
        transition:transform .18s ease,box-shadow .18s ease}
  .tile:hover{transform:translateY(-2px)}
  .label{display:block;font-size:10.5px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);font-weight:600}
  .value{display:block;font-family:'Sora',sans-serif;font-size:27px;font-weight:700;color:var(--text);margin:5px 0 2px;letter-spacing:-.02em;line-height:1.1;font-variant-numeric:tabular-nums}
  .sub{display:block;font-size:11.5px;color:var(--muted);line-height:1.4}
  @media (max-width:560px){ .grid{grid-template-columns:1fr 1fr;gap:8px} .tile{padding:10px 12px} .value{font-size:21px;margin:4px 0 0} .sub{display:none} .label{font-size:9.5px} }
</style></head><body><div class="grid" id="grid"></div>
<script>
const DATA = __PAYLOAD__;
const root = document.documentElement;
root.style.setProperty('--card', DATA.card);
root.style.setProperty('--border', DATA.border);
root.style.setProperty('--text', DATA.text);
root.style.setProperty('--muted', DATA.muted);
root.style.setProperty('--shadow', DATA.shadow);
const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const grid = document.getElementById('grid');
// Count how many tiles are still animating; body[data-counted] tells the page
// (and the screenshot script) that the real numbers are on screen.
let pending = DATA.tiles.length;
const finish = () => { if (--pending === 0) document.body.dataset.counted = '1'; };

DATA.tiles.forEach(tile => {
  const el = document.createElement('div');
  el.className = 'tile';
  el.innerHTML = '<span class="label">' + tile.label + '</span>' +
                 '<span class="value" aria-label="' + tile.label + '">' + tile.prefix + '0' + tile.suffix + '</span>' +
                 '<span class="sub">' + tile.sub + '</span>';
  grid.appendChild(el);
  const valueEl = el.querySelector('.value');
  const target = tile.value, decimals = tile.decimals || 0;
  const nf = new Intl.NumberFormat('en-US', {minimumFractionDigits: decimals, maximumFractionDigits: decimals});
  const format = v => tile.prefix + nf.format(v) + tile.suffix;
  if (reduce || !isFinite(target)) { valueEl.textContent = format(target); finish(); return; }
  const duration = 1100 + Math.random() * 250, start = performance.now();
  function frame(now){
    const p = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - p, 3);
    valueEl.textContent = format(target * eased);
    if (p < 1) requestAnimationFrame(frame);
    else { valueEl.textContent = format(target); finish(); }
  }
  requestAnimationFrame(frame);
});
</script></body></html>
""".replace("__PAYLOAD__", payload)
    components.html(markup, height=height, scrolling=False)


def data_table(st, headers: list[str], rows: list[list], theme: str, height: int = 420,
               sortable: bool = True) -> None:
    """A themed, sortable table that scrolls sideways inside its own container.

    Streamlit's own dataframe cannot follow our light/dark theme, so this small
    component keeps the design consistent and stays usable on a phone.
    """
    import streamlit.components.v1 as components

    t = colors(theme)
    payload = json.dumps(
        {
            "headers": headers,
            "rows": rows,
            "card": t["card"],
            "card_alt": t["card_alt"],
            "border": t["border"],
            "text": t["text"],
            "muted": t["muted"],
            "brand": t["brand"],
            "hover": t["hover"],
            "brand_ink": t["brand_ink"],
        }
    )
    markup = """
<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link href="/app/static/fonts/fonts.css" rel="stylesheet">
<style>
  html,body{margin:0;padding:0;background:transparent;font-family:'Inter',system-ui,sans-serif;color:var(--text)}
  .wrap{border:1px solid var(--border);border-radius:12px;overflow:auto;max-height:__HEIGHT__px;background:var(--card)}
  table{border-collapse:separate;border-spacing:0;width:100%;font-size:12.5px;min-width:__MINW__px}
  thead th{position:sticky;top:0;z-index:2;background:var(--card_alt);color:var(--muted);
    font-family:'Sora',sans-serif;font-size:10.5px;letter-spacing:.05em;text-transform:uppercase;
    text-align:left;padding:9px 11px;border-bottom:1px solid var(--border);white-space:nowrap;cursor:pointer;user-select:none}
  thead th:hover{color:var(--brand_ink)}
  thead th .arrow{opacity:.45;font-size:9px;margin-left:4px}
  td{padding:8px 11px;border-bottom:1px solid var(--border);white-space:nowrap;font-variant-numeric:tabular-nums}
  tbody tr:hover td{background:var(--hover)}
  td.num{text-align:right}
  tbody tr:last-child td{border-bottom:none}
  .pill{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600}
  .pill.low{background:rgba(46,158,107,.18);color:#1B7A50}
  .pill.medium{background:rgba(242,165,65,.20);color:#8A5208}
  .pill.high{background:rgba(228,87,46,.18);color:#A83517}
  .empty{padding:22px;color:var(--muted);font-size:12.5px}
</style></head><body>
<div class="wrap"><table id="t"></table></div>
<script>
const DATA = __PAYLOAD__;
const root = document.documentElement;
for (const k of ['card','card_alt','border','text','muted','brand','brand_ink','hover']){
  root.style.setProperty('--' + k, DATA[k]);
}
const table = document.getElementById('t');
if (!DATA.rows.length){
  document.querySelector('.wrap').innerHTML = '<div class="empty">No rows to show yet.</div>';
} else {
  const head = document.createElement('thead');
  head.innerHTML = '<tr>' + DATA.headers.map((h, i) =>
    '<th data-col="' + i + '">' + h + '<span class="arrow">↕</span></th>').join('') + '</tr>';
  table.appendChild(head);
  const body = document.createElement('tbody');
  const render = rows => {
    body.innerHTML = rows.map(row => '<tr>' + row.map((cell, i) => {
      if (cell && typeof cell === 'object' && cell.pill){
        return '<td><span class="pill ' + cell.pill + '">' + cell.text + '</span></td>';
      }
      const numeric = typeof cell === 'number';
      return '<td class="' + (numeric ? 'num' : '') + '">' + (numeric && Number.isFinite(cell) ? cell : (cell ?? '')) + '</td>';
    }).join('') + '</tr>').join('');
  };
  table.appendChild(body);
  render(DATA.rows);

  let sort = {col: -1, dir: 1};
  head.querySelectorAll('th').forEach(th => {
    th.addEventListener('click', () => {
      const col = Number(th.dataset.col);
      sort.dir = (sort.col === col) ? -sort.dir : 1;
      sort.col = col;
      const rows = [...DATA.rows].sort((a, b) => {
        const av = a[col] && typeof a[col] === 'object' ? (a[col].sort ?? a[col].text) : a[col];
        const bv = b[col] && typeof b[col] === 'object' ? (b[col].sort ?? b[col].text) : b[col];
        if (typeof av === 'number' && typeof bv === 'number') return (av - bv) * sort.dir;
        return String(av).localeCompare(String(bv)) * sort.dir;
      });
      head.querySelectorAll('.arrow').forEach(a => a.textContent = '↕');
      th.querySelector('.arrow').textContent = sort.dir === 1 ? '↑' : '↓';
      render(rows);
    });
  });
}
</script></body></html>
""".replace("__PAYLOAD__", payload).replace("__HEIGHT__", str(height)).replace(
        "__MINW__", str(min(1100, 90 * max(1, len(headers))))
    )
    components.html(markup, height=height + 4, scrolling=False)
