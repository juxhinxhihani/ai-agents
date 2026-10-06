from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from agent_hub.config import get_settings

pytestmark = pytest.mark.integration

HUB_ROOT = Path(__file__).resolve().parents[2]


def test_alembic_upgrade_and_downgrade(postgres_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    try:
        cfg = Config(str(HUB_ROOT / "alembic.ini"))
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
    finally:
        get_settings.cache_clear()
