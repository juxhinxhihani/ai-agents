import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from agent_hub.config import Settings
from agent_hub.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    # Unreachable DB on purpose: unit tests never touch PostgreSQL.
    settings = Settings(
        _env_file=None,
        env="test",
        database_url="postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none",
        storage_dir=tmp_path / "storage",
    )
    with TestClient(create_app(settings)) as c:
        yield c


def test_health_ok(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_ready_fails_without_database(client: TestClient) -> None:
    resp = client.get("/ready")
    assert resp.status_code == 503
    assert resp.json()["checks"] == {"database": "fail", "storage": "ok"}


def test_security_headers_present(client: TestClient) -> None:
    resp = client.get("/health")
    csp = resp.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert re.search(r"script-src 'self' 'nonce-[A-Za-z0-9_-]{16,}'", csp)
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "strict-transport-security" not in resp.headers  # HSTS only in prod


def test_csp_nonce_differs_per_request(client: TestClient) -> None:
    a = client.get("/health").headers["content-security-policy"]
    b = client.get("/health").headers["content-security-policy"]
    assert a != b


def test_request_id_generated_and_echoed(client: TestClient) -> None:
    generated = client.get("/health").headers["x-request-id"]
    assert re.fullmatch(r"[0-9a-f]{24}", generated)
    assert client.get("/health", headers={"X-Request-ID": "abc12345-ok"}).headers["x-request-id"] == "abc12345-ok"


def test_invalid_request_id_replaced(client: TestClient) -> None:
    rid = client.get("/health", headers={"X-Request-ID": "bad id <script>"}).headers["x-request-id"]
    assert rid != "bad id <script>"


def test_openapi_not_public(client: TestClient) -> None:
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404


def test_ready_fails_when_storage_not_writable(tmp_path: Path) -> None:
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("x")
    settings = Settings(
        _env_file=None,
        env="test",
        database_url="postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none",
        storage_dir=blocker / "storage",
    )
    with TestClient(create_app(settings)) as c:
        assert c.get("/ready").json()["checks"]["storage"] == "fail"


def test_hsts_only_in_production(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        env="prod",
        base_url="https://hub.example.com",
        secret_key="x" * 48,
        fernet_key=Fernet.generate_key().decode(),
        database_url="postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none",
        storage_dir=tmp_path,
    )
    with TestClient(create_app(settings)) as c:
        assert "preload" in c.get("/health").headers["strict-transport-security"]
