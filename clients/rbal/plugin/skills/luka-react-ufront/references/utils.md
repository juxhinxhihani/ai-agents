---
description: 'Use when adding reusable code to src/utils or deciding whether a function or constant is meant to be reused: one subfolder per kind (helpers/, constants/), one file per functionality or per helper, naming, types.ts, tests.'
paths:
  - 'src/utils/**'
---

# src/utils

Code meant to be reused, in one subfolder per kind: `helpers/` for helper functions, `constants/` for constants, and others when they're needed.

## What goes here

- When you write a function or a constant, decide whether it's meant to be reused. It belongs here when it's generic (not tied to one page's data or one component's markup) or a second place already needs it.
- Anything specific to one page or component stays in that page's or component's folder.
- Code here is plain TypeScript: no React, JSX, hooks, API calls or global state. Reusable hooks go to `src/hooks`, backend calls to `src/api`.
- `lodash` is installed but `@types/lodash` isn't, so importing it fails the type-check. Ask before using it.

## Layout

```text
utils/
  helpers/
    account.ts            maskAccountNumber, isValidIban: helpers of one functionality
    generateUniqueId.ts   generateUniqueId: a helper on its own
    types.ts              MaskAccountNumberParams, IsValidIbanParams, ...
  constants/
    transfer.ts           MAX_TRANSFER_AMOUNT, ...
```

- Create a subfolder only when you add its first file. `utils/` holds only subfolders, and a subfolder holds only files, never another subfolder.
- **`helpers/`**: depending on the case, helpers share a file or each get their own:
  - Related helpers, e.g. several that work on account numbers, share one file named after their functionality (`account.ts`).
  - A helper that stands alone gets its own file named after it (`generateUniqueId.ts`).
  - Before adding a helper, check the existing files. If one covers its functionality, add the helper there.
- **`constants/`**: files of constants, each named after its functionality (`transfer.ts`).
- **Anything else** meant to be reused goes into the subfolder for its kind: an existing one, or a new one.
- **`types.ts`**: every type declared for a subfolder's files goes in that subfolder's `types.ts`. Backend response types stay in `src/types`.
- There's no `index.ts`. Import files directly: `import { maskAccountNumber } from '~/utils/helpers/account';`.

## Naming

Names say what the code does, never which page or component first needed it: `maskAccountNumber`, not `maskDashboardAccount`.

- **Subfolders:** a camelCase plural noun for their kind, like `helpers` and `constants`.
- **Files:** camelCase. A functionality file is a noun for it (`account.ts`, `date.ts`), never a vague name such as `common.ts`, `misc.ts` or `helpers.ts`.
- **Helpers:** camelCase, starting with a verb (`format`, `parse`, `mask`, `calculate`). A helper that returns a boolean starts with `is` or `has` (`isValidIban`).
- **Params:** a helper takes its parameters as one object typed `<HelperName>Params` (`MaskAccountNumberParams`).
- **Constants:** UPPER_SNAKE_CASE (`MAX_TRANSFER_AMOUNT`). Lint allows that only for strings, numbers, booleans and arrays, so an object constant is camelCase (`defaultFilters`).

## Tests

Tests mirror this folder in `src/unit_tests/utils/`, e.g. `src/unit_tests/utils/helpers/account.test.ts`. Every file with logic gets a test covering normal and edge cases (empty, `undefined`, invalid input).
