---
name: "fullstack-quality-gate"
description: "Use before any commit, push or PR in a full-stack repo: docs-first via Context7, lint/types/tests, Semgrep/gitleaks/Trivy/OSV scans, Newman API tests, k6 smoke, AI code review and reports."
---

# Full-Stack Quality Gate

No commit happens until every step below passes and its reports exist. Never use `--no-verify`.
If the repo has `scripts/precommit-gate.sh` (quality kit), run it. It does steps 2–6 and writes `reports/<timestamp>/` and `reports/latest/`. If it does not, install it from `${CLAUDE_PLUGIN_ROOT}/templates/quality-kit/` (skill repo-bootstrap) or run the commands below yourself and write the same reports.

**Stack-aware:** run each step in every project folder, not only the repo root (monorepos: `hub/pyproject.toml`, `web/package.json`, `src/*.sln`). Python projects with `uv.lock` run tools through `uv run`. .NET repos with an existing warning baseline gate only changed files (`dotnet format --include <changed .cs>`) and new warnings; tests always run. Researched toolbox and sources: `references/tooling.md`.

## 1. Docs first (before writing code)
- Find every framework or library the task touches and its exact version (package.json, pyproject.toml, go.mod, *.csproj, lockfiles).
- Fetch current docs with the **Context7 MCP** (`resolve-library-id` → `get-library-docs`). Fall back to official docs sites, not blogs.
- Never rely on memory for APIs, config keys or CLI flags. List the doc sources you used in the change record.
- If Context7 is missing, add it: `claude mcp add context7 -- npx -y @upstash/context7-mcp` (Codex: `codex mcp add context7 -- npx -y @upstash/context7-mcp`).

## 2. Lint, format, types (fail on any error)
- JS/TS: `npm run lint`, `npx tsc --noEmit`
- Python: `ruff check .`, `mypy .`
- Go: `go vet ./...`, `golangci-lint run`
- .NET: `dotnet format --verify-no-changes`

## 3. Tests (fail on any failure)
- Unit tests for logic (aim for ≥80% line coverage on changed files). Integration tests for DB/API boundaries (Testcontainers where possible).
- `npm test -- --coverage` · `pytest --cov --junitxml=reports/latest/pytest.xml` · `go test ./... -race -cover` · `dotnet test --collect:"XPlat Code Coverage"`
- UI changes also need the **frontend-playwright-testing** skill.

## 4. Code scanning
| Check | Command | Fails when |
|---|---|---|
| SAST | `semgrep scan --error --severity ERROR --config p/default --config p/owasp-top-ten --config p/secrets --sarif --output reports/latest/semgrep.sarif` | ERROR finding |
| Secrets | `gitleaks git --pre-commit --staged --redact` | any secret |
| Deps + IaC | `trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 .` | HIGH/CRITICAL with a fix |
| Deps | `osv-scanner scan source -r .` | known vuln |
| SBOM | `trivy fs --format cyclonedx --output reports/latest/sbom.cdx.json .` | – |
| Optional | SonarQube (`sonar-scanner -Dsonar.qualitygate.wait=true`), Snyk (`snyk code test`) | quality gate failed |

Map findings to OWASP Top 10 / ASVS L2 and CWE IDs.

## 5. API contract (Postman)
- Every new or changed endpoint updates `openapi.yaml` and the collection in `postman/`. Use the **Postman MCP**, or run `openapi2postmanv2 -s openapi.yaml -o postman/api.postman_collection.json`.
- Each request needs test scripts (status, schema, key fields).
- Run: `newman run postman/<name>.postman_collection.json -e postman/<env>.postman_environment.json --reporters cli,junit --reporter-junit-export reports/latest/newman.xml`

## 6. Performance smoke (k6 → shared Grafana perf hub)
Run this when backend or API code changed and `perf/k6/smoke.js` exists.
- Use `./scripts/k6-run.sh smoke [url]` if present. Otherwise run `k6 run --tag project=$PROJECT_NAME --tag testid=<project>-smoke-<branch>-<ts> --summary-export reports/latest/k6-smoke.json perf/k6/smoke.js`
- If `K6_HUB_URL` and `K6_HUB_PASSWORD` are set, push the results: `K6_PROMETHEUS_RW_SERVER_URL=$K6_HUB_URL/api/v1/write K6_PROMETHEUS_RW_USERNAME=$K6_HUB_USER K6_PROMETHEUS_RW_PASSWORD=$K6_HUB_PASSWORD K6_PROMETHEUS_RW_TREND_STATS="p(95),p(99),avg,max" k6 run -o experimental-prometheus-rw ...`
- Default SLO thresholds: `http_req_failed rate<0.01`, `http_req_duration p(95)<500 p(99)<1500`, `checks rate>0.99`.
- New endpoints go into `smoke.js` with `check()` and a `name` tag. Hot paths also go into `load.js`. Load tests run against staging only, never production.
- Use the **Grafana MCP** to compare with the previous run (`k6_http_req_duration_p95{project="..."}`). A p95 regression of more than 20% is a blocker unless justified.
- If k6 is missing, install it (`brew install k6`, `winget install k6`) or use `docker run --rm -i grafana/k6`.

## 7. AI code review
Review `git diff --staged` and write `reports/latest/code-review.md`:
- Correctness and edge cases · Security (OWASP: injection, authz, secrets, SSRF, XSS) · Performance (N+1, unbounded loops, missing indexes)
- Error handling and structured logging (JSON, trace_id, no PII/secrets) · Test quality · Naming and readability · Breaking changes and migrations · Docs updated
- Classify each finding as 🔴 blocker, 🟠 should-fix or 🟢 nit. Fix every 🔴 and rerun the gate.
- Use `/code-review` or `/review` plus `/security-review` in Claude Code, or `/review` in Codex, when available.

## 8. Report and document
- Write `reports/latest/summary.md`: a table with step | result (✅/❌/⚠️ skipped) | log file.
- Then run the **business-tech-docs-word** skill to write the change record and append it to the Word docs.
- After the change is merged, run `/code-scan:scan` (code-scan plugin). It updates the two Word documents in `<api-project>/docs/` (Security Scan Findings and Project Documentation) and adds a version-history row to each. Skip with a note if the plugin is not installed.

## 9. Commit rules
- Follow the **git-branch-commit-conventions** skill (single source of truth for git rules).
- Branch: `type/short-description` (≤5 words), type ∈ feat, fix, docs, chore, refactor, test, hotfix.
- Message: Conventional Commits, imperative, 10–15 words ideal and **20 max**, no trailing period, no markdown, e.g. `feat(api): add order export endpoint for monthly finance reporting`.
- **No Co-Authored-By or other trailers, no AI watermarks** in commits or PRs.
- Commit the code, tests, change record and Word docs together, only after every step is green.

## Missing tools
Install what's missing rather than skipping it silently: `pipx install semgrep`, `brew install gitleaks trivy osv-scanner k6`, `npm i -g newman openapi-to-postmanv2`. If you can't install something, mark it ⚠️ skipped in summary.md and tell the user.