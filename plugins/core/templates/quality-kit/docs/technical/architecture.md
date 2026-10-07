# Architecture (arc42 + C4)

1. Introduction & Goals — quality goals, stakeholders
2. Constraints — technical, organizational, legal
3. Context & Scope — **C4 Level 1: System Context**
```mermaid
C4Context
  Person(user, "User")
  System(app, "Our App")
  System_Ext(idp, "Identity Provider")
  Rel(user, app, "Uses", "HTTPS")
  Rel(app, idp, "Authenticates via", "OIDC")
```
4. Solution Strategy
5. Building Block View — **C4 Level 2: Containers**, Level 3: Components
6. Runtime View — key sequence diagrams
7. Deployment View — infra, environments
8. Crosscutting Concepts — security, logging (OpenTelemetry → Grafana LGTM), error handling, i18n
9. Architecture Decisions — see `adr/`
10. Quality Requirements — quality tree, scenarios
11. Risks & Technical Debt
12. Glossary
