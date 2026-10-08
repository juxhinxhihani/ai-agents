---
description: 'Use when creating or editing a reusable component in src/components: one lowercase subfolder per component, its files (Component.tsx, types.ts, index.ts, useComponent.ts), the root index.ts barrel, props-driven behavior, tests in unit_tests.'
paths:
  - 'src/components/**'
---

# src/components

Components here are reused or could be reused. A component here is never specific to one page, except forms, which always live in `forms/` (see `.claude/rules/forms.md`).

## Layout

One subfolder per component. The folder name is the component name in camelCase, so it starts with a lowercase letter:

```text
components/
  index.ts           re-exports every component: export * from './button';
  button/
    Button.tsx       the component (JSX)
    styles.ts        the styles object for this component
    types.ts         every type of the component: ButtonProps, hook types, ...
    index.ts         export { Button } from './Button'; export type { ButtonProps } from './types';
    useButton.ts     only when the logic is longer than 20 lines
```

- Every component folder has `Button.tsx`, `styles.ts`, `types.ts` and `index.ts`.
- When the logic (state, effects, handlers, derived values) is longer than 20 lines, move it to `useButton.ts` and keep only the JSX in `Button.tsx`.
- `styles.ts` exports one `styles` object written with Emotion `css`. A component imports styles only from its own `styles.ts`, never from another subfolder.
- Text usually comes in through props. If the component needs its own text, it goes in its own file in `src/i18n/` (`button.ts`), never in a local file.
- Re-export types with `export type { ... }`; `isolatedModules` rejects a plain `export { ButtonProps }`.
- Some components are grouped by kind in a folder, each still in its own subfolder: `layouts/` (below), `hookForm/` and `forms/` (see `.claude/rules/forms.md`). The root `index.ts` re-exports them from their subfolder, e.g. `export * from './layouts/mainWrapper';`.

## Imports

- Other folders import components from the root barrel: `import { Button } from '~/components';`.
- Inside `src/components`, import another component from its folder (`../button`), not from the root `index.ts`, to avoid circular imports.
- Add every new component to `components/index.ts` in the same change.

## Props

- Props always control the component's behavior. Data and callbacks come in as props; components don't fetch data or navigate.
- Don't overengineer: add a prop only when it's meaningful for a current use.

## Page layouts

- `layouts/` holds the layouts pages use, one subfolder each, e.g. `layouts/mainWrapper/MainWrapper.tsx`.
- Add a layout only when it's needed, e.g. several pages share the same structure, not just because this folder exists.

## Content loaders

Skeleton loaders always go through `ContentLoader`:

```text
contentLoader/
  ContentLoader.tsx    switches on `type` and renders the matching loader
  styles.ts
  types.ts             LoaderType enum, ContentLoaderProps
  index.ts
  cardLoader/
    CardLoader.tsx
    styles.ts
    types.ts
```

- `ContentLoader` takes a `LoaderType` enum value as `type` and renders the matching loader in a `switch`: `<ContentLoader type={LoaderType.Card} />`.
- Each loader is a subfolder of `contentLoader/` with its own JSX file and `types.ts`. A new loader needs its subfolder, a `LoaderType` member and a `case`.

## Tests

Tests mirror this folder in `src/unit_tests/components/`, e.g. `src/unit_tests/components/button/Button.test.tsx` and `useButton.test.ts`.
