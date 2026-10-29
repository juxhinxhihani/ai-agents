# done-ping (Claude Code mod)

A desktop notification with a sound when Claude finishes a long answer or may need your OK. Short answers stay quiet.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.1, files unmodified. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install done-ping@agent-hub-standards` and restart Claude Code. If `done-ping@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `DONE_PING_AFTER_SECONDS=60` only pings for answers longer than a minute (default 20 seconds).

## What it can do (from `claude plugin validate`)

- Settings read from the environment: `DONE_PING_AFTER_SECONDS`
- Hooks: prompt.submit, tool.call, session.start, turn.complete, tool.check
- Calls: $.env.get (via doSetup), $.process.run (via doSetup, ping)
