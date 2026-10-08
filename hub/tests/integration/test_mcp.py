import json
import socket
import threading
import time
from collections.abc import Iterator
from typing import Any

import anyio
import httpx2
import pytest
import uvicorn
from fastapi.testclient import TestClient
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from agent_hub.auth.github import GitHubProvider
from agent_hub.config import Settings
from agent_hub.main import create_app
from tests.conftest import BASE_URL, Db, login
from tests.fakes.github import FakeGitHub
from tests.helpers import auth, catalog, ensure_user, grant, pat, plugin_zip
from tests.integration.test_oauth import full_flow

pytestmark = pytest.mark.integration


@pytest.fixture
def live(settings: Settings, github: FakeGitHub) -> Iterator[str]:
    app = create_app(settings, identity_provider=GitHubProvider(settings, transport=github.transport()))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="on"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture
def seeded(client: TestClient, db: Db) -> str:
    admin = pat(db, "admin1", ["catalog:read", "catalog:publish", "skills:read", "mcp", "admin"], admin=True)
    for data, cat in [
        (plugin_zip("core", skills=("git-branch-commit-conventions", "quality-gate")), "standards"),
        (plugin_zip("stack-dotnet", skills=("dotnet-api-standards",)), "standards"),
    ]:
        assert (
            client.post(
                "/api/publish", headers=auth(admin), data={"catalog": cat}, files={"file": ("p.zip", data)}
            ).status_code
            == 201
        )
    catalog(db, "client-acme")
    acme = plugin_zip(
        "client-acme",
        skills=("client-context",),
        extra={"skills/client-context/references/glossary.md": "ACME = customer"},
    )
    assert (
        client.post(
            "/api/publish", headers=auth(admin), data={"catalog": "client-acme"}, files={"file": ("p.zip", acme)}
        ).status_code
        == 201
    )
    return admin


def run_session(url: str, token: str, steps: Any) -> Any:
    async def go() -> Any:
        async with (
            httpx2.AsyncClient(headers=auth(token), timeout=20) as http,
            streamable_http_client(f"{url}/mcp", http_client=http) as streams,
        ):
            read, write = streams[0], streams[1]
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await steps(session)

    return anyio.run(go)


def text_of(result: Any) -> str:
    return "".join(c.text for c in result.content if getattr(c, "type", "") == "text")


def test_unauthenticated_challenge(live: str) -> None:
    resp = httpx2.post(f"{live}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == (
        f'Bearer resource_metadata="{BASE_URL}/.well-known/oauth-protected-resource/mcp", scope="mcp skills:draft"'
    )
    bad = httpx2.post(f"{live}/mcp", json={}, headers=auth("ah_at_invalid"))
    assert bad.status_code == 401 and 'error="invalid_token"' in bad.headers["www-authenticate"]


def test_token_without_mcp_scope_gets_403(live: str, db: Db) -> None:
    token = pat(db, "alice", ["catalog:read"])
    resp = httpx2.post(f"{live}/mcp", json={}, headers=auth(token))
    assert (
        resp.status_code == 403 and 'error="insufficient_scope", resource_metadata' in resp.headers["www-authenticate"]
    )


