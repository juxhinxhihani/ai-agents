"""User lifecycle: allowlist, upsert on login, deactivation."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.auth.github import ExternalIdentity
from agent_hub.config import Settings
from agent_hub.db.models import AllowedUser, ApiToken, OAuthToken, User, WebSession
from agent_hub.security.crypto import TokenCipher


async def is_allowed(db: AsyncSession, settings: Settings, identity: ExternalIdentity) -> bool:
    login = identity.login.lower()
    if login in settings.admin_github_users:
        return True
    if settings.github_org and identity.org_member:
        return True
    found = await db.scalar(select(AllowedUser.id).where(AllowedUser.login == login))
    return found is not None


async def upsert_user(db: AsyncSession, settings: Settings, cipher: TokenCipher, identity: ExternalIdentity) -> User:
    user = await db.scalar(select(User).where(User.github_id == identity.provider_user_id))
    if user is None:
        # A login can move between GitHub accounts; free the old row's login first.
        await db.execute(update(User).where(User.login == identity.login).values(login=f"~{uuid.uuid4().hex[:12]}"))
        user = User(github_id=identity.provider_user_id, login=identity.login)
        db.add(user)
    user.login = identity.login
    user.name = identity.name
    user.avatar_url = identity.avatar_url
    user.is_active = True
    user.last_login_at = datetime.now(UTC)
    user.github_token_enc = cipher.encrypt(identity.access_token)
    user.github_token_scopes = identity.token_scopes
    user.github_teams = identity.teams
    if identity.login in settings.admin_github_users:
        user.is_admin = True
    await db.flush()
    return user


async def revoke_all_credentials(db: AsyncSession, user_id: uuid.UUID) -> None:
    now = datetime.now(UTC)
    await db.execute(
        update(WebSession).where(WebSession.user_id == user_id, WebSession.revoked_at.is_(None)).values(revoked_at=now)
    )
    await db.execute(
        update(OAuthToken).where(OAuthToken.user_id == user_id, OAuthToken.revoked_at.is_(None)).values(revoked_at=now)
    )
    await db.execute(
        update(ApiToken).where(ApiToken.user_id == user_id, ApiToken.revoked_at.is_(None)).values(revoked_at=now)
    )


async def deactivate(db: AsyncSession, user: User) -> None:
    user.is_active = False
    await revoke_all_credentials(db, user.id)
