---
name: writing-skills
description: Use when creating, editing or reviewing a SKILL.md, a skill folder or a .skill file, or when a skill triggers too often, too rarely or at the wrong time.
---

# Writing skills

A skill is loaded only when its **description** matches the task, so the description is the most important line you write.

## Description rules
- Start with "Use when ..." and list the situations, files and phrases that should trigger it. Do not summarise the workflow: the model may follow the summary and skip the body.
- Include the words a user would actually type (tool names, file types, error text).
- Say when **not** to use it if a neighbouring skill overlaps.
- One skill, one job. If the description needs "and also", split it.
- Skills that must never load on their own set `disable-model-invocation: true` and say so in the description.

## Structure
```
skill-name/            # kebab-case, equals frontmatter name
  SKILL.md             # under 300 lines: when, steps, rules
  references/*.md      # long tables, API notes, examples: loaded only when needed
  scripts/*            # deterministic work (parsing, validation) instead of prose
```
Link each reference from SKILL.md with a one-line "read this when ...".

## Body
1. State the goal and the output in the first paragraph.
2. Numbered steps for ordered work, a checklist for review work.
3. Hard rules as short imperatives with the reason in a few words.
4. A worked example of a good result beats three paragraphs of explanation.
5. Put what must not be forgotten (approval gates, safety checks) in a "Stop and ask" list.

## Before you ship
- Test with three prompts: one that should trigger it, one that should not, one borderline. Record what loaded.
- Delete any sentence the model would do anyway ("write clean code").
- No secrets, client names or absolute paths. Keep scripts runnable with the standard library.
- Run the `skill-reviewer` agent and fix its blockers.
