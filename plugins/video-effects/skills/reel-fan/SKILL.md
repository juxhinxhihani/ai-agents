---
name: reel-fan
description: Fan the user's own reels out on floating cards in an arc round the speaker's head in a talking-head clip. Use when the user asks for a reel fan, card fan of videos, or "/reel-fan".
argument-hint: <clip> [reel files, 5 by default]
---

# Reel Fan

Fans your own reels in an arc round your head.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default | Notes |
|---|---|---|
| clip | first video in the folder | talking-head clip |
| reels | 5 | the user's own reel video files; ask if not supplied |

## Spec
Take the clip. Cut the person out. Put the reels on cards in an arc round the head.

- The **middle 3** cards sit **behind** the person, soft (slightly blurred).
- The **two end cards** come **in front** of the person, sharp, and turn in toward the centre.
- Let the whole arc sway a little, let each card float on its own, and pan each reel slowly inside its frame.
- Keep the face clear.

If a different number of reels is given, keep the same rule: the two outer cards in front, all the others behind.

## Check
Confirm the front cards stay clear of the face box through the whole sway, and that each reel is cropped to fill its card (no black bars).
