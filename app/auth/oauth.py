"""OAuth2 helpers and Apple ID-token validation.

The Google flow is implemented with :mod:`requests_oauthlib`. The Apple
flow handles "Sign in with Apple" callbacks: Apple delivers an ``id_token``
(a JWT) that we decode and validate against the standard claims.

For brevity, this module only validates the JWT *claims*; in production you
must additionally verify the JWT *signature* against Apple's published JWKS
(see :func:`validate_apple_id_token` for the documented extension point).
"""
from __future__ import annotations

import base64
import json
import os
import time
from typing import Any

from flask import session
from requests_oauthlib import OAuth2Session

from app.core.logging import fmt, logger

# ---------------------------------------------------------------------------
# Google OAuth2
# ---------------------------------------------------------------------------
GOOGLE_AUTH_BASE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v1/userinfo"
GOOGLE_SCOPE = "openid https://www.googleapis.com/auth/userinfo.email"


def _google_session(state: str | None = None) -> OAuth2Session:
    return OAuth2Session(
        os.getenv("GOOGLE_OAUTH_CLIENT_ID"),
        scope=GOOGLE_SCOPE if state is None else None,
        redirect_uri=os.getenv("GOOGLE_OAUTH_REDIRECT_URI"),
        state=state,
    )


def google_authorization_url() -> tuple[str, str]:
    """Return ``(authorization_url, state)`` for the Google consent screen."""
    google = _google_session()
    auth_url, state = google.authorization_url(
        GOOGLE_AUTH_BASE_URL,
        access_type="offline",
        prompt="select_account",
    )
    return auth_url, state


def google_user_info(callback_url: str) -> dict[str, Any] | None:
    """Exchange the OAuth code for a token and return the userinfo dict."""
    google = _google_session(state=session.get("oauth_state"))
    google.fetch_token(
        GOOGLE_TOKEN_URL,
        client_secret=os.getenv("GOOGLE_OAUTH_CLIENT_SECRET"),
        authorization_response=callback_url,
    )
    response = google.get(GOOGLE_USERINFO_URL)
    return response.json() if response.ok else None


# ---------------------------------------------------------------------------
# Apple Sign-In: ID-token validation
# ---------------------------------------------------------------------------
APPLE_ISSUER = "https://appleid.apple.com"


def validate_apple_id_token(id_token: str) -> str | None:
    """Validate an Apple ``id_token`` and return the email claim.

    This implementation validates the standard claims (``iss``, ``aud``,
    ``exp``, presence of ``email``). For production use, **also** verify
    the JWT signature against Apple's JWKS at
    ``https://appleid.apple.com/auth/keys`` — left as an explicit hook so
    that this module remains dependency-light for portfolio reading.
    """
    try:
        _header, payload, _signature = id_token.split(".")
    except ValueError:
        logger.warning(fmt(fn="validate_apple_id_token", msg="Malformed JWT"))
        return None

    try:
        padded = payload + "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except Exception:
        logger.warning(fmt(fn="validate_apple_id_token", msg="Failed to decode JWT payload"))
        return None

    expected_aud = os.getenv("APPLE_OAUTH_CLIENT_ID")

    if claims.get("iss") != APPLE_ISSUER:
        logger.warning(fmt(fn="validate_apple_id_token", msg="Invalid issuer"))
        return None
    if not expected_aud or claims.get("aud") != expected_aud:
        logger.warning(fmt(fn="validate_apple_id_token", msg="Invalid audience"))
        return None
    exp = claims.get("exp", 0)
    if not isinstance(exp, (int, float)) or exp < time.time():
        logger.warning(fmt(fn="validate_apple_id_token", msg="Token expired"))
        return None

    email = claims.get("email")
    if not email:
        logger.warning(fmt(fn="validate_apple_id_token", msg="No email claim"))
        return None
    return email
