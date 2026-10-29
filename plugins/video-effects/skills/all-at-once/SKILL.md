---
name: all-at-once
description: Bring the logo orbit and the reel fan in together on one spoken word with a quick scale bump in a talking-head clip. Use when the user asks for an all-at-once finale, combined logo orbit and reel fan, or "/all-at-once".
argument-hint: <clip> [trigger word] [3 logos] [reel files]
---

# All At Once

Brings the logo orbit and the reel fan in together on one word.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

This effect has nothing new to build: it combines two existing specs.
- Logo orbit: `${CLAUDE_PLUGIN_ROOT}/skills/logo-orbit/SKILL.md`
- Reel fan: `${CLAUDE_PLUGIN_ROOT}/skills/reel-fan/SKILL.md`

Read both and use them as the building blocks.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default | Notes |
|---|---|---|
| clip | first video in the folder | |
| logos | Claude, GPT Image, Notion | 3 logos |
| reels | 5 of the user's own reels | |
| trigger word | `at once` | find when it is spoken in the clip (transcribe the audio, e.g. `npx hyperframes transcribe` or Whisper, and use the word's start time); if it cannot be found, ask for a time |

## Spec
Take the clip. Cut the person out.

- Bring in the logo orbit (3 logos) and the reel fan at the **same moment**.
- Slam everything in together on the trigger word with a quick 7% scale bump, then settle.
- Keep the face clear.

Ring and fan must not collide: the orbit sits around the shoulders, the fan around the head; if they overlap, scale the fan up/out slightly rather than the ring. Keep the front-layer rules of both specs (near half of ring in front; two end cards in front).

## Check
Confirm both effects start on the same frame (the trigger word's frame), the bump peaks at 1.07 and settles to 1.0, and nothing in front touches the face box.
