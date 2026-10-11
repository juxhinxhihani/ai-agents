import io
import json
import zipfile

import pytest

from agent_hub.catalogs import drafts, skill_upload
from agent_hub.catalogs.zipcheck import check_archive, parse_frontmatter
from tests.cli_module import load_cli
from tests.helpers import plugin_zip


def test_from_text_builds_a_valid_skill() -> None:
    skill = drafts.from_text(
        "weekly-report",
        "Use when writing the weekly status report: wins, risks, next steps",
        "# Weekly report\n\n1. Collect merged PRs.\n",
        {"references/template.md": "## Wins\n"},
    )
    assert sorted(skill.files) == ["SKILL.md", "references/template.md"]
    meta, body = parse_frontmatter(skill.files["SKILL.md"].decode())
    assert meta == {"name": "weekly-report", "description": skill.description}
    assert body.strip().startswith("# Weekly report")
    again = skill_upload.read_skill(skill_upload.pack(skill))  # round-trips through the .skill reader
    assert again.name == "weekly-report" and again.files == skill.files


def test_from_text_accepts_a_full_skill_md_and_keeps_extra_keys() -> None:
    text = "---\nname: old-name\ndescription: old\nallowed-tools: Read, Grep\n---\nDo the thing: carefully.\n"
    skill = drafts.from_text("new-name", 'Use when "quoting": colons and quotes work', text)
    meta, body = parse_frontmatter(skill.files["SKILL.md"].decode())
    assert meta == {
        "name": "new-name",
        "description": 'Use when "quoting": colons and quotes work',
        "allowed-tools": "Read, Grep",
    }
    assert body.strip() == "Do the thing: carefully."


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("Bad Name", "Use when testing names", "x"), "name must be"),
        (("ok-name", "short", "x"), "description must"),
        (("ok-name", "Use when testing empty bodies", "  \n"), "instructions are empty"),
        (("ok-name", "Use when testing paths", "x", {"../escape.md": "x"}), "invalid file"),
        (("ok-name", "Use when testing paths", "x", {"/abs.md": "x"}), "invalid file"),
        (("ok-name", "Use when testing paths", "x", {".hidden": "x"}), "invalid file"),
        (("ok-name", "Use when testing paths", "x", {"SKILL.md": "x"}), "invalid file"),
        (("ok-name", "Use when testing sizes", "x", {f"f{i}.md": "x" for i in range(21)}), "at most 20"),
        (("ok-name", "Use when testing sizes", "x" * (1024 * 1024 + 1)), "larger than 1 MB"),
        (("ok-name", "Use when testing secrets", "token ghp_" + "a" * 36), "possible secret (github_token)"),
    ],
)
def test_from_text_rejects_bad_input(args: tuple[object, ...], message: str) -> None:
    with pytest.raises(drafts.DraftError, match=message.replace("(", r"\(").replace(")", r"\)")):
        drafts.from_text(*args)  # type: ignore[arg-type]


def test_content_digest_ignores_order_and_matches_the_cli() -> None:
    files = {"b.md": b"2", "SKILL.md": b"1"}
    assert drafts.content_digest(files) == drafts.content_digest(dict(reversed(files.items())))
    assert drafts.content_digest(files) != drafts.content_digest({"b.md": b"2", "SKILL.md": b"x"})
    assert load_cli().content_digest(files) == drafts.content_digest(files)


def test_with_skills_merges_several_and_notes_changelog() -> None:
    base = plugin_zip("core", "1.2.0", skills=("git-rules",), extra={"CHANGELOG.md": "# Changelog\n\n## 1.2.0\n"})
    one = drafts.from_text("git-rules", "Use when committing: updated rules", "New rules")
    two = drafts.from_text("release-notes", "Use when writing release notes", "Write notes")
    data = skill_upload.with_skills(base, "", [one, two], "1.3.0", "Add or update skills `git-rules`, `release-notes`.")
    checked = check_archive(data)
    assert checked.version == "1.3.0"
    skills = {i.name: i for i in checked.items if i.kind == "skill"}
    assert set(skills) == {"git-rules", "release-notes"}
    assert "New rules" in skills["git-rules"].body
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        assert "skills/git-rules/references/detail.md" not in zf.namelist()  # replaced folder, old files gone
        changelog = zf.read("CHANGELOG.md").decode()
    assert changelog.index("## 1.3.0") < changelog.index("## 1.2.0") and "`release-notes`" in changelog


def test_new_plugin_archive_passes_publish_checks() -> None:
    skill = drafts.from_text("standup", "Use when preparing the daily standup", "Yesterday, today, blockers.")
    data = skill_upload.new_plugin("personal", "My own skills", [skill], "0.1.0", "Create from inbox.")
    checked = check_archive(data)
    assert (checked.name, checked.version, checked.root_prefix) == ("personal", "0.1.0", "")
    assert [i.name for i in checked.items if i.kind == "skill"] == ["standup"]
    assert json.loads(zipfile.ZipFile(io.BytesIO(data)).read(".claude-plugin/plugin.json"))["description"] == (
        "My own skills"
    )
    assert "Create from inbox." in (checked.changelog or "")
