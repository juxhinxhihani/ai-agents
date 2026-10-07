#!/usr/bin/env bash
# Create /opt/agent-hub/.env with generated secrets (run once on the VPS as the deploy user).
# Prints the age PRIVATE key once: store it offline (password manager), it is not kept on the server.
set -euo pipefail
ENV=/opt/agent-hub/.env
[ -e "$ENV" ] && { echo "$ENV exists; edit it with: sudoedit $ENV" >&2; exit 1; }
HUB_PORT="${HUB_PORT:-8100}"
ss -tlnH "sport = :$HUB_PORT" | grep -q . && { echo "port $HUB_PORT is busy; rerun with HUB_PORT=<free port>" >&2; exit 1; }
rand() { head -c 48 /dev/urandom | base64 | tr -d '/+=\n' | cut -c1-"$1"; }
fernet() { head -c 32 /dev/urandom | base64 | tr '+/' '-_'; }
KEYFILE="$(mktemp)"; trap 'shred -u "$KEYFILE" 2>/dev/null || rm -f "$KEYFILE"' EXIT
age-keygen -o "$KEYFILE" 2>/dev/null
PUB="$(grep 'public key' "$KEYFILE" | awk '{print $4}')"
umask 077
cat > "$ENV" <<ENVFILE
HUB_DOMAIN=agents.ai.codalhub.com
BASE_URL=https://agents.ai.codalhub.com
HUB_PORT=$HUB_PORT
HUB_TAG=
LOG_LEVEL=INFO
SECRET_KEY=$(rand 64)
FERNET_KEY=$(fernet)
POSTGRES_PASSWORD=$(rand 40)
ADMIN_GITHUB_USERS=juxhinxhihani
# GitHub OAuth app: add these yourself with sudoedit (never paste them in chat)
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
BACKUP_AGE_PUBLIC_KEY=$PUB
# rclone remote:path, e.g. b2:my-bucket/agent-hub (configure /opt/agent-hub/rclone.conf), empty = local only
BACKUP_TARGET=
ACME_EMAIL=
ENVFILE
chmod 600 "$ENV"
echo "Wrote $ENV (mode 600)."
echo
echo "=== AGE PRIVATE KEY: copy it to your password manager NOW; it is deleted from this server ==="
cat "$KEYFILE"
echo "=============================================================================================="
