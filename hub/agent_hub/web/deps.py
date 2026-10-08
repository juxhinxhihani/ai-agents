"""Shared request dependencies: DB session, settings, web principal, CSRF, templates."""

import hashlib
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote, urlsplit

from fastapi import Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response

from agent_hub.auth.grants import effective_grants
from agent_hub.auth.principal import ALL_SCOPES, Principal
from agent_hub.auth.sessions import SESSION_COOKIE, LoadedSession, SessionManager
from agent_hub.config import Settings
from agent_hub.security.crypto import constant_time_equals

TEMPLATES_DIR = __file__.rsplit("/", 1)[0] + "/templates"
STATIC_DIR = Path(__file__).parent / "static"
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def _asset_version() -> str:
    """Short hash of the app's own CSS and JS, appended to their URLs so a deploy is never served from a stale cache."""
    digest = hashlib.sha256()
    for name in ("app.css", "app.js", "icons.svg"):
        path = STATIC_DIR / name
        if path.exists():
            digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


templates.env.globals["asset_v"] = _asset_version()


class LoginRequired(Exception):
    def __init__(self, next_path: str) -> None:
        self.next_path = next_path


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


DB = Annotated[AsyncSession, Depends(get_db)]


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_settings)]


def sessions(request: Request) -> SessionManager:
    manager: SessionManager = request.app.state.sessions
    return manager


async def current_session(request: Request, db: DB) -> LoadedSession | None:
    cached = getattr(request.state, "web_session", None)
    if cached is not None:
        return cached  # type: ignore[no-any-return]
    loaded = await sessions(request).load(db, request.cookies.get(SESSION_COOKIE))
    request.state.web_session = loaded
    return loaded


async def web_principal(request: Request, db: DB) -> Principal | None:
    loaded = await current_session(request, db)
    if loaded is None:
        return None
    user = loaded.user
    grants = await effective_grants(db, user.id, user.login, user.is_admin, user.github_teams or None)
    return Principal(
        kind="web",
        user_id=user.id,
        login=user.login,
        is_admin=user.is_admin,
        is_active=user.is_active,
        grants=grants,
        scopes=frozenset(ALL_SCOPES),
        session_fresh=sessions(request).is_fresh(loaded.session),
    )


def safe_next(value: str | None) -> str:
    """Only same-origin absolute paths are allowed as post-login redirects."""
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/"
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return "/"
    return value


async def require_user(request: Request, principal: Annotated[Principal | None, Depends(web_principal)]) -> Principal:
    if principal is None:
        target = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        raise LoginRequired(target)
    return principal


WebUser = Annotated[Principal, Depends(require_user)]


async def require_admin(request: Request, principal: WebUser) -> Principal:
    if not principal.is_admin:
        raise HTTPException(status_code=404)
    if not principal.session_fresh:
        raise LoginRequired(request.url.path)
    return principal


WebAdmin = Annotated[Principal, Depends(require_admin)]


async def verify_csrf(request: Request, db: DB) -> None:
    """Synchronizer token (form field or X-CSRF-Token header) plus Origin check on state-changing requests."""
    settings = get_settings(request)
    origin = request.headers.get("origin")
    if origin and origin != settings.base_url:
        raise HTTPException(status_code=403, detail="cross-origin request rejected")
    loaded = await current_session(request, db)
    if loaded is None:
        raise HTTPException(status_code=403, detail="session required")
    sent = request.headers.get("x-csrf-token")
    if sent is None:
        form = await request.form()
        value = form.get("csrf_token")
        sent = value if isinstance(value, str) else None
    expected = sessions(request).csrf_token(loaded.raw_id)
    if not sent or not constant_time_equals(sent, expected):
        raise HTTPException(status_code=403, detail="invalid CSRF token")


CSRF = Depends(verify_csrf)


def render(request: Request, template: str, context: dict[str, Any] | None = None, status_code: int = 200) -> Response:
    loaded: LoadedSession | None = getattr(request.state, "web_session", None)
    ctx: dict[str, Any] = {
        "settings": get_settings(request),
        "csp_nonce": request.scope.get("state", {}).get("csp_nonce", ""),
        "csrf_token": sessions(request).csrf_token(loaded.raw_id) if loaded else "",
        "current_user": loaded.user if loaded else None,
        "theme": request.cookies.get("ah_theme", "system"),
        "path": request.url.path,
    }
    ctx.update(context or {})
    return templates.TemplateResponse(request, template, ctx, status_code=status_code)


def login_redirect_url(next_path: str) -> str:
    return "/login?next=" + quote(next_path, safe="")
