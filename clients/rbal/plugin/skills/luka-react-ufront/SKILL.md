---
name: luka-react-ufront
description: Use when writing, reviewing or testing code in a Luka portal React micro-frontend (a single-spa "ufront" that uses the @rbal-modern-luka packages) - project layout and folder rules, TypeScript 4.9 and ESLint conventions, Emotion styling, en/sq translations, react-hook-form + yup forms, TanStack Query api hooks, tests and banking security rules. Overrides stack-react where they differ.
---

# Luka portal micro-frontends

## How to use this skill

- The rules below apply to every file of a Luka micro-frontend.
- Before you create or edit a file in `src/<folder>/`, read that folder's rules: `references/<folder>.md` in this skill (forms: `references/forms.md`, SVG and image icons: `references/themes.md`). The references link each other as `.claude/rules/<folder>.md`, the path they get inside a repository; here, read `references/<folder>.md`.
- When the repository has its own `AGENTS.md` or `.claude/rules/`, those win where they differ. To create them in a new micro-frontend, run `/client-rbal:setup-luka-ufront`.
- Where `stack-react` says otherwise (zod, strict TypeScript 5 options, feature folders, MSW, `userEvent`), follow this skill.

## What a micro-frontend is

A React 19 + TypeScript micro-frontend ("ufront") that the Luka portal shell mounts through single-spa (`src/singleSpaEntry.ts`). `src/Root.tsx` sets up React Query, the portal context, i18n, the router and toasts. Example: `teller-overview-ufront`.

## Commands

| Task                        | Command                                               |
| --------------------------- | ----------------------------------------------------- |
| Dev server                  | `npm start` (port in `vite.config.ts`, e.g. 5180)     |
| Type-check                  | `npx tsc --noEmit`                                    |
| Lint (fails on any warning) | `npm run lint`                                        |
| Format / check format       | `npm run fix-formatting` / `npm run check-formatting` |
| All tests / one file        | `npm test` / `npx vitest run <path>`                  |
| Build                       | `npm run build`                                       |

- If PowerShell blocks `npx` (execution policy), use `npx.cmd`.
- When you finish implementing, run the type-check and lint, and fix every error and warning. Don't run the tests.

## Tech stack

Stay within these versions; don't use APIs from newer majors:

- React 19, react-router-dom 6.30 (not v7), TanStack React Query 5, react-hook-form 7 + yup 1, Vitest 2, Prettier 2.
- TypeScript 4.9: no TS 5.x features such as `const` type parameters or `using`.
- Styling: Emotion (the `css` prop is enabled through `jsxImportSource`).
- SVGs: vite-plugin-svgr. SVGs import as React components (`./search.svg?react`) and render as inline `<svg>`.
- Check the internal packages before writing your own code:
  - `@rbal-modern-luka/ui-library`: legacy UI components (`Container`, `Stack`, `Text`, `Table`, `Modal`, ...). It isn't our design base: when `src/components` has its own version (e.g. `Button`), use ours, and don't copy the old look in new UI.
  - `@rbal-modern-luka/luka-portal-shell`: `useI18n`, `PortalContext` (logged-in user, permissions), HTTP helpers (`advisedFetch`, `jsonErrorHandler`, `HttpClientError`) and formatters (`formatAlbanianCurrency`, `formatIntlLocalDate`, ...).

## Project structure

`src/` has a fixed set of top-level folders. Create a folder only when its first file is needed, and ask before adding a top-level folder that isn't listed here.

