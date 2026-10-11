# Changelog

## 0.2.0

- Default output is two Word documents in `<api-project>/docs/`: Security Scan Findings and Project Documentation. Sources and state in `docs/.code-scan/`. Running `/code-scan:scan` again after a change updates both and adds a version-history row.
- New commands: `/code-scan:technical` (deep technical document with diagrams, authentication flow and measured complexity), `/code-scan:findings` (all gaps, errors and problems), `/code-scan:full` (everything incl. Markdown, JSON and raw output).
- Framework basis: every section starts with "Based on <framework>: <how>"; the cover lists all frameworks and their sections. 69 frameworks (`scripts/docx/frameworks.json`), templates per document in `references/frameworks.md`.
- `scripts/docx/build-docx.sh`: Markdown to Word generator (cover, version history, framework table, contents, tables, code, Mermaid diagrams via mmdc).
- `scripts/osint-passive.sh`: passive OSINT (DNS, certificate transparency via crt.sh with Cert Spotter fallback, GitHub visibility, Wayback, Shodan InternetDB) with a review step (`OSINT_HOSTS_ONLY=1`); never contacts the target hosts.
- New agent `technical-writer`.

## 0.1.1

- run-tools.sh: gitleaks writes its report to a file instead of `/dev/stdout` (not writable in sandboxed shells), always uses `--redact`, and scans working tree (`gitleaks.json`) and git history (`gitleaks-history.json`) separately; uses `gitleaks dir`/`git` on 8.19+ and falls back to `detect`.
- run-tools.sh: .NET audit finds `.sln`/`.slnx` (or `.csproj`) up to 4 levels deep and runs per target; before it only checked the repo root and skipped silently.
- run-tools.sh: scanners skip dependency, build and report folders (`CODE_SCAN_SKIP` adds more, e.g. `model docs`); the output dir is made absolute so relative paths work after the `cd` into the target.

## 0.1.0

- First release (created in the hub, exported to this repo in 0.1.1).
