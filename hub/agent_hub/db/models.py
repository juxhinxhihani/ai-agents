"""ORM models. snake_case, timestamptz, UUIDv7 primary keys."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column

from agent_hub.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid7)


def _ts(*, nullable: bool = False, default_now: bool = False) -> Mapped[Any]:
    return mapped_column(
        DateTime(timezone=True),
        nullable=nullable,
        default=utcnow if default_now else None,
        server_default=func.now() if default_now else None,
    )


def _fk(target: str, *, nullable: bool = False, ondelete: str = "CASCADE") -> Mapped[Any]:
    return mapped_column(UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=nullable, index=True)


# ---------------------------------------------------------------- identity


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _pk()
    github_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    login: Mapped[str] = mapped_column(String(100), unique=True)  # stored lowercase
    name: Mapped[str | None] = mapped_column(String(200))
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    last_login_at: Mapped[datetime | None] = _ts(nullable=True)
    github_token_enc: Mapped[str | None] = mapped_column(Text)
    github_token_scopes: Mapped[str | None] = mapped_column(String(300))
    github_teams: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    created_at: Mapped[datetime] = _ts(default_now=True)


class AllowedUser(Base):
    """Hub-managed allowlist of GitHub logins that may sign in."""

    __tablename__ = "allowed_users"
    id: Mapped[uuid.UUID] = _pk()
    login: Mapped[str] = mapped_column(String(100), unique=True)  # lowercase
    note: Mapped[str | None] = mapped_column(String(300))
    added_by: Mapped[uuid.UUID | None] = _fk("users.id", nullable=True, ondelete="SET NULL")
    created_at: Mapped[datetime] = _ts(default_now=True)


class Group(Base):
    __tablename__ = "groups"
    id: Mapped[uuid.UUID] = _pk()
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = _ts(default_now=True)


class GroupMember(Base):
    __tablename__ = "group_members"
    __table_args__ = (UniqueConstraint("group_id", "login"),)
    id: Mapped[uuid.UUID] = _pk()
    group_id: Mapped[uuid.UUID] = _fk("groups.id")
    login: Mapped[str] = mapped_column(String(100), index=True)  # lowercase GitHub login


class WebSession(Base):
    __tablename__ = "web_sessions"
    id: Mapped[uuid.UUID] = _pk()
    id_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    created_at: Mapped[datetime] = _ts(default_now=True)
    last_seen_at: Mapped[datetime] = _ts(default_now=True)
    expires_at: Mapped[datetime] = _ts()
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    revoked_at: Mapped[datetime | None] = _ts(nullable=True)


# ---------------------------------------------------------------- catalogs


class Catalog(Base):
    __tablename__ = "catalogs"
    __table_args__ = (CheckConstraint("kind IN ('standards', 'client')", name="kind"),)
    id: Mapped[uuid.UUID] = _pk()
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    kind: Mapped[str] = mapped_column(String(20))
    display_name: Mapped[str] = mapped_column(String(200))
    github_team_slug: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = _ts(default_now=True)


class Grant(Base):
    __tablename__ = "grants"
    __table_args__ = (
        CheckConstraint("role IN ('reader', 'publisher', 'admin')", name="role"),
        CheckConstraint("source IN ('manual', 'team_sync')", name="source"),
        CheckConstraint(
            "(user_id IS NOT NULL)::int + (group_id IS NOT NULL)::int + (github_team_slug IS NOT NULL)::int = 1",
            name="one_subject",
        ),
    )
    id: Mapped[uuid.UUID] = _pk()
    catalog_id: Mapped[uuid.UUID] = _fk("catalogs.id")
    user_id: Mapped[uuid.UUID | None] = _fk("users.id", nullable=True)
    group_id: Mapped[uuid.UUID | None] = _fk("groups.id", nullable=True)
    github_team_slug: Mapped[str | None] = mapped_column(String(100), index=True)
    role: Mapped[str] = mapped_column(String(20), default="reader")
    source: Mapped[str] = mapped_column(String(20), default="manual")
    created_at: Mapped[datetime] = _ts(default_now=True)


class Plugin(Base):
    __tablename__ = "plugins"
    __table_args__ = (UniqueConstraint("catalog_id", "name"),)
    id: Mapped[uuid.UUID] = _pk()
    catalog_id: Mapped[uuid.UUID] = _fk("catalogs.id")
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    latest_version: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = _ts(default_now=True)


class PluginVersion(Base):
    __tablename__ = "plugin_versions"
    __table_args__ = (UniqueConstraint("plugin_id", "version"),)
    id: Mapped[uuid.UUID] = _pk()
    plugin_id: Mapped[uuid.UUID] = _fk("plugins.id")
    version: Mapped[str] = mapped_column(String(64))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    size: Mapped[int] = mapped_column(BigInteger)
    storage_key: Mapped[str] = mapped_column(String(200))
    root_prefix: Mapped[str] = mapped_column(String(200), default="", server_default="")
    manifest_json: Mapped[dict[str, Any]] = mapped_column(JSONB)
    changelog_md: Mapped[str | None] = mapped_column(Text)
    published_by: Mapped[uuid.UUID | None] = _fk("users.id", nullable=True, ondelete="SET NULL")
    published_at: Mapped[datetime] = _ts(default_now=True)
    yanked_at: Mapped[datetime | None] = _ts(nullable=True)
    yank_reason: Mapped[str | None] = mapped_column(String(500))


class PluginItem(Base):
    """Search index of skills, agents and commands inside a published version."""

    __tablename__ = "plugin_items"
    __table_args__ = (
        UniqueConstraint("plugin_version_id", "kind", "name"),
        CheckConstraint("kind IN ('skill', 'agent', 'command', 'instructions')", name="kind"),
        Index("ix_plugin_items_tsv", "tsv", postgresql_using="gin"),
    )
    id: Mapped[uuid.UUID] = _pk()
    plugin_version_id: Mapped[uuid.UUID] = _fk("plugin_versions.id")
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    path: Mapped[str] = mapped_column(String(500))  # path of the main file inside the plugin root
    body: Mapped[str] = mapped_column(Text, default="")
    tsv: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(name, '')), 'A') || "
            "setweight(to_tsvector('english', coalesce(description, '')), 'B') || "
            "setweight(to_tsvector('english', coalesce(body, '')), 'C')",
            persisted=True,
        ),
    )


class UsageDaily(Base):
    """How often a skill, agent, command or plugin was fetched, per day and channel. Counts only: no user data."""

    __tablename__ = "usage_daily"
    day: Mapped[Any] = mapped_column(Date, primary_key=True)
    catalog: Mapped[str] = mapped_column(String(80), primary_key=True)
    plugin: Mapped[str] = mapped_column(String(80), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)  # skill, agent, command, plugin
    name: Mapped[str] = mapped_column(String(120), primary_key=True)
    channel: Mapped[str] = mapped_column(String(20), primary_key=True)  # mcp, archive, download
    count: Mapped[int] = mapped_column(Integer, default=0)
    last_at: Mapped[datetime] = _ts(default_now=True)


class Webhook(Base):
    """An outgoing webhook configured by an admin. The signing secret is stored encrypted."""

    __tablename__ = "webhooks"
    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str] = mapped_column(String(100))
    url: Mapped[str] = mapped_column(String(500))
    secret_enc: Mapped[str] = mapped_column(Text)
    events: Mapped[list[str]] = mapped_column(JSONB, default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_by: Mapped[uuid.UUID | None] = _fk("users.id", nullable=True, ondelete="SET NULL")
    created_at: Mapped[datetime] = _ts(default_now=True)
    last_at: Mapped[datetime | None] = _ts(nullable=True)
    last_status: Mapped[int | None] = mapped_column(Integer)
    last_error: Mapped[str | None] = mapped_column(String(300))


class Pin(Base):
    __tablename__ = "pins"
    __table_args__ = (UniqueConstraint("catalog_id", "plugin_id"),)
    id: Mapped[uuid.UUID] = _pk()
    catalog_id: Mapped[uuid.UUID] = _fk("catalogs.id")
    plugin_id: Mapped[uuid.UUID] = _fk("plugins.id")
    version: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = _ts(default_now=True)


class SkillDraft(Base):
    """A skill saved to a user's inbox (from a chat, the CLI or the UI). Private to its owner until promoted."""

    __tablename__ = "skill_drafts"
    __table_args__ = (
        UniqueConstraint("user_id", "name"),
        CheckConstraint("source IN ('mcp', 'api', 'ui')", name="source"),
    )
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text)
    archive: Mapped[bytes] = mapped_column(LargeBinary)  # canonical .skill zip: <name>/SKILL.md + files
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    file_count: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(20))
    client_id: Mapped[str | None] = mapped_column(String(500))
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = _ts(default_now=True)
    updated_at: Mapped[datetime] = _ts(default_now=True)


