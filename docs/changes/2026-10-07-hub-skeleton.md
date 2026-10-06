# Change Record - Agent Hub monorepo and service skeleton

| Field | Value |
|-------|-------|
| Date | 2026-10-07 |
| Branch | feat/hub-skeleton-ci |
| Ticket / Story | Agent Hub build prompt, Phase 1 (repos and skeleton) |
| Type | feat |
| Risk | low |
| Reports | reports/latest/summary.md |

## 1. Business context (why)
- As the owner of many repos and AI clients, I want one self-hosted hub that serves my plugins, skills and standards, so that every machine and client uses the same, current rules without manual copying.
- Acceptance criteria:
  ```gherkin
  Given the hub container is running with a reachable PostgreSQL
  When a load balancer calls GET /ready
  Then it answers 200 with database ok and storage ok
  Given PostgreSQL is unreachable
  When GET /ready is called
  Then it answers 503 and names the failed check
  ```
- Business impact: foundation only, no user-facing feature yet. Decisions: one private monorepo `juxhinxhihani/ai-agents`, access by a hub-managed allowlist (no GitHub org).

## 2. Technical summary (what & how)
- Containers (C4 L2): `caddy` (TLS, headers), `hub` (FastAPI on gunicorn + uvicorn-worker), `migrate` (one-shot Alembic), `scheduler` (`python -m agent_hub.jobs`), `postgres` 18.6. Only Caddy is published; the internal network has no egress.
- Components: settings with production fail-fast checks, structlog JSON logging, request id middleware, security headers with per-request CSP nonce, `/health` and `/ready` (DB ping + storage write).
- Data: Alembic async environment with constraint naming convention; no tables yet.
- API: no public API yet; OpenAPI disabled until admin-only `/api/docs` (Phase 4).
- Docs consulted: uv Docker example (Context7 `/astral-sh/uv-docker-example`), uv 0.12.0 release notes, gunicorn 26 settings (control socket), uvicorn 0.54 deprecation of `uvicorn.workers`, Testcontainers 4.15, Claude Code plugin docs (Phase 0 spike). Full list in `docs/sources.md`.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| ruff format + check, mypy --strict | pass |
| pytest unit + integration (Testcontainers PostgreSQL), coverage | 20 passed, 98.9% |
| bandit | pass |
| Semgrep (default, OWASP Top 10, secrets) | 0 findings |
| gitleaks / Trivy fs (vuln, secret, misconfig) / OSV | clean, 124 packages |
| pip-audit (locked runtime deps) | no known vulnerabilities |
| Docker build + compose smoke (migrate, hub healthy, /ready ok, read-only rootfs) | pass |
| Newman API tests | n/a (no API yet) |
| AI code review | no blockers, see reports/latest/code-review.md |

## 4. Security & privacy
- STRIDE: tampering and information disclosure reduced by CSP `default-src 'self'` with nonces, `frame-ancestors 'none'`, HSTS in prod, `X-Request-ID` input validated.
- Containers run non-root (uid 10001), read-only rootfs, `cap_drop: ALL`, `no-new-privileges`, PostgreSQL not exposed.
- Production refuses to start with http base URL, weak `SECRET_KEY` or missing `FERNET_KEY`.
- No PII stored yet.

## 5. Observability
- JSON logs on stdout with `request_id`, method, path, status, duration; health probes not logged.
- Docker json-file log rotation 10m x 5. Metrics, tracing and alerts arrive with Phase 2 and Phase 9.

## 6. Rollout & rollback
- Not deployed yet (VPS in Phase 9). Rollback: revert the merge commit.

## 7. Follow-ups / ADRs
- ADRs for Python/FastAPI, own OAuth server, opaque tokens, URL marketplace with archive sources, stateless MCP (Phase 2 to 5).
- Branch protection needs GitHub Pro; local pre-push hook used meanwhile.
- VPS bootstrap must `chown 10001:10001` the storage directory.
