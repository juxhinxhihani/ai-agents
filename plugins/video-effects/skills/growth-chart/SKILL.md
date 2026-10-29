---
name: growth-chart
description: Raise extruded 3D bars behind the speaker in a talking-head clip with a glass card that counts up to a real number. Use when the user asks for a growth chart, follower counter, or "/growth-chart".
argument-hint: <clip> <real number> <label> [bar count]
---

# Growth Chart

Raises 3D bars behind you and counts up to your real number.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default | Notes |
|---|---|---|
| clip | first video in the folder | |
| number | **required** | Use only a real number the user gives. If none is given, ask. Never make one up. |
| label | **required** | e.g. "LinkedIn followers" |
| bars | 9 | |

## Spec
Take the clip. Cut the person out.

- **Behind** the person, raise the extruded 3D bars one by one in a turned plane (about -18 degrees across, 7 degrees down), with heights rising like a staircase.
- Draw a dark line with a white halo over the bar tops, with a small blue dot riding along it.
- **In front**, put a glass card that counts from 0 to the number, with the label.
- Keep the face clear.

Format the number with thousands separators (e.g. 250,000), ease the count so it lands exactly on the final value, and hold the final value on screen for at least half a second.

## Check
Confirm the last counted frame shows exactly the given number, the bars are all behind the head, and the card is off the face box.
