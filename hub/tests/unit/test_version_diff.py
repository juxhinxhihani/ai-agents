import io
import zipfile

from agent_hub.catalogs.version_diff import compare
from tests.helpers import plugin_zip


def zf(data: bytes) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(data))


def test_identical_versions_have_no_changes() -> None:
    data = plugin_zip("core", "1.0.0", skills=("a",))
    assert compare(zf(data), "", zf(data), "").files == []


def test_added_removed_and_changed_files() -> None:
    old = plugin_zip("core", "1.0.0", skills=("a", "gone"), extra={"README.md": "one\ntwo\n"})
    new = plugin_zip("core", "1.1.0", skills=("a", "fresh"), extra={"README.md": "one\nthree\n"})
    result = compare(zf(old), "", zf(new), "")
    status = {f.path: f.status for f in result.files}
    assert status["skills/gone/SKILL.md"] == "removed"
    assert status["skills/fresh/SKILL.md"] == "added"
    assert status["README.md"] == "changed"
    assert status[".claude-plugin/plugin.json"] == "changed"  # version bump
    readme = next(f for f in result.files if f.path == "README.md")
    assert (readme.added, readme.removed) == (1, 1)
    assert ("-", "two") in readme.patch and ("+", "three") in readme.patch
    assert (result.added, result.removed) >= (1, 1)


def test_root_prefix_is_ignored_and_binary_is_not_shown() -> None:
    old = plugin_zip("core", "1.0.0", root="core/", extra={"logo.bin": "\x00"})
    new = plugin_zip("core", "1.0.1", root="core/", extra={"logo.bin": "\xff\xfe\x00\x01"})
    result = compare(zf(old), "core/", zf(new), "core/")
    logo = next(f for f in result.files if f.path == "logo.bin")
    assert logo.status == "changed"
