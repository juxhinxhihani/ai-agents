"""Skill inbox: save drafts over the API, review them in the UI, promote them into plugins, keep them private."""

import io
import zipfile
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agent_hub.catalogs import drafts
from tests.conftest import BASE_URL, Db, allow, login
from tests.fakes.github import FakeGitHub
from tests.helpers import auth, pat, plugin_zip
from tests.integration.test_oauth import REDIRECT, code_from, exchange, pkce, register
from tests.integration.test_oauth import authorize as oauth_authorize
from tests.integration.test_web import csrf, skill_file

pytestmark = pytest.mark.integration

ADMIN_SCOPES = ["catalog:read", "catalog:publish", "skills:read", "mcp", "admin"]


@pytest.fixture
def seeded(client: TestClient, db: Db) -> str:
    admin = pat(db, "admin1", ADMIN_SCOPES, admin=True)
    core = plugin_zip("core", skills=("git-rules",))
    resp = client.post("/api/publish", headers=auth(admin), data={"catalog": "standards"}, files={"file": ("c", core)})
    assert resp.status_code == 201, resp.text
    return admin


@pytest.fixture
def admin(client: TestClient, github: FakeGitHub) -> TestClient:
    login(client, github, "admin1")
    return client


def save(client: TestClient, token: str, data: bytes, note: str = "") -> Any:
    return client.post("/api/drafts", headers=auth(token), data={"note": note}, files={"file": ("x.skill", data)})


