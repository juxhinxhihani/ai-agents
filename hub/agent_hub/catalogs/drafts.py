"""Skill inbox: drafts saved from a chat (MCP), the CLI (API) or the web UI, reviewed before they reach a plugin.

A draft belongs to one user and is served to nobody. Promoting drafts builds a normal plugin version (an
existing plugin, or a new one) and sends it through `service.publish`, so every archive check still applies.
"""

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import yaml
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from agent_hub.catalogs import service, skill_upload
from agent_hub.catalogs.service import SLUG_RE
from agent_hub.catalogs.skill_upload import SKILL_NAME_RE, SkillFiles
from agent_hub.catalogs.storage import Storage
from agent_hub.catalogs.zipcheck import MAX_SCAN_FILE, SECRET_PATTERNS, parse_frontmatter
from agent_hub.db.models import Catalog, Plugin, SkillDraft

MAX_DRAFTS = 200  # per user
MAX_TEXT_FILES = 20
MAX_TEXT_BYTES = 1024 * 1024
MAX_DESCRIPTION = 1024
MAX_NOTE = 500
NEW_PLUGIN_VERSION = "0.1.0"
FILE_PATH_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*){0,4}$")

Source = Literal["mcp", "api", "ui"]


class DraftError(ValueError):
    """A problem the caller can fix; the message is safe to show."""


@dataclass(frozen=True)
class Saved:
    draft: SkillDraft
    status: Literal["created", "updated", "unchanged"]


def content_digest(files: dict[str, bytes]) -> str:
    """Hash of paths and contents, independent of zip layout (the CLI computes the same value)."""
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.encode() + b"\0" + hashlib.sha256(files[path]).digest())
    return digest.hexdigest()


def scan_secrets(skill: SkillFiles) -> None:
    for path, data in sorted(skill.files.items()):
        if len(data) > MAX_SCAN_FILE:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                raise DraftError(f"possible secret ({label}) in {path}; remove it and save again")


def from_text(name: str, description: str, instructions: str, files: dict[str, str] | None = None) -> SkillFiles:
    """Build a skill from chat-sized text. A full SKILL.md is accepted as `instructions`; name and description win."""
    name = name.strip()
    if not SKILL_NAME_RE.match(name):
        raise DraftError("name must be lowercase letters, digits and '-', at most 64 characters (e.g. weekly-report)")
    description = " ".join(description.split())
    if not 10 <= len(description) <= MAX_DESCRIPTION:
        raise DraftError("description must say when to use the skill (10 to 1024 characters)")
    meta, body = parse_frontmatter(instructions.strip())
    if not body.strip():
        raise DraftError("instructions are empty")
    front = yaml.safe_dump(
        {**meta, "name": name, "description": description}, sort_keys=False, allow_unicode=True, width=1_000_000
    )
    out = {"SKILL.md": f"---\n{front}---\n\n{body.strip()}\n".encode()}
    extra = files or {}
    if len(extra) > MAX_TEXT_FILES:
        raise DraftError(f"at most {MAX_TEXT_FILES} extra files")
    for path, text in extra.items():
        if not isinstance(text, str) or len(path) > 200 or not FILE_PATH_RE.match(path) or path == "SKILL.md":
            raise DraftError(f"invalid file {path!r}: use relative paths like references/notes.md with text content")
        out[path] = text.encode()
    if sum(len(v) for v in out.values()) > MAX_TEXT_BYTES:
        raise DraftError("skill is larger than 1 MB; keep long material in fewer, shorter files")
    skill = SkillFiles(name, description, out)
    scan_secrets(skill)
    return skill


def files_of(draft: SkillDraft) -> SkillFiles:
    return skill_upload.read_skill(draft.archive)


