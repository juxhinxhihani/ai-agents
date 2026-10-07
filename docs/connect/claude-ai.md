# claude.ai (web, desktop, mobile, Claude Code on the web)
1. Settings, Connectors, Add custom connector. Name `Agent Hub`, URL `https://agents.ai.codalhub.com/mcp`.
2. Connect: sign in with GitHub on the hub, approve the consent screen (scope `mcp`).
3. Enable the connector in a chat and ask "List the skills in Agent Hub".
Callback `https://claude.ai/api/mcp/auth_callback` (and claude.com) is allowed; Claude registers itself with dynamic client registration.
Verify: hub UI, Audit log, `oauth.client.registered`, `oauth.consent.granted`, `oauth.token.issued`.
