---
name: prompt-evals
description: Use when changing a prompt, skill, system instruction, tool description or model, or when asked to test, measure, benchmark or regression-check LLM behaviour.
---

# Prompt and skill evals

Do not judge a prompt change by trying two examples. Measure it.

## 1. Build the set
- Start with 20 to 50 real cases from logs, tickets or bugs. Add edge cases: empty input, very long input, other languages, adversarial input, and "should refuse" cases.
- Each case has an input, the expected behaviour and a way to check it. Keep expected behaviour small and specific.
- Keep a separate **holdout** you never tune against.

## 2. Pick graders (cheapest first)
1. **Code checks**: exact match, regex, JSON schema, tests passing, a tool was or was not called.
2. **LLM judge** for quality that code cannot see: give a rubric with 3 to 5 scored criteria, ask for the reason before the score, and use a stronger or different model than the one under test.
3. **Human review** of a sample, especially to calibrate the judge. Check the judge against 20 human-labelled cases before trusting it.

## 3. Run it
- Fix the temperature or run each case 3 times and report the pass rate, since single runs lie.
- Record prompt version, model id, tool descriptions and the date with every result.
- Report: overall pass rate, per-category pass rate, new failures, new fixes, cost and latency.

## 4. Gate changes
A prompt, skill, tool-description or model change merges only when pass rate does not drop on the set or holdout, and no safety case regresses. Add every production failure as a new case.

## For skills
Test triggering too: prompts that must load the skill, prompts that must not, and the quality of the result when it loads. A skill that never triggers or always triggers is a bug.

## Pitfalls
Judge that prefers long answers; tuning on the test set; evaluating only happy paths; comparing runs with different tool descriptions.