# ---------------------------------------------------------------- OAuth


class OAuthClient(Base):
    __tablename__ = "oauth_clients"
    __table_args__ = (CheckConstraint("registered_via IN ('dcr', 'admin', 'cimd', 'builtin')", name="registered_via"),)
    id: Mapped[uuid.UUID] = _pk()
    client_id: Mapped[str] = mapped_column(String(500), unique=True)
    client_secret_hash: Mapped[str | None] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    client_uri: Mapped[str | None] = mapped_column(String(500))
    redirect_uris: Mapped[list[str]] = mapped_column(JSONB, default=list)
    grant_types: Mapped[list[str]] = mapped_column(JSONB, default=list)
    token_endpoint_auth_method: Mapped[str] = mapped_column(String(40), default="none")
    registered_via: Mapped[str] = mapped_column(String(20))
    software_id: Mapped[str | None] = mapped_column(String(200))
    created_by_ip: Mapped[str | None] = mapped_column(String(64))
    metadata_fetched_at: Mapped[datetime | None] = _ts(nullable=True)
    disabled_at: Mapped[datetime | None] = _ts(nullable=True)
    created_at: Mapped[datetime] = _ts(default_now=True)


class OAuthAuthCode(Base):
    __tablename__ = "oauth_auth_codes"
    id: Mapped[uuid.UUID] = _pk()
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    client_id: Mapped[str] = mapped_column(String(500), index=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    redirect_uri: Mapped[str] = mapped_column(String(1000))
    scope: Mapped[str] = mapped_column(String(300))
    resource: Mapped[str] = mapped_column(String(500))
    code_challenge: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = _ts()
    used_at: Mapped[datetime | None] = _ts(nullable=True)
    token_family_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))


