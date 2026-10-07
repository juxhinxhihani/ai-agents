import hashlib
import io
import zipfile
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import BASE_URL, Db, allow, login
from tests.fakes.github import FakeGitHub
from tests.helpers import add_member, auth, catalog, ensure_user, grant, pat, plugin_zip

pytestmark = pytest.mark.integration

PUB = ["catalog:read", "skills:read", "catalog:publish", "mcp"]


def publish(client: TestClient, token: str, data: bytes, cat: str = "standards") -> Any:
    return client.post(
        "/api/publish", headers=auth(token), data={"catalog": cat}, files={"file": ("p.zip", data, "application/zip")}
    )


@pytest.fixture
def admin_token(db: Db, client: TestClient) -> str:
    return pat(db, "admin1", [*PUB, "admin"], admin=True)


def test_publish_marketplace_archive_roundtrip(client: TestClient, admin_token: str, db: Db) -> None:
    data = plugin_zip("core", "1.0.0", skills=("git-rules", "quality-gate"))
    resp = publish(client, admin_token, data)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["sha256"] == hashlib.sha256(data).hexdigest()
    assert body["archive_url"] == f"{BASE_URL}/p/standards/core/1.0.0.zip"
    assert sorted(body["skills"]) == ["git-rules", "quality-gate"]

    m = client.get("/m/standards/marketplace.json", headers=auth(admin_token))
    assert m.status_code == 200 and m.headers["cache-control"] == "private, max-age=60"
    doc = m.json()
    assert doc["name"] == "agent-hub-standards" and doc["owner"]["name"] == "Agent Hub"
    entry = doc["plugins"][0]
    assert entry == {
        "name": "core",
        "source": {"source": "archive", "url": f"{BASE_URL}/p/standards/core/1.0.0.zip", "sha256": body["sha256"]},
        "description": "core plugin",
    }
    assert (
        client.get(
            "/m/standards/marketplace.json", headers=auth(admin_token) | {"If-None-Match": m.headers["etag"]}
        ).status_code
        == 304
    )

    archive = client.get("/p/standards/core/1.0.0.zip", headers=auth(admin_token))
    assert archive.status_code == 200 and hashlib.sha256(archive.content).hexdigest() == body["sha256"]
    assert "immutable" in archive.headers["cache-control"]
    assert db.sql("SELECT count(*) FROM plugin_items")[0][0] == 5
    assert db.sql("SELECT count(*) FROM audit_events WHERE action='plugin.published'")[0][0] == 1


def test_version_must_increase(client: TestClient, admin_token: str) -> None:
    assert publish(client, admin_token, plugin_zip(version="1.2.0")).status_code == 201
    dup = publish(client, admin_token, plugin_zip(version="1.2.0"))
    assert dup.status_code == 409
    assert publish(client, admin_token, plugin_zip(version="1.1.9")).status_code == 409
    assert publish(client, admin_token, plugin_zip(version="1.10.0")).status_code == 201


def test_invalid_archive_rejected_and_audited(client: TestClient, admin_token: str, db: Db) -> None:
    resp = publish(client, admin_token, plugin_zip(extra={"leak.md": "AKIA" + "ABCDEFGHIJKLMNOP"}))
    assert resp.status_code == 422 and "secret" in resp.json()["detail"]
    assert db.sql("SELECT count(*) FROM audit_events WHERE action='plugin.publish_rejected'")[0][0] == 1


def test_publisher_cannot_create_new_names(client: TestClient, admin_token: str, db: Db) -> None:
    catalog(db, "client-acme")
    ensure_user(db, "alice")
    grant(db, "client-acme", login="alice", role="publisher")
    alice = pat(db, "alice", PUB)
    assert publish(client, alice, plugin_zip("client-acme"), "client-acme").status_code == 403
    assert publish(client, admin_token, plugin_zip("client-acme"), "client-acme").status_code == 201
    assert publish(client, alice, plugin_zip("client-acme", "1.1.0"), "client-acme").status_code == 201


def test_publish_needs_scope_and_role(client: TestClient, admin_token: str, db: Db) -> None:
    reader = pat(db, "alice", ["catalog:read"])
    resp = publish(client, reader, plugin_zip())
    assert resp.status_code == 403  # standards is visible to alice, so 403
    no_scope = pat(db, "admin1", ["catalog:read"], admin=True)
    denied = publish(client, no_scope, plugin_zip())
    assert denied.status_code == 403 and 'error="insufficient_scope"' in denied.headers["www-authenticate"]


