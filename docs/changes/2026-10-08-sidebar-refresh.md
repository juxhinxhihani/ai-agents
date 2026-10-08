# Change Record - Sidebar and mobile menu refresh

| Field | Value |
|-------|-------|
| Date | 2026-10-08 |
| Branch | main (direct pushes, requested by the owner) |
| Ticket / Story | User request: improve the sidebar view on desktop and mobile |
| Type | feat |
| Risk | low (templates, CSS and a few lines of JavaScript; no data or API changes) |
| Reports | `reports/security/<timestamp>/summary.md` |

## 1. Business context (why)
- As a user, I want the navigation to stay usable as the hub gains pages, on a laptop with a short window and on a phone, so that I can reach every page and the account controls.
- Acceptance criteria:
  ```gherkin
  Given a short desktop window
  When the navigation is longer than the window
  Then the links scroll and the account area stays visible

  Given a phone
  When I open the menu
  Then I can reach every link, the theme setting and Sign out, and Escape closes the menu
  ```

## 2. Technical summary (what & how)
- Navigation is grouped (Browse, Insights, Your work, Admin) with small section labels; the active page is bold.
- Desktop: the link list scrolls inside the sidebar; the footer (user, sign-out, theme) is pinned and more compact. The theme is three buttons (Light, Dark, Auto) instead of a dropdown plus Apply; it posts the same `theme` field to `/theme`.
- Mobile: the menu button shows "Menu", the panel scrolls within the screen, links have 44 px tap targets, and the theme and Sign out controls, which were missing before, are in the panel. Escape or a tap outside closes it (`app.js`).
- Files: `base.html`, `app.css`, `app.js`. No change to routes, models or tests.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Visual check | rendered the real template as an admin in headless Chromium at 1280x760, 1280x480 and 390x700, light and dark: no horizontal scroll, footer stays inside the window, menu fits the screen, Escape closes it, the current page is marked |
| Unit + integration tests | no test referenced the old markup; the suite was not run on this host (no pytest) |
| Semgrep / bandit / gitleaks / trivy / OSV | all scans pass in the deploy gate |

## 4. Security & privacy
- No new inputs. The theme buttons use the existing CSRF-protected endpoint with a whitelist of values.

## 5. Observability
- n/a

## 6. Rollout & rollback
- Revert the commit and redeploy; nothing persists beyond the existing theme cookie.

## 7. Follow-ups / ADRs
- Add a screenshot test for the menu to the browser tests.
