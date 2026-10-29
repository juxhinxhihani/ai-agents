# mission-control (Claude Code mod)

A live panel above your prompt. The plan fills as a bar, a line says what Claude is doing in plain English, your asks tick off, and a chime and a Done banner play when it finishes.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.4, files unmodified. Upstream status: watched live. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install mission-control@agent-hub-standards` and restart Claude Code. If `mission-control@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- In a short terminal window an open pane (such as the `open-loops` list) takes the space above the prompt, so the panel does not show. Close the pane, or use mission-control on its own: it keeps its own list of your asks.
- Sounds are the three `.wav` files in `sounds/`.

## What it can do (from `claude plugin validate`)

- Commands: `/mission`, `/mission-rows`
- Hooks: session.start, command.run{command=mission-rows}, command.run{command=mission}, turn.start, prompt.submit, tool.call{tool=mcp__mission-control__add_ask}, tool.call{tool=mcp__mission-control__set_plan}, tool.call{tool=mcp__mission-control__step_done}, tool.call{tool=mcp__mission-control__tick_ask}, tool.check, tool.call, turn.complete, ui.render{component=AbovePrompt}, ui.render{component=ToolUse}, ui.render{component=ToolResult}
- Calls: $.audio.play, $.clock.every (via start), $.clock.now, $.command.register (via doSetup), $.state.get, $.state.set, $.tool.register (via doSetup), $.ui.resolve
- State it writes: mission-control.mission, mission-control.plainRows
