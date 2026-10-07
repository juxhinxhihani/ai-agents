# Claude Code
1. `curl -fsSL https://agents.ai.codalhub.com/install.sh -o install-agent-hub.sh && less install-agent-hub.sh && sh install-agent-hub.sh`
2. `agent-hub login` (device code in the browser), then `agent-hub setup-claude` (backs up and merges `~/.claude/settings.json`: marketplaces `agent-hub-<catalog>` with `headersHelper: agent-hub-token` and `autoUpdate: true`, enables `core`).
3. Start `claude`; plugins install at session start. More plugins: `claude plugin install stack-dotnet@agent-hub-standards`.
4. Repositories: `agent-hub init-repo . --client <slug>` writes project settings and the CLAUDE.md/AGENTS.md block.
Servers and CI: `echo "$AGENT_HUB_TOKEN" | agent-hub login --with-token` (PAT with catalog:read), or export `AGENT_HUB_TOKEN` when the helper is declared in user settings.
Cloud sessions (claude.ai/code): use the claude.ai connector, or `agent-hub init-repo --cloud-sync`.
