"""JSON API: publish, yank, pins, catalog listing and administration."""

from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from agent_hub.auth.principal import Action, Principal, authorize
from agent_hub.auth.resource import authenticate, require
from agent_hub.catalogs import marketplace, service
from agent_hub.catalogs.routes import storage_of
from agent_hub.catalogs.service import SLUG_RE
from agent_hub.catalogs.zipcheck import MAX_ZIP_BYTES
from agent_hub.db.models import Catalog, Plugin, PluginVersion
from agent_hub.security import audit, ratelimit
from agent_hub.web.deps import DB, SettingsDep

router = APIRouter(prefix="/api", tags=["api"])


class CatalogOut(BaseModel):
    slug: str
    kind: str
    display_name: str
    role: str
    marketplace_url: str


class PluginOut(BaseModel):
    name: str
    description: str | None
    version: str
    sha256: str
    pinned: bool
    archive_url: str


class PublishOut(BaseModel):
    catalog: str
    plugin: str
    version: str
    sha256: str
    size: int
    archive_url: str
    marketplace_url: str
    skills: list[str]


class YankIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PinIn(BaseModel):
    version: str = Field(min_length=1, max_length=64)


class CatalogIn(BaseModel):
    slug: str = Field(min_length=2, max_length=63)
    kind: str = Field(pattern="^(standards|client)$")
    display_name: str = Field(min_length=1, max_length=200)


async def _principal(request: Request, db: DB, settings: SettingsDep) -> Principal:
    return await authenticate(request, db, settings, allow_session=True)


@router.get("/me")
async def me(request: Request, db: DB, settings: SettingsDep) -> dict[str, Any]:
    p = await _principal(request, db, settings)
    return {
        "login": p.login,
        "is_admin": p.is_admin,
        "kind": p.kind,
        "scopes": sorted(p.scopes),
        "catalogs": p.readable_catalogs(),
    }


@router.get("/catalogs", response_model=list[CatalogOut])
async def list_catalogs(request: Request, db: DB, settings: SettingsDep) -> list[CatalogOut]:
    p = await _principal(request, db, settings)
    readable = p.readable_catalogs()
    rows = (
        await db.scalars(select(Catalog).where(Catalog.slug.in_(readable)).order_by(Catalog.kind.desc(), Catalog.slug))
    ).all()
    return [
        CatalogOut(
            slug=c.slug,
            kind=c.kind,
            display_name=c.display_name,
            role=p.grants[c.slug],
            marketplace_url=f"{settings.base_url}/m/{c.slug}/marketplace.json",
        )
        for c in rows
    ]


@router.get("/catalogs/{catalog}/plugins", response_model=list[PluginOut])
async def list_plugins(catalog: str, request: Request, db: DB, settings: SettingsDep) -> list[PluginOut]:
    p = await _principal(request, db, settings)
    require(p, settings, Action.CATALOG_READ, catalog)
    return [
        PluginOut(
            name=c.plugin.name,
            description=c.plugin.description,
            version=c.version.version,
            sha256=c.version.sha256,
            pinned=c.pinned,
            archive_url=marketplace.archive_url(settings.base_url, catalog, c.plugin.name, c.version.version),
        )
        for c in await service.current_plugins(db, [catalog])
    ]


@router.post("/catalogs", status_code=201, response_model=CatalogOut)
async def create_catalog(body: CatalogIn, request: Request, db: DB, settings: SettingsDep) -> CatalogOut:
    p = await _principal(request, db, settings)
    require(p, settings, Action.ADMIN)
    if not SLUG_RE.match(body.slug) or (body.kind == "client" and not body.slug.startswith("client-")):
        raise HTTPException(422, "slug must be lowercase letters, digits and '-'; client catalogs start with 'client-'")
    if await service.get_catalog(db, body.slug) is not None:
        raise HTTPException(409, "catalog already exists")
    cat = Catalog(slug=body.slug, kind=body.kind, display_name=body.display_name)
    db.add(cat)
    await audit.record(
        db, "catalog.created", request=request, actor_user_id=p.user_id, target_type="catalog", target_id=body.slug
    )
    return CatalogOut(
        slug=cat.slug,
        kind=cat.kind,
        display_name=cat.display_name,
        role="admin",
        marketplace_url=f"{settings.base_url}/m/{cat.slug}/marketplace.json",
    )


