# brand-theme (Claude Code mod)

Dresses Claude Code in your brand. The spinner, the tool Claude is running and the question dialog take your colours, and a band above the prompt shows your name, open loops and how full the context is.

Vendored from [charlie947/mod-maker](https://github.com/charlie947/mod-maker) by Charlie Hills, upstream commit `05bb5ec`, mod version 0.1.0, files unmodified. Upstream status: watched live. Upstream has no licence file: use it inside this organisation and ask the author before redistributing.

A mod changes Claude Code itself (a pane, a band, a guard before a command) and runs code on your machine. It needs Claude Code 2.1.287 or newer in the terminal: mods do not run in claude.ai, Codex or the Desktop app. Install with `claude plugin install brand-theme@agent-hub-standards` and restart Claude Code. If `brand-theme@charlie-free-mods` is already installed, uninstall that copy first so the hooks do not run twice. Before trusting any mod, run `/mod-check <folder>` from the `mod-maker` mod.

## Notes

- All the colours sit in one block at the top of `hooks/theme.ts`. Change the six values and the name. The default is the charliehills.ai palette: navy `#00132F`, panels `#0A2342`, hairlines `#1C3A5E`, one sky signal `#58B6FF`.
- Your terminal app paints the background, not the mod. For a navy window run `printf '\e]11;#00132F\a'` (iTerm2, Ghostty, kitty, WezTerm) or set it in the terminal profile, then pick a dark theme with `/theme`.
- It cannot repaint the Claude mascot, the permission prompt or finished tool rows. The open-loops count shows only when the `open-loops` mod is installed. The Desktop app keeps its own look. Screenshots are in `screenshots/`.

## What it can do (from `claude plugin validate`)

- Hooks: session.start, turn.start, turn.complete, ui.render{component=Spinner}, ui.render{component=ToolUse}, ui.render{component=AskUserQuestion}, ui.render{component=AbovePrompt}
- Calls: $.clock.every, $.clock.now, $.session.usage (via readContext), $.state.get (via openLoops), $.state.set, $.ui.resolve
- State it writes: brand-theme.contextPercent, brand-theme.tick, brand-theme.turnStartMs
