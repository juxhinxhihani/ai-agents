import zipfile

import pytest

from agent_hub.catalogs.zipcheck import ArchiveError, check_archive, is_newer, parse_frontmatter
from tests.helpers import plugin_zip, symlink_info, zip_with

MANIFEST = b'{"name": "p", "version": "1.0.0"}'
FAKE_AWS = b"AKIA" + b"ABCDEFGHIJKLMNOP"  # built at runtime so secret scanners ignore the fixture


def test_valid_archive_is_indexed() -> None:
    checked = check_archive(plugin_zip(skills=("a", "b")))
    assert (checked.name, checked.version, checked.root_prefix) == ("core", "1.0.0", "")
    kinds = sorted((i.kind, i.name) for i in checked.items)
    assert kinds == [
        ("agent", "reviewer"),
        ("command", "quality-gate"),
        ("instructions", "instructions"),
        ("skill", "a"),
        ("skill", "b"),
    ]
    skill = next(i for i in checked.items if i.name == "a")
    assert skill.description == "working on a" and skill.path == "skills/a/SKILL.md"


def test_root_one_folder_down() -> None:
    assert check_archive(plugin_zip(root="core/")).root_prefix == "core/"


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ([("../evil.txt", b"x"), (".claude-plugin/plugin.json", MANIFEST)], "traversal"),
        ([("/abs.txt", b"x"), (".claude-plugin/plugin.json", MANIFEST)], "absolute"),
        ([("C:/win.txt", b"x"), (".claude-plugin/plugin.json", MANIFEST)], "absolute"),
        ([(symlink_info("link"), b"/etc/passwd"), (".claude-plugin/plugin.json", MANIFEST)], "symlink"),
        ([("README.md", b"x")], "plugin.json not found"),
        ([(".claude-plugin/plugin.json", b"{not json")], "not valid JSON"),
        ([(".claude-plugin/plugin.json", b'{"name": "bad name", "version": "1.0.0"}')], "name"),
        ([(".claude-plugin/plugin.json", b'{"name": "p", "version": "1.0"}')], "SemVer"),
        ([(".claude-plugin/plugin.json", MANIFEST), ("x.md", b"key " + FAKE_AWS)], "aws_access_key"),
        ([(".claude-plugin/plugin.json", MANIFEST), ("k.pem", b"-----BEGIN PRIVATE KEY-----")], "private_key"),
        ([(".claude-plugin/plugin.json", MANIFEST), ("t.md", b"ghp_" + b"a" * 36)], "github_token"),
    ],
)
def test_rejections(entries: list[tuple[zipfile.ZipInfo | str, bytes]], message: str) -> None:
    with pytest.raises(ArchiveError, match=message):
        check_archive(zip_with(entries))


def test_device_and_setuid_files_rejected() -> None:
    device = zipfile.ZipInfo("dev")
    device.external_attr = (0o020000 | 0o644) << 16  # character device
    setuid = zipfile.ZipInfo("run.sh")
    setuid.external_attr = (0o100000 | 0o4755) << 16
    for info, message in ((device, "special file"), (setuid, "setuid")):
        with pytest.raises(ArchiveError, match=message):
            check_archive(zip_with([(".claude-plugin/plugin.json", MANIFEST), (info, b"x")]))


def test_not_a_zip_and_size_limits() -> None:
    with pytest.raises(ArchiveError, match="not a valid zip"):
        check_archive(b"nope")
    with pytest.raises(ArchiveError, match="20 MB"):
        check_archive(b"0" * (20 * 1024 * 1024 + 1))
    many = [(f"f{i}.txt", b"") for i in range(2001)]
    with pytest.raises(ArchiveError, match="entries"):
        check_archive(zip_with([(".claude-plugin/plugin.json", MANIFEST), *many]))


def test_zip_bomb_ratio_rejected() -> None:
    with pytest.raises(ArchiveError, match="expands"):
        check_archive(
            zip_with([(".claude-plugin/plugin.json", MANIFEST), ("big.txt", b"0" * 10_000_000)], zipfile.ZIP_DEFLATED)
        )


def test_semver_ordering() -> None:
    assert is_newer("1.10.0", ["1.9.0", "1.2.3"])
    assert not is_newer("1.0.0", ["1.0.0"])
    assert not is_newer("1.0.0-rc.1", ["1.0.0"])
    assert is_newer("1.0.0", ["1.0.0-rc.1"])
    assert is_newer("0.1.0", [])


def test_frontmatter() -> None:
    meta, body = parse_frontmatter("---\nname: x\ndescription: >\n  long\n  text\n---\nBody")
    assert meta == {"name": "x", "description": "long text"} and body == "Body"
    assert parse_frontmatter("no frontmatter") == ({}, "no frontmatter")
    assert parse_frontmatter("---\n: : bad\n---\nx")[0] == {}
