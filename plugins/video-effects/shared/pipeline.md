# Shared pipeline for all video effects

Every effect skill in this plugin builds on a talking-head clip. Read this once, then follow the effect's own spec.

## 0. Brand rules first
If `MOTION.md` exists in the project (or the user names one), read it in full before designing anything. Its colours, fonts, timing and motion values override the defaults in the effect spec; where the effect spec gives an exact value (e.g. the stamp colour in typewriter-cut) and `MOTION.md` disagrees, ask the user which wins. If a value is marked `ASK ME`, ask. When finished, check your own frames against `MOTION.md`, fix what fails, then show the result. Build one with `/video-effects:motion-design-system build`.

## 1. Inputs
- **Clip**: the user's talking-head video (head and shoulders in shot, space above the head). If no path was given, look for a video file (`.mp4`, `.mov`, `.m4v`) in the working directory; if there are several or none, ask.
- **Assets** (logos, reels, stills): use only files the user supplies or that are already in the folder. Never invent or redraw a brand logo. If assets are missing, ask for them, or, if told to proceed, use plain text-labelled placeholder tiles and say so.
- Probe the clip first (`ffprobe`): size, fps, duration, rotation. Work on a 1080x1920 (9:16) canvas at 30 fps unless the clip or the user says otherwise; scale/crop the clip to fill it.

## 2. Tooling
Check what is installed before choosing.
- **Renderer (preferred)**: HyperFrames (HTML rendered to video, GSAP timelines) from the `hyperframes` plugin. Read `/hyperframes` first, then `/hyperframes-cli`; look in `/hyperframes-registry` before hand-building a transition, title, chart or card. Set the project to **1080x1920 at 30 fps** (its default is 1920x1080) and use `npx hyperframes check --json` before every render. If the plugin is not installed: `npx skills add heygen-com/hyperframes`.
- **Fallback renderer**: Remotion (React) if Node is available, otherwise Python (Pillow/NumPy/OpenCV) plus ffmpeg. Pick one renderer and stay with it for the whole job.
- **Person cut-out (matte)**: `npx hyperframes remove-background` (see `/media-use`), or a video matting model (e.g. Robust Video Matting) or `rembg`/MediaPipe selfie segmentation, run per frame. Cache mattes to disk as an alpha sequence.
- **Transcript / word times**: `npx hyperframes transcribe` (see `/media-use`) or Whisper.
- **Face location**: MediaPipe face detection (or similar) per frame, cached.
- Install missing tools with the user's usual package manager; tell the user what you installed.

## 3. Layer order
`back graphics` -> `original footage (or replacement background)` -> `person matte` -> `front graphics`.
Anything described as "behind me" goes under the matte layer; "in front of me" goes over it.

## 4. Matte quality
- Clean the edges (small feather, 1-2 px) so no halo of the old background shows.
- If the cut-out has holes (a mic, a hand) that do not touch the edge of the frame, fill them from the original footage.

## 5. Keep the face clear (applies to every effect)
- Build a per-frame face box from the face detector, padded by about 15%.
- Any graphic in the **front** layer must not overlap that box on any frame. Move or shift the graphic's placement rather than skipping the check.
- Keep every graphic inside the middle 80% of the frame (10% in from each side) so text never runs off the edge.
- Before the final render, export 6-10 spot-check frames (including the busiest moments of the effect), look at them, and fix anything that covers the face.

## 6. Timing
- Work on the 30 fps frame grid. When the spec gives frame numbers or seconds, use them exactly; round seconds to the nearest frame.
- If the user gives a duration in seconds, the effect must end by then.

## 7. Export
- Render a quick low-res preview first, show the user its path, then the final.
- Final: H.264, `yuv420p`, limited (tv) range, bt709, AAC audio copied from the original, `+faststart`. For example:
  `ffmpeg -i frames_or_comp -i original.mp4 -map 0:v -map 1:a? -c:v libx264 -crf 16 -preset slow -pix_fmt yuv420p -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -movflags +faststart out.mp4`
- Save outputs next to the clip as `<clipname>-<effect>.mp4`; never overwrite the original.

## 8. Reporting
Finish with: output path, duration, the parameters actually used (including defaults you filled in), and any compromise (e.g. a placeholder tile, a frame where the face box was tight).
