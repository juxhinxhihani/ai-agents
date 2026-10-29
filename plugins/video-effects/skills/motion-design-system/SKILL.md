---
name: motion-design-system
description: Build, apply and audit a MOTION.md brand design system for motion graphics and video. Use when the user wants their videos to match their brand, gives reference frames of motion they like, asks to "create MOTION.md", or wants a motion/video result reviewed against their brand rules and given designer-style notes.
argument-hint: build [examples folder] | apply | audit [video or frames] | notes <feedback>
---

# Motion design system (MOTION.md)

One file of rules (colours, type, timing, movement, finish, never-do list) that every effect and video reads **before** it animates anything. It sets the look, not the ambition: "go all out" still means go all out.

User arguments: `$ARGUMENTS`

Pick the mode from the first word of the arguments; with none, ask which of the four the user wants.

## build: write MOTION.md from reference frames
1. Find the frames: the folder given, otherwise `./examples`. Expect about five screenshots or frames of motion the user likes (Dribbble, Pinterest, their own videos). If there are fewer than three, say so and ask for more.
2. Look at every frame and write one file, `MOTION.md`, covering:
   1. Every colour as a hex code, and what each one is for
   2. The fonts and the type sizes
   3. Timing: how things come in, how long they hold, how they leave
   4. How things move: frame rate, easing, anything that makes it feel handmade
   5. Texture and finish
   6. Five things the motion must never do, named plainly
   7. One example, described shot by shot, of it done right
3. Work only from what is in the frames. Where something cannot be told, write `ASK ME` rather than guessing. If the frames show more than one distinct look, name them and ask which one to use.
4. **Show the file before saving it.** Save to the project root only after the user agrees.

## apply: make every video read it first
Add this block to the project's `CLAUDE.md` (create it if missing; do not duplicate it if present):

```
Before designing, generating or animating anything, read MOTION.md in full.

Every colour, font, timing and motion value comes from that file.

The file sets the look, not the ambition. When I say go all out, go all out.

If something I ask for is not covered there, ask me rather than choosing for yourself.

When you have finished, check your own frames against MOTION.md, fix what fails, and only then show me.
```

Optional second block, for pasted third-party components:

```
Whenever I paste a component prompt or third-party component code, treat it as a structural donor only. Keep its engineering. Replace its demo copy with my real copy, and translate every colour, border, shadow, font and timing to MOTION.md.
```

Show the diff to `CLAUDE.md` before writing it. Every other skill in this plugin already reads `MOTION.md` first when it exists (see `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md`).

## audit: check a video against MOTION.md and Apple's motion rules
1. Pull 8-12 frames across the video (including the busiest and the last), and read `MOTION.md`.
2. If the `apple-design` skill (from the `design` plugin, or `npx skills add emilkowalski/skills --skill apple-design`) is available, also apply it to the motion: easing, springs, interruptibility, velocity, restraint.
3. Report a **ranked list, worst first**. For each item: what is off, the frame or time, and the exact rule it breaks (a MOTION.md line or an apple-design principle). No vague "feels cheap": turn it into a fix.

## notes: apply designer feedback
Treat each note as one change that leaves the rest alone. Restate the notes as a short list ("slow scene 2", "full stop after 'in your voice'", "swap voice for a backing track"), make only those changes, re-render, and re-check the changed frames against `MOTION.md`. If a note conflicts with `MOTION.md`, say so and ask which wins.

## Rules
- Never invent brand values; use `ASK ME` or ask.
- Do not overwrite an existing `MOTION.md` without showing the diff.
- Hex codes come from the frames, not from memory of what the brand "usually" uses.
