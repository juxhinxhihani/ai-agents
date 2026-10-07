---
description: Run the full pre-commit quality gate and write the reports
---
Load the `fullstack-quality-gate` skill and run every step for the staged changes $ARGUMENTS.
Use `scripts/precommit-gate.sh` when it exists. Write `reports/latest/code-review.md` (review of the staged diff, findings tagged 🔴/🟠/🟢) and `reports/latest/summary.md`.
Do not commit. Report the table of results and every blocker with the fix you propose.
