# agent-plugins-<slug>

Private plugin for one client, served by Agent Hub in the `client-<slug>` catalog to members granted access.

- Edit `plugin/skills/*` (keep SKILL.md under 300 lines; detail in `references/`).
- PR: CI validates. Release: bump `plugin/.claude-plugin/plugin.json` version and `plugin/CHANGELOG.md`, tag `v<version>`.
- Repository variables: `AGENT_HUB_URL`, `AGENT_HUB_CATALOG`; secret `AGENT_HUB_PUBLISH_TOKEN` (PAT with catalog:publish on this catalog only); environment `plugins`.
