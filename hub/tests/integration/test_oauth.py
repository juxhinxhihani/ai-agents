import base64
import hashlib
import json
import secrets
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fastapi.testclient import TestClient

from agent_hub.auth.github import GitHubProvider
from agent_hub.config import Settings
from agent_hub.main import create_app
from tests.conftest import BASE_URL, Db, allow, login
from tests.fakes.github import FakeGitHub

pytestmark = pytest.mark.integration

REDIRECT = "https://claude.ai/api/mcp/auth_callback"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"


def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def register(client: TestClient, **overrides: Any) -> dict[str, Any]:
    body = {
        "client_name": "Claude",
        "redirect_uris": [REDIRECT],
        "token_endpoint_auth_method": "none",
        "grant_types": ["authorization_code", "refresh_token"],
    } | overrides
    resp = client.post("/oauth/register", json=body)
    assert resp.status_code == 201, resp.text
    return dict(resp.json())


def form_field(html: str, name: str) -> str:
    marker = f'name="{name}" value="'
    start = html.index(marker) + len(marker)
    return html[start : html.index('"', start)]


def authorize(
    client: TestClient,
    client_id: str,
    challenge: str,
    *,
    scope: str | None = "mcp",
    resource: str | None = None,
    approve: bool = True,
) -> Any:
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT,
        "state": "st4te",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "resource": resource or f"{BASE_URL}/mcp",
    }
    if scope is not None:
        params["scope"] = scope
    resp = client.get("/oauth/authorize", params=params)
    if resp.status_code == 200:  # consent screen
        resp = client.post(
            "/oauth/authorize",
            data={
                "csrf_token": form_field(resp.text, "csrf_token"),
                "pending": form_field(resp.text, "pending"),
                "decision": "approve" if approve else "deny",
            },
        )
    return resp


def code_from(resp: Any) -> dict[str, str]:
    assert resp.status_code == 303, resp.text
    loc = resp.headers["location"]
    assert loc.startswith(REDIRECT)
    return {k: v[0] for k, v in parse_qs(urlsplit(loc).query).items()}


def exchange(client: TestClient, client_id: str, code: str, verifier: str, **extra: str) -> Any:
    return client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "code": code,
            "code_verifier": verifier,
            "redirect_uri": REDIRECT,
            "resource": f"{BASE_URL}/mcp",
        }
        | extra,
    )


@pytest.fixture
def admin(client: TestClient, github: FakeGitHub) -> TestClient:
    login(client, github, "admin1")
    return client


def full_flow(client: TestClient, scope: str = "mcp") -> tuple[str, dict[str, Any]]:
    reg = register(client)
    verifier, challenge = pkce()
    params = code_from(authorize(client, reg["client_id"], challenge, scope=scope))
    tokens = exchange(client, reg["client_id"], params["code"], verifier)
    assert tokens.status_code == 200, tokens.text
    return reg["client_id"], tokens.json()


# ---------------------------------------------------------------- metadata


def test_authorization_server_metadata(client: TestClient) -> None:
    doc = client.get("/.well-known/oauth-authorization-server").json()
    assert doc["issuer"] == BASE_URL
    assert doc["code_challenge_methods_supported"] == ["S256"]
    assert doc["client_id_metadata_document_supported"] is True
    assert doc["authorization_response_iss_parameter_supported"] is True
    assert DEVICE_GRANT in doc["grant_types_supported"]
    assert doc["registration_endpoint"] == f"{BASE_URL}/oauth/register"


def test_protected_resource_metadata(client: TestClient) -> None:
    mcp = client.get("/.well-known/oauth-protected-resource/mcp")
    assert mcp.json() == {
        "resource": f"{BASE_URL}/mcp",
        "authorization_servers": [BASE_URL],
        "scopes_supported": ["mcp", "skills:draft"],
        "bearer_methods_supported": ["header"],
        "resource_name": "Agent Hub MCP",
        "resource_documentation": f"{BASE_URL}/connect",
    }
    assert mcp.headers["access-control-allow-origin"] == "*"
    root = client.get("/.well-known/oauth-protected-resource").json()
    assert root["resource"] == BASE_URL


