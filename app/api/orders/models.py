"""Request schemas for the orders namespace.

Two example shapes are exposed:

- :data:`generic_order_model`  - the lowest common denominator across
  partners (number, line items, shipping address).
- :data:`priced_order_model`   - extends the generic shape with a per-line
  cost field, used by partners that require explicit cost transmission.

In a real deployment, additional partner-specific shapes can extend
``generic_order_model`` via Flask-RESTX's ``inherit`` mechanism.
"""
from __future__ import annotations

from flask_restx import fields

from app.core.config import api

shipping_address_model = api.model(
    "ShippingAddress",
    {
        "first_name": fields.String(required=True),
        "last_name": fields.String(required=True),
        "address1": fields.String(required=True),
        "address2": fields.String(required=False),
        "phone": fields.String(required=True),
        "city": fields.String(required=True),
        "zip": fields.String(required=True),
        "country": fields.String(required=True),
        "country_code": fields.String(required=True, description="ISO-3166 alpha-2"),
        "company": fields.String(required=False),
    },
)

line_item_model = api.model(
    "LineItem",
    {
        "sku": fields.String(required=True),
        "quantity": fields.Integer(required=True, min=1),
    },
)

priced_line_item_model = api.inherit(
    "PricedLineItem",
    line_item_model,
    {
        "unit_price": fields.Float(required=True, description="Price per unit, decimal."),
    },
)

generic_order_model = api.model(
    "GenericOrder",
    {
        "number": fields.String(required=True, description="Order number / external ID"),
        "email": fields.String(required=False),
        "line_items": fields.List(fields.Nested(line_item_model), required=True),
        "shipping_address": fields.Nested(shipping_address_model, required=True),
        "tags": fields.List(fields.String, required=False),
    },
)

priced_order_model = api.model(
    "PricedOrder",
    {
        "number": fields.String(required=True),
        "email": fields.String(required=False),
        "line_items": fields.List(fields.Nested(priced_line_item_model), required=True),
        "shipping_address": fields.Nested(shipping_address_model, required=True),
        "tags": fields.List(fields.String, required=False),
    },
)
