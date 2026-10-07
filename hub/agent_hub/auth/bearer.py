"""Bearer token authentication for /m, /p, /skills, /mcp and /api (OAuth access tokens and PATs)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.auth.grants import effective_grants
from agent_hub.auth.principal import SCOPE_ADMIN, Principal
from agent_hub.config import Settings
from agent_hub.db.models import ApiToken, OAuthClient, OAuthToken, User
from agent_hub.security import ratelimit
from agent_hub.security.crypto import ACCESS_PREFIX, PAT_PREFIX, sha256_hex

BAD_TOKEN_LIMIT = 50
BAD_TOKEN_WINDOW = 900  # 15 minutes
LAST_USED_EVERY = timedelta(seconds=60)


def parse_bearer(header: str | None) -> str | None:
    if not header:
        return None
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


def www_authenticate(
    settings: Settings, *, mcp: bool, scope: str, error: str | None = None, description: str | None = None
) -> str:
    metadata = f"{settings.base_url}/.well-known/oauth-protected-resource" + ("/mcp" if mcp else "")
    parts = []
    if error:
        parts.append(f'error="{error}"')
    parts.append(f'resource_metadata="{metadata}"')
    parts.append(f'scope="{scope}"')
    if description:
        parts.append(f'error_description="{description}"')
    return "Bearer " + ", ".join(parts)


async def is_locked_out(db: AsyncSession, ip: str | None) -> bool:
    return await ratelimit.is_blocked(db, f"badtoken:{ip}", BAD_TOKEN_LIMIT, BAD_TOKEN_WINDOW)


async def record_failure(db: AsyncSession, ip: str | None) -> None:
    await ratelimit.hit(db, f"badtoken:{ip}", BAD_TOKEN_LIMIT, BAD_TOKEN_WINDOW)


async def _principal_for(
    db: AsyncSession,
    user: User,
    kind: Literal["oauth", "pat"],
    scopes: set[str],
    *,
    token_id: uuid.UUID,
    client_id: str | None = None,
    token_catalogs: frozenset[str] | None = None,
) -> Principal:
    grants = await effective_grants(db, user.id, user.login, user.is_admin, user.github_teams or None)
    if not user.is_admin:
        scopes.discard(SCOPE_ADMIN)
    return Principal(
        kind=kind,
        user_id=user.id,
        login=user.login,
        is_admin=user.is_admin,
        is_active=user.is_active,
        grants=grants,
        scopes=frozenset(scopes),
        client_id=client_id,
        token_catalogs=token_catalogs,
        token_id=token_id,
    )


async def resolve(
    db: AsyncSession, settings: Settings, token: str, *, ip: str | None, audiences: set[str]
) -> Principal | None:
    """Return the principal for a bearer token, or None when the token is unknown, expired or revoked."""
    now = datetime.now(UTC)
    digest = sha256_hex(token)
    if token.startswith(PAT_PREFIX):
        row = (
            await db.execute(
                select(ApiToken, User).join(User, User.id == ApiToken.user_id).where(ApiToken.hash == digest)
            )
        ).first()
        if row is None:
            return None
        pat, user = row
        if pat.revoked_at is not None or pat.expires_at <= now or not user.is_active:
            return None
        if pat.last_used_at is None or now - pat.last_used_at > LAST_USED_EVERY:
            pat.last_used_at = now
            pat.last_used_ip = ip
            await db.commit()
        return await _principal_for(
            db,
            user,
            "pat",
            set(pat.scopes),
            token_catalogs=frozenset(pat.catalogs) if pat.catalogs is not None else None,
            token_id=pat.id,
        )
    if token.startswith(ACCESS_PREFIX):
        access_row = (
            await db.execute(
                select(OAuthToken, User, OAuthClient)
                .join(User, User.id == OAuthToken.user_id)
                .join(OAuthClient, OAuthClient.client_id == OAuthToken.client_id)
                .where(OAuthToken.access_hash == digest)
            )
        ).first()
        if access_row is None:
            return None
        tok, user, client = access_row
        if (
            tok.revoked_at is not None
            or tok.access_expires_at <= now
            or not user.is_active
            or client.disabled_at is not None
            or tok.resource not in audiences
        ):
            return None
        return await _principal_for(db, user, "oauth", set(tok.scope.split()), client_id=tok.client_id, token_id=tok.id)
    return None
