# ai-agents

Self-hosted **Agent Hub** at `https://agents.ai.codalhub.com`: one place that serves Claude Code plugins (skills, agents, commands, hooks, MCP config), coding standards and instructions to every machine, repo and AI client (Claude Code, claude.ai, Claude API, ChatGPT, OpenAI API, Codex, any MCP client). Access requires GitHub login and an allowlist entry managed in the hub.

> Status: built and tested (phases 0 to 9 merged, CI green). Not deployed yet: production needs the data in [Data needed to run](#data-needed-to-run). See [CHANGELOG](CHANGELOG.md).

## Contents
- [What you need to run it](#what-you-need-to-run-it)
- [Data needed to run](#data-needed-to-run)
- [Run locally](#run-locally)
- [Run in production](#run-in-production)
- [Repository layout](#repository-layout)
- [Use it from each client](#use-it-from-each-client)
- [Save skills from anywhere (inbox)](#save-skills-from-anywhere-inbox)
- [Release a plugin, onboard a client](#release-a-plugin)
- [Workflow](#workflow)

## What you need to run it

### Local development (your machine)
| Tool | Version | Why | Install |
|---|---|---|---|
| Docker Desktop (or Docker Engine) | current release; engine 25+ | PostgreSQL for dev and tests (Testcontainers), image builds | docker.com. Outdated Docker Desktop on new Apple chips crashes OpenSSL in containers; update it (workaround: `OPENSSL_armcap=0`) |
| uv | 0.12+ | Python 3.14 toolchain and pinned dependencies | `brew install uv` |
| Python | 3.14 (installed by uv) | the hub | `uv python install 3.14` |
| git, GitHub CLI `gh` | any recent | repo, PRs, client repos | `brew install git gh` |
| Chrome or Firefox | recent | the UI uses `__Host-` Secure cookies; both allow them on `http://localhost` | |
| Node.js | 22+ | only for `claude plugin validate` and the React scaffold | `brew install node` |
| Optional scanners | latest | same checks as CI | `brew install gitleaks trivy osv-scanner semgrep shellcheck` |
| Playwright Chromium | via uv | browser end-to-end tests | `cd hub && uv run playwright install chromium` |

### Production
| Item | Requirement |
|---|---|
| VPS | Ubuntu 24.04 LTS, 2 vCPU, 4 GB RAM, 40 GB disk minimum, SSH user with sudo and your key |
| Reverse proxy | the existing nginx on ports 80/443 (the hub only listens on `127.0.0.1:<HUB_PORT>`) |
| TLS | certbot (Let's Encrypt) on the host |
| Docker Engine + compose plugin | installed by `hub/deploy/bootstrap-vps.sh` if missing |
| Domain | DNS `A` record `agents.ai.codalhub.com` to the VPS IPv4 |
| GitHub | an OAuth app for login, GHCR access to pull images, Actions secrets for deploy and plugin publishing |
| Backups (optional) | an S3-compatible bucket (Backblaze B2, Cloudflare R2, Hetzner) reachable with rclone |

## Data needed to run

Never commit real values. Secrets live only in `.env` files (mode 600), GitHub Actions secrets or the macOS Keychain.

### 1. Hub settings (`hub/.env` locally, `/opt/agent-hub/.env` on the VPS)
| Variable | Required | Example / default | Where it comes from | Secret |
|---|---|---|---|---|
| `ENV` | yes | `dev` locally, `prod` on the VPS (compose sets it) | | no |
| `BASE_URL` | yes | `http://localhost:8000` / `https://agents.ai.codalhub.com` | your URL, no trailing slash | no |
| `DATABASE_URL` | yes | `postgresql+asyncpg://agent_hub:agent_hub@localhost:5432/agent_hub` | compose builds it on the VPS from `POSTGRES_PASSWORD` | yes |
| `POSTGRES_PASSWORD` | prod | 40 random chars | `init-env.sh` generates it | yes |
| `SECRET_KEY` | prod (32+ chars) | random | `openssl rand -base64 48`; signs CSRF and login cookies | yes |
| `FERNET_KEY` | yes (also locally: sign-in stores the GitHub token encrypted) | 44-char key | `uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` | yes |
| `GITHUB_CLIENT_ID` | yes | `Ov23li...` | GitHub OAuth app (see below) | no |
| `GITHUB_CLIENT_SECRET` | yes | | GitHub OAuth app; type it in yourself (`sudoedit`) | yes |
| `ADMIN_GITHUB_USERS` | yes | `juxhinxhihani` | comma-separated GitHub logins that are always admins | no |
| `GITHUB_ORG` | no | empty | set only to require org membership and map teams to grants | no |
| `HUB_DOMAIN` | prod | `agents.ai.codalhub.com` | | no |
| `HUB_PORT` | prod | `8100` | a free local port on the VPS (`vps-inventory.sh` lists busy ones) | no |
| `HUB_TAG` | prod | `v1.0.0` | set by `deploy.sh` | no |
| `BACKUP_AGE_PUBLIC_KEY` | prod | `age1...` | `init-env.sh` generates the key pair; keep the private key offline | no (public) |
| `BACKUP_TARGET` | no | `b2:my-bucket/agent-hub` | rclone remote:path, configured in `/opt/agent-hub/rclone.conf`; empty = local copies only | no |
| `ACME_EMAIL` | prod | your email | Let's Encrypt expiry notices | no |
| `LOG_LEVEL` | no | `INFO` | | no |
| `STORAGE_DIR` | no | `./data/storage` (compose: `/data/storage`) | plugin archives | no |
| `OAUTH_REDIRECT_HOSTS` | no | `claude.ai,claude.com,chatgpt.com` | hosts allowed as OAuth redirect targets (loopback is always allowed) | no |
| `OAUTH_CIMD_HOSTS` | no | `claude.ai,claude.com,chatgpt.com` | hosts whose Client ID Metadata Documents may be fetched | no |
| `BACKUP_TIME`, `TZ` | no | `02:30`, `UTC` | nightly backup time | no |
| `SESSION_IDLE_HOURS`, `SESSION_ABSOLUTE_DAYS` | no | `12`, `7` | web session lifetime | no |

### 2. GitHub OAuth apps (one for production, one for local)
GitHub, Settings, Developer settings, OAuth Apps, New OAuth App:
| Field | Production | Local |
|---|---|---|
| Homepage URL | `https://agents.ai.codalhub.com` | `http://localhost:8000` |
| Authorization callback URL | `https://agents.ai.codalhub.com/auth/github/callback` | `http://localhost:8000/auth/github/callback` |
Copy the client ID and generate a client secret into the matching `.env`.

### 3. GitHub repository settings (`juxhinxhihani/ai-agents`)
| Name | Type | Value |
|---|---|---|
| `DEPLOY_HOST` | variable | VPS host or IP |
| `DEPLOY_USER` | variable | `deploy` |
| `AGENT_HUB_URL` | variable | `https://agents.ai.codalhub.com` |
| `DEPLOY_SSH_KEY` | secret | private key whose public key is in `/home/deploy/.ssh/authorized_keys` |
| `DEPLOY_KNOWN_HOSTS` | secret | output of `ssh-keyscan <host>` (pinned host key) |
| `AGENT_HUB_PUBLISH_TOKEN` | secret | hub personal access token with `catalog:publish` (create after the first deploy, UI > Tokens) |
| environments `production`, `plugins` | environment | created automatically on first use; add yourself as required reviewer if your plan allows |

On the VPS once: `docker login ghcr.io -u juxhinxhihani` with a classic token that has `read:packages` (images are private).

### 4. Client repositories (`agent-plugins-<slug>`, created by `scripts/new-client.sh`)
Variables `AGENT_HUB_URL`, `AGENT_HUB_CATALOG` (set by the script); secret `AGENT_HUB_PUBLISH_TOKEN` (PAT with `catalog:publish`, limited to that catalog).

### 5. On each developer machine or server using the hub
| Name | When | Notes |
|---|---|---|
| hub URL | always | baked into the installer; override with `AGENT_HUB_URL` or `--url` |
| GitHub login (device code) | `agent-hub login` | tokens are stored in the macOS Keychain or `~/.config/agent-hub/credentials.json` (600) |
| `AGENT_HUB_TOKEN` | CI, servers, Claude API, OpenAI API | personal access token from UI > Tokens (`catalog:read`, `skills:read`, `mcp`, `skills:draft` as needed) |
| `ANTHROPIC_API_KEY` | only for `agent-hub push-claude-skills` | your own key; the hub never stores it |
| `OPENAI_API_KEY` | only for OpenAI API examples | your own key |

## Run locally
```sh
git config core.hooksPath .githooks              # blocks direct pushes to main
cd hub
uv sync                                          # Python 3.14 + pinned dependencies
docker compose -f compose.dev.yml up -d          # PostgreSQL 18 on 127.0.0.1:5432
cp .env.dev.example .env                         # then fill GITHUB_CLIENT_ID/SECRET (local OAuth app) and FERNET_KEY
uv run alembic upgrade head
uv run uvicorn agent_hub.asgi:app --reload       # http://localhost:8000
```
Sign in at `http://localhost:8000/login` with a login listed in `ADMIN_GITHUB_USERS`.

Tests and checks (same as CI; Docker must be running):
```sh
uv run ruff format --check . && uv run ruff check . && uv run mypy
uv run playwright install chromium               # once, for browser tests
uv run pytest --cov                              # unit, integration, MCP, CLI, e2e
uv run bandit -q -c pyproject.toml -r agent_hub cli gunicorn.conf.py
python3 ../scripts/check_plugins.py              # plugin manifests, skills, hooks
```

## Run in production
Full, ordered steps with commands: [docs/runbook.md](docs/runbook.md). Short version:
1. `ssh <user>@<host> 'bash -s' < hub/deploy/vps-inventory.sh > vps-inventory.txt` (read only: ports, nginx sites, Docker).
2. Review and run `hub/deploy/bootstrap-vps.sh` with sudo (Docker, `deploy` user, directories; never resets the firewall or nginx).
3. DNS `A` record `agents.ai` in `codalhub.com` to the VPS IP.
4. On the VPS: `hub/deploy/init-env.sh` (generates secrets, prints the backup key once), then `sudoedit /opt/agent-hub/.env` for the GitHub values and `ACME_EMAIL`.
5. nginx site from `hub/deploy/nginx/agent-hub.conf` + `certbot certonly --webroot`.
6. Repository variables and secrets (section 3 above), `docker login ghcr.io` on the VPS.
7. `git tag v1.0.0 && git push origin v1.0.0` (build, push, deploy with rollback), then tag each plugin `core/v1.0.0`, `stack-dotnet/v1.0.0`, ...
8. Check `https://agents.ai.codalhub.com/ready` returns `"status":"ok"`.

## Security scans and release records
`scripts/security-scan.sh [--image <tag>]` runs gitleaks, semgrep, bandit, pip-audit, trivy (files and image), hadolint, shellcheck and osv-scanner with Docker only; CI can run the same script: the job is prepared as `docs/ci/hub-ci-scans.patch` and needs a token with the `workflow` scope to be applied (`git apply docs/ci/hub-ci-scans.patch`). `hub/deploy/deploy-local.sh` runs it before every server deployment, blocks on findings and appends a row to [docs/deployments.md](docs/deployments.md). Every change also gets a record in `docs/changes/` that `scripts/docs-append.py` appends to the two Word documents.

## Repository layout
| Path | What |
|---|---|
| `hub/` | Python service (FastAPI, PostgreSQL, Alembic), CLI (`hub/cli`), installer, deploy files (`hub/deploy`) |
| `plugins/` | Plugin sources: `core`, `stack-dotnet`, `stack-react`, `stack-sqlserver`, `stack-postgres`, `design`, `code-scan`, `ai-engineering`, `video-effects` (talking-head video effects, renders with `hyperframes`), `hyperframes` (vendored HeyGen HyperFrames video skills, Apache-2.0), `frontend` (React micro-frontends; use it instead of `stack-react` in single-spa apps), `motion-graphics`, `reel-editing` and `social-media` (Charlie Hills' skill packs, MIT), and 13 Claude Code mods from charlie947/mod-maker, one plugin each (`mod-maker`, `safe-delete`, `secrets-guard`, `open-loops`, `mission-control`, `brand-theme`, `office`, `outbox`, `plain-reply`, `pre-build-check`, `done-ping`, `sessions-band`, `show-it`; terminal only, Claude Code 2.1.287+) |
| `client-template/` | Template for per-client plugin repos |
| `scripts/` | publish, plugin checks, new client, local setup migration, Word docs appender |
| `docs/` | Architecture, ADRs, runbook, threat model, sources, connect guides, change records, screenshots |
| `DESIGN.md` | UI design system |

## Install straight from GitHub (no hub)
The repository root has a Claude Code marketplace, `ai-agents`, for machines that can read the private repo but are not signed in to the hub:

```
/plugin marketplace add juxhinxhihani/ai-agents
/plugin install video-effects@ai-agents
```

It lists every folder in `plugins/`; add a new plugin to both `.claude-plugin/marketplace.json` and `plugins/.claude-plugin/marketplace.json`. The hub stays the main route for claude.ai, ChatGPT, API clients and versioned catalogs.

## Use it from each client
| Client | Guide |
|---|---|
| Claude Code | [docs/connect/claude-code.md](docs/connect/claude-code.md) |
| claude.ai (web, desktop, mobile, cloud sessions) | [docs/connect/claude-ai.md](docs/connect/claude-ai.md) |
| Claude API | [docs/connect/claude-api.md](docs/connect/claude-api.md) |
| ChatGPT | [docs/connect/chatgpt.md](docs/connect/chatgpt.md) |
| OpenAI API | [docs/connect/openai-api.md](docs/connect/openai-api.md) |
| Codex | [docs/connect/codex.md](docs/connect/codex.md) |
| Other MCP clients | [docs/connect/other-mcp.md](docs/connect/other-mcp.md) |

## Save skills from anywhere (inbox)
Every user has a private **Inbox** of skill drafts. Nothing in it is served to anyone until a publisher adds it to a plugin.
| From | How |
|---|---|
| A chat (claude.ai web, desktop, mobile; ChatGPT; any MCP client) | "Save this as a skill in Agent Hub": the `save_skill` MCP tool stores a draft and replies with the review link (scope `skills:draft`, requested on connect) |
| Your machine | `agent-hub import` uploads every local skill the hub does not have yet (`~/.claude/skills`, `~/.codex/skills`, `~/.agents/skills`, or paths you pass; `--dry-run` first); `agent-hub save ./my-skill` uploads one |
| The web UI | Inbox, Upload a draft (`.skill` file) |

Review each draft (every file is shown), then **Add and publish** into an existing plugin (minor or patch bump) or a new plugin (catalog admins). Bring the result into git with `agent-hub export-plugin standards/<plugin>` from the repository root, review `git diff`, and commit, so the next tag release keeps it.

## Release a plugin
Bump `plugins/<name>/.claude-plugin/plugin.json` and its CHANGELOG, merge, then `git tag <name>/vX.Y.Z && git push origin <name>/vX.Y.Z`. CI validates and publishes to the `standards` catalog. Publishers can also upload a plugin zip, add a `.skill` to a plugin, or promote inbox drafts from the web UI; run `agent-hub export-plugin standards/<name>` and commit the result, or the next release drops those changes.

## Onboard a client
`AGENT_HUB_URL=... AGENT_HUB_ADMIN_TOKEN=<admin PAT> scripts/new-client.sh <slug> "<Name>"` creates the `client-<slug>` catalog, a private `agent-plugins-<slug>` repo from `client-template/` and publishes v0.1.0. Grant the catalog to the client's group under Users and access.

## Workflow
- Branches: `type/short-description` (feat, fix, docs, chore, refactor, test, hotfix), max 5 words.
- Commits: imperative subject, 10 to 15 words (20 max), no trailers.
- Every change goes through a PR; merge only when CI is green.
- Architecture: [docs/architecture.md](docs/architecture.md), decisions: [docs/adr/](docs/adr/), threat model: [docs/threat-model.md](docs/threat-model.md).
