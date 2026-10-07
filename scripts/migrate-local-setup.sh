#!/usr/bin/env bash
# Phase 10: retire the old ~/skills symlink setup once the hub works on this Mac.
# Default is a dry run that prints exactly what would change. Apply with: scripts/migrate-local-setup.sh --apply
# Removes ONLY: symlinks pointing into ~/skills in ~/.claude/skills, ~/.codex/skills, ~/.agents/skills,
# and the SessionStart hook running ~/skills/sync-skills.sh. Keeps every other skill, plugin, hook and synced/.
# Archives ~/skills to ~/skills.bak-<date> (moved, not deleted).
set -euo pipefail
APPLY=0; [ "${1:-}" = "--apply" ] && APPLY=1
SRC="$HOME/skills"
SETTINGS="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
say() { printf '%s\n' "$*"; }

say "== symlinks into $SRC"
for dir in "$HOME/.claude/skills" "$HOME/.codex/skills" "$HOME/.agents/skills"; do
  [ -d "$dir" ] || continue
  for link in "$dir"/*; do
    [ -L "$link" ] || continue
    target="$(readlink "$link")"
    case "$target" in "$SRC"/*)
      say "remove $link -> $target"
      [ "$APPLY" = 1 ] && rm "$link" ;;
    esac
  done
done

say "== SessionStart hook in $SETTINGS"
python3 - "$SETTINGS" "$APPLY" <<'PY'
import json, shutil, sys, time
path, apply = sys.argv[1], sys.argv[2] == "1"
data = json.load(open(path))
before = json.dumps(data, indent=2)
groups = data.get("hooks", {}).get("SessionStart", [])
for group in groups:
    group["hooks"] = [h for h in group.get("hooks", []) if "skills/sync-skills.sh" not in h.get("command", "")]
data.get("hooks", {})["SessionStart"] = [g for g in groups if g.get("hooks")]
if not data["hooks"]["SessionStart"]:
    del data["hooks"]["SessionStart"]
after = json.dumps(data, indent=2)
if before == after:
    print("no sync-skills hook found")
else:
    import difflib
    sys.stdout.writelines(difflib.unified_diff(before.splitlines(True), after.splitlines(True), path, path + " (new)"))
    print()
    if apply:
        shutil.copy2(path, f"{path}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        open(path, "w").write(after + "\n")
PY

ARCHIVE="$HOME/skills.bak-$(date +%Y%m%d)"
say "== archive: mv $SRC $ARCHIVE"
if [ "$APPLY" = 1 ]; then
  [ -e "$ARCHIVE" ] && { say "$ARCHIVE exists; skipping archive"; exit 0; }
  mv "$SRC" "$ARCHIVE"
  say "Done. Run: agent-hub setup-codex (refills ~/.agents/skills from the hub) and start a new claude session."
else
  say "Dry run only. Re-run with --apply after reviewing."
fi
