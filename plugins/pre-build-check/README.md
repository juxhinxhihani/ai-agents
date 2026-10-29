# pre-build-check (Claude Code mod)

Before Claude builds anything, it re-reads your own CLAUDE.md rules. A reference gives the structure, never the look.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.1, files unmodified. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install pre-build-check@agent-hub-standards` and restart Claude Code. If `pre-build-check@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `PRE_BUILD_RULES=/path/a.md:/path/b.md` picks your own rule files.

## What it can do (from `claude plugin validate`)

- Settings read from the environment: `PRE_BUILD_RULES`
- Hooks: session.start, prompt.submit
- Calls: $.env.get (via doSetup), $.fs.exists (via existing), $.session.cwd (via doSetup)
