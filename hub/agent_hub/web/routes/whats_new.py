"""What's-new page: recent plugin releases in the catalogs you can read."""

from fastapi import APIRouter, Request
from fastapi.responses import Response

from agent_hub.catalogs import whats_new
from agent_hub.web.deps import DB, WebUser, render

router = APIRouter(tags=["web"], include_in_schema=False)


@router.get("/whats-new")
async def whats_new_page(request: Request, db: DB, user: WebUser) -> Response:
    releases = await whats_new.recent(db, user.readable_catalogs())
    return render(request, "whats_new.html", {"releases": releases, "principal": user})
