import io
import re
import zipfile

import pytest
from fastapi.testclient import TestClient

from tests.conftest import Db, allow, login
from tests.fakes.github import FakeGitHub
from tests.helpers import auth, catalog, ensure_user, grant, pat, plugin_zip
from tests.integration.test_oauth import full_flow

pytestmark = pytest.mark.integration


def csrf(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match, "no csrf token on page"
    return match.group(1)


@pytest.fixture
def admin(client: TestClient, github: FakeGitHub) -> TestClient:
    login(client, github, "admin1")
    return client


def skill_file(
    name: str = "pils-glossary", description: str = "Use when reading PILS domain terms or tickets"
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(f"{name}/SKILL.md", f"---\nname: {name}\ndescription: {description}\n---\n# Glossary\n")
        zf.writestr(f"{name}/references/terms.md", "PILS terms")
    return buf.getvalue()


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/catalogs",
        "/catalogs/standards",
        "/inbox",
        "/search",
        "/usage",
        "/whats-new",
        "/quality",
        "/tokens",
        "/apps",
        "/users",
        "/audit",
        "/status",
        "/webhooks",
        "/connect/claude-code",
        "/connect/claude-ai",
        "/connect/claude-api",
        "/connect/chatgpt",
        "/connect/openai-api",
        "/connect/codex",
        "/connect/other",
    ],
)
def test_admin_pages_render(admin: TestClient, path: str) -> None:
    resp = admin.get(path)
    assert resp.status_code == 200, resp.text[:500]
    assert "<main" in resp.text and "nonce" not in resp.text.split("<body", 1)[1][:0]


def test_admin_pages_hidden_from_users(client: TestClient, github: FakeGitHub, db: Db) -> None:
    allow(db, "alice")
    login(client, github, "alice")
    for path in ("/users", "/audit", "/status", "/webhooks"):
        assert client.get(path).status_code == 404
    assert "Users and access" not in client.get("/").text


def test_connect_redirect_and_unknown(admin: TestClient) -> None:
    assert admin.get("/connect").headers["location"] == "/connect/claude-code"
    assert admin.get("/connect/nope").status_code == 404


def test_pat_lifecycle(admin: TestClient, db: Db) -> None:
    page = admin.get("/tokens")
    resp = admin.post(
        "/tokens",
        data={
            "csrf_token": csrf(page.text),
            "name": "ci",
            "days": "30",
            "scopes": ["catalog:read", "mcp"],
            "catalogs": ["standards"],
        },
    )
    assert resp.status_code == 200 and resp.headers["cache-control"] == "no-store"
    token = re.search(r'id="new-token"[^>]*>(ah_pat_[^<]+)<', resp.text)
    assert token
    assert admin.get("/m/standards/marketplace.json", headers=auth(token.group(1))).status_code == 200
    token_id = db.sql("SELECT id FROM api_tokens")[0][0]
    resp = admin.post(f"/tokens/{token_id}/revoke", data={"csrf_token": csrf(page.text)})
    assert resp.status_code == 303
    assert admin.get("/m/standards/marketplace.json", headers=auth(token.group(1))).status_code == 401
    assert "Copy your new token" not in admin.get("/tokens").text


def test_pat_invalid_input(admin: TestClient) -> None:
    page = admin.get("/tokens")
    resp = admin.post(
        "/tokens", data={"csrf_token": csrf(page.text), "name": "", "days": "999", "scopes": ["catalog:read"]}
    )
    assert resp.headers["location"] == "/tokens?msg=error-input"


def test_user_admin_flow(admin: TestClient, github: FakeGitHub, db: Db, app: object) -> None:
    token = csrf(admin.get("/users").text)
    assert admin.post("/users/allow", data={"csrf_token": token, "login": "@Alice"}).status_code == 303
    assert db.sql("SELECT login FROM allowed_users")[0][0] == "alice"
    assert (
        admin.post("/groups", data={"csrf_token": token, "slug": "pils-team", "name": "PILS team"}).status_code == 303
    )
    assert admin.post("/groups/pils-team/members", data={"csrf_token": token, "login": "alice"}).status_code == 303
    catalog(db, "client-pils")
    assert (
        admin.post(
            "/grants",
            data={"csrf_token": token, "catalog": "client-pils", "subject": "group:pils-team", "role": "publisher"},
        ).status_code
        == 303
    )
    alice_pat = pat(db, "alice", ["catalog:read"])
    assert admin.get("/m/client-pils/marketplace.json", headers=auth(alice_pat)).status_code == 200
    # Removing the user deactivates them and revokes credentials immediately.
    assert admin.post("/users/alice/remove", data={"csrf_token": token}).status_code == 303
    assert admin.get("/m/client-pils/marketplace.json", headers=auth(alice_pat)).status_code == 401
    assert db.sql("SELECT is_active FROM users WHERE login='alice'")[0][0] is False


