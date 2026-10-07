# Claude Code
1. `curl -fsSL https://agents.ai.codalhub.com/install.sh -o install-agent-hub.sh && less install-agent-hub.sh && sh install-agent-hub.sh`
2. `agent-hub login` (device code in the browser), then `agent-hub setup-claude` (backs up and merges `~/.claude/settings.json`: marketplaces `agent-hub-<catalog>` with `headersHelper: agent-hub-token` and `autoUpdate: true`, enables `core`).
3. Start `claude`; plugins install at session start. More plugins: `claude plugin install stack-dotnet@agent-hub-standards`.
4. Repositories: `agent-hub init-repo . --client <slug>` writes project settings and the CLAUDE.md/AGENTS.md block.
Servers and CI: `echo "$AGENT_HUB_TOKEN" | agent-hub login --with-token` (PAT with catalog:read), or export `AGENT_HUB_TOKEN` when the helper is declared in user settings.
Cloud sessions (claude.ai/code): use the claude.ai connector, or `agent-hub init-repo --cloud-sync`.

## Save your own skills to the hub
- `agent-hub import --dry-run` lists every skill in `~/.claude/skills`, `~/.codex/skills` and `~/.agents/skills` (or the folders and `.skill` files you pass) as: new, changed vs hub, already in the hub, already in your inbox, invalid, or synced from the hub (folders with `.agent-hub`, never uploaded). `agent-hub import` uploads the new and changed ones as drafts.
- `agent-hub save ./my-skill --note "why"` saves one skill folder or `.skill` file.
- Review drafts in the hub UI under **Inbox**, then add them to a plugin (or create a plugin) in one step. Symlinked files inside a skill folder are skipped, and secrets are rejected.
- Keep git as the source of truth: `agent-hub export-plugin standards/core` (from the repository root) writes the hub's current version into `plugins/core/` so you can review `git diff` and commit; the next tag release then keeps the new skills.
- Sign-ins made before the inbox existed lack `skills:draft`: run `agent-hub login` again. PATs need `skills:draft` (save) plus `catalog:read` and `skills:read` (compare with the hub).
