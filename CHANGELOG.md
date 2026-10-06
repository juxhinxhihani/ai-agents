# Changelog

All notable changes to this repository. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [SemVer](https://semver.org/).

## [Unreleased]

### Added
- Monorepo layout: `hub/` (Agent Hub service), `plugins/`, `client-template/`, `docs/`.
- Hub skeleton: FastAPI app factory, settings, structured JSON logging, request ids, security headers with CSP nonce, `/health` and `/ready`.
- Async SQLAlchemy engine, Alembic (async) with naming convention.
- Scheduler process skeleton (`python -m agent_hub.jobs`).
- Dockerfile (multi-stage, non-root, read-only rootfs), production compose (Caddy, migrate, hub, scheduler, PostgreSQL 18), dev compose.
- CI: ruff, mypy strict, pytest with Testcontainers, coverage gate 85%, bandit, pip-audit, gitleaks, Trivy fs + image, compose smoke test.
- DESIGN.md, Phase 0 spike report.
