---
name: claude-beside-me
description: Swing a floating 3D Claude app window out from behind the speaker's head in a talking-head clip, with a typed message and reply. Use when the user asks for a "Claude beside me" effect or "/claude-beside-me".
argument-hint: <clip> [message] [reply]
---

# Claude Beside Me

Swings a Claude window out from behind your head, with a typed reply.

First read `${CLAUDE_PLUGIN_ROOT}/shared/pipeline.md` and follow it for inputs, tooling, layer order, face check and export.

User arguments: `$ARGUMENTS`

## Parameters
| Name | Default |
|---|---|
| clip | first video in the folder |
| message | `/claude-beside-me` |
| reply | `Done. I'm right here, next to you.` |

## Spec
Take the clip. Cut the person out.

- Swing a big Claude app window out from **behind** the head, tipped in 3D (turned about -12 degrees) and floating.
- Window chrome: window dots top left and the title "Claude".
- Show the user's message, then **type** the reply, with a few grey skeleton lines under it and one soft light sweep.
- The head stays **in front** of the window.
- Float a small glass Claude chip **in front** of the person.
- Keep the face clear.

Draw the window as a generic app-window mock-up in Claude's warm, minimal style; do not copy a logo from the web, use one the user supplies or a simple text/shape mark.

## Check
Confirm the head occludes the window on every frame where they overlap, the typing finishes before the window leaves, and the chip stays off the face.
