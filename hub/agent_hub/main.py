"""Application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from agent_hub import __version__
from agent_hub.config import Settings, get_settings
from agent_hub.db.session import create_engine, create_sessionmaker
from agent_hub.logging import configure_logging, get_logger
from agent_hub.security.headers import SecurityHeadersMiddleware
from agent_hub.security.request_context import RequestContextMiddleware
from agent_hub.web.routes import health

log = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.check_production_ready()
    configure_logging(settings.log_level, json=settings.env != "dev")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        app.state.engine = engine
        app.state.sessionmaker = create_sessionmaker(engine)
        log.info("startup", version=__version__, env=settings.env)
        try:
            yield
        finally:
            await engine.dispose()
            log.info("shutdown")

    app = FastAPI(
        title="Agent Hub",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,  # served admin-only under /api/docs in a later phase
    )
    app.state.settings = settings

    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.is_prod)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(health.router)
    return app
