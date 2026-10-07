---
name: react-standards
description: Use when writing or reviewing React + TypeScript components, hooks, forms, data fetching, accessibility or performance. Not for project layout (react-project-structure) or test strategy (react-testing).
---

# React + TypeScript standards

## TypeScript
- `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`. No `any`; use `unknown` + narrowing. Types for props are explicit; export them when reused.
- Validate untrusted data (API responses, URL params, storage) with zod and infer types from schemas.

## Components
- Function components, small and focused; derive values instead of syncing state with effects. `useEffect` only for synchronizing with external systems, always with cleanup.
- Lists have stable keys (ids, not indexes). No inline component definitions inside render.
- Controlled inputs through react-hook-form; schema validation with `zodResolver`; label above input, error text below with `aria-describedby`; disable submit while pending; show server errors.

## Data fetching (TanStack Query)
- Query keys from a factory per feature (`orderKeys.detail(id)`), `staleTime` set deliberately, mutations invalidate or update exact keys, optimistic updates roll back on error.
- Every screen renders loading (skeleton matching the layout), empty (what it is and how to fill it), error (message + retry) and success states.

## Accessibility (WCAG 2.2 AA)
- Semantic elements first (`button`, `a`, `nav`, `main`, `label`); ARIA only to fill gaps. Visible focus, logical tab order, focus moved into dialogs and restored after.
- Color contrast AA in light and dark; never color alone for meaning; respect `prefers-reduced-motion`.
- `eslint-plugin-jsx-a11y` in lint and axe in component/e2e tests.

## Performance
- Code-split routes and heavy components; memoize only measured hot paths (`useMemo`/`useCallback`/`memo`); virtualize long lists; images sized and lazy-loaded; avoid layout shift.
- Track Core Web Vitals (LCP < 2.5 s, INP < 200 ms, CLS < 0.1) in Playwright or Lighthouse CI for key pages.

## Security
- Never `dangerouslySetInnerHTML` with untrusted content (sanitize with DOMPurify if unavoidable). Tokens in httpOnly cookies or memory, not localStorage. CSP-compatible: no inline scripts or eval.
