"""The real CLI against a live hub: login, refresh, setup-claude, setup-codex, init-repo, push-claude-skills, inbox."""

import json
import os
import socket
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
import uvicorn
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from agent_hub.auth.github import GitHubProvider
from agent_hub.config import Settings
from agent_hub.main import create_app
from tests.cli_module import load_cli
from tests.conftest import Db, login
from tests.fakes.github import FakeGitHub
from tests.helpers import SKILL, auth, catalog, pat, plugin_zip

pytestmark = pytest.mark.integration


def _serve(app: Any) -> tuple[str, uvicorn.Server]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 15
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    return f"http://127.0.0.1:{port}", server


@pytest.fixture
def live_hub(settings: Settings, github: FakeGitHub, client: TestClient, db: Db) -> Iterator[str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    live_settings = settings.model_copy(update={"base_url": f"http://127.0.0.1:{port}"})
    app = create_app(live_settings, identity_provider=GitHubProvider(live_settings, transport=github.transport()))
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 15
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    admin = pat(db, "admin1", ["catalog:read", "catalog:publish", "skills:read", "mcp", "admin"], admin=True)
    core = plugin_zip(
        "core",
        skills=("git-branch-commit-conventions",),
        extra={"templates/CLAUDE.md": "# Team rules\nStacks: {{STACKS}}. Client: {{CLIENT}}.\n"},
    )
    assert (
        client.post(
            "/api/publish", headers=auth(admin), data={"catalog": "standards"}, files={"file": ("c.zip", core)}
        ).status_code
        == 201
    )
    catalog(db, "client-pils")
    assert (
        client.post(
            "/api/publish",
            headers=auth(admin),
            data={"catalog": "client-pils"},
            files={"file": ("p.zip", plugin_zip("client-pils", skills=("client-context",)))},
        ).status_code
        == 201
    )
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("AGENT_HUB_NO_KEYCHAIN", "1")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "home" / ".claude"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "home" / ".codex"))
    monkeypatch.delenv("AGENT_HUB_TOKEN", raising=False)
    return load_cli()


def device_login(
    cli: Any, url: str, client: TestClient, github: FakeGitHub, db: Db, monkeypatch: pytest.MonkeyPatch
) -> None:
    login(client, github, "admin1")
    opened: list[str] = []
    monkeypatch.setattr(cli.webbrowser, "open", opened.append)

    def approve(_: float) -> None:
        if opened:
            user_code = parse_qs(urlsplit(opened.pop()).query)["user_code"][0]
            page = client.get(f"/device?user_code={user_code}")
            token = page.text.split('name="csrf_token" value="')[1].split('"')[0]
            consent = client.post("/device", data={"csrf_token": token, "user_code": user_code})
            pending = consent.text.split('name="pending" value="')[1].split('"')[0]
            client.post("/device/decision", data={"csrf_token": token, "pending": pending, "decision": "approve"})
        db.sql("UPDATE oauth_device_codes SET last_polled_at = now() - interval '1 minute'")

    monkeypatch.setattr(cli.time, "sleep", approve)
    assert cli.main(["--url", url, "login"]) == 0


