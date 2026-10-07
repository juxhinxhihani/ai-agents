# Change Record - README with requirements and data needed to run

| Field | Value |
|-------|-------|
| Date | 2026-10-07 |
| Branch | docs/readme-run-requirements |
| Ticket / Story | User request: document what is needed to run and what data is needed |
| Type | docs |
| Risk | low |
| Reports | n/a |

## 1. Business context (why)
- As the owner, I want one page that lists the tools, accounts and values needed to run the hub locally and in production, so that setup does not depend on reading the whole runbook.

## 2. Technical summary (what & how)
- Root README: tools for local and production, every setting with source and secrecy, GitHub OAuth apps, repository variables and secrets, client repo settings, client-side values, verified local run steps, production summary.
- `.env.dev.example` and `deploy/.env.example` aligned with the README (FERNET_KEY generation, HUB_PORT, optional settings).

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Local run steps from the README in a clean copy | migration applied, /ready ok, /login 200 |

## 4. Security & privacy
- Documents where each secret lives; no values committed.

## 5. Observability
- No change.

## 6. Rollout & rollback
- Docs only.

## 7. Follow-ups / ADRs
- None.
