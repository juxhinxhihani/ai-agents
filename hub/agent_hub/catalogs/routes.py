"""Distribution endpoints: marketplace.json, plugin archives, skill bundles."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from agent_hub.auth.principal import Action
from agent_hub.auth.resource import authenticate, require
from agent_hub.catalogs import bundles, marketplace, service, usage
from agent_hub.catalogs.storage import Storage
from agent_hub.web.deps import DB, SettingsDep

router = APIRouter(tags=["distribution"], include_in_schema=False)


def storage_of(request: Request) -> Storage:
    storage: Storage = request.app.state.storage
    return storage


def _not_modified(request: Request, etag: str) -> bool:
    return request.headers.get("if-none-match") == etag


@router.get("/m/{catalog}/marketplace.json")
async def get_marketplace(catalog: str, request: Request, db: DB, settings: SettingsDep) -> Response:
    principal = await authenticate(request, db, settings)
    require(principal, settings, Action.CATALOG_READ, catalog)
    cat = await service.get_catalog(db, catalog)
    if cat is None:
        raise HTTPException(404, "not found")
    current = await service.current_plugins(db, [catalog])
    body, etag = marketplace.render(marketplace.build(settings.base_url, catalog, cat.display_name, current))
    headers = {"ETag": etag, "Cache-Control": "private, max-age=60", "Vary": "Authorization, Cookie"}
    if _not_modified(request, etag):
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


@router.get("/p/{catalog}/{plugin}/{version}.zip")
async def get_archive(
    catalog: str, plugin: str, version: str, request: Request, db: DB, settings: SettingsDep
) -> Response:
    principal = await authenticate(request, db, settings)
    require(principal, settings, Action.CATALOG_READ, catalog)
    found = await service.find_version(db, catalog, plugin, version)
    if found is None:
        raise HTTPException(404, "not found")
    _, ver = found
    etag = f'"{ver.sha256}"'
    headers = {"ETag": etag, "Cache-Control": "private, max-age=31536000, immutable", "Vary": "Authorization, Cookie"}
    if _not_modified(request, etag):
        return Response(status_code=304, headers=headers)
    data = storage_of(request).get(ver.storage_key)
    await usage.record(request.app.state.sessionmaker, catalog, plugin, "plugin", plugin, "archive")
    headers["Content-Disposition"] = f'attachment; filename="{plugin}-{version}.zip"'
    return Response(data, media_type="application/zip", headers=headers)


@router.get("/skills/{catalog}/bundle.zip")
async def get_bundle(catalog: str, request: Request, db: DB, settings: SettingsDep) -> Response:
    principal = await authenticate(request, db, settings, challenge_scope="skills:read")
    require(principal, settings, Action.SKILLS_READ, catalog)
    current = await service.current_plugins(db, [catalog])
    by_version = {c.version.id: c for c in current}
    items = await service.items_for(db, list(by_version), "skill")
    key = bundles.bundle_key(current)
    etag = f'"{key[:32]}"'
    headers = {"ETag": etag, "Cache-Control": "private, max-age=60", "Vary": "Authorization, Cookie"}
    if _not_modified(request, etag):
        return Response(status_code=304, headers=headers)
    data = bundles.build_bundle(storage_of(request), [(by_version[i.plugin_version_id], i) for i in items])
    headers["Content-Disposition"] = f'attachment; filename="{catalog}-skills.zip"'
    return Response(data, media_type="application/zip", headers=headers)


@router.get("/skills/{catalog}/{plugin}/{skill}.skill")
async def get_single_skill(
    catalog: str, plugin: str, skill: str, request: Request, db: DB, settings: SettingsDep
) -> Response:
    principal = await authenticate(request, db, settings, challenge_scope="skills:read")
    require(principal, settings, Action.SKILLS_READ, catalog)
    current = [c for c in await service.current_plugins(db, [catalog]) if c.plugin.name == plugin]
    if not current:
        raise HTTPException(404, "not found")
    items = [i for i in await service.items_for(db, [current[0].version.id], "skill") if i.name == skill]
    if not items:
        raise HTTPException(404, "not found")
    data = bundles.build_single(storage_of(request), current[0], items[0])
    await usage.record(request.app.state.sessionmaker, catalog, plugin, "skill", skill, "download")
    return Response(
        data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{skill}.skill"', "Cache-Control": "private, no-cache"},
    )