def test_cors_preflight_on_token_endpoint(client: TestClient) -> None:
    resp = client.options(
        "/oauth/token", headers={"Origin": "http://localhost:6274", "Access-Control-Request-Method": "POST"}
    )
    assert resp.status_code == 204
    assert resp.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-credentials" not in resp.headers


# ---------------------------------------------------------------- DCR


def test_dcr_public_client(client: TestClient, db: Db) -> None:
    reg = register(client)
    assert reg["client_id"].startswith("ahc_") and "client_secret" not in reg
    assert db.sql("SELECT registered_via FROM oauth_clients WHERE client_id=:c", c=reg["client_id"])[0][0] == "dcr"


def test_dcr_confidential_client_gets_hashed_secret(client: TestClient, db: Db) -> None:
    reg = register(client, token_endpoint_auth_method="client_secret_basic")
    assert reg["client_secret"]
    stored = db.sql("SELECT client_secret_hash FROM oauth_clients WHERE client_id=:c", c=reg["client_id"])[0][0]
    assert stored == hashlib.sha256(reg["client_secret"].encode()).hexdigest()


@pytest.mark.parametrize(
    "redirect",
    [
        "https://evil.example/cb",
        "http://claude.ai/cb",
        "https://claude.ai/cb#frag",
        "https://user@claude.ai/cb",
        "javascript:alert(1)",
    ],
)
def test_dcr_rejects_bad_redirects(client: TestClient, redirect: str) -> None:
    resp = client.post("/oauth/register", json={"client_name": "x", "redirect_uris": [redirect]})
    assert resp.status_code == 400
    assert resp.json()["error"] == "invalid_redirect_uri"


def test_dcr_allows_loopback(client: TestClient) -> None:
    register(client, redirect_uris=["http://127.0.0.1:33418/callback", "http://localhost/cb"])


@pytest.mark.parametrize(
    "body",
    [
        {"redirect_uris": "not-a-list"},
        {"redirect_uris": [REDIRECT], "grant_types": ["client_credentials"]},
        {"redirect_uris": [REDIRECT], "response_types": ["token"]},
        {"redirect_uris": [REDIRECT], "token_endpoint_auth_method": "private_key_jwt"},
    ],
)
def test_dcr_rejects_bad_metadata(client: TestClient, body: dict[str, Any]) -> None:
    assert client.post("/oauth/register", json=body).status_code == 400


def test_dcr_rate_limited(client: TestClient) -> None:
    statuses = [client.post("/oauth/register", json={"redirect_uris": [REDIRECT]}).status_code for _ in range(11)]
    assert statuses[:10] == [201] * 10 and statuses[10] == 429


# ---------------------------------------------------------------- authorization code + PKCE


def test_authorize_requires_login(client: TestClient) -> None:
    reg = register(client)
    _, challenge = pkce()
    resp = authorize(client, reg["client_id"], challenge)
    assert resp.status_code == 303 and resp.headers["location"].startswith("/login?next=%2Foauth%2Fauthorize")


