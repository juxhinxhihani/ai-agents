# Agent standards (Agent Hub)

Stacks: {{STACKS}}. Client catalog: {{CLIENT}}.

These rules come from the Agent Hub plugins (core, stack and client). This repository's own rules above or below this block take precedence.

- Golden rule: no commit until the quality gate passes (`/quality-gate`, skill `fullstack-quality-gate`). Never use `--no-verify`.
- Read current docs (Context7 or official docs) for the exact library versions before writing code.
- UI changes: skill `frontend-playwright-testing` (screenshots, both themes, mobile and desktop), follow DESIGN.md.
- After the gate: skill `business-tech-docs-word` (change record + Word docs, `/change-record`).
- Runtime problems, logging, metrics: skill `observability-logging-grafana`. Performance: skill `k6-perf-hub`.
- Git: skill `git-branch-commit-conventions`. Branch `type/short-description`; subject imperative, 10 to 15 words, 20 max; no trailers, no AI watermarks.
- Generated reports (`reports/`, coverage, scan output) are local only and git-ignored.
