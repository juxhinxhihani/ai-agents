#!/usr/bin/env bash
# Prove a backup restores: decrypt the newest dump into a throwaway PostgreSQL container and count rows.
# Usage: restore-test.sh <age-identity-file> [backups-dir] [backup-image]
set -euo pipefail
KEY="${1:?path to the age private key (identity) file}"
DIR="${2:-/opt/agent-hub/data/backups}"
IMAGE="${3:-ghcr.io/juxhinxhihani/agent-hub-backup:${HUB_TAG:-latest}}"
DB="$(ls -1t "$DIR"/daily/db-*.dump.age | head -1)"
NAME="ah-restore-test-$$"
echo "Restoring $DB into a throwaway container ($NAME)"
docker run -d --name "$NAME" -e POSTGRES_PASSWORD=restore -e POSTGRES_DB=agent_hub postgres:18.6-alpine >/dev/null
trap 'docker rm -f "$NAME" >/dev/null' EXIT
for _ in $(seq 1 60); do
  docker exec "$NAME" pg_isready -U postgres >/dev/null 2>&1 && break
  [ "$(docker inspect -f '{{.State.Running}}' "$NAME")" = true ] || { docker logs "$NAME" | tail -5; echo "PostgreSQL failed to start" >&2; exit 1; }
  sleep 1
done
sleep 2
docker run --rm --network "container:$NAME" -e PGHOST=127.0.0.1 -e PGUSER=postgres -e PGPASSWORD=restore -e PGDATABASE=agent_hub \
  -v "$(cd "$(dirname "$KEY")" && pwd)/$(basename "$KEY"):/key:ro" -v "$DIR:/backups:ro" "$IMAGE" restore.sh /key "/backups/daily/$(basename "$DB")"
docker exec "$NAME" psql -U postgres -d agent_hub -At -c \
  "SELECT 'users=' || (SELECT count(*) FROM users) || ' catalogs=' || (SELECT count(*) FROM catalogs) || ' plugin_versions=' || (SELECT count(*) FROM plugin_versions) || ' audit_events=' || (SELECT count(*) FROM audit_events) || ' alembic=' || (SELECT version_num FROM alembic_version)"
echo "Restore test passed"
