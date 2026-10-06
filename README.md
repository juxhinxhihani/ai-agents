# ai-agents

Self-hosted **Agent Hub** at `https://agents.ai.codalhub.com`: one place that serves Claude Code plugins (skills, agents, commands, hooks, MCP config), coding standards and instructions to every machine, repo and AI client (Claude Code, claude.ai, Claude API, ChatGPT, OpenAI API, Codex, any MCP client). Access requires GitHub login and an allowlist entry managed in the hub.

> Status: Phase 1 (skeleton). See [CHANGELOG](CHANGELOG.md).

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

## Deploy

Production runs with Docker Compose on the VPS from `hub/deploy/` (Caddy with Let's Encrypt, hub, scheduler, PostgreSQL, backups). Full instructions land in `docs/runbook.md` in Phase 9.
