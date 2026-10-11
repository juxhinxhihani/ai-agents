"""Run the skill checker over every skill in the current plugin versions."""

from dataclasses import dataclass

from agent_hub.catalogs import service, skill_lint
from agent_hub.catalogs.skill_upload import SkillFiles
from agent_hub.catalogs.storage import Storage
from agent_hub.db.models import PluginItem

MAX_FILE_BYTES = 512 * 1024


@dataclass(frozen=True)
class SkillReport:
    catalog: str
    plugin: str
    version: str
    name: str
    findings: list[skill_lint.Finding]

    @property
    def blockers(self) -> int:
        return sum(1 for f in self.findings if f.severity == "blocker")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.severity == "warning")

    @property
    def notes(self) -> int:
        return sum(1 for f in self.findings if f.severity == "note")


def _skill_files(storage: Storage, cur: service.CurrentPlugin, item: PluginItem) -> SkillFiles:
    folder = item.path.rsplit("/", 1)[0] + "/"
    prefix = cur.version.root_prefix + folder
    files: dict[str, bytes] = {}
    with service.open_archive(storage, cur.version) as zf:
        for info in zf.infolist():
            if info.is_dir() or not info.filename.startswith(prefix) or info.file_size > MAX_FILE_BYTES:
                continue
            files[info.filename[len(prefix) :]] = zf.read(info)
    return SkillFiles(item.name, item.description or "", files)


def report(storage: Storage, current: list[service.CurrentPlugin], items: list[PluginItem]) -> list[SkillReport]:
    by_id = {c.version.id: c for c in current}
    out: list[SkillReport] = []
    for item in items:
        cur = by_id[item.plugin_version_id]
        skill = _skill_files(storage, cur, item)
        if "SKILL.md" not in skill.files:
            continue
        out.append(
            SkillReport(cur.catalog.slug, cur.plugin.name, cur.version.version, item.name, skill_lint.lint(skill))
        )
    return sorted(out, key=lambda r: (-r.blockers, -r.warnings, r.catalog, r.plugin, r.name))
