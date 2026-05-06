# Security overview

This document describes the security model of the service and the
controls implemented in this repository.

## Threat model (summary)

| Asset                         | Threat                                          | Control                                                                  |
| ----------------------------- | ----------------------------------------------- | ------------------------------------------------------------------------ |
| Customer PII (addresses, email) | Unauthenticated read/write via the public API   | Per-channel authentication (Basic / HMAC / Token / OAuth)                |
| Outbound order dispatch         | Spoofed order injection                         | Basic Auth on `/orders/*`; rejected requests are logged with caller info |
| Inbound webhooks                | Forged events from a non-platform attacker      | HMAC-SHA256 on raw body; constant-time compare                           |
| Inbound webhooks                | Replay of a previously-captured legitimate call | Timestamped HMAC + freshness window (`WEBHOOK_MAX_AGE_SECONDS`)          |
| Session cookies                 | XSS / cross-origin abuse                        | `Secure`, `HttpOnly`, `SameSite=Lax` defaults                            |
| Logs                            | Credential / payload leakage                    | Authorization / token / secret keys are redacted before logging          |
| Error responses                 | Stack-trace fingerprinting                      | Tracebacks are never returned to clients                                 |
| Process integrity              | Privilege escalation in container               | Container runs as a non-root user (uid 10001)                            |

## Implemented controls

### 1. Constant-time credential comparison
All credential / digest comparisons use `hmac.compare_digest`. Even
unknown usernames do a comparison against a placeholder so the runtime
cost does not depend on which credential failed.
- `app/auth/basic_auth.py:_credential_matches`
- `app/auth/token_auth.py:require_token`
- `app/auth/hmac_verify.py:verify_hmac_sha256_b64`
- `app/auth/timestamped_hmac.py:verify_timestamped_hmac`

### 2. Replay protection
The timestamped-HMAC scheme rejects any request whose timestamp is
outside a configurable freshness window (default: 5 min). This prevents
an attacker who captured a legitimate signed request from replaying it
later.
- `app/auth/timestamped_hmac.py`

### 3. Raw-body signature verification
HMAC verification operates on `request.get_data()` — the *raw* request
bytes — never on a re-serialised JSON object. Re-serialisation would
silently introduce whitespace and key-ordering differences and cause
false verification failures (or, worse, force a maintainer to "fix" the
bug by removing the check).

### 4. Schema validation
Every request body that is consumed by business logic is validated
against a Flask-RESTX model. Unexpected fields are tolerated; missing
required fields → HTTP 400.

### 5. Defensive logging
- The structured logger (`app/core/logging.py`) renders `key=value`
  pairs that are safe to grep across an aggregator.
- The error decorator (`app/core/errors.py`) emits a *redacted* payload
  preview — keys named `password`, `token`, `secret`, `authorization`
  are replaced with `<redacted>`.
- The full traceback is logged but never returned to the client.

### 6. Secret management
All secrets are loaded from environment variables. The repo ships
`.env.example` with placeholders only; `.env` is `.gitignore`d. There
are no secrets, hostnames, or partner identifiers in source control.

### 7. Session hardening
- `Secure` (configurable for local HTTP)
- `HttpOnly`
- `SameSite=Lax`
- Random key fallback only in non-production; production requires
  `FLASK_SECRET_KEY`.

### 8. Production server discipline
The Flask development server is **never** used in production: the
README explicitly directs operators to run the WSGI app under Gunicorn
behind a TLS-terminating reverse proxy (Nginx / Caddy) that owns
rate-limiting and IP allow-listing.

### 9. OAuth-flow CSRF protection
The Apple Sign-In flow stores a per-request `state` parameter in the
session and verifies it on callback. Mismatching or missing state
returns HTTP 400 without invoking any subscription logic.

## Gaps that a real production deployment would close

This is a portfolio repository. The following items are intentionally
out of scope but documented here so reviewers know I'd think about them:

- **JWT signature verification against Apple's JWKS** — the current
  Apple verifier checks claims but trusts the upstream TLS channel for
  signature integrity. A production deployment would fetch and cache
  Apple's JWKS and verify `alg=RS256` signatures.
- **Rate limiting** — would be enforced at the reverse-proxy layer
  (Nginx `limit_req_zone`) or via Flask-Limiter.
- **WAF / IP allow-listing** — both would be applied at the reverse
  proxy in front of this service.
- **Mutual TLS** — appropriate for partner-to-service traffic that
  cannot rotate credentials cheaply.
- **Secret rotation** — the credentials cache in `basic_auth.py` is
  loaded once at process start. A rotation strategy (SIGHUP reload, or
  a brief TTL cache) would be added in production.
- **Audit log persistence** — currently writes to stdout for the
  container runtime to forward; a real deployment ships these to an
  immutable store (e.g. CloudWatch Logs with an S3 archive bucket).
