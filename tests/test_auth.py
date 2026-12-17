from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from tests.conftest import auth_header, token


def test_auth_and_rbac(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/history").status_code == 401

    teacher_token = token(client, "teacher", "teacher123")
    assert client.get(
        "/attendance/summary", headers=auth_header(teacher_token)
    ).status_code == 200

    teacher_stats = client.get(
        "/admin/stats", headers=auth_header(teacher_token)
    )
    assert teacher_stats.status_code == 403

    admin_token = token(client, "admin", "admin123")
    admin_stats = client.get(
        "/admin/stats", headers=auth_header(admin_token)
    )
    assert admin_stats.status_code == 200
    assert admin_stats.json() == {
        "users": 2,
        "qa_records": 0,
        "workflows": 0,
    }


def test_invalid_and_expired_jwt_returns_401(client: TestClient) -> None:
    expired = jwt.encode(
        {
            "sub": "admin",
            "role": "admin",
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        "test-secret-key-1234567890123450",
        algorithm="HS256",
    )

    for token_value in ("not-a-valid-jwt", expired):
        response = client.get(
            "/history",
            headers=auth_header(token_value),
        )
        assert response.status_code == 401
