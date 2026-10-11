---
description: Scan the repo and write or update the two Word documents in the API project's docs/ folder (Security Scan Findings, Project Documentation)
argument-hint: "[path] [--api <api-project-dir>]"
---

Invoke the `code-scan` skill in **scan** mode (the default) on: $ARGUMENTS

Output is exactly two Word documents in `<api-project>/docs/`: `<App> Security Scan Findings.docx` and `<App> Project Documentation.docx`, every section with its "Based on" framework line. If `docs/.code-scan/state.json` exists, this is an update after a change: update the affected sections and add one version-history row to each document.

Defaults: path = current working directory; API project detected from the solution (ask once if ambiguous).
