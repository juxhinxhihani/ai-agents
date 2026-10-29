# video-effects (Claude Code plugin)

Nine talking-head video effects as slash commands. Each skill takes your clip, builds one effect on top of it, and exports a 9:16 H.264 video.

Based on the "9 Video Effects for Claude" prompt set by Charlie Hills (MarTech AI).

## Install / load

This plugin lives in `plugins/video-effects` of the ai-agents repo and is served by the Agent Hub like the others. It renders with the sibling `hyperframes` plugin (`plugins/hyperframes`, vendored from heygen-com/hyperframes), so install both.

Try it locally without the hub:

```bash
claude --plugin-dir plugins/video-effects --plugin-dir plugins/hyperframes
```

Then open Claude Code in the folder with your clip and run, for example:

```
/video-effects:logo-orbit my-clip.mp4
/video-effects:typewriter-cut my-clip.mp4 Claude 1.25
/video-effects:growth-chart my-clip.mp4 250000 "LinkedIn followers"
```

## Effects

| Command | What it does |
|---|---|
| `logo-orbit` | Tool logos spin on a tilted ring round your head |
| `claude-beside-me` | A 3D Claude window swings out from behind you and types a reply |
| `typewriter-cut` | Newsprint pages hard-cut behind you with one word locked in a stamp |
| `reel-fan` | Your own reels fan out on cards in an arc round your head |
| `shutter-strike` | Photo prints of you slam in like a camera flash |
| `growth-chart` | 3D bars climb behind you and a card counts up to your real number |
| `before-after` | Your room wipes into a white studio |
| `pixel-title` | A dot-matrix title builds above your head |
| `all-at-once` | Logo orbit and reel fan hit together on one word |
| `motion-design-system` | Builds a `MOTION.md` brand file from reference frames, applies it to every effect, audits and takes designer notes |

## Tips
- One effect per beat; a new one about every 2 seconds is already fast.
- Every skill ends by checking that nothing in front covers your face; see `shared/pipeline.md`.
- Too long? Give a time in seconds. Text off the edge? Graphics stay in the middle 80%. Washed out on Instagram? The export is already H.264 limited (tv) range.
