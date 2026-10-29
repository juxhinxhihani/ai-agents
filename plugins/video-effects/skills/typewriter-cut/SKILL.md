---
name: typewriter-cut
description: Hard-cut a typed newsprint page behind the speaker in a talking-head clip, with one word locked in a clay-red stamp in front. Use when the user asks for a typewriter cut, typed-page cuts, or "/typewriter-cut".
argument-hint: <clip> [stamp word] [duration seconds]
---

# Typewriter Cut

Flicks a typed page behind you with one word locked in a stamp.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default |
|---|---|
| clip | first video in the folder |
| stamp word | `Claude` |
| duration | `1.25` s |

## Spec
Take the clip. Cut the person out so the effect sits **behind** the head.

**Page**
- Fill the frame behind the person with one full sheet of warm newsprint (cream to light grey, with paper grain), with 13 lines of typed text on a 100px line pitch.
- Bring the page in zoomed to 1.16 and settle it to 1.0 over 12 frames.

**Cuts** (30 fps)
- Hard-cut the page at frames 12, 15, 18, 21 and 24 (3 frames apart), rest for 7 frames, then cut again at 31, 34 and 37.
- On each cut change the article, the typeface (Georgia, Courier New, Helvetica Neue, Times, American Typewriter, Baskerville, Menlo) and the line positions, with a small jitter of up to 11px and 0.45 degrees.
- Lines further from the middle row get softer.

**Stamp** (in front of the person)
- On row 3, lock the stamp word. It never moves while the sentence around it changes on every cut.
- Style: clay red `#B5452E`, cream `#F5EEE2` text in bold Menlo, 86px, 5px corner radius, fine paper grain, soft drop shadow, slightly pressed inner edge, like an ink stamp.
- Pop it in from 1.35x to 1x with a quick blur.

Keep the face clear. Run the whole effect for about the given duration (default 1.25s).

## Check
Verify the stamp's pixel position is identical on every cut frame, and that the stamp does not cover the face (shift it if the face box clashes with row 3, keeping it fixed across cuts).
