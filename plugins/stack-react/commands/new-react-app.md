---
description: Scaffold a Vite + React + TypeScript app with strict lint, types and tests that pass
argument-hint: "<name>"
---
Create a new React app named $ARGUMENTS.

1. Check `node --version` (Node 20.19+ or 22.12+) and that the folder does not exist.
2. Run `"${CLAUDE_PLUGIN_ROOT}/scripts/new-react-app.sh" $ARGUMENTS`. It runs create-vite (react-ts), applies strict tsconfig flags, the ESLint flat config (type-aware, hooks, jsx-a11y), Prettier and Vitest + Testing Library, then lints, type-checks, tests and builds.
3. Then restructure into `src/app`, `src/features`, `src/shared` per react-project-structure, add DESIGN.md tokens (design-taste-frontend skill) and Playwright per react-testing.
4. Report the result. Do not commit unless asked.