async def save(
    db: AsyncSession,
    user_id: uuid.UUID,
    skill: SkillFiles,
    *,
    source: Source,
    client_id: str | None = None,
    note: str | None = None,
) -> Saved:
    """Create the draft, or replace the user's draft with the same name. Same content: nothing changes."""
    scan_secrets(skill)
    digest = content_digest(skill.files)
    draft = await db.scalar(select(SkillDraft).where(SkillDraft.user_id == user_id, SkillDraft.name == skill.name))
    if draft is not None and draft.sha256 == digest:
        return Saved(draft, "unchanged")
    now = datetime.now(UTC)
    if draft is None:
        count = await db.scalar(select(func.count()).select_from(SkillDraft).where(SkillDraft.user_id == user_id))
        if (count or 0) >= MAX_DRAFTS:
            raise DraftError(f"your inbox is full ({MAX_DRAFTS} drafts); promote or discard some first")
        draft = SkillDraft(user_id=user_id, name=skill.name, created_at=now)
        db.add(draft)
        status: Literal["created", "updated"] = "created"
    else:
        status = "updated"
    archive = skill_upload.pack(skill)
    draft.description = skill.description
    draft.archive = archive
    draft.sha256 = digest
    draft.size = len(archive)
    draft.file_count = len(skill.files)
    draft.source = source
    draft.client_id = client_id
    draft.note = (note or "").strip()[:MAX_NOTE] or None
    draft.updated_at = now
    await db.flush()
    return Saved(draft, status)


async def list_for(db: AsyncSession, user_id: uuid.UUID) -> list[SkillDraft]:
    """The user's drafts, newest first, without their archives (never read `archive` on these rows)."""
    stmt = (
        select(SkillDraft)
        .options(defer(SkillDraft.archive))
        .where(SkillDraft.user_id == user_id)
        .order_by(SkillDraft.updated_at.desc())
    )
    return list((await db.scalars(stmt)).all())


async def get_many(db: AsyncSession, user_id: uuid.UUID, ids: set[uuid.UUID]) -> list[SkillDraft]:
    stmt = select(SkillDraft).where(SkillDraft.user_id == user_id, SkillDraft.id.in_(ids)).order_by(SkillDraft.name)
    return list((await db.scalars(stmt)).all())


async def get_for(db: AsyncSession, user_id: uuid.UUID, draft_id: uuid.UUID) -> SkillDraft | None:
    return await db.scalar(select(SkillDraft).where(SkillDraft.id == draft_id, SkillDraft.user_id == user_id))


def _note(drafts: list[SkillDraft], actor: str) -> str:
    names = ", ".join(f"`{d.name}`" for d in drafts)
    noun = "skill" if len(drafts) == 1 else "skills"
    return f"Add or update {noun} {names} (from the Agent Hub inbox of {actor})."


async def promote(
    db: AsyncSession,
    storage: Storage,
    catalog: Catalog,
    plugin: Plugin,
    drafts: list[SkillDraft],
    *,
    bump: str,
    actor: str,
    user_id: uuid.UUID,
) -> service.Published:
    """Merge drafts into the plugin's served version as the next version, then remove them from the inbox."""
    if not drafts:
        raise DraftError("select at least one draft")
    base, versions = await service.base_version(db, catalog.slug, plugin)
    if base is None:
        raise DraftError("this plugin has no version to add skills to")
    data = skill_upload.with_skills(
        storage.get(base.storage_key),
        base.root_prefix,
        [files_of(d) for d in drafts],
        skill_upload.next_version(versions, "patch" if bump == "patch" else "minor"),
        _note(drafts, actor),
    )
    result = await service.publish(db, storage, catalog, data, user_id=user_id, may_create=False)
    for draft in drafts:
        await db.delete(draft)
    return result


async def promote_new(
    db: AsyncSession,
    storage: Storage,
    catalog: Catalog,
    name: str,
    description: str,
    drafts: list[SkillDraft],
    *,
    actor: str,
    user_id: uuid.UUID,
) -> service.Published:
    """Create a plugin (version 0.1.0) holding the drafts. The caller checks the catalog admin role."""
    if not drafts:
        raise DraftError("select at least one draft")
    name = name.strip()
    description = " ".join(description.split())
    if not SLUG_RE.match(name):
        raise DraftError("plugin name must be lowercase letters, digits and '-', 2 to 63 characters")
    if not 3 <= len(description) <= 500:
        raise DraftError("describe the plugin in 3 to 500 characters")
    if await db.scalar(select(Plugin.id).where(Plugin.catalog_id == catalog.id, Plugin.name == name)):
        raise DraftError(f"{catalog.slug} already has a plugin named {name}; add the skills to it instead")
    data = skill_upload.new_plugin(
        name, description, [files_of(d) for d in drafts], NEW_PLUGIN_VERSION, _note(drafts, actor)
    )
    result = await service.publish(db, storage, catalog, data, user_id=user_id, may_create=True)
    for draft in drafts:
        await db.delete(draft)
    return result
