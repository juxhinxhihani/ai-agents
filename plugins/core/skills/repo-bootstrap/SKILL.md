---
name: repo-bootstrap
description: Use when starting or onboarding a repository for AI agents with Agent Hub - wires Claude Code and Codex to the hub plugins, writes CLAUDE.md/AGENTS.md, installs the quality kit (gate, hooks, commit rules), MCP servers and .gitignore. Not for changing application code.
---

# Repo bootstrap (Agent Hub)

Goal: any developer or agent who opens this repository gets the same plugins, rules and gate.
Never overwrite existing files blindly: merge, show the diff, wait for approval.

## 1. Wire the repository to the hub
Preferred, when the `agent-hub` CLI is installed (`curl -fsSL <hub>/install.sh | sh`, then `agent-hub login`):
```sh
agent-hub init-repo . --client <slug> --dry-run   # review the diff
agent-hub init-repo . --client <slug>             # apply after approval
```
It detects stacks (`*.csproj` → stack-dotnet; `package.json` with react → stack-react; EF Core SqlServer or Npgsql → stack-sqlserver / stack-postgres) and writes:
- `.claude/settings.json`: `extraKnownMarketplaces` (`agent-hub-standards`, `agent-hub-client-<slug>`, URL source + `headersHelper: agent-hub-token`, `autoUpdate: true`) and `enabledPlugins` for core, the stacks and the client plugin.
- `CLAUDE.md` and `AGENTS.md`: a managed block between `<!-- agent-hub:start ... -->` and `<!-- agent-hub:end -->` from `templates/CLAUDE.md`. Existing content stays; the repo's own rules win.
- With `--cloud-sync`: `.claude/hooks/agent-hub-cloud-sync.sh` + a SessionStart hook so claude.ai/code cloud sessions pull hub skills (see section 6).

Without the CLI, make the same edits by hand from the templates in this plugin (`${CLAUDE_PLUGIN_ROOT}/templates`).

## 2. Quality kit (enforcement, not just text)
Copy from `${CLAUDE_PLUGIN_ROOT}/templates/quality-kit/` into the repo root, merging with existing files:
- `scripts/precommit-gate.sh` (monorepo aware: runs lint/types/tests per project folder, uv for Python, changed-files-only format check for .NET), `scripts/claude-commit-guard.sh`, `scripts/commit-msg-check.sh`, `scripts/k6-run.sh`, `scripts/ensure-playwright-mcp.sh`.
- `.claude/settings.json` hooks: merge the `PreToolUse` Bash guard and `permissions.deny` entries into the file from step 1.
- `.pre-commit-config.yaml`, then `pre-commit install && pre-commit install --hook-type commit-msg`.
- `docs/` templates (arc42, ADR, threat model, runbook, requirements, change record).

## 3. Project settings: `.qualitykit.env` (committed, no secrets)
Ask the user for `SCREENSHOT_DIR` (always ask, relative path, no `..`), `FRONTEND_URL`, `FRONTEND_START`, `COMMIT_SCREENSHOTS`, `PROJECT_NAME`, `K6_HUB_URL`, `PERF_BASE_URL`. Create `SCREENSHOT_DIR/.gitkeep`.

## 4. MCP servers (`.mcp.json`, secrets only as `${VAR}`)
Start from `templates/quality-kit/.mcp.json` (versions pinned). Keep only servers the project uses. The Agent Hub MCP server is optional in Claude Code (plugins already deliver the skills) and recommended for Codex.

## 5. `.gitignore`
Append `templates/gitignore-block.txt` between its markers (replace the block on reruns). Untrack anything already committed that it covers with `git rm -r --cached <path>`. Verify: `git check-ignore -v reports/latest/summary.md` is ignored, `docs/word/Technical-Documentation.docx` is not.

## 6. Cloud sessions (claude.ai/code)
Cloud sessions do not install marketplace plugins. Two options:
- Add the Agent Hub connector on claude.ai (Settings, Connectors, `<hub>/mcp`); cloud sessions use it automatically.
- Or `agent-hub init-repo --cloud-sync`: the SessionStart hook (runs only when `CLAUDE_CODE_REMOTE=true`) downloads the skill bundles into `.claude/skills/` and asks Claude Code to reload skills. The cloud environment needs network access to the hub domain (Custom allowlist) and a token: on Pro/Max add an API credential for the hub host (Authorization: Bearer `ah_pat_...`), otherwise an `AGENT_HUB_TOKEN` environment variable.

## 7. Finish
Summarise files changed, what is ignored vs committed, secrets the user must export, and tell them to restart Claude Code / Codex. Commit only after the user approves (follow git-branch-commit-conventions).
