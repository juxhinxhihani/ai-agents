# OpenAI API (Responses API, Agents SDK)
PAT with scope `mcp` in `AGENT_HUB_TOKEN`.
```python
import os
from openai import OpenAI

client = OpenAI()
response = client.responses.create(
    model="gpt-5",
    tools=[{"type": "mcp", "server_label": "agent-hub", "server_url": "https://agents.ai.codalhub.com/mcp",
            "authorization": os.environ["AGENT_HUB_TOKEN"], "require_approval": "never",
            "allowed_tools": ["search", "fetch", "list_skills", "get_skill", "get_instructions"]}],
    input="List my Agent Hub skills.",
)
print(response.output_text)
```
