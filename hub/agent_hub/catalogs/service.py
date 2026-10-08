"""Catalog queries and mutations: current versions, file access, publish, yank, pins."""

import hashlib
import io
import re
import uuid
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime

import semver
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_hub.catalogs.storage import Storage
from agent_hub.catalogs.zipcheck import ArchiveError, CheckedArchive, check_archive, is_newer
from agent_hub.db.models import Catalog, Pin, Plugin, PluginItem, PluginVersion

MAX_FILE_BYTES = 512 * 1024
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")


@dataclass(frozen=True)
class CurrentPlugin:
    catalog: Catalog
    plugin: Plugin
    version: PluginVersion
    pinned: bool


async def get_catalog(db: AsyncSession, slug: str) -> Catalog | None:
    return await db.scalar(select(Catalog).where(Catalog.slug == slug))


async def current_plugins(db: AsyncSession, catalog_slugs: list[str]) -> list[CurrentPlugin]:
    """Each plugin at its pinned version, else the highest non-yanked version."""
    if not catalog_slugs:
        return []
    rows = (
        await db.execute(
            select(Catalog, Plugin, PluginVersion)
            .join(Plugin, Plugin.catalog_id == Catalog.id)
            .join(PluginVersion, PluginVersion.plugin_id == Plugin.id)
            .where(Catalog.slug.in_(catalog_slugs))
        )
    ).all()
    pins = {(p.catalog_id, p.plugin_id): p.version for p in (await db.scalars(select(Pin))).all()}
    best: dict[uuid.UUID, CurrentPlugin] = {}
    for catalog, plugin, version in rows:
        pin = pins.get((catalog.id, plugin.id))
        if pin is not None:
            if version.version == pin:
                best[plugin.id] = CurrentPlugin(catalog, plugin, version, True)
            continue
        if version.yanked_at is not None:
            continue
        current = best.get(plugin.id)
        if current is None or semver.Version.parse(version.version) > semver.Version.parse(current.version.version):
            best[plugin.id] = CurrentPlugin(catalog, plugin, version, False)
    order = {slug: i for i, slug in enumerate(catalog_slugs)}
    return sorted(best.values(), key=lambda c: (order.get(c.catalog.slug, 99), c.plugin.name))


async def find_version(
    db: AsyncSession, catalog: str, plugin: str, version: str
) -> tuple[Plugin, PluginVersion] | None:
    row = (
        await db.execute(
            select(Plugin, PluginVersion)
            .join(Catalog, Catalog.id == Plugin.catalog_id)
            .join(PluginVersion, PluginVersion.plugin_id == Plugin.id)
            .where(Catalog.slug == catalog, Plugin.name == plugin, PluginVersion.version == version)
        )
    ).first()
    return (row[0], row[1]) if row else None


async def base_version(db: AsyncSession, catalog: str, plugin: Plugin) -> tuple[PluginVersion | None, list[str]]:
    """The version new skills are merged into (served, else newest published) and all version strings."""
    versions = list((await db.scalars(select(PluginVersion).where(PluginVersion.plugin_id == plugin.id))).all())
    current = next((c for c in await current_plugins(db, [catalog]) if c.plugin.id == plugin.id), None)
    base = current.version if current else (max(versions, key=lambda v: v.published_at) if versions else None)
    return base, [v.version for v in versions]


async def items_for(db: AsyncSession, version_ids: list[uuid.UUID], kind: str | None = None) -> list[PluginItem]:
    if not version_ids:
        return []
    stmt = select(PluginItem).where(PluginItem.plugin_version_id.in_(version_ids))
    if kind:
        stmt = stmt.where(PluginItem.kind == kind)
    return list((await db.scalars(stmt.order_by(PluginItem.kind, PluginItem.name))).all())


def open_archive(storage: Storage, version: PluginVersion) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(storage.get(version.storage_key)))


def read_text(storage: Storage, version: PluginVersion, path: str) -> str | None:
    """Read one file from a published version (path relative to the plugin root)."""
    clean = path.strip("/")
    if not clean or ".." in clean.split("/") or clean.startswith("\\"):
        return None
    with open_archive(storage, version) as zf:
        try:
            info = zf.getinfo(version.root_prefix + clean)
        except KeyError:
            return None
        if info.is_dir() or info.file_size > MAX_FILE_BYTES:
            return None
        try:
            return zf.read(info).decode("utf-8")
        except UnicodeDecodeError:
            return None


def list_files(storage: Storage, version: PluginVersion, prefix: str) -> list[str]:
    with open_archive(storage, version) as zf:
        base = version.root_prefix + prefix.strip("/") + "/"
        return sorted(
            i.filename[len(version.root_prefix) :]
            for i in zf.infolist()
            if i.filename.startswith(base) and not i.is_dir()
        )


class PublishError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class Published:
    plugin: Plugin
    version: PluginVersion
    checked: CheckedArchive


async def publish(
    db: AsyncSession, storage: Storage, catalog: Catalog, data: bytes, *, user_id: uuid.UUID, may_create: bool
) -> Published:
    try:
        checked = check_archive(data)
    except ArchiveError as exc:
        raise PublishError(422, str(exc)) from exc
    plugin = await db.scalar(select(Plugin).where(Plugin.catalog_id == catalog.id, Plugin.name == checked.name))
    if plugin is None:
        if not may_create:
            raise PublishError(403, "new plugin names can only be published by a catalog admin")
        plugin = Plugin(catalog_id=catalog.id, name=checked.name)
        db.add(plugin)
        await db.flush()
    existing = list((await db.scalars(select(PluginVersion.version).where(PluginVersion.plugin_id == plugin.id))).all())
    if not is_newer(checked.version, existing):
        raise PublishError(
            409, f"version {checked.version} must be greater than {max(existing, key=semver.Version.parse)}"
        )
    key = storage.put(data)
    version = PluginVersion(
        plugin_id=plugin.id,
        version=checked.version,
        sha256=hashlib.sha256(data).hexdigest(),
        size=len(data),
        storage_key=key,
        root_prefix=checked.root_prefix,
        manifest_json=checked.manifest,
        changelog_md=checked.changelog,
        published_by=user_id,
    )
    db.add(version)
    await db.flush()
    for item in checked.items:
        db.add(
            PluginItem(
                plugin_version_id=version.id,
                kind=item.kind,
                name=item.name,
                description=item.description,
                path=item.path,
                body=item.body,
            )
        )
    description = checked.manifest.get("description")
    plugin.description = str(description)[:2000] if description else plugin.description
    plugin.latest_version = checked.version
    await db.flush()
    return Published(plugin, version, checked)


async def yank(db: AsyncSession, version: PluginVersion, reason: str) -> None:
    version.yanked_at = datetime.now(UTC)
    version.yank_reason = reason[:500]


async def set_pin(db: AsyncSession, catalog: Catalog, plugin: Plugin, version: str | None) -> None:
    pin = await db.scalar(select(Pin).where(Pin.catalog_id == catalog.id, Pin.plugin_id == plugin.id))
    if version is None:
        if pin is not None:
            await db.delete(pin)
        return
    if pin is None:
        db.add(Pin(catalog_id=catalog.id, plugin_id=plugin.id, version=version))
    else:
        pin.version = version
