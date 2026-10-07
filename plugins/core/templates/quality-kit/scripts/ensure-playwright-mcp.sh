#!/usr/bin/env bash
# Ensures Playwright MCP is installed for Claude Code and Codex, plus a browser.
#   --check    report only (exit 1 if something is missing)   ← used by Claude SessionStart hook
#   --install  install whatever is missing (default)
set -uo pipefail
MODE="${1:---install}"
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT" || exit 1
[ -f .qualitykit.env ] && . ./.qualitykit.env
MISSING=0

if [ -z "${SCREENSHOT_DIR:-}" ]; then
  echo "✖ Repo not initialized: run ./scripts/init-repo.sh to choose the screenshot folder."; exit 1
fi
ABS_DIR="$ROOT/$SCREENSHOT_DIR"
PW_ARGS=(-y @playwright/mcp@latest --output-dir "$ABS_DIR")

command -v npx >/dev/null || { echo "✖ Node.js/npx missing — install Node 18+ first."; exit 1; }

# 1. Claude Code
if command -v claude >/dev/null; then
  if claude mcp list 2>/dev/null | grep -qi '^playwright' || grep -q '"playwright"' .mcp.json 2>/dev/null; then
    echo "✔ Claude Code: Playwright MCP configured"
  elif [ "$MODE" = "--install" ]; then
    claude mcp add playwright --scope project -- npx "${PW_ARGS[@]}" && echo "✔ Claude Code: Playwright MCP added"
  else echo "✖ Claude Code: Playwright MCP missing"; MISSING=1; fi
fi

# 2. Codex
if command -v codex >/dev/null; then
  if codex mcp list 2>/dev/null | grep -qi 'playwright'; then
    echo "✔ Codex: Playwright MCP configured"
  elif [ "$MODE" = "--install" ]; then
    codex mcp add playwright -- npx "${PW_ARGS[@]}" && echo "✔ Codex: Playwright MCP added"
  else echo "✖ Codex: Playwright MCP missing"; MISSING=1; fi
fi

# 3. Browser binary
if compgen -G "${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}/chromium*" >/dev/null \
   || compgen -G "$HOME/Library/Caches/ms-playwright/chromium*" >/dev/null; then
  echo "✔ Chromium for Playwright present"
elif [ "$MODE" = "--install" ]; then
  npx -y playwright install chromium && echo "✔ Chromium installed"
else echo "✖ Chromium for Playwright missing"; MISSING=1; fi

mkdir -p "$ABS_DIR"
echo "ℹ Screenshots folder: $SCREENSHOT_DIR"
[ "$MISSING" = "1" ] && { echo "Run: ./scripts/ensure-playwright-mcp.sh --install"; exit 1; }
exit 0