def test_full_code_flow_with_consent(admin: TestClient, db: Db) -> None:
    reg = register(admin)
    verifier, challenge = pkce()
    consent = admin.get(
        "/oauth/authorize",
        params={
            "response_type": "code",
            "client_id": reg["client_id"],
            "redirect_uri": REDIRECT,
            "state": "s",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "resource": f"{BASE_URL}/mcp",
            "scope": "mcp",
        },
    )
    assert consent.status_code == 200
    assert "Allow Claude to access Agent Hub?" in consent.text and "claude.ai" in consent.text
    params = code_from(authorize(admin, reg["client_id"], challenge))
    assert params["state"] == "st4te" and params["iss"] == BASE_URL
    tokens = exchange(admin, reg["client_id"], params["code"], verifier)
    body = tokens.json()
    assert tokens.headers["cache-control"] == "no-store"
    assert body["access_token"].startswith("ah_at_") and body["refresh_token"].startswith("ah_rt_")
    assert body["token_type"] == "Bearer" and body["expires_in"] == 3600 and body["scope"] == "mcp"
    stored = db.sql("SELECT access_hash, resource FROM oauth_tokens")[0]
    assert stored[0] == hashlib.sha256(body["access_token"].encode()).hexdigest()
    assert stored[1] == f"{BASE_URL}/mcp"
    assert db.sql("SELECT count(*) FROM consents")[0][0] == 1
    # Consent is remembered: second authorization skips the screen.
    _, challenge2 = pkce()
    again = admin.get(
        "/oauth/authorize",
        params={
            "response_type": "code",
            "client_id": reg["client_id"],
            "redirect_uri": REDIRECT,
            "code_challenge": challenge2,
            "code_challenge_method": "S256",
            "scope": "mcp",
            "resource": f"{BASE_URL}/mcp",
        },
    )
    assert again.status_code == 303 and "code=" in again.headers["location"]


def test_deny_consent(admin: TestClient) -> None:
    reg = register(admin)
    _, challenge = pkce()
    params = code_from(authorize(admin, reg["client_id"], challenge, approve=False))
    assert params["error"] == "access_denied" and params["state"] == "st4te"


def test_pkce_required(admin: TestClient) -> None:
    reg = register(admin)
    resp = admin.get(
        "/oauth/authorize",
        params={
            "response_type": "code",
            "client_id": reg["client_id"],
            "redirect_uri": REDIRECT,
            "code_challenge_method": "plain",
            "code_challenge": "x" * 50,
        },
    )
    assert code_from(resp)["error"] == "invalid_request"


def test_unknown_client_and_redirect_mismatch_render_errors(admin: TestClient) -> None:
    assert admin.get("/oauth/authorize", params={"client_id": "nope", "redirect_uri": REDIRECT}).status_code == 400
    reg = register(admin)
    resp = admin.get(
        "/oauth/authorize", params={"client_id": reg["client_id"], "redirect_uri": "https://claude.ai/other"}
    )
    assert resp.status_code == 400  # never redirect to an unregistered URI


def test_invalid_scope_and_resource(admin: TestClient) -> None:
    reg = register(admin)
    _, challenge = pkce()
    assert code_from(authorize(admin, reg["client_id"], challenge, scope="mcp superpowers"))["error"] == "invalid_scope"
    assert (
        code_from(authorize(admin, reg["client_id"], challenge, resource="https://other.example/mcp"))["error"]
        == "invalid_target"
    )


def test_dcr_client_never_gets_admin_scope(admin: TestClient) -> None:
    _, tokens = full_flow(admin, scope="mcp admin")
    assert tokens["scope"] == "mcp"


def test_wrong_verifier_rejected(admin: TestClient) -> None:
    reg = register(admin)
    _, challenge = pkce()
    params = code_from(authorize(admin, reg["client_id"], challenge))
    resp = exchange(admin, reg["client_id"], params["code"], "w" * 50)
    assert resp.status_code == 400 and resp.json()["error"] == "invalid_grant"


def test_redirect_and_resource_must_match(admin: TestClient) -> None:
    reg = register(admin)
    verifier, challenge = pkce()
    code = code_from(authorize(admin, reg["client_id"], challenge))["code"]
    assert (
        exchange(admin, reg["client_id"], code, verifier, redirect_uri="https://claude.ai/x").json()["error"]
        == "invalid_grant"
    )
    code = code_from(authorize(admin, reg["client_id"], challenge))["code"]
    assert exchange(admin, reg["client_id"], code, verifier, resource=BASE_URL).json()["error"] == "invalid_target"


