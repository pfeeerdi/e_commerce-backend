"""Authentication & request-verification primitives.

Each module here implements a single, well-defined scheme:

- :mod:`basic_auth`        - HTTP Basic Authentication (multi-credential).
- :mod:`token_auth`        - Static bearer token via ``X-Auth-Token`` header.
- :mod:`hmac_verify`       - Generic HMAC-SHA256 webhook verification.
- :mod:`timestamped_hmac`  - Timestamped HMAC scheme (replay-resistant).
- :mod:`oauth`             - OAuth2 helpers (Google) + Apple ID-token validation.
"""
