# core

Team-wide engineering standards for every repository and every AI client.

| Kind | Items |
|---|---|
| Skills | git-branch-commit-conventions, fullstack-quality-gate (stack-aware), business-tech-docs-word, observability-logging-grafana, k6-perf-hub, architecture-canvas, repo-bootstrap, brainstorming (only when you type `/core:brainstorming`; adapted from obra/superpowers, MIT) |
| Commands | `/core:project-init`, `/core:quality-gate`, `/core:change-record` |
| Agents | code-reviewer (severity-tagged), security-reviewer (OWASP/CWE) |
| Hook | SessionStart: adds the global principles, commit rules, precedence and skill list (no network, under 50 ms) |
| Templates | CLAUDE.md / AGENTS.md block, PR template, .gitignore block, quality kit (gate, commit guard, commit-msg hook, pre-commit, MCP config, docs templates) |

`instructions.md` is what the hub's MCP `get_instructions` tool returns for this plugin.

Release: tag `core/vX.Y.Z` on main; CI validates, zips and publishes to the `standards` catalog.