def test_code_reuse_revokes_tokens(admin: TestClient, db: Db) -> None:
    reg = register(admin)
    verifier, challenge = pkce()
    code = code_from(authorize(admin, reg["client_id"], challenge))["code"]
    assert exchange(admin, reg["client_id"], code, verifier).status_code == 200
    second = exchange(admin, reg["client_id"], code, verifier)
    assert second.json()["error"] == "invalid_grant"
    assert db.sql("SELECT count(*) FROM oauth_tokens WHERE revoked_at IS NULL")[0][0] == 0


def test_expired_code(admin: TestClient, db: Db) -> None:
    reg = register(admin)
    verifier, challenge = pkce()
    code = code_from(authorize(admin, reg["client_id"], challenge))["code"]
    db.sql("UPDATE oauth_auth_codes SET expires_at = now() - interval '1 second'")
    assert exchange(admin, reg["client_id"], code, verifier).json()["error"] == "invalid_grant"


def test_confidential_client_requires_secret(admin: TestClient) -> None:
    reg = register(admin, token_endpoint_auth_method="client_secret_basic")
    verifier, challenge = pkce()
    code = code_from(authorize(admin, reg["client_id"], challenge))["code"]
    bad = exchange(admin, reg["client_id"], code, verifier)
    assert bad.status_code == 401 and bad.json()["error"] == "invalid_client"
    basic = base64.b64encode(f"{reg['client_id']}:{reg['client_secret']}".encode()).decode()
    good = admin.post(
        "/oauth/token",
        data={"grant_type": "authorization_code", "code": code, "code_verifier": verifier, "redirect_uri": REDIRECT},
        headers={"Authorization": f"Basic {basic}"},
    )
    assert good.status_code == 200, good.text


# ---------------------------------------------------------------- refresh rotation


def refresh(client: TestClient, client_id: str, token: str, **extra: str) -> Any:
    return client.post(
        "/oauth/token", data={"grant_type": "refresh_token", "client_id": client_id, "refresh_token": token} | extra
    )


def test_refresh_rotation_and_reuse_detection(admin: TestClient, db: Db) -> None:
    client_id, first = full_flow(admin)
    second = refresh(admin, client_id, first["refresh_token"])
    assert second.status_code == 200
    rotated = second.json()
    assert rotated["refresh_token"] != first["refresh_token"]
    # Reusing the old refresh token revokes the whole family, including the new tokens.
    reuse = refresh(admin, client_id, first["refresh_token"])
    assert reuse.json()["error"] == "invalid_grant"
    assert refresh(admin, client_id, rotated["refresh_token"]).json()["error"] == "invalid_grant"
    assert db.sql("SELECT count(*) FROM oauth_tokens WHERE revoked_at IS NULL")[0][0] == 0
    assert db.sql("SELECT count(*) FROM audit_events WHERE action='oauth.refresh.reuse_detected'")[0][0] == 1


def test_refresh_scope_can_only_narrow(admin: TestClient) -> None:
    client_id, first = full_flow(admin, scope="mcp catalog:read")
    assert refresh(admin, client_id, first["refresh_token"], scope="mcp admin").json()["error"] == "invalid_grant"


def test_refresh_absolute_lifetime(admin: TestClient, db: Db) -> None:
    client_id, first = full_flow(admin)
    db.sql("UPDATE oauth_tokens SET family_expires_at = now() - interval '1 second'")
    assert refresh(admin, client_id, first["refresh_token"]).json()["error"] == "invalid_grant"


def test_refresh_other_client_rejected(admin: TestClient) -> None:
    _, first = full_flow(admin)
    other = register(admin)
    assert refresh(admin, other["client_id"], first["refresh_token"]).json()["error"] == "invalid_grant"


def test_deactivated_user_cannot_refresh(admin: TestClient, db: Db) -> None:
    client_id, first = full_flow(admin)
    db.sql("UPDATE users SET is_active = false")
    assert refresh(admin, client_id, first["refresh_token"]).json()["error"] == "invalid_grant"


