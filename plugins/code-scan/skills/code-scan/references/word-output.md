# Word output, versions and updates

## Files

| Document | File | Source | Classification |
|---|---|---|---|
| Security Scan Findings | `<api>/docs/<App> Security Scan Findings.docx` | `<api>/docs/.code-scan/scan-findings.md` | Restricted, must be git-ignored |
| Project Documentation | `<api>/docs/<App> Project Documentation.docx` | `<api>/docs/.code-scan/project-documentation.md` | Internal |
| Technical Documentation | `<api>/docs/<App> Technical Documentation.docx` | `<api>/docs/.code-scan/technical-documentation.md` | Internal |
| System Findings | `<api>/docs/<App> System Findings.docx` | `<api>/docs/.code-scan/system-findings.md` | Restricted, must be git-ignored |

`<App>` is the product name (for example `PILS`), not the solution file name, unless the user prefers it.

`<api>/docs/.code-scan/state.json`:

```json
{
  "commit": "980c0b74",
  "date": "2026-10-11",
  "documents": {
    "scan-findings": { "version": "1.0" },
    "project-documentation": { "version": "1.0" }
  }
}
```

## Source format

```markdown
---
title: PILS Project Documentation
subtitle: Business purpose, architecture, integrations, data, API, environments and external exposure
docId: PILS-PD
version: 1.1
date: 12 October 2026
owner: Engineering
audience: Business stakeholders, engineering, support
classification: Internal
summary: One paragraph that says what the system is.
history:
  - 1.0 | 2026-10-11 | Juxhin Xhihani | First edition, commit 980c0b74
  - 1.1 | 2026-10-12 | Juxhin Xhihani | CORS origins from configuration (980c0b74..1a2b3c4d)
---
# About this document
> Based on: iso9001 | purpose, audience, sources and version are controlled documented information.

Text with **bold**, `code` and [links](https://example.com).

| Column | Column |
|---|---|
| value | value<br>second line |

```mermaid
sequenceDiagram
  Client->>API: POST /login
  API-->>Client: JWT
```

![Caption](images/diagram.png)

<!-- pagebreak -->
```

- Headings are numbered by the generator (`numbering: false` turns it off). Do not type numbers.
- `> Based on:` lines use keys from `references/frameworks.md`. Unknown keys stop the build with the list of valid keys.
- Other `>` quotes become a note box.
- Mermaid fences are rendered when `mmdc` (`npm i -g @mermaid-js/mermaid-cli`) is installed; otherwise the source is kept in the document with a caption. Prefer `flowchart`, `sequenceDiagram`, `erDiagram`, `C4Context`/`C4Container`.

Build:

```
bash "${CLAUDE_PLUGIN_ROOT}/scripts/docx/build-docx.sh" docs/.code-scan/project-documentation.md "docs/PILS Project Documentation.docx"
```

The first run installs the `docx` library into `~/.code-scan` (needs npm once). Check the result: the command prints headings, "Based on" statements, frameworks and diagrams counted.

## Versions

- New document: `1.0`.
- Every update after a change: minor + 1 (`1.0` → `1.1`), one new history row, `date` set to today, author from `git config user.name`, change text with the commit range. Earlier rows are never edited.
- A full rewrite (new template, new scope) is a new major version (`2.0`) and says so in the history row.

## Passive and active checks

The OSINT section and `osint-passive.sh` are passive: they read public sources (DNS resolver, certificate transparency, GitHub API, Wayback Machine, Shodan InternetDB) and never contact the system's hosts. Anything that sends traffic to the system (opening `/swagger`, port scans, login attempts, testing a leaked credential) is active testing: it needs written authorisation from the system owner with scope and time window, runs against dev or UAT only, and is never destructive. Leaked credentials are rotated, not tried.
