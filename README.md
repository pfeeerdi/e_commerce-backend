# e-commerce-backend

A reference Flask backend that demonstrates **secure API design** for an
e-commerce orchestration service: it sits between an online store, support
tooling, OAuth providers and downstream logistics partners.

The repo is intentionally compact and well-documented — it exists to show
how I structure backend services, reason about authentication, and verify
inbound traffic from third-party platforms.

> **Note**
> This is a clean, anonymised distillation of patterns I have shipped to
> production, not a working integration with any specific vendor.

---

## Why this repo exists

Most "Flask example" repos demonstrate one auth scheme on toy endpoints.
A real e-commerce backend has to authenticate **multiple kinds** of caller
— each with a different threat model:

- The order-management system pushing checkouts to the service
- Webhooks fired by the e-commerce platform itself
- Webhooks fired by the support platform
- Static-token callers from internal automations
- End-users completing OAuth flows for newsletter sign-up

This repo implements all five, in clean, testable modules.

---

## Highlights

### Security
- **HMAC-SHA256 webhook verification** on raw request bytes
  (`app/auth/hmac_verify.py`)
- **Timestamped HMAC** with a configurable freshness window — defeats
  replay of captured signatures (`app/auth/timestamped_hmac.py`)
- **Constant-time** credential and digest comparisons everywhere
  (`hmac.compare_digest`)
- **OAuth2** (Google) + **Sign in with Apple** id_token validation with
  CSRF-resistant `state` parameter handling (`app/auth/oauth.py`)
- **Per-partner Basic Auth** loaded from a single env-var, with no
  user-existence side-channel (`app/auth/basic_auth.py`)
- **Static service tokens** with one env-var per token, scoped by
  decorator (`app/auth/token_auth.py`)
- **Hardened sessions**: `Secure`, `HttpOnly`, `SameSite=Lax`
- **Redaction-aware error handler** that never leaks tracebacks or
  secret-bearing fields to clients (`app/core/errors.py`)

### Backend craftsmanship
- Clean Flask + Flask-RESTX layout, one namespace per concern
- A **partner registry** that replaces ~20 near-identical vendor routes
  in the original codebase with a single parameterised endpoint
- Schema validation on every endpoint that touches the request body
- Structured `key=value` logging that is friendly to log aggregators
- Type-annotated public APIs throughout
- 21 focused tests covering the security primitives end-to-end

---

## Project structure

```
e-commerce-backend/
├── app/
│   ├── __init__.py              # Wires the Flask app + registers routes
│   ├── core/
│   │   ├── config.py            # Flask app, RESTX api, namespaces
│   │   ├── logging.py           # Structured logger + key=value formatter
│   │   └── errors.py            # @handle_endpoint_errors (redaction-aware)
│   ├── auth/
│   │   ├── basic_auth.py        # HTTP Basic Auth, multi-credential
│   │   ├── token_auth.py        # Static bearer token (X-Auth-Token)
│   │   ├── hmac_verify.py       # HMAC-SHA256 of raw body
│   │   ├── timestamped_hmac.py  # HMAC of (timestamp || body) + freshness
│   │   └── oauth.py             # Google OAuth2 + Apple id_token validation
│   └── api/
│       ├── status/              # Health + non-sensitive runtime info
│       ├── orders/              # Outbound order dispatch (Basic Auth)
│       ├── webhooks/            # Inbound platform webhooks (HMAC verified)
│       ├── operations/          # Static-token internal callers
│       └── newsletter/          # Google + Apple OAuth signup
├── tests/                       # 21 tests; auth + signature primitives
├── docs/
│   ├── ARCHITECTURE.md          # Diagrams + auth matrix + request lifecycle
│   └── SECURITY.md              # Threat model + controls + known gaps
├── server.py                    # WSGI entry point (dev only — see below)
├── pyproject.toml               # ruff + pytest configuration
├── requirements.txt             # Runtime dependencies
├── requirements-dev.txt         # + test/lint deps
└── .env.example                 # Documented env-var reference
```

---

## Endpoints

