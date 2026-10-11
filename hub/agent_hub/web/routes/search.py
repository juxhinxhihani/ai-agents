"""Search page: skills, agents and commands in the current plugin versions of the catalogs you can read."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, select

from agent_hub.catalogs import service
from agent_hub.db.models import PluginItem
from agent_hub.web.deps import DB, WebUser, render

router = APIRouter(tags=["web"], include_in_schema=False)

MAX_QUERY = 200
MAX_RESULTS = 50
KINDS = ("skill", "agent", "command")


@dataclass(frozen=True)
class Hit:
    catalog: str
    plugin: str
    version: str
    kind: str
    name: str
    description: str
    snippet: str


@router.get("/search")
async def search_page(
    request: Request,
    db: DB,
    user: WebUser,
    q: Annotated[str, Query(max_length=MAX_QUERY)] = "",
    kind: Annotated[str, Query(max_length=20)] = "",
) -> Response:
    q = q.strip()
    hits: list[Hit] = []
    if q:
        current = {c.version.id: c for c in await service.current_plugins(db, user.readable_catalogs())}
        if current:
            query = func.websearch_to_tsquery("english", q)
            stmt = (
                select(
                    PluginItem,
                    func.ts_headline(
                        "english",
                        func.coalesce(PluginItem.body, ""),
                        query,
                        "MaxFragments=1, MaxWords=24, MinWords=8, StartSel=[[, StopSel=]]",
                    ),
                )
                .where(PluginItem.plugin_version_id.in_(list(current)), PluginItem.tsv.op("@@")(query))
                .order_by(func.ts_rank(PluginItem.tsv, query).desc(), PluginItem.name)
                .limit(MAX_RESULTS)
            )
            if kind in KINDS:
                stmt = stmt.where(PluginItem.kind == kind)
            for item, snippet in (await db.execute(stmt)).all():
                cur = current[item.plugin_version_id]
                hits.append(
                    Hit(
                        cur.catalog.slug,
                        cur.plugin.name,
                        cur.version.version,
                        item.kind,
                        item.name,
                        item.description or "",
                        snippet,
                    )
                )
    return render(
        request,
        "search.html",
        {"q": q, "kind": kind if kind in KINDS else "", "kinds": KINDS, "hits": hits, "principal": user},
    )