def test_cli_end_to_end(
    cli: Any,
    live_hub: str,
    client: TestClient,
    github: FakeGitHub,
    db: Db,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    device_login(cli, live_hub, client, github, db, monkeypatch)
    assert "Signed in to" in capsys.readouterr().out

    # headersHelper output, then a forced refresh (rotation) still yields a working token.
    assert cli.main(["token"]) == 0
    header = json.loads(capsys.readouterr().out)
    assert header["Authorization"].startswith("Bearer ah_at_")
    creds = cli.load_creds(live_hub)
    creds["expires_at"] = 0
    cli.save_creds(live_hub, creds)
    assert cli.main(["token"]) == 0
    refreshed = json.loads(capsys.readouterr().out)["Authorization"]
    assert refreshed != header["Authorization"]
    assert cli.main(["status"]) == 0
    assert "client-pils, standards" in capsys.readouterr().out

    # setup-claude merges without dropping existing keys.
    settings_path = tmp_path / "home" / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True)
    settings_path.write_text(json.dumps({"theme": "dark", "hooks": {"Stop": []}}))
    assert cli.main(["setup-claude", "--yes"]) == 0
    merged = json.loads(settings_path.read_text())
    assert merged["theme"] == "dark" and merged["hooks"] == {"Stop": []}
    assert (
        merged["extraKnownMarketplaces"]["agent-hub-client-pils"]["source"]["url"]
        == f"{live_hub}/m/client-pils/marketplace.json"
    )
    assert merged["enabledPlugins"] == {"core@agent-hub-standards": True}
    assert list(settings_path.parent.glob("settings.json.bak-*"))

    # setup-codex syncs every readable skill into ~/.agents/skills.
    assert cli.main(["setup-codex", "--write-mcp"]) == 0
    skills_dir = tmp_path / "home" / ".agents" / "skills"
    assert sorted(p.name for p in skills_dir.iterdir()) == ["client-context", "git-branch-commit-conventions"]
    assert "[mcp_servers.agent-hub]" in (tmp_path / "home" / ".codex" / "config.toml").read_text()

    # init-repo detects the stack, writes settings and managed blocks, keeps existing content.
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "App.csproj").write_text("Microsoft.EntityFrameworkCore.SqlServer")
    (repo / "CLAUDE.md").write_text("# PILS\nUse /update-pils-docs after changes.\n")
    assert cli.main(["init-repo", str(repo), "--client", "pils", "--yes"]) == 0
    out = capsys.readouterr().out
    assert "stack-dotnet, stack-sqlserver" in out
    claude_md = (repo / "CLAUDE.md").read_text()
    assert (
        claude_md.startswith("# PILS\nUse /update-pils-docs")
        and "Stacks: stack-dotnet, stack-sqlserver. Client: client-pils." in claude_md
    )
    assert (repo / "AGENTS.md").read_text().count(cli.BLOCK_START) == 1
    project = json.loads((repo / ".claude" / "settings.json").read_text())
    assert project["enabledPlugins"]["client-pils@agent-hub-client-pils"] is True
    assert project["extraKnownMarketplaces"]["agent-hub-standards"]["source"]["headersHelper"] == "agent-hub-token"
    assert cli.main(["init-repo", str(repo), "--client", "pils", "--yes"]) == 0
    assert "already up to date" in capsys.readouterr().out

    # --cloud-sync adds a hook that, in a cloud session, pulls hub skills into .claude/skills and reloads them.
    assert cli.main(["init-repo", str(repo), "--client", "pils", "--cloud-sync", "--yes"]) == 0
    hook = repo / ".claude" / "hooks" / "agent-hub-cloud-sync.sh"
    project = json.loads((repo / ".claude" / "settings.json").read_text())
    assert any("agent-hub-cloud-sync.sh" in h["command"] for m in project["hooks"]["SessionStart"] for h in m["hooks"])
    (repo / ".git" / "info").mkdir(parents=True)
    env = {"PATH": os.environ["PATH"], "CLAUDE_PROJECT_DIR": str(repo), "AGENT_HUB_TOKEN": cli.access_token(live_hub)}
    assert (
        subprocess.run(["sh", str(hook)], env=env, capture_output=True, text=True, check=True).stdout == ""
    )  # local: no-op
    out = subprocess.run(
        ["sh", str(hook)], env=env | {"CLAUDE_CODE_REMOTE": "true"}, capture_output=True, text=True, check=True
    ).stdout
    assert json.loads(out)["hookSpecificOutput"]["reloadSkills"] is True
    assert (repo / ".claude" / "skills" / "client-context" / "SKILL.md").exists()
    assert (repo / ".claude" / "skills" / "git-branch-commit-conventions" / ".agent-hub").exists()
    assert ".claude/skills/client-context/" in (repo / ".git" / "info" / "exclude").read_text()

    # logout revokes the refresh token server-side.
    assert cli.main(["logout"]) == 0
    assert cli.load_creds(live_hub) is None


