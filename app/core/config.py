"""Flask application factory and Flask-RESTX namespace registration.

The app is intentionally created at import time (rather than via a
``create_app`` factory) so the ``Api`` and namespace singletons can be
imported directly from this module by route modules — a common pattern
for small Flask-RESTX services.
"""
from __future__ import annotations

import os

from flask import Flask
from flask_restx import Api

# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(__name__)

# Hard cap incoming request size to defend against accidental or malicious
# oversized uploads. Override via ``MAX_CONTENT_LENGTH_MB``.
_max_mb = int(os.getenv("MAX_CONTENT_LENGTH_MB", "16"))
app.config["MAX_CONTENT_LENGTH"] = _max_mb * 1024 * 1024

# Session signing key. In production this MUST come from the environment;
# the random fallback is only for development convenience.
app.secret_key = os.getenv("FLASK_SECRET_KEY") or os.urandom(32)

# Cookies issued by the app default to "secure" semantics. Override per-env
# if you need to support local HTTP development.
app.config.update(
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


# ---------------------------------------------------------------------------
# REST API + namespaces
# ---------------------------------------------------------------------------
authorizations = {
    "basic": {"type": "basic"},
    "token": {
        "type": "apiKey",
        "in": "header",
        "name": "X-Auth-Token",
        "description": "Static bearer token for service-to-service calls.",
    },
}

api = Api(
    app,
    version="1.0",
    title="E-Commerce Backend API",
    description=(
        "A reference Flask backend showcasing secure API design: "
        "multi-scheme authentication, HMAC webhook verification, and clean "
        "request/response validation."
    ),
    doc="/docs",
    authorizations=authorizations,
)

status_ns = api.namespace("status", description="Service health and readiness")
webhooks_ns = api.namespace("webhooks", description="Inbound platform webhooks (HMAC verified)")
orders_ns = api.namespace("orders", description="Order export endpoints (Basic Auth)")
newsletter_ns = api.namespace("newsletter", description="Newsletter signup via OAuth providers")
operations_ns = api.namespace("operations", description="Operational webhooks and integrations")
