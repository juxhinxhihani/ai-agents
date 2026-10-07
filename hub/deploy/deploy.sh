#!/usr/bin/env bash
# Deploy a hub version on the VPS with automatic rollback. Run as the deploy user:
#   /opt/agent-hub/deploy/deploy.sh v1.2.0
set -euo pipefail
TAG="${1:?usage: deploy.sh <tag>}"
cd /opt/agent-hub/deploy
ENV=/opt/agent-hub/.env
PREV="$(grep '^HUB_TAG=' "$ENV" | cut -d= -f2)"
PORT="$(grep '^HUB_PORT=' "$ENV" | cut -d= -f2)"; PORT="${PORT:-8100}"
DOMAIN="$(grep '^HUB_DOMAIN=' "$ENV" | cut -d= -f2)"
compose() { docker compose --env-file "$ENV" "$@"; }
set_tag() { sed -i "s/^HUB_TAG=.*/HUB_TAG=$1/" "$ENV"; }
ready() {
  for _ in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:$PORT/ready" | grep -q '"status":"\(ok\|degraded\)"' \
      && curl -fsS "https://$DOMAIN/health" >/dev/null; then return 0; fi
    sleep 2
  done
  return 1
}
echo "Deploying $TAG (previous: ${PREV:-none})"
set_tag "$TAG"
compose pull hub migrate scheduler backup
compose up -d postgres
compose run --rm migrate
compose up -d hub scheduler backup
if ready; then
  echo "Deployed $TAG"
  docker image prune -f >/dev/null
  exit 0
fi
echo "Readiness failed for $TAG; rolling back to ${PREV:-<none>}" >&2
compose logs --tail 50 hub >&2 || true
if [ -n "$PREV" ]; then
  set_tag "$PREV"
  compose up -d hub scheduler backup
  ready && echo "Rolled back to $PREV" >&2
fi
exit 1
