import io
import json
import stat
import zipfile
from pathlib import Path
from typing import Any

import pytest

from tests.cli_module import load_cli

cli = load_cli()


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("AGENT_HUB_NO_KEYCHAIN", "1")
    monkeypatch.delenv("AGENT_HUB_TOKEN", raising=False)
    monkeypatch.delenv("AGENT_HUB_URL", raising=False)


def test_merge_preserves_user_settings() -> None:
    settings: dict[str, Any] = {
        "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "rtk"}]}]},
        "enabledPlugins": {"core@agent-hub-standards": False, "other@x": True},
        "extraKnownMarketplaces": {"mine": {"source": {"source": "github", "repo": "me/plugins"}}},
    }
    merged = cli.merge_claude_settings(
        settings,
        "https://hub",
        ["standards", "client-pils"],
        "/bin/agent-hub-token",
        ["core@agent-hub-standards", "x@agent-hub-standards"],
    )
    assert merged["hooks"] == settings["hooks"]
    assert merged["enabledPlugins"]["core@agent-hub-standards"] is False  # user choice kept
    assert merged["enabledPlugins"]["x@agent-hub-standards"] is True
    assert "mine" in merged["extraKnownMarketplaces"]
    std = merged["extraKnownMarketplaces"]["agent-hub-standards"]
    assert std == {
        "source": {
            "source": "url",
            "url": "https://hub/m/standards/marketplace.json",
            "headersHelper": "/bin/agent-hub-token",
        },
        "autoUpdate": True,
    }
    assert "agent-hub-client-pils" in merged["extraKnownMarketplaces"]
    assert settings["enabledPlugins"]["core@agent-hub-standards"] is False  # input not mutated


def test_managed_block_insert_and_replace() -> None:
    first = cli.managed_block("# My repo\n\nKeep this.\n", "rules v1")
    assert first.startswith("# My repo") and "rules v1" in first and cli.BLOCK_START in first
    second = cli.managed_block(first + "\nAfter block.\n", "rules v2")
    assert "rules v1" not in second and "rules v2" in second and "Keep this." in second and "After block." in second
    assert cli.managed_block("", "x").startswith(cli.BLOCK_START)


def test_detect_stacks(tmp_path: Path) -> None:
    (tmp_path / "src" / "Api").mkdir(parents=True)
    (tmp_path / "src" / "Api" / "Api.csproj").write_text(
        '<PackageReference Include="Microsoft.EntityFrameworkCore.SqlServer" />'
    )
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "package.json").write_text(json.dumps({"dependencies": {"react": "19.0.0"}}))
    (tmp_path / "node_modules" / "x").mkdir(parents=True)
    (tmp_path / "node_modules" / "x" / "x.csproj").write_text("Npgsql")
    assert cli.detect_stacks(tmp_path) == ["stack-dotnet", "stack-react", "stack-sqlserver"]


