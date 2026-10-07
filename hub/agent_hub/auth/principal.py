"""Principals and the single authorization decision function.

Hidden resources (catalogs the caller cannot read) always yield 404, never 403,
so client catalog names never leak.
"""

import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

ROLE_ORDER = {"reader": 1, "publisher": 2, "admin": 3}

SCOPE_CATALOG_READ = "catalog:read"
SCOPE_SKILLS_READ = "skills:read"
SCOPE_MCP = "mcp"
SCOPE_DRAFTS = "skills:draft"
SCOPE_PUBLISH = "catalog:publish"
SCOPE_ADMIN = "admin"
ALL_SCOPES = (SCOPE_CATALOG_READ, SCOPE_SKILLS_READ, SCOPE_MCP, SCOPE_DRAFTS, SCOPE_PUBLISH, SCOPE_ADMIN)
SCOPE_DESCRIPTIONS = {
    SCOPE_CATALOG_READ: "Read plugin marketplaces and download plugin archives",
    SCOPE_SKILLS_READ: "Download skill bundles",
    SCOPE_MCP: "Use the Agent Hub MCP server (list and read skills, agents, commands)",
    SCOPE_DRAFTS: "Save skill drafts to your inbox (nothing is published until you review it)",
    SCOPE_PUBLISH: "Publish plugin versions to catalogs you publish to",
    SCOPE_ADMIN: "Administer the hub",
}


class Action(StrEnum):
    CATALOG_READ = "catalog.read"
    SKILLS_READ = "skills.read"
    MCP_USE = "mcp.use"
    DRAFTS = "skills.draft"  # the caller's own inbox; never tied to a catalog
    PUBLISH = "catalog.publish"
    CATALOG_ADMIN = "catalog.admin"
    ADMIN = "admin"


REQUIRED_SCOPE = {
    Action.CATALOG_READ: SCOPE_CATALOG_READ,
    Action.SKILLS_READ: SCOPE_SKILLS_READ,
    Action.MCP_USE: SCOPE_MCP,
    Action.DRAFTS: SCOPE_DRAFTS,
    Action.PUBLISH: SCOPE_PUBLISH,
    Action.CATALOG_ADMIN: SCOPE_PUBLISH,  # creating new plugin names during publish
    Action.ADMIN: SCOPE_ADMIN,
}
REQUIRED_ROLE = {Action.PUBLISH: "publisher", Action.CATALOG_ADMIN: "admin"}


@dataclass(frozen=True)
class Principal:
    kind: Literal["web", "oauth", "pat"]
    user_id: uuid.UUID
    login: str
    is_admin: bool
    is_active: bool
    grants: dict[str, str]  # catalog slug -> role (already includes admin and standards defaults)
    scopes: frozenset[str] = frozenset(ALL_SCOPES)
    client_id: str | None = None
    token_catalogs: frozenset[str] | None = None  # PAT restriction; None = no restriction
    session_fresh: bool = True
    token_id: uuid.UUID | None = None

    def readable_catalogs(self) -> list[str]:
        return sorted(c for c in self.grants if self.token_catalogs is None or c in self.token_catalogs)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    status: int = 200  # 401, 403 or 404 when denied
    reason: str = ""
    required_scope: str | None = None


ALLOW = Decision(True)


def _deny(status: int, reason: str, scope: str | None = None) -> Decision:
    return Decision(False, status, reason, scope)


def authorize(principal: Principal | None, action: Action, catalog: str | None = None) -> Decision:
    """Decide whether `principal` may perform `action` (on `catalog` when given).

    Order: authentication, account state, visibility (404), role (403), token scope (403).
    Browser sessions act with the user's full rights; scopes only restrict tokens.
    """
    scope = REQUIRED_SCOPE[action]
    if principal is None:
        return _deny(401, "authentication required", scope)
    if not principal.is_active:
        return _deny(401, "user deactivated")

    if action is Action.ADMIN:
        if not principal.is_admin:
            return _deny(404, "not found")
        if principal.kind == "web" and not principal.session_fresh:
            return _deny(401, "re-authentication required")
    elif catalog is not None:
        role = principal.grants.get(catalog)
        restricted = principal.token_catalogs is not None and catalog not in principal.token_catalogs
        if role is None or restricted:
            return _deny(404, "not found")  # hidden: never reveal that the catalog exists
        needed = REQUIRED_ROLE.get(action, "reader")
        if ROLE_ORDER[role] < ROLE_ORDER[needed]:
            return _deny(403, f"{needed} role required")  # the caller can already see this catalog
    elif action not in (Action.MCP_USE, Action.DRAFTS):
        return _deny(404, "not found")

    if principal.kind != "web" and scope not in principal.scopes:
        return _deny(403, "insufficient scope", scope)
    return ALLOW