def test_all_tools_with_pat(live: str, seeded: str) -> None:
    async def steps(s: ClientSession) -> dict[str, Any]:
        out: dict[str, Any] = {"tools": sorted(t.name for t in (await s.list_tools()).tools)}
        out["catalogs"] = json.loads(text_of(await s.call_tool("list_catalogs", {})))
        out["plugins"] = json.loads(text_of(await s.call_tool("list_plugins", {"catalog": "standards"})))
        out["skills"] = json.loads(text_of(await s.call_tool("list_skills", {"plugin": "core"})))
        out["skill"] = text_of(await s.call_tool("get_skill", {"plugin": "core", "skill": "quality-gate"}))
        out["file"] = text_of(
            await s.call_tool(
                "get_skill_file", {"plugin": "client-acme", "skill": "client-context", "path": "references/glossary.md"}
            )
        )
        out["traversal"] = await s.call_tool(
            "get_skill_file", {"plugin": "core", "skill": "quality-gate", "path": "../../.claude-plugin/plugin.json"}
        )
        out["instructions"] = text_of(await s.call_tool("get_instructions", {"catalog": "client-acme"}))
        out["agent"] = text_of(await s.call_tool("get_agent", {"plugin": "core", "agent": "reviewer"}))
        out["command"] = text_of(await s.call_tool("get_command", {"plugin": "core", "command": "quality-gate"}))
        search = await s.call_tool("search", {"query": "dotnet api standards"})
        out["search"] = search.structured_content
        out["search_text"] = json.loads(text_of(search))
        first = out["search"]["results"][0]["id"]
        fetched = await s.call_tool("fetch", {"id": first})
        out["fetch"] = fetched.structured_content
        out["missing"] = await s.call_tool("get_skill", {"plugin": "core", "skill": "nope"})
        out["bad_args"] = await s.call_tool("get_skill", {"plugin": "core"})
        return out

    out = run_session(live, seeded, steps)
    assert out["tools"] == sorted(
        [
            "list_catalogs",
            "list_plugins",
            "list_skills",
            "get_skill",
            "get_skill_file",
            "get_instructions",
            "get_agent",
            "get_command",
            "search",
            "fetch",
        ]
    )
    assert [c["slug"] for c in out["catalogs"]["items"]] == ["client-acme", "standards"]
    assert {p["name"] for p in out["plugins"]["items"]} == {"core", "stack-dotnet"}
    assert {s["id"] for s in out["skills"]["items"]} == {
        "skill:standards/core/git-branch-commit-conventions",
        "skill:standards/core/quality-gate",
    }
    assert out["skill"].startswith("---\nname: quality-gate") and "references/detail.md" in out["skill"]
    assert out["file"] == "ACME = customer"
    assert out["traversal"].is_error
    assert out["instructions"].index("standards/core") < out["instructions"].index("client-acme/client-acme")
    assert "Precedence" in out["instructions"]
    assert "Review carefully" in out["agent"] and "$ARGUMENTS" in out["command"]
    assert out["search"]["results"][0]["id"] == "skill:standards/stack-dotnet/dotnet-api-standards"
    assert out["search_text"] == out["search"]  # same object as JSON text for OpenAI clients
    assert set(out["search"]["results"][0]) == {"id", "title", "url"}
    assert {"id", "title", "text", "url", "metadata"} <= set(out["fetch"])
    assert out["missing"].is_error and out["bad_args"].is_error


def test_resources_and_prompts(live: str, seeded: str) -> None:
    async def steps(s: ClientSession) -> dict[str, Any]:
        resources = (await s.list_resources()).resources
        uri = "agenthub://standards/core/skills/quality-gate/SKILL.md"
        content = await s.read_resource(uri)
        prompts = (await s.list_prompts()).prompts
        prompt = await s.get_prompt("core:quality-gate", {"arguments": "the hub"})
        return {
            "uris": sorted(str(r.uri) for r in resources),
            "content": getattr(content.contents[0], "text", ""),
            "prompts": sorted(p.name for p in prompts),
            "prompt": getattr(prompt.messages[0].content, "text", ""),
        }

    out = run_session(live, seeded, steps)
    assert "agenthub://client-acme/client-acme/skills/client-context/SKILL.md" in out["uris"]
    assert "agenthub://standards/core/skills/quality-gate/SKILL.md" in out["uris"]
    assert "name: quality-gate" in out["content"]
    assert "core:quality-gate" in out["prompts"]
    assert out["prompt"] == "Run the quality gate for the hub."


def test_client_catalog_hidden_over_mcp(live: str, seeded: str, db: Db) -> None:
    outsider = pat(db, "bob", ["mcp"])

    async def steps(s: ClientSession) -> dict[str, Any]:
        cats = json.loads(text_of(await s.call_tool("list_catalogs", {})))
        hidden = await s.call_tool("list_plugins", {"catalog": "client-acme"})
        fetch = await s.call_tool("fetch", {"id": "skill:client-acme/client-acme/client-context"})
        search = await s.call_tool("search", {"query": "client context"})
        uris = [str(r.uri) for r in (await s.list_resources()).resources]
        return {"cats": cats, "hidden": hidden, "fetch": fetch, "search": search.structured_content, "uris": uris}

    out = run_session(live, outsider, steps)
    assert [c["slug"] for c in out["cats"]["items"]] == ["standards"]
    assert out["hidden"].is_error and "not found" in text_of(out["hidden"])
    assert out["fetch"].is_error
    assert out["search"]["results"] == []
    assert not any("client-acme" in u for u in out["uris"])

    ensure_user(db, "bob")
    grant(db, "client-acme", login="bob")
    out = run_session(live, outsider, steps)
    assert [c["slug"] for c in out["cats"]["items"]] == ["client-acme", "standards"]


