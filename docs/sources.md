# Sources

Every library, protocol and product feature used, with the version or fetch date. Docs win over memory; conflicts with the build prompt are noted.

## Runtime and tooling (pinned in `hub/uv.lock`, resolved 2026-10-07)

| Component | Version | Docs |
|---|---|---|
| Python | 3.14.8 (newest supported by all deps; `uuid.uuid7` in stdlib) | https://docs.python.org/3.14/ |
| uv | 0.12.23 | https://docs.astral.sh/uv/ , Docker pattern: https://github.com/astral-sh/uv-docker-example |
| FastAPI | 0.142.2 | https://fastapi.tiangolo.com/ |
| Pydantic / pydantic-settings | 2.13.5 / 2.15.0 | https://docs.pydantic.dev/ |
| SQLAlchemy | 2.1.3 (asyncio) | https://docs.sqlalchemy.org/en/21/ |
| asyncpg | 0.32.0 | https://magicstack.github.io/asyncpg/ |
| Alembic | 1.20.0 (async template) | https://alembic.sqlalchemy.org/ |
| Authlib | 1.8.0 | https://docs.authlib.org/ |
| MCP Python SDK | 2.3.0 (new major; docs to be read in Phase 5) | https://github.com/modelcontextprotocol/python-sdk |
| gunicorn + uvicorn-worker | 26.2.0 + 0.4.0 (`uvicorn.workers` is deprecated; control socket disabled for read-only rootfs) | https://gunicorn.org/ , https://github.com/Kludex/uvicorn-worker |
| uvicorn | 0.54.0 | https://www.uvicorn.org/ |
| structlog | 26.1.0 | https://www.structlog.org/ |
| testcontainers | 4.15.0 (`testcontainers.community.postgres`; macOS needs `TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE`) | https://testcontainers-python.readthedocs.io/ |
| PostgreSQL | 18.6 (image `postgres:18.6-alpine`, data mount `/var/lib/postgresql`) | https://hub.docker.com/_/postgres |
| Caddy | 2.11.7 | https://caddyserver.com/docs/ |
| Python base image | `python:3.14.8-slim-trixie` | https://hub.docker.com/_/python |

## GitHub Actions (pinned by commit SHA, 2026-10-07)

| Action | Tag | SHA |
|---|---|---|
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 |
| astral-sh/setup-uv | v10.2.0 | c18668ad3cf93ea998bef934396af7bb5c839dc7 |
| gitleaks/gitleaks-action | v3.0.0 (no license needed for personal accounts) | e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e |
| aquasecurity/trivy-action | v0.36.0 | ed142fd0673e97e23eac54620cfb913e5ce36c25 |
| docker/build-push-action | v7.4.0 | c3c9e263c25d99ce0380d002d59b67737d91b0dc |
| docker/setup-buildx-action | v4.4.1 | f87e5991a6d7451dcb8d9637bfbc97413f497069 |
| actions/upload-artifact | v7.0.1 | 043fb46d1a93c77aae656e7c1c64a875d1fc6a0a |

## Claude Code (fetched 2026-10-07, Claude Code 2.1.285)

See `docs/spikes/phase0-claude-code-marketplace.md` for findings.

- https://code.claude.com/docs/en/plugins/create-marketplace
- https://code.claude.com/docs/en/plugins/marketplace-reference
- https://code.claude.com/docs/en/plugins/host-marketplace
- https://code.claude.com/docs/en/plugins/loading
- https://code.claude.com/docs/en/settings-reference (`extraKnownMarketplaces`, `autoUpdate`, `headersHelper`)
- https://code.claude.com/docs/en/settings (settings in cloud sessions)
- https://code.claude.com/docs/en/claude-code-on-the-web
- https://code.claude.com/docs/en/cloud-environments
- https://code.claude.com/docs/en/network-config

## GitHub

- Rulesets / branch protection on private personal repos require GitHub Pro (API: "Upgrade to GitHub Pro or make this repository public"). Local `.githooks/pre-push` used instead.

## Deviations from the build prompt

| Prompt | Decision | Reason |
|---|---|---|
| GitHub org with 3 repos | One personal private monorepo `juxhinxhihani/ai-agents` | Owner decision 2026-10-07 |
| Access by org membership and `client-<slug>` teams | Hub-managed allowlist + per-user/group catalog grants; org/team sync optional behind config | No org; owner decision 2026-10-07 |
| Branch protection on main | Local pre-push hook + PR flow | Requires GitHub Pro on private personal repos |
| `uvicorn.workers.UvicornWorker` | `uvicorn_worker.UvicornWorker` | Deprecated in uvicorn 0.54 |
