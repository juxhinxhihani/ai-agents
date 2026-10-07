#!/usr/bin/env bash
# Zip one plugin folder and publish it to Agent Hub.
# Usage: publish_plugin.sh <plugin-dir> <catalog> [expected-version]
# Env: AGENT_HUB_URL (e.g. https://agents.ai.codalhub.com), AGENT_HUB_PUBLISH_TOKEN (PAT with catalog:publish)
set -euo pipefail
DIR="${1:?plugin dir}"; CATALOG="${2:?catalog}"; EXPECTED="${3:-}"
: "${AGENT_HUB_URL:?set AGENT_HUB_URL}" "${AGENT_HUB_PUBLISH_TOKEN:?set AGENT_HUB_PUBLISH_TOKEN}"
NAME="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["name"])' "$DIR/.claude-plugin/plugin.json")"
VERSION="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["version"])' "$DIR/.claude-plugin/plugin.json")"
if [ -n "$EXPECTED" ] && [ "$EXPECTED" != "$VERSION" ]; then
  echo "Tag version $EXPECTED does not match plugin.json version $VERSION" >&2; exit 1
fi
ZIP="$(mktemp -d)/$NAME-$VERSION.zip"
(cd "$DIR" && find . -type f ! -name '.DS_Store' ! -path '*/__pycache__/*' -print | LC_ALL=C sort | zip -q -X -@ "$ZIP")
echo "Publishing $NAME $VERSION to $CATALOG ($(wc -c < "$ZIP") bytes)"
STATUS="$(curl -sS -o /tmp/publish.json -w '%{http_code}' -X POST "$AGENT_HUB_URL/api/publish" \
  -H "Authorization: Bearer $AGENT_HUB_PUBLISH_TOKEN" -F "catalog=$CATALOG" -F "file=@$ZIP;type=application/zip")"
cat /tmp/publish.json; echo
[ "$STATUS" = "201" ] || { echo "Publish failed with HTTP $STATUS" >&2; exit 1; }
