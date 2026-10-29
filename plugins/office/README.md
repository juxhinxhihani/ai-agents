# office (Claude Code mod)

A pixel-art office in a local web page. Each Claude Code session gets a desk with a name tag: you see what it is doing, the files it touched, notes flying between sessions and a Done-by clock that re-estimates from the real time each step takes. It chimes when a long answer finishes.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.1, files unmodified. `plugin.json` gained an `author` field (validator warning upstream), nothing else changed. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install office@agent-hub-standards` and restart Claude Code. If `office@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `/office` prints the page link, `/desk Writer` names your desk. The page is a local file under your home folder, so nothing leaves your computer.

## What it can do (from `claude plugin validate`)

- Commands: `/desk`, `/office`
- Hooks: session.start, command.run{command=desk}, command.run{command=office}, prompt.submit, turn.start, tool.call{tool=mcp__office__plan}, tool.call{tool=mcp__office__name_desk}, tool.call{tool=mcp__office__name_peer}, tool.call{tool=mcp__office__step_done}, tool.call, session.send, session.receive, turn.complete, session.end
- Calls: $.audio.play, $.clock.every (via startTicker), $.clock.now (via ensure, publish, save), $.command.register (via doSetup), $.env.get (via ensure), $.fs.list (via publish), $.fs.read (via doSetup, ensure, publish), $.fs.write (via doSetup, publish, save), $.session.id (via ensure), $.store.get (via ensure), $.store.set, $.tool.register (via doSetup)
