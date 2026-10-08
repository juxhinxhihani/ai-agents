"""Usage counters: how often each skill, agent, command and plugin is fetched. Counts only, never user data."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_hub.db.models import UsageDaily
from agent_hub.logging import get_logger

log = get_logger(__name__)
RETENTION_DAYS = 400
RANGES = (7, 30, 90)


async def record(
    sessionmaker: async_sessionmaker[AsyncSession], catalog: str, plugin: str, kind: str, name: str, channel: str
) -> None:
    """Add one use. Runs in its own session and never raises: counting must not break a download."""
    now = datetime.now(UTC)
    stmt = insert(UsageDaily).values(
        day=now.date(), catalog=catalog, plugin=plugin, kind=kind, name=name, channel=channel, count=1, last_at=now
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["day", "catalog", "plugin", "kind", "name", "channel"],
        set_={"count": UsageDaily.count + 1, "last_at": now},
    )
    try:
        async with sessionmaker() as db:
            await db.execute(stmt)
            await db.commit()
    except Exception as exc:  # noqa: BLE001 - statistics are best effort
        log.warning("usage.record_failed", error=type(exc).__name__)


@dataclass(frozen=True)
class Row:
    catalog: str
    plugin: str
    kind: str
    name: str
    total: int
    mcp: int
    downloads: int
    last_at: datetime


async def top(db: AsyncSession, catalogs: list[str], days: int, limit: int = 100) -> list[Row]:
    if not catalogs:
        return []
    since = date.today() - timedelta(days=days - 1)
    mcp = func.coalesce(func.sum(UsageDaily.count).filter(UsageDaily.channel == "mcp"), 0)
    total = func.sum(UsageDaily.count)
    rows = await db.execute(
        select(
            UsageDaily.catalog,
            UsageDaily.plugin,
            UsageDaily.kind,
            UsageDaily.name,
            total,
            mcp,
            func.max(UsageDaily.last_at),
        )
        .where(UsageDaily.catalog.in_(catalogs), UsageDaily.day >= since)
        .group_by(UsageDaily.catalog, UsageDaily.plugin, UsageDaily.kind, UsageDaily.name)
        .order_by(total.desc(), UsageDaily.name)
        .limit(limit)
    )
    return [Row(c, p, k, n, int(t), int(m), int(t) - int(m), last) for c, p, k, n, t, m, last in rows.all()]


async def per_day(db: AsyncSession, catalogs: list[str], days: int) -> list[tuple[date, int]]:
    if not catalogs:
        return []
    since = date.today() - timedelta(days=days - 1)
    rows = (
        await db.execute(
            select(UsageDaily.day, func.sum(UsageDaily.count))
            .where(UsageDaily.catalog.in_(catalogs), UsageDaily.day >= since)
            .group_by(UsageDaily.day)
        )
    ).all()
    counts = {d: int(c) for d, c in rows}
    return [(since + timedelta(days=i), counts.get(since + timedelta(days=i), 0)) for i in range(days)]
