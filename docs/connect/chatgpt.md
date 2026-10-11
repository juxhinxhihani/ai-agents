# ChatGPT (developer mode connectors)
1. Settings, Apps and Connectors, Advanced settings: turn on Developer mode (Pro, Team, Enterprise, Edu).
2. Create a connector: name `Agent Hub`, MCP server URL `https://agents.ai.codalhub.com/mcp`, authentication OAuth.
3. Sign in with GitHub on the hub and approve. ChatGPT uses its Client ID Metadata Document (`https://chatgpt.com/oauth/client.json`) because the hub advertises `client_id_metadata_document_supported` and sends `iss`; dynamic registration works too.
4. Ask "Search Agent Hub for commit rules". `search` and `fetch` follow the OpenAI schemas (structuredContent plus JSON text).
5. Ask "Save this as a skill in Agent Hub" to put a draft in your hub Inbox for review (scope `skills:draft`, requested on connect).
