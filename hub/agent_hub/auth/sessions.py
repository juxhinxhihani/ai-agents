"""Server-side web sessions. Only the SHA-256 of the session id is stored."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request
from starlette.responses import Response

from agent_hub.config import Settings
from agent_hub.db.models import User, WebSession
from agent_hub.security.audit import client_ip
from agent_hub.security.crypto import Signer, new_token, sha256_hex

SESSION_COOKIE = "__Host-ah_session"
TOUCH_EVERY = timedelta(minutes=5)


@dataclass(frozen=True)
class LoadedSession:
    session: WebSession
    user: User
    raw_id: str


class SessionManager:
    def __init__(self, settings: Settings) -> None:
        self._s = settings
        self._csrf = Signer(settings.secret_key.get_secret_value(), "csrf")

    def csrf_token(self, raw_id: str) -> str:
        return self._csrf.mac(raw_id)

    def set_cookie(self, response: Response, raw_id: str) -> None:
        response.set_cookie(
            SESSION_COOKIE,
            raw_id,
            max_age=self._s.session_absolute_days * 86400,
            path="/",
            secure=True,
            httponly=True,
            samesite="lax",
        )

    @staticmethod
    def clear_cookie(response: Response) -> None:
        response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="lax")

    async def create(self, db: AsyncSession, user: User, request: Request) -> str:
        raw = new_token()
        now = datetime.now(UTC)
        db.add(
            WebSession(
                id_hash=sha256_hex(raw),
                user_id=user.id,
                created_at=now,
                last_seen_at=now,
                expires_at=now + timedelta(days=self._s.session_absolute_days),
                ip=client_ip(request),
                user_agent=request.headers.get("user-agent", "")[:300],
            )
        )
        await db.flush()
        return raw

    async def load(self, db: AsyncSession, raw: str | None) -> LoadedSession | None:
        if not raw or len(raw) > 128:
            return None
        row = (
            await db.execute(
                select(WebSession, User)
                .join(User, User.id == WebSession.user_id)
                .where(WebSession.id_hash == sha256_hex(raw))
            )
        ).first()
        if row is None:
            return None
        sess, user = row
        now = datetime.now(UTC)
        idle_deadline = sess.last_seen_at + timedelta(hours=self._s.session_idle_hours)
        if sess.revoked_at is not None or sess.expires_at <= now or idle_deadline <= now or not user.is_active:
            return None
        if now - sess.last_seen_at > TOUCH_EVERY:
            sess.last_seen_at = now
            await db.commit()
        return LoadedSession(sess, user, raw)

    def is_fresh(self, sess: WebSession) -> bool:
        return datetime.now(UTC) - sess.created_at < timedelta(hours=self._s.admin_fresh_hours)

    @staticmethod
    async def revoke(db: AsyncSession, raw: str) -> None:
        await db.execute(
            update(WebSession)
            .where(WebSession.id_hash == sha256_hex(raw), WebSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )

    @staticmethod
    async def revoke_all(db: AsyncSession, user_id: uuid.UUID) -> None:
        await db.execute(
            update(WebSession)
            .where(WebSession.user_id == user_id, WebSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
