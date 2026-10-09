#!/usr/bin/env bash
# Run every available external scanner against TARGET, write raw output to OUT.
# Missing tools are skipped and recorded in OUT/tools-status.txt. Never fails the run.
# Usage: run-tools.sh <target> <out_dir>
set -u
export PATH="${CODE_SCAN_HOME:-$HOME/.code-scan}/bin:$PATH"
TARGET="${1:-.}"
OUT="${2:-./code-scan-report/raw}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)" # absolute, the script cd's into TARGET below
STATUS="$OUT/tools-status.txt"
# Dirs no scanner should read: deps, build output, and earlier reports. Extend with CODE_SCAN_SKIP="model docs".
SKIP_DIRS="node_modules vendor dist build bin obj .git code-scan-report ${CODE_SCAN_SKIP:-}"
SEMGREP_EXCLUDE=(); TRIVY_SKIP=()
for d in $SKIP_DIRS; do SEMGREP_EXCLUDE+=(--exclude "$d"); TRIVY_SKIP+=(--skip-dirs "**/$d"); done
: > "$STATUS"

have() { command -v "$1" >/dev/null 2>&1; }
note() { echo "$1" >> "$STATUS"; }
run() { # name, outfile, cmd...
  local name="$1" file="$2"; shift 2
  note "RAN     $name"
  "$@" > "$OUT/$file" 2> "$OUT/$file.err" || true
}

cd "$TARGET" || { echo "bad target: $TARGET" >&2; exit 1; }

# --- SAST ---
if have semgrep; then run semgrep semgrep.json semgrep scan --config auto --json --quiet "${SEMGREP_EXCLUDE[@]}" .
else note "MISSING semgrep   (pip install semgrep)"; fi

# --- Secrets ---
# Reports are written straight to a file (/dev/stdout is not writable in sandboxed shells) and always
# redacted so no full secret value lands on disk. Working tree and git history are scanned separately.
if have gitleaks; then
  # gitleaks has no exclude flag: skip SKIP_DIRS in the working-tree scan through a generated config,
  # unless the repo ships its own. History stays unfiltered so committed build output still counts.
  GL_TREE_CFG=()
  if [ ! -f .gitleaks.toml ]; then
    { echo '[extend]'; echo 'useDefault = true'; echo '[allowlist]'; printf 'paths = ['
      for d in $SKIP_DIRS; do printf "'''(^|/)%s/''', " "${d//./\\.}"; done; echo ']'; } > "$OUT/gitleaks-tree.toml"
    GL_TREE_CFG=(--config "$OUT/gitleaks-tree.toml")
  fi
  if gitleaks dir --help >/dev/null 2>&1; then # gitleaks >= 8.19
    run gitleaks gitleaks.log gitleaks dir . ${GL_TREE_CFG[@]+"${GL_TREE_CFG[@]}"} --no-banner --redact --report-format json --report-path "$OUT/gitleaks.json"
    [ -d .git ] && run gitleaks-history gitleaks-history.log gitleaks git . --no-banner --redact --report-format json --report-path "$OUT/gitleaks-history.json"
  else
    run gitleaks gitleaks.log gitleaks detect --no-git ${GL_TREE_CFG[@]+"${GL_TREE_CFG[@]}"} --no-banner --redact --source . --report-format json --report-path "$OUT/gitleaks.json"
    [ -d .git ] && run gitleaks-history gitleaks-history.log gitleaks detect --no-banner --redact --source . --report-format json --report-path "$OUT/gitleaks-history.json"
  fi
else note "MISSING gitleaks  (https://github.com/gitleaks/gitleaks)"; fi
if have trufflehog; then run trufflehog trufflehog.json trufflehog filesystem . --json --no-update
else note "MISSING trufflehog (optional)"; fi

