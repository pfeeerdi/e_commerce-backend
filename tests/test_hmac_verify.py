import base64
import hashlib
import hmac
import json
import time

import pytest

from app.auth.hmac_verify import verify_hmac_sha256_b64
from app.auth.timestamped_hmac import verify_timestamped_hmac

SECRET = "platform-shared-secret"


def _sign(body: bytes, secret: str = SECRET) -> str:
    return base64.b64encode(
        hmac.new(secret.encode(), body, hashlib.sha256).digest()
    ).decode()


# ---------------------------------------------------------------------------
# Body-only HMAC
# ---------------------------------------------------------------------------
class TestBodyHmac:
    def test_accepts_valid_signature(self):
        body = b'{"hello":"world"}'
        assert verify_hmac_sha256_b64(body, _sign(body), SECRET) is True

    def test_rejects_modified_body(self):
        body = b'{"hello":"world"}'
        sig = _sign(body)
        tampered = body.replace(b"world", b"WORLD")
        assert verify_hmac_sha256_b64(tampered, sig, SECRET) is False

    def test_rejects_wrong_secret(self):
        body = b'{"hello":"world"}'
        assert verify_hmac_sha256_b64(body, _sign(body), "different-secret") is False

    @pytest.mark.parametrize("bad_sig", ["", "not-base64!", "AAAA"])
    def test_rejects_malformed_signature(self, bad_sig):
        assert verify_hmac_sha256_b64(b"x", bad_sig, SECRET) is False

    def test_rejects_missing_inputs(self):
        assert verify_hmac_sha256_b64(b"x", None, SECRET) is False
        assert verify_hmac_sha256_b64(b"x", "AAAA", "") is False


# ---------------------------------------------------------------------------
# End-to-end webhook route
# ---------------------------------------------------------------------------
class TestStockAlertWebhookRoute:
    def test_valid_signature_returns_200(self, client):
        body = json.dumps({"email": "u@example.com", "variant_id": "abc"}).encode()
        response = client.post(
            "/webhooks/stock_alert",
            data=body,
            content_type="application/json",
            headers={"X-Webhook-Signature": _sign(body)},
        )
        assert response.status_code == 200
        assert response.get_json() == {"success": True}

    def test_missing_signature_returns_401(self, client):
        body = json.dumps({"email": "u@example.com", "variant_id": "abc"}).encode()
        response = client.post(
            "/webhooks/stock_alert",
            data=body,
            content_type="application/json",
        )
        assert response.status_code == 401


# ---------------------------------------------------------------------------
# Timestamped HMAC
# ---------------------------------------------------------------------------
class TestTimestampedHmac:
    SUPPORT_SECRET = "support-shared-secret"

    def _sign_ts(self, ts: str, body: bytes) -> str:
        msg = ts.encode() + body
        return base64.b64encode(
            hmac.new(self.SUPPORT_SECRET.encode(), msg, hashlib.sha256).digest()
        ).decode()

    def test_accepts_fresh_signature(self):
        ts = str(int(time.time()))
        body = b'{"ticket_id":"42"}'
        sig = self._sign_ts(ts, body)
        assert verify_timestamped_hmac(body, ts, sig, self.SUPPORT_SECRET) is True

    def test_rejects_stale_signature(self):
        ts = str(int(time.time()) - 10_000)  # way outside the freshness window
        body = b'{"ticket_id":"42"}'
        sig = self._sign_ts(ts, body)
        assert verify_timestamped_hmac(body, ts, sig, self.SUPPORT_SECRET) is False

    def test_rejects_tampered_body(self):
        ts = str(int(time.time()))
        body = b'{"ticket_id":"42"}'
        sig = self._sign_ts(ts, body)
        assert verify_timestamped_hmac(b'{"ticket_id":"99"}', ts, sig, self.SUPPORT_SECRET) is False
