# Change Record - Login, OAuth server, catalogs, MCP, web UI and CLI

| Field | Value |
|-------|-------|
| Date | 2026-10-07 |
| Branch | feat/data-login-oauth |
| Ticket / Story | Agent Hub build prompt, phases 2 to 7 |
| Type | feat |
| Risk | medium |
| Reports | reports/latest/summary.md |

## 1. Business context (why)
- As a developer working across many repos and AI tools, I want one login that gives Claude Code, claude.ai, ChatGPT, the APIs and Codex the same skills and standards, so that every session follows the same rules without copying files.
- As a publisher, I want to upload a `.skill` into an existing plugin from the web UI, so that every connected session gets it without a release.
- Acceptance criteria:
  ```gherkin
  Given an allowlisted GitHub user signs in
  When they run agent-hub login and agent-hub setup-claude
  Then Claude Code installs the core plugin from the hub through headersHelper
  Given a user without a grant on client-acme
  When they request its marketplace, archive, bundle or MCP data
  Then the hub answers 404 everywhere
  Given a publisher uploads pils-glossary.skill into client-pils
  When the upload succeeds
  Then a new plugin version is published containing the skill and MCP clients see it immediately
  ```

## 2. Technical summary (what & how)
- Components: auth (GitHub provider, sessions, OAuth AS, bearer resolver, central authorize()), catalogs (storage, zipcheck, service, marketplace, bundles, skill_upload), mcp (low-level Server, stateless Streamable HTTP), web UI, JSON API, CLI and installer.
- Data: initial Alembic migration 0001 (users, allowlist, groups, sessions, catalogs, grants, plugins, versions, search index with tsvector, pins, OAuth clients/codes/device codes/tokens, consents, PATs, audit, rate limits, job status).
- Docs consulted: MCP authorization 2026-07-28 (CIMD, DCR deprecated, RFC 9207 iss), MCP Python SDK v2 (low-level Server, session manager), OpenAI search/fetch schemas and ChatGPT OAuth redirects, Claude MCP connector (mcp-client-2025-11-20), Claude Skills API (GA), Codex skills (~/.agents/skills) and MCP config, Authlib httpx2 client. See docs/sources.md.
- Switched HTTP client to httpx2 (Authlib, MCP SDK and Starlette moved to it).

## 3. Quality evidence
| Check | Result |
|-------|--------|
| ruff, mypy --strict | pass |
| Tests (unit, integration, MCP client, CLI, Linux containers, Playwright e2e) | 230 passed, 90% coverage |
| axe-core WCAG 2.1 AA (serious/critical) on all pages, light/dark, desktop/mobile | 0 violations |
| AI code review | see reports/latest/code-review.md |

## 4. Security & privacy
- Tokens are opaque, 256-bit, stored as SHA-256; GitHub tokens Fernet-encrypted; refresh reuse revokes the family; code reuse revokes issued tokens.
- 404 for hidden catalogs everywhere; DCR/CIMD clients never get admin scope; redirect URI allowlist; CIMD fetch is allowlisted, size and time limited, no redirects, public IPs only.
- CSP with nonces (verified: injected scripts are blocked), CSRF synchronizer tokens + Origin check, rate limits (login, token, register, publish, MCP) and bad-token lockout.
- PII: GitHub login, name, avatar URL, IP and user agent in sessions/audit.

## 5. Observability
- Audit events for sign-in, consent, token issue/refresh reuse/revoke, publish, skill upload, yank/pin, user and grant changes, sampled MCP calls.

## 6. Rollout & rollback
- Not deployed yet. Rollback: revert the merge; migration 0001 downgrades cleanly.

## 7. Follow-ups / ADRs
- Deployment behind the existing nginx on the VPS (no Caddy on 80/443); inventory first.
- ADRs: Python/FastAPI, own OAuth server, opaque tokens, URL marketplace + archive sources, stateless MCP.