def test_client_catalog_isolation_returns_404_everywhere(client: TestClient, admin_token: str, db: Db) -> None:
    catalog(db, "client-acme")
    assert publish(client, admin_token, plugin_zip("acme-rules"), "client-acme").status_code == 201
    outsider = pat(db, "bob", ["catalog:read", "skills:read", "mcp"])
    for url in [
        "/m/client-acme/marketplace.json",
        "/p/client-acme/acme-rules/1.0.0.zip",
        "/skills/client-acme/bundle.zip",
        "/skills/client-acme/acme-rules/git-rules.skill",
        "/api/catalogs/client-acme/plugins",
        "/m/client-does-not-exist/marketplace.json",
    ]:
        assert client.get(url, headers=auth(outsider)).status_code == 404, url
    assert [c["slug"] for c in client.get("/api/catalogs", headers=auth(outsider)).json()] == ["standards"]


def test_group_grant_gives_access(client: TestClient, admin_token: str, db: Db) -> None:
    catalog(db, "client-acme")
    publish(client, admin_token, plugin_zip("acme-rules"), "client-acme")
    grant(db, "client-acme", group="acme-team")
    add_member(db, "acme-team", "carol")
    carol = pat(db, "carol", ["catalog:read"])
    assert client.get("/m/client-acme/marketplace.json", headers=auth(carol)).status_code == 200


def test_pat_catalog_restriction(client: TestClient, admin_token: str, db: Db) -> None:
    catalog(db, "client-acme")
    restricted = pat(db, "admin1", ["catalog:read"], ["client-acme"], admin=True)
    assert client.get("/m/standards/marketplace.json", headers=auth(restricted)).status_code == 404
    assert client.get("/m/client-acme/marketplace.json", headers=auth(restricted)).status_code == 200


def test_unauthenticated_challenge(client: TestClient) -> None:
    resp = client.get("/m/standards/marketplace.json")
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == (
        f'Bearer resource_metadata="{BASE_URL}/.well-known/oauth-protected-resource", scope="catalog:read"'
    )
    bad = client.get("/m/standards/marketplace.json", headers=auth("ah_pat_nope"))
    assert bad.status_code == 401 and 'error="invalid_token"' in bad.headers["www-authenticate"]


def test_invalid_token_lockout(client: TestClient, db: Db) -> None:
    db.sql(
        "INSERT INTO rate_limit_windows (key, window_start, count) VALUES ('badtoken:testclient', to_timestamp(floor(extract(epoch from now()) / 900) * 900), 50)"
    )
    assert client.get("/m/standards/marketplace.json", headers=auth("ah_pat_x")).status_code == 429


def test_revoked_pat_and_deactivated_user_rejected_immediately(client: TestClient, db: Db) -> None:
    token = pat(db, "alice", ["catalog:read"])
    assert client.get("/m/standards/marketplace.json", headers=auth(token)).status_code == 200
    db.sql("UPDATE api_tokens SET revoked_at = now()")
    assert client.get("/m/standards/marketplace.json", headers=auth(token)).status_code == 401
    token2 = pat(db, "alice", ["catalog:read"])
    db.sql("UPDATE users SET is_active = false WHERE login = 'alice'")
    assert client.get("/m/standards/marketplace.json", headers=auth(token2)).status_code == 401


def test_expired_pat_rejected(client: TestClient, db: Db) -> None:
    token = pat(db, "alice", ["catalog:read"])
    db.sql("UPDATE api_tokens SET expires_at = now() - interval '1 second'")
    assert client.get("/m/standards/marketplace.json", headers=auth(token)).status_code == 401


