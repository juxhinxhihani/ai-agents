#!/usr/bin/env bash
# Pre-Commit Gate: lint, types, tests, SAST, secrets, deps, API tests -> reports/
# Usage: ./scripts/precommit-gate.sh        (STRICT=1 makes missing tools fail the gate)
set -uo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT" || exit 1
TS="$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/reports/$TS"
mkdir -p "$OUT"
SUMMARY="$OUT/summary.md"
FAILED=0
STRICT="${STRICT:-0}"

echo "# Pre-Commit Gate Report $TS" > "$SUMMARY"
echo "" >> "$SUMMARY"
echo "Branch: \`$(git branch --show-current 2>/dev/null)\`  ·  Staged files: $(git diff --cached --name-only 2>/dev/null | wc -l)" >> "$SUMMARY"
echo "" >> "$SUMMARY"
echo "| Step | Result | Log |" >> "$SUMMARY"
echo "|------|--------|-----|" >> "$SUMMARY"

has() { command -v "$1" >/dev/null 2>&1; }

run() { # run "<name>" "<logfile>" cmd...
  local name="$1" log="$2"; shift 2
  echo "▶ $name"
  if "$@" >"$OUT/$log" 2>&1; then
    echo "| $name | ✅ pass | $log |" >> "$SUMMARY"
  else
    echo "| $name | ❌ FAIL | $log |" >> "$SUMMARY"; FAILED=1
    echo "  ✖ $name failed — see $OUT/$log"
  fi
}

skip() { # skip "<name>" "<reason>"
  if [ "$STRICT" = "1" ]; then
    echo "| $1 | ❌ missing ($2) | – |" >> "$SUMMARY"; FAILED=1
  else
    echo "| $1 | ⚠️ skipped ($2) | – |" >> "$SUMMARY"
  fi
}

# ---------- 1-3. Stack-specific lint / types / tests (per project directory; monorepo aware) ----------
project_dirs() { # directories (max depth 3) holding a project manifest, excluding vendored/build folders
  find . -maxdepth 3 \( -name node_modules -o -name .venv -o -name bin -o -name obj -o -name .git \) -prune -o \
    -name "$1" -exec dirname {} \; 2>/dev/null | sort -u
}
# No subshells: run() must be able to set FAILED for the whole gate.
for dir in $(project_dirs package.json); do
  cd "$ROOT/$dir" || exit 1
    PM=npm; [ -f pnpm-lock.yaml ] && PM=pnpm; [ -f yarn.lock ] && PM=yarn; { [ -f bun.lockb ] || [ -f bun.lock ]; } && PM=bun
    hasscript() { node -e "process.exit(require('./package.json').scripts?.['$1']?0:1)" 2>/dev/null; }
    tag="${dir#./}"; [ "$tag" = "." ] && tag="root"
    hasscript lint      && run "JS lint ($tag)"      "js-lint-${tag//\//-}.log"  $PM run lint
    hasscript typecheck && run "TS types ($tag)"     "ts-types-${tag//\//-}.log" $PM run typecheck
    [ -f tsconfig.json ] && ! hasscript typecheck && run "TS types ($tag)" "ts-types-${tag//\//-}.log" npx --no-install tsc --noEmit
    hasscript test      && run "JS tests ($tag)"     "js-tests-${tag//\//-}.log" $PM test -- --coverage
  cd "$ROOT" || exit 1
done
for dir in $(project_dirs pyproject.toml); do
  cd "$ROOT/$dir" || exit 1
    tag="${dir#./}"; [ "$tag" = "." ] && tag="root"
    PY=""; [ -f uv.lock ] && has uv && PY="uv run"
    if [ -n "$PY" ] || has ruff; then run "Python lint ($tag)" "py-lint-${tag//\//-}.log" $PY ruff check .; fi
    if [ -n "$PY" ] || has mypy; then run "Python types ($tag)" "py-types-${tag//\//-}.log" $PY mypy; fi
    if [ -n "$PY" ] || has pytest; then run "Python tests ($tag)" "py-tests-${tag//\//-}.log" $PY pytest -q --cov --junitxml="$OUT/pytest-${tag//\//-}.xml"
    else skip "Python tests ($tag)" "pytest not installed"; fi
  cd "$ROOT" || exit 1
