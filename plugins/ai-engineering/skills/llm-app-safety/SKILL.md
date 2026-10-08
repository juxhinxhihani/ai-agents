---
name: llm-app-safety
description: Use when building or reviewing an LLM app, agent, RAG system or MCP integration that reads untrusted text, calls tools, handles personal data or can take actions, or when asked about prompt injection.
---

# LLM app safety

## Threats to plan for
- **Prompt injection**: instructions hidden in web pages, emails, documents, tool output, file names or issues. Direct (the user) and indirect (content the agent reads).
- **Data exfiltration**: the model is tricked into putting secrets or private data into a URL, an image link, an email or a tool call.
- **Excessive agency**: a tool can do more than the task needs.
- **Leaked secrets and PII** in prompts, logs, traces and eval sets.

## The rule of three
An agent that has all three at once is exploitable: access to **private data**, exposure to **untrusted content**, and a way to **communicate outward**. Remove at least one. Split the system so the component that reads untrusted text has no outward channel and no private data.

## Controls
1. **Untrusted by default**: wrap external text in clear delimiters and tell the model it is data. This helps but does not prevent attacks, so never rely on it alone.
2. **Least privilege**: scope tokens per tool and per task, read-only where possible, short-lived credentials, no shared admin keys.
3. **Confirm outward and irreversible actions** with the human, showing the exact payload (recipient, URL, command).
4. **Constrain outputs**: validate structured output against a schema, allow-list domains for links and fetches, strip markdown images from untrusted output.
5. **Sandbox code execution**: no network or an allow-list, a read-only file system outside a work directory, resource limits.
6. **Protect data**: redact PII and secrets before logging or sending to a model, set retention, keep secrets out of prompts and out of evals.
7. **Log and alert**: record tool calls with user, inputs and outcome; alert on unusual volume or blocked actions.

## Review questions
- What is the worst thing a malicious web page could make this agent do?
- Which tools are read-only? Which can send, delete or pay?
- Where does private data flow, and where can it leave?
- Is there a red-team case set (injection strings, exfiltration attempts) in the evals? See `prompt-evals`.
