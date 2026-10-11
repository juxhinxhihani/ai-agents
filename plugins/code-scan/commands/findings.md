---
description: Find all system gaps, errors and problems (security, logic, data, operations, performance, tests, dependencies) and write the System Findings Word document
argument-hint: "[path] [--api <api-project-dir>] [--deep]"
---

Invoke the `code-scan` skill in **findings** mode on: $ARGUMENTS

Run scanners plus the security-auditor, logic-reviewer and deps-config-auditor agents in parallel, verify every candidate with report-verifier, and write `<api-project>/docs/<App> System Findings.docx` (restricted, must be git-ignored) from the System Findings template, with a "Based on" framework line per section and a remediation roadmap. `--deep`: a second pass on every Critical and High to confirm the exploit or failure path.
