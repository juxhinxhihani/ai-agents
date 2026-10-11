# Changelog

## 0.1.1

- run-tools.sh: gitleaks writes its report to a file instead of `/dev/stdout` (not writable in sandboxed shells), always uses `--redact`, and scans working tree (`gitleaks.json`) and git history (`gitleaks-history.json`) separately; uses `gitleaks dir`/`git` on 8.19+ and falls back to `detect`.
- run-tools.sh: .NET audit finds `.sln`/`.slnx` (or `.csproj`) up to 4 levels deep and runs per target; before it only checked the repo root and skipped silently.
- run-tools.sh: scanners skip dependency, build and report folders (`CODE_SCAN_SKIP` adds more, e.g. `model docs`); the output dir is made absolute so relative paths work after the `cd` into the target.

## 0.1.0

- First release (created in the hub, exported to this repo in 0.1.1).
