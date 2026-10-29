# Plugin intake: existing material to migrate (Phase 8)

Source dir: `~/skills` (folders win over `.skill` zips; differences are reported in Phase 8).

## `fullstack-quality-kit_1.zip` (added 2026-10-07)

A repo kit, not a skill. It is the implementation behind the `fullstack-quality-gate` skill: copy-into-repo files that enforce the gate.

| Kit file | Goes to | Notes |
|---|---|---|
| `scripts/precommit-gate.sh` | `plugins/core/templates/quality-kit/scripts/` | Make stack-aware for monorepos: detect `pyproject.toml`, `package.json`, `*.sln` in subfolders, run tools per project dir (today it only checks the repo root, so `hub/` would be skipped). Use `uv run` when `uv.lock` exists. |
| `scripts/claude-commit-guard.sh` + `.claude/settings.json` hook | core plugin `hooks/hooks.json` (PreToolUse on Bash) | Bug: it only checks that `reports/latest/code-review.md` exists, so a stale review passes forever. Require it to be newer than the last staged change. |
| `scripts/commit-msg-check.sh` + `.pre-commit-config.yaml` | `templates/quality-kit/` | **Conflict:** kit enforces max 10 words and Conventional Commits `type(scope): ...`. `git-branch-commit-conventions` and `~/.claude/CLAUDE.md` say 10 to 15 ideal, 20 max. Align the hook to the skill (20 max). Hook revs are old (pre-commit-hooks v5.0.0, gitleaks v8.24.2): bump and pin. |
| `CLAUDE.md` / `AGENTS.md` | merged into core templates (`agent-hub init-repo`) | Keep one source, render both files identically. |
| `scripts/docs-append.py`, `docs/` templates | `business-tech-docs-word` skill `templates/` + `scripts/` | Change record + Word docs per commit. |
| `.mcp.json`, `.codex/config.toml` | core `templates/` (opt-in) | Pin `@playwright/mcp`, `@upstash/context7-mcp`, `@postman/postman-mcp-server` versions (no `@latest`, no unpinned `npx -y`). Secrets stay `${VAR}` only. |
| `scripts/init-repo.sh`, `ensure-playwright-mcp.sh` | replaced by `agent-hub init-repo` + `repo-bootstrap` skill | Keep the screenshot-folder question and `.qualitykit.env`. |
| `infra/perf-hub/`, `perf/k6/`, `scripts/k6-run.sh`, `.github/workflows/perf.yml` | `k6-perf-hub` skill `templates/` | Shared k6 to Prometheus to Grafana hub. |
| `skills.txt` + `scripts/install-skills.sh` | **dropped** | Installs third-party skills from GitHub at HEAD (supply chain risk). Vendor reviewed copies at a pinned commit into `plugins/design` instead, if wanted. |
| `docs/TOOLING.md` | `fullstack-quality-gate/references/tooling.md` | Researched toolbox with sources. |

## Status (2026-10-07)
- All 12 `~/skills` folders are identical to their `.skill` zips; folders were used.
- brandkit-taste, design-taste-frontend, imagegen-frontend-mobile split into SKILL.md (<300 lines) + `references/` without content changes.
- Kit migrated with fixes: monorepo-aware gate (no subshell, so failures propagate), review freshness check, 20-word commit rule, pinned MCP packages, OSV no-lockfile pass, shellcheck clean, perf workflow shell injection fixed (input via env + allowlist), actions pinned by SHA. `skills.txt` / `install-skills.sh` dropped.

## `AI-react.zip` (added 2026-10-08)

The agent setup of a React micro-frontend (React 19, single-spa, mounted by a portal shell): `AGENTS.md`, `CLAUDE.md` (imports AGENTS.md), 13 path-scoped `.claude/rules/*.md` and the `brainstorming` skill.

