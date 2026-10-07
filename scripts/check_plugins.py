#!/usr/bin/env python3
"""Checks for plugin sources (CI and local): manifests, SKILL.md frontmatter and size, hook pipe tests, file sizes.

Usage: python3 scripts/check_plugins.py plugins/core plugins/stack-react ...   (default: every plugins/* folder)
Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MAX_FILE = 1024 * 1024
MAX_SKILL_LINES = 300


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    block = text[4:].split("\n---", 1)[0]
    out: dict[str, str] = {}
    for line in block.splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def check_plugin(root: Path) -> list[str]:
    errors: list[str] = []
    manifest_path = root / ".claude-plugin" / "plugin.json"
    try:
        manifest = json.loads(manifest_path.read_text())
    except (OSError, ValueError) as exc:
        return [f"{manifest_path}: {exc}"]
    if not NAME.match(str(manifest.get("name", ""))):
        errors.append(f"{manifest_path}: name must be lowercase kebab-case")
    if not SEMVER.match(str(manifest.get("version", ""))):
        errors.append(f"{manifest_path}: version must be SemVer")
    if not manifest.get("description"):
        errors.append(f"{manifest_path}: description is required")
    for required in ("README.md", "CHANGELOG.md"):
        if not (root / required).exists():
            errors.append(f"{root}: missing {required}")

    for skill_md in sorted(root.glob("skills/*/SKILL.md")):
        text = skill_md.read_text()
        meta = frontmatter(text)
        folder = skill_md.parent.name
        if meta.get("name") != folder:
            errors.append(f"{skill_md}: frontmatter name '{meta.get('name')}' must equal folder '{folder}'")
        if len(meta.get("description", "")) < 20:
            errors.append(f"{skill_md}: description must say when to use the skill (20+ chars)")
        lines = text.count("\n") + 1
        if lines > MAX_SKILL_LINES:
            errors.append(f"{skill_md}: {lines} lines (max {MAX_SKILL_LINES}); move detail to references/")
    for md in sorted([*root.glob("agents/*.md"), *root.glob("commands/**/*.md")]):
        if not frontmatter(md.read_text()).get("description"):
            errors.append(f"{md}: frontmatter description is required")

    for path in root.rglob("*"):
        if path.is_file() and path.stat().st_size > MAX_FILE:
            errors.append(f"{path}: larger than 1 MB")
        if path.is_symlink():
            errors.append(f"{path}: symlinks are not allowed in published plugins")

    hooks_file = root / "hooks" / "hooks.json"
    if hooks_file.exists():
        errors += pipe_test_hooks(root, hooks_file)
    return errors


def pipe_test_hooks(root: Path, hooks_file: Path) -> list[str]:
    errors: list[str] = []
    config = json.loads(hooks_file.read_text())
    env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(root.resolve()), CLAUDE_PROJECT_DIR=str(Path.cwd()))
    for event, matchers in config.get("hooks", {}).items():
        for matcher in matchers:
            for hook in matcher.get("hooks", []):
                if hook.get("type") != "command":
                    continue
                command = hook["command"].replace("${CLAUDE_PLUGIN_ROOT}", str(root.resolve()))
                payload = json.dumps({"hook_event_name": event, "source": "startup", "session_id": "ci", "cwd": str(Path.cwd())})
                proc = subprocess.run(command, shell=True, input=payload, capture_output=True, text=True, timeout=30, env=env, check=False)  # noqa: S602  # nosemgrep: subprocess-shell-true  (hook commands are shell strings from this repo)
                if proc.returncode != 0:
                    errors.append(f"{hooks_file}: {event} hook exited {proc.returncode}: {proc.stderr.strip()[:200]}")
                    continue
                out = proc.stdout.strip()
                if out.startswith("{"):
                    try:
                        data = json.loads(out)
                    except ValueError as exc:
                        errors.append(f"{hooks_file}: {event} hook printed invalid JSON: {exc}")
                        continue
                    hso = data.get("hookSpecificOutput", {})
                    if hso and hso.get("hookEventName") != event:
                        errors.append(f"{hooks_file}: hookEventName must be {event}")
    return errors


def main(argv: list[str]) -> int:
    roots = [Path(a) for a in argv] or sorted(p for p in Path("plugins").iterdir() if (p / ".claude-plugin" / "plugin.json").exists())
    failures = 0
    for root in roots:
        errors = check_plugin(root)
        print(f"{'FAIL' if errors else 'ok  '} {root}")
        for e in errors:
            print(f"     {e}")
        failures += len(errors)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
