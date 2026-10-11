# ai-engineering

Standards for teams building agentic and LLM-powered features.

| Kind | Name | Use it to |
|---|---|---|
| skill | `writing-skills` | write a SKILL.md that triggers at the right time and stays small |
| skill | `agent-design` | decide agent vs workflow, split work across subagents, set tool permissions |
| skill | `mcp-server-design` | design MCP tools, schemas, errors, auth and output limits |
| skill | `prompt-evals` | build an eval set and gate prompt, skill or model changes on it |
| skill | `llm-app-safety` | defend against prompt injection, data leaks and unsafe tool use |
| agent | `skill-reviewer` | review a SKILL.md against `writing-skills` |
| agent | `agent-spec-reviewer` | review an agent definition or agent feature design |
| command | `/ai-engineering:new-skill` | scaffold a skill from a described workflow |
| command | `/ai-engineering:review-skill` | run the skill reviewer on a skill folder |
