"""Add (or replace) a skill in a plugin from an uploaded `.skill` file, producing the next plugin version.

A `.skill` file is a zip with one skill folder (`<name>/SKILL.md` + files) or `SKILL.md` at its root.
"""

import io
import json
import re
import zipfile
from dataclasses import dataclass

import semver

from agent_hub.catalogs.zipcheck import MAX_ENTRIES, MAX_UNCOMPRESSED, ArchiveError, _check_entry, parse_frontmatter

MAX_SKILL_BYTES = 5 * 1024 * 1024
SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FIXED_TIME = (1980, 1, 1, 0, 0, 0)


@dataclass(frozen=True)
class SkillFiles:
    name: str
    description: str
    files: dict[str, bytes]  # path relative to the skill folder


def read_skill(data: bytes) -> SkillFiles:
    if len(data) > MAX_SKILL_BYTES:
        raise ArchiveError(".skill file is larger than 5 MB")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ArchiveError(".skill file is not a valid zip archive") from exc
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
            raise ArchiveError(".skill file is too large")
        for info in infos:
            _check_entry(info)
        names = [
            i.filename for i in infos if not i.filename.startswith("__MACOSX/") and not i.filename.endswith(".DS_Store")
        ]
        if "SKILL.md" in names:
            prefix = ""
        else:
            tops = {n.split("/", 1)[0] for n in names}
            if len(tops) != 1 or f"{next(iter(tops))}/SKILL.md" not in names:
                raise ArchiveError(".skill file must contain one skill folder with SKILL.md (or SKILL.md at the top)")
            prefix = next(iter(tops)) + "/"
        files = {n[len(prefix) :]: zf.read(n) for n in names if n.startswith(prefix)}
    text = files["SKILL.md"].decode("utf-8", errors="replace")
    meta, _ = parse_frontmatter(text)
    if text.startswith("---") and not meta:
        raise ArchiveError(
            "SKILL.md frontmatter is not valid YAML or not closed by '---' (quote values containing ': ')"
        )
    name, description = meta.get("name"), meta.get("description")
    if not isinstance(name, str) or not SKILL_NAME_RE.match(name):
        raise ArchiveError("SKILL.md frontmatter needs a lowercase kebab-case `name`")
    if not isinstance(description, str) or len(description.strip()) < 10:
        raise ArchiveError("SKILL.md frontmatter needs a `description` that says when to use the skill")
    return SkillFiles(name, description.strip(), files)


def next_version(existing: list[str], bump: str) -> str:
    latest = max((semver.Version.parse(v) for v in existing), default=semver.Version(0, 0, 0))
    return str(latest.bump_minor() if bump == "minor" else latest.bump_patch())


def pack(skill: SkillFiles) -> bytes:
    """Canonical `.skill` zip: `<name>/` plus files, sorted, fixed timestamps."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, data in sorted(skill.files.items()):
            zf.writestr(zipfile.ZipInfo(f"{skill.name}/{rel}", FIXED_TIME), data, zipfile.ZIP_DEFLATED)
    return out.getvalue()


def _changelog(existing: str, version: str, note: str) -> bytes:
    entry = f"## {version}\n\n- {note}\n"
    body = existing.split("\n", 1)
    if existing.startswith("# "):
        return f"{body[0]}\n\n{entry}\n{body[1].lstrip() if len(body) > 1 else ''}".encode()
    return f"# Changelog\n\n{entry}\n{existing}".encode()


def with_skills(base: bytes, root_prefix: str, skills: list[SkillFiles], version: str, note: str) -> bytes:
    """Copy `base`, replace skills/<name>/ for each skill, set the version, add `note` to CHANGELOG.md."""
    targets = tuple(f"{root_prefix}skills/{skill.name}/" for skill in skills)
    manifest_path = f"{root_prefix}.claude-plugin/plugin.json"
    changelog_path = f"{root_prefix}CHANGELOG.md"
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        changelog = ""
        for info in src.infolist():
            if info.is_dir() or info.filename.startswith(targets):
                continue
            data = src.read(info)
            if info.filename == manifest_path:
                manifest = json.loads(data)
                manifest["version"] = version
                data = (json.dumps(manifest, indent=2) + "\n").encode()
            elif info.filename == changelog_path:
                changelog = data.decode("utf-8", errors="replace")
                continue
            dst.writestr(zipfile.ZipInfo(info.filename, FIXED_TIME), data)
        for target, skill in zip(targets, skills, strict=True):
            for rel, data in sorted(skill.files.items()):
                dst.writestr(zipfile.ZipInfo(target + rel, FIXED_TIME), data)
        dst.writestr(zipfile.ZipInfo(changelog_path, FIXED_TIME), _changelog(changelog, version, note))
    return out.getvalue()


def with_skill(base: bytes, root_prefix: str, skill: SkillFiles, version: str, actor: str) -> bytes:
    note = f"Add or update skill `{skill.name}` (uploaded in Agent Hub by {actor})."
    return with_skills(base, root_prefix, [skill], version, note)


def new_plugin(name: str, description: str, skills: list[SkillFiles], version: str, note: str) -> bytes:
    """A minimal plugin archive: manifest, CHANGELOG.md and the skills."""
    manifest = {"name": name, "version": version, "description": description}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        dst.writestr(
            zipfile.ZipInfo(".claude-plugin/plugin.json", FIXED_TIME), (json.dumps(manifest, indent=2) + "\n").encode()
        )
        dst.writestr(zipfile.ZipInfo("CHANGELOG.md", FIXED_TIME), _changelog("", version, note))
        for skill in skills:
            for rel, data in sorted(skill.files.items()):
                dst.writestr(zipfile.ZipInfo(f"skills/{skill.name}/{rel}", FIXED_TIME), data)
    return out.getvalue()
