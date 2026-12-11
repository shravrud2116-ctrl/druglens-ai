"""Sign-in, saving and the privacy wording used on screen.

The rules this module implements:

* A guest is the normal case. Guests see the app immediately and can use every
  tool. Nothing about a guest leaves the browser tab.
* A signed-in user gets a visible "Save my work" button. Nothing is written
  until that button is pressed, unless the user turns on the "Auto-save"
  switch, which is OFF every time the app starts.
* The snapshot holds small inputs and computed numbers: a molecule's SMILES,
  batch result rows, and Lab Tools inputs. It never holds uploaded file bytes.

Sign-in itself is handled by a managed identity provider (see utils/auth.py).
This module never sees or stores a password.
"""

from __future__ import annotations

import hashlib
import json
from html import escape
from typing import Any

import pandas as pd
import streamlit as st

from utils import account, auth, persist, ui

SNAPSHOT_VERSION = 1
MAX_BATCH_ROWS = 200

GUEST_PRIVACY = (
    "You are browsing as a guest. Every tool is open. Your work stays in this "
    "browser tab only and disappears when you close it. We do not store it."
)

GUEST_STORE_PRIVACY = (
    "We store none of your molecules or results. Molecule names you search go to "
    "PubChem, and the host keeps ordinary technical server logs, such as IP address "
    "and time."
)

STORE_PRIVACY = (
    "We store none of your molecules or results unless you sign in and press Save. "
    "Molecule names you search go to PubChem, and the host keeps ordinary technical "
    "server logs, such as IP address and time."
)

ACCOUNT_NOTE = (
    "Sign-in is handled by a managed identity provider. This app never sees or stores "
    "your password, and no account file lives on the host."
)

CONSENT = (
    "What a save stores: the molecule SMILES and the name you typed, comparison lists, "
    "up to 200 batch rows, and Lab Tools inputs - under your account only, in a Postgres "
    "database in the EU or US region you chose when you created it. Only you can read it. "
    "You can export or delete everything on My Saved Work."
)


# ---------------------------------------------------------------------------
# Snapshot: what a saved item contains
# ---------------------------------------------------------------------------
def build_snapshot() -> dict[str, Any]:
    snapshot: dict[str, Any] = {"version": SNAPSHOT_VERSION, "kind": "work"}

    analysis = st.session_state.get("analysis")
    if analysis:
        snapshot["analysis"] = {
            "smiles": analysis.get("smiles", ""),
            "label": analysis.get("label", ""),
            "source": analysis.get("source", ""),
        }

    compare_names = list(st.session_state.get("compare_names") or [])
    compare_custom = str(st.session_state.get("compare_custom") or "").strip()
    if compare_names or compare_custom:
        snapshot["compare"] = {
            "names": compare_names[:4],
            "custom": compare_custom[:2000],
        }

    batch = st.session_state.get("batch_results")
    if batch and isinstance(batch.get("dataframe"), pd.DataFrame):
        frame = batch["dataframe"].head(MAX_BATCH_ROWS)
        snapshot["batch"] = {
            "rows": json.loads(frame.to_json(orient="records")),
            "requested": int(batch.get("requested", len(frame))),
            "truncated": len(batch["dataframe"]) > MAX_BATCH_ROWS,
        }

    lab_keys = {
        "formula_input": "formula",
        "dil_c1": "c1",
        "dil_v1": "v1",
        "dil_c2": "c2",
        "dil_v2": "v2",
        "dil_c_unit": "c_unit",
        "dil_v_unit": "v_unit",
        "sol_molarity": "molarity",
        "sol_volume": "volume",
        "sol_mass": "mass",
    }
    lab: dict[str, Any] = {}
    for state_key, saved_key in lab_keys.items():
        value = st.session_state.get(state_key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            lab[saved_key] = value
        elif isinstance(value, str) and value.strip():
            lab[saved_key] = value.strip()[:120]
    if lab:
        snapshot["lab"] = lab

    if st.session_state.get("dark_mode"):
        snapshot["theme"] = "dark"
    return snapshot


def has_content(snapshot: dict[str, Any] | None = None) -> bool:
    snapshot = snapshot if snapshot is not None else build_snapshot()
    return any(key in snapshot for key in ("analysis", "compare", "batch", "lab"))


def kind_for(snapshot: dict[str, Any]) -> str:
    if snapshot.get("batch"):
        return "batch"
    if snapshot.get("lab"):
        return "lab"
    if snapshot.get("compare"):
        return "comparison"
    return "molecule"


def title_for(snapshot: dict[str, Any]) -> str:
    analysis = snapshot.get("analysis") or {}
    label = str(analysis.get("label") or "").strip()
    batch = snapshot.get("batch") or {}
    parts: list[str] = []
    if label:
        parts.append(label[:60])
    if batch.get("rows"):
        parts.append(f'{len(batch["rows"])} batch rows')
    if snapshot.get("lab"):
        parts.append("Lab Tools")
    if snapshot.get("compare") and not label:
        parts.append("Comparison")
    return " · ".join(parts)[:120] or "Untitled work"


def fingerprint_for(snapshot: dict[str, Any]) -> str:
    blob = json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:32]


