#!/usr/bin/env bash
# Create a client: hub catalog client-<slug>, private repo agent-plugins-<slug> from client-template/, first release v0.1.0.
# A prepared plugin in clients/<slug>/plugin/ (version 0.1.0) replaces the template's empty plugin/.
# Usage: AGENT_HUB_URL=https://agents.ai.codalhub.com AGENT_HUB_ADMIN_TOKEN=ah_pat_... scripts/new-client.sh <slug> "<Display Name>" [github-owner]
set -euo pipefail
SLUG="${1:?slug}"; DISPLAY="${2:?display name}"; OWNER="${3:-$(gh api user --jq .login)}"
[[ "$SLUG" =~ ^[a-z0-9][a-z0-9-]{1,40}$ ]] || { echo "slug must be lowercase kebab-case" >&2; exit 1; }
: "${AGENT_HUB_URL:?}" "${AGENT_HUB_ADMIN_TOKEN:?PAT with admin + catalog:publish}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CATALOG="client-$SLUG"; REPO="agent-plugins-$SLUG"

echo "1/4 catalog $CATALOG"
STATUS="$(curl -sS -o /dev/null -w '%{http_code}' -X POST "$AGENT_HUB_URL/api/catalogs" -H "Authorization: Bearer $AGENT_HUB_ADMIN_TOKEN" \
  -H 'Content-Type: application/json' -d "{\"slug\":\"$CATALOG\",\"kind\":\"client\",\"display_name\":\"$DISPLAY\"}")"
case "$STATUS" in 201|409) ;; *) echo "catalog create failed: HTTP $STATUS" >&2; exit 1;; esac

echo "2/4 repository $OWNER/$REPO"
WORK="$(mktemp -d)/$REPO"
cp -R "$ROOT/client-template" "$WORK"
if [ -d "$ROOT/clients/$SLUG/plugin" ]; then
  echo "   using the prepared plugin in clients/$SLUG/plugin"
  rm -rf "$WORK/plugin" && cp -R "$ROOT/clients/$SLUG/plugin" "$WORK/plugin"
fi
grep -rl 'client-example\|EXAMPLE' "$WORK" | while read -r f; do
  sed -i.bak -e "s/client-example/$CATALOG/g" -e "s/EXAMPLE/$DISPLAY/g" "$f" && rm -f "$f.bak"
done
(cd "$WORK" && git init -q -b main && git add -A && git commit -q -m "chore: create $CATALOG plugin from the agent hub client template")
gh repo create "$OWNER/$REPO" --private --source "$WORK" --push
gh variable set AGENT_HUB_URL --repo "$OWNER/$REPO" --body "$AGENT_HUB_URL"
gh variable set AGENT_HUB_CATALOG --repo "$OWNER/$REPO" --body "$CATALOG"

echo "3/4 first release v0.1.0 (published directly; later releases come from tags in $REPO)"
AGENT_HUB_PUBLISH_TOKEN="$AGENT_HUB_ADMIN_TOKEN" "$ROOT/scripts/publish_plugin.sh" "$WORK/plugin" "$CATALOG" 0.1.0
(cd "$WORK" && git tag v0.1.0 && git push -q origin v0.1.0)

echo "4/4 done. Next:"
echo "  - Hub UI > Users and access: grant $CATALOG to the client team (group) as reader/publisher."
echo "  - Create a PAT with catalog:publish limited to $CATALOG and store it:"
echo "      gh secret set AGENT_HUB_PUBLISH_TOKEN --repo $OWNER/$REPO"
