#!/bin/sh
# SessionStart hook for the core plugin: adds the global standards and the skill list to Claude's context.
# Fast (no network), POSIX sh, always exits 0 so a broken hook never blocks a session.
ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
{
  cat "$ROOT/hooks/context.md" 2>/dev/null
  printf '\n## Skills in this plugin (load with the Skill tool when the task matches)\n'
  for f in "$ROOT"/skills/*/SKILL.md; do
    [ -f "$f" ] || continue
    grep -q '^disable-model-invocation:[[:space:]]*true' "$f" && continue  # user-invoked only (e.g. /core:brainstorming)
    name=$(sed -n 's/^name:[[:space:]]*"\{0,1\}\([^"]*\)"\{0,1\}[[:space:]]*$/\1/p' "$f" | head -n 1)
    printf -- '- %s\n' "${name:-$(basename "$(dirname "$f")")}"
  done
  printf '\nStack and client plugins add their own skills; check them before writing code in those areas.\n'
} | awk '
  BEGIN { out = "" }
  {
    line = $0
    gsub(/\\/, "\\\\", line); gsub(/"/, "\\\"", line); gsub(/\t/, "\\t", line); gsub(/\r/, "", line)
    out = out line "\\n"
  }
  END { printf "{\"hookSpecificOutput\":{\"hookEventName\":\"SessionStart\",\"additionalContext\":\"%s\"}}\n", out }
'
exit 0