@router.post("/publish", status_code=201, response_model=PublishOut)
async def publish(
    request: Request,
    db: DB,
    settings: SettingsDep,
    file: Annotated[
        UploadFile, File(description="Plugin zip (.claude-plugin/plugin.json at the top or one folder down)")
    ],
    catalog: Annotated[str, Form(max_length=80)],
) -> PublishOut:
    p = await authenticate(request, db, settings, allow_session=False, challenge_scope="catalog:publish")
    require(p, settings, Action.PUBLISH, catalog)
    if not await ratelimit.hit(db, f"publish:{p.token_id or p.user_id}", 30, 3600):
        raise HTTPException(429, "publish rate limit reached (30 per hour)")
    data = await file.read(MAX_ZIP_BYTES + 1)
    cat = await service.get_catalog(db, catalog)
    if cat is None:
        raise HTTPException(404, "not found")
    may_create = authorize(p, Action.CATALOG_ADMIN, catalog).allowed
    try:
        result = await service.publish(db, storage_of(request), cat, data, user_id=p.user_id, may_create=may_create)
    except service.PublishError as exc:
        await db.rollback()
        await audit.record(
            db,
            "plugin.publish_rejected",
            request=request,
            actor_user_id=p.user_id,
            target_type="catalog",
            target_id=catalog,
            meta={"reason": exc.message},
        )
        raise HTTPException(exc.status, exc.message) from exc
    await audit.record(
        db,
        "plugin.published",
        request=request,
        actor_user_id=p.user_id,
        actor_client_id=p.client_id,
        target_type="plugin_version",
        target_id=f"{catalog}/{result.plugin.name}@{result.version.version}",
        meta={"sha256": result.version.sha256, "size": result.version.size},
    )
    return PublishOut(
        catalog=catalog,
        plugin=result.plugin.name,
        version=result.version.version,
        sha256=result.version.sha256,
        size=result.version.size,
        archive_url=marketplace.archive_url(settings.base_url, catalog, result.plugin.name, result.version.version),
        marketplace_url=f"{settings.base_url}/m/{catalog}/marketplace.json",
        skills=[i.name for i in result.checked.items if i.kind == "skill"],
    )


async def _plugin(db: DB, catalog: str, plugin: str) -> tuple[Catalog, Plugin]:
    row = (
        await db.execute(
            select(Catalog, Plugin)
            .join(Plugin, Plugin.catalog_id == Catalog.id)
            .where(Catalog.slug == catalog, Plugin.name == plugin)
        )
    ).first()
    if row is None:
        raise HTTPException(404, "not found")
    return row[0], row[1]


@router.post("/catalogs/{catalog}/plugins/{plugin}/versions/{version}/yank")
async def yank(
    catalog: str, plugin: str, version: str, body: YankIn, request: Request, db: DB, settings: SettingsDep
) -> dict[str, str]:
    p = await authenticate(request, db, settings, allow_session=False, challenge_scope="catalog:publish")
    require(p, settings, Action.PUBLISH, catalog)
    _, plug = await _plugin(db, catalog, plugin)
    ver = await db.scalar(
        select(PluginVersion).where(PluginVersion.plugin_id == plug.id, PluginVersion.version == version)
    )
    if ver is None:
        raise HTTPException(404, "not found")
    await service.yank(db, ver, body.reason)
    await audit.record(
        db,
        "plugin.yanked",
        request=request,
        actor_user_id=p.user_id,
        target_type="plugin_version",
        target_id=f"{catalog}/{plugin}@{version}",
        meta={"reason": body.reason},
    )
    return {"status": "yanked"}


@router.put("/catalogs/{catalog}/pins/{plugin}")
async def pin(
    catalog: str, plugin: str, body: PinIn, request: Request, db: DB, settings: SettingsDep
) -> dict[str, str]:
    p = await authenticate(request, db, settings, allow_session=False, challenge_scope="catalog:publish")
    require(p, settings, Action.CATALOG_ADMIN, catalog)
    cat, plug = await _plugin(db, catalog, plugin)
    if await service.find_version(db, catalog, plugin, body.version) is None:
        raise HTTPException(404, "version not found")
    await service.set_pin(db, cat, plug, body.version)
    await audit.record(
        db,
        "plugin.pinned",
        request=request,
        actor_user_id=p.user_id,
        target_type="plugin",
        target_id=f"{catalog}/{plugin}",
        meta={"version": body.version},
    )
    return {"status": "pinned", "version": body.version}


@router.delete("/catalogs/{catalog}/pins/{plugin}")
async def unpin(catalog: str, plugin: str, request: Request, db: DB, settings: SettingsDep) -> dict[str, str]:
    p = await authenticate(request, db, settings, allow_session=False, challenge_scope="catalog:publish")
    require(p, settings, Action.CATALOG_ADMIN, catalog)
    cat, plug = await _plugin(db, catalog, plugin)
    await service.set_pin(db, cat, plug, None)
    await audit.record(
        db,
        "plugin.unpinned",
        request=request,
        actor_user_id=p.user_id,
        target_type="plugin",
        target_id=f"{catalog}/{plugin}",
    )
    return {"status": "unpinned"}


@router.get("/openapi.json", include_in_schema=False)
async def openapi(request: Request, db: DB, settings: SettingsDep) -> JSONResponse:
    p = await _principal(request, db, settings)
    require(p, settings, Action.ADMIN)
    app = request.app
    return JSONResponse(
        get_openapi(
            title="Agent Hub API",
            version=app.version,
            routes=[r for r in app.routes if getattr(r, "path", "").startswith("/api/")],
        )
    )
