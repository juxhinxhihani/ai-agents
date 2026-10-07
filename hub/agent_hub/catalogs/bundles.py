"""Agent Skills bundles: every readable skill as `<skill>/SKILL.md` + files (Codex, Claude API, others)."""

import hashlib
import io
import zipfile

from agent_hub.catalogs.service import CurrentPlugin, list_files, open_archive
from agent_hub.catalogs.storage import Storage
from agent_hub.db.models import PluginItem

FIXED_TIME = (1980, 1, 1, 0, 0, 0)


def _add(zf: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, FIXED_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def skill_folder(item: PluginItem) -> str:
    return item.path.rsplit("/", 1)[0]  # skills/<dir>


def bundle_key(current: list[CurrentPlugin]) -> str:
    material = ",".join(sorted(c.version.sha256 for c in current))
    return hashlib.sha256(material.encode()).hexdigest()


def build_bundle(storage: Storage, skills: list[tuple[CurrentPlugin, PluginItem]]) -> bytes:
    buf = io.BytesIO()
    names = [item.name for _, item in skills]
    with zipfile.ZipFile(buf, "w") as out:
        for current, item in sorted(skills, key=lambda s: (s[1].name, s[0].plugin.name)):
            target = item.name if names.count(item.name) == 1 else f"{current.plugin.name}-{item.name}"
            folder = skill_folder(item)
            with open_archive(storage, current.version) as src:
                for path in list_files(storage, current.version, folder):
                    data = src.read(current.version.root_prefix + path)
                    _add(out, f"{target}/{path[len(folder) + 1 :]}", data)
    return buf.getvalue()


def build_single(storage: Storage, current: CurrentPlugin, item: PluginItem) -> bytes:
    return build_bundle(storage, [(current, item)])
