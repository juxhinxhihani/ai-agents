---
description: 'Use when creating or editing a page in src/pages: one PascalCase subfolder per page, its files (Page.tsx, types.ts, usePage.ts, index.ts), the root index.ts barrel, page-only components as files or subfolders, tests in unit_tests.'
paths:
  - 'src/pages/**'
---

# src/pages

## Layout

One subfolder per page. Folder names in `src/pages` start with an uppercase letter (`Dashboard`, `Login`):

```text
pages/
  index.ts                    re-exports every page: export * from './Dashboard';
  Dashboard/
    Dashboard.tsx             the page (JSX)
    styles.ts                 the styles object for this page and its single-file components
    types.ts                  every type of the page
    useDashboard.ts           only when the logic is longer than 20 lines
    index.ts                  export { Dashboard } from './Dashboard';
    DashboardHeader.tsx       page-only component, small enough for one file
    DashboardFilters/         page-only component with its own logic
      DashboardFilters.tsx
      styles.ts
      types.ts
      useDashboardFilters.ts
```

- Every page folder has `Dashboard.tsx`, `styles.ts`, `types.ts` and `index.ts`.
- When the page's logic is longer than 20 lines, move it to `useDashboard.ts` and keep only the JSX in `Dashboard.tsx`.
- Every subfolder has its own `styles.ts` exporting one `styles` object written with Emotion `css`. Files import styles only from their own folder's `styles.ts`, never from another subfolder.
- The page's text, including that of its page-only components, goes in the page's file in `src/i18n/` (`dashboard.ts`), never in a local file.
- Add every new page to `pages/index.ts` in the same change. Other folders import pages from `~/pages`.

## Page-only components

- A component that only this page needs, and that isn't meant to be shared, stays in the page folder, never in `src/components`. Name it after the page, e.g. `DashboardHeader.tsx`. Forms are the exception: they always live in `src/components/forms/`.
- Choose the shape per component:
  - **One file** (`DashboardHeader.tsx`) when it's small. Its types go in the page's `types.ts`.
  - **A subfolder** (`DashboardFilters/`) when its logic is longer than 20 lines, or the page has many such components. The subfolder has its own main file (JSX), `types.ts`, and a hook (`useDashboardFilters.ts`) for the logic.
- The page's `index.ts` exports only the page, so page-only components stay private to the folder.

## Tests

Tests mirror this folder in `src/unit_tests/pages/`, e.g. `src/unit_tests/pages/Dashboard/Dashboard.test.tsx` and `src/unit_tests/pages/Dashboard/DashboardFilters/useDashboardFilters.test.ts`.