def _bundle(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for k, v in files.items():
            zf.writestr(k, v)
    return buf.getvalue()


def test_sync_skill_dirs_never_touches_user_folders(tmp_path: Path) -> None:
    target = tmp_path / "skills"
    (target / "mine").mkdir(parents=True)
    (target / "mine" / "SKILL.md").write_text("user skill")
    (target / "git-rules").mkdir()
    (target / "git-rules" / "SKILL.md").write_text("user's own git-rules")
    written, skipped = cli.sync_skill_dirs(
        target,
        {
            "standards": _bundle(
                {
                    "git-rules/SKILL.md": "hub",
                    "quality/SKILL.md": "q",
                    "quality/references/a.md": "a",
                    "../evil/SKILL.md": "x",
                }
            )
        },
    )
    assert written == ["quality"] and skipped == ["git-rules"]
    assert (target / "git-rules" / "SKILL.md").read_text() == "user's own git-rules"
    assert (target / "quality" / "references" / "a.md").read_text() == "a"
    assert (target / "quality" / cli.MANAGED_MARKER).exists()
    assert not (tmp_path / "evil").exists()
    # A skill removed from the hub is removed locally only when we manage it.
    cli.sync_skill_dirs(target, {"standards": _bundle({"other/SKILL.md": "o"})})
    assert not (target / "quality").exists() and (target / "mine").exists() and (target / "other").exists()


def test_credentials_file_is_private(tmp_path: Path) -> None:
    cli.save_creds("https://hub.example.com", {"kind": "pat", "access_token": "ah_pat_x"})
    path = cli.creds_file()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert cli.load_creds("https://hub.example.com")["access_token"] == "ah_pat_x"
    cli.save_creds("https://hub.example.com", None)
    assert cli.load_creds("https://hub.example.com") is None


def test_token_command_env_and_errors(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_HUB_URL", "https://hub.example.com")
    assert cli.main(["token"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "agent-hub login" in captured.err
    monkeypatch.setenv("AGENT_HUB_TOKEN", "ah_pat_env")
    assert cli.main(["token"]) == 0
    assert json.loads(capsys.readouterr().out) == {"Authorization": "Bearer ah_pat_env"}


def test_unknown_url_is_an_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["status"]) == 1
    assert "hub URL unknown" in capsys.readouterr().err


def test_multipart_encoding() -> None:
    body, ctype = cli._multipart([("a/SKILL.md", b"x")])
    boundary = ctype.split("boundary=")[1]
    assert (
        body.startswith(f"--{boundary}".encode())
        and b'filename="a/SKILL.md"' in body
        and body.endswith(f"--{boundary}--\r\n".encode())
    )


def _skill_dir(root: Path, folder: str, front: str, extra: dict[str, str] | None = None) -> Path:
    path = root / folder
    path.mkdir(parents=True)
    (path / "SKILL.md").write_text(f"---\n{front}\n---\nSteps.\n")
    for rel, text in (extra or {}).items():
        (path / rel).parent.mkdir(parents=True, exist_ok=True)
        (path / rel).write_text(text)
    return path


def test_frontmatter_field() -> None:
    text = (
        "---\nname: 'quoted-name'\ndescription: \"Use when: quoting\"\nlong: >\n  folded\n---\nname: body-not-front\n"
    )
    assert cli.frontmatter_field(text, "name") == "quoted-name"
    assert cli.frontmatter_field(text, "description") == "Use when: quoting"
    assert cli.frontmatter_field(text, "missing") is None
    assert cli.frontmatter_field("no frontmatter", "name") is None


def test_find_skills_and_local_skill_checks(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    good = _skill_dir(root, "good", "name: good\ndescription: Use when testing discovery", {"refs/a.md": "a"})
    (good / ".git").mkdir()
    (good / ".git" / "HEAD").write_text("ref")
    (good / "__pycache__").mkdir()
    (good / "__pycache__" / "x.pyc").write_bytes(b"\0")
    (good / "linked.md").symlink_to(tmp_path / "outside.md")
    (tmp_path / "outside.md").write_text("must not be uploaded")
    managed = _skill_dir(root, "synced", "name: synced\ndescription: Use when testing managed copies")
    (managed / cli.MANAGED_MARKER).write_text("{}")
    _skill_dir(root, "folded", "name: folded\ndescription: >\n  Use when the description is folded")
    _skill_dir(root, "nameless", "description: Use when the name is missing")
    (root / "not-a-skill").mkdir()
    (root / "packed.skill").write_bytes(_bundle({"packed/SKILL.md": "---\nname: packed\ndescription: x\n---\n"}))
    (tmp_path / "alias").symlink_to(good)

    found, synced = cli.find_skills([root, tmp_path / "alias"])
    assert [p.name for p in found] == ["folded", "good", "nameless", "packed.skill"]  # alias resolves to good
    assert synced == [managed]
    skills = {p.name: cli.load_local_skill(p) for p in found}
    assert sorted(skills["good"].files) == ["SKILL.md", "refs/a.md"] and skills["good"].skipped == ["linked.md"]
    assert skills["good"].problem() is None and skills["folded"].problem() is None
    assert "name missing" in (skills["nameless"].problem() or "")
    assert skills["packed.skill"].name == "packed" and "description" in (skills["packed.skill"].problem() or "")
    archive = zipfile.ZipFile(io.BytesIO(skills["good"].archive()))
    assert archive.namelist() == ["good/SKILL.md", "good/refs/a.md"]


def test_read_skill_dir_stops_at_the_size_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "MAX_SKILL_BYTES", 10)
    folder = _skill_dir(tmp_path, "big", "name: big\ndescription: Use when testing size limits")
    (folder / "z-data.txt").write_text("x" * 100)
    skill = cli.load_local_skill(folder)
    assert "larger than 5 MB" in (skill.problem() or "") and "z-data.txt" not in skill.files
