---
name: pixel-title
description: Build a dot-matrix title word by word above the speaker's head over a dark dotted field that dissolves back into the footage in a talking-head clip. Use when the user asks for a pixel title, dot-matrix title, or "/pixel-title".
argument-hint: <clip> [words separated by /] [beat times in seconds]
---

# Pixel Title

Builds your title out of dots, word by word, above your head.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default |
|---|---|
| clip | first video in the folder |
| words | `Stop / the / scroll.` |
| word times | `0.3, 0.62, 0.88` s |
| dissolve start | `0.6` s |

## Spec
Take the clip.

- Wipe a near-black field down over the whole frame and fill it with a grid of small dark grey dots, 16px apart.
- Build the words one at a time out of white dots, big and centred **above the hairline**, with a blue `#0071E3` dot copy offset 5px behind each word.
- Bring the words in at the given times.
- Each word grows from 84% to full size, then keeps pushing slowly toward the camera.
- From the dissolve start, dissolve the dark field back into the footage and keep the title on screen with a soft drop shadow.
- Keep the face hidden for as little time as possible.

Render the dot-matrix text by rasterising each word in a heavy sans-serif, sampling it on the 16px grid, and drawing a dot where coverage passes a threshold. Keep the whole title within the middle 80% of the frame width, shrinking the type if a word would overflow.

## Check
Confirm the title sits above the hairline (use the face box top), the field fully dissolves, and the face is covered only during the initial wipe.
