# Changelog

All notable changes to this repository. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [SemVer](https://semver.org/).

## [Unreleased]

### Added (frontend: Luka React client plugin)
- `clients/rbal/plugin` (`client-rbal` 0.1.0): `luka-react-ufront` skill from the teller-overview-ufront agent setup (global rules plus 13 folder rules as references, app-specific values generalized) and `/client-rbal:setup-luka-ufront` to write `AGENTS.md`, `CLAUDE.md` and `.claude/rules` into a micro-frontend repo.
- `scripts/new-client.sh` seeds the new client repo from `clients/<slug>/plugin` when it exists; plugin CI validates `clients/*/plugin`.
- core 1.1.0: `brainstorming` skill (user-invoked only), adapted from obra/superpowers (MIT) without the browser visual companion; the SessionStart hook skips user-invoked skills.

### Added (skill inbox)
- Private per-user Inbox of skill drafts (`skill_drafts` table, migration `0002`), never served until promoted.
- MCP tools `save_skill` and `list_drafts` (new scope `skills:draft`, requested by default for MCP connections): save a skill from any chat on any device.
- `GET/POST /api/drafts` and CLI commands `agent-hub save`, `agent-hub import` (bulk import of local skills, skipping ones the hub or inbox already has and folders synced from the hub) and `agent-hub export-plugin` (write a plugin's hub version into the git checkout).
- Web UI: Inbox and draft review pages (every file shown), download, discard, and "Add and publish" into an existing plugin or a new plugin; dashboard notice; nav entry.
- Clear error when SKILL.md frontmatter is not valid YAML.

### Added (phase 8)
- Plugins: core (7 skills, SessionStart standards hook, 3 commands, 2 review agents, CLAUDE.md/AGENTS.md templates, quality kit), stack-dotnet (5 skills, verified API scaffold), stack-react (6 skills, verified Vite scaffold), stack-sqlserver, stack-postgres (4 skills each, sqlfluff configs, reviewers), design (2 skills).
- Client plugin template with its own CI/release workflow and `scripts/new-client.sh`.
- Plugin CI (official validator, frontmatter/size/hook pipe checks, shellcheck, gitleaks) and tag-based release (`<plugin>/v<semver>`).
- `agent-hub init-repo --cloud-sync`: SessionStart hook that loads hub skills into claude.ai/code cloud sessions.

### Added (phases 2 to 7)
- GitHub sign-in (PKCE, signed state cookie), hub-managed allowlist, groups and catalog grants, server-side sessions (idle 12h, absolute 7d), CSRF + Origin checks, audit log.
- OAuth 2.1 authorization server: metadata (RFC 8414), protected resource metadata (RFC 9728), Client ID Metadata Documents, dynamic client registration (RFC 7591), consent, PKCE S256, `iss` in responses (RFC 9207), refresh rotation with reuse detection, device flow (RFC 8628), revocation, introspection, personal access tokens.
- Catalogs: content-addressed storage, publish with zip validation and secret scan, yank, pins, marketplace.json with archive + sha256 sources, plugin archives, skill bundles and `.skill` downloads, full-text index.
- MCP server at /mcp (Streamable HTTP, stateless): list/get tools, OpenAI-compatible search and fetch, skill resources, command prompts, per-token rate limit.
- Web UI (Jinja2 + HTMX): dashboard, catalogs, plugin pages with "upload .skill into a plugin", tokens, connected apps, users and access, audit log, connect guides; light/dark, desktop/mobile, axe-checked.
- `agent-hub` CLI (stdlib, Python 3.9+): login (device flow or PAT), token (Claude Code headersHelper), status, logout, setup-claude, setup-codex, init-repo, push-claude-skills; POSIX installer.

### Added
- Monorepo layout: `hub/` (Agent Hub service), `plugins/`, `client-template/`, `docs/`.
- Hub skeleton: FastAPI app factory, settings, structured JSON logging, request ids, security headers with CSP nonce, `/health` and `/ready`.
- Async SQLAlchemy engine, Alembic (async) with naming convention.
- Scheduler process skeleton (`python -m agent_hub.jobs`).
- Dockerfile (multi-stage, non-root, read-only rootfs), production compose (Caddy, migrate, hub, scheduler, PostgreSQL 18), dev compose.
- CI: ruff, mypy strict, pytest with Testcontainers, coverage gate 85%, bandit, pip-audit, gitleaks, Trivy fs + image, compose smoke test.
- DESIGN.md, Phase 0 spike report.
