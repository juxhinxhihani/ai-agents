#!/usr/bin/env bash
# commit-msg hook: type(scope): subject, imperative, max 20 words, no trailers or AI watermarks.
# Rules come from the git-branch-commit-conventions skill (10-15 words ideal, 20 max).
set -euo pipefail
MSG_FILE="$1"
SUBJECT="$(head -n1 "$MSG_FILE")"
BODY_WORDS=$(echo "${SUBJECT#*: }" | wc -w | tr -d ' ')
[ "$BODY_WORDS" -le 20 ] || { echo "Commit subject has $BODY_WORDS words after the type prefix (max 20)." >&2; exit 1; }
echo "$SUBJECT" | grep -qE '^(feat|fix|docs|chore|refactor|test|hotfix)(\([a-z0-9._-]+\))?!?: .+[^.]$' \
  || { echo "Use: type(scope): imperative summary without trailing period (types: feat fix docs chore refactor test hotfix)" >&2; exit 1; }
if grep -qiE '^[A-Za-z-]+-By:|Generated with|🤖' "$MSG_FILE"; then
  echo "Remove trailers (Co-Authored-By, Signed-off-by, ...) and AI watermarks from the commit message." >&2; exit 1
fi
