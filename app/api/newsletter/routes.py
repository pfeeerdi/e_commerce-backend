"""Newsletter signup via OAuth2 (Google) and Sign in with Apple.

The flow is intentionally lightweight: the third-party provider does the
heavy lifting (verification, MFA, account recovery). We only consume the
verified email and hand it to the downstream subscription pipeline.

The ``handle_subscription`` hook is a no-op stub so the repo stays
self-contained — wire it to your email-marketing platform of choice.
"""
from __future__ import annotations

import os
import secrets
import urllib.parse

from flask import redirect, request, session
from flask_restx import Resource

from app.auth.oauth import (
    google_authorization_url,
    google_user_info,
    validate_apple_id_token,
)
from app.core.config import api, newsletter_ns
from app.core.errors import handle_endpoint_errors
from app.core.logging import fmt, logger


def handle_subscription(email: str) -> None:
    """Hook: subscribe ``email`` to the newsletter.

    Replace with your email-marketing-platform integration.
    """
    logger.info(fmt(fn="newsletter.handle_subscription", email=email, msg="stub"))


def _success_redirect_url() -> str:
    return os.getenv("NEWSLETTER_SUCCESS_REDIRECT", "/")


# ---------------------------------------------------------------------------
# Google OAuth2
# ---------------------------------------------------------------------------
@newsletter_ns.route("/google/start")
class GoogleStart(Resource):
    @api.doc(description="Begin the Google OAuth2 consent flow.")
    @handle_endpoint_errors
    def get(self):
        url, state = google_authorization_url()
        session["oauth_state"] = state
        return redirect(url)


@newsletter_ns.route("/google/callback")
class GoogleCallback(Resource):
    @api.doc(description="Receive the Google OAuth2 callback and subscribe the user.")
    @handle_endpoint_errors
    def get(self):
        userinfo = google_user_info(request.url)
        if not userinfo or not userinfo.get("email"):
            return {"success": False, "error": "No verified email returned"}, 400
        handle_subscription(userinfo["email"])
        return redirect(_success_redirect_url())


# ---------------------------------------------------------------------------
# Sign in with Apple
# ---------------------------------------------------------------------------
@newsletter_ns.route("/apple/start")
class AppleStart(Resource):
    @api.doc(description="Begin the Sign-in-with-Apple flow.")
    @handle_endpoint_errors
    def get(self):
        client_id = os.getenv("APPLE_OAUTH_CLIENT_ID")
        redirect_uri = os.getenv("APPLE_OAUTH_REDIRECT_URI")
        if not client_id or not redirect_uri:
            return {"success": False, "error": "Apple OAuth not configured"}, 500

        state = secrets.token_hex(16)
        nonce = secrets.token_hex(16)
        session["apple_oauth_state"] = state

        params = {
            "response_type": "code id_token",
            "response_mode": "form_post",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "state": state,
            "scope": "name email",
            "nonce": nonce,
        }
        query = urllib.parse.urlencode(params)
        return redirect(f"https://appleid.apple.com/auth/authorize?{query}")


@newsletter_ns.route("/apple/callback")
class AppleCallback(Resource):
    @api.doc(description="Receive the Sign-in-with-Apple form_post callback.")
    @handle_endpoint_errors
    def post(self):
        id_token = request.form.get("id_token", "")
        state = request.form.get("state", "")
        expected_state = session.pop("apple_oauth_state", None)
        if not state or state != expected_state:
            logger.warning(fmt(fn="newsletter.apple_callback", msg="state mismatch"))
            return {"success": False, "error": "Invalid state"}, 400

        email = validate_apple_id_token(id_token)
        if not email:
            return {"success": False, "error": "Invalid Apple id_token"}, 400

        handle_subscription(email)
        return redirect(_success_redirect_url())
