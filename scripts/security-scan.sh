#!/usr/bin/env bash
# Security gate: secrets, SAST, dependencies, container image, Dockerfiles, shell scripts. Needs only Docker.
# Usage: scripts/security-scan.sh [--image agent-hub:local] [--dast https://host]
# Writes reports to reports/security/<UTC timestamp>/ and exits 1 when any blocking scan fails.
# Blocking: gitleaks, bandit (medium+), semgrep, pip-audit, trivy HIGH/CRITICAL (fixed), hadolint errors, shellcheck errors.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE=""; DAST=""
while [ $# -gt 0 ]; do
  case "$1" in --image) IMAGE="$2"; shift 2 ;; --dast) DAST="$2"; shift 2 ;; *) echo "unknown option $1" >&2; exit 2 ;; esac
done
OUT="$ROOT/reports/security/$(date -u +%Y%m%dT%H%M%SZ)"; mkdir -p "$OUT"
FAILED=()
SUMMARY="$OUT/summary.md"
printf '# Security scan %s\n\ncommit: %s\n\n| Scan | Result |\n|---|---|\n' "$(date -u +%FT%TZ)" "$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo n/a)" > "$SUMMARY"

run() { # name, blocking(1|0), command...
  local name="$1" blocking="$2"; shift 2
  echo "== $name"
  if "$@" > "$OUT/$name.log" 2>&1 && ! grep -qE "Exception occurred when executing tests|Traceback \(most recent" "$OUT/$name.log"; then
    echo "| $name | pass |" >> "$SUMMARY"; echo "   pass"
  else
    local mark="warn"; [ "$blocking" = 1 ] && { mark="FAIL"; FAILED+=("$name"); }
    echo "| $name | $mark (see $name.log) |" >> "$SUMMARY"; echo "   $mark"; tail -15 "$OUT/$name.log" | sed 's/^/   | /'
  fi
}
D() { docker run --rm -v "$ROOT:/src:ro" -w /src "$@"; }

run gitleaks 1 D zricethezav/gitleaks:v8.30.0 detect --source /src --no-banner --redact --exit-code 1
run gitleaks-files 1 D zricethezav/gitleaks:v8.30.0 detect --source /src --no-git --no-banner --redact --exit-code 1
run semgrep 1 D semgrep/semgrep:1.140.0 semgrep scan --config p/python --config p/security-audit --config p/secrets \
  --error --metrics=off --quiet hub/agent_hub hub/cli
run bandit 1 D python:3.14-slim sh -c "pip install -q bandit==1.9.4 && bandit -q -ll -r hub/agent_hub hub/cli hub/gunicorn.conf.py"
python3 - "$ROOT/hub/uv.lock" > "$OUT/requirements.txt" <<'PY'
import sys, tomllib
for p in tomllib.load(open(sys.argv[1], "rb"))["package"]:
    if p.get("source", {}).get("registry"):
        print(f"{p['name']}=={p['version']}")
PY
run pip-audit 1 docker run --rm -v "$OUT/requirements.txt:/r.txt:ro" python:3.14-slim sh -c \
  "pip install -q pip-audit==2.10.1 && pip-audit --strict --disable-pip --no-deps -r /r.txt"
run trivy-fs 1 D aquasec/trivy:0.67.2 fs --quiet --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 --skip-dirs hub/.venv /src/hub
[ -n "$IMAGE" ] && run trivy-image 1 docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.67.2 image --quiet \
  --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 "$IMAGE"
run hadolint 1 D hadolint/hadolint:v2.14.0 hadolint --failure-threshold error hub/Dockerfile hub/deploy/backup/Dockerfile
SH_FILES=(); while IFS= read -r f; do SH_FILES+=("/src/$f"); done < <(git -C "$ROOT" ls-files '*.sh')
run shellcheck 1 D koalaman/shellcheck:v0.11.0 --severity=error ${SH_FILES[@]+"${SH_FILES[@]}"}
run osv-scanner 0 D ghcr.io/google/osv-scanner:v2.2.2 scan source --lockfile=hub/uv.lock
[ -n "$DAST" ] && run zap-baseline 0 docker run --rm ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t "$DAST" -I

echo; cat "$SUMMARY"
if [ ${#FAILED[@]} -gt 0 ]; then echo "BLOCKED by: ${FAILED[*]}  (reports in $OUT)" >&2; exit 1; fi
echo "all blocking scans passed (reports in $OUT)"
