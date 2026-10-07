"""Public installer and CLI downloads (no secrets inside; the hub URL is baked in)."""

from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

from agent_hub.web.deps import SettingsDep

router = APIRouter(tags=["install"], include_in_schema=False)
HUB_ROOT = Path(__file__).resolve().parents[3]
PLACEHOLDER = "__AGENT_HUB_URL__"


@lru_cache(maxsize=4)
def _read(name: str) -> str:
    candidates = {"install": [HUB_ROOT / "installer" / "install.sh"], "cli": [HUB_ROOT / "cli" / "agent_hub_cli.py"]}[
        name
    ]
    return candidates[0].read_text()


def _serve(text: str, base_url: str, media_type: str, filename: str) -> Response:
    body = text.replace(PLACEHOLDER, base_url)
    return Response(
        body,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=300", "Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/install.sh")
async def install_sh(settings: SettingsDep) -> Response:
    return _serve(_read("install"), settings.base_url, "text/x-shellscript; charset=utf-8", "install.sh")


@router.get("/cli/agent-hub")
async def cli(settings: SettingsDep) -> Response:
    return _serve(_read("cli"), settings.base_url, "text/x-python; charset=utf-8", "agent-hub")
