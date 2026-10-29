# show-it (Claude Code mod)

When Claude makes a page, image or video, it opens by itself in the background without stealing focus. `/show` brings it to the front.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.2, files unmodified. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install show-it@agent-hub-standards` and restart Claude Code. If `show-it@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## What it can do (from `claude plugin validate`)

- Commands: `/show`
- Hooks: session.start, prompt.submit, tool.call, turn.complete, command.run{command=show}
- Calls: $.clock.now, $.command.register (via doSetup), $.env.get (via doSetup), $.fs.stat (via capture), $.process.run (via doSetup, show), $.session.cwd, $.state.get, $.state.set, $.ui.status, $.ui.toast
- State it writes: show-it.lastShown, show-it.pending
