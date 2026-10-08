---
description: 'Use when a third-party library needs setup, e.g. creating the QueryClient: one camelCase subfolder per library in src/integrations with a setup file of the same name, setup calls only, no logic.'
paths:
  - 'src/integrations/**'
---

# src/integrations

Every third-party library that needs setup is set up here, and only here.

- **Setup only.** This is the call a library needs before it can be used, e.g. `new QueryClient()`. Our own logic around a library (wrappers, helpers, UI, business rules) never goes here.
- **Layout.** One subfolder per library, named in meaningful camelCase, containing one setup file with the same name. There's no `index.ts`:

```text
integrations/
  reactQuery/
    reactQuery.ts      export const queryClient = new QueryClient();
```

- **Imports.** Import the setup file directly, e.g. `import { queryClient } from '~/integrations/reactQuery/reactQuery';`.
- **No duplicates.** Never repeat a setup elsewhere in the app; import the instance from here.
