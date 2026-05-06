"""Schemas for inbound webhook payloads."""
from __future__ import annotations

from flask_restx import fields

from app.core.config import api

stock_alert_model = api.model(
    "StockAlert",
    {
        "email": fields.String(required=True, description="Subscriber email"),
        "variant_id": fields.String(required=True, description="Out-of-stock variant"),
        "tags": fields.List(fields.String, required=False),
    },
)
