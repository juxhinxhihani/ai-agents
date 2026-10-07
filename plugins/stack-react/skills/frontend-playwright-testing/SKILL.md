---
name: "frontend-playwright-testing"
description: "Use for any frontend or UI change: test in a real browser with Playwright MCP (install if missing), save screenshots to the repo's chosen folder, follow DESIGN.md and design skills, write a frontend test report."
---

# Frontend Testing (Playwright MCP) + Design Standards

Any change to UI code (`.tsx .jsx .vue .svelte .astro .html .css .scss`, `components/`, `pages/`, `app/`, `views/`) must be tested in a real browser through the **Playwright MCP**. Unit tests and reasoning are not enough.

## 0. Setup (every session, before UI work)
1. Read `.qualitykit.env` for `SCREENSHOT_DIR`, `FRONTEND_URL` and `FRONTEND_START`.
   - If it's missing or `SCREENSHOT_DIR` is empty, **stop and ask the user which folder inside the repo should hold screenshots**. Never pick it yourself.
   - Save the answer to `.qualitykit.env` (or run `./scripts/init-repo.sh` if the repo has it). The path must be relative to the repo with no `..`.
2. Check that the Playwright MCP tools are available (`browser_navigate`, `browser_snapshot`, `browser_take_screenshot`, ...). If not, install it:
   - Claude Code: `claude mcp add playwright --scope project -- npx -y @playwright/mcp@latest --output-dir <SCREENSHOT_DIR>`
   - Codex: `codex mcp add playwright -- npx -y @playwright/mcp@latest --output-dir <absolute SCREENSHOT_DIR>`
   - Browser: `npx -y playwright install chromium`
   - Then ask the user to restart the session. Don't continue the UI part until it's available, and don't switch to another browser tool.
3. Design sources:
   - Read **`DESIGN.md`** in the repo root. It's the source of truth for colours, type, spacing, components and tone. Never invent tokens that aren't in it.
   - If it's missing, ask the user for a base style from VoltAgent/awesome-design-md (e.g. linear, stripe, vercel) and create it from that.
   - Use these skills if installed: **design-taste-frontend** (layout and visual quality, no generic AI look), **Emil Kowalski design-engineering skill** (animation, motion, interaction polish), **img2threejs** (image → Three.js 3D scene).
   - If they're missing, install them: `npx skills add emilkowalski/skill -a claude-code -a codex -y`, `npx skills add https://github.com/Leonxlnx/taste-skill --skill design-taste-frontend -a claude-code -a codex -y`, and img2threejs from its repo.

## 1. Run the app
Start it with `FRONTEND_START` if it isn't running. Wait until `FRONTEND_URL` responds.

## 2. Test every changed flow with the MCP
- `browser_navigate` → `browser_snapshot` (accessibility tree) → interact with `browser_click`, `browser_type`, `browser_fill_form`, `browser_select_option` and `browser_press_key`.
- Cover the happy path, validation and error states, empty and loading states, and the visual layout against DESIGN.md.
- `browser_console_messages`: there must be no errors. `browser_network_requests`: no unexpected 4xx or 5xx.
- Test two viewports with `browser_resize`: **desktop 1440×900** and **mobile 390×844**.
- Basic accessibility: logical heading order, labelled inputs, visible focus, contrast that's obviously adequate.

## 3. Screenshots: only in the chosen folder
- Path: `<SCREENSHOT_DIR>/<branch with / replaced by ->/<YYYY-MM-DD>/<flow>-<step>-<viewport>.png`
  e.g. `qa/screenshots/feat-login-redesign/2026-10-04/login-error-mobile.png`
- Take at least one screenshot per changed screen per viewport, plus every error state.
- After each `browser_take_screenshot`, check the file exists at that path. If the MCP saved it elsewhere, move it there.
- Never save screenshots anywhere else (not /tmp, not the repo root, not reports/).

## 4. Report
Write `reports/latest/frontend-test.md`:

| Flow | Steps | Viewport | Result ✅/❌ | Screenshot | Console/network issues | DESIGN.md deviations |
|---|---|---|---|---|---|---|

Fix every ❌ and test again before committing.

## 5. Regression test
For each new or changed flow, add or update a Playwright Test spec (`e2e/*.spec.ts`) that follows the same steps. In `playwright.config.ts`, set `screenshot: 'only-on-failure'` and `outputDir: '<SCREENSHOT_DIR>/e2e'`. Run `npx playwright test`.

## Done when
- Screenshots exist in `<SCREENSHOT_DIR>/<branch>/` for every changed screen at both viewports.
- `frontend-test.md` has no ❌. There are no console errors. The UI matches DESIGN.md.
- The e2e spec passes. Then continue with the **fullstack-quality-gate** skill.