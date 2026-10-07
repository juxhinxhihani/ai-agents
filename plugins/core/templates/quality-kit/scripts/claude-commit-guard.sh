#!/usr/bin/env bash
# Claude Code PreToolUse hook (Bash): gate `git commit`. Exit 2 blocks the call and shows stderr to Claude.
INPUT="$(cat)"
CMD="$(printf '%s' "$INPUT" | python3 -c 'import sys,json;print(json.load(sys.stdin).get("tool_input",{}).get("command",""))' 2>/dev/null)"
case "$CMD" in
  *"git commit"*)
    if echo "$CMD" | grep -qE -- '--no-verify|(^|[[:space:]])-n([[:space:]]|$)'; then
      echo "Blocked: --no-verify is forbidden." >&2; exit 2; fi
    REVIEW="$CLAUDE_PROJECT_DIR/reports/latest/code-review.md"
    if [ ! -f "$REVIEW" ]; then
      echo "Blocked: write reports/latest/code-review.md (review of the staged diff) before committing." >&2; exit 2; fi
    NEWEST="$(cd "$CLAUDE_PROJECT_DIR" && git diff --cached --name-only -z | xargs -0 -I{} stat -f '%m' {} 2>/dev/null | sort -n | tail -1)"
    [ -z "$NEWEST" ] && NEWEST="$(cd "$CLAUDE_PROJECT_DIR" && git diff --cached --name-only -z | xargs -0 -I{} stat -c '%Y' {} 2>/dev/null | sort -n | tail -1)"
    REVIEWED="$(stat -f '%m' "$REVIEW" 2>/dev/null || stat -c '%Y' "$REVIEW")"
    if [ -n "$NEWEST" ] && [ "$REVIEWED" -lt "$NEWEST" ]; then
      echo "Blocked: reports/latest/code-review.md is older than the staged changes. Review the current diff again." >&2; exit 2; fi
    if [ -x "$CLAUDE_PROJECT_DIR/.git/hooks/pre-commit" ]; then exit 0; fi
    if ! "$CLAUDE_PROJECT_DIR/scripts/precommit-gate.sh" >&2; then
      echo "Blocked: quality gate failed. Read reports/latest/summary.md, fix, retry." >&2; exit 2; fi
    ;;
esac
exit 0
