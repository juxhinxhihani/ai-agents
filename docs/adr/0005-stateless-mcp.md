# ADR 0005: Stateless MCP over Streamable HTTP

Status: accepted (2026-10-07)

Decision: the MCP server uses the SDK's low-level `Server` with `stateless_http=True` and JSON responses, behind our own bearer authentication wrapper; tools, resources and prompts are computed per request from the caller's grants.
Why: works with multiple gunicorn workers without sticky sessions; no server-to-client features are needed (read-only tools); per-user filtering stays in one place.
Consequences: no sampling/elicitation; every request is authenticated and rate limited individually.
