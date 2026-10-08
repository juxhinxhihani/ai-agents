---
description: Write AGENTS.md, CLAUDE.md and .claude/rules for a Luka portal micro-frontend from the luka-react-ufront skill (read by Claude Code and GitHub Copilot)
argument-hint: "[app name, e.g. teller-overview-ufront]"
---
Set up this repository's agent files from the `luka-react-ufront` skill. App: $ARGUMENTS

1. Load the `luka-react-ufront` skill. Read `package.json` and `vite.config.ts` for the app name, the dev server port and the `base` path; use the app name given above when there is one.
2. `.claude/rules/<folder>.md`: one file per file in the skill's `references/` folder, copied as is (frontmatter included). Replace only the example app values (`teller-overview-ufront`, port 5180, `/ufronts/teller-overview-ufront/`) with this app's values.
3. `AGENTS.md`: the skill's rules from "What a micro-frontend is" to the end, titled with this app's name, with this app's dev port in the commands table, the folder table's "Rules" column pointing to `.claude/rules/<folder>.md`, and without the "How to use this skill" section.
4. `CLAUDE.md`: exactly these two lines, separated by a blank line: `<!-- Claude Code entry point. Edit AGENTS.md, not this file. -->` and `@AGENTS.md`.
5. Never overwrite silently. For each file that already exists, show the diff and wait for my approval. Keep repository-specific rules the skill doesn't have, and list them at the end so I can decide whether they belong in the plugin for every micro-frontend.
6. Finish with the files written, the values you filled in, and anything you could not determine.
