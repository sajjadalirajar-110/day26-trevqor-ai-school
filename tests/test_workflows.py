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
