# Architecture

## High-level

```
┌────────────────────┐         ┌──────────────────────────────┐
│   E-com platform   │  HMAC   │                              │
│   (storefront)     ├────────►│                              │
└────────────────────┘         │                              │
                               │                              │
┌────────────────────┐  HMAC   │      e-commerce-backend      │      ┌──────────────────┐
│  Support platform  ├────────►│      (Flask + Flask-RESTX)   ├─────►│ Logistics / 3PL  │
└────────────────────┘         │                              │      │ partners (HTTP / │
                               │   ┌──────────────────────┐   │      │ SFTP / etc.)     │
┌────────────────────┐  Basic  │   │  auth/  (HMAC, Basic │   │      └──────────────────┘
│  Order management  ├────────►│   │   auth, token, OAuth)│   │
│  system            │         │   ├──────────────────────┤   │      ┌──────────────────┐
└────────────────────┘         │   │  api/   (orders,     ├───┼─────►│ Email-marketing  │
                               │   │   webhooks, ops, …)  │   │      │ platform         │
┌────────────────────┐  OAuth  │   ├──────────────────────┤   │      └──────────────────┘
│  Google / Apple    ├────────►│   │  core/  (config,     │   │
│  OAuth providers   │         │   │   logging, errors)   │   │
└────────────────────┘         │   └──────────────────────┘   │
                               └──────────────────────────────┘
```

The service is the trust boundary between several external counterparties
that all hold sensitive PII (orders, customer addresses, support tickets).
Each inbound channel is authenticated by a different scheme that matches
the threat model of that channel.

## Authentication matrix

| Caller / channel              | Scheme                  | Module                      | Defence-in-depth                                                                 |
| ----------------------------- | ----------------------- | --------------------------- | -------------------------------------------------------------------------------- |
| Order management system       | HTTP Basic Auth         | `app/auth/basic_auth.py`    | Per-partner credentials, constant-time compare, no error-message disclosure      |
| E-commerce platform webhooks  | HMAC-SHA256 (body)      | `app/auth/hmac_verify.py`   | Constant-time compare, raw-body verification (no JSON re-serialisation)          |
| Support platform webhooks     | HMAC-SHA256 (ts + body) | `app/auth/timestamped_hmac` | Replay-resistant via freshness window (`WEBHOOK_MAX_AGE_SECONDS`)                |
| Internal automations          | Static bearer token     | `app/auth/token_auth.py`    | One env-var per token (least privilege), constant-time compare                   |
| End-user newsletter sign-up   | OAuth2 / Apple ID-token | `app/auth/oauth.py`         | Provider-side MFA, state-parameter CSRF defence, JWT claim validation            |

## Why a partner registry instead of one route per partner?

The original codebase had ~20 near-identical routes — one per business
partner — each duplicating auth, validation, and error-handling boilerplate.
This repo consolidates them into a single parameterised route backed by a
`PARTNER_REGISTRY` mapping. Adding a new partner is now a single registry
entry plus a handler function.

Trade-offs:

- ✅ One source of truth for auth + validation + error handling
- ✅ Adding a partner does not touch the routing layer
- ✅ Partners with custom request shapes can register their own model
- ⚠️ Per-partner OpenAPI documentation is less granular — handled by
  `GET /orders/partners` which lists registered partners

## Request lifecycle

```
HTTP request
    │
    ▼
┌───────────────────┐
│ Flask routing     │  → unknown route → 404
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ Auth decorator    │  → fail → 401 / 403  (logged with safe context)
└─────────┬─────────┘
          │ (auth ok)
          ▼
┌───────────────────┐
│ Schema validation │  → fail → 400        (caught by handle_endpoint_errors)
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ Business logic    │  → unhandled exc → 500 (no traceback leakage)
└─────────┬─────────┘
          │
          ▼
   200 / domain-specific response
```

Every layer logs structured key=value lines via `app.core.logging.fmt(...)`,
so a single `grep fn=verify_webhook` or `grep msg="HMAC verification failed"`
across the aggregator answers any operational question.

## Error handling

The `@handle_endpoint_errors` decorator (`app/core/errors.py`) provides
the last line of defence:

- `flask_restx.ValidationError` → HTTP 400 with a generic message
- `PermissionError`             → HTTP 403
- Anything else                 → HTTP 500 with `"Internal server error"`

The full traceback and a redacted preview of the request payload are
written to the log, but **never** to the response body. This prevents
information leakage that could help an attacker fingerprint the stack.