def test_oauth_access_token_works_and_revocation_is_immediate(
    live: str, seeded: str, client: TestClient, github: FakeGitHub, db: Db
) -> None:
    login(client, github, "admin1")
    client_id, tokens = full_flow(client, scope="mcp")

    async def steps(s: ClientSession) -> list[str]:
        return [t.name for t in (await s.list_tools()).tools]

    assert "get_skill" in run_session(live, tokens["access_token"], steps)
    client.post("/oauth/revoke", data={"client_id": client_id, "token": tokens["access_token"]})
    assert httpx2.post(f"{live}/mcp", json={}, headers=auth(tokens["access_token"])).status_code == 401


def test_mcp_rate_limit(live: str, db: Db) -> None:
    token = pat(db, "alice", ["mcp"])
    statuses = [
        httpx2.post(
            f"{live}/mcp",
            json={"jsonrpc": "2.0", "id": i, "method": "ping"},
            headers=auth(token) | {"Accept": "application/json, text/event-stream"},
        ).status_code
        for i in range(121)
    ]
    assert statuses[-1] == 429 and 429 not in statuses[:120]


SKILL_ARGS = {
    "name": "standup-notes",
    "description": "Use when preparing the daily standup update",
    "instructions": "# Standup\nYesterday, today, blockers.",
    "files": {"references/example.md": "Shipped the inbox."},
    "note": "from my phone",
}


def test_save_skill_over_mcp(live: str, seeded: str, db: Db) -> None:
    token = pat(db, "alice", ["mcp", "skills:draft"])

    async def steps(s: ClientSession) -> dict[str, Any]:
        out: dict[str, Any] = {"tools": {t.name: t for t in (await s.list_tools()).tools}}
        out["saved"] = (await s.call_tool("save_skill", SKILL_ARGS)).structured_content
        out["again"] = (await s.call_tool("save_skill", SKILL_ARGS)).structured_content
        out["listed"] = (await s.call_tool("list_drafts", {})).structured_content
        out["bad_name"] = await s.call_tool("save_skill", SKILL_ARGS | {"name": "Bad Name"})
        out["bad_files"] = await s.call_tool("save_skill", SKILL_ARGS | {"files": {"../x.md": "x"}})
        out["secret"] = await s.call_tool("save_skill", SKILL_ARGS | {"instructions": "key sk-ant-" + "a" * 40})
        out["search"] = (await s.call_tool("search", {"query": "standup"})).structured_content
        return out

    out = run_session(live, token, steps)
    save_tool = out["tools"]["save_skill"]
    assert save_tool.annotations.read_only_hint is False and save_tool.annotations.destructive_hint is False
    assert "list_drafts" in out["tools"]
    assert out["saved"]["status"] == "created" and out["saved"]["files"] == ["SKILL.md", "references/example.md"]
    assert out["saved"]["review_url"].startswith(f"{BASE_URL}/inbox/") and "review" in out["saved"]["message"]
    assert out["again"]["status"] == "unchanged"
    assert [d["name"] for d in out["listed"]["drafts"]] == ["standup-notes"]
    assert out["listed"]["inbox_url"] == f"{BASE_URL}/inbox"
    assert out["bad_name"].is_error and "name must be" in text_of(out["bad_name"])
    assert out["bad_files"].is_error and "invalid file" in text_of(out["bad_files"])
    assert out["secret"].is_error and "possible secret (anthropic_key)" in text_of(out["secret"])
    assert out["search"]["results"] == []  # drafts are never served
    assert db.sql("SELECT name, source, note FROM skill_drafts") == [("standup-notes", "mcp", "from my phone")]


def test_draft_tools_need_the_drafts_scope(live: str, seeded: str, db: Db) -> None:
    token = pat(db, "alice", ["mcp"])

    async def steps(s: ClientSession) -> dict[str, Any]:
        tools = [t.name for t in (await s.list_tools()).tools]
        return {"tools": tools, "call": await s.call_tool("save_skill", SKILL_ARGS)}

    out = run_session(live, token, steps)
    assert "save_skill" not in out["tools"] and "list_drafts" not in out["tools"]
    assert out["call"].is_error and "reconnect Agent Hub" in text_of(out["call"])
    assert db.sql("SELECT count(*) FROM skill_drafts")[0][0] == 0
