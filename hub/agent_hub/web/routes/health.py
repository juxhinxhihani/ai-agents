"""Liveness and readiness probes."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from agent_hub.db.session import ping
from agent_hub.jobs.tasks import degraded_checks
from agent_hub.logging import get_logger

router = APIRouter(tags=["health"])
log = get_logger(__name__)


@router.get("/health", include_in_schema=False)
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", include_in_schema=False)
async def ready(request: Request) -> JSONResponse:
    checks: dict[str, str] = {}
    try:
        await ping(request.app.state.engine)
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001 - any DB failure means not ready
        log.warning("ready.database_failed", error=type(exc).__name__)
        checks["database"] = "fail"
    checks["storage"] = "ok" if request.app.state.storage.writable() else "fail"

    ok = all(v == "ok" for v in checks.values())
    if not ok:
        return JSONResponse({"status": "fail", "checks": checks}, status_code=503)
    try:
        degraded = await degraded_checks(request.app.state.sessionmaker)
    except Exception:  # noqa: BLE001 - never fail readiness on the advisory checks
        degraded = {}
    # Degraded (stale backup, disk, certificate) stays 200 so containers are not restarted; monitors alert on "degraded".
    body = {"status": "degraded" if degraded else "ok", "checks": checks}
    if degraded:
        body["degraded"] = degraded
    return JSONResponse(body, status_code=200)
