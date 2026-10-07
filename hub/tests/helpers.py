"""Builders shared by tests: plugin zips, users, PATs, grants."""

import io
import json
import stat
import uuid
import zipfile
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.auth.tokens import create_pat
from agent_hub.db.models import Catalog, Grant, Group, GroupMember, User
from tests.conftest import Db

SKILL = """---
name: {name}
description: {description}
---
# {name}

Use this skill when {description}.
"""


def plugin_zip(
    name: str = "core",
    version: str = "1.0.0",
    *,
    skills: tuple[str, ...] = ("git-rules",),
    extra: dict[str, str] | None = None,
    root: str = "",
    manifest: dict[str, Any] | None = None,
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        man = manifest if manifest is not None else {"name": name, "version": version, "description": f"{name} plugin"}
        zf.writestr(f"{root}.claude-plugin/plugin.json", json.dumps(man))
        for skill in skills:
            zf.writestr(f"{root}skills/{skill}/SKILL.md", SKILL.format(name=skill, description=f"working on {skill}"))
            zf.writestr(f"{root}skills/{skill}/references/detail.md", f"Details for {skill}.")
        zf.writestr(
            f"{root}agents/reviewer.md", "---\nname: reviewer\ndescription: Reviews code\n---\nReview carefully."
        )
        zf.writestr(
            f"{root}commands/quality-gate.md",
            "---\ndescription: Run the gate\n---\nRun the quality gate for $ARGUMENTS.",
        )
        zf.writestr(f"{root}instructions.md", f"# {name} instructions\nAlways write tests.")
        for path, content in (extra or {}).items():
            zf.writestr(f"{root}{path}", content)
    return buf.getvalue()


def zip_with(entries: list[tuple[zipfile.ZipInfo | str, bytes]], compression: int = zipfile.ZIP_STORED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=compression) as zf:
        for info, data in entries:
            zf.writestr(info, data)
    return buf.getvalue()


def symlink_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name)
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    return info


def ensure_user(db: Db, login: str, *, admin: bool = False) -> uuid.UUID:
    async def go(s: AsyncSession) -> uuid.UUID:
        user = await s.scalar(select(User).where(User.login == login))
        if user is None:
            user = User(github_id=abs(hash(login)) % 10**9, login=login, is_admin=admin)
            s.add(user)
            await s.flush()
        return user.id

    return db(go)


def pat(db: Db, login: str, scopes: list[str], catalogs: list[str] | None = None, *, admin: bool = False) -> str:
    user_id = ensure_user(db, login, admin=admin)

    async def go(s: AsyncSession) -> str:
        return (await create_pat(s, user_id=user_id, name="test", scopes=scopes, catalogs=catalogs, days=30)).token

    return db(go)


def catalog(db: Db, slug: str, kind: str = "client") -> None:
    db.sql(
        "INSERT INTO catalogs (id, slug, kind, display_name) VALUES (uuidv7(), :s, :k, :s) ON CONFLICT DO NOTHING",
        s=slug,
        k=kind,
    )


def grant(db: Db, slug: str, *, login: str | None = None, group: str | None = None, role: str = "reader") -> None:
    async def go(s: AsyncSession) -> None:
        cat = await s.scalar(select(Catalog).where(Catalog.slug == slug))
        assert cat is not None
        if login:
            user = await s.scalar(select(User).where(User.login == login))
            assert user is not None
            s.add(Grant(catalog_id=cat.id, user_id=user.id, role=role))
        if group:
            grp = await s.scalar(select(Group).where(Group.slug == group))
            if grp is None:
                grp = Group(slug=group, name=group)
                s.add(grp)
                await s.flush()
            s.add(Grant(catalog_id=cat.id, group_id=grp.id, role=role))

    db(go)


def add_member(db: Db, group: str, login: str) -> None:
    async def go(s: AsyncSession) -> None:
        grp = await s.scalar(select(Group).where(Group.slug == group))
        assert grp is not None
        s.add(GroupMember(group_id=grp.id, login=login))

    db(go)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
