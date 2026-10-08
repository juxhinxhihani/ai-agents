from agent_hub.catalogs.whats_new import release_notes

CHANGELOG = "# Changelog\n\n## 1.1.0\n\n- Add brainstorming.\n- Fix hook.\n\n## 1.0.0\n\n- First release.\n"


def test_picks_the_section_for_the_version() -> None:
    assert release_notes(CHANGELOG, "1.1.0") == "- Add brainstorming.\n- Fix hook."
    assert release_notes(CHANGELOG, "1.0.0") == "- First release."


def test_missing_version_or_changelog_gives_empty_notes() -> None:
    assert release_notes(CHANGELOG, "2.0.0") == ""
    assert release_notes(None, "1.0.0") == ""


def test_prefix_versions_do_not_match_and_brackets_are_accepted() -> None:
    assert release_notes("## 1.10.0\n\n- ten\n", "1.1.0") == ""
    assert release_notes("## [1.2.0] - 2026-10-01\n\n- x\n", "1.2.0") == "- x"


def test_long_notes_are_trimmed() -> None:
    log = "## 1.0.0\n\n" + "\n".join(f"- item {i}" for i in range(30)) + "\n"
    notes = release_notes(log, "1.0.0").splitlines()
    assert len(notes) == 13 and notes[-1] == "…"