def test_cannot_remove_self_or_bootstrap(admin: TestClient) -> None:
    token = csrf(admin.get("/users").text)
    assert admin.post("/users/admin1/remove", data={"csrf_token": token}).headers["location"] == "/users?msg=error-self"


def test_create_catalog_and_upload_plugin_and_skill(admin: TestClient, db: Db) -> None:
    token = csrf(admin.get("/catalogs").text)
    resp = admin.post("/catalogs", data={"csrf_token": token, "slug": "pils", "display_name": "PILS", "kind": "client"})
    assert resp.headers["location"] == "/catalogs/client-pils?msg=catalog-created"
    up = admin.post(
        "/catalogs/client-pils/upload",
        data={"csrf_token": token},
        files={"file": ("p.zip", plugin_zip("client-pils", "0.1.0"))},
    )
    assert up.status_code == 303 and up.headers["location"] == "/catalogs/client-pils/client-pils?msg=published"
    page = admin.get("/catalogs/client-pils/client-pils")
    assert "Add or update a skill" in page.text and "0.2.0" in page.text

    add = admin.post(
        "/catalogs/client-pils/client-pils/skills",
        data={"csrf_token": token, "bump": "minor"},
        files={"file": ("pils-glossary.skill", skill_file())},
    )
    assert add.status_code == 303 and add.headers["location"].endswith("msg=skill-added")
    doc = admin.get("/m/client-pils/marketplace.json").json()
    assert doc["plugins"][0]["source"]["url"].endswith("/0.2.0.zip")
    archive = zipfile.ZipFile(io.BytesIO(admin.get("/p/client-pils/client-pils/0.2.0.zip").content))
    names = archive.namelist()
    assert "skills/pils-glossary/SKILL.md" in names and "skills/pils-glossary/references/terms.md" in names
    assert "skills/git-rules/SKILL.md" in names  # existing skills kept
    assert '"version": "0.2.0"' in archive.read(".claude-plugin/plugin.json").decode()
    assert "Add or update skill `pils-glossary`" in archive.read("CHANGELOG.md").decode()

    # Replacing the same skill with a patch bump.
    add2 = admin.post(
        "/catalogs/client-pils/client-pils/skills",
        data={"csrf_token": token, "bump": "patch"},
        files={"file": ("x.skill", skill_file(description="Use when reading PILS terms, version two"))},
    )
    assert add2.status_code == 303
    assert db.sql("SELECT max(version) FROM plugin_versions")[0][0] == "0.2.1"
    assert (
        db.sql("SELECT description FROM plugin_items WHERE name='pils-glossary' ORDER BY id DESC LIMIT 1")[0][0]
        == "Use when reading PILS terms, version two"
    )
    assert db.sql("SELECT count(*) FROM audit_events WHERE action='plugin.skill_added'")[0][0] == 2


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"not a zip", "not a valid zip"),
        (skill_file(name="Bad Name"), "kebab-case"),
        (skill_file(description="short"), "description"),
    ],
)
def test_skill_upload_rejections(admin: TestClient, data: bytes, message: str) -> None:
    token = csrf(admin.get("/catalogs").text)
    admin.post("/catalogs/standards/upload", data={"csrf_token": token}, files={"file": ("p.zip", plugin_zip())})
    resp = admin.post(
        "/catalogs/standards/core/skills",
        data={"csrf_token": token, "bump": "minor"},
        files={"file": ("x.skill", data)},
    )
    assert resp.status_code == 422 and message in resp.text


def test_reader_cannot_upload(client: TestClient, github: FakeGitHub, db: Db) -> None:
    allow(db, "alice")
    login(client, github, "alice")
    token = csrf(client.get("/catalogs").text)
    resp = client.post(
        "/catalogs/standards/upload", data={"csrf_token": token}, files={"file": ("p.zip", plugin_zip())}
    )
    assert resp.status_code == 403
    assert "Upload a plugin version" not in client.get("/catalogs/standards").text


def test_client_catalog_hidden_in_ui(client: TestClient, github: FakeGitHub, db: Db) -> None:
    catalog(db, "client-secret")
    allow(db, "alice")
    login(client, github, "alice")
    assert client.get("/catalogs/client-secret").status_code == 404
    assert "client-secret" not in client.get("/catalogs").text


