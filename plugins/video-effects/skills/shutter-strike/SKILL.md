---
name: shutter-strike
description: Slam flat photo prints of the speaker in round their head like a camera flash on set beats in a talking-head clip. Use when the user asks for a shutter strike, photo-print slams, or "/shutter-strike".
argument-hint: <clip> [beat times in seconds]
---

# Shutter Strike

Slams in photo prints of you, like a camera flash.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default |
|---|---|
| clip | first video in the folder |
| beats | `0.12, 0.34, 0.56, 0.78` s |

## Spec
Take the clip. Grab 4 stills of the person from the clip and print them as flat photo prints with a white border.

- Slam one in per beat, round the head but **never over the face**.
- Each print comes in with hard steps on the 30fps grid: scale 1.34, then 1.10, then 0.97, then 1.00, with a small turn on each step.
- On its first 2 frames the print burns bright like a camera flash, with a white glow round it, and the whole frame jolts down 7px for 1 frame.
- Flat 2D only, no 3D arc.
- After landing, let the prints drift slowly.
- One print sits **in front** of the person; the rest sit behind (use the matte).

Pick stills with open eyes and a clear expression (avoid blinks and motion blur).

## Check
Check the first 2 frames of each slam (flash + jolt) and a late frame (drift); confirm no print touches the face box, including mid-scale at 1.34.
