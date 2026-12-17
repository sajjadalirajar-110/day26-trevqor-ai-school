import importlib
import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings

os.environ["LLM_PROVIDER"] = "offline"

create_app = importlib.import_module("app.main").create_app


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{tmp_path / 'app.db'}",
        auth_secret_key="test-secret-key-1234567890123450",
        max_question_chars=500,
        rag_top_k=3,
        rag_min_score=0.12,
        llm_provider="offline",
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def token(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/auth/token",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth_header(token_value: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_value}"}
