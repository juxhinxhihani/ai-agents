---
description: 'Use when adding images, SVGs, animations or other static files to src/assets: one subfolder per type, one file per asset, named exports from each subfolder index.ts, importing so URLs work under the micro-frontend base path.'
paths:
  - 'src/assets/**'
---

# src/assets

## Layout

Assets are grouped by type, one subfolder per type. Add a subfolder only when its first file is needed:

```text
assets/
  images/
    index.ts
    emptyState.png
  svgs/
    index.ts
    tellerDesk.svg
  animations/
    index.ts
    loading.json
```

- Every image, SVG or animation is its own file.
- Name files in camelCase (`emptyState.png`).
- Other types get their own subfolder, named after the type in the plural (e.g. `fonts/`).

## index.ts

- Every subfolder has an `index.ts` that re-exports each file in it as a named export. Add the export in the same change as the file.
- The export name is the file name plus the type: `Image`, `Svg` or `Animation`.

```ts
// assets/images/index.ts
export { default as emptyStateImage } from './emptyState.png';

// assets/svgs/index.ts: the ?react suffix makes vite-plugin-svgr return a React component
export { default as searchSvg } from './search.svg?react';
```

## Using assets

- Import through the subfolder's `index.ts` with named imports only: `import { emptyStateImage } from '~/assets/images';`. Never default-import an asset file directly.
- Vite serves the app under `/ufronts/<app-name>/` (e.g. `/ufronts/teller-overview-ufront/`, see `base` in `vite.config.ts`), so always import assets. Absolute paths (`/images/x.png`) and files in `public/` break once the portal mounts the app.
- SVGs import as React components through vite-plugin-svgr and render as inline `<svg>` through `SvgIcon`, never as `<img>`. Draw icons with `stroke`/`fill="currentColor"` and a `viewBox`, without fixed `width`/`height`, so they take the text color and any size.
