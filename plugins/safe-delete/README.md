# safe-delete (Claude Code mod)

When Claude deletes files, they go to the Bin instead. You get a receipt, and `/undo-delete` puts the last batch back.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.2, files unmodified. Upstream status: watched live. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install safe-delete@agent-hub-standards` and restart Claude Code. If `safe-delete@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- It catches the delete commands Claude types: `rm`, `rm -r`, `rm -rf`, `find -delete` and `git clean`. It does not catch a delete hidden inside a script Claude runs (such as `bash cleanup.sh`), or a delete you run yourself.
- macOS and Linux. On Windows it stops the delete and asks you to do it by hand.
- Known limits (security review of 2026-10-29, upstream code unchanged): the preview runs your `find` arguments with `-delete` swapped for `-print0`, so a `find` that also carries `-exec` would run that action during the preview. Detection strips only `sudo`, `command` and `nice`, so a quoted, escaped or `VAR=x`-prefixed `rm` can slip past. Treat it as a safety net, not a security boundary, and keep backups.

## What it can do (from `claude plugin validate`)

- Commands: `/undo-delete`
- Hooks: prompt.submit, tool.call, session.start, tool.call{tool=Bash}, command.run{command=undo-delete}
- Calls: $.clock.now, $.command.register (via doSetup), $.env.get (via doSetup), $.fs.read (via readReceipts), $.fs.write (via writeReceipts), $.process.run (via doSetup, runner), $.session.cwd, $.ui.toast
