# ADR 0003: Opaque tokens instead of JWT

Status: accepted (2026-10-07)

Decision: access, refresh and personal access tokens are 256-bit random strings with visible prefixes (`ah_at_`, `ah_rt_`, `ah_pat_`), stored only as SHA-256.
Why: the hub is both issuer and resource server, so introspection is a local query; revocation and user deactivation take effect immediately; no key management or signature validation bugs; tokens leak no claims.
Cost: one indexed lookup per request (cheap at this scale).
