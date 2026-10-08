---
description: 'Use when adding or changing backend calls in src/api: TanStack Query hooks in queries/ and mutations/, file and hook naming, query keys in keys.ts, the shared apiFetch, response and params types, error handling, tests.'
paths:
  - 'src/api/**'
---

# src/api

Every backend call is a TanStack Query (v5) hook in this folder. Pages use these hooks; nothing outside `src/api` calls `apiFetch`, `advisedFetch` or `fetch`.

## Layout

```text
api/
  client.ts                       apiFetch; the only file that calls advisedFetch
  queries/
    keys.ts                       queryKeys: one entry per query
    getCustomer.query.ts          useGetCustomerQuery
    getCustomers.query.ts         useGetCustomersQuery
  mutations/
    createCustomer.mutation.ts    useCreateCustomerMutation
    deleteCustomer.mutation.ts    useDeleteCustomerMutation
```

One hook per file. There's no `index.ts`, so import each hook from its file, e.g. `~/api/queries/getCustomer.query`.

## Naming

The file name and the hook name always match:

| Type     | File                                   | Hook                        | Params type            |
| -------- | -------------------------------------- | --------------------------- | ---------------------- |
| Query    | `queries/getCustomer.query.ts`         | `useGetCustomerQuery`       | `GetCustomerParams`    |
| Mutation | `mutations/createCustomer.mutation.ts` | `useCreateCustomerMutation` | `CreateCustomerParams` |

- The base name (`getCustomer`) is camelCase and starts with a verb:
  - Queries use `get` for one item or a list (`getCustomer`, `getCustomers`), or another read verb (`searchCustomers`, `checkLimit`).
  - Mutations name the action: `create`, `update`, `delete`, or a domain verb (`approveTransfer`, `closeShift`).
- Hook name = `use` + base name in PascalCase + `Query` or `Mutation`.
- Params type name = base name in PascalCase + `Params`.
- Paginated and infinite lists are queries too: `.query.ts` file and `Query` suffix.

## Types

- **Response types** always live in `src/types`, e.g. `Customer` in `src/types/customer.types.ts`. Never declare a response type in `src/api`.
- **Params types** are declared and exported in the hook's own file: `export type GetCustomerParams = { customerId: string };`.

## Query keys: `queries/keys.ts`

One `queryKeys` object, with each entry named after its query's base name. An entry is a key array, or a function that takes the hook's params and returns the key:

```ts
import type { GetCustomerParams } from './getCustomer.query';

export const queryKeys = {
  getCustomers: ['getCustomers'] as const,
  getCustomer: (params: GetCustomerParams) => ['getCustomer', params] as const,
};
```

- Import params types with `import type`, so `keys.ts` and the query files don't import each other at runtime.
- After a mutation, refresh data with `queryClient.invalidateQueries({ queryKey: queryKeys.getCustomers })` in the `onSuccess` passed where the mutation is used. To refresh every variant of a query that takes params, pass only its name: `{ queryKey: ['getCustomer'] }`.

## Requests: `client.ts`

- `apiFetch<T>(path, init?, options?)` takes the same arguments as `advisedFetch`:
  - `path` is appended to `API_BASE_URL` from `~/utils/constants/api`;
  - `init` is a `RequestInit`;
  - `options` is `AdvisedFetchOptions` (`timeoutMs`, 15 s by default).
- It parses the JSON body. A successful response without a JSON body, a 204 included, throws `HttpClientError` with code `'content-not-json'`.
- Failed requests throw `HttpClientError` with a `code`, plus a `title` when the backend sends a message. A 401 also logs the user out (`/logout`), so never handle 401 yourself.
- Don't catch errors in hooks; let TanStack Query handle them.
- Encode path values with `encodeURIComponent` and build query strings with `URLSearchParams`. Send JSON bodies with `JSON.stringify` and a `'Content-Type': 'application/json'` header.

## Examples

```ts
// queries/getCustomer.query.ts
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '~/api/client';
import { Customer } from '~/types/customer.types';
import { queryKeys } from './keys';

export type GetCustomerParams = { customerId: string };

export const useGetCustomerQuery = (params: GetCustomerParams) =>
  useQuery({
    queryKey: queryKeys.getCustomer(params),
    queryFn: () =>
      apiFetch<Customer>(`/customers/${encodeURIComponent(params.customerId)}`),
  });
```

```ts
// mutations/createCustomer.mutation.ts
import { useMutation } from '@tanstack/react-query';
import { apiFetch } from '~/api/client';
import { Customer } from '~/types/customer.types';

export type CreateCustomerParams = { name: string; email: string };

export const useCreateCustomerMutation = () =>
  useMutation({
    mutationFn: (params: CreateCustomerParams) =>
      apiFetch<Customer>('/customers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      }),
  });
```

## Success and errors

- Hooks don't decide how success or failure is shown.
- Queries: how a failure is shown (toast, empty view or error view) is decided each time the query is used.
- Mutations: hooks define only `mutationFn`. `onSuccess` and `onError` are passed where the mutation is used: `mutate(params, { onSuccess, onError })`.
- When the backend's message must be shown, read it from `error.title` (`HttpClientError`). Never show `error.message`: the library builds it from the error code and the request URL.

## TanStack Query v5

- Pass a single object: `useQuery({ queryKey, queryFn })`.
- Use `isPending` for loading states and `gcTime` instead of v4's `cacheTime`.
- Use `enabled` to wait for required params instead of calling a hook conditionally.

## Tests

- Tests mirror this folder in `src/unit_tests/api/`, e.g. `src/unit_tests/api/queries/getCustomer.query.test.ts`.
- Render the hook with `renderHook`, wrapped in a `QueryClientProvider` with a fresh `QueryClient` (`retry: false`), and mock `~/api/client`.
- Check the request (path, method, body) and the returned data.
