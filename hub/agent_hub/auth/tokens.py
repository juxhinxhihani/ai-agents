"""Opaque OAuth tokens (rotation + reuse detection) and personal access tokens."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.db.models import ApiToken, OAuthToken
from agent_hub.security.crypto import ACCESS_PREFIX, PAT_PREFIX, REFRESH_PREFIX, new_token, sha256_hex

ACCESS_TTL = timedelta(hours=1)
REFRESH_SLIDING = timedelta(days=30)
REFRESH_ABSOLUTE = timedelta(days=90)
PAT_DEFAULT_DAYS = 90
PAT_MAX_DAYS = 365


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str | None
    expires_in: int
    scope: str
    record: OAuthToken


class RefreshReuse(Exception):
    """A rotated (already used) refresh token was presented; the whole family is revoked."""

    def __init__(self, family_id: uuid.UUID, user_id: uuid.UUID, client_id: str) -> None:
        super().__init__("refresh token reuse")
        self.family_id = family_id
        self.user_id = user_id
        self.client_id = client_id


async def issue(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    client_id: str,
    scope: str,
    resource: str,
    with_refresh: bool = True,
    family_id: uuid.UUID | None = None,
    family_expires_at: datetime | None = None,
) -> IssuedTokens:
    now = datetime.now(UTC)
    access = new_token(ACCESS_PREFIX)
    refresh = new_token(REFRESH_PREFIX) if with_refresh else None
    family_expires = family_expires_at or now + REFRESH_ABSOLUTE
    record = OAuthToken(
        access_hash=sha256_hex(access),
        refresh_hash=sha256_hex(refresh) if refresh else None,
        family_id=family_id or uuid.uuid7(),
        client_id=client_id,
        user_id=user_id,
        scope=scope,
        resource=resource,
        access_expires_at=now + ACCESS_TTL,
        refresh_expires_at=min(now + REFRESH_SLIDING, family_expires) if refresh else None,
        family_expires_at=family_expires,
    )
    db.add(record)
    await db.flush()
    return IssuedTokens(access, refresh, int(ACCESS_TTL.total_seconds()), scope, record)


async def revoke_family(db: AsyncSession, family_id: uuid.UUID) -> None:
    await db.execute(
        update(OAuthToken)
        .where(OAuthToken.family_id == family_id, OAuthToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def rotate(db: AsyncSession, refresh_token: str, client_id: str, scope: str | None) -> IssuedTokens | None:
    """Exchange a refresh token. Returns None for unknown/expired tokens; raises RefreshReuse on reuse."""
    old = await db.scalar(
        select(OAuthToken).where(OAuthToken.refresh_hash == sha256_hex(refresh_token)).with_for_update()
    )
    if old is None or old.client_id != client_id:
        return None
    now = datetime.now(UTC)
    if old.replaced_by is not None:
        await revoke_family(db, old.family_id)
        raise RefreshReuse(old.family_id, old.user_id, old.client_id)
    if (
        old.revoked_at is not None
        or old.refresh_expires_at is None
        or old.refresh_expires_at <= now
        or old.family_expires_at <= now
    ):
        return None
    granted = set(old.scope.split())
    requested = set(scope.split()) if scope else granted
    if not requested <= granted:
        return None
    new = await issue(
        db,
        user_id=old.user_id,
        client_id=client_id,
        scope=" ".join(sorted(requested)),
        resource=old.resource,
        family_id=old.family_id,
        family_expires_at=old.family_expires_at,
    )
    old.replaced_by = new.record.id
    return new


async def revoke_token(db: AsyncSession, token: str, client_id: str | None = None) -> OAuthToken | None:
    """RFC 7009: revoke an access or refresh token (refresh revokes its family)."""
    digest = sha256_hex(token)
    record = await db.scalar(
        select(OAuthToken).where((OAuthToken.access_hash == digest) | (OAuthToken.refresh_hash == digest))
    )
    if record is None or (client_id is not None and record.client_id != client_id):
        return None
    if record.refresh_hash == digest:
        await revoke_family(db, record.family_id)
    elif record.revoked_at is None:
        record.revoked_at = datetime.now(UTC)
    return record


@dataclass(frozen=True)
class CreatedPat:
    token: str
    record: ApiToken


async def create_pat(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    scopes: list[str],
    catalogs: list[str] | None,
    days: int,
) -> CreatedPat:
    if not 1 <= days <= PAT_MAX_DAYS:
        raise ValueError(f"expiry must be between 1 and {PAT_MAX_DAYS} days")
    token = new_token(PAT_PREFIX)
    record = ApiToken(
        user_id=user_id,
        name=name[:100],
        prefix=token[: len(PAT_PREFIX) + 6],
        hash=sha256_hex(token),
        scopes=sorted(set(scopes)),
        catalogs=sorted(set(catalogs)) if catalogs is not None else None,
        expires_at=datetime.now(UTC) + timedelta(days=days),
    )
    db.add(record)
    await db.flush()
    return CreatedPat(token, record)
