# Change Record - Frontend plugin for React micro-frontends, brainstorming skill

| Field | Value |
|-------|-------|
| Date | 2026-10-08 |
| Branch | fix/peaceful-cerf-k3m98q |
| Ticket / Story | User request: make an uploaded frontend agent setup available in the standards catalog |
| Type | feat |
| Risk | low (new plugin content, core skill addition) |
| Reports | n/a |

## 1. Business context (why)
- As a developer of React micro-frontends, I want the team's micro-frontend rules served by the hub in every repository and AI client, so that new apps follow the same structure without copying files by hand.
- Acceptance criteria:
  ```gherkin
  Given the frontend plugin is published in the standards catalog
  When I work on a file in src/api of a micro-frontend
  Then the agent follows the global rules and reads references/api.md before editing

  Given a new micro-frontend repository
  When I run /frontend:setup-microfrontend
  Then AGENTS.md, CLAUDE.md and .claude/rules are written with this repository's names (diffs shown before overwriting)

  Given I type /core:brainstorming
  When the request is architectural
  Then the agent asks, designs, writes a spec and a plan, and implements nothing before my approval
  ```
- Business impact: one source for micro-frontend standards, with no client or app names in the shared catalog.

## 2. Technical summary (what & how)
- `plugins/frontend` 1.0.0: `react-microfrontend` skill (SKILL.md with the global rules, 13 folder rules in `references/` with their `paths` frontmatter), `/frontend:setup-microfrontend` command, `instructions.md` scoped to micro-frontend repositories; added to the dev marketplace.
- Names removed: packages are `@company/portal-shell` and `@company/ui-library` placeholders; app names are examples; no styling library prescribed.
- `plugins/core` 1.1.0: `brainstorming` skill (MIT, adapted: no visual companion, plan step without writing-plans); SessionStart hook skips skills with `disable-model-invocation: true`.
- Docs: README, CHANGELOG, plugins intake.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| `claude plugin validate` (2.1.292) on the marketplace, every plugin and the client template | passed |
| `scripts/check_plugins.py` | ok for all plugins |
| shellcheck -S warning on all scripts | clean |
| Hub publish validation (`check_archive`) on zips built like `publish_plugin.sh` | frontend 1.0.0 and core 1.1.0 accepted; items indexed as expected |

## 4. Security & privacy
- No client, app or internal package names in the shared standards catalog.
- Third-party code reviewed before vendoring: the brainstorming server and its remote logo fetch were left out; LICENSE kept.

## 5. Observability
- No change.

## 6. Rollout & rollback
- Publish with tags `frontend/v1.0.0` and `core/v1.1.0` (or `scripts/publish_plugin.sh plugins/<name> standards`). In a micro-frontend repo: `claude plugin install frontend@agent-hub-standards`, then `/frontend:setup-microfrontend`.
- Rollback: yank the version in the hub UI.

## 7. Follow-ups / ADRs
- Optional: let `agent-hub init-repo` detect single-spa apps and enable `frontend` instead of `stack-react`.
