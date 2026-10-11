# code-scan

Scan and document a repository. The default output is two Word documents in the API project's `docs/` folder, kept current after every change. Each section states the framework it is based on ("Based on the OSINT Framework ...", "Based on arc42 ...").

| Command | Output |
|---|---|
| `/code-scan:scan` | `<App> Security Scan Findings.docx` (restricted) and `<App> Project Documentation.docx` |
| `/code-scan:technical` | `<App> Technical Documentation.docx`: stack, structure, database, API, authentication flow, integrations, complexity, diagrams |
| `/code-scan:findings` | `<App> System Findings.docx` (restricted): all gaps, errors and problems with a remediation roadmap |
| `/code-scan:full` | All documents plus `code-scan-report/` (REPORT.md, findings.json, raw tool output, agent notes) |

Run `/code-scan:scan` again after each merged change: it updates the affected sections and adds a version-history row to both documents.

## How it works
1. Recon of stack, entry points, auth, data layer, CI and IaC.
2. Scanners (`scripts/run-tools.sh`): semgrep, gitleaks (tree and history, redacted), trufflehog, trivy, osv-scanner, checkov, hadolint, language audits incl. `dotnet list package --vulnerable`. Missing tools are listed as coverage gaps.
3. Passive OSINT (`scripts/osint-passive.sh`): DNS, certificate transparency, GitHub visibility, Wayback, Shodan InternetDB. It never contacts the system's hosts.
4. Agents: `security-auditor`, `logic-reviewer`, `deps-config-auditor`, `technical-writer`, and `report-verifier` to refute false positives.
5. Word generation (`scripts/docx/build-docx.sh`): Markdown with `> Based on: <keys> | <note>` lines becomes a Word document with cover, version history, framework table, contents and Mermaid diagrams. 69 frameworks in `scripts/docx/frameworks.json`; templates in `skills/code-scan/references/frameworks.md`.

## Requirements
Node.js 18+ and npm (the `docx` library is installed once into `~/.code-scan`). Optional: `mmdc` (`npm i -g @mermaid-js/mermaid-cli`) to render diagrams as images. Scanners: `bash scripts/install-tools.sh` installs them into `~/.code-scan`.