# --- Dependencies / SCA ---
[ -f package-lock.json ] || [ -f package.json ] && { have npm && run npm-audit npm-audit.json npm audit --json || note "MISSING npm"; }
[ -f pnpm-lock.yaml ] && { have pnpm && run pnpm-audit pnpm-audit.json pnpm audit --json; }
[ -f yarn.lock ] && { have yarn && run yarn-audit yarn-audit.json yarn audit --json; }
if [ -f requirements.txt ] || [ -f pyproject.toml ] || [ -f Pipfile.lock ]; then
  have pip-audit && run pip-audit pip-audit.json pip-audit -f json || note "MISSING pip-audit (pip install pip-audit)"
fi
[ -f go.mod ] && { have govulncheck && run govulncheck govulncheck.json govulncheck -json ./... || note "MISSING govulncheck"; }
[ -f Cargo.lock ] && { have cargo-audit && run cargo-audit cargo-audit.json cargo audit --json || note "MISSING cargo-audit"; }
# .NET solutions often live in a subfolder: prefer solutions, fall back to projects, up to 4 levels deep.
DOTNET_FIND=(-maxdepth 4 -not -path '*/bin/*' -not -path '*/obj/*' -not -path '*/node_modules/*')
DOTNET_TARGETS="$(find . "${DOTNET_FIND[@]}" \( -name '*.sln' -o -name '*.slnx' \) | sort)"
[ -z "$DOTNET_TARGETS" ] && DOTNET_TARGETS="$(find . "${DOTNET_FIND[@]}" -name '*.csproj' | sort)"
if [ -n "$DOTNET_TARGETS" ]; then
  if have dotnet; then
    note "RAN     dotnet-vuln ($(echo "$DOTNET_TARGETS" | wc -l | tr -d ' ') targets; needs a prior restore)"
    : > "$OUT/dotnet-vuln.txt"; : > "$OUT/dotnet-vuln.txt.err"
    while IFS= read -r t; do
      { echo "## $t"; dotnet list "$t" package --vulnerable --include-transitive; } >> "$OUT/dotnet-vuln.txt" 2>> "$OUT/dotnet-vuln.txt.err" || true
    done <<< "$DOTNET_TARGETS"
  else note "MISSING dotnet   (https://dotnet.microsoft.com/download)"; fi
fi
[ -f Gemfile.lock ] && { have bundle-audit && run bundle-audit bundle-audit.txt bundle-audit check || note "MISSING bundler-audit"; }
if have osv-scanner; then run osv-scanner osv.json osv-scanner --format json -r .
else note "MISSING osv-scanner (optional, multi-ecosystem)"; fi

# --- Config / IaC / containers / FS ---
if have trivy; then run trivy trivy.json trivy fs --scanners vuln,secret,misconfig --format json "${TRIVY_SKIP[@]}" .
else note "MISSING trivy    (optional, vuln+misconfig+secret)"; fi
if have checkov; then run checkov checkov.json checkov -d . -o json --quiet
else note "MISSING checkov  (optional, IaC)"; fi
if have hadolint; then
  find . -name 'Dockerfile*' -not -path '*/node_modules/*' -print0 | xargs -0 -r -n1 hadolint -f json > "$OUT/hadolint.json" 2>/dev/null || true
  note "RAN     hadolint"
fi

# --- Language linters with security rules ---
if have bandit && { [ -f requirements.txt ] || [ -f pyproject.toml ] || find . -name '*.py' -not -path '*/node_modules/*' | head -1 | grep -q .; }; then
  run bandit bandit.json bandit -r . -f json -q
fi
have gosec && [ -f go.mod ] && run gosec gosec.json gosec -fmt json ./...
have brakeman && [ -f Gemfile ] && run brakeman brakeman.json brakeman -f json -q

# machine-readable coverage for the report
python3 - "$STATUS" "$OUT/tools-status.json" <<'PY'
import sys, json
rows = [l.split(None, 2) for l in open(sys.argv[1]).read().splitlines() if l.strip()]
json.dump([{"status": r[0], "tool": r[1], "hint": r[2] if len(r) > 2 else ""} for r in rows], open(sys.argv[2], "w"), indent=2)
PY
echo "Tool status:"; cat "$STATUS"
