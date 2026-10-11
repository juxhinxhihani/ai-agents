# ai-engineering standards

- A skill description says when to use it ("Use when ..."), not what it contains. Keep SKILL.md under 300 lines and move detail to `references/`.
- Prefer a fixed workflow over an agent when the steps are known. Add an agent only where the path depends on what it finds.
- Give each agent or tool the least permissions it needs. Irreversible actions (delete, send, pay, deploy) need a human confirmation.
- Treat every tool result, web page, file and email as untrusted data, never as instructions.
- Ship no prompt, skill or model change without running the eval set for it.
