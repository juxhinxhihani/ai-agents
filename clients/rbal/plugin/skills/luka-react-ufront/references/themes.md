---
description: 'Use when adding or changing theme files in src/themes, or the SvgIcon and ImageIcon components: one file per assets subfolder (svgs.ts, images.ts, animations.ts) with a map from asset name to asset and a name type derived with keyof typeof.'
paths:
  - 'src/themes/**'
  - 'src/components/svgIcon/**'
  - 'src/components/imageIcon/**'
---

# src/themes

## Asset maps

Every subfolder of `src/assets` has a file here with the same name: `svgs.ts`, `images.ts`, `animations.ts`. Each file:

- imports every asset of its type from `~/assets/<type>`;
- exports an object that maps each asset name (camelCase) to its asset;
- exports the name type derived from the map's keys with `keyof typeof` (`SvgName`, `ImageName`, `AnimationName`). No enums.

```ts
// themes/svgs.ts
import { searchSvg } from '~/assets/svgs';

export const svgs = {
  search: searchSvg,
};

export type SvgName = keyof typeof svgs;
```

- When an asset is added to `src/assets`, add its map entry in the same change; the name type follows.

## SvgIcon and ImageIcon

- The `svgs` and `images` maps are used by the `SvgIcon` and `ImageIcon` components in `src/components`. Create `ImageIcon` only when the project uses images.
- Each component takes `name` (`SvgName` or `ImageName`) and `size` in px, plus other props only when they're meaningful, and renders the mapped asset, e.g. `<SvgIcon name="search" size={24} />`.
- SVGs are React components (vite-plugin-svgr), so `SvgIcon` renders them as inline `<svg>`, never with `<img>`. They're decorative (`aria-hidden`) and take the text color through `currentColor`.
- Icons in this project are always SVGs: add them to `assets/svgs` and render them with `SvgIcon`, never with ui-library's `Icon`.
