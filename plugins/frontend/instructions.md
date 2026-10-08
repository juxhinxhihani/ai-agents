# Frontend rules (React micro-frontends)
Applies only to React micro-frontends that a portal shell mounts through single-spa (`src/singleSpaEntry.ts`, `@company/portal-shell` and `@company/ui-library` packages, named differently in each repository's `package.json`).
- Follow the `react-microfrontend` skill and read the folder rule in its `references/` before editing a file in `src/<folder>/`. In these repositories it replaces stack-react where they differ: react-hook-form + yup (not zod), TypeScript 4.9, react-router-dom 6.30, Vitest 2 with tests in `src/unit_tests/`, its folder layout.
- These apps are banking software: never log, store or send customer or user data (console, localStorage, third parties); no `dangerouslySetInnerHTML`; no secrets, tokens or environment-specific URLs in code.
- Every user-visible text is translated in `src/i18n/` with both `en` and `sq`.
- New micro-frontend repository: run `/frontend:setup-microfrontend` to write `AGENTS.md`, `CLAUDE.md` and `.claude/rules/` (also read by GitHub Copilot).
