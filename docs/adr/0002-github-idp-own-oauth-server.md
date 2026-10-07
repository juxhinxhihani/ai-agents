# ADR 0002: GitHub as identity provider, own OAuth 2.1 authorization server

Status: accepted (2026-10-07)

## Context
MCP clients (claude.ai, ChatGPT, Inspector) need an authorization server that supports protected resource metadata, PKCE, resource indicators, and dynamic registration or Client ID Metadata Documents. Options: Keycloak, Auth0/Okta, Cloudflare Access, or our own.
## Decision
GitHub OAuth proves identity (free, every developer has it; allowlist and groups in the hub, org/team sync optional). The hub implements the OAuth 2.1 server itself with Authlib helpers (PKCE), covering CIMD, DCR (restricted redirect hosts), device flow, refresh rotation with reuse detection and RFC 9207 `iss`.
## Alternatives
Keycloak: another stateful service to run and patch. Auth0/Okta: cost, and DCR/CIMD support for MCP must be configured carefully. Cloudflare Access: does not issue tokens MCP clients can use with discovery.
## Consequences
More code to own, mitigated by a fully unit-tested authorize matrix and integration tests for every grant.
