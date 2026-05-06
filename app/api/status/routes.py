"""Service health and readiness endpoints."""
from __future__ import annotations

import os
import platform

from flask_restx import Resource

from app.core.config import api, status_ns


@status_ns.route("/")
class Status(Resource):
    @api.doc(description="Liveness probe. Returns 200 as long as the process is up.")
    def get(self):
        return {"status": "ok"}, 200


@status_ns.route("/info")
class Info(Resource):
    @api.doc(description="Non-sensitive runtime info. Useful for smoke-testing deploys.")
    def get(self):
        return {
            "service": "e-commerce-backend",
            "python": platform.python_version(),
            "environment": os.getenv("APP_ENV", "development"),
        }, 200
