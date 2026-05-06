import base64


def _basic_header(user: str, password: str) -> dict[str, str]:
    raw = f"{user}:{password}".encode()
    return {"Authorization": "Basic " + base64.b64encode(raw).decode()}


def test_orders_partners_requires_credentials(client):
    response = client.get("/orders/partners")
    assert response.status_code == 401


def test_orders_partners_rejects_wrong_password(client):
    response = client.get(
        "/orders/partners",
        headers=_basic_header("alice", "wrong"),
    )
    assert response.status_code == 401


def test_orders_partners_rejects_unknown_user(client):
    response = client.get(
        "/orders/partners",
        headers=_basic_header("eve", "anything"),
    )
    assert response.status_code == 401


def test_orders_partners_accepts_valid_credentials(client):
    response = client.get(
        "/orders/partners",
        headers=_basic_header("alice", "correct-horse"),
    )
    assert response.status_code == 200
    body = response.get_json()
    assert "partner_a" in body
    assert "partner_b" in body
