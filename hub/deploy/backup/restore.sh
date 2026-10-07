#!/bin/sh
# Restore a backup into the database pointed to by PG* variables.
# Usage: restore.sh <age-identity-file> <db-*.dump.age> [storage-*.tar.gz.age]
set -eu
KEY="${1:?age identity file}"; DB="${2:?db dump}"; FILES="${3:-}"
age -d -i "$KEY" "$DB" | pg_restore --no-owner --clean --if-exists -d "${PGDATABASE:-agent_hub}"
if [ -n "$FILES" ]; then
  mkdir -p /restore && age -d -i "$KEY" "$FILES" | tar -C /restore -xzf -
  echo "storage restored to /restore/storage (copy it to the data volume)"
fi
echo "restore finished"
