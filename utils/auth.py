"""Sign-in for DrugLens AI, using a managed identity provider (Auth0 over OIDC).

Guests are the default. Nothing here blocks a page: every analysis tool works
with no account. Sign-in exists for one reason only - to keep saved work under
your own name.

Why this design
---------------
* Streamlit's own ``st.login`` performs the OpenID Connect flow and stores the
  identity in a signed, server-managed cookie. That cookie survives a page
  refresh and a browser restart, and expires after 30 days (Streamlit states
  this in its documentation). We never put a token in a URL or in a log.
* The identity provider (Auth0) hosts the sign-up form, sends the verification
  email, handles password reset, Google sign-in and brute-force protection.
  No password ever reaches this app, and no credential is stored in this
  repository or on the host's disk.
* The saved-work database (Supabase Postgres) is called with the signed-in
  user's own access token, so Postgres row-level security decides what that
  user can see. See db/schema.sql.

What is NOT available without secrets
-------------------------------------
If ``.streamlit/secrets.toml`` has no ``[auth]`` section, sign-in is switched
off: this module reports ``configured() == False`` and the UI says so. It never
fakes a login and never creates a local account.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import streamlit as st

PROVIDER = "auth0"
SESSION_DAYS = 30          # Streamlit's identity cookie lifetime
TOKEN_MINUTES = 24 * 60    # Auth0 default access-token lifetime (set by you)


def _auth_config() -> dict:
    try:
        section = st.secrets["auth"]
        return dict(section)
    except Exception:
        return {}


def configured() -> bool:
    """True only when a real identity provider is configured in secrets."""
    section = _auth_config()
    has_shared = bool(section.get("redirect_uri") and section.get("cookie_secret"))
    provider = section.get(PROVIDER) or {}
    has_provider = bool(
        isinstance(provider, dict)
        and provider.get("client_id")
        and provider.get("client_secret")
        and provider.get("server_metadata_url")
    )
    return bool(has_shared and has_provider)


def login() -> None:
    """Send the user to the provider's sign-in page. Nothing is stored here."""
    if not configured():
        return
    st.login(PROVIDER)


def logout() -> None:
    """Clear the identity cookie and the provider session."""
    if configured():
        st.logout()
    else:
        st.session_state.pop("auth_user", None)


def _user_object() -> Any:
    try:
        return st.user
    except Exception:
        return None


def current_user() -> dict | None:
    """The signed-in user as {email, name, username, subject, access_token}, or None."""
    if not configured():
        return None
    user = _user_object()
    if user is None:
        return None
    try:
        if not user.is_logged_in:
            return None
        email = str(user.get("email") or "").strip().lower()
        subject = str(user.get("sub") or "").strip()
        name = str(user.get("name") or email or subject)
        token = str(user.get("access_token") or "")
    except Exception:
        return None
    if not subject:
        return None
    return {
        "email": email,
        "name": name,
        "username": email or name,
        "subject": subject,
        "access_token": token,
    }


def is_guest() -> bool:
    return current_user() is None


def access_token() -> str:
    user = current_user()
    return user["access_token"] if user else ""


def email_verified() -> bool:
    """The provider only issues an ID token after it has verified the address.

    Auth0 blocks unverified email/password accounts by default ("Require email
    verification" in the connection settings), so a signed-in user here is a
    verified user. The claim is checked when the provider includes it.
    """
    user = _user_object()
    if user is None:
        return False
    try:
        value = user.get("email_verified")
    except Exception:
        return True
    return True if value is None else bool(value)


def session_note() -> str:
    """Honest wording about how long a sign-in lasts."""
    return (
        f"You stay signed in on this browser for up to {SESSION_DAYS} days, or until you sign out. "
        f"Database calls use a token that the provider expires after about "
        f"{TOKEN_MINUTES // 60} hours; if it has expired the app asks you to sign in again "
        "before it shows or saves anything."
    )


def account_age_note() -> str:
    """Kept for the UI: when the session could not be checked."""
    return f"Checked at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC"


def user_problem() -> str | None:
    """A clear message for the states the provider can report."""
    if not configured():
        return (
            "Sign-in is not set up in this copy of the app. Every analysis tool still works. "
            "To switch saving on, add the [auth] and [auth.auth0] settings to "
            ".streamlit/secrets.toml - DEPLOY.md lists them click by click."
        )
    user = _user_object()
    if user is not None:
        try:
            if user.is_logged_in and not email_verified():
                return "Your email address is not verified yet. Check your inbox, then sign in again."
        except Exception:
            pass
    return None
