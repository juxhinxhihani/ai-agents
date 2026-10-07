# ADR 0004: Claude Code URL marketplaces with archive sources

Status: accepted (2026-10-07)

Decision: serve `/m/<catalog>/marketplace.json` per catalog; every plugin entry uses an `archive` source (`/p/<catalog>/<plugin>/<version>.zip`) pinned by sha256. Authentication: `headersHelper` on the marketplace `url` source (headers are reused for same-origin archives). Not on plugin entries (that would force per-install acceptance and disable auto-update).
Why: no git credentials on clients, per-user filtering on the server, immutable versions, integrity checked by Claude Code (verified in the phase 0 spike).
Limits: archive URLs must be HTTPS and non-loopback; cloud sessions on claude.ai/code do not install repo-declared marketplaces (use the MCP connector or `init-repo --cloud-sync`).
