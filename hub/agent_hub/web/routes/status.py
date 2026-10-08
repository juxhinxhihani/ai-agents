"""Admin status page: readiness checks and the last result of every scheduled job."""

from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy import select

from agent_hub.db.models import JobStatus
from agent_hub.jobs.tasks import degraded_checks
from agent_hub.web.deps import DB, WebAdmin, render

router = APIRouter(tags=["web"], include_in_schema=False)


@router.get("/status")
async def status_page(request: Request, db: DB, user: WebAdmin) -> Response:
    jobs = (await db.scalars(select(JobStatus).order_by(JobStatus.name))).all()
    try:
        degraded = await degraded_checks(request.app.state.sessionmaker)
    except Exception:  # noqa: BLE001 - the page must render even when an advisory check breaks
        degraded = {"status": "advisory checks failed to run"}
    return render(
        request,
        "status.html",
        {
            "jobs": jobs,
            "degraded": degraded,
            "storage_ok": request.app.state.storage.writable(),
            "principal": user,
        },
    )
