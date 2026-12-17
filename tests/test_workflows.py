from fastapi.testclient import TestClient

from tests.conftest import auth_header, token


def test_report_workflow_approve_and_persist(client: TestClient) -> None:
    admin_token = token(client, "admin", "admin123")
    headers = auth_header(admin_token)

    started = client.post("/workflows/report", headers=headers)
    assert started.status_code == 200
    workflow_id = started.json()["id"]
    assert started.json()["status"] == "pending_approval"

    pending = client.get(f"/workflows/{workflow_id}", headers=headers)
    assert pending.status_code == 200
    assert pending.json()["status"] == "pending_approval"
    assert pending.json()["report"] is None

    approved = client.post(
        f"/workflows/{workflow_id}/approve", headers=headers
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "completed"
    assert approved.json()["report"]["report_text"].startswith(
        "Trevqor AI School Intelligence Report"
    )

    persisted = client.get(f"/workflows/{workflow_id}", headers=headers)
    assert persisted.status_code == 200
    assert persisted.json()["status"] == "completed"
    assert persisted.json()["report"] == approved.json()["report"]


def test_report_workflow_reject(client: TestClient) -> None:
    admin_token = token(client, "admin", "admin123")
    headers = auth_header(admin_token)

    started = client.post("/workflows/report", headers=headers)
    workflow_id = started.json()["id"]
    rejected = client.post(
        f"/workflows/{workflow_id}/reject", headers=headers
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    duplicate = client.post(
        f"/workflows/{workflow_id}/approve", headers=headers
    )
    assert duplicate.status_code == 409


def test_workflow_listing_and_metadata_persistence(client: TestClient) -> None:
    admin_token = token(client, "admin", "admin123")
    headers = auth_header(admin_token)

    first = client.post("/workflows/report", headers=headers)
    second = client.post("/workflows/report", headers=headers)
    assert first.status_code == 200
    assert second.status_code == 200

    listed = client.get("/workflows?limit=1", headers=headers)
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == second.json()["id"]
    assert items[0]["workflow_id"] == second.json()["id"]
    assert items[0]["requester_username"] == "admin"
    assert items[0]["requester_role"] == "admin"
    assert items[0]["status"] == "pending_approval"
    assert items[0]["approved_at"] is None
    assert items[0]["completed_at"] is None
    assert items[0]["report_text"] is None
    assert items[0]["error"] is None

    approved = client.post(
        f"/workflows/{second.json()['id']}/approve", headers=headers
    )
    assert approved.status_code == 200
    body = approved.json()
    assert body["status"] == "completed"
    assert body["approved_at"] is not None
    assert body["completed_at"] is not None
    assert body["report_text"] == body["report"]["report_text"]
    assert body["error"] is None


def test_workflow_list_requires_admin(client: TestClient) -> None:
    teacher_token = token(client, "teacher", "teacher123")
    response = client.get(
        "/workflows",
        headers=auth_header(teacher_token),
    )
    assert response.status_code == 403


def test_workflow_failure_is_persisted(
    client: TestClient,
    monkeypatch,
) -> None:
    admin_token = token(client, "admin", "admin123")
    headers = auth_header(admin_token)
    started = client.post("/workflows/report", headers=headers)
    workflow_id = started.json()["id"]

    def fail_attendance() -> dict:
        raise RuntimeError("attendance unavailable")

    monkeypatch.setattr(
        client.app.state.attendance,
        "summarize",
        fail_attendance,
    )
    failed = client.post(
        f"/workflows/{workflow_id}/approve",
        headers=headers,
    )
    assert failed.status_code == 500

    persisted = client.get(f"/workflows/{workflow_id}", headers=headers)
    assert persisted.status_code == 200
    body = persisted.json()
    assert body["status"] == "failed"
    assert body["approved_at"] is not None
    assert body["completed_at"] is None
    assert body["report_text"] is None
    assert body["error"] == "attendance unavailable"