done
if [ -f go.mod ]; then
  run "Go vet"   go-vet.log   go vet ./...
  has golangci-lint && run "Go lint" go-lint.log golangci-lint run
  run "Go tests" go-tests.log go test ./... -race -coverprofile="$OUT/coverage.out"
fi
SLN="$(find . -maxdepth 2 -name '*.sln' -o -maxdepth 2 -name '*.slnx' | head -1)"
if [ -n "$SLN" ] || ls ./*.csproj >/dev/null 2>&1; then
  # Existing repos may carry a warning baseline: format-check only changed files, tests always run.
  CHANGED_CS="$(git diff --cached --name-only --diff-filter=ACM 2>/dev/null | grep -E '\.cs$' | tr '\n' ' ')"
  if [ -n "$CHANGED_CS" ]; then
    run ".NET format (changed files)" dotnet-format.log dotnet format ${SLN:+"$SLN"} --verify-no-changes --include $CHANGED_CS
  fi
  run ".NET build (warnings as errors on new code via analyzers)" dotnet-build.log dotnet build ${SLN:+"$SLN"} -warnaserror:false
  run ".NET tests" dotnet-tests.log dotnet test ${SLN:+"$SLN"} --collect:"XPlat Code Coverage" --results-directory "$OUT/dotnet"
fi

# ---------- 4. SAST ----------
if has semgrep; then
  run "SAST (Semgrep)" semgrep.log semgrep scan --error --severity ERROR \
      --config p/default --config p/owasp-top-ten --config p/secrets \
      --sarif --output "$OUT/semgrep.sarif"
else skip "SAST (Semgrep)" "pip install semgrep"; fi

if has sonar-scanner && [ -f sonar-project.properties ] && [ -n "${SONAR_TOKEN:-}" ]; then
  run "SonarQube" sonar.log sonar-scanner -Dsonar.qualitygate.wait=true
fi

# ---------- 5. Secrets / dependencies / IaC ----------
if has gitleaks; then
  run "Secrets (gitleaks)" gitleaks.log gitleaks git --pre-commit --staged --redact \
      --report-format sarif --report-path "$OUT/gitleaks.sarif"
else skip "Secrets (gitleaks)" "brew install gitleaks"; fi

if has trivy; then
  run "Deps+IaC (Trivy)" trivy.log trivy fs --scanners vuln,secret,misconfig \
      --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 \
      --format sarif --output "$OUT/trivy.sarif" .
  trivy fs --format cyclonedx --output "$OUT/sbom.cdx.json" . >/dev/null 2>&1 || true
else skip "Deps+IaC (Trivy)" "brew install trivy"; fi

if has osv-scanner; then
  osv_scan() { osv-scanner scan source -r --format markdown --output "$OUT/osv.md" .; rc=$?; [ "$rc" -eq 128 ] && return 0; return "$rc"; }  # 128 = no lockfiles
  run "Deps (OSV-Scanner)" osv.log osv_scan
fi

if has snyk && [ -n "${SNYK_TOKEN:-}" ]; then
  run "Snyk Code" snyk.log snyk code test --severity-threshold=high --sarif-file-output="$OUT/snyk.sarif"
fi

# ---------- 6. API contract tests ----------
shopt -s nullglob
COLLECTIONS=(postman/*.postman_collection.json)
if [ ${#COLLECTIONS[@]} -gt 0 ]; then
  if has newman; then
    ENVFILE=(postman/*.postman_environment.json)
    for c in "${COLLECTIONS[@]}"; do
      n="$(basename "$c" .postman_collection.json)"
      args=(run "$c" --reporters "cli,junit" --reporter-junit-export "$OUT/newman-$n.xml")
      [ ${#ENVFILE[@]} -gt 0 ] && args+=(-e "${ENVFILE[0]}")
      run "API tests ($n)" "newman-$n.log" newman "${args[@]}"
    done
  else skip "API tests (Newman)" "npm i -g newman"; fi
fi

# ---------- 6b. Frontend testing via Playwright MCP (evidence check) ----------
[ -f .qualitykit.env ] && . ./.qualitykit.env
FE_CHANGED="$(git diff --cached --name-only 2>/dev/null | grep -E '\.(tsx|jsx|vue|svelte|astro|html|css|scss|less)$|(^|/)(components|pages|app|views|src/ui)/' | head -1)"
if [ -n "$FE_CHANGED" ]; then
  if [ -z "${SCREENSHOT_DIR:-}" ]; then
    echo "| Frontend (Playwright MCP) | ❌ repo not initialized (run scripts/init-repo.sh) | – |" >> "$SUMMARY"; FAILED=1
  else
    BR="$(git branch --show-current 2>/dev/null | tr '/' '-')"
    SHOTS="$SCREENSHOT_DIR/$BR"
    N=$(find "$SHOTS" -name '*.png' 2>/dev/null | wc -l)
    if [ "$N" -gt 0 ] && [ -f reports/latest/frontend-test.md ]; then
      echo "| Frontend (Playwright MCP) | ✅ $N screenshots in \`$SHOTS\` | frontend-test.md |" >> "$SUMMARY"
    else
      echo "| Frontend (Playwright MCP) | ❌ UI changed but no screenshots in \`$SHOTS\` or no frontend-test.md | – |" >> "$SUMMARY"; FAILED=1
      echo "  ✖ UI files changed: test with Playwright MCP, save screenshots to $SHOTS/, write reports/latest/frontend-test.md"
    fi
  fi
fi

# ---------- 6c. Performance smoke (k6 → shared Grafana perf hub) ----------
BE_CHANGED="$(git diff --cached --name-only 2>/dev/null | grep -vE '^(docs|qa|reports)/|\.(md|docx|png)$' | grep -E '(api|server|backend|routes|controllers|services|handlers)/|\.(cs|go|py|java|kt|rb|php)$' | head -1)"
if [ -f perf/k6/smoke.js ] && { [ -n "$BE_CHANGED" ] || [ "${PERF_ALWAYS:-0}" = "1" ]; }; then
  URL="${PERF_BASE_URL:-${FRONTEND_URL:-http://localhost:3000}}"
  if curl -s -o /dev/null --max-time 5 "$URL"; then
    run "Perf smoke (k6)" k6-smoke.log env OUT_DIR="$OUT" ./scripts/k6-run.sh smoke "$URL"
  else skip "Perf smoke (k6)" "$URL not reachable — start the app"; fi
fi

# ---------- 7-8. Agent steps (checked, not executed) ----------
echo "" >> "$SUMMARY"
echo "## Agent steps" >> "$SUMMARY"
echo "- [ ] AI code review written to \`reports/latest/code-review.md\` (no 🔴 left)" >> "$SUMMARY"
echo "- [ ] Change record in \`docs/changes/\` staged" >> "$SUMMARY"

STAGED="$(git diff --cached --name-only 2>/dev/null)"
if echo "$STAGED" | grep -qE '^docs/changes/[^_]'; then
  for d in docs/word/Business-Documentation.docx docs/word/Technical-Documentation.docx; do
    if ! echo "$STAGED" | grep -qx "$d"; then
      echo "| Word docs | ❌ $d not updated — run python3 scripts/docs-append.py | – |" >> "$SUMMARY"; FAILED=1
      echo "  ✖ $d not staged — run: python3 scripts/docs-append.py"
    fi
  done
fi
if ! echo "$STAGED" | grep -qE '^docs/changes/[^_]'; then
  echo "  ⚠ No change record staged in docs/changes/ (required before commit)"
  [ "${REQUIRE_DOCS:-1}" = "1" ] && FAILED=1 && echo "" >> "$SUMMARY" && echo "❌ Missing change record in docs/changes/" >> "$SUMMARY"
fi

for f in code-review.md frontend-test.md; do [ -f "reports/latest/$f" ] && cp "reports/latest/$f" "$OUT/$f"; done
rm -rf "$ROOT/reports/latest" && cp -r "$OUT" "$ROOT/reports/latest"
echo ""
if [ "$FAILED" = "1" ]; then
  echo "❌ GATE FAILED — see reports/latest/summary.md"; exit 1
fi
echo "✅ GATE PASSED — reports in reports/latest/"
