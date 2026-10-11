# Change Record - Versioned CSS and JS URLs (stale sidebar after deploys)

| Field | Value |
|-------|-------|
| Date | 2026-10-08 |
| Branch | main (direct pushes, requested by the owner) |
| Ticket / Story | User report: sidebar profile, logout and theme controls not visible on desktop |
| Type | fix |
| Risk | low |
| Reports | `reports/security/<timestamp>/summary.md` |

## 1. Business context (why)
- As a user, I want a deployment to take effect on my next page load, so that the interface never mixes new pages with old styles.
- Acceptance criteria:
  ```gherkin
  Given a new release changes app.css
  When I open any page
  Then my browser requests the new stylesheet (the URL carries a new version) and the sidebar footer is visible while scrolling
  ```

## 2. Technical summary (what & how)
- Cause: static files are served with `Cache-Control: public, max-age=3600`, so for up to an hour after the sidebar release the browser paired the new HTML with the old `app.css`, in which the account area was pushed below the screen.
- Fix: `app.css`, `app.js` and `icons.svg` URLs carry `?v=<hash of their contents>` (template global `asset_v`, computed at startup in `web/deps.py`). A changed file gets a new URL, so no stale copy is used; unchanged files stay cached.
- Also: `.sidebar` gets a `100vh` fallback before `100dvh` and `align-self: start`, for browsers without dynamic viewport units.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Visual check | headless Chromium on a 3000 px page at 1280x600, 1440x900 and 1024x500: sign-out and the three theme buttons were fully visible at the top, middle and bottom of the page in every size |
| Unit + integration tests | none affected; suite not run on this host (no pytest) |
| Scans | all pass in the deploy gate |

## 4. Security & privacy
- No change. The version is a content hash, not user data.

## 5. Observability
- n/a

## 6. Rollout & rollback
- Revert and redeploy. Browsers pick up the new URL on the next page load.

## 7. Follow-ups / ADRs
- Consider a longer cache lifetime for versioned URLs now that they are safe to cache.
