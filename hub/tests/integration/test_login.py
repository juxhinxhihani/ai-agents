import pytest
from fastapi.testclient import TestClient

from tests.conftest import Db, allow, csrf_of, login, new_client
from tests.fakes.github import FakeGitHub

pytestmark = pytest.mark.integration


def test_dashboard_requires_login(client: TestClient) -> None:
    resp = client.get("/?x=1")
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login?next=%2F%3Fx%3D1"


def test_login_page_renders(client: TestClient) -> None:
    resp = client.get("/login?next=/tokens")
    assert resp.status_code == 200
    assert "Continue with GitHub" in resp.text
    assert "/auth/github/start?next=/tokens" in resp.text or "next=%2Ftokens" in resp.text


def test_start_sets_signed_cookie_and_pkce(client: TestClient) -> None:
    resp = client.get("/auth/github/start")
    assert resp.status_code == 303
    loc = resp.headers["location"]
    assert loc.startswith("https://github.test/login/oauth/authorize?")
    assert "code_challenge_method=S256" in loc and "code_challenge=" in loc
    cookie = resp.headers["set-cookie"]
    assert "__Host-ah_login=" in cookie and "Secure" in cookie and "HttpOnly" in cookie


def test_admin_bootstrap_login(client: TestClient, github: FakeGitHub, db: Db) -> None:
    resp = login(client, github, "admin1", "/tokens")
    assert resp.status_code == 303
    assert resp.headers["location"] == "/tokens"
    cookie = resp.headers["set-cookie"]
    assert (
        "__Host-ah_session=" in cookie
        and "HttpOnly" in cookie
        and "Secure" in cookie
        and "samesite=lax" in cookie.lower()
    )
    rows = db.sql("SELECT login, is_admin, github_token_enc FROM users")
    assert rows[0][0] == "admin1" and rows[0][1] is True
    assert rows[0][2] and not rows[0][2].startswith("gho_")  # encrypted at rest
    assert db.sql("SELECT count(*) FROM web_sessions")[0][0] == 1
    assert db.sql("SELECT length(id_hash) FROM web_sessions")[0][0] == 64
    assert client.get("/").status_code == 200


def test_allowlisted_user_logs_in(client: TestClient, github: FakeGitHub, db: Db) -> None:
    allow(db, "alice")
    assert login(client, github, "alice").status_code == 303
    assert db.sql("SELECT is_admin FROM users WHERE login='alice'")[0][0] is False


def test_not_allowlisted_denied_and_audited(client: TestClient, github: FakeGitHub, db: Db) -> None:
    resp = login(client, github, "mallory")
    assert resp.status_code == 403
    assert "not on this hub" in resp.text
    assert db.sql("SELECT count(*) FROM users")[0][0] == 0
    assert db.sql("SELECT target_id FROM audit_events WHERE action='login.denied'")[0][0] == "mallory"


def test_state_mismatch_rejected(client: TestClient, github: FakeGitHub) -> None:
    client.get("/auth/github/start")
    resp = client.get("/auth/github/callback", params={"code": github.issue_code("admin1"), "state": "forged"})
    assert resp.status_code == 400


def test_callback_without_cookie_rejected(app: object, github: FakeGitHub) -> None:
    with new_client(app) as fresh:
        resp = fresh.get("/auth/github/callback", params={"code": github.issue_code("admin1"), "state": "x"})
    assert resp.status_code == 400


def test_bad_code_is_failed_login(client: TestClient, db: Db) -> None:
    start = client.get("/auth/github/start")
    state = start.headers["location"].split("state=")[1].split("&")[0]
    resp = client.get("/auth/github/callback", params={"code": "nope", "state": state})
    assert resp.status_code == 502
    assert db.sql("SELECT count(*) FROM audit_events WHERE action='login.failed'")[0][0] == 1


def test_open_redirect_blocked(client: TestClient, github: FakeGitHub) -> None:
    resp = login(client, github, "admin1", "//evil.example/x")
    assert resp.headers["location"] == "/"


def test_logout_revokes_session(client: TestClient, github: FakeGitHub, db: Db) -> None:
    login(client, github, "admin1")
    token = csrf_of(client)
    resp = client.post("/logout", data={"csrf_token": token})
    assert resp.status_code == 303
    assert db.sql("SELECT revoked_at IS NOT NULL FROM web_sessions")[0][0] is True
    client.cookies.clear()
    assert client.get("/").status_code == 303


def test_post_without_csrf_rejected(client: TestClient, github: FakeGitHub) -> None:
    login(client, github, "admin1")
    assert client.post("/logout", data={}).status_code == 403
    assert client.post("/logout", data={"csrf_token": "wrong"}).status_code == 403


def test_cross_origin_post_rejected(client: TestClient, github: FakeGitHub) -> None:
    login(client, github, "admin1")
    token = csrf_of(client)
    resp = client.post("/logout", data={"csrf_token": token}, headers={"Origin": "https://evil.example"})
    assert resp.status_code == 403


def test_idle_session_expires(client: TestClient, github: FakeGitHub, db: Db) -> None:
    login(client, github, "admin1")
    db.sql("UPDATE web_sessions SET last_seen_at = now() - interval '13 hours'")
    assert client.get("/").status_code == 303


def test_absolute_session_expiry(client: TestClient, github: FakeGitHub, db: Db) -> None:
    login(client, github, "admin1")
    db.sql("UPDATE web_sessions SET expires_at = now() - interval '1 second'")
    assert client.get("/").status_code == 303


def test_login_rotates_session(client: TestClient, github: FakeGitHub, db: Db) -> None:
    login(client, github, "admin1")
    login(client, github, "admin1")
    assert db.sql("SELECT count(*) FILTER (WHERE revoked_at IS NULL), count(*) FROM web_sessions")[0] == (1, 2)


def test_deactivated_user_session_invalid(client: TestClient, github: FakeGitHub, db: Db) -> None:
    login(client, github, "admin1")
    db.sql("UPDATE users SET is_active = false")
    assert client.get("/").status_code == 303


def test_theme_cookie(client: TestClient, github: FakeGitHub) -> None:
    login(client, github, "admin1")
    resp = client.post("/theme", data={"csrf_token": csrf_of(client), "theme": "dark"})
    assert resp.status_code == 303
    assert 'data-theme="dark"' in client.get("/").text


def test_login_rate_limited(client: TestClient) -> None:
    codes = [client.get("/auth/github/start").status_code for _ in range(21)]
    assert codes[-1] == 429 and codes[0] == 303
