#!/usr/bin/env bash
# Claude Code PreToolUse hook (Bash): gate `git commit`. Exit 2 blocks the call and shows stderr to Claude.
INPUT="$(cat)"
# Verdict on the `git commit` call itself (none | commit | noverify | hookspath). Only its own options are checked,
# so `sed -n` or `grep -n` elsewhere in the same command is fine; `-n` in a flag cluster or `-c core.hooksPath` is not.
IFS= read -r -d '' GUARD_PY <<'PY'
import json, re, shlex, sys
# Reads the PreToolUse JSON on stdin and prints one verdict: none | commit | noverify | hookspath.
# Only the options of the `git commit` call itself are inspected, so `sed -n` or `grep -n` elsewhere in the
# command is fine, while `-n` inside a flag cluster (`-anm`) or `--no-verify` is caught.
try:
    cmd = json.load(sys.stdin).get("tool_input", {}).get("command", "") or ""
except Exception:
    print("none"); sys.exit()
if "commit" not in cmd:
    print("none"); sys.exit()
VALUE_SHORT = set("mFCct")  # git commit short options that take a value
VALUE_LONG = {"--message", "--file", "--reuse-message", "--reedit-message", "--fixup", "--squash", "--author",
              "--date", "--template", "--cleanup", "--trailer", "--pathspec-from-file"}
GLOBAL_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
found = {"commit": False, "noverify": False, "hookspath": False}

def logical_lines(s):  # join physical lines until quotes balance (multi-line -m messages, heredocs in $(...))
    buf = None
    for line in s.split("\n"):
        buf = line if buf is None else buf + "\n" + line
        try:
            shlex.split(buf)
        except ValueError:
            continue
        yield buf
        buf = None
    if buf is not None:
        raise ValueError("unbalanced quotes")

def tokenize(s):
    lx = shlex.shlex(s, posix=True, punctuation_chars=";&|")
    lx.whitespace_split = True
    return list(lx)

def commit_args(args):
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            break
        if a == "--no-verify":
            found["noverify"] = True
        elif a.startswith("--"):
            if a.split("=", 1)[0] in VALUE_LONG and "=" not in a:
                i += 1
        elif a.startswith("-") and len(a) > 1:
            for j, ch in enumerate(a[1:]):
                if ch == "n":
                    found["noverify"] = True
                    break
                if ch in VALUE_SHORT:
                    if j == len(a) - 2:  # value is the next token
                        i += 1
                    break
        i += 1

def segment(seg, depth):
    for k, t in enumerate(seg):
        if k and seg[k - 1] in ("-c", "eval") and "commit" in t:  # bash -c "git commit ...", eval "..."
            scan(t, depth + 1)
    for k, t in enumerate(seg):
        if re.split(r"\$\(|[`({]", t)[-1].rsplit("/", 1)[-1] != "git":  # x=$(git ..., `git ..., /usr/bin/git
            continue
        i, hooks = k + 1, False
        while i < len(seg) and seg[i].startswith("-"):
            opt = seg[i]
            if opt in GLOBAL_VALUE and i + 1 < len(seg):
                if opt == "-c" and seg[i + 1].lower().startswith("core.hookspath"):
                    hooks = True
                i += 2
                continue
            if opt.startswith("-c") and opt[2:].lower().startswith("core.hookspath"):
                hooks = True
            i += 1
        if i < len(seg) and seg[i].rstrip(")`}") == "commit":
            found["commit"] = True
            found["hookspath"] |= hooks
            commit_args([a.rstrip(")`}") for a in seg[i + 1:]])

def scan(s, depth=0):
    if depth > 3:
        return
    for line in logical_lines(s):
        seg = []
        for t in tokenize(line) + [";"]:
            if t and set(t) <= set(";&|"):
                segment(seg, depth)
                seg = []
            else:
                seg.append(t)

try:
    scan(cmd)
except ValueError:  # cannot parse: fall back to the strict check on the whole command
    if re.search(r"\bgit\b.*\bcommit\b", cmd):
        found["commit"] = True
        found["noverify"] = bool(re.search(r"--no-verify|(^|\s)-n(\s|$)", cmd))
print("hookspath" if found["hookspath"] else "noverify" if found["noverify"] else "commit" if found["commit"] else "none")
PY
VERDICT="$(printf '%s' "$INPUT" | python3 -c "$GUARD_PY" 2>/dev/null)"
case "$VERDICT" in
  noverify) echo "Blocked: --no-verify is forbidden." >&2; exit 2 ;;
  hookspath) echo "Blocked: overriding core.hooksPath on commit skips the git hooks. Run the gate instead." >&2; exit 2 ;;
  commit) ;;
  *) exit 0 ;;
esac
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
exit 0
