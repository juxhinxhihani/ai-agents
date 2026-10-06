"""Application settings, loaded from the environment (and `.env` in development)."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"
    base_url: str = Field(default="http://localhost:8000", description="Public origin, no trailing slash")
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://agent_hub:agent_hub@localhost:5432/agent_hub"
    db_pool_size: int = 5
    db_max_overflow: int = 5

    storage_dir: Path = Path("./data/storage")

    secret_key: SecretStr = SecretStr("dev-insecure-secret-key-change-me")
    fernet_key: SecretStr = SecretStr("")

    github_client_id: str = ""
    github_client_secret: SecretStr = SecretStr("")
    admin_github_users: Annotated[list[str], NoDecode] = Field(default_factory=list)

    metrics_enabled: bool = True
    otel_exporter_otlp_endpoint: str = ""

    @field_validator("base_url")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")

    @field_validator("admin_github_users", mode="before")
    @classmethod
    def _split_users(cls, v: object) -> object:
        if isinstance(v, str):
            return [u.strip().lower() for u in v.split(",") if u.strip()]
        return v

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    def check_production_ready(self) -> None:
        """Fail fast on insecure defaults when running in production."""
        if not self.is_prod:
            return
        problems = []
        if not self.base_url.startswith("https://"):
            problems.append("BASE_URL must use https")
        if len(self.secret_key.get_secret_value()) < 32 or "insecure" in self.secret_key.get_secret_value():
            problems.append("SECRET_KEY must be a random value of at least 32 characters")
        if not self.fernet_key.get_secret_value():
            problems.append("FERNET_KEY is required")
        if problems:
            raise RuntimeError("Invalid production settings: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
