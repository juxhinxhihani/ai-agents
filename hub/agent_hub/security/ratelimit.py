"""Fixed-window rate limiting stored in PostgreSQL (safe across gunicorn workers)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.db.models import RateLimitWindow

_UPSERT = text(
    """
    INSERT INTO rate_limit_windows (key, window_start, count) VALUES (:key, :ws, 1)
    ON CONFLICT (key, window_start) DO UPDATE SET count = rate_limit_windows.count + 1
    RETURNING count
    """
)
_PEEK = text("SELECT count FROM rate_limit_windows WHERE key = :key AND window_start = :ws")


def _window_start(window_seconds: int, now: datetime | None = None) -> datetime:
    now = now or datetime.now(UTC)
    epoch = int(now.timestamp())
    return datetime.fromtimestamp(epoch - epoch % window_seconds, UTC)


async def hit(session: AsyncSession, key: str, limit: int, window_seconds: int) -> bool:
    """Count one event; return True when it is still within the limit."""
    result = await session.execute(_UPSERT, {"key": key, "ws": _window_start(window_seconds)})
    count = int(result.scalar_one())
    await session.commit()
    return count <= limit


async def is_blocked(session: AsyncSession, key: str, limit: int, window_seconds: int) -> bool:
    result = await session.execute(_PEEK, {"key": key, "ws": _window_start(window_seconds)})
    count = result.scalar_one_or_none()
    return count is not None and int(count) >= limit


async def purge_older_than(session: AsyncSession, age: timedelta) -> int:
    result = await session.execute(delete(RateLimitWindow).where(RateLimitWindow.window_start < func.now() - age))
    await session.commit()
    return int(getattr(result, "rowcount", 0) or 0)
