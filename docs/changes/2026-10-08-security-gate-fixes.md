# Change Record - Security gate: scanner crash detection and working-tree secret scan

| Field | Value |
|-------|-------|
| Date | 2026-10-08 |
| Branch | main (direct pushes, requested by the owner) |
| Ticket / Story | Correction to the change record "Search, status, usage, version diff ... pre-deploy security gate" |
| Type | fix |
| Risk | low |
| Reports | `reports/security/<timestamp>/summary.md` |

## 1. Business context (why)
- As the person deploying, I want the security gate to fail when a scanner cannot run, so that a crashed scan is never read as a pass.
- Acceptance criteria:
  ```gherkin
  Given a file with a hard-coded token and an unsafe shell call in hub/agent_hub
  When I run scripts/security-scan.sh
  Then gitleaks-files, semgrep and bandit fail and the script exits 1

  Given a clean checkout
  When I run scripts/security-scan.sh --image agent-hub:local
  Then all 10 scans pass
  ```

## 2. Technical summary (what & how)
- Correction: the earlier record counts 9 scans. The gate now runs 10 (a new `gitleaks-files` scan covers uncommitted files).
- Finding: bandit 1.8.6 crashed on Python 3.14 and still exited 0, so it had checked nothing. The script now uses the versions pinned in `hub/pyproject.toml` (bandit 1.9.4, pip-audit 2.10.1) and treats "Exception occurred when executing tests" or a Python traceback in any scanner log as a failure.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Semgrep / SonarQube | pass on the clean tree; fails on the planted file |
| gitleaks / Trivy / OSV | pass on the clean tree; gitleaks-files fails on the planted token |
| Negative test | planted a fake GitHub token and `subprocess.call(shell=True)`: blocked by gitleaks-files, semgrep and bandit; the file was removed afterwards |

## 4. Security & privacy
- Removes a false sense of security (a scanner that silently did nothing). No new data handled.

## 5. Observability
- Scanner failures are visible in `reports/security/<timestamp>/summary.md` .

## 6. Rollout & rollback
- Script-only change. Roll back by reverting the commit.

## 7. Follow-ups / ADRs
- Pin scanner images by digest once a refresh process exists.
