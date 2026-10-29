# social-media

Vendored copy of the 17 skills from [charlie947/social-media-skills](https://github.com/charlie947/social-media-skills) (Charlie Hills, MIT, upstream plugin `social-media-skills` 1.1.0), copied here so the hub serves them to every client. User voice, LinkedIn writing, research, analytics, Reel scripting and Gemini image prompts, written for both Codex and Claude.

- Upstream commit: `10ca79c0ec0be0f7654d19cd4f0c86b6fa6ed23b` (the `main` zip taken on 2026-10-29). The plugin is named `social-media` here (upstream: `social-media-skills`). Skills are upstream copies with one change: 16 `SKILL.md` descriptions were folded YAML blocks (`description: >`) and are now one line each with the same text, because the repo's checker and the hub read `key: value` lines. Left out: the pack's marketplace file, banner, contributing guide, validator and the Codex portability test (it exercises the upstream README's copy loop). Upstream `VERSIONS.md` is folded into the CHANGELOG. Licence: [LICENSE](LICENSE).
- Update: copy upstream `skills/` over this folder's, flatten any folded descriptions again, review `git diff`, bump the version to match and add a CHANGELOG line.

## How the skills fit

Run `voice-builder` first. It interviews you, reads 3 to 5 writing samples and writes `about-me.md` and `voice.md` in your content project. Every personalised skill reads those two files before it writes. `newsletter-voice` adds `newsletter-voice.md` on top for newsletter work. Research and analytics work without a voice profile. Keep those files in the content project, never inside a skill folder, and never let a skill inherit the maintainer's identity: the sample posts in `voice-builder/references/sample-content.md` are an example to swap for your own.

| Group | Skill | What it does |
|---|---|---|
| Voice | `voice-builder` | Builds `about-me.md` and `voice.md` from an interview plus 3 to 5 samples |
| Voice | `newsletter-voice` | Newsletter-specific rules on top of voice-builder, writes `newsletter-voice.md` |
| LinkedIn | `profile-optimizer` | Rebuilds a profile for conversions: headline, about, experience, featured section, plus 4 image prompts |
| LinkedIn | `post-writer` | Drafts posts in your voice from a topic or a context dump |
| LinkedIn | `post-formatter` | Topic to ready-to-publish post with PAS, AIDA, BAB, STAR or SLAY |
| LinkedIn | `hook-generator` | 6 hook angles from supplied facts and genuine experience |
| LinkedIn | `post-scorer` | Reviews a draft against your post history, or editorial-only without it |
| LinkedIn | `content-matrix` | 3 to 5 pillars times 8 formats, 24 to 40 post ideas |
| LinkedIn | `niche-research` | Up to 20 dated stories from the last 7 days with explicit source coverage |
| LinkedIn | `graphic-designer` | HTML/CSS graphic with an inspected PNG, or a Gemini image prompt |
| LinkedIn | `gemini-infographic` | Whiteboard infographic brief and Gemini prompt |
| LinkedIn | `gemini-carousel` | Carousel brief and per-slide Gemini prompts with an approval gate |
| LinkedIn | `quote-post` | Original quotes and a Gemini prompt in the chosen reference style |
| Reels | `reels-scripting` | Analyses a reference Reel (Apify plus Gemini) or supplied material, drafts a script in your voice |
| YouTube | `youtube-thumbnail` | Video title to a branded thumbnail prompt for Gemini |
| Community | `pinned-comment` | Deadpan pinned comments with a matching image prompt |
| Analytics | `analytics-dashboard` | LinkedIn Analytics export to an interactive React dashboard plus 5 recommendations |

Say it and the right skill loads: "Build my voice", "Write me a post about AI agents", "Score this draft against my history", "Make me a carousel from this", "What should I post this week", "Turn this outlier Reel into a script", "I need a thumbnail for this title", "Write me a pinned comment".

## Capabilities and completion states

Only connect what the chosen workflow needs. Credentials live in your own account or environment, never in this repo or in chat output.

| Workflow | Needs | If unavailable |
|---|---|---|
| Voice, posts, hooks, formats, matrix | your context and writing samples | asks for the missing facts, never uses maintainer defaults |
| Niche research | web search or a browser | supplied dated sources, or a research-pending state |
| Post scorer | your post history (Apify optional for a requested fetch) | editorial-only review |
| Reel URL analysis | `APIFY_API_TOKEN`, `GOOGLE_AI_API_KEY`, Node and the named SDKs | a supplied video skips Apify, a supplied transcript gives a labelled transcript-based script |
| Gemini visual skills | nothing to draft the prompts, Gemini image access to generate | prompt-ready only |
| HTML graphic | a browser screenshot or an existing renderer | editable HTML, render pending |
| Analytics | your export and a spreadsheet reader, React/Recharts for the preview | computed analysis, interactive preview pending |

Scraping is limited to original post bodies and aggregate counts, never comments. Saving a draft does not publish it. A generated image must be opened and inspected at full and feed size before it counts as reviewed.
