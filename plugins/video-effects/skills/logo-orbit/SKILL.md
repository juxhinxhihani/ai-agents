---
name: logo-orbit
description: Spin tool logos in a tilted ring around the speaker's head in a talking-head clip, passing in front of the shoulders and behind the head. Use when the user asks for a logo orbit, logo ring, or "/logo-orbit".
argument-hint: <clip> [logo files or names, comma separated]
---

# Logo Orbit

Spins your tool logos round your head, in front of you and behind you.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default | Notes |
|---|---|---|
| clip | first video in the folder | talking-head clip |
| logos | Claude, Claude Code, GPT Image, Higgsfield, Notion, Apify, Granola, Perplexity | 8 tiles by default; use the count given. Logo image files must come from the user. |

## Spec
Take the clip. Cut the person out so graphics can pass behind them. Put the logo tiles of the tools on a tilted ring round the shoulders.

- Ring: an ellipse about 720px wide and 220px tall on a 1080x1920 frame, tipped -6 degrees, drawn with a thin blue line.
- The **near half** of the ring passes **in front** of the person, sharp.
- The **far half** sits **behind** the person and slightly blurred.
- Animation: spin the tiles in, keep them turning through the hold, then fly them out.
- Keep the face clear the whole time.

## Check
Render spot-check frames at the spin-in, mid-hold and fly-out; confirm near tiles never cross the face box and far tiles are visibly behind the head and shoulders.
