"""Generic HMAC-SHA256 webhook verification.

This module verifies the common "platform sends a base64-encoded
HMAC-SHA256 of the raw request body" scheme. Many e-commerce platforms
deliver the digest in a header such as ``X-Webhook-Signature`` or a
platform-prefixed equivalent.

The verifier is deliberately platform-agnostic: callers pass the raw
request bytes, the signature header and the shared secret. The function
returns a boolean and never raises.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
from collections.abc import Callable
from functools import wraps

from flask import request

from app.core.logging import fmt, logger


def verify_hmac_sha256_b64(body: bytes, signature_b64: str | None, secret: str) -> bool:
    """Verify a base64 HMAC-SHA256 signature against a raw body.

    All comparisons are constant-time. ``False`` is returned on any error,
    including missing inputs, padding errors, or mismatched digests.
    """
    if not signature_b64 or not secret:
        return False
    try:
        expected = hmac.new(
            key=secret.encode("utf-8"),
            msg=body,
            digestmod=hashlib.sha256,
        ).digest()
        provided = base64.b64decode(signature_b64, validate=True)
    except (ValueError, TypeError, binascii.Error):
        return False
    return hmac.compare_digest(expected, provided)


def require_platform_hmac(secret_env: str, header: str = "X-Webhook-Signature") -> Callable:
    """Decorator: enforce an HMAC-SHA256 webhook signature.

    Args:
        secret_env: Environment variable holding the shared secret.
        header:     Header carrying the base64-encoded signature.
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            secret = os.getenv(secret_env)
            if not secret:
                logger.error(
                    fmt(fn="require_platform_hmac", env_var=secret_env, msg="Secret not configured")
                )
                return {"success": False, "error": "Server misconfigured"}, 500

            body = request.get_data() or b""
            signature = request.headers.get(header)
            if not verify_hmac_sha256_b64(body, signature, secret):
                logger.warning(
                    fmt(
                        fn="require_platform_hmac",
                        path=request.path,
                        header=header,
                        signature_present=bool(signature),
                        msg="HMAC verification failed",
                    )
                )
                return {"success": False, "error": "Invalid signature"}, 401
            return func(*args, **kwargs)

        return wrapper

    return decorator
