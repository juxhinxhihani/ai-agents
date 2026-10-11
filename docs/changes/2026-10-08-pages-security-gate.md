# Change Record - Search, status, usage, version diff, what's new and quality pages; pre-deploy security gate

| Field | Value |
|-------|-------|
| Date | 2026-10-08 |
| Branch | main (direct pushes, requested by the owner) |
| Ticket / Story | User request: more features for agentic skills and plugins; security scans before deploy; documentation step |
| Type | feat |
| Risk | medium (one new table, new counting on read paths, deploy script now blocks on scan failures) |
| Reports | `reports/security/<timestamp>/summary.md` (latest run: all 9 scans pass) |

## 1. Business context (why)
- As a platform owner, I want to find, compare, measure and quality-check skills and plugins in the hub, so that teams reuse good standards and retire weak ones.
- As the person deploying, I want every deployment to run the code and image scans first and leave a written record, so that nothing unscanned or undocumented reaches production.
- Acceptance criteria:
  ```gherkin
  Given skills exist in catalogs I can read
  When I search, open Usage, What's new, Quality, or compare two plugin versions
  Then I only see items from catalogs I can read

  Given a finding of a blocking scan (secret, SAST, vulnerable dependency, HIGH/CRITICAL image CVE)
  When I run hub/deploy/deploy-local.sh
  Then the deployment stops before any container is restarted

  Given a deployment finishes
  Then docs/deployments.md has one new row with commit, scan result, migration revision and readiness
  ```
- Business impact: faster reuse of skills, visibility of unused or weak skills, fewer risky deployments, an audit trail of releases.

## 2. Technical summary (what & how)
- New pages (all read-only, login required, scoped to readable catalogs): `/search` (Postgres full-text on `plugin_items.tsv`), `/usage`, `/whats-new`, `/quality`, `/catalogs/{catalog}/{plugin}/diff`; admin only: `/status`.
- Skill checker (`catalogs/skill_lint.py`): blocks adding a skill to a plugin when it contains a secret; warns on weak trigger wording, size, thin body, personal paths and injection phrases. Shown on the draft page, returned by the draft API, enforced on promotion and direct upload.
- Usage counting (`catalogs/usage.py`, table `usage_daily`, migration `0003`): per-day counters for MCP skill/agent/command reads, plugin archive downloads and single skill downloads. Counts only (no user, token or IP); written in its own session and never fails the request; rows older than 400 days are deleted by the cleanup job.
- Version diff (`catalogs/version_diff.py`): per-file added/removed/changed with unified diffs (text up to 256 KB, 400 lines per file, 300 files).
- New plugin `ai-engineering` 1.0.0 (5 skills, 2 review agents, 2 commands) published to the standards catalog.
- Operations: nightly encrypted backups enabled on the server; `hub/deploy/deploy-local.sh` and `docker-compose.local.yml` for building and deploying from this host; certbot deploy hook reloads the nginx container after renewals.
- Security gate `scripts/security-scan.sh` (the CI job `scans` that runs it is prepared in `docs/ci/hub-ci-scans.patch`; GitHub refused the workflow change because the token lacks the `workflow` scope): gitleaks, semgrep, bandit, pip-audit, trivy (files and image), hadolint, shellcheck, osv-scanner; optional ZAP baseline with `--dast <url>`.
- API changes: `POST /api/drafts` response gains `findings`. No breaking changes.
- Docs consulted: Postgres full-text search (`websearch_to_tsquery`, `ts_headline`), certbot renewal hooks, semgrep rule registry.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Lint / types | not run on this host (no uv); CI runs ruff and mypy |
| Unit + integration tests (coverage %) | new unit tests for skill checker (7), version diff (3), what's new (4) pass when run directly; integration tests added for search, usage and page rendering but not run on this host (no pytest); CI runs them |
| Semgrep / SonarQube | semgrep p/python, p/security-audit, p/secrets: pass after two documented false positives were suppressed (see section 4) |
| gitleaks / Trivy / OSV | gitleaks pass, trivy fs and image (HIGH, CRITICAL, fixed) pass, osv-scanner pass |
| Newman API tests | n/a |
| AI code review (blockers fixed) | none run |

## 4. Security & privacy
- Usage statistics store counts only; no personal data. Search, usage, quality, what's new and diff reuse the existing catalog read authorization (`readable_catalogs`), so client catalogs stay private.
- Semgrep findings suppressed with a written reason: `var-in-href` in the navigation (links come from fixed lists in the template) and `dynamic-urllib-use-detected` in the CLI (the scheme is limited to http and https before the call).
- The skill checker adds a leaked-secret control for shared skills (private keys, GitHub, AWS, Anthropic/OpenAI, Slack and Agent Hub tokens, hard-coded credentials).
- STRIDE: information disclosure by cross-catalog queries is covered by the catalog filter on every new query; denial of service by large archives is bounded by the file and line caps.

## 5. Observability
- `/status` page lists readiness checks and the last result of each scheduled job. `docs/deployments.md` records each deployment. Scan reports are kept under `reports/security/` (not committed).

## 6. Rollout & rollback
- Migration `0003` only adds the `usage_daily` table. Rollback: redeploy the previous commit; `alembic downgrade 0002` drops the table if needed.
- Deploy: `hub/deploy/deploy-local.sh`. Emergency override: `SKIP_SCAN=1` (recorded in `docs/deployments.md`).

## 7. Follow-ups / ADRs
- Off-server backup copies (needs an object-storage account).
- Notification on publish (Slack or email), needs a webhook or SMTP settings.
- Run the full pytest suite and ruff/mypy in CI for this change set (not possible on this host).
