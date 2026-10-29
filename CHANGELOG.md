# Changelog

All notable changes to this repository. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [SemVer](https://semver.org/).

## [Unreleased]

### Added (Charlie Hills packs and Claude Code mods)
- `plugins/motion-graphics` 1.0.0: 15 motion-graphics skills and the `prompts/` folder vendored from charlie947/motion-graphics-skills (MIT, commit 229022e). Closes the follow-up in the video-plugins change record.
- `plugins/reel-editing` 1.0.0: 41 video-editing skills (21 editing steps plus 20 one-command effects and their engine) vendored from charlie947/reel-editing-skills (MIT, commit d33f449); the effect skills call the engine at `${CLAUDE_PLUGIN_ROOT}/skills/video-effects`.
- `plugins/social-media` 1.1.0: 17 LinkedIn, Reels, YouTube, newsletter and analytics skills vendored from charlie947/social-media-skills (MIT, commit 10ca79c); 16 folded descriptions flattened to one line.
- 13 Claude Code mods vendored unmodified from charlie947/mod-maker (commit 05bb5ec, no upstream licence file), one plugin each with upstream name and version: `mod-maker`, `safe-delete`, `secrets-guard`, `open-loops`, `mission-control`, `brand-theme`, `office`, `outbox`, `plain-reply`, `pre-build-check`, `done-ping`, `sessions-band`, `show-it`. Each README lists the commands, settings and the hooks and calls reported by `claude plugin validate`.
- Both marketplaces list the 16 new plugins. `.gitleaks.toml` allow-lists the fake keys in the secrets-guard tests. `.gitignore` covers `node_modules/` and the `.claude-plugin/types/` folders Claude Code generates for mods.

### Changed (CI)
- `plugins-ci`: gitleaks no longer uploads its SARIF artifact (`GITLEAKS_ENABLE_UPLOAD_ARTIFACT=false`). The account's artifact storage quota was exhausted and the upload failed an otherwise clean run. Leaks still fail the job and show in the job summary.

### Added (GitHub marketplace)
- Root `.claude-plugin/marketplace.json` (`ai-agents`) so `/plugin marketplace add juxhinxhihani/ai-agents` works without the hub; the dev marketplace now also lists video-effects, hyperframes, frontend and ai-engineering.

### Added (video plugins)
- `plugins/video-effects` 1.0.0: nine talking-head effect skills (logo-orbit, claude-beside-me, typewriter-cut, reel-fan, shutter-strike, growth-chart, before-after, pixel-title, all-at-once) with shared pipeline notes.
- `plugins/hyperframes` 0.8.216: vendored skills from heygen-com/hyperframes (`npx skills add heygen-com/hyperframes`), Apache-2.0, pinned to upstream commit 17ffe47.
- `plugins/video-effects` 1.1.0: `motion-design-system` skill (MOTION.md build / apply / audit / notes); effects read MOTION.md first.
- `plugins/design` 1.1.0: `apple-design` skill vendored from emilkowalski/skills (MIT, commit a81dbca).

### Fixed (stale styles after deploys)
- CSS, JS and icon URLs carry a content hash (`?v=`), so a deploy is never shown with a cached old stylesheet; the sidebar account area stays visible while scrolling (also a `100vh` fallback for browsers without `dvh`).

### Changed (sidebar)
- Navigation grouped into Browse, Insights, Your work and Admin; the desktop link list scrolls while the account area stays pinned; theme is a three-button switch; the mobile menu scrolls, has larger tap targets, includes theme and Sign out, and closes on Escape or an outside tap.

### Added (webhooks)
- Outgoing webhooks (`/webhooks`, admin, migration `0004`): signed JSON messages (HMAC-SHA256, Slack-compatible `text`) when a plugin is published, a skill is added, drafts are added or a version is yanked. Public https targets only, no redirects, secret shown once.

### Added (pages, quality and security gate)
- Pages: Search (`/search`), What's new (`/whats-new`), Usage (`/usage`, migration `0003`), Quality (`/quality`), plugin version comparison (`/catalogs/{catalog}/{plugin}/diff`) and an admin Status page (`/status`).
- Skill checker (`skill_lint`): blocks leaked secrets, warns on weak descriptions, size, personal paths and injection phrases; shown in the Inbox, returned by the draft API.
- Plugin `ai-engineering` 1.0.0: `writing-skills`, `agent-design`, `mcp-server-design`, `prompt-evals`, `llm-app-safety`, two review agents and two commands.
- `scripts/security-scan.sh` (gitleaks, semgrep, bandit, pip-audit, trivy files and image, hadolint, shellcheck, osv-scanner, optional ZAP) used by `hub/deploy/deploy-local.sh` (the CI job `scans` is prepared in `docs/ci/hub-ci-scans.patch`, not yet applied), which now blocks on failures and appends a row to `docs/deployments.md`.
- `hub/deploy/deploy-local.sh` and `docker-compose.local.yml` for building and deploying from the host; nightly encrypted backups enabled on the server.

### Added (frontend plugin and brainstorming)
- `plugins/frontend` 1.0.0 (standards catalog): `react-microfrontend` skill for React micro-frontends mounted by a portal shell through single-spa (global rules plus 13 folder rules as references; app and package names are placeholders; no styling library prescribed) and `/frontend:setup-microfrontend` to write `AGENTS.md`, `CLAUDE.md` and `.claude/rules` into a micro-frontend repo.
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
