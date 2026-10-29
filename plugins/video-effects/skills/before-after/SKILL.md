---
name: before-after
description: Wipe the speaker's room into a clean white studio behind them with a glowing dotted seam and Before/After pills in a talking-head clip. Use when the user asks for a before/after wipe, room-to-studio background swap, or "/before-after".
argument-hint: <clip> [before label] [after label]
---

# Before After

Wipes your room into a clean white studio behind you.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default |
|---|---|
| clip | first video in the folder |
| before label | `Before` |
| after label | `After` |

## Spec
Take the clip. Cut the person out.

- Wipe the room behind the person into a clean white studio (the person stays in front of both).
- Run the seam from the right edge to the middle and let it keep drifting a little.
- Seam style: a white line with a soft glow, led by a fine dot pattern.
- Put a glass "Before" pill on the left side, and an "After" pill in Claude clay `#D97757` with white text on the right.
- Let both pills sway gently in 3D.
- Keep the face clear.

The studio is a clean white backdrop with soft floor shadow/gradient. Blend the matte edges so the person looks lit for the white side too (slight edge softening, no old-room colour fringe).

## Check
Confirm the seam never lands on the face box at the hold (keep it drifting around the middle, or offset pills and seam highlight away from the face), and that there is no room fringe on the matte edge over the white area.
