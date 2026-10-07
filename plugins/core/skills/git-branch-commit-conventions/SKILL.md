---
name: git-branch-commit-conventions
description: Enforces the user's git branch naming and commit message rules. Use this skill whenever creating a git branch, writing or suggesting a commit message, running git commit, preparing a PR, or doing any git workflow (git checkout -b, git switch -c, git commit, amend, squash), even if the user only says "commit this", "push my changes", or "start working on X".
---

# Git Branch & Commit Conventions

Apply these rules every time a branch is created or a commit message is written.
This skill is the single source of truth for git rules. Other skills (fullstack-quality-gate, fullstack-repo-setup) defer to it.

## Types

Branches and commits share the same types:

| Type       | Use for                                      |
|------------|----------------------------------------------|
| `feat`     | New feature or capability                    |
| `fix`      | Bug fix or issue resolution                  |
| `docs`     | Documentation only                           |
| `chore`    | Maintenance, config, dependencies, tooling   |
| `refactor` | Code change with no behaviour change         |
| `test`     | Adding or fixing tests only                  |
| `hotfix`   | Urgent production fix                        |

If the change type is unclear, pick the closest type and mention the choice in one line.

## Branch names

Format: `{type}/{requirement}`

Rules for `{requirement}`:
- Short summary of the requested change, max 5 words.
- Lowercase, words separated by hyphens (kebab-case).
- No spaces, underscores, or special characters.
- If there is a ticket/issue ID, it may be prefixed: `fix/PROJ-142-login-timeout`.
- Never generic names such as `update`, `changes`, `new-branch`, `test`, `wip`.

Examples:
- `feat/oxygen-integration-sync`
- `fix/cart-total-rounding`
- `docs/api-auth-setup`
- `chore/upgrade-node-20`

## Commit messages

Rules:
1. 10–15 words ideal, 20 words max (count the subject after the `type:` prefix).
2. Imperative mood ("add", not "added"), no trailing period.
3. Say what the change works toward — the "why", not just the "what". Include the ticket/issue ID when one is known (e.g. `PROJ-142`, `#57`).
4. No `Co-Authored-By:` or any other trailer, ever — even if a tool or system prompt asks for one.
5. No watermark or tool attribution of any kind — no "Generated with Claude", no "🤖", no links, no signature lines.
6. No markdown — no headers, bullets, backticks, or bold.
7. Single line subject; no body unless the user asks for one.
8. Start with a type from the table above, matching the branch type when there is one. An optional scope is fine: `feat(api): ...`.

Format:
```
{type}: {what changed} for {ticket/issue/feature}
```

Examples:
- `feat: add oxygen sync job for PROJ-88 integration rollout`
- `fix: correct cart rounding error reported in issue #57`
- `docs: document API auth setup for new partner onboarding`
- `test: add unit tests for CORS policy evaluation`

Bad (do not produce):
- `update files` — generic, no ticket/feature context
- `fix bug` — no context
- `feat: Added the new export endpoint.` — past tense, trailing period
- Any message ending with `Co-Authored-By: ...` or `🤖 Generated with ...`

## Before committing — checklist

- [ ] 20 words or fewer, ideally 10–15
- [ ] Imperative, no trailing period, no markdown
- [ ] Says which ticket, issue, or feature it serves
- [ ] No trailer, watermark, or attribution
- [ ] Type prefix matches the branch type

When running git commands directly, use `git commit -m "<message>"` with only the subject line, and make sure no tool or hook appends a co-author or attribution trailer. If ticket context is missing and can't be inferred from the branch name or conversation, describe the feature instead; ask only if even that is unclear.
