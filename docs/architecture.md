# Agent Hub architecture (arc42-lite)

## 1. Goals
One self-hosted service that serves the team's Claude Code plugins, skills, agents, commands and standards to every machine and every AI client, with GitHub login, per-client isolation and no manual copying.

Quality goals: security (least privilege, 404 isolation, no secrets in clients), reliability (stateless app, backups with tested restore), simplicity (one service, one database), interoperability (Claude Code marketplace, MCP 2026-07-28, OpenAI search/fetch, Agent Skills bundles).

## 2. Constraints
Python 3.14 / FastAPI, PostgreSQL 18, Docker Compose on one VPS behind the existing nginx, GitHub as identity provider, no Node build step, private personal GitHub repository (no branch protection without GitHub Pro).

## 3. Context (C4 level 1)
```mermaid
flowchart LR
  dev[Developer] -->|browser: login, tokens, uploads| hub
  cc[Claude Code CLI/IDE] -->|marketplace.json + archives, headersHelper| hub
  cai[claude.ai web/desktop/mobile, cloud sessions] -->|MCP + OAuth| hub
  gpt[ChatGPT connectors] -->|MCP + OAuth (CIMD/DCR)| hub
  api[Claude API / OpenAI API] -->|MCP + PAT| hub
  codex[Codex] -->|skill bundles + MCP| hub
  ci[GitHub Actions] -->|publish plugins (PAT)| hub
  hub[Agent Hub\nagents.ai.codalhub.com] -->|OAuth + REST| gh[GitHub]
  hub -->|encrypted backups| s3[(S3-compatible storage)]
```

## 4. Solution strategy
- Distribution through standard protocols only: Claude Code URL marketplaces with `archive` sources pinned by sha256; MCP Streamable HTTP for every chat client; zipped Agent Skills folders for Codex and the Claude Skills API.
- The hub is its own OAuth 2.1 authorization server (GitHub only proves identity), so MCP clients get audience-bound, revocable, opaque tokens.
- Authorization in one pure function `authorize(principal, action, catalog)`; hidden catalogs answer 404 everywhere.

## 5. Building blocks (C4 level 2)
```mermaid
flowchart TB
  subgraph VPS
    nginx[nginx (existing)\nTLS, HSTS] --> hub
    subgraph compose[Docker Compose]
      hub[hub\nFastAPI + gunicorn\nUI, OAuth AS, API, MCP]
      sched[scheduler\nuser sync, cleanup, checks]
      migrate[migrate\nalembic upgrade head]
      pg[(PostgreSQL 18)]
      backup[backup\npg_dump + tar, age, rclone]
      hub --> pg
      sched --> pg
      migrate --> pg
      backup --> pg
    end
    storage[(storage volume\ncontent-addressed zips)]
    hub --> storage
  end
```
Modules: `auth` (GitHub provider, sessions, OAuth server, bearer resolution, authorize), `catalogs` (storage, zip validation, publish, marketplace, bundles, skill upload, drafts inbox), `mcp` (low-level MCP server), `web` (Jinja2 + HTMX UI), `api` (JSON API), `jobs` (scheduler), `cli` (stdlib CLI served at /cli/agent-hub).

## 6. Runtime scenarios
- **Claude Code install**: `agent-hub setup-claude` writes `extraKnownMarketplaces` with `headersHelper: agent-hub-token`; at session start Claude Code fetches `/m/<catalog>/marketplace.json` and same-origin archives with the bearer from the helper; sha256 pins every archive; `autoUpdate` refreshes in the background.
- **claude.ai / ChatGPT**: 401 with `WWW-Authenticate resource_metadata` → protected resource metadata → AS metadata → CIMD or DCR → authorize (GitHub login + consent) → token with audience `/mcp` → MCP calls filtered by grants.
- **Publish**: CI tag `<plugin>/vX.Y.Z` → `scripts/publish_plugin.sh` → `/api/publish` validates (size, entries, zip slip, symlinks, manifest, SemVer, secrets), stores by sha256, indexes skills, audits.
- **UI skill upload**: publisher selects a plugin, uploads `.skill`; the hub merges it into the current version, bumps the version and publishes.
- **Save from anywhere (inbox)**: a chat calls MCP `save_skill` (scope `skills:draft`), or the CLI posts `.skill` files to `/api/drafts` (`agent-hub save` / `import`) → validated (name, description, paths, size, secrets) and stored as a private draft of that user (one per name; same content is a no-op) → the user reviews it under Inbox and promotes one or more drafts → the hub merges them into a plugin's served version (or builds a new plugin) and sends it through the normal publish path → `agent-hub export-plugin` writes that version back into git.

## 7. Deployment
See `docs/runbook.md`. nginx (existing) proxies `agents.ai.codalhub.com` to `127.0.0.1:${HUB_PORT}`; only nginx is public. Images from GHCR by tag; migrations run as a one-shot container before the app; deploy script rolls back on failed readiness.

## 8. Crosscutting concepts
Security headers and CSP nonces, CSRF synchronizer tokens + Origin checks, rate limits in PostgreSQL, structured JSON logs with request ids, audit log, UUIDv7 keys, append-only change records.

## 9. Decisions
`docs/adr/`.

## 10. Quality scenarios
Revoking a token or removing a user takes effect on the next request (tested). A user without a client grant gets 404 for that catalog on marketplace, archives, bundles, API, MCP and UI (tested). A restore from an encrypted backup is tested in CI.

## 11. Risks and technical debt
Single VPS (no HA); hub-only versions from UI skill uploads and inbox promotions can drift from git until someone runs `agent-hub export-plugin` and commits (an automatic pull request is a possible follow-up); no branch protection on the free plan; Docker Desktop on the dev Mac is outdated (OpenSSL SIGILL workaround needed locally).
