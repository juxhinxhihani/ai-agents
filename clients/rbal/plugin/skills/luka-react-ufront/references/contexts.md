---
description: 'Use when creating or editing a React context in src/contexts: one lowercase subfolder per context, its files (Provider.tsx, context.ts with a null default, use hook that throws outside the provider, types.ts), context splitting, re-render performance.'
paths:
  - 'src/contexts/**'
---

# src/contexts

## Layout

One subfolder per context. The folder name is camelCase (it starts with a lowercase letter) and says what the context is for:

```text
contexts/
  modal/
    ModalProvider.tsx    the provider component
    modalContext.ts      createContext with null as the default value
    useModal.ts          the hook consumers use
    types.ts             every type of this context
```

There's no `index.ts`, so import each file directly: `~/contexts/modal/useModal`.

## Naming

| Item           | Name                                   |
| -------------- | -------------------------------------- |
| Folder         | `modal/`                               |
| Provider       | `ModalProvider` in `ModalProvider.tsx` |
| Context        | `ModalContext` in `modalContext.ts`    |
| Hook           | `useModal` in `useModal.ts`            |
| Value type     | `ModalContextValue` in `types.ts`      |
| Provider props | `ModalProviderProps` in `types.ts`     |

## Files

```ts
// modalContext.ts
export const ModalContext = createContext<ModalContextValue | null>(null);
```

```ts
// useModal.ts
export const useModal = () => {
  const context = useContext(ModalContext);

  if (!context) {
    throw new Error('useModal must be used within ModalProvider');
  }

  return context;
};
```

```tsx
// ModalProvider.tsx
export const ModalProvider = ({ children }: ModalProviderProps) => {
  const [isOpen, setIsOpen] = useState(false);

  const open = useCallback(() => setIsOpen(true), []);
  const close = useCallback(() => setIsOpen(false), []);

  const value = useMemo(() => ({ isOpen, open, close }), [isOpen, open, close]);

  return <ModalContext.Provider value={value}>{children}</ModalContext.Provider>;
};
```

## Context splitting

- When many consumers need only the actions, split state and actions so state changes don't re-render them.
- `modalContext.ts` then creates two contexts, `ModalStateContext` and `ModalActionsContext`, both with a `null` default.
- The two hooks are `useModalState.ts` and `useModalActions.ts`, and each throws outside the provider.
- The types are `ModalState` and `ModalActions`.

## Performance and scope

- No unnecessary re-renders:
  - Wrap the provider value in `useMemo` and its functions in `useCallback`.
  - Mount the provider as low as possible, in the closest common parent of its consumers.
- Keep each context to one responsibility. Create a new context instead of growing an unrelated one.
- Don't overengineer: add values and functions only when a consumer needs them. Each function does one thing and is named after it (`open`, `close`, not `handle`).

## Tests

Tests mirror this folder in `src/unit_tests/contexts/`, e.g. `src/unit_tests/contexts/modal/useModal.test.tsx`.
