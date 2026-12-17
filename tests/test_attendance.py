from fastapi.testclient import TestClient

from tests.conftest import auth_header, token


def test_attendance_summary_and_role(client: TestClient) -> None:
    assert client.get("/attendance/summary").status_code == 401

    teacher_token = token(client, "teacher", "teacher123")
    response = client.get(
        "/attendance/summary", headers=auth_header(teacher_token)
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total_students"] == 5
    assert body["average_attendance_percent"] == 92.0
    assert body["below_threshold_count"] == 2
    assert [student["name"] for student in body["below_threshold_students"]] == [
        "Ali Raza",
        "Omar Farooq",
    ]
