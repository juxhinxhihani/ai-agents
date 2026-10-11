# Change Record - Skill inbox: save skills from any chat or machine

| Field | Value |
|-------|-------|
| Date | 2026-10-07 |
| Branch | fix/peaceful-cerf-k3m98q |
| Ticket / Story | User request: make the hub easier to use daily and keep all skills and plugins in it |
| Type | feat |
| Risk | medium (new write path into the hub; promotion stays behind the publisher role and the normal publish checks) |
| Reports | n/a |

## 1. Business context (why)
- As a hub user, I want to save a useful workflow as a skill from any chat (including my phone) or from my machine, so that every skill I use ends up in one place instead of scattered folders and chat history.
- As a publisher, I want to review those drafts before they reach teammates, and bring them into git, so that quality and the git history stay intact.
- Acceptance criteria:
  ```gherkin
  Given a claude.ai chat connected to Agent Hub
  When I ask "Save this as a skill in Agent Hub"
  Then a draft appears in my Inbox with a review link, and nothing is served to anyone yet

  Given skills in ~/.claude/skills, ~/.codex/skills and ~/.agents/skills
  When I run agent-hub import
  Then only skills the hub and my inbox do not already have are uploaded as drafts, and folders synced from the hub are skipped

  Given drafts in my Inbox and the publisher role on a catalog
  When I select drafts, choose a plugin and press "Add and publish"
  Then a new plugin version with those skills is published and the drafts leave the inbox

  Given a promoted plugin version
  When I run agent-hub export-plugin standards/<plugin> in the repository
  Then the plugin folder matches the hub version and I can review git diff and commit
  ```
- Business impact: one capture path for skills from every client; fewer lost or duplicated skills; git stays the source of truth.

## 2. Technical summary (what & how)
- Data: new table `skill_drafts` (owner, name unique per owner, description, canonical `.skill` zip as bytea, content sha256, file count, source mcp/api/ui, OAuth client, note). Migration `0002` (expand only).
- Auth: new scope `skills:draft` and action `DRAFTS` (owner-only, not tied to a catalog). MCP connections ask for `mcp skills:draft` by default (challenge, protected resource metadata, default scope); the CLI login asks for it too.
- `catalogs/drafts.py`: build from chat text (frontmatter generated with safe YAML, extra text files with strict relative paths, 1 MB, 20 files), secret scan, content digest (also used by the CLI), save/replace/no-op, inbox cap 200, promote into an existing plugin (`with_skills`) or a new plugin (`new_plugin`, 0.1.0), always through `service.publish`.
- MCP: `save_skill`, `list_drafts`; hidden and refused without `skills:draft`; 60 saves per hour per user.
- API: `GET /api/drafts`, `POST /api/drafts` (multipart `.skill`, 300 per hour per user).
- Web: `/inbox`, `/inbox/{id}` (all files shown, escaped), download, discard (confirm dialog), upload, promote; dashboard notice; nav entry with the Phosphor `tray` icon.
- CLI: `agent-hub save`, `agent-hub import` (scan, compare with hub bundles and the inbox by content digest, dry run, confirm), `agent-hub export-plugin` (download the served archive, verify sha256, write changed files, report local-only files).
- Clear error for SKILL.md frontmatter that is not valid YAML.

## 3. Quality evidence
| Check | Result |
|-------|--------|
| Lint / types | ruff format + check, mypy strict: clean |
| Unit + integration + e2e tests | 276 passed (Testcontainers PostgreSQL 18, Playwright Chromium with axe), coverage 90.9% (gate 85%) |
| Migration up/down/up | passed |
| bandit | no findings |
| Plugin checks | `scripts/check_plugins.py` ok |

## 4. Security & privacy
- Spoofing/Elevation: drafts are owner-only (404 for everyone else on page, download, discard, promote); promotion needs a web session, CSRF token and the publisher role (catalog admin for a new plugin).
- Tampering: a prompt-injected chat can only write to the caller's private inbox; every file is shown before promotion; the promoted archive passes the full publish validation (paths, symlinks, sizes, secrets).
- Information disclosure: secrets are rejected at save time; drafts never appear in search, bundles, marketplaces or MCP reads.
- DoS: per-user caps on drafts and save rate; uploads limited to 5 MB.
- Audit: `draft.saved`, `draft.promoted`, `draft.discarded`.

## 5. Observability
- Audit events above; request logs as before. No new metrics.

## 6. Rollout & rollback
- Deploy runs migration `0002` before the app. Existing claude.ai/ChatGPT connectors keep working read-only; reconnect to grant `skills:draft`. CLI users re-run `agent-hub login`.
- Rollback: deploy the previous tag (the extra table is ignored); `alembic downgrade 0001` drops drafts.

## 7. Follow-ups / ADRs
- Optional: open a pull request automatically on promotion (GitHub App) instead of `agent-hub export-plugin`.
- Optional: let readers submit drafts to a publisher for review.
