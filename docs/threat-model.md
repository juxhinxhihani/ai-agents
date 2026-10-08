# Threat model (STRIDE)

Assets: client plugins and skills (confidential per client), user identities, OAuth tokens and PATs, GitHub tokens, publish rights, backups.

| Threat | Example | Controls |
|---|---|---|
| Spoofing | Stolen session cookie or token | `__Host-` cookies (Secure, HttpOnly, SameSite=Lax), 12h idle / 7d absolute sessions, hashed tokens, 1h access tokens, refresh rotation with reuse detection, invalid-token lockout |
| Spoofing | Malicious OAuth client | Redirect URI allowlist (claude.ai, claude.com, chatgpt.com, loopback), CIMD host allowlist + SSRF guards, consent screen showing app and redirect host, admin scope never granted to DCR/CIMD clients, admin can disable clients |
| Tampering | Modified plugin archive | sha256 in marketplace entries verified by Claude Code; content-addressed storage; publish needs publisher role + `catalog:publish` scope |
| Tampering | Malicious zip (zip slip, symlink, bomb) | Path, symlink, special file, setuid, size, entry count and ratio checks |
| Tampering | Prompt-injected chat saves a harmful skill through `save_skill` | Drafts go only to the caller's private inbox (scope `skills:draft`), are never served to anyone, show every file for review, and reach a plugin only when a publisher promotes them in the web UI (CSRF, role check, full publish validation); secret scan at save time; per-user caps (200 drafts, 60 MCP saves and 300 API saves per hour); audit events `draft.saved`, `draft.promoted`, `draft.discarded` |
| Repudiation | Who published or granted access | Audit log for login, consent, tokens, publish, yank, pins, users, grants, sampled MCP calls |
| Information disclosure | Client catalog names or content leak | 404 for hidden catalogs on marketplace, archives, bundles, API, MCP, UI (tested) |
| Information disclosure | Secrets in plugins | Built-in secret scan at publish, gitleaks in CI, `${VAR}` placeholders only |
| Information disclosure | Backups stolen | age encryption with an offline private key |
| Denial of service | Token or registration flooding | Rate limits per IP / client / token in PostgreSQL, request size limits, nginx timeouts |
| Elevation of privilege | CSRF on admin actions | Synchronizer token + Origin check on every POST, fresh session (12h) for admin pages, credentials revoked on privilege change |
| Elevation of privilege | XSS | Jinja2 autoescape, CSP `default-src 'self'` with nonces (verified in browser), HTMX eval disabled |

Residual risks: single admin bootstrap list in config; UI uploads and inbox promotions bypass code review (audited, publisher role required; `agent-hub export-plugin` brings them into git for review); single VPS.