| Method | Path                              | Auth                  | Notes                                            |
| ------ | --------------------------------- | --------------------- | ------------------------------------------------ |
| GET    | `/status/`                        | —                     | Liveness probe                                   |
| GET    | `/status/info`                    | —                     | Non-sensitive runtime info                       |
| GET    | `/orders/partners`                | Basic Auth            | List registered partners                         |
| POST   | `/orders/<partner_id>`            | Basic Auth            | Dispatch an order to the named partner           |
| POST   | `/webhooks/stock_alert`           | HMAC-SHA256 (body)    | E-com platform "back in stock" notifications     |
| POST   | `/webhooks/support_ticket`        | HMAC + timestamp      | Support-platform ticket events (replay-resistant) |
| POST   | `/operations/return_notification` | Static `X-Auth-Token` | Inbound return notifications from logistics      |
| GET    | `/newsletter/google/start`        | —                     | Begin Google OAuth2 consent                      |
| GET    | `/newsletter/google/callback`     | OAuth callback        | Receives Google response, subscribes user        |
| GET    | `/newsletter/apple/start`         | —                     | Begin Sign-in-with-Apple                         |
| POST   | `/newsletter/apple/callback`      | id_token + state      | Validates Apple id_token, subscribes user        |
| GET    | `/docs`                           | —                     | Swagger UI for the full surface                  |

---

## Running locally

```bash
git clone <this-repo> && cd e-commerce-backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env             # then fill in any values you actually need
python server.py                 # → http://localhost:5000/docs
```

> ### ⚠️ Do not run `python server.py` in production
>
> `server.py` starts Flask's built-in development server, which is
> single-threaded and not hardened for the open internet. For any
> deployment beyond local development, run the WSGI app behind a
> production server such as **Gunicorn**:
>
> ```bash
> pip install gunicorn
> gunicorn --bind 0.0.0.0:5000 --workers 2 --threads 4 server:app
> ```
>
> Front Gunicorn with a reverse proxy (Nginx, Caddy, …) that terminates
> TLS and enforces rate-limiting / IP allow-listing.

### A worked example: signing a webhook by hand

```bash
# 1. Set the same secret the server expects
export PLATFORM_WEBHOOK_SECRET="platform-shared-secret"

# 2. Compute the signature
BODY='{"email":"u@example.com","variant_id":"abc","tags":[]}'
SIG=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac "$PLATFORM_WEBHOOK_SECRET" -binary | base64)

# 3. Send it
curl -i -X POST http://localhost:5000/webhooks/stock_alert \
    -H "Content-Type: application/json" \
    -H "X-Webhook-Signature: $SIG" \
    -d "$BODY"
# → HTTP/1.1 200 OK   {"success": true}
```

Strip the signature header (or modify a single byte of the body) and the
same call returns `401 Unauthorized`. The full round-trip is exercised
in `tests/test_hmac_verify.py`.

---

## Testing

```bash
pytest                           # 21 tests, < 1 s
ruff check .                     # static analysis
```

The test suite is deliberately security-flavoured: each auth primitive is
covered both at the function level (constant-time compare, replay
rejection, malformed-input handling) and end-to-end against the real
Flask app via the test client.

---

## Tech stack

| Concern                  | Choice                                       |
| ------------------------ | -------------------------------------------- |
| Web framework            | Flask 3 + Flask-RESTX (auto-generated docs)  |
| OAuth client             | `requests-oauthlib`                          |
| Logging                  | Stdlib `logging` + structured `key=value`    |
| Testing                  | `pytest`                                     |
| Static analysis          | `ruff` (lint + format)                       |
| Production server        | Run via Gunicorn behind a reverse proxy      |

---

## Further reading

- **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** — high-level
  diagrams, the per-channel authentication matrix, and the request
  lifecycle across decorators.
- **[`docs/SECURITY.md`](docs/SECURITY.md)** — threat model, an itemised
  list of implemented controls, and the known gaps a real production
  deployment would close (JWKS verification, rate limiting, mTLS,
  secret rotation, audit-log persistence).

---

## License

MIT — see `LICENSE`.
