from fastapi.testclient import TestClient

from tests.conftest import auth_header, token


def test_rag_answer_sources_and_validation(client: TestClient) -> None:
    admin_token = token(client, "admin", "admin123")
    headers = auth_header(admin_token)

    response = client.post(
        "/ask",
        headers=headers,
        json={"question": "How are absences recorded?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "attendance-policy.md" in body["answer"]
    assert body["sources"]
    assert body["sources"][0]["source"] == "attendance-policy.md"
    assert body["score"] > 0

    empty_response = client.post(
        "/ask", headers=headers, json={"question": ""}
    )
    assert empty_response.status_code == 422
    assert client.post(
        "/ask", headers=headers, json={"question": "x" * 501}
    ).status_code == 422


def test_rag_fallback(client: TestClient) -> None:
    teacher_token = token(client, "teacher", "teacher123")
    response = client.post(
        "/ask",
        headers=auth_header(teacher_token),
        json={"question": "quantum nebula"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "do not have enough grounded evidence" in body["answer"]
    assert body["sources"] == []
    assert body["score"] == 0.0
