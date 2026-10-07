"""Validate uploaded plugin archives and extract the search index."""

import io
import json
import re
import stat
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

import semver
import yaml

MAX_ZIP_BYTES = 20 * 1024 * 1024
MAX_ENTRIES = 2000
MAX_UNCOMPRESSED = 100 * 1024 * 1024
MAX_RATIO = 50
MAX_SCAN_FILE = 1024 * 1024
MAX_BODY = 50_000
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
TEXT_SUFFIXES = {
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".sh",
    ".py",
    ".js",
    ".ts",
    ".ps1",
    ".cs",
    ".sql",
    ".env",
    ".cfg",
    ".ini",
    ".xml",
    ".props",
    "",
}

SECRET_PATTERNS = {
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP |ENCRYPTED )?PRIVATE KEY-----"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{60,}\b"),
    "slack_token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    "anthropic_key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{32,}\b"),
    "openai_key": re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{40,}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "stripe_key": re.compile(r"\b[rs]k_live_[0-9a-zA-Z]{24,}\b"),
    "agent_hub_token": re.compile(r"\bah_(?:pat|at|rt)_[A-Za-z0-9_-]{30,}\b"),
}


class ArchiveError(ValueError):
    pass


@dataclass(frozen=True)
class IndexItem:
    kind: str
    name: str
    description: str | None
    path: str
    body: str


@dataclass
class CheckedArchive:
    manifest: dict[str, Any]
    name: str
    version: str
    root_prefix: str
    items: list[IndexItem] = field(default_factory=list)
    changelog: str | None = None


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("\n---", 1)
    if len(parts) != 2:
        return {}, text
    try:
        data = yaml.safe_load(parts[0][3:]) or {}
    except yaml.YAMLError:
        return {}, text
    body = parts[1].split("\n", 1)[1] if "\n" in parts[1] else ""
    return (data if isinstance(data, dict) else {}), body


def _check_entry(info: zipfile.ZipInfo) -> None:
    name = info.filename
    if name.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", name) or "\\" in name:
        raise ArchiveError(f"absolute or Windows path not allowed: {name}")
    if ".." in PurePosixPath(name).parts:
        raise ArchiveError(f"path traversal not allowed: {name}")
    mode = info.external_attr >> 16
    file_type = stat.S_IFMT(mode)
    if file_type == stat.S_IFLNK:
        raise ArchiveError(f"symlinks are not allowed: {name}")
    if file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
        raise ArchiveError(f"special file not allowed: {name}")
    if mode & (stat.S_ISUID | stat.S_ISGID):
        raise ArchiveError(f"setuid/setgid file not allowed: {name}")


def check_archive(data: bytes) -> CheckedArchive:
    if len(data) > MAX_ZIP_BYTES:
        raise ArchiveError("archive is larger than 20 MB")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ArchiveError("not a valid zip archive") from exc
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ENTRIES:
            raise ArchiveError(f"archive has more than {MAX_ENTRIES} entries")
        total = 0
        for info in infos:
            _check_entry(info)
            total += info.file_size
        if total > MAX_UNCOMPRESSED or (data and total / max(len(data), 1) > MAX_RATIO):
            raise ArchiveError("archive expands too much")

        names = {i.filename for i in infos if not i.is_dir()}
        manifests = [n for n in names if n.endswith(".claude-plugin/plugin.json") and n.count("/") <= 2]
        top = [n for n in manifests if n == ".claude-plugin/plugin.json"]
        if top:
            root = ""
        elif len(manifests) == 1:
            root = manifests[0].removesuffix(".claude-plugin/plugin.json")
        else:
            raise ArchiveError(".claude-plugin/plugin.json not found at the top or one folder down")
        try:
            manifest = json.loads(zf.read(root + ".claude-plugin/plugin.json"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ArchiveError("plugin.json is not valid JSON") from exc
        if not isinstance(manifest, dict):
            raise ArchiveError("plugin.json must be an object")
        name, version = manifest.get("name"), manifest.get("version")
        if not isinstance(name, str) or not NAME_RE.match(name):
            raise ArchiveError("plugin.json name must be letters, digits, '.', '_' or '-' (max 64)")
        if not isinstance(version, str) or not semver.Version.is_valid(version):
            raise ArchiveError("plugin.json version must be SemVer (e.g. 1.2.0)")

        texts: dict[str, str] = {}
        for info in infos:
            if info.is_dir() or info.file_size > MAX_SCAN_FILE:
                continue
            try:
                text = zf.read(info).decode("utf-8")
            except UnicodeDecodeError:
                continue
            for label, pattern in SECRET_PATTERNS.items():
                if pattern.search(text):
                    raise ArchiveError(f"possible secret ({label}) in {info.filename}")
            if info.filename.startswith(root):
                texts[info.filename[len(root) :]] = text

    return CheckedArchive(
        manifest=manifest,
        name=name,
        version=version,
        root_prefix=root,
        items=_index(texts),
        changelog=texts.get("CHANGELOG.md"),
    )


def _index(texts: dict[str, str]) -> list[IndexItem]:
    items: list[IndexItem] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, name: str, description: Any, path: str, body: str) -> None:
        if (kind, name) in seen:
            return
        seen.add((kind, name))
        desc = str(description).strip() if description else None
        items.append(IndexItem(kind, name[:120], desc, path, body[:MAX_BODY]))

    for path in sorted(texts):
        parts = path.split("/")
        if len(parts) == 3 and parts[0] == "skills" and parts[2] == "SKILL.md":
            meta, _ = parse_frontmatter(texts[path])
            add("skill", str(meta.get("name") or parts[1]), meta.get("description"), path, texts[path])
        elif len(parts) == 2 and parts[0] == "agents" and path.endswith(".md"):
            meta, _ = parse_frontmatter(texts[path])
            add("agent", str(meta.get("name") or parts[1][:-3]), meta.get("description"), path, texts[path])
        elif parts[0] == "commands" and path.endswith(".md") and len(parts) >= 2:
            meta, _ = parse_frontmatter(texts[path])
            add("command", ":".join(parts[1:])[:-3], meta.get("description"), path, texts[path])
        elif path == "instructions.md":
            add("instructions", "instructions", "Global instructions", path, texts[path])
    return items


def is_newer(candidate: str, existing: list[str]) -> bool:
    new = semver.Version.parse(candidate)
    return all(new > semver.Version.parse(v) for v in existing)
