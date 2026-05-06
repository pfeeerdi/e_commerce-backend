"""Application entry point.

Exposes the WSGI ``app`` for production servers (gunicorn / uwsgi) and a
``__main__`` block for local development.
"""
from __future__ import annotations

import os

from app import app
from app.core.logging import logger

if __name__ == "__main__":
    debug = os.getenv("APP_ENV", "development") == "development"
    port = int(os.getenv("PORT", "5000"))
    logger.info("Starting development server on port %s (debug=%s)", port, debug)
    app.run(debug=debug, port=port)
