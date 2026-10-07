# Change Record — <title>

| Field | Value |
|-------|-------|
| Date | YYYY-MM-DD |
| Branch | type/short-description |
| Ticket / Story | <link> |
| Type | feat / fix / refactor / chore / docs / test / hotfix |
| Risk | low / medium / high |
| Reports | `reports/<timestamp>/summary.md` |

## 1. Business context (why)
- Problem / user need (user story: *As a … I want … so that …*)
- Acceptance criteria (Gherkin):
  ```gherkin
  Given …
  When …
  Then …
  ```
- Business impact / KPI affected

## 2. Technical summary (what & how)
- Components touched (C4 level: container / component)
- Data model / migration changes
- API changes (OpenAPI + Postman updated? yes/no)
- Docs consulted (Context7 / official URLs + versions)

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Lint / types | |
| Unit + integration tests (coverage %) | |
| Semgrep / SonarQube | |
| gitleaks / Trivy / OSV | |
| Newman API tests | |
| AI code review (blockers fixed) | |

## 4. Security & privacy
- STRIDE notes, OWASP ASVS items touched, PII handled?

## 5. Observability
- New logs / metrics / traces, Grafana dashboard or alert, Sentry tags

## 6. Rollout & rollback
- Feature flag? Migration order? How to roll back?

## 7. Follow-ups / ADRs
- ADR-NNNN …
