"""Saved-work storage for signed-in users (Supabase Postgres over HTTPS).

Scope, in plain terms:

* Guests never reach this module. Every caller checks for a signed-in user
  first, so a guest session makes no network call and writes no row.
* A row exists only after the user presses "Save my work" (or turns on the
  auto-save switch, which starts OFF).
* Requests carry the user's OWN access token from the identity provider. The
  database's row-level security compares the row's user_id with that token, so
  the database - not just this code - decides what a user may read or write.
  db/schema.sql defines the policies.
* There is no service key in this app and no credential in the repository.

If the host has no [supabase] secrets, saving is switched off and the UI says
so; guests are unaffected. Every error message here is safe to show on screen:
no stack trace, no token, no row contents.
"""

from __future__ import annotations

import json
from typing import Any

import requests

TIMEOUT = 15
TABLE = "saved_work"
SETTINGS = "saved_settings"


class StorageError(RuntimeError):
    """A saved-work call failed; the message is safe to show to the user."""


class SessionExpired(StorageError):
    """The access token has expired; the user must sign in again."""


def _config() -> dict:
    try:
        import streamlit as st

        return dict(st.secrets["supabase"])
    except Exception:
        return {}


def configured() -> bool:
    section = _config()
    return bool(section.get("url") and section.get("anon_key"))


def _headers(access_token: str, extra: dict | None = None) -> dict:
    section = _config()
    headers = {
        "apikey": str(section.get("anon_key", "")),
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    if extra:
        headers.update(extra)
    return headers


def _endpoint(table: str = TABLE) -> str:
    return str(_config().get("url", "")).rstrip("/") + f"/rest/v1/{table}"


def _token(user: dict) -> str:
    token = str((user or {}).get("access_token") or "")
    if not token:
        raise SessionExpired(
            "Your sign-in token is not available in this page. Sign out and sign in again."
        )
    return token


def _check(response: requests.Response) -> None:
    if response.status_code in (401, 403):
        raise SessionExpired(
            "Your sign-in has expired or is not accepted by the database. "
            "Sign out and sign in again - nothing was saved."
        )
    if response.status_code >= 400:
        detail = response.text[:160].strip()
        raise StorageError(
            "The saved-work database answered "
            f"{response.status_code}. {detail or 'Please try again in a moment.'}"
        )


def _request(method: str, table: str, user: dict, **kwargs) -> requests.Response:
    if not configured():
        raise StorageError("Saving is not switched on in this copy of the app.")
    response = requests.request(
        method, _endpoint(table), headers=_headers(_token(user), kwargs.pop("headers", None)),
        timeout=TIMEOUT, **kwargs,
    )
    _check(response)
    return response


def save_item(user: dict, title: str, kind: str, payload: dict[str, Any],
              fingerprint: str) -> str:
    """Insert or update one saved item and return its id."""
    if kind not in ("molecule", "comparison", "batch", "lab"):
        raise StorageError("That kind of saved item is not supported.")
    body = {
        "user_id": str(user.get("subject") or ""),
        "kind": kind,
        "title": (title.strip()[:120] or "Untitled work"),
        "fingerprint": fingerprint[:64],
        "payload": payload,
    }
    if not body["user_id"]:
        raise SessionExpired("Sign in again before saving - your account id is missing.")
    response = _request(
        "POST", TABLE, user,
        params={"on_conflict": "user_id,fingerprint"},
        headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        data=json.dumps(body),
    )
    try:
        return str(response.json()[0]["id"])
    except Exception:
        return ""


def list_items(user: dict, limit: int = 50) -> list[dict]:
    """Newest first. The database returns only this user's rows."""
    response = _request(
        "GET", TABLE, user,
        params={
            "select": "id,kind,title,created_at,updated_at",
            "order": "updated_at.desc",
            "limit": str(limit),
        },
    )
    try:
        return list(response.json())
    except Exception:
        raise StorageError("The database sent a reply this app could not read.")


def get_item(user: dict, item_id: str) -> dict:
    response = _request(
        "GET", TABLE, user,
        params={"id": f"eq.{item_id}", "select": "id,kind,title,payload,created_at,updated_at",
                "limit": "1"},
    )
    rows = response.json()
    if not rows:
        raise StorageError("That saved item was not found in your account.")
    return rows[0]


def rename_item(user: dict, item_id: str, title: str) -> None:
    new_title = title.strip()[:120]
    if not new_title:
        raise StorageError("Type a name first.")
    _request("PATCH", TABLE, user, params={"id": f"eq.{item_id}"},
             data=json.dumps({"title": new_title}))


def delete_item(user: dict, item_id: str) -> None:
    _request("DELETE", TABLE, user, params={"id": f"eq.{item_id}"})


def count_items(user: dict) -> int:
    if not configured():
        return 0
    try:
        response = _request("GET", TABLE, user, params={"select": "id"},
                            headers={"Prefer": "count=exact", "Range": "0-0"})
    except StorageError:
        return 0
    header = response.headers.get("content-range", "")
    try:
        return int(header.split("/")[-1])
    except Exception:
        return 0


def delete_all(user: dict) -> None:
    """Remove every row that belongs to this user (database function)."""
    _request("POST", "rpc/delete_my_data", user, data="{}")


def load_settings(user: dict) -> dict:
    response = _request("GET", SETTINGS, user,
                        params={"select": "theme,presentation,last_page", "limit": "1"})
    rows = response.json()
    return rows[0] if rows else {}


def save_settings(user: dict, theme: str, presentation: bool, last_page: str) -> None:
    body = {
        "user_id": str(user.get("subject") or ""),
        "theme": "dark" if theme == "dark" else "light",
        "presentation": bool(presentation),
        "last_page": str(last_page)[:40],
    }
    _request("POST", SETTINGS, user, params={"on_conflict": "user_id"},
             headers={"Prefer": "resolution=merge-duplicates"},
             data=json.dumps(body))
