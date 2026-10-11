# Changelog

## 1.1.0

- business-tech-docs-word: every section that follows a framework states it ("Based on <Framework>: <how>"), and the first page lists the frameworks with their sections. Application documents in `<api-project>/docs/` are left to `/code-scan:scan`.
- fullstack-quality-gate: after merge, run `/code-scan:scan` to update the Security Scan Findings and Project Documentation Word documents.

## 1.0.0

- First release: skills migrated from ~/skills (folders identical to their .skill zips), repo-bootstrap rewritten for `agent-hub init-repo`, quality kit added as templates (monorepo-aware gate, review freshness check, 20-word commit rule, pinned MCP versions), SessionStart context hook, review agents and commands.
