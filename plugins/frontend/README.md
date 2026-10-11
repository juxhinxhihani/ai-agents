# frontend

Standards for React micro-frontends that a portal shell mounts through single-spa.

| Kind | Items |
|---|---|
| Skills | `react-microfrontend`: `SKILL.md` holds the global rules; `references/<folder>.md` holds one rule file per `src/` folder (api, assets, components, contexts, forms, hooks, i18n, integrations, pages, routes, themes, types, utils) |
| Commands | `/frontend:setup-microfrontend [app name]`: writes `AGENTS.md`, `CLAUDE.md` and `.claude/rules/` into a micro-frontend repository (Claude Code and GitHub Copilot read them), showing diffs before overwriting |

`instructions.md` is what the hub's MCP `get_instructions` tool returns for this plugin; every rule in it is scoped to micro-frontend repositories. In those repositories this plugin replaces `stack-react` where they differ (yup, TypeScript 4.9, react-router 6.30, tests in `src/unit_tests/`): enable `frontend` there instead of `stack-react`. The repository's own `AGENTS.md` / `.claude/rules` still win.

The reference files keep their `paths` frontmatter, so they are valid `.claude/rules` files when copied into a repository. `@company/portal-shell` and `@company/ui-library` are placeholders for each repository's real package names.

Release: tag `frontend/vX.Y.Z` on main; CI validates, zips and publishes to the `standards` catalog.
