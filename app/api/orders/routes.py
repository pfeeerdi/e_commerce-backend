"""Outbound order dispatch endpoints.

A single parameterised route replaces what would otherwise be one route per
partner. The partner is resolved against :data:`PARTNER_REGISTRY`, the
payload is validated, and the partner-specific handler is invoked.

All endpoints require HTTP Basic Auth.
"""
from __future__ import annotations

from flask import request
from flask_restx import Resource

from app.api.orders.handlers import PARTNER_REGISTRY, UnknownPartnerError, get_handler
from app.api.orders.models import generic_order_model
from app.auth.basic_auth import require_basic_auth
from app.core.config import api, orders_ns
from app.core.errors import handle_endpoint_errors


@orders_ns.route("/partners")
class ListPartners(Resource):
    @api.doc(
        description="List the partners that this service can dispatch orders to.",
        security="basic",
    )
    @require_basic_auth
    def get(self):
        return {
            partner_id: handler.description
            for partner_id, handler in PARTNER_REGISTRY.items()
        }, 200


@orders_ns.route("/<string:partner_id>")
@orders_ns.param("partner_id", "Identifier of the registered partner")
class PlacePartnerOrder(Resource):
    @api.doc(
        description=(
            "Dispatch an order to a partner. The request body shape is "
            "validated against the partner-specific model registered in "
            "the partner registry."
        ),
        responses={
            200: "Order accepted",
            400: "Invalid payload",
            401: "Authentication required",
            404: "Unknown partner",
            500: "Internal server error",
        },
        security="basic",
    )
    @api.expect(generic_order_model)
    @require_basic_auth
    @handle_endpoint_errors
    def post(self, partner_id: str):
        try:
            handler = get_handler(partner_id)
        except UnknownPartnerError:
            return {"success": False, "error": f"Unknown partner: {partner_id}"}, 404

        payload = request.get_json(silent=True) or {}
        handler.place_order(payload)
        return {"success": True, "partner": partner_id}, 200
