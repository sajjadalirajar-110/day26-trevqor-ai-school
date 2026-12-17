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
