# Client RBAL rules (client plugin)
These rules override stack and core plugins when they conflict (the repository's own CLAUDE.md / AGENTS.md still wins).
- Luka portal micro-frontends (React, single-spa, `@rbal-modern-luka/*` packages): follow the `luka-react-ufront` skill and read the folder rule in its `references/` before editing a file in `src/<folder>/`. It replaces stack-react where they differ: react-hook-form + yup (not zod), TypeScript 4.9, react-router-dom 6.30, Emotion, Vitest 2 with tests in `src/unit_tests/`, its folder layout.
- This is banking software: never log, store or send customer or user data (console, localStorage, third parties); no `dangerouslySetInnerHTML`; no secrets, tokens or environment-specific URLs in code.
- Every user-visible text is translated in `src/i18n/` with both `en` and `sq`.
- New micro-frontend repository: run `/client-rbal:setup-luka-ufront` to write `AGENTS.md`, `CLAUDE.md` and `.claude/rules/` (also read by GitHub Copilot).
