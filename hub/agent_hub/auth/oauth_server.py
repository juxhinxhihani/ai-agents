"""OAuth 2.1 authorization server for the CLI, Claude, ChatGPT and any MCP client.

Grants: authorization_code (PKCE S256 required), refresh_token (rotation + reuse detection),
device_code (RFC 8628). Registration: Client ID Metadata Documents, DCR (RFC 7591), built-in clients.
"""

import base64
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import unquote, urlencode, urlsplit

from authlib.oauth2.rfc7636 import create_s256_code_challenge
from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy import select

from agent_hub.auth import tokens
from agent_hub.auth.bearer import parse_bearer, resolve
from agent_hub.auth.clients import (
    CLI_CLIENT_ID,
    DEVICE_GRANT,
    ClientError,
    check_secret,
    get_client,
    redirect_uri_matches,
    register_dcr,
)
from agent_hub.auth.principal import (
    ALL_SCOPES,
    SCOPE_ADMIN,
    SCOPE_CATALOG_READ,
    SCOPE_DESCRIPTIONS,
    SCOPE_DRAFTS,
    SCOPE_MCP,
    SCOPE_PUBLISH,
    SCOPE_SKILLS_READ,
    Principal,
)
from agent_hub.config import Settings
from agent_hub.db.models import Consent, OAuthAuthCode, OAuthClient, OAuthDeviceCode, OAuthToken, User
from agent_hub.security import audit, ratelimit
from agent_hub.security.crypto import CODE_PREFIX, DEVICE_PREFIX, Signer, new_token, sha256_hex
from agent_hub.web.deps import CSRF, DB, SettingsDep, login_redirect_url, render, web_principal

router = APIRouter(tags=["oauth"])

CODE_TTL = timedelta(minutes=5)
DEVICE_TTL = timedelta(minutes=10)
DEVICE_INTERVAL = 5
USER_CODE_ALPHABET = "BCDFGHJKLMNPQRSTVWXZ"  # no vowels or look-alike characters
NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
PENDING_TTL = 600


