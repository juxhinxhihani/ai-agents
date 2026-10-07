# ai-agents

Self-hosted **Agent Hub** at `https://agents.ai.codalhub.com`: one place that serves Claude Code plugins (skills, agents, commands, hooks, MCP config), coding standards and instructions to every machine, repo and AI client (Claude Code, claude.ai, Claude API, ChatGPT, OpenAI API, Codex, any MCP client). Access requires GitHub login and an allowlist entry managed in the hub.

> Status: phases 0 to 8 built and tested; phase 9 deploy scripts ready (runs once the VPS details are in); phase 10 (connect your Mac, migrate local setup) follows the deploy. See [CHANGELOG](CHANGELOG.md).

## Repository layout

| Path | What |
|---|---|
| `hub/` | Python service (FastAPI, PostgreSQL, Alembic), CLI, installer, deploy files |
| `plugins/` | Plugin sources: `core`, `stack-*`, `design` (Phase 8) |
| `client-template/` | Template for per-client plugin repos (Phase 8) |
| `docs/` | Architecture, ADRs, runbook, sources, connect guides, spikes |
| `DESIGN.md` | UI design system |

## Develop the hub

Requirements: [uv](https://docs.astral.sh/uv/) 0.12+, Docker.

```sh
git config core.hooksPath .githooks          # blocks direct pushes to main
cd hub
uv sync                                      # Python 3.14 + pinned deps from uv.lock
docker compose -f compose.dev.yml up -d      # local PostgreSQL 18 on 127.0.0.1:5432
cp .env.dev.example .env
uv run alembic upgrade head
uv run uvicorn agent_hub.asgi:app --reload   # http://localhost:8000/ready
```

Quality gate (same as CI):

```sh
uv run ruff format --check . && uv run ruff check . && uv run mypy
uv run pytest --cov                          # unit + integration (Testcontainers)
uv run bandit -q -c pyproject.toml -r agent_hub gunicorn.conf.py
```

## Workflow

- Branches: `type/short-description` (feat, fix, docs, chore, refactor, test, hotfix), max 5 words.
- Commits: imperative subject, 10 to 15 words, no trailers.
- Every change goes through a PR; merge only when `hub-ci` is green.

## Use it

| Client | Guide |
|---|---|
| Claude Code | [docs/connect/claude-code.md](docs/connect/claude-code.md) |
| claude.ai (web, desktop, mobile, cloud sessions) | [docs/connect/claude-ai.md](docs/connect/claude-ai.md) |
| Claude API | [docs/connect/claude-api.md](docs/connect/claude-api.md) |
| ChatGPT | [docs/connect/chatgpt.md](docs/connect/chatgpt.md) |
| OpenAI API | [docs/connect/openai-api.md](docs/connect/openai-api.md) |
| Codex | [docs/connect/codex.md](docs/connect/codex.md) |
| Other MCP clients | [docs/connect/other-mcp.md](docs/connect/other-mcp.md) |

## Release a plugin
Bump `plugins/<name>/.claude-plugin/plugin.json` and its CHANGELOG, merge, then `git tag <name>/vX.Y.Z && git push origin <name>/vX.Y.Z`. CI validates and publishes to the `standards` catalog. Publishers can also upload a plugin zip or add a `.skill` to a plugin from the web UI.

## Onboard a client
`scripts/new-client.sh <slug> "<Name>"` creates the `client-<slug>` catalog, a private `agent-plugins-<slug>` repo from `client-template/` and publishes v0.1.0. Grant the catalog to the client's group under Users and access.

## Deploy
Docker Compose on the VPS behind the existing nginx (`hub/deploy/`): hub, scheduler, migrate, PostgreSQL 18, encrypted backups. Step by step: [docs/runbook.md](docs/runbook.md). Architecture: [docs/architecture.md](docs/architecture.md), decisions: [docs/adr/](docs/adr/), threat model: [docs/threat-model.md](docs/threat-model.md).