| Folder          | What goes in it                                                       | Rules                         |
| --------------- | --------------------------------------------------------------------- | ----------------------------- |
| `api/`          | TanStack Query hooks in `queries/` and `mutations/`, plus `client.ts` | `references/api.md`           |
| `assets/`       | Static files grouped by type: `images/`, `svgs/`, `animations/`       | `references/assets.md`        |
| `components/`   | Reusable components, plus every form (even single-page ones)          | `references/components.md`, forms: `references/forms.md` |
| `contexts/`     | React contexts with their providers and hooks                         | `references/contexts.md`      |
| `hooks/`        | Hooks used by two or more pages or components                         | `references/hooks.md`         |
| `i18n/`         | All translations, one file per page or component, plus `common.ts`    | `references/i18n.md`          |
| `integrations/` | Third-party library setup, e.g. `reactQuery/reactQuery.ts`            | `references/integrations.md`  |
| `pages/`        | Route-level screens, plus components and hooks only that page uses    | `references/pages.md`         |
| `routes/`       | Route configuration (`routes.ts`)                                     | `references/routes.md`        |
| `themes/`       | Asset maps keyed by name: `svgs.ts`, `images.ts`, `animations.ts`     | `references/themes.md`        |
| `types/`        | Types of backend responses, one file per API domain                   | `references/types.md`         |
| `utils/`        | Reusable code grouped by kind: `helpers/`, `constants/`               | `references/utils.md`         |

The `src/` root also holds `singleSpaEntry.ts` (single-spa lifecycles), `Root.tsx` (providers and router) and `unit_tests/` (all tests, mirroring `src/`, plus the Vitest `setup.ts`).

Folder rules are mandatory and add to this file. If they conflict, follow the folder rules for files in that folder.

## Code conventions

- **Exports**: named exports only, no default exports.
- **Imports**:
  - Import components from `~/components` and pages from `~/pages`. Import assets through their subfolder's `index.ts` (`~/assets/images`). Import everything else by file path (`~/utils/helpers/generateUniqueId`).
  - Between top-level folders, use the `~/` alias (`~` = `src/`).
  - Inside a folder, import sibling files relatively (`./styles`), never through the folder's own `index.ts`.
- **Components**: function components written as arrow functions. Name the props type `<Component>Props`. Destructure every prop in the signature, with default values where they make sense; never use `...rest` or `{...props}`.
- **File names**: `PascalCase.tsx` for components and pages, `camelCase.ts` for hooks, utils and other modules. Keep companion files next to their owner: `styles.ts`, `types.ts`.
- **TypeScript**:
  - Use `type` for every object shape, never `interface`. Use `enum`s for fixed value sets, except component option props (`variant`, `size`, `rounded`, ...), which are string literal unions: `type ButtonSize = 'sm' | 'md'`.
  - No `any` (use `unknown` and narrow it) and no non-null `!` assertions.
  - No type assertions (`as`) unless strictly necessary.
  - Don't use `satisfies`: Prettier 2.7 can't parse it.
- **ESLint naming rules** (lint fails otherwise):
  - Boolean properties in types must start with `is`, `has`, `will`, `did`, `with` or `should`; `disabled` is the only exception. Write `isOpen`, not `open`.
  - Enum members use PascalCase.
  - Object literal keys must be camelCase, so `{ Component: Page }` fails. Keys containing `-`, `&`, `%` or `~` (e.g. `"&:hover"`) are exempt.
- **Property order**: when you destructure an object or return one, put data first (most important first), then booleans, then functions: `const { customer, accounts, isLoading, onRefresh } = useDashboard();`.
- **File size**: at most 200 lines of code per file; fewer is better. Split a larger file by responsibility, and decide for each piece whether it's a component, a helper, a global hook or other reusable code.
- **Comments and logs**: no `console.log`s, and comments only when necessary. When the user asks for a comment, it starts with `TODO` and says what is to be done.
- **Text**: every text the user sees is translated; never hardcode it.
  - All translations live in `src/i18n/` (one file per page, plus `common.ts` for reused text), always with both `en` and `sq`. There are no local translation files.
  - Render them with `tr()` from `useI18n()`, e.g. `tr(dashboard.title)`.
  - If you're unsure of an Albanian (`sq`) translation, write your best version and list it in your final summary for review.
