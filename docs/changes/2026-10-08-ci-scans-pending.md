# Change Record - CI scans job prepared, not yet applied

| Field | Value |
|-------|-------|
| Date | 2026-10-08 |
| Branch | main (direct pushes, requested by the owner) |
| Ticket / Story | Correction to the records "Search, status, usage ... pre-deploy security gate" and "Security gate: scanner crash detection" |
| Type | docs |
| Risk | low |
| Reports | n/a |

## 1. Business context (why)
- As the owner, I want the documentation to match what is on `main`.

## 2. Technical summary (what & how)
- Correction: the earlier records say CI runs `scripts/security-scan.sh` in a job named `scans`. GitHub refused to accept the change to `.github/workflows/hub-ci.yml` because the access token has no `workflow` scope, so that job is not on `main`.
- The change is kept as `docs/ci/hub-ci-scans.patch`. Apply it with `git apply docs/ci/hub-ci-scans.patch` and push with a token that has the `workflow` scope (it adds the `scans` job, uploads `reports/security/` as an artifact and makes `ci-ok` depend on it).
- Until then the gate runs on the server through `hub/deploy/deploy-local.sh`, and CI keeps its existing bandit, pip-audit, gitleaks and trivy steps.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Patch applies to the workflow | checked when it was generated against the previous commit |

## 4. Security & privacy
- No change. The token's limited scope stopped the push, which is the intended protection.

## 5. Observability
- n/a

## 6. Rollout & rollback
- Nothing to roll back; the patch is optional until applied.

## 7. Follow-ups / ADRs
- Apply `docs/ci/hub-ci-scans.patch` once a token with the `workflow` scope is available.
