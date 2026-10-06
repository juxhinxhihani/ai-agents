import pytest
from pydantic import SecretStr

from agent_hub.config import Settings


def test_admin_users_parsed_from_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_GITHUB_USERS", " JuxhinXhihani , other ,")
    assert Settings(_env_file=None).admin_github_users == ["juxhinxhihani", "other"]


def test_base_url_trailing_slash_removed() -> None:
    assert Settings(_env_file=None, base_url="https://hub.example.com/").base_url == "https://hub.example.com"


def test_dev_settings_skip_production_checks() -> None:
    Settings(_env_file=None, env="dev").check_production_ready()


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"base_url": "http://hub.example.com"}, "BASE_URL must use https"),
        ({"secret_key": SecretStr("short")}, "SECRET_KEY"),
        ({"fernet_key": SecretStr("")}, "FERNET_KEY is required"),
    ],
)
def test_production_rejects_insecure_settings(overrides: dict[str, object], message: str) -> None:
    good: dict[str, object] = {
        "env": "prod",
        "base_url": "https://hub.example.com",
        "secret_key": SecretStr("x" * 48),
        "fernet_key": SecretStr("k" * 44),
    }
    settings = Settings(_env_file=None, **(good | overrides))  # type: ignore[arg-type]
    with pytest.raises(RuntimeError, match=message):
        settings.check_production_ready()


def test_production_accepts_secure_settings() -> None:
    Settings(
        _env_file=None,
        env="prod",
        base_url="https://hub.example.com",
        secret_key=SecretStr("x" * 48),
        fernet_key=SecretStr("k" * 44),
    ).check_production_ready()
