"""Usage page: which skills, agents, commands and plugins are fetched, and which skills nobody uses."""

from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from agent_hub.catalogs import service, usage
from agent_hub.web.deps import DB, WebUser, render

router = APIRouter(tags=["web"], include_in_schema=False)


@router.get("/usage")
async def usage_page(request: Request, db: DB, user: WebUser, days: Annotated[int, Query()] = 30) -> Response:
    days = days if days in usage.RANGES else 30
    catalogs = user.readable_catalogs()
    rows = await usage.top(db, catalogs, days)
    series = await usage.per_day(db, catalogs, days)
    current = await service.current_plugins(db, catalogs)
    by_id = {c.version.id: c for c in current}
    used = {(r.catalog, r.plugin, r.name) for r in rows if r.kind == "skill"}
    unused = [
        (by_id[i.plugin_version_id], i.name)
        for i in await service.items_for(db, list(by_id), "skill")
        if (by_id[i.plugin_version_id].catalog.slug, by_id[i.plugin_version_id].plugin.name, i.name) not in used
    ]
    peak = max((n for _, n in series), default=0)
    return render(
        request,
        "usage.html",
        {
            "days": days,
            "ranges": usage.RANGES,
            "rows": rows,
            "series": series,
            "peak": peak,
            "total": sum(n for _, n in series),
            "unused": unused,
            "principal": user,
        },
    )
