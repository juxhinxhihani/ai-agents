# code-scan

One command for a full repo audit.

```
/code-scan:scan                 # cwd, standard
/code-scan:scan ./api --deep --format both
/code-scan:scan --quick
```

## What it does
1. Recon: stack and attack-surface map.
2. Runs any installed scanners: semgrep, gitleaks, trufflehog, trivy, checkov, hadolint, bandit, gosec, brakeman, npm/pnpm/yarn/pip/cargo/go/dotnet/bundler audit, osv-scanner. Missing ones are reported as coverage gaps.
3. Parallel AI agents: `security-auditor`, `logic-reviewer`, `deps-config-auditor`, then `report-verifier` to cut false positives.
4. Writes `code-scan-report/REPORT.md` (+ `REPORT.html`, `findings.json`).

## Install
```
/plugin marketplace add /root/code-scan-marketplace
/plugin install code-scan@code-scan-marketplace
```

## Recommended tools
`pip install semgrep pip-audit bandit` · gitleaks · trivy · osv-scanner · checkov · hadolint
