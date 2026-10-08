# client-rbal

Client plugin for RBAL, served by Agent Hub in the `client-rbal` catalog to members granted access.

| Kind | Items |
|---|---|
| Skills | `luka-react-ufront`: Luka portal React micro-frontend standards. `SKILL.md` holds the global rules; `references/<folder>.md` holds one rule file per `src/` folder (api, assets, components, contexts, forms, hooks, i18n, integrations, pages, routes, themes, types, utils) |
| Commands | `/client-rbal:setup-luka-ufront [app name]`: writes `AGENTS.md`, `CLAUDE.md` and `.claude/rules/` into a micro-frontend repository (Claude Code and GitHub Copilot read them), showing diffs before overwriting |

`instructions.md` is what the hub's MCP `get_instructions` tool returns for this plugin. Precedence: the repository's own `AGENTS.md` / `.claude/rules` win, then this plugin, then stack plugins (it overrides `stack-react` where they differ), then core.

The reference files keep their `paths` frontmatter, so they are valid `.claude/rules` files when copied into a repository.

Source: the agent setup of `teller-overview-ufront` (AGENTS.md and `.claude/rules`, 2026-10-08), with the app-specific values (name, port, base path) turned into examples.
