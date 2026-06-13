from __future__ import annotations

import os
from typing import Any

import pytest
from fastapi.testclient import TestClient

from echomind.api.app import app, get_runtime

TEST_API_KEY = "test-key"
ENV_KEY = "ECHOMIND_API_KEY"


class StubRuntime:
    async def start_session(self, child_id: str) -> str:
        return "test-session-001"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def override_runtime() -> Any:
    app.dependency_overrides[get_runtime] = lambda: StubRuntime()
    yield
    app.dependency_overrides.pop(get_runtime, None)


@pytest.fixture
def set_api_key_env() -> Any:
    old = os.environ.get(ENV_KEY)
    os.environ[ENV_KEY] = TEST_API_KEY
    yield
    if old is None:
        os.environ.pop(ENV_KEY, None)
    else:
        os.environ[ENV_KEY] = old


class TestHealthPublic:
    def test_health_no_key(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestProtectedWithKey:
    def test_protected_no_key(self, client: TestClient, set_api_key_env: Any) -> None:
        resp = client.post("/sessions", json={"child_id": "x"})
        assert resp.status_code == 401

    def test_protected_wrong_key(self, client: TestClient, set_api_key_env: Any) -> None:
        resp = client.post(
            "/sessions",
            json={"child_id": "x"},
            headers={"X-API-Key": "wrong-key"},
        )
        assert resp.status_code == 401

    def test_protected_correct_key(
        self, client: TestClient, set_api_key_env: Any, override_runtime: Any
    ) -> None:
        resp = client.post(
            "/sessions",
            json={"child_id": "x"},
            headers={"X-API-Key": TEST_API_KEY},
        )
        assert resp.status_code == 200


class TestDevMode:
    def test_dev_mode_no_key(
        self, client: TestClient, override_runtime: Any
    ) -> None:
        resp = client.post("/sessions", json={"child_id": "x"})
        assert resp.status_code == 200
