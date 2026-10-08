---
name: agent-design
description: Use when designing, planning or reviewing an AI agent, a subagent, a multi-agent system or an agent loop, or deciding between an agent and a fixed workflow.
---

# Agent design

## 1. Agent or workflow?
Use a **fixed workflow** (prompt chain, router, parallel calls) when the steps are known in advance: it is cheaper, faster and testable. Use an **agent** only when the next step depends on what the previous one found (research, debugging, open-ended coding). Start with the simplest thing that could work and add autonomy only when evals show it is needed.

## 2. One agent first
A single agent with good tools beats a swarm. Add a subagent only for one of these reasons:
- the work reads a lot of material and only a summary should return (keeps the main context small),
- tasks are independent and can run in parallel,
- a step needs a different tool set or permission level (a read-only reviewer).

## 3. Write the agent definition
- **Name and description**: what it does and when to delegate to it, in one or two sentences.
- **Tools**: the minimum. A reviewer gets read and search, not write or shell.
- **Prompt**: role, inputs it will receive, the steps, the exact output format, and what to do when unsure.
- **Output contract**: a fixed shape the caller can parse (findings with `path:line`, severity, fix; or a JSON schema). Return conclusions, not transcripts.

## 4. The loop
- Set limits: maximum steps, maximum cost and a wall-clock timeout. Stop with a clear failure message when a limit is hit.
- Each turn the agent states its plan, calls a tool, checks the result and decides. Make the check explicit: tests, schema validation, a diff.
- Keep state outside the context (files, a task list) so a long run can resume.
- Tool errors must say what to change. The agent retries once with a different input, then escalates.

## 5. Human control
Irreversible or outward actions (send, delete, deploy, pay, post) need confirmation or a dry-run first. Log every tool call with inputs and outcome.

## Review checklist
- [ ] Could a fixed workflow do this?
- [ ] Every agent has a single job and the least tools.
- [ ] Output format is defined and validated.
- [ ] Step, cost and time limits exist.
- [ ] There is an eval set (see `prompt-evals`) and a safety review (see `llm-app-safety`).
