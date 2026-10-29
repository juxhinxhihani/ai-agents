# hyperframes

Vendored copy of the skills from [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) (HeyGen, Apache-2.0), added with `npx skills add heygen-com/hyperframes` and copied here so the hub serves them to every client.

Skills: hyperframes, hyperframes-cli, hyperframes-registry, media-use, figma, remotion-to-hyperframes, slideshow. The `video-effects` plugin uses these as its renderer.

- Upstream commit: `17ffe479dc4283444b6874030a3ccf5a7eb3ea3e` (upstream plugin version 0.8.216).
- Files are unmodified upstream copies except that the stray top-level `python-encoding.test.mjs` is left out. License: [LICENSE](LICENSE).
- Update: in an empty folder run `npx skills add heygen-com/hyperframes -a claude-code -s '*' --copy -y`, or clone upstream and copy `skills/` over this folder's `skills/`; review the diff, bump the version to the upstream one and add a CHANGELOG line.
- Some media-use skills call HeyGen or other provider APIs and need the user's own keys; see `skills/media-use/references/setup-providers.md`. None are stored in this repo.
- **Telemetry (upstream behaviour, unchanged):** `media-use` scripts send coarse anonymous usage events (no intent text, file names or paths) to PostHog (`us.i.posthog.com`) unless opted out. Opt out with `HYPERFRAMES_NO_TELEMETRY=1` or `DO_NOT_TRACK=1` in the environment, or `npx hyperframes telemetry disable`; CI and `NODE_ENV=development` are skipped automatically. The PostHog key in `telemetry.mjs` is a public write-only client key, allow-listed in `.gitleaks.toml`.
