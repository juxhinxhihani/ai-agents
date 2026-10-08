# Change Record - Luka React micro-frontend rules as a client plugin

| Field | Value |
|-------|-------|
| Date | 2026-10-08 |
| Branch | fix/peaceful-cerf-k3m98q |
| Ticket / Story | User request: make the AI-react frontend setup available as skills or a plugin |
| Type | feat |
| Risk | low (new plugin content, onboarding script option, CI paths) |
| Reports | n/a |

## 1. Business context (why)
- As a developer of Luka portal micro-frontends, I want the agent rules of `teller-overview-ufront` available from the hub in every micro-frontend and AI client, so that new apps follow the same structure without copying files by hand.
- Acceptance criteria:
  ```gherkin
  Given the client-rbal plugin is published and granted to me
  When I work on a file in src/api of a Luka micro-frontend
  Then the agent follows the global rules and reads references/api.md before editing

  Given a new micro-frontend repository
  When I run /client-rbal:setup-luka-ufront
  Then AGENTS.md, CLAUDE.md and .claude/rules are written (diffs shown before overwriting) for Claude Code and GitHub Copilot

  Given I type /core:brainstorming
  When the request is architectural
  Then the agent asks, designs, writes a spec and a plan, and implements nothing before my approval
  ```
- Business impact: one source for the micro-frontend standards; client details stay in a client catalog.

## 2. Technical summary (what & how)
- `clients/rbal/plugin` (`client-rbal` 0.1.0): `luka-react-ufront` skill (SKILL.md from AGENTS.md, 13 folder rules in `references/` with their `paths` frontmatter), `/client-rbal:setup-luka-ufront` command, `instructions.md` (precedence over stack-react, banking rules).
- `plugins/core` 1.1.0: `brainstorming` skill (MIT, adapted: no visual companion, plan step without writing-plans); SessionStart hook skips skills with `disable-model-invocation: true`.
- `scripts/new-client.sh`: seeds the new client repository from `clients/<slug>/plugin` when present.
- `plugins-ci`: validates and shellchecks `clients/*`.
- Docs: README, CHANGELOG, plugins intake.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| `claude plugin validate` (2.1.292) on every plugin, client template and client plugin | passed |
| `scripts/check_plugins.py` | ok for all 8 plugin roots |
| shellcheck -S warning on all scripts | clean |
| Hub publish validation (`check_archive`) on zips built like `publish_plugin.sh` | client-rbal 0.1.0 and core 1.1.0 accepted; items indexed as expected |

## 4. Security & privacy
- Client-internal details (package names, architecture, banking rules) go to the isolated `client-rbal` catalog (404 for anyone without a grant), not to `standards`.
- Third-party code reviewed before vendoring: the brainstorming server and its remote logo fetch were left out; LICENSE kept.

## 5. Observability
- No change.

## 6. Rollout & rollback
- Publish `client-rbal` with `scripts/new-client.sh rbal "RBAL"` (or create the catalog in the UI and run `scripts/publish_plugin.sh clients/rbal/plugin client-rbal`), grant it, then `agent-hub init-repo . --client rbal` in each micro-frontend. Publish core 1.1.0 with tag `core/v1.1.0`.
- Rollback: yank the version in the hub UI.

## 7. Follow-ups / ADRs
- After onboarding, delete `clients/rbal` here; `agent-plugins-rbal` becomes the source of truth.
