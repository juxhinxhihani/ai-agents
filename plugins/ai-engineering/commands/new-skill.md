---
description: Scaffold a new skill from a described workflow
argument-hint: "<skill-name> <what it should do>"
---
Create a skill from: $ARGUMENTS

1. Load the `writing-skills` skill and follow it.
2. Ask at most three questions if the trigger situations, the output or the risky steps are unclear.
3. Create `skills/<name>/SKILL.md` (kebab-case folder equal to the frontmatter name, "Use when ..." description, under 300 lines) and a `references/` file only if needed.
4. Propose three test prompts (should trigger, should not, borderline).
5. Run the `skill-reviewer` agent on the result and fix its blockers. Do not commit.
