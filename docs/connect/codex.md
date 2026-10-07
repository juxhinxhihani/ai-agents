# Codex (CLI, IDE)
1. Install the CLI and `agent-hub login`.
2. `agent-hub setup-codex` downloads every readable skill bundle into `~/.agents/skills` (folders marked `.agent-hub`; other folders are never touched). Re-run after releases.
3. Optional MCP server: `agent-hub setup-codex --write-mcp` adds `[mcp_servers.agent-hub] url = ".../mcp"` to `~/.codex/config.toml`; then `codex mcp login agent-hub` (OAuth) or set `bearer_token_env_var = "AGENT_HUB_TOKEN"`.