class OAuthDeviceCode(Base):
    __tablename__ = "oauth_device_codes"
    __table_args__ = (CheckConstraint("status IN ('pending', 'approved', 'denied', 'consumed')", name="status"),)
    id: Mapped[uuid.UUID] = _pk()
    device_code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_code: Mapped[str] = mapped_column(String(9), unique=True)
    client_id: Mapped[str] = mapped_column(String(500), index=True)
    scope: Mapped[str] = mapped_column(String(300))
    resource: Mapped[str] = mapped_column(String(500))
    user_id: Mapped[uuid.UUID | None] = _fk("users.id", nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    interval: Mapped[int] = mapped_column(Integer, default=5)
    last_polled_at: Mapped[datetime | None] = _ts(nullable=True)
    expires_at: Mapped[datetime] = _ts()
    created_at: Mapped[datetime] = _ts(default_now=True)


class OAuthToken(Base):
    __tablename__ = "oauth_tokens"
    id: Mapped[uuid.UUID] = _pk()
    access_hash: Mapped[str] = mapped_column(String(64), unique=True)
    refresh_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    client_id: Mapped[str] = mapped_column(String(500), index=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    scope: Mapped[str] = mapped_column(String(300))
    resource: Mapped[str] = mapped_column(String(500))
    access_expires_at: Mapped[datetime] = _ts()
    refresh_expires_at: Mapped[datetime | None] = _ts(nullable=True)
    family_expires_at: Mapped[datetime] = _ts()
    revoked_at: Mapped[datetime | None] = _ts(nullable=True)
    replaced_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = _ts(default_now=True)


class Consent(Base):
    __tablename__ = "consents"
    __table_args__ = (UniqueConstraint("user_id", "client_id"),)
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    client_id: Mapped[str] = mapped_column(String(500), index=True)
    scope: Mapped[str] = mapped_column(String(300))
    granted_at: Mapped[datetime] = _ts(default_now=True)


class ApiToken(Base):
    __tablename__ = "api_tokens"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    name: Mapped[str] = mapped_column(String(100))
    prefix: Mapped[str] = mapped_column(String(20))
    hash: Mapped[str] = mapped_column(String(64), unique=True)
    scopes: Mapped[list[str]] = mapped_column(JSONB, default=list)
    catalogs: Mapped[list[str] | None] = mapped_column(JSONB)  # None = all catalogs the user can read
    expires_at: Mapped[datetime] = _ts()
    last_used_at: Mapped[datetime | None] = _ts(nullable=True)
    last_used_ip: Mapped[str | None] = mapped_column(String(64))
    revoked_at: Mapped[datetime | None] = _ts(nullable=True)
    created_at: Mapped[datetime] = _ts(default_now=True)


# ---------------------------------------------------------------- operations


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_at", "at"), Index("ix_audit_events_action", "action"))
    id: Mapped[uuid.UUID] = _pk()
    at: Mapped[datetime] = _ts(default_now=True)
    actor_user_id: Mapped[uuid.UUID | None] = _fk("users.id", nullable=True, ondelete="SET NULL")
    actor_client_id: Mapped[str | None] = mapped_column(String(500))
    action: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[str | None] = mapped_column(String(200))
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    meta_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class RateLimitWindow(Base):
    __tablename__ = "rate_limit_windows"
    key: Mapped[str] = mapped_column(String(300), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)


class JobStatus(Base):
    __tablename__ = "job_status"
    name: Mapped[str] = mapped_column(String(80), primary_key=True)
    last_run_at: Mapped[datetime | None] = _ts(nullable=True)
    last_ok_at: Mapped[datetime | None] = _ts(nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text)
    meta_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
