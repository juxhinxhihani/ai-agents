# Changelog

## 1.2.1

- Quality kit `claude-commit-guard.sh`: only the options of the `git commit` call itself are checked. `sed -n` or `grep -n` elsewhere in the same command no longer counts as `--no-verify`; `-n` inside a flag cluster (`-anm`), `git -C <dir> commit`, `bash -c "..."`, `$(...)` and `git -c core.hooksPath=... commit` (hook bypass) are now caught.

## 1.2.0

- business-tech-docs-word: every section that follows a framework states it ("Based on <Framework>: <how>"), and the first page lists the frameworks with their sections. Application documents in `<api-project>/docs/` are left to `/code-scan:scan`.
- fullstack-quality-gate: after merge, run `/code-scan:scan` to update the Security Scan Findings and Project Documentation Word documents.

## 1.1.0

- Add `brainstorming` (user-invoked only: `/core:brainstorming`): spike, bounded and architectural paths with approval gates before implementation. Adapted from obra/superpowers (MIT, see the skill's LICENSE): the browser visual companion is left out (its launcher scripts were missing and it loads a remote logo), and the plan step works without the writing-plans skill.
- SessionStart hook no longer lists skills marked `disable-model-invocation: true`.

## 1.0.0

- First release: skills migrated from ~/skills (folders identical to their .skill zips), repo-bootstrap rewritten for `agent-hub init-repo`, quality kit added as templates (monorepo-aware gate, review freshness check, 20-word commit rule, pinned MCP versions), SessionStart context hook, review agents and commands.
