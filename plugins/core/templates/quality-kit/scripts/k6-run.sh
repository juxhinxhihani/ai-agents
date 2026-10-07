#!/usr/bin/env bash
# Run a k6 script and push results to the shared Grafana perf hub (if configured).
#   ./scripts/k6-run.sh smoke        # perf/k6/smoke.js
#   ./scripts/k6-run.sh load https://staging.example.com
# Secrets (env, never committed): K6_HUB_USER, K6_HUB_PASSWORD
set -uo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"; cd "$ROOT" || exit 1
[ -f .qualitykit.env ] && . ./.qualitykit.env
NAME="${1:-smoke}"; SCRIPT="perf/k6/$NAME.js"
[ -f "$SCRIPT" ] || { echo "✖ $SCRIPT not found"; exit 1; }
export BASE_URL="${2:-${PERF_BASE_URL:-${FRONTEND_URL:-http://localhost:3000}}}"
export PROJECT="${PROJECT_NAME:-$(basename "$ROOT")}"
BR="$(git branch --show-current 2>/dev/null | tr '/' '-')"
TESTID="$PROJECT-$NAME-${BR:-nobranch}-$(date +%Y%m%d-%H%M%S)"
export K6_NO_USAGE_REPORT=true
OUT="${OUT_DIR:-reports/latest}"; mkdir -p "$OUT"

if command -v k6 >/dev/null; then K6=(k6)
elif command -v docker >/dev/null; then K6=(docker run --rm -i --network host -v "$ROOT:/work" -w /work \
  -e BASE_URL -e PROJECT -e K6_PROMETHEUS_RW_SERVER_URL -e K6_PROMETHEUS_RW_USERNAME -e K6_PROMETHEUS_RW_PASSWORD \
  -e K6_PROMETHEUS_RW_TREND_STATS grafana/k6)
else echo "✖ k6 not installed (brew install k6 / see k6.io) and no docker"; exit 1; fi

ARGS=(run --tag "testid=$TESTID" --tag "project=$PROJECT" --summary-export "$OUT/k6-$NAME.json")
if [ -n "${K6_HUB_URL:-}" ] && [ -n "${K6_HUB_PASSWORD:-}" ]; then
  export K6_PROMETHEUS_RW_SERVER_URL="${K6_HUB_URL%/}/api/v1/write"
  export K6_PROMETHEUS_RW_USERNAME="${K6_HUB_USER:-k6}" K6_PROMETHEUS_RW_PASSWORD="$K6_HUB_PASSWORD"
  export K6_PROMETHEUS_RW_TREND_STATS="p(95),p(99),avg,max"
  ARGS+=(-o experimental-prometheus-rw)
  echo "ℹ Pushing to perf hub as project=$PROJECT testid=$TESTID"
else
  echo "ℹ K6_HUB_URL/K6_HUB_PASSWORD not set — results stay local"
fi
"${K6[@]}" "${ARGS[@]}" "$SCRIPT" 2>&1 | tee "$OUT/k6-$NAME.log"
RC=${PIPESTATUS[0]}
{ echo "project=$PROJECT testid=$TESTID base_url=$BASE_URL exit=$RC"
  [ -n "${GRAFANA_PERF_URL:-}" ] && echo "dashboard: ${GRAFANA_PERF_URL%/}/d/k6-all-projects?var-project=$PROJECT&var-testid=$TESTID"
} > "$OUT/k6-$NAME.meta"
exit $RC
