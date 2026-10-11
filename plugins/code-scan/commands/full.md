---
description: Everything - all Word documents plus code-scan-report/ with REPORT.md, findings.json, raw tool output and agent notes
argument-hint: "[path] [--api <api-project-dir>]"
---

Invoke the `code-scan` skill in **full** mode on: $ARGUMENTS

Produce the scan, technical and findings documents in `<api-project>/docs/`, and `code-scan-report/` at the repo root (REPORT.md, findings.json, recon.md, raw/, agents/, osint/). Use this only when machine-readable evidence is needed; the default is `/code-scan:scan`.
