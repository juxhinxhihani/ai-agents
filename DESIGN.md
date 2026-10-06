# Agent Hub design system

**Design read:** internal developer-tool admin UI for engineers, calm and trust-first, close to GitHub Primer / Linear product surfaces. Not a marketing site.

**Dials:** `DESIGN_VARIANCE 3` (predictable grid), `MOTION_INTENSITY 2` (state feedback only), `VISUAL_DENSITY 6` (tables and lists, comfortable rows).

**Implementation constraint:** Jinja2 + HTMX, one hand-written `app.css` with CSS custom properties. No Node, no Tailwind, no runtime CSS-in-JS. Everything self-hosted (CSP `default-src 'self'`).

## Principles
1. Content first: tables, code, tokens and copy buttons are the product. No decorative cards, gradients or illustrations.
2. One accent (indigo), used only for primary actions, links, focus and the active nav item.
3. Every state is designed: loading (skeleton rows), empty (what it is and how to fill it), error (inline, specific), success (inline confirmation, no toast spam).
4. Keyboard first: visible focus ring on every interactive element, logical tab order, skip link, no hover-only affordances.
5. Secrets shown once: one-time values (PATs, recovery codes) render in a mono box with copy button and a clear "you will not see this again" notice.

## Typography
- UI: **Geist** (self-hosted woff2, OFL), fallback `system-ui, -apple-system, "Segoe UI", sans-serif`.
- Code, tokens, ids, hashes, numbers in tables: **Geist Mono**, fallback `ui-monospace, SFMono-Regular, Menlo, monospace`.
- Scale (rem): 0.75 / 0.8125 / 0.875 (body) / 1 / 1.25 / 1.5 (page title). Line height 1.5 body, 1.25 headings. Weights 400, 500, 600.
- Body text max width 70ch on guide pages (`/connect`).

## Color tokens
Neutrals are slate (cool). Never pure `#000` or `#fff`.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#f8fafc` | `#0b1120` | page |
| `--surface` | `#fdfdfe` | `#111827` | panels, tables |
| `--surface-2` | `#f1f5f9` | `#1e293b` | table header, code blocks |
| `--border` | `#e2e8f0` | `#273449` | hairlines |
| `--text` | `#0f172a` | `#e2e8f0` | primary text |
| `--text-muted` | `#475569` | `#94a3b8` | secondary text (AA on bg and surface) |
| `--accent` | `#4f46e5` | `#818cf8` | primary button, links, focus |
| `--accent-contrast` | `#fdfdfe` | `#0b1120` | text on accent |
| `--danger` | `#b91c1c` | `#f87171` | destructive, errors |
| `--warning` | `#a16207` | `#facc15` | expiring tokens |
| `--success` | `#15803d` | `#4ade80` | confirmations |

All text/background pairs above meet WCAG AA (4.5:1); verify with the contrast check in e2e tests. Theme: `prefers-color-scheme` by default, manual toggle stored in a cookie (`light | dark | system`), applied as `data-theme` on `<html>`.

## Shape and elevation
- Radius: **6px** for inputs, buttons, badges; **10px** for panels and dialogs. Nothing else.
- Borders over shadows. One shadow token for dialogs/menus only: `0 8px 24px rgb(15 23 42 / 0.12)` (dark: `rgb(0 0 0 / 0.5)`).
- Spacing scale (px): 4, 8, 12, 16, 24, 32, 48. Page gutter 24 desktop, 16 mobile. Content max width 1200.

## Layout
- Desktop (>= 1024): fixed left sidebar 232px (logo, nav, user menu at bottom), content column.
- Mobile (390): top bar with menu button opening the nav as a dialog; tables become stacked definition lists (`<dl>` per row) below 640px.
- Page header: title + optional one-line description + one primary action on the right. No eyebrows.

## Components
- **Button:** primary (accent fill), secondary (surface + border), danger (danger text, danger fill only inside confirm dialogs). Labels one to three words, never wrap. `:active` translateY(1px).
- **Input:** label above, helper below, error below helper in `--danger` with `aria-describedby`. No placeholder-as-label.
- **Table:** header row on `--surface-2`, row dividers only (no outer double borders), mono for ids and dates, row actions in a trailing menu.
- **Badge:** neutral by default; semantic colors only for real state (active, revoked, expiring, yanked).
- **Code block / copy field:** mono on `--surface-2`, copy button with `aria-live` "Copied" feedback.
- **Dialog:** native `<dialog>` for confirms (revoke token, disable app, yank version). Destructive confirm repeats the object name.
- **Consent screen:** centered single column 480px max: app name, redirect host (mono), scopes as a checklist with plain-language descriptions, catalogs list, Approve (primary) / Deny (secondary).
- **Device page:** code input with 8 character mask `XXXX-XXXX`, auto-uppercase, large mono.

## Icons
Phosphor Icons (MIT), regular weight, vendored as an SVG sprite under `static/icons.svg`. Never hand-drawn paths. Icons always paired with text or an `aria-label`.

## Motion
- Transitions 120ms ease-out on color, background, border, opacity only.
- HTMX swaps: 100ms opacity fade via `htmx-settling`.
- `@media (prefers-reduced-motion: reduce)`: all transitions off.

## Copy
Plain, specific, sentence case. No em-dashes, no marketing verbs. Errors say what happened and what to do ("This token expired on 2026-10-01. Create a new one under Tokens.").

## Verification (Phase 6)
Playwright screenshots at 1440x900 and 390x844, light and dark, saved to `docs/screenshots/`. axe-core checks for contrast, labels and landmarks on every page.
