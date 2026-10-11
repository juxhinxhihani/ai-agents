"""Plugin version comparison page."""

from typing import Annotated

import semver
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import select

from agent_hub.catalogs import service, version_diff
from agent_hub.catalogs.routes import storage_of
from agent_hub.db.models import PluginVersion
from agent_hub.web.deps import DB, WebUser, render
from agent_hub.web.routes.pages import _plugin_or_404

router = APIRouter(tags=["web"], include_in_schema=False)


@router.get("/catalogs/{slug}/{name}/diff")
async def diff_page(
    slug: str,
    name: str,
    request: Request,
    db: DB,
    user: WebUser,
    old: Annotated[str, Query(max_length=40)] = "",
    new: Annotated[str, Query(max_length=40)] = "",
) -> Response:
    cat, plugin = await _plugin_or_404(db, user, slug, name)
    rows = (await db.scalars(select(PluginVersion).where(PluginVersion.plugin_id == plugin.id))).all()
    versions = sorted(rows, key=lambda v: semver.Version.parse(v.version), reverse=True)
    by_name = {v.version: v for v in versions}
    new_v = by_name.get(new) or (versions[0] if versions else None)
    if new_v is None:
        raise HTTPException(404)
    older = [v for v in versions if semver.Version.parse(v.version) < semver.Version.parse(new_v.version)]
    old_v = by_name.get(old) or (older[0] if older else None)
    result = None
    if old_v is not None and old_v.id != new_v.id:
        storage = storage_of(request)
        with service.open_archive(storage, old_v) as a, service.open_archive(storage, new_v) as b:
            result = version_diff.compare(a, old_v.root_prefix, b, new_v.root_prefix)
    return render(
        request,
        "diff.html",
        {
            "catalog": cat,
            "plugin": plugin,
            "versions": versions,
            "old_v": old_v,
            "new_v": new_v,
            "result": result,
            "changelog": new_v.changelog_md,
            "principal": user,
        },
    )
