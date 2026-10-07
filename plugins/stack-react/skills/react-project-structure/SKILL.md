---
name: react-project-structure
description: Use when creating a React app, adding a feature or page, or deciding where React code, state, routes and shared UI belong. Not for styling decisions (see design skills) or tests (react-testing).
---

# React project structure

```
src/
  app/            providers (QueryClient, Router, Theme), routes, error boundary, app shell
  features/
    <feature>/    api.ts (queries/mutations), components/, hooks/, schemas.ts (zod), types.ts, index.ts (public API)
  shared/
    ui/           design-system components (Button, Input, Dialog, Table) built on DESIGN.md tokens
    lib/          http client, formatting, utilities with tests
    hooks/        generic hooks
  styles/         tokens.css (CSS variables, light and dark), global.css
  main.tsx
tests/e2e/        Playwright specs
```

## Rules
- A feature imports other features only through their `index.ts`. `shared/` never imports from `features/`.
- Routing: file or config based (React Router / TanStack Router), lazy-load routes (`lazy()`), one route module per page, route-level error boundaries.
- State: server state in TanStack Query only (no copying into global stores); URL state for filters/pagination; local `useState`/`useReducer` for UI; a global store (Zustand) only for true app-wide client state.
- Data access goes through `features/<x>/api.ts` with typed responses validated by zod at the boundary.
- Environment config via `import.meta.env` with a zod-validated `env.ts`; never ship secrets to the browser.
- Absolute imports with a `@/` alias; no deep relative chains (`../../../`).

## Scaffold
`/stack-react:new-react-app <name>` runs `${CLAUDE_PLUGIN_ROOT}/scripts/new-react-app.sh <name>`: Vite + React + TypeScript, then applies the strict tsconfig, ESLint flat config, Prettier and Vitest setup from `templates/`, installs, lints, type-checks, tests and builds.
