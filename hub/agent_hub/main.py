"""Application factory."""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Any

import httpx2
from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.routing import Route

from agent_hub import __version__
from agent_hub.api.routes.catalogs import router as api_router
from agent_hub.api.routes.drafts import router as drafts_api_router
from agent_hub.auth.clients import ensure_builtin_clients
from agent_hub.auth.github import GitHubProvider, IdentityProvider
from agent_hub.auth.oauth_server import router as oauth_router
from agent_hub.auth.resource import BearerChallenge
from agent_hub.auth.sessions import SessionManager
from agent_hub.catalogs.routes import router as distribution_router
from agent_hub.catalogs.storage import LocalStorage
from agent_hub.config import Settings, get_settings
from agent_hub.db.models import Catalog
from agent_hub.db.session import create_engine, create_sessionmaker
from agent_hub.logging import configure_logging, get_logger
from agent_hub.mcp.server import McpEndpoint
from agent_hub.security.cors import CorsMiddleware
from agent_hub.security.crypto import Signer, TokenCipher
from agent_hub.security.headers import SecurityHeadersMiddleware
from agent_hub.security.request_context import RequestContextMiddleware
from agent_hub.web.deps import LoginRequired, login_redirect_url, render
from agent_hub.web.routes import auth as auth_routes
from agent_hub.web.routes import (
    diff,
    health,
    inbox,
    install,
    pages,
    quality,
    search,
    status,
    usage,
    webhooks,
    whats_new,
)

log = get_logger(__name__)
STATIC_DIR = Path(__file__).parent / "web" / "static"


class CachedStatic(StaticFiles):
    async def get_response(self, path: str, scope: Any) -> Response:
        response = await super().get_response(path, scope)
        response.headers.setdefault("Cache-Control", "public, max-age=3600")
        return response


async def ensure_defaults(app: FastAPI) -> None:
    async with app.state.sessionmaker() as db:
        await ensure_builtin_clients(db)
        if await db.scalar(select(Catalog.id).where(Catalog.slug == "standards")) is None:
            db.add(Catalog(slug="standards", kind="standards", display_name="Standards"))
            await db.commit()


def create_app(
    settings: Settings | None = None,
    *,
    identity_provider: IdentityProvider | None = None,
    http_transport: httpx2.AsyncBaseTransport | None = None,
    extra_lifespan: Any = None,
) -> FastAPI:
    settings = settings or get_settings()
    settings.check_production_ready()
    configure_logging(settings.log_level, json=settings.env != "dev")
    secret = settings.secret_key.get_secret_value()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        app.state.engine = engine
        app.state.sessionmaker = create_sessionmaker(engine)
        async with AsyncExitStack() as stack:
            for hook in app.state.lifespan_hooks:
                await stack.enter_async_context(hook(app))
            try:
                await ensure_defaults(app)
            except Exception:  # DB may be down; /ready reports it
                log.exception("startup.defaults_failed")
            log.info("startup", version=__version__, env=settings.env)
            try:
                yield
            finally:
                await engine.dispose()
                log.info("shutdown")

    app = FastAPI(
        title="Agent Hub", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )
    app.state.settings = settings
    app.state.lifespan_hooks = [extra_lifespan] if extra_lifespan else []
    app.state.sessions = SessionManager(settings)
    app.state.identity_provider = identity_provider or GitHubProvider(settings)
    app.state.http_transport = http_transport
    app.state.token_cipher = TokenCipher(settings.fernet_key.get_secret_value())
    app.state.login_signer = Signer(secret, "github-login")
    app.state.authz_signer = Signer(secret, "oauth-authorize")
    app.state.storage = LocalStorage(settings.storage_dir)

    app.add_middleware(CorsMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.is_prod)
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(LoginRequired)
    async def _login_required(request: Request, exc: LoginRequired) -> Response:
        if request.headers.get("hx-request"):
            return Response(status_code=204, headers={"HX-Redirect": login_redirect_url(exc.next_path)})
        return RedirectResponse(login_redirect_url(exc.next_path), status_code=303)

    @app.exception_handler(BearerChallenge)
    async def _challenge(request: Request, exc: BearerChallenge) -> Response:
        return await http_exception_handler(request, exc)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException) -> Response:
        if request.url.path.startswith(("/api/", "/m/", "/p/", "/skills/", "/mcp", "/oauth/")):
            return await http_exception_handler(request, exc)
        titles = {404: "Not found", 403: "Not allowed", 405: "Not allowed", 429: "Too many requests"}
        messages = {404: "There is nothing at this address.", 403: str(exc.detail or "You cannot do that.")}
        return render(
            request,
            "error.html",
            {
                "title": titles.get(exc.status_code, "Something went wrong"),
                "message": messages.get(exc.status_code, "Try again."),
            },
            exc.status_code,
        )

    app.mount("/static", CachedStatic(directory=STATIC_DIR), name="static")
    app.include_router(health.router)
    app.include_router(auth_routes.router)
    app.include_router(oauth_router)
    mcp_endpoint = McpEndpoint(app)
    app.state.lifespan_hooks.append(mcp_endpoint.lifespan)
    app.router.routes.append(
        Route("/mcp", endpoint=mcp_endpoint, methods=["GET", "POST", "DELETE"], include_in_schema=False)
    )
    app.include_router(distribution_router)
    app.include_router(api_router)
    app.include_router(drafts_api_router)
    app.include_router(install.router)
    app.include_router(pages.router)
    app.include_router(inbox.router)
    app.include_router(search.router)
    app.include_router(status.router)
    app.include_router(usage.router)
    app.include_router(diff.router)
    app.include_router(whats_new.router)
    app.include_router(quality.router)
    app.include_router(webhooks.router)
    return app
