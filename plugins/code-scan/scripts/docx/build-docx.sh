#!/usr/bin/env bash
# Build a Word document from a code-scan Markdown source.
# Usage: build-docx.sh <source.md> <output.docx>
# The docx library is installed once into $CODE_SCAN_HOME (default ~/.code-scan); nothing global.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
HOME_DIR="${CODE_SCAN_HOME:-$HOME/.code-scan}"
if [ ! -d "$HOME_DIR/node_modules/docx" ]; then
  command -v npm >/dev/null 2>&1 || { echo "npm is required to build Word documents (install Node.js 18+)" >&2; exit 1; }
  mkdir -p "$HOME_DIR"
  npm install --silent --no-audit --no-fund --prefix "$HOME_DIR" docx@9 >/dev/null
fi
NODE_PATH="$HOME_DIR/node_modules" node "$HERE/build-docx.cjs" "$@"
