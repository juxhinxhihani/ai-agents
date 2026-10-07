"""Authentication for resource endpoints (/m, /p, /skills, /api, /mcp): bearer token, or a web session for GETs."""

from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.auth import bearer
from agent_hub.auth.principal import Action, Principal, authorize
from agent_hub.config import Settings
from agent_hub.web.deps import web_principal


class BearerChallenge(HTTPException):
    """401/403 with an RFC 6750 / RFC 9728 WWW-Authenticate challenge."""


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


async def authenticate(
    request: Request,
    db: AsyncSession,
    settings: Settings,
    *,
    mcp: bool = False,
    allow_session: bool = True,
    challenge_scope: str = "catalog:read",
) -> Principal:
    token = bearer.parse_bearer(request.headers.get("authorization"))
    if token is None:
        if allow_session and request.method == "GET":
            principal = await web_principal(request, db)
            if principal is not None:
                return principal
        raise BearerChallenge(
            401,
            "authentication required",
            headers={"WWW-Authenticate": bearer.www_authenticate(settings, mcp=mcp, scope=challenge_scope)},
        )
    ip = _ip(request)
    if await bearer.is_locked_out(db, ip):
        raise HTTPException(429, "too many invalid tokens; try again later")
    audiences = {settings.mcp_resource, settings.base_url}
    principal = await bearer.resolve(db, settings, token, ip=ip, audiences=audiences)
    if principal is None:
        await bearer.record_failure(db, ip)
        raise BearerChallenge(
            401,
            "invalid token",
            headers={
                "WWW-Authenticate": bearer.www_authenticate(
                    settings, mcp=mcp, scope=challenge_scope, error="invalid_token"
                )
            },
        )
    return principal


def require(
    principal: Principal, settings: Settings, action: Action, catalog: str | None = None, *, mcp: bool = False
) -> None:
    decision = authorize(principal, action, catalog)
    if decision.allowed:
        return
    if decision.status == 403 and decision.required_scope:
        raise BearerChallenge(
            403,
            "insufficient scope",
            headers={
                "WWW-Authenticate": bearer.www_authenticate(
                    settings, mcp=mcp, scope=decision.required_scope, error="insufficient_scope"
                )
            },
        )
    raise HTTPException(decision.status, "not found" if decision.status == 404 else decision.reason)
