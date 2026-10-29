# outbox (Claude Code mod)

Holds every message Claude tries to send (WhatsApp, email, Slack) until you read it. You see the full text, every recipient and every attachment, then press Send, Edit or Hold. Nothing leaves until you press Send.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.0, files unmodified. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install outbox@agent-hub-standards` and restart Claude Code. If `outbox@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `/outbox` opens the held messages.
- Known limits (security review of 2026-10-29, upstream code unchanged): a send CLI hidden in a compound command, a `--list` or `--help` placed after a shell control token, or an MCP tool whose name contains `draft` can skip the hold. It catches the plain cases. It is not a hard guarantee that nothing leaves.

## What it can do (from `claude plugin validate`)

- Commands: `/outbox`
- Hooks: session.start, tool.call, command.run{command=outbox}, ui.render{component=Pane, requestId=outbox}
- Calls: $.clock.now, $.command.register (via setup), $.prompt.fill (via edit), $.state.get, $.state.set, $.tool.call (via send), $.ui.open, $.ui.resolve, $.ui.status (via waiting), $.ui.toast
- State it writes: outbox.held
