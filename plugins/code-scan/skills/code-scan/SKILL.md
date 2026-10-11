---
name: code-scan
description: Full-repository security and logic scan that orchestrates external scanners (semgrep, gitleaks, trivy, npm/pip audit...) and parallel AI review agents, then writes one consolidated, deduplicated, severity-ranked report. Use when the user asks to scan, audit, or security-check a whole repo/project, find vulnerabilities or logic bugs, or generate a security report.
---

# code-scan

Orchestrate a full audit. Do the steps in order. Do not skip verification.

## 0. Parse args
`[path] [--quick|--deep] [--format md|html|both]`. Defaults: cwd, standard, md.
- `--quick`: tools + security agent only.
- standard: tools + all 4 agents.
- `--deep`: standard, plus a second pass on every Critical/High to attempt exploit-path confirmation.

Report dir: `<path>/code-scan-report/` (add to `.gitignore` suggestion, do not edit it unasked).

## 1. Recon (inline, cheap)
- Detect languages, frameworks, package managers, entry points (routes, handlers, CLI, queues), auth layer, DB layer, IaC/Docker/CI files.
- Count files per language; list ignore dirs (node_modules, vendor, dist, .git, bin/obj).
- Write `recon.md` with stack + attack-surface map. Pass it to every agent.

## 2. Run external tools
```
bash "${CLAUDE_PLUGIN_ROOT}/scripts/run-tools.sh" <path> <path>/code-scan-report/raw
```
If the repo keeps earlier reports or generated docs in its own folders, prefix with `CODE_SCAN_SKIP="model docs"` so scanners skip them. Secrets: `gitleaks.json` is the working tree, `gitleaks-history.json` is git history (both redacted).
Read `raw/tools-status.txt`. Missing tools go into the report's "Coverage gaps" section with install hint. Never claim a category was scanned if its tool was missing.

## 3. Parallel AI review (single message, multiple Agent calls)
Spawn together, each given the recon summary and the repo path:
- `code-scan:security-auditor`: injection, authn/authz, session/JWT, crypto, SSRF, XSS, CSRF, deserialization, path traversal, file upload, CORS, headers, unsafe deserialization, multi-tenant leaks.
- `code-scan:logic-reviewer`: business-logic flaws, race conditions, TOCTOU, missing validation, wrong state transitions, money/rounding, off-by-one, null/error handling, IDOR, broken invariants, dead/unreachable guards.
- `code-scan:deps-config-auditor`: triage raw tool output (SCA, secrets, IaC, Docker, CI), reachability of vulnerable deps, secrets validity guess, insecure defaults, exposed env/config.
- `code-scan:report-verifier`: runs AFTER the three above; receives their findings and tries to refute each (read the code, trace the data flow, check for existing mitigation).

Each agent returns findings in the schema below. Large repos: split by top-level module/service, one agent instance per slice.

## 4. Consolidate
- Merge tool output + agent findings. Dedupe by (file, line±5, class).
- Drop findings the verifier refuted. Mark unverified ones `Unconfirmed`.
- Severity: Critical (exploitable unauth, RCE/data breach/auth bypass), High, Medium, Low, Info. Use CVSS-ish judgment; justify in one line.
- Never fabricate line numbers, CVEs, or file paths. If unsure, say so.

### Finding schema
```
id: CS-001
title:
severity: Critical|High|Medium|Low|Info
confidence: Confirmed|Likely|Unconfirmed
category: (CWE id + name)
location: path:line
evidence: <exact code excerpt>
impact: <what attacker/user gets>
fix: <concrete patch or diff>
source: tool name | agent name
```

## 5. Write report
`code-scan-report/REPORT.md` (and `REPORT.html` if requested; self-contained, light/dark, filterable by severity):
1. Executive summary: scores by severity, top 5 risks, overall posture (1 paragraph).
2. Scope and method: path, commit (`git rev-parse HEAD` if repo), tools run, agents run, date.
3. Coverage gaps: missing tools, skipped dirs, unsupported languages.
4. Findings table, then detail per finding (schema above), ordered by severity.
5. Dependency vulnerabilities table (package, version, CVE, fixed in, reachable?).
6. Secrets (redact values: first 4 chars only).
7. Remediation roadmap: Quick wins (<1h), Next sprint, Structural.
8. Appendix: false positives dismissed and why; raw tool file index.

Also write `findings.json` (array of schema objects) for CI/diffing.

## Rules
- Read-only on source. Only write inside `code-scan-report/`.
- Never print or store full secret values.
- No network calls except what scanners do themselves. Do not send code to external services.
- Final chat message: counts per severity, path to report, top 3 findings, coverage gaps. Not the whole report.