| Item | Goes to | Notes |
|---|---|---|
| `AGENTS.md` | `plugins/frontend/skills/react-microfrontend/SKILL.md` | Standards catalog, as its own plugin because it differs from `stack-react` (yup vs zod, TypeScript 4.9, react-router 6.30); micro-frontend repos enable `frontend` instead of `stack-react`. App, client and package names removed: packages are `@company/portal-shell` and `@company/ui-library` placeholders, filled from `package.json` by `/frontend:setup-microfrontend`. The folder table said themes are "keyed by enums" while `themes.md` says "no enums": the table now follows `themes.md`. Styling-library rules (Emotion, `css` prop) removed on request: styles stay in each folder's `styles.ts`. |
| `.claude/rules/*.md` (13) | `.../react-microfrontend/references/` | Unchanged except names (app, packages) and the styling-library wording. Their `paths` frontmatter is kept, so `/frontend:setup-microfrontend` can copy them back into any micro-frontend repo. Line endings normalized to LF. |
| `CLAUDE.md` | written by `/frontend:setup-microfrontend` | `@AGENTS.md` only. |
| `.claude/skills/brainstorming` | `plugins/core/skills/brainstorming` | Generic, so core. obra/superpowers, MIT (LICENSE kept). Visual companion dropped: `start-server.sh` / `stop-server.sh` were placeholders (the proxy blocked the download) and `server.cjs` loads a remote logo. `writing-plans` is not installed, so the plan step falls back to a plan file. `spec-document-reviewer-prompt.md` moved to `references/` and linked from the spec review step. |

## Four GitHub zips from charlie947 (added 2026-10-29)

Source dir: `~/code/agent-hub-workspace/*.zip` (GitHub `main` archives; the commit sits in each zip's archive comment and matched upstream HEAD on intake day). Extracted into an isolated scratch folder, scanned (gitleaks, pattern scan for network and exec calls), then copied.

| Zip | Upstream | Goes to | Notes |
|---|---|---|---|
| `motion-graphics-skills-main.zip` | charlie947/motion-graphics-skills @ 229022e, MIT | `plugins/motion-graphics` 1.0.0 (new) | `skills/` (15) and `prompts/` (5) unmodified. Dropped: `assets/readme` (two GIFs over 1 MB), `downloads/` (zips of two skills already in `skills/`), `validate-skills.sh`, `.polish-metadata.json`. `brand-intake` writes the same kind of `MOTION.md` as `video-effects/motion-design-system`: run one per brand. Closes the follow-up in `changes/2026-10-29-video-plugins.md`. |
| `reel-editing-skills-main.zip` | charlie947/reel-editing-skills @ d33f449, MIT, plugin `reel-editing-skills` 1.0.0 | `plugins/reel-editing` 1.0.0 (new) | Renamed to `reel-editing`. The 21 effect skills call `${CLAUDE_PLUGIN_ROOT}/skills/video-effects/run.cjs` (upstream `~/.claude/skills/...`, a path that does not exist in a plugin install); the engine skill gained one paragraph on flat copies and `PUPPETEER_PATH`. Kept apart from `video-effects`: different engine (puppeteer plus RobustVideoMatting, not HyperFrames), 41 skills, and the existing plugin's nine effects stay as they are. Dropped: marketplace file, validator. |
| `social-media-skills-main.zip` | charlie947/social-media-skills @ 10ca79c, MIT, plugin `social-media-skills` 1.1.0 | `plugins/social-media` 1.1.0 (new) | Renamed to `social-media`. 16 `description: >` folded blocks flattened to one line each (text unchanged, verified with PyYAML) because `scripts/check_plugins.py` reads `key: value` lines. Dropped: marketplace file, banner, CONTRIBUTING, VERSIONS (folded into the CHANGELOG), `tests/` (tests the upstream README copy loop), validator. |
| `mod-maker-main.zip` | charlie947/mod-maker @ 05bb5ec, **no licence file** | 13 plugins, one per mod, upstream names and versions | Mods are Claude Code UI hooks (`hooks.json` with `modules`, TypeScript), terminal only, Claude Code 2.1.287+. Files unmodified except `office/plugin.json`, which gained `author` (validator warning). README and CHANGELOG added per mod, each README carrying the hooks, calls and env reads that `claude plugin validate` reports. Fake keys in the `secrets-guard` tests allow-listed in `.gitleaks.toml`. Not merged into one plugin: users pick mods one at a time, and several compete for the band above the prompt. The pattern scan found no network calls; `done-ping`, `safe-delete`, `show-it` and `mod-maker` run local processes (notifier, trash, opener, file listing) through `$.process.run`. |

Status (2026-10-29): see `changes/2026-10-29-charlie-hills-packs.md` for the checks run.
