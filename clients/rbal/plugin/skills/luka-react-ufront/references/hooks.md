---
description: 'Use when creating or editing a global, reusable hook in src/hooks, or deciding whether a hook is reusable: one subfolder per hook with useX.ts and types.ts, readable and performant logic without needless memoization.'
paths:
  - 'src/hooks/**'
---

# src/hooks

## What goes here

- Every global hook, meaning a hook whose logic is meant to be shared by several pages or components.
- Decide this when you write a hook. If its logic is generic (not tied to one page's data or one component's markup), or a second place already needs it, it belongs here.
- Hooks used by a single page or component stay next to their owner, e.g. `useButton.ts` in its component folder.
- Hooks that call the backend belong in `src/api`.

## Layout

One subfolder per hook, named after the hook. There's no `index.ts`:

```text
hooks/
  useRateUs/
    useRateUs.ts     the hook
    types.ts         every type of the hook: UseRateUsParams, UseRateUsResult
```

Import the hook file directly: `import { useRateUs } from '~/hooks/useRateUs/useRateUs';`.

## Writing the hook

- The logic is shared, so keep it generic, readable and easy to maintain.
- It must be fast, without over-engineering:
  - Don't wrap everything in `useMemo`/`useCallback`.
  - Use them only for expensive calculations, or when a returned value must stay stable, e.g. a consumer uses it in an effect's dependency list.
- `react-hooks/exhaustive-deps` warnings fail the lint. Fix the dependency list instead of disabling the rule.

## Tests

Tests mirror this folder in `src/unit_tests/hooks/`, e.g. `src/unit_tests/hooks/useRateUs/useRateUs.test.ts`, using `renderHook` from `@testing-library/react`.
