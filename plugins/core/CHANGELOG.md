# Changelog

## 1.1.0

- Add `brainstorming` (user-invoked only: `/core:brainstorming`): spike, bounded and architectural paths with approval gates before implementation. Adapted from obra/superpowers (MIT, see the skill's LICENSE): the browser visual companion is left out (its launcher scripts were missing and it loads a remote logo), and the plan step works without the writing-plans skill.
- SessionStart hook no longer lists skills marked `disable-model-invocation: true`.

## 1.0.0

- First release: skills migrated from ~/skills (folders identical to their .skill zips), repo-bootstrap rewritten for `agent-hub init-repo`, quality kit added as templates (monorepo-aware gate, review freshness check, 20-word commit rule, pinned MCP versions), SessionStart context hook, review agents and commands.
