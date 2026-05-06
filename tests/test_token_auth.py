import json


def test_return_notification_requires_token(client):
    response = client.post(
        "/operations/return_notification",
        data=json.dumps({"order_number": "1", "items": [{"sku": "a", "quantity": 1}]}),
        content_type="application/json",
    )
    assert response.status_code == 401


def test_return_notification_rejects_wrong_token(client):
    response = client.post(
        "/operations/return_notification",
        data=json.dumps({"order_number": "1", "items": [{"sku": "a", "quantity": 1}]}),
        content_type="application/json",
        headers={"X-Auth-Token": "wrong"},
    )
    assert response.status_code == 401


def test_return_notification_accepts_valid_token(client):
    response = client.post(
        "/operations/return_notification",
        data=json.dumps({"order_number": "1", "items": [{"sku": "a", "quantity": 1}]}),
        content_type="application/json",
        headers={"X-Auth-Token": "static-bearer-token"},
    )
    assert response.status_code == 200
    assert response.get_json() == {"success": True}
