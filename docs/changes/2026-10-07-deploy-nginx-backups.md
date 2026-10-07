# Change Record - VPS deployment behind nginx, backups, jobs and docs

| Field | Value |
|-------|-------|
| Date | 2026-10-07 |
| Branch | feat/data-login-oauth |
| Ticket / Story | Agent Hub build prompt, phase 9 (prepared; execution needs VPS access) |
| Type | feat |
| Risk | medium |
| Reports | reports/latest/summary.md |

## 1. Business context (why)
- The VPS already runs nginx and other apps; the hub must coexist without taking ports 80/443 or touching existing sites.
- Backups must be automatic, encrypted and restorable.
- Acceptance criteria:
  ```gherkin
  Given the inventory shows nginx on 80/443
  When the hub is deployed
  Then it listens only on 127.0.0.1:<free port> and nginx proxies agents.ai.codalhub.com to it
  Given a nightly backup ran
  When restore-test.sh runs with the offline age key
  Then a throwaway database restores and row counts are printed
  ```

## 2. Technical summary (what & how)
- Compose: Caddy optional (profile), hub published on 127.0.0.1:${HUB_PORT}, egress network fixed (hub/scheduler need GitHub; postgres stays internal-only), scheduler/migrate healthchecks disabled, backup service.
- nginx site template, read-only VPS inventory, idempotent bootstrap (never resets firewall), init-env (generated secrets, age key printed once), deploy.sh with readiness check and rollback, restore-test.sh.
- Scheduler jobs: GitHub user sync (revoked token or left org: deactivate + revoke), cleanup + retention, checks (backup age, disk, certificate); `/ready` reports `degraded`.
- hub-release workflow: multi-arch images (hub, backup) with SBOM + provenance, SSH deploy with pinned host key.
- Docs: architecture (arc42/C4), 5 ADRs, STRIDE threat model, runbook, connect guides, sources.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Tests | 236 passed, 90.5% coverage |
| Local compose smoke | migrate, hub healthy, /ready ok then degraded (certificate, as expected without DNS), install.sh served |
| Backup + restore test | encrypted dump restored into throwaway PostgreSQL, counts printed |
| shellcheck, semgrep (incl. GitHub Actions rules) | clean |

## 4. Security & privacy
- Hub not publicly reachable except through nginx; secrets only in `/opt/agent-hub/.env` (600); age private key never stored on the server; host key pinned for deploys.

## 5. Observability
- `/ready` degraded checks for backup, disk and certificate; uptime monitor keyword on `"status":"ok"`.

## 6. Rollout & rollback
- deploy.sh rolls back to the previous tag automatically; migrations follow expand/contract.

## 7. Follow-ups / ADRs
- Run inventory, bootstrap, DNS, OAuth app, first deploy (manual steps in the final report).
- Local Docker Desktop is outdated (OpenSSL SIGILL in containers; workaround OPENSSL_armcap=0 for local only).
