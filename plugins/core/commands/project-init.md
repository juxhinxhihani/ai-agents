---
description: Wire this repository to Agent Hub and the team standards (settings, CLAUDE.md, AGENTS.md, quality kit)
argument-hint: "[client slug]"
---
Set up this repository for the team standards. Client: $ARGUMENTS

1. Load the `repo-bootstrap` skill and follow it.
2. Prefer `agent-hub init-repo . --client <slug>` when the CLI is installed; show the diff and wait for my approval before writing.
3. Keep every existing line of CLAUDE.md, AGENTS.md, .gitignore and .claude/settings.json; only add or update the managed blocks.
4. Finish with the list of files changed and the manual steps left (secrets to export, hooks to install).