- **Formatting values**: format money, numbers and dates with the luka-portal-shell formatters.
- **Styling**:
  - Style freely: hardcode any color, spacing, size, radius, shadow or font size. ui-library tokens and scales are optional, and its old designs aren't a reference.
  - The UI is modern, simple and very intuitive. It still feels like part of the Luka portal, not like a different, custom-looking application.
  - Always use Emotion `css`. Every page and component subfolder has a `styles.ts` exporting one `styles` object; import styles only from your own folder's `styles.ts`.
  - Apply styles with the `css` prop on DOM elements and `customStyle` on ui-library components.
- **State**: server data goes through React Query hooks in `api/`, and components never call `fetch` directly. Keep UI state local; use a context only when several distant components share it.
- **Forms**: react-hook-form + yup. Every form lives in `src/components/forms/` and is built with `FormWrapper`, `InputField` and a schema from `hookForm/validations/` (see `references/forms.md`).
- **Icons and images**: never import an asset in a page or component, and never use ui-library's `Icon`. Add the file to `src/assets/`, map it in `src/themes/`, and render it with `SvgIcon` or `ImageIcon` from `~/components`. Draw SVG icons with `currentColor` so they take the text color.
- **Skeleton loaders**: always render them through `ContentLoader` from `~/components`.
- **Notifications**: use `showSuccess`, `showError`, `showInfo` and `showWarning` from `~/utils/helpers/toast`, not react-toastify's `toast`.

## Testing

- When you finish implementing, always add or update the tests for what you changed. This covers components with behavior, hooks, utils and api hooks.
- Tests live in `src/unit_tests/`, which mirrors the folders of `src/`: the test for `src/utils/helpers/generateUniqueId.ts` is `src/unit_tests/utils/helpers/generateUniqueId.test.ts`.
- Import test APIs from `vitest` (`describe`, `it`, `expect`, `vi`). The globals aren't in the TypeScript config, so the type-check fails without the import.
- Use `@testing-library/react` (`render`, `screen`, `fireEvent`). `@testing-library/user-event` isn't installed.
- Without a provider, `useI18n()` renders every text as `???`. When a test checks text, wrap the component in `I18nContext.Provider` with `{ tr: translationsFactory("en"), lang: "en" }`.
- CI requires coverage of at least 70% branches/functions and 75% lines/statements. `*.styles.ts`, `*.i18n.ts`, `*.types.ts`, `types.ts` and `index.ts` are excluded.

## Security

This is a banking application.

- Never log, store or send customer or user data (`loggedUser`, account data, tokens) to the console, `localStorage` or third parties.
- Don't use `dangerouslySetInnerHTML`.
- Never put secrets, tokens or environment-specific URLs in code.

## Agent workflow

- Read the code the task touches, then implement. Don't deliberate at length: deep analysis, design options and questions are only for requirements complex or ambiguous enough to justify them. Work only from facts in the code, never from hypotheses.
- Before creating anything, check the project for what you can reuse: components, hooks, helpers, constants, types, translations and the internal packages.
- Write staff-level code: readable, maintainable and not over-engineered.
- When you change or add code, remove everything it leaves unused: imports, logic, JSX, styles, types, helpers, translations and files.
- Keep changes focused on the task: no unrelated refactors, renames or reformatting.
- Ask before adding or upgrading a dependency.
- Don't edit config files (`package.json`, `vite.config.ts`, `vitest.config.ts`, `tsconfig*.json`, `.eslintrc.js`) unless asked.

## Repository files and where rules change

- In a repository, `AGENTS.md` holds these global rules and `CLAUDE.md` only imports it (`@AGENTS.md`). `.claude/rules/<folder>.md` holds the folder rules, each with a `paths` glob that Claude Code and Copilot's Local agent load automatically. GitHub Copilot in VS Code reads the same files. Don't create copies in `.github/instructions`, `.github/skills`, `.cursor/rules` or nested `AGENTS.md` files.
- Change rules rarely: only when the user's request changes how something should be done from now on, never for a one-off or special case. If in doubt, don't. When you do, edit the file that owns the rule and say so in your final summary.
- A rule that should apply to every Luka micro-frontend belongs in this plugin too: tell the user so they can save it to the hub (`agent-hub save`, or the hub Inbox) and release a new plugin version.
