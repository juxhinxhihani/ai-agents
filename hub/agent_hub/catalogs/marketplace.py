"""Claude Code marketplace.json for one catalog (archive sources with sha256)."""

import hashlib
import json
from typing import Any

from agent_hub.catalogs.service import CurrentPlugin


def marketplace_name(catalog_slug: str) -> str:
    return f"agent-hub-{catalog_slug}"


def archive_url(base_url: str, catalog: str, plugin: str, version: str) -> str:
    return f"{base_url}/p/{catalog}/{plugin}/{version}.zip"


def build(base_url: str, catalog_slug: str, display_name: str, plugins: list[CurrentPlugin]) -> dict[str, Any]:
    entries = []
    for current in plugins:
        manifest = current.version.manifest_json
        entry: dict[str, Any] = {
            "name": current.plugin.name,
            "source": {
                "source": "archive",
                "url": archive_url(base_url, catalog_slug, current.plugin.name, current.version.version),
                "sha256": current.version.sha256,
            },
        }
        if current.plugin.description:
            entry["description"] = current.plugin.description
        for key in ("author", "homepage", "repository", "license", "keywords", "category"):
            if key in manifest:
                entry[key] = manifest[key]
        entries.append(entry)
    return {
        "name": marketplace_name(catalog_slug),
        "description": f"Agent Hub catalog: {display_name}",
        "owner": {"name": "Agent Hub", "url": base_url},
        "plugins": entries,
    }


def render(doc: dict[str, Any]) -> tuple[bytes, str]:
    body = json.dumps(doc, indent=2, sort_keys=False).encode()
    return body, '"' + hashlib.sha256(body).hexdigest()[:32] + '"'
