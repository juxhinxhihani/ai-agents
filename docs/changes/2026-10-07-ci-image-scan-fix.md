# Change Record - Clean image scan and gitleaks permissions in hub CI

| Field | Value |
|-------|-------|
| Date | 2026-10-07 |
| Branch | feat/hub-skeleton-ci |
| Ticket / Story | Agent Hub Phase 1, CI run 37544456712 |
| Type | fix |
| Risk | low |
| Reports | reports/latest/summary.md |

## 1. Business context (why)
- No business impact (technical change). Keeps the CI gate green so Phase 1 can merge.

## 2. Technical summary (what & how)
- Trivy image scan flagged 4 HIGH findings (msgpack, setuptools, urllib3) vendored inside the base image's pip. The app runs from the uv venv (msgpack 1.2.3, urllib3 2.8.0), so the runtime stage now uninstalls pip.
- gitleaks-action failed with "Resource not accessible by integration" on pull_request events; the security job now has `pull-requests: read`.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Trivy image (HIGH, CRITICAL, fixed only) | 0 findings locally |
| App import in rebuilt image | pass |

## 4. Security & privacy
- Smaller attack surface: no package installer in the runtime image.

## 5. Observability
- No change.

## 6. Rollout & rollback
- Revert the commit.

## 7. Follow-ups / ADRs
- None.
