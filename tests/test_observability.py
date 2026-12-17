import logging

from fastapi.testclient import TestClient

from tests.conftest import auth_header, token


def test_request_id_and_safe_logging(
    client: TestClient, caplog
) -> None:
    response = client.get("/history")
    assert response.status_code == 401
    request_id = response.headers["X-Request-ID"]
    assert request_id
    assert response.json()["error"]["request_id"] == request_id

    with caplog.at_level(logging.INFO, logger="app.request"):
        admin_token = token(client, "admin", "admin123")
        client.get("/admin/stats", headers=auth_header(admin_token))
        client.get("/health", params={"api_key": "sk-full-api-key-secret"})
        client.post(
            "/auth/token",
            json={"username": "admin", "password": "wrong-password"},
        )
    assert admin_token not in caplog.text
    assert "wrong-password" not in caplog.text
    assert "sk-full-api-key-secret" not in caplog.text