def test_pat_login_and_push_claude_skills(
    cli: Any, live_hub: str, db: Db, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    token = pat(db, "admin1", ["catalog:read", "skills:read"], admin=True)
    monkeypatch.setattr(cli.sys, "stdin", type("S", (), {"readline": staticmethod(lambda: token + "\n")})())
    assert cli.main(["--url", live_hub, "login", "--with-token"]) == 0

    calls: list[tuple[str, str]] = []
    fake = FastAPI()

    @fake.get("/v1/skills")
    async def list_skills(request: Request) -> dict[str, Any]:
        assert request.headers["x-api-key"] == "sk-test" and request.headers["anthropic-version"] == "2023-06-01"
        return {
            "data": [{"id": "skill_1", "display_name": "git-branch-commit-conventions", "source": {"type": "custom"}}]
        }

    @fake.post("/v1/skills")
    async def create(request: Request) -> dict[str, str]:
        form = await request.form()
        calls.append(("create", ",".join(sorted(str(getattr(f, "filename", "")) for f in form.getlist("files[]")))))
        return {"id": "skill_2"}

    @fake.post("/v1/skills/{skill_id}/versions")
    async def version(skill_id: str) -> dict[str, str]:
        calls.append(("version", skill_id))
        return {"id": "skver_1"}

    api_url, server = _serve(fake)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", api_url)
    try:
        assert cli.main(["push-claude-skills", "--catalog", "standards"]) == 0
    finally:
        server.should_exit = True
    assert calls == [("version", "skill_1")]
    assert "updated git-branch-commit-conventions" in capsys.readouterr().out


def _write_skill(folder: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text(text)
    return folder


def _hub_copy(name: str) -> dict[str, str]:
    """The exact files plugin_zip publishes for a skill."""
    return {
        "SKILL.md": SKILL.format(name=name, description=f"working on {name}"),
        "references/detail.md": f"Details for {name}.",
    }


def test_save_import_and_export_plugin(
    cli: Any,
    live_hub: str,
    db: Db,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    token = pat(db, "admin1", ["catalog:read", "skills:read", "skills:draft"], admin=True)
    monkeypatch.setattr(cli.sys, "stdin", type("S", (), {"readline": staticmethod(lambda: token + "\n")})())
    assert cli.main(["--url", live_hub, "login", "--with-token"]) == 0
    home = tmp_path / "home"
    claude = home / ".claude" / "skills"
    _write_skill(claude / "git-branch-commit-conventions", _hub_copy("git-branch-commit-conventions"))
    _write_skill(claude / "client-context", _hub_copy("client-context") | {"references/detail.md": "Edited"})
    _write_skill(
        claude / "weekly-report",
        {"SKILL.md": "---\nname: weekly-report\ndescription: Use when writing the weekly report\n---\nSteps."},
    )
    _write_skill(claude / "broken", {"SKILL.md": "no frontmatter"})
    synced = _write_skill(home / ".agents" / "skills" / "quality", _hub_copy("quality"))
    (synced / ".agent-hub").write_text("{}")
    capsys.readouterr()

    assert cli.main(["import", "--dry-run"]) == 0
    lines = {line.split()[0]: line for line in capsys.readouterr().out.splitlines() if line.strip()}
    assert "already in the hub" in lines["git-branch-commit-conventions"]
    assert "changed vs hub" in lines["client-context"] and "new" in lines["weekly-report"]
    assert "invalid" in lines["broken"] and "synced from the hub" in lines["quality"]
    assert db.sql("SELECT count(*) FROM skill_drafts")[0][0] == 0  # dry run uploads nothing

    assert cli.main(["import", "--yes"]) == 0
    assert f"{live_hub}/inbox" in capsys.readouterr().out
    rows = db.sql("SELECT name, source, note FROM skill_drafts ORDER BY name")
    assert [(r[0], r[1]) for r in rows] == [("client-context", "api"), ("weekly-report", "api")]
    assert rows[1][2].startswith("Imported by agent-hub from ")
    assert cli.main(["import", "--yes"]) == 0
    assert "already in your inbox" in capsys.readouterr().out

    assert cli.main(["save", str(claude / "weekly-report"), "--note", "again"]) == 0
    assert capsys.readouterr().out.startswith("Unchanged weekly-report: " + live_hub + "/inbox/")
    assert cli.main(["save", str(claude / "broken")]) == 1
    assert "frontmatter name missing" in capsys.readouterr().err
    assert cli.main(["save", str(home)]) == 1
    assert "has no SKILL.md" in capsys.readouterr().err

    # A token without skills:draft gets a clear message instead of an HTTP code.
    monkeypatch.setenv("AGENT_HUB_TOKEN", pat(db, "admin1", ["catalog:read", "skills:read"], admin=True))
    assert cli.main(["import", "--yes"]) == 1
    assert "skills:draft" in capsys.readouterr().err
    monkeypatch.delenv("AGENT_HUB_TOKEN")

    # export-plugin writes the hub version into a git checkout and leaves local-only files alone.
    repo = tmp_path / "repo"
    _write_skill(repo / "plugins" / "core", {"README.md": "local only", "instructions.md": "stale"})
    monkeypatch.chdir(repo)
    assert cli.main(["export-plugin", "standards/core", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "update instructions.md" in out and "add    skills/git-branch-commit-conventions/SKILL.md" in out
    assert "Only in plugins/core (left as is): README.md" in out
    assert (repo / "plugins" / "core" / "instructions.md").read_text() == "stale"
    assert cli.main(["export-plugin", "core", "--yes"]) == 0
    assert (repo / "plugins" / "core" / "templates" / "CLAUDE.md").exists()
    assert json.loads((repo / "plugins" / "core" / ".claude-plugin" / "plugin.json").read_text())["version"] == "1.0.0"
    assert cli.main(["export-plugin", "core", "--yes"]) == 0
    assert "Already up to date." in capsys.readouterr().out
    assert cli.main(["export-plugin", "standards/missing", "--yes"]) == 1
    assert "plugin missing not found" in capsys.readouterr().err


def test_install_and_cli_downloads_bake_url(client: TestClient) -> None:
    script = client.get("/install.sh")
    assert script.status_code == 200 and 'HUB_URL="${AGENT_HUB_URL:-https://hub.test}"' in script.text
    cli_src = client.get("/cli/agent-hub")
    assert cli_src.text.startswith("#!/usr/bin/env python3") and 'DEFAULT_URL = "https://hub.test"' in cli_src.text
