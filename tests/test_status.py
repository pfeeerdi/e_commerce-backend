def test_status_returns_ok(client):
    response = client.get("/status/")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_info_exposes_no_sensitive_fields(client):
    response = client.get("/status/info")
    assert response.status_code == 200
    data = response.get_json()
    assert set(data.keys()) == {"service", "python", "environment"}
