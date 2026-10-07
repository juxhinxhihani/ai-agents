"""Resolve a user's effective catalog grants."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.auth.principal import ROLE_ORDER
from agent_hub.db.models import Catalog, Grant, GroupMember


async def effective_grants(
    session: AsyncSession, user_id: uuid.UUID, login: str, is_admin: bool, team_slugs: list[str] | None = None
) -> dict[str, str]:
    """catalog slug -> highest role. Admins get admin everywhere; standards catalogs are readable by all users."""
    catalogs = (await session.execute(select(Catalog.id, Catalog.slug, Catalog.kind))).all()
    if is_admin:
        return {slug: "admin" for _, slug, _ in catalogs}

    result: dict[str, str] = {slug: "reader" for _, slug, kind in catalogs if kind == "standards"}
    by_id = {cid: slug for cid, slug, _ in catalogs}

    group_ids = select(GroupMember.group_id).where(GroupMember.login == login.lower())
    subject = or_(Grant.user_id == user_id, Grant.group_id.in_(group_ids))
    if team_slugs:
        subject = or_(subject, Grant.github_team_slug.in_(team_slugs))
    rows = (await session.execute(select(Grant.catalog_id, Grant.role).where(subject))).all()
    for catalog_id, role in rows:
        slug = by_id.get(catalog_id)
        if slug is None:
            continue
        if slug not in result or ROLE_ORDER[role] > ROLE_ORDER[result[slug]]:
            result[slug] = role
    return result
