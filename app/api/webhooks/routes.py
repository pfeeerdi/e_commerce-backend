"""Inbound webhook endpoints, all guarded by HMAC signature verification.

Two schemes are demonstrated:

- :class:`StockAlertWebhook`     - body-only HMAC.
- :class:`SupportTicketWebhook`  - timestamped HMAC (replay-resistant).

Both endpoints respond with HTTP 200 on success and HTTP 401 on a bad
signature. The signature check is centralised in the auth decorators so
the route bodies stay focused on business logic.
"""
from __future__ import annotations

from flask import request
from flask_restx import Resource

from app.api.webhooks.models import stock_alert_model
from app.auth.hmac_verify import require_platform_hmac
from app.auth.timestamped_hmac import require_timestamped_hmac
from app.core.config import api, webhooks_ns
from app.core.errors import handle_endpoint_errors
from app.core.logging import fmt, logger


@webhooks_ns.route("/stock_alert")
class StockAlertWebhook(Resource):
    @api.doc(
        description=(
            "Stock-alert webhook from the e-commerce platform. The platform "
            "signs the raw request body with HMAC-SHA256 and sends the "
            "base64 digest in ``X-Webhook-Signature``."
        ),
        responses={200: "Accepted", 401: "Invalid signature"},
    )
    @api.expect(stock_alert_model)
    @require_platform_hmac(secret_env="PLATFORM_WEBHOOK_SECRET", header="X-Webhook-Signature")
    @handle_endpoint_errors
    def post(self):
        payload = request.get_json(silent=True) or {}
        logger.info(
            fmt(
                fn="webhooks.stock_alert",
                email=payload.get("email"),
                variant_id=payload.get("variant_id"),
                msg="Stock alert received",
            )
        )
        return {"success": True}, 200


@webhooks_ns.route("/support_ticket")
class SupportTicketWebhook(Resource):
    @api.doc(
        description=(
            "Support-platform webhook with replay-resistant signing: the "
            "platform signs ``timestamp || body`` and we additionally "
            "reject any signature older than the freshness window."
        ),
        responses={200: "Accepted", 401: "Invalid signature"},
    )
    @require_timestamped_hmac(
        secret_env="SUPPORT_WEBHOOK_SECRET",
        signature_header="X-Webhook-Signature",
        timestamp_header="X-Webhook-Signature-Timestamp",
    )
    @handle_endpoint_errors
    def post(self):
        payload = request.get_json(silent=True) or {}
        logger.info(
            fmt(
                fn="webhooks.support_ticket",
                ticket_id=payload.get("ticket_id"),
                msg="Support ticket event received",
            )
        )
        return {"success": True}, 200
