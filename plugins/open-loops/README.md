# open-loops (Claude Code mod)

A pane that lists every ask you make in a session. Claude can only tick one off with proof. Right after you send a prompt a band shows "I heard 3 asks" and numbers each one.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.4, files unmodified. Upstream status: watched live. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install open-loops@agent-hub-standards` and restart Claude Code. If `open-loops@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `/loops` opens the pane.

## What it can do (from `claude plugin validate`)

- Commands: `/loops`
- Hooks: tool.call, session.start, command.run{command=loops}, classic.Stop, prompt.submit, tool.call{tool=mcp__open-loops__close_loop}, tool.call{tool=mcp__open-loops__add_loop}, tool.call{tool=mcp__open-loops__drop_loop}, ui.render{component=Pane, requestId=open-loops}, ui.render{component=AbovePrompt}
- Calls: $.command.register (via doSetup), $.env.get (via doSetup), $.session.cwd (via doSetup), $.state.get, $.state.set, $.tool.register (via doSetup), $.ui.open, $.ui.resolve, $.ui.status (via refreshStatus)
- State it writes: open-loops.heard, open-loops.loops, open-loops.nextId
