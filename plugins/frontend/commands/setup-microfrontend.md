---
description: Write AGENTS.md, CLAUDE.md and .claude/rules for a React micro-frontend from the react-microfrontend skill (read by Claude Code and GitHub Copilot)
argument-hint: "[app name, e.g. orders-ufront]"
---
Set up this repository's agent files from the `react-microfrontend` skill. App: $ARGUMENTS

1. Load the `react-microfrontend` skill. Read `package.json` and `vite.config.ts` for the app name, the dev server port, the `base` path and the real names of the portal shell and UI library packages; use the app name given above when there is one.
2. `.claude/rules/<folder>.md`: one file per file in the skill's `references/` folder, copied as is (frontmatter included). Replace only the placeholders with this repository's values: `@company/portal-shell`, `@company/ui-library` and the example app name `orders-ufront`.
3. `AGENTS.md`: the skill's rules from "What a micro-frontend is" to the end, titled with this app's name, with this app's dev port in the commands table, the real package names, the folder table's "Rules" column pointing to `.claude/rules/<folder>.md`, and without the "How to use this skill" section.
4. `CLAUDE.md`: exactly these two lines, separated by a blank line: `<!-- Claude Code entry point. Edit AGENTS.md, not this file. -->` and `@AGENTS.md`.
5. Never overwrite silently. For each file that already exists, show the diff and wait for my approval. Keep repository-specific rules the skill doesn't have, and list them at the end so I can decide whether they belong in the plugin for every micro-frontend.
6. Finish with the files written, the values you filled in, and anything you could not determine.
