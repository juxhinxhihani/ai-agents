# reel-editing

Vendored copy of the 41 skills from [charlie947/reel-editing-skills](https://github.com/charlie947/reel-editing-skills) (Charlie Hills, MIT, upstream plugin `reel-editing-skills` 1.0.0), copied here so the hub serves them to every client. Claude cuts a to-camera take, builds every motion graphic as code in your brand, draws each frame and renders the MP4. One build gives a 9:16 reel, a 4:5 LinkedIn video, a 1:1 ad and a 16:9 video for YouTube, a website or a sales email.

- Upstream commit: `d33f44988c0467c21d931aab35cc81d269e4b815` (the `main` zip taken on 2026-10-29). The plugin is named `reel-editing` here (upstream: `reel-editing-skills`) for a shorter slash prefix. Skills are upstream copies with one change: the 21 effect skills call the engine as `${CLAUDE_PLUGIN_ROOT}/skills/video-effects` instead of `~/.claude/skills/video-effects`, and the engine skill has one extra paragraph on flat copies and `PUPPETEER_PATH`. Left out: the pack's marketplace file and validator. Licence: [LICENSE](LICENSE).
- Update: copy upstream `skills/` over this folder's, replace every `~/.claude/skills/video-effects` with `${CLAUDE_PLUGIN_ROOT}/skills/video-effects` again (21 files), re-add the flat-copy paragraph in `skills/video-effects/SKILL.md`, review `git diff`, bump the version to match and add a CHANGELOG line.

## Requirements

`ffmpeg`, Node 18 or newer and Python 3. Whisper (free, local) gives the word timings. `behind-my-head`, `tier-list` and the 20 effects cut you out of the frame with RobustVideoMatting (free, local: `python3 -m pip install torch torchvision`). `torch.hub` downloads that model from GitHub the first time. It is GPL-3.0 licensed and not bundled here. The effects engine also needs puppeteer: run `npm i puppeteer` once in a folder of your own and point `PUPPETEER_PATH` at its `node_modules/puppeteer`. A plugin update replaces the plugin folder, so do not install it inside.

## Try it

```bash
claude --plugin-dir plugins/reel-editing
```

Open Claude Code in an empty folder and run `video-intake` with your recording. Run `brand-setup` once with your website. Every edit is one HTML page with a `seek(t)` function that draws any moment of the video from the time alone. A small script shoots every frame in Chrome and ffmpeg turns them into an H.264 file no platform washes out. `video-intake` sets that page up (the starter lives inside the skill). Every other skill edits one file in it, `video.js`. The order: `video-intake`, then `brand-setup`, then `opening-hook`, then one video type, then the moves you want, then `video-sound`, `video-check` and `every-format`.

One effect on your own clip, one command:

```bash
node ${CLAUDE_PLUGIN_ROOT}/skills/video-effects/run.cjs grid-dive my-clip.mp4 grid-dive.mp4
```

## The skills

| Group | Skill | What it does |
|---|---|---|
| Start | `video-intake` | Checks the file, transcribes word by word, cuts pauses on true silence, sets up the project |
| Start | `brand-setup` | Reads your website's real styles. Your colours, font and logo go into every video |
| Start | `opening-hook` | The two lines on screen from frame 0, in three tested looks. They double as the thumbnail |
| Video type | `product-demo` | Your real site or app on screen. One exact highlight lands on each feature as you name it |
| Video type | `explainer-video` | Clean canvas, one object per point that changes on the word |
| Video type | `big-idea-video` | One big 3D object per beat that acts out the idea you say |
| Video type | `news-reaction` | Industry news over real footage, one clean run per spoken line |
| Video type | `toolkit-video` | A prompt bar types each item and shows what it does, every 2 seconds |
| Video type | `call-clips` | A long recording into the 3 to 5 best short clips, ranked, with hooks and captions |
| Video type | `tier-list` | An S to F tier list. Each item drops into its row on the word, your head breaks out of the card below |
| Move | `zoom-cut` | Zooms into the thing you point at instead of a hard cut |
| Move | `word-highlight` | One box exactly on a word or a number, measured off the pixels |
| Move | `animated-numbers` | Counts, flip clocks and rings that land on the spoken number |
| Move | `behind-my-head` | Cuts you out and puts a real page or a big number behind you, landing on the word |
| Move | `call-to-action` | The right ending for each place: comment keyword, links in the post, or a book-a-call card |
| Look | `apple-style` | Light canvas, glass, springs |
| Look | `stripe-style` | Fintech look, fast snap ease, 16 ready payment moments |
| Finish | `video-sound` | Voice at one gain, music 12 dB under to the last frame, the right loudness per platform |
| Finish | `video-check` | File format, safe zones, reading time, loudness and a contact sheet to look at |
| Finish | `every-format` | One build, four sizes: 9:16, 4:5, 1:1 and 16:9, each with that platform's rules |
| Engine | `video-effects` | The shared engine behind the 20 effects: fits your clip, cuts you out, renders the MP4 (`run.cjs list` names them, `--check` tests the fit without rendering) |

The 20 effects, each its own skill on the engine: `grid-dive`, `title-orbit`, `magnifying-lens`, `portal`, `clone-room`, `infinite-zoom`, `cube-spin`, `liquid-glass`, `screen-in-screen`, `frame-break`, `tile-tunnel`, `depth-ui`, `vertigo`, `phone-fan`, `shatter`, `spotlight`, `pull-back-reveal`, `ribbon-wrap`, `zoom-through` and `head-pop-out` (an ending). Six of them take `--words`.

## Rules every skill shares

- The recording is the source of truth. Captions follow what was said.
- One idea per beat. The scene changes every 3 to 5 seconds.
- Every object fills its panel. Small things in big white space look cheap.
- Captions sit in one pill at the same height on every beat, always on.
- Size objects from `PANEL`, so every beat fits every size.
- Real logos, real screenshots, real numbers. Never invent one.
- Clone a style, never a brand.

## Next to the other video plugins

- `video-effects` (this repo) is the earlier set of nine talking-head effects built on HyperFrames. This pack's 20 effects use their own engine (puppeteer plus RobustVideoMatting). Both can be installed at once: the slash prefixes differ.
- `motion-graphics` (this repo, same author) makes motion graphics with no recording at all. This pack starts from your recording.
- `brand-setup` writes one design-system file from your website. `motion-graphics/brand-intake` and `video-effects/motion-design-system` write `MOTION.md` from reference frames. Pick the one that matches what you have.
