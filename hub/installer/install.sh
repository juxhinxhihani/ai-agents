#!/bin/sh
# Agent Hub installer: downloads the single-file CLI (Python 3.9+ stdlib) into ~/.local/bin.
# No secrets, no sudo. Safer than piping into sh: download, read, then run this file.
set -eu

HUB_URL="${AGENT_HUB_URL:-__AGENT_HUB_URL__}"
BIN_DIR="${AGENT_HUB_BIN_DIR:-$HOME/.local/bin}"

say() { printf '%s\n' "$*"; }
fail() { printf 'agent-hub install: %s\n' "$*" >&2; exit 1; }

command -v python3 >/dev/null 2>&1 || fail "python3 is required (macOS: xcode-select --install; Debian/Ubuntu: apt install python3)"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || fail "Python 3.9 or newer is required"

if command -v curl >/dev/null 2>&1; then
  fetch() { curl -fsSL "$1" -o "$2"; }
elif command -v wget >/dev/null 2>&1; then
  fetch() { wget -q "$1" -O "$2"; }
else
  fail "curl or wget is required"
fi

mkdir -p "$BIN_DIR"
tmp="$(mktemp "${TMPDIR:-/tmp}/agent-hub.XXXXXX")"
trap 'rm -f "$tmp"' EXIT
fetch "$HUB_URL/cli/agent-hub" "$tmp" || fail "download failed from $HUB_URL"
head -n 1 "$tmp" | grep -q '^#!/usr/bin/env python3' || fail "downloaded file is not the agent-hub CLI"
python3 -m py_compile "$tmp" 2>/dev/null || true
install -m 0755 "$tmp" "$BIN_DIR/agent-hub"
ln -sf "$BIN_DIR/agent-hub" "$BIN_DIR/agent-hub-token"
say "Installed agent-hub and agent-hub-token into $BIN_DIR"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) say ""
     say "Add $BIN_DIR to your PATH, for example:"
     say "  echo 'export PATH=\"$BIN_DIR:\$PATH\"' >> ~/.zshrc   # or ~/.bashrc"
     ;;
esac

say ""
say "Next steps:"
say "  agent-hub login          # sign in with GitHub (device code)"
say "  agent-hub setup-claude   # Claude Code marketplaces + core plugin"
say "  agent-hub setup-codex    # Codex skills"
