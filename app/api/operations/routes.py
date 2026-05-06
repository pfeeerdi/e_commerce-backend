"""Operational endpoints used by internal automations.

These illustrate the lighter-weight token-based scheme appropriate for
trusted server-to-server callers operating behind an authenticated
network perimeter.
"""
from __future__ import annotations

from flask import request
from flask_restx import Resource, fields

from app.auth.token_auth import require_token
from app.core.config import api, operations_ns
from app.core.errors import handle_endpoint_errors
from app.core.logging import fmt, logger

return_notification_model = api.model(
    "ReturnNotification",
    {
        "order_number": fields.String(required=True),
        "tracking_number": fields.String(required=False),
        "items": fields.List(
            fields.Nested(
                api.model(
                    "ReturnedItem",
                    {
                        "sku": fields.String(required=True),
                        "quantity": fields.Integer(required=True, min=1),
                    },
                )
            ),
            required=True,
        ),
    },
)


@operations_ns.route("/return_notification")
class ReturnNotification(Resource):
    @api.doc(
        description=(
            "Inbound return notification from a logistics partner. "
            "Authenticated with a static bearer token in ``X-Auth-Token``."
        ),
        responses={
            200: "Accepted",
            401: "Missing or invalid token",
            500: "Internal server error",
        },
        security="token",
    )
    @api.expect(return_notification_model)
    @require_token("RETURN_NOTIFICATION_TOKEN")
    @handle_endpoint_errors
    def post(self):
        payload = request.get_json(silent=True) or {}
        logger.info(
            fmt(
                fn="operations.return_notification",
                order_number=payload.get("order_number"),
                items=len(payload.get("items") or []),
                msg="Return notification received",
            )
        )
        return {"success": True}, 200
