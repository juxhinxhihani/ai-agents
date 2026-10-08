#!/usr/bin/env bash
# Build the hub and backup images from this checkout and (re)start the stack on this host.
# Usage (as root, from the repo): hub/deploy/deploy-local.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP=/opt/agent-hub
ENV="$APP/.env"
[ -f "$ENV" ] || { echo "$ENV missing; run hub/deploy/init-env.sh first" >&2; exit 1; }
compose() { docker compose --env-file "$ENV" -f "$APP/docker-compose.yml" -f "$APP/docker-compose.local.yml" "$@"; }
cp "$ROOT/hub/deploy/docker-compose.yml" "$APP/docker-compose.yml"
cp "$ROOT/hub/deploy/docker-compose.local.yml" "$APP/docker-compose.local.yml"
docker build -t agent-hub:local "$ROOT/hub"
docker build -t agent-hub-backup:local "$ROOT/hub/deploy/backup"
compose up -d postgres
compose run --rm migrate
compose up -d --force-recreate hub scheduler backup
PORT="$(grep '^HUB_PORT=' "$ENV" | cut -d= -f2)"
for _ in $(seq 1 30); do
  curl -fsS "http://127.0.0.1:${PORT:-8100}/ready" && { echo; echo "deployed"; exit 0; }
  sleep 2
done
echo "hub not ready" >&2; compose logs --tail 50 hub >&2; exit 1
