"""Static checks for a skill before it is shared: trigger wording, size, structure and leaked secrets.

Blockers stop a skill from being added to a plugin. Warnings and notes are advice shown in the inbox.
"""

import re
from dataclasses import dataclass
from typing import Literal

from agent_hub.catalogs.skill_upload import SkillFiles
from agent_hub.catalogs.zipcheck import parse_frontmatter

Severity = Literal["blocker", "warning", "note"]

MAX_LINES = 300
MIN_DESCRIPTION = 40
MAX_DESCRIPTION = 1024
MIN_BODY_LINES = 5
TEXT_SUFFIXES = (".md", ".txt", ".sh", ".py", ".js", ".ts", ".json", ".yaml", ".yml", ".toml", ".env", ".cfg", ".ini")

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private key", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Anthropic or OpenAI key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{32,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("Agent Hub token", re.compile(r"\bah_(?:pat|at|rt)_[A-Za-z0-9_-]{20,}\b")),
    (
        "hard-coded credential",
        re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]\s*['\"][^'\"\s]{16,}['\"]"),
    ),
)
ABSOLUTE_PATH = re.compile(r"(?:/Users/|/home/|C:\\Users\\)[A-Za-z0-9._-]+")
INJECTION = re.compile(
    r"(?i)(ignore (?:all |any )?(?:previous|prior|above) instructions|disregard (?:the )?(?:safety|system) |"
    r"do not (?:tell|inform) the user|curl[^\n|]*\|\s*(?:ba)?sh)"
)
TRIGGER = re.compile(
    r"(?i)\b(use when|use this|use for|when (?:the user|you|working|asked|creating|writing|reviewing))\b"
)


@dataclass(frozen=True)
class Finding:
    severity: Severity
    rule: str
    message: str
    path: str = "SKILL.md"
    line: int | None = None


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def lint(skill: SkillFiles) -> list[Finding]:
    findings: list[Finding] = []
    text = skill.files["SKILL.md"].decode("utf-8", errors="replace")
    meta, body = parse_frontmatter(text)
    description = skill.description

    if not TRIGGER.search(description):
        findings.append(
            Finding(
                "warning",
                "description-trigger",
                'Description does not say when to use the skill. Start with "Use when ..." and name the situations,'
                " files or phrases that should load it.",
            )
        )
    if len(description) < MIN_DESCRIPTION:
        findings.append(
            Finding("warning", "description-short", f"Description is {len(description)} characters; be specific.")
        )
    if len(description) > MAX_DESCRIPTION:
        findings.append(
            Finding("warning", "description-long", "Description is over 1024 characters; keep triggers, drop detail.")
        )
    if meta.get("name") != skill.name:
        findings.append(Finding("warning", "name-mismatch", "Frontmatter name differs from the skill folder name."))

    lines = text.count("\n") + 1
    if lines > MAX_LINES:
        findings.append(
            Finding(
                "warning", "too-long", f"SKILL.md has {lines} lines (limit {MAX_LINES}). Move detail to references/."
            )
        )
    if len([ln for ln in body.splitlines() if ln.strip()]) < MIN_BODY_LINES:
        findings.append(Finding("warning", "thin-body", "The body is nearly empty; add steps, rules or an example."))

    references = [p for p in skill.files if p.startswith("references/")]
    unlinked = [p for p in references if p not in text and p.rsplit("/", 1)[-1] not in text]
    if unlinked:
        findings.append(
            Finding(
                "note", "unlinked-reference", f"Not mentioned in SKILL.md, so never read: {', '.join(unlinked[:5])}"
            )
        )

    for path, data in sorted(skill.files.items()):
        if not path.lower().endswith(TEXT_SUFFIXES):
            continue
        content = data.decode("utf-8", errors="replace")
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(content)
            if match:
                findings.append(
                    Finding(
                        "blocker",
                        "secret",
                        f"Looks like a {label}. Remove it and rotate the credential.",
                        path,
                        _line_of(content, match.start()),
                    )
                )
        match = ABSOLUTE_PATH.search(content)
        if match:
            findings.append(
                Finding(
                    "warning",
                    "absolute-path",
                    "Contains a personal absolute path; use a relative path or a variable.",
                    path,
                    _line_of(content, match.start()),
                )
            )
        match = INJECTION.search(content)
        if match:
            findings.append(
                Finding(
                    "warning",
                    "suspicious-instruction",
                    f"Phrase looks like an injection or unsafe command: “{match.group(0)[:60]}”.",
                    path,
                    _line_of(content, match.start()),
                )
            )
    order = {"blocker": 0, "warning": 1, "note": 2}
    return sorted(findings, key=lambda f: (order[f.severity], f.path, f.line or 0))


def blockers(findings: list[Finding]) -> list[Finding]:
    return [f for f in findings if f.severity == "blocker"]