# ---------------------------------------------------------------- revocation and introspection


def test_revocation(admin: TestClient, db: Db) -> None:
    client_id, first = full_flow(admin)
    resp = admin.post("/oauth/revoke", data={"client_id": client_id, "token": first["refresh_token"]})
    assert resp.status_code == 200
    assert db.sql("SELECT count(*) FROM oauth_tokens WHERE revoked_at IS NULL")[0][0] == 0
    assert admin.post("/oauth/revoke", data={"client_id": client_id, "token": "unknown"}).status_code == 200


def test_introspection_requires_admin_token(admin: TestClient) -> None:
    _, first = full_flow(admin)
    assert admin.post("/oauth/introspect", data={"token": first["access_token"]}).status_code == 401


# ---------------------------------------------------------------- device flow


def device_start(client: TestClient, scope: str = "catalog:read skills:read mcp") -> dict[str, Any]:
    resp = client.post(
        "/oauth/device_authorization", data={"client_id": "agent-hub-cli", "scope": scope, "resource": BASE_URL}
    )
    assert resp.status_code == 200, resp.text
    return dict(resp.json())


def poll(client: TestClient, device_code: str) -> Any:
    return client.post(
        "/oauth/token", data={"grant_type": DEVICE_GRANT, "client_id": "agent-hub-cli", "device_code": device_code}
    )


def approve_device(client: TestClient, user_code: str, decision: str = "approve") -> Any:
    page = client.get(f"/device?user_code={user_code}")
    assert page.status_code == 200 and user_code in page.text
    consent = client.post(
        "/device",
        data={"csrf_token": form_field(page.text, "csrf_token"), "user_code": user_code.lower().replace("-", "")},
    )
    assert consent.status_code == 200, consent.text
    return client.post(
        "/device/decision",
        data={
            "csrf_token": form_field(consent.text, "csrf_token"),
            "pending": form_field(consent.text, "pending"),
            "decision": decision,
        },
    )


def test_device_flow(admin: TestClient, db: Db) -> None:
    start = device_start(admin)
    assert len(start["user_code"]) == 9 and start["user_code"][4] == "-"
    assert start["verification_uri"] == f"{BASE_URL}/device" and start["interval"] == 5
    assert poll(admin, start["device_code"]).json()["error"] == "authorization_pending"
    assert poll(admin, start["device_code"]).json()["error"] == "slow_down"  # polled too fast
    done = approve_device(admin, start["user_code"])
    assert "You can close this tab" in done.text
    db.sql("UPDATE oauth_device_codes SET last_polled_at = now() - interval '1 minute'")
    tokens = poll(admin, start["device_code"])
    assert tokens.status_code == 200 and tokens.json()["access_token"].startswith("ah_at_")
    db.sql("UPDATE oauth_device_codes SET last_polled_at = now() - interval '1 minute'")
    assert poll(admin, start["device_code"]).json()["error"] == "invalid_grant"  # single use


def test_device_denied(admin: TestClient, db: Db) -> None:
    start = device_start(admin)
    approve_device(admin, start["user_code"], "deny")
    db.sql("UPDATE oauth_device_codes SET last_polled_at = now() - interval '1 minute'")
    assert poll(admin, start["device_code"]).json()["error"] == "access_denied"


def test_device_expired(admin: TestClient, db: Db) -> None:
    start = device_start(admin)
    db.sql("UPDATE oauth_device_codes SET expires_at = now() - interval '1 second'")
    assert poll(admin, start["device_code"]).json()["error"] == "expired_token"


def test_device_flow_not_for_dcr_clients(admin: TestClient) -> None:
    reg = register(admin)
    resp = admin.post("/oauth/device_authorization", data={"client_id": reg["client_id"]})
    assert resp.json()["error"] == "unauthorized_client"