def zipped(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for path, text in files.items():
            zf.writestr(path, text)
    return buf.getvalue()


def test_api_save_list_and_dedupe(client: TestClient, db: Db) -> None:
    token = pat(db, "alice", ["skills:draft"])
    first = save(client, token, skill_file("pils-glossary"), note="from my laptop")
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["status"] == "created" and body["files"] == 2 and body["source"] == "api"
    assert body["review_url"] == f"{BASE_URL}/inbox/{body['id']}"
    assert save(client, token, skill_file("pils-glossary")).json()["status"] == "unchanged"
    changed = save(client, token, skill_file("pils-glossary", "Use when reading PILS terms, second version"))
    assert changed.json()["status"] == "updated" and changed.json()["id"] == body["id"]
    listed = client.get("/api/drafts", headers=auth(token)).json()
    assert [(d["name"], d["sha256"]) for d in listed] == [("pils-glossary", changed.json()["sha256"])]
    statuses = db.sql("SELECT meta_json->>'status' FROM audit_events WHERE action = 'draft.saved' ORDER BY at")
    assert [s[0] for s in statuses] == ["created", "unchanged", "updated"]
    assert db.sql("SELECT note FROM skill_drafts")[0][0] is None  # the update replaced the note too


@pytest.mark.parametrize(
    ("data", "detail"),
    [
        (b"not a zip", "not a valid zip"),
        (skill_file("Bad Name"), "kebab-case"),
        (
            zipped({"s/SKILL.md": "---\nname: s\ndescription: Use when leaking\n---\nghp_" + "a" * 36}),
            "possible secret",
        ),
        (zipped({"a/SKILL.md": "x", "b/SKILL.md": "y"}), "one skill folder"),
        (zipped({"s/SKILL.md": "---\nname: s\ndescription: Use when: colons break YAML\n---\n"}), "not valid YAML"),
    ],
)
def test_api_rejects_bad_drafts(client: TestClient, db: Db, data: bytes, detail: str) -> None:
    resp = save(client, pat(db, "alice", ["skills:draft"]), data)
    assert resp.status_code == 422 and detail in resp.json()["detail"]
    assert db.sql("SELECT count(*) FROM skill_drafts")[0][0] == 0


def test_api_requires_draft_scope(client: TestClient, db: Db) -> None:
    token = pat(db, "alice", ["catalog:read", "mcp"])
    resp = save(client, token, skill_file())
    assert resp.status_code == 403 and 'scope="skills:draft"' in resp.headers["www-authenticate"]
    assert client.get("/api/drafts", headers=auth(token)).status_code == 403
    anonymous = client.post("/api/drafts", files={"file": ("x.skill", skill_file())})
    assert anonymous.status_code == 401 and 'scope="skills:draft"' in anonymous.headers["www-authenticate"]


def test_inbox_limit(client: TestClient, db: Db, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(drafts, "MAX_DRAFTS", 1)
    token = pat(db, "alice", ["skills:draft"])
    assert save(client, token, skill_file("first-skill")).status_code == 200
    full = save(client, token, skill_file("second-skill"))
    assert full.status_code == 422 and "inbox is full" in full.json()["detail"]
    replaced = save(client, token, skill_file("first-skill", "Use when updating the only draft there is"))
    assert replaced.json()["status"] == "updated"  # replacing an existing draft is always allowed


def test_mcp_connections_ask_for_drafts_by_default(admin: TestClient) -> None:
    prm = admin.get("/.well-known/oauth-protected-resource/mcp").json()
    assert prm["scopes_supported"] == ["mcp", "skills:draft"]
    reg = register(admin)
    verifier, challenge = pkce()
    consent = admin.get(
        "/oauth/authorize",
        params={
            "response_type": "code",
            "client_id": reg["client_id"],
            "redirect_uri": REDIRECT,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "resource": f"{BASE_URL}/mcp",
        },
    )
    assert "Save skill drafts to your inbox" in consent.text
    params = code_from(oauth_authorize(admin, reg["client_id"], challenge, scope=None))
    assert exchange(admin, reg["client_id"], params["code"], verifier).json()["scope"] == "mcp skills:draft"


def test_review_and_promote_into_existing_plugin(admin: TestClient, db: Db, seeded: str) -> None:
    token = csrf(admin.get("/inbox").text)
    resp = admin.post("/inbox/upload", data={"csrf_token": token}, files={"file": ("g.skill", skill_file())})
    assert resp.status_code == 303 and resp.headers["location"].endswith("?msg=draft-saved")
    draft_url = resp.headers["location"].split("?")[0]
    page = admin.get(draft_url)
    assert page.status_code == 200
    assert "Use when reading PILS domain terms" in page.text and "references/terms.md" in page.text
    assert "PILS terms" in page.text and "an upload" in page.text
    download = admin.get(draft_url + "/download")
    assert download.headers["content-disposition"] == 'attachment; filename="pils-glossary.skill"'
    assert zipfile.ZipFile(io.BytesIO(download.content)).namelist() == [
        "pils-glossary/SKILL.md",
        "pils-glossary/references/terms.md",
    ]
    assert "1 skill draft waiting for review" in admin.get("/").text
    inbox = admin.get("/inbox").text
    assert 'value="standards/core"' in inbox and 'value="new:standards"' in inbox

    draft_id = draft_url.rsplit("/", 1)[1]
    resp = admin.post(
        "/inbox/promote",
        data={"csrf_token": token, "drafts": draft_id, "target": "standards/core", "bump": "patch"},
    )
    assert resp.headers["location"] == "/catalogs/standards/core?msg=drafts-promoted"
    assert "agent-hub export-plugin" in admin.get(resp.headers["location"]).text
    plugins = admin.get("/api/catalogs/standards/plugins").json()
    assert plugins[0]["version"] == "1.0.1"
    assert admin.get("/skills/standards/core/pils-glossary.skill").status_code == 200
    assert admin.get("/skills/standards/core/git-rules.skill").status_code == 200  # existing skills kept
    assert admin.get(draft_url).status_code == 404  # promoted drafts leave the inbox
    promoted = db.sql("SELECT target_id, meta_json->'skills' FROM audit_events WHERE action = 'draft.promoted'")
    assert promoted == [("standards/core@1.0.1", ["pils-glossary"])]


def test_promote_several_into_a_new_plugin(admin: TestClient, db: Db, seeded: str) -> None:
    token = pat(db, "admin1", ["skills:draft"], admin=True)
    ids = [save(admin, token, skill_file(name)).json()["id"] for name in ("standup-notes", "pr-review")]
    form = {"csrf_token": csrf(admin.get("/inbox").text), "drafts": ids, "target": "new:standards"}
    clash = admin.post("/inbox/promote", data=form | {"new_name": "core", "new_description": "Duplicate"})
    assert clash.status_code == 422 and "already has a plugin named core" in clash.text
    bad = admin.post("/inbox/promote", data=form | {"new_name": "Bad Name", "new_description": "Mine"})
    assert bad.status_code == 422 and "plugin name must be" in bad.text
    resp = admin.post("/inbox/promote", data=form | {"new_name": "personal", "new_description": "My daily skills"})
    assert resp.headers["location"] == "/catalogs/standards/personal?msg=drafts-promoted"
    plugin = admin.get("/catalogs/standards/personal").text
    assert "standup-notes" in plugin and "pr-review" in plugin and "0.1.0" in plugin
    assert admin.get("/api/drafts", headers=auth(token)).json() == []


def test_drafts_are_private_and_readers_cannot_promote(
    client: TestClient, github: FakeGitHub, db: Db, seeded: str
) -> None:
    secret_id = save(client, pat(db, "admin1", ["skills:draft"], admin=True), skill_file("secret-plan")).json()["id"]
    allow(db, "alice")
    login(client, github, "alice")
    token = csrf(client.get("/inbox").text)
    assert client.get(f"/inbox/{secret_id}").status_code == 404
    assert client.get(f"/inbox/{secret_id}/download").status_code == 404
    assert client.post(f"/inbox/{secret_id}/discard", data={"csrf_token": token}).status_code == 404
    resp = client.post("/inbox/upload", data={"csrf_token": token}, files={"file": ("a", skill_file("alice-notes"))})
    alice_id = resp.headers["location"].split("?")[0].rsplit("/", 1)[1]
    page = client.get("/inbox").text
    assert "secret-plan" not in page and "alice-notes" in page and "needs the publisher role" in page
    promote = {"csrf_token": token, "target": "standards/core"}
    assert client.post("/inbox/promote", data=promote | {"drafts": alice_id}).status_code == 404
    other = client.post("/inbox/promote", data=promote | {"drafts": secret_id})
    assert other.headers["location"] == "/inbox?msg=error-input"
    assert client.post("/inbox/promote", data=promote | {"drafts": "nope"}).headers["location"].endswith("error-input")
    assert db.sql("SELECT count(*) FROM skill_drafts")[0][0] == 2


def test_discard_and_output_is_escaped(admin: TestClient, db: Db) -> None:
    token = csrf(admin.get("/inbox").text)
    evil = zipped(
        {
            "x/SKILL.md": "---\nname: x-ss\ndescription: <script>alert(1)</script> use when testing escaping\n"
            "---\n<img src=x onerror=alert(1)>"
        }
    )
    resp = admin.post("/inbox/upload", data={"csrf_token": token}, files={"file": ("x.skill", evil)})
    draft_url = resp.headers["location"].split("?")[0]
    for html in (admin.get(draft_url).text, admin.get("/inbox").text):
        assert "<script>alert(1)</script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<img src=x" not in admin.get(draft_url).text
    discarded = admin.post(draft_url + "/discard", data={"csrf_token": token})
    assert discarded.headers["location"] == "/inbox?msg=draft-discarded"
    assert admin.get(draft_url).status_code == 404
    assert db.sql("SELECT target_id FROM audit_events WHERE action = 'draft.discarded'") == [("x-ss",)]