def test_yank_and_pin(client: TestClient, admin_token: str) -> None:
    publish(client, admin_token, plugin_zip(version="1.0.0"))
    publish(client, admin_token, plugin_zip(version="1.1.0"))

    def current() -> str:
        doc = client.get("/m/standards/marketplace.json", headers=auth(admin_token)).json()
        return str(doc["plugins"][0]["source"]["url"].rsplit("/", 1)[1])

    assert current() == "1.1.0.zip"
    yank = client.post(
        "/api/catalogs/standards/plugins/core/versions/1.1.0/yank",
        headers=auth(admin_token),
        json={"reason": "broken hook"},
    )
    assert yank.status_code == 200 and current() == "1.0.0.zip"
    assert client.get("/p/standards/core/1.1.0.zip", headers=auth(admin_token)).status_code == 200  # still downloadable
    pin = client.put("/api/catalogs/standards/pins/core", headers=auth(admin_token), json={"version": "1.1.0"})
    assert pin.status_code == 200 and current() == "1.1.0.zip"  # pin wins even over a yank
    assert client.delete("/api/catalogs/standards/pins/core", headers=auth(admin_token)).status_code == 200
    assert current() == "1.0.0.zip"
    assert (
        client.put(
            "/api/catalogs/standards/pins/core", headers=auth(admin_token), json={"version": "9.9.9"}
        ).status_code
        == 404
    )


def test_skills_bundle_and_single_skill(client: TestClient, admin_token: str) -> None:
    publish(client, admin_token, plugin_zip("core", skills=("git-rules",)))
    publish(client, admin_token, plugin_zip("design", skills=("git-rules", "brandkit")))
    bundle = client.get("/skills/standards/bundle.zip", headers=auth(admin_token))
    assert bundle.status_code == 200
    names = sorted(zipfile.ZipFile(io.BytesIO(bundle.content)).namelist())
    assert "brandkit/SKILL.md" in names
    assert "core-git-rules/SKILL.md" in names and "design-git-rules/references/detail.md" in names
    again = client.get("/skills/standards/bundle.zip", headers=auth(admin_token))
    assert again.content == bundle.content  # deterministic
    assert (
        client.get(
            "/skills/standards/bundle.zip", headers=auth(admin_token) | {"If-None-Match": bundle.headers["etag"]}
        ).status_code
        == 304
    )
    single = client.get("/skills/standards/design/brandkit.skill", headers=auth(admin_token))
    assert sorted(zipfile.ZipFile(io.BytesIO(single.content)).namelist()) == [
        "brandkit/SKILL.md",
        "brandkit/references/detail.md",
    ]
    assert client.get("/skills/standards/design/nope.skill", headers=auth(admin_token)).status_code == 404


def test_bundle_requires_skills_scope(client: TestClient, db: Db) -> None:
    token = pat(db, "alice", ["catalog:read"])
    resp = client.get("/skills/standards/bundle.zip", headers=auth(token))
    assert resp.status_code == 403 and 'scope="skills:read"' in resp.headers["www-authenticate"]


def test_web_session_can_download(client: TestClient, github: FakeGitHub, db: Db) -> None:
    allow(db, "alice")
    login(client, github, "alice")
    assert client.get("/m/standards/marketplace.json").status_code == 200


def test_admin_creates_catalog(client: TestClient, admin_token: str, db: Db) -> None:
    resp = client.post(
        "/api/catalogs",
        headers=auth(admin_token),
        json={"slug": "client-pils", "kind": "client", "display_name": "PILS"},
    )
    assert resp.status_code == 201 and resp.json()["marketplace_url"] == f"{BASE_URL}/m/client-pils/marketplace.json"
    assert (
        client.post(
            "/api/catalogs",
            headers=auth(admin_token),
            json={"slug": "client-pils", "kind": "client", "display_name": "x"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/catalogs", headers=auth(admin_token), json={"slug": "pils", "kind": "client", "display_name": "x"}
        ).status_code
        == 422
    )
    user = pat(db, "alice", ["catalog:read"])
    assert (
        client.post(
            "/api/catalogs", headers=auth(user), json={"slug": "client-x", "kind": "client", "display_name": "x"}
        ).status_code
        == 404
    )


def test_openapi_admin_only(client: TestClient, admin_token: str, db: Db) -> None:
    assert client.get("/api/openapi.json", headers=auth(admin_token)).json()["info"]["title"] == "Agent Hub API"
    assert client.get("/api/openapi.json", headers=auth(pat(db, "alice", ["catalog:read"]))).status_code == 404


def test_me(client: TestClient, admin_token: str) -> None:
    me = client.get("/api/me", headers=auth(admin_token)).json()
    assert me["login"] == "admin1" and me["is_admin"] is True and "admin" in me["scopes"]
