"""Static-bearer-token authentication via the ``X-Auth-Token`` header.

This is the lightest-weight scheme in the codebase. It is appropriate for
trusted server-to-server callers where mutual TLS or signed payloads are
not in scope. Tokens are loaded from the environment and compared with
:func:`hmac.compare_digest`.

Multiple named tokens can coexist, each scoped to a single environment
variable, e.g. ``RETURN_NOTIFICATION_TOKEN`` for the returns endpoint.
"""
from __future__ import annotations

import hmac
import os
from collections.abc import Callable
from functools import wraps

from flask import request

from app.core.logging import fmt, logger


def require_token(env_var: str) -> Callable:
    """Return a decorator that enforces a bearer token from ``env_var``.

    Usage::

        @require_token("RETURN_NOTIFICATION_TOKEN")
        def post(self): ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            expected = os.getenv(env_var)
            if not expected:
                logger.error(
                    fmt(fn="require_token", env_var=env_var, msg="Token env var not set")
                )
                return {"success": False, "error": "Server misconfigured"}, 500

            provided = request.headers.get("X-Auth-Token", "")
            if not hmac.compare_digest(provided.encode(), expected.encode()):
                logger.warning(
                    fmt(
                        fn="require_token",
                        env_var=env_var,
                        path=request.path,
                        msg="Invalid or missing token",
                    )
                )
                return {"success": False, "error": "Unauthorized"}, 401
            return func(*args, **kwargs)

        return wrapper

    return decorator
