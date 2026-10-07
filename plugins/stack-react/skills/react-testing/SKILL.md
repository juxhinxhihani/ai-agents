---
name: react-testing
description: Use when writing or reviewing tests for React apps - Vitest unit/component tests with Testing Library, MSW for HTTP mocking, Playwright end-to-end tests with accessibility checks and screenshots. Not for backend tests.
---

# React testing

## Layers
- Unit (Vitest): pure functions, hooks with `renderHook`, zod schemas.
- Component (Vitest + Testing Library + jsdom/happy-dom): render with providers, interact via `userEvent`, assert what the user sees (`getByRole`, `findByText`). Never assert implementation details or snapshots of whole trees.
- HTTP: MSW handlers per feature (`features/<x>/mocks.ts`), `server.listen({ onUnhandledRequest: 'error' })`; test success, empty, error and slow responses.
- End-to-end (Playwright): critical journeys only, `getByRole` locators, no fixed sleeps; run in Chromium (plus WebKit for Safari users); desktop 1440 and mobile 390 viewports, light and dark color schemes; save screenshots per the frontend-playwright-testing skill; `@axe-core/playwright` scan per page (no serious/critical violations).

## Conventions
- File next to the code (`OrderForm.test.tsx`); describe behavior in test names ("shows an error when the email is invalid").
- One `renderWithProviders` helper (QueryClient with retries off, Router, theme).
- Coverage via `vitest --coverage` (v8); aim for 80% on changed files; never test third-party libraries.
- CI: `npm run lint && npm run typecheck && npm test -- --run && npx playwright test`.
