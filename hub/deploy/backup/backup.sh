#!/bin/sh
# backup.sh daemon   run every day at $BACKUP_TIME (HH:MM, container TZ)
# backup.sh now      run once
# Writes /backups/daily/*.age, keeps 14 daily and 8 weekly (Sunday) copies, syncs to $BACKUP_TARGET (rclone remote:path).
set -eu
DIR=/backups
STATUS="$DIR/status.json"
: "${BACKUP_AGE_PUBLIC_KEY:?missing}"

write_status() { # status error
  tmp="$STATUS.tmp"
  printf '{"status":"%s","error":"%s","finished_at":"%s","files":["%s","%s"]}\n' \
    "$1" "$2" "$(date -u +%Y-%m-%dT%H:%M:%S+00:00)" "${DB_FILE:-}" "${FILES_FILE:-}" > "$tmp" && mv "$tmp" "$STATUS"
}

run_once() {
  ts="$(date -u +%Y%m%dT%H%M%SZ)"
  mkdir -p "$DIR/daily" "$DIR/weekly"
  DB_FILE="$DIR/daily/db-$ts.dump.age"
  FILES_FILE="$DIR/daily/storage-$ts.tar.gz.age"
  if ! pg_dump -Fc --no-owner | age -r "$BACKUP_AGE_PUBLIC_KEY" -o "$DB_FILE"; then
    write_status failed "pg_dump"; return 1
  fi
  if ! tar -C /data -czf - storage | age -r "$BACKUP_AGE_PUBLIC_KEY" -o "$FILES_FILE"; then
    write_status failed "storage tar"; return 1
  fi
  if [ "$(date -u +%u)" = "7" ]; then cp "$DB_FILE" "$FILES_FILE" "$DIR/weekly/"; fi
  prune "$DIR/daily" 28   # 14 days x 2 files
  prune "$DIR/weekly" 16  # 8 weeks x 2 files
  if [ -n "${BACKUP_TARGET:-}" ]; then
    if ! rclone copy "$DIR" "$BACKUP_TARGET" --include "daily/*" --include "weekly/*" --max-age 8d; then
      write_status failed "rclone copy"; return 1
    fi
  fi
  write_status ok ""
  echo "backup ok: $DB_FILE $FILES_FILE"
}

prune() { # dir keep
  ls -1t "$1"/*.age 2>/dev/null | tail -n +"$(($2 + 1))" | while read -r f; do rm -f "$f"; done
}

seconds_until() { # HH:MM
  now=$(date +%s); target=$(date -d "$(date +%Y-%m-%d) $1" +%s 2>/dev/null || date -j -f "%Y-%m-%d %H:%M" "$(date +%Y-%m-%d) $1" +%s)
  [ "$target" -le "$now" ] && target=$((target + 86400))
  echo $((target - now))
}

case "${1:-daemon}" in
  now) run_once ;;
  daemon)
    while true; do
      sleep "$(seconds_until "${BACKUP_TIME:-02:30}")"
      run_once || echo "backup failed (see $STATUS)" >&2
    done ;;
  *) echo "usage: backup.sh [daemon|now]" >&2; exit 2 ;;
esac
