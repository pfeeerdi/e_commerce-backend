"""Structured logging configuration.

A single ``logger`` is exported. Log lines follow a key=value structure that
is friendly to log aggregators (Loki, Elastic, Datadog) without requiring a
JSON formatter.

Example output::

    2026-05-07 12:34:56 INFO  app fn=verify_webhook source=platform status=ok

Use :func:`fmt` to assemble structured payloads consistently.
"""
from __future__ import annotations

import logging
import os
import sys
from typing import Any

_LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


def _build_logger() -> logging.Logger:
    log = logging.getLogger("app")
    if log.handlers:
        return log

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s %(levelname)-5s %(name)s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    log.addHandler(handler)
    log.setLevel(_LOG_LEVEL)
    log.propagate = False
    return log


logger = _build_logger()


def fmt(**fields: Any) -> str:
    """Render a key=value log payload.

    Values containing spaces are quoted. ``None`` is rendered as ``-`` to
    keep log columns aligned.
    """
    parts: list[str] = []
    for key, value in fields.items():
        if value is None:
            parts.append(f"{key}=-")
            continue
        text = str(value)
        if any(c.isspace() for c in text):
            text = '"' + text.replace('"', '\\"') + '"'
        parts.append(f"{key}={text}")
    return " ".join(parts)
