"""HTTP Basic Authentication with multiple, environment-driven credentials.

Each calling partner has its own ``USER`` / ``PASS`` pair declared in the
environment, e.g.::

    BASIC_AUTH_USERS=partner_a:secret_a,partner_b:secret_b

Credentials are loaded once at process start. Comparisons use
:func:`hmac.compare_digest` to avoid leaking timing information.
"""
from __future__ import annotations

import hmac
import os
from collections.abc import Callable, Mapping
from functools import wraps

from flask import Response, request

from app.core.logging import fmt, logger


def _load_credentials() -> Mapping[str, str]:
    raw = os.getenv("BASIC_AUTH_USERS", "").strip()
    if not raw:
        return {}
    creds: dict[str, str] = {}
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry or ":" not in entry:
            continue
        user, _, password = entry.partition(":")
        if user and password:
            creds[user] = password
    return creds


_CREDENTIALS: Mapping[str, str] = _load_credentials()


def _credential_matches(username: str, password: str) -> bool:
    """Constant-time credential check.

    The comparison is performed against a placeholder for unknown users so
    that the runtime cost does not depend on whether the user exists.
    """
    expected = _CREDENTIALS.get(username, "")
    user_ok = username in _CREDENTIALS
    pwd_ok = hmac.compare_digest(expected.encode(), password.encode())
    return user_ok and pwd_ok


def _challenge() -> Response:
    return Response(
        "Authentication required.",
        status=401,
        headers={"WWW-Authenticate": 'Basic realm="API"'},
    )


def require_basic_auth(func: Callable) -> Callable:
    """Decorator: enforce HTTP Basic Auth on a Flask-RESTX resource method."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        auth = request.authorization
        if auth is None or not _credential_matches(auth.username or "", auth.password or ""):
            logger.warning(
                fmt(
                    fn="require_basic_auth",
                    path=request.path,
                    user=(auth.username if auth else None),
                    msg="Basic auth failed",
                )
            )
            return _challenge()
        return func(*args, **kwargs)

    return wrapper
