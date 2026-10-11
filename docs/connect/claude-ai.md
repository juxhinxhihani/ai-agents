# claude.ai (web, desktop, mobile, Claude Code on the web)
1. Settings, Connectors, Add custom connector. Name `Agent Hub`, URL `https://agents.ai.codalhub.com/mcp`.
2. Connect: sign in with GitHub on the hub, approve the consent screen (scope `mcp`).
3. Enable the connector in a chat and ask "List the skills in Agent Hub".
4. To keep a workflow, prompt or checklist for later, ask "Save this as a skill in Agent Hub". The `save_skill` tool puts a draft in your hub Inbox (`/inbox`); nothing is published until you review it there and add it to a plugin. `list_drafts` shows what is waiting.

The connection asks for scopes `mcp` (read skills) and `skills:draft` (save drafts to your own inbox). Connectors added before the inbox existed only have `mcp`: disconnect and connect again to approve `skills:draft`.
Callback `https://claude.ai/api/mcp/auth_callback` (and claude.com) is allowed; Claude registers itself with dynamic client registration.
Verify: hub UI, Audit log, `oauth.client.registered`, `oauth.consent.granted`, `oauth.token.issued`.
