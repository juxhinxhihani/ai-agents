---
name: mcp-server-design
description: Use when designing, building or reviewing an MCP server, its tools, resources or prompts, or when an agent misuses, misses or overloads an MCP tool.
---

# MCP server design

## Tools
- **Few, task-shaped tools** over one tool per API endpoint. `find_customer_orders` beats `get_customers` + `get_orders` + `filter`.
- Names are verbs in snake_case and unique across the server. Descriptions say what it does, when to use it and when not to, with one example input.
- Input schema: required vs optional fields, enums for closed sets, `description` on every field, sensible defaults, tight `maxLength` and numeric bounds.
- Mark read-only tools (`readOnlyHint`) and destructive ones (`destructiveHint`) so clients can ask for confirmation.
- Make writes idempotent (accept a client request id) so a retry is safe.

## Output
- Return only what the agent needs. Paginate with a cursor and a hard page size. Truncate long text and say that it was truncated and how to get the rest.
- Prefer concise structured content plus a short text summary over raw API dumps. Resolve ids to names.
- Errors are results, not crashes: say what failed, why, and what input would work ("`status` must be one of open, closed").

## Resources and prompts
Use resources for read-only documents addressed by URI; use prompts for reusable, user-invoked templates. Do not hide actions in resources.

## Security
- Authenticate every request (OAuth 2.1 with PKCE for remote servers, or a scoped token). Validate the audience of the token. Never pass a client's token through to another service.
- Authorise per tool and per object: a valid user can still not read another tenant's data. Least-privilege scopes.
- Validate inputs, cap sizes, rate-limit, and audit every call with the user and client id.
- Treat tool arguments and returned third-party text as untrusted (see `llm-app-safety`).

## Test
Write a transcript test per tool: a good call, a malformed call, a not-found, a too-large result, and an unauthorised user. Run the MCP inspector before release and pin dependency versions.
