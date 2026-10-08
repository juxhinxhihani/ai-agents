---
description: 'Use when adding or changing TypeScript types for backend responses in src/types: response types only, one file per API domain, naming.'
paths:
  - 'src/types/**'
---

# src/types

This folder holds only the TypeScript types of backend responses. Every other type stays in the `types.ts` of the folder that owns it.

- **One file per API domain**, named `<domain>.types.ts`:

```text
types/
  customer.types.ts     Customer, GetCustomersResponse, ...
  teller.types.ts       Teller, ...
```

- **Imports:** there's no `index.ts`; import the file directly, e.g. `import { Customer } from '~/types/customer.types';`.
- **Naming:** name a type after what it describes (`Customer`). A response that wraps other data is named after its hook's base name, e.g. `GetCustomersResponse`.
- **Contents:** the files hold only types and enums, no functions or other runtime values.
