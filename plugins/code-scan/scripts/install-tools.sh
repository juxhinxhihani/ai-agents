#!/usr/bin/env bash
# Install every scanner code-scan can use into ~/.code-scan (no global pollution).
# Usage: install-tools.sh [--toolchains] [--only tool1,tool2]
#   --toolchains  also apt-install go, ruby, cargo, dotnet, python venv if missing (needs root/sudo)
set -u
HOME_DIR="${CODE_SCAN_HOME:-$HOME/.code-scan}"
BIN="$HOME_DIR/bin"; VENV="$HOME_DIR/venv"; TMP="$(mktemp -d)"
mkdir -p "$BIN"; trap 'rm -rf "$TMP"' EXIT
TOOLCHAINS=0; ONLY=""
while [ $# -gt 0 ]; do case "$1" in
  --toolchains) TOOLCHAINS=1;; --only) ONLY="$2"; shift;; esac; shift; done

have() { command -v "$1" >/dev/null 2>&1 || [ -x "$BIN/$1" ]; }
want() { [ -z "$ONLY" ] || echo ",$ONLY," | grep -q ",$1,"; }
ok()   { echo "  OK      $1"; }
fail() { echo "  FAILED  $1  ($2)"; }
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
case "$(uname -m)" in x86_64) A=amd64; A2=x64; A3=x86_64;; aarch64|arm64) A=arm64; A2=arm64; A3=arm64;; *) A=amd64; A2=x64; A3=x86_64;; esac
OS=linux

gh_latest() { curl -fsSL "https://api.github.com/repos/$1/releases/latest" | grep -o '"tag_name": *"[^"]*"' | head -1 | sed 's/.*"\([^"]*\)"$/\1/'; }
dl() { curl -fsSL "$1" -o "$2"; }

if [ "$TOOLCHAINS" = 1 ]; then
  echo "== toolchains (apt)"
  $SUDO apt-get update -qq
  have python3 && $SUDO apt-get install -y -qq python3-venv python3-pip >/dev/null 2>&1
  have go     || $SUDO apt-get install -y -qq golang-go            >/dev/null 2>&1
  have gem    || $SUDO apt-get install -y -qq ruby-full            >/dev/null 2>&1
  have cargo  || $SUDO apt-get install -y -qq cargo                >/dev/null 2>&1
  have dotnet || $SUDO apt-get install -y -qq dotnet-sdk-8.0       >/dev/null 2>&1
  have yarn   || npm i -g yarn >/dev/null 2>&1
fi

echo "== python tools (venv: $VENV)"
if python3 -m venv "$VENV" >/dev/null 2>&1; then
  for p in semgrep:semgrep bandit:bandit checkov:checkov pip-audit:pip-audit; do
    n=${p%%:*}; pkg=${p##*:}; want "$n" || continue
    if "$VENV/bin/pip" install -q --upgrade "$pkg" >/dev/null 2>&1 && [ -x "$VENV/bin/$n" ]; then
      ln -sf "$VENV/bin/$n" "$BIN/$n"; ok "$n"
    else fail "$n" "pip install failed"; fi
  done
else fail "python tools" "python3 -m venv unavailable; rerun with --toolchains"; fi

echo "== release binaries"
if want gitleaks && ! have gitleaks; then
  v=$(gh_latest gitleaks/gitleaks); n=${v#v}
  dl "https://github.com/gitleaks/gitleaks/releases/download/$v/gitleaks_${n}_${OS}_${A2}.tar.gz" "$TMP/g.tgz" \
   && tar -xzf "$TMP/g.tgz" -C "$BIN" gitleaks && ok gitleaks || fail gitleaks download
fi
if want trufflehog && ! have trufflehog; then
  v=$(gh_latest trufflesecurity/trufflehog); n=${v#v}
  dl "https://github.com/trufflesecurity/trufflehog/releases/download/$v/trufflehog_${n}_${OS}_${A}.tar.gz" "$TMP/t.tgz" \
   && tar -xzf "$TMP/t.tgz" -C "$BIN" trufflehog && ok trufflehog || fail trufflehog download
fi
if want trivy && ! have trivy; then
  v=$(gh_latest aquasecurity/trivy); n=${v#v}; ta=64bit; [ "$A" = arm64 ] && ta=ARM64
  dl "https://github.com/aquasecurity/trivy/releases/download/$v/trivy_${n}_Linux-${ta}.tar.gz" "$TMP/tr.tgz" \
   && tar -xzf "$TMP/tr.tgz" -C "$BIN" trivy && ok trivy || fail trivy download
fi
if want osv-scanner && ! have osv-scanner; then
  v=$(gh_latest google/osv-scanner)
  dl "https://github.com/google/osv-scanner/releases/download/$v/osv-scanner_${OS}_${A}" "$BIN/osv-scanner" \
   && chmod +x "$BIN/osv-scanner" && ok osv-scanner || fail osv-scanner download
fi
if want hadolint && ! have hadolint; then
  v=$(gh_latest hadolint/hadolint)
  dl "https://github.com/hadolint/hadolint/releases/download/$v/hadolint-Linux-${A3}" "$BIN/hadolint" \
   && chmod +x "$BIN/hadolint" && ok hadolint || fail hadolint download
fi

echo "== language-toolchain tools"
if want gosec || want govulncheck; then
  if have go; then
    export GOBIN="$BIN"
    want gosec        && { go install github.com/securego/gosec/v2/cmd/gosec@latest        >/dev/null 2>&1 && ok gosec        || fail gosec "go install"; }
    want govulncheck  && { go install golang.org/x/vuln/cmd/govulncheck@latest             >/dev/null 2>&1 && ok govulncheck  || fail govulncheck "go install"; }
  else fail "gosec/govulncheck" "go missing; rerun with --toolchains"; fi
fi
if want cargo-audit; then
  if have cargo; then { cargo install cargo-audit --locked --root "$HOME_DIR/cargo" >/dev/null 2>&1 \
       || cargo install cargo-audit@0.21.1 --locked --root "$HOME_DIR/cargo" >/dev/null 2>&1; } \
     && ln -sf "$HOME_DIR/cargo/bin/cargo-audit" "$BIN/cargo-audit" && ok cargo-audit || fail cargo-audit "cargo install"
  else fail cargo-audit "cargo missing; rerun with --toolchains"; fi
fi
if want brakeman || want bundler-audit; then
  if have gem; then
    export GEM_HOME="$HOME_DIR/gems"
    want brakeman       && { gem install --no-document brakeman       >/dev/null 2>&1 && printf '#!/bin/sh\nGEM_HOME=%s exec %s/bin/brakeman "$@"\n' "$GEM_HOME" "$GEM_HOME" > "$BIN/brakeman" && chmod +x "$BIN/brakeman" && ok brakeman || fail brakeman "gem install"; }
    want bundler-audit  && { gem install --no-document bundler-audit  >/dev/null 2>&1 && printf '#!/bin/sh\nGEM_HOME=%s exec %s/bin/bundle-audit "$@"\n' "$GEM_HOME" "$GEM_HOME" > "$BIN/bundle-audit" && chmod +x "$BIN/bundle-audit" && ok bundler-audit || fail bundler-audit "gem install"; }
  else fail "brakeman/bundler-audit" "gem missing; rerun with --toolchains"; fi
fi

echo "== package-manager audits (ship with their managers)"
for t in npm pnpm yarn dotnet pip-audit; do
  if have "$t"; then ok "$t"; else fail "$t" "not installed (rerun with --toolchains for yarn/dotnet)"; fi
done

echo; echo "Binaries in $BIN. run-tools.sh adds it to PATH automatically."