def oauth_error(error: str, description: str, status: int = 400, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(
        {"error": error, "error_description": description}, status_code=status, headers={**NO_STORE, **(headers or {})}
    )


def _signer(request: Request) -> Signer:
    signer: Signer = request.app.state.authz_signer
    return signer


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _transport(request: Request) -> Any:
    return getattr(request.app.state, "http_transport", None)


def canonical_resource(settings: Settings, value: str | None) -> str | None:
    """Map a `resource` parameter to one of our audiences, or None when it is not ours."""
    if not value:
        return settings.base_url
    parts = urlsplit(value)
    if parts.fragment or parts.query:
        return None
    normalized = f"{parts.scheme.lower()}://{(parts.netloc or '').lower()}{parts.path.rstrip('/')}"
    return normalized if normalized in (settings.base_url, settings.mcp_resource) else None


MCP_SCOPES = [SCOPE_MCP, SCOPE_DRAFTS]
USER_SCOPES = [SCOPE_CATALOG_READ, SCOPE_SKILLS_READ, SCOPE_MCP, SCOPE_DRAFTS]


def default_scope(settings: Settings, resource: str) -> str:
    return " ".join(MCP_SCOPES if resource == settings.mcp_resource else USER_SCOPES)


def grantable_scopes(requested: str, principal: Principal, client: OAuthClient) -> list[str] | None:
    """Scopes we will grant (may be fewer than requested). None when a scope is unknown."""
    wanted = requested.split()
    if any(s not in ALL_SCOPES for s in wanted):
        return None
    granted = []
    for scope in wanted:
        if scope == SCOPE_ADMIN and not (principal.is_admin and client.registered_via in ("builtin", "admin")):
            continue
        if scope == SCOPE_PUBLISH and not any(r in ("publisher", "admin") for r in principal.grants.values()):
            continue
        granted.append(scope)
    return sorted(set(granted))


def _redirect(uri: str, params: dict[str, str]) -> RedirectResponse:
    sep = "&" if urlsplit(uri).query else "?"
    return RedirectResponse(uri + sep + urlencode(params), status_code=303)


# ---------------------------------------------------------------- metadata


@router.get("/.well-known/oauth-authorization-server", include_in_schema=False)
async def as_metadata(settings: SettingsDep) -> JSONResponse:
    base = settings.base_url
    return JSONResponse(
        {
            "issuer": base,
            "authorization_endpoint": f"{base}/oauth/authorize",
            "token_endpoint": f"{base}/oauth/token",
            "registration_endpoint": f"{base}/oauth/register",
            "revocation_endpoint": f"{base}/oauth/revoke",
            "device_authorization_endpoint": f"{base}/oauth/device_authorization",
            "response_types_supported": ["code"],
            "response_modes_supported": ["query"],
            "grant_types_supported": ["authorization_code", "refresh_token", DEVICE_GRANT],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none", "client_secret_basic", "client_secret_post"],
            "revocation_endpoint_auth_methods_supported": ["none", "client_secret_basic", "client_secret_post"],
            "scopes_supported": [*USER_SCOPES, SCOPE_PUBLISH],
            "client_id_metadata_document_supported": True,
            "authorization_response_iss_parameter_supported": True,
            "service_documentation": f"{base}/connect",
        },
        headers={"Cache-Control": "public, max-age=300", "Access-Control-Allow-Origin": "*"},
    )


def _prm(settings: Settings, mcp: bool) -> JSONResponse:
    resource = settings.mcp_resource if mcp else settings.base_url
    scopes = MCP_SCOPES if mcp else USER_SCOPES
    return JSONResponse(
        {
            "resource": resource,
            "authorization_servers": [settings.base_url],
            "scopes_supported": scopes,
            "bearer_methods_supported": ["header"],
            "resource_name": "Agent Hub" + (" MCP" if mcp else ""),
            "resource_documentation": f"{settings.base_url}/connect",
        },
        headers={"Cache-Control": "public, max-age=300", "Access-Control-Allow-Origin": "*"},
    )


@router.get("/.well-known/oauth-protected-resource", include_in_schema=False)
async def prm_root(settings: SettingsDep) -> JSONResponse:
    return _prm(settings, mcp=False)


@router.get("/.well-known/oauth-protected-resource/mcp", include_in_schema=False)
async def prm_mcp(settings: SettingsDep) -> JSONResponse:
    return _prm(settings, mcp=True)


# ---------------------------------------------------------------- registration


@router.post("/oauth/register", include_in_schema=False)
async def register(request: Request, db: DB, settings: SettingsDep) -> JSONResponse:
    if not await ratelimit.hit(db, f"register:{_ip(request)}", 10, 3600):
        return oauth_error("slow_down", "too many registrations from this address", 429)
    try:
        body = await request.json()
    except ValueError:
        return oauth_error("invalid_client_metadata", "body must be JSON")
    if not isinstance(body, dict):
        return oauth_error("invalid_client_metadata", "body must be a JSON object")
    try:
        reg = await register_dcr(db, settings, body, _ip(request))
    except ClientError as exc:
        return oauth_error(exc.error, exc.description)
    await audit.record(
        db,
        "oauth.client.registered",
        request=request,
        actor_client_id=reg.client.client_id,
        target_type="oauth_client",
        target_id=reg.client.client_id,
        meta={"name": reg.client.name},
    )
    payload: dict[str, Any] = {
        "client_id": reg.client.client_id,
        "client_id_issued_at": int(datetime.now(UTC).timestamp()),
        "client_name": reg.client.name,
        "redirect_uris": reg.client.redirect_uris,
        "grant_types": reg.client.grant_types,
        "response_types": ["code"],
        "token_endpoint_auth_method": reg.client.token_endpoint_auth_method,
    }
    if reg.client_secret:
        payload["client_secret"] = reg.client_secret
        payload["client_secret_expires_at"] = 0
    return JSONResponse(payload, status_code=201, headers=NO_STORE)


# ---------------------------------------------------------------- authorization endpoint


@router.get("/oauth/authorize", include_in_schema=False)
async def authorize(request: Request, db: DB, settings: SettingsDep) -> Response:
    q = request.query_params
    client_id, redirect_uri, state = q.get("client_id", ""), q.get("redirect_uri", ""), q.get("state")
    try:
        client = await get_client(db, settings, client_id, _transport(request))
    except ClientError as exc:
        await db.commit()
        return render(request, "error.html", {"title": "Unknown application", "message": exc.description}, 400)
    if "authorization_code" not in client.grant_types or not redirect_uri_matches(redirect_uri, client.redirect_uris):
        await db.commit()
        return render(
            request,
            "error.html",
            {"title": "Invalid redirect", "message": "The application sent an unregistered redirect address."},
            400,
        )
    await db.commit()

    def fail(error: str, description: str) -> RedirectResponse:
        params = {"error": error, "error_description": description, "iss": settings.base_url}
        if state:
            params["state"] = state
        return _redirect(redirect_uri, params)

    if q.get("response_type") != "code":
        return fail("unsupported_response_type", "response_type must be code")
    challenge, method = q.get("code_challenge", ""), q.get("code_challenge_method", "")
    if method != "S256" or not 43 <= len(challenge) <= 128:
        return fail("invalid_request", "PKCE with code_challenge_method=S256 is required")
    resource = canonical_resource(settings, q.get("resource"))
    if resource is None:
        return fail("invalid_target", "unknown resource")

    principal = await web_principal(request, db)
    if principal is None:
        return RedirectResponse(
            login_redirect_url(str(request.url.path) + "?" + str(request.url.query)), status_code=303
        )

    scopes = grantable_scopes(q.get("scope") or default_scope(settings, resource), principal, client)
    if scopes is None:
        return fail("invalid_scope", "unknown scope requested")
    if not scopes:
        return fail("access_denied", "none of the requested scopes can be granted to this user")

    pending = {
        "client_id": client.client_id,
        "redirect_uri": redirect_uri,
        "state": state or "",
        "scope": " ".join(scopes),
        "resource": resource,
        "challenge": challenge,
    }
    consent = await db.scalar(
        select(Consent).where(Consent.user_id == principal.user_id, Consent.client_id == client.client_id)
    )
    if consent is not None and set(scopes) <= set(consent.scope.split()):
        return await _issue_code(request, db, settings, principal, pending)
    return render(
        request,
        "consent.html",
        {
            "client": client,
            "redirect_host": urlsplit(redirect_uri).netloc,
            "scopes": [(s, SCOPE_DESCRIPTIONS[s]) for s in scopes],
            "catalogs": principal.readable_catalogs(),
            "pending": _signer(request).sign(pending, PENDING_TTL),
            "action": "/oauth/authorize",
        },
    )


async def _issue_code(
    request: Request, db: DB, settings: Settings, principal: Principal, pending: dict[str, Any]
) -> RedirectResponse:
    code = new_token(CODE_PREFIX)
    db.add(
        OAuthAuthCode(
            code_hash=sha256_hex(code),
            client_id=pending["client_id"],
            user_id=principal.user_id,
            redirect_uri=pending["redirect_uri"],
            scope=pending["scope"],
            resource=pending["resource"],
            code_challenge=pending["challenge"],
            expires_at=datetime.now(UTC) + CODE_TTL,
        )
    )
    await db.commit()
    params = {"code": code, "iss": settings.base_url}
    if pending["state"]:
        params["state"] = pending["state"]
    return _redirect(pending["redirect_uri"], params)


@router.post("/oauth/authorize", include_in_schema=False, dependencies=[CSRF])
async def authorize_decision(
    request: Request, db: DB, settings: SettingsDep, pending: str = Form(), decision: str = Form()
) -> Response:
    data = _signer(request).unsign(pending)
    principal = await web_principal(request, db)
    if data is None or principal is None:
        return render(
            request,
            "error.html",
            {"title": "Request expired", "message": "Start the connection again from the application."},
            400,
        )
    if decision != "approve":
        await audit.record(
            db,
            "oauth.consent.denied",
            request=request,
            actor_user_id=principal.user_id,
            actor_client_id=data["client_id"],
        )
        params = {"error": "access_denied", "error_description": "the user denied access", "iss": settings.base_url}
        if data["state"]:
            params["state"] = data["state"]
        return _redirect(data["redirect_uri"], params)
    consent = await db.scalar(
        select(Consent).where(Consent.user_id == principal.user_id, Consent.client_id == data["client_id"])
    )
    if consent is None:
        db.add(Consent(user_id=principal.user_id, client_id=data["client_id"], scope=data["scope"]))
    else:
        consent.scope = " ".join(sorted(set(consent.scope.split()) | set(data["scope"].split())))
        consent.granted_at = datetime.now(UTC)
    await audit.record(
        db,
        "oauth.consent.granted",
        request=request,
        actor_user_id=principal.user_id,
        actor_client_id=data["client_id"],
        meta={"scope": data["scope"], "resource": data["resource"]},
        commit=False,
    )
    return await _issue_code(request, db, settings, principal, data)


# ---------------------------------------------------------------- token endpoint


async def _authenticate_client(
    request: Request, db: DB, settings: Settings, form: dict[str, str]
) -> OAuthClient | JSONResponse:
    client_id, secret, used_basic = form.get("client_id", ""), form.get("client_secret"), False
    header = request.headers.get("authorization", "")
    if header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(header[6:]).decode()
            basic_id, _, basic_secret = decoded.partition(":")
            client_id, secret, used_basic = unquote(basic_id), unquote(basic_secret), True
        except ValueError, UnicodeDecodeError:
            return oauth_error("invalid_client", "malformed Basic credentials", 401)
    try:
        client = await get_client(db, settings, client_id, _transport(request))
    except ClientError as exc:
        return oauth_error(
            "invalid_client", exc.description, 401, {"WWW-Authenticate": "Basic"} if used_basic else None
        )
    if not check_secret(client, secret):
        return oauth_error(
            "invalid_client", "client authentication failed", 401, {"WWW-Authenticate": "Basic"} if used_basic else None
        )
    return client


def _token_response(issued: tokens.IssuedTokens) -> JSONResponse:
    body: dict[str, Any] = {
        "access_token": issued.access_token,
        "token_type": "Bearer",  # nosec B105
        "expires_in": issued.expires_in,
        "scope": issued.scope,
    }
    if issued.refresh_token:
        body["refresh_token"] = issued.refresh_token
    return JSONResponse(body, headers=NO_STORE)


async def _user_active(db: DB, user_id: Any) -> bool:
    user = await db.get(User, user_id)
    return user is not None and user.is_active


@router.post("/oauth/token", include_in_schema=False)
async def token(request: Request, db: DB, settings: SettingsDep) -> JSONResponse:
    raw_form = await request.form()
    form = {k: v for k, v in raw_form.items() if isinstance(v, str)}
    auth = await _authenticate_client(request, db, settings, form)
    if isinstance(auth, JSONResponse):
        await db.commit()
        return auth
    client = auth
    await db.commit()
    if not await ratelimit.hit(db, f"token:{client.client_id}", 60, 60):
        return oauth_error("slow_down", "too many token requests for this client", 429)
    grant = form.get("grant_type", "")
    if grant not in client.grant_types:
        return oauth_error("unauthorized_client", "grant type not allowed for this client")
    if grant == "authorization_code":
        return await _grant_code(request, db, settings, client, form)
    if grant == "refresh_token":
        return await _grant_refresh(request, db, client, form)
    if grant == DEVICE_GRANT:
        return await _grant_device(request, db, client, form)
    return oauth_error("unsupported_grant_type", "unsupported grant_type")


async def _grant_code(
    request: Request, db: DB, settings: Settings, client: OAuthClient, form: dict[str, str]
) -> JSONResponse:
    code = await db.scalar(
        select(OAuthAuthCode).where(OAuthAuthCode.code_hash == sha256_hex(form.get("code", ""))).with_for_update()
    )
    if code is None or code.client_id != client.client_id:
        return oauth_error("invalid_grant", "invalid authorization code")
    if code.used_at is not None:
        if code.token_family_id is not None:
            await tokens.revoke_family(db, code.token_family_id)
        await audit.record(
            db, "oauth.code.reuse", request=request, actor_client_id=client.client_id, actor_user_id=code.user_id
        )
        return oauth_error("invalid_grant", "authorization code already used")
    if code.expires_at <= datetime.now(UTC):
        return oauth_error("invalid_grant", "authorization code expired")
    if form.get("redirect_uri") != code.redirect_uri:
        return oauth_error("invalid_grant", "redirect_uri does not match the authorization request")
    verifier = form.get("code_verifier", "")
    if not 43 <= len(verifier) <= 128 or not secrets.compare_digest(
        create_s256_code_challenge(verifier), code.code_challenge
    ):
        return oauth_error("invalid_grant", "PKCE verification failed")
    if "resource" in form and canonical_resource(settings, form["resource"]) != code.resource:
        return oauth_error("invalid_target", "resource does not match the authorization request")
    if not await _user_active(db, code.user_id):
        return oauth_error("invalid_grant", "user is not active")
    issued = await tokens.issue(
        db,
        user_id=code.user_id,
        client_id=client.client_id,
        scope=code.scope,
        resource=code.resource,
        with_refresh="refresh_token" in client.grant_types,
    )
    code.used_at = datetime.now(UTC)
    code.token_family_id = issued.record.family_id
    await audit.record(
        db,
        "oauth.token.issued",
        request=request,
        actor_user_id=code.user_id,
        actor_client_id=client.client_id,
        meta={"grant": "authorization_code", "scope": code.scope},
    )
    return _token_response(issued)


async def _grant_refresh(request: Request, db: DB, client: OAuthClient, form: dict[str, str]) -> JSONResponse:
    try:
        issued = await tokens.rotate(db, form.get("refresh_token", ""), client.client_id, form.get("scope"))
    except tokens.RefreshReuse as reuse:
        await audit.record(
            db,
            "oauth.refresh.reuse_detected",
            request=request,
            actor_user_id=reuse.user_id,
            actor_client_id=reuse.client_id,
            meta={"family_id": str(reuse.family_id)},
        )
        return oauth_error("invalid_grant", "refresh token was already used; all tokens of this grant are revoked")
    if issued is None or not await _user_active(db, issued.record.user_id):
        await db.rollback()
        return oauth_error("invalid_grant", "invalid or expired refresh token")
    await db.commit()
    return _token_response(issued)


async def _grant_device(request: Request, db: DB, client: OAuthClient, form: dict[str, str]) -> JSONResponse:
    row = await db.scalar(
        select(OAuthDeviceCode)
        .where(OAuthDeviceCode.device_code_hash == sha256_hex(form.get("device_code", "")))
        .with_for_update()
    )
    if row is None or row.client_id != client.client_id:
        return oauth_error("invalid_grant", "unknown device code")
    now = datetime.now(UTC)
    if row.expires_at <= now:
        return oauth_error("expired_token", "device code expired")
    if row.last_polled_at is not None and now - row.last_polled_at < timedelta(seconds=row.interval):
        row.interval += 5
        row.last_polled_at = now
        await db.commit()
        return oauth_error("slow_down", f"poll at most every {row.interval} seconds")
    row.last_polled_at = now
    if row.status == "pending":
        await db.commit()
        return oauth_error("authorization_pending", "waiting for the user to approve")
    if row.status == "denied":
        await db.commit()
        return oauth_error("access_denied", "the user denied the request")
    if row.status == "consumed" or row.user_id is None or not await _user_active(db, row.user_id):
        await db.commit()
        return oauth_error("invalid_grant", "device code already used")
    issued = await tokens.issue(
        db, user_id=row.user_id, client_id=client.client_id, scope=row.scope, resource=row.resource
    )
    row.status = "consumed"
    await audit.record(
        db,
        "oauth.token.issued",
        request=request,
        actor_user_id=row.user_id,
        actor_client_id=client.client_id,
        meta={"grant": "device_code", "scope": row.scope},
    )
    return _token_response(issued)


# ---------------------------------------------------------------- revocation and introspection


@router.post("/oauth/revoke", include_in_schema=False)
async def revoke(request: Request, db: DB, settings: SettingsDep) -> Response:
    raw_form = await request.form()
    form = {k: v for k, v in raw_form.items() if isinstance(v, str)}
    auth = await _authenticate_client(request, db, settings, form)
    if isinstance(auth, JSONResponse):
        return auth
    record = await tokens.revoke_token(db, form.get("token", ""), auth.client_id)
    if record is not None:
        await audit.record(
            db,
            "oauth.token.revoked",
            request=request,
            actor_user_id=record.user_id,
            actor_client_id=auth.client_id,
            commit=False,
        )
    await db.commit()
    return Response(status_code=200, headers=NO_STORE)


@router.post("/oauth/introspect", include_in_schema=False)
async def introspect(request: Request, db: DB, settings: SettingsDep) -> JSONResponse:
    """Internal use: requires a bearer token with the admin scope."""
    caller = await resolve(
        db,
        settings,
        parse_bearer(request.headers.get("authorization")) or "",
        ip=_ip(request),
        audiences={settings.base_url, settings.mcp_resource},
    )
    if caller is None or not caller.is_admin or SCOPE_ADMIN not in caller.scopes:
        return oauth_error("invalid_token", "admin token required", 401)
    form = await request.form()
    value = form.get("token")
    digest = sha256_hex(value if isinstance(value, str) else "")
    rec = await db.scalar(
        select(OAuthToken).where((OAuthToken.access_hash == digest) | (OAuthToken.refresh_hash == digest))
    )
    now = datetime.now(UTC)
    if rec is None or rec.revoked_at is not None or rec.family_expires_at <= now:
        return JSONResponse({"active": False}, headers=NO_STORE)
    is_access = rec.access_hash == digest
    exp = rec.access_expires_at if is_access else rec.refresh_expires_at
    if exp is None or exp <= now:
        return JSONResponse({"active": False}, headers=NO_STORE)
    user = await db.get(User, rec.user_id)
    return JSONResponse(
        {
            "active": True,
            "scope": rec.scope,
            "client_id": rec.client_id,
            "username": user.login if user else None,
            "token_type": "access_token" if is_access else "refresh_token",
            "exp": int(exp.timestamp()),
            "aud": rec.resource,
            "iss": settings.base_url,
            "sub": str(rec.user_id),
        },
        headers=NO_STORE,
    )


# ---------------------------------------------------------------- device flow (RFC 8628)


def _user_code() -> str:
    raw = "".join(secrets.choice(USER_CODE_ALPHABET) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def normalize_user_code(value: str) -> str:
    cleaned = "".join(ch for ch in value.upper() if ch.isalnum())
    return f"{cleaned[:4]}-{cleaned[4:8]}" if len(cleaned) == 8 else ""


@router.post("/oauth/device_authorization", include_in_schema=False)
async def device_authorization(request: Request, db: DB, settings: SettingsDep) -> JSONResponse:
    raw_form = await request.form()
    form = {k: v for k, v in raw_form.items() if isinstance(v, str)}
    auth = await _authenticate_client(request, db, settings, form)
    if isinstance(auth, JSONResponse):
        return auth
    if DEVICE_GRANT not in auth.grant_types:
        return oauth_error("unauthorized_client", "client may not use the device flow")
    if not await ratelimit.hit(db, f"device:{_ip(request)}", 30, 3600):
        return oauth_error("slow_down", "too many device requests", 429)
    resource = canonical_resource(settings, form.get("resource"))
    if resource is None:
        return oauth_error("invalid_target", "unknown resource")
    scope = form.get("scope") or default_scope(settings, resource)
    if any(s not in ALL_SCOPES for s in scope.split()):
        return oauth_error("invalid_scope", "unknown scope requested")
    device_code = new_token(DEVICE_PREFIX)
    user_code = _user_code()
    db.add(
        OAuthDeviceCode(
            device_code_hash=sha256_hex(device_code),
            user_code=user_code,
            client_id=auth.client_id,
            scope=scope,
            resource=resource,
            interval=DEVICE_INTERVAL,
            expires_at=datetime.now(UTC) + DEVICE_TTL,
        )
    )
    await db.commit()
    return JSONResponse(
        {
            "device_code": device_code,
            "user_code": user_code,
            "verification_uri": f"{settings.base_url}/device",
            "verification_uri_complete": f"{settings.base_url}/device?user_code={user_code}",
            "expires_in": int(DEVICE_TTL.total_seconds()),
            "interval": DEVICE_INTERVAL,
        },
        headers=NO_STORE,
    )


@router.get("/device", include_in_schema=False)
async def device_page(request: Request, db: DB, user_code: str = "") -> Response:
    if await web_principal(request, db) is None:
        return RedirectResponse(
            login_redirect_url(str(request.url.path) + ("?" + str(request.url.query) if request.url.query else "")),
            status_code=303,
        )
    return render(request, "device.html", {"user_code": normalize_user_code(user_code), "error": None})


@router.post("/device", include_in_schema=False, dependencies=[CSRF])
async def device_lookup(request: Request, db: DB, user_code: str = Form("")) -> Response:
    principal = await web_principal(request, db)
    if principal is None:
        return RedirectResponse(login_redirect_url("/device"), status_code=303)
    code = normalize_user_code(user_code)
    row = await db.scalar(select(OAuthDeviceCode).where(OAuthDeviceCode.user_code == code)) if code else None
    if row is None or row.status != "pending" or row.expires_at <= datetime.now(UTC):
        return render(
            request,
            "device.html",
            {"user_code": code, "error": "This code is not valid or has expired. Start again in your terminal."},
            400,
        )
    client = await db.scalar(select(OAuthClient).where(OAuthClient.client_id == row.client_id))
    scopes = [s for s in row.scope.split() if s in SCOPE_DESCRIPTIONS]
    return render(
        request,
        "consent.html",
        {
            "client": client,
            "redirect_host": None,
            "user_code": code,
            "scopes": [(s, SCOPE_DESCRIPTIONS[s]) for s in scopes],
            "catalogs": principal.readable_catalogs(),
            "pending": _signer(request).sign({"device": str(row.id), "user_code": code}, PENDING_TTL),
            "action": "/device/decision",
        },
    )


@router.post("/device/decision", include_in_schema=False, dependencies=[CSRF])
async def device_decision(request: Request, db: DB, pending: str = Form(), decision: str = Form()) -> Response:
    principal = await web_principal(request, db)
    data = _signer(request).unsign(pending)
    if principal is None or data is None:
        return render(
            request, "error.html", {"title": "Request expired", "message": "Start again in your terminal."}, 400
        )
    row = await db.scalar(
        select(OAuthDeviceCode).where(OAuthDeviceCode.user_code == data["user_code"]).with_for_update()
    )
    if row is None or str(row.id) != data["device"] or row.status != "pending" or row.expires_at <= datetime.now(UTC):
        return render(request, "error.html", {"title": "Code expired", "message": "Start again in your terminal."}, 400)
    approved = decision == "approve"
    grantable = [s for s in row.scope.split() if s != SCOPE_ADMIN or principal.is_admin]
    if SCOPE_PUBLISH in grantable and not any(r in ("publisher", "admin") for r in principal.grants.values()):
        grantable.remove(SCOPE_PUBLISH)
    row.scope = " ".join(sorted(grantable))
    row.status = "approved" if approved else "denied"
    row.user_id = principal.user_id
    await audit.record(
        db,
        "oauth.device." + ("approved" if approved else "denied"),
        request=request,
        actor_user_id=principal.user_id,
        actor_client_id=row.client_id,
        meta={"scope": row.scope},
    )
    return render(request, "device_done.html", {"approved": approved})


__all__ = ["CLI_CLIENT_ID", "router"]
