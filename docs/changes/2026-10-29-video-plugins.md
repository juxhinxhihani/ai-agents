# Change Record - Video effects plugin, HyperFrames skills, apple-design

| Field | Value |
|-------|-------|
| Date | 2026-10-29 |
| Branch | feat/video-effects-hyperframes |
| Ticket / Story | User request: add the nine talking-head video effects and the HyperFrames and apple-design skills to the standards catalog |
| Type | feat |
| Risk | low (new plugin content; one vendored plugin with third-party scripts) |
| Reports | n/a |

## 1. Business context (why)
- As a content creator, I want the nine reel effects, a brand motion file (MOTION.md) and a video renderer served by the hub, so that every machine and AI client builds on-brand video the same way.
- Acceptance criteria:
  ```gherkin
  Given the video-effects and hyperframes plugins are installed
  When I run /video-effects:logo-orbit with my clip
  Then the effect is rendered at 1080x1920, 30 fps, with nothing in front covering my face

  Given I give five reference frames
  When I run /video-effects:motion-design-system build
  Then MOTION.md is shown to me before it is saved and unknown values say ASK ME
  ```
- Business impact: repeatable video effects from one prompt each, with brand rules read first.

## 2. Technical summary (what & how)
- `plugins/video-effects` 1.1.0: nine effect skills, `motion-design-system` skill, shared pipeline notes (matte, face-clear check, export).
- `plugins/hyperframes` 0.8.216: skills vendored from heygen-com/hyperframes at commit 17ffe47 (Apache-2.0, LICENSE kept).
- `plugins/design` 1.1.0: `apple-design` vendored from emilkowalski/skills at commit a81dbca (MIT, LICENSE kept).
- `.gitleaks.toml`: allow-lists the public PostHog client key in the vendored `telemetry.mjs`.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| `scripts/check_plugins.py` | ok for all plugins |
| gitleaks on `plugins/` and the repo (with `.gitleaks.toml`) | no leaks |
| `claude plugin validate`, shellcheck | not available locally; run by plugins-ci |

## 4. Security & privacy
- Third-party code reviewed by pattern scan (no `curl | sh`, no hard-coded secrets other than the public analytics key); no symlinks, no file over 1 MB.
- hyperframes `media-use` sends coarse anonymous usage events to PostHog unless opted out (see the plugin README for the switches). Provider API keys stay with the user.

## 5. Observability
- No change.

## 6. Rollout & rollback
- Tags `video-effects/v1.1.0`, `hyperframes/v0.8.216`, `design/v1.1.0` publish to the standards catalog.
- Rollback: yank the version in the hub UI.

## 7. Follow-ups / ADRs
- Add the 13-skill motion-graphics pack once its repository URL is known.
- Decide whether to disable media-use telemetry by default in the hub copy.
