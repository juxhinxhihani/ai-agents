# mod-maker (Claude Code mod)

Finds what you ask Claude Code again and again, then builds a mod so you never ask again.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.1, files unmodified. Upstream status: the maker itself. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install mod-maker@agent-hub-standards` and restart Claude Code. If `mod-maker@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `/mod-audit` reads the prompts you typed in your last 30 sessions and ranks what you ask again and again, with real counts. Your prompts never leave your computer. `MOD_AUDIT_SESSIONS=50` reads 50 sessions.
- `/mod-build 2` builds a mod for item 2 on that list with Claude Code's own mod-writing skill, writes a test and checks it passes.
- `/mod-check <folder>` says in plain English what a mod can read, run and send, before you trust it.
- The habit spotter is always on: the third time you ask the same thing in one session, a bar above your prompt asks "Make it a mod?".

## What it can do (from `claude plugin validate`)

- Commands: `/mod-audit`, `/mod-build`, `/mod-check`
- Settings read from the environment: `MOD_AUDIT_HISTORY`, `MOD_AUDIT_SESSIONS`
- Hooks: tool.call, session.start, command.run{command=mod-audit}, command.run{command=mod-build}, command.run{command=mod-check}, tool.call{tool=mcp__mod-maker__check_mod}, prompt.submit, ui.render{component=AbovePrompt}
- Calls: $.command.register (via doSetup), $.env.get (via doSetup), $.fs.list (via checkMod), $.fs.read (via checkMod, runAudit), $.process.run (via checkMod), $.prompt.fill, $.prompt.submit, $.state.get, $.state.set, $.store.get, $.store.set (via runAudit), $.tool.register (via doSetup), $.ui.resolve
- State it writes: mod-maker.groups, mod-maker.offer
