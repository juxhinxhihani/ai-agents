"""Recent plugin releases for the what's-new page."""

import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.db.models import Catalog, Plugin, PluginVersion

MAX_NOTES_LINES = 12


def release_notes(changelog: str | None, version: str) -> str:
    """The `## <version>` section of a CHANGELOG.md, trimmed. Empty when there is none."""
    if not changelog:
        return ""
    match = re.search(rf"^##\s+\[?v?{re.escape(version)}\]?[^\n]*\n(.*?)(?=^##\s|\Z)", changelog, re.M | re.S)
    if not match:
        return ""
    lines = [ln.rstrip() for ln in match.group(1).strip().splitlines() if ln.strip()]
    if len(lines) > MAX_NOTES_LINES:
        lines = [*lines[:MAX_NOTES_LINES], "…"]
    return "\n".join(lines)


@dataclass(frozen=True)
class Release:
    catalog: str
    plugin: str
    version: str
    published_at: datetime
    notes: str
    has_previous: bool


async def recent(db: AsyncSession, catalogs: list[str], limit: int = 40) -> list[Release]:
    if not catalogs:
        return []
    rows = (
        await db.execute(
            select(Catalog.slug, Plugin.name, Plugin.id, PluginVersion)
            .join(Plugin, Plugin.catalog_id == Catalog.id)
            .join(PluginVersion, PluginVersion.plugin_id == Plugin.id)
            .where(Catalog.slug.in_(catalogs), PluginVersion.yanked_at.is_(None))
            .order_by(PluginVersion.published_at.desc())
            .limit(limit)
        )
    ).all()
    counts: dict[object, int] = {}
    for _, _, plugin_id, _ in rows:
        if plugin_id not in counts:
            counts[plugin_id] = len(
                (await db.scalars(select(PluginVersion.id).where(PluginVersion.plugin_id == plugin_id))).all()
            )
    return [
        Release(slug, name, v.version, v.published_at, release_notes(v.changelog_md, v.version), counts[pid] > 1)
        for slug, name, pid, v in rows
    ]