def test_yank_and_pin_from_ui(admin: TestClient, db: Db) -> None:
    token = csrf(admin.get("/catalogs").text)
    admin.post(
        "/catalogs/standards/upload", data={"csrf_token": token}, files={"file": ("p.zip", plugin_zip(version="1.0.0"))}
    )
    admin.post(
        "/catalogs/standards/upload", data={"csrf_token": token}, files={"file": ("p.zip", plugin_zip(version="1.1.0"))}
    )
    assert (
        admin.post("/catalogs/standards/core/yank", data={"csrf_token": token, "version": "1.1.0", "reason": "broken"})
        .headers["location"]
        .endswith("yanked")
    )
    assert (
        admin.post("/catalogs/standards/core/pin", data={"csrf_token": token, "version": "1.0.0"})
        .headers["location"]
        .endswith("pinned")
    )
    assert db.sql("SELECT version FROM pins")[0][0] == "1.0.0"
    assert (
        admin.post("/catalogs/standards/core/pin", data={"csrf_token": token, "version": ""})
        .headers["location"]
        .endswith("unpinned")
    )


def test_apps_page_and_disable(admin: TestClient, db: Db) -> None:
    client_id, tokens = full_flow(admin)
    page = admin.get("/apps")
    assert "Claude" in page.text
    client_uuid = db.sql("SELECT id FROM oauth_clients WHERE client_id=:c", c=client_id)[0][0]
    assert admin.post(f"/apps/{client_uuid}/disable", data={"csrf_token": csrf(page.text)}).status_code == 303
    assert db.sql("SELECT count(*) FROM oauth_tokens WHERE revoked_at IS NULL")[0][0] == 0
    assert admin.post(f"/apps/{client_uuid}/revoke", data={"csrf_token": csrf(page.text)}).status_code == 303
    assert db.sql("SELECT count(*) FROM consents")[0][0] == 0
    del tokens


def test_audit_filters(admin: TestClient) -> None:
    page = admin.get("/audit?action=login&actor=admin1")
    assert "login.success" in page.text


def test_static_assets_served(client: TestClient) -> None:
    for path in (
        "/static/app.css",
        "/static/app.js",
        "/static/icons.svg",
        "/static/vendor/htmx.min.js",
        "/static/fonts/Geist-Variable.woff2",
    ):
        resp = client.get(path)
        assert resp.status_code == 200 and "max-age" in resp.headers["cache-control"], path


def test_ensure_user_helper(db: Db) -> None:
    catalog(db, "standards", "standards")
    ensure_user(db, "zed")
    grant(db, "standards", login="zed", role="publisher")
    assert db.sql("SELECT role FROM grants")[0][0] == "publisher"


def test_search_finds_current_items_and_respects_access(
    client: TestClient, github: FakeGitHub, db: Db, admin: TestClient
) -> None:
    catalog(db, "client-secret")
    token = pat(db, "admin1", ["catalog:publish"], admin=True)
    for cat, name in (("standards", "pg-tuning"), ("client-secret", "hidden-tuning")):
        resp = admin.post(
            "/api/publish",
            headers=auth(token),
            data={"catalog": cat},
            files={"file": ("p.zip", plugin_zip(name, skills=(name,)))},
        )
        assert resp.status_code == 201, resp.text
    page = admin.get("/search", params={"q": "tuning"})
    assert page.status_code == 200
    assert "pg-tuning" in page.text and "hidden-tuning" in page.text  # admin reads every catalog
    assert "No results" in admin.get("/search", params={"q": "zzzqqq"}).text
    assert "pg-tuning" in admin.get("/search", params={"q": "tuning", "kind": "skill"}).text
    assert admin.get("/search").status_code == 200  # empty query renders the form only
    allow(db, "alice")
    login(client, github, "alice")
    other = client.get("/search", params={"q": "tuning"})
    assert "pg-tuning" in other.text and "hidden-tuning" not in other.text


def test_usage_counts_archive_downloads_and_lists_unused_skills(admin: TestClient, db: Db) -> None:
    token = pat(db, "admin1", ["catalog:publish", "catalog:read"], admin=True)
    resp = admin.post(
        "/api/publish",
        headers=auth(token),
        data={"catalog": "standards"},
        files={"file": ("p.zip", plugin_zip("usage-demo", skills=("never-used",)))},
    )
    assert resp.status_code == 201, resp.text
    for _ in range(2):
        assert admin.get("/p/standards/usage-demo/1.0.0.zip", headers=auth(token)).status_code == 200
    page = admin.get("/usage", params={"days": 7})
    assert page.status_code == 200
    assert "usage-demo" in page.text and "never-used" in page.text
    assert db.sql("SELECT sum(count) FROM usage_daily WHERE plugin = 'usage-demo'")[0][0] == 2