# ---------------------------------------------------------------------------
# Restore a saved item into this tab
# ---------------------------------------------------------------------------
def apply_snapshot(payload: dict[str, Any]) -> list[str]:
    """Put a saved item back into session state. Results are re-computed."""
    notes: list[str] = []
    if not isinstance(payload, dict):
        return ["That saved item has an unexpected format."]

    analysis = payload.get("analysis") or {}
    if isinstance(analysis, dict) and analysis.get("smiles"):
        st.session_state["pending_smiles"] = str(analysis["smiles"])[:2000]
        st.session_state["pending_name"] = str(analysis.get("label") or "Saved molecule")[:120]
        st.session_state["nav"] = "Molecule Analyzer"
        notes.append("Molecule restored and re-analysed.")

    compare = payload.get("compare") or {}
    if isinstance(compare, dict):
        names = [str(name)[:120] for name in compare.get("names", []) if str(name).strip()][:4]
        custom = str(compare.get("custom") or "")[:2000]
        if names:
            st.session_state["compare_names"] = names
        if custom:
            st.session_state["compare_custom"] = custom

    batch = payload.get("batch") or {}
    rows = batch.get("rows") if isinstance(batch, dict) else None
    if isinstance(rows, list) and rows:
        try:
            frame = pd.DataFrame(rows[:MAX_BATCH_ROWS])
            st.session_state["batch_results"] = {
                "dataframe": frame,
                "csv": frame.to_csv(index=False).encode("utf-8"),
                "invalid": [],
                "requested": int(batch.get("requested") or len(frame)),
                "restored": True,
            }
            notes.append(f"{len(frame):,} saved batch rows restored.")
        except Exception:
            notes.append("The saved batch rows could not be rebuilt.")

    lab = payload.get("lab") or {}
    if isinstance(lab, dict):
        mapping = {
            "formula": "formula_input",
            "c1": "dil_c1",
            "v1": "dil_v1",
            "c2": "dil_c2",
            "v2": "dil_v2",
            "c_unit": "dil_c_unit",
            "v_unit": "dil_v_unit",
            "molarity": "sol_molarity",
            "volume": "sol_volume",
            "mass": "sol_mass",
        }
        for saved_key, state_key in mapping.items():
            if saved_key in lab and lab[saved_key] not in (None, ""):
                st.session_state[state_key] = lab[saved_key]

    if payload.get("theme") == "dark":
        st.session_state["dark_mode"] = True

    return notes or ["Nothing in that saved item could be restored."]


