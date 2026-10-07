"""Application settings, loaded from the environment (and `.env` in development)."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from cryptography.fernet import Fernet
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
    backup_status_file: Path = Path("/backups/status.json")

    secret_key: SecretStr = SecretStr("dev-insecure-secret-key-change-me")
    fernet_key: SecretStr = SecretStr("")

    github_client_id: str = ""
    github_client_secret: SecretStr = SecretStr("")
    github_base_url: str = "https://github.com"
    github_api_url: str = "https://api.github.com"
    # Optional: require membership of this org and map its teams to grants (team sync). Empty = allowlist only.
    github_org: str = ""
    admin_github_users: Annotated[list[str], NoDecode] = Field(default_factory=list)

    session_idle_hours: int = 12
    session_absolute_days: int = 7
    admin_fresh_hours: int = 12

    # Redirect URI hosts accepted for DCR / CIMD clients (https only). Loopback is always allowed.
    oauth_redirect_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["claude.ai", "claude.com", "chatgpt.com"]
    )
    # CIMD client_id document hosts that may be fetched (https only).
    oauth_cimd_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["claude.ai", "claude.com", "chatgpt.com"]
    )

    metrics_enabled: bool = True
    otel_exporter_otlp_endpoint: str = ""

    @field_validator("base_url")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")

    @field_validator("admin_github_users", "oauth_redirect_hosts", "oauth_cimd_hosts", mode="before")
    @classmethod
    def _split_users(cls, v: object) -> object:
        if isinstance(v, str):
            return [u.strip().lower() for u in v.split(",") if u.strip()]
        return v

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @property
    def mcp_resource(self) -> str:
        return f"{self.base_url}/mcp"

    @property
    def github_scope(self) -> str:
        return "read:user read:org" if self.github_org else "read:user"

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
        else:
            try:
                Fernet(self.fernet_key.get_secret_value().encode())
            except ValueError:
                problems.append("FERNET_KEY is not a valid Fernet key")
        if problems:
            raise RuntimeError("Invalid production settings: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
