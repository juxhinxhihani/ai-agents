import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.auth.github import GitHubProvider
from agent_hub.config import Settings
from agent_hub.jobs import tasks
from agent_hub.security.crypto import TokenCipher
from tests.conftest import Db, allow, login
from tests.fakes.github import FakeGitHub
from tests.helpers import auth, pat

pytestmark = pytest.mark.integration


def test_github_sync_deactivates_revoked_users(
    client: TestClient, github: FakeGitHub, db: Db, settings: Settings
) -> None:
    allow(db, "alice")
    login(client, github, "alice")
    token = pat(db, "alice", ["catalog:read"])
    assert client.get("/m/standards/marketplace.json", headers=auth(token)).status_code == 200
    github.revoke_tokens_of("alice")
    provider = GitHubProvider(settings, transport=github.transport())
    cipher = TokenCipher(settings.fernet_key.get_secret_value())
    result = db(lambda s: tasks.github_user_sync(s, settings, provider, cipher))
    assert result == {"checked": 1, "deactivated": 1}
    assert db.sql("SELECT is_active FROM users WHERE login='alice'")[0][0] is False
    assert client.get("/m/standards/marketplace.json", headers=auth(token)).status_code == 401
    assert db.sql("SELECT count(*) FROM audit_events WHERE action='user.deactivated'")[0][0] == 1


def test_github_sync_org_membership(client: TestClient, github: FakeGitHub, db: Db, settings: Settings) -> None:
    github.org = "codalhub"
    org_settings = settings.model_copy(update={"github_org": "codalhub"})
    github.users["alice"].teams = ["client-pils"]
    allow(db, "alice")
    login(client, github, "alice")
    provider = GitHubProvider(org_settings, transport=github.transport())
    cipher = TokenCipher(settings.fernet_key.get_secret_value())
    assert db(lambda s: tasks.github_user_sync(s, org_settings, provider, cipher))["deactivated"] == 0
    assert db.sql("SELECT github_teams FROM users WHERE login='alice'")[0][0] == ["client-pils"]
    github.users["alice"].org_member = False
    assert db(lambda s: tasks.github_user_sync(s, org_settings, provider, cipher))["deactivated"] == 1


def test_cleanup_removes_expired_rows(db: Db, client: TestClient) -> None:
    db.sql("INSERT INTO rate_limit_windows (key, window_start, count) VALUES ('x', now() - interval '3 days', 1)")
    db.sql(
        "INSERT INTO audit_events (id, at, action, meta_json) VALUES (uuidv7(), now() - interval '400 days', 'old', '{}')"
    )
    result = db(tasks.cleanup)
    assert result["rate_limits"] == 1 and result["audit"] == 1


def test_backup_status(tmp_path: Path) -> None:
    path = tmp_path / "status.json"
    assert tasks.backup_status(path)[0] is False
    now = datetime.now(UTC)
    path.write_text(json.dumps({"status": "ok", "finished_at": now.isoformat()}))
    assert tasks.backup_status(path)[0] is True
    path.write_text(json.dumps({"status": "ok", "finished_at": (now - timedelta(days=2)).isoformat()}))
    assert "older" in tasks.backup_status(path)[1]
    path.write_text(json.dumps({"status": "failed", "error": "rclone", "finished_at": now.isoformat()}))
    assert "failed" in tasks.backup_status(path)[1]
    path.write_text("{bad")
    assert "unreadable" in tasks.backup_status(path)[1]


def test_disk_and_certificate_checks(tmp_path: Path) -> None:
    ok, _, meta = tasks.disk_status(tmp_path)
    assert isinstance(ok, bool) and "used_ratio" in meta
    ok, message, _ = asyncio.run(tasks.certificate_status("127.0.0.1", 1))
    assert ok is False and "failed" in message


def test_ready_reports_degraded(client: TestClient, db: Db, settings: Settings) -> None:
    async def run(s: AsyncSession) -> Any:
        await tasks.run_checks(s, settings, settings.storage_dir / "missing-status.json")

    db(run)
    resp = client.get("/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "degraded" and "check.backup" in body["degraded"]