# ---------------------------------------------------------------------------
# Sidebar block: sign-in, save, auto-save
# ---------------------------------------------------------------------------
def login_block(location: str) -> None:
    """The sign-in button. There is no password field: the provider hosts it.

    The button is always shown, so people can find it. When no provider is
    configured it is disabled and the reason is printed under it; it never
    pretends to sign anyone in.
    """
    problem = auth.user_problem()
    if st.button(
        "Log in to save your work",
        type="primary",
        width="stretch",
        key=f"dl_login_{location}",
        disabled=not auth.configured(),
        help="Sign-in is not connected in this copy of the app." if not auth.configured()
        else "Opens the identity provider's sign-in page.",
    ):
        auth.login()
    if problem:
        ui.html(st, ui.note(escape(problem), "warn"))


def sidebar_account_block() -> None:
    ui.html(st, '<div class="dl-side-label">Account</div>')
    user = auth.current_user()

    if user is None:
        login_block("sidebar")
        ui.html(st, f'<div class="dl-side-note">{GUEST_PRIVACY}</div>')
        # Shown in the open, not behind an expander: the privacy sentence is a
        # claim the app makes about itself, so a guest must not have to click
        # to read it.
        ui.html(st, f'<p class="dl-muted">{STORE_PRIVACY}</p>')
        return

    ui.html(
        st,
        f'<div class="dl-side-chip"><span class="dl-dot live"></span>'
        f"{escape(user['email'] or user['name'])}</div>",
    )

    snapshot = build_snapshot()
    enabled = account.configured() and has_content(snapshot)

    if st.button(
        "Save my work",
        type="primary",
        width="stretch",
        key="dl_save_now",
        disabled=not enabled,
        help="Saves the molecule, comparison, batch rows and Lab Tools inputs in this tab."
        if enabled
        else ("Sign-in is not connected in this copy." if not account.configured()
              else "Open a molecule or run something first."),
    ):
        with st.expander("What Save stores", expanded=False):
            ui.html(st, f'<p class="dl-muted">{CONSENT}</p>')
        _save(user, snapshot)

    autosave = st.toggle(
        "Auto-save to my account",
        key="autosave",
        value=False,
        help="Off by default. When on, each new result in this tab is saved to your account.",
    )
    if autosave and enabled:
        fingerprint = fingerprint_for(snapshot)
        if st.session_state.get("_autosave_fp") != fingerprint:
            if _save(user, snapshot, quiet=True):
                st.session_state["_autosave_fp"] = fingerprint

    if not account.configured():
        ui.html(st, ui.note("The saved-work database is not connected in this copy.", "warn"))

    if st.button("My saved work", width="stretch", key="dl_open_saved"):
        st.session_state["goto"] = "My Saved Work"
        st.rerun()

    if st.button("Sign out", width="stretch", key="dl_logout"):
        for mark in ("_last_saved_fp", "_autosave_fp", "autosave"):
            st.session_state.pop(mark, None)
        auth.logout()
        st.rerun()

    ui.html(st, f'<div class="dl-side-note">{STORE_PRIVACY}</div>')


def _save(user: dict, snapshot: dict[str, Any], quiet: bool = False) -> bool:
    fingerprint = fingerprint_for(snapshot)
    try:
        account.save_item(user, title_for(snapshot), kind_for(snapshot), snapshot, fingerprint)
    except account.SessionExpired as error:
        st.warning(str(error))
        return False
    except account.StorageError as error:
        st.warning(f"Could not save: {error}")
        return False
    st.session_state["_last_saved_fp"] = fingerprint
    if not quiet:
        st.success("Saved to your account. It will appear on any device you sign in from.")
    else:
        st.caption("Auto-saved to your account.")
    return True


def clear_saved_state() -> None:
    """Remove account-related session keys (used by Clear all my data)."""
    for key in ("_last_saved_fp", "_autosave_fp", "autosave"):
        st.session_state.pop(key, None)
    persist.save_persisted_state({})