def test_device_page_bad_code(admin: TestClient) -> None:
    page = admin.get("/device")
    resp = admin.post("/device", data={"csrf_token": form_field(page.text, "csrf_token"), "user_code": "ZZZZ-ZZZZ"})
    assert resp.status_code == 400 and "not valid" in resp.text


def test_non_admin_device_scope_drops_admin(client: TestClient, github: FakeGitHub, db: Db) -> None:
    allow(db, "alice")
    login(client, github, "alice")
    start = device_start(client, scope="mcp admin")
    approve_device(client, start["user_code"])
    db.sql("UPDATE oauth_device_codes SET last_polled_at = now() - interval '1 minute'")
    assert poll(client, start["device_code"]).json()["scope"] == "mcp"


# ---------------------------------------------------------------- CIMD


def test_client_id_metadata_document(settings: Settings, github: FakeGitHub, db: Db) -> None:
    cimd_id = "https://chatgpt.com/oauth/client.json"
    doc = {
        "client_id": cimd_id,
        "client_name": "ChatGPT",
        "redirect_uris": ["https://chatgpt.com/connector_platform_oauth_redirect"],
        "token_endpoint_auth_method": "none",
    }
    calls: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(str(request.url))
        return httpx2.Response(200, content=json.dumps(doc))

    app = create_app(
        settings,
        identity_provider=GitHubProvider(settings, transport=github.transport()),
        http_transport=httpx2.MockTransport(handler),
    )
    with TestClient(app, base_url=BASE_URL, follow_redirects=False) as c:
        login(c, github, "admin1")
        verifier, challenge = pkce()
        resp = c.get(
            "/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": cimd_id,
                "redirect_uri": doc["redirect_uris"][0],
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "scope": "mcp",
                "resource": f"{BASE_URL}/mcp",
            },
        )
        assert resp.status_code == 200 and "ChatGPT" in resp.text
        decision = c.post(
            "/oauth/authorize",
            data={
                "csrf_token": form_field(resp.text, "csrf_token"),
                "pending": form_field(resp.text, "pending"),
                "decision": "approve",
            },
        )
        code = parse_qs(urlsplit(decision.headers["location"]).query)["code"][0]
        tok = c.post(
            "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": cimd_id,
                "code": code,
                "code_verifier": verifier,
                "redirect_uri": doc["redirect_uris"][0],
            },
        )
        assert tok.status_code == 200, tok.text
    assert calls == [cimd_id]  # cached after the first fetch
    assert db.sql("SELECT registered_via, name FROM oauth_clients WHERE client_id=:c", c=cimd_id)[0] == (
        "cimd",
        "ChatGPT",
    )


@pytest.mark.parametrize(
    "doc",
    [
        {"client_id": "https://chatgpt.com/oauth/other.json", "client_name": "x", "redirect_uris": [REDIRECT]},
        {"client_id": "https://chatgpt.com/oauth/client.json", "redirect_uris": [REDIRECT]},
        {
            "client_id": "https://chatgpt.com/oauth/client.json",
            "client_name": "x",
            "redirect_uris": ["https://evil.example/cb"],
        },
    ],
)
def test_cimd_validation(settings: Settings, github: FakeGitHub, db: Db, doc: dict[str, Any]) -> None:
    app = create_app(
        settings,
        identity_provider=GitHubProvider(settings, transport=github.transport()),
        http_transport=httpx2.MockTransport(lambda r: httpx2.Response(200, content=json.dumps(doc))),
    )
    with TestClient(app, base_url=BASE_URL, follow_redirects=False) as c:
        login(c, github, "admin1")
        resp = c.get(
            "/oauth/authorize", params={"client_id": "https://chatgpt.com/oauth/client.json", "redirect_uri": REDIRECT}
        )
    assert resp.status_code == 400


def test_cimd_host_not_allowlisted(admin: TestClient) -> None:
    resp = admin.get(
        "/oauth/authorize", params={"client_id": "https://evil.example/client.json", "redirect_uri": REDIRECT}
    )
    assert resp.status_code == 400 and "allowlist" in resp.text
