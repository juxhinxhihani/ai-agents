---
description: 'Use when adding or changing routes in src/routes or navigating between screens: the routes array in routes.ts, typed paths and optional navigation params in types.ts, useAppNavigate and useRouteParams, performance, future permissions.'
paths:
  - 'src/routes/**'
---

# src/routes

Every route of the app is defined here, and this folder holds nothing else.

```text
routes/
  routes.ts     the routes array, rendered with useRoutes(routes) in Root.tsx, and the portal sidebar entries
  types.ts      every path and the params its screen accepts
```

## types.ts

`AppRoute` lists every path with the params its screen accepts. Use `undefined` when the screen takes none:

```ts
export type AppRoute =
  | { path: '/teller'; params: undefined }
  | { path: '/teller/details'; params: { tellerId: string } };

export type RoutePath = AppRoute['path'];

export type RouteParams<P extends RoutePath> = Extract<
  AppRoute,
  { path: P }
>['params'];

export type AppRouteObject = NonIndexRouteObject & { path: RoutePath };
```

- Paths are static strings without `:param` segments; a screen's inputs are its params.
- Keep `AppRoute` a union of objects. Don't use enums or an object keyed by path; ESLint's naming rule rejects keys like `'/teller'`.

## routes.ts

```ts
export const routes: AppRouteObject[] = [
  { path: '/teller', element: createElement(TellerOverview) },
  { path: '/teller/details', element: createElement(TellerDetails) },
];
```

- **Performance:** `routes` is a module-level constant, so the routes and their elements are created once, not on every render.
- **No JSX:** the file is `.ts`, so create elements with `createElement(Page)`. Don't use the `Component` key; ESLint's naming rule rejects it.
- **Pages:** import them from `~/pages`.
- **Keep in sync:** add a path to `AppRoute` and its route here in the same change. Typing the array as `AppRouteObject[]` catches unknown paths.
- **Permissions:** not needed yet. When they are, add the access rule to the route objects here (e.g. a `permission` field and a guard around `element`), so each route keeps a single definition.

## Portal sidebar

- `microFunctions` in `routes.ts` lists this app's entries in the Luka portal sidebar: `parent` is the app name (e.g. `teller-overview-ufront`), `name` a translation from `src/i18n`, `icon` a ui-library `IconType`.
- It's typed `AppMicroFunction[]`, so `routeTo` must be a `RoutePath`. A page that appears in the sidebar gets its route and its entry in the same change.
- `Root.tsx` registers them with the portal's `addMicroData` when the app opens.

## Navigating

Two global hooks wrap react-router. Create them in `src/hooks` (see the hooks rules) the first time navigation is needed:

```ts
// src/hooks/useAppNavigate/useAppNavigate.ts
export const useAppNavigate = () => {
  const navigate = useNavigate();

  return <P extends RoutePath>(path: P, params?: RouteParams<P>) =>
    navigate(path, { state: params });
};

// src/hooks/useRouteParams/useRouteParams.ts
export const useRouteParams = <P extends RoutePath>() =>
  useLocation().state as RouteParams<P> | undefined;
```

- Navigate with `useAppNavigate`, e.g. `navigate('/teller/details', { tellerId })`. The editor suggests every path, and for each path the params its screen accepts. Params are always optional.
- A screen reads its params with `useRouteParams<'/teller/details'>()`. Params are `undefined` when the screen is opened without them (e.g. from a typed URL), so every screen handles that case.
- Use react-router's `useNavigate` directly only for history steps such as `navigate(-1)`.
