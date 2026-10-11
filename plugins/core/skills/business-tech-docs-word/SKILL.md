---
name: "business-tech-docs-word"
description: "Use after every change or when documenting a project: write the change record and append it to living Word docs (business: BABOK/Canvas/BPMN; technical: arc42/C4/ADR), append-only with version history."
---

# Business & Technical Documentation (Markdown → Word, append-only)

There are two layers:
1. **Source (Markdown, diffable):** one change record per change in `docs/changes/YYYY-MM-DD-<slug>.md`.
2. **Deliverable (Word, living docs):** `docs/word/Business-Documentation.docx` and `docs/word/Technical-Documentation.docx`. Each change is **appended** as a new dated, versioned entry.

## Rules
- **Append-only.** Never edit or delete earlier entries. To correct something, append a new entry that says what it corrects.
- One entry per change record. If the record is already in the doc (look for the `Source record: <path>` line), skip it.
- Never hand-edit the .docx files. Always append with a script (python-docx).
- Stage the change record and both .docx files in the same commit as the code.
- **Framework basis per section.** Every section heading that follows a framework is followed by one line: **"Based on <Framework>: <how it is applied>"** (for example "Based on arc42 and the C4 model: arc42 section 5 Building Block View with a C4 container diagram"). On the first page, under Document Control, keep a table "Frameworks and standards this document is based on" (Framework | Edition / source | Sections). Only name a framework whose structure or method the section really uses, and never claim certification. Framework names, editions and the default line per section are in the code-scan plugin (`skills/code-scan/references/frameworks.md`).
- **Application documents come from code-scan.** The two documents kept in `<api-project>/docs/` (Security Scan Findings, Project Documentation) are produced and updated by `/code-scan:scan`; do not maintain them here. This skill keeps the change-record trail.

## 1. Write the change record (Markdown)
```markdown
# Change Record — <title>
| Field | Value |
|---|---|
| Date | YYYY-MM-DD |
| Ticket / Story | <link> |
| Type | feat / fix / refactor / chore / docs / test / hotfix |
| Risk | low / medium / high |
| Reports | reports/<timestamp>/summary.md |

## 1. Business context (why)
- User story (INVEST): As a … I want … so that …
- Acceptance criteria (Gherkin): Given / When / Then
- Business impact / KPI
## 2. Technical summary (what & how)
- Components (C4 level), data/migrations, API changes (OpenAPI + Postman), docs consulted (Context7 + versions)
## 3. Quality evidence
| Check | Result |  (lint/types, tests + coverage, Semgrep, gitleaks/Trivy/OSV, Newman, k6 p95/errors, AI review)
## 4. Security & privacy (STRIDE, OWASP ASVS items, PII)
## 5. Observability (logs, metrics, traces, Grafana dashboards/alerts, Sentry)
## 6. Rollout & rollback
## 7. Follow-ups / ADRs
```

## 2. Append to Word
If the repo has `scripts/docs-append.py`, run `python3 scripts/docs-append.py`. It appends every staged change record and stages the .docx files.
Otherwise do it with python-docx (`pip install python-docx`):

**Create each doc if missing:**
- Title, then `Framework: …`, then a **Document Control** table (Version | Date | Author | Change | Source record).
- Then the framework sections (each heading with a short hint), a page break, and the heading **Change History (append-only)**.
- **Business doc (BABOK v3 · Business Model Canvas · BPMN 2.0 · RACI · Gherkin):**
  1. Business Need & Objectives (SMART)
  2. Stakeholders & RACI
  3. Scope
  4. Business Model (Canvas / Lean Canvas)
  5. Business Processes (BPMN as-is / to-be)
  6. Requirements (user stories, MoSCoW, Gherkin)
  7. Non-Functional Requirements (ISO 25010)
  8. Assumptions, Constraints & Risks
  9. KPIs
- **Technical doc (arc42 · C4 · ADR/MADR · OWASP ASVS · OpenTelemetry):**
  1. Introduction & Goals
  2. Constraints
  3. Context & Scope (C4 L1)
  4. Solution Strategy
  5. Building Block View (C4 L2/L3)
  6. Runtime View
  7. Deployment View
  8. Crosscutting Concepts
  9. Architecture Decisions
  10. Quality Requirements
  11. Risks & Technical Debt
  12. Glossary

**For each change record, append at the end of each doc:**
1. Add a row to the Document Control table. The version is the last minor version + 1 (0.1, 0.2, …). Fill in date, author (`git config user.name`), title and source path.
2. Add Heading 2: `<date> · v<version> · <title>`.
3. Add a metadata table: Author, Branch (`git branch --show-current`), Base commit (`git rev-parse --short HEAD`), Type, Risk, Ticket. Use real git values over template placeholders and strip backticks.
4. Add the body:
   - **Business doc** gets section 1 only. If there's no business impact, write "No business impact (technical change)".
   - **Technical doc** gets sections 2–7.
   - Convert Markdown to Word: `###` → Heading 4, bullets → List Bullet, numbered → List Number, tables → Table Grid with a shaded header, code fences → Consolas 9pt.
5. **Technical doc only:** under Heading 3 "Frontend evidence (Playwright MCP)", embed the branch's PNGs from `<SCREENSHOT_DIR>/<branch>/` at 6 inches wide, with the relative path as an italic caption. Skip any PNG already embedded in an earlier entry.
6. End with a small grey line: `Source record: docs/changes/<file>.md`. This is the idempotency marker.
7. Save, then run `git add` on both .docx files.

## 3. Update the Markdown references when affected
| Doc | Framework | Path |
|---|---|---|
| Architecture | arc42 + C4 (Mermaid) | docs/technical/architecture.md |
| Decisions | ADR / MADR | docs/technical/adr/NNNN-title.md |
| Dev docs | Diátaxis | docs/technical/ |
| API | OpenAPI 3.1 / AsyncAPI + Postman | openapi.yaml, postman/ |
| Threat model | STRIDE + OWASP ASVS | docs/technical/threat-model.md |
| Runbook | Golden signals, RED/USE, Grafana | docs/technical/runbook.md |
| Requirements | BABOK, INVEST, Gherkin, MoSCoW | docs/business/requirements.md |
| Release notes | Keep a Changelog + SemVer | CHANGELOG.md |

## 4. Verify
- Render with `soffice --headless --convert-to pdf docs/word/Technical-Documentation.docx` and check the new entry is at the end and the earlier entries are unchanged.
- Confirm both .docx files and the change record are staged.