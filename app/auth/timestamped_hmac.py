"""Timestamped HMAC verification (replay-resistant).

Some platforms sign ``timestamp || body`` rather than the body alone, and
additionally enforce a freshness window so that captured signatures
cannot be replayed indefinitely.

This module implements that scheme:

1. Recompute ``HMAC_SHA256(secret, timestamp + body)``.
2. Constant-time compare against the supplied signature.
3. Reject signatures whose timestamp is older than ``MAX_AGE_SECONDS``.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from collections.abc import Callable
from functools import wraps

from flask import request

from app.core.logging import fmt, logger

MAX_AGE_SECONDS = int(os.getenv("WEBHOOK_MAX_AGE_SECONDS", "300"))


def verify_timestamped_hmac(
    body: bytes,
    timestamp: str | None,
    signature_b64: str | None,
    secret: str,
    max_age_seconds: int = MAX_AGE_SECONDS,
) -> bool:
    """Verify a timestamped HMAC signature.

    Returns ``False`` for any malformed input, a stale timestamp, or a
    digest mismatch. All comparisons are constant-time.
    """
    if not timestamp or not signature_b64 or not secret:
        return False

    # Freshness window — defends against replay of old captured requests.
    try:
        ts_int = _parse_timestamp(timestamp)
    except ValueError:
        return False
    if abs(time.time() - ts_int) > max_age_seconds:
        return False

    message = timestamp.encode("utf-8") + body
    expected = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).digest()
    try:
        provided = base64.b64decode(signature_b64, validate=True)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(expected, provided)


def _parse_timestamp(value: str) -> float:
    """Accept either Unix epoch (``"1700000000"``) or ISO-8601 strings."""
    try:
        return float(value)
    except ValueError:
        pass
    # Best-effort ISO-8601 parsing without pulling in extra deps.
    from datetime import datetime

    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError as exc:  # pragma: no cover
        raise ValueError(f"Unrecognised timestamp format: {value!r}") from exc


def require_timestamped_hmac(
    secret_env: str,
    signature_header: str = "X-Webhook-Signature",
    timestamp_header: str = "X-Webhook-Signature-Timestamp",
) -> Callable:
    """Decorator: enforce a timestamped HMAC webhook signature."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            secret = os.getenv(secret_env)
            if not secret:
                logger.error(
                    fmt(
                        fn="require_timestamped_hmac",
                        env_var=secret_env,
                        msg="Secret not configured",
                    )
                )
                return {"success": False, "error": "Server misconfigured"}, 500

            body = request.get_data() or b""
            sig = request.headers.get(signature_header)
            ts = request.headers.get(timestamp_header)

            if not verify_timestamped_hmac(body, ts, sig, secret):
                logger.warning(
                    fmt(
                        fn="require_timestamped_hmac",
                        path=request.path,
                        signature_present=bool(sig),
                        timestamp_present=bool(ts),
                        msg="Timestamped HMAC verification failed",
                    )
                )
                return {"success": False, "error": "Invalid signature"}, 401
            return func(*args, **kwargs)

        return wrapper

    return decorator
