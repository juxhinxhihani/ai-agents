# plain-reply (Claude Code mod)

Grades every reply for length, long sentences and jargon. Over your bar, a "Say it simpler" button puts a rewrite request in your prompt box. You press Enter.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.0, files unmodified. Upstream status: tested only. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install plain-reply@agent-hub-standards` and restart Claude Code. If `plain-reply@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- The bar is plugin user config: `maxWords` (150), `maxSentence` (20 words) and `maxJargon` (3).

## What it can do (from `claude plugin validate`)

- Hooks: turn.complete, classic.Stop, prompt.submit, ui.render{component=AbovePrompt}
- Calls: $.prompt.fill, $.state.get, $.state.set, $.ui.resolve
- State it writes: plain-reply.grade
