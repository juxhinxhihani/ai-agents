# motion-graphics

Vendored copy of the 15 skills from [charlie947/motion-graphics-skills](https://github.com/charlie947/motion-graphics-skills) (Charlie Hills, MIT), copied here so the hub serves them to every client. Launch-grade motion graphics with Claude Code: the animation is written as code, every frame is drawn, an MP4 is rendered. No After Effects, no video generator.

- Upstream commit: `229022ebca76972e119e36ada23a1648d51665ab` (the `main` zip taken on 2026-10-29). `skills/` (15 skills) and `prompts/` (the paste-ready prompts from the newsletter edition) are unmodified upstream copies. Left out: the README images and demo GIFs (two are over the 1 MB plugin limit), `downloads/` (zips of two skills already in `skills/`), the pack's validator and metadata file. Licence: [LICENSE](LICENSE).
- Update: download the upstream zip or clone it, copy `skills/` and `prompts/` over this folder's, review `git diff`, bump the version to match and add a CHANGELOG line.
- Upstream recommends an Opus-class model (`/model`) for the build steps.

## Try it

```bash
claude --plugin-dir plugins/motion-graphics --plugin-dir plugins/hyperframes --plugin-dir plugins/design
```

Run `brand-intake` first. It writes `brand.md` (who you are, what you sell, your assets) and `MOTION.md` (colours, type, timing and motion rules) and adds a rule to CLAUDE.md so Claude reads both before it animates anything. Every other skill reads those two files first. Then say what you want: "Make a launch video for my new cohort", "Animate my Q3 chart", "Celebrate 10,000 subscribers", "Make this a reel".

## The skills

| Stage | Skill | What you get |
|---|---|---|
| Set up | `brand-intake` | `brand.md` and `MOTION.md`, read by every other skill |
| Plan | `motion-brief-writer` | A rough idea becomes a precise build brief in your brand |
| Plan | `reference-to-motion` | Breaks down a video you admire, takes the look from a site or moodboard, writes a scene-by-scene prompt |
| Plan | `motion-prompt-writer` | Your brand plus one moment becomes a full 8-part motion prompt |
| Launch | `launch-video` | A 30 to 45 second launch for a product, offer or cohort |
| Launch | `apple-launch-film` | A Mac-style launch film: menu bar, notch and widgets, all code |
| Explain | `vox-explainer` | A 30 to 60 second documentary explainer, facts sourced first |
| Explain | `animated-chart` | A looping chart, every value exactly as given |
| Explain | `milestone-reveal` | A night sky of points that pulls into your real number |
| Explain | `motion-effects` | 16 premium effects in your brand as 8-second loops |
| Open | `title-sequence-3d` | An 8 to 15 second 3D opener |
| Compare | `model-showdown` | One brief, three AI models, stacked into one video |
| Promote | `newsletter-promo` | A 12 to 20 second promo that sends people to an edition |
| Promote | `loop-cover` | A newsletter cover as a seamless looping GIF |
| Promote | `reel-export` | Any video as a clean 1080 x 1920 Reel or TikTok |

`prompts/` holds the paste-ready prompts: `start-here.md` (the one-line starter and edit-by-describing lines), `brand-design-system.md` (the MOTION.md prompt and the CLAUDE.md read-first block), `briefs.md`, `polish.md` (the Apple motion audit and the real-components rule) and `effects.md` (one prompt per effect).

## What each skill needs

Nothing here needs an API key.

| Workflow | Needs | If it is missing |
|---|---|---|
| Any skill, on-brand | `brand.md` and `MOTION.md` from `brand-intake` | The skill asks for hex codes, font and logo and does not call the result on-brand |
| MP4 export | the `hyperframes` plugin, or ffmpeg plus Chrome | You get the HTML with `window.seek()`, export pending |
| `loop-cover` measuring | ffmpeg and Python 3 | GIF made, seam and motion unmeasured |
| `reel-export` and `model-showdown` stacking | ffmpeg and ffprobe | Stacked layout as HTML, final encode pending |
| `model-showdown` | access to each model through your own accounts | Compares the models you can reach and says which were left out |
| `apple-launch-film` motion check | `apple-design` from the `design` plugin | Builds without it, motion unchecked against Apple's rules |
| Logos and screenshots | your own files | The skill asks. It never redraws a logo from memory |

## House rules every skill follows

1. Facts first: every name, date and number on screen comes from a list you approve.
2. Your brand, not the average: colours and fonts come from `brand-intake` or from you.
3. Banned defaults: typewriter text, glow, bounce, gradients on text, purple-to-blue backgrounds.
4. Motion on twos for anything hand-made in feel (hold each pose for 2 frames at 24 fps).
5. The first 3 seconds carry the hook.
6. Check before export: one frame from the middle of every shot, checked for cut-off text, overlaps and wrong facts.
7. Real assets only: logos and screenshots come from your files.

## Next to the other video plugins

- `video-effects` (this repo) builds nine effects on top of a talking-head clip and has a `motion-design-system` skill that also writes `MOTION.md`. Both builders produce the same kind of file: run one of them per brand, not both.
- `reel-editing` (this repo, same author) edits a to-camera recording. This pack makes motion graphics with no recording at all.
- `hyperframes` renders the HTML to MP4. `design` carries `apple-design`.
