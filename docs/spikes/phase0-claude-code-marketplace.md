# Phase 0 spike results (2026-10-07)

Claude Code 2.1.285, macOS. Local HTTPS server on LAN IP 192.168.18.110:8443, own CA via `NODE_EXTRA_CA_CERTS`, isolated `CLAUDE_CONFIG_DIR`.

## Confirmed
| Check | Result |
|---|---|
| `url` marketplace source + `headersHelper` in user settings | Helper runs without prompt, marketplace fetch carries `Authorization: Bearer` |
| `archive` plugin source on same origin | Download carries helper headers (same scheme/host/port) |
| `sha256` pin | Mismatch refused: "Plugin archive integrity check failed ... The archive was not installed" |
| Version bump via marketplace refresh | `claude plugin update` moves 1.0.0 -> 1.1.0 |
| Bearer check | No header -> 401, helper header -> 200 |
| Settings-declared marketplace | Registered at session start (reconcile), also in `-p` runs. Plain `claude plugin install` does not see it until a session has reconciled |

## Not confirmed (needs a logged-in session, Phase 10)
- `enabledPlugins` auto-download of a not-yet-cached archive plugin at session start (headless run without login exited before download).

## Design constraints from docs
- `archive` URL must be `https://` and not loopback, link-local or cloud metadata. Local dev and CI e2e for Claude Code installs need a non-loopback host (LAN or docker network IP) and a test CA.
- Put `headersHelper` on the marketplace `url` source only. On an entry it requires `"strict": false`, per-install user acceptance, and background auto-update skips the plugin.
- Helper: <= 10 s, one JSON object, output reused up to 60 s. Runs from user settings without asking; from project settings only after workspace trust.
- Credential-looking env vars (e.g. `AGENT_HUB_TOKEN`) are stripped when the helper is declared in project settings. The helper must read tokens from Keychain/credentials file; `AGENT_HUB_TOKEN` env works only with user-settings helpers.
- `autoUpdate` for third-party marketplaces defaults to false; set `"autoUpdate": true` on the `extraKnownMarketplaces` entry. Background pass runs up to 10 min after the first message; new versions load next launch.
- Entries have no audience field: one marketplace URL per catalog, filtered server-side (already the design).
- `marketplace.json` <= 5 MiB, 10 s; archive <= 256 MiB, 120 s, <= 5 redirects, cross-origin redirects drop headers.

## Cloud sessions (claude.ai/code)
- Do not install plugins or marketplaces declared in repo `.claude/settings.json` (needs trust dialog, never shown in cloud). User settings not read.
- Do read repo `.claude/skills/`, `.mcp.json`, hooks, CLAUDE.md, and load skills enabled on claude.ai.
- claude.ai MCP connectors work in cloud sessions regardless of network allowlist (traffic via Anthropic).
- Fallback chosen: MCP connector (`/mcp`) for cloud sessions, plus optional `.skill` upload to claude.ai.

## Sources (fetched 2026-10-07)
- https://code.claude.com/docs/en/plugins/create-marketplace
- https://code.claude.com/docs/en/plugins/marketplace-reference
- https://code.claude.com/docs/en/plugins/host-marketplace
- https://code.claude.com/docs/en/plugins/loading
- https://code.claude.com/docs/en/settings-reference (extraKnownMarketplaces)
- https://code.claude.com/docs/en/settings (Settings in cloud sessions)
- https://code.claude.com/docs/en/claude-code-on-the-web
- https://code.claude.com/docs/en/cloud-environments
- https://code.claude.com/docs/en/network-config
