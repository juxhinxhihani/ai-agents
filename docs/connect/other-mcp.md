# Other MCP clients (Cursor, VS Code, MCP Inspector)
- URL: `https://agents.ai.codalhub.com/mcp` (Streamable HTTP, stateless, JSON responses).
- OAuth: discovery from `/.well-known/oauth-protected-resource/mcp`; PKCE S256; CIMD or DCR; loopback redirects allowed for native apps.
- Without OAuth: header `Authorization: Bearer ah_pat_...` (PAT with `mcp` scope).
- Inspector: `npx @modelcontextprotocol/inspector`, transport Streamable HTTP, URL above.
