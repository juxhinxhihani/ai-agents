#!/usr/bin/env bash
# Build the hub and backup images from this checkout, scan them, and (re)start the stack on this host.
# Usage (as root, from the repo): hub/deploy/deploy-local.sh
#   SKIP_SCAN=1   skip the security gate (emergencies only; the skip is written to the deployment record)
# Steps: build images -> security gate (blocks on failure) -> migrate -> restart -> readiness check -> deployment record.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP=/opt/agent-hub
ENV="$APP/.env"
[ -f "$ENV" ] || { echo "$ENV missing; run hub/deploy/init-env.sh first" >&2; exit 1; }
compose() { docker compose --env-file "$ENV" -f "$APP/docker-compose.yml" -f "$APP/docker-compose.local.yml" "$@"; }
COMMIT="$(git -C "$ROOT" rev-parse --short HEAD)"
DIRTY=""; [ -n "$(git -C "$ROOT" status --porcelain -- hub plugins scripts)" ] && DIRTY=" (uncommitted changes)"

docker build -t agent-hub:local "$ROOT/hub"
docker build -t agent-hub-backup:local "$ROOT/hub/deploy/backup"

SCAN="skipped (SKIP_SCAN=1)"
if [ "${SKIP_SCAN:-}" != "1" ]; then
  echo "== security gate"
  if "$ROOT/scripts/security-scan.sh" --image agent-hub:local; then SCAN="passed"; else
    echo "Deploy blocked by the security gate. Fix the findings (reports/security/) or rerun with SKIP_SCAN=1." >&2
    exit 1
  fi
fi

cp "$ROOT/hub/deploy/docker-compose.yml" "$APP/docker-compose.yml"
cp "$ROOT/hub/deploy/docker-compose.local.yml" "$APP/docker-compose.local.yml"
compose up -d postgres
compose run --rm migrate
compose up -d --force-recreate hub scheduler backup

PORT="$(grep '^HUB_PORT=' "$ENV" | cut -d= -f2)"
READY=""
for _ in $(seq 1 30); do
  READY="$(curl -fsS "http://127.0.0.1:${PORT:-8100}/ready" 2>/dev/null)" && break
  sleep 2
done
if [ -z "$READY" ]; then echo "hub not ready" >&2; compose logs --tail 50 hub >&2; exit 1; fi
echo "$READY"

# Documentation step: one line per deployment, committed with the next change.
REVISION="$(compose run --rm --no-deps -T hub alembic -c /app/alembic.ini current 2>/dev/null | tail -1 | cut -d' ' -f1)"
RECORD="$ROOT/docs/deployments.md"
[ -f "$RECORD" ] || printf '# Deployments\n\nOne row per deployment to agents.ai.codalhub.com, written by hub/deploy/deploy-local.sh.\n\n| When (UTC) | Commit | Security gate | Migration | Readiness |\n|---|---|---|---|---|\n' > "$RECORD"
STATUS="$(printf '%s' "$READY" | python3 -c 'import json,sys; print(json.load(sys.stdin)["status"])' 2>/dev/null || echo unknown)"
printf '| %s | %s%s | %s | %s | %s |\n' "$(date -u +%Y-%m-%d\ %H:%M)" "$COMMIT" "$DIRTY" "$SCAN" "${REVISION:-n/a}" "$STATUS" >> "$RECORD"
echo "deployed (record: docs/deployments.md)"
