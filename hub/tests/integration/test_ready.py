from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent_hub.config import Settings
from agent_hub.main import create_app

pytestmark = pytest.mark.integration


def test_ready_ok_with_postgres(postgres_url: str, tmp_path: Path) -> None:
    settings = Settings(_env_file=None, env="test", database_url=postgres_url, storage_dir=tmp_path / "s")
    with TestClient(create_app(settings)) as client:
        resp = client.get("/ready")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "checks": {"database": "ok", "storage": "ok"}}
