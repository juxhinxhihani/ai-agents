---
name: code-scan
description: Scan and document a whole repository. By default produces exactly two Word documents in the API project's docs/ folder (Security Scan Findings and Project Documentation, every section stating the framework it is based on, e.g. "Based on the OSINT Framework ..."), and keeps them updated after each change. Other modes, run as commands: full (everything incl. Markdown, JSON, raw tool output), technical (deep technical document with stack, database, architecture, complexity, authentication flow and diagrams) and findings (all system gaps, errors and problems). Use when the user asks to scan, audit or security-check a repo, document an application, or update those documents after a change.
---

# code-scan

Four commands, one skill. Pick the mode from the command or the request, then follow its section.

| Command | Output (Word unless noted) | When |
|---|---|---|
| `/code-scan:scan` (default) | 1. `<App> Security Scan Findings.docx` 2. `<App> Project Documentation.docx` | First run and after every change |
| `/code-scan:technical` | `<App> Technical Documentation.docx` | Deep technical reference, on request |
| `/code-scan:findings` | `<App> System Findings.docx` | All gaps, errors and problems, on request |
| `/code-scan:full` | All of the above plus `code-scan-report/` (REPORT.md, findings.json, raw/, agents/) | Audits that need machine-readable evidence |

Default is the two-document set. Do not create other files unless the mode asks for them.

## Where documents go

- Folder: `<api-project>/docs/` (the project that hosts the web API, e.g. `FlexDataHub/docs/`; in a single-project repo `docs/`). Ask once if two projects qualify.
- Markdown sources and state live in `<api-project>/docs/.code-scan/` (`<doc>.md`, `state.json` with the last documented commit and versions). Keep them; they make updates possible.
- `code-scan-report/` (full mode only) sits at the repo root.
- **Security Scan Findings and System Findings are restricted** (they locate secrets and weaknesses). They must be git-ignored: check with `git check-ignore`. If not ignored, propose the `.gitignore` line and do not continue until the user decides. Project and Technical Documentation follow the repository's documentation policy.
- Never print or store a full secret value. First 4 characters only.

## Framework basis (all documents)

Every section that follows a recognised framework starts with one line:

```
> Based on: <key>[, <key>] | <how the framework is applied, one sentence>
```

The generator renders it as **"Based on <Framework names>: <note>"** and lists all frameworks with their sections on the cover. Keys and default section mappings: `references/frameworks.md`. Rules:
- Add the line only where the section really uses the framework's structure, categories or method. No line is better than a forced one.
- Never claim certification or compliance; "based on" means the structure or method was used.
- External exposure sections are always **passive OSINT**: `> Based on: osint, sp800115, wstg | ...`.

## Building Word documents

```
bash "${CLAUDE_PLUGIN_ROOT}/scripts/docx/build-docx.sh" <source.md> "<output.docx>"
```

Source format, version history and diagram rules: `references/word-output.md`. Diagrams are Mermaid fences; they become images when `mmdc` is installed, otherwise the source is kept with a note.

## Mode: scan (default)

1. **Recon.** Stack, entry points, auth, data layer, IaC/CI, API project path. Read `docs/.code-scan/state.json` if present: last documented commit, versions.
2. **Scanners.** `bash "${CLAUDE_PLUGIN_ROOT}/scripts/run-tools.sh" <repo> <tmp>/raw` with `CODE_SCAN_SKIP` set to the repo's report and docs folders. Missing tools become a coverage note.
3. **Verify scanner results** with the `report-verifier` agent: open every hit, drop false positives, check reachability of dependency advisories, check whether secrets sit at branch tips or only in history (`git log --all -S`, never printing values).
4. **Passive OSINT.** `bash "${CLAUDE_PLUGIN_ROOT}/scripts/osint-passive.sh" <repo> <tmp>/osint`. Review `hosts.txt` and keep only the system's own hosts. Passive only; active checks need written authorisation from the system owner (see `references/word-output.md`).
5. **Write `scan-findings.md`** with the Security Scan Findings template and **`project-documentation.md`** with the Project Documentation template (`references/frameworks.md`). Facts come from code and configuration with file references; unknown items are marked "not determinable from the repository".
6. **Build both Word files**, then update `state.json` (commit, date, versions).
7. Report to the user: counts per severity, top 3 findings, path of both files, coverage gaps. Not the whole document.

Temporary data (`<tmp>`) goes to the session scratchpad or the OS temp folder, not into the repository.

## Keep the two documents current (after each change)

After every merged change (or when the user says the code changed), run `/code-scan:scan` again. It works as an update:
- Diff `state.json.commit..HEAD`. Re-run scanners; re-verify only changed areas plus anything a new hit touches.
- Update only the affected sections of `project-documentation.md`; keep the rest.
- Add one version-history row to each document: `<version + 0.1> | <date> | <git user> | <change summary, short commit range>`. Never rewrite earlier rows.
- Findings fixed since the last run move to a "Resolved since last version" table with the fixing commit.
- Rebuild both Word files and save `state.json`.

The quality gate and PR workflow should call this after merge; the `fullstack-quality-gate` and `business-tech-docs-word` skills point here.

## Mode: technical

Full technical reference, one chapter at a time so each is complete before the next. Use the `technical-writer` agent per chapter group (split large systems by module). Chapters, with their framework basis, are in the Technical Documentation template: system context, tech stack and versions, solution structure, architecture (C4 context, container, component), database (ER diagram, tables, migrations, stored procedures), API catalogue, authentication and authorization flow (sequence diagrams for every login and token path), integrations and background jobs (flowcharts), configuration, logging and monitoring, deployment, complexity and maintainability (measured, with tool and numbers), quality and technical debt, decisions, glossary. Every diagram is Mermaid with a caption. Every fact has a file reference.

## Mode: findings

All gaps, errors and problems, not only security. Run the scanners and these agents in one message: `security-auditor`, `logic-reviewer`, `deps-config-auditor` (large repos: one instance per module), then `report-verifier` on all candidates. Use the System Findings template: security, logic and correctness errors, data integrity, missing capabilities and gaps, operational problems, performance, test gaps, dependencies, configuration and CI, then a remediation roadmap. Finding schema below. Severity is the verifier's adjusted value.

```
id / title / severity (Critical|High|Medium|Low|Info) / confidence (Confirmed|Likely|Unconfirmed)
category (CWE id + name) / location (path:line) / evidence (exact excerpt, secrets redacted)
impact / fix (concrete) / source (tool or agent)
```

## Mode: full

Run scan, technical and findings, plus write `code-scan-report/` at the repo root: `REPORT.md` (all sections), `findings.json` (schema above), `recon.md`, `raw/` tool output, `agents/` reviewer notes, `osint/`. Suggest a `.gitignore` entry for `code-scan-report/`; do not edit `.gitignore` unasked.

## Rules

- Read-only on application source. Write only the documents, `docs/.code-scan/`, and `code-scan-report/` in full mode.
- Never fabricate line numbers, CVEs, versions or hosts. If unsure, say so in the document.
- Network: only what the scanners do and the passive OSINT sources. Never send requests to the system's hosts.
- Final chat message: what was produced (paths), severity counts, top 3 items, gaps. Not the documents' content.
