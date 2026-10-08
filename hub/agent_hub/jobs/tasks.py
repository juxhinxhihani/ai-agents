"""Scheduled jobs: GitHub user sync, cleanup, retention and operational checks (backup, disk, certificate)."""

import asyncio
import json
import shutil
import socket
import ssl
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_hub.auth import users as user_service
from agent_hub.auth.github import GitHubProvider, IdentityError
from agent_hub.catalogs import usage
from agent_hub.config import Settings
from agent_hub.db.models import (
    AuditEvent,
    JobStatus,
    OAuthAuthCode,
    OAuthDeviceCode,
    OAuthToken,
    RateLimitWindow,
    UsageDaily,
    User,
    WebSession,
)
from agent_hub.logging import get_logger
from agent_hub.security import audit
from agent_hub.security.crypto import TokenCipher

log = get_logger("agent_hub.jobs")

AUDIT_RETENTION = timedelta(days=365)
BACKUP_MAX_AGE = timedelta(hours=26)
DISK_ALERT_RATIO = 0.80
CERT_ALERT = timedelta(days=14)


async def record_status(
    db: AsyncSession, name: str, *, ok: bool, error: str | None = None, meta: dict[str, Any] | None = None
) -> None:
    row = await db.get(JobStatus, name)
    now = datetime.now(UTC)
    if row is None:
        row = JobStatus(name=name, meta_json={})
        db.add(row)
    row.last_run_at = now
    if ok:
        row.last_ok_at = now
        row.last_error = None
    else:
        row.last_error = (error or "failed")[:2000]
    row.meta_json = meta or {}
    await db.commit()


async def github_user_sync(
    db: AsyncSession, settings: Settings, provider: GitHubProvider, cipher: TokenCipher
) -> dict[str, int]:
    """Re-check every active user's GitHub token (and org/teams when configured); deactivate on revocation."""
    checked = deactivated = 0
    users = (await db.scalars(select(User).where(User.is_active.is_(True), User.github_token_enc.is_not(None)))).all()
    for user in users:
        token = cipher.decrypt(user.github_token_enc or "")
        if token is None:
            continue
        checked += 1
        try:
            identity = await provider.refresh_identity(token)
        except IdentityError:
            continue  # GitHub unreachable: never deactivate on transient errors
        reason = None
        if identity is None:
            reason = "github token revoked"
        elif settings.github_org and not identity.org_member and user.login not in settings.admin_github_users:
            reason = "left the organization"
        if reason:
            await user_service.deactivate(db, user)
            await audit.record(
                db,
                "user.deactivated",
                actor_user_id=None,
                target_type="user",
                target_id=user.login,
                meta={"reason": reason},
                commit=False,
            )
            deactivated += 1
        elif identity is not None:
            user.github_teams = identity.teams
    await db.commit()
    return {"checked": checked, "deactivated": deactivated}


async def cleanup(db: AsyncSession) -> dict[str, int]:
    now = datetime.now(UTC)
    results: dict[str, int] = {}
    for name, stmt in {
        "auth_codes": delete(OAuthAuthCode).where(OAuthAuthCode.expires_at < now - timedelta(days=1)),
        "device_codes": delete(OAuthDeviceCode).where(OAuthDeviceCode.expires_at < now - timedelta(days=1)),
        "tokens": delete(OAuthToken).where(
            or_(OAuthToken.family_expires_at < now, OAuthToken.revoked_at < now - timedelta(days=30))
        ),
        "sessions": delete(WebSession).where(
            or_(WebSession.expires_at < now, WebSession.revoked_at < now - timedelta(days=30))
        ),
        "rate_limits": delete(RateLimitWindow).where(RateLimitWindow.window_start < now - timedelta(days=1)),
        "usage": delete(UsageDaily).where(UsageDaily.day < (now - timedelta(days=usage.RETENTION_DAYS)).date()),
        "audit": delete(AuditEvent).where(AuditEvent.at < now - AUDIT_RETENTION),
    }.items():
        result = await db.execute(stmt)
        results[name] = int(getattr(result, "rowcount", 0) or 0)
    await db.commit()
    return results


def backup_status(path: Path, now: datetime | None = None) -> tuple[bool, str, dict[str, Any]]:
    """The backup container writes status.json after every run."""
    now = now or datetime.now(UTC)
    if not path.exists():
        return False, "no backup has run yet", {}
    try:
        data = json.loads(path.read_text())
        finished = datetime.fromisoformat(str(data["finished_at"]))
    except (ValueError, KeyError) as exc:
        return False, f"unreadable backup status: {exc}", {}
    if data.get("status") != "ok":
        return False, f"last backup failed: {data.get('error', 'unknown')}", data
    if now - finished > BACKUP_MAX_AGE:
        return False, f"last successful backup is older than {BACKUP_MAX_AGE}", data
    return True, "ok", data


def disk_status(path: Path) -> tuple[bool, str, dict[str, Any]]:
    usage = shutil.disk_usage(path)
    ratio = usage.used / usage.total
    meta = {"used_ratio": round(ratio, 3), "free_gb": round(usage.free / 1e9, 1)}
    return ratio < DISK_ALERT_RATIO, ("ok" if ratio < DISK_ALERT_RATIO else f"disk {ratio:.0%} full"), meta


async def certificate_status(host: str, port: int = 443) -> tuple[bool, str, dict[str, Any]]:
    def probe() -> datetime:
        ctx = ssl.create_default_context()
        with (
            socket.create_connection((host, port), timeout=10) as sock,
            ctx.wrap_socket(sock, server_hostname=host) as tls,
        ):
            cert = tls.getpeercert() or {}
        expires = ssl.cert_time_to_seconds(str(cert["notAfter"]))
        return datetime.fromtimestamp(expires, UTC)

    try:
        not_after = await asyncio.to_thread(probe)
    except (OSError, ssl.SSLError, KeyError, ValueError) as exc:
        return False, f"certificate check failed: {type(exc).__name__}", {}
    left = not_after - datetime.now(UTC)
    meta = {"not_after": not_after.isoformat(), "days_left": left.days}
    return left > CERT_ALERT, ("ok" if left > CERT_ALERT else f"certificate expires in {left.days} days"), meta


async def run_checks(db: AsyncSession, settings: Settings, backup_file: Path) -> None:
    ok, message, meta = backup_status(backup_file)
    await record_status(db, "check.backup", ok=ok, error=None if ok else message, meta=meta)
    ok, message, meta = disk_status(settings.storage_dir if settings.storage_dir.exists() else Path("/"))
    await record_status(db, "check.disk", ok=ok, error=None if ok else message, meta=meta)
    if settings.is_prod:
        host = settings.base_url.split("://", 1)[1].split("/", 1)[0]
        ok, message, meta = await certificate_status(host)
        await record_status(db, "check.certificate", ok=ok, error=None if ok else message, meta=meta)


async def degraded_checks(sessionmaker: async_sessionmaker[AsyncSession]) -> dict[str, str]:
    """Checks the scheduler reported as failing (used by /ready)."""
    async with sessionmaker() as db:
        rows = (await db.scalars(select(JobStatus).where(JobStatus.name.startswith("check.")))).all()
    stale = datetime.now(UTC) - timedelta(hours=2)
    out: dict[str, str] = {}
    for row in rows:
        if row.last_error:
            out[row.name] = row.last_error
        elif row.last_run_at is None or row.last_run_at < stale:
            out[row.name] = "check has not run recently"
    return out


__all__ = ["cleanup", "degraded_checks", "github_user_sync", "run_checks"]
