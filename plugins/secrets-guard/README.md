# secrets-guard (Claude Code mod)

Stops Claude opening your .env and key files, masks API keys if one shows up in a command's output, and lets you hand Claude a key through a pane without it ever seeing the value.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.3, files unmodified. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install secrets-guard@agent-hub-standards` and restart Claude Code. If `secrets-guard@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- `/env` opens the pane. The test files hold fake keys, allow-listed in the repo's `.gitleaks.toml`.
- Known limits (security review of 2026-10-29, upstream code unchanged): the key pane writes to the `.env` file name the model supplies, with no check that it is a secrets file inside the project, and the read block matches reader commands by argument text, so an indirect read (a script, a glob, command substitution) is not caught. It reduces accidental exposure. It is not a sandbox.

## What it can do (from `claude plugin validate`)

- Commands: `/env`
- Hooks: session.start, command.run{command=env}, tool.call{tool=mcp__secrets-guard__env_list}, tool.call{tool=mcp__secrets-guard__env_request}, tool.call, ui.render{component=Pane, requestId=env}
- Calls: $.command.register (via doSetup), $.fs.list (via codeReads), $.fs.read (via codeReads, loadKeys, save), $.fs.write (via save), $.prompt.submit (via save, skip), $.session.cwd (via loadKeys), $.state.get, $.state.set, $.tool.register (via doSetup), $.ui.open, $.ui.resolve, $.ui.toast
- State it writes: secrets-guard.error, secrets-guard.file, secrets-guard.keys, secrets-guard.missing, secrets-guard.requests
