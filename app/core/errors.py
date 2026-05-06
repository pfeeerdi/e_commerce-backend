"""Centralised error handling for API endpoints.

The :func:`handle_endpoint_errors` decorator captures both validation and
unexpected exceptions, emits a structured log line that is safe to ship to
log aggregators, and returns a JSON response that never leaks stack traces
to the client.
"""
from __future__ import annotations

import traceback
from collections.abc import Callable
from functools import wraps

from flask import request
from flask_restx import ValidationError

from app.core.logging import fmt, logger


def _safe_payload_preview() -> str:
    """Return a short, non-sensitive preview of the request payload.

    The preview is bounded (256 chars) and skips Authorization / cookie
    headers. It exists purely to aid debugging — no secrets in, no secrets
    out.
    """
    if not request.is_json:
        return "non-json"
    try:
        body = request.get_json(silent=True) or {}
    except Exception:
        return "unparseable"
    redacted = {
        k: ("<redacted>" if k.lower() in {"password", "token", "secret", "authorization"} else v)
        for k, v in body.items()
    }
    text = repr(redacted)
    return text[:256] + ("..." if len(text) > 256 else "")


def handle_endpoint_errors(func: Callable) -> Callable:
    """Wrap a Flask-RESTX resource method with consistent error handling."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        endpoint = func.__qualname__
        try:
            return func(*args, **kwargs)
        except ValidationError as exc:
            logger.warning(
                fmt(
                    fn=endpoint,
                    error=type(exc).__name__,
                    msg=str(exc),
                    payload=_safe_payload_preview(),
                )
            )
            return {"success": False, "error": "Invalid request data"}, 400
        except PermissionError as exc:
            logger.warning(
                fmt(fn=endpoint, error=type(exc).__name__, msg=str(exc))
            )
            return {"success": False, "error": "Forbidden"}, 403
        except Exception as exc:
            tb = "|".join(traceback.format_tb(exc.__traceback__))
            logger.error(
                fmt(
                    fn=endpoint,
                    error=type(exc).__name__,
                    msg=str(exc),
                    traceback=tb,
                    payload=_safe_payload_preview(),
                )
            )
            return {"success": False, "error": "Internal server error"}, 500

    return wrapper
