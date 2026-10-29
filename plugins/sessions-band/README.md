# sessions-band (Claude Code mod)

A band above your prompt that lists your other open Claude Code sessions, what each one is for, and an Ask button.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.2, files unmodified. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install sessions-band@agent-hub-standards` and restart Claude Code. If `sessions-band@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `/sessions` toggles the band.

## What it can do (from `claude plugin validate`)

- Commands: `/sessions`
- Hooks: session.start, prompt.submit, tool.check, tool.call, turn.complete, session.end, command.run{command=sessions}, ui.render{component=AbovePrompt}
- Calls: $.clock.every (via doSetup), $.clock.now, $.command.register (via doSetup), $.env.get (via doSetup), $.fs.list (via scan), $.fs.read (via scan), $.fs.write, $.prompt.fill, $.session.cwd (via writeMine), $.session.id (via doSetup), $.state.get, $.state.set, $.ui.resolve, $.ui.toast (via scan)
- State it writes: sessions-band.isHidden, sessions-band.nowMs, sessions-band.others
