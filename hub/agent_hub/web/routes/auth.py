"""Login UI and GitHub sign-in."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse, Response

from agent_hub.auth import users
from agent_hub.auth.github import IdentityError, IdentityProvider
from agent_hub.auth.sessions import SESSION_COOKIE
from agent_hub.security import audit, ratelimit
from agent_hub.security.crypto import Signer
from agent_hub.web.deps import CSRF, DB, SettingsDep, current_session, render, safe_next, sessions

router = APIRouter(tags=["auth"])

LOGIN_COOKIE = "__Host-ah_login"
LOGIN_TTL = 600
LOGIN_RATE = (20, 60)


def _provider(request: Request) -> IdentityProvider:
    provider: IdentityProvider = request.app.state.identity_provider
    return provider


def _signer(request: Request) -> Signer:
    signer: Signer = request.app.state.login_signer
    return signer


async def _rate_limited(request: Request, db: DB) -> bool:
    ip = request.client.host if request.client else "unknown"
    return not await ratelimit.hit(db, f"login:{ip}", *LOGIN_RATE)


@router.get("/login", include_in_schema=False)
async def login_page(request: Request, db: DB, next: str = "/") -> Response:  # noqa: A002
    if await current_session(request, db) is not None:
        return RedirectResponse(safe_next(next), status_code=303)
    return render(request, "login.html", {"next": safe_next(next)})


@router.get("/auth/github/start", include_in_schema=False)
async def github_start(request: Request, db: DB, settings: SettingsDep, next: str = "/") -> Response:  # noqa: A002
    if await _rate_limited(request, db):
        return render(
            request, "error.html", {"title": "Too many attempts", "message": "Wait a minute and try again."}, 429
        )
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    url = _provider(request).authorization_url(f"{settings.base_url}/auth/github/callback", state, verifier)
    response = RedirectResponse(url, status_code=303)
    response.set_cookie(
        LOGIN_COOKIE,
        _signer(request).sign({"state": state, "verifier": verifier, "next": safe_next(next)}, LOGIN_TTL),
        max_age=LOGIN_TTL,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/auth/github/callback", include_in_schema=False)
async def github_callback(
    request: Request,
    db: DB,
    settings: SettingsDep,
    code: Annotated[str | None, Query(max_length=200)] = None,
    state: Annotated[str | None, Query(max_length=200)] = None,
    error: Annotated[str | None, Query(max_length=200)] = None,
) -> Response:
    if await _rate_limited(request, db):
        return render(
            request, "error.html", {"title": "Too many attempts", "message": "Wait a minute and try again."}, 429
        )
    stored = _signer(request).unsign(request.cookies.get(LOGIN_COOKIE, ""))
    if error or not code or not state or stored is None or not secrets.compare_digest(state, str(stored.get("state"))):
        response = render(
            request,
            "error.html",
            {"title": "Sign-in failed", "message": "The sign-in request expired or was cancelled. Start again."},
            400,
        )
        response.delete_cookie(LOGIN_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        return response

    try:
        identity = await _provider(request).exchange(
            code, f"{settings.base_url}/auth/github/callback", str(stored["verifier"])
        )
    except IdentityError as exc:
        await audit.record(db, "login.failed", request=request, meta={"reason": str(exc)})
        return render(
            request,
            "error.html",
            {"title": "Sign-in failed", "message": "GitHub did not confirm the sign-in. Try again."},
            502,
        )

    if not await users.is_allowed(db, settings, identity):
        await audit.record(db, "login.denied", request=request, target_type="github_user", target_id=identity.login)
        return render(request, "denied.html", {"login": identity.login}, 403)

    user = await users.upsert_user(db, settings, request.app.state.token_cipher, identity)
    manager = sessions(request)
    old = request.cookies.get(SESSION_COOKIE)
    if old:
        await manager.revoke(db, old)  # rotate on login
    raw = await manager.create(db, user, request)
    await audit.record(
        db, "login.success", request=request, actor_user_id=user.id, target_type="user", target_id=user.login
    )

    response = RedirectResponse(safe_next(str(stored.get("next", "/"))), status_code=303)
    manager.set_cookie(response, raw)
    response.delete_cookie(LOGIN_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
    return response


@router.post("/logout", include_in_schema=False, dependencies=[CSRF])
async def logout(request: Request, db: DB) -> Response:
    loaded = await current_session(request, db)
    if loaded is not None:
        await sessions(request).revoke(db, loaded.raw_id)
        await audit.record(db, "logout", request=request, actor_user_id=loaded.user.id)
    response = RedirectResponse("/login", status_code=303)
    sessions(request).clear_cookie(response)
    return response


@router.post("/logout/everywhere", include_in_schema=False, dependencies=[CSRF])
async def logout_everywhere(request: Request, db: DB) -> Response:
    loaded = await current_session(request, db)
    if loaded is not None:
        await users.revoke_all_credentials(db, loaded.user.id)
        await audit.record(db, "logout.everywhere", request=request, actor_user_id=loaded.user.id)
    response = RedirectResponse("/login", status_code=303)
    sessions(request).clear_cookie(response)
    return response
