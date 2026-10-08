"""Quality page: the skill checker's findings for every skill you can read."""

from fastapi import APIRouter, Request
from fastapi.responses import Response

from agent_hub.catalogs import quality, service
from agent_hub.catalogs.routes import storage_of
from agent_hub.web.deps import DB, WebUser, render

router = APIRouter(tags=["web"], include_in_schema=False)


@router.get("/quality")
async def quality_page(request: Request, db: DB, user: WebUser) -> Response:
    current = await service.current_plugins(db, user.readable_catalogs())
    items = await service.items_for(db, [c.version.id for c in current], "skill")
    reports = quality.report(storage_of(request), current, items)
    clean = sum(1 for r in reports if not r.blockers and not r.warnings)
    return render(request, "quality.html", {"reports": reports, "clean": clean, "principal": user})
