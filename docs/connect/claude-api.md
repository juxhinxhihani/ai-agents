# Claude API (Messages API MCP connector)
Create a PAT with scope `mcp` (hub UI, Tokens) and export it as `AGENT_HUB_TOKEN`. Add `skills:draft` if the model may save drafts to your inbox with `save_skill`.
```python
import os
import anthropic

client = anthropic.Anthropic()
response = client.beta.messages.create(
    model="claude-opus-5-5",
    max_tokens=2048,
    betas=["mcp-client-2025-11-20"],
    mcp_servers=[{"type": "url", "url": "https://agents.ai.codalhub.com/mcp", "name": "agent-hub",
                  "authorization_token": os.environ["AGENT_HUB_TOKEN"]}],
    tools=[{"type": "mcp_toolset", "mcp_server_name": "agent-hub"}],
    messages=[{"role": "user", "content": "List my Agent Hub skills."}],
)
print(response.content)
```
Skills API: export your Anthropic key as `ANTHROPIC_API_KEY`, then `agent-hub push-claude-skills --catalog standards` uploads each skill (new skill or new version) with your own key; the hub never stores it.
