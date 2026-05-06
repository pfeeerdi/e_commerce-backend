"""Partner registry for outbound order placement.

Real implementations would translate the validated payload into the
partner's protocol (REST, SOAP, SFTP CSV drop, etc.). For this portfolio
repo we provide stub handlers that simply log the would-be call.

The :data:`PARTNER_REGISTRY` mapping is the single extension point: adding
a new partner is one line plus a handler function — no new route file,
no copy-pasted decorators, no auth boilerplate to repeat.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from flask_restx import Model

from app.api.orders.models import generic_order_model, priced_order_model
from app.core.logging import fmt, logger


@dataclass(frozen=True)
class PartnerHandler:
    model: Model
    place_order: Callable[[dict[str, Any]], None]
    description: str


def _stub_place_order(partner: str) -> Callable[[dict[str, Any]], None]:
    """Return a stub placement function that logs the call without side effects."""

    def _placer(payload: dict[str, Any]) -> None:
        logger.info(
            fmt(
                fn="orders.place_order",
                partner=partner,
                order_number=payload.get("number"),
                items=len(payload.get("line_items") or []),
                msg="stub: would dispatch to partner system",
            )
        )

    return _placer


PARTNER_REGISTRY: dict[str, PartnerHandler] = {
    "partner_a": PartnerHandler(
        model=generic_order_model,
        place_order=_stub_place_order("partner_a"),
        description="Example partner using the generic order shape.",
    ),
    "partner_b": PartnerHandler(
        model=priced_order_model,
        place_order=_stub_place_order("partner_b"),
        description="Example partner requiring explicit per-line pricing.",
    ),
}


class UnknownPartnerError(LookupError):
    """Raised when a request targets an unregistered partner."""


def get_handler(partner_id: str) -> PartnerHandler:
    try:
        return PARTNER_REGISTRY[partner_id]
    except KeyError as exc:
        raise UnknownPartnerError(partner_id) from exc
